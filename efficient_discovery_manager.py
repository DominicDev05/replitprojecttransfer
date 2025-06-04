#!/usr/bin/env python3
"""
Efficient Discovery Manager

This module implements a more efficient discovery approach that addresses
the Solana Tracker API volume filtering issue by:

1. Using batch requests with smaller limits
2. Implementing intelligent caching
3. Early termination when no volume tokens found
4. Alternative API endpoint exploration
"""

import os
import json
import time
import requests
import logging
from typing import Dict, List, Any, Optional
from datetime import datetime

logger = logging.getLogger("efficient_discovery")

class EfficientDiscoveryManager:
    """
    Efficient discovery manager that works around API filtering limitations
    """
    
    def __init__(self, api_key: str = None):
        self.api_key = api_key or os.getenv("SOLANA_TRACKER_API_KEY")
        self.base_url = "https://data.solanatracker.io"
        self.headers = {
            "x-api-key": self.api_key,
            "Accept": "application/json"
        }
        
        # Efficient discovery settings
        self.batch_size = 20  # Small batches to reduce waste
        self.max_batches = 3  # Limit total requests per cycle
        self.volume_threshold = 15000  # $15K minimum 1h volume
        
        # Cache for failed attempts
        self.last_successful_discovery = 0
        self.consecutive_failures = 0
        
    def get_timestamp_ranges(self):
        """Get timestamp ranges for age filtering"""
        current_time = int(time.time() * 1000)
        return {
            "min_age": current_time - (48 * 3600 * 1000),  # 48h ago
            "max_age": current_time - (60 * 60 * 1000)      # 60min ago
        }
    
    def make_efficient_request(self, offset: int = 0) -> List[Dict[str, Any]]:
        """
        Make an efficient API request with reduced batch size
        """
        timestamps = self.get_timestamp_ranges()
        
        params = {
            "minMarketCap": 8000,
            "maxMarketCap": 75000,
            "minLiquidity": 15000,
            "minCreatedAt": timestamps["min_age"],
            "maxCreatedAt": timestamps["max_age"],
            "limit": self.batch_size,
            "offset": offset
        }
        
        try:
            response = requests.get(
                f"{self.base_url}/search",
                headers=self.headers,
                params=params,
                timeout=15
            )
            
            if response.status_code == 200:
                data = response.json()
                return data.get("data", [])
            else:
                logger.warning(f"API request failed: HTTP {response.status_code}")
                return []
                
        except Exception as e:
            logger.error(f"Request error: {e}")
            return []
    
    def filter_volume_tokens(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Efficiently filter tokens by volume with early termination
        """
        valid_tokens = []
        
        for token in tokens:
            # Extract volume data
            volume_1h = float(token.get("volume1h", 0) or token.get("volumeUsd1h", 0) or 0)
            
            if volume_1h >= self.volume_threshold:
                # Normalize token data
                normalized = {
                    "name": token.get("name", "Unknown"),
                    "symbol": token.get("symbol", "Unknown"),
                    "address": token.get("mint", ""),
                    "market_cap": float(token.get("marketCapUsd", 0)),
                    "liquidity": float(token.get("liquidityUsd", 0)),
                    "volume_1h": volume_1h,
                    "volume_avg": float(token.get("volume24h", 0)) / 24 if token.get("volume24h") else 0,
                    "created_at": token.get("createdAt", 0),
                    "source": "SolanaTracker_Efficient"
                }
                
                valid_tokens.append(normalized)
                logger.info(f"✅ Found valid token: {normalized['name']} - ${volume_1h:,.0f} 1h volume")
        
        return valid_tokens
    
    def discover_efficiently(self) -> List[Dict[str, Any]]:
        """
        Main efficient discovery method with early termination
        """
        logger.info("🎯 Starting efficient discovery with volume pre-filtering...")
        
        all_valid_tokens = []
        found_any_volume = False
        
        # Try multiple small batches with early termination
        for batch_num in range(self.max_batches):
            offset = batch_num * self.batch_size
            
            logger.info(f"📦 Fetching batch {batch_num + 1}/{self.max_batches} (offset: {offset})")
            
            # Get batch of tokens
            batch_tokens = self.make_efficient_request(offset)
            
            if not batch_tokens:
                logger.warning(f"No tokens in batch {batch_num + 1}, stopping")
                break
            
            # Filter for volume
            valid_tokens = self.filter_volume_tokens(batch_tokens)
            
            if valid_tokens:
                all_valid_tokens.extend(valid_tokens)
                found_any_volume = True
                logger.info(f"🎉 Batch {batch_num + 1} yielded {len(valid_tokens)} valid tokens")
            else:
                logger.info(f"❌ Batch {batch_num + 1} had no tokens with sufficient volume")
            
            # Early termination logic
            if found_any_volume and len(all_valid_tokens) >= 5:
                logger.info("✅ Found sufficient tokens, terminating early")
                break
            
            # Rate limiting between batches
            time.sleep(1)
        
        # Update success tracking
        if all_valid_tokens:
            self.last_successful_discovery = time.time()
            self.consecutive_failures = 0
            logger.info(f"🎯 Efficient discovery complete: {len(all_valid_tokens)} tokens found")
        else:
            self.consecutive_failures += 1
            logger.info(f"❌ No valid tokens found (failure #{self.consecutive_failures})")
        
        return all_valid_tokens
    
    def should_adjust_strategy(self) -> bool:
        """
        Determine if discovery strategy should be adjusted based on recent performance
        """
        return self.consecutive_failures >= 10  # Adjust after 10 consecutive failures
    
    def get_discovery_stats(self) -> Dict[str, Any]:
        """
        Get discovery performance statistics
        """
        return {
            "last_successful_discovery": self.last_successful_discovery,
            "consecutive_failures": self.consecutive_failures,
            "batch_size": self.batch_size,
            "volume_threshold": self.volume_threshold,
            "should_adjust": self.should_adjust_strategy()
        }

def test_efficient_discovery():
    """Test the efficient discovery manager"""
    manager = EfficientDiscoveryManager()
    
    print("Testing efficient discovery approach:")
    print("=" * 50)
    
    start_time = time.time()
    tokens = manager.discover_efficiently()
    duration = time.time() - start_time
    
    print(f"Discovery completed in {duration:.2f} seconds")
    print(f"Found {len(tokens)} tokens with sufficient volume")
    
    stats = manager.get_discovery_stats()
    print(f"Performance stats: {stats}")
    
    return tokens

if __name__ == "__main__":
    test_efficient_discovery()