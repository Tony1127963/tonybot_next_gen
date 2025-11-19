"""
Trading Engine for Tonybot Next Gen
Orchestrates the event loop and manages components.
"""

import asyncio
from typing import Dict, List, Any
import logging
from .events import EventBus, Event, EventType

logger = logging.getLogger("Engine")

class TradingEngine:
    """
    The main application class.
    Initializes all components and starts the event loop.
    """
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.event_bus = EventBus()
        self.components = []
        self._running = False
        
        # Components will be added here (Connector, Alpha, Risk, Execution)
        
    def add_component(self, component):
        """Register a component with the engine"""
        self.components.append(component)
        # If component has a 'setup' method, call it
        if hasattr(component, 'setup'):
            component.setup(self.event_bus)
            
    async def start(self):
        """Start the engine and all components"""
        logger.info("🚀 Starting Tonybot Next Gen...")
        self._running = True
        
        # Start EventBus
        bus_task = asyncio.create_task(self.event_bus.start())
        
        # Start all components
        tasks = []
        for component in self.components:
            if hasattr(component, 'start'):
                tasks.append(asyncio.create_task(component.start()))
        
        logger.info("✅ All systems operational")
        
        try:
            # Keep running until shutdown signal
            while self._running:
                await asyncio.sleep(1)
                # Here we could add health checks
                
        except asyncio.CancelledError:
            logger.info("Engine stopping...")
        finally:
            self.event_bus.stop()
            await bus_task
            # Stop components
            for component in self.components:
                if hasattr(component, 'stop'):
                    await component.stop()
            logger.info("👋 Engine shutdown complete")

    def stop(self):
        """Signal engine to stop"""
        self._running = False
        self.event_bus.publish(Event(EventType.SHUTDOWN, {}))

if __name__ == "__main__":
    # Simple test run
    async def main():
        config = {}
        engine = TradingEngine(config)
        
        # Start engine in background
        engine_task = asyncio.create_task(engine.start())
        
        await asyncio.sleep(2)
        engine.stop()
        await engine_task

    asyncio.run(main())
