#!/usr/bin/env python3
"""
Start Discovery

This script starts the improved discovery bot with relaxed criteria
to find more tokens that match our parameters.
"""

import os
import json
import asyncio
import logging
from improved_discovery_bot import ImprovedDiscoveryBot

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    filename='logs/start_discovery.log'
)
logger = logging.getLogger("start_discovery")

async def main():
    """Main entry point"""
    print("\n===== STARTING DISCOVERY BOT WITH RELAXED CRITERIA =====")
    print("This will find more tokens for our pipeline")
    print("Press Ctrl+C to stop\n")
    
    # Create discovery bot
    discovery_bot = ImprovedDiscoveryBot()
    
    # Set relaxed criteria
    discovery_bot.settings = {
        "max_age_hours": 168,      # 7 days
        "min_market_cap": 10000,   # $10K
        "max_market_cap": 25000000, # $25M
        "min_volume_5m": 500,      # $500
        "min_liquidity": 1000,     # $1K
        "discovery_interval": 30   # seconds
    }
    
    # Log criteria
    print("Using relaxed discovery criteria:")
    print(f"  Maximum age: {discovery_bot.settings['max_age_hours']} hours")
    print(f"  Market cap range: ${discovery_bot.settings['min_market_cap']} - ${discovery_bot.settings['max_market_cap']}")
    print(f"  Minimum 5-min volume: ${discovery_bot.settings['min_volume_5m']}")
    print(f"  Minimum liquidity: ${discovery_bot.settings['min_liquidity']}")
    print("")
    
    # Run discovery loop
    try:
        await discovery_bot.run_discovery_loop()
    except KeyboardInterrupt:
        print("\nDiscovery bot stopped by user")

if __name__ == "__main__":
    asyncio.run(main())