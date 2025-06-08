#!/usr/bin/env python3
"""
Cron-Style Discovery Script

Simple script that runs once and exits - designed to be called every 5 minutes by cron or scheduler.
This avoids all Flask/Gunicorn/asyncio compatibility issues.
"""

import sys
import os
import time
import json
import logging
from datetime import datetime

# Add current directory to path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("cron_discovery")

def run_single_discovery():
    """Run a single discovery cycle and exit"""
    try:
        logger.info("🔄 CRON DISCOVERY CYCLE STARTING")
        
        # Import discovery components
        from solana_tracker_filtered_discovery import SolanaTrackerDiscovery
        
        # Initialize
        discovery = SolanaTrackerDiscovery()
        
        # Load memory
        memory_file = "token_memory_24h.json"
        discovered_token_memory = {}
        
        if os.path.exists(memory_file):
            try:
                with open(memory_file, 'r') as f:
                    discovered_token_memory = json.load(f)
                logger.info(f"📂 Loaded {len(discovered_token_memory)} tokens from memory")
            except Exception as e:
                logger.error(f"Error loading memory: {e}")
        
        # Clean old tokens
        current_time = time.time()
        original_count = len(discovered_token_memory)
        discovered_token_memory = {
            name: timestamp for name, timestamp in discovered_token_memory.items()
            if current_time - timestamp <= 86400  # Keep tokens from last 24 hours
        }
        cleaned_count = original_count - len(discovered_token_memory)
        if cleaned_count > 0:
            logger.info(f"🗑️ Cleaned {cleaned_count} old tokens from memory")
        
        # Discover tokens
        tokens = discovery.discover_tokens()
        
        if tokens:
            logger.info(f"✅ Found {len(tokens)} tokens from Solana Tracker")
            
            new_tokens = 0
            for token_data in tokens:
                token_name = token_data.get("name", "")
                if token_name and token_name not in discovered_token_memory:
                    logger.info(f"🎯 NEW TOKEN FOUND: {token_name}")
                    discovered_token_memory[token_name] = current_time
                    new_tokens += 1
            
            # Save updated memory
            try:
                with open(memory_file, 'w') as f:
                    json.dump(discovered_token_memory, f, indent=2)
                logger.info(f"💾 Saved memory with {len(discovered_token_memory)} tokens")
            except Exception as e:
                logger.error(f"Error saving memory: {e}")
            
            logger.info(f"📊 Discovery complete: {new_tokens} new tokens found")
        else:
            logger.info("❌ No tokens discovered in this cycle")
        
        logger.info("✅ CRON DISCOVERY CYCLE COMPLETED")
        return True
        
    except Exception as e:
        logger.error(f"❌ Discovery cycle failed: {e}")
        return False

if __name__ == "__main__":
    success = run_single_discovery()
    sys.exit(0 if success else 1)