#!/usr/bin/env python3
"""
DexScreener GraphQL Client

This module provides a powerful GraphQL-based discovery client for finding
new tokens on Solana with precise filtering capabilities.
"""

import os
import time
import json
import asyncio
import logging
import random
from typing import Dict, Any, List, Optional, Set

import aiohttp

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("dexscreener_graphql")

class DexScreenerGraphQLClient:
    """
    GraphQL client for DexScreener that enables advanced token discovery
    with precise filtering capabilities.
    """
    
    def __init__(self):
        """Initialize the DexScreener GraphQL client"""
        self.base_url = "https://api.dexscreener.com/graphql"
        self.session = None
        self.cache = {}
        self.cache_file = "dexscreener_graphql_cache.json"
        self.last_cache_save = 0
        self.discovery_tokens = set()  # Track tokens we've already seen
        self.discovery_tokens_file = "graphql_discovery_tokens.json"
        self._load_discovery_tokens()
        self._load_cache()
    
    def _load_cache(self) -> None:
        """Load cache from file"""
        try:
            with open(self.cache_file, "r") as f:
                self.cache = json.load(f)
            logger.info(f"Loaded {len(self.cache)} items from cache")
        except (FileNotFoundError, json.JSONDecodeError):
            logger.info("No valid cache found, starting fresh")
            self.cache = {}
    
    def _save_cache(self) -> None:
        """Save cache to file"""
        current_time = time.time()
        # Only save cache at most once every 60 seconds
        if current_time - self.last_cache_save < 60:
            return
        
        with open(self.cache_file, "w") as f:
            json.dump(self.cache, f)
        self.last_cache_save = current_time
        logger.info(f"Saved {len(self.cache)} items to cache")
    
    def _load_discovery_tokens(self) -> None:
        """Load set of discovery tokens we've already seen"""
        try:
            with open(self.discovery_tokens_file, "r") as f:
                self.discovery_tokens = set(json.load(f))
            logger.info(f"Loaded {len(self.discovery_tokens)} discovery tokens")
        except (FileNotFoundError, json.JSONDecodeError):
            logger.info("No discovery tokens file found, starting fresh")
            self.discovery_tokens = set()
    
    def _save_discovery_tokens(self) -> None:
        """Save discovery tokens to file"""
        with open(self.discovery_tokens_file, "w") as f:
            json.dump(list(self.discovery_tokens), f)
        logger.info(f"Saved {len(self.discovery_tokens)} discovery tokens")
    
    def _get_from_cache(self, key: str) -> Optional[Any]:
        """
        Get a value from cache.
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None if not found or expired
        """
        if key not in self.cache:
            return None
        
        cached_item = self.cache[key]
        if cached_item["expires"] < time.time():
            # Cache expired
            del self.cache[key]
            return None
        
        return cached_item["value"]
    
    def _add_to_cache(self, key: str, value: Any, ttl: int = 300) -> None:
        """
        Add a value to cache.
        
        Args:
            key: Cache key
            value: Value to cache
            ttl: Time to live in seconds (default: 5 minutes)
        """
        self.cache[key] = {
            "value": value,
            "expires": time.time() + ttl
        }
        
        # Save cache periodically
        self._save_cache()
    
    async def ensure_session(self) -> None:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
    
    async def close(self) -> None:
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
    
    async def execute_query(self, query: str, variables: Dict[str, Any] = None) -> Optional[Dict[str, Any]]:
        """
        Execute a GraphQL query.
        
        Args:
            query: GraphQL query
            variables: Query variables
            
        Returns:
            Query result or None on failure
        """
        # Create cache key
        cache_key = f"query:{query}:{json.dumps(variables or {})}"
        
        # Check cache
        cached_result = self._get_from_cache(cache_key)
        if cached_result is not None:
            logger.info("Using cached GraphQL result")
            return cached_result
        
        # Ensure session
        await self.ensure_session()
        
        # Prepare request
        payload = {
            "query": query,
            "variables": variables or {}
        }
        
        try:
            # Execute request
            async with self.session.post(self.base_url, json=payload) as response:
                if response.status != 200:
                    logger.error(f"GraphQL query failed with status {response.status}: {await response.text()}")
                    return None
                
                result = await response.json()
                
                if "errors" in result:
                    logger.error(f"GraphQL query returned errors: {result['errors']}")
                    return None
                
                # Cache result
                self._add_to_cache(cache_key, result, ttl=300)  # Cache for 5 minutes
                
                return result
        except Exception as e:
            logger.error(f"Error executing GraphQL query: {e}")
            return None
    
    async def find_new_tokens(self, max_age_hours: float = 48, 
                              min_market_cap: float = 30000, 
                              max_market_cap: float = 15000000,
                              min_liquidity: float = 10000,
                              min_volume_usd_24h: float = 1000,
                              limit: int = 50) -> List[Dict[str, Any]]:
        """
        Find new tokens using GraphQL with precise filtering.
        
        Args:
            max_age_hours: Maximum age of tokens in hours
            min_market_cap: Minimum market cap in USD
            max_market_cap: Maximum market cap in USD
            min_liquidity: Minimum liquidity in USD
            min_volume_usd_24h: Minimum 24h volume in USD
            limit: Maximum number of tokens to return
            
        Returns:
            List of new tokens matching criteria
        """
        # Calculate timestamp for max age
        current_time = time.time()
        min_created_timestamp = int((current_time - (max_age_hours * 3600)) * 1000)  # Convert to milliseconds
        
        # GraphQL query for finding new tokens with specific criteria
        query = """
        query GetNewPairs($chainId: String!, $minCreatedAt: Float!, $minLiquidity: Float!, $minVolumeUsd24h: Float!, $limit: Int!) {
          searchPairs(
            chainId: $chainId,
            minCreatedAt: $minCreatedAt,
            minLiquidity: $minLiquidity,
            minVolumeUsd24h: $minVolumeUsd24h,
            limit: $limit,
            sort: CREATED_AT_DESC
          ) {
            pairs {
              chainId
              dexId
              url
              pairAddress
              baseToken {
                address
                name
                symbol
              }
              quoteToken {
                address
                name
                symbol
              }
              priceUsd
              priceNative
              liquidity {
                usd
                base
                quote
              }
              volume {
                h24
                h6
                h1
                m5
              }
              priceChange {
                h24
                h6
                h1
                m5
              }
              txns {
                h24 {
                  buys
                  sells
                }
                h6 {
                  buys
                  sells
                }
                h1 {
                  buys
                  sells
                }
                m5 {
                  buys
                  sells
                }
              }
              fdv
              createdAt
            }
            totalItems
          }
        }
        """
        
        variables = {
            "chainId": "solana",
            "minCreatedAt": float(min_created_timestamp),
            "minLiquidity": float(min_liquidity),
            "minVolumeUsd24h": float(min_volume_usd_24h),
            "limit": limit
        }
        
        # Execute query
        result = await self.execute_query(query, variables)
        if not result or "data" not in result or "searchPairs" not in result["data"]:
            logger.error("Failed to get new pairs from GraphQL")
            return []
        
        # Extract pairs
        pairs_data = result["data"]["searchPairs"]["pairs"]
        logger.info(f"Found {len(pairs_data)} pairs from GraphQL query")
        
        # Convert to our token format and filter by market cap
        new_tokens = []
        for pair in pairs_data:
            # Use FDV (fully diluted valuation) as market cap
            market_cap = pair.get("fdv", 0)
            
            # Skip if market cap is outside our range
            if market_cap < min_market_cap or market_cap > max_market_cap:
                continue
                
            # Get token details
            base_token = pair["baseToken"]
            token_address = base_token["address"]
            
            # Skip if we've already seen this token
            if token_address in self.discovery_tokens:
                continue
            
            # Extract creation time
            created_at = pair.get("createdAt", 0) / 1000  # Convert from milliseconds to seconds
            age_hours = (current_time - created_at) / 3600
            
            # Format token data
            token_data = {
                "address": token_address,
                "name": base_token["name"],
                "symbol": base_token["symbol"],
                "pair_address": pair["pairAddress"],
                "price": float(pair.get("priceUsd", 0)),
                "market_cap": market_cap,
                "liquidity_usd": pair["liquidity"]["usd"],
                "volume_24h": pair["volume"]["h24"],
                "volume_1h": pair["volume"]["h1"],
                "volume_5m": pair["volume"]["m5"],
                "created_at": created_at,
                "age_hours": age_hours,
                "dex": pair["dexId"],
                "chain_id": "solana",
                "discovered_at": current_time
            }
            
            # Add to list of new tokens
            new_tokens.append(token_data)
            
            # Mark as processed
            self.discovery_tokens.add(token_address)
        
        # Save processed tokens
        self._save_discovery_tokens()
        
        # Log results
        if new_tokens:
            logger.info(f"Found {len(new_tokens)} new tokens using GraphQL:")
            for token in new_tokens:
                logger.info(f"- {token['symbol']} ({token['address']}) - Age: {token['age_hours']:.1f}h, MC: ${token['market_cap']:,.0f}, Vol: ${token['volume_5m']:,.0f}")
        else:
            logger.info("No new tokens found using GraphQL")
        
        return new_tokens
    
    async def get_token_details(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get detailed information about a token.
        
        Args:
            token_address: Token address
            
        Returns:
            Token details or None on failure
        """
        query = """
        query GetTokenDetails($tokenAddress: String!, $chainId: String!) {
          getToken(tokenAddress: $tokenAddress, chainId: $chainId) {
            chainId
            address
            name
            symbol
            creator
            totalSupply
            decimals
            holders
            createdAt
            priceUsd
            marketCap
            fdv
            volume24h
            liquidity
            txns24h
            pairs {
              pairAddress
              dexId
              liquidity {
                usd
              }
              volume {
                h24
                h1
                m5
              }
            }
          }
        }
        """
        
        variables = {
            "tokenAddress": token_address,
            "chainId": "solana"
        }
        
        # Execute query
        result = await self.execute_query(query, variables)
        if not result or "data" not in result or "getToken" not in result["data"]:
            logger.error(f"Failed to get token details for {token_address}")
            return None
        
        # Extract token data
        token_data = result["data"]["getToken"]
        
        # Format token data
        return {
            "address": token_data["address"],
            "name": token_data["name"],
            "symbol": token_data["symbol"],
            "price": float(token_data.get("priceUsd", 0)),
            "market_cap": token_data.get("marketCap", 0),
            "liquidity_usd": token_data.get("liquidity", 0),
            "volume_24h": token_data.get("volume24h", 0),
            "created_at": token_data.get("createdAt", 0) / 1000,  # Convert from milliseconds to seconds
            "age_hours": (time.time() - token_data.get("createdAt", 0) / 1000) / 3600,
            "dex": token_data["pairs"][0]["dexId"] if token_data.get("pairs") else "unknown",
            "chain_id": "solana",
            "discovered_at": time.time()
        }
        
async def test_client():
    """Test the DexScreener GraphQL client"""
    client = DexScreenerGraphQLClient()
    
    try:
        # Find new tokens
        print("\nFinding new tokens...")
        tokens = await client.find_new_tokens(max_age_hours=48)
        
        print(f"Found {len(tokens)} new tokens")
        for i, token in enumerate(tokens[:5]):  # Show first 5 tokens
            print(f"\nToken {i+1}: {token['name']} ({token['symbol']})")
            print(f"Address: {token['address']}")
            print(f"Market Cap: ${token['market_cap']:,}")
            print(f"Age: {token['age_hours']:.1f} hours")
            print(f"5min Volume: ${token['volume_5m']:,}")
            
        # Get token details for the first token
        if tokens:
            print(f"\nGetting details for {tokens[0]['symbol']}...")
            details = await client.get_token_details(tokens[0]['address'])
            print(json.dumps(details, indent=2))
    finally:
        await client.close()

if __name__ == "__main__":
    asyncio.run(test_client())