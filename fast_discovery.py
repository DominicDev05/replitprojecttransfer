#!/usr/bin/env python3
"""
Fast Token Discovery

This script implements a fast token discovery mechanism using DexScreener API
with a streamlined set of keywords.
"""

import os
import sys
import json
import time
import random
import logging
import asyncio
import aiohttp
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/fast_discovery.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)
os.makedirs("data", exist_ok=True)

class FastDiscovery:
    """
    Fast token discovery using DexScreener
    """
    
    def __init__(self):
        """Initialize the fast discovery"""
        self.session = None
        
        # Limited keywords for quick execution
        self.keywords = ['sol', 'wif', 'meme', 'doge', 'pepe']
        
        # Token filter parameters
        self.filter_params = {
            "age_hours_max": 48,     # 2 days (increased from original)
            "price_usd_min": 0.0000001,
            "market_cap_usd_min": 50000,   # $50k
            "market_cap_usd_max": 10000000,  # $10M
            "liquidity_usd_min": 20000,   # $20k (relaxed from original)
            "liquidity_usd_max": 400000,  # $400k (relaxed from original)
            "volume_24h_usd_min": 250000   # $250k (relaxed from original)
        }
        
        # Stats
        self.stats = {
            "timestamp": time.time(),
            "keywords": {},
            "discovered": 0,
            "passed_filter": 0
        }
    
    async def ensure_session(self) -> aiohttp.ClientSession:
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            # Create a session with reasonable timeout and connection limit
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30),
                connector=aiohttp.TCPConnector(limit=10, ssl=False)
            )
        return self.session
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None
    
    def get_browser_headers(self) -> Dict[str, str]:
        """Get browser-like headers for requests"""
        user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/113.0"
        ]
        
        return {
            "User-Agent": random.choice(user_agents),
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Referer": "https://dexscreener.com/",
            "Origin": "https://dexscreener.com",
            "Sec-Fetch-Mode": "cors"
        }
    
    async def discover_with_keyword(self, keyword: str) -> List[Dict[str, Any]]:
        """
        Discover tokens using a keyword in DexScreener
        
        Args:
            keyword: Keyword to search for
            
        Returns:
            List of discovered tokens
        """
        logger.info(f"Discovering tokens with keyword: {keyword}")
        
        # Get active session
        session = await self.ensure_session()
        
        # API URL with keyword
        url = f"https://api.dexscreener.com/latest/dex/search?q={keyword}"
        
        try:
            # Make request with browser-like headers
            async with session.get(url, headers=self.get_browser_headers(), timeout=20) as response:
                if response.status != 200:
                    logger.warning(f"DexScreener API error {response.status}: {await response.text()}")
                    return []
                
                # Parse response
                data = await response.json()
                
                if not data or "pairs" not in data:
                    logger.warning(f"No pairs found in DexScreener response for '{keyword}'")
                    return []
                
                # Filter for Solana tokens only
                solana_pairs = [pair for pair in data["pairs"] if pair.get("chainId") == "solana"]
                
                if not solana_pairs:
                    logger.warning(f"No Solana pairs found in DexScreener response for '{keyword}'")
                    return []
                
                # Convert to common token format
                tokens = []
                for pair in solana_pairs:
                    # Extract basic token data
                    token = {
                        "token_address": pair.get("baseToken", {}).get("address"),
                        "name": pair.get("baseToken", {}).get("name", "Unknown"),
                        "symbol": pair.get("baseToken", {}).get("symbol", "UNKNOWN"),
                        "price_usd": float(pair.get("priceUsd", 0) or 0),
                        "volume_24h_usd": float(pair.get("volume", {}).get("h24", 0) or 0),
                        "liquidity_usd": float(pair.get("liquidity", {}).get("usd", 0) or 0),
                        "market_cap_usd": float(pair.get("fdv", 0) or 0),
                        "source": "dexscreener",
                        "keyword": keyword,
                        "timestamp": time.time()
                    }
                    
                    # If we have creation time, calculate age in hours
                    if "pairCreatedAt" in pair:
                        creation_time = pair["pairCreatedAt"] / 1000 if pair["pairCreatedAt"] > 1600000000000 else pair["pairCreatedAt"]
                        token["creation_time"] = creation_time
                        token["age_hours"] = (time.time() - creation_time) / 3600
                    
                    # Add to tokens list if we have an address
                    if token["token_address"]:
                        tokens.append(token)
                
                logger.info(f"Discovered {len(tokens)} tokens with keyword '{keyword}'")
                
                # Update stats
                self.stats["keywords"][keyword] = len(tokens)
                
                return tokens
        except Exception as e:
            logger.error(f"Error discovering tokens with keyword '{keyword}': {str(e)}")
            return []
    
    def filter_token(self, token: Dict[str, Any]) -> bool:
        """
        Filter a token based on criteria
        
        Args:
            token: Token to filter
            
        Returns:
            Whether the token passed filtering
        """
        # Market cap between min and max
        market_cap = token.get("market_cap_usd", 0)
        if market_cap < self.filter_params["market_cap_usd_min"] or market_cap > self.filter_params["market_cap_usd_max"]:
            return False
        
        # Liquidity between min and max
        liquidity = token.get("liquidity_usd", 0)
        if liquidity < self.filter_params["liquidity_usd_min"] or liquidity > self.filter_params["liquidity_usd_max"]:
            return False
        
        # 24h volume above min
        volume_24h = token.get("volume_24h_usd", 0)
        if volume_24h < self.filter_params["volume_24h_usd_min"]:
            return False
        
        # Age less than max
        if "age_hours" in token and token["age_hours"] > self.filter_params["age_hours_max"]:
            return False
        
        # All criteria passed
        return True
    
    async def run_discovery(self) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        Run token discovery and filter the results
        
        Returns:
            Tuple of (all discovered tokens, filtered tokens)
        """
        logger.info("Starting fast token discovery")
        
        all_tokens = []
        unique_addresses = set()
        
        try:
            # Discover with each keyword
            for keyword in self.keywords:
                # Random delay to avoid rate limiting
                await asyncio.sleep(random.uniform(0.5, 1.0))
                
                # Discover tokens with keyword
                tokens = await self.discover_with_keyword(keyword)
                
                # Add tokens to overall list if not duplicate
                for token in tokens:
                    if token["token_address"] not in unique_addresses:
                        unique_addresses.add(token["token_address"])
                        all_tokens.append(token)
            
            # Filter tokens
            filtered_tokens = [token for token in all_tokens if self.filter_token(token)]
            
            # Update stats
            self.stats["discovered"] = len(all_tokens)
            self.stats["passed_filter"] = len(filtered_tokens)
            
            logger.info(f"Discovered {len(all_tokens)} unique tokens, {len(filtered_tokens)} passed filtering")
            
            # Save raw discovered tokens
            with open("data/fast_discovered_tokens.json", "w") as f:
                json.dump({
                    "timestamp": time.time(),
                    "discovery_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "count": len(all_tokens),
                    "tokens": all_tokens
                }, f, indent=2)
            
            # Save filtered tokens
            with open("data/fast_filtered_tokens.json", "w") as f:
                json.dump({
                    "timestamp": time.time(),
                    "discovery_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "count": len(filtered_tokens),
                    "tokens": filtered_tokens
                }, f, indent=2)
            
            # Save stats
            with open("data/fast_discovery_stats.json", "w") as f:
                json.dump(self.stats, f, indent=2)
            
            # Generate report
            self.generate_report(all_tokens, filtered_tokens)
            
            return all_tokens, filtered_tokens
        except Exception as e:
            logger.error(f"Error in discovery: {str(e)}")
            return [], []
        finally:
            # Close session
            await self.close()
    
    def generate_report(self, all_tokens: List[Dict[str, Any]], filtered_tokens: List[Dict[str, Any]]):
        """
        Generate a report of the discovery run
        
        Args:
            all_tokens: All discovered tokens
            filtered_tokens: Filtered tokens
        """
        # Build report
        report = f"""# Fast Discovery Report

