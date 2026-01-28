import pandas as pd
import numpy as np
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.compose import ColumnTransformer
from imblearn.over_sampling import SMOTE
import os

class RiskDataLoader:
    def __init__(self, file_path):
        self.file_path = file_path
        self.preprocessor = None
        
    def load_and_process(self, apply_smote=False):
        if not os.path.exists(self.file_path):
            raise FileNotFoundError(f"File not found: {self.file_path}")
            
        df = pd.read_csv(self.file_path)
        
        # Features and Target
        # Crop is categorical. Others are numeric.
        X = df[['Crop', 'Quantity', 'Amount', 'PastDefaults', 'WeatherRiskIndex', 'FarmerReliability']]
        y = df['ContractBreach']
        
        numeric_features = ['Quantity', 'Amount', 'PastDefaults', 'WeatherRiskIndex', 'FarmerReliability']
        categorical_features = ['Crop']
        
        # Build Preprocessor
        self.preprocessor = ColumnTransformer(
            transformers=[
                ('num', StandardScaler(), numeric_features),
                ('cat', OneHotEncoder(handle_unknown='ignore', sparse_output=False), categorical_features) # sparse_output=False for easier DF handling
            ])
            
        X_processed = self.preprocessor.fit_transform(X)
        
        if apply_smote:
             # Handle Imbalance with SMOTE (Only use this if you are sure you want to SMOTE the whole set, generally discouraged for Eval)
            smote = SMOTE(random_state=42)
            X_processed, y = smote.fit_resample(X_processed, y)
            
        return X_processed, y, self.preprocessor
