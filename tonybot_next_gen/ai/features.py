"""
Feature Engineering for Tonybot Next Gen
Calculates technical indicators for AI models.
"""

import pandas as pd
import numpy as np
from ta.momentum import RSIIndicator, StochRSIIndicator, WilliamsRIndicator
from ta.trend import MACD, ADXIndicator, EMAIndicator
from ta.volatility import BollingerBands, AverageTrueRange
from ta.volume import OnBalanceVolumeIndicator, MFIIndicator, AccDistIndexIndicator

def compute_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute all technical indicators for the dataframe.
    Expects columns: 'open', 'high', 'low', 'close', 'volume'
    """
    if df.empty:
        return df

    # Ensure we have enough data
    # (Some indicators need previous values)
    
    # --- Trend ---
    # EMA
    df['ema_fast'] = EMAIndicator(close=df['close'], window=9).ema_indicator()
    df['ema_slow'] = EMAIndicator(close=df['close'], window=21).ema_indicator()
    df['ema_200'] = EMAIndicator(close=df['close'], window=200).ema_indicator()
    
    # MACD
    macd = MACD(close=df['close'])
    df['macd'] = macd.macd()
    df['macd_signal'] = macd.macd_signal()
    df['macd_hist'] = macd.macd_diff()
    
    # ADX
    adx = ADXIndicator(high=df['high'], low=df['low'], close=df['close'])
    df['adx'] = adx.adx()
    
    # --- Momentum ---
    # RSI
    df['rsi'] = RSIIndicator(close=df['close']).rsi()
    
    # Stochastic RSI
    stoch_rsi = StochRSIIndicator(close=df['close'])
    df['stoch_k'] = stoch_rsi.stochrsi_k()
    df['stoch_d'] = stoch_rsi.stochrsi_d()
    
    # Williams %R
    df['williams_r'] = WilliamsRIndicator(high=df['high'], low=df['low'], close=df['close']).williams_r()
    
    # --- Volatility ---
    # Bollinger Bands
    bb = BollingerBands(close=df['close'])
    df['bb_upper'] = bb.bollinger_hband()
    df['bb_lower'] = bb.bollinger_lband()
    df['bb_width'] = bb.bollinger_wband()
    
    # ATR
    df['atr'] = AverageTrueRange(high=df['high'], low=df['low'], close=df['close']).average_true_range()
    
    # --- Volume ---
    # OBV
    df['obv'] = OnBalanceVolumeIndicator(close=df['close'], volume=df['volume']).on_balance_volume()
    
    # MFI
    df['mfi'] = MFIIndicator(high=df['high'], low=df['low'], close=df['close'], volume=df['volume']).money_flow_index()
    
    # --- Custom Features ---
    # Distance from EMA
    df['dist_ema_200'] = (df['close'] - df['ema_200']) / df['ema_200']
    
    # --- Time Features ---
    # Convert time to datetime if not already
    if not pd.api.types.is_datetime64_any_dtype(df['time']):
        df['time'] = pd.to_datetime(df['time'])
        
    df['hour'] = df['time'].dt.hour
    df['day_of_week'] = df['time'].dt.dayofweek
    
    # --- Lag Features (Memory) ---
    # We want the model to see how indicators changed
    lags = [1, 3, 6] # 15m, 45m, 1.5h ago
    
    for lag in lags:
        df[f'rsi_lag_{lag}'] = df['rsi'].shift(lag)
        df[f'macd_lag_{lag}'] = df['macd'].shift(lag)
        df[f'close_lag_{lag}'] = df['close'].shift(lag)
        
        # Calculate change
        df[f'rsi_change_{lag}'] = df['rsi'] - df[f'rsi_lag_{lag}']
        df[f'close_change_{lag}'] = (df['close'] - df[f'close_lag_{lag}']) / df[f'close_lag_{lag}']
    
    # Clean up NaNs (forward fill then backward fill)
    df = df.ffill().bfill()
    
    return df
