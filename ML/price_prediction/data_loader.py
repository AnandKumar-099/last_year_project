import pandas as pd
import numpy as np
from sklearn.preprocessing import MinMaxScaler
import os

class CropPriceDataLoader:
    def __init__(self, file_path, seq_length=30):
        self.file_path = file_path
        self.seq_length = seq_length
        self.scalers = {}
        self.data_cache = None
        
    def load_data(self):
        if self.data_cache is None:
            if not os.path.exists(self.file_path):
                raise FileNotFoundError(f"File not found: {self.file_path}")
            self.data_cache = pd.read_csv(self.file_path)
            self.data_cache['Date'] = pd.to_datetime(self.data_cache['Date'])
        return self.data_cache

    def get_crop_data(self, crop_name, split_ratio=0.8):
        """
        Returns processed data for a specific crop.
        Returns:
            train_data (dict): {'X': ..., 'y': ..., 'raw': ...}
            test_data (dict): {'X': ..., 'y': ..., 'raw': ...}
            scaler (MinMaxScaler): Fits on training data.
        """
        df = self.load_data()
        df_crop = df[df['Crop'] == crop_name].sort_values('Date')
        
        if df_crop.empty:
            raise ValueError(f"No data found for crop: {crop_name}")
            
        # Features: Price is the target and the input (univariate for simplicity baseline, multivariate possible)
        # Using Price, Rainfall, Temperature as features
        features = df_crop[['Price', 'Rainfall', 'Temperature']].values
        target = df_crop[['Price']].values
        
        # Split Data
        split_idx = int(len(features) * split_ratio)
        train_features = features[:split_idx]
        test_features = features[split_idx:]
        
        # Scale Data (Fit on Train, Transform Test)
        scaler = MinMaxScaler()
        train_scaled = scaler.fit_transform(train_features)
        test_scaled = scaler.transform(test_features)
        
        self.scalers[crop_name] = scaler
        
        # Create Sequences for LSTM/Supervised Learning
        X_train, y_train = self._create_sequences(train_scaled)
        X_test, y_test = self._create_sequences(test_scaled)
        
        # For ARIMA/XGBoost (often just need 2D X and 1D y, or time series)
        # We supply the tabular/sequence data. 
        # Note: ARIMA usually fits on the raw series. 
        # We will return raw series for ARIMA usage.
        
        train_raw_price = train_features[:, 0]
        test_raw_price = test_features[:, 0]
        
        return {
            'train': {
                'X': X_train, 'y': y_train, 
                'features_scaled': train_scaled,
                'raw_price': train_raw_price
            },
            'test': {
                'X': X_test, 'y': y_test, 
                'features_scaled': test_scaled,
                'raw_price': test_raw_price
            },
            'scaler': scaler
        }

    def _create_sequences(self, data):
        X, y = [], []
        for i in range(len(data) - self.seq_length):
            X.append(data[i:i+self.seq_length])
            y.append(data[i+self.seq_length, 0]) # Predict Price
        return np.array(X), np.array(y)
