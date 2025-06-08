#!/usr/bin/env python3
"""
Auto-start High-Frequency Token Discovery

This script automatically starts the rapid token discovery system
on application startup.
"""

import os
import time
import asyncio
import logging
import threading
from typing import Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("auto_discovery")

# Import the token discovery system
from rapid_discovery_connector import RapidDiscoveryConnector

# Global state
discovery_task = None
discovery_connector = None
shutdown_event = threading.Event()

def start_discovery_async():
    """Start the rapid discovery system in a background thread"""
    logger.info("Auto-starting high-frequency token discovery system...")
    
    # Create event loop for the background thread
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    # Create and start the discovery connector
    global discovery_connector
    discovery_connector = RapidDiscoveryConnector()
    
    try:
        # Run the discovery system
        loop.run_until_complete(run_discovery())
    except Exception as e:
        logger.error(f"Error running discovery system: {e}")
    finally:
        # Clean up
        loop.close()
        logger.info("Discovery system thread terminated")

async def run_discovery():
    """Run the rapid discovery connector"""
    global discovery_connector
    
    if not discovery_connector:
        logger.error("Discovery connector not initialized")
        return
    
    # Run until shutdown is requested
    try:
        await discovery_connector.run()
    except Exception as e:
        logger.error(f"Error in discovery system: {e}")
    finally:
        # Ensure clean shutdown
        if discovery_connector:
            discovery_connector.stop()

def start_discovery_thread():
    """Start the discovery system in a background thread"""
    global discovery_task, shutdown_event
    
    # Reset shutdown event
    shutdown_event.clear()
    
    # Start the discovery thread
    thread = threading.Thread(target=start_discovery_async, daemon=True)
    thread.start()
    
    # Store thread reference
    discovery_task = thread
    
    logger.info("High-frequency token discovery started in background thread")
    return thread

def stop_discovery():
    """Stop the discovery system"""
    global discovery_task, discovery_connector, shutdown_event
    
    if discovery_connector:
        discovery_connector.stop()
    
    # Signal shutdown
    shutdown_event.set()
    
    # Wait for thread to terminate (with timeout)
    if discovery_task and discovery_task.is_alive():
        discovery_task.join(timeout=5)
        
    logger.info("High-frequency token discovery stopped")

# Auto-start the discovery system
if __name__ == "__main__":
    # Start the discovery system
    start_discovery_thread()
    
    try:
        # Keep the main thread alive
        while not shutdown_event.is_set():
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("Keyboard interrupt detected, shutting down...")
    finally:
        # Ensure clean shutdown
        stop_discovery()