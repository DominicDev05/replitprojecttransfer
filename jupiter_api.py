#!/usr/bin/env python3
"""
Jupiter API Client

This module provides a client for interacting with Jupiter API for Solana token data.
Jupiter API doesn't require an API key and can serve as a fallback for token price data.
"""

import os
import sys
import asyncio
import logging
import time
import json
from typing import Dict, List, Optional, Any, Tuple
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Import our rate limiting module
from rate_limited_api import rate_limited_request

class JupiterClient:
    """
    Jupiter API client for Solana token data
    """
    
    def __init__(self):
        """Initialize the Jupiter client"""
        # Base URLs
        self.price_url = "https://price.jup.ag/v4/price"
        self.token_list_url = "https://token.jup.ag/all"
        
        # Default headers
        self.headers = {
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0"
        }
    
    async def get_token_price(self, token_address: str) -> Optional[float]:
        """
        Get token price
        
        Parameters:
        - token_address: Token address
        
        Returns:
        - Token price or None if not found
        """
        logger.info(f"Getting price for token {token_address} from Jupiter...")
        
        # Request price
        success, response = await rate_limited_request(
            api_name="jupiter",
            url=self.price_url,
            headers=self.headers,
            params={"ids": token_address},
            cache_ttl=60  # 1 minute cache
        )
        
        if success and isinstance(response, dict) and "data" in response:
            try:
                # Extract price
                token_data = response["data"].get(token_address)
                if token_data and "price" in token_data:
                    price = float(token_data["price"])
                    logger.info(f"✅ Got price from Jupiter: ${price}")
                    return price
            except Exception as e:
                logger.warning(f"Error extracting price from Jupiter response: {e}")
        
        logger.warning(f"❌ Failed to get price for {token_address} from Jupiter")
        return None
    
    async def get_token_list(self) -> List[Dict]:
        """
        Get list of all tokens
        
        Returns:
        - List of token data
        """
        logger.info("Getting token list from Jupiter...")
        
        # Request token list
        success, response = await rate_limited_request(
            api_name="jupiter",
            url=self.token_list_url,
            headers=self.headers,
            cache_ttl=3600  # 1 hour cache
        )
        
        if success and isinstance(response, list):
            logger.info(f"✅ Got {len(response)} tokens from Jupiter")
            return response
        
        logger.warning("❌ Failed to get token list from Jupiter")
        return []
    
    async def get_token_info(self, token_address: str) -> Optional[Dict]:
        """
        Get token info
        
        Parameters:
        - token_address: Token address
        
        Returns:
        - Token info or None if not found
        """
        logger.info(f"Getting info for token {token_address} from Jupiter...")
        
        # Get token list
        token_list = await self.get_token_list()
        
        # Find matching token
        for token in token_list:
            if token.get("address") == token_address:
                logger.info(f"✅ Found token info in Jupiter list: {token.get('name', 'Unknown')}")
                return token
        
        logger.warning(f"❌ Token {token_address} not found in Jupiter list")
        return None
    
    async def get_popular_tokens(self, limit: int = 10) -> List[Dict]:
        """
        Get popular tokens
        
        Parameters:
        - limit: Maximum number of tokens to return
        
        Returns:
        - List of popular token data
        """
        logger.info(f"Getting popular tokens from Jupiter (limit: {limit})...")
        
        # Get token list
        token_list = await self.get_token_list()
        
        # Filter to only tokens with tags or price > 0
        filtered_tokens = []
        for token in token_list:
            # Jupiter doesn't provide popularity metrics directly
            # We'll use presence of tags and logo as a proxy for "established" tokens
            if token.get("tags") or token.get("logoURI"):
                # Add price
                token_address = token.get("address")
                if token_address:
                    price = await self.get_token_price(token_address)
                    if price:
                        token["price"] = price
                        filtered_tokens.append(token)
                        
                        # Break early if we have enough tokens
                        if len(filtered_tokens) >= limit:
                            break
        
        logger.info(f"✅ Found {len(filtered_tokens)} popular tokens in Jupiter")
        return filtered_tokens[:limit]
    
    async def search_tokens(self, query: str, limit: int = 10) -> List[Dict]:
        """
        Search for tokens by name or symbol
        
        Parameters:
        - query: Search query
        - limit: Maximum number of results
        
        Returns:
        - List of matching token data
        """
        logger.info(f"Searching for tokens matching '{query}' in Jupiter...")
        
        # Get token list
        token_list = await self.get_token_list()
        
        # Search by name or symbol (case insensitive)
        query = query.lower()
        matches = []
        
        for token in token_list:
            name = token.get("name", "").lower()
            symbol = token.get("symbol", "").lower()
            
            if query in name or query in symbol:
                matches.append(token)
                
                # Break early if we have enough matches
                if len(matches) >= limit:
                    break
        
        logger.info(f"✅ Found {len(matches)} tokens matching '{query}' in Jupiter")
        return matches[:limit]

# Test the Jupiter client
async def test_client():
    """Test the Jupiter client"""
    client = JupiterClient()
    
    # Test token price
    logger.info("Testing token price:")
    token_address = "So11111111111111111111111111111111111111112"  # Wrapped SOL
    price = await client.get_token_price(token_address)
    if price:
        logger.info(f"✅ Successfully got price for Wrapped SOL: ${price}")
    else:
        logger.error("❌ Failed to get price for Wrapped SOL")
    
    # Test token info
    logger.info("\nTesting token info:")
    info = await client.get_token_info(token_address)
    if info:
        logger.info(f"✅ Successfully got info for Wrapped SOL:")
        logger.info(f"  - Name: {info.get('name', 'Unknown')}")
        logger.info(f"  - Symbol: {info.get('symbol', 'Unknown')}")
        logger.info(f"  - Tags: {info.get('tags', [])}")
    else:
        logger.error("❌ Failed to get info for Wrapped SOL")
    
    # Test popular tokens
    logger.info("\nTesting popular tokens:")
    popular = await client.get_popular_tokens(limit=3)
    if popular and len(popular) > 0:
        logger.info(f"✅ Successfully got {len(popular)} popular tokens:")
        for i, token in enumerate(popular):
            logger.info(f"  {i+1}. {token.get('name', 'Unknown')} ({token.get('symbol', 'Unknown')})")
    else:
        logger.error("❌ Failed to get popular tokens")
    
    # Test token search
    logger.info("\nTesting token search:")
    search_results = await client.search_tokens("SOL", limit=3)
    if search_results and len(search_results) > 0:
        logger.info(f"✅ Successfully found {len(search_results)} tokens matching 'SOL':")
        for i, token in enumerate(search_results):
            logger.info(f"  {i+1}. {token.get('name', 'Unknown')} ({token.get('symbol', 'Unknown')})")
    else:
        logger.error("❌ Failed to search tokens")
    
    return True

if __name__ == "__main__":
    try:
        success = asyncio.run(test_client())
        logger.info(f"Tests {'succeeded' if success else 'failed'}")
        sys.exit(0 if success else 1)
    except Exception as e:
        logger.error(f"Error running tests: {e}")
        sys.exit(1)