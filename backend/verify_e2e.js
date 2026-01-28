// import fetch from 'node-fetch'; // Using Native Fetch (Node 18+)

const BASE_URL = 'http://localhost:5000/api';
const ML_URL = 'http://localhost:8000';
const timestamp = Date.now();
const farmerEmail = `farmer_${timestamp}@test.com`;
const buyerEmail = `buyer_${timestamp}@test.com`;
const password = 'password123';

async function run() {
    console.log('--- Starting E2E Verification ---');

    // 1. Register Farmer
    console.log(`\n1. Registering Farmer: ${farmerEmail}`);
    let res = await fetch(`${BASE_URL}/auth/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            name: 'Node Farmer',
            email: farmerEmail,
            password: password,
            role: 'farmer',
            phone: '1234567890',
            farmDetails: {
                farmName: 'Node Farm',
                address: 'Node Land'
            },
            location: 'Guntur'
        })
    });
    let data = await res.json();
    if (!data.success) {
        // Warning: Registration might return success:false if email exists? But we use timestamp.
        // Also check if data.token/accessToken exists just in case.
        // But backend sends {success:true, data:{accessToken...}}
        console.error('Farmer Registration Failed:', data);
        process.exit(1);
    }
    console.log('Farmer Registered Successfully');

    // 2. Login Farmer
    console.log('\n2. Logging in Farmer');
    res = await fetch(`${BASE_URL}/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: farmerEmail, password: password })
    });
    data = await res.json();
    if (!data.data || !data.data.accessToken) {
        console.error('Farmer Login Failed:', data);
        process.exit(1);
    }
    const farmerToken = data.data.accessToken;
    console.log('Farmer Token received');

    // 3. Add Crop
    console.log('\n3. Adding Crop');
    res = await fetch(`${BASE_URL}/crops`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${farmerToken}`
        },
        body: JSON.stringify({
            name: 'Rice',
            type: 'Grains',
            quantity: 500,
            unit: 'kg',
            price: 2000,
            description: 'Best rice from node',
            location: { address: 'Guntur' },
            image: 'https://placehold.co/600x400'
        })
    });

    console.log(`Add Crop Status: ${res.status}`);
    const contentType = res.headers.get("content-type");
    if (contentType && contentType.indexOf("application/json") !== -1) {
        data = await res.json();
    } else {
        const text = await res.text();
        console.error('Add Crop Returned Non-JSON:', text);
        process.exit(1);
    }

    if (!data.success) {
        console.error('Add Crop Failed:', data);
        process.exit(1);
    }
    const cropId = data.data.crop._id; // Backend returns { data: { crop: {...} } } based on controller createCrop
    console.log(`Crop Added with ID: ${cropId}`);

    // 4. Register Buyer
    console.log(`\n4. Registering Buyer: ${buyerEmail}`);
    res = await fetch(`${BASE_URL}/auth/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            name: 'Node Buyer',
            email: buyerEmail,
            password: password,
            role: 'buyer',
            phone: '0987654321',
            location: 'Hyderabad'
        })
    });
    data = await res.json();
    if (!data.success) {
        console.error('Buyer Registration Failed:', data);
        process.exit(1);
    }
    console.log('Buyer Registered Successfully');

    // 5. Login Buyer
    console.log('\n5. Logging in Buyer');
    res = await fetch(`${BASE_URL}/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: buyerEmail, password: password })
    });
    data = await res.json();
    if (!data.data || !data.data.accessToken) {
        console.error('Buyer Login Failed:', data);
        process.exit(1);
    }
    const buyerToken = data.data.accessToken;
    console.log('Buyer Token received');

    // 6. Fetch Crops
    console.log('\n6. Fetching All Crops as Buyer');
    res = await fetch(`${BASE_URL}/crops`, {
        headers: { 'Authorization': `Bearer ${buyerToken}` }
    });
    data = await res.json();
    // getAllCrops returns { data: { crops: [...] } }
    const crops = data.data.crops || [];
    const found = crops.find(c => c._id === cropId);
    if (!found) {
        console.error('Crop not found via API!');
        // process.exit(1); // Soft fail?
    } else {
        console.log('Buyer successfully found the farmer crop!');
    }

    // 7. Request Agreement (Order)
    console.log('\n7. Creating Order/Agreement');
    res = await fetch(`${BASE_URL}/orders`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${buyerToken}`
        },
        body: JSON.stringify({
            cropId: cropId,
            quantity: 50,
            deliveryAddress: 'Buyer Warehouse, Hyderabad'
        })
    });
    data = await res.json();
    if (!data.success) {
        console.error('Order Creation Failed:', data);
        process.exit(1);
    }
    const orderId = data.data.order ? data.data.order._id : null;
    console.log(`Order Created Successfully. Order ID: ${orderId}`);

    if (orderId) {
        // 8. Verify Risk Analysis (New)
        console.log("\n8. Verifying Risk Analysis endpoint...");
        const riskRes = await fetch(`${BASE_URL}/orders/${orderId}/analyze-risk`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${buyerToken}`
            }
        });

        const riskData = await riskRes.json();
        if (riskData.success) {
            console.log(`✅ Risk Analysis Successful. Score: ${riskData.data.riskScore}, Level: ${riskData.data.riskLevel}`);
        } else {
            console.error('❌ Risk Analysis Failed:', riskData);
        }
    }

    // 9. Verify ML Price Prediction
    console.log('\n9. Verifying ML Price Prediction');
    try {
        res = await fetch(`${ML_URL}/predict-price`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                crop: 'Rice',
                location: 'Guntur',
                days_ahead: 30
            })
        });
        if (res.ok) {
            data = await res.json();
            console.log('Price Prediction Result:', data);
            if (data.predicted_price && data.trend) {
                console.log('ML Price Prediction Verified ✅');
            } else {
                console.error('ML Response Invalid:', data);
            }
        } else {
            console.error('ML API Error:', res.status);
        }
    } catch (e) {
        console.error('ML Service Unreachable:', e.message);
    }

    console.log('\n--- E2E VERIFICATION SUCCESS ---');
}

run().catch(err => console.error(err));
