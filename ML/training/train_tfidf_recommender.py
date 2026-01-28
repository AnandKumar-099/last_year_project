import sys
import os
import joblib
import pandas as pd

# Add parent directory to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from utils import set_seed, get_logger, ExperimentLogger
from recommendation.data_loader import RecommenderDataLoader
from recommendation.models import ContentBasedRecommender

# Config
DATA_PATH = os.path.join(os.path.dirname(__file__), '../data')
RESULTS_DIR = os.path.join(os.path.dirname(__file__), '../results/recommendation')
MODEL_DIR = os.path.join(os.path.dirname(__file__), '../models/recommendation')

os.makedirs(RESULTS_DIR, exist_ok=True)
os.makedirs(MODEL_DIR, exist_ok=True)

logger = get_logger('train_tfidf', log_dir=RESULTS_DIR)

def train_tfidf():
    loader = RecommenderDataLoader(DATA_PATH)
    logger.info("Loading Content Data...")
    farmers_df, buyers_df = loader.get_content_data()
    
    # Train
    logger.info("Fitting TF-IDF on Buyers...")
    cb_model = ContentBasedRecommender()
    cb_model.fit(buyers_df, text_column='features')
    
    # Save
    # We save a dictionary containing the vectorizer, the vectors, and the dataframe for lookup
    model_artifact = {
        'vectorizer': cb_model.vectorizer,
        'buyer_vectors': cb_model.bank_vectors,
        'buyers_df': buyers_df
    }
    
    # Note: We save a separate pkl for the TF-IDF model to be used by API
    # The API currently looks for 'recommender.pkl' which contains similar structure.
    joblib.dump(model_artifact, os.path.join(MODEL_DIR, 'recommender.pkl'))
    logger.info("Saved ml/models/recommendation/recommender.pkl")
    
    # Qualitative Evaluation
    queries = [
        "Rice Guntur Price:3000",
        "Wheat Punjab Price:2000",
        "Cotton Warangal Price:5000"
    ]
    
    logger.info("Qualitative Recommendations:")
    for q in queries:
        recs = cb_model.recommend(q)
        logger.info(f"\nQuery: {q}\n{recs[['Name', 'PreferredCrop', 'Location', 'score']]}")

if __name__ == "__main__":
    train_tfidf()
