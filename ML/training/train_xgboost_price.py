import sys
import os
import joblib
import numpy as np
import pandas as pd
from sklearn.model_selection import RandomizedSearchCV, TimeSeriesSplit
import xgboost as xgb

# Add parent directory to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from utils import set_seed, get_logger, ExperimentLogger
from price_prediction.data_loader import CropPriceDataLoader
from price_prediction.models import XGBoostPredictor

# Configuration
CROPS = ['Rice', 'Wheat', 'Cotton', 'Maize']
SEEDS = [42]
DATA_PATH = os.path.join(os.path.dirname(__file__), '../data/crop_price_history.csv')
RESULTS_DIR = os.path.join(os.path.dirname(__file__), '../results/price_prediction')
MODEL_DIR = os.path.join(os.path.dirname(__file__), '../models/price_prediction')

os.makedirs(RESULTS_DIR, exist_ok=True)
os.makedirs(MODEL_DIR, exist_ok=True)

logger = get_logger('train_xgboost', log_dir=RESULTS_DIR)
tracker = ExperimentLogger('metrics_log.csv', results_dir=RESULTS_DIR)

def tune_xgboost(X_train, y_train):
    """
    Performs Randomized Search for XGBoost hyperparameters.
    """
    logger.info("Tuning XGBoost hyperparameters...")
    # Flatten for Sklearn compatibility
    nsamples, nx, ny = X_train.shape
    X_flat = X_train.reshape((nsamples, nx*ny))
    
    param_dist = {
        'n_estimators': [100, 200, 300, 500],
        'learning_rate': [0.01, 0.05, 0.1, 0.2],
        'max_depth': [3, 5, 7, 9],
        'subsample': [0.6, 0.7, 0.8, 1.0],
        'colsample_bytree': [0.6, 0.7, 0.8, 1.0],
        'gamma': [0, 0.1, 0.2]
    }
    
    xgb_model = xgb.XGBRegressor(objective='reg:squarederror', n_jobs=-1)
    
    # Time Series Split for CV
    tscv = TimeSeriesSplit(n_splits=3)
    
    random_search = RandomizedSearchCV(
        xgb_model, 
        param_distributions=param_dist, 
        n_iter=2, 
        cv=tscv, 
        scoring='neg_root_mean_squared_error', 
        random_state=42,
        n_jobs=-1
    )
    
    random_search.fit(X_flat, y_train)
    best_params = random_search.best_params_
    logger.info(f"Best XGBoost Params: {best_params}")
    return best_params

def train_xgboost():
    loader = CropPriceDataLoader(DATA_PATH)
    
    for crop in CROPS:
        logger.info(f"=== Training XGBoost for {crop} ===")
        
        try:
            data = loader.get_crop_data(crop)
        except Exception as e:
            logger.error(f"Failed to load data for {crop}: {e}")
            continue
            
        X_train, y_train = data['train']['X'], data['train']['y']
        X_test, y_test = data['test']['X'], data['test']['y']
        scaler = data['scaler']
        
        # Hyperparameter Tuning (Once per crop)
        best_params = tune_xgboost(X_train, y_train)
        
        for seed in SEEDS:
            logger.info(f"--- Run Seed: {seed} ---")
            set_seed(seed)
            
            # Train using Best Params
            xgb_model = XGBoostPredictor(**best_params)
            xgb_model.fit(X_train, y_train)
            
            # Predict
            xgb_pred_scaled = xgb_model.predict(X_test)
            
            # Inverse Transform
            dummy_test = np.zeros((len(xgb_pred_scaled), 3))
            dummy_test[:, 0] = xgb_pred_scaled
            xgb_pred_raw = scaler.inverse_transform(dummy_test)[:, 0]
            
            # Ground Truth
            ground_truth_raw = data['test']['raw_price'][30:]
            
            # Sanity Check
            min_len = min(len(ground_truth_raw), len(xgb_pred_raw))
            ground_truth_raw = ground_truth_raw[:min_len]
            xgb_pred_raw = xgb_pred_raw[:min_len]
            
            # Evaluate
            metrics = xgb_model.evaluate(ground_truth_raw, xgb_pred_raw)
            logger.info(f"XGBoost Seed {seed} Results: {metrics}")
            
            for k, v in metrics.items():
                tracker.log_metric(f"{crop}_Experiment", "XGBoost", k, v, run_id=seed)
                
            # Save Model (First Seed)
            if seed == SEEDS[0]:
                # Save the internal XGBoost model
                model_path = os.path.join(MODEL_DIR, f'{crop}_xgboost.json')
                xgb_model.model.save_model(model_path)
                logger.info(f"Saved model to {model_path}")
                
                # Save Feature Importance (Simulated plot or valid text output)
                fi = xgb_model.model.feature_importances_
                logger.info(f"Feature Importances Head: {fi[:10]}")

if __name__ == "__main__":
    train_xgboost()