Date: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

## Discovery Results
- Total discovered tokens: {len(all_tokens)}
- Tokens passing filters: {len(filtered_tokens)}
- Filter pass rate: {len(filtered_tokens) / len(all_tokens) * 100:.1f}% (if all_tokens > 0)

## Keywords
"""
        
        # Sort keywords by token count
        sorted_keywords = sorted(self.stats["keywords"].items(), key=lambda x: x[1], reverse=True)
        
        for keyword, count in sorted_keywords:
            report += f"- '{keyword}': {count} tokens\n"
        
        # Filter criteria
        report += f"""
## Filter Criteria
- Age: < {self.filter_params["age_hours_max"]} hours
- Market cap: ${self.filter_params["market_cap_usd_min"]} - ${self.filter_params["market_cap_usd_max"]}
- Liquidity: ${self.filter_params["liquidity_usd_min"]} - ${self.filter_params["liquidity_usd_max"]}
- 24h volume: > ${self.filter_params["volume_24h_usd_min"]}
"""
        
        # Sample tokens
        if filtered_tokens:
            report += "\n## Sample Matching Tokens\n"
            
            for i, token in enumerate(filtered_tokens[:5]):
                report += f"\n### {i+1}. {token.get('symbol')} - {token.get('name')}\n"
                report += f"- Address: `{token.get('token_address')}`\n"
                report += f"- Price: ${token.get('price_usd')}\n"
                report += f"- Volume 24h: ${token.get('volume_24h_usd')}\n"
                report += f"- Liquidity: ${token.get('liquidity_usd')}\n"
                report += f"- Market Cap: ${token.get('market_cap_usd')}\n"
                if "age_hours" in token:
                    report += f"- Age: {token.get('age_hours'):.1f} hours\n"
                report += f"- Found via: {token.get('keyword')}\n"
        
        # Save report
        with open("fast_discovery_report.md", "w") as f:
            f.write(report)
        
        logger.info("Report generated and saved to fast_discovery_report.md")
        
        # Print summary
        print("\n" + "="*50)
        print("FAST DISCOVERY RESULTS")
        print("="*50)
        print(f"Total tokens discovered: {len(all_tokens)}")
        print(f"Tokens passing filters: {len(filtered_tokens)}")
        
        if filtered_tokens:
            print("\nMatching tokens:")
            for i, token in enumerate(filtered_tokens[:5]):
                print(f"{i+1}. {token['symbol']} - ${token['price_usd']} - ${token['volume_24h_usd']} vol - ${token['liquidity_usd']} liq - {token.get('age_hours', 'unknown')}h age")
        
        print("="*50)
        print("See fast_discovery_report.md for full details")

async def main():
    """Main function"""
    logger.info("Starting fast token discovery")
    
    # Create discovery
    discovery = FastDiscovery()
    
    # Run discovery
    await discovery.run_discovery()

if __name__ == "__main__":
    asyncio.run(main())