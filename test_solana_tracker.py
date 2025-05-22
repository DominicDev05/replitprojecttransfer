import asyncio
import os
import logging
from improved_solana_tracker import ImprovedSolanaTrackerDiscovery

logging.basicConfig(level=logging.INFO)

async def main():
    print("Testing improved Solana Tracker discovery...")
    
    # Initialize our improved discovery system
    discovery = ImprovedSolanaTrackerDiscovery()
    
    # Set up search criteria for newer tokens (less than 48 hours old)
    criteria = {
        "max_age_hours": 48,
        "min_liquidity": 5000,
        "min_market_cap": 20000
    }
    
    # Discover tokens matching our criteria
    print(f"Searching for tokens with criteria: {criteria}")
    tokens = await discovery.discover_tokens(criteria)
    
    # Display results
    print(f"\nFound {len(tokens)} tokens matching criteria")
    
    # Show details for a few tokens
    for i, token in enumerate(tokens[:5]):
        age = token.get('age_hours', 'Unknown')
        liquidity = token.get('liquidity_usd', 0)
        market_cap = token.get('market_cap', 0)
        print(f"\nToken {i+1}: {token.get('name')} ({token.get('symbol')})")
        print(f"  Address: {token.get('address')}")
        print(f"  Age: {age} hours")
        print(f"  Liquidity: ${liquidity:,.2f}")
        print(f"  Market Cap: ${market_cap:,.2f}")
    
    # Clean up
    await discovery.close()

if __name__ == "__main__":
    asyncio.run(main())
