"""
Run Improved Token Discovery Test

This script tests our improved token discovery system to ensure
it's finding new tokens with each run.
"""

import asyncio
import logging
import os
import json
from datetime import datetime

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("discovery_test")

from improved_token_discovery import ImprovedTokenDiscovery

async def main():
    """Main function"""
    logger.info("Testing improved token discovery")
    
    # Create discovery system
    discovery = ImprovedTokenDiscovery()
    
    # Run discovery
    logger.info("Running discovery...")
    tokens = await discovery.discover_tokens(max_tokens=20)
    
    # Print results
    if tokens:
        print("\n===== Discovery Results =====")
        print(f"Found {len(tokens)} NEW tokens")
        print("\nToken Details:")
        for i, token in enumerate(tokens[:5]):
            print(f"\n[{i+1}] {token.get('name')} ({token.get('symbol')})")
            print(f"    Address: {token.get('address')}")
            print(f"    Price: ${token.get('price')}")
            print(f"    Market Cap: ${token.get('fdv')}")
            print(f"    Liquidity: ${token.get('liquidity')}")
            
            # Format creation time if available
            created_ts = token.get('created_at')
            if created_ts:
                if isinstance(created_ts, int) or (isinstance(created_ts, str) and created_ts.isdigit()):
                    created_time = datetime.fromtimestamp(int(created_ts)/1000)
                    age_hours = (datetime.now() - created_time).total_seconds() / 3600
                    print(f"    Created: {created_time.strftime('%Y-%m-%d %H:%M:%S')} ({age_hours:.1f} hours ago)")
                else:
                    print(f"    Created: {created_ts}")
            
            print(f"    Memecoin Score: {token.get('memecoin_score', 0)}/10")
    else:
        print("No new tokens discovered")
    
    return tokens

if __name__ == "__main__":
    asyncio.run(main())