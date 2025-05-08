"""
Test Jupiter API Structure

This script tests the Jupiter API response structure to understand token formatting.
"""
import os
import json
import asyncio
import logging
import aiohttp
from aiohttp import ClientTimeout
from typing import List, Dict, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
)
logger = logging.getLogger('test_jupiter_api')

# Jupiter API endpoint
JUPITER_API_URL = "https://quote-api.jup.ag/v6/tokens"

async def fetch_jupiter_tokens():
    """Fetch tokens directly from Jupiter API and examine structure"""
    session = None
    try:
        # Initialize a session
        session = aiohttp.ClientSession()
        timeout = ClientTimeout(total=15)
        
        logger.info(f"Fetching token metadata from Jupiter: {JUPITER_API_URL}")
        
        async with session.get(JUPITER_API_URL, timeout=timeout) as response:
            if response.status == 200:
                data = await response.json()
                if isinstance(data, list):
                    logger.info(f"Found {len(data)} tokens in Jupiter response")
                    
                    # Check the first few tokens to understand structure
                    if len(data) > 0:
                        logger.info("Sample token structure:")
                        for i in range(min(5, len(data))):
                            logger.info(f"Token {i+1}: {json.dumps(data[i])}")
                            
                        # Count tokens with 'symbol'
                        tokens_with_symbol = 0
                        tokens_with_address = 0
                        tokens_with_name = 0
                        
                        for token in data[:1000]:  # Check first 1000
                            if isinstance(token, dict):
                                if 'symbol' in token and token['symbol']:
                                    tokens_with_symbol += 1
                                if 'address' in token:
                                    tokens_with_address += 1
                                if 'name' in token and token['name']:
                                    tokens_with_name += 1
                        
                        logger.info(f"Out of first 1000 tokens:")
                        logger.info(f"- With symbol: {tokens_with_symbol}")
                        logger.info(f"- With address: {tokens_with_address}")
                        logger.info(f"- With name: {tokens_with_name}")
                        
                        # Get popular token samples
                        logger.info("Searching for popular tokens...")
                        popular_mints = [
                            "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",  # USDC
                            "So11111111111111111111111111111111111111112",   # SOL (Wrapped)
                            "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",  # BONK
                        ]
                        
                        found_popular = []
                        for token in data:
                            if isinstance(token, dict) and 'address' in token:
                                if token['address'] in popular_mints:
                                    found_popular.append(token)
                                    
                        logger.info(f"Found {len(found_popular)}/{len(popular_mints)} popular tokens")
                        for token in found_popular:
                            logger.info(f"Popular token: {json.dumps(token)}")
                        
                        return data
                else:
                    logger.error(f"Unexpected response format - not a list: {type(data)}")
            else:
                logger.error(f"API request failed with status: {response.status}")
                error_text = await response.text()
                logger.error(f"Error response: {error_text[:200]}")
                
        return None
    except Exception as e:
        logger.error(f"Error fetching Jupiter tokens: {str(e)}")
        return None
    finally:
        if session:
            await session.close()

async def main():
    """Main function"""
    logger.info("Starting Jupiter API test")
    
    tokens = await fetch_jupiter_tokens()
    
    if tokens:
        # Save a sample to file for deeper analysis
        sample = tokens[:100]  # First 100 tokens
        with open('jupiter_tokens_sample.json', 'w') as f:
            json.dump(sample, f, indent=2)
        logger.info(f"Saved 100 sample tokens to jupiter_tokens_sample.json")
    
    logger.info("Jupiter API test complete")

if __name__ == "__main__":
    asyncio.run(main())