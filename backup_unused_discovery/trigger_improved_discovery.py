#!/usr/bin/env python3
"""
Trigger Improved Token Discovery

This script triggers token discovery using the improved discovery system that
properly tracks known tokens and ensures only new tokens are discovered.
"""

import os
import sys
import json
import asyncio
import logging
from datetime import datetime
from typing import List, Dict, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("discovery.log")
    ]
)
logger = logging.getLogger("discovery_trigger")

# Ensure data directory exists
os.makedirs("data", exist_ok=True)

async def main():
    """Main function to trigger improved token discovery"""
    try:
        # Import the improved discovery module
        from improved_token_discovery import ImprovedTokenDiscovery
        
        # Initialize the improved discovery system
        logger.info("Initializing improved token discovery system")
        discovery = ImprovedTokenDiscovery()
        
        # Discover new tokens (this will automatically filter out known tokens)
        # Always force refresh to get latest data and use trending endpoint
        logger.info("Starting token discovery process with trending keywords")
        new_tokens = await discovery.discover_tokens(max_tokens=50, force_refresh=True)
        
        if not new_tokens:
            logger.warning("No new tokens discovered in this run")
            return 0
        
        logger.info(f"Discovered {len(new_tokens)} new tokens")
        
        # Update the realtime counter for each discovered token
        try:
            from realtime_counter import increment_counter
            for token in new_tokens:
                address = token.get("address", "")
                name = token.get("name", "")
                increment_counter("discovered", address, name)
            logger.info(f"Updated realtime counter with {len(new_tokens)} discovered tokens")
        except ImportError:
            logger.warning("Realtime counter module not available, skipping counter update")
        
        # Save to dashboard data directory
        os.makedirs("data", exist_ok=True)
        with open("data/latest_discovered.json", "w") as f:
            json.dump(new_tokens, f, indent=2)
        logger.info(f"Saved {len(new_tokens)} new tokens to data/latest_discovered.json")
        
        # Also save to main discovery file for pipeline processing
        with open("discovered_tokens.json", "w") as f:
            json.dump(new_tokens, f, indent=2)
        logger.info(f"Saved {len(new_tokens)} new tokens to discovered_tokens.json")
        
        # Examples of discovered tokens
        if new_tokens:
            logger.info("Examples of discovered tokens:")
            for i, token in enumerate(new_tokens[:3]):
                logger.info(f"[{i+1}] {token.get('name')} ({token.get('symbol')}): {token.get('address')}")
                logger.info(f"    Price: {token.get('price')}, Market Cap: {token.get('fdv')}")
        
        # Update discovery stats
        update_discovery_stats(len(new_tokens))
        
        # Trigger pipeline processing to process the new tokens
        logger.info("Triggering pipeline processing for new tokens")
        import subprocess
        subprocess.call(["python", "run_pipeline_processing.py"])
        
        return 0
    except ImportError as e:
        logger.error(f"Failed to import required modules: {e}")
        return 1
    except Exception as e:
        logger.error(f"Error in token discovery: {e}")
        logger.exception("Details:")
        return 1

def update_discovery_stats(new_token_count: int):
    """
    Update discovery stats with new token count
    
    Parameters:
    - new_token_count: Number of new tokens discovered
    """
    try:
        stats_file = "data/discovery_stats.json"
        stats = {}
        
        # Load existing stats if available
        if os.path.exists(stats_file):
            with open(stats_file, "r") as f:
                stats = json.load(f)
        
        # Initialize stats structure if needed
        if "discoveries" not in stats:
            stats["discoveries"] = {"total": 0, "latest": 0}
        if "filtered" not in stats:
            stats["filtered"] = {"total_passed": 0, "pass_rate": 0}
        if "verified" not in stats:
            stats["verified"] = {"total_passed": 0, "pass_rate": 0}
        if "social_verified" not in stats:
            stats["social_verified"] = {"total_passed": 0, "pass_rate": 0}
        
        # Update total and latest counts
        stats["discoveries"]["total"] += new_token_count
        stats["discoveries"]["latest"] = new_token_count
        
        # Add timestamp
        stats["timestamp"] = int(datetime.now().timestamp())
        
        # Save updated stats
        with open(stats_file, "w") as f:
            json.dump(stats, f, indent=2)
        
        # Also update the main stats file that the web dashboard reads
        web_stats = {
            "timestamp": int(datetime.now().timestamp()),
            "discoveries": {
                "total": stats["discoveries"]["total"],
                "latest": new_token_count
            },
            "filtered": stats["filtered"],
            "verified": stats["verified"],
            "social_verified": stats["social_verified"]
        }
        
        # Create a symlink or copy to ensure main.py finds the stats
        with open("data/discovery_stats.json", "w") as f:
            json.dump(web_stats, f, indent=2)
            
        logger.info(f"Updated discovery stats: total={stats['discoveries']['total']}, latest={new_token_count}")
    except Exception as e:
        logger.error(f"Error updating discovery stats: {e}")

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    sys.exit(exit_code)