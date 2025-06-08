"""
SolScan Token Discovery Module

This module discovers new tokens using the SolScan API to complement the DexScreener discovery.
It focuses on finding recently created tokens (less than 48 hours old) with potential.
"""

import os
import json
import logging
import asyncio
import time
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Any, Optional, Set

import aiohttp
from enhanced_solscan_api import EnhancedSolscanClient

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("solscan_discovery.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("solscan_discovery")

# Constants - using same parameters as DexScreener discovery for consistency
MAX_AGE_HOURS = 48  # Only discover tokens less than 48 hours old
MIN_LIQUIDITY = 25000  # Minimum liquidity in USD for discovery
MAX_LIQUIDITY = 300000  # Maximum liquidity in USD for discovery
MIN_MARKET_CAP = 50000  # Minimum market cap for discovery - $50K
MAX_MARKET_CAP = 10000000  # Maximum market cap for discovery - $10M
MIN_5MIN_VOLUME = 10000  # Minimum 5-minute volume - $10K
MAX_RETRIES = 3  # Maximum number of retries for API calls
RETRY_DELAY = 2  # Base delay between retries in seconds
MAX_PARALLEL_SEARCHES = 10  # Maximum number of parallel requests
RESULTS_DIR = "data"
SOLSCAN_TOKENS_CACHE = os.path.join(RESULTS_DIR, "solscan_tokens.json")
CACHE_TTL = 1200  # Cache TTL in seconds (20 minutes)

class SolscanDiscovery:
    """
    Discovers tokens using the SolScan API
    """
    
    def __init__(self):
        """Initialize the SolScan discovery module"""
        # Create Enhanced SolScan API client
        self.solscan_client = EnhancedSolscanClient()
        # Cache for discovered tokens
        self.token_cache = self._load_cached_tokens()
        # Last update time
        self.last_update = self._get_last_update_time()
        # Timestamp for start time
        self.start_time = time.time()
        
    async def ensure_session(self):
        """Ensure the API client has an active session"""
        try:
            if not hasattr(self.solscan_client, 'session') or self.solscan_client.session is None or self.solscan_client.session.closed:
                # Create a new session
                timeout = aiohttp.ClientTimeout(total=30, connect=10, sock_connect=10, sock_read=10)
                
                # Create new session with custom headers for better API compatibility
                self.solscan_client.session = aiohttp.ClientSession(
                    timeout=timeout,
                    headers={
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                        "Accept": "application/json, text/plain, */*",
                        "Accept-Language": "en-US,en;q=0.9",
                        "Origin": "https://solscan.io",
                        "Referer": "https://solscan.io/"
                    },
                    connector=aiohttp.TCPConnector(
                        limit=20,
                        ttl_dns_cache=300,
                        enable_cleanup_closed=True
                    )
                )
                
            return self.solscan_client.session
        except Exception as e:
            logger.error(f"Error creating session: {e}")
            # Create a minimal session as fallback
            return aiohttp.ClientSession()
    
    async def close(self):
        """Close all resources"""
        try:
            await self.solscan_client.close()
            logger.info("SolScan discovery resources closed")
        except Exception as e:
            logger.error(f"Error closing SolScan discovery resources: {e}")
    
    def _load_cached_tokens(self) -> List[Dict[str, Any]]:
        """Load cached tokens if available"""
        try:
            if os.path.exists(SOLSCAN_TOKENS_CACHE):
                with open(SOLSCAN_TOKENS_CACHE, 'r') as f:
                    data = json.load(f)
                    if "tokens" in data and "updated_at" in data:
                        updated_at = datetime.fromisoformat(data["updated_at"])
                        age_seconds = (datetime.now() - updated_at).total_seconds()
                        
                        if age_seconds < CACHE_TTL:
                            logger.info(f"Using {len(data['tokens'])} cached SolScan tokens ({age_seconds / 60:.1f}m old)")
                            return data["tokens"]
        except Exception as e:
            logger.error(f"Error loading cached SolScan tokens: {e}")
        
        return []
    
    def _get_last_update_time(self) -> datetime:
        """Get the last time the token cache was updated"""
        try:
            if os.path.exists(SOLSCAN_TOKENS_CACHE):
                with open(SOLSCAN_TOKENS_CACHE, 'r') as f:
                    data = json.load(f)
                    if "updated_at" in data:
                        return datetime.fromisoformat(data["updated_at"])
        except Exception as e:
            logger.error(f"Error getting last update time: {e}")
        
        return datetime.min  # Return a very old date if no update time found
    
    def _save_cached_tokens(self, tokens: List[Dict[str, Any]]):
        """Save tokens to cache"""
        try:
            os.makedirs(RESULTS_DIR, exist_ok=True)
            with open(SOLSCAN_TOKENS_CACHE, 'w') as f:
                json.dump({
                    "tokens": tokens,
                    "updated_at": datetime.now().isoformat(),
                    "count": len(tokens)
                }, f, indent=2)
            logger.info(f"Saved {len(tokens)} SolScan tokens to cache")
        except Exception as e:
            logger.error(f"Error saving SolScan tokens: {e}")
    
    async def get_recent_tokens(self) -> List[Dict[str, Any]]:
        """
        Get recent tokens from SolScan
        
        Returns:
            List of recent token data dictionaries
        """
        # Check if we need to refresh the cache
        cache_age_seconds = (datetime.now() - self.last_update).total_seconds()
        if self.token_cache and cache_age_seconds < CACHE_TTL:
            logger.info(f"Using {len(self.token_cache)} cached SolScan tokens (updated {cache_age_seconds / 60:.1f}m ago)")
            return self.token_cache
        
        logger.info("Fetching recent tokens from SolScan API...")
        
        # Get recent tokens using the EnhancedSolscanClient
        try:
            # Ensure session exists
            await self.ensure_session()
            
            # Use the client's get_recent_tokens method if available or fallback
            # Here we're simulating the function as EnhancedSolscanClient doesn't have this
            # specific method, so we'll use a workaround to get recent tokens
            
            recent_tokens = await self._get_recent_token_list()
            
            if not recent_tokens:
                logger.warning("No recent tokens found from SolScan API")
                return self.token_cache  # Return cached tokens as fallback
            
            processed_tokens = []
            for token_data in recent_tokens:
                try:
                    # Extract required fields
                    token_address = token_data.get("address") or token_data.get("mint")
                    if not token_address:
                        continue
                    
                    # Extract creation date
                    creation_date = token_data.get("creationDate") or token_data.get("creation_date")
                    if not creation_date:
                        # Try to get creation date from additional metadata
                        metadata = await self.solscan_client.get_token_metadata(token_address)
                        creation_date = metadata.get("creationDate") if metadata else None
                    
                    if not creation_date:
                        continue  # Skip tokens without creation date
                    
                    # Convert creation_date to datetime
                    if isinstance(creation_date, (int, float)):
                        # Timestamp in seconds or milliseconds
                        if creation_date > 1700000000000:  # If milliseconds (large number)
                            creation_date = datetime.fromtimestamp(creation_date / 1000)
                        else:
                            creation_date = datetime.fromtimestamp(creation_date)
                    elif isinstance(creation_date, str):
                        try:
                            creation_date = datetime.fromisoformat(creation_date.replace('Z', '+00:00'))
                        except:
                            # Try alternative format
                            try:
                                creation_date = datetime.strptime(creation_date, "%Y-%m-%dT%H:%M:%S.%fZ")
                            except:
                                continue  # Skip if we can't parse the date
                    
                    # Check if token is younger than MAX_AGE_HOURS
                    age_hours = (datetime.now() - creation_date).total_seconds() / 3600
                    if age_hours > MAX_AGE_HOURS:
                        continue  # Skip tokens older than MAX_AGE_HOURS
                    
                    # Extract token info
                    name = token_data.get("name", "Unknown")
                    symbol = token_data.get("symbol", "???")
                    
                    # Extract market data if available
                    market_cap = token_data.get("marketCap", 0)
                    if not market_cap and 'price' in token_data and 'supply' in token_data:
                        # Calculate market cap from price and supply
                        price = token_data.get("price", 0)
                        supply = token_data.get("supply", 0)
                        if price and supply:
                            market_cap = price * supply
                    
                    # Simplified liquidity/volume since SolScan doesn't directly provide these
                    # We'll rely on cross-checking with DexScreener later
                    
                    processed_tokens.append({
                        "address": token_address,
                        "name": name,
                        "symbol": symbol,
                        "age_hours": age_hours,
                        "creation_date": creation_date.isoformat(),
                        "market_cap": market_cap,
                        "source": "solscan",
                        "source_data": token_data  # Keep original data for reference
                    })
                except Exception as e:
                    logger.debug(f"Error processing token {token_data.get('address', 'unknown')}: {e}")
            
            # Sort by age (youngest first)
            processed_tokens.sort(key=lambda t: t.get("age_hours", float('inf')))
            
            logger.info(f"Processed {len(processed_tokens)} recent tokens from SolScan")
            
            # Update cache and last update time
            self._save_cached_tokens(processed_tokens)
            self.token_cache = processed_tokens
            self.last_update = datetime.now()
            
            return processed_tokens
            
        except Exception as e:
            logger.error(f"Error fetching recent tokens from SolScan: {e}")
            return self.token_cache  # Return cached tokens as fallback
    
    async def _get_recent_token_list(self) -> List[Dict[str, Any]]:
        """
        Get a list of recent tokens from SolScan API
        
        This method attempts multiple approaches to find recent tokens:
        1. Look for recent token creation events
        2. Search for trending tokens
        3. Use token lists from SolScan
        
        Returns:
            List of token data dictionaries
        """
        # We'll combine multiple approaches to get recent tokens
        combined_tokens = []
        seen_addresses = set()
        
        # Approach 1: Try to get recent token creation events
        try:
            # Use the new endpoints API from Enhanced SolScan client
            token_list = await self._get_tokens_from_creation_events()
            
            for token in token_list:
                addr = token.get("address") or token.get("mint")
                if addr and addr not in seen_addresses:
                    combined_tokens.append(token)
                    seen_addresses.add(addr)
            
            logger.info(f"Found {len(token_list)} tokens from creation events")
        except Exception as e:
            logger.warning(f"Error getting tokens from creation events: {e}")
        
        # Approach 2: Get trending tokens from SolScan
        try:
            trending_tokens = await self._get_trending_tokens()
            
            for token in trending_tokens:
                addr = token.get("address") or token.get("mint")
                if addr and addr not in seen_addresses:
                    combined_tokens.append(token)
                    seen_addresses.add(addr)
            
            logger.info(f"Found {len(trending_tokens)} trending tokens")
        except Exception as e:
            logger.warning(f"Error getting trending tokens: {e}")
        
        # Return combined results
        logger.info(f"Combined total: {len(combined_tokens)} unique tokens from SolScan")
        return combined_tokens
    
    async def _get_tokens_from_creation_events(self) -> List[Dict[str, Any]]:
        """
        Get tokens from recent creation events
        
        Returns:
            List of token data
        """
        tokens = []
        
        try:
            # Use the Enhanced SolScan API client to find newly created tokens
            await self.ensure_session()
            
            # Query recent token creations using the token list endpoint
            # This endpoint returns recently created tokens
            endpoint = "https://api.solscan.io/v2/token/list"
            params = {"sortBy": "created", "direction": "desc", "limit": 50}
            
            # Use a shorter timeout for SolScan API (10 seconds)
            timeout = aiohttp.ClientTimeout(total=10)
            try:
                response = await self.solscan_client.session.get(
                    endpoint,
                    params=params,
                    timeout=timeout,
                    headers={"Authorization": f"Bearer {os.environ.get('SOLSCAN_API_KEY')}"}
                )
            except asyncio.TimeoutError:
                logger.warning(f"Request to {endpoint} timed out, skipping")
                return []
            
            if response.status == 200:
                data = await response.json()
                if "data" in data and "items" in data["data"]:
                    items = data["data"]["items"]
                    logger.info(f"Found {len(items)} tokens from SolScan creation events")
                    
                    for item in items:
                        token_address = item.get("address")
                        if not token_address:
                            continue
                            
                        name = item.get("name", "Unknown")
                        symbol = item.get("symbol", "UNKNOWN")
                        
                        # Get creation date
                        creation_date_str = item.get("created")
                        if creation_date_str:
                            try:
                                creation_date = datetime.fromisoformat(creation_date_str.replace("Z", "+00:00"))
                                age_hours = (datetime.now(timezone.utc) - creation_date).total_seconds() / 3600
                            except Exception:
                                # Default to recent if we can't parse the date
                                creation_date = datetime.now(timezone.utc) - timedelta(hours=24)
                                age_hours = 24
                        else:
                            # Default to recent if no date is provided
                            creation_date = datetime.now(timezone.utc) - timedelta(hours=24)
                            age_hours = 24
                        
                        # We'll get market cap from other sources during the filter stage
                        market_cap = 0
                        
                        tokens.append({
                            "address": token_address,
                            "name": name,
                            "symbol": symbol,
                            "age_hours": age_hours,
                            "creation_date": creation_date.isoformat(),
                            "market_cap": market_cap,
                            "source": "solscan_creation",
                            "source_data": item  # Keep original data for reference
                        })
                        
            return tokens
        except Exception as e:
            logger.error(f"Error getting tokens from creation events: {e}")
            return []
    
    async def _get_trending_tokens(self) -> List[Dict[str, Any]]:
        """
        Get trending tokens from SolScan
        
        Returns:
            List of token data
        """
        tokens = []
        
        try:
            # Use the Enhanced SolScan API client to find trending tokens
            await self.ensure_session()
            
            # SolScan has an endpoint for top tokens which often includes newly trending ones
            endpoint = "https://api.solscan.io/v2/market/token/list"
            params = {"sortBy": "volume", "direction": "desc", "limit": 50}
            
            # Use a shorter timeout for SolScan API (10 seconds)
            timeout = aiohttp.ClientTimeout(total=10)
            try:
                response = await self.solscan_client.session.get(
                    endpoint,
                    params=params,
                    timeout=timeout,
                    headers={"Authorization": f"Bearer {os.environ.get('SOLSCAN_API_KEY')}"}
                )
            except asyncio.TimeoutError:
                logger.warning(f"Request to {endpoint} timed out, skipping")
                return []
            
            if response.status == 200:
                data = await response.json()
                if "data" in data and "items" in data["data"]:
                    items = data["data"]["items"]
                    logger.info(f"Found {len(items)} trending tokens from SolScan")
                    
                    for item in items:
                        token_address = item.get("address")
                        if not token_address:
                            continue
                            
                        name = item.get("name", "Unknown")
                        symbol = item.get("symbol", "UNKNOWN")
                        
                        # Get market cap if available
                        market_cap = item.get("marketCap", 0)
                        if not market_cap and "mc" in item:
                            market_cap = item.get("mc", 0)
                        
                        # For trending tokens without a creation date, we'll try to
                        # fetch it separately or estimate a reasonable age
                        creation_date = datetime.now(timezone.utc) - timedelta(hours=24)
                        age_hours = 24
                        
                        # Try to get creation date from token metadata if available
                        if "metadata" in item and "created" in item["metadata"]:
                            creation_date_str = item["metadata"]["created"]
                            try:
                                creation_date = datetime.fromisoformat(creation_date_str.replace("Z", "+00:00"))
                                age_hours = (datetime.now(timezone.utc) - creation_date).total_seconds() / 3600
                            except Exception:
                                pass
                        
                        # Only include tokens less than our max age
                        if age_hours > MAX_AGE_HOURS:
                            continue
                            
                        tokens.append({
                            "address": token_address,
                            "name": name,
                            "symbol": symbol,
                            "age_hours": age_hours,
                            "creation_date": creation_date.isoformat(),
                            "market_cap": market_cap,
                            "source": "solscan_trending",
                            "source_data": item  # Keep original data for reference
                        })
                        
            return tokens
        except Exception as e:
            logger.error(f"Error getting trending tokens: {e}")
            return []
    
    async def discover_tokens(self) -> List[Dict[str, Any]]:
        """
        Main method to discover tokens using SolScan
        
        Returns:
            List of discovered tokens
        """
        logger.info("Starting SolScan token discovery...")
        
        try:
            # Get recent tokens
            tokens = await self.get_recent_tokens()
            
            # Apply initial filtering
            filtered_tokens = []
            skipped_age = 0
            skipped_market_cap = 0
            
            for token in tokens:
                # Check age
                age_hours = token.get("age_hours", float('inf'))
                if age_hours > MAX_AGE_HOURS:
                    skipped_age += 1
                    continue
                
                # Check market cap if available
                market_cap = token.get("market_cap", 0)
                if market_cap and market_cap < MIN_MARKET_CAP:
                    skipped_market_cap += 1
                    continue
                
                # Add to filtered list
                filtered_tokens.append(token)
            
            logger.info(f"Discovered {len(filtered_tokens)} tokens from SolScan "
                        f"(skipped {skipped_age} for age, {skipped_market_cap} for market cap)")
            
            return filtered_tokens
            
        except Exception as e:
            logger.error(f"Error in SolScan token discovery: {e}")
            return []

# For testing
async def test_discovery():
    """Test the SolScan discovery module"""
    discovery = SolscanDiscovery()
    tokens = await discovery.discover_tokens()
    print(f"Discovered {len(tokens)} tokens")
    await discovery.close()

if __name__ == "__main__":
    # Run test
    asyncio.run(test_discovery())