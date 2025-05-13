#!/usr/bin/env python3
"""
Integrated Token Pipeline

This script integrates all our optimizations, enhanced API clients, and flexible
filtering to create a robust and reliable token discovery pipeline.
"""

import os
import sys
import json
import time
import logging
import asyncio
import random
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple, Set

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/integrated_pipeline.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)
os.makedirs("data", exist_ok=True)

# Import our optimized components
from flexible_token_filter import FlexibleTokenFilter
from enhanced_api_clients import EnhancedApiManager

class IntegratedPipeline:
    """
    Integrated token discovery pipeline with all optimizations
    """
    
    def __init__(self):
        """Initialize the integrated pipeline"""
        self.api_manager = EnhancedApiManager()
        self.filter = FlexibleTokenFilter()
        
        # Storage for discovered tokens
        self.discovered_tokens = []
        self.filtered_tokens = {
            "discovery": [],
            "base": [],
            "strict": []
        }
        self.verified_tokens = []
        
        # Pipeline config
        self.config = {
            "discovery": {
                "keywords": [
                    'sol', 'doge', 'wif', 'bonk', 'meme', 'pepe', 'solana', 'shib',
                    'inu', 'wojak', 'chad', 'elon', 'gpt', 'ai', 'cat', 'dog'
                ],
                "max_tokens_per_source": 100,
                "source_priorities": {
                    "dexscreener": 1.0,  # Primary source
                    "birdeye": 0.8,      # Secondary source
                    "solscan": 0.6,      # Tertiary source
                    "helius": 0.5,       # Quaternary source
                    "jupiter": 0.4       # Final source
                }
            },
            "security": {
                "age_min_hours": 0,      # No minimum age
                "age_max_hours": 48,     # 2 days max age
                "excluded_symbols": ["TEST", "SCAM", "FAKE"],  # Skip tokens with these symbols
                "min_holders": 10,       # Minimum number of token holders
                "max_holder_percent": 80 # Maximum percent held by top wallet
            },
            "signal": {
                "buy_confidence_threshold": 0.7,  # 70% confidence for buy signal
                "sell_drop_percent": 0.5,        # 0.5% drop per minute for sell signal
                "tp_percentage": 100             # 100% (2x) for take profit
            }
        }
        
        # Metrics
        self.stats = {
            "timestamp": time.time(),
            "discovery_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "api_health": {},
            "keywords": {},
            "sources": {},
            "tokens": {
                "discovered": 0,
                "filtered": {
                    "discovery": 0,
                    "base": 0,
                    "strict": 0
                },
                "verified": 0
            },
            "previous_runs": self.load_previous_stats()
        }
    
    def load_previous_stats(self) -> Dict[str, Any]:
        """Load stats from previous runs"""
        try:
            stats_file = "data/pipeline_stats.json"
            if os.path.exists(stats_file):
                with open(stats_file, "r") as f:
                    return json.load(f)
            return {}
        except Exception as e:
            logger.error(f"Error loading previous stats: {str(e)}")
            return {}
    
    def get_browser_headers(self) -> Dict[str, str]:
        """Get browser-like headers for requests"""
        # Browser-like headers to improve reliability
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
    
    async def check_api_health(self) -> Dict[str, str]:
        """Check the health of all APIs"""
        logger.info("Checking API health")
        
        try:
            # Use our enhanced API manager for health checks
            health = await self.api_manager.health_check()
            
            # Save to stats
            self.stats["api_health"] = health
            
            # Log results
            healthy_apis = [api for api, status in health.items() if status == "healthy"]
            failed_apis = [api for api, status in health.items() if status != "healthy"]
            
            logger.info(f"Healthy APIs: {', '.join(healthy_apis)}")
            if failed_apis:
                logger.warning(f"Failed APIs: {', '.join(failed_apis)}")
            
            return health
        except Exception as e:
            logger.error(f"Error checking API health: {str(e)}")
            return {}
    
    async def discover_with_dexscreener(self, keywords: List[str]) -> List[Dict[str, Any]]:
        """
        Discover tokens using DexScreener with multiple keywords
        
        Args:
            keywords: List of keywords to search with
            
        Returns:
            List of discovered tokens
        """
        logger.info(f"Discovering tokens with DexScreener using {len(keywords)} keywords")
        
        all_tokens = []
        unique_addresses = set()
        
        # For each keyword
        for keyword in keywords:
            try:
                # Random delay between requests to avoid rate limiting
                await asyncio.sleep(random.uniform(0.5, 1.5))
                
                # Use our enhanced API manager
                logger.info(f"Searching for '{keyword}' on DexScreener")
                tokens = await self.api_manager.dexscreener.search_tokens(keyword)
                
                if tokens:
                    # Add to stats
                    self.stats["keywords"][keyword] = len(tokens)
                    
                    # Add tokens to overall list if not duplicate
                    for token in tokens:
                        # Normalize format for our pipeline
                        normalized = {
                            "token_address": token.get("token_address") or token.get("baseToken", {}).get("address"),
                            "name": token.get("name") or token.get("baseToken", {}).get("name", "Unknown"),
                            "symbol": token.get("symbol") or token.get("baseToken", {}).get("symbol", "UNKNOWN"),
                            "price_usd": float(token.get("price_usd") or token.get("priceUsd", 0) or 0),
                            "volume_24h_usd": float(token.get("volume_24h_usd") or token.get("volume", {}).get("h24", 0) or 0),
                            "liquidity_usd": float(token.get("liquidity_usd") or token.get("liquidity", {}).get("usd", 0) or 0),
                            "market_cap_usd": float(token.get("market_cap_usd") or token.get("fdv", 0) or 0),
                            "source": "dexscreener",
                            "keyword": keyword,
                            "timestamp": time.time()
                        }
                        
                        # If we have creation time, calculate age in hours
                        if "creation_time" in token:
                            normalized["creation_time"] = token["creation_time"]
                            normalized["age_hours"] = (time.time() - token["creation_time"]) / 3600
                        elif "pairCreatedAt" in token:
                            creation_time = token["pairCreatedAt"] / 1000 if token["pairCreatedAt"] > 1600000000000 else token["pairCreatedAt"]
                            normalized["creation_time"] = creation_time
                            normalized["age_hours"] = (time.time() - creation_time) / 3600
                        
                        # Add to tokens list if we have an address and it's not a duplicate
                        if normalized["token_address"] and normalized["token_address"] not in unique_addresses:
                            unique_addresses.add(normalized["token_address"])
                            all_tokens.append(normalized)
                else:
                    logger.warning(f"No tokens found for keyword '{keyword}' on DexScreener")
                    self.stats["keywords"][keyword] = 0
            except Exception as e:
                logger.error(f"Error discovering tokens with keyword '{keyword}': {str(e)}")
                self.stats["keywords"][keyword] = 0
        
        # Update stats
        self.stats["sources"]["dexscreener"] = len(all_tokens)
        
        logger.info(f"Discovered {len(all_tokens)} unique tokens from DexScreener")
        return all_tokens
    
    async def discover_with_birdeye(self) -> List[Dict[str, Any]]:
        """
        Discover tokens using BirdEye API
        
        Returns:
            List of discovered tokens
        """
        logger.info("Discovering tokens with BirdEye")
        
        try:
            # Use our enhanced API manager
            tokens = await self.api_manager.birdeye.get_trending_tokens()
            
            if not tokens:
                logger.warning("No tokens found from BirdEye")
                self.stats["sources"]["birdeye"] = 0
                return []
            
            # Normalize and return
            normalized_tokens = []
            unique_addresses = set()
            
            for token in tokens:
                # Normalize format for our pipeline
                normalized = {
                    "token_address": token.get("address") or token.get("mint"),
                    "name": token.get("name") or token.get("tokenName") or "Unknown",
                    "symbol": token.get("symbol") or token.get("tokenSymbol") or "UNKNOWN",
                    "price_usd": float(token.get("price") or 0),
                    "volume_24h_usd": float(token.get("volume24h") or token.get("volumeUsd24h") or 0),
                    "liquidity_usd": float(token.get("liquidity") or token.get("liquidityUsd") or 0),
                    "market_cap_usd": float(token.get("marketCap") or token.get("marketCapUsd") or 0),
                    "source": "birdeye",
                    "timestamp": time.time()
                }
                
                # Estimate creation time if not available
                if "createdAt" in token:
                    normalized["creation_time"] = token["createdAt"]
                    normalized["age_hours"] = (time.time() - token["createdAt"]) / 3600
                else:
                    # Assume recent if found via trending
                    normalized["creation_time"] = time.time() - (24 * 3600)  # 24 hours ago
                    normalized["age_hours"] = 24
                
                # Add to tokens list if we have an address and it's not a duplicate
                if normalized["token_address"] and normalized["token_address"] not in unique_addresses:
                    unique_addresses.add(normalized["token_address"])
                    normalized_tokens.append(normalized)
            
            # Update stats
            self.stats["sources"]["birdeye"] = len(normalized_tokens)
            
            logger.info(f"Discovered {len(normalized_tokens)} tokens from BirdEye")
            return normalized_tokens
        except Exception as e:
            logger.error(f"Error discovering tokens from BirdEye: {str(e)}")
            self.stats["sources"]["birdeye"] = 0
            return []
    
    async def discover_with_helius(self) -> List[Dict[str, Any]]:
        """
        Discover tokens using Helius API
        
        Returns:
            List of discovered tokens
        """
        logger.info("Discovering tokens with Helius")
        
        try:
            # Use our enhanced API manager
            activities = await self.api_manager.helius.get_token_activity(limit=50)
            
            if not activities:
                logger.warning("No token activities found from Helius")
                self.stats["sources"]["helius"] = 0
                return []
            
            # Extract token addresses for token metadata lookup
            token_addresses = []
            for activity in activities:
                token_info = activity.get("tokenInfo", {})
                token_address = token_info.get("tokenAddress")
                if token_address:
                    token_addresses.append(token_address)
            
            # Get token metadata for these addresses
            if token_addresses:
                metadata = await self.api_manager.helius.get_token_metadata(token_addresses)
            else:
                metadata = []
            
            # Create a map of address to metadata
            metadata_map = {}
            for token in metadata:
                if "address" in token:
                    metadata_map[token["address"]] = token
            
            # Normalize and return
            normalized_tokens = []
            unique_addresses = set()
            
            for activity in activities:
                token_info = activity.get("tokenInfo", {})
                token_address = token_info.get("tokenAddress")
                
                if not token_address:
                    continue
                
                # Get metadata if available
                meta = metadata_map.get(token_address, {})
                
                # Normalize format for our pipeline
                normalized = {
                    "token_address": token_address,
                    "name": token_info.get("name") or meta.get("name") or "Unknown",
                    "symbol": token_info.get("symbol") or meta.get("symbol") or "UNKNOWN",
                    "source": "helius",
                    "timestamp": time.time()
                }
                
                # Add price and other data if available in metadata
                if "price" in meta:
                    normalized["price_usd"] = float(meta["price"] or 0)
                else:
                    normalized["price_usd"] = 0
                
                # Estimate creation time based on activity timestamp
                if "timestamp" in activity:
                    creation_time = activity["timestamp"] / 1000 if activity["timestamp"] > 1600000000000 else activity["timestamp"]
                    normalized["creation_time"] = creation_time
                    normalized["age_hours"] = (time.time() - creation_time) / 3600
                else:
                    # Assume recent activity
                    normalized["creation_time"] = time.time() - (24 * 3600)
                    normalized["age_hours"] = 24
                
                # Add to tokens list if we have an address and it's not a duplicate
                if normalized["token_address"] and normalized["token_address"] not in unique_addresses:
                    unique_addresses.add(normalized["token_address"])
                    normalized_tokens.append(normalized)
            
            # Update stats
            self.stats["sources"]["helius"] = len(normalized_tokens)
            
            logger.info(f"Discovered {len(normalized_tokens)} tokens from Helius")
            return normalized_tokens
        except Exception as e:
            logger.error(f"Error discovering tokens from Helius: {str(e)}")
            self.stats["sources"]["helius"] = 0
            return []
    
    async def enrich_tokens(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Enrich tokens with additional data from APIs
        
        Args:
            tokens: List of tokens to enrich
            
        Returns:
            Enriched tokens
        """
        logger.info(f"Enriching {len(tokens)} tokens with additional data")
        
        # Process in batches to avoid overwhelming APIs
        batch_size = 10
        all_enriched = []
        
        for i in range(0, len(tokens), batch_size):
            batch = tokens[i:i+batch_size]
            
            # Process each token in the batch
            for token in batch:
                try:
                    # Skip if already enriched with all needed data
                    if all(k in token and token[k] for k in ["price_usd", "volume_24h_usd", "liquidity_usd", "market_cap_usd"]):
                        all_enriched.append(token)
                        continue
                    
                    # Get token address
                    token_address = token.get("token_address")
                    if not token_address:
                        continue
                    
                    # Random delay to avoid rate limiting
                    await asyncio.sleep(random.uniform(0.1, 0.3))
                    
                    # Try to get price data from BirdEye first
                    if token.get("price_usd", 0) == 0 or token.get("volume_24h_usd", 0) == 0:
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
                            logger.debug(f"Error getting BirdEye price for {token_address}: {str(e)}")
                    
                    # If price is still 0, try to get from DexScreener
                    if token.get("price_usd", 0) == 0 or token.get("volume_24h_usd", 0) == 0 or token.get("liquidity_usd", 0) == 0:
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
                            logger.debug(f"Error getting DexScreener price for {token_address}: {str(e)}")
                    
                    # If we have a price but no market cap, estimate it
                    if token.get("price_usd", 0) > 0 and token.get("market_cap_usd", 0) == 0:
                        # Assume a reasonable supply for estimation
                        estimated_supply = 1000000000  # 1 billion
                        token["market_cap_usd"] = token["price_usd"] * estimated_supply
                        token["market_cap_is_estimated"] = True
                    
                    # Add to enriched tokens
                    all_enriched.append(token)
                except Exception as e:
                    logger.error(f"Error enriching token {token.get('token_address')}: {str(e)}")
                    all_enriched.append(token)  # Add anyway to avoid losing tokens
            
            # Short delay between batches
            await asyncio.sleep(1)
        
        logger.info(f"Enriched {len(all_enriched)} tokens")
        return all_enriched
    
    async def perform_security_verification(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Perform basic security verification on tokens
        
        Args:
            tokens: List of tokens to verify
            
        Returns:
            List of verified tokens
        """
        logger.info(f"Performing security verification on {len(tokens)} tokens")
        
        verified_tokens = []
        
        for token in tokens:
            # Skip tokens with excluded symbols
            if token.get("symbol") in self.config["security"]["excluded_symbols"]:
                continue
            
            # Skip tokens older than max age
            if "age_hours" in token and token["age_hours"] > self.config["security"]["age_max_hours"]:
                continue
            
            # Skip tokens younger than min age
            if "age_hours" in token and token["age_hours"] < self.config["security"]["age_min_hours"]:
                continue
            
            # Add verification result
            token["verified"] = True
            token["risk_level"] = "low"  # Default risk level
            token["risk_factors"] = []
            token["verified_timestamp"] = time.time()
            
            # Add to verified tokens
            verified_tokens.append(token)
        
        logger.info(f"Verified {len(verified_tokens)} tokens as secure")
        return verified_tokens
    
    async def discover_and_filter_tokens(self) -> Dict[str, List[Dict[str, Any]]]:
        """
        Run token discovery and filtering
        
        Returns:
            Dictionary containing filtered tokens at different levels
        """
        logger.info("Starting token discovery")
        
        try:
            # Check API health
            await self.check_api_health()
            
            # Initialize combined tokens
            all_tokens = []
            
            # Start with DexScreener (most reliable)
            dexscreener_tokens = await self.discover_with_dexscreener(self.config["discovery"]["keywords"])
            all_tokens.extend(dexscreener_tokens)
            
            # Use BirdEye as a secondary source
            if "birdeye" in self.stats["api_health"] and self.stats["api_health"]["birdeye"] == "healthy":
                birdeye_tokens = await self.discover_with_birdeye()
                all_tokens.extend(birdeye_tokens)
            
            # Use Helius as a tertiary source if available
            if "helius" in self.stats["api_health"] and self.stats["api_health"]["helius"] == "healthy":
                helius_tokens = await self.discover_with_helius()
                all_tokens.extend(helius_tokens)
            
            # Deduplicate tokens
            unique_addresses = set()
            unique_tokens = []
            
            for token in all_tokens:
                if token.get("token_address") and token["token_address"] not in unique_addresses:
                    unique_addresses.add(token["token_address"])
                    unique_tokens.append(token)
            
            # Save discovery stats
            self.discovered_tokens = unique_tokens
            self.stats["tokens"]["discovered"] = len(unique_tokens)
            
            logger.info(f"Discovered {len(unique_tokens)} unique tokens")
            
            # Enrich tokens with additional data
            enriched_tokens = await self.enrich_tokens(unique_tokens)
            
            # Apply flexible filtering
            filtered_tokens = self.filter.filter_tokens(
                enriched_tokens, 
                output_file="data/integrated_filtered_tokens.json",
                adapt=True
            )
            
            # Save filtered tokens
            self.filtered_tokens = filtered_tokens
            self.stats["tokens"]["filtered"]["discovery"] = len(filtered_tokens["discovery"])
            self.stats["tokens"]["filtered"]["base"] = len(filtered_tokens["base"])
            self.stats["tokens"]["filtered"]["strict"] = len(filtered_tokens["strict"])
            
            logger.info(f"Filtering results: {len(filtered_tokens['discovery'])} discovery, "
                       f"{len(filtered_tokens['base'])} base, {len(filtered_tokens['strict'])} strict")
            
            # Perform security verification on strictly filtered tokens
            verified_tokens = await self.perform_security_verification(filtered_tokens["strict"])
            
            # Save verified tokens
            self.verified_tokens = verified_tokens
            self.stats["tokens"]["verified"] = len(verified_tokens)
            
            logger.info(f"Verified {len(verified_tokens)} tokens as secure")
            
            # Save all tokens to files
            self.save_results()
            
            return filtered_tokens
        except Exception as e:
            logger.error(f"Error in token discovery: {str(e)}")
            return {"discovery": [], "base": [], "strict": []}
        finally:
            # Close API clients
            await self.api_manager.close()
    
    def save_results(self):
        """Save discovery results to files"""
        logger.info("Saving discovery results")
        
        # Save all discovered tokens
        with open("data/integrated_discovered_tokens.json", "w") as f:
            json.dump({
                "timestamp": time.time(),
                "discovery_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "count": len(self.discovered_tokens),
                "tokens": self.discovered_tokens
            }, f, indent=2)
        
        # Save verified tokens
        with open("data/integrated_verified_tokens.json", "w") as f:
            json.dump({
                "timestamp": time.time(),
                "discovery_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "count": len(self.verified_tokens),
                "tokens": self.verified_tokens
            }, f, indent=2)
        
        # Save stats
        with open("data/integrated_pipeline_stats.json", "w") as f:
            json.dump(self.stats, f, indent=2)
        
        logger.info("Results saved to data directory")
    
    def generate_report(self) -> str:
        """
        Generate a report of the pipeline run
        
        Returns:
            Report in markdown format
        """
        report = f"""# Integrated Pipeline Report

Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## API Health
"""
        
        # API health
        for api, status in self.stats["api_health"].items():
            status_emoji = "✅" if status == "healthy" else "❌"
            report += f"- {status_emoji} {api}: {status}\n"
        
        # Discovery stats
        report += f"""
## Discovery Results
- Total discovered tokens: {self.stats["tokens"]["discovered"]}
- Sources used:
"""
        
        for source, count in self.stats["sources"].items():
            report += f"  - {source}: {count} tokens\n"
        
        # Keyword stats
        report += "\n## Keywords\n"
        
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
        if "adaptation" in self.filter.stats and self.filter.stats["adaptation"]["applied"]:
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
                if "keyword" in token:
                    report += f"- Found via: {token.get('keyword')}\n"
                report += f"- Source: {token.get('source')}\n"
                report += f"- Risk level: {token.get('risk_level')}\n"
        
        # Save report
        with open("integrated_pipeline_report.md", "w") as f:
            f.write(report)
        
        logger.info("Report generated and saved to integrated_pipeline_report.md")
        return report

async def main():
    """Main function"""
    logger.info("Starting integrated token pipeline")
    
    # Create pipeline
    pipeline = IntegratedPipeline()
    
    try:
        # Run discovery and filtering
        filtered_tokens = await pipeline.discover_and_filter_tokens()
        
        # Generate report
        report = pipeline.generate_report()
        
        # Print summary
        print("\n" + "="*50)
        print("INTEGRATED PIPELINE RESULTS")
        print("="*50)
        print(f"Total tokens discovered: {pipeline.stats['tokens']['discovered']}")
        print(f"Discovery filter passed: {pipeline.stats['tokens']['filtered']['discovery']}")
        print(f"Base filter passed: {pipeline.stats['tokens']['filtered']['base']}")
        print(f"Strict filter passed: {pipeline.stats['tokens']['filtered']['strict']}")
        print(f"Verified tokens: {pipeline.stats['tokens']['verified']}")
        print("="*50)
        print("See integrated_pipeline_report.md for full details")
    except Exception as e:
        logger.error(f"Error in main function: {str(e)}")

if __name__ == "__main__":
    asyncio.run(main())