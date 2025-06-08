#!/usr/bin/env python3
"""
Optimized Token Discovery

This script optimizes token discovery by using the enhanced API clients
and implements a more flexible filtering system.
"""

import os
import sys
import json
import time
import random
import asyncio
import logging
from datetime import datetime
from typing import Dict, List, Any, Optional, Set, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/optimized_discovery.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)
os.makedirs("data", exist_ok=True)

# Import enhanced API clients
from enhanced_api_clients import EnhancedApiManager

class OptimizedDiscovery:
    """
    Optimized token discovery with enhanced API clients and flexible filtering
    """
    
    def __init__(self):
        """Initialize the optimized discovery"""
        self.api_manager = EnhancedApiManager()
        
        # Token storage
        self.discovered_tokens = []
        self.filtered_tokens = []
        self.verified_tokens = []
        
        # Unique addresses to avoid duplicates
        self.unique_addresses = set()
        
        # Stats
        self.stats = {
            "timestamp": time.time(),
            "discovery_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "sources": {},
            "keywords": {},
            "filtering": {
                "total": 0,
                "passed_base": 0,
                "passed_stricter": 0
            },
            "tokens": {
                "discovered": 0,
                "filtered": 0,
                "verified": 0
            }
        }
        
        # Keyword sets for discovery
        self.keyword_sets = {
            "memecoin": [
                'bonk', 'doge', 'pepe', 'wojak', 'shib', 'meme', 'chad', 'inu',
                'cat', 'dog', 'elon', 'frog', 'punk', 'ape'
            ],
            "solana": [
                'sol', 'solana', 'saga'
            ],
            "tech": [
                'ai', 'gpt', 'cyber', 'robot', 'tech', 'bot'
            ],
            "finance": [
                'defi', 'token', 'coin', 'money', 'yield', 'finance'
            ],
            "trends": [
                'moon', 'alpha', 'beta', 'gem', 'based', 'pump', 'rocket', 'fomo',
                'airdrop', 'free', 'giveaway', 'burn', 'mint', 'presale', 'launch'
            ],
            "misc": [
                'neo', 'fra', 'buddy', 'ultra', 'wif', 'labs', 'network', 'protocol',
                'meta', 'game', 'play', 'earn', 'crypto', 'community', 'dao'
            ],
            "actions": [
                'wen', 'buy', 'sell', 'hold', 'hodl', 'trade', 'swap', 'stake',
                'farm', 'mine', 'airdrop', 'burn', 'mint', 'presale', 'launch'
            ]
        }
        
        # Flatten keywords for easier access
        self.all_keywords = []
        for category, keywords in self.keyword_sets.items():
            self.all_keywords.extend(keywords)
        
        # Deduplicate keywords
        self.all_keywords = list(set(self.all_keywords))
    
    def get_random_keywords(self, count=10) -> List[str]:
        """
        Get random keywords for discovery
        
        Args:
            count: Number of keywords to return
            
        Returns:
            List of keywords
        """
        # Select random keywords from each category
        selected_keywords = []
        
        for category, keywords in self.keyword_sets.items():
            # Select 1-2 keywords from each category
            category_count = random.randint(1, min(2, len(keywords)))
            selected_keywords.extend(random.sample(keywords, category_count))
        
        # If we don't have enough, add more from random categories
        while len(selected_keywords) < count and len(selected_keywords) < len(self.all_keywords):
            keyword = random.choice(self.all_keywords)
            if keyword not in selected_keywords:
                selected_keywords.append(keyword)
        
        # Shuffle and limit to count
        random.shuffle(selected_keywords)
        return selected_keywords[:count]
    
    def normalize_token(self, token: Dict[str, Any], source: str) -> Dict[str, Any]:
        """
        Normalize token data from different sources to a common format
        
        Args:
            token: Token data
            source: Source of the token data (dexscreener, birdeye, etc.)
            
        Returns:
            Normalized token data
        """
        normalized = {
            "source": source,
            "discovery_timestamp": time.time()
        }
        
        if source == "dexscreener":
            # DexScreener format
            normalized.update({
                "token_address": token.get("baseToken", {}).get("address"),
                "name": token.get("baseToken", {}).get("name", "Unknown"),
                "symbol": token.get("baseToken", {}).get("symbol", "UNKNOWN"),
                "price_usd": float(token.get("priceUsd", 0) or 0),
                "volume_24h_usd": float(token.get("volume", {}).get("h24", 0) or 0),
                "liquidity_usd": float(token.get("liquidity", {}).get("usd", 0) or 0),
                "market_cap_usd": float(token.get("fdv", 0) or 0),
                "creation_time": token.get("pairCreatedAt", time.time() - 3600) / 1000 if "pairCreatedAt" in token else time.time() - 3600
            })
            
            # Calculate age in hours
            normalized["age_hours"] = (time.time() - normalized["creation_time"]) / 3600
            
            # Add dex information
            normalized["dex"] = token.get("dexId", "unknown")
            normalized["pair_address"] = token.get("pairAddress", "")
            
        elif source == "birdeye":
            # BirdEye format
            normalized.update({
                "token_address": token.get("address") or token.get("mint"),
                "name": token.get("name") or token.get("tokenName") or "Unknown",
                "symbol": token.get("symbol") or token.get("tokenSymbol") or "UNKNOWN",
                "price_usd": float(token.get("price", 0) or 0),
                "volume_24h_usd": float(token.get("volume24h", 0) or token.get("volumeUsd24h", 0) or 0),
                "liquidity_usd": float(token.get("liquidity", 0) or token.get("liquidityUsd", 0) or 0),
                "market_cap_usd": float(token.get("marketCap", 0) or token.get("marketCapUsd", 0) or 0)
            })
            
            # Estimate creation time if not available
            if "createdAt" in token:
                normalized["creation_time"] = token["createdAt"]
            else:
                # Assume recent if found via trending
                normalized["creation_time"] = time.time() - (24 * 3600)  # 24 hours ago
            
            # Calculate age in hours
            normalized["age_hours"] = (time.time() - normalized["creation_time"]) / 3600
            
        elif source == "solscan":
            # SolScan format
            normalized.update({
                "token_address": token.get("address") or token.get("mintAddress"),
                "name": token.get("name") or token.get("tokenName") or "Unknown",
                "symbol": token.get("symbol") or token.get("tokenSymbol") or "UNKNOWN"
            })
            
            # Solscan doesn't provide price and liquidity directly
            # We'll need to enrich this data from other sources
            
            # Estimate creation time if available
            if "createTime" in token:
                normalized["creation_time"] = token["createTime"] / 1000 if token["createTime"] > 1600000000000 else token["createTime"]
            else:
                # Assume recent if found in recent tokens
                normalized["creation_time"] = time.time() - (24 * 3600)  # 24 hours ago
            
            # Calculate age in hours
            normalized["age_hours"] = (time.time() - normalized["creation_time"]) / 3600
            
        elif source == "helius":
            # Helius format
            token_info = token.get("tokenInfo", {})
            
            normalized.update({
                "token_address": token_info.get("tokenAddress"),
                "name": token_info.get("name", "Unknown"),
                "symbol": token_info.get("symbol", "UNKNOWN")
            })
            
            # Helius doesn't provide price and liquidity directly
            # We'll need to enrich this data from other sources
            
            # Estimate creation time if available
            if "timestamp" in token:
                normalized["creation_time"] = token["timestamp"] / 1000 if token["timestamp"] > 1600000000000 else token["timestamp"]
            else:
                # Assume recent if found in recent activities
                normalized["creation_time"] = time.time() - (24 * 3600)  # 24 hours ago
            
            # Calculate age in hours
            normalized["age_hours"] = (time.time() - normalized["creation_time"]) / 3600
        
        elif source == "jupiter":
            # Jupiter format
            normalized.update({
                "token_address": token.get("address") or token.get("mint"),
                "name": token.get("name") or "Unknown",
                "symbol": token.get("symbol") or "UNKNOWN"
            })
            
            # Jupiter doesn't provide price and liquidity directly in token list
            # We'll need to enrich this data from other sources
            
            # Assume recent-ish if no creation info
            normalized["creation_time"] = time.time() - (48 * 3600)  # 48 hours ago
            normalized["age_hours"] = 48  # Placeholder
        
        else:
            # Generic format, just copy all fields
            normalized.update(token)
        
        return normalized
    
    async def discover_from_dexscreener(self, keywords: List[str] = None) -> List[Dict[str, Any]]:
        """
        Discover tokens from DexScreener
        
        Args:
            keywords: List of keywords to search for (optional)
            
        Returns:
            List of discovered tokens
        """
        logger.info("Discovering tokens from DexScreener")
        
        tokens = []
        
        # Try to get trending tokens first
        trending_tokens = await self.api_manager.dexscreener.get_solana_tokens()
        
        if trending_tokens:
            logger.info(f"Found {len(trending_tokens)} trending tokens from DexScreener")
            
            # Normalize and add to discovered tokens
            for token in trending_tokens:
                normalized = self.normalize_token(token, "dexscreener")
                
                # Check if we already have this token
                if normalized["token_address"] not in self.unique_addresses:
                    self.unique_addresses.add(normalized["token_address"])
                    tokens.append(normalized)
            
            # Update stats
            self.stats["sources"]["dexscreener_trending"] = len(trending_tokens)
        else:
            logger.warning("No trending tokens found from DexScreener")
            self.stats["sources"]["dexscreener_trending"] = 0
        
        # Use keywords for additional discovery
        if keywords:
            # Stats counter
            keyword_counts = {}
            
            for keyword in keywords:
                # Get tokens for keyword
                keyword_tokens = await self.api_manager.dexscreener.search_tokens(keyword)
                
                if keyword_tokens:
                    logger.info(f"Found {len(keyword_tokens)} tokens from DexScreener with keyword '{keyword}'")
                    
                    # Track stats
                    keyword_counts[keyword] = len(keyword_tokens)
                    
                    # Normalize and add to discovered tokens
                    for token in keyword_tokens:
                        normalized = self.normalize_token(token, "dexscreener")
                        
                        # Check if we already have this token
                        if normalized["token_address"] not in self.unique_addresses:
                            self.unique_addresses.add(normalized["token_address"])
                            tokens.append(normalized)
                else:
                    logger.warning(f"No tokens found from DexScreener with keyword '{keyword}'")
                    keyword_counts[keyword] = 0
            
            # Update stats
            self.stats["keywords"].update(keyword_counts)
        
        logger.info(f"Discovered {len(tokens)} total tokens from DexScreener")
        return tokens
    
    async def discover_from_birdeye(self) -> List[Dict[str, Any]]:
        """
        Discover tokens from BirdEye
        
        Returns:
            List of discovered tokens
        """
        logger.info("Discovering tokens from BirdEye")
        
        tokens = []
        
        # Get trending tokens
        trending_tokens = await self.api_manager.birdeye.get_trending_tokens()
        
        if trending_tokens:
            logger.info(f"Found {len(trending_tokens)} trending tokens from BirdEye")
            
            # Normalize and add to discovered tokens
            for token in trending_tokens:
                normalized = self.normalize_token(token, "birdeye")
                
                # Check if we already have this token
                if normalized["token_address"] not in self.unique_addresses:
                    self.unique_addresses.add(normalized["token_address"])
                    tokens.append(normalized)
            
            # Update stats
            self.stats["sources"]["birdeye_trending"] = len(trending_tokens)
        else:
            logger.warning("No trending tokens found from BirdEye")
            self.stats["sources"]["birdeye_trending"] = 0
        
        logger.info(f"Discovered {len(tokens)} total tokens from BirdEye")
        return tokens
    
    async def discover_from_solscan(self) -> List[Dict[str, Any]]:
        """
        Discover tokens from SolScan
        
        Returns:
            List of discovered tokens
        """
        logger.info("Discovering tokens from SolScan")
        
        tokens = []
        
        # Get recent tokens
        recent_tokens = await self.api_manager.solscan.get_recent_tokens(limit=50)
        
        if recent_tokens:
            logger.info(f"Found {len(recent_tokens)} recent tokens from SolScan")
            
            # Normalize and add to discovered tokens
            for token in recent_tokens:
                normalized = self.normalize_token(token, "solscan")
                
                # Check if we already have this token
                if normalized["token_address"] not in self.unique_addresses:
                    self.unique_addresses.add(normalized["token_address"])
                    tokens.append(normalized)
            
            # Update stats
            self.stats["sources"]["solscan_recent"] = len(recent_tokens)
        else:
            logger.warning("No recent tokens found from SolScan")
            self.stats["sources"]["solscan_recent"] = 0
        
        logger.info(f"Discovered {len(tokens)} total tokens from SolScan")
        return tokens
    
    async def discover_from_helius(self) -> List[Dict[str, Any]]:
        """
        Discover tokens from Helius
        
        Returns:
            List of discovered tokens
        """
        logger.info("Discovering tokens from Helius")
        
        tokens = []
        
        # Get token activities
        activities = await self.api_manager.helius.get_token_activity(limit=50)
        
        if activities:
            logger.info(f"Found {len(activities)} token activities from Helius")
            
            # Normalize and add to discovered tokens
            for activity in activities:
                normalized = self.normalize_token(activity, "helius")
                
                # Check if we already have this token
                if "token_address" in normalized and normalized["token_address"] not in self.unique_addresses:
                    self.unique_addresses.add(normalized["token_address"])
                    tokens.append(normalized)
            
            # Update stats
            self.stats["sources"]["helius_activities"] = len(activities)
        else:
            logger.warning("No token activities found from Helius")
            self.stats["sources"]["helius_activities"] = 0
        
        logger.info(f"Discovered {len(tokens)} total tokens from Helius")
        return tokens
    
    async def enrich_tokens(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Enrich tokens with additional data from other sources
        
        Args:
            tokens: List of tokens to enrich
            
        Returns:
            Enriched tokens
        """
        logger.info(f"Enriching {len(tokens)} tokens with additional data")
        
        enriched_tokens = []
        
        # Process tokens in batches to avoid overloading APIs
        batch_size = 10
        
        for i in range(0, len(tokens), batch_size):
            batch = tokens[i:i+batch_size]
            
            # Process batch in parallel
            tasks = [self.enrich_token(token) for token in batch]
            results = await asyncio.gather(*tasks)
            
            # Add enriched tokens
            enriched_tokens.extend(results)
        
        logger.info(f"Enriched {len(enriched_tokens)} tokens")
        return enriched_tokens
    
    async def enrich_token(self, token: Dict[str, Any]) -> Dict[str, Any]:
        """
        Enrich a token with additional data
        
        Args:
            token: Token to enrich
            
        Returns:
            Enriched token
        """
        # Skip if we don't have a token address
        if "token_address" not in token or not token["token_address"]:
            return token
        
        # Extract token address
        token_address = token["token_address"]
        
        # Set default values
        if "price_usd" not in token:
            token["price_usd"] = 0
        if "volume_24h_usd" not in token:
            token["volume_24h_usd"] = 0
        if "liquidity_usd" not in token:
            token["liquidity_usd"] = 0
        if "market_cap_usd" not in token:
            token["market_cap_usd"] = 0
        
        # Add timestamp of enrichment
        token["enriched_at"] = time.time()
        
        # Try to get price data from BirdEye first
        if token["price_usd"] == 0 or token["volume_24h_usd"] == 0 or token["market_cap_usd"] == 0:
            try:
                # Get price data
                price_data = await self.api_manager.birdeye.get_token_price(token_address)
                
                if price_data:
                    # Update token with price data
                    token["price_usd"] = float(price_data.get("price", 0) or 0)
                    token["volume_24h_usd"] = float(price_data.get("volume24h", 0) or price_data.get("volumeUsd24h", 0) or 0)
                    token["liquidity_usd"] = float(price_data.get("liquidity", 0) or price_data.get("liquidityUsd", 0) or 0)
                    token["market_cap_usd"] = float(price_data.get("marketCap", 0) or price_data.get("marketCapUsd", 0) or 0)
                    token["price_source"] = "birdeye"
            except Exception as e:
                logger.error(f"Error getting BirdEye price for {token_address}: {str(e)}")
        
        # If price is still 0, try to get from DexScreener
        if token["price_usd"] == 0 or token["volume_24h_usd"] == 0 or token["liquidity_usd"] == 0:
            try:
                # Get token info
                token_info = await self.api_manager.dexscreener.get_token_info(token_address)
                
                if token_info:
                    # Update token with price data
                    token["price_usd"] = float(token_info.get("priceUsd", 0) or 0)
                    token["volume_24h_usd"] = float(token_info.get("volume", {}).get("h24", 0) or 0)
                    token["liquidity_usd"] = float(token_info.get("liquidity", {}).get("usd", 0) or 0)
                    token["market_cap_usd"] = float(token_info.get("fdv", 0) or 0)
                    token["price_source"] = "dexscreener"
            except Exception as e:
                logger.error(f"Error getting DexScreener price for {token_address}: {str(e)}")
        
        # If price is still 0, try to get from Jupiter
        if token["price_usd"] == 0:
            try:
                # Get price data
                price_data = await self.api_manager.jupiter.get_token_price(token_address)
                
                if price_data:
                    # Update token with price data
                    token["price_usd"] = float(price_data.get("price", 0) or 0)
                    token["price_source"] = "jupiter"
            except Exception as e:
                logger.error(f"Error getting Jupiter price for {token_address}: {str(e)}")
        
        # If we have a price but no market cap, estimate it
        if token["price_usd"] > 0 and token["market_cap_usd"] == 0:
            # Assume a reasonable supply for estimation
            estimated_supply = 1000000000  # 1 billion
            token["market_cap_usd"] = token["price_usd"] * estimated_supply
            token["market_cap_is_estimated"] = True
        
        return token
    
    def filter_tokens(self, tokens: List[Dict[str, Any]], strict: bool = False) -> List[Dict[str, Any]]:
        """
        Filter tokens based on criteria
        
        Args:
            tokens: Tokens to filter
            strict: Whether to use strict filtering criteria
            
        Returns:
            Filtered tokens
        """
        if not tokens:
            return []
        
        logger.info(f"Filtering {len(tokens)} tokens with strict={strict}")
        
        # Base filtering criteria
        base_filtered = []
        
        for token in tokens:
            # Skip tokens without an address
            if "token_address" not in token or not token["token_address"]:
                continue
            
            # Base filter criteria (more inclusive)
            base_criteria_met = True
            
            # 1. Price must be available
            if token.get("price_usd", 0) <= 0:
                base_criteria_met = False
            
            # 2. Market cap must be at least 10k
            if token.get("market_cap_usd", 0) < 10000:
                base_criteria_met = False
            
            # 3. Age should be less than 7 days (168 hours) if we know it
            if "age_hours" in token and token["age_hours"] > 168:
                base_criteria_met = False
            
            # Add to base filtered if criteria met
            if base_criteria_met:
                base_filtered.append(token)
        
        # Update stats
        self.stats["filtering"]["total"] = len(tokens)
        self.stats["filtering"]["passed_base"] = len(base_filtered)
        
        # If not using strict criteria, return base filtered
        if not strict:
            logger.info(f"Base filtering passed {len(base_filtered)} tokens")
            return base_filtered
        
        # Strict filtering criteria
        strict_filtered = []
        
        for token in base_filtered:
            # Strict criteria
            strict_criteria_met = True
            
            # 1. Market cap between 50k and 10M
            market_cap = token.get("market_cap_usd", 0)
            if market_cap < 50000 or market_cap > 10000000:
                strict_criteria_met = False
            
            # 2. Liquidity between 50k and 300k
            liquidity = token.get("liquidity_usd", 0)
            if liquidity < 50000 or liquidity > 300000:
                strict_criteria_met = False
            
            # 3. 24h volume above 500k
            volume_24h = token.get("volume_24h_usd", 0)
            if volume_24h < 500000:
                strict_criteria_met = False
            
            # 4. Age less than 48 hours
            if "age_hours" in token and token["age_hours"] > 48:
                strict_criteria_met = False
            
            # Add to strict filtered if criteria met
            if strict_criteria_met:
                strict_filtered.append(token)
        
        # Update stats
        self.stats["filtering"]["passed_stricter"] = len(strict_filtered)
        
        logger.info(f"Strict filtering passed {len(strict_filtered)} tokens")
        return strict_filtered
    
    async def run_discovery(self):
        """Run token discovery"""
        logger.info("Starting optimized token discovery")
        
        # Reset state
        self.discovered_tokens = []
        self.filtered_tokens = []
        self.verified_tokens = []
        self.unique_addresses = set()
        
        # Get random keywords for discovery
        keywords = self.get_random_keywords(10)
        logger.info(f"Using keywords: {keywords}")
        
        try:
            # Discover tokens from DexScreener
            dexscreener_tokens = await self.discover_from_dexscreener(keywords)
            self.discovered_tokens.extend(dexscreener_tokens)
            
            # Discover tokens from BirdEye
            birdeye_tokens = await self.discover_from_birdeye()
            self.discovered_tokens.extend(birdeye_tokens)
            
            # Discover tokens from SolScan
            solscan_tokens = await self.discover_from_solscan()
            self.discovered_tokens.extend(solscan_tokens)
            
            # Discover tokens from Helius
            helius_tokens = await self.discover_from_helius()
            self.discovered_tokens.extend(helius_tokens)
            
            # Update stats
            self.stats["tokens"]["discovered"] = len(self.discovered_tokens)
            
            logger.info(f"Discovered {len(self.discovered_tokens)} tokens in total")
            
            # Enrich tokens with additional data
            enriched_tokens = await self.enrich_tokens(self.discovered_tokens)
            
            # Apply basic filtering
            base_filtered = self.filter_tokens(enriched_tokens, strict=False)
            
            # Apply strict filtering
            strict_filtered = self.filter_tokens(base_filtered, strict=True)
            
            # Update filtered tokens
            self.filtered_tokens = base_filtered
            
            # Update stats
            self.stats["tokens"]["filtered"] = len(base_filtered)
            self.stats["tokens"]["strict_filtered"] = len(strict_filtered)
            
            # Save results
            await self.save_results()
            
            logger.info("Token discovery completed")
            return self.discovered_tokens, base_filtered, strict_filtered
            
        except Exception as e:
            logger.error(f"Error during discovery: {str(e)}")
            raise
        finally:
            # Close API clients
            await self.api_manager.close()
    
    async def save_results(self):
        """Save discovery results to files"""
        logger.info("Saving discovery results")
        
        # Create output directory
        os.makedirs("data", exist_ok=True)
        
        # Save all discovered tokens
        with open("data/optimized_discovered_tokens.json", "w") as f:
            json.dump({
                "timestamp": time.time(),
                "discovery_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "count": len(self.discovered_tokens),
                "tokens": self.discovered_tokens
            }, f, indent=2)
        
        # Save filtered tokens
        with open("data/optimized_filtered_tokens.json", "w") as f:
            json.dump({
                "timestamp": time.time(),
                "discovery_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "count": len(self.filtered_tokens),
                "tokens": self.filtered_tokens
            }, f, indent=2)
        
        # Save discovery stats
        with open("data/optimized_discovery_stats.json", "w") as f:
            json.dump(self.stats, f, indent=2)
        
        logger.info(f"Saved {len(self.discovered_tokens)} discovered tokens and {len(self.filtered_tokens)} filtered tokens")

async def main():
    """Main function"""
    logger.info("Starting optimized token discovery")
    
    # Create discovery
    discovery = OptimizedDiscovery()
    
    try:
        # Run discovery
        await discovery.run_discovery()
        
        # Print summary
        print("\nDiscovery Summary:")
        print(f"Discovered Tokens: {discovery.stats['tokens']['discovered']}")
        print(f"Base Filtered Tokens: {discovery.stats['tokens']['filtered']}")
        print(f"Strict Filtered Tokens: {discovery.stats['tokens']['strict_filtered']}")
        print("\nSources:")
        for source, count in discovery.stats["sources"].items():
            print(f"  {source}: {count}")
    except Exception as e:
        logger.error(f"Error in main: {str(e)}")

if __name__ == "__main__":
    asyncio.run(main())