"""
Enhanced Token Discovery System

This module provides a significantly improved token discovery system that focuses on finding
high-quality tokens that are likely to pass our existing filter criteria. It combines multiple
discovery strategies with pre-filtering to maximize the number of tokens that meet our criteria.
"""

import os
import json
import time
import logging
import asyncio
import random
from typing import List, Dict, Any, Set, Optional
from datetime import datetime, timedelta

# Import auxiliary modules
from dexscreener_discovery import get_dexscreener_tokens
from alt_data_sources import AlternativeDataSources
from dynamic_search_terms import DynamicSearchTermGenerator
from updated_birdeye_api import UpdatedBirdEyeClient

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("enhanced_discovery")

# Constants
CACHE_DIR = "token_cache"
COMMON_TOKENS = {
    "SOL": "So11111111111111111111111111111111111111112",
    "USDC": "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",
    "BONK": "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263",
    "BERN": "uo3nTNkDHUKsGPiFSjYhhKo24g1ZjsMrYe9p9YQJBXk",
    "WIF": "EKpQGSJtjMFqKZ9KQanSqYXRcF8fBopzLHYxdM65QAQb",
    "JUP": "JUPyiwrYJFskUPiHa7hkeR8VUtAeFoSYbKedZNsDvCN",
}

class EnhancedTokenDiscovery:
    """
    Enhanced token discovery system that focuses on finding high-quality tokens
    that are likely to pass our filter criteria.
    """
    
    def __init__(self):
        """Initialize the enhanced token discovery system"""
        logger.info("Initializing enhanced token discovery system")
        
        # Ensure cache directory exists
        os.makedirs(CACHE_DIR, exist_ok=True)
        
        # Set up data sources and clients
        self.birdeye_client = UpdatedBirdEyeClient()
        self.alt_data_sources = AlternativeDataSources()
        self.search_term_generator = DynamicSearchTermGenerator()
        
        # Track known tokens
        self.known_tokens = self._load_known_tokens()
        
        # Set up additional tracking
        self.last_premium_search = 0
        self.last_market_stats_refresh = 0
        self.market_trends = {
            "hot_themes": [],
            "volume_leaders": [],
            "trending_tokens": []
        }
        
        # Pre-filter thresholds
        self.min_market_cap = 70000    # $70K
        self.max_market_cap = 11000000  # $11M
        self.min_volume = 10000        # $10K
        self.max_age_hours = 72        # 72 hours
    
    def _load_known_tokens(self) -> Set[str]:
        """
        Load previously discovered token addresses from history
        
        Returns:
            Set of known token addresses
        """
        known_addresses = set(COMMON_TOKENS.values())
        
        try:
            # Load from our token registry
            cache_file = os.path.join(CACHE_DIR, "known_tokens.json")
            if os.path.exists(cache_file):
                with open(cache_file, 'r') as f:
                    token_data = json.load(f)
                    if isinstance(token_data, dict) and "addresses" in token_data:
                        known_addresses.update(token_data["addresses"])
                        logger.info(f"Loaded {len(token_data['addresses'])} known token addresses")
        except Exception as e:
            logger.error(f"Error loading known tokens: {e}")
        
        return known_addresses
    
    def _save_known_tokens(self):
        """Save the updated list of known token addresses"""
        try:
            cache_file = os.path.join(CACHE_DIR, "known_tokens.json")
            token_data = {
                "addresses": list(self.known_tokens),
                "last_updated": datetime.now().isoformat()
            }
            
            with open(cache_file, 'w') as f:
                json.dump(token_data, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving known tokens: {e}")
            
    async def _update_market_trends(self, force_refresh=False):
        """
        Update market trends data to guide token discovery
        
        Args:
            force_refresh: Force refresh even if recently updated
        """
        now = time.time()
        
        # Only refresh every 30 minutes unless forced
        if not force_refresh and now - self.last_market_stats_refresh < 1800:
            return
            
        logger.info("Updating market trends data")
        
        try:
            # Get trending tokens from DexScreener
            dex_tokens = await get_dexscreener_tokens()
            
            # Extract trending tokens with high volume
            volume_leaders = []
            for token in dex_tokens:
                if token.get("volume_24h", 0) > 100000:  # $100K volume
                    volume_leaders.append({
                        "address": token.get("address"),
                        "symbol": token.get("symbol"),
                        "name": token.get("name"),
                        "volume_24h": token.get("volume_24h", 0)
                    })
            
            # Sort by volume
            volume_leaders.sort(key=lambda x: x.get("volume_24h", 0), reverse=True)
            self.market_trends["volume_leaders"] = volume_leaders[:20]
            
            # Use dynamic search term generator to identify hot themes
            hot_themes = await self.search_term_generator.get_search_terms(limit=30)
            self.market_trends["hot_themes"] = hot_themes
            
            # Get trending tokens from BirdEye
            try:
                birdeye_trending = await self.birdeye_client.get_trending_tokens(limit=20)
                self.market_trends["trending_tokens"] = birdeye_trending
            except Exception as e:
                logger.warning(f"Error getting BirdEye trending tokens: {e}")
            
            self.last_market_stats_refresh = now
            logger.info(f"Updated market trends: {len(volume_leaders)} volume leaders, {len(hot_themes)} hot themes")
            
        except Exception as e:
            logger.error(f"Error updating market trends: {e}")
    
    async def _search_for_high_quality_tokens(self, batch_size=200, max_batches=10) -> List[Dict[str, Any]]:
        """
        Conduct a premium search for high-quality tokens using targeted queries
        
        Args:
            batch_size: Number of tokens to process in each batch
            max_batches: Maximum number of batches to process
            
        Returns:
            List of high-quality tokens
        """
        now = time.time()
        
        # Only do premium search once per hour
        if now - self.last_premium_search < 3600:
            logger.info("Premium search already conducted within the last hour, skipping")
            return []
            
        logger.info("Starting premium search for high-quality tokens")
        
        # Update market trends to use the latest data
        await self._update_market_trends(force_refresh=True)
        
        # Strategy 1: Search for tokens that match hot themes with good metrics
        high_quality_tokens = []
        search_terms = self.market_trends["hot_themes"][:30]  # Use top 30 themes
        tokens_checked = 0
        quality_found = 0
        
        # Process each search term
        try:
            premium_search_tokens = []
            
            # Get tokens from DexScreener
            dex_tokens = await get_dexscreener_tokens()
            if dex_tokens:
                premium_search_tokens.extend(dex_tokens)
                
            # Get tokens from Helius (recent transactions API)
            try:
                helius_tokens = await self.alt_data_sources.fetch_from_helius(limit=50)
                if helius_tokens:
                    premium_search_tokens.extend(helius_tokens)
            except Exception as e:
                logger.warning(f"Error getting Helius tokens: {e}")
                
            # Get recent tokens from BirdEye
            try:
                birdeye_tokens = await self.birdeye_client.get_new_tokens(limit=50)
                if birdeye_tokens:
                    premium_search_tokens.extend(birdeye_tokens)
            except Exception as e:
                logger.warning(f"Error getting BirdEye new tokens: {e}")
            
            # Get tokens from Jupiter's token list
            try:
                jupiter_tokens = await self.alt_data_sources.fetch_from_jupiter()
                
                # Apply strict age filtering to Jupiter tokens since there are so many
                filtered_jupiter = []
                for token in jupiter_tokens:
                    created_timestamp = token.get("created_at", 0)
                    if created_timestamp:
                        created_time = datetime.fromtimestamp(created_timestamp)
                        age_hours = (datetime.now() - created_time).total_seconds() / 3600
                        if age_hours <= self.max_age_hours:
                            filtered_jupiter.append(token)
                
                if filtered_jupiter:
                    premium_search_tokens.extend(filtered_jupiter)
            except Exception as e:
                logger.warning(f"Error getting Jupiter tokens: {e}")
            
            # Deduplicate tokens
            deduplicated_tokens = {}
            for token in premium_search_tokens:
                address = token.get("address")
                if address and address not in self.known_tokens:
                    deduplicated_tokens[address] = token
            
            # Check if tokens meet our quality criteria
            for address, token in deduplicated_tokens.items():
                tokens_checked += 1
                
                # Check if token is less than max_age_hours old
                created_at = token.get("created_at", 0)
                if created_at:
                    created_time = datetime.fromtimestamp(created_at)
                    age_hours = (datetime.now() - created_time).total_seconds() / 3600
                    if age_hours > self.max_age_hours:
                        continue
                
                # Check basic metrics to pre-filter
                market_cap = token.get("market_cap", 0)
                volume_24h = token.get("volume_24h", 0)
                liquidity = token.get("liquidity", 0)
                
                # Pre-filter checks (more lenient than final filter)
                if market_cap < self.min_market_cap * 0.8:  # 20% below min threshold
                    continue
                    
                if market_cap > self.max_market_cap * 1.2:  # 20% above max threshold
                    continue
                    
                if volume_24h < self.min_volume * 0.5:  # 50% below min threshold
                    continue
                
                # Check token name and symbol for obvious scams
                symbol = token.get("symbol", "").lower()
                name = token.get("name", "").lower()
                
                # Skip tokens with obvious scam markers
                scam_terms = ["scam", "rugpull", "rug", "fake", "test", "honeypot"]
                if any(term in symbol or term in name for term in scam_terms):
                    continue
                
                # It passed our pre-filter checks, add more details
                standardized = self._standardize_token_data(token)
                
                # Try to enrich the data
                try:
                    price_data = await self.birdeye_client.get_token_price(address)
                    if price_data:
                        standardized["price"] = price_data.get("price", standardized.get("price", 0))
                        standardized["price_change_24h"] = price_data.get("price_change_24h", standardized.get("price_change_24h", 0))
                        standardized["market_cap"] = price_data.get("market_cap", standardized.get("market_cap", 0))
                        standardized["volume_24h"] = price_data.get("volume_24h", standardized.get("volume_24h", 0))
                except Exception as e:
                    logger.debug(f"Error enriching token data: {e}")
                
                # Calculate quality score
                quality_score = self._calculate_quality_score(standardized)
                standardized["quality_score"] = quality_score
                
                # Only add high-quality tokens
                if quality_score >= 6:  # Minimum quality score threshold
                    high_quality_tokens.append(standardized)
                    quality_found += 1
                
                # Skip the rest if we've found enough quality tokens
                if quality_found >= 100:
                    break
                
                # Enforce batch limits to avoid processing too many tokens
                if tokens_checked >= batch_size * max_batches:
                    logger.info(f"Reached max tokens to check: {tokens_checked}")
                    break
        
        except Exception as e:
            logger.error(f"Error during premium search: {e}")
        
        self.last_premium_search = now
        logger.info(f"Premium search complete: checked {tokens_checked} tokens, found {quality_found} high-quality tokens")
        
        # Sort by quality score
        high_quality_tokens.sort(key=lambda x: x.get("quality_score", 0), reverse=True)
        return high_quality_tokens
        
    def _standardize_token_data(self, token: Dict[str, Any]) -> Dict[str, Any]:
        """
        Standardize token data format
        
        Parameters:
            token: Raw token data
            
        Returns:
            Standardized token data
        """
        # Create a new standardized token dictionary
        standardized = {
            "address": token.get("address", ""),
            "symbol": token.get("symbol", ""),
            "name": token.get("name", token.get("symbol", "")),
        }
        
        # Add price information
        standardized["price"] = token.get("price", 0.0)
        standardized["price_change_24h"] = token.get("price_change_24h", 0.0)
        standardized["volume_24h"] = token.get("volume_24h", 0.0)
        standardized["market_cap"] = token.get("market_cap", 0.0)
        standardized["liquidity"] = token.get("liquidity", 0.0)
        
        # Timestamps
        created_at = token.get("created_at", token.get("creation_time", time.time()))
        if isinstance(created_at, str):
            try:
                created_at = datetime.fromisoformat(created_at).timestamp()
            except:
                created_at = time.time()
                
        standardized["created_at"] = created_at
        standardized["discovery_time"] = time.time()
        
        # Calculate additional metrics
        if "created_at" in standardized:
            try:
                created_time = datetime.fromtimestamp(standardized["created_at"])
                standardized["age_hours"] = (datetime.now() - created_time).total_seconds() / 3600
            except:
                standardized["age_hours"] = 0
                
        # Add memecoin score
        standardized["memecoin_score"] = self._calculate_memecoin_score(standardized)
        
        # Add source
        standardized["source"] = token.get("source", "unknown")
        
        return standardized
        
    def _calculate_memecoin_score(self, token: Dict[str, Any]) -> int:
        """
        Calculate a score for how likely this is to be a memecoin
        
        Parameters:
            token: Token data
            
        Returns:
            Memecoin score from 0-10
        """
        score = 0
        symbol = token.get("symbol", "").lower()
        name = token.get("name", "").lower()
        
        # Check for common memecoin terms in name/symbol
        meme_terms = ["meme", "dog", "cat", "pepe", "shib", "doge", "elon", "wojak", "frog", 
                    "moon", "cum", "chad", "cock", "based", "rare", "booba", "trump", "jesus",
                    "pope", "milady", "stoic", "bored", "punk", "baby", "god", "karen", "magic"]
        
        for term in meme_terms:
            if term in symbol or term in name:
                score += 2
                break
                
        # Name length (shorter is more likely to be a memecoin)
        if len(name) < 12:
            score += 1
            
        # Symbol length (3-5 is common for memecoins)
        if 3 <= len(symbol) <= 5:
            score += 1
            
        # All caps symbol is common for memecoins
        if symbol.isupper():
            score += 1
            
        # Low price coins (under $0.01) are often memecoins
        if token.get("price", 0) < 0.01:
            score += 1
            
        # High score terms
        high_score_terms = ["cum", "based", "chad", "cock", "pepe", "frog", "wojak", "rare"]
        for term in high_score_terms:
            if term in symbol or term in name:
                score += 2
                break
                
        # Cap the score at 10
        return min(score, 10)
        
    def _calculate_quality_score(self, token: Dict[str, Any]) -> int:
        """
        Calculate a quality score for the token based on our criteria
        
        Parameters:
            token: Token data
            
        Returns:
            Quality score from 0-10
        """
        score = 5  # Start at neutral score
        
        # Market cap in the sweet spot (70K-11M)
        market_cap = token.get("market_cap", 0)
        if 70000 <= market_cap <= 11000000:
            score += 2
        elif 50000 <= market_cap < 70000 or 11000000 < market_cap <= 15000000:
            score += 1  # Close to our range
        
        # Volume checks
        volume_24h = token.get("volume_24h", 0)
        if volume_24h >= 50000:  # Strong volume
            score += 2
        elif volume_24h >= 10000:  # Decent volume
            score += 1
            
        # Age checks (newer is better)
        age_hours = token.get("age_hours", 0)
        if 0 < age_hours <= 24:  # Less than 1 day old
            score += 2
        elif 24 < age_hours <= 48:  # 1-2 days old
            score += 1
            
        # Price change checks
        price_change = token.get("price_change_24h", 0)
        if price_change >= 20:  # Strong positive momentum
            score += 1
            
        # Memecoin likelihood
        memecoin_score = token.get("memecoin_score", 0)
        if memecoin_score >= 7:  # Very likely a memecoin
            score += 1
            
        # Penalize potential scams
        symbol = token.get("symbol", "").lower()
        name = token.get("name", "").lower()
        scam_terms = ["scam", "rugpull", "rug", "fake", "test", "honeypot"]
        if any(term in symbol or term in name for term in scam_terms):
            score -= 5
            
        # Cap the score
        return max(0, min(score, 10))
        
    async def discover_tokens(self, max_tokens: int = 100, force_refresh: bool = False) -> List[Dict[str, Any]]:
        """
        Discover new tokens with enhanced strategies to find high-quality tokens
        
        Parameters:
            max_tokens: Maximum number of new tokens to discover
            force_refresh: Force refresh the token search cache
            
        Returns:
            List of newly discovered token data
        """
        logger.info(f"Starting enhanced token discovery process, max_tokens={max_tokens}")
        start_time = time.time()
        
        # Track newly discovered tokens
        newly_discovered_tokens = []
        newly_discovered_addresses = set()
        
        # Strategy 1: Premium search for high-quality tokens
        high_quality_tokens = await self._search_for_high_quality_tokens()
        
        # Add high-quality tokens to our discoveries
        for token in high_quality_tokens:
            address = token.get("address")
            if address and address not in self.known_tokens and address not in newly_discovered_addresses:
                newly_discovered_tokens.append(token)
                newly_discovered_addresses.add(address)
                
                if len(newly_discovered_tokens) >= max_tokens:
                    break
        
        # Strategy 2: If we still need more tokens, try targeted search with hot themes
        if len(newly_discovered_tokens) < max_tokens:
            await self._update_market_trends()
            search_terms = self.market_trends["hot_themes"][:20]  # Use top 20 themes
            
            for term in search_terms:
                if len(newly_discovered_tokens) >= max_tokens:
                    break
                    
                try:
                    # Try to get tokens from DexScreener
                    dex_results = await get_dexscreener_tokens()
                    if dex_results:
                        for token in dex_results:
                            address = token.get("address")
                            if not address or address in self.known_tokens or address in newly_discovered_addresses:
                                continue
                                
                            # Pre-filter for tokens that are likely to pass our criteria
                            market_cap = token.get("market_cap", 0)
                            volume_24h = token.get("volume_24h", 0)
                            created_at = token.get("created_at", 0)
                            
                            # Skip if doesn't meet basic criteria
                            if market_cap < self.min_market_cap * 0.8 or market_cap > self.max_market_cap * 1.2:
                                continue
                                
                            if volume_24h < self.min_volume * 0.5:
                                continue
                                
                            # Check age if available
                            if created_at:
                                created_time = datetime.fromtimestamp(created_at)
                                age_hours = (datetime.now() - created_time).total_seconds() / 3600
                                if age_hours > self.max_age_hours:
                                    continue
                            
                            # Standardize and add to results
                            token_data = self._standardize_token_data(token)
                            newly_discovered_tokens.append(token_data)
                            newly_discovered_addresses.add(address)
                            
                            if len(newly_discovered_tokens) >= max_tokens:
                                break
                except Exception as e:
                    logger.error(f"Error searching for term '{term}': {e}")
        
        # Strategy 3: If we still need more tokens, try the alternative data sources
        if len(newly_discovered_tokens) < max_tokens:
            try:
                remaining_slots = max_tokens - len(newly_discovered_tokens)
                helius_tokens = await self.alt_data_sources.fetch_from_helius(limit=remaining_slots*2)
                
                for token in helius_tokens:
                    address = token.get("address")
                    if not address or address in self.known_tokens or address in newly_discovered_addresses:
                        continue
                        
                    # Pre-filter check
                    if self._passes_prefilter(token):
                        token_data = self._standardize_token_data(token)
                        newly_discovered_tokens.append(token_data)
                        newly_discovered_addresses.add(address)
                        
                        if len(newly_discovered_tokens) >= max_tokens:
                            break
            except Exception as e:
                logger.error(f"Error getting tokens from Helius: {e}")
        
        # Update known tokens with newly discovered addresses
        self.known_tokens.update(newly_discovered_addresses)
        self._save_known_tokens()
        
        # Record discovery time
        elapsed = time.time() - start_time
        logger.info(f"Enhanced token discovery complete. Found {len(newly_discovered_tokens)} new tokens in {elapsed:.2f}s")
        
        # Save the newly discovered tokens to file
        self._save_new_discoveries(newly_discovered_tokens)
        
        return newly_discovered_tokens
        
    def _passes_prefilter(self, token: Dict[str, Any]) -> bool:
        """
        Check if a token passes our pre-filter criteria
        
        Parameters:
            token: Token data
            
        Returns:
            True if the token passes pre-filter
        """
        # Basic checks
        market_cap = token.get("market_cap", 0)
        volume_24h = token.get("volume_24h", 0)
        created_at = token.get("created_at", 0)
        
        # Skip if doesn't meet basic criteria (with some margin)
        if market_cap < self.min_market_cap * 0.8 or market_cap > self.max_market_cap * 1.2:
            return False
            
        if volume_24h < self.min_volume * 0.5:
            return False
            
        # Check age if available
        if created_at:
            created_time = datetime.fromtimestamp(created_at)
            age_hours = (datetime.now() - created_time).total_seconds() / 3600
            if age_hours > self.max_age_hours:
                return False
        
        # Check for obvious scam markers
        symbol = token.get("symbol", "").lower()
        name = token.get("name", "").lower()
        scam_terms = ["scam", "rugpull", "rug", "fake", "test", "honeypot"]
        if any(term in symbol or term in name for term in scam_terms):
            return False
            
        return True
        
    def _save_new_discoveries(self, tokens: List[Dict[str, Any]]):
        """
        Save newly discovered tokens to a file
        
        Parameters:
            tokens: List of token data
        """
        try:
            # Create filename with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = os.path.join(CACHE_DIR, f"discovered_tokens_{timestamp}.json")
            
            with open(filename, 'w') as f:
                json.dump(tokens, f, indent=2)
                
            logger.info(f"Saved {len(tokens)} newly discovered tokens to {filename}")
        except Exception as e:
            logger.error(f"Error saving new discoveries: {e}")
    
    async def close(self):
        """Close resources"""
        await self.birdeye_client.close()
        await self.alt_data_sources.close()
        await self.search_term_generator.close()

async def test_discovery():
    """Test the enhanced token discovery system"""
    discovery = EnhancedTokenDiscovery()
    try:
        tokens = await discovery.discover_tokens(max_tokens=20)
        logger.info(f"Discovered {len(tokens)} tokens")
        
        for i, token in enumerate(tokens[:5]):  # Show first 5 tokens
            logger.info(f"Token {i+1}: {token.get('name')} ({token.get('symbol')})")
            logger.info(f"  Address: {token.get('address')}")
            logger.info(f"  Market Cap: ${token.get('market_cap', 0):,.2f}")
            logger.info(f"  Volume 24h: ${token.get('volume_24h', 0):,.2f}")
            logger.info(f"  Age: {token.get('age_hours', 0):.1f} hours")
            logger.info(f"  Quality Score: {token.get('quality_score', 0)}/10")
    finally:
        await discovery.close()

if __name__ == "__main__":
    asyncio.run(test_discovery())