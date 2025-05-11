"""
Helius API Token Discovery

This module uses the Helius API to discover new tokens by monitoring recent Solana blockchain activity.
It complements the DexScreener discovery by finding tokens that might not yet be listed on DEXes.
"""

import os
import json
import logging
import asyncio
import time
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Set

import aiohttp

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("helius_discovery.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("helius_discovery")

# Constants
HELIUS_API_KEY = os.environ.get("HELIUS_API_KEY")
HELIUS_BASE_URL = "https://api.helius.xyz/v0"
CACHE_DIR = "data"
TOKENS_CACHE_FILE = os.path.join(CACHE_DIR, "helius_discovered_tokens.json")
MAX_AGE_HOURS = 48  # Only include tokens less than 48 hours old

# Ensure cache directory exists
os.makedirs(CACHE_DIR, exist_ok=True)

class HeliusDiscovery:
    """
    Uses Helius API to discover new tokens on Solana
    """
    
    def __init__(self):
        """Initialize the Helius discovery module"""
        self.api_key = HELIUS_API_KEY
        self.session = None
        self.cached_tokens = self._load_cached_tokens()
        
    def _load_cached_tokens(self) -> Dict[str, Any]:
        """Load cached tokens from disk"""
        try:
            if os.path.exists(TOKENS_CACHE_FILE):
                with open(TOKENS_CACHE_FILE, 'r') as f:
                    data = json.load(f)
                    logger.info(f"Loaded {len(data)} cached tokens from {TOKENS_CACHE_FILE}")
                    return data
        except Exception as e:
            logger.error(f"Error loading cached tokens: {e}")
        
        return {}
    
    def _save_cached_tokens(self):
        """Save cached tokens to disk"""
        try:
            with open(TOKENS_CACHE_FILE, 'w') as f:
                json.dump(self.cached_tokens, f, indent=2)
            logger.info(f"Saved {len(self.cached_tokens)} tokens to cache")
        except Exception as e:
            logger.error(f"Error saving cached tokens: {e}")
    
    async def ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20))
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None
    
    async def discover_tokens(self) -> List[Dict[str, Any]]:
        """
        Discover new tokens using Helius API
        
        Returns:
            List of token data
        """
        if not self.api_key:
            logger.warning("Helius API key not found. Set HELIUS_API_KEY environment variable.")
            return []
        
        await self.ensure_session()
        
        all_tokens = []
        seen_addresses = set()
        
        # Attempt different methods to find new tokens
        methods = [
            self._get_recent_token_mints,
            self._get_top_transactions,
            self._get_trending_mints
        ]
        
        for method in methods:
            try:
                tokens = await method()
                for token in tokens:
                    address = token.get("address")
                    if address and address not in seen_addresses:
                        all_tokens.append(token)
                        seen_addresses.add(address)
                
                logger.info(f"Found {len(tokens)} tokens via {method.__name__}")
            except Exception as e:
                logger.error(f"Error in {method.__name__}: {e}")
        
        # Normalize and filter tokens
        result = await self._normalize_tokens(all_tokens)
        
        # Update cache with new tokens
        for token in result:
            address = token.get("address")
            if address:
                self.cached_tokens[address] = token
        
        self._save_cached_tokens()
        
        logger.info(f"Discovered {len(result)} tokens via Helius API")
        return result
    
    async def _get_recent_token_mints(self) -> List[Dict[str, Any]]:
        """
        Get recent token mint transactions from Helius
        
        Returns:
            List of token data
        """
        # Ensure we have an active session
        await self.ensure_session()
        
        url = f"{HELIUS_BASE_URL}/tokens"
        params = {"api-key": self.api_key}
        
        payload = {
            "query": {
                "types": ["fungible"],
                "mintAccounts": [],
                "limit": 50
            }
        }
        
        if not self.session:
            logger.error("Session is not initialized in _get_recent_token_mints")
            return []
            
        async with self.session.post(url, json=payload, params=params) as response:
            if response.status == 200:
                data = await response.json()
                return data
            else:
                response_text = await response.text()
                logger.error(f"Error from Helius API: {response.status} - {response_text}")
                return []
    
    async def _get_top_transactions(self) -> List[Dict[str, Any]]:
        """
        Get top transactions to identify new tokens
        
        Returns:
            List of token data
        """
        # Ensure we have an active session
        await self.ensure_session()
        
        url = f"{HELIUS_BASE_URL}/addresses/transactions"
        params = {"api-key": self.api_key}
        
        # Sample of active addresses to monitor
        addresses = [
            "8JUjWjAyXTMB4ZXcV7nk3p6Gg1fWAAoSck4b5tqNfY7P",  # Jupiter
            "JUP4Fb2cqiRUcaTHdrPC8h2gNsA2ETXiPDD33WcGuJB",   # Jupiter v4 Program
            "So11111111111111111111111111111111111111112"    # Wrapped SOL
        ]
        
        if not self.session:
            logger.error("Session is not initialized in _get_top_transactions")
            return []
            
        tokens = []
        for address in addresses:
            payload = {
                "query": {
                    "limit": 20,
                    "address": address
                }
            }
            
            async with self.session.post(url, json=payload, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    # Extract any mint addresses mentioned in transactions
                    for tx in data:
                        if "tokenTransfers" in tx:
                            for transfer in tx["tokenTransfers"]:
                                if "mint" in transfer:
                                    tokens.append({
                                        "address": transfer["mint"],
                                        "created_at": tx.get("timestamp", int(time.time() * 1000))
                                    })
                else:
                    response_text = await response.text()
                    logger.error(f"Error from Helius API: {response.status} - {response_text}")
        
        return tokens
    
    async def _get_trending_mints(self) -> List[Dict[str, Any]]:
        """
        Get trending mints based on recent activity
        
        Returns:
            List of token data
        """
        # Ensure we have an active session
        await self.ensure_session()
        
        url = f"{HELIUS_BASE_URL}/token-metrics"
        params = {"api-key": self.api_key}
        
        payload = {
            "query": {
                "timeframe": "1d",
                "top": 30
            }
        }
        
        if not self.session:
            logger.error("Session is not initialized in _get_trending_mints")
            return []
            
        async with self.session.post(url, json=payload, params=params) as response:
            if response.status == 200:
                data = await response.json()
                
                # Extract tokens with recent activity
                tokens = []
                for item in data:
                    if "mint" in item:
                        tokens.append({
                            "address": item["mint"],
                            "volume": item.get("volume", 0),
                            "created_at": int(time.time() * 1000)  # Use current time as fallback
                        })
                
                return tokens
            else:
                response_text = await response.text()
                logger.error(f"Error from Helius API: {response.status} - {response_text}")
                return []
    
    async def _get_token_metadata(self, address: str) -> Dict[str, Any]:
        """
        Get token metadata from Helius
        
        Args:
            address: Token mint address
            
        Returns:
            Token metadata
        """
        # Check if we have it in cache first
        if address in self.cached_tokens:
            if "metadata" in self.cached_tokens[address]:
                return self.cached_tokens[address]["metadata"]
        
        # Ensure we have an active session
        await self.ensure_session()
        
        url = f"{HELIUS_BASE_URL}/tokens"
        params = {"api-key": self.api_key}
        
        payload = {
            "query": {
                "mintAccounts": [address]
            }
        }
        
        if not self.session:
            logger.error("Session is not initialized in _get_token_metadata")
            return {}
            
        async with self.session.post(url, json=payload, params=params) as response:
            if response.status == 200:
                data = await response.json()
                if data and isinstance(data, list) and len(data) > 0:
                    return data[0]
            
            return {}
    
    async def _get_creation_timestamp(self, address: str) -> Optional[int]:
        """
        Get creation timestamp for a token
        
        Args:
            address: Token mint address
            
        Returns:
            Unix timestamp in milliseconds or None
        """
        # Check if we have it in cache first
        if address in self.cached_tokens:
            if "created_at" in self.cached_tokens[address]:
                return self.cached_tokens[address]["created_at"]
        
        # Ensure we have an active session
        await self.ensure_session()
        
        url = f"{HELIUS_BASE_URL}/addresses/{address}/transactions"
        params = {"api-key": self.api_key}
        
        payload = {
            "query": {
                "limit": 1,
                "order": "asc"  # Get oldest first
            }
        }
        
        if not self.session:
            logger.error("Session is not initialized in _get_creation_timestamp")
            return None
            
        async with self.session.post(url, json=payload, params=params) as response:
            if response.status == 200:
                data = await response.json()
                if data and isinstance(data, list) and len(data) > 0:
                    return data[0].get("timestamp")
        
        return None
    
    async def _normalize_tokens(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Normalize and filter token data
        
        Args:
            tokens: List of token data from various sources
            
        Returns:
            List of normalized token data
        """
        normalized = []
        seen_addresses = set()
        current_time = int(time.time() * 1000)  # Current time in ms
        
        for token in tokens:
            try:
                address = token.get("address")
                if not address or address in seen_addresses:
                    continue
                
                seen_addresses.add(address)
                
                # Get metadata and creation timestamp
                metadata = await self._get_token_metadata(address)
                created_at = token.get("created_at") or await self._get_creation_timestamp(address)
                
                if not created_at:
                    # Skip tokens with unknown creation time
                    continue
                
                # Calculate age in hours
                age_hours = (current_time - created_at) / (1000 * 60 * 60)
                
                # Only include tokens less than MAX_AGE_HOURS old
                if age_hours > MAX_AGE_HOURS:
                    continue
                
                # Normalize data
                normalized_token = {
                    "address": address,
                    "symbol": metadata.get("symbol") or token.get("symbol", ""),
                    "name": metadata.get("name") or token.get("name", ""),
                    "created_at": created_at,
                    "age_hours": age_hours,
                    "metadata": metadata,
                    "source": "helius"
                }
                
                normalized.append(normalized_token)
            except Exception as e:
                logger.error(f"Error normalizing token {token.get('address')}: {e}")
        
        return normalized

async def main():
    """Test the Helius discovery module"""
    discovery = HeliusDiscovery()
    try:
        tokens = await discovery.discover_tokens()
        logger.info(f"Discovered {len(tokens)} tokens")
        
        # Print newest tokens
        sorted_tokens = sorted(tokens, key=lambda x: x.get("age_hours", float('inf')))
        for i, token in enumerate(sorted_tokens[:5]):
            logger.info(f"{i+1}. {token.get('symbol')} - {token.get('name')} - Age: {token.get('age_hours', 'Unknown'):.1f}h")
    finally:
        await discovery.close()

if __name__ == "__main__":
    asyncio.run(main())