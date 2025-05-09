#!/usr/bin/env python3
"""
Enhanced Resilient Token Discovery

This module provides a resilient token discovery pipeline that integrates multiple
data sources with automatic fallbacks when APIs are unavailable.

Fallback Chain:
1. DexScreener (primary)
2. Jupiter (fallback for token list)
3. Helius (fallback for on-chain activity)
4. BirdEye (price enrichment only)
"""

import os
import time
import json
import asyncio
import logging
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime

# Import all data source adapters
# We'll mock the imports here, assuming these modules exist
try:
    from enhanced_dexscreener_api import EnhancedDexScreenerDiscovery
except ImportError:
    # Provide a stub for testing
    class EnhancedDexScreenerDiscovery:
        async def discover_tokens(self, *args, **kwargs):
            return []
        async def get_token_price(self, *args, **kwargs):
            return None

try:
    from fixed_birdeye_discovery import FixedBirdEyeDiscovery
except ImportError:
    # Provide a stub for testing
    class FixedBirdEyeDiscovery:
        async def enrich_token_data(self, tokens):
            return tokens
        async def get_token_price(self, *args, **kwargs):
            return None

try:
    from helius_api import HeliusTokenDiscovery
except ImportError:
    # Provide a stub for testing
    class HeliusTokenDiscovery:
        async def discover_tokens(self, *args, **kwargs):
            return []
        async def get_token_activity(self, *args, **kwargs):
            return {}

try:
    from alt_data_sources import AlternativeDataSources
