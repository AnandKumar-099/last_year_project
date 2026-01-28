import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import tensorflow as tf
from tensorflow.keras.layers import Input, Embedding, Flatten, Dot, Dense, Concatenate
from tensorflow.keras.models import Model

class ContentBasedRecommender:
    def __init__(self):
        self.vectorizer = TfidfVectorizer(stop_words='english')
        self.bank_vectors = None
        self.bank_df = None
        
    def fit(self, bank_df, text_column='features'):
        """
        Fits the vectorizer on the 'item' bank (e.g. Buyers).
        """
        self.bank_df = bank_df.reset_index(drop=True)
        self.bank_vectors = self.vectorizer.fit_transform(bank_df[text_column])
        
    def recommend(self, query_text, top_k=5):
        query_vec = self.vectorizer.transform([query_text])
        scores = cosine_similarity(query_vec, self.bank_vectors).flatten()
        top_indices = scores.argsort()[::-1][:top_k]
        
        recommendations = self.bank_df.iloc[top_indices].copy()
        recommendations['score'] = scores[top_indices]
        return recommendations

class NCFRecommender:
    def __init__(self, num_users, num_items, embedding_size=50):
        self.num_users = num_users
        self.num_items = num_items
        self.embedding_size = embedding_size
        self.model = self._build_model()
        
    def _build_model(self):
        # GMF (Generalized Matrix Factorization) part
        user_input = Input(shape=(1,), name='user_input')
        item_input = Input(shape=(1,), name='item_input')
        
        # Embeddings
        user_embedding = Embedding(self.num_users, self.embedding_size, name='user_embedding')(user_input)
        item_embedding = Embedding(self.num_items, self.embedding_size, name='item_embedding')(item_input)
        
        # Flatten
        user_vec = Flatten()(user_embedding)
        item_vec = Flatten()(item_embedding)
        
        # Element-wise product (GMF)
        prod = Dot(axes=1)([user_vec, item_vec])
        
        # MLP Part (Optional, keeping simple GMF+Dense for now)
        concat = Concatenate()([user_vec, item_vec])
        x = Dense(64, activation='relu')(concat)
        x = Dense(32, activation='relu')(x)
        
        # Final prediction
        # Combine GMF and MLP? Or just use one?
        # Let's use concatenated features fed into Dense output
        out = Dense(1, activation='sigmoid')(x)
        
        model = Model(inputs=[user_input, item_input], outputs=out)
        model.compile(optimizer='adam', loss='binary_crossentropy', metrics=['accuracy'])
        return model
        
    def fit(self, users, items, labels, epochs=10, batch_size=32):
        self.model.fit([users, items], labels, epochs=epochs, batch_size=batch_size, verbose=0)
        
    def predict(self, users, items):
        return self.model.predict([users, items], verbose=0).flatten()
