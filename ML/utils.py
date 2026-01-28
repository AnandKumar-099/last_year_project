import os
import random
import numpy as np
import logging
import json
import pandas as pd
from datetime import datetime

# Try importing deep learning libraries for seeding, but handle if not installed
try:
    import tensorflow as tf
except ImportError:
    tf = None

try:
    import torch
except ImportError:
    torch = None

def set_seed(seed=42):
    """
    Sets the random seed for reproducibility across all libraries.
    """
    random.seed(seed)
    np.random.seed(seed)
    os.environ['PYTHONHASHSEED'] = str(seed)
    
    if tf:
        tf.random.set_seed(seed)
        # Force TensorFlow to use deterministic ops if possible
        os.environ['TF_DETERMINISTIC_OPS'] = '1'
        
    if torch:
        torch.manual_seed(seed)
        torch.cuda.manual_seed(seed)
        torch.cuda.manual_seed_all(seed)
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False
        
    print(f"Random seed set to {seed}")

def get_logger(name, log_dir='ML/logs'):
    """
    Creates a standardized logger.
    """
    os.makedirs(log_dir, exist_ok=True)
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    
    if not logger.handlers:
        # File Handler
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        fh = logging.FileHandler(f"{log_dir}/{name}_{timestamp}.log")
        fh.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
        logger.addHandler(fh)
        
        # Console Handler
        ch = logging.StreamHandler()
        ch.setFormatter(logging.Formatter('%(message)s'))
        logger.addHandler(ch)
        
    return logger

class ExperimentLogger:
    """
    Logs experiment results to a CSV file for comparative analysis.
    """
    def __init__(self, filename, results_dir='ML/results'):
        self.results_dir = results_dir
        os.makedirs(self.results_dir, exist_ok=True)
        self.filepath = os.path.join(self.results_dir, filename)
        
    def log_metric(self, experiment_name, model_name, metric_name, value, run_id=0):
        """
        Logs a single metric row.
        """
        record = {
            'Timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'Experiment': experiment_name,
            'Model': model_name,
            'RunID': run_id,
            'Metric': metric_name,
            'Value': value
        }
        
        df = pd.DataFrame([record])
        
        # Append to CSV
        if not os.path.exists(self.filepath):
            df.to_csv(self.filepath, index=False)
        else:
            df.to_csv(self.filepath, mode='a', header=False, index=False)
            
    def save_plot(self, fig, plot_name):
        """
        Saves a matplotlib figure.
        """
        plot_path = os.path.join(self.results_dir, 'plots')
        os.makedirs(plot_path, exist_ok=True)
        save_path = os.path.join(plot_path, f"{plot_name}.png")
        fig.save(save_path, dpi=300, bbox_inches='tight')
        return save_path
