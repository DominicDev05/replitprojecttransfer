import asyncio
import logging
import os
from datetime import datetime, timedelta

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("discovery-test")

async def test_token_search():
    from improved_solana_tracker import ImprovedSolanaTrackerDiscovery
    
    # Initialize our fixed discovery system
    discovery = ImprovedSolanaTrackerDiscovery()
    
    # Search criteria for new tokens (under 48 hours)
    criteria = {
        "max_age_hours": 48,
        "min_liquidity": 5000,
    }
    
    logger.info(f"Searching for tokens with criteria: {criteria}")
    
    # Find tokens matching criteria
    tokens = await discovery.discover_tokens(criteria)
    
    # Show results
    logger.info(f"Found {len(tokens)} tokens matching criteria")
    
    if tokens:
        # Show details for the first few
        for i, token in enumerate(tokens[:5]):
            age = token.get('age_hours', 'Unknown')
            symbol = token.get('symbol', 'Unknown')
            name = token.get('name', 'Unknown')
            
            logger.info(f"Token {i+1}: {name} ({symbol})")
            logger.info(f"  Age: {age} hours")
            logger.info(f"  Address: {token.get('address', 'Unknown')}")
            logger.info(f"  Liquidity: ${token.get('liquidity_usd', 0):,.2f}")
    
    # Cleanup
    await discovery.close()

if __name__ == "__main__":
    asyncio.run(test_token_search())
