#!/usr/bin/env python3
"""
Moralis Token Discovery System

A focused discovery system using Moralis API with pre-filtering capabilities.
Applies all filters at the API level for maximum efficiency.
"""

import time
import json
import asyncio
import logging
import requests
from datetime import datetime
from typing import Dict, List, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("moralis_discovery")

class MoralisTokenDiscovery:
    """
    Moralis-based token discovery system with pre-filtering.
    Applies all filters directly at the API level for maximum efficiency.
    """
    
    def __init__(self, api_key: str):
        """Initialize the Moralis discovery system"""
        self.api_key = api_key
        self.api_url = "https://deep-index.moralis.io/api/v2.2/discovery/tokens"
        self.headers = {
            "X-API-Key": self.api_key,
            "Content-Type": "application/json"
        }
        
        # Fixed filters as specified - applied at API level
        self.filter_payload = {
            "chain": "solana",
            "filters": [
                {
                    "metric": "marketCap",
                    "gt": "40000",
                    "lt": "10000000"
                },
                {
                    "metric": "tokenAge",
                    "lt": "48"
                },
                {
                    "metric": "volumeUsd",
                    "timeFrame": "tenMinutes",
                    "gt": "2000"
                }
            ],
            "sortBy": {
                "metric": "volumeUsd",
                "timeFrame": "tenMinutes",
                "type": "DESC"
            },
            "limit": 100
        }
        
        logger.info(f"Moralis Discovery initialized with filters: Market Cap: $40k-$10M, Age: <48h, Volume: >$2k")
    
    def fetch_tokens_from_moralis(self) -> List[Dict[str, Any]]:
        """
        Fetch filtered tokens from Moralis API.
        
        Returns:
            List of filtered tokens from API
        """
        try:
            logger.info("🛰️ Fetching tokens from Moralis API with pre-applied filters...")
            
            response = requests.post(
                self.api_url,
                json=self.filter_payload,
                headers=self.headers,
                timeout=30
            )
            
            if response.status_code != 200:
                logger.error(f"Moralis API error {response.status_code}: {response.text}")
                return []
            
            data = response.json()
            results = data.get("result", [])
            
            logger.info(f"Successfully fetched {len(results)} pre-filtered tokens from Moralis API")
            return results
            
        except Exception as e:
            logger.error(f"Error fetching tokens from Moralis API: {e}")
            return []
    
    def normalize_tokens(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Convert Moralis API response to normalized token format.
        
        Args:
            results: Raw token data from Moralis API
            
        Returns:
            List of normalized token data
        """
        normalized_tokens = []
        
        for token in results:
            try:
                normalized = {
                    "symbol": token.get("symbol", "Unknown"),
                    "name": token.get("name", "Unknown"),
                    "address": token.get("address", ""),
                    "market_cap": float(token.get("marketCapUsd", 0)),
                    "volume_5min": float(token.get("volumeUsd", {}).get("fiveMinutes", 0)),
                    "age_hours": float(token.get("tokenAge", 999)),
                    "liquidity": float(token.get("liquidityUsd", 0)),
                    "source": "Moralis_Filtered"
                }
                
                # Only add tokens with valid data
                if normalized["address"] and normalized["market_cap"] > 0:
                    normalized_tokens.append(normalized)
                
            except Exception as e:
                logger.warning(f"Error normalizing token data: {e}")
                continue
        
        logger.info(f"Normalized {len(normalized_tokens)} tokens with valid data")
        return normalized_tokens
    
    def search_tokens(self) -> List[Dict[str, Any]]:
        """
        Search for tokens using Moralis with pre-applied filters.
        
        Returns:
            List of tokens matching all criteria
        """
        logger.info("🔍 Starting Moralis token discovery with pre-applied filters...")
        
        # Fetch pre-filtered tokens from Moralis
        raw_tokens = self.fetch_tokens_from_moralis()
        
        if not raw_tokens:
            logger.warning("No tokens returned from Moralis API")
            return []
        
        # Normalize the data
        normalized_tokens = self.normalize_tokens(raw_tokens)
        
        # Log results
        if normalized_tokens:
            logger.info(f"✅ Found {len(normalized_tokens)} tokens matching all criteria")
            
            # Show sample of results
            for i, token in enumerate(normalized_tokens[:3]):
                logger.info(f"Token {i+1}: {token['name']} ({token['symbol']}) - "
                          f"Age: {token['age_hours']:.1f}h, "
                          f"Market Cap: ${token['market_cap']:,.0f}, "
                          f"5min Volume: ${token['volume_5min']:,.0f}")
        else:
            logger.warning("❌ No valid tokens found matching criteria")
        
        return normalized_tokens
    
    def run_discovery_loop(self, interval_seconds: int = 60):
        """
        Run continuous discovery loop.
        
        Args:
            interval_seconds: Seconds between discovery cycles
        """
        logger.info(f"🔁 Starting Moralis discovery loop (every {interval_seconds}s)")
        
        while True:
            try:
                logger.info("🔍 Starting token discovery cycle...")
                tokens = self.search_tokens()
                
                if tokens:
                    logger.info(f"✅ Discovery cycle complete: {len(tokens)} tokens found")
                    # Feed tokens into pipeline
                    self.process_tokens(tokens)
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
        
        # TODO: Connect to your existing pipeline stages
        # Stage 1: Security Check (GoPlus, AlphaMemeAnalyzer)
        # secure_tokens = run_security_check(tokens)
        
        # Stage 2: Social Check (TweetScout)
        # social_tokens = run_social_check(secure_tokens)
        
        # Stage 3: Decision Filter
        # final_tokens = decision_filter(social_tokens)
        
        # Stage 4: Signal Generation (Telegram)
        # send_telegram_signals(final_tokens)
        
        # For now, just save the tokens
        self.save_discovered_tokens(tokens)
    
    def save_discovered_tokens(self, tokens: List[Dict[str, Any]]):
        """
        Save discovered tokens to file.
        
        Args:
            tokens: List of tokens to save
        """
        try:
            filename = f"data/moralis_discovered_tokens_{int(time.time())}.json"
            with open(filename, 'w') as f:
                json.dump(tokens, f, indent=2)
            logger.info(f"💾 Saved {len(tokens)} tokens to {filename}")
        except Exception as e:
            logger.error(f"Error saving tokens: {e}")


# Test function
async def test_moralis_discovery():
    """Test the Moralis discovery system"""
    # Use your provided API key
    api_key = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJub25jZSI6ImUwMDgzOWYzLWEyNDAtNDZkNS05NmI2LTEyMzQ5YjEzNTFhYyIsIm9yZ0lkIjoiNDQ4NzUxIiwidXNlcklkIjoiNDYxNzE2IiwidHlwZUlkIjoiNmZkMjg2MjctNWU5Ny00MGI3LTg3NTctMzAwOWI4MjVhMDhhIiwidHlwZSI6IlBST0pFQ1QiLCJpYXQiOjE3NDgwMDQzNTUsImV4cCI6NDkwMzc2NDM1NX0.o9vUpCxPUUtOg-wlvDOGtPD108R1fSdGohqQnjTqHSA"
    
    discovery = MoralisTokenDiscovery(api_key)
    
    logger.info("Testing Moralis token discovery...")
    tokens = discovery.search_tokens()
    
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
    else:
        logger.warning("❌ Test failed: No tokens found")
    
    return len(tokens) > 0


if __name__ == "__main__":
    # Run test
    asyncio.run(test_moralis_discovery())