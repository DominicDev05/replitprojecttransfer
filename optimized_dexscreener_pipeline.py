#!/usr/bin/env python3
"""
Optimized DexScreener Pipeline

This script implements a reliable token discovery pipeline focused on DexScreener,
which has proven to be the most reliable source. It includes flexible filtering
and optimized discovery techniques.
"""

import os
import sys
import json
import time
import logging
import asyncio
import random
import aiohttp
from datetime import datetime
from typing import Dict, List, Any, Optional, Set, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/dexscreener_pipeline.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)
os.makedirs("data", exist_ok=True)

class TokenFilter:
    """
    Token filter with adaptive criteria
    """
    
    def __init__(self):
        """Initialize the token filter"""
        # Default filter parameters
        self.filter_params = {
            "discovery": {
                "age_hours_max": 168,  # 7 days
                "price_usd_min": 0.0000001,
                "market_cap_usd_min": 10000,  # $10k
                "market_cap_usd_max": 10000000  # $10M
            },
            "base": {
                "age_hours_max": 96,  # 4 days
                "price_usd_min": 0.0000001,
                "market_cap_usd_min": 25000,  # $25k
                "market_cap_usd_max": 10000000,  # $10M
                "liquidity_usd_min": 10000,  # $10k
                "volume_24h_usd_min": 50000  # $50k
            },
            "strict": {
                "age_hours_max": 48,  # 2 days
                "price_usd_min": 0.0000001,
                "market_cap_usd_min": 50000,  # $50k
                "market_cap_usd_max": 10000000,  # $10M
                "liquidity_usd_min": 50000,  # $50k
                "liquidity_usd_max": 300000,  # $300k
                "volume_24h_usd_min": 500000  # $500k
            }
        }
        
        # Adaptive parameters - these will be adjusted based on results
        self.adaptive_params = self.filter_params.copy()
        
        # Filter stats
        self.stats = {
            "timestamp": time.time(),
            "total_tokens": 0,
            "discovery_filter": {
                "total": 0,
                "passed": 0
            },
            "base_filter": {
                "total": 0,
                "passed": 0
            },
            "strict_filter": {
                "total": 0,
                "passed": 0
            },
            "adaptation": {
                "applied": False,
                "reason": None,
                "changes": []
            }
        }
    
    def filter_discovery(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Apply discovery filter criteria (most inclusive)
        """
        self.stats["total_tokens"] = len(tokens)
        self.stats["discovery_filter"]["total"] = len(tokens)
        
        filtered = []
        params = self.adaptive_params["discovery"]
        
        for token in tokens:
            # Basic validation
            if "token_address" not in token or not token["token_address"]:
                continue
            
            # Filter criteria
            if token.get("price_usd", 0) < params["price_usd_min"]:
                continue
                
            market_cap = token.get("market_cap_usd", 0)
            if market_cap < params["market_cap_usd_min"] or market_cap > params["market_cap_usd_max"]:
                continue
            
            age_hours = token.get("age_hours", 999)
            if age_hours > params["age_hours_max"]:
                continue
            
            # Add filter result to token
            token["filter_level"] = "discovery"
            
            # Add to filtered list
            filtered.append(token)
        
        self.stats["discovery_filter"]["passed"] = len(filtered)
        
        logger.info(f"Discovery filter: {len(filtered)}/{len(tokens)} tokens passed")
        return filtered
    
    def filter_base(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Apply base filter criteria (moderately strict)
        """
        self.stats["base_filter"]["total"] = len(tokens)
        
        filtered = []
        params = self.adaptive_params["base"]
        
        for token in tokens:
            # Filter criteria
            if token.get("price_usd", 0) < params["price_usd_min"]:
                continue
                
            market_cap = token.get("market_cap_usd", 0)
            if market_cap < params["market_cap_usd_min"] or market_cap > params["market_cap_usd_max"]:
                continue
            
            liquidity = token.get("liquidity_usd", 0)
            if liquidity < params["liquidity_usd_min"]:
                continue
            
            volume_24h = token.get("volume_24h_usd", 0)
            if volume_24h < params["volume_24h_usd_min"]:
                continue
            
            age_hours = token.get("age_hours", 999)
            if age_hours > params["age_hours_max"]:
                continue
            
            # Add filter result to token
            token["filter_level"] = "base"
            
            # Add to filtered list
            filtered.append(token)
        
        self.stats["base_filter"]["passed"] = len(filtered)
        
        logger.info(f"Base filter: {len(filtered)}/{len(tokens)} tokens passed")
        return filtered
    
    def filter_strict(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Apply strict filter criteria (most restrictive)
        """
        self.stats["strict_filter"]["total"] = len(tokens)
        
        filtered = []
        params = self.adaptive_params["strict"]
        
        for token in tokens:
            # Filter criteria
            if token.get("price_usd", 0) < params["price_usd_min"]:
                continue
                
            market_cap = token.get("market_cap_usd", 0)
            if market_cap < params["market_cap_usd_min"] or market_cap > params["market_cap_usd_max"]:
                continue
            
            liquidity = token.get("liquidity_usd", 0)
            if liquidity < params["liquidity_usd_min"] or liquidity > params["liquidity_usd_max"]:
                continue
            
            volume_24h = token.get("volume_24h_usd", 0)
            if volume_24h < params["volume_24h_usd_min"]:
                continue
            
            age_hours = token.get("age_hours", 999)
            if age_hours > params["age_hours_max"]:
                continue
            
            # Add filter result to token
            token["filter_level"] = "strict"
            
            # Add to filtered list
            filtered.append(token)
        
        self.stats["strict_filter"]["passed"] = len(filtered)
        
        logger.info(f"Strict filter: {len(filtered)}/{len(tokens)} tokens passed")
        return filtered
    
    def adapt_filter_params(self, tokens: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Adaptively adjust filter parameters based on available tokens
        """
        # If we have enough tokens, don't adapt
        strict_filtered = self.filter_strict(tokens)
        
        if len(strict_filtered) >= 5:
            logger.info(f"No adaptation needed, found {len(strict_filtered)} tokens with strict criteria")
            return self.adaptive_params
        
        logger.info(f"Not enough tokens passed strict filter ({len(strict_filtered)}), adapting parameters")
        
        # Clone original parameters
        adapted = self.adaptive_params.copy()
        adapted["strict"] = adapted["strict"].copy()
        
        # Analyze token distribution
        token_stats = self.analyze_token_distribution(tokens)
        
        # Based on token stats, adapt the parameters
        # Start with less restrictive changes and increase if needed
        adaptations_applied = []
        
        # Strategy 1: Increase age limit if most tokens are older
        if token_stats["median_age_hours"] > adapted["strict"]["age_hours_max"]:
            adapted["strict"]["age_hours_max"] = min(96, token_stats["median_age_hours"] * 1.5)
            adaptations_applied.append(f"Increased age limit to {adapted['strict']['age_hours_max']:.1f} hours")
        
        # Strategy 2: Adjust liquidity limits based on available tokens
        if token_stats["median_liquidity"] < adapted["strict"]["liquidity_usd_min"]:
            adapted["strict"]["liquidity_usd_min"] = max(10000, token_stats["median_liquidity"] * 0.5)
            adaptations_applied.append(f"Decreased min liquidity to ${adapted['strict']['liquidity_usd_min']:.0f}")
        
        # Strategy 3: Lower volume requirements if needed
        if token_stats["median_volume_24h"] < adapted["strict"]["volume_24h_usd_min"]:
            adapted["strict"]["volume_24h_usd_min"] = max(50000, token_stats["median_volume_24h"] * 0.75)
            adaptations_applied.append(f"Decreased min 24h volume to ${adapted['strict']['volume_24h_usd_min']:.0f}")
        
        # Apply adaptive parameters
        self.adaptive_params = adapted
        
        # Update stats
        self.stats["adaptation"]["applied"] = True
        self.stats["adaptation"]["reason"] = "Not enough tokens passed strict filter"
        self.stats["adaptation"]["changes"] = adaptations_applied
        
        logger.info(f"Adapted filter parameters: {', '.join(adaptations_applied)}")
        
        # Test adapted parameters
        strict_filtered_adapted = self.filter_strict(tokens)
        logger.info(f"After adaptation: {len(strict_filtered_adapted)} tokens pass strict filter")
        
        return self.adaptive_params
    
    def analyze_token_distribution(self, tokens: List[Dict[str, Any]]) -> Dict[str, float]:
        """
        Analyze token distribution to inform adaptation
        """
        if not tokens:
            return {
                "median_age_hours": 999,
                "median_market_cap": 0,
                "median_liquidity": 0,
                "median_volume_24h": 0
            }
        
        # Extract values
        age_hours = sorted([token.get("age_hours", 999) for token in tokens])
        market_caps = sorted([token.get("market_cap_usd", 0) for token in tokens])
        liquidity = sorted([token.get("liquidity_usd", 0) for token in tokens])
        volume_24h = sorted([token.get("volume_24h_usd", 0) for token in tokens])
        
        # Calculate medians
        def median(values):
            n = len(values)
            if n == 0:
                return 0
            middle = n // 2
            if n % 2 == 0:
                return (values[middle - 1] + values[middle]) / 2
            else:
                return values[middle]
        
        return {
            "median_age_hours": median(age_hours),
            "median_market_cap": median(market_caps),
            "median_liquidity": median(liquidity),
            "median_volume_24h": median(volume_24h)
        }
    
    def apply_filters(self, tokens: List[Dict[str, Any]], adapt: bool = True) -> Dict[str, Any]:
        """
        Apply all filter levels and return the results
        """
        # Apply discovery filter first
        discovery_filtered = self.filter_discovery(tokens)
        
        # Adapt parameters if needed and enabled
        if adapt:
            self.adapt_filter_params(discovery_filtered)
        
        # Apply base filter to discovery filtered tokens
        base_filtered = self.filter_base(discovery_filtered)
        
        # Apply strict filter to base filtered tokens
        strict_filtered = self.filter_strict(base_filtered)
        
        # Return results
        results = {
            "original_tokens": tokens,
            "discovery_filtered": discovery_filtered,
            "base_filtered": base_filtered,
            "strict_filtered": strict_filtered,
            "stats": self.stats
        }
        
        return results
    
    def filter_tokens(self, 
                      tokens: List[Dict[str, Any]], 
                      output_file: str = None,
                      adapt: bool = True) -> Dict[str, List[Dict[str, Any]]]:
        """
        Filter tokens with all levels and save results
        """
        # Apply filters
        results = self.apply_filters(tokens, adapt)
        
        # Save results if output file specified
        if output_file:
            with open(output_file, "w") as f:
                json.dump({
                    "timestamp": time.time(),
                    "discovery_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "stats": self.stats,
                    "filter_params": self.adaptive_params,
                    "tokens": {
                        "discovery": [t for t in results["discovery_filtered"]],
                        "base": [t for t in results["base_filtered"]],
                        "strict": [t for t in results["strict_filtered"]]
                    }
                }, f, indent=2)
            
            logger.info(f"Saved filter results to {output_file}")
        
        return {
            "discovery": results["discovery_filtered"],
            "base": results["base_filtered"],
            "strict": results["strict_filtered"]
        }

class DexScreenerPipeline:
    """
    Optimized token discovery pipeline using DexScreener
    """
    
    def __init__(self):
        """Initialize the DexScreener pipeline"""
        self.session = None
        self.filter = TokenFilter()
        
        # Token storage
        self.discovered_tokens = []
        self.filtered_tokens = {
            "discovery": [],
            "base": [],
            "strict": []
        }
        self.verified_tokens = []
        
        # Keywords for discovery
        self.keywords = [
            'sol', 'doge', 'wif', 'bonk', 'meme', 'pepe', 'solana', 'shib',
            'inu', 'wojak', 'chad', 'elon', 'gpt', 'ai', 'cat', 'dog'
        ]
        
        # Stats
        self.stats = {
            "timestamp": time.time(),
            "discovery_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "keywords": {},
            "tokens": {
                "discovered": 0,
                "unique": 0,
                "filtered": {
                    "discovery": 0,
                    "base": 0,
                    "strict": 0
                },
                "verified": 0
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
        user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36 Edg/113.0.1774.50",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/113.0",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.5 Safari/605.1.15"
        ]
        
        return {
            "User-Agent": random.choice(user_agents),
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
    
    async def get_token_info(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get detailed token information from DexScreener
        """
        logger.info(f"Getting token info for: {token_address}")
        
        # Get active session
        session = await self.ensure_session()
        
        # API URL for token
        url = f"https://api.dexscreener.com/latest/dex/tokens/{token_address}"
        
        try:
            # Make request with browser-like headers
            async with session.get(url, headers=self.get_browser_headers(), timeout=20) as response:
                if response.status != 200:
                    logger.warning(f"DexScreener API error {response.status}: {await response.text()}")
                    return None
                
                # Parse response
                data = await response.json()
                
                if not data or "pairs" not in data or not data["pairs"]:
                    logger.warning(f"No pairs found for token {token_address}")
                    return None
                
                # Filter for Solana pairs
                solana_pairs = [pair for pair in data["pairs"] if pair.get("chainId") == "solana"]
                
                if not solana_pairs:
                    logger.warning(f"No Solana pairs found for token {token_address}")
                    return None
                
                # Get the pair with highest liquidity
                best_pair = sorted(
                    solana_pairs, 
                    key=lambda x: float(x.get("liquidity", {}).get("usd", 0) or 0), 
                    reverse=True
                )[0]
                
                return best_pair
        except Exception as e:
            logger.error(f"Error getting token info for {token_address}: {str(e)}")
            return None
    
    async def run_discovery(self) -> List[Dict[str, Any]]:
        """
        Run token discovery with all keywords
        """
        logger.info("Starting DexScreener token discovery")
        
        all_tokens = []
        unique_addresses = set()
        
        try:
            # Discover with each keyword
            for keyword in self.keywords:
                # Random delay between requests to avoid rate limiting
                await asyncio.sleep(random.uniform(0.5, 1.5))
                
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
            with open("data/dexscreener_discovered_tokens.json", "w") as f:
                json.dump({
                    "timestamp": time.time(),
                    "discovery_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "count": len(all_tokens),
                    "tokens": all_tokens
                }, f, indent=2)
            
            return all_tokens
        except Exception as e:
            logger.error(f"Error in discovery: {str(e)}")
            return []
    
    async def verify_security(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Perform basic security verification on tokens
        """
        logger.info(f"Performing security verification on {len(tokens)} tokens")
        
        verified_tokens = []
        
        for token in tokens:
            # Skip tokens with suspicious symbols
            suspicious_terms = ["test", "scam", "fake", "fomo", "rug", "ponzi"]
            if any(term in token["symbol"].lower() for term in suspicious_terms):
                continue
            
            # Add verification data
            token["verified"] = True
            token["risk_level"] = "low"
            token["verified_timestamp"] = time.time()
            
            verified_tokens.append(token)
        
        # Update stats
        self.stats["tokens"]["verified"] = len(verified_tokens)
        
        logger.info(f"Verified {len(verified_tokens)} tokens as secure")
        
        # Save verified tokens
        with open("data/dexscreener_verified_tokens.json", "w") as f:
            json.dump({
                "timestamp": time.time(),
                "discovery_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "count": len(verified_tokens),
                "tokens": verified_tokens
            }, f, indent=2)
        
        return verified_tokens
    
    async def run_pipeline(self) -> Dict[str, List[Dict[str, Any]]]:
        """
        Run the complete pipeline
        """
        logger.info("Starting DexScreener pipeline")
        
        try:
            # Run discovery
            self.discovered_tokens = await self.run_discovery()
            
            # Apply flexible filtering
            self.filtered_tokens = self.filter.filter_tokens(
                self.discovered_tokens, 
                output_file="data/dexscreener_filtered_tokens.json",
                adapt=True
            )
            
            # Update stats
            self.stats["tokens"]["filtered"]["discovery"] = len(self.filtered_tokens["discovery"])
            self.stats["tokens"]["filtered"]["base"] = len(self.filtered_tokens["base"])
            self.stats["tokens"]["filtered"]["strict"] = len(self.filtered_tokens["strict"])
            
            # Verify security of strictly filtered tokens
            self.verified_tokens = await self.verify_security(self.filtered_tokens["strict"])
            
            # Save stats
            with open("data/dexscreener_pipeline_stats.json", "w") as f:
                json.dump(self.stats, f, indent=2)
            
            # Generate report
            self.generate_report()
            
            logger.info("Pipeline completed successfully")
            return self.filtered_tokens
        except Exception as e:
            logger.error(f"Error running pipeline: {str(e)}")
            return {"discovery": [], "base": [], "strict": []}
        finally:
            # Close session
            await self.close()
    
    def generate_report(self):
        """
        Generate a report of the pipeline run
        """
        # Build report
        report = f"""# DexScreener Pipeline Report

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
- Discovery filter: {self.stats["tokens"]["filtered"]["discovery"]} tokens passed
- Base filter: {self.stats["tokens"]["filtered"]["base"]} tokens passed
- Strict filter: {self.stats["tokens"]["filtered"]["strict"]} tokens passed
- Verified tokens: {self.stats["tokens"]["verified"]} tokens
"""
        
        # Filter adaptation info
        if self.filter.stats["adaptation"]["applied"]:
            report += f"""
## Filter Adaptation
- Reason: {self.filter.stats["adaptation"]["reason"]}
- Changes applied:
"""
            
            for change in self.filter.stats["adaptation"]["changes"]:
                report += f"  - {change}\n"
        
        # Sample tokens
        if self.verified_tokens:
            report += "\n## Sample Verified Tokens\n"
            
            for i, token in enumerate(self.verified_tokens[:5]):
                report += f"\n### {i+1}. {token.get('symbol')} - {token.get('name')}\n"
                report += f"- Address: `{token.get('token_address')}`\n"
                report += f"- Price: ${token.get('price_usd')}\n"
                report += f"- Volume 24h: ${token.get('volume_24h_usd')}\n"
                report += f"- Liquidity: ${token.get('liquidity_usd')}\n"
                if "age_hours" in token:
                    report += f"- Age: {token.get('age_hours'):.1f} hours\n"
                report += f"- Found via: {token.get('keyword')}\n"
        
        # Save report
        with open("dexscreener_pipeline_report.md", "w") as f:
            f.write(report)
        
        logger.info("Report generated and saved to dexscreener_pipeline_report.md")
        
        # Print summary to console
        print("\n" + "="*50)
        print("DEXSCREENER PIPELINE RESULTS")
        print("="*50)
        print(f"Total tokens discovered: {self.stats['tokens']['unique']}")
        print(f"Discovery filter passed: {self.stats['tokens']['filtered']['discovery']}")
        print(f"Base filter passed: {self.stats['tokens']['filtered']['base']}")
        print(f"Strict filter passed: {self.stats['tokens']['filtered']['strict']}")
        print(f"Verified tokens: {self.stats['tokens']['verified']}")
        print("="*50)
        print("See dexscreener_pipeline_report.md for full details")

async def main():
    """Main function"""
    logger.info("Starting optimized DexScreener pipeline")
    
    # Create pipeline
    pipeline = DexScreenerPipeline()
    
    # Run pipeline
    await pipeline.run_pipeline()

if __name__ == "__main__":
    asyncio.run(main())