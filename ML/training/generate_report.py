import pandas as pd
import os
import sys

# Results Dir
RESULTS_DIR = os.path.join(os.path.dirname(__file__), '../results')

def generate_sci_tables():
    # 1. Price Prediction
    price_log = os.path.join(RESULTS_DIR, 'price_prediction/metrics_log.csv')
    if os.path.exists(price_log):
        print("\n\n" + "="*40)
        print("📌 TABLE 1: Price Forecasting Performance (RMSE)")
        print("="*40)
        df = pd.read_csv(price_log)
        
        # Filter for RMSE
        rmse_df = df[df['Metric'] == 'RMSE']
        
        # Group by Model and calculate Mean +/- Std
        summary = rmse_df.groupby('Model')['Value'].agg(['mean', 'std']).reset_index()
        summary = summary.sort_values('mean')
        
        print(f"{'Model':<15} | {'RMSE (Mean ± Std)':<20} | {'Status'}")
        print("-" * 50)
        for _, row in summary.iterrows():
            print(f"{row['Model']:<15} | {row['mean']:.2f} ± {row['std']:.2f}      | ")
            
    # 2. Risk Prediction
    risk_log = os.path.join(RESULTS_DIR, 'risk_prediction/metrics_log.csv')
    if os.path.exists(risk_log):
        print("\n\n" + "="*40)
        print("📌 TABLE 2: Contract Risk Prediction (F1-Score)")
        print("="*40)
        df = pd.read_csv(risk_log)
        
        f1_df = df[df['Metric'] == 'F1']
        summary = f1_df.groupby('Model')['Value'].agg(['mean', 'std']).reset_index().sort_values('mean', ascending=False)
        
        print(f"{'Model':<20} | {'F1-Score (Mean ± Std)':<25}")
        print("-" * 55)
        for _, row in summary.iterrows():
            print(f"{row['Model']:<20} | {row['mean']:.4f} ± {row['std']:.4f}")

    # 3. Recommendation
    rec_log = os.path.join(RESULTS_DIR, 'recommendation/metrics_log.csv')
    if os.path.exists(rec_log):
        print("\n\n" + "="*40)
        print("📌 TABLE 3: Recommendation (NDCG@10)")
        print("="*40)
        df = pd.read_csv(rec_log)
        
        ndcg_df = df[df['Metric'] == 'NDCG@10']
        if not ndcg_df.empty:
            summary = ndcg_df.groupby('Model')['Value'].agg(['mean', 'std']).reset_index().sort_values('mean', ascending=False)
            print(f"{'Model':<15} | {'NDCG@10':<20}")
            print("-" * 40)
            for _, row in summary.iterrows():
                print(f"{row['Model']:<15} | {row['mean']:.4f} ± {row['std']:.4f}")

if __name__ == "__main__":
    generate_sci_tables()
