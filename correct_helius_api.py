#!/usr/bin/env python3
"""
Correct Helius API Implementation

This module provides the correct implementation for the Helius API based on their
official documentation: https://docs.helius.dev/api-reference/
"""

import os
import json
import asyncio
import logging
from typing import List, Dict, Any
import aiohttp
from aiohttp import ClientTimeout

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('correct_helius_api')

# Constants
HELIUS_API_KEY = os.environ.get('HELIUS_API_KEY')
HELIUS_API_URL = 'https://api.helius.xyz/v0'  # Main API URL

async def test_parse_token_metadata():
    """Test the parse token metadata endpoint"""
    if not HELIUS_API_KEY:
        logger.error("Helius API key not configured")
        return False
    
    # Create a session
    async with aiohttp.ClientSession() as session:
        # Endpoint for parsing token metadata
        url = f"{HELIUS_API_URL}/tokens/metadata"
        
        # Headers
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
        
        # Example token mint addresses
        mint_addresses = [
            "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",  # BONK
            "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU",  # SAMO
            "HCgybxq5Upy8Mccihrp7EsmwwFqYZtrHrsmsKwtGXLgW",  # CATO
        ]
        
        # Request payload
        payload = {
            "mintAccounts": mint_addresses,
            "includeOffChain": True
        }
        
        # Query params
        params = {
            "api-key": HELIUS_API_KEY
        }
        
        try:
            timeout = ClientTimeout(total=15)
            logger.info(f"Testing token metadata API: {url}")
            
            async with session.post(url, json=payload, params=params, headers=headers, timeout=timeout) as response:
                if response.status == 200:
                    data = await response.json()
                    logger.info(f"Success! Retrieved metadata for {len(data)} tokens")
                    # Log a summary of the first token
                    if data and len(data) > 0:
                        logger.info(f"First token: {json.dumps(data[0])[:200]}...")
                    return True
                else:
                    logger.error(f"API request failed with status {response.status}")
                    try:
                        error_text = await response.text()
                        logger.error(f"Error response: {error_text[:200]}")
                    except:
                        pass
                    return False
        except Exception as e:
            logger.error(f"Error calling Helius API: {str(e)}")
            return False

async def test_enhanced_transactions():
    """Test the enhanced transactions API"""
    if not HELIUS_API_KEY:
        logger.error("Helius API key not configured")
        return False
    
    # Create a session
    async with aiohttp.ClientSession() as session:
        # Endpoint for enhanced transactions
        url = f"{HELIUS_API_URL}/addresses/{HELIUS_API_KEY}/transactions"
        
        # Parameters
        params = {
            "limit": 5,
            "before": "2147483647"  # Maximum timestamp
        }
        
        # Headers
        headers = {
            "Accept": "application/json"
        }
        
        try:
            timeout = ClientTimeout(total=15)
            logger.info(f"Testing enhanced transactions API: {url}")
            
            async with session.get(url, params=params, headers=headers, timeout=timeout) as response:
                if response.status == 200:
                    data = await response.json()
                    if isinstance(data, list):
                        logger.info(f"Success! Retrieved {len(data)} transactions")
                        if data and len(data) > 0:
                            # Show first transaction details (limited)
                            logger.info(f"First transaction: {json.dumps(data[0])[:200]}...")
                        return True
                    else:
                        logger.warning("Response is not a list of transactions")
                        return False
                else:
                    logger.error(f"API request failed with status {response.status}")
                    try:
                        error_text = await response.text()
                        logger.error(f"Error response: {error_text[:200]}")
                    except:
                        pass
                    return False
        except Exception as e:
            logger.error(f"Error calling Helius API: {str(e)}")
            return False

