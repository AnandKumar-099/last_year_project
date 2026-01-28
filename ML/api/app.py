from flask import Flask, request, jsonify
from flask_cors import CORS
import pandas as pd
import numpy as np
import joblib
from tensorflow.keras.models import load_model
from sklearn.metrics.pairwise import cosine_similarity
import os

app = Flask(__name__)
CORS(app)

# Load Models
print("Loading models...")
MODEL_DIR = os.path.join(os.path.dirname(__file__), '../models')
MODEL_DIR_PRICE = os.path.join(MODEL_DIR, 'price_prediction')
MODEL_DIR_RISK = os.path.join(MODEL_DIR, 'risk_prediction')
MODEL_DIR_REC = os.path.join(MODEL_DIR, 'recommendation')

# 1. Price Model (XGBoost)
try:
    import xgboost as xgb
    price_model = xgb.Booster()
    price_model.load_model(os.path.join(MODEL_DIR_PRICE, 'Rice_xgboost.json')) # Defaulting to Rice for demo or load map
    # Note: For robust API, we should load models for ALL crops or load on demand.
    # For this upgrade, we will load 'Rice' as default or map crop->model.
    # Let's load the model map.
    price_models = {}
    for crop in ['Rice', 'Wheat', 'Cotton', 'Maize']:
        path = os.path.join(MODEL_DIR_PRICE, f'{crop}_xgboost.json')
        if os.path.exists(path):
            bst = xgb.Booster()
            bst.load_model(path)
            price_models[crop] = bst
            
    # Load Scalers
    price_scalers = {}
    for crop in ['Rice', 'Wheat', 'Cotton', 'Maize']:
        path = os.path.join(MODEL_DIR_PRICE, f'{crop}_scaler.pkl')
        if os.path.exists(path):
            price_scalers[crop] = joblib.load(path)
            
    print(f"Price models loaded: {list(price_models.keys())}")
except Exception as e:
    print(f"Error loading Price model: {e}")
    price_models = {}

# 2. Risk Model (XGBoost Classifier)
try:
    risk_model = joblib.load(os.path.join(MODEL_DIR_RISK, 'risk_model.pkl'))
    risk_preprocessor = joblib.load(os.path.join(MODEL_DIR_RISK, 'risk_preprocessor.pkl'))
    print("Risk model loaded.")
except Exception as e:
    print(f"Error loading Risk model: {e}")
    risk_model = None
    risk_preprocessor = None

# 3. Recommender Model (TF-IDF for Search)
try:
    recommender_data = joblib.load(os.path.join(MODEL_DIR_REC, 'recommender.pkl'))
    tfidf_vectorizer = recommender_data['vectorizer']
    # buy_vectors might be sparse matrix
    buyer_vectors = recommender_data['buyer_vectors']
    buyers_df = recommender_data['buyers_df']
    print("Recommender model loaded.")
except Exception as e:
    print(f"Error loading Recommender model: {e}")
    recommender_data = None


@app.route('/health', methods=['GET'])
def health():
    return jsonify({"status": "healthy"}), 200

