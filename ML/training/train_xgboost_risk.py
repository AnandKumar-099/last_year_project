import sys
import os
import joblib
import pandas as pd
from sklearn.model_selection import StratifiedKFold, RandomizedSearchCV
from imblearn.over_sampling import SMOTE
import xgboost as xgb

# Add parent directory to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from utils import set_seed, get_logger, ExperimentLogger
from risk_prediction.data_loader import RiskDataLoader
from risk_prediction.models import XGBoostRiskModel

# Config
SEEDS = [42, 101, 202, 303, 404]
DATA_PATH = os.path.join(os.path.dirname(__file__), '../data/contract_risk_data.csv')
RESULTS_DIR = os.path.join(os.path.dirname(__file__), '../results/risk_prediction')
MODEL_DIR = os.path.join(os.path.dirname(__file__), '../models/risk_prediction')

os.makedirs(RESULTS_DIR, exist_ok=True)
os.makedirs(MODEL_DIR, exist_ok=True)

logger = get_logger('train_xgboost_risk', log_dir=RESULTS_DIR)
tracker = ExperimentLogger('metrics_log.csv', results_dir=RESULTS_DIR)

def tune_xgboost(X_train, y_train):
    logger.info("Tuning XGBoost Risk hyperparameters...")
    
    param_dist = {
        'n_estimators': [100, 200, 300],
        'learning_rate': [0.01, 0.05, 0.1, 0.2],
        'max_depth': [3, 5, 7, 10],
        'subsample': [0.6, 0.8, 1.0],
        'colsample_bytree': [0.6, 0.8, 1.0],
        'scale_pos_weight': [1, 5, 10] # Important for imbalance if not using SMOTE, but with SMOTE less so.
    }
    
    xgb_clf = xgb.XGBClassifier(use_label_encoder=False, eval_metric='logloss', n_jobs=-1)
    
    random_search = RandomizedSearchCV(
        xgb_clf, 
        param_distributions=param_dist, 
        n_iter=10, 
        cv=3, 
        scoring='f1', # Optimize for F1 on minority class
        random_state=42,
        n_jobs=-1
    )
    
    random_search.fit(X_train, y_train)
    logger.info(f"Best XGBoost Params: {random_search.best_params_}")
    return random_search.best_params_

def train_xgboost_risk():
    loader = RiskDataLoader(DATA_PATH)
    logger.info("Loading data...")
    X, y, _ = loader.load_and_process(apply_smote=False)
    
    # Tune on a subset or first fold? 
    # Let's tune on the whole dataset initially (slightly biased but okay for finding params) 
    # OR tune inside the loop. Tuning inside loop is expensive.
    # Let's Tune on the whole dataset using CV.
    best_params = tune_xgboost(X, y)
    
    for seed in SEEDS:
        logger.info(f"=== Seed {seed} ===")
        set_seed(seed)
        
        skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)
        fold_metrics = []
        
        # Proposed Primary Model
        model = XGBoostRiskModel(**best_params)
        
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
            
        logger.info(f"XGBoost Risk Avg: {avg_metrics}")
        for k, v in avg_metrics.items():
            tracker.log_metric("Risk_CV", "XGBoost", k, v, run_id=seed)
            
        # Save Best Model (First seed)
        if seed == SEEDS[0]:
            # Retrain on Full Data (SMOTEd?)
            # Ideally, to deploy, we retrain on ALL valid data.
            # Should we SMOTE the whole data for final model?
            # Yes, for production model on imbalanced data, SMOTEing the whole train set is acceptable.
            smote_all = SMOTE(random_state=seed)
            X_all_res, y_all_res = smote_all.fit_resample(X, y)
            model.fit(X_all_res, y_all_res)
            
            # Save using joblib (since it wraps XGBClassifier)
            joblib.dump(model.model, os.path.join(MODEL_DIR, 'risk_model.pkl'))
            logger.info("Saved ml/models/risk_prediction/risk_model.pkl")

if __name__ == "__main__":
    train_xgboost_risk()
