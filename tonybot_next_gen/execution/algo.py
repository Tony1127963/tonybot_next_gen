"""
Execution Algorithm for Tonybot Next Gen
Handles order placement and execution logic.
"""

import logging
from typing import Dict, Any
from ..core.events import EventBus, Event, EventType
from ..connectors.oanda import OandaConnector

logger = logging.getLogger("ExecutionAlgo")

class ExecutionAlgo:
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.event_bus = None
        self.connector = OandaConnector()
        
    def setup(self, event_bus: EventBus):
        self.event_bus = event_bus
        self.event_bus.subscribe(EventType.ORDER_REQUEST, self.on_order_request)
        self.event_bus.subscribe(EventType.ORDER_UPDATE, self.on_order_update)
        logger.info("ExecutionAlgo connected")

    async def start(self):
        await self.connector.start()

    async def stop(self):
        await self.connector.stop()

    async def on_order_request(self, event: Event):
        """Execute order request"""
        req = event.data
        symbol = req['symbol']
        units = req['units']
        action = req['action']
        sl = req['sl']
        tp = req['tp']
        
        logger.info(f"⚡ Executing {action} {symbol} ({units} units)...")
        
        # Execute via Connector
        trade_id = await self.connector.place_market_order(
            symbol=symbol,
            units=units if action == 'BUY' else -units,
            sl=sl,
            tp=tp
        )
        
        if trade_id:
            logger.info(f"✅ Filled {symbol} (Trade {trade_id})")
            self.event_bus.publish(Event(EventType.ORDER_FILL, {
                'symbol': symbol,
                'action': action,
                'units': units,
                'price': req['price'], # Approximate fill price
                'sl': sl,
                'tp': tp,
                'trade_id': trade_id
            }))
        else:
            logger.error(f"❌ Failed to fill {symbol}")
            self.event_bus.publish(Event(EventType.ERROR, {
                'symbol': symbol,
                'message': 'Order execution failed'
            }))

    async def on_order_update(self, event: Event):
        """Execute order update (SL/TP)"""
        req = event.data
        trade_id = req.get('trade_id') # We need trade_id!
        symbol = req.get('symbol')
        sl = req.get('sl')
        tp = req.get('tp')
        
        # Note: In OANDA, we modify the TRADE, not the order, usually by trade_id.
        # But we might not have trade_id if we only tracked symbol.
        # We need to fetch open trades to find the trade_id for the symbol if not provided.
        # For now, let's assume we might need to lookup trade_id or the connector handles it?
        # The connector modify_trade takes trade_id.
        # We should probably fetch open trades for symbol if trade_id is missing.
        
        # Let's just try to pass what we have. If trade_id is missing, we can't modify specific trade easily
        # without querying.
        # Ideally RiskManager tracks trade_id from ORDER_FILL.
        
        if not trade_id:
            # Try to find open trade for symbol
            # This requires connector to have get_open_trades.
            # For simplicity, let's assume RiskManager sends trade_id or we skip.
            logger.warning(f"⚠️ Cannot modify trade for {symbol}: Missing trade_id")
            return

        logger.info(f"🔄 Updating {symbol} (Trade {trade_id}) SL: {sl} TP: {tp}")
        
        success = await self.connector.modify_trade(trade_id, sl, tp)
        
        if success:
            logger.info(f"✅ Updated {symbol}")
        else:
            logger.error(f"❌ Failed to update {symbol}")
