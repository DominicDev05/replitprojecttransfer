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
import random
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Set, Tuple
from functools import lru_cache

import aiohttp
from tenacity import retry, stop_after_attempt, wait_exponential

from helius_api import HeliusAPI  # Import the optimized HeliusAPI class
from api_cache import ApiHealthMonitor, ApiCache, cacheable_api_call  # Import API cache utilities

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
CACHE_DIR = "data"
TOKENS_CACHE_FILE = os.path.join(CACHE_DIR, "helius_discovered_tokens.json")
MAX_AGE_HOURS = 48  # Only include tokens less than 48 hours old
RATE_LIMIT_BASE_DELAY = 0.5  # 500ms base delay between API calls
MAX_PARALLEL_TASKS = 5  # Maximum number of parallel tasks
TOKEN_METADATA_CACHE_TTL = 3600  # Cache token metadata for 1 hour
META_PROGRAMS_CACHE_TTL = 7200  # Cache metaprograms for 2 hours
TOKEN_CREATION_CACHE_TTL = 86400  # Cache creation dates for 24 hours

# Ensure cache directory exists
os.makedirs(CACHE_DIR, exist_ok=True)

# High-value addresses to monitor for new token activity
ACTIVITY_ADDRESSES = [
    # Jupiter-related addresses
    "JUP4Fb2cqiRUcaTHdrPC8h2gNsA2ETXiPDD33WcGuJB",   # Jupiter v4 Program
    "JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4",   # Jupiter Program
    
    # Raydium-related addresses
    "CAMMCzo5YL8w4VFF8KVHrK22GGUsp5VTaW7grrKgrWqK", # Raydium Concentrated AMM
    "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8", # Raydium Pool V4 (AMM)
    
    # Other high-value DeFi/Token addresses
    "G4YkbRN4nFQGmQH1uZkKDvKnzzmZhnwbgiGvq8sG2kxT", # Meteora
    "So11111111111111111111111111111111111111112",  # Wrapped SOL
]

# Memecoin-related terms to filter for potential memecoins
MEMECOIN_KEYWORDS = [
    "doge", "shiba", "shib", "pepe", "wojak", "chad", "moon", "elon", 
    "based", "frog", "cat", "monkey", "ape", "dog", "bird", "friend",
    "bonk", "inu", "meme", "floki", "king", "coin", "baby", "cute", 
    "space", "rocket", "trump", "biden", "lambo", "tendies", "stonk",
    "gme", "amc", "diamond", "hands", "hodl", "fomo", "yolo", "wen",
    "wif", "silly", "fun", "lol", "kek", "bork", "meow", "pixel"
]

