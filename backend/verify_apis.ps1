$baseUrl = "http://localhost:5000/api"
$timestamp = Get-Date -Format "yyyyMMddHHmmss"
$farmerEmail = "farmer_$timestamp@test.com"
$buyerEmail = "buyer_$timestamp@test.com"
$password = "password123"

# Helper to print steps
function Log-Step { param([string]$msg) Write-Host "`n=== $msg ===" -ForegroundColor Cyan }

# 1. Register Farmer
Log-Step "1. Registering Farmer: $farmerEmail"
$farmerBody = @{
    name = "Test Farmer"
    email = $farmerEmail
    password = $password
    role = "farmer"
    phone = "9876543210"
    farmDetails = @{
        farmName = "Green Valleys"
        address = "Main Road, Guntur"
    }
} | ConvertTo-Json -Depth 3

try {
    $farmerReg = Invoke-RestMethod -Uri "$baseUrl/auth/register" -Method Post -Body $farmerBody -ContentType "application/json"
    Write-Host "Farmer Registered: $($farmerReg.success)" -ForegroundColor Green
} catch {
    Write-Host "Farmer Registration Failed: $_" -ForegroundColor Red
    if ($_.Exception.Response) {
        $reader = New-Object System.IO.StreamReader $_.Exception.Response.GetResponseStream()
        $reader.ReadToEnd()
    }
    exit
}

# 2. Login Farmer
Log-Step "2. Logging in Farmer"
$loginBody = @{ email = $farmerEmail; password = $password } | ConvertTo-Json
try {
    $farmerLogin = Invoke-RestMethod -Uri "$baseUrl/auth/login" -Method Post -Body $loginBody -ContentType "application/json"
    $farmerToken = $farmerLogin.token
    Write-Host "Farmer Logged In. Token Length: $($farmerToken.Length)" -ForegroundColor Green
} catch {
    Write-Host "Login Failed: $_" -ForegroundColor Red
    if ($_.Exception.Response) {
        $reader = New-Object System.IO.StreamReader $_.Exception.Response.GetResponseStream()
        $body = $reader.ReadToEnd()
        Write-Host "Error Body: $body" -ForegroundColor Red
    }
    # Do not exit, continue to see if other things work or fail
}

$farmerHeaders = @{ Authorization = "Bearer $farmerToken" }

# 3. Add Crop
Log-Step "3. Adding Crop (Rice)"
$cropBody = @{
    name = "Rice"
    type = "Grains"
    quantity = 100
    unit = "kg"
    price = 5000
    description = "High quality rice"
    location = @{
        address = "Guntur, Andhra Pradesh"
    }
    image = "https://placehold.co/600x400"
} | ConvertTo-Json -Depth 3

try {
    $cropRes = Invoke-RestMethod -Uri "$baseUrl/crops" -Method Post -Body $cropBody -Headers $farmerHeaders -ContentType "application/json"
    $cropId = $cropRes.data._id
    Write-Host "Crop Added. ID: $cropId" -ForegroundColor Green
} catch {
    Write-Host "Add Crop Failed: $_" -ForegroundColor Red
    if ($_.Exception.Response) {
        $reader = New-Object System.IO.StreamReader $_.Exception.Response.GetResponseStream()
        $reader.ReadToEnd()
    }
    exit
}

# 4. Register Buyer
Log-Step "4. Registering Buyer: $buyerEmail"
$buyerBody = @{
    name = "Test Buyer"
    email = $buyerEmail
    password = $password
    role = "buyer"
    phone = "9123456780"
} | ConvertTo-Json -Depth 3

try {
    $buyerReg = Invoke-RestMethod -Uri "$baseUrl/auth/register" -Method Post -Body $buyerBody -ContentType "application/json"
    Write-Host "Buyer Registered: $($buyerReg.success)" -ForegroundColor Green
} catch {
    Write-Host "Buyer Registration Failed: $_" -ForegroundColor Red
    exit
}

# 5. Login Buyer
Log-Step "5. Logging in Buyer"
$buyerLoginBody = @{ email = $buyerEmail; password = $password } | ConvertTo-Json
try {
    $buyerLogin = Invoke-RestMethod -Uri "$baseUrl/auth/login" -Method Post -Body $buyerLoginBody -ContentType "application/json"
    $buyerToken = $buyerLogin.token
    Write-Host "Buyer Logged In. Token Length: $($buyerToken.Length)" -ForegroundColor Green
} catch {
    Write-Host "Login Failed: $_" -ForegroundColor Red
    exit
}

$buyerHeaders = @{ Authorization = "Bearer $buyerToken" }

# 6. Buyer Fetches Crops
Log-Step "6. Buyer Fetching All Crops"
try {
    $allCrops = Invoke-RestMethod -Uri "$baseUrl/crops" -Method Get -Headers $buyerHeaders
    $foundCrop = $allCrops.data | Where-Object { $_._id -eq $cropId }
    if ($foundCrop) {
        Write-Host "Success: Buyer found the new crop!" -ForegroundColor Green
    } else {
        Write-Host "Error: Buyer could not find the crop." -ForegroundColor Red
    }
} catch {
    Write-Host "Fetch Crops Failed: $_" -ForegroundColor Red
}

