"""
Test Token Metadata Retrieval

This script tests the token metadata retrieval functionality from different sources.
"""
import os
import json
import asyncio
import logging
from typing import List, Dict, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
)
logger = logging.getLogger('test_token_metadata')

# Import the alternative data sources module
from alt_data_sources import AlternativeDataSources

# Test tokens to verify
TEST_TOKENS = [
    "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",  # BONK
    "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",  # USDC
    "So11111111111111111111111111111111111111112",   # SOL (Wrapped)
]

async def test_helius_token_metadata():
    """Test Helius token metadata endpoint with specific tokens"""
    alt_sources = AlternativeDataSources()
    
    try:
        # Get metadata for test tokens
        logger.info(f"Testing Helius token metadata for specific tokens")
        
        # We'll need to fetch tokens and then filter for our test tokens
        all_tokens = await alt_sources.fetch_from_helius()
        
        # Filter for our test tokens
        found_tokens = []
        for token in all_tokens:
            if token.get('mint') in TEST_TOKENS:
                found_tokens.append(token)
                
        # Log results
        logger.info(f"Found {len(found_tokens)} of {len(TEST_TOKENS)} test tokens in Helius response")
        
        # Print details of found tokens
        for token in found_tokens:
            logger.info(f"Token: {token.get('symbol', 'Unknown')} ({token.get('mint', 'No Mint')})")
            logger.info(f"  Name: {token.get('name', 'No Name')}")
            if 'decimals' in token:
                logger.info(f"  Decimals: {token.get('decimals')}")
        
        return found_tokens
    finally:
        await alt_sources.close()

async def test_jupiter_token_data():
    """Test Jupiter token data retrieval"""
    alt_sources = AlternativeDataSources()
    
    try:
        # Get token data from Jupiter
        logger.info(f"Testing Jupiter token data retrieval")
        jupiter_tokens = await alt_sources.fetch_from_jupiter()
        
        if jupiter_tokens:
            # Find our test tokens in Jupiter data
            found_tokens = []
            for token in jupiter_tokens:
                if token.get('mint') in TEST_TOKENS:
                    found_tokens.append(token)
            
            # Log results
            logger.info(f"Found {len(found_tokens)} of {len(TEST_TOKENS)} test tokens in Jupiter data")
            
            # Print details of found tokens
            for token in found_tokens:
                logger.info(f"Token: {token.get('symbol', 'Unknown')} ({token.get('mint', 'No Mint')})")
                logger.info(f"  Name: {token.get('name', 'No Name')}")
            
            return found_tokens
        else:
            logger.warning("No tokens retrieved from Jupiter")
            return []
    finally:
        await alt_sources.close()

async def main():
    """Main function to run tests"""
    logger.info("Starting token metadata tests")
    
    # Test Helius token metadata
    helius_tokens = await test_helius_token_metadata()
    
    # Test Jupiter token data
    jupiter_tokens = await test_jupiter_token_data()
    
    # Compare results
    logger.info("\nComparison of token data sources:")
    logger.info(f"Helius: Found {len(helius_tokens)} test tokens")
    logger.info(f"Jupiter: Found {len(jupiter_tokens)} test tokens")
    
    # Save test results
    results = {
        "helius_tokens": [dict(token) for token in helius_tokens],
        "jupiter_tokens": [dict(token) for token in jupiter_tokens],
        "timestamp": asyncio.get_event_loop().time()
    }
    
    with open('token_metadata_test_results.json', 'w') as f:
        json.dump(results, f, indent=2)
    
    logger.info("Test results saved to token_metadata_test_results.json")

if __name__ == "__main__":
    asyncio.run(main())