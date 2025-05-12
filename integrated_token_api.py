#!/usr/bin/env python3
"""
Integrated Token API

This module integrates multiple token data sources with robust error handling
to provide reliable token data for the Solana token discovery system.
"""

import os
import json
import time
import logging
import asyncio
import aiohttp
from typing import Dict, Any, List, Optional, Union, Tuple
from api_error_handling import APIErrorHandler

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# API keys
BIRDEYE_API_KEY = os.environ.get("BIRDEYE_API_KEY", "")
SOLSCAN_API_KEY = os.environ.get("SOLSCAN_API_KEY", "")
HELIUS_API_KEY = os.environ.get("HELIUS_API_KEY", "")

# Cache settings
TOKEN_CACHE_FILE = "token_cache/token_data.json"
CACHE_EXPIRES_SECONDS = 3600  # 1 hour
os.makedirs("token_cache", exist_ok=True)


class IntegratedTokenAPI:
    """
    Integrated API client that combines multiple data sources
    with robust error handling and fallbacks
    """
    
    def __init__(self):
        """Initialize the token API client"""
        self.session = None
        self.token_cache = self._load_cache()
        self.last_cache_save = time.time()
        self.cache_save_interval = 60  # Save cache every minute
        
    def _load_cache(self) -> Dict[str, Any]:
        """Load token cache from file"""
        if os.path.exists(TOKEN_CACHE_FILE):
            try:
                with open(TOKEN_CACHE_FILE, 'r') as f:
                    cache = json.load(f)
                    logger.info(f"Loaded {len(cache.get('tokens', {}))} tokens from cache")
                    return cache
            except (json.JSONDecodeError, IOError) as e:
                logger.error(f"Error loading cache: {str(e)}")
        
        return {"last_updated": time.time(), "tokens": {}}
    
    def _save_cache(self):
        """Save token cache to file"""
        current_time = time.time()
        if current_time - self.last_cache_save > self.cache_save_interval:
            try:
                with open(TOKEN_CACHE_FILE, 'w') as f:
                    json.dump(self.token_cache, f)
                self.last_cache_save = current_time
                logger.info(f"Saved {len(self.token_cache.get('tokens', {}))} tokens to cache")
            except IOError as e:
                logger.error(f"Error saving cache: {str(e)}")
    
    def add_to_cache(self, token_address: str, data_type: str, data: Dict[str, Any]):
        """
        Add token data to cache
        
        Args:
            token_address: Token address
            data_type: Type of data (e.g., 'price', 'info', 'security')
            data: Token data
        """
        if token_address not in self.token_cache["tokens"]:
            self.token_cache["tokens"][token_address] = {}
        
        self.token_cache["tokens"][token_address][data_type] = {
            "timestamp": time.time(),
            "data": data
        }
        
        self.token_cache["last_updated"] = time.time()
        self._save_cache()
    
    def get_from_cache(self, token_address: str, data_type: str) -> Optional[Dict[str, Any]]:
        """
        Get token data from cache if available and not expired
        
        Args:
            token_address: Token address
            data_type: Type of data to retrieve
            
        Returns:
            Token data or None if not in cache or expired
        """
        if token_address in self.token_cache["tokens"] and data_type in self.token_cache["tokens"][token_address]:
            cache_entry = self.token_cache["tokens"][token_address][data_type]
            if time.time() - cache_entry["timestamp"] < CACHE_EXPIRES_SECONDS:
                return cache_entry["data"]
        return None
    
    async def ensure_session(self) -> aiohttp.ClientSession:
        """Ensure an active session exists"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=30))
        return self.session
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None
    
    async def get_token_price(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token price from multiple sources with fallbacks
        
        Args:
            token_address: Token address
            
        Returns:
            Token price data or None if all sources failed
        """
        # Check cache first
        cache_data = self.get_from_cache(token_address, "price")
        if cache_data:
            return cache_data
        
        # Use APIErrorHandler for robust error handling with fallbacks
        result = await APIErrorHandler.with_fallbacks(
            self.get_token_price_from_birdeye,
            [self.get_token_price_from_dexscreener, self.get_token_price_from_helius],
            token_address
        )
        
        if result:
            # Cache the result
            self.add_to_cache(token_address, "price", result)
            return result
        
        return None
    
    async def get_token_price_from_birdeye(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token price from BirdEye
        
        Args:
            token_address: Token address
            
        Returns:
            Token price data or None if failed
        """
        session = await self.ensure_session()
        
        # Use the old working endpoint
        url = "https://public-api.birdeye.so/public/price"
        params = {
            "address": token_address,
            "chain_id": "solana"
        }
        headers = {
            "X-API-KEY": BIRDEYE_API_KEY,
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Origin": "https://birdeye.so",
            "Referer": "https://birdeye.so/"
        }
        
        try:
            async with session.get(url, params=params, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()
                    if isinstance(data, dict) and "data" in data:
                        logger.info(f"Successfully got price data from BirdEye for {token_address}")
                        # Convert to standardized format
                        price_data = {
                            "source": "birdeye",
                            "price": data["data"].get("value", 0),
                            "market_cap": data["data"].get("marketCap", 0),
                            "volume_24h": data["data"].get("volume24h", 0),
                            "timestamp": time.time()
                        }
                        return price_data
                    else:
                        logger.warning(f"Unexpected response format from BirdEye: {data}")
                else:
                    logger.warning(f"BirdEye API error {response.status}: {await response.text()}")
        except Exception as e:
            logger.error(f"Error getting price from BirdEye: {str(e)}")
        
        # Try fallback endpoint
        try:
            # Fallback to defi/price endpoint
            url = "https://public-api.birdeye.so/defi/price"
            params = {
                "address": token_address,
                "chain": "solana"
            }
            
            async with session.get(url, params=params, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()
                    if isinstance(data, dict) and "data" in data:
                        logger.info(f"Successfully got price data from BirdEye fallback for {token_address}")
                        # Convert to standardized format
                        price_data = {
                            "source": "birdeye_fallback",
                            "price": data["data"].get("value", 0),
                            "market_cap": data["data"].get("marketCap", 0),
                            "volume_24h": data["data"].get("volume24h", 0),
                            "timestamp": time.time()
                        }
                        return price_data
                    else:
                        logger.warning(f"Unexpected response format from BirdEye fallback: {data}")
                else:
                    logger.warning(f"BirdEye fallback API error {response.status}: {await response.text()}")
        except Exception as e:
            logger.error(f"Error getting price from BirdEye fallback: {str(e)}")
        
        return None
    
    async def get_token_price_from_dexscreener(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token price from DexScreener
        
        Args:
            token_address: Token address
            
        Returns:
            Token price data or None if failed
        """
        session = await self.ensure_session()
        
        url = f"https://api.dexscreener.com/latest/dex/tokens/{token_address}"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Origin": "https://dexscreener.com",
            "Referer": "https://dexscreener.com/"
        }
        
        try:
            async with session.get(url, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()
                    if "pairs" in data and len(data["pairs"]) > 0:
                        # Use the first pair with best liquidity
                        pair = sorted(data["pairs"], key=lambda x: float(x.get("liquidity", {}).get("usd", 0)), reverse=True)[0]
                        
                        logger.info(f"Successfully got price data from DexScreener for {token_address}")
                        # Convert to standardized format
                        price_data = {
                            "source": "dexscreener",
                            "price": float(pair.get("priceUsd", 0)),
                            "market_cap": float(pair.get("fdv", 0)),
                            "volume_24h": float(pair.get("volume", {}).get("h24", 0)),
                            "liquidity": float(pair.get("liquidity", {}).get("usd", 0)),
                            "timestamp": time.time()
                        }
                        return price_data
                    else:
                        logger.warning(f"No pairs found in DexScreener response for {token_address}")
                else:
                    logger.warning(f"DexScreener API error {response.status}: {await response.text()}")
        except Exception as e:
            logger.error(f"Error getting price from DexScreener: {str(e)}")
        
        return None
    
    async def get_token_price_from_helius(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token price using Helius (limited data)
        
        Args:
            token_address: Token address
            
        Returns:
            Token price data or None if failed
        """
        if not HELIUS_API_KEY:
            logger.warning("HELIUS_API_KEY not set, skipping Helius")
            return None
        
        session = await self.ensure_session()
        
        url = f"https://api.helius.xyz/v0/tokens/{token_address}"
        params = {
            "api-key": HELIUS_API_KEY
        }
        
        try:
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    if isinstance(data, dict):
                        # Extract very limited price data
                        logger.info(f"Successfully got token info from Helius for {token_address}")
                        # Convert to standardized format with limited data
                        price_data = {
                            "source": "helius",
                            "price": data.get("price", 0),
                            "market_cap": 0,  # Not provided by Helius
                            "volume_24h": 0,  # Not provided by Helius
                            "timestamp": time.time()
                        }
                        return price_data
                    else:
                        logger.warning(f"Unexpected response format from Helius: {data}")
                else:
                    logger.warning(f"Helius API error {response.status}: {await response.text()}")
        except Exception as e:
            logger.error(f"Error getting token info from Helius: {str(e)}")
        
        return None
    
    async def get_token_security(self, token_address: str) -> Dict[str, Any]:
        """
        Get token security data with fallbacks
        
        Args:
            token_address: Token address
            
        Returns:
            Token security data
        """
        # Check cache first
        cache_data = self.get_from_cache(token_address, "security")
        if cache_data:
            return cache_data
        
        # Use APIErrorHandler for robust error handling
        result = await APIErrorHandler.with_retry(
            self.get_token_security_from_solscan,
            token_address,
            max_retries=3
        )
        
        if result:
            # Cache the result
            self.add_to_cache(token_address, "security", result)
            return result
        
        # Return a basic result if all sources failed
        return {
            "address": token_address,
            "is_verified": False,
            "status": "error",
            "risk_level": 3,  # Neutral risk level when verification fails
            "risk_factors": ["Unable to verify token security"],
            "secure_factors": [],
            "source": "integrated_api"
        }
    
    async def get_token_security_from_solscan(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token security data from Solscan
        
        Args:
            token_address: Token address
            
        Returns:
            Token security data or None if failed
        """
        session = await self.ensure_session()
        
        # Base result
        result = {
            "address": token_address,
            "is_verified": False,
            "status": "pending",
            "risk_level": 5,  # Default to highest risk
            "risk_factors": [],
            "secure_factors": [],
            "metadata": {},
            "holders": {
                "count": 0,
                "top_holder_percentage": 0,
            },
            "source": "solscan"
        }
        
        # Get token metadata
        try:
            # Try token info endpoint
            url = "https://api.solscan.io/token/meta"
            params = {
                "tokenAddress": token_address
            }
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36",
                "Accept": "application/json",
                "Origin": "https://solscan.io",
                "Referer": "https://solscan.io/"
            }
            
            # Add API key if available
            if SOLSCAN_API_KEY:
                headers["Authorization"] = f"Bearer {SOLSCAN_API_KEY}"
            
            async with session.get(url, params=params, headers=headers) as response:
                if response.status == 200:
                    token_info = await response.json()
                    
                    # Extract metadata
                    result["metadata"] = {
                        "name": token_info.get("name", "Unknown"),
                        "symbol": token_info.get("symbol", "Unknown"),
                        "decimals": token_info.get("decimals", 0),
                        "supply": token_info.get("supply", 0),
                    }
                    
                    # Check if token is mintable
                    is_mintable = token_info.get("mintable", False)
                    if is_mintable:
                        result["risk_factors"].append("Token is mintable")
                    else:
                        result["secure_factors"].append("Token supply is fixed (not mintable)")
                else:
                    logger.warning(f"Solscan token info API error {response.status}: {await response.text()}")
        except Exception as e:
            logger.error(f"Error getting token info from Solscan: {str(e)}")
        
        # Get token holders
        try:
            url = "https://api.solscan.io/token/holders"
            params = {
                "tokenAddress": token_address,
                "limit": 10,
                "offset": 0
            }
            
            async with session.get(url, params=params, headers=headers) as response:
                if response.status == 200:
                    holders_data = await response.json()
                    
                    holders = holders_data.get("data", [])
                    holder_count = holders_data.get("total", 0)
                    result["holders"]["count"] = holder_count
                    
                    # Calculate top holder percentage
                    if holders and len(holders) > 0 and "metadata" in result and "supply" in result["metadata"]:
                        top_holder = holders[0]
                        top_amount = float(top_holder.get("amount", 0))
                        total_supply = float(result["metadata"]["supply"])
                        
                        if total_supply > 0:
                            top_holder_pct = (top_amount / total_supply) * 100
                            result["holders"]["top_holder_percentage"] = top_holder_pct
                            
                            # Check concentration risk
                            if top_holder_pct >= 35:
                                result["risk_factors"].append(f"High concentration: Top holder has {top_holder_pct:.2f}% of supply")
                            else:
                                result["secure_factors"].append(f"Good distribution: Top holder has {top_holder_pct:.2f}% of supply")
                else:
                    logger.warning(f"Solscan holders API error {response.status}: {await response.text()}")
        except Exception as e:
            logger.error(f"Error getting token holders from Solscan: {str(e)}")
        
        # Calculate overall risk level based on risk and secure factors
        risk_count = len(result["risk_factors"])
        secure_count = len(result["secure_factors"])
        
        if risk_count == 0 and secure_count > 0:
            result["risk_level"] = 1  # Lowest risk
        elif risk_count == 0 and secure_count == 0:
            result["risk_level"] = 3  # Neutral/unknown
        elif secure_count > risk_count:
            result["risk_level"] = 2  # Low risk
        elif secure_count == risk_count:
            result["risk_level"] = 3  # Moderate risk
        elif risk_count > 0 and "high concentration" in str(result["risk_factors"]).lower():
            result["risk_level"] = 4  # High risk due to concentration
        else:
            result["risk_level"] = 4  # High risk
        
        # Final verification result
        if result["risk_level"] <= 3:
            result["is_verified"] = True
            result["status"] = "verified"
        else:
            result["is_verified"] = False
            result["status"] = "rejected"
        
        return result
    
    async def get_trending_tokens(self, limit: int = 100) -> List[Dict[str, Any]]:
        """
        Get trending tokens with fallbacks
        
        Args:
            limit: Maximum number of tokens to retrieve
            
        Returns:
            List of trending tokens
        """
        # Use APIErrorHandler with fallbacks
        result = await APIErrorHandler.with_fallbacks(
            self.get_trending_tokens_from_dexscreener,
            [self.get_trending_tokens_from_birdeye],
            limit
        )
        
        return result or []
    
    async def get_trending_tokens_from_dexscreener(self, limit: int = 100) -> Optional[List[Dict[str, Any]]]:
        """
        Get trending tokens from DexScreener
        
        Args:
            limit: Maximum number of tokens to retrieve
            
        Returns:
            List of trending tokens or None if failed
        """
        session = await self.ensure_session()
        
        url = "https://api.dexscreener.com/latest/dex/search"
        params = {
            "q": "solana",
            "limit": limit
        }
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Origin": "https://dexscreener.com",
            "Referer": "https://dexscreener.com/"
        }
        
        try:
            async with session.get(url, params=params, headers=headers) as response:
                if response.status == 200:
                    data = await response.json()
                    if "pairs" in data:
                        # Convert to standardized format
                        trending_tokens = []
                        for pair in data["pairs"]:
                            if pair.get("chainId") == "solana":
                                token_address = pair.get("baseToken", {}).get("address")
                                if token_address:
                                    trending_tokens.append({
                                        "address": token_address,
                                        "name": pair.get("baseToken", {}).get("name", "Unknown"),
                                        "symbol": pair.get("baseToken", {}).get("symbol", "Unknown"),
                                        "price": float(pair.get("priceUsd", 0)),
                                        "volume_24h": float(pair.get("volume", {}).get("h24", 0)),
                                        "liquidity": float(pair.get("liquidity", {}).get("usd", 0)),
                                        "source": "dexscreener"
                                    })
                        
                        logger.info(f"Successfully got {len(trending_tokens)} trending tokens from DexScreener")
                        return trending_tokens
                    else:
                        logger.warning("No pairs found in DexScreener response")
                else:
                    logger.warning(f"DexScreener API error {response.status}: {await response.text()}")
        except Exception as e:
            logger.error(f"Error getting trending tokens from DexScreener: {str(e)}")
        
        return None
    
    async def get_trending_tokens_from_birdeye(self, limit: int = 100) -> Optional[List[Dict[str, Any]]]:
        """
        Get trending tokens from BirdEye
        
        Args:
            limit: Maximum number of tokens to retrieve
            
        Returns:
            List of trending tokens or None if failed
        """
        session = await self.ensure_session()
        
        url = "https://public-api.birdeye.so/v2/tokens/solana/new"  # New tokens endpoint
        params = {
            "limit": limit
        }
        headers = {
            "X-API-KEY": BIRDEYE_API_KEY,
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36",
            "Accept": "application/json",
            "Origin": "https://birdeye.so",
            "Referer": "https://birdeye.so/"
        }
        
        try:
            async with session.get(url, params=params, headers=headers) as response:
                if response.status == 200:
                    try:
                        data = await response.json()
                        if isinstance(data, dict) and "data" in data:
                            tokens = data["data"]
                            # Convert to standardized format
                            trending_tokens = []
                            for token in tokens:
                                if "address" in token:
                                    trending_tokens.append({
                                        "address": token.get("address"),
                                        "name": token.get("name", "Unknown"),
                                        "symbol": token.get("symbol", "Unknown"),
                                        "price": float(token.get("price", 0)),
                                        "volume_24h": float(token.get("volume24h", 0)),
                                        "source": "birdeye"
                                    })
                            
                            logger.info(f"Successfully got {len(trending_tokens)} trending tokens from BirdEye")
                            return trending_tokens
                        else:
                            logger.warning(f"Unexpected response format from BirdEye: {data}")
                    except aiohttp.ContentTypeError:
                        # The API might be returning HTML instead of JSON
                        logger.warning("BirdEye API returned non-JSON content")
                else:
                    logger.warning(f"BirdEye API error {response.status}: {await response.text()}")
        except Exception as e:
            logger.error(f"Error getting trending tokens from BirdEye: {str(e)}")
        
        return None

