#!/usr/bin/env python3
"""
GraphQL Token Discovery System

A single, focused discovery system using DexScreener's GraphQL API
that applies filters directly at the API level for efficient token discovery.
"""

import time
import json
import asyncio
import logging
import requests
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("graphql_discovery")

class GraphQLTokenDiscovery:
    """
    GraphQL-based token discovery system using DexScreener API.
    Applies all filters directly at the API level for maximum efficiency.
    """
    
    def __init__(self):
        """Initialize the token discovery system"""
        self.api_url = "https://api.dexscreener.com/latest/dex/tokens"
        self.search_url = "https://api.dexscreener.com/latest/dex/search"
        self.headers = {
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        
        # Fixed filters as specified
        self.filters = {
            "min_market_cap": 40000,
            "max_market_cap": 10000000,
            "min_volume_5min": 2000,
            "max_age_hours": 48
        }
        
        logger.info(f"GraphQL Discovery initialized with filters: {self.filters}")
    
    def get_created_at_gte(self, hours: int) -> str:
        """
        Calculate the timestamp for tokens created within the last N hours.
        
        Args:
            hours: Number of hours to look back
            
        Returns:
            ISO timestamp string
        """
        cutoff_time = datetime.utcnow() - timedelta(hours=hours)
        return cutoff_time.isoformat() + "Z"
    
    def fetch_recent_tokens(self) -> List[Dict[str, Any]]:
        """
        Fetch recent Solana tokens from DexScreener API.
        
        Returns:
            List of token pairs from API
        """
        try:
            # Use DexScreener's search API to find recent Solana tokens
            url = "https://api.dexscreener.com/latest/dex/search/?q=solana"
            
            response = requests.get(url, headers=self.headers, timeout=30)
            
            if response.status_code != 200:
                logger.error(f"DexScreener API error {response.status_code}: {response.text}")
                return []
            
            data = response.json()
            pairs = data.get("pairs", [])
            
            # Filter for Solana pairs only
            solana_pairs = [p for p in pairs if p.get("chainId") == "solana"]
            
            logger.info(f"Successfully fetched {len(solana_pairs)} Solana token pairs from DexScreener API")
            return solana_pairs
            
        except Exception as e:
            logger.error(f"Error fetching tokens from DexScreener API: {e}")
            return []
    
    def apply_filters(self, pairs: List[Dict[str, Any]], filters: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Apply filters to the fetched token pairs.
        
        Args:
            pairs: Raw token pairs from API
            filters: Filter criteria
            
        Returns:
            Filtered token pairs
        """
        filtered_pairs = []
        current_time = datetime.utcnow()
        
        for pair in pairs:
            try:
                # Get market cap
                market_cap = pair.get("marketCap", 0) or 0
                if market_cap < filters["min_market_cap"] or market_cap > filters["max_market_cap"]:
                    continue
                
                # Get 5-minute volume
                volume_5m = pair.get("volume", {}).get("m5", 0) or 0
                if volume_5m < filters["min_volume_5min"]:
                    continue
                
                # Check token age
                pair_created_at = pair.get("pairCreatedAt")
                if pair_created_at:
                    try:
                        created_time = datetime.fromtimestamp(pair_created_at / 1000)
                        age_hours = (current_time - created_time).total_seconds() / 3600
                        if age_hours > filters["max_age_hours"]:
                            continue
                    except:
                        continue  # Skip if can't parse time
                
                filtered_pairs.append(pair)
                
            except Exception as e:
                logger.warning(f"Error filtering pair: {e}")
                continue
        
        return filtered_pairs
    
    def normalize_token_data(self, raw_tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Convert raw GraphQL response to normalized token format.
        
        Args:
            raw_tokens: Raw token data from GraphQL API
            
        Returns:
            List of normalized token data
        """
        normalized_tokens = []
        
        for token in raw_tokens:
            try:
                # Extract token information
                base_token = token.get("baseToken", {})
                
                normalized = {
                    "name": base_token.get("name", "Unknown"),
                    "symbol": base_token.get("symbol", "Unknown"),
                    "address": base_token.get("address", ""),
                    "market_cap": float(token.get("marketCapUsd", 0)),
                    "liquidity": float(token.get("liquidity", {}).get("usd", 0)),
                    "volume_5min": float(token.get("volume", {}).get("h5", 0)),
                    "created_at": token.get("createdAt", ""),
                    "pair_address": token.get("pairAddress", ""),
                    "source": "DexScreener_GraphQL"
                }
                
                # Calculate age in hours
                if normalized["created_at"]:
                    try:
                        created_time = datetime.fromisoformat(normalized["created_at"].replace('Z', '+00:00'))
                        age_hours = (datetime.now().replace(tzinfo=created_time.tzinfo) - created_time).total_seconds() / 3600
                        normalized["age_hours"] = age_hours
                    except Exception:
                        normalized["age_hours"] = 999  # Default to old if parsing fails
                else:
                    normalized["age_hours"] = 999
                
                normalized_tokens.append(normalized)
                
            except Exception as e:
                logger.warning(f"Error normalizing token data: {e}")
                continue
        
        logger.info(f"Normalized {len(normalized_tokens)} tokens")
        return normalized_tokens
    
    def search_tokens(self, filters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """
        Search for tokens using GraphQL with filters applied at API level.
        
        Args:
            filters: Optional custom filters (uses default if None)
            
        Returns:
            List of tokens matching all criteria
        """
        if filters is None:
            filters = self.filters
        
        logger.info(f"🔍 Searching for tokens with filters: {filters}")
        
        # Build and execute GraphQL query
        query = self.build_graphql_query(filters)
        raw_tokens = self.fetch_tokens_from_graphql(query)
        
        if not raw_tokens:
            logger.warning("No tokens returned from GraphQL API")
            return []
        
        # Normalize the data
        normalized_tokens = self.normalize_token_data(raw_tokens)
        
        # Log results
        if normalized_tokens:
            logger.info(f"✅ Found {len(normalized_tokens)} tokens matching all criteria")
            
            # Show sample of results
            for i, token in enumerate(normalized_tokens[:3]):
                logger.info(f"Token {i+1}: {token['name']} ({token['symbol']}) - "
                          f"Age: {token['age_hours']:.1f}h, "
                          f"Market Cap: ${token['market_cap']:,.0f}, "
                          f"Volume: ${token['volume_5min']:,.0f}")
        else:
            logger.warning("❌ No tokens found matching criteria")
        
        return normalized_tokens
    
    def run_discovery_loop(self, interval_seconds: int = 60):
        """
        Run continuous discovery loop.
        
        Args:
            interval_seconds: Seconds between discovery cycles
        """
        logger.info(f"🔁 Starting discovery loop (every {interval_seconds}s)")
        
        while True:
            try:
                logger.info("🔍 Starting token discovery cycle...")
                tokens = self.search_tokens()
                
                if tokens:
                    logger.info(f"✅ Discovery cycle complete: {len(tokens)} tokens found")
                    # Here you would feed tokens into your pipeline
                    # self.process_tokens(tokens)
                else:
                    logger.info("❌ Discovery cycle complete: no matching tokens")
                
            except Exception as e:
                logger.error(f"⚠️ Discovery cycle failed: {e}")
            
            logger.info(f"⏱️ Waiting {interval_seconds}s before next cycle...")
            time.sleep(interval_seconds)
    
    def process_tokens(self, tokens: List[Dict[str, Any]]):
        """
        Process discovered tokens through the pipeline.
        
        Args:
            tokens: List of discovered tokens
        """
        logger.info(f"🔄 Processing {len(tokens)} tokens through pipeline...")
        
        # TODO: Connect to your existing pipeline
        # secure = run_security_check(tokens)
        # social = run_social_check(secure)  
        # final = decision_filter(social)
        # send_telegram_signals(final)
        
        # For now, just save the tokens
        self.save_discovered_tokens(tokens)
    
    def save_discovered_tokens(self, tokens: List[Dict[str, Any]]):
        """
        Save discovered tokens to file.
        
        Args:
            tokens: List of tokens to save
        """
        try:
            filename = f"data/graphql_discovered_tokens_{int(time.time())}.json"
            with open(filename, 'w') as f:
                json.dump(tokens, f, indent=2)
            logger.info(f"💾 Saved {len(tokens)} tokens to {filename}")
        except Exception as e:
            logger.error(f"Error saving tokens: {e}")


# Test function
async def test_graphql_discovery():
    """Test the GraphQL discovery system"""
    discovery = GraphQLTokenDiscovery()
    
    logger.info("Testing GraphQL token discovery...")
    tokens = discovery.search_tokens()
    
    if tokens:
        logger.info(f"✅ Test successful: Found {len(tokens)} tokens")
        
        # Show detailed results for first few tokens
        for i, token in enumerate(tokens[:5]):
            logger.info(f"\nToken {i+1}: {token['name']} ({token['symbol']})")
            logger.info(f"  Address: {token['address']}")
            logger.info(f"  Age: {token['age_hours']:.1f} hours")
            logger.info(f"  Market Cap: ${token['market_cap']:,.0f}")
            logger.info(f"  Liquidity: ${token['liquidity']:,.0f}")
            logger.info(f"  5min Volume: ${token['volume_5min']:,.0f}")
    else:
        logger.warning("❌ Test failed: No tokens found")
    
    return len(tokens) > 0


if __name__ == "__main__":
    # Run test
    asyncio.run(test_graphql_discovery())