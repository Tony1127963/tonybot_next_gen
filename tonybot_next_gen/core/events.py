"""
Event System for Tonybot Next Gen
Implements a publish-subscribe pattern for decoupling components.
"""

import asyncio
from enum import Enum
from typing import Dict, List, Any, Callable, Awaitable
from dataclasses import dataclass
from datetime import datetime
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger("EventBus")

class EventType(Enum):
    TICK = "TICK"                   # New market data (price update)
    CANDLE = "CANDLE"               # New candle closed
    SIGNAL = "SIGNAL"               # Alpha generator produced a signal
    ORDER_REQUEST = "ORDER_REQUEST" # Risk manager approved order
    ORDER_UPDATE = "ORDER_UPDATE"   # Request to modify open order (SL/TP)
    ORDER_FILL = "ORDER_FILL"       # Broker confirmed execution
    ERROR = "ERROR"                 # Something went wrong
    SHUTDOWN = "SHUTDOWN"           # System stopping

@dataclass
class Event:
    type: EventType
    data: Dict[str, Any]
    timestamp: datetime = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = datetime.utcnow()

class EventBus:
    """
    Central nervous system of the bot.
    Components subscribe to event types and publish events.
    """
    def __init__(self):
        self.subscribers: Dict[EventType, List[Callable[[Event], Awaitable[None]]]] = {}
        self.queue = asyncio.Queue()
        self._running = False

    def subscribe(self, event_type: EventType, callback: Callable[[Event], Awaitable[None]]):
        """Register a callback for an event type"""
        if event_type not in self.subscribers:
            self.subscribers[event_type] = []
        self.subscribers[event_type].append(callback)
        logger.debug(f"Subscribed to {event_type.value}")

    def publish(self, event: Event):
        """Push an event to the queue"""
        self.queue.put_nowait(event)

    async def start(self):
        """Start processing events"""
        self._running = True
        logger.info("EventBus started")
        while self._running:
            try:
                event = await self.queue.get()
                if event.type == EventType.SHUTDOWN:
                    self._running = False
                    break
                
                await self._process_event(event)
                self.queue.task_done()
            except Exception as e:
                logger.error(f"Error in event loop: {e}")

    async def _process_event(self, event: Event):
        """Distribute event to subscribers"""
        if event.type in self.subscribers:
            # Run all callbacks concurrently
            callbacks = self.subscribers[event.type]
            await asyncio.gather(*[cb(event) for cb in callbacks], return_exceptions=True)

    def stop(self):
        """Stop the event loop"""
        self.publish(Event(EventType.SHUTDOWN, {}))
