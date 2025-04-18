#!/usr/bin/env python3
"""
Debug Security Verification

This script tests the security verification module with a sample token
to identify any issues with the verification process.
"""

import asyncio
import sys
import os
import logging
import dotenv
from security_verification import check_contract_verification, verify_token_security

# Load environment variables from .env file
dotenv.load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("debug_security")

# Sample tokens for testing
SAMPLE_TOKENS = [
    {
        "address": "9WzDXwBbmkg8ZTbmELEM2iLzFkgxjKfc9uNCUvGApGRs",  # First random token
        "symbol": "DEBUG1",
        "name": "Debug Token 1",
        "market_cap": 100000,
        "liquidity": 50000,
        "volume_24h": 10000,
        "age_hours": 24
    },
    {
        "address": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",  # USDC token address
        "symbol": "USDC",
        "name": "USD Coin",
        "market_cap": 5000000,
        "liquidity": 1000000,
        "volume_24h": 500000,
        "age_hours": 48
    },
    {
        "address": "So11111111111111111111111111111111111111112",  # Wrapped SOL
        "symbol": "SOL",
        "name": "Wrapped SOL",
        "market_cap": 10000000,
        "liquidity": 5000000,
        "volume_24h": 2000000,
        "age_hours": 48
    }
]

# Use more common token for testing
SAMPLE_TOKEN = SAMPLE_TOKENS[2]  # Wrapped SOL

async def debug_contract_verification():
    """Test contract verification directly"""
    logger.info("Testing contract verification...")
    
    # Get current Solscan API key
    solscan_api_key = os.environ.get("SOLSCAN_API_KEY", "")
    logger.info(f"Using Solscan API key: {'SET' if solscan_api_key else 'NOT SET'}")
    
    # Test contract verification
    result = await check_contract_verification(SAMPLE_TOKEN["address"])
    
    logger.info(f"Contract verification result: {result}")
    return result

async def debug_full_security_check():
    """Test full security verification process"""
    logger.info("Testing full security verification...")
    
    # Run security verification
    verified_token = await verify_token_security(SAMPLE_TOKEN)
    
    logger.info(f"Security verification status: {verified_token.get('security_status')}")
    if verified_token.get('security_status') == 'rejected':
        logger.info(f"Rejection reason: {verified_token.get('security_reason')}")
    
    logger.info(f"Security score: {verified_token.get('security_score')}")
    logger.info(f"Security details: {verified_token.get('security_details')}")
    
    return verified_token

async def main():
    logger.info("Starting security verification debug...")
    
    # Output environment info
    logger.info(f"Python version: {sys.version}")
    logger.info(f"SOLSCAN_API_KEY: {'SET' if os.environ.get('SOLSCAN_API_KEY') else 'NOT SET'}")
    
    # Test contract verification
    contract_result = await debug_contract_verification()
    
    # Test full security verification
    security_result = await debug_full_security_check()
    
    logger.info("Debug complete")

if __name__ == "__main__":
    asyncio.run(main())