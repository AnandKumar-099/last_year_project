import sys
import os
import joblib
import pandas as pd
from sklearn.model_selection import StratifiedKFold
from imblearn.over_sampling import SMOTE

# Add parent directory to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from utils import set_seed, get_logger, ExperimentLogger
from risk_prediction.data_loader import RiskDataLoader
from risk_prediction.models import RandomForestModel

# Config
SEEDS = [42, 101, 202, 303, 404]
DATA_PATH = os.path.join(os.path.dirname(__file__), '../data/contract_risk_data.csv')
RESULTS_DIR = os.path.join(os.path.dirname(__file__), '../results/risk_prediction')

os.makedirs(RESULTS_DIR, exist_ok=True)

logger = get_logger('train_rf_risk', log_dir=RESULTS_DIR)
tracker = ExperimentLogger('metrics_log.csv', results_dir=RESULTS_DIR)

def train_rf():
    loader = RiskDataLoader(DATA_PATH)
    logger.info("Loading data...")
    X, y, _ = loader.load_and_process(apply_smote=False)
    
    for seed in SEEDS:
        logger.info(f"=== Seed {seed} ===")
        set_seed(seed)
        
        skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)
        fold_metrics = []
        
        # Proposed Model: Random Forest
        model = RandomForestModel(n_estimators=200, max_depth=15)
        
        for fold, (train_idx, test_idx) in enumerate(skf.split(X, y)):
            X_train, X_test = X[train_idx], X[test_idx]
            y_train, y_test = y[train_idx], y[test_idx]
            
            # SMOTE on Train
            smote = SMOTE(random_state=seed)
            X_train_res, y_train_res = smote.fit_resample(X_train, y_train)
            
            model.fit(X_train_res, y_train_res)
            
            y_pred = model.predict(X_test)
            y_prob = model.predict_proba(X_test)
            
            metrics = model.evaluate(y_test, y_pred, y_prob)
            fold_metrics.append(metrics)
        
        # Average
        avg_metrics = {}
        for key in fold_metrics[0].keys():
            if key == 'Confusion_Matrix': continue
            values = [m[key] for m in fold_metrics]
            avg_metrics[key] = sum(values) / len(values)
            
        logger.info(f"RandomForest Avg: {avg_metrics}")
        for k, v in avg_metrics.items():
            tracker.log_metric("Risk_CV", "RandomForest", k, v, run_id=seed)

if __name__ == "__main__":
    train_rf()