except ImportError:
    # Provide a stub for testing
    class AlternativeDataSources:
        async def get_alternative_keywords(self):
            return []
        async def fetch_from_jupiter(self):
            return []

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class EnhancedResilientDiscovery:
    """
    Enhanced resilient token discovery that integrates multiple data sources
    with automatic fallbacks.
    """
    
    def __init__(self, cache_file: str = "discovery_cache.json", cache_ttl: int = 3600):
        """
        Initialize the enhanced resilient discovery
        
        Args:
            cache_file: Path to cache file
            cache_ttl: Cache time-to-live in seconds
        """
        self.cache_file = cache_file
        self.cache_ttl = cache_ttl
        
        # Initialize data sources
        self.dexscreener = EnhancedDexScreenerDiscovery()
        self.birdeye = FixedBirdEyeDiscovery()
        self.helius = HeliusTokenDiscovery()
        self.alt_sources = AlternativeDataSources()
        
        # Discovery state
        self.discovery_in_progress = False
        self.last_discovery_time = 0
        self.discovery_interval = 300  # 5 minutes minimum between discovery runs
        
        # Metrics
        self.metrics = {
            "total_discoveries": 0,
            "tokens_discovered": 0,
            "dexscreener_discoveries": 0,
            "jupiter_discoveries": 0,
            "helius_discoveries": 0,
            "birdeye_price_lookups": 0,
            "fallbacks_triggered": 0
        }
        
        # Cache
        self.discovered_tokens = []
        self.load_cache()
    
    def load_cache(self):
        """Load discovered tokens from cache"""
        try:
            if os.path.exists(self.cache_file):
                with open(self.cache_file, 'r') as f:
                    cache_data = json.load(f)
                    
                    # Check if cache is still valid
                    if 'timestamp' in cache_data and time.time() - cache_data['timestamp'] < self.cache_ttl:
                        self.discovered_tokens = cache_data.get('tokens', [])
                        self.metrics = cache_data.get('metrics', self.metrics)
                        logger.info(f"Loaded {len(self.discovered_tokens)} tokens from cache")
                    else:
                        logger.info("Cache expired, will perform new discovery")
        except Exception as e:
            logger.error(f"Error loading cache: {e}")
    
    def save_cache(self):
        """Save discovered tokens to cache"""
        try:
            cache_data = {
                'timestamp': time.time(),
                'tokens': self.discovered_tokens,
                'metrics': self.metrics
            }
            
            with open(self.cache_file, 'w') as f:
                json.dump(cache_data, f)
                
            logger.info(f"Saved {len(self.discovered_tokens)} tokens to cache")
        except Exception as e:
            logger.error(f"Error saving cache: {e}")
    
    async def get_token_price(self, token_address: str) -> Optional[float]:
        """
        Get token price using the best available source
        
        Args:
            token_address: Token address
            
        Returns:
            Token price or None if not available
        """
        # Try DexScreener first
        price = await self.dexscreener.get_token_price(token_address)
        
        # If not available, try BirdEye
        if price is None:
            price = await self.birdeye.get_token_price(token_address)
            if price is not None:
                self.metrics["birdeye_price_lookups"] += 1
        
        return price
    
    async def discover_tokens(self, max_tokens: int = 50, force_discovery: bool = False) -> List[Dict]:
        """
        Discover tokens using the fallback chain
        
        Args:
            max_tokens: Maximum number of tokens to discover
            force_discovery: Force new discovery even if cache is valid
            
        Returns:
            List of discovered tokens
        """
        # Return cached tokens if we have a recent discovery
        current_time = time.time()
        if (not force_discovery and 
            self.discovered_tokens and 
            current_time - self.last_discovery_time < self.discovery_interval):
            logger.info(f"Using cached discovery results ({len(self.discovered_tokens)} tokens)")
            return self.discovered_tokens[:max_tokens]
        
        # Check if discovery is already in progress
        if self.discovery_in_progress:
            logger.warning("Discovery already in progress, returning cached results")
            return self.discovered_tokens[:max_tokens]
        
        self.discovery_in_progress = True
        self.metrics["total_discoveries"] += 1
        
        try:
            # Start with empty results
            discovered_tokens = []
            
            # Try DexScreener first
            try:
                logger.info("Attempting token discovery with DexScreener")
                dexscreener_tokens = await self.dexscreener.discover_tokens(max_tokens=max_tokens)
                
                if dexscreener_tokens and len(dexscreener_tokens) > 0:
                    logger.info(f"Successfully discovered {len(dexscreener_tokens)} tokens via DexScreener")
                    discovered_tokens.extend(dexscreener_tokens)
                    self.metrics["dexscreener_discoveries"] += 1
                else:
                    logger.warning("DexScreener discovery returned no tokens, trying fallbacks")
                    self.metrics["fallbacks_triggered"] += 1
            except Exception as e:
                logger.error(f"Error in DexScreener discovery: {e}")
                self.metrics["fallbacks_triggered"] += 1
            
            # If DexScreener didn't provide enough tokens, try Jupiter
            if len(discovered_tokens) < max_tokens:
                try:
                    logger.info("Attempting token discovery with Jupiter")
                    jupiter_tokens = await self.alt_sources.fetch_from_jupiter()
                    
                    if jupiter_tokens and len(jupiter_tokens) > 0:
                        # Filter out duplicates
                        existing_addresses = {t.get('address') for t in discovered_tokens}
                        unique_jupiter_tokens = [
                            t for t in jupiter_tokens 
                            if t.get('address') not in existing_addresses
                        ][:max_tokens - len(discovered_tokens)]
                        
                        if unique_jupiter_tokens:
                            logger.info(f"Successfully discovered {len(unique_jupiter_tokens)} additional tokens via Jupiter")
                            discovered_tokens.extend(unique_jupiter_tokens)
                            self.metrics["jupiter_discoveries"] += 1
                        else:
                            logger.warning("Jupiter discovery returned no unique tokens")
                    else:
                        logger.warning("Jupiter discovery returned no tokens")
                except Exception as e:
                    logger.error(f"Error in Jupiter discovery: {e}")
            
            # If still not enough, try Helius
            if len(discovered_tokens) < max_tokens:
                try:
                    logger.info("Attempting token discovery with Helius")
                    helius_tokens = await self.helius.discover_tokens(max_tokens=max_tokens)
                    
                    if helius_tokens and len(helius_tokens) > 0:
                        # Filter out duplicates
                        existing_addresses = {t.get('address') for t in discovered_tokens}
                        unique_helius_tokens = [
                            t for t in helius_tokens
                            if t.get('address') not in existing_addresses
                        ][:max_tokens - len(discovered_tokens)]
                        
                        if unique_helius_tokens:
                            logger.info(f"Successfully discovered {len(unique_helius_tokens)} additional tokens via Helius")
                            discovered_tokens.extend(unique_helius_tokens)
                            self.metrics["helius_discoveries"] += 1
                        else:
                            logger.warning("Helius discovery returned no unique tokens")
                    else:
                        logger.warning("Helius discovery returned no tokens")
                except Exception as e:
                    logger.error(f"Error in Helius discovery: {e}")
            
            # Enrich token data with BirdEye prices
            if discovered_tokens:
                try:
                    enriched_tokens = await self.birdeye.enrich_token_data(discovered_tokens)
                    discovered_tokens = enriched_tokens
                    logger.info(f"Enriched {len(discovered_tokens)} tokens with price data")
                except Exception as e:
                    logger.error(f"Error enriching token data: {e}")
            
            # Update state
            self.discovered_tokens = discovered_tokens
            self.last_discovery_time = current_time
            self.metrics["tokens_discovered"] += len(discovered_tokens)
            
            # Save cache
            self.save_cache()
            
            logger.info(f"Discovery complete, found {len(discovered_tokens)} tokens")
            return discovered_tokens[:max_tokens]
            
        finally:
            self.discovery_in_progress = False
    
    def get_metrics(self) -> Dict[str, Any]:
        """
        Get discovery metrics
        
        Returns:
            Dictionary of metrics
        """
        return {
            "total_discoveries": self.metrics["total_discoveries"],
            "tokens_discovered": self.metrics["tokens_discovered"],
            "discovery_sources": {
                "dexscreener": self.metrics["dexscreener_discoveries"],
                "jupiter": self.metrics["jupiter_discoveries"],
                "helius": self.metrics["helius_discoveries"]
            },
            "birdeye_price_lookups": self.metrics["birdeye_price_lookups"],
            "fallbacks_triggered": self.metrics["fallbacks_triggered"],
            "last_discovery_time": datetime.fromtimestamp(self.last_discovery_time).isoformat() if self.last_discovery_time else None,
            "cache_size": len(self.discovered_tokens)
        }

