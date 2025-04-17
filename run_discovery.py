"""
Token Discovery Runner

This script runs the token discovery pipeline, which finds new potential memecoin tokens,
saves them to the database, and prepares them for verification.
"""

import os
import logging
import asyncio
import argparse
from datetime import datetime
from app import app
from db_integration import start_discovery_run, save_tokens, complete_discovery_run

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('discovery.log')
    ]
)
logger = logging.getLogger('run_discovery')

async def run_discovery(source='dexscreener'):
    """
    Run the token discovery process
    
    Args:
        source: Data source to use (dexscreener, birdeye, jupiter)
    """
    logger.info(f"Starting token discovery with source: {source}")
    
    with app.app_context():
        # Create run record
        discovery_run = start_discovery_run(source)
        run_id = discovery_run.id if discovery_run else None
        
        try:
            # Import the appropriate discovery module
            if source == 'dexscreener':
                from dexscreener_discovery import TokenDiscovery
            elif source == 'birdeye':
                from resilient_discovery import BirdEyeClient, BIRDEYE_API_KEY
                # Check if API key is available
                if not BIRDEYE_API_KEY:
                    error_msg = "BIRDEYE_API_KEY environment variable is not set"
                    logger.error(error_msg)
                    if run_id:
                        complete_discovery_run(run_id, 0, 0, error_msg)
                    return
                    
                class TokenDiscovery:
                    async def discover_tokens(self):
                        """Use BirdEye discovery from resilient_discovery"""
                        client = BirdEyeClient(BIRDEYE_API_KEY)
                        # Try to get newly created tokens
                        tokens = await client.get_new_tokens()
                        if not tokens:
                            # Fallback to hot pairs
                            tokens = await client.get_hot_pairs()
                        await client.close()
                        return tokens
                        
                    async def close(self):
                        pass
            elif source == 'jupiter':
                from jupiter_discovery import TokenDiscovery
            else:
                # Use resilient discovery as default
                from resilient_discovery import ResilientDiscovery as TokenDiscovery
            
            # Initialize discovery
            discovery = TokenDiscovery()
            
            try:
                # Discover tokens
                tokens = await discovery.discover_tokens()
                
                if tokens:
                    # Save tokens to database
                    saved_count = save_tokens(tokens, source)
                    
                    logger.info(f"Discovery complete. Found {len(tokens)} tokens, saved {saved_count}.")
                    
                    # Complete the discovery run
                    if run_id:
                        complete_discovery_run(run_id, len(tokens), saved_count)
                else:
                    logger.warning("No tokens discovered.")
                    if run_id:
                        complete_discovery_run(run_id, 0, 0, "No tokens found")
            finally:
                # Close the discovery client
                await discovery.close()
        except Exception as e:
            logger.error(f"Error during discovery: {e}", exc_info=True)
            if run_id:
                complete_discovery_run(run_id, 0, 0, str(e))

def main():
    """Main function"""
    parser = argparse.ArgumentParser(description='Run token discovery')
    parser.add_argument('--source', type=str, default='dexscreener',
                        choices=['dexscreener', 'birdeye', 'jupiter', 'resilient'],
                        help='Data source to use for discovery')
    
    args = parser.parse_args()
    
    # Run the discovery process
    asyncio.run(run_discovery(args.source))

if __name__ == '__main__':
    main()