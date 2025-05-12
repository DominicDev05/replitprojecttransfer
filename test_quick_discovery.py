#!/usr/bin/env python3
"""
Quick Discovery Test

This script runs a quick token discovery test with a limited set of keywords.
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
from typing import Dict, List, Any, Optional, Set

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/quick_discovery.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)
os.makedirs("data", exist_ok=True)

# Import flexible filter
from flexible_token_filter import FlexibleTokenFilter

class QuickDiscovery:
    """
    Quick token discovery test
    """
    
    def __init__(self):
        """Initialize the quick discovery"""
        self.session = None
        self.discovered_tokens = []
        self.filter = FlexibleTokenFilter()
        
        # Limited keywords for quick test
        self.keywords = [
            'sol', 'doge', 'wif', 'shib', 'meme'
        ]
        
        # Stats
        self.stats = {
            "timestamp": time.time(),
            "keywords": {},
            "tokens": {
                "discovered": 0,
                "unique": 0
            }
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
        # Browser-like headers to improve reliability
        return {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Referer": "https://dexscreener.com/",
            "Origin": "https://dexscreener.com",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-origin",
            "Sec-Fetch-Dest": "empty"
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
    
    async def run_discovery(self) -> List[Dict[str, Any]]:
        """
        Run token discovery with all keywords
        
        Returns:
            List of all discovered tokens
        """
        logger.info("Starting quick token discovery")
        
        all_tokens = []
        unique_addresses = set()
        
        try:
            # Discover with each keyword
            for keyword in self.keywords:
                # Random delay between requests to be nice to the API
                await asyncio.sleep(random.uniform(0.5, 1.0))
                
                # Discover tokens with keyword
                tokens = await self.discover_with_keyword(keyword)
                
                # Add tokens to overall list if not duplicate
                for token in tokens:
                    if token["token_address"] not in unique_addresses:
                        unique_addresses.add(token["token_address"])
                        all_tokens.append(token)
            
            # Update stats
            self.stats["tokens"]["discovered"] = sum(self.stats["keywords"].values())
            self.stats["tokens"]["unique"] = len(all_tokens)
            
            logger.info(f"Discovered {len(all_tokens)} unique tokens from {len(self.keywords)} keywords")
            
            # Save raw discovered tokens
            with open("data/quick_discovered_tokens.json", "w") as f:
                json.dump({
                    "timestamp": time.time(),
                    "discovery_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "count": len(all_tokens),
                    "tokens": all_tokens
                }, f, indent=2)
            
            # Apply flexible filtering
            filtered_tokens = self.filter.filter_tokens(
                all_tokens, 
                output_file="data/quick_filtered_tokens.json",
                adapt=True
            )
            
            # Save discovery stats
            with open("data/quick_discovery_stats.json", "w") as f:
                json.dump({
                    "timestamp": time.time(),
                    "discovery_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "discovery_stats": self.stats,
                    "filter_stats": self.filter.stats
                }, f, indent=2)
            
            # Generate report
            self.generate_report(all_tokens, filtered_tokens)
            
            return all_tokens
        except Exception as e:
            logger.error(f"Error in discovery: {str(e)}")
            return []
        finally:
            # Close session
            await self.close()
    
    def generate_report(self, all_tokens: List[Dict[str, Any]], filtered_tokens: Dict[str, List[Dict[str, Any]]]):
        """
        Generate a report of the discovery run
        
        Args:
            all_tokens: All discovered tokens
            filtered_tokens: Filtered tokens at different levels
        """
        # Build report
        report = f"""# Quick Discovery Report

Date: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}

## Discovery Results
- Total discovered tokens: {self.stats["tokens"]["discovered"]}
- Unique tokens: {self.stats["tokens"]["unique"]}

## Keywords
"""
        
        # Sort keywords by token count
        sorted_keywords = sorted(self.stats["keywords"].items(), key=lambda x: x[1], reverse=True)
        
        for keyword, count in sorted_keywords:
            report += f"- '{keyword}': {count} tokens\n"
        
        # Filtering stats
        report += f"""
## Filtering Results
- Discovery filter: {len(filtered_tokens["discovery"])} tokens passed
- Base filter: {len(filtered_tokens["base"])} tokens passed
- Strict filter: {len(filtered_tokens["strict"])} tokens passed
"""
        
        if self.filter.stats["adaptation"]["applied"]:
            report += f"""
## Filter Adaptation
- Reason: {self.filter.stats["adaptation"]["reason"]}
- Changes applied:
"""
            
            for change in self.filter.stats["adaptation"]["changes"]:
                report += f"  - {change}\n"
        
        # Sample tokens
        if filtered_tokens["strict"]:
            report += "\n## Sample Tokens (Strict Filter)\n"
            
            for i, token in enumerate(filtered_tokens["strict"][:5]):
                report += f"\n### {i+1}. {token.get('symbol')} - {token.get('name')}\n"
                report += f"- Address: `{token.get('token_address')}`\n"
                report += f"- Price: ${token.get('price_usd')}\n"
                report += f"- Volume 24h: ${token.get('volume_24h_usd')}\n"
                report += f"- Liquidity: ${token.get('liquidity_usd')}\n"
                if "age_hours" in token:
                    report += f"- Age: {token.get('age_hours'):.1f} hours\n"
                report += f"- Found via: {token.get('keyword')}\n"
        elif filtered_tokens["base"]:
            report += "\n## Sample Tokens (Base Filter)\n"
            
            for i, token in enumerate(filtered_tokens["base"][:5]):
                report += f"\n### {i+1}. {token.get('symbol')} - {token.get('name')}\n"
                report += f"- Address: `{token.get('token_address')}`\n"
                report += f"- Price: ${token.get('price_usd')}\n"
                report += f"- Volume 24h: ${token.get('volume_24h_usd')}\n"
                report += f"- Liquidity: ${token.get('liquidity_usd')}\n"
                if "age_hours" in token:
                    report += f"- Age: {token.get('age_hours'):.1f} hours\n"
                report += f"- Found via: {token.get('keyword')}\n"
        
        # Save report
        with open("quick_discovery_report.md", "w") as f:
            f.write(report)
        
        logger.info("Discovery report generated")
        
        # Print report to console
        print("\n" + "="*50)
        print("QUICK DISCOVERY RESULTS")
        print("="*50)
        print(f"Total tokens discovered: {self.stats['tokens']['unique']}")
        print(f"Discovery filter passed: {len(filtered_tokens['discovery'])}")
        print(f"Base filter passed: {len(filtered_tokens['base'])}")
        print(f"Strict filter passed: {len(filtered_tokens['strict'])}")
        print("="*50)
        print("See quick_discovery_report.md for full details")

async def main():
    """Main function"""
    logger.info("Starting quick discovery test")
    
    # Create discovery
    discovery = QuickDiscovery()
    
    # Run discovery
    await discovery.run_discovery()

if __name__ == "__main__":
    asyncio.run(main())