class HeliusDiscovery:
    """
    Uses Helius API to discover new tokens on Solana with optimized performance
    """
    
    def __init__(self):
        """Initialize the optimized Helius discovery module"""
        self.helius_client = HeliusAPI()  # Use the dedicated HeliusAPI client
        self.api_health = ApiHealthMonitor()  # Track API health
        self.api_cache = ApiCache()  # For caching API responses
        self.session = None  # HTTP session for additional API calls
        self.seen_transaction_signatures = set()  # Track processed transactions
        self.batch_size = 3  # Process addresses in small batches
        self.delay_factor = 1.0  # Dynamic delay factor based on rate limits
        self.cached_tokens = self._load_cached_tokens()
        self.metadata_cache = {}  # In-memory cache for token metadata
        self.creation_cache = {}  # In-memory cache for token creation dates
        self.discovery_stats = {
            "discovered_tokens": 0,
            "processed_transactions": 0,
            "found_tokens_in_txs": 0,
            "api_calls": 0,
            "cache_hits": 0,
            "rate_limited": 0,
        }

        # Potential program IDs involved in token creation/transfers
        self.token_related_programs = self._load_token_programs()
        
    def _load_token_programs(self) -> List[str]:
        """Load token-related program IDs"""
        # Default programs that are definitely token-related
        default_programs = [
            "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",  # Token Program
            "metaqbxxUerdq28cj1RbAWkYQm3ybzjb6a8bt518x1s",  # Metaplex Token Metadata Program
        ]
        
        # Try to load from cache
        cache_file = os.path.join(CACHE_DIR, "token_programs.json")
        try:
            if os.path.exists(cache_file):
                with open(cache_file, 'r') as f:
                    cached_data = json.load(f)
                    if 'last_updated' in cached_data:
                        # Check if cache is still valid (less than 24 hours old)
                        last_updated = cached_data['last_updated']
                        now = int(time.time())
                        if now - last_updated < META_PROGRAMS_CACHE_TTL:
                            logger.info(f"Loaded {len(cached_data['programs'])} token programs from cache")
                            return cached_data['programs']
        except Exception as e:
            logger.error(f"Error loading token programs: {e}")
        
        return default_programs
    
    def _save_token_programs(self, programs: List[str]):
        """Save updated token-related programs to cache"""
        cache_file = os.path.join(CACHE_DIR, "token_programs.json")
        try:
            with open(cache_file, 'w') as f:
                json.dump({
                    'programs': programs,
                    'last_updated': int(time.time())
                }, f)
            logger.info(f"Saved {len(programs)} token programs to cache")
        except Exception as e:
            logger.error(f"Error saving token programs: {e}")
        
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
    
    async def close(self):
        """Close the session"""
        if self.helius_client:
            await self.helius_client.close()
    
    async def discover_tokens(self) -> List[Dict[str, Any]]:
        """
        Discover new tokens using Helius API
        
        Returns:
            List of token data
        """
        start_time = time.time()
        all_tokens = []
        seen_addresses = set()
        
        # Reset discovery stats
        self.discovery_stats = {
            "discovered_tokens": 0,
            "processed_transactions": 0,
            "found_tokens_in_txs": 0,
            "api_calls": 0,
            "cache_hits": 0,
            "rate_limited": 0,
        }
        
        # Method 1: Discover from transactions of key addresses (most reliable method)
        try:
            # Process addresses in small random batches to avoid hitting rate limits
            # and to get good variety of potential tokens
            address_list = list(ACTIVITY_ADDRESSES)
            random.shuffle(address_list)  # Randomize to get different results each run
            
            for i in range(0, len(address_list), self.batch_size):
                batch = address_list[i:i+self.batch_size]
                
                # Process batch of addresses in parallel
                tasks = []
                for address in batch:
                    tasks.append(self._process_address_transactions(address))
                
                batch_results = await asyncio.gather(*tasks)
                
                # Combine results
                for tokens in batch_results:
                    for token in tokens:
                        address = token.get("address")
                        if address and address not in seen_addresses:
                            all_tokens.append(token)
                            seen_addresses.add(address)
                            self.discovery_stats["discovered_tokens"] += 1
        except Exception as e:
            logger.error(f"Error in transaction-based discovery: {e}")
        
        # Normalize and filter tokens
        result = await self._normalize_tokens(all_tokens)
        
        # Update cache with new tokens
        for token in result:
            address = token.get("address")
            if address:
                self.cached_tokens[address] = token
        
        self._save_cached_tokens()
        
        # Log discovery stats
        elapsed = time.time() - start_time
        logger.info(f"Discovery completed in {elapsed:.2f}s")
        logger.info(f"Stats: {json.dumps(self.discovery_stats)}")
        logger.info(f"Discovered {len(result)} tokens via Helius API")
        
        return result
    
    async def _process_address_transactions(self, address: str) -> List[Dict[str, Any]]:
        """
        Process transactions for a specific address
        
        Args:
            address: Address to process
            
        Returns:
            List of discovered tokens
        """
        # Cache key including the address to avoid repeated lookups
        cache_key = f"helius_address_transactions_{address}"
        
        # Try to get from cache first
        cache_hit, cached_data = self.api_cache.get_cached_data(cache_key)
        if cache_hit:
            self.discovery_stats["cache_hits"] += 1
            return cached_data
        
        discovered_tokens = []
        
        try:
            # Get signatures with adaptive rate limiting
            await self._adaptive_sleep()
            
            # Get recent signatures for this address (limit to 10)
            success, signatures = await self.helius_client._make_rpc_request(
                "getSignaturesForAddress",
                [address, {"limit": 10}]
            )
            
            self.discovery_stats["api_calls"] += 1
            
            if not success or not signatures or not isinstance(signatures, list):
                logger.warning(f"Failed to get signatures for address {address}")
                return []
            
            logger.info(f"Found {len(signatures)} signatures for {address}")
            
            # Process each transaction, but with a limit to prevent excessive API usage
            processed_count = 0
            for sig_info in signatures[:5]:  # Limit to 5 transactions per address
                sig = sig_info.get("signature")
                if not sig or sig in self.seen_transaction_signatures:
                    continue
                
                self.seen_transaction_signatures.add(sig)
                
                # Apply adaptive rate limiting
                await self._adaptive_sleep()
                
                # Get transaction details with all the data we need
                tx_success, tx = await self.helius_client._make_rpc_request(
                    "getTransaction",
                    [sig, {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 0}]
                )
                
                self.discovery_stats["api_calls"] += 1
                self.discovery_stats["processed_transactions"] += 1
                
                if not tx_success or not tx:
                    logger.warning(f"Failed to get transaction {sig}")
                    continue
                
                # Process this transaction to extract tokens
                tokens_in_tx = await self._extract_tokens_from_transaction(tx)
                
                # Add to discovered tokens
                if tokens_in_tx:
                    self.discovery_stats["found_tokens_in_txs"] += 1
                    logger.info(f"Found {len(tokens_in_tx)} tokens in transaction {sig[:10]}...")
                    discovered_tokens.extend(tokens_in_tx)
                
                processed_count += 1
                
                # If we've found enough tokens, stop processing to save API calls
                if len(discovered_tokens) >= 20:
                    break
            
            # Cache the result
            self.api_cache.save_to_cache(cache_key, discovered_tokens)
            
            return discovered_tokens
        except asyncio.TimeoutError:
            logger.warning(f"Timeout processing address {address}")
            self.delay_factor = min(self.delay_factor * 1.5, 10.0)  # Increase delay
            return []
        except Exception as e:
            if "rate limit" in str(e).lower():
                self.discovery_stats["rate_limited"] += 1
                self.delay_factor = min(self.delay_factor * 2.0, 10.0)  # Double delay on rate limits
            logger.error(f"Error processing address {address}: {e}")
            return []
    
    async def _extract_tokens_from_transaction(self, tx: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Extract token data from a transaction
        
        Args:
            tx: Transaction data
            
        Returns:
            List of token data
        """
        extracted_tokens = []
        created_at = tx.get("blockTime", int(time.time())) * 1000
        
        try:
            # 1. Extract from token balances
            meta = tx.get("meta", {})
            token_balances = meta.get("postTokenBalances", [])
            
            mint_addresses = set()
            for balance in token_balances:
                mint = balance.get("mint")
                if mint:
                    mint_addresses.add(mint)
            
            # 2. Extract from parsed instructions that might involve token creation
            transaction = tx.get("transaction", {})
            message = transaction.get("message", {})
            instructions = message.get("instructions", [])
            
            for instruction in instructions:
                program_id = instruction.get("programId", "")
                
                # Check if it's a known token-related program
                if program_id in self.token_related_programs:
                    # Extract from parsed instruction data
                    if "parsed" in instruction and isinstance(instruction["parsed"], dict):
                        parsed = instruction["parsed"]
                        
                        # Check for token creation instructions
                        if parsed.get("type") in ["initializeMint", "mintTo", "createMint"]:
                            info = parsed.get("info", {})
                            mint = info.get("mint")
                            if mint:
                                mint_addresses.add(mint)
            
            # Create token entries
            for mint in mint_addresses:
                # Compute a simple "memecoin probability" based on the mint address
                # (just a heuristic, detailed verification happens later)
                memecoin_probability = await self._estimate_memecoin_probability(mint)
                
                token_data = {
                    "address": mint,
                    "created_at": created_at,
                    "memecoin_probability": memecoin_probability,
                    "tx_signature": tx.get("transaction", {}).get("signatures", [""])[0]
                }
                extracted_tokens.append(token_data)
            
            return extracted_tokens
        except Exception as e:
            logger.error(f"Error extracting tokens from transaction: {e}")
            return []
    
    async def _get_token_metadata(self, mint_address: str) -> Dict[str, Any]:
        """
        Get token metadata from the chain
        
        Args:
            mint_address: Token mint address
            
        Returns:
            Token metadata or empty dict if not found
        """
        try:
            # Ensure we have a session
            session = await self.ensure_session()
            
            # Try to get metadata from helius
            base_url = "https://mainnet.helius-rpc.com/?api-key=" + os.environ.get("HELIUS_API_KEY", "")
            
            # Prepare the request
            payload = {
                "jsonrpc": "2.0",
                "id": "get-token-metadata",
                "method": "getTokenMetadata",
                "params": [mint_address]
            }
            
            async with session.post(base_url, json=payload) as response:
                if response.status == 200:
                    data = await response.json()
                    
                    if "result" in data and data["result"] and "metadata" in data["result"]:
                        metadata = data["result"]
                        return metadata
            
            # If no metadata found or error occurred, return empty dict
            return {}
        
        except Exception as e:
            logger.warning(f"Error getting token metadata for {mint_address}: {e}")
            return {}
    
    async def _estimate_memecoin_probability(self, mint_address: str) -> float:
        """
        Estimate probability that a token is a memecoin based on metadata and patterns
        This is a more sophisticated version that uses our memecoin analyzer
        
        Args:
            mint_address: Token mint address
            
        Returns:
            Probability (0.0-1.0) that this token is a memecoin
        """
        # Get metadata to analyze
        metadata = await self._get_token_metadata(mint_address)
        
        # Import our memecoin analyzer (import here to avoid circular imports)
        try:
            from memecoin_analyzer import get_memecoin_analyzer
            analyzer = get_memecoin_analyzer()
            
            # Extract basic info
            name = metadata.get("metadata", {}).get("name", "")
            symbol = metadata.get("metadata", {}).get("symbol", "")
            
            # Extract metrics when available
            metrics = {}
            if "value" in metadata and isinstance(metadata["value"], dict):
                metrics = {
                    "liquidity": metadata["value"].get("liquidity", 0),
                    "market_cap": metadata["value"].get("marketCap", 0),
                    "volume_24h": metadata["value"].get("volume24h", 0),
                    "price": metadata["value"].get("price", 0)
                }
            
            # Use the analyzer to get probability
            analysis = analyzer.estimate_memecoin_probability(
                token_address=mint_address,
                name=name,
                symbol=symbol,
                metrics=metrics
            )
            
            return analysis["probability"]
        
        except ImportError:
            logger.warning("Memecoin analyzer not available, using default probability")
            return 0.5
        except Exception as e:
            logger.warning(f"Error analyzing token {mint_address}: {e}")
            return 0.5
    
    async def ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=10)
            )
        return self.session
        
    async def close(self):
        """Close resources"""
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None
            logger.info("Closed Helius discovery session")
    
    async def _adaptive_sleep(self):
        """Sleep with adaptive delay based on rate limit history"""
        delay = RATE_LIMIT_BASE_DELAY * self.delay_factor
        
        # Add some jitter to avoid synchronized requests
        jitter = random.uniform(0.8, 1.2)
        delay *= jitter
        
        # Reduce delay if things are going well
        if self.discovery_stats.get("rate_limited", 0) == 0 and self.discovery_stats.get("api_calls", 0) > 10:
            self.delay_factor = max(1.0, self.delay_factor * 0.9)
        
        await asyncio.sleep(delay)
    
    @lru_cache(maxsize=1000)
    async def _get_token_metadata(self, address: str) -> Dict[str, Any]:
        """
        Get token metadata with caching
        
        Args:
            address: Token mint address
            
        Returns:
            Token metadata
        """
        # Use in-memory cache first for fastest access
        if address in self.metadata_cache:
            cache_entry = self.metadata_cache[address]
            # Check if cache is still valid
            if time.time() - cache_entry["timestamp"] < TOKEN_METADATA_CACHE_TTL:
                return cache_entry["data"]
        
        # Check if we have it in persistent cache
        if address in self.cached_tokens:
            if "metadata" in self.cached_tokens[address]:
                # Update in-memory cache
                self.metadata_cache[address] = {
                    "data": self.cached_tokens[address]["metadata"],
                    "timestamp": time.time()
                }
                return self.cached_tokens[address]["metadata"]
        
        try:
            # Apply adaptive rate limiting
            await self._adaptive_sleep()
            
            # Use the HeliusAPI client to get metadata
            metadata = await self.helius_client.get_token_metadata(address)
            self.discovery_stats["api_calls"] += 1
            
            # Update in-memory cache
            self.metadata_cache[address] = {
                "data": metadata,
                "timestamp": time.time()
            }
            
            return metadata
        except Exception as e:
            if "rate limit" in str(e).lower():
                self.discovery_stats["rate_limited"] += 1
                self.delay_factor = min(self.delay_factor * 2.0, 10.0)
            logger.error(f"Error getting token metadata: {e}")
            return {}
    
    @lru_cache(maxsize=1000)
    async def _get_creation_timestamp(self, address: str) -> Optional[int]:
        """
        Get creation timestamp for a token with caching
        
        Args:
            address: Token mint address
            
        Returns:
            Unix timestamp in milliseconds or None
        """
        # Use in-memory cache first for fastest access
        if address in self.creation_cache:
            cache_entry = self.creation_cache[address]
            # Check if cache is still valid
            if time.time() - cache_entry["timestamp"] < TOKEN_CREATION_CACHE_TTL:
                return cache_entry["data"]
        
        # Check if we have it in persistent cache
        if address in self.cached_tokens:
            if "created_at" in self.cached_tokens[address]:
                # Update in-memory cache
                self.creation_cache[address] = {
                    "data": self.cached_tokens[address]["created_at"],
                    "timestamp": time.time()
                }
                return self.cached_tokens[address]["created_at"]
        
        try:
            # Apply adaptive rate limiting
            await self._adaptive_sleep()
            
            # Get the first transaction for this token mint
            success, signatures = await self.helius_client._make_rpc_request(
                "getSignaturesForAddress",
                [address, {"limit": 1, "before": ""}]  # Empty "before" gets the oldest first
            )
            
            self.discovery_stats["api_calls"] += 1
            
            if success and signatures and isinstance(signatures, list) and len(signatures) > 0:
                oldest_sig = signatures[-1]  # Last one is the oldest
                slot_time = oldest_sig.get("blockTime")
                
                if slot_time:
                    # Convert to milliseconds
                    created_at = slot_time * 1000
                    
                    # Update in-memory cache
                    self.creation_cache[address] = {
                        "data": created_at,
                        "timestamp": time.time()
                    }
                    
                    return created_at
            
            # Fallback: Return current time
            current_time = int(time.time() * 1000)
            
            # Update in-memory cache
            self.creation_cache[address] = {
                "data": current_time,
                "timestamp": time.time()
            }
            
            return current_time
        except Exception as e:
            if "rate limit" in str(e).lower():
                self.discovery_stats["rate_limited"] += 1
                self.delay_factor = min(self.delay_factor * 2.0, 10.0)
            logger.error(f"Error getting creation timestamp: {e}")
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
        
        # Process tokens in parallel batches to speed up processing
        tasks = []
        for token in tokens:
            address = token.get("address")
            if not address or address in seen_addresses:
                continue
            
            seen_addresses.add(address)
            tasks.append(self._normalize_token(token, current_time))
            
            # Process in batches of MAX_PARALLEL_TASKS
            if len(tasks) >= MAX_PARALLEL_TASKS:
                batch_results = await asyncio.gather(*tasks)
                normalized.extend([r for r in batch_results if r is not None])
                tasks = []
                
                # Apply adaptive rate limiting between batches
                await self._adaptive_sleep()
        
        # Process remaining tokens
        if tasks:
            batch_results = await asyncio.gather(*tasks)
            normalized.extend([r for r in batch_results if r is not None])
        
        return normalized
    
    async def _normalize_token(self, token: Dict[str, Any], current_time: int) -> Optional[Dict[str, Any]]:
        """
        Normalize a single token
        
        Args:
            token: Token data
            current_time: Current time in milliseconds
            
        Returns:
            Normalized token data or None if token should be filtered out
        """
        try:
            address = token.get("address")
            
            # Get metadata and creation timestamp
            metadata = await self._get_token_metadata(address)
            created_at = token.get("created_at") or await self._get_creation_timestamp(address)
            
            if not created_at:
                # Skip tokens with unknown creation time
                return None
            
            # Calculate age in hours
            age_hours = (current_time - created_at) / (1000 * 60 * 60)
            
            # Only include tokens less than MAX_AGE_HOURS old
            if age_hours > MAX_AGE_HOURS:
                return None
            
            # Check if token name or symbol contains memecoin keywords
            symbol = metadata.get("symbol", "").lower()
            name = metadata.get("name", "").lower()
            
            memecoin_score = token.get("memecoin_probability", 0.5)
            
            # Increase probability if name/symbol contains memecoin keywords
            for keyword in MEMECOIN_KEYWORDS:
                if keyword.lower() in symbol or keyword.lower() in name:
                    memecoin_score = min(1.0, memecoin_score + 0.1)
            
            # Normalize data
            normalized_token = {
                "address": address,
                "symbol": metadata.get("symbol") or token.get("symbol", ""),
                "name": metadata.get("name") or token.get("name", ""),
                "created_at": created_at,
                "age_hours": age_hours,
                "metadata": metadata,
                "source": "helius",
                "memecoin_probability": memecoin_score,
                "discovery_tx": token.get("tx_signature", "")
            }
            
            return normalized_token
        except Exception as e:
            logger.error(f"Error normalizing token {token.get('address')}: {e}")
            return None

# For backwards compatibility 
OptimizedHeliusDiscovery = HeliusDiscovery

async def main():
    """Test the Helius discovery module"""
    discovery = HeliusDiscovery()
    try:
        logger.info("Starting optimized Helius token discovery...")
        start_time = time.time()
        
        tokens = await discovery.discover_tokens()
        
        elapsed = time.time() - start_time
        logger.info(f"Discovered {len(tokens)} tokens in {elapsed:.2f}s")
        
        # Print newest tokens
        sorted_tokens = sorted(tokens, key=lambda x: x.get("age_hours", float('inf')))
        for i, token in enumerate(sorted_tokens[:5]):
            memecoin_prob = token.get("memecoin_probability", 0.0) * 100
            logger.info(f"{i+1}. {token.get('symbol')} - {token.get('name')} - "
                        f"Age: {token.get('age_hours', 'Unknown'):.1f}h - "
                        f"Memecoin Prob: {memecoin_prob:.1f}%")
    finally:
        await discovery.close()

if __name__ == "__main__":
    asyncio.run(main())