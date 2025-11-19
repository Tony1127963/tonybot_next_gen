"""
Risk Manager for Tonybot Next Gen
Enforces limits and calculates dynamic position sizing (Kelly Criterion).
"""

import logging
from typing import Dict, Any
from ..core.events import EventBus, Event, EventType

logger = logging.getLogger("RiskManager")

class RiskManager:
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.event_bus = None
        self.account_balance = config.get('account_balance', 10000.0)
        self.max_risk_per_trade = config.get('max_risk_per_trade', 0.02) # 2%
        self.kelly_fraction = config.get('kelly_fraction', 0.5) # Half Kelly
        
        # State
        self.open_positions = {}
        self.daily_pnl = 0.0
        
    def setup(self, event_bus: EventBus):
        self.event_bus = event_bus
        self.event_bus.subscribe(EventType.SIGNAL, self.on_signal)
        self.event_bus.subscribe(EventType.ORDER_FILL, self.on_fill)
        self.event_bus.subscribe(EventType.CANDLE, self.on_candle)
        logger.info("RiskManager connected")

    async def start(self):
        pass

    async def stop(self):
        pass

    async def on_signal(self, event: Event):
        """Process trading signal"""
        signal = event.data
        symbol = signal['symbol']
        action = signal['action']
        confidence = signal['confidence']
        price = signal['price']
        atr = signal['sl_atr']
        
        # 1. Check Hard Limits
        if symbol in self.open_positions:
            logger.info(f"⚠️ Skipping {symbol}: Position already open")
            return
            
        # 2. Calculate SL/TP
        # ATR-based SL
        sl_pips = atr * 1.5
        if action == 'BUY':
            sl = price - sl_pips
            tp = price + (sl_pips * 2.0) # 1:2 RR
        else:
            sl = price + sl_pips
            tp = price - (sl_pips * 2.0)
            
        # 3. Calculate Position Size (Kelly Criterion)
        # Simplified Kelly: f = p - q (assuming 1:1 odds for simplicity, or use winrate)
        # Better: f = (p(b+1) - 1) / b where b is odds
        
        # We use confidence as probability of win (p)
        p = confidence
        b = 2.0 # Risk/Reward ratio
        
        kelly_f = (p * (b + 1) - 1) / b
        
        # Apply fraction and cap
        f = max(0, kelly_f * self.kelly_fraction)
        f = min(f, self.max_risk_per_trade)
        
        if f <= 0:
            logger.info(f"⚠️ Skipping {symbol}: Negative/Zero Kelly fraction ({kelly_f:.2f})")
            return
            
        risk_amount = self.account_balance * f
        dist_to_sl = abs(price - sl)
        
        if dist_to_sl == 0:
            return
            
        units = int(risk_amount / dist_to_sl)
        
        # 4. Publish Order Request
        logger.info(f"🛡️ Approved {symbol} {action}: {units} units (Risk: ${risk_amount:.2f}, Kelly: {f:.2%})")
        
        self.event_bus.publish(Event(EventType.ORDER_REQUEST, {
            'symbol': symbol,
            'action': action,
            'units': units,
            'price': price,
            'sl': sl,
            'tp': tp,
            'strategy': signal.get('source', 'unknown')
        }))

    async def on_fill(self, event: Event):
        """Track positions"""
        data = event.data
        symbol = data['symbol']
        # Store initial risk for R calculation
        data['entry_price'] = data['price']
        data['initial_sl'] = data['sl']
        data['risk_per_unit'] = abs(data['price'] - data['sl'])
        self.open_positions[symbol] = data

    async def on_candle(self, event: Event):
        """Check trailing stops on candle close"""
        candle = event.data
        symbol = candle['symbol']
        close_price = candle['close']
        
        if symbol not in self.open_positions:
            return
            
        position = self.open_positions[symbol]
        action = position['action']
        entry_price = position['entry_price']
        current_sl = position['sl']
        risk = position['risk_per_unit']
        trade_id = position.get('trade_id')
        
        if not trade_id:
            return

        new_sl = None
        
        # Logic:
        # 1. Break Even: If profit > 1R, move SL to Entry
        # 2. Trailing: If profit > 2R, trail by 1.5R
        
        if action == 'BUY':
            profit = close_price - entry_price
            
            # Break Even
            if profit >= risk and current_sl < entry_price:
                new_sl = entry_price
                logger.info(f"🛡️ Moving {symbol} to Break Even")
            
            # Trailing
            if profit >= (2 * risk):
                proposed_sl = close_price - (1.5 * risk)
                if proposed_sl > current_sl:
                    new_sl = proposed_sl
                    logger.info(f"🛡️ Trailing {symbol} SL to {new_sl:.5f}")
                    
        elif action == 'SELL':
            profit = entry_price - close_price
            
            # Break Even
            if profit >= risk and current_sl > entry_price:
                new_sl = entry_price
                logger.info(f"🛡️ Moving {symbol} to Break Even")
                
            # Trailing
            if profit >= (2 * risk):
                proposed_sl = close_price + (1.5 * risk)
                if proposed_sl < current_sl:
                    new_sl = proposed_sl
                    logger.info(f"🛡️ Trailing {symbol} SL to {new_sl:.5f}")
        
        if new_sl:
            # Update local state
            position['sl'] = new_sl
            
            # Send update
            self.event_bus.publish(Event(EventType.ORDER_UPDATE, {
                'symbol': symbol,
                'trade_id': trade_id,
                'sl': new_sl,
                'tp': position['tp'] # Keep original TP
            }))
