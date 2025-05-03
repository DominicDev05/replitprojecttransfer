"""
Focused Helius Security Verification Test

This script focuses on testing the essential security verification functionality
with proper timeouts.
"""

import asyncio
import os
import logging
import json
import time
from typing import Optional, Dict, Any, List, Tuple

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Constants for Helius API
HELIUS_API_KEY = os.environ.get('HELIUS_API_KEY')
HELIUS_RPC_URL = f'https://mainnet.helius-rpc.com/?api-key={HELIUS_API_KEY}'

# Test token (BONK memecoin)
TEST_TOKEN = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"

async def make_rpc_request(method: str, params: List) -> Tuple[bool, Optional[Dict]]:
    """
    Make a JSON-RPC request to the Helius RPC endpoint with timeout
    
    Args:
        method: RPC method name
        params: RPC parameters
        
    Returns:
        Tuple of (success, response_data)
    """
    import aiohttp
    
    payload = {
        "jsonrpc": "2.0",
        "id": str(int(time.time())),
        "method": method,
        "params": params
    }
    
    try:
        logger.info(f"Making RPC request: {method}")
        async with aiohttp.ClientSession() as session:
            # Use a timeout to prevent hanging
            async with session.post(HELIUS_RPC_URL, json=payload, timeout=10) as response:
                if response.status != 200:
                    error_text = await response.text()
                    logger.error(f"Error ({response.status}): {error_text}")
                    return False, None
                
                result = await response.json()
                
                if "error" in result:
                    logger.error(f"API Error: {result['error']}")
                    return False, None
                
                # Return the result field
                return True, result.get("result")
    except asyncio.TimeoutError:
        logger.error(f"Request timed out for method: {method}")
        return False, None
    except Exception as e:
        logger.error(f"Error making request: {str(e)}")
        return False, None

async def verify_token_security(token_address: str) -> Dict:
    """
    Verify token security using standard RPC methods
    
    Args:
        token_address: Token mint address
        
    Returns:
        Security assessment results
    """
    security_result = {
        'is_verified': False,
        'top_holder_percentage': 0,
        'holder_count': 0,
        'token_supply': 0,
        'decimals': 0,
        'error': None
    }
    
    # Step 1: Get token supply
    logger.info(f"1. Checking token supply for {token_address}")
    success, supply_data = await make_rpc_request("getTokenSupply", [token_address])
    
    if not success or not supply_data:
        security_result['error'] = "Failed to retrieve token supply"
        return security_result
    
    try:
        # Extract supply information
        if "value" in supply_data and isinstance(supply_data["value"], dict):
            security_result['token_supply'] = int(supply_data["value"].get("amount", "0"))
            security_result['decimals'] = supply_data["value"].get("decimals", 0)
            security_result['ui_supply'] = supply_data["value"].get("uiAmount", 0)
            logger.info(f"✓ Token supply: {security_result['ui_supply']} (decimals: {security_result['decimals']})")
        else:
            security_result['error'] = "Invalid supply data format"
            return security_result
    except Exception as e:
        security_result['error'] = f"Error processing supply data: {str(e)}"
        return security_result
    
    # Step 2: Get token account info (metadata)
    logger.info(f"2. Checking token account info for {token_address}")
    success, account_info = await make_rpc_request("getAccountInfo", [token_address, {"encoding": "jsonParsed"}])
    
    if success and account_info:
        # Try to extract token name and symbol
        try:
            if "data" in account_info and "parsed" in account_info["data"]:
                parsed = account_info["data"]["parsed"]
                if "info" in parsed:
                    info = parsed["info"]
                    security_result['name'] = info.get("name", "Unknown")
                    security_result['symbol'] = info.get("symbol", "Unknown")
                    # Token has name and symbol = verified
                    security_result['is_verified'] = True
                    logger.info(f"✓ Token verified: {security_result['name']} ({security_result['symbol']})")
        except Exception as e:
            logger.warning(f"Error extracting metadata: {str(e)}")
    
    # Step 3: Get largest token accounts
    logger.info(f"3. Checking largest accounts for {token_address}")
    success, largest_accounts = await make_rpc_request("getTokenLargestAccounts", [token_address])
    
    if success and largest_accounts:
        try:
            accounts = largest_accounts.get("value", []) if isinstance(largest_accounts, dict) else largest_accounts
            if isinstance(accounts, list):
                security_result['holder_count'] = len(accounts)
                logger.info(f"✓ Found {len(accounts)} holder accounts")
                
                # Get the top holder data
                if len(accounts) > 0:
                    # Calculate approximate percentage
                    top_account = accounts[0]
                    try:
                        amount = int(top_account.get("amount", 0))
                        if security_result['token_supply'] > 0:
                            percentage = (amount / security_result['token_supply']) * 100
                            security_result['top_holder_percentage'] = percentage
                            logger.info(f"✓ Top holder percentage: {percentage:.2f}%")
                    except Exception as e:
                        logger.warning(f"Error calculating top holder percentage: {str(e)}")
        except Exception as e:
            logger.warning(f"Error processing largest accounts: {str(e)}")
    
    return security_result

async def run_security_test():
    """Run the focused security verification test"""
    if not HELIUS_API_KEY:
        logger.error("HELIUS_API_KEY environment variable is not set")
        return False
    
    try:
        logger.info("=== Starting Helius Security Verification Test ===")
        start_time = time.time()
        
        security_data = await verify_token_security(TEST_TOKEN)
        
        end_time = time.time()
        duration = end_time - start_time
        
        logger.info("=== Test Results ===")
        logger.info(f"Duration: {duration:.2f} seconds")
        
        if security_data.get('error'):
            logger.error(f"❌ Security verification failed: {security_data['error']}")
            return False
        
        # Check if we successfully extracted key security metrics
        verified = security_data.get('is_verified', False)
        top_holder = security_data.get('top_holder_percentage', 0)
        holder_count = security_data.get('holder_count', 0)
        
        logger.info(f"Token verified: {'✅ Yes' if verified else '❌ No'}")
        logger.info(f"Top holder percentage: {top_holder:.2f}%")
        logger.info(f"Holder count: {holder_count}")
        
        # Basic security assessment
        secure = True
        if top_holder > 35:
            logger.warning("⚠️ Security concern: Top holder owns more than 35%")
            secure = False
        
        if holder_count < 10:
            logger.warning("⚠️ Security concern: Less than 10 holders")
            secure = False
        
        if not verified:
            logger.warning("⚠️ Security concern: Token not verified")
            secure = False
        
        logger.info(f"Overall security assessment: {'✅ PASSED' if secure else '❌ FAILED'}")
        
        # Show the full result
        logger.info(f"Full security data: {json.dumps(security_data, indent=2)}")
        
        return secure
    except Exception as e:
        logger.error(f"Error in security test: {str(e)}")
        return False

if __name__ == "__main__":
    asyncio.run(run_security_test())