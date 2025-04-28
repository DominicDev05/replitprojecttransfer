"""
Run Enhanced Discovery Pipeline

This script provides a simplified way to run the enhanced token discovery pipeline,
which is designed to be more resilient against API errors and rate limiting.
"""

import asyncio
import json
import logging
import os
import sys
import time
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("enhanced_discovery.log")
    ]
)
logger = logging.getLogger(__name__)

# Import our enhanced implementation
from unified_enhanced_discovery import EnhancedUnifiedTokenDiscovery

# Number of tokens to discover
MAX_TOKENS = 25

async def run_discovery_pipeline():
    """Run the enhanced discovery pipeline"""
    logger.info("Starting enhanced discovery pipeline...")
    
    # Create the discovery client with API key from env var if available
    birdeye_api_key = os.environ.get("BIRDEYE_API_KEY")
    discovery = EnhancedUnifiedTokenDiscovery(birdeye_api_key=birdeye_api_key)
    
    # Record start time
    start_time = time.time()
    
    try:
        # Discover tokens
        logger.info(f"Discovering up to {MAX_TOKENS} tokens...")
        tokens = await discovery.discover_tokens(max_tokens=MAX_TOKENS)
        
        # Calculate elapsed time
        elapsed_time = time.time() - start_time
        logger.info(f"Discovery completed in {elapsed_time:.2f} seconds")
        
        if tokens:
            logger.info(f"Successfully discovered {len(tokens)} tokens")
            
            # Generate a timestamped filename for the results
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"discovered_tokens_{timestamp}.json"
            
            # Save the discovered tokens to a file
            try:
                with open(filename, "w") as f:
                    json.dump(tokens, f, indent=2)
                logger.info(f"Saved {len(tokens)} discovered tokens to {filename}")
                
                # Also save to the standard output file for compatibility
                with open("discovered_tokens.json", "w") as f:
                    json.dump(tokens, f, indent=2)
                logger.info(f"Also saved to discovered_tokens.json")
            except Exception as e:
                logger.error(f"Error saving tokens: {e}")
            
            # Display the first few tokens
            logger.info("\nTop discovered tokens:")
            for i, token in enumerate(tokens[:5]):
                logger.info(f"{i+1}. {token.get('symbol')} - {token.get('name')}")
                logger.info(f"   Price: ${token.get('price')}")
                logger.info(f"   Market Cap: ${token.get('market_cap')}")
                logger.info(f"   Volume 24h: ${token.get('volume_24h')}")
                logger.info(f"   Source: {token.get('source')}")
                logger.info("")
            
            return tokens
        else:
            logger.error("No tokens discovered")
            return []
    
    except Exception as e:
        logger.error(f"Error running discovery pipeline: {e}")
        import traceback
        traceback.print_exc()
        return []
    
    finally:
        logger.info("Enhanced discovery pipeline completed")


def main():
    """Main entry point"""
    try:
        tokens = asyncio.run(run_discovery_pipeline())
        print(f"Discovered {len(tokens)} tokens")
        return 0 if tokens else 1
    except KeyboardInterrupt:
        logger.info("Pipeline interrupted by user")
        return 1
    except Exception as e:
        logger.error(f"Unhandled exception in main: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())