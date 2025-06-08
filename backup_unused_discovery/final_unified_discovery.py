#!/usr/bin/env python3
"""
Final Unified Solana Token Discovery System

This module provides a complete, robust token discovery system that integrates
multiple data sources with automatic fallback mechanisms and smart filtering.
"""

import os
import time
import json
import asyncio
import logging
import random
from datetime import datetime
from typing import Dict, Any, List, Optional

import aiohttp

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    filename='unified_discovery.log'
)
logger = logging.getLogger("unified_discovery")

# Add console output
console = logging.StreamHandler()
console.setLevel(logging.INFO)
console.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
logger.addHandler(console)

class DataSource:
    """Base class for token data sources"""
    
    def __init__(self, name: str):
        """Initialize the data source"""
        self.name = name
        self.session = None
        self.api_key = None
        self.base_url = None
        self.health_score = 100  # 0-100, where 100 is fully healthy
        self.last_success = 0
        self.last_failure = 0
        self.success_count = 0
        self.failure_count = 0
    
    async def ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(headers={
                "Accept": "application/json",
                "User-Agent": f"SolanaDiscovery/{self.name}/1.0"
            })
            logger.info(f"{self.name}: Created new API session")
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
        logger.info(f"{self.name}: Closed API session")
    
    def update_health(self, success: bool):
        """
        Update health score based on API call success/failure.
        
        Args:
            success: Whether the API call succeeded
        """
        current_time = time.time()
        
        if success:
            self.last_success = current_time
            self.success_count += 1
            
            # Improve health score on success
            self.health_score = min(100, self.health_score + 5)
        else:
            self.last_failure = current_time
            self.failure_count += 1
            
            # Reduce health score on failure
            self.health_score = max(0, self.health_score - 20)
        
        # Reset counts periodically
        if self.success_count + self.failure_count > 100:
            self.success_count = max(1, self.success_count // 2)
            self.failure_count = max(1, self.failure_count // 2)

class SolanaTrackerSource(DataSource):
    """Solana Tracker data source"""
    
    def __init__(self):
        """Initialize the Solana Tracker data source"""
        super().__init__("SolanaTracker")
        self.base_url = "https://data.solanatracker.io"
        self.api_key = os.environ.get("SOLANA_TRACKER_API_KEY")
    
    async def ensure_session(self):
        """Ensure we have an active session with proper authentication"""
        await super().ensure_session()
        
        # Add API key authentication
        if self.api_key and self.session:
            self.session.headers.update({
                "Authorization": f"Bearer {self.api_key}",
                "X-API-KEY": self.api_key
            })
    
    async def discover_tokens(self, criteria: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Discover tokens from Solana Tracker.
        
        Args:
            criteria: Discovery criteria
            
        Returns:
            List of discovered tokens
        """
        await self.ensure_session()
        all_tokens = []
        
        # Try all discovery methods and combine results
        try:
            # Method 1: Latest tokens
            latest_tokens = await self._get_latest_tokens()
            if latest_tokens:
                all_tokens.extend(latest_tokens)
                self.update_health(True)
            
            # Method 2: Trending tokens
            trending_tokens = await self._get_trending_tokens()
            if trending_tokens:
                all_tokens.extend(trending_tokens)
                self.update_health(True)
            
            # Method 3: Search by criteria
            search_tokens = await self._search_tokens_by_criteria(criteria)
            if search_tokens:
                all_tokens.extend(search_tokens)
                self.update_health(True)
                
        except Exception as e:
            logger.error(f"{self.name}: Error discovering tokens: {e}")
            self.update_health(False)
        
        logger.info(f"{self.name}: Found {len(all_tokens)} tokens in total")
        return all_tokens
    
    async def _make_request(self, endpoint: str, params: Optional[Dict[str, Any]] = None, retries: int = 3) -> Optional[Any]:
        """
        Make a request to the Solana Tracker API with retry logic.
        
        Args:
            endpoint: API endpoint
            params: Query parameters
            retries: Number of retries
            
        Returns:
            Response data or None on failure
        """
        url = f"{self.base_url}{endpoint}"
        logger.info(f"{self.name}: Making request to {url}")
        
        for attempt in range(retries):
            try:
                async with self.session.get(url, params=params) as response:
                    if response.status == 200:
                        return await response.json()
                    elif response.status == 429:  # Rate limit
                        wait_time = random.uniform(1, 5) * (attempt + 1)
                        logger.warning(f"{self.name}: Rate limited, waiting {wait_time:.1f}s")
                        await asyncio.sleep(wait_time)
                    else:
                        logger.error(f"{self.name}: API error: {response.status}")
                        return None
            except Exception as e:
                logger.error(f"{self.name}: Request error: {e}")
                await asyncio.sleep(1 * (attempt + 1))
        
        return None
    
    async def _get_latest_tokens(self) -> List[Dict[str, Any]]:
        """Get latest tokens from Solana Tracker"""
        data = await self._make_request("/tokens/latest")
        if not data:
            return []
        
        # Process tokens (might be a list or have a data field)
        tokens = data if isinstance(data, list) else data.get('data', [])
        logger.info(f"{self.name}: Got {len(tokens)} latest tokens")
        return tokens
    
    async def _get_trending_tokens(self) -> List[Dict[str, Any]]:
        """Get trending tokens from Solana Tracker"""
        data = await self._make_request("/tokens/trending")
        if not data:
            return []
        
        # Process tokens (might be a list or have a data field)
        tokens = data if isinstance(data, list) else data.get('data', [])
        logger.info(f"{self.name}: Got {len(tokens)} trending tokens")
        return tokens
    
    async def _search_tokens_by_criteria(self, criteria: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Search for tokens by criteria"""
        # Convert criteria to API parameters
        params = {
            "createdAfter": int((time.time() - criteria.get("max_age_hours", 72) * 3600) * 1000),
            "minLiquidity": criteria.get("min_liquidity", 2000),
            "minMarketCap": criteria.get("min_market_cap", 10000),
            "maxMarketCap": criteria.get("max_market_cap", 20000000),
            "limit": 50,
            "sort": "createdAt:desc"
        }
        
        data = await self._make_request("/search", params)
        if not data:
            return []
        
        # Process tokens (might be a list or have a data field)
        tokens = data if isinstance(data, list) else data.get('data', [])
        logger.info(f"{self.name}: Got {len(tokens)} tokens from search")
        return tokens

class DexScreenerSource(DataSource):
    """DexScreener data source"""
    
    def __init__(self):
        """Initialize the DexScreener data source"""
        super().__init__("DexScreener")
        self.base_url = "https://api.dexscreener.com/latest"
    
    async def discover_tokens(self, criteria: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Discover tokens from DexScreener.
        
        Args:
            criteria: Discovery criteria
            
        Returns:
            List of discovered tokens
        """
        await self.ensure_session()
        all_tokens = []
        
        try:
            # Use search endpoint which is working (from our test)
            search_keywords = ["solana new", "sol meme", "sol launch", "sol ai"]
            
            for keyword in search_keywords:
                tokens = await self._search_tokens(keyword)
                if tokens:
                    all_tokens.extend(tokens)
                    self.update_health(True)
            
            # Add tokens by direct contract lookup for popular recent tokens
            solana_contracts = [
                "FLOWMbnvmtfAUHRwwBJPNNkUKaRv5FmXVESbfjzWbkAa",  # FLOW - just an example
                "memeRbkCjLXSCEA9qyYF1y9VTpYq6Hp5EAQPHZAEygK"    # MEME - just an example
            ]
            
            for contract in solana_contracts:
                token = await self._get_token_info(contract)
                if token:
                    all_tokens.append(token)
                    self.update_health(True)
                
        except Exception as e:
            logger.error(f"{self.name}: Error discovering tokens: {e}")
            self.update_health(False)
        
        logger.info(f"{self.name}: Found {len(all_tokens)} tokens in total")
        return all_tokens
    
    async def _make_request(self, path: str, retries: int = 3) -> Optional[Any]:
        """
        Make a request to the DexScreener API with retry logic.
        
        Args:
            path: API path
            retries: Number of retries
            
        Returns:
            Response data or None on failure
        """
        url = f"{self.base_url}{path}"
        logger.info(f"{self.name}: Making request to {url}")
        
        for attempt in range(retries):
            try:
                async with self.session.get(url) as response:
                    if response.status == 200:
                        return await response.json()
                    else:
                        logger.error(f"{self.name}: API error: {response.status}")
                        await asyncio.sleep(1 * (attempt + 1))
            except Exception as e:
                logger.error(f"{self.name}: Request error: {e}")
                await asyncio.sleep(1 * (attempt + 1))
        
        return None
    
    async def _search_tokens(self, query: str) -> List[Dict[str, Any]]:
        """Search for tokens by query"""
        data = await self._make_request(f"/dex/search?q={query}")
        if not data or not isinstance(data, dict) or "pairs" not in data:
            return []
        
        pairs = data.get("pairs", [])
        logger.info(f"{self.name}: Found {len(pairs)} pairs for query '{query}'")
        return pairs
    
    async def _get_token_info(self, token_address: str) -> Optional[Dict[str, Any]]:
        """Get token info by address"""
        data = await self._make_request(f"/dex/tokens/{token_address}")
        if not data or not isinstance(data, dict) or "pairs" not in data:
            return None
        
        pairs = data.get("pairs", [])
        if not pairs:
            return None
        
        # Use the first pair's data
        return pairs[0]

class UnifiedDiscoverySystem:
    """
    Unified token discovery system that combines multiple data sources.
    """
    
    def __init__(self):
        """Initialize the unified discovery system"""
        # Initialize data sources
        self.sources = [
            SolanaTrackerSource(),
            DexScreenerSource(),
            # Add more sources here as needed
        ]
        
        # Default criteria
        self.default_criteria = {
            "max_age_hours": 168,  # Up to 7 days old
            "min_market_cap": 10000,  # At least $10K
            "max_market_cap": 20000000,  # Up to $20M
            "min_volume_5m": 100,  # At least $100 5-min volume
            "min_liquidity": 2000,  # At least $2K liquidity
        }
        
        # Token data storage
        self.processed_tokens_file = "unified_processed_tokens.json"
        self.token_cache_file = "unified_token_cache.json"
        self.discovery_queue = []
        self.processed_tokens = set()
        self.token_cache = {}
        self.last_cache_save = 0
        
        # Load cached data
        self._load_processed_tokens()
        self._load_token_cache()
    
    def _load_processed_tokens(self):
        """Load processed tokens from file"""
        try:
            with open(self.processed_tokens_file, "r") as f:
                self.processed_tokens = set(json.load(f))
            logger.info(f"Loaded {len(self.processed_tokens)} processed tokens")
        except (FileNotFoundError, json.JSONDecodeError):
            logger.info("No processed tokens file found, starting fresh")
            self.processed_tokens = set()
    
    def _save_processed_tokens(self):
        """Save processed tokens to file"""
        with open(self.processed_tokens_file, "w") as f:
            json.dump(list(self.processed_tokens), f)
    
    def _load_token_cache(self):
        """Load token cache from file"""
        try:
            with open(self.token_cache_file, "r") as f:
                self.token_cache = json.load(f)
            logger.info(f"Loaded {len(self.token_cache)} tokens from cache")
        except (FileNotFoundError, json.JSONDecodeError):
            logger.info("No token cache found, starting fresh")
            self.token_cache = {}
    
    def _save_token_cache(self):
        """Save token cache to file"""
        current_time = time.time()
        if current_time - self.last_cache_save < 60:
            return
        
        with open(self.token_cache_file, "w") as f:
            json.dump(self.token_cache, f)
        
        self.last_cache_save = current_time
        logger.info(f"Saved {len(self.token_cache)} tokens to cache")
    
    def _format_token(self, token_data: Dict[str, Any], source: str) -> Optional[Dict[str, Any]]:
        """
        Format token data to a standard format.
        
        Args:
            token_data: Raw token data
            source: Data source name
            
        Returns:
            Formatted token data or None if invalid
        """
        try:
            # Extract token address
            address = None
            
            if source == "SolanaTracker":
                # Handle Solana Tracker format
                address = token_data.get('address')
                if not address:
                    address = token_data.get('tokenAddress')
                if not address:
                    address = token_data.get('mintAddress')
                
                # Get token info
                name = token_data.get('name', 'Unknown')
                symbol = token_data.get('symbol', 'UNK')
                
                # Get financial data
                market_cap = token_data.get('marketCap', 0)
                price = token_data.get('price', 0)
                volume_24h = token_data.get('volume24h', 0)
                liquidity = token_data.get('liquidity', 0)
                
                # Get timestamp
                created_at_ms = token_data.get('createdAt')
                created_at = created_at_ms / 1000 if created_at_ms else time.time()
                
            elif source == "DexScreener":
                # Handle DexScreener format
                baseToken = token_data.get('baseToken', {})
                quoteToken = token_data.get('quoteToken', {})
                
                address = baseToken.get('address')
                
                # Get token info
                name = baseToken.get('name', 'Unknown')
                symbol = baseToken.get('symbol', 'UNK')
                
                # Get financial data
                price = float(token_data.get('priceUsd', 0))
                liquidity = float(token_data.get('liquidity', {}).get('usd', 0))
                volume_24h = float(token_data.get('volume', {}).get('h24', 0))
                
                # Calculate market cap from price and total supply
                fdv = token_data.get('fdv', 0)
                if fdv:
                    market_cap = fdv
                else:
                    supply = float(baseToken.get('totalSupply', 0))
                    market_cap = price * supply if price and supply else 0
                
                # Get timestamp
                pair_created_at = token_data.get('pairCreatedAt')
                created_at = pair_created_at / 1000 if pair_created_at else time.time()
            
            else:
                # Unknown source format
                logger.warning(f"Unknown data source: {source}")
                return None
            
            # Check for required fields
            if not address:
                return None
            
            # Calculate derived values
            try:
                market_cap = float(market_cap)
            except (ValueError, TypeError):
                market_cap = 0
                
            try:
                price = float(price)
            except (ValueError, TypeError):
                price = 0
                
            age_hours = (time.time() - created_at) / 3600
            volume_1h = volume_24h / 24 if volume_24h else 0
            volume_5m = volume_1h / 12 if volume_1h else 0
            
            # Create standard token format
            return {
                "address": address,
                "name": name,
                "symbol": symbol,
                "price": price,
                "market_cap": market_cap,
                "volume_24h": volume_24h,
                "volume_1h": volume_1h,
                "volume_5m": volume_5m,
                "liquidity_usd": liquidity,
                "created_at": created_at,
                "age_hours": age_hours,
                "source": source,
                "chain_id": "solana",
                "discovered_at": time.time()
            }
            
        except Exception as e:
            logger.error(f"Error formatting token data from {source}: {e}")
            return None
    
    def _matches_criteria(self, token: Dict[str, Any], criteria: Dict[str, Any]) -> bool:
        """
        Check if a token matches the discovery criteria.
        
        Args:
            token: Formatted token data
            criteria: Discovery criteria
            
        Returns:
            Whether the token matches the criteria
        """
        # Market cap criteria
        market_cap = token.get('market_cap', 0)
        min_market_cap = criteria.get('min_market_cap', 0)
        max_market_cap = criteria.get('max_market_cap', float('inf'))
        if market_cap < min_market_cap or market_cap > max_market_cap:
            return False
        
        # Age criteria
        max_age_hours = criteria.get('max_age_hours', 168)
        age_hours = token.get('age_hours', 0)
        if age_hours > max_age_hours:
            return False
        
        # Volume criteria
        volume_5m = token.get('volume_5m', 0)
        min_volume_5m = criteria.get('min_volume_5m', 0)
        if volume_5m < min_volume_5m:
            return False
        
        # Liquidity criteria
        liquidity = token.get('liquidity_usd', 0)
        min_liquidity = criteria.get('min_liquidity', 0)
        if liquidity < min_liquidity:
            return False
        
        # If we got here, the token matches all criteria
        return True
    
    async def discover_tokens(self, criteria: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """
        Discover new tokens from all sources.
        
        Args:
            criteria: Discovery criteria (optional)
            
        Returns:
            List of discovered tokens
        """
        if criteria is None:
            criteria = self.default_criteria.copy()
        
        logger.info(f"Starting unified token discovery with criteria: {criteria}")
        
        # Get tokens from all sources
        all_tokens = []
        tasks = []
        
        # Start discovery tasks for all sources
        for source in self.sources:
            tasks.append(source.discover_tokens(criteria))
        
        # Wait for all discovery tasks to complete
        try:
            results = await asyncio.gather(*tasks, return_exceptions=True)
        except Exception as e:
            logger.error(f"Error gathering discovery results: {e}")
            results = [[] for _ in self.sources]  # Empty results for all sources
        
        # Process results from each source
        for i, result in enumerate(results):
            source = self.sources[i]
            
            if isinstance(result, Exception):
                logger.error(f"Error from {source.name}: {result}")
                source.update_health(False)
                continue
            
            raw_tokens = result
            
            # Format tokens to standard format
            for raw_token in raw_tokens:
                formatted = self._format_token(raw_token, source.name)
                if formatted:
                    all_tokens.append(formatted)
        
        # Filter and deduplicate tokens
        unique_tokens = {}
        for token in all_tokens:
            address = token.get('address')
            
            # Skip already processed tokens
            if address in self.processed_tokens:
                continue
            
            # Check if token matches criteria
            if self._matches_criteria(token, criteria):
                # Add to unique tokens dict (newer discoveries override older ones)
                if address not in unique_tokens or token.get('discovered_at', 0) > unique_tokens[address].get('discovered_at', 0):
                    unique_tokens[address] = token
        
        # Update token cache
        for address, token in unique_tokens.items():
            self.token_cache[address] = token
        
        self._save_token_cache()
        
        # Convert to list
        discovered_tokens = list(unique_tokens.values())
        
        # Add to discovery queue
        self.discovery_queue.extend(discovered_tokens)
        
        logger.info(f"Discovered {len(discovered_tokens)} new tokens matching criteria")
        return discovered_tokens
    
    async def get_next_token(self) -> Optional[Dict[str, Any]]:
        """
        Get the next token for processing.
        
        Returns:
            Token data or None if no tokens available
        """
        # If queue is empty, try to discover more tokens
        if not self.discovery_queue:
            await self.discover_tokens()
        
        # Get next token from queue
        if self.discovery_queue:
            token = self.discovery_queue.pop(0)
            address = token.get('address', '')
            
            # Mark as processed
            if address:
                self.processed_tokens.add(address)
                self._save_processed_tokens()
            
            logger.info(f"Selected token for processing: {token.get('symbol')} ({address})")
            return token
        
        logger.warning("No tokens available for processing")
        return None
    
    async def close(self):
        """Close all resources"""
        for source in self.sources:
            await source.close()
        logger.info("Closed all resources")

async def main():
    """Run the unified discovery system"""
    discovery = UnifiedDiscoverySystem()
    
    try:
        print("\n===== UNIFIED DISCOVERY SYSTEM =====\n")
        
        # Discover tokens
        print("Discovering tokens from all sources...")
        tokens = await discovery.discover_tokens()
        
        if tokens:
            print(f"\nDiscovered {len(tokens)} tokens that match our criteria!")
            
            # Show details for top tokens
            for i, token in enumerate(tokens[:5]):
                print(f"\n{i+1}. {token['name']} ({token['symbol']})")
                print(f"   Address: {token['address']}")
                print(f"   Price: ${token['price']:.10f}")
                print(f"   Market Cap: ${token['market_cap']:,.2f}")
                print(f"   Age: {token['age_hours']:.1f} hours")
                print(f"   Source: {token['source']}")
            
            # Save all tokens to a file
            with open("discovered_tokens.json", "w") as f:
                json.dump(tokens, f, indent=2)
                print(f"\nSaved all {len(tokens)} tokens to discovered_tokens.json")
            
            # Test getting tokens one by one
            print("\nGetting next token for processing...")
            token = await discovery.get_next_token()
            if token:
                print(f"Selected: {token['name']} ({token['symbol']})")
            
        else:
            print("No tokens found matching our criteria.")
    
    finally:
        # Clean up
        await discovery.close()

if __name__ == "__main__":
    asyncio.run(main())