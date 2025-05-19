"""
Run Discovery With Fresh Keywords

This script runs a continuous token discovery process using fresh keywords,
saving all discovered tokens to a file for easy tracking.
"""

import os
import json
import time
import asyncio
import logging
from datetime import datetime
from typing import Dict, List, Any

from trending_keyword_generator import generate_new_keywords, get_trending_keywords
from optimized_dex_discovery import OptimizedDexDiscovery

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("discovery_results.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("discovery")

# Create directories
os.makedirs("data/discovery_results", exist_ok=True)

# Global settings
RESULTS_FILE = "data/discovery_results/discovered_tokens.json"
STATS_FILE = "data/discovery_results/stats.json"

# Very relaxed filter criteria to catch more tokens
FILTER_CRITERIA = {
    "market_cap": {
        "min": 5000,     # $5K minimum (super low)
        "max": 20000000  # $20M maximum
    },
    "volume": {
        "min_5min": 100,  # $100 minimum 5-minute volume (very low)
    },
    "age": {
        "max_hours": 168  # 7 days maximum age
    }
}

# Track discovered tokens
discovered_tokens = {}

def save_results():
    """Save discovered tokens to file"""
    try:
        with open(RESULTS_FILE, "w") as f:
            json.dump(discovered_tokens, f, indent=2)
            
        logger.info(f"Saved {len(discovered_tokens)} discovered tokens to {RESULTS_FILE}")
    except Exception as e:
        logger.error(f"Error saving results: {e}")

def save_stats(keywords_used, tokens_found):
    """Save discovery stats to file"""
    try:
        stats = {
            "last_run": time.time(),
            "last_run_formatted": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "total_discovered": len(discovered_tokens),
            "tokens_found_last_run": tokens_found,
            "keywords_used": keywords_used
        }
        
        with open(STATS_FILE, "w") as f:
            json.dump(stats, f, indent=2)
            
        logger.info(f"Saved discovery stats to {STATS_FILE}")
    except Exception as e:
        logger.error(f"Error saving stats: {e}")

def filter_token(token: Dict[str, Any]) -> bool:
    """Filter token based on criteria"""
    try:
        # Extract token data
        market_cap = float(token.get("market_cap", 0))
        volume_5m = float(token.get("_parsed_volume_5m", 0))
        age_hours = float(token.get("age_hours", 0))
        
        # Apply filters
        if market_cap < FILTER_CRITERIA["market_cap"]["min"]:
            return False
            
        if market_cap > FILTER_CRITERIA["market_cap"]["max"]:
            return False
            
        if volume_5m < FILTER_CRITERIA["volume"]["min_5min"]:
            return False
            
        if age_hours > FILTER_CRITERIA["age"]["max_hours"]:
            return False
            
        return True
        
    except Exception as e:
        logger.error(f"Error filtering token: {e}")
        return False

async def discover_with_keyword(keyword: str) -> List[Dict[str, Any]]:
    """Discover tokens using a specific keyword"""
    logger.info(f"Searching with keyword: '{keyword}'")
    
    dex_discovery = OptimizedDexDiscovery()
    
    try:
        # Ensure session
        await dex_discovery.ensure_session()
        
        # Find tokens with keyword
        tokens = await dex_discovery.find_new_tokens(
            max_age_hours=FILTER_CRITERIA["age"]["max_hours"],
            keywords=[keyword]
        )
        
        logger.info(f"Found {len(tokens)} tokens with keyword '{keyword}'")
        
        # Filter tokens
        filtered_tokens = [t for t in tokens if filter_token(t)]
        
        logger.info(f"After filtering: {len(filtered_tokens)} tokens match criteria")
        
        return filtered_tokens
        
    except Exception as e:
        logger.error(f"Error discovering with keyword '{keyword}': {e}")
        return []
        
    finally:
        # Close session
        await dex_discovery.close()

async def run_discovery():
    """Run a discovery cycle"""
    # Generate new keywords
    generate_new_keywords(30)
    
    # Get fresh keywords
    keywords = get_trending_keywords(15)
    
    logger.info(f"Using {len(keywords)} fresh keywords: {', '.join(keywords[:5])}...")
    
    # Track newly discovered tokens
    newly_discovered = []
    
    # Run discovery with each keyword
    for keyword in keywords:
        # Discover tokens
        tokens = await discover_with_keyword(keyword)
        
        # Track newly discovered tokens
        for token in tokens:
            address = token.get("address")
            
            if address and address not in discovered_tokens:
                # New token
                discovered_tokens[address] = {
                    "token": token,
                    "discovery_time": time.time(),
                    "discovery_keyword": keyword
                }
                
                newly_discovered.append(token)
                
                # Log discovery
                logger.info(f"Discovered new token: {token.get('symbol')} ({token.get('name')})")
                logger.info(f"  Address: {address}")
                logger.info(f"  Market Cap: ${token.get('market_cap', 0):,.2f}")
                logger.info(f"  Volume 5m: ${token.get('_parsed_volume_5m', 0):,.2f}")
                logger.info(f"  Age: {token.get('age_hours', 0):,.1f} hours")
    
    # Save results
    save_results()
    
    # Save stats
    save_stats(keywords, len(newly_discovered))
    
    return newly_discovered

async def discovery_loop():
    """Run discovery loop"""
    logger.info("Starting discovery loop")
    
    while True:
        try:
            # Run discovery
            tokens = await run_discovery()
            
            logger.info(f"Discovery cycle completed: found {len(tokens)} new tokens")
            logger.info(f"Total discovered tokens: {len(discovered_tokens)}")
            
            # Wait before next cycle
            logger.info("Waiting 5 minutes before next discovery cycle...")
            await asyncio.sleep(300)  # 5 minutes
            
        except Exception as e:
            logger.error(f"Error in discovery loop: {e}")
            
            # Wait before retrying
            await asyncio.sleep(60)

async def main():
    """Main entry point"""
    logger.info("Starting discovery with fresh keywords")
    logger.info(f"Filter criteria: {FILTER_CRITERIA}")
    
    try:
        # Run discovery loop
        await discovery_loop()
    except KeyboardInterrupt:
        logger.info("Discovery stopped by user")
    except Exception as e:
        logger.error(f"Error in main: {e}")

if __name__ == "__main__":
    asyncio.run(main())