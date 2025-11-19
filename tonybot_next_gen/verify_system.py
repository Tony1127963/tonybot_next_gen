"""
Verification Script for Tonybot Next Gen
Runs the full pipeline with synthetic data.
"""

import asyncio
import pandas as pd
import numpy as np
import os
import sys

# Ensure we can import tonybot_next_gen
sys.path.append(os.getcwd())

from tonybot_next_gen.backtest.engine import BacktestEngine

def generate_synthetic_data(length=500):
    """Generate random market data"""
    dates = pd.date_range(start='2024-01-01', periods=length, freq='15min')
    
    # Random walk
    close = 1.1000 + np.cumsum(np.random.randn(length) * 0.001)
    high = close + np.abs(np.random.randn(length) * 0.0005)
    low = close - np.abs(np.random.randn(length) * 0.0005)
    open_p = close + np.random.randn(length) * 0.0002
    volume = np.random.randint(100, 1000, length)
    
    df = pd.DataFrame({
        'time': dates,
        'open': open_p,
        'high': high,
        'low': low,
        'close': close,
        'volume': volume
    })
    return df

async def run_verification():
    print("Starting System Verification...")
    
    # 1. Generate Data
    print("   Generating synthetic data...")
    df = generate_synthetic_data(500)
    data_path = "tonybot_next_gen/backtest/synth_data.csv"
    df.to_csv(data_path, index=False)
    
    # 2. Configure
    config = {
        'account_balance': 10000,
        'max_risk_per_trade': 0.02,
        'model_path': 'models/xgb_reversal.json' # Will fallback if missing
    }
    
    # 3. Initialize Engine
    engine = BacktestEngine(config)
    engine.load_data("SYNTH_EURUSD", data_path)
    
    # 4. Run
    await engine.start()
    
    # 5. Cleanup
    if os.path.exists(data_path):
        os.remove(data_path)
        
    print("Verification Complete")

if __name__ == "__main__":
    asyncio.run(run_verification())