async def test_parse_transactions():
    """Test the parse transaction API"""
    if not HELIUS_API_KEY:
        logger.error("Helius API key not configured")
        return False
    
    # Create a session
    async with aiohttp.ClientSession() as session:
        # Endpoint for parsing transactions
        url = f"{HELIUS_API_URL}/transactions"
        
        # Headers
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
        
        # Example of a real Solana transaction signature
        # If needed, replace with a more recent transaction
        example_signatures = [
            "5UfgccYAMpqYLQ52UKGWzMnkpVJUkXkfKyVJqnJP7xbiNt5BDTJJcQ9d5nRzYHQQKPGHHeCaz4zfn3HGQtehsYKs"
        ]
        
        # Request payload
        payload = {
            "transactions": example_signatures
        }
        
        # Query params
        params = {
            "api-key": HELIUS_API_KEY
        }
        
        try:
            timeout = ClientTimeout(total=15)
            logger.info(f"Testing transaction parsing API: {url}")
            
            async with session.post(url, json=payload, params=params, headers=headers, timeout=timeout) as response:
                if response.status == 200:
                    data = await response.json()
                    if isinstance(data, list) and len(data) > 0:
                        logger.info(f"Success! Parsed {len(data)} transactions")
                        # Show first transaction details (limited)
                        logger.info(f"First parsed transaction: {json.dumps(data[0])[:200]}...")
                        return True
                    else:
                        logger.warning("Invalid or empty response")
                        return False
                else:
                    logger.error(f"API request failed with status {response.status}")
                    try:
                        error_text = await response.text()
                        logger.error(f"Error response: {error_text[:200]}")
                    except:
                        pass
                    return False
        except Exception as e:
            logger.error(f"Error calling Helius API: {str(e)}")
            return False

async def test_nft_events():
    """Test the NFT events API"""
    if not HELIUS_API_KEY:
        logger.error("Helius API key not configured")
        return False
    
    # Create a session
    async with aiohttp.ClientSession() as session:
        # Endpoint for NFT events
        url = f"{HELIUS_API_URL}/nft-events"
        
        # Parameters
        params = {
            "api-key": HELIUS_API_KEY,
            "limit": 5,
            "type": "NFT_MINT"
        }
        
        # Headers
        headers = {
            "Accept": "application/json"
        }
        
        try:
            timeout = ClientTimeout(total=15)
            logger.info(f"Testing NFT events API: {url}")
            
            async with session.get(url, params=params, headers=headers, timeout=timeout) as response:
                if response.status == 200:
                    data = await response.json()
                    if isinstance(data, list):
                        logger.info(f"Success! Retrieved {len(data)} NFT events")
                        if data and len(data) > 0:
                            # Show first NFT event details (limited)
                            logger.info(f"First NFT event: {json.dumps(data[0])[:200]}...")
                        return True
                    else:
                        logger.warning("Response is not a list of NFT events")
                        return False
                else:
                    logger.error(f"API request failed with status {response.status}")
                    try:
                        error_text = await response.text()
                        logger.error(f"Error response: {error_text[:200]}")
                    except:
                        pass
                    return False
        except Exception as e:
            logger.error(f"Error calling Helius API: {str(e)}")
            return False

async def main():
    """Main function to test Helius API endpoints"""
    logger.info("Starting Helius API tests")
    
    # Test metadata parsing
    logger.info("\n=== Testing Token Metadata API ===")
    metadata_result = await test_parse_token_metadata()
    
    # Test enhanced transactions
    logger.info("\n=== Testing Enhanced Transactions API ===")
    transactions_result = await test_enhanced_transactions()
    
    # Test transaction parsing
    logger.info("\n=== Testing Transaction Parsing API ===")
    parsing_result = await test_parse_transactions()
    
    # Test NFT events
    logger.info("\n=== Testing NFT Events API ===")
    nft_result = await test_nft_events()
    
    # Summary
    logger.info("\n=== Test Results Summary ===")
    logger.info(f"Token Metadata API: {'✅ PASSED' if metadata_result else '❌ FAILED'}")
    logger.info(f"Enhanced Transactions API: {'✅ PASSED' if transactions_result else '❌ FAILED'}")
    logger.info(f"Transaction Parsing API: {'✅ PASSED' if parsing_result else '❌ FAILED'}")
    logger.info(f"NFT Events API: {'✅ PASSED' if nft_result else '❌ FAILED'}")

if __name__ == "__main__":
    asyncio.run(main())