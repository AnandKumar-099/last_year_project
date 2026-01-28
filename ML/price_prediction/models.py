import numpy as np
import pandas as pd
from statsmodels.tsa.arima.model import ARIMA
from sklearn.metrics import mean_squared_error, mean_absolute_error, mean_absolute_percentage_error
import xgboost as xgb
import tensorflow as tf
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import LSTM, Dense
from tensorflow.keras.optimizers import Adam
import sys
import os

# Add parent directory to path to allow importing utils
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from utils import set_seed

class PricePredictor:
    def fit(self, X_train, y_train):
        raise NotImplementedError
    
    def predict(self, X_test):
        raise NotImplementedError
    
    def evaluate(self, y_true, y_pred):
        rmse = np.sqrt(mean_squared_error(y_true, y_pred))
        mae = mean_absolute_error(y_true, y_pred)
        mape = mean_absolute_percentage_error(y_true, y_pred)
        return {'RMSE': rmse, 'MAE': mae, 'MAPE': mape}

class ArimaModel(PricePredictor):
    def __init__(self, order=(5, 1, 0)):
        self.order = order
        self.model = None
        self.history = None

    def fit(self, train_data, **kwargs):
        # ARIMA takes 1D series
        self.history = [x for x in train_data]

    def predict(self, test_length, **kwargs):
        predictions = []
        # Simple static forecast for comparison or blind forecast
        # To be consistent with "rolling", we'd need ground truth for updates.
        # Here we just forecast horizon.
        try:
            model = ARIMA(self.history, order=self.order)
            model_fit = model.fit()
            predictions = model_fit.forecast(steps=test_length)
        except:
             predictions = np.zeros(test_length)
        return np.array(predictions)
    
    def rolling_forecast(self, test_data):
        predictions = []
        history = list(self.history)
        # Suppress massive warnings from statsmodels
        import warnings
        warnings.filterwarnings("ignore")
        
        for t in range(len(test_data)):
            try:
                model = ARIMA(history, order=self.order)
                model_fit = model.fit()
                yhat = model_fit.forecast()[0]
                predictions.append(yhat)
                history.append(test_data[t])
            except:
                predictions.append(history[-1] if history else 0)
        return np.array(predictions)

class LSTMPredictor(PricePredictor):
    def __init__(self, input_dim=3, hidden_dim=50, learning_rate=0.001, epochs=20, batch_size=32):
        self.input_dim = input_dim
        self.hidden_dim = hidden_dim
        self.learning_rate = learning_rate
        self.epochs = epochs
        self.batch_size = batch_size
        self.model = None
        
    def _build_model(self, seq_length):
        model = Sequential()
        model.add(LSTM(self.hidden_dim, activation='relu', input_shape=(seq_length, self.input_dim)))
        model.add(Dense(1))
        model.compile(optimizer=Adam(learning_rate=self.learning_rate), loss='mse')
        return model

    def fit(self, X_train, y_train):
        if len(X_train) == 0:
            return
        
        # X_train shape: (samples, seq_len, features)
        seq_length = X_train.shape[1]
        
        # Reset graph/session to avoid clutter in loop
        tf.keras.backend.clear_session()
        
        self.model = self._build_model(seq_length)
        self.model.fit(X_train, y_train, epochs=self.epochs, batch_size=self.batch_size, verbose=0)
                
    def predict(self, X_test):
        if self.model is None:
            return np.zeros(len(X_test))
        return self.model.predict(X_test, verbose=0).flatten()

class XGBoostPredictor(PricePredictor):
    def __init__(self, n_estimators=100, learning_rate=0.1, max_depth=5, **kwargs):
        self.model = xgb.XGBRegressor(
            n_estimators=n_estimators,
            learning_rate=learning_rate,
            max_depth=max_depth,
            objective='reg:squarederror',
            **kwargs
        )
        
    def fit(self, X_train, y_train):
        # Flatten: (N, T, D) -> (N, T*D)
        nsamples, nx, ny = X_train.shape
        X_train_flat = X_train.reshape((nsamples, nx*ny))
        self.model.fit(X_train_flat, y_train)
        
    def predict(self, X_test):
        nsamples, nx, ny = X_test.shape
        X_test_flat = X_test.reshape((nsamples, nx*ny))
        return self.model.predict(X_test_flat)
    
    def get_feature_importance(self):
        return self.model.feature_importances_
