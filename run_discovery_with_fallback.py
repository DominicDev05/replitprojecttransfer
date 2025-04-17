"""
Run Discovery with Fallback

This script runs the token discovery process with automatic fallback between multiple APIs.
It will first try BirdEye, then DexScreener, and finally Jupiter.

Usage:
    python run_discovery_with_fallback.py
"""

import os
import sys
import json
import logging
import asyncio
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Make sure we have the required packages
try:
    import aiohttp
except ImportError:
    logger.error("aiohttp package is required but not installed.")
    logger.info("Installing required packages...")
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "aiohttp"])
    import aiohttp

from improved_token_discovery import ImprovedTokenDiscovery

async def run_discovery_with_fallback():
    """Run the token discovery process with automatic fallback"""
    logger.info("Starting token discovery with fallback mechanism")
    discovery = ImprovedTokenDiscovery()
    
    try:
        # Run discovery with fallback
        tokens = await discovery.discover_tokens()
        
        if tokens:
            # Print summary
            logger.info(f"Successfully discovered {len(tokens)} tokens")
            
            # Print first 5 tokens
            for i, token in enumerate(tokens[:5]):
                address = token.get('address', 'Unknown')
                symbol = token.get('symbol', 'Unknown')
                name = token.get('name', 'Unknown')
                source = token.get('source', 'Unknown')
                logger.info(f"Token {i+1}: {symbol} ({name}) - {address} (via {source})")
            
            # Save results
            save_discovery_results(tokens)
            
            return tokens
        else:
            logger.warning("No tokens discovered from any API source")
            return []
            
    except Exception as e:
        logger.error(f"Error in discovery process: {str(e)}", exc_info=True)
        return []
    finally:
        await discovery.close()

def save_discovery_results(tokens):
    """Save discovery results to a file"""
    # Create data directory if it doesn't exist
    os.makedirs("data", exist_ok=True)
    
    # Generate filename
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"data/discovery_results_{timestamp}.json"
    
    # Save results
    with open(filename, "w") as f:
        json.dump({
            "timestamp": datetime.utcnow().isoformat(),
            "count": len(tokens),
            "tokens": tokens
        }, f, indent=2)
        
    logger.info(f"Saved {len(tokens)} tokens to {filename}")

if __name__ == "__main__":
    try:
        # Run discovery with fallback
        tokens = asyncio.run(run_discovery_with_fallback())
        
        # Print summary
        if tokens:
            print(f"\nDiscovery Summary:")
            print(f"Total tokens discovered: {len(tokens)}")
            print(f"Results saved to data/discovery_results_*.json")
            sys.exit(0)
        else:
            print("\nNo tokens discovered from any API source")
            sys.exit(1)
    except KeyboardInterrupt:
        print("\nDiscovery process interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Unhandled error: {str(e)}", exc_info=True)
        print(f"\nError: {str(e)}")
        sys.exit(1)