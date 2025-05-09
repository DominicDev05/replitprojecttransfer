#!/usr/bin/env python3
"""
Optimized Security Verification Module

This module implements improved security verification with:
1. Parallel processing using asyncio
2. Advanced caching strategy
3. Fallback mechanisms for API failures
4. Memory optimization for large datasets
"""

import os
import sys
import time
import json
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Set, Tuple
from collections import OrderedDict

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Try importing aiohttp
try:
    import aiohttp
    from aiohttp import ClientSession, ClientTimeout
except ImportError:
    logger.error("aiohttp not found, please install with 'pip install aiohttp'")
    sys.exit(1)

# Constants
MAX_CONCURRENCY = 5  # Maximum number of concurrent security checks
CACHE_EXPIRY = 3600  # Cache expiry in seconds (1 hour)
VERIFICATION_TIMEOUT = 30  # Timeout for verification in seconds

class TokenBloomFilter:
    """
    Memory-efficient Bloom filter for token processing history
    to avoid duplicate processing
    """
    
    def __init__(self, size=10000, hash_count=5):
        """
        Initialize bloom filter
        
        Args:
            size: Size of bit array
            hash_count: Number of hash functions
        """
        self.size = size
        self.hash_count = hash_count
        self.bit_array = [False] * size
        
    def _hash(self, item: str, seed: int) -> int:
        """
        Hash function for bloom filter
        
        Args:
            item: Item to hash
            seed: Hash seed
            
        Returns:
            Hash value
        """
        # Simple hash function
        h = 0
        for char in item:
            h = (h * 31 + ord(char) + seed) % self.size
        return h
    
    def add(self, item: str) -> None:
        """
        Add item to bloom filter
        
        Args:
            item: Item to add
        """
        for i in range(self.hash_count):
            hash_val = self._hash(item, i)
            self.bit_array[hash_val] = True
    
    def might_contain(self, item: str) -> bool:
        """
        Check if item might be in bloom filter
        
        Args:
            item: Item to check
            
        Returns:
            True if item might be in filter, False if definitely not
        """
        for i in range(self.hash_count):
            hash_val = self._hash(item, i)
            if not self.bit_array[hash_val]:
                return False
        return True

class LRUCache:
    """
    LRU Cache for token verification results
    """
    
    def __init__(self, max_size=1000):
        """
        Initialize LRU cache
        
        Args:
            max_size: Maximum cache size
        """
        self.cache = OrderedDict()
        self.max_size = max_size
        
    def get(self, key: str) -> Optional[Dict[str, Any]]:
        """
        Get item from cache
        
        Args:
            key: Cache key
            
        Returns:
            Cached value or None
        """
        if key not in self.cache:
            return None
        
        # Move to end (most recently used)
        self.cache.move_to_end(key)
        
        # Check if expired
        value, timestamp = self.cache[key]
        if time.time() - timestamp > CACHE_EXPIRY:
            # Remove expired item
            del self.cache[key]
            return None
            
        return value
    
    def set(self, key: str, value: Dict[str, Any]) -> None:
        """
        Set item in cache
        
        Args:
            key: Cache key
            value: Value to cache
        """
        # Remove oldest item if cache full
        if len(self.cache) >= self.max_size:
            self.cache.popitem(last=False)
            
        # Add new item with timestamp
        self.cache[key] = (value, time.time())
        self.cache.move_to_end(key)

