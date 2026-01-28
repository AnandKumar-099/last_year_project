import sys
import os
import numpy as np
import pandas as pd
import math
import heapq
import joblib

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from utils import set_seed, get_logger, ExperimentLogger
from recommendation.data_loader import RecommenderDataLoader
from recommendation.models import NCFRecommender, ContentBasedRecommender

# Config
SEEDS = [42, 101, 202, 303, 404]
DATA_PATH = os.path.join(os.path.dirname(__file__), '../data')
RESULTS_DIR = os.path.join(os.path.dirname(__file__), '../results/recommendation')
MODEL_DIR = os.path.join(os.path.dirname(__file__), '../models/recommendation')

os.makedirs(RESULTS_DIR, exist_ok=True)
os.makedirs(MODEL_DIR, exist_ok=True)

logger = get_logger('recommendation', log_dir=RESULTS_DIR)
tracker = ExperimentLogger('metrics_log.csv', results_dir=RESULTS_DIR)

def get_hit_ratio(ranklist, gt_item):
    if gt_item in ranklist:
        return 1
    return 0

def get_ndcg(ranklist, gt_item):
    if gt_item not in ranklist:
        return 0
    return math.log(2) / math.log(ranklist.index(gt_item) + 2)

def evaluate_ncf(model, test_ratings, num_items, top_k=10):
    # test_ratings: List of (u, i) positive pairs from test set
    # For robust evaluation, we usually evaluate (u, i) against 99 negatives
    # Here, for simplicity and speed in this script, we will rank 'i' against ALL items or a random sample
    # Let's do random sample of 99 negatives for each test item (classic NCF paper protocol)
    
    hits = []
    ndcgs = []
    
    # Extract unique users from test
    # test_ratings is (X_test, y_test). We only care about y_test=1 (Positives)
    X_test, y_test = test_ratings
    
    pos_indices = np.where(y_test == 1)[0]
    
    for idx in pos_indices:
        u = int(X_test[idx][0])
        gt_item = int(X_test[idx][1])
        
        # 99 Negatives
        items_to_eval = [gt_item]
        while len(items_to_eval) < 100:
            neg_item = np.random.randint(0, num_items)
            if neg_item != gt_item:
                items_to_eval.append(neg_item)
                
        # Predict
        users_arr = np.array([u] * 100)
        items_arr = np.array(items_to_eval)
        
        predictions = model.predict(users_arr, items_arr)
        
        # Rank
        map_item_score = dict(zip(items_to_eval, predictions))
        ranklist = heapq.nlargest(top_k, map_item_score, key=map_item_score.get)
        
        hits.append(get_hit_ratio(ranklist, gt_item))
        ndcgs.append(get_ndcg(ranklist, gt_item))
        
    return np.mean(hits), np.mean(ndcgs)

def run_recommender_experiments():
    loader = RecommenderDataLoader(DATA_PATH)
    
    # --- Content Based ---
    logger.info("Training Content-Based Recommender...")
    farmers_df, buyers_df = loader.get_content_data()
    cb_model = ContentBasedRecommender()
    cb_model.fit(buyers_df)
    
    # Save CB Model
    joblib.dump(cb_model, os.path.join(MODEL_DIR, 'content_based_model.pkl'))
    
    # Qualitative Test
    sample_crop = "Rice"
    sample_query = f"{sample_crop} Guntur Price:3000"
    recs = cb_model.recommend(sample_query)
    logger.info(f"Sample Content-Based Recs for '{sample_query}':\n{recs[['Name', 'PreferredCrop', 'Location']]}")
    
    # --- NCF Collaborative Filtering ---
    logger.info("Starting NCF Experiments...")
    
    ncf_data = loader.get_interaction_data()
    num_users = ncf_data['num_users']
    num_items = ncf_data['num_items']
    
    for seed in SEEDS:
        logger.info(f"--- Seed {seed} ---")
        set_seed(seed)
        
        ncf = NCFRecommender(num_users, num_items)
        
        X_train, y_train = ncf_data['train']
        
        # Split fit (u, i)
        ncf.fit(X_train[:, 0], X_train[:, 1], y_train, epochs=5)
        
        # Evaluate
        hr, ndcg = evaluate_ncf(ncf, ncf_data['test'], num_items, top_k=10)
        
        logger.info(f"NCF Seed {seed}: HR@10={hr:.4f}, NDCG@10={ndcg:.4f}")
        tracker.log_metric("Recommendation", "NCF", "HR@10", hr, run_id=seed)
        tracker.log_metric("Recommendation", "NCF", "NDCG@10", ndcg, run_id=seed)
        
        if seed == SEEDS[0]:
            ncf.model.save(os.path.join(MODEL_DIR, 'ncf_model.keras'))
            # Save Encoders
            joblib.dump(ncf_data['encoders'], os.path.join(MODEL_DIR, 'ncf_encoders.pkl'))

if __name__ == "__main__":
    run_recommender_experiments()
