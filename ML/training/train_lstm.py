import sys
import os
import numpy as np
import pandas as pd
import joblib

# Add parent directory to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from utils import set_seed, get_logger, ExperimentLogger
from price_prediction.data_loader import CropPriceDataLoader
from price_prediction.models import LSTMPredictor

# Configuration
CROPS = ['Rice', 'Wheat', 'Cotton', 'Maize']
SEEDS = [42, 101, 202, 303, 404]
DATA_PATH = os.path.join(os.path.dirname(__file__), '../data/crop_price_history.csv')
RESULTS_DIR = os.path.join(os.path.dirname(__file__), '../results/price_prediction')
MODEL_DIR = os.path.join(os.path.dirname(__file__), '../models/price_prediction')

os.makedirs(RESULTS_DIR, exist_ok=True)
os.makedirs(MODEL_DIR, exist_ok=True)

logger = get_logger('train_lstm', log_dir=RESULTS_DIR)
tracker = ExperimentLogger('metrics_log.csv', results_dir=RESULTS_DIR)

def train_lstm():
    loader = CropPriceDataLoader(DATA_PATH)
    
    for crop in CROPS:
        logger.info(f"=== Training LSTM for {crop} ===")
        
        try:
            data = loader.get_crop_data(crop)
        except Exception as e:
            logger.error(f"Failed to load data for {crop}: {e}")
            continue
            
        X_train, y_train = data['train']['X'], data['train']['y']
        X_test, y_test = data['test']['X'], data['test']['y']
        scaler = data['scaler']
        
        # Save Scaler (One time per crop)
        joblib.dump(scaler, os.path.join(MODEL_DIR, f'{crop}_scaler.pkl'))

        for seed in SEEDS:
            logger.info(f"--- Run Seed: {seed} ---")
            set_seed(seed)
            
            # Initialize and Train
            lstm = LSTMPredictor(epochs=50, batch_size=32) # Increased epochs for SCI quality
            lstm.fit(X_train, y_train)
            
            # Predict
            lstm_pred_scaled = lstm.predict(X_test)
            
            # Inverse Transform for Evaluation (Real Price)
            # Create dummy matrix (N, 3) to inverse transform, where dist col 0 is price
            dummy_test = np.zeros((len(lstm_pred_scaled), 3))
            dummy_test[:, 0] = lstm_pred_scaled
            lstm_pred_raw = scaler.inverse_transform(dummy_test)[:, 0]
            
            # Ground Truth (Raw)
            # Alignment: LSTM sequences consume `seq_length` (30) data points. 
            # If test set has N sequences, it corresponds to raw prices from index 30 to end of test block.
            # data['test']['raw_price'] is the raw price series corresponding to the test split.
            # X_test was created from test_features. 
            # len(X_test) = len(test_features) - seq_length
            # So targets y_test correspond to indices [seq_length:] of test_features
            ground_truth_raw = data['test']['raw_price'][30:]
            
            # Sanity Check
            if len(ground_truth_raw) != len(lstm_pred_raw):
                logger.warning(f"Shape Mismatch! GT: {len(ground_truth_raw)}, Pred: {len(lstm_pred_raw)}")
                # Truncate to match shortest (should generally match if logic is correct)
                min_len = min(len(ground_truth_raw), len(lstm_pred_raw))
                ground_truth_raw = ground_truth_raw[:min_len]
                lstm_pred_raw = lstm_pred_raw[:min_len]

            # Evaluate
            metrics = lstm.evaluate(ground_truth_raw, lstm_pred_raw)
            logger.info(f"LSTM Seed {seed} Results: {metrics}")
            
            for k, v in metrics.items():
                tracker.log_metric(f"{crop}_Experiment", "LSTM", k, v, run_id=seed)
                
            # Save Model (Only for first seed to avoid overwrite churn, or best seed?)
            # Prompt says "Multiple runs with averaged results". 
            # We save the model from the first seed as a reliable artifact for the API.
            if seed == SEEDS[0]:
                lstm.model.save(os.path.join(MODEL_DIR, f'{crop}_lstm.keras'))
                logger.info(f"Saved model to {MODEL_DIR}/{crop}_lstm.keras")

if __name__ == "__main__":
    train_lstm()
