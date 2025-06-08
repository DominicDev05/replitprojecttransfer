"""
Simple Jupiter Token Discovery

A simplified script to quickly test Jupiter API token discovery with just one swap route.
"""

import json
import asyncio
import aiohttp
import logging
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('simple_jupiter_discovery')

# Jupiter API endpoint
JUPITER_V6_URL = 'https://quote-api.jup.ag/v6'

# Common token addresses
SOL_ADDRESS = 'So11111111111111111111111111111111111111112'
USDC_ADDRESS = 'EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v'

async def get_swap_quote(input_mint, output_mint, amount="100000000"):
    """Get a swap quote from Jupiter"""
    endpoint = '/quote'
    url = f"{JUPITER_V6_URL}{endpoint}"
    
    params = {
        "inputMint": input_mint,
        "outputMint": output_mint,
        "amount": amount,
        "slippageBps": 50
    }
    
    logger.info(f"Getting swap quote for {input_mint} -> {output_mint}")
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    return await response.json()
                else:
                    logger.error(f"API error: {response.status}")
                    logger.error(await response.text())
                    return None
    except Exception as e:
        logger.error(f"Error getting swap quote: {e}")
        return None

async def discover_tokens():
    """Discover tokens from Jupiter swap routes"""
    # Just check SOL -> USDC route for simplicity
    swap_data = await get_swap_quote(SOL_ADDRESS, USDC_ADDRESS)
    
    if not swap_data:
        logger.error("Failed to get swap data")
        return []
    
    # Extract and display info about the swap
    logger.info(f"Got swap data with {len(swap_data.get('routesInfos', []))} routes")
    
    # Collect discovered tokens
    discovered_tokens = []
    known_addresses = {SOL_ADDRESS, USDC_ADDRESS}
    
    for i, route in enumerate(swap_data.get('routesInfos', [])):
        logger.info(f"Route {i+1} details:")
        logger.info(f"  AMM: {route.get('marketInfos', [{}])[0].get('amm', {}).get('label') if route.get('marketInfos') else 'Unknown'}")
        logger.info(f"  Legs: {len(route.get('legs', []))}")
        
        # Check all legs of the route for tokens
        for leg in route.get('legs', []):
            source = leg.get('source')
            destination = leg.get('destination')
            
            if source and source not in known_addresses:
                known_addresses.add(source)
                discovered_tokens.append({
                    "address": source,
                    "discovered_from": "SOL-USDC route (source)",
                    "amm": leg.get('amm', {}).get('label', 'Unknown'),
                    "discovery_time": datetime.now().isoformat()
                })
                logger.info(f"Discovered token: {source} (source)")
            
            if destination and destination not in known_addresses:
                known_addresses.add(destination)
                discovered_tokens.append({
                    "address": destination,
                    "discovered_from": "SOL-USDC route (destination)",
                    "amm": leg.get('amm', {}).get('label', 'Unknown'),
                    "discovery_time": datetime.now().isoformat()
                })
                logger.info(f"Discovered token: {destination} (destination)")
    
    return discovered_tokens

async def main():
    """Main function"""
    try:
        tokens = await discover_tokens()
        
        if tokens:
            logger.info(f"Discovered {len(tokens)} tokens")
            
            # Write results to file
            with open('discovered_tokens_simple.json', 'w') as f:
                json.dump(tokens, f, indent=2)
            
            logger.info(f"Results written to discovered_tokens_simple.json")
        else:
            logger.warning("No tokens discovered")
    except Exception as e:
        logger.error(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(main())