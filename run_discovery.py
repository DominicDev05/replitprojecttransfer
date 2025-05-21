#!/usr/bin/env python3
"""
Discovery System Launcher

This script launches the improved discovery system
with Solana Tracker integration.
"""

import os
import json
import time
import asyncio
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional

# Import our discovery systems
from improved_solana_tracker import ImprovedSolanaTrackerDiscovery

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("discovery_launcher")

async def discovery_cycle():
    """Run a discovery cycle with all methods"""
    
    # Initialize discovery methods
    solana_tracker = ImprovedSolanaTrackerDiscovery()
    
    try:
        # Discovery criteria
        criteria = {
            "max_age_hours": 72,  # Less than 3 days old
            "min_market_cap": 30000,  # At least $30k market cap
            "max_market_cap": 15000000,  # No more than $15M
            "min_volume_5m": 1000,  # At least $1k in 5-min volume
            "min_liquidity": 5000,  # At least $5k in liquidity
        }
        
        # Run Solana Tracker discovery
        print("\n=== Solana Tracker Discovery ===")
        tokens = await solana_tracker.discover_tokens(criteria)
        
        if tokens:
            # Show discovered tokens
            print(f"\nFound {len(tokens)} tokens!")
            
            # Show sample of tokens
            for i, token in enumerate(tokens[:5]):
                print(f"\nToken {i+1}: {token['name']} ({token['symbol']})")
                print(f"Address: {token['address']}")
                print(f"Market Cap: ${token['market_cap']:,.2f}")
                print(f"Age: {token['age_hours']:.1f} hours")
            
            # Save discovered tokens to a file for inspection
            with open("discovered_tokens.json", "w") as f:
                json.dump(tokens, f, indent=2)
                print(f"\nSaved {len(tokens)} discovered tokens to discovered_tokens.json")
        else:
            print("No tokens found. Check the API connection and credentials.")
    
    finally:
        # Clean up
        await solana_tracker.close()

def main():
    """Main entry point"""
    print("\n===== IMPROVED TOKEN DISCOVERY SYSTEM =====")
    print("Using Solana Tracker for reliable token discovery")
    print("===========================================\n")
    
    # Run the discovery cycle
    asyncio.run(discovery_cycle())
    
    print("\nDiscovery complete!")

if __name__ == "__main__":
    main()