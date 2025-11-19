"""
Alpha Router for Tonybot Next Gen
Aggregates signals from multiple Alphas (Ensemble).
"""

import logging
import pandas as pd
from typing import Dict, List, Any
from ..core.events import EventBus, Event, EventType
from .models.xgboost_alpha import XGBoostAlpha
from .features import compute_features

logger = logging.getLogger("AlphaRouter")

class AlphaRouter:
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.event_bus = None
        self.alphas = []
        
        # Initialize Alphas
        self.xgb_alpha = XGBoostAlpha(config.get('model_path', 'models/xgb_reversal.json'))
        
    def setup(self, event_bus: EventBus):
        """Connect to event bus"""
        self.event_bus = event_bus
        self.event_bus.subscribe(EventType.CANDLE, self.on_candle)
        self.xgb_alpha.load()
        logger.info("AlphaRouter connected")

    async def start(self):
        pass

    async def stop(self):
        pass

    async def on_candle(self, event: Event):
        """Process new candle event"""
        symbol = event.data.get('symbol')
        candles = event.data.get('candles') # List of dicts
        
        if not symbol or not candles:
            return

        # Convert to DataFrame
        df = pd.DataFrame(candles)
        
        # 1. Compute Features
        df = compute_features(df)
        
        # 2. Get Alpha Signals
        signals = self._collect_signals(df)
        
        # 3. Aggregate (Ensemble Vote)
        final_signal = self._aggregate_signals(signals)
        
        # 4. Publish Signal if valid
        if final_signal['action'] != 'HOLD':
            logger.info(f"🎯 SIGNAL {symbol} {final_signal['action']} (conf={final_signal['confidence']:.2f})")
            self.event_bus.publish(Event(EventType.SIGNAL, {
                'symbol': symbol,
                'action': final_signal['action'],
                'confidence': final_signal['confidence'],
                'price': float(df.iloc[-1]['close']),
                'sl_atr': float(df.iloc[-1]['atr']),
                'source': 'ensemble'
            }))

    def _collect_signals(self, df: pd.DataFrame) -> Dict[str, Dict]:
        """Run all alphas"""
        signals = {}
        
        # A. XGBoost Alpha
        signals['xgboost'] = self.xgb_alpha.predict(df)
        
        # B. Trend Alpha (Rule-based)
        signals['trend'] = self._trend_alpha(df)
        
        # C. Mean Reversion Alpha (Rule-based)
        signals['mean_rev'] = self._mean_rev_alpha(df)
        
        return signals

    def _trend_alpha(self, df: pd.DataFrame) -> Dict[str, float]:
        """Simple Trend Following Logic"""
        row = df.iloc[-1]
        score = 0
        
        # EMA Cross
        if row['ema_fast'] > row['ema_slow']: score += 1
        else: score -= 1
        
        # MACD
        if row['macd'] > row['macd_signal']: score += 1
        else: score -= 1
        
        # ADX Filter
        if row['adx'] < 25: score *= 0.5 # Weak trend
        
        # Normalize to probabilities
        if score > 0.5: return {'BUY': 0.8, 'SELL': 0.1, 'HOLD': 0.1}
        if score < -0.5: return {'BUY': 0.1, 'SELL': 0.8, 'HOLD': 0.1}
        return {'BUY': 0.2, 'SELL': 0.2, 'HOLD': 0.6}

    def _mean_rev_alpha(self, df: pd.DataFrame) -> Dict[str, float]:
        """Simple Mean Reversion Logic"""
        row = df.iloc[-1]
        
        # RSI
        if row['rsi'] < 30: return {'BUY': 0.9, 'SELL': 0.0, 'HOLD': 0.1}
        if row['rsi'] > 70: return {'BUY': 0.0, 'SELL': 0.9, 'HOLD': 0.1}
        
        # Bollinger Bands
        if row['close'] < row['bb_lower']: return {'BUY': 0.8, 'SELL': 0.1, 'HOLD': 0.1}
        if row['close'] > row['bb_upper']: return {'BUY': 0.1, 'SELL': 0.8, 'HOLD': 0.1}
        
        return {'BUY': 0.1, 'SELL': 0.1, 'HOLD': 0.8}

    def _aggregate_signals(self, signals: Dict[str, Dict]) -> Dict[str, Any]:
        """Weighted voting"""
        weights = {
            'xgboost': 2.0,
            'trend': 1.5,
            'mean_rev': 1.0
        }
        
        total_score = {'BUY': 0.0, 'SELL': 0.0, 'HOLD': 0.0}
        total_weight = 0.0
        
        for name, proba in signals.items():
            w = weights.get(name, 1.0)
            total_score['BUY'] += proba.get('BUY', 0) * w
            total_score['SELL'] += proba.get('SELL', 0) * w
            total_score['HOLD'] += proba.get('HOLD', 0) * w
            total_weight += w
            
        # Normalize
        final_proba = {k: v / total_weight for k, v in total_score.items()}
        
        # Decision
        threshold = 0.6
        if final_proba['BUY'] > threshold:
            return {'action': 'BUY', 'confidence': final_proba['BUY']}
        elif final_proba['SELL'] > threshold:
            return {'action': 'SELL', 'confidence': final_proba['SELL']}
        else:
            return {'action': 'HOLD', 'confidence': final_proba['HOLD']}
