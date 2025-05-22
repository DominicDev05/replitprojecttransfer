import asyncio
import logging
from datetime import datetime

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("focused-discovery")

async def test_focused_discovery():
    """Test our improved focused discovery that applies all filters at the API level"""
    try:
        from improved_solana_tracker import ImprovedSolanaTrackerDiscovery
        
        print("\n===== TESTING FOCUSED TOKEN DISCOVERY =====")
        print("Using direct API filtering with all criteria applied upfront")
        
        # Create discovery instance
        discovery = ImprovedSolanaTrackerDiscovery()
        
        # Define search criteria for newer tokens with decent liquidity
        criteria = {
            "max_age_hours": 72,      # Last 3 days
            "min_liquidity": 5000,    # Minimum $5k liquidity
            "min_market_cap": 20000,  # Minimum $20k market cap
            "min_volume_5m": 500      # Some recent trading activity
        }
        
        print(f"\nSearching for tokens with ALL these criteria applied at the API level:")
        print(f"- Age: Less than {criteria['max_age_hours']} hours")
        print(f"- Minimum liquidity: ${criteria['min_liquidity']:,}")
        print(f"- Minimum market cap: ${criteria['min_market_cap']:,}")
        print(f"- Minimum 5m volume: ${criteria['min_volume_5m']:,}")
        
        # Search for tokens with ALL filters applied at the API level
        print("\nSending search with all filters to Solana Tracker API...")
        tokens = await discovery.discover_tokens(criteria)
        
        # Show results
        print(f"\nFound {len(tokens)} tokens that EXACTLY match ALL criteria!")
        
        if tokens:
            now = datetime.now()
            print("\n===== TOKENS MATCHING EXACT CRITERIA =====")
            
            # Sort tokens by age (newest first)
            sorted_tokens = sorted(tokens, key=lambda x: x.get('age_hours', 999))
            
            # Show the newest tokens
            for i, token in enumerate(sorted_tokens[:5]):
                name = token.get('name', 'Unknown')
                symbol = token.get('symbol', 'Unknown')
                age_hours = token.get('age_hours', 'Unknown')
                liquidity = token.get('liquidity_usd', 0)
                market_cap = token.get('market_cap', 0)
                
                print(f"\n----- Token {i+1}: {name} ({symbol}) -----")
                print(f"Address: {token.get('address', 'Unknown')}")
                print(f"Age: {age_hours:.1f} hours")
                print(f"Liquidity: ${liquidity:,.2f}")
                print(f"Market Cap: ${market_cap:,.2f}")
        else:
            print("\nNo tokens found matching ALL criteria. Try adjusting the parameters.")
        
        # Clean up
        await discovery.close()
        
    except Exception as e:
        logger.error(f"Error during focused discovery test: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(test_focused_discovery())
