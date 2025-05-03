"""
Simple Helius API Test

This script performs a simple test of the Helius API integration.
"""

import asyncio
import logging
import json
import os

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Constants
HELIUS_API_KEY = os.environ.get('HELIUS_API_KEY')
HELIUS_RPC_URL = f'https://mainnet.helius-rpc.com/?api-key={HELIUS_API_KEY}'

async def test_token_supply():
    """Test retrieving token supply using standard Solana RPC"""
    import aiohttp
    
    # Test token (Wrapped SOL)
    token_address = "So11111111111111111111111111111111111111112"
    
    async with aiohttp.ClientSession() as session:
        payload = {
            "jsonrpc": "2.0",
            "id": "1",
            "method": "getTokenSupply",
            "params": [token_address]
        }
        
        try:
            logger.info(f"Testing getTokenSupply for {token_address}")
            async with session.post(HELIUS_RPC_URL, json=payload) as response:
                if response.status == 200:
                    data = await response.json()
                    logger.info(f"Response: {json.dumps(data, indent=2)}")
                    
                    if "result" in data:
                        logger.info("✓ Successfully retrieved token supply")
                        return True
                    elif "error" in data:
                        logger.error(f"API Error: {data['error']}")
                        return False
                else:
                    error_text = await response.text()
                    logger.error(f"Error ({response.status}): {error_text}")
                    return False
        except Exception as e:
            logger.error(f"Exception: {e}")
            return False

async def test_token_largest_accounts():
    """Test retrieving token largest accounts using standard Solana RPC"""
    import aiohttp
    
    # Test token (Wrapped SOL)
    token_address = "So11111111111111111111111111111111111111112"
    
    async with aiohttp.ClientSession() as session:
        payload = {
            "jsonrpc": "2.0",
            "id": "1",
            "method": "getTokenLargestAccounts",
            "params": [token_address]
        }
        
        try:
            logger.info(f"Testing getTokenLargestAccounts for {token_address}")
            async with session.post(HELIUS_RPC_URL, json=payload) as response:
                if response.status == 200:
                    data = await response.json()
                    logger.info(f"Response: {json.dumps(data, indent=2)}")
                    
                    if "result" in data:
                        logger.info("✓ Successfully retrieved token accounts")
                        return True
                    elif "error" in data:
                        logger.error(f"API Error: {data['error']}")
                        return False
                else:
                    error_text = await response.text()
                    logger.error(f"Error ({response.status}): {error_text}")
                    return False
        except Exception as e:
            logger.error(f"Exception: {e}")
            return False

async def main():
    """Run the simple tests"""
    logger.info("=== Starting Simple Helius API Tests ===")
    
    if not HELIUS_API_KEY:
        logger.error("HELIUS_API_KEY environment variable is not set")
        return False
    
    supply_result = await test_token_supply()
    accounts_result = await test_token_largest_accounts()
    
    logger.info("=== Test Results ===")
    logger.info(f"Token Supply: {'✅ PASSED' if supply_result else '❌ FAILED'}")
    logger.info(f"Token Accounts: {'✅ PASSED' if accounts_result else '❌ FAILED'}")
    
    return all([supply_result, accounts_result])

if __name__ == "__main__":
    asyncio.run(main())