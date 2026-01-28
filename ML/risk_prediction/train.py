import sys
import os
import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold
import joblib
import json

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from utils import set_seed, get_logger, ExperimentLogger
from risk_prediction.data_loader import RiskDataLoader
from risk_prediction.models import LogisticRegressionModel, RandomForestModel, XGBoostRiskModel

# Config
SEEDS = [42, 101, 202, 303, 404]
DATA_PATH = os.path.join(os.path.dirname(__file__), '../data/contract_risk_data.csv')
RESULTS_DIR = os.path.join(os.path.dirname(__file__), '../results/risk_prediction')
MODEL_DIR = os.path.join(os.path.dirname(__file__), '../models/risk_prediction')

os.makedirs(RESULTS_DIR, exist_ok=True)
os.makedirs(MODEL_DIR, exist_ok=True)

logger = get_logger('risk_prediction', log_dir=RESULTS_DIR)
tracker = ExperimentLogger('metrics_log.csv', results_dir=RESULTS_DIR)

def run_risk_experiments():
    loader = RiskDataLoader(DATA_PATH)
    logger.info("Loading and processing data...")
    X, y, preprocessor = loader.load_and_process()
    
    # Save Preprocessor
    joblib.dump(preprocessor, os.path.join(MODEL_DIR, 'risk_preprocessor.pkl'))
    
    models = {
        'LogisticRegression': LogisticRegressionModel(),
        'RandomForest': RandomForestModel(),
        'XGBoost': XGBoostRiskModel()
    }
    
    for seed in SEEDS:
        logger.info(f"=== Seed {seed} ===")
        set_seed(seed)
        
        skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)
        
        for name, model in models.items():
            logger.info(f"Training {name}...")
            
            fold_metrics = []
            
            for fold, (train_idx, test_idx) in enumerate(skf.split(X, y)):
                X_train, X_test = X[train_idx], X[test_idx]
                y_train, y_test = y[train_idx], y[test_idx]
                
                # Fit
                model.fit(X_train, y_train)
                
                # Predict
                y_pred = model.predict(X_test)
                y_prob = model.predict_proba(X_test)
                
                # Evaluate
                metrics = model.evaluate(y_test, y_pred, y_prob)
                fold_metrics.append(metrics)
                
            # Average Metrics
            avg_metrics = {}
            for key in fold_metrics[0].keys():
                if key == 'Confusion_Matrix':
                    continue # Skip averaging matrices directly
                values = [m[key] for m in fold_metrics]
                avg_metrics[key] = np.mean(values)
                avg_metrics[f"{key}_std"] = np.std(values)
                
            logger.info(f"{name} Avg Results: {avg_metrics}")
            
            for k, v in avg_metrics.items():
                tracker.log_metric("Risk_Prediction_CV", name, k, v, run_id=seed)
                
            # Retrain on full data and save model (only for first seed to save space)
            if seed == SEEDS[0]:
                model.fit(X, y) # Final retrain
                # Save wrapped model inner sklearn/xgb object or the wrapper? 
                # Better save the inner model for strict type compatibility or wrapper with joblib
                joblib.dump(model.model, os.path.join(MODEL_DIR, f'{name}_model.pkl'))
                
    logger.info("Risk Prediction Experiments Completed.")

if __name__ == "__main__":
    run_risk_experiments()
