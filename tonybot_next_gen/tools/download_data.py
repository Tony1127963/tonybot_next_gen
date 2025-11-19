"""
Download Data Script for Tonybot Next Gen
Fetches historical data from OANDA and saves to CSV.
"""

import asyncio
import pandas as pd
import os
import sys
import logging
from datetime import datetime

# Ensure we can import tonybot_next_gen
sys.path.append(os.getcwd())

from tonybot_next_gen.connectors.oanda import OandaConnector

async def download_data(symbol: str, count: int = 1000):
    print(f"Downloading {count} candles for {symbol}...")
    
    connector = OandaConnector()
    await connector.start()
    
    try:
        all_candles = []
        to_fetch = count
        end_time = None
        
        while to_fetch > 0:
            # Max per request is usually 5000
            batch_size = min(to_fetch, 5000)
            print(f"Fetching batch of {batch_size} (remaining: {to_fetch})...")
            
            candles = await connector.get_candles(
                symbol, 
                granularity="M15", 
                count=batch_size,
                to_time=end_time
            )
            
            if not candles:
                print("No more data received.")
                break
                
            # OANDA returns oldest first.
            # If we use 'to', we get candles UP TO 'to'.
            # So the last candle in the list is the one just before 'end_time'.
            # Wait, if we use 'to', the API returns candles ending at 'to'.
            # But we want to go backwards.
            # Actually, if we don't specify 'to', we get the latest.
            # Then we take the time of the first candle (oldest) and use it as 'to' for the next batch.
            
            # Add to beginning of list (since we are going backwards)
            all_candles = candles + all_candles
            
            # Update end_time for next batch (oldest candle's time)
            end_time = candles[0]['time']
            
            to_fetch -= len(candles)
            
            # Safety break
            if len(candles) < batch_size:
                break
                
            await asyncio.sleep(0.5) # Be nice to API

        if not all_candles:
            print("No data downloaded.")
            return

        df = pd.DataFrame(all_candles)
        
        # Ensure directory exists
        os.makedirs("tonybot_next_gen/data", exist_ok=True)
        
        filename = f"tonybot_next_gen/data/{symbol}_M15.csv"
        df.to_csv(filename, index=False)
        print(f"Saved {len(df)} candles to {filename}")
        
    finally:
        await connector.stop()

if __name__ == "__main__":
    if len(sys.argv) > 1:
        symbol = sys.argv[1]
    else:
        symbol = "EUR_USD"
        
    # Download 10k candles
    asyncio.run(download_data(symbol, 10000))