class SolanaFMClient:
    """Client for SolanaFM API as a more reliable alternative"""
    
    API_URL = "https://api.solana.fm/v0"
    
    def __init__(self):
        """Initialize SolanaFM client"""
        self.session = None
        self.last_request_time = 0
        self.min_request_interval = 0.2  # seconds
        
    async def ensure_session(self) -> ClientSession:
        """
        Ensure we have an active session
        
        Returns:
            Active aiohttp session
        """
        if self.session is None or self.session.closed:
            timeout = ClientTimeout(total=30)
            self.session = ClientSession(timeout=timeout)
        return self.session
    
    async def _wait_for_rate_limit(self) -> None:
        """Wait to respect rate limits"""
        now = time.time()
        time_since_last = now - self.last_request_time
        
        if time_since_last < self.min_request_interval:
            await asyncio.sleep(self.min_request_interval - time_since_last)
            
        self.last_request_time = time.time()
    
    async def get_token_info(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token information from SolanaFM
        
        Args:
            token_address: Token address
            
        Returns:
            Token information dictionary or None
        """
        await self._wait_for_rate_limit()
        session = await self.ensure_session()
        
        url = f"{self.API_URL}/tokens"
        params = {"address": token_address}
        
        try:
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    # Extract token info from response
                    if data.get("success") and "result" in data and "data" in data["result"]:
                        token_data = data["result"]["data"]
                        return self._normalize_token_data(token_data, token_address)
                        
                else:
                    logger.warning(f"Error from SolanaFM API: HTTP {response.status}")
                    
        except Exception as e:
            logger.warning(f"Error fetching token info from SolanaFM: {str(e)}")
            
        return None
    
    async def get_token_holders(self, token_address: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Get token holders from SolanaFM
        
        Args:
            token_address: Token address
            limit: Maximum number of holders to return
            
        Returns:
            List of token holders
        """
        await self._wait_for_rate_limit()
        session = await self.ensure_session()
        
        url = f"{self.API_URL}/tokens/{token_address}/holders"
        params = {"limit": limit, "offset": 0}
        
        try:
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    # Extract holders from response
                    if data.get("success") and "result" in data and "data" in data["result"]:
                        holders = data["result"]["data"]
                        return self._normalize_holders(holders)
                        
                else:
                    logger.warning(f"Error from SolanaFM API: HTTP {response.status}")
                    
        except Exception as e:
            logger.warning(f"Error fetching token holders from SolanaFM: {str(e)}")
            
        return []
    
    def _normalize_token_data(self, data: Dict[str, Any], address: str) -> Dict[str, Any]:
        """
        Normalize token data from SolanaFM
        
        Args:
            data: Raw token data
            address: Token address
            
        Returns:
            Normalized token data
        """
        return {
            "address": address,
            "name": data.get("name", "Unknown"),
            "symbol": data.get("symbol", "UNKNOWN"),
            "decimals": data.get("decimals", 9),
            "supply": float(data.get("supply", 0)),
            "holder_count": data.get("holderCount", 0),
            "created_at": data.get("created", None),
            "verified": data.get("verified", False),
            "is_nft": data.get("isNft", False)
        }
    
    def _normalize_holders(self, holders: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Normalize holder data from SolanaFM
        
        Args:
            holders: Raw holder data
            
        Returns:
            Normalized holder data
        """
        normalized = []
        for holder in holders:
            normalized.append({
                "address": holder.get("owner", "Unknown"),
                "amount": float(holder.get("amount", 0)),
                "percentage": float(holder.get("percentage", 0))
            })
        return normalized
    
    async def close(self) -> None:
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()

class HeliusClient:
    """Client for Helius API as a more reliable alternative"""
    
    def __init__(self):
        """Initialize Helius client"""
        self.api_key = os.environ.get("HELIUS_API_KEY")
        if not self.api_key:
            logger.warning("HELIUS_API_KEY not found in environment")
            
        self.session = None
        self.last_request_time = 0
        self.min_request_interval = 0.5  # seconds
        
    async def ensure_session(self) -> ClientSession:
        """
        Ensure we have an active session
        
        Returns:
            Active aiohttp session
        """
        if self.session is None or self.session.closed:
            timeout = ClientTimeout(total=30)
            self.session = ClientSession(timeout=timeout)
        return self.session
    
    async def _wait_for_rate_limit(self) -> None:
        """Wait to respect rate limits"""
        now = time.time()
        time_since_last = now - self.last_request_time
        
        if time_since_last < self.min_request_interval:
            await asyncio.sleep(self.min_request_interval - time_since_last)
            
        self.last_request_time = time.time()
    
    async def get_token_info(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token information from Helius
        
        Args:
            token_address: Token address
            
        Returns:
            Token information dictionary or None
        """
        if not self.api_key:
            return None
            
        await self._wait_for_rate_limit()
        session = await self.ensure_session()
        
        url = "https://api.helius.xyz/v0/tokens"
        params = {
            "address": token_address,
            "api-key": self.api_key
        }
        
        try:
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    tokens = await response.json()
                    
                    # Extract token info from response
                    if tokens and len(tokens) > 0:
                        token_data = tokens[0]
                        return self._normalize_token_data(token_data, token_address)
                        
                else:
                    logger.warning(f"Error from Helius API: HTTP {response.status}")
                    
        except Exception as e:
            logger.warning(f"Error fetching token info from Helius: {str(e)}")
            
        return None
    
    def _normalize_token_data(self, data: Dict[str, Any], address: str) -> Dict[str, Any]:
        """
        Normalize token data from Helius
        
        Args:
            data: Raw token data
            address: Token address
            
        Returns:
            Normalized token data
        """
        return {
            "address": address,
            "name": data.get("name", "Unknown"),
            "symbol": data.get("symbol", "UNKNOWN"),
            "decimals": data.get("decimals", 9),
            "supply": float(data.get("supply", 0)),
            "holder_count": data.get("holderCount", 0),
            "created_at": data.get("created", None),
            "verified": data.get("verified", False),
            "is_nft": data.get("isNft", False)
        }
    
    async def close(self) -> None:
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()

class OptimizedSecurityVerifier:
    """
    Optimized security verification with parallel processing,
    advanced caching, and fallback mechanisms
    """
    
    def __init__(self):
        """Initialize the security verifier"""
        # Initialize alternative APIs as fallbacks
        self.solana_fm = SolanaFMClient()
        self.helius = HeliusClient()
        
        # Verification history to avoid duplicates
        self.verification_history = TokenBloomFilter()
        
        # LRU Cache for token verification results
        self.verification_cache = LRUCache(max_size=5000)
        
        # Semaphore for limiting concurrency
        self.semaphore = asyncio.Semaphore(MAX_CONCURRENCY)
        
        # Tracking metrics
        self.verification_count = 0
        self.success_count = 0
        self.cached_count = 0
        
        # Remember recently verified tokens
        self.recently_verified = OrderedDict()
        self.max_recent = 100
        
        # Last time cache was persisted
        self.last_persist_time = time.time()
        self.persist_interval = 300  # Save cache every 5 minutes
        
    async def verify_token_security(self, token: Dict[str, Any]) -> Dict[str, Any]:
        """
        Verify token security in parallel with timeouts
        
        Args:
            token: Token data dictionary
            
        Returns:
            Security verification result dictionary
        """
        token_address = token.get("address")
        
        if not token_address:
            return {
                "verified": False,
                "error": "Missing token address",
                "security_score": 0,
                "risks": ["Invalid token data"]
            }
        
        # Check if already in cache
        cached_result = self.verification_cache.get(token_address)
        if cached_result:
            self.cached_count += 1
            logger.debug(f"Cache hit for token {token_address}")
            return cached_result
        
        # Check if already processed (bloom filter)
        if self.verification_history.might_contain(token_address):
            logger.debug(f"Token might have been processed before: {token_address}")
        
        # Add to history
        self.verification_history.add(token_address)
        
        # Track in metrics
        self.verification_count += 1
        
        # Create base verification result
        verification_result = {
            "address": token_address,
            "verified": False,
            "security_score": 0,
            "risks": [],
            "age_hours": token.get("age_hours", 0),
            "holder_count": 0,
            "top_holder_percentage": 0
        }
        
        # Limit concurrent verifications
        async with self.semaphore:
            try:
                # Set timeout for the entire verification
                async with asyncio.timeout(VERIFICATION_TIMEOUT):
                    # Try to get token information from SolanaFM first
                    token_info = await self.solana_fm.get_token_info(token_address)
                    
                    # If failed, try Helius as fallback
                    if not token_info:
                        token_info = await self.helius.get_token_info(token_address)
                    
                    # If we got token info, update verification result
                    if token_info:
                        verification_result.update({
                            "name": token_info.get("name"),
                            "symbol": token_info.get("symbol"),
                            "decimals": token_info.get("decimals"),
                            "supply": token_info.get("supply"),
                            "holder_count": token_info.get("holder_count", 0),
                            "verified": token_info.get("verified", False)
                        })
                        
                        # Calculate token age if creation time available
                        created_at = token_info.get("created_at")
                        if created_at:
                            try:
                                # Parse creation time
                                if isinstance(created_at, int):
                                    # Unix timestamp
                                    creation_time = datetime.fromtimestamp(created_at)
                                else:
                                    # ISO format string
                                    creation_time = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
                                    
                                # Calculate age in hours
                                age_hours = (datetime.now() - creation_time).total_seconds() / 3600
                                verification_result["age_hours"] = age_hours
                                
                            except (ValueError, TypeError) as e:
                                logger.warning(f"Error parsing creation time for {token_address}: {e}")
                    
                    # Try to get token holders from SolanaFM
                    holders = await self.solana_fm.get_token_holders(token_address, limit=10)
                    
                    # If we got holders, analyze them
                    if holders and len(holders) > 0:
                        # Find top holder and calculate percentage
                        top_holder = max(holders, key=lambda h: h.get("percentage", 0))
                        top_percentage = top_holder.get("percentage", 0)
                        
                        verification_result["top_holder_percentage"] = top_percentage
                        
                        # Calculate holder distribution metrics
                        holder_count = len(holders)
                        verification_result["holder_count"] = max(holder_count, verification_result.get("holder_count", 0))
                        
                        # Detect concentration risks
                        if top_percentage > 50:
                            verification_result["risks"].append("High token concentration")
                    
                    # Calculate security score (0-100)
                    security_score = self._calculate_security_score(verification_result)
                    verification_result["security_score"] = security_score
                    
                    # Set overall verification status
                    verification_result["verified"] = security_score >= 50
                    
                    # Track successful verifications
                    self.success_count += 1
                    
            except asyncio.TimeoutError:
                verification_result["error"] = "Verification timed out"
                verification_result["risks"].append("Verification timeout")
                
            except Exception as e:
                verification_result["error"] = f"Verification error: {str(e)}"
                verification_result["risks"].append("Verification error")
        
        # Cache the result
        self.verification_cache.set(token_address, verification_result)
        
        # Keep track of recently verified tokens
        self.recently_verified[token_address] = verification_result
        if len(self.recently_verified) > self.max_recent:
            self.recently_verified.popitem(last=False)
        
        # Periodically persist cache
        now = time.time()
        if now - self.last_persist_time > self.persist_interval:
            self._persist_cache()
            self.last_persist_time = now
        
        return verification_result
    
    def _calculate_security_score(self, verification: Dict[str, Any]) -> int:
        """
        Calculate security score from verification data
        
        Args:
            verification: Verification result
            
        Returns:
            Security score (0-100)
        """
        score = 50  # Start at neutral
        
        # Age factor (older is better)
        age_hours = verification.get("age_hours", 0)
        if age_hours > 168:  # >1 week
            score += 15
        elif age_hours > 72:  # >3 days
            score += 10
        elif age_hours > 24:  # >1 day
            score += 5
        else:
            score -= 10  # Very new tokens are risky
        
        # Holder count (more is better)
        holder_count = verification.get("holder_count", 0)
        if holder_count > 1000:
            score += 15
        elif holder_count > 500:
            score += 10
        elif holder_count > 100:
            score += 5
        elif holder_count < 10:
            score -= 10  # Very few holders is risky
        
        # Token concentration (less is better)
        top_percentage = verification.get("top_holder_percentage", 0)
        if top_percentage > 90:
            score -= 25  # Extreme concentration
        elif top_percentage > 70:
            score -= 15
        elif top_percentage > 50:
            score -= 10
        elif top_percentage < 20:
            score += 10  # Good distribution
        
        # Official verification
        if verification.get("verified", False):
            score += 20
        
        # Adjust for risks
        risks = verification.get("risks", [])
        score -= len(risks) * 5
        
        # Clamp to 0-100 range
        return max(0, min(100, score))
    
    def _persist_cache(self) -> None:
        """Persist verification cache to disk"""
        try:
            # Convert cache to serializable format
            cache_data = {}
            for key, (value, timestamp) in self.verification_cache.cache.items():
                cache_data[key] = {
                    "data": value,
                    "timestamp": timestamp
                }
            
            # Save to file
            with open("security_verification_cache.json", "w") as f:
                json.dump(cache_data, f)
                
            logger.debug(f"Persisted verification cache with {len(cache_data)} entries")
            
        except Exception as e:
            logger.warning(f"Error persisting verification cache: {str(e)}")
    
    def _load_cache(self) -> None:
        """Load verification cache from disk"""
        try:
            if os.path.exists("security_verification_cache.json"):
                with open("security_verification_cache.json", "r") as f:
                    cache_data = json.load(f)
                
                # Convert to cache format
                for key, entry in cache_data.items():
                    if time.time() - entry["timestamp"] <= CACHE_EXPIRY:
                        self.verification_cache.cache[key] = (entry["data"], entry["timestamp"])
                
                logger.debug(f"Loaded verification cache with {len(self.verification_cache.cache)} valid entries")
                
        except Exception as e:
            logger.warning(f"Error loading verification cache: {str(e)}")
    
    async def verify_tokens_batch(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Verify a batch of tokens in parallel
        
        Args:
            tokens: List of token dictionaries
            
        Returns:
            List of verification results
        """
        if not tokens:
            return []
        
        logger.info(f"Verifying batch of {len(tokens)} tokens")
        
        # Create tasks for all tokens
        tasks = [self.verify_token_security(token) for token in tokens]
        
        # Process them in parallel
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Filter out exceptions
        verification_results = []
        for token, result in zip(tokens, results):
            if isinstance(result, Exception):
                logger.warning(f"Error verifying token {token.get('address')}: {str(result)}")
                # Add a failed verification result
                verification_results.append({
                    "address": token.get("address"),
                    "verified": False,
                    "security_score": 0,
                    "error": f"Verification failed: {str(result)}",
                    "risks": ["Verification error"]
                })
            else:
                verification_results.append(result)
        
        return verification_results
    
    def get_metrics(self) -> Dict[str, Any]:
        """
        Get verifier metrics
        
        Returns:
            Dictionary of metrics
        """
        success_rate = (self.success_count / self.verification_count * 100) if self.verification_count > 0 else 0
        cache_rate = (self.cached_count / (self.verification_count + self.cached_count) * 100) if (self.verification_count + self.cached_count) > 0 else 0
        
        return {
            "verifications": {
                "total": self.verification_count,
                "success": self.success_count,
                "success_rate": success_rate
            },
            "cache": {
                "hits": self.cached_count,
                "cache_rate": cache_rate,
                "size": len(self.verification_cache.cache)
            },
            "performance": {
                "concurrency": MAX_CONCURRENCY,
                "timeout": VERIFICATION_TIMEOUT
            }
        }
    
    async def close(self) -> None:
        """Close all resources"""
        await self.solana_fm.close()
        await self.helius.close()
        
        # Persist cache before closing
        self._persist_cache()

async def test_security_verifier():
    """Test the optimized security verifier"""
    logger.info("Testing Optimized Security Verifier")
    
    verifier = OptimizedSecurityVerifier()
    
    try:
        # Test with Wrapped SOL
        sol_address = "So11111111111111111111111111111111111111112"
        sol_token = {"address": sol_address, "symbol": "SOL", "name": "Wrapped SOL"}
        
        logger.info(f"Verifying Wrapped SOL: {sol_address}")
        result = await verifier.verify_token_security(sol_token)
        
        logger.info(f"Verification result: {json.dumps(result, indent=2)}")
        
        # Test batch verification
        test_tokens = [
            {"address": "So11111111111111111111111111111111111111112", "symbol": "SOL", "name": "Wrapped SOL"},
            {"address": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263", "symbol": "BONK", "name": "Bonk"}
        ]
        
        logger.info("Verifying batch of tokens")
        batch_results = await verifier.verify_tokens_batch(test_tokens)
        
        logger.info(f"Batch verification results: {len(batch_results)} tokens verified")
        for token_result in batch_results:
            logger.info(f"{token_result.get('symbol', 'Unknown')}: Score {token_result.get('security_score')}%")
        
        # Get metrics
        metrics = verifier.get_metrics()
        logger.info(f"Verifier metrics: {json.dumps(metrics, indent=2)}")
        
        return all(r.get("security_score", 0) > 0 for r in batch_results)
        
    finally:
        await verifier.close()

if __name__ == "__main__":
    result = asyncio.run(test_security_verifier())
    print(f"Test {'passed' if result else 'failed'}")
    sys.exit(0 if result else 1)