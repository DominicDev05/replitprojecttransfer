#!/usr/bin/env python3
"""
BirdEye Filtered Token Discovery System

A focused discovery system using BirdEye API with pre-filtering capabilities.
Only returns tokens that already meet all specified criteria.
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
logger = logging.getLogger("birdeye_discovery")

class BirdEyeFilteredDiscovery:
    """
    BirdEye-based token discovery system with pre-filtering.
    Only fetches tokens that already meet all criteria.
    """
    
    def __init__(self):
        """Initialize the BirdEye discovery system"""
        self.api_key = "45b3777320fe43f3b8def4c887d98efc"
        self.base_url = "https://public-api.birdeye.so/public"
        self.headers = {
            "X-API-KEY": self.api_key,
            "Accept": "application/json"
        }
        
        # Filter criteria - applied at API level
        self.filters = {
            "min_market_cap": 40000,
            "max_market_cap": 10000000,
            "min_volume_5m": 2000,
            "max_age_hours": 48
        }
        
        logger.info(f"BirdEye Discovery initialized with filters: {self.filters}")
    
    def get_timestamp_48h_ago(self) -> int:
        """Get timestamp for 48 hours ago"""
        return int((datetime.utcnow() - timedelta(hours=48)).timestamp())
    
    def search_filtered_tokens(self) -> List[Dict[str, Any]]:
        """
        Search for tokens using BirdEye API with all filters applied.
        
        Returns:
            List of tokens that meet all criteria
        """
        try:
            logger.info("🔍 Searching for pre-filtered tokens via BirdEye API...")
            
            # Build API request with filters
            url = f"{self.base_url}/tokenlist"
            
            params = {
                "sort_by": "v5mUSD",
                "sort_type": "desc",
                "offset": 0,
                "limit": 100,
                # Apply your exact filters
                "min_market_cap": self.filters["min_market_cap"],
                "max_market_cap": self.filters["max_market_cap"],
                "min_volume_5m": self.filters["min_volume_5m"],
                "listed_after": self.get_timestamp_48h_ago()  # Only tokens from last 48h
            }
            
            response = requests.get(url, headers=self.headers, params=params, timeout=30)
            
            if response.status_code != 200:
                logger.error(f"BirdEye API error {response.status_code}: {response.text}")
                return []
            
            data = response.json()
            
            if not data.get("success", False):
                logger.error(f"BirdEye API returned error: {data}")
                return []
            
            tokens = data.get("data", {}).get("tokens", [])
            logger.info(f"Successfully fetched {len(tokens)} pre-filtered tokens from BirdEye")
            
            return tokens
            
        except Exception as e:
            logger.error(f"Error fetching tokens from BirdEye API: {e}")
            return []
    
    def normalize_token_data(self, raw_tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Convert BirdEye API response to normalized format.
        
        Args:
            raw_tokens: Raw token data from BirdEye API
            
        Returns:
            List of normalized token data
        """
        normalized_tokens = []
        
        for token in raw_tokens:
            try:
                # Extract token information from BirdEye format
                normalized = {
                    "name": token.get("name", "Unknown"),
                    "symbol": token.get("symbol", "Unknown"),
                    "address": token.get("address", ""),
                    "market_cap": float(token.get("mc", 0)),
                    "volume_5min": float(token.get("v5mUSD", 0)),
                    "liquidity": float(token.get("liquidity", 0)),
                    "price": float(token.get("price", 0)),
                    "price_change_24h": float(token.get("price24hChangePercent", 0)),
                    "source": "BirdEye_Filtered"
                }
                
                # Calculate age if timestamp available
                if token.get("creationTime"):
                    try:
                        created_time = datetime.fromtimestamp(token["creationTime"])
                        age_hours = (datetime.utcnow() - created_time).total_seconds() / 3600
                        normalized["age_hours"] = age_hours
                    except:
                        normalized["age_hours"] = 0
                else:
                    normalized["age_hours"] = 0
                
                # Only add tokens with valid data
                if normalized["address"] and normalized["market_cap"] > 0:
                    normalized_tokens.append(normalized)
                
            except Exception as e:
                logger.warning(f"Error normalizing token data: {e}")
                continue
        
        logger.info(f"Normalized {len(normalized_tokens)} tokens with valid data")
        return normalized_tokens
    
    def discover_tokens(self) -> List[Dict[str, Any]]:
        """
        Main discovery method - returns only tokens meeting all criteria.
        
        Returns:
            List of tokens that passed all filters
        """
        logger.info("🎯 Starting BirdEye filtered token discovery...")
        
        # Get pre-filtered tokens from BirdEye
        raw_tokens = self.search_filtered_tokens()
        
        if not raw_tokens:
            logger.warning("No tokens returned from BirdEye API")
            return []
        
        # Normalize the data
        normalized_tokens = self.normalize_token_data(raw_tokens)
        
        # Log results
        if normalized_tokens:
            logger.info(f"✅ Found {len(normalized_tokens)} tokens meeting ALL criteria!")
            
            # Show top results
            for i, token in enumerate(normalized_tokens[:3]):
                logger.info(f"Token {i+1}: {token['name']} ({token['symbol']}) - "
                          f"Age: {token['age_hours']:.1f}h, "
                          f"Market Cap: ${token['market_cap']:,.0f}, "
                          f"5m Volume: ${token['volume_5min']:,.0f}")
        else:
            logger.warning("❌ No valid tokens found meeting criteria")
        
        return normalized_tokens
    
    def run_discovery_loop(self, interval_seconds: int = 60):
        """
        Run continuous discovery loop every 60 seconds.
        
        Args:
            interval_seconds: Seconds between discovery cycles
        """
        logger.info(f"🔁 Starting BirdEye discovery loop (every {interval_seconds}s)")
        
        cycle_count = 0
        while True:
            try:
                cycle_count += 1
                logger.info(f"🔍 Discovery cycle #{cycle_count} starting...")
                
                tokens = self.discover_tokens()
                
                if tokens:
                    logger.info(f"✅ Cycle #{cycle_count} complete: {len(tokens)} tokens found")
                    # Feed into your pipeline
                    self.process_tokens(tokens)
                else:
                    logger.info(f"❌ Cycle #{cycle_count} complete: no matching tokens")
                
            except Exception as e:
                logger.error(f"⚠️ Discovery cycle #{cycle_count} failed: {e}")
            
            logger.info(f"⏱️ Waiting {interval_seconds}s before next cycle...")
            time.sleep(interval_seconds)
    
    def process_tokens(self, tokens: List[Dict[str, Any]]):
        """
        Process discovered tokens through the pipeline.
        
        Args:
            tokens: List of discovered tokens
        """
        logger.info(f"🔄 Processing {len(tokens)} tokens through pipeline...")
        
        # TODO: Connect to your existing pipeline stages:
        # 1. Security Check (AlphaMemeAnalyzer, GoPlus)
        # 2. Social Check (TweetScout) 
        # 3. Decision Filter
        # 4. Signal Generation (Telegram)
        
        # For now, save the discovered tokens
        self.save_discovered_tokens(tokens)
    
    def save_discovered_tokens(self, tokens: List[Dict[str, Any]]):
        """Save discovered tokens to file."""
        try:
            filename = f"data/birdeye_filtered_tokens_{int(time.time())}.json"
            with open(filename, 'w') as f:
                json.dump(tokens, f, indent=2)
            logger.info(f"💾 Saved {len(tokens)} tokens to {filename}")
        except Exception as e:
            logger.error(f"Error saving tokens: {e}")


# Test function
async def test_birdeye_discovery():
    """Test the BirdEye filtered discovery system"""
    discovery = BirdEyeFilteredDiscovery()
    
    logger.info("Testing BirdEye filtered token discovery...")
    tokens = discovery.discover_tokens()
    
    if tokens:
        logger.info(f"✅ Test successful: Found {len(tokens)} pre-filtered tokens")
        
        # Show detailed results for first few tokens
        for i, token in enumerate(tokens[:5]):
            logger.info(f"\nToken {i+1}: {token['name']} ({token['symbol']})")
            logger.info(f"  Address: {token['address']}")
            logger.info(f"  Age: {token['age_hours']:.1f} hours")
            logger.info(f"  Market Cap: ${token['market_cap']:,.0f}")
            logger.info(f"  Liquidity: ${token['liquidity']:,.0f}")
            logger.info(f"  5min Volume: ${token['volume_5min']:,.0f}")
            logger.info(f"  Price: ${token['price']:.8f}")
    else:
        logger.warning("❌ Test failed: No tokens found")
    
    return len(tokens) > 0


if __name__ == "__main__":
    # Run test
    asyncio.run(test_birdeye_discovery())