@app.route('/predict-price', methods=['POST'])
def predict_price():
    data = request.json
    crop = data.get('crop', 'Rice')
    days_ahead = data.get('days_ahead', 30)
    
    # Fallback/Mock logic handles "missing model" seamlessly
    if crop not in price_models:
        print(f"Model for {crop} not found, using fallback/mock.")
        base_price = { 'Wheat': 2200, 'Rice': 4500, 'Cotton': 6000, 'Maize': 1800 }.get(crop, 3000)
        prediction = base_price * (1 + (np.random.random() - 0.5) * 0.1)
        current_price = base_price
        history_data = [] # TODO: Populate mock
    else:
        try:
            model = price_models[crop]
            scaler = price_scalers.get(crop)
            
            # Load History
            history = pd.read_csv(os.path.join(os.path.dirname(__file__), '../data/crop_price_history.csv'))
            records = history[history['Crop'] == crop].sort_values('Date')
            
            last_30_df = records.tail(30)
            
            # Prepare History for UI
            history_data = []
            for _, row in last_30_df.iterrows():
                history_data.append({
                    "date": row['Date'],
                    "price": float(row['Price'])
                })
                
            # Prepare Input
            # Model expects (N, 90) flat vector [Price, Rain, Temp] x 30
            input_features = last_30_df[['Price', 'Rainfall', 'Temperature']].values
            
            if len(input_features) < 30:
                 # Pad
                 delta = 30 - len(input_features)
                 input_features = np.concatenate([np.zeros((delta, 3)), input_features])
            
            # Scale
            if scaler:
                input_scaled = scaler.transform(input_features)
            else:
                input_scaled = input_features
                
            # Flatten to (1, 90)
            input_flat = input_scaled.flatten().reshape(1, -1)
            
            # Predict (using DMatrix for Booster)
            dtest = xgb.DMatrix(input_flat)
            pred_scaled = model.predict(dtest)[0]
            
            # Inverse Transform
            # Need to create dummy (1, 3) to inverse transform price
            # Assuming Price is column 0
            if scaler:
                # We essentially need to inverse transform the TARGET.
                # The scaler has min/max for 3 features.
                # pred_scaled is a scalar.
                # Manual inverse: prediction * (max_price - min_price) + min_price
                p_min = scaler.data_min_[0]
                p_max = scaler.data_max_[0]
                prediction = pred_scaled * (p_max - p_min) + p_min
            else:
                prediction = pred_scaled
                
            current_price = last_30_df.iloc[-1]['Price']
            
        except Exception as e:
            print(f"Prediction Error: {e}")
            prediction = 3000
            current_price = 3000
            history_data = []

    trend = "increasing" if prediction > current_price else "decreasing"
    
    return jsonify({
        "predicted_price": round(float(prediction), 2),
        "trend": trend,
        "days_ahead": days_ahead,
        "history": history_data
    })

@app.route('/predict-risk', methods=['POST'])
def predict_risk():
    if not risk_model or not risk_preprocessor:
        return jsonify({"error": "Model not loaded"}), 500
        
    data = request.json
    
    # Input DataFrame
    input_df = pd.DataFrame([{
        'Crop': data.get('crop', 'Rice'),
        'Quantity': float(data.get('quantity', 0)),
        'Amount': float(data.get('amount', 0)),
        'PastDefaults': int(data.get('past_defaults', 0)),
        'WeatherRiskIndex': float(data.get('weather_risk', 0.5)),
        'FarmerReliability': float(data.get('reliability', 3.0))
    }])
    
    try:
        # Preprocess
        X_processed = risk_preprocessor.transform(input_df)
        
        # Predict
        risk_prob = risk_model.predict_proba(X_processed)[0][1]
        
        risk_level = "LOW"
        if risk_prob > 0.7:
            risk_level = "HIGH"
        elif risk_prob > 0.3:
            risk_level = "MEDIUM"
            
        return jsonify({
            "risk_score": round(float(risk_prob), 2),
            "risk_level": risk_level
        })
    except Exception as e:
        print(f"Risk Prediction Error: {e}")
        return jsonify({"error": str(e)}), 500

@app.route('/recommend', methods=['POST'])
def recommend():
    if not recommender_data:
        return jsonify({"error": "Model not loaded"}), 500
        
    data = request.json
    crop = data.get('crop', '')
    location = data.get('location', '')
    price = data.get('price', '')
    
    query = f"{crop} {location} {price}".strip()
    if not query:
        query = "Rice" # Default
        
    try:
        query_vec = tfidf_vectorizer.transform([query])
        scores = cosine_similarity(query_vec, buyer_vectors).flatten()
        
        interaction_indices = scores.argsort()[::-1][:10]
        
        recommendations = []
        seen = set()
        
        for idx in interaction_indices:
            if scores[idx] < 0.05: continue
            
            buyer = buyers_df.iloc[idx]
            bid = buyer['BuyerID']
            if bid in seen: continue
            seen.add(bid)
            
            recommendations.append({
                "buyerId": bid,
                "name": buyer['Name'],
                "location": buyer['Location'],
                "preferredCrop": buyer['PreferredCrop'],
                "budget": int(buyer['MaxBudget']),
                "score": round(float(scores[idx]), 2)
            })
            
            if len(recommendations) >= 5: break
            
        return jsonify({
            "recommended_buyers": recommendations
        })
    except Exception as e:
        print(f"Rec Error: {e}")
        return jsonify({"recommended_buyers": []})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8000)
