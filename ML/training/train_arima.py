import sys
import os
import joblib
import pandas as pd

# Add parent directory to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from utils import set_seed, get_logger, ExperimentLogger
from price_prediction.data_loader import CropPriceDataLoader
from price_prediction.models import ArimaModel

# Configuration
CROPS = ['Rice', 'Wheat', 'Cotton', 'Maize']
SEEDS = [42] # ARIMA is deterministic usually, but we keep structure
DATA_PATH = os.path.join(os.path.dirname(__file__), '../data/crop_price_history.csv')
RESULTS_DIR = os.path.join(os.path.dirname(__file__), '../results/price_prediction')

os.makedirs(RESULTS_DIR, exist_ok=True)

logger = get_logger('train_arima', log_dir=RESULTS_DIR)
tracker = ExperimentLogger('metrics_log.csv', results_dir=RESULTS_DIR)

def train_arima():
    loader = CropPriceDataLoader(DATA_PATH)
    
    for crop in CROPS:
        logger.info(f"=== Training ARIMA for {crop} ===")
        
        try:
            data = loader.get_crop_data(crop)
        except Exception as e:
            logger.error(f"Failed to load data for {crop}: {e}")
            continue
            
        # ARIMA uses Raw Prices (Univariate Time Series)
        train_price = data['train']['raw_price']
        test_price = data['test']['raw_price']
        
        for seed in SEEDS:
            logger.info(f"--- Run Seed: {seed} ---")
            set_seed(seed)
            
            arima = ArimaModel(order=(5,1,0))
            arima.fit(train_price)
            
            # Rolling Forecast (Simulate real-world day-by-day prediction)
            logger.info("Generating rolling forecast (this may take time)...")
            predictions = arima.rolling_forecast(test_price)
            
            # Evaluate
            metrics = arima.evaluate(test_price, predictions)
            logger.info(f"ARIMA Results: {metrics}")
            
            for k, v in metrics.items():
                tracker.log_metric(f"{crop}_Experiment", "ARIMA", k, v, run_id=seed)
                
            # No model save needed for ARIMA baseline usually as it's just for comparison paper
            # But if we wanted to serve it, we'd pickle the history.

if __name__ == "__main__":
    train_arima()