async def test_integrated_api():
    """Test the integrated token API"""
    logger.info("Testing Integrated Token API")
    
    api = IntegratedTokenAPI()
    
    try:
        # Test token price
        logger.info("Testing get_token_price...")
        # Test with BONK token
        token_address = "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"
        price_data = await api.get_token_price(token_address)
        if price_data:
            logger.info(f"✓ Successfully got price data for {token_address}")
            logger.info(f"  Source: {price_data.get('source')}")
            logger.info(f"  Price: ${price_data.get('price')}")
            logger.info(f"  Market Cap: ${price_data.get('market_cap')}")
            logger.info(f"  24h Volume: ${price_data.get('volume_24h')}")
        else:
            logger.error(f"✗ Failed to get price data for {token_address}")
        
        # Test token security
        logger.info("Testing get_token_security...")
        security_data = await api.get_token_security(token_address)
        if security_data:
            logger.info(f"✓ Successfully got security data for {token_address}")
            logger.info(f"  Source: {security_data.get('source')}")
            logger.info(f"  Verified: {security_data.get('is_verified')}")
            logger.info(f"  Risk Level: {security_data.get('risk_level')}")
            logger.info(f"  Risk Factors: {security_data.get('risk_factors')}")
            logger.info(f"  Secure Factors: {security_data.get('secure_factors')}")
        else:
            logger.error(f"✗ Failed to get security data for {token_address}")
        
        # Test trending tokens
        logger.info("Testing get_trending_tokens...")
        trending_tokens = await api.get_trending_tokens(limit=5)
        if trending_tokens:
            logger.info(f"✓ Successfully got {len(trending_tokens)} trending tokens")
            for i, token in enumerate(trending_tokens[:3]):
                logger.info(f"  Token {i+1}: {token.get('symbol')} - ${token.get('price')} - Source: {token.get('source')}")
        else:
            logger.error("✗ Failed to get trending tokens")
        
        # Close session
        await api.close()
        
        return True
    except Exception as e:
        logger.error(f"Error testing Integrated Token API: {str(e)}")
        await api.close()
        return False

if __name__ == "__main__":
    asyncio.run(test_integrated_api())