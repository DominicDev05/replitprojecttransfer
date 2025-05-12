"""
BirdEye API Module

This module provides enhanced token discovery capabilities using the BirdEye API.
It uses BirdEye's real-time data to get accurate prices and metadata for Solana tokens.
"""

import os
import json
import logging
import asyncio
import aiohttp
import time
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional

# Import type-safe API data handler
from utils.api_data_handler import APIDataHandler
from utils.conversion import safe_int, safe_float, safe_str, safe_bool

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("birdeye_api.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("birdeye_api")

# Constants
BIRDEYE_API_KEY = os.environ.get("BIRDEYE_API_KEY", "") or ""  # Ensure it's always a string
BIRDEYE_BASE_URL = "https://public-api.birdeye.so"
BIRDEYE_TOKEN_ENDPOINT = f"{BIRDEYE_BASE_URL}/public/tokenlist"
BIRDEYE_TOKEN_PRICE_ENDPOINT = f"{BIRDEYE_BASE_URL}/public/price"
BIRDEYE_TOKEN_METADATA_ENDPOINT = f"{BIRDEYE_BASE_URL}/public/token_meta"
CACHE_DIR = "token_cache"
BIRDEYE_CACHE_FILE = os.path.join(CACHE_DIR, "birdeye_tokens.json")
RATE_LIMIT_DELAY = 1.0  # Delay between API calls in seconds
CACHE_TTL = 15 * 60  # 15 minutes in seconds

# Ensure cache directory exists
os.makedirs(CACHE_DIR, exist_ok=True)

class BirdEyeAPI:
    """
    Enhanced token discovery and price data using BirdEye API.
    """
    def __init__(self):
        """Initialize the BirdEye API client"""
        self.session = None
        self.cache = {}
        self.last_cache_update = 0
        self.last_api_call = 0
        self.min_call_interval = 0.5  # Minimum time between API calls (seconds)
        self._load_cache()
    
    def _load_cache(self):
        """Load cached token data"""
        try:
            if os.path.exists(BIRDEYE_CACHE_FILE):
                with open(BIRDEYE_CACHE_FILE, 'r') as f:
                    data = json.load(f)
                    self.cache = data.get("tokens", {})
                    self.last_cache_update = data.get("updated_at", 0)
                    
                    # Check if cache is valid
                    cache_age = time.time() - self.last_cache_update
                    if cache_age > CACHE_TTL:
                        logger.info(f"Cache expired ({cache_age:.1f}s old)")
                        self.cache = {}
                        self.last_cache_update = 0
                    else:
                        logger.info(f"Loaded {len(self.cache)} tokens from cache")
        except Exception as e:
            logger.error(f"Error loading cache: {e}")
            self.cache = {}
            self.last_cache_update = 0
    
    def _save_cache(self):
        """Save token data to cache"""
        try:
            data = {
                "tokens": self.cache,
                "updated_at": time.time()
            }
            
            with open(BIRDEYE_CACHE_FILE, 'w') as f:
                json.dump(data, f, indent=2)
                
            self.last_cache_update = time.time()
            logger.info(f"Saved {len(self.cache)} tokens to cache")
        except Exception as e:
            logger.error(f"Error saving cache: {e}")
    
    async def ensure_session(self) -> aiohttp.ClientSession:
        """
        Ensure we have an active session
        
        Returns:
            Active aiohttp ClientSession
        """
        if self.session is None or self.session.closed:
            # Fix headers to avoid type issues
            headers = {}
            if BIRDEYE_API_KEY:
                headers["X-API-KEY"] = BIRDEYE_API_KEY
            headers["Accept"] = "application/json"
                
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30),
                headers=headers
            )
        return self.session
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None
    
    async def _rate_limit(self):
        """Apply rate limiting to API calls"""
        current_time = time.time()
        time_since_last_call = current_time - self.last_api_call
        
        if time_since_last_call < self.min_call_interval:
            # Calculate how much time to wait
            wait_time = self.min_call_interval - time_since_last_call
            logger.debug(f"Rate limiting: waiting {wait_time:.2f}s")
            await asyncio.sleep(wait_time)
        
        self.last_api_call = time.time()
        
    async def get_token_list(self) -> List[Dict[str, Any]]:
        """
        Get list of all tokens from BirdEye
        
        Returns:
            List of token data
        """
        # Apply rate limiting
        await self._rate_limit()
        
        session = await self.ensure_session()
        url = f"{BIRDEYE_TOKEN_ENDPOINT}"
        
        try:
            async with session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    if isinstance(data, dict) and "data" in data and isinstance(data["data"], dict) and "tokens" in data["data"]:
                        tokens = data["data"]["tokens"]
                        logger.info(f"Got {len(tokens)} tokens from BirdEye token list")
                        return tokens
                    
                    logger.warning(f"Invalid response structure for token list")
                    return []
                else:
                    logger.warning(f"Error getting token list: {response.status}")
                    return []
        except Exception as e:
            logger.error(f"Error getting token list: {e}")
            return []
    
    async def get_token_price(self, token_address: str) -> float:
        """
        Get token price from BirdEye with improved type safety
        
        Args:
            token_address: Token address
            
        Returns:
            Token price in USD
        """
        # Check cache first
        if token_address in self.cache and "price_usd" in self.cache[token_address]:
            cache_age = time.time() - self.cache[token_address].get("updated_at", 0)
            if cache_age < CACHE_TTL:
                return safe_float(self.cache[token_address]["price_usd"])
        
        # Apply rate limiting
        await self._rate_limit()
        
        session = await self.ensure_session()
        url = f"{BIRDEYE_TOKEN_PRICE_ENDPOINT}?address={token_address}"
        
        try:
            async with session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    # Use APIDataHandler to safely extract and convert values
                    value = APIDataHandler.process_response(
                        data, data_path=["data", "value"], expected_type=float
                    )
                    
                    if value is not None:
                        # Ensure price is a valid float
                        price = safe_float(value)
                        
                        # Add debug logging
                        logger.debug(f"Token price for {token_address}: raw={value} (type: {type(value).__name__}), converted={price}")
                        
                        # Update cache
                        if token_address not in self.cache:
                            self.cache[token_address] = {}
                        
                        self.cache[token_address]["price_usd"] = price
                        self.cache[token_address]["updated_at"] = time.time()
                        
                        return price
                    
                    logger.warning(f"Invalid price data for {token_address}")
                    return 0.0
                else:
                    logger.warning(f"Error getting price for {token_address}: {response.status}")
                    return 0.0
        except Exception as e:
            logger.error(f"Error getting price for {token_address}: {e}")
            return 0.0
    
    async def get_token_metadata(self, token_address: str) -> Dict[str, Any]:
        """
        Get token metadata from BirdEye with improved type safety
        
        Args:
            token_address: Token address
            
        Returns:
            Token metadata
        """
        # Check cache first
        if token_address in self.cache and "metadata" in self.cache[token_address]:
            cache_age = time.time() - self.cache[token_address].get("metadata_updated_at", 0)
            if cache_age < CACHE_TTL:
                return self.cache[token_address]["metadata"]
        
        # Apply rate limiting
        await self._rate_limit()
        
        session = await self.ensure_session()
        url = f"{BIRDEYE_TOKEN_METADATA_ENDPOINT}?address={token_address}"
        
        try:
            async with session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    # Use APIDataHandler to safely extract and process the metadata
                    metadata = APIDataHandler.process_response(
                        data, data_path=["data"], expected_type=dict
                    )
                    
                    if metadata and isinstance(metadata, dict):
                        # Normalize the metadata with safe type conversions
                        normalized_metadata = {
                            "address": token_address,
                            "symbol": safe_str(metadata.get("symbol", "")),
                            "name": safe_str(metadata.get("name", "")),
                            "decimals": safe_int(metadata.get("decimals", 9)),
                            "liquidity": safe_float(metadata.get("liquidity", 0.0)),
                            "volume_24h": safe_float(metadata.get("volume24h", 0.0)),
                            "market_cap": safe_float(metadata.get("marketCap", 0.0)),
                            "price_usd": safe_float(metadata.get("price", 0.0)),
                            "created_at": metadata.get("createdAt"),
                            # Include original data for reference
                            "raw_data": metadata
                        }
                        
                        # Add debug logging for type conversion
                        if logger.level <= logging.DEBUG:
                            logger.debug(f"Token metadata for {token_address}: processed and normalized")
                            for key in ["price_usd", "market_cap", "volume_24h"]:
                                if key in normalized_metadata:
                                    logger.debug(f"- {key}: {normalized_metadata[key]} (type: {type(normalized_metadata[key]).__name__})")
                        
                        # Update cache
                        if token_address not in self.cache:
                            self.cache[token_address] = {}
                        
                        self.cache[token_address]["metadata"] = normalized_metadata
                        self.cache[token_address]["metadata_updated_at"] = time.time()
                        
                        return normalized_metadata
                    
                    logger.warning(f"Invalid metadata for {token_address}")
                    return {}
                else:
                    logger.warning(f"Error getting metadata for {token_address}: {response.status}")
                    return {}
        except Exception as e:
            logger.error(f"Error getting metadata for {token_address}: {e}")
            return {}
    
    async def get_new_tokens(self, limit: int = 100) -> List[Dict[str, Any]]:
        """
        Get new tokens from BirdEye
        
        Args:
            limit: Maximum number of tokens to return
            
        Returns:
            List of token data
        """
        session = await self.ensure_session()
        url = f"{BIRDEYE_BASE_URL}/defi/token_list_all?sort_by=v24hUSD&sort_type=desc&offset=0&limit={limit}"
        
        try:
            async with session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    if "success" in data and data["success"] and "data" in data and "tokens" in data["data"]:
                        tokens = data["data"]["tokens"]
                        
                        # Normalize token data
                        normalized_tokens = []
                        for token in tokens:
                            try:
                                # Extract relevant fields
                                mint = token.get("address", "")
                                symbol = token.get("symbol", "")
                                name = token.get("name", "")
                                price_usd = float(token.get("priceUsd", 0))
                                volume_24h = float(token.get("volume24h", 0))
                                market_cap = float(token.get("marketCap", 0))
                                
                                # Create normalized token data
                                normalized = {
                                    "mint": mint,
                                    "symbol": symbol,
                                    "name": name,
                                    "price_usd": price_usd,
                                    "volume_24h": volume_24h,
                                    "market_cap": market_cap
                                }
                                
                                normalized_tokens.append(normalized)
                            except Exception as e:
                                logger.error(f"Error normalizing token: {e}")
                        
                        logger.info(f"Got {len(normalized_tokens)} normalized tokens from BirdEye")
                        return normalized_tokens
                    
                    logger.warning(f"Invalid response structure for new tokens")
                    return []
                else:
                    logger.error(f"BirdEye API error: {response.status} for /defi/token_list_all")
                    return []
        except Exception as e:
            logger.error(f"Failed to get new tokens: {e}")
            return []

async def main():
    """Test the BirdEye API"""
    birdeye = BirdEyeAPI()
    
    try:
        # Get new tokens
        tokens = await birdeye.get_new_tokens(limit=10)
        print(f"Discovered {len(tokens)} tokens from BirdEye")
        
        for token in tokens:
            print(f"Token: {token['name']} ({token['symbol']}) at {token['mint']}")
            print(f"  Price: ${token['price_usd']}, 24h Volume: ${token['volume_24h']}")
            
            # Get token metadata
            metadata = await birdeye.get_token_metadata(token['mint'])
            if metadata:
                print(f"  Created: {metadata.get('timestamp')}")
    finally:
        await birdeye.close()

if __name__ == "__main__":
    asyncio.run(main())