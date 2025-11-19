"""
Async OANDA Connector for Tonybot Next Gen
Uses aiohttp for non-blocking API calls.
"""

import os
import aiohttp
import asyncio
from typing import Dict, List, Any, Optional
import logging
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger("OANDA")

class OandaConnector:
    def __init__(self):
        self.base_url = os.getenv("OANDA_API_BASE", "https://api-fxpractice.oanda.com")
        self.account_id = os.getenv("OANDA_ACCOUNT_ID", "")
        self.token = os.getenv("OANDA_API_KEY") or os.getenv("OANDA_ACCESS_TOKEN") or ""
        
        if not self.token:
            logger.warning("⚠️ OANDA_API_KEY not found in environment variables")
            
        self.headers = {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json"
        }
        self.session: Optional[aiohttp.ClientSession] = None

    async def start(self):
        """Initialize the session"""
        self.session = aiohttp.ClientSession(headers=self.headers)
        logger.info("OANDA Connector started")

    async def stop(self):
        """Close the session"""
        if self.session:
            await self.session.close()
            logger.info("OANDA Connector stopped")

    async def get_candles(self, symbol: str, granularity: str = "M15", count: int = 100, to_time: str = None) -> List[Dict[str, Any]]:
        """Fetch OHLCV candles asynchronously"""
        if not self.session:
            await self.start()
            
        url = f"{self.base_url}/v3/instruments/{symbol}/candles"
        params = {
            "granularity": granularity,
            "count": str(count),
            "price": "M"
        }
        if to_time:
            params["to"] = to_time
        
        try:
            async with self.session.get(url, params=params) as response:
                if response.status != 200:
                    text = await response.text()
                    logger.error(f"Error fetching candles: {response.status} - {text}")
                    return []
                
                data = await response.json()
                candles = []
                for c in data.get("candles", []):
                    if not c.get("complete", True):
                        continue
                        
                    mid = c["mid"]
                    candles.append({
                        "time": c["time"],
                        "open": float(mid["o"]),
                        "high": float(mid["h"]),
                        "low": float(mid["l"]),
                        "close": float(mid["c"]),
                        "volume": int(c.get("volume", 0))
                    })
                return candles
        except Exception as e:
            logger.error(f"Exception in get_candles: {e}")
            return []

    async def get_price(self, symbol: str) -> Optional[Dict[str, float]]:
        """Fetch current price"""
        if not self.session:
            await self.start()
            
        url = f"{self.base_url}/v3/accounts/{self.account_id}/pricing"
        params = {"instruments": symbol}
        
        try:
            async with self.session.get(url, params=params) as response:
                if response.status != 200:
                    return None
                
                data = await response.json()
                if not data.get("prices"):
                    return None
                    
                price = data["prices"][0]
                return {
                    "bid": float(price["bids"][0]["price"]),
                    "ask": float(price["asks"][0]["price"]),
                    "time": price["time"]
                }
        except Exception as e:
            logger.error(f"Exception in get_price: {e}")
            return None

    async def place_market_order(self, symbol: str, units: int, sl: float = None, tp: float = None) -> Optional[str]:
        """Place a market order. Returns trade_id if successful."""
        if not self.session:
            await self.start()
            
        url = f"{self.base_url}/v3/accounts/{self.account_id}/orders"
        
        order = {
            "units": str(units),
            "instrument": symbol,
            "timeInForce": "FOK",
            "type": "MARKET",
            "positionFill": "DEFAULT"
        }
        
        if sl:
            order["stopLossOnFill"] = {"price": f"{sl:.5f}", "timeInForce": "GTC"}
        if tp:
            order["takeProfitOnFill"] = {"price": f"{tp:.5f}", "timeInForce": "GTC"}
            
        payload = {"order": order}
        
        try:
            async with self.session.post(url, json=payload) as response:
                if response.status != 201:
                    text = await response.text()
                    logger.error(f"Order failed: {text}")
                    return None
                
                data = await response.json()
                # The trade ID is usually in orderFillTransaction -> id (or tradeOpened -> id)
                # Sometimes it's orderCreateTransaction if it's pending, but for MARKET FOK it should be fill.
                fill = data.get('orderFillTransaction', {})
                trade_opened = fill.get('tradeOpened', {})
                trade_id = trade_opened.get('tradeID') or fill.get('id')
                
                logger.info(f"Order placed: {trade_id}")
                return trade_id
        except Exception as e:
            logger.error(f"Exception in place_order: {e}")
            return None

    async def modify_trade(self, trade_id: str, sl: float = None, tp: float = None) -> bool:
        """Modify an existing trade (SL/TP)"""
        if not self.session:
            await self.start()
            
        url = f"{self.base_url}/v3/accounts/{self.account_id}/trades/{trade_id}/orders"
        
        payload = {}
        if sl:
            payload["stopLoss"] = {"price": f"{sl:.5f}", "timeInForce": "GTC"}
        if tp:
            payload["takeProfit"] = {"price": f"{tp:.5f}", "timeInForce": "GTC"}
            
        if not payload:
            return True
            
        try:
            async with self.session.put(url, json=payload) as response:
                if response.status != 200:
                    text = await response.text()
                    logger.error(f"Modify failed: {text}")
                    return False
                
                logger.info(f"Trade {trade_id} modified")
                return True
        except Exception as e:
            logger.error(f"Exception in modify_trade: {e}")
            return False
