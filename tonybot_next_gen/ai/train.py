"""
Train XGBoost Model
Trains a simple model on downloaded data.
"""

import pandas as pd
import numpy as np
import xgboost as xgb
import os
import sys
import joblib

# Ensure we can import tonybot_next_gen
sys.path.append(os.getcwd())

from tonybot_next_gen.ai.features import compute_features

def train_model():
    print("Training XGBoost Model...")
    
    data_path = "tonybot_next_gen/data/EUR_USD_M15.csv"
    if not os.path.exists(data_path):
        print("Error: Data not found.")
        return

    df = pd.read_csv(data_path)
    df = compute_features(df)
    
    # Create Target: 1 if price goes up in next 3 candles, 2 if down, 0 otherwise
    # Simple horizon
    horizon = 3
    df['future_close'] = df['close'].shift(-horizon)
    df['change'] = (df['future_close'] - df['close']) / df['close']
    
    threshold = 0.0005 # 0.05% move
    
    df['target'] = 0
    df.loc[df['change'] > threshold, 'target'] = 1 # BUY
    df.loc[df['change'] < -threshold, 'target'] = 2 # SELL
    
    # Drop NaNs
    df = df.dropna()
    
    features = [
        'rsi', 'macd', 'macd_signal', 'macd_hist',
        'ema_fast', 'ema_slow', 'adx',
        'stoch_k', 'stoch_d', 'williams_r',
        'bb_width', 'atr', 'mfi', 'obv',
        'dist_ema_200', 'hour', 'day_of_week',
        'rsi_lag_1', 'rsi_change_1',
        'rsi_lag_3', 'rsi_change_3',
        'rsi_lag_6', 'rsi_change_6',
        'close_change_1', 'close_change_3', 'close_change_6'
    ]
    
    X = df[features]
    y = df['target']
    
    # Train/Test Split
    split = int(len(df) * 0.8)
    X_train, X_test = X.iloc[:split], X.iloc[split:]
    y_train, y_test = y.iloc[:split], y.iloc[split:]
    
    # Model
    model = xgb.XGBClassifier(
        n_estimators=100,
        max_depth=5,
        learning_rate=0.1,
        objective='multi:softprob',
        num_class=3
    )
    
    model.fit(X_train, y_train)
    
    # Evaluate
    score = model.score(X_test, y_test)
    print(f"Model Trained. Accuracy: {score:.2%}")
    
    # Save
    os.makedirs("tonybot_next_gen/models", exist_ok=True)
    model.save_model("tonybot_next_gen/models/xgb_reversal.json")
    print("Model saved to tonybot_next_gen/models/xgb_reversal.json")

if __name__ == "__main__":
    train_model()
