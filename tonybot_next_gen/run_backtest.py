"""
Run Backtest with Real Data
"""

import asyncio
import os
import sys

# Ensure we can import tonybot_next_gen
sys.path.append(os.getcwd())

from tonybot_next_gen.backtest.engine import BacktestEngine

async def run_real_backtest():
    print("Starting Backtest with Real Data...")
    
    data_path = "tonybot_next_gen/data/EUR_USD_M15.csv"
    if not os.path.exists(data_path):
        print(f"Error: Data file {data_path} not found. Run download_data.py first.")
        return

    # Configure
    config = {
        'account_balance': 10000,
        'max_risk_per_trade': 0.02,
        'model_path': 'tonybot_next_gen/models/xgb_reversal.json'
    }
    
    # Initialize Engine
    engine = BacktestEngine(config)
    engine.load_data("EUR_USD", data_path)
    
    # Run
    await engine.start()
    print("Backtest Complete")

if __name__ == "__main__":
    asyncio.run(run_real_backtest())
