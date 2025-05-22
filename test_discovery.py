import asyncio
import logging
import sys
from datetime import datetime

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("discovery-test")

async def test_discovery():
    try:
        from improved_solana_tracker import ImprovedSolanaTrackerDiscovery

        # Create discovery instance
        discovery = ImprovedSolanaTrackerDiscovery()
        
        # Define search criteria
        criteria = {
            "max_age_hours": 48,  # Find tokens less than 48 hours old
            "min_liquidity": 1000  # With at least $1000 liquidity
        }
        
        logger.info(f"Starting token discovery with criteria: {criteria}")
        
        # Search for tokens
        tokens = await discovery.discover_tokens(criteria)
        
        # Show results
        logger.info(f"Found {len(tokens)} tokens matching criteria")
        
        # Display token details
        if tokens:
            now = datetime.now()
            print("\n===== DISCOVERED TOKENS =====")
            for i, token in enumerate(tokens[:10]):  # Show up to 10 tokens
                name = token.get('name', 'Unknown')
                symbol = token.get('symbol', 'Unknown')
                age_hours = token.get('age_hours', 'Unknown')
                liquidity = token.get('liquidity_usd', 0)
                market_cap = token.get('market_cap', 0)
                
                print(f"\nToken {i+1}: {name} ({symbol})")
                print(f"  Address: {token.get('address', 'Unknown')}")
                print(f"  Age: {age_hours} hours")
                print(f"  Liquidity: ${liquidity:,.2f}")
                print(f"  Market Cap: ${market_cap:,.2f}")
                print(f"  Source: {token.get('source', 'Unknown')}")
            print("\n=============================")
        
        # Clean up
        await discovery.close()
        
    except Exception as e:
        logger.error(f"Error during discovery test: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_discovery())
