#!/usr/bin/env python3
"""
Parallel Token Discovery

This module implements parallel token discovery to significantly increase
the number of tokens found while maintaining the existing filtering criteria.
"""

import os
import sys
import json
import time
import logging
import asyncio
import aiohttp
import random
from datetime import datetime
from typing import Dict, List, Any, Optional, Set, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/parallel_discovery.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)

# Import our cloud-resistant API
from cloudflare_resistant_api import BirdEyeResistantAPI, SolScanResistantAPI
from token_discovery_sources import ExpansiveTokenDiscovery

class ParallelDiscoveryEngine:
    """
    Parallel token discovery engine that maximizes token discovery
    while maintaining existing filtering criteria.
    """
    
    def __init__(self, concurrency=5):
        """
        Initialize the parallel discovery engine
        
        Args:
            concurrency: Maximum number of concurrent tasks
        """
        self.concurrency = concurrency
        self.session = None
        
        # API clients
        self.birdeye_api = BirdEyeResistantAPI()
        self.solscan_api = SolScanResistantAPI()
        self.expansive_discovery = ExpansiveTokenDiscovery()
        
        # Track discovered token addresses to avoid duplicates
        self.discovered_tokens = set()
        
        # Keywords for parallel discovery
        self.keywords_by_category = {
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
        for category, keywords in self.keywords_by_category.items():
            self.all_keywords.extend(keywords)
        
        # Deduplicate keywords
        self.all_keywords = list(set(self.all_keywords))
        
        # Discovery sources with their weights
        self.discovery_sources = {
            "dexscreener_trending": 1.0,
            "dexscreener_keyword": 1.0,
            "birdeye_trending": 1.0,
            "solscan_recent": 0.8,
            "helius_activity": 0.7,
            "solana_official": 0.5
        }
        
        # Token data storage
        self.tokens_by_source = {}
        for source in self.discovery_sources:
            self.tokens_by_source[source] = []
    
    async def ensure_session(self) -> aiohttp.ClientSession:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            # Create a session with increased timeout and connection limit
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30),
                connector=aiohttp.TCPConnector(limit=20, ssl=False)
            )
        return self.session
    
    async def close(self):
        """Close the session and any API clients"""
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None
        
        await self.birdeye_api.close()
        await self.solscan_api.close()
        await self.expansive_discovery.close()
    
    def get_random_keywords(self, count=5) -> List[str]:
        """
        Get random keywords for discovery
        
        Args:
            count: Number of keywords to return
            
        Returns:
            List of keywords
        """
        # Select random keywords from each category
        selected_keywords = []
        
        for category, keywords in self.keywords_by_category.items():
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
    
    async def discover_tokens_parallel(self) -> List[Dict[str, Any]]:
        """
        Discover tokens in parallel from multiple sources
        
        Returns:
            List of discovered tokens
        """
        logger.info("Starting parallel token discovery")
        
        # Reset discovered tokens
        self.discovered_tokens = set()
        
        # Create discovery tasks
        tasks = []
        
        # 1. DexScreener with multiple keywords in parallel
        keywords = self.get_random_keywords(10)
        for keyword in keywords:
            # Use semaphore to limit concurrency
            tasks.append(self.discover_from_dexscreener_keyword(keyword))
        
        # 2. DexScreener trending
        tasks.append(self.discover_from_dexscreener_trending())
        
        # 3. BirdEye trending
        tasks.append(self.discover_from_birdeye())
        
        # 4. SolScan recent
        tasks.append(self.discover_from_solscan())
        
        # 5. Helius activity
        tasks.append(self.discover_from_helius())
        
        # 6. Solana official list
        tasks.append(self.discover_from_solana_official())
        
        # Run all tasks in parallel with semaphore to limit concurrency
        semaphore = asyncio.Semaphore(self.concurrency)
        
        async def run_with_semaphore(task):
            async with semaphore:
                return await task
        
        # Wrap tasks with semaphore
        sem_tasks = [run_with_semaphore(task) for task in tasks]
        
        # Run tasks
        results = await asyncio.gather(*sem_tasks, return_exceptions=True)
        
        # Process results
        all_tokens = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"Error in discovery task {i}: {str(result)}")
            elif isinstance(result, list):
                all_tokens.extend(result)
        
        logger.info(f"Parallel discovery completed, found {len(all_tokens)} tokens")
        return all_tokens
    
    async def discover_from_dexscreener_keyword(self, keyword: str) -> List[Dict[str, Any]]:
        """
        Discover tokens from DexScreener with a keyword
        
        Args:
            keyword: Keyword to search for
            
        Returns:
            List of discovered tokens
        """
        try:
            tokens = await self.expansive_discovery.discover_dexscreener_tokens(keyword)
            if tokens:
                # Add source to tokens
                for token in tokens:
                    token["discovery_source"] = "dexscreener_keyword"
                
                # Add to source-specific list
                self.tokens_by_source["dexscreener_keyword"].extend(tokens)
                
                logger.info(f"Discovered {len(tokens)} tokens from DexScreener with keyword '{keyword}'")
                return tokens
            else:
                logger.warning(f"No tokens discovered from DexScreener with keyword '{keyword}'")
                return []
        except Exception as e:
            logger.error(f"Error discovering tokens from DexScreener with keyword '{keyword}': {str(e)}")
            return []
    
    async def discover_from_dexscreener_trending(self) -> List[Dict[str, Any]]:
        """
        Discover trending tokens from DexScreener
        
        Returns:
            List of discovered tokens
        """
        try:
            tokens = await self.expansive_discovery.discover_dexscreener_tokens()
            if tokens:
                # Add source to tokens
                for token in tokens:
                    token["discovery_source"] = "dexscreener_trending"
                
                # Add to source-specific list
                self.tokens_by_source["dexscreener_trending"].extend(tokens)
                
                logger.info(f"Discovered {len(tokens)} trending tokens from DexScreener")
                return tokens
            else:
                logger.warning("No trending tokens discovered from DexScreener")
                return []
        except Exception as e:
            logger.error(f"Error discovering trending tokens from DexScreener: {str(e)}")
            return []
    
    async def discover_from_birdeye(self) -> List[Dict[str, Any]]:
        """
        Discover tokens from BirdEye
        
        Returns:
            List of discovered tokens
        """
        try:
            tokens = await self.expansive_discovery.discover_birdeye_tokens()
            if tokens:
                # Add source to tokens
                for token in tokens:
                    token["discovery_source"] = "birdeye_trending"
                
                # Add to source-specific list
                self.tokens_by_source["birdeye_trending"].extend(tokens)
                
                logger.info(f"Discovered {len(tokens)} tokens from BirdEye")
                return tokens
            else:
                logger.warning("No tokens discovered from BirdEye")
                return []
        except Exception as e:
            logger.error(f"Error discovering tokens from BirdEye: {str(e)}")
            return []
    
    async def discover_from_solscan(self) -> List[Dict[str, Any]]:
        """
        Discover tokens from SolScan
        
        Returns:
            List of discovered tokens
        """
        try:
            tokens = await self.expansive_discovery.discover_with_solscan()
            if tokens:
                # Add source to tokens
                for token in tokens:
                    token["discovery_source"] = "solscan_recent"
                
                # Add to source-specific list
                self.tokens_by_source["solscan_recent"].extend(tokens)
                
                logger.info(f"Discovered {len(tokens)} tokens from SolScan")
                return tokens
            else:
                logger.warning("No tokens discovered from SolScan")
                return []
        except Exception as e:
            logger.error(f"Error discovering tokens from SolScan: {str(e)}")
            return []
    
    async def discover_from_helius(self) -> List[Dict[str, Any]]:
        """
        Discover tokens from Helius
        
        Returns:
            List of discovered tokens
        """
        try:
            tokens = await self.expansive_discovery.discover_with_helius()
            if tokens:
                # Add source to tokens
                for token in tokens:
                    token["discovery_source"] = "helius_activity"
                
                # Add to source-specific list
                self.tokens_by_source["helius_activity"].extend(tokens)
                
                logger.info(f"Discovered {len(tokens)} tokens from Helius")
                return tokens
            else:
                logger.warning("No tokens discovered from Helius")
                return []
        except Exception as e:
            logger.error(f"Error discovering tokens from Helius: {str(e)}")
            return []
    
    async def discover_from_solana_official(self) -> List[Dict[str, Any]]:
        """
        Discover tokens from Solana official list
        
        Returns:
            List of discovered tokens
        """
        try:
            tokens = await self.expansive_discovery.discover_solana_official_tokens()
            if tokens:
                # Add source to tokens
                for token in tokens:
                    token["discovery_source"] = "solana_official"
                
                # Add to source-specific list
                self.tokens_by_source["solana_official"].extend(tokens)
                
                logger.info(f"Discovered {len(tokens)} tokens from Solana official list")
                return tokens
            else:
                logger.warning("No tokens discovered from Solana official list")
                return []
        except Exception as e:
            logger.error(f"Error discovering tokens from Solana official list: {str(e)}")
            return []
    
    def filter_discovered_tokens(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Filter discovered tokens based on existing criteria
        
        Args:
            tokens: List of tokens to filter
            
        Returns:
            List of tokens that passed filtering
        """
        logger.info(f"Filtering {len(tokens)} discovered tokens")
        
        filtered_tokens = []
        
        for token in tokens:
            # Apply filter criteria (keeping the exact same filters)
            
            # Market cap between 50k and 10M
            market_cap = token.get("market_cap_usd", token.get("market_cap", 0))
            if market_cap < 50000 or market_cap > 10000000:
                continue
            
            # Liquidity between 50k and 300k
            liquidity = token.get("liquidity_usd", 0)
            if liquidity < 50000 or liquidity > 300000:
                continue
            
            # 24h volume above 500k
            volume_24h = token.get("volume_24h_usd", 0)
            if volume_24h < 500000:
                continue
            
            # If we have creation time, check age < 48 hours
            if "creation_time" in token:
                creation_time = token["creation_time"]
                age_hours = (time.time() - creation_time) / 3600
                
                if age_hours > 48:
                    continue
            
            # Token passed all filters
            filtered_tokens.append(token)
        
        logger.info(f"Filtered {len(filtered_tokens)} tokens that passed criteria")
        return filtered_tokens
    
    def deduplicate_tokens(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Deduplicate tokens by token_address
        
        Args:
            tokens: List of tokens to deduplicate
            
        Returns:
            List of deduplicated tokens
        """
        logger.info(f"Deduplicating {len(tokens)} tokens")
        
        unique_tokens = []
        addresses = set()
        
        for token in tokens:
            if "token_address" in token:
                address = token["token_address"]
                if address not in addresses:
                    addresses.add(address)
                    unique_tokens.append(token)
        
        logger.info(f"Deduplicated to {len(unique_tokens)} unique tokens")
        return unique_tokens
    
    async def run_discovery(self) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        Run parallel token discovery
        
        Returns:
            Tuple of (all discovered tokens, filtered tokens)
        """
        logger.info("Running parallel token discovery")
        
        try:
            # Discover tokens in parallel
            discovered_tokens = await self.discover_tokens_parallel()
            
            # Deduplicate tokens
            unique_tokens = self.deduplicate_tokens(discovered_tokens)
            
            # Filter tokens
            filtered_tokens = self.filter_discovered_tokens(unique_tokens)
            
            # Save results
            os.makedirs("data", exist_ok=True)
            
            # Save all discovered tokens
            with open("data/parallel_discovered_tokens.json", "w") as f:
                json.dump({
                    "timestamp": time.time(),
                    "count": len(unique_tokens),
                    "discovery_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "tokens": unique_tokens
                }, f, indent=2)
            
            # Save filtered tokens
            with open("data/parallel_filtered_tokens.json", "w") as f:
                json.dump({
                    "timestamp": time.time(),
                    "count": len(filtered_tokens),
                    "discovery_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "tokens": filtered_tokens
                }, f, indent=2)
            
            # Save source-specific tokens
            for source, tokens in self.tokens_by_source.items():
                if tokens:
                    with open(f"data/source_{source}_tokens.json", "w") as f:
                        json.dump({
                            "timestamp": time.time(),
                            "count": len(tokens),
                            "discovery_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                            "tokens": tokens
                        }, f, indent=2)
            
            logger.info(f"Discovery completed: {len(unique_tokens)} unique tokens, {len(filtered_tokens)} filtered tokens")
            return unique_tokens, filtered_tokens
        except Exception as e:
            logger.error(f"Error running parallel discovery: {str(e)}")
            return [], []
        finally:
            # Close session
            await self.close()
    
    def generate_report(self, unique_tokens: List[Dict[str, Any]], filtered_tokens: List[Dict[str, Any]]) -> str:
        """
        Generate a report of the discovery results
        
        Args:
            unique_tokens: All unique discovered tokens
            filtered_tokens: Tokens that passed filtering
            
        Returns:
            Report as string
        """
        # Count tokens by source
        tokens_by_source = {}
        for source in self.discovery_sources:
            tokens_by_source[source] = len(self.tokens_by_source[source])
        
        # Build report
        report = "# Parallel Token Discovery Report\n\n"
        report += f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n"
        
        # Overall results
        report += "## Overall Results\n\n"
        report += f"- Total discovered tokens: {len(unique_tokens)}\n"
        report += f"- Tokens passing filters: {len(filtered_tokens)}\n"
        report += f"- Filter pass rate: {len(filtered_tokens) / len(unique_tokens) * 100:.1f}% (if discovered tokens > 0)\n\n"
        
        # Results by source
        report += "## Results by Source\n\n"
        report += "| Source | Tokens Found |\n"
        report += "|--------|-------------|\n"
        
        for source, count in tokens_by_source.items():
            report += f"| {source} | {count} |\n"
        
        # Filter criteria
        report += "\n## Filter Criteria\n\n"
        report += "- Market cap: 50k - 10M USD\n"
        report += "- Liquidity: 50k - 300k USD\n"
        report += "- 24h volume: > 500k USD\n"
        report += "- Age: < 48 hours (if creation time available)\n\n"
        
        # Next steps
        report += "## Next Steps\n\n"
        report += "1. Run security verification on filtered tokens\n"
        report += "2. Perform social signal analysis\n"
        report += "3. Generate trading signals for verified tokens\n"
        
        return report

async def main():
    """Main function"""
    logger.info("Starting parallel token discovery")
    
    # Initialize parallel discovery engine
    discovery = ParallelDiscoveryEngine(concurrency=5)
    
    try:
        # Run discovery
        unique_tokens, filtered_tokens = await discovery.run_discovery()
        
        # Generate report
        report = discovery.generate_report(unique_tokens, filtered_tokens)
        
        # Save report
        with open("parallel_discovery_report.md", "w") as f:
            f.write(report)
        
        logger.info("Parallel token discovery completed")
        logger.info(f"Discovered {len(unique_tokens)} unique tokens, {len(filtered_tokens)} passed filters")
        logger.info("Report saved to parallel_discovery_report.md")
    except Exception as e:
        logger.error(f"Error in parallel discovery: {str(e)}")
    finally:
        # Close session
        await discovery.close()

if __name__ == "__main__":
    asyncio.run(main())