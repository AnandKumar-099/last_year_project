import sys
import os
import argparse
import itertools
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.model_selection import RandomizedSearchCV, TimeSeriesSplit
import xgboost as xgb
import joblib

# Add parent directory to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from utils import set_seed, get_logger, ExperimentLogger
from price_prediction.data_loader import CropPriceDataLoader
from price_prediction.models import ArimaModel, LSTMPredictor, XGBoostPredictor

# Configuration
CROPS = ['Rice', 'Wheat', 'Cotton', 'Maize']
SEEDS = [42, 101, 202, 303, 404]
DATA_PATH = os.path.join(os.path.dirname(__file__), '../data/crop_price_history.csv')
RESULTS_DIR = os.path.join(os.path.dirname(__file__), '../results/price_prediction')
MODEL_DIR = os.path.join(os.path.dirname(__file__), '../models/price_prediction')

os.makedirs(RESULTS_DIR, exist_ok=True)
os.makedirs(MODEL_DIR, exist_ok=True)

logger = get_logger('price_prediction', log_dir=RESULTS_DIR)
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
        'n_estimators': [100, 200, 300],
        'learning_rate': [0.01, 0.05, 0.1],
        'max_depth': [3, 5, 7],
        'subsample': [0.7, 0.8, 1.0],
        'colsample_bytree': [0.7, 0.8, 1.0]
    }
    
    xgb_model = xgb.XGBRegressor(objective='reg:squarederror')
    
    # Time Series Split for CV
    tscv = TimeSeriesSplit(n_splits=3)
    
    random_search = RandomizedSearchCV(
        xgb_model, 
        param_distributions=param_dist, 
        n_iter=10, 
        cv=tscv, 
        scoring='neg_root_mean_squared_error', 
        random_state=42,
        n_jobs=-1
    )
    
    random_search.fit(X_flat, y_train)
    best_params = random_search.best_params_
    logger.info(f"Best XGBoost Params: {best_params}")
    return best_params

def run_experiments():
    loader = CropPriceDataLoader(DATA_PATH)
    
    for crop in CROPS:
        logger.info(f"=== Starting Experiments for {crop} ===")
        
        try:
            data = loader.get_crop_data(crop)
        except Exception as e:
            logger.error(f"Failed to load data for {crop}: {e}")
            continue
            
        X_train, y_train = data['train']['X'], data['train']['y']
        X_test, y_test = data['test']['X'], data['test']['y']
        
        # Save Scaler per crop
        joblib.dump(data['scaler'], os.path.join(MODEL_DIR, f'{crop}_scaler.pkl'))

        # Tune XGBoost once per crop (or use fixed robust params to save time, but prompt asked for tuning)
        # To be rigorous, we should tune on a validation set. 
        # Here we tune on X_train using CV.
        xgb_best_params = tune_xgboost(X_train, y_train)

        for seed in SEEDS:
            logger.info(f"--- Run Seed: {seed} ---")
            set_seed(seed)
            
            # 1. ARIMA
            # Note: ARIMA uses raw price history, not scaled sequences usually
            # But for fair comparison if we target the 'y' which is scaled?
            # Actually, standard ARIMA predicts raw. 
            # Our y_test is Scaled. We should inverse transform for final reporting.
            # For simplicity in this script, we will train/eval on Scaled, 
            # then Inverse Transform metrics for the final Report? 
            # Or just use Scaled RMSE? The prompt asks for RMSE. Real world units are better.
            # Let's EVALUATE on Raw Prices.
            
            # --- ARIMA ---
            # Train on raw train price dict
            arima_train = data['train']['raw_price']
            arima_test = data['test']['raw_price']
            
            arima = ArimaModel()
            arima.fit(arima_train)
            arima_pred = arima.rolling_forecast(arima_test) # Rolling is slow but requested robust
            
            # Evaluate ARIMA (Raw)
            metrics_arima = arima.evaluate(arima_test, arima_pred)
            logger.info(f"ARIMA Results: {metrics_arima}")
            for k, v in metrics_arima.items():
                tracker.log_metric(f"{crop}_Experiment", "ARIMA", k, v, run_id=seed)

            # --- LSTM ---
            lstm = LSTMPredictor()
            lstm.fit(X_train, y_train)
            lstm_pred_scaled = lstm.predict(X_test)
            
            # Inverse Transform
            # y_test is scaled feature 0. 
            # We need to inverse transform (N, 3) where price is col 0.
            dummy_test = np.zeros((len(lstm_pred_scaled), 3))
            dummy_test[:, 0] = lstm_pred_scaled
            lstm_pred_raw = data['scaler'].inverse_transform(dummy_test)[:, 0]
            
            # Evaluate LSTM (Raw)
            # Alignment: LSTM predicts starting from index seq_len
            ground_truth_lstm = data['test']['raw_price'][30:] 
            metrics_lstm = lstm.evaluate(ground_truth_lstm, lstm_pred_raw)
            logger.info(f"LSTM Results: {metrics_lstm}")
            for k, v in metrics_lstm.items():
                tracker.log_metric(f"{crop}_Experiment", "LSTM", k, v, run_id=seed)
                
            if seed == SEEDS[0]:
                lstm.model.save(os.path.join(MODEL_DIR, f'{crop}_lstm.keras'))

            # --- XGBoost ---
            xgb_model = XGBoostPredictor(**xgb_best_params)
            xgb_model.fit(X_train, y_train)
            xgb_pred_scaled = xgb_model.predict(X_test)
            
            # Inverse Transform
            dummy_test_xgb = np.zeros((len(xgb_pred_scaled), 3))
            dummy_test_xgb[:, 0] = xgb_pred_scaled
            xgb_pred_raw = data['scaler'].inverse_transform(dummy_test_xgb)[:, 0]
            
            # Evaluate XGBoost (Raw)
            ground_truth_xgb = data['test']['raw_price'][30:]
            metrics_xgb = xgb_model.evaluate(ground_truth_xgb, xgb_pred_raw)
            logger.info(f"XGBoost Results: {metrics_xgb}")
            for k, v in metrics_xgb.items():
                tracker.log_metric(f"{crop}_Experiment", "XGBoost", k, v, run_id=seed)
            
            if seed == SEEDS[0]:
                # Save Feature Importance Plot
                importances = xgb_model.get_feature_importance()
                # Features were flattened: (Seq_len * 3)
                # It's hard to interpret flattened features directly without aggregation.
                # We'll just save the raw model.
                xgb_model.model.save_model(os.path.join(MODEL_DIR, f'{crop}_xgboost.json'))

    logger.info("All experiments completed.")

if __name__ == "__main__":
    run_experiments()
