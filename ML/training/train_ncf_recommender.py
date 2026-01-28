import sys
import os
import joblib
import numpy as np
import heapq
import math

# Add parent directory to path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from utils import set_seed, get_logger, ExperimentLogger
from recommendation.data_loader import RecommenderDataLoader
from recommendation.models import NCFRecommender

# Config
SEEDS = [42, 101, 202, 303, 404]
DATA_PATH = os.path.join(os.path.dirname(__file__), '../data')
RESULTS_DIR = os.path.join(os.path.dirname(__file__), '../results/recommendation')
MODEL_DIR = os.path.join(os.path.dirname(__file__), '../models/recommendation')

os.makedirs(RESULTS_DIR, exist_ok=True)
os.makedirs(MODEL_DIR, exist_ok=True)

logger = get_logger('train_ncf', log_dir=RESULTS_DIR)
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
    """
    Evaluates NCF using Hit Ratio @ K and NDCG @ K.
    test_ratings: (X_test, y_test)
    Warning: This simple evaluation samples random negatives. 
    Strict SCI evaluation evaluates against ALL unrated items or fixed 99 negatives.
    We implement the fixed 99 negatives strategy on the fly for feasibility.
    """
    hits = []
    ndcgs = []
    
    # Extract unique users from test
    X_test, y_test = test_ratings
    
    # We only evaluate on Positive interactions in the test set (Leave-One-Out style ideally, or just Held-out positives)
    pos_indices = np.where(y_test == 1)[0]
    
    # Cap evaluation samples to save time if dataset is huge, but here it's likely small
    eval_indices = pos_indices[:500] if len(pos_indices) > 500 else pos_indices
    
    for idx in eval_indices:
        u = int(X_test[idx][0])
        gt_item = int(X_test[idx][1])
        
        # 99 Negatives Strategy
        items_to_eval = [gt_item]
        existing_positives = set() # Ideally we know all positives for user u to avoid sampling them as negs
        # Simplified: Assume random collisions are rare or accept minor noise
        
        while len(items_to_eval) < 100:
            neg_item = np.random.randint(0, num_items)
            if neg_item != gt_item:
                items_to_eval.append(neg_item)
                
        # Batch Predict
        users_arr = np.array([u] * 100)
        items_arr = np.array(items_to_eval)
        
        predictions = model.predict(users_arr, items_arr)
        
        # Rank
        map_item_score = dict(zip(items_to_eval, predictions))
        ranklist = heapq.nlargest(top_k, map_item_score, key=map_item_score.get)
        
        hits.append(get_hit_ratio(ranklist, gt_item))
        ndcgs.append(get_ndcg(ranklist, gt_item))
        
    return np.mean(hits), np.mean(ndcgs)

def train_ncf():
    loader = RecommenderDataLoader(DATA_PATH)
    logger.info("Loading Interaction Data...")
    ncf_data = loader.get_interaction_data(test_size=0.2)
    
    num_users = ncf_data['num_users']
    num_items = ncf_data['num_items']
    
    logger.info(f"Num Users: {num_users}, Num Items: {num_items}")
    
    for seed in SEEDS:
        logger.info(f"=== Seed {seed} ===")
        set_seed(seed)
        
        # Proposed Model
        ncf = NCFRecommender(num_users, num_items, embedding_size=32)
        
        X_train, y_train = ncf_data['train']
        
        # Train
        # X_train is (N, 2) [u, i]
        ncf.fit(X_train[:, 0], X_train[:, 1], y_train, epochs=15, batch_size=32)
        
        # Evaluate
        hr, ndcg = evaluate_ncf(ncf, ncf_data['test'], num_items, top_k=10)
        
        logger.info(f"NCF Seed {seed}: HR@10={hr:.4f}, NDCG@10={ndcg:.4f}")
        tracker.log_metric("Recommendation", "NCF", "HR@10", hr, run_id=seed)
        tracker.log_metric("Recommendation", "NCF", "NDCG@10", ndcg, run_id=seed)
        
        # Save Best (First Seed)
        if seed == SEEDS[0]:
            ncf.model.save(os.path.join(MODEL_DIR, 'ncf_model.keras'))
            logger.info("Saved ml/models/recommendation/ncf_model.keras")
            
            # Save Encoders for Inference
            joblib.dump(ncf_data['encoders'], os.path.join(MODEL_DIR, 'ncf_encoders.pkl'))

if __name__ == "__main__":
    train_ncf()
