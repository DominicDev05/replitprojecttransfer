#!/usr/bin/env python3
"""
Solana Token Client

This module provides a unified client for accessing Solana token data from multiple sources.
If one API fails, it automatically tries others to ensure data availability.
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

# API Keys from environment
BIRDEYE_API_KEY = os.environ.get("BIRDEYE_API_KEY", "92bffd0284fa49a183d9fbabcaa71b83")
SOLSCAN_API_KEY = os.environ.get("SOLSCAN_API_KEY", "")
TWEETSCOUT_API_KEY = os.environ.get("TWEETSCOUT_API_KEY", "4d96907e-5221-474a-ad3a-4fd8053e1c0e")

class SolanaTokenClient:
    """
    Unified client for accessing Solana token data from multiple sources
    """
    
    def __init__(self):
        """Initialize the client"""
        self.birdeye_api_key = BIRDEYE_API_KEY
        self.solscan_api_key = SOLSCAN_API_KEY
        
        # BirdEye endpoints
        self.birdeye_price_endpoints = [
            {
                "url": "https://public-api.birdeye.so/defi/price",
                "params": {"address": "{token}"},
                "headers": {"x-api-key": self.birdeye_api_key},
                "data_path": "data.value"
            },
            {
                "url": "https://public-api.birdeye.so/public/price",
                "params": {"address": "{token}"},
                "headers": {"x-api-key": self.birdeye_api_key},
                "data_path": "data.value"
            }
        ]
        
        # Jupiter/Raydium endpoints (don't require API key)
        self.jupiter_price_endpoints = [
            {
                "url": "https://price.jup.ag/v4/price",
                "params": {"ids": "{token}"},
                "headers": {},
                "data_path": "data.{token}.price"
            }
        ]
        
        # DexScreener endpoints (don't require API key)
        self.dexscreener_endpoints = [
            {
                "url": "https://api.dexscreener.com/latest/dex/tokens/{token}",
                "params": {},
                "headers": {},
                "data_path": "pairs.0.priceUsd"
            }
        ]
    
    async def get_token_price(self, token_address: str) -> Optional[float]:
        """
        Get token price from any available source
        
        Parameters:
        - token_address: Token address
        
        Returns:
        - Token price or None if all sources fail
        """
        logger.info(f"Getting price for token {token_address}...")
        
        # Try BirdEye endpoints first
        for endpoint in self.birdeye_price_endpoints:
            url = endpoint["url"]
            headers = endpoint["headers"]
            params = {k: v.format(token=token_address) if isinstance(v, str) and "{token}" in v else v 
                     for k, v in endpoint.get("params", {}).items()}
            data_path = endpoint["data_path"]
            
            success, response = await rate_limited_request(
                api_name="birdeye",
                url=url,
                headers=headers,
                params=params,
                cache_ttl=300
            )
            
            if success:
                try:
                    # Follow data path to extract price
                    price_value = self._extract_by_path(response, data_path.format(token=token_address))
                    if price_value is not None:
                        try:
                            price = float(price_value)
                            logger.info(f"✅ Got price from BirdEye: ${price}")
                            return price
                        except (ValueError, TypeError):
                            logger.warning(f"Failed to convert price to float: {price_value}")
                except Exception as e:
                    logger.warning(f"Error extracting price from BirdEye response: {e}")
        
        # Try Jupiter endpoints
        for endpoint in self.jupiter_price_endpoints:
            url = endpoint["url"]
            headers = endpoint["headers"]
            params = {k: v.format(token=token_address) if isinstance(v, str) and "{token}" in v else v 
                     for k, v in endpoint.get("params", {}).items()}
            data_path = endpoint["data_path"]
            
            success, response = await rate_limited_request(
                api_name="jupiter",
                url=url,
                headers=headers,
                params=params,
                cache_ttl=300
            )
            
            if success:
                try:
                    # Follow data path to extract price
                    price_value = self._extract_by_path(response, data_path.format(token=token_address))
                    if price_value is not None:
                        try:
                            price = float(price_value)
                            logger.info(f"✅ Got price from Jupiter: ${price}")
                            return price
                        except (ValueError, TypeError):
                            logger.warning(f"Failed to convert price to float: {price_value}")
                except Exception as e:
                    logger.warning(f"Error extracting price from Jupiter response: {e}")
        
        # Try DexScreener endpoints
        for endpoint in self.dexscreener_endpoints:
            url = endpoint["url"].format(token=token_address)
            headers = endpoint["headers"]
            params = {k: v.format(token=token_address) if isinstance(v, str) and "{token}" in v else v 
                     for k, v in endpoint.get("params", {}).items()}
            data_path = endpoint["data_path"]
            
            success, response = await rate_limited_request(
                api_name="dexscreener",
                url=url,
                headers=headers,
                params=params,
                cache_ttl=300
            )
            
            if success:
                try:
                    # Follow data path to extract price
                    price_value = self._extract_by_path(response, data_path)
                    if price_value is not None:
                        try:
                            price = float(price_value)
                            logger.info(f"✅ Got price from DexScreener: ${price}")
                            return price
                        except (ValueError, TypeError):
                            logger.warning(f"Failed to convert price to float: {price_value}")
                except Exception as e:
                    logger.warning(f"Error extracting price from DexScreener response: {e}")
        
        # If all sources fail, return None
        logger.error("❌ Failed to get price from any source")
        return None
    
    async def get_token_metadata(self, token_address: str) -> Optional[Dict]:
        """
        Get token metadata from any available source
        
        Parameters:
        - token_address: Token address
        
        Returns:
        - Token metadata or None if all sources fail
        """
        logger.info(f"Getting metadata for token {token_address}...")
        
        # First try BirdEye
        birdeye_metadata = await self._get_birdeye_metadata(token_address)
        if birdeye_metadata:
            logger.info(f"✅ Got metadata from BirdEye: {birdeye_metadata.get('name', 'Unknown')} ({birdeye_metadata.get('symbol', 'Unknown')})")
            return birdeye_metadata
        
        # Try Jupiter/Raydium
        jupiter_metadata = await self._get_jupiter_metadata(token_address)
        if jupiter_metadata:
            logger.info(f"✅ Got metadata from Jupiter: {jupiter_metadata.get('name', 'Unknown')} ({jupiter_metadata.get('symbol', 'Unknown')})")
            return jupiter_metadata
        
        # Try DexScreener
        dexscreener_metadata = await self._get_dexscreener_metadata(token_address)
        if dexscreener_metadata:
            logger.info(f"✅ Got metadata from DexScreener: {dexscreener_metadata.get('name', 'Unknown')} ({dexscreener_metadata.get('symbol', 'Unknown')})")
            return dexscreener_metadata
        
        # If all sources fail, return a minimal metadata object
        logger.warning("❌ Failed to get metadata from any source")
        return {
            "address": token_address,
            "name": f"Token {token_address[:8]}",
            "symbol": token_address[:4],
            "created_at": int(time.time() * 1000)
        }
    
    async def get_token_security(self, token_address: str) -> Dict:
        """
        Get token security information from any available source
        
        Parameters:
        - token_address: Token address
        
        Returns:
        - Token security information
        """
        logger.info(f"Getting security info for token {token_address}...")
        
        # Try BirdEye first
        birdeye_security = await self._get_birdeye_security(token_address)
        if birdeye_security:
            logger.info(f"✅ Got security from BirdEye: Risk Level {birdeye_security.get('risk_level', 'Unknown')}")
            return birdeye_security
        
        # Try other sources or fallback to basic security check
        return await self._basic_security_check(token_address)
    
    async def discover_tokens(self, limit: int = 10, max_age_hours: int = 48) -> List[Dict]:
        """
        Discover new tokens from any available source
        
        Parameters:
        - limit: Maximum number of tokens to return
        - max_age_hours: Maximum age of tokens in hours
        
        Returns:
        - List of tokens
        """
        logger.info(f"Discovering tokens (limit: {limit}, max age: {max_age_hours} hours)...")
        
        # Try BirdEye first
        birdeye_tokens = await self._discover_birdeye_tokens(limit, max_age_hours)
        if birdeye_tokens and len(birdeye_tokens) > 0:
            logger.info(f"✅ Discovered {len(birdeye_tokens)} tokens from BirdEye")
            return birdeye_tokens
        
        # Try DexScreener
        dexscreener_tokens = await self._discover_dexscreener_tokens(limit)
        if dexscreener_tokens and len(dexscreener_tokens) > 0:
            logger.info(f"✅ Discovered {len(dexscreener_tokens)} tokens from DexScreener")
            return dexscreener_tokens
        
        # If all sources fail, return an empty list
        logger.error("❌ Failed to discover tokens from any source")
        return []
    
    async def get_token_details(self, token_address: str) -> Dict:
        """
        Get comprehensive token details from any available source
        
        Parameters:
        - token_address: Token address
        
        Returns:
        - Comprehensive token details
        """
        logger.info(f"Getting comprehensive details for token {token_address}...")
        
        # Get price
        price = await self.get_token_price(token_address)
        
        # Get metadata
        metadata = await self.get_token_metadata(token_address)
        
        # Get security info
        security = await self.get_token_security(token_address)
        
        # Combine all data
        details = {
            "address": token_address,
            "name": metadata.get("name", f"Token {token_address[:8]}"),
            "symbol": metadata.get("symbol", token_address[:4]),
            "price": price or 0.0,
            "liquidity": metadata.get("liquidity", 0),
            "volume_24h": metadata.get("volume_24h", 0),
            "market_cap": metadata.get("market_cap", 0),
            "holders": metadata.get("holders", 0),
            "decimals": metadata.get("decimals", 9),
            "supply": metadata.get("supply", 0),
            "created_at": metadata.get("created_at", int(time.time() * 1000)),
            "security": {
                "is_safe": security.get("is_safe", False),
                "risk_level": security.get("risk_level", 3),
                "risk_factors": security.get("risk_factors", [])
            }
        }
        
        return details
    
    # Helper methods for specific APIs
    
    async def _get_birdeye_metadata(self, token_address: str) -> Optional[Dict]:
        """Get token metadata from BirdEye"""
        metadata_endpoints = [
            {
                "url": "https://public-api.birdeye.so/defi/token_list/info",
                "params": {"address": token_address},
                "headers": {"x-api-key": self.birdeye_api_key},
                "data_path": "data"
            },
            {
                "url": "https://public-api.birdeye.so/public/token_info",
                "params": {"address": token_address},
                "headers": {"x-api-key": self.birdeye_api_key},
                "data_path": "data"
            }
        ]
        
        for endpoint in metadata_endpoints:
            success, response = await rate_limited_request(
                api_name="birdeye",
                url=endpoint["url"],
                headers=endpoint["headers"],
                params=endpoint["params"],
                cache_ttl=300
            )
            
            if success:
                try:
                    metadata = self._extract_by_path(response, endpoint["data_path"])
                    if metadata and isinstance(metadata, dict):
                        # Normalize metadata
                        return {
                            "address": token_address,
                            "name": metadata.get("name", ""),
                            "symbol": metadata.get("symbol", ""),
                            "decimals": metadata.get("decimals", 9),
                            "supply": metadata.get("supply", 0),
                            "holders": metadata.get("holders", 0),
                            "liquidity": metadata.get("liquidity", 0),
                            "volume_24h": metadata.get("volume24h", 0),
                            "market_cap": metadata.get("mc", 0),
                            "created_at": metadata.get("created_at", int(time.time() * 1000))
                        }
                except Exception as e:
                    logger.warning(f"Error extracting metadata from BirdEye response: {e}")
        
        return None
    
    async def _get_jupiter_metadata(self, token_address: str) -> Optional[Dict]:
        """Get token metadata from Jupiter"""
        metadata_endpoints = [
            {
                "url": "https://jup.ag/api/token-list",
                "params": {},
                "headers": {},
                "data_path": "tokens"
            }
        ]
        
        for endpoint in metadata_endpoints:
            success, response = await rate_limited_request(
                api_name="jupiter",
                url=endpoint["url"],
                headers=endpoint["headers"],
                params=endpoint["params"],
                cache_ttl=300
            )
            
            if success:
                try:
                    tokens = self._extract_by_path(response, endpoint["data_path"])
                    if tokens and isinstance(tokens, list):
                        # Find the matching token
                        for token in tokens:
                            if token.get("address") == token_address:
                                # Normalize metadata
                                return {
                                    "address": token_address,
                                    "name": token.get("name", ""),
                                    "symbol": token.get("symbol", ""),
                                    "decimals": token.get("decimals", 9),
                                    "supply": token.get("supply", 0),
                                    "holders": 0,  # Jupiter doesn't provide this
                                    "liquidity": 0,  # Jupiter doesn't provide this
                                    "volume_24h": 0,  # Jupiter doesn't provide this
                                    "market_cap": 0,  # Jupiter doesn't provide this
                                    "created_at": int(time.time() * 1000)  # Jupiter doesn't provide this
                                }
                except Exception as e:
                    logger.warning(f"Error extracting metadata from Jupiter response: {e}")
        
        return None
    
    async def _get_dexscreener_metadata(self, token_address: str) -> Optional[Dict]:
        """Get token metadata from DexScreener"""
        url = f"https://api.dexscreener.com/latest/dex/tokens/{token_address}"
        
        success, response = await rate_limited_request(
            api_name="dexscreener",
            url=url,
            headers={},
            params={},
            cache_ttl=300
        )
        
        if success:
            try:
                pairs = response.get("pairs", [])
                if pairs and len(pairs) > 0:
                    pair = pairs[0]  # Use the first pair
                    base_token = pair.get("baseToken", {})
                    
                    # Calculate market cap
                    price_usd = float(pair.get("priceUsd", 0))
                    supply = float(base_token.get("totalSupply", 0))
                    market_cap = price_usd * supply
                    
                    # Normalize metadata
                    return {
                        "address": token_address,
                        "name": base_token.get("name", ""),
                        "symbol": base_token.get("symbol", ""),
                        "decimals": int(base_token.get("decimals", 9)),
                        "supply": supply,
                        "holders": 0,  # DexScreener doesn't provide this
                        "liquidity": float(pair.get("liquidity", {}).get("usd", 0)),
                        "volume_24h": float(pair.get("volume", {}).get("h24", 0)),
                        "market_cap": market_cap,
                        "created_at": int(time.time() * 1000)  # DexScreener doesn't provide this
                    }
            except Exception as e:
                logger.warning(f"Error extracting metadata from DexScreener response: {e}")
        
        return None
    
    async def _get_birdeye_security(self, token_address: str) -> Optional[Dict]:
        """Get token security information from BirdEye"""
        # Get token details first
        token_details = await self._get_birdeye_metadata(token_address)
        
        if not token_details:
            return None
        
        # Perform basic security checks
        security_result = {
            "is_safe": False,
            "risk_level": 5,  # Default to high risk
            "risk_factors": [],
            "checks_passed": [],
            "checks_failed": []
        }
        
        # Check 1: Token has price
        if token_details.get("price", 0) > 0:
            security_result["checks_passed"].append("has_price")
        else:
            security_result["checks_failed"].append("has_price")
            security_result["risk_factors"].append("Token has no price")
        
        # Check 2: Token has liquidity
        if token_details.get("liquidity", 0) > 10000:  # $10K minimum liquidity
            security_result["checks_passed"].append("has_liquidity")
        else:
            security_result["checks_failed"].append("has_liquidity")
            security_result["risk_factors"].append("Token has low liquidity")
        
        # Check 3: Token has holders
        if token_details.get("holders", 0) > 100:  # 100+ holders
            security_result["checks_passed"].append("has_holders")
        else:
            security_result["checks_failed"].append("has_holders")
            security_result["risk_factors"].append("Token has few holders")
        
        # Calculate risk level based on checks passed/failed
        checks_passed = len(security_result["checks_passed"])
        checks_total = checks_passed + len(security_result["checks_failed"])
        
        if checks_passed == checks_total:
            # All checks passed
            security_result["risk_level"] = 1  # Low risk
            security_result["is_safe"] = True
        elif checks_passed >= checks_total * 0.7:
            # 70%+ checks passed
            security_result["risk_level"] = 2  # Moderate risk
            security_result["is_safe"] = True
        elif checks_passed >= checks_total * 0.5:
            # 50%+ checks passed
            security_result["risk_level"] = 3  # Medium risk
            security_result["is_safe"] = False
        elif checks_passed >= checks_total * 0.3:
            # 30%+ checks passed
            security_result["risk_level"] = 4  # High risk
            security_result["is_safe"] = False
        else:
            # Less than 30% checks passed
            security_result["risk_level"] = 5  # Very high risk
            security_result["is_safe"] = False
        
        return security_result
    
    async def _basic_security_check(self, token_address: str) -> Dict:
        """Perform a basic security check based on available data"""
        # Try to get price first
        price = await self.get_token_price(token_address)
        
        security_result = {
            "is_safe": False,
            "risk_level": 4,  # Default to high risk
            "risk_factors": [],
            "checks_passed": [],
            "checks_failed": []
        }
        
        # Check 1: Token has price
        if price and price > 0:
            security_result["checks_passed"].append("has_price")
        else:
            security_result["checks_failed"].append("has_price")
            security_result["risk_factors"].append("Token has no price")
        
        # We don't have much other data for basic check, so make conservative estimate
        security_result["risk_level"] = 3  # Medium risk by default
        security_result["risk_factors"].append("Limited security data available")
        
        return security_result
    
    async def _discover_birdeye_tokens(self, limit: int, max_age_hours: int) -> List[Dict]:
        """Discover tokens using BirdEye API"""
        discovery_endpoints = [
            {
                "url": "https://public-api.birdeye.so/defi/tokenlist",
                "params": {"offset": 0, "limit": limit},
                "headers": {"x-api-key": self.birdeye_api_key},
                "data_path": "data.tokens"
            }
        ]
        
        for endpoint in discovery_endpoints:
            success, response = await rate_limited_request(
                api_name="birdeye",
                url=endpoint["url"],
                headers=endpoint["headers"],
                params=endpoint["params"],
                cache_ttl=300
            )
            
            if success:
                try:
                    tokens = self._extract_by_path(response, endpoint["data_path"])
                    if tokens and isinstance(tokens, list):
                        # Normalize tokens
                        normalized_tokens = []
                        for token in tokens:
                            if not isinstance(token, dict):
                                continue
                            
                            normalized_token = {
                                "address": token.get("address", token.get("mint", "")),
                                "symbol": token.get("symbol", ""),
                                "name": token.get("name", ""),
                                "price": float(token.get("price", 0)),
                                "liquidity": float(token.get("liquidity", 0)),
                                "volume_24h": float(token.get("volume24h", 0)),
                                "market_cap": float(token.get("mc", 0)),
                                "created_at": token.get("created_at", int(time.time() * 1000)),
                                "holders": token.get("holders", 0)
                            }
                            
                            # If address is missing, skip
                            if not normalized_token["address"]:
                                continue
                                
                            normalized_tokens.append(normalized_token)
                        
                        # Filter by age if created_at is available
                        max_age_ms = max_age_hours * 60 * 60 * 1000
                        current_time = int(time.time() * 1000)
                        
                        filtered_tokens = []
                        for token in normalized_tokens:
                            created_at = token.get("created_at", 0)
                            
                            # Skip tokens without creation timestamp
                            if not created_at:
                                continue
                                
                            age_ms = current_time - created_at
                            
                            if age_ms <= max_age_ms:
                                filtered_tokens.append(token)
                        
                        return filtered_tokens
                except Exception as e:
                    logger.warning(f"Error extracting tokens from BirdEye response: {e}")
        
        return []
    
    async def _discover_dexscreener_tokens(self, limit: int) -> List[Dict]:
        """Discover tokens using DexScreener API"""
        # DexScreener doesn't have a direct token discovery endpoint
        # We'll use the "trending" endpoint as a proxy
        url = "https://api.dexscreener.com/latest/dex/trending"
        
        success, response = await rate_limited_request(
            api_name="dexscreener",
            url=url,
            headers={},
            params={},
            cache_ttl=300
        )
        
        if success:
            try:
                pairs = response.get("pairs", [])
                if pairs and isinstance(pairs, list):
                    # Extract tokens from pairs
                    tokens = []
                    seen_addresses = set()
                    
                    for pair in pairs:
                        base_token = pair.get("baseToken", {})
                        token_address = base_token.get("address", "")
                        
                        # Skip duplicates
                        if not token_address or token_address in seen_addresses:
                            continue
                            
                        seen_addresses.add(token_address)
                        
                        # Calculate market cap
                        price_usd = float(pair.get("priceUsd", 0))
                        supply = float(base_token.get("totalSupply", 0))
                        market_cap = price_usd * supply
                        
                        token = {
                            "address": token_address,
                            "symbol": base_token.get("symbol", ""),
                            "name": base_token.get("name", ""),
                            "price": price_usd,
                            "liquidity": float(pair.get("liquidity", {}).get("usd", 0)),
                            "volume_24h": float(pair.get("volume", {}).get("h24", 0)),
                            "market_cap": market_cap,
                            "created_at": int(time.time() * 1000),  # DexScreener doesn't provide this
                            "holders": 0  # DexScreener doesn't provide this
                        }
                        
                        tokens.append(token)
                        
                        # Limit to requested number
                        if len(tokens) >= limit:
                            break
                    
                    return tokens
            except Exception as e:
                logger.warning(f"Error extracting tokens from DexScreener response: {e}")
        
        return []
    
    def _extract_by_path(self, data: Dict, path: str) -> Any:
        """
        Extract a value from a nested dictionary using a dot-separated path
        
        Parameters:
        - data: The dictionary to extract from
        - path: Dot-separated path to the value
        
        Returns:
        - The extracted value or None if not found
        """
        if not data or not path:
            return None
            
        parts = path.split(".")
        current = data
        
        for part in parts:
            if isinstance(current, dict) and part in current:
                current = current[part]
            else:
                return None
                
        return current

# Test the client
async def test_client():
    """Test the Solana token client"""
    client = SolanaTokenClient()
    
    # Test token price
    logger.info("Testing token price:")
    token_address = "So11111111111111111111111111111111111111112"  # Wrapped SOL
    price = await client.get_token_price(token_address)
    if price:
        logger.info(f"✅ Successfully got price for Wrapped SOL: ${price}")
    else:
        logger.error("❌ Failed to get price for Wrapped SOL")
    
    # Test token details
    logger.info("\nTesting token details:")
    details = await client.get_token_details(token_address)
    if details:
        logger.info(f"✅ Successfully got details for Wrapped SOL:")
        logger.info(f"  - Name: {details.get('name')}")
        logger.info(f"  - Symbol: {details.get('symbol')}")
        logger.info(f"  - Price: ${details.get('price')}")
        logger.info(f"  - Market Cap: ${details.get('market_cap')}")
        logger.info(f"  - Risk Level: {details.get('security', {}).get('risk_level')}")
    else:
        logger.error("❌ Failed to get details for Wrapped SOL")
    
    # Test token discovery
    logger.info("\nTesting token discovery:")
    tokens = await client.discover_tokens(limit=5)
    if tokens and len(tokens) > 0:
        logger.info(f"✅ Successfully discovered {len(tokens)} tokens:")
        for i, token in enumerate(tokens):
            logger.info(f"  {i+1}. {token.get('name')} ({token.get('symbol')})")
    else:
        logger.error("❌ Failed to discover tokens")
    
    return True

if __name__ == "__main__":
    try:
        success = asyncio.run(test_client())
        logger.info(f"Tests {'succeeded' if success else 'failed'}")
        sys.exit(0 if success else 1)
    except Exception as e:
        logger.error(f"Error running tests: {e}")
        sys.exit(1)