async def test_resilient_discovery():
    """Test the enhanced resilient discovery"""
    logger.info("Testing Enhanced Resilient Discovery...")
    
    # Initialize discovery
    discovery = EnhancedResilientDiscovery(cache_file="test_discovery_cache.json")
    
    # Test token discovery
    tokens = await discovery.discover_tokens(max_tokens=10)
    
    if tokens:
        logger.info(f"✅ Successfully discovered {len(tokens)} tokens")
        # Display the first few tokens
        for i, token in enumerate(tokens[:3]):
            logger.info(f"Token {i+1}: {token.get('symbol', 'Unknown')} - {token.get('address', 'Unknown')}")
            if 'price' in token:
                logger.info(f"  Price: ${token.get('price', 'Unknown')}")
    else:
        logger.warning("⚠️ No tokens discovered")
    
    # Test metrics
    metrics = discovery.get_metrics()
    logger.info(f"Discovery metrics: {metrics}")
    
    # Test token price lookup
    if tokens and len(tokens) > 0:
        token_address = tokens[0].get('address')
        if token_address:
            price = await discovery.get_token_price(token_address)
            if price is not None:
                logger.info(f"✅ Successfully retrieved price for {token_address}: ${price}")
            else:
                logger.warning(f"⚠️ Price not available for {token_address}")

if __name__ == "__main__":
    asyncio.run(test_resilient_discovery())