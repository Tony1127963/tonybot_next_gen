"""
Backtest Engine for Tonybot Next Gen
Simulates the market and broker for backtesting.
"""

import asyncio
import pandas as pd
import logging
from typing import Dict, Any, List
from ..core.events import EventBus, Event, EventType
from ..core.engine import TradingEngine
from ..ai.router import AlphaRouter
from ..risk.manager import RiskManager

logger = logging.getLogger("Backtest")

class BacktestEngine(TradingEngine):
    """
    Specialized Engine for Backtesting.
    Replaces real-time loop with historical data feed.
    """
    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.data = {} # symbol -> DataFrame
        self.trades = []
        self.balance = config.get('account_balance', 10000.0)
        self.initial_balance = self.balance
        
        # Components
        self.alpha_router = AlphaRouter(config)
        self.risk_manager = RiskManager(config)
        
        # Register components
        self.add_component(self.alpha_router)
        self.add_component(self.risk_manager)
        
        # Subscribe to Order Requests (act as Broker)
        self.event_bus.subscribe(EventType.ORDER_REQUEST, self.on_order_request)
        self.event_bus.subscribe(EventType.ORDER_UPDATE, self.on_order_update)

    def load_data(self, symbol: str, filepath: str):
        """Load historical data"""
        df = pd.read_csv(filepath)
        self.data[symbol] = df
        logger.info(f"Loaded {len(df)} candles for {symbol}")

    async def start(self):
        """Run the backtest"""
        logger.info("🚀 Starting Backtest...")
        
        # Setup components
        for component in self.components:
            if hasattr(component, 'setup'):
                component.setup(self.event_bus)
        
        # Start event loop (background)
        bus_task = asyncio.create_task(self.event_bus.start())
        
        # Simulate Loop
        try:
            symbol = list(self.data.keys())[0] # Single symbol for now
            df = self.data[symbol]
            
            # Iterate through candles
            window_size = 100
            
            for i in range(window_size, len(df)):
                # Slice data
                window = df.iloc[i-window_size:i+1]
                current_candle = df.iloc[i]
                
                # 1. Check Exits (SL/TP) for existing trades
                self.check_exits(symbol, current_candle)
                
                # 2. Publish Candle Event
                # We pass the whole window for feature calculation
                # Note: In real backtester we should pass only closed candle data
                # Here we pass the window ending at i
                
                # We need to convert window to dict but handle timestamps correctly
                # The risk manager expects 'close' in the candle event data for trailing stop
                
                candle_data = {
                    'symbol': symbol,
                    'close': current_candle['close'],
                    'high': current_candle['high'],
                    'low': current_candle['low'],
                    'time': current_candle['time'],
                    'candles': window.to_dict('records') # For Alpha
                }
                
                self.event_bus.publish(Event(EventType.CANDLE, candle_data))
                
                # Allow event loop to process
                await asyncio.sleep(0)
                
        except Exception as e:
            logger.error(f"Backtest error: {e}")
        finally:
            self.stop()
            await bus_task
            self.print_results()

    def check_exits(self, symbol: str, candle: pd.Series):
        """Check if any trade hit SL or TP"""
        # We iterate a copy because we might remove trades
        for trade in self.trades[:]:
            if trade['symbol'] != symbol:
                continue
                
            # Check SL/TP
            hit_sl = False
            hit_tp = False
            
            if trade['action'] == 'BUY':
                if candle['low'] <= trade['sl']:
                    hit_sl = True
                elif candle['high'] >= trade['tp']:
                    hit_tp = True
            else: # SELL
                if candle['high'] >= trade['sl']:
                    hit_sl = True
                elif candle['low'] <= trade['tp']:
                    hit_tp = True
                    
            if hit_sl or hit_tp:
                reason = "SL" if hit_sl else "TP"
                price = trade['sl'] if hit_sl else trade['tp']
                logger.info(f"💥 [SIM] {reason} Hit for {symbol} (Trade {trade['id']}) @ {price}")
                self.trades.remove(trade)
                # Ideally publish ORDER_FILL (Close) or similar, but for now just remove

    async def on_order_request(self, event: Event):
        """Simulate Order Fill"""
        req = event.data
        symbol = req['symbol']
        action = req['action']
        units = req['units']
        price = req['price']
        
        # Simulate immediate fill
        trade_id = f"T{len(self.trades)+1}"
        logger.info(f"✅ [SIM] Filled {symbol} {action} {units} @ {price} (ID: {trade_id})")
        
        self.trades.append({
            'id': trade_id,
            'symbol': symbol,
            'action': action,
            'units': units,
            'entry_price': price,
            'sl': req['sl'],
            'tp': req['tp'],
            'time': event.timestamp
        })
        
        # Publish Fill Event (so RiskManager knows)
        self.event_bus.publish(Event(EventType.ORDER_FILL, {
            'symbol': symbol,
            'action': action,
            'units': units,
            'price': price,
            'sl': req['sl'],
            'tp': req['tp'],
            'trade_id': trade_id
        }))

    async def on_order_update(self, event: Event):
        """Simulate Order Update"""
        req = event.data
        trade_id = req['trade_id']
        
        for trade in self.trades:
            if trade['id'] == trade_id:
                if 'sl' in req:
                    trade['sl'] = req['sl']
                    logger.info(f"🔄 [SIM] Updated Trade {trade_id} SL to {req['sl']}")
                if 'tp' in req:
                    trade['tp'] = req['tp']
                break

    def print_results(self):
        """Show backtest stats"""
        print("\nBACKTEST RESULTS")
        print("=" * 30)
        print(f"Remaining Open Trades: {len(self.trades)}")
        print("=" * 30)
