import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, roc_auc_score, confusion_matrix
import xgboost as xgb

class RiskModel:
    def fit(self, X_train, y_train):
        raise NotImplementedError
    
    def predict(self, X_test):
        raise NotImplementedError
        
    def predict_proba(self, X_test):
        raise NotImplementedError
    
    def evaluate(self, y_true, y_pred, y_prob):
        return {
            'Accuracy': accuracy_score(y_true, y_pred),
            'Precision': precision_score(y_true, y_pred),
            'Recall': recall_score(y_true, y_pred),
            'F1': f1_score(y_true, y_pred),
            'ROC_AUC': roc_auc_score(y_true, y_prob) if y_prob is not None else 0.5,
            'Confusion_Matrix': confusion_matrix(y_true, y_pred).tolist()
        }

class LogisticRegressionModel(RiskModel):
    def __init__(self, **kwargs):
        self.model = LogisticRegression(class_weight='balanced', max_iter=1000, **kwargs)
        
    def fit(self, X_train, y_train):
        self.model.fit(X_train, y_train)
        
    def predict(self, X_test):
        return self.model.predict(X_test)
    
    def predict_proba(self, X_test):
        return self.model.predict_proba(X_test)[:, 1]

class RandomForestModel(RiskModel):
    def __init__(self, n_estimators=100, max_depth=10, **kwargs):
        self.model = RandomForestClassifier(n_estimators=n_estimators, max_depth=max_depth, random_state=42, **kwargs)
        
    def fit(self, X_train, y_train):
        self.model.fit(X_train, y_train)
        
    def predict(self, X_test):
        return self.model.predict(X_test)
        
    def predict_proba(self, X_test):
        return self.model.predict_proba(X_test)[:, 1]

class XGBoostRiskModel(RiskModel):
    def __init__(self, n_estimators=100, learning_rate=0.1, max_depth=5, **kwargs):
        self.model = xgb.XGBClassifier(
            n_estimators=n_estimators,
            learning_rate=learning_rate,
            max_depth=max_depth,
            use_label_encoder=False,
            eval_metric='logloss',
            **kwargs
        )
        
    def fit(self, X_train, y_train):
        self.model.fit(X_train, y_train)
        
    def predict(self, X_test):
        return self.model.predict(X_test)
        
    def predict_proba(self, X_test):
        return self.model.predict_proba(X_test)[:, 1]
    
    def get_feature_importance(self):
        return self.model.feature_importances_
