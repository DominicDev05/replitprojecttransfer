import asyncio
import json
import logging
from datetime import datetime, timedelta
from pprint import pprint

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("token-discovery")

async def show_recent_tokens():
    try:
        from improved_solana_tracker import ImprovedSolanaTrackerDiscovery
        
        print("\n===== TESTING UPDATED TOKEN DISCOVERY =====")
        print("Using Solana Tracker API with improved authentication and rate limiting")
        
        # Create discovery instance
        discovery = ImprovedSolanaTrackerDiscovery()
        
        # Define search criteria for newer tokens
        criteria = {
            "max_age_hours": 48,  # Find tokens less than 48 hours old
            "min_liquidity": 5000  # With at least $5000 liquidity
        }
        
        print(f"\nSearching for tokens with criteria:")
        print(f"- Age: Less than {criteria['max_age_hours']} hours")
        print(f"- Minimum liquidity: ${criteria['min_liquidity']:,}")
        
        # Search for tokens
        print("\nRetrieving tokens from Solana Tracker API...")
        tokens = await discovery.discover_tokens(criteria)
        
        # Show results
        print(f"\nFound {len(tokens)} tokens matching criteria!")
        
        if tokens:
            now = datetime.now()
            print("\n===== NEWLY DISCOVERED TOKENS =====")
            
            # Sort tokens by age (newest first)
            sorted_tokens = sorted(tokens, key=lambda x: x.get('age_hours', 999))
            
            # Show the 5 newest tokens
            for i, token in enumerate(sorted_tokens[:5]):
                name = token.get('name', 'Unknown')
                symbol = token.get('symbol', 'Unknown')
                age_hours = token.get('age_hours', 'Unknown')
                liquidity = token.get('liquidity_usd', 0)
                market_cap = token.get('market_cap', 0)
                address = token.get('address', 'Unknown')
                
                print(f"\n----- Token {i+1}: {name} ({symbol}) -----")
                print(f"Address: {address}")
                print(f"Age: {age_hours:.1f} hours")
                print(f"Liquidity: ${liquidity:,.2f}")
                print(f"Market Cap: ${market_cap:,.2f}")
                print(f"Source: {token.get('source', 'Unknown')}")
        else:
            print("\nNo tokens found matching criteria. Try adjusting the search parameters.")
        
        # Clean up
        await discovery.close()
        
    except Exception as e:
        logger.error(f"Error during token discovery test: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(show_recent_tokens())
