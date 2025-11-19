"""
XGBoost Alpha Model for Tonybot Next Gen
Wraps the ML model to generate trading signals.
"""

import os
import pandas as pd
import numpy as np
from typing import Dict, Optional
import logging
import xgboost as xgb
from ..features import compute_features

logger = logging.getLogger("XGBoostAlpha")

class XGBoostAlpha:
    def __init__(self, model_path: str):
        self.model_path = model_path
        self.model = None
        self.features = [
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
        
    def load(self):
        """Load the trained model"""
        if os.path.exists(self.model_path):
            try:
                self.model = xgb.XGBClassifier()
                self.model.load_model(self.model_path)
                logger.info(f"✅ Loaded model from {self.model_path}")
            except Exception as e:
                logger.error(f"❌ Failed to load model: {e}")
                self.model = None
        else:
            logger.warning(f"⚠️ Model not found at {self.model_path}")
            
    def predict(self, df: pd.DataFrame) -> Dict[str, float]:
        """
        Generate prediction for the latest candle.
        Returns dict with probabilities: {'BUY': 0.x, 'SELL': 0.x, 'HOLD': 0.x}
        """
        if self.model is None:
            return {'BUY': 0.0, 'SELL': 0.0, 'HOLD': 1.0}
            
        # Ensure features are computed
        if 'rsi' not in df.columns:
            df = compute_features(df)
            
        # Prepare input vector (last row)
        try:
            # Select only used features
            # Note: In production, we must ensure features match training exactly
            # For now, we use a subset that we know we have
            X = df.iloc[[-1]][self.features]
            
            # Predict
            proba = self.model.predict_proba(X)[0]
            
            # Map to classes (assuming 0=HOLD, 1=BUY, 2=SELL)
            # This depends on how the model was trained!
            # We'll assume standard mapping for now.
            
            if len(proba) == 3:
                return {
                    'HOLD': float(proba[0]),
                    'BUY': float(proba[1]),
                    'SELL': float(proba[2])
                }
            else:
                # Binary case
                return {'HOLD': 1.0 - float(proba[1]), 'BUY': float(proba[1]), 'SELL': 0.0}
                
        except Exception as e:
            logger.error(f"Prediction error: {e}")
            return {'BUY': 0.0, 'SELL': 0.0, 'HOLD': 1.0}
