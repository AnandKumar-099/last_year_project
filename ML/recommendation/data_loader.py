import pandas as pd
import numpy as np
import os
from sklearn.preprocessing import LabelEncoder
from sklearn.model_selection import train_test_split

class RecommenderDataLoader:
    def __init__(self, data_dir='ML/data'):
        self.data_dir = data_dir
        self.farmers = None
        self.buyers = None
        self.contracts = None
        self.farmer_encoder = LabelEncoder()
        self.buyer_encoder = LabelEncoder()
        
    def load_data(self):
        self.farmers = pd.read_csv(os.path.join(self.data_dir, 'farmers.csv'))
        self.buyers = pd.read_csv(os.path.join(self.data_dir, 'buyers.csv'))
        self.contracts = pd.read_csv(os.path.join(self.data_dir, 'contract_risk_data.csv'))
        
    def get_interaction_data(self, test_size=0.2):
        """
        Prepares data for Collaborative Filtering (NCF).
        Returns:
            train_X, train_y, test_X, test_y, num_farmers, num_buyers, encoders
        """
        if self.contracts is None:
            self.load_data()
            
        # Positive Interactions: ContractBreach == 0 (Successful)
        successful_contracts = self.contracts[self.contracts['ContractBreach'] == 0].copy()
        
        # Encoding User/Item IDs
        # We need to include ALL farmers and buyers in encoding, even if they have no contracts yet, for coverage
        all_farmers = pd.concat([self.farmers['FarmerID'], successful_contracts['FarmerID']]).unique()
        all_buyers = pd.concat([self.buyers['BuyerID'], successful_contracts['BuyerID']]).unique()
        
        self.farmer_encoder.fit(all_farmers)
        self.buyer_encoder.fit(all_buyers)
        
        successful_contracts['u'] = self.farmer_encoder.transform(successful_contracts['FarmerID'])
        successful_contracts['i'] = self.buyer_encoder.transform(successful_contracts['BuyerID'])
        
        # Create Positives
        positives = successful_contracts[['u', 'i']].values
        labels = np.ones(len(positives))
        
        # Negative Sampling (Simulate implicit feedback)
        # Ratio 4:1 Negatives to Positives
        num_negatives = len(positives) * 4
        negatives = []
        
        num_farmers = len(self.farmer_encoder.classes_)
        num_buyers = len(self.buyer_encoder.classes_)
        
        existing_pairs = set(tuple(x) for x in positives)
        
        while len(negatives) < num_negatives:
            u = np.random.randint(0, num_farmers)
            i = np.random.randint(0, num_buyers)
            if (u, i) not in existing_pairs:
                negatives.append([u, i])
        
        negatives = np.array(negatives)
        neg_labels = np.zeros(len(negatives))
        
        # Merge
        X = np.vstack([positives, negatives])
        y = np.concatenate([labels, neg_labels])
        
        # Shuffle
        indices = np.arange(len(X))
        np.random.shuffle(indices)
        X = X[indices]
        y = y[indices]
        
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=test_size, random_state=42)
        
        return {
            'train': (X_train, y_train),
            'test': (X_test, y_test),
            'num_users': num_farmers,
            'num_items': num_buyers,
            'encoders': {'farmer': self.farmer_encoder, 'buyer': self.buyer_encoder}
        }
        
    def get_content_data(self):
        """
        Returns DataFrames with text features for Content-Based filtering.
        """
        if self.farmers is None:
            self.load_data()
            
        # Combine features
        self.farmers['features'] = self.farmers['Crop'] + " " + self.farmers['Location'] + " Price:" + self.farmers['AvgPrice'].astype(str)
        self.buyers['features'] = self.buyers['PreferredCrop'] + " " + self.buyers['Location'] + " Budget:" + self.buyers['MaxBudget'].astype(str)
        
        return self.farmers, self.buyers
