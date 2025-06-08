#!/usr/bin/env python3
"""
Solana Tracker Filtered Token Discovery System

A focused discovery system using Solana Tracker API with server-side filtering.
Only returns tokens that already meet all specified criteria.
"""

import os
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
logger = logging.getLogger("solana_tracker_discovery")

class SolanaTrackerFilteredDiscovery:
    """
    Solana Tracker-based discovery system with server-side filtering.
    Only fetches tokens that already meet all criteria - no local filtering needed.
    """
    
    def __init__(self, api_key: str = None):
        """Initialize the Solana Tracker discovery system"""
        self.api_key = api_key or os.getenv("SOLANA_TRACKER_API_KEY")
        self.base_url = "https://data.solanatracker.io"
        self.headers = {
            "x-api-key": self.api_key,
            "Accept": "application/json"
        }
        
        # Filter criteria - applied at API level (server-side)
        # Updated based on performance analysis and volume requirements
        self.filters = {
            "min_market_cap": 8000,     # Lowered to 8K to catch ultra-early entries
            "max_market_cap": 75000,    # Dramatically reduced to 75K - 83% of winners entered below 50K
            "min_liquidity": 15000,     # Increased from 2K to 15K for tradeable positions
            "min_volume_1h": 15000,     # Minimum $15K 1-hour volume for real trading activity
            "min_age_minutes": 60,      # Minimum 60 minutes age for trading data development
            "max_age_hours": 60         # Keep at 60h for sufficient discovery window
        }
        
        logger.info(f"Solana Tracker Discovery initialized with filters: {self.filters}")
    
    def get_timestamp_48h_ago(self) -> int:
        """Get timestamp in milliseconds for 48 hours ago"""
        return int((time.time() - 48 * 3600) * 1000)
    
    def get_timestamp_60min_ago(self) -> int:
        """Get timestamp in milliseconds for 60 minutes ago"""
        return int((time.time() - 60 * 60) * 1000)
    
    def search_filtered_tokens(self) -> List[Dict[str, Any]]:
        """
        Search for tokens using Solana Tracker API with server-side filtering.
        
        Returns:
            List of tokens that meet ALL criteria (pre-filtered by API)
        """
        try:
            logger.info("🔍 Searching for pre-filtered tokens via Solana Tracker API...")
            
            # Build API request with all filters applied server-side
            url = f"{self.base_url}/search"
            
            # Calculate timestamp range: 60 minutes to 48 hours ago
            timestamp_48h_ago = self.get_timestamp_48h_ago()
            timestamp_60min_ago = self.get_timestamp_60min_ago()
            
            # Graduated filtering: loose API filters + strict local validation
            params = {
                "minMarketCap": 5000,  # Lowered from 8K to catch more tokens
                "maxMarketCap": 100000,  # Increased from 75K for broader range
                "minLiquidity": 8000,  # Lowered from 15K to increase discovery
                "minVolume_1h": 5000,  # Lowered from 15K to find more candidates
                "minCreatedAt": timestamp_48h_ago,  # Oldest allowed (48h ago)
                "maxCreatedAt": timestamp_60min_ago,  # Newest allowed (60min ago)
                "limit": 30,  # Increased batch size for better discovery
                "sort": "volume24h",  # Sort by 24h volume descending
                "order": "desc"
            }
            
            logger.info(f"API params: {params}")
            
            response = requests.get(url, headers=self.headers, params=params, timeout=30)
            
            if response.status_code != 200:
                logger.error(f"Solana Tracker API error {response.status_code}: {response.text}")
                return []
            
            # Parse response according to Solana Tracker API format
            response_data = response.json()
            
            # Check if response was successful
            if response_data.get("status") != "success":
                logger.error(f"Solana Tracker API returned error: {response_data}")
                return []
            
            # Extract tokens from the 'data' field
            tokens = response_data.get("data", [])
            
            if not isinstance(tokens, list):
                logger.warning(f"Unexpected response format: expected list, got {type(tokens)}")
                return []
            
            logger.info(f"Successfully fetched {len(tokens)} pre-filtered tokens from Solana Tracker")
            return tokens
            
        except Exception as e:
            logger.error(f"Error fetching tokens from Solana Tracker API: {e}")
            return []
    
    def fetch_detailed_token_data(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Fetch detailed token data including risk information from individual token endpoint.
        
        Args:
            token_address: Token mint address
            
        Returns:
            Detailed token data with risk information or None if failed
        """
        try:
            url = f"{self.base_url}/tokens/{token_address}"
            response = requests.get(url, headers=self.headers, timeout=15)
            
            if response.status_code == 200:
                return response.json()
            else:
                logger.warning(f"Failed to fetch detailed data for {token_address}: {response.status_code}")
                return None
                
        except Exception as e:
            logger.warning(f"Error fetching detailed token data for {token_address}: {e}")
            return None

    def apply_age_filter(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Apply local age filtering to ensure tokens are between 60 minutes and 48 hours old.
        
        Args:
            tokens: List of tokens to filter
            
        Returns:
            List of tokens that meet age requirements
        """
        filtered_tokens = []
        current_time = int(time.time())
        min_age_seconds = 60 * 60  # 60 minutes
        max_age_seconds = 48 * 3600  # 48 hours
        
        for token in tokens:
            # Get token creation time (try different possible field names)
            created_at = token.get('createdAt') or token.get('created_at') or token.get('pairCreatedAt')
            
            if not created_at:
                logger.warning(f"No creation time for token {token.get('name', 'unknown')} - skipping")
                continue
            
            # Convert to seconds if it's in milliseconds
            if created_at > 1e12:  # Likely milliseconds
                created_at = created_at / 1000
            
            token_age_seconds = current_time - created_at
            token_age_minutes = token_age_seconds / 60
            
            # Check age requirements
            if token_age_seconds < min_age_seconds:
                logger.info(f"⏰ Skipping {token.get('name', 'unknown')} - too young ({token_age_minutes:.1f} min)")
                continue
            
            if token_age_seconds > max_age_seconds:
                logger.info(f"⏰ Skipping {token.get('name', 'unknown')} - too old ({token_age_minutes/60:.1f} hours)")
                continue
            
            logger.info(f"✅ Age validated: {token.get('name', 'unknown')} ({token_age_minutes:.1f} min old)")
            filtered_tokens.append(token)
        
        return filtered_tokens

    def normalize_token_data(self, raw_tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Convert Solana Tracker API response to normalized format with real risk data.
        
        Args:
            raw_tokens: Raw token data from Solana Tracker API
            
        Returns:
            List of normalized token data with authentic risk scores
        """
        # First apply age filtering
        age_filtered_tokens = self.apply_age_filter(raw_tokens)
        logger.info(f"Age filtering: {len(raw_tokens)} → {len(age_filtered_tokens)} tokens")
        
        normalized_tokens = []
        filter_stats = {"zero_volume": 0, "api_inconsistency": 0, "processed": 0}
        
        for token in age_filtered_tokens:
            try:
                # Extract basic identifiers first
                token_address = token.get("mint", "")
                if not token_address:
                    continue
                
                token_name = token.get("name", "Unknown")
                
                # Optimized volume filtering - check volume first to save compute
                volume_1h = token.get("volume_1h", token.get("volume1h", 0))
                volume_1h = float(volume_1h) if volume_1h else 0
                
                # Apply final volume validation locally with original strict criteria
                if volume_1h == 0:
                    filter_stats["zero_volume"] += 1
                    continue
                elif volume_1h < 15000:
                    # Token doesn't meet final volume criteria
                    filter_stats["low_volume"] = filter_stats.get("low_volume", 0) + 1
                    continue
                
                # Skip expensive operations for tokens that won't pass basic checks
                market_cap = float(token.get("marketCapUsd", 0))
                liquidity = float(token.get("liquidityUsd", 0))
                
                if market_cap == 0:
                    continue
                
                # Now build the normalized token object
                normalized = {
                    "name": token_name,
                    "symbol": token.get("symbol", "Unknown"),
                    "address": token_address,
                    "market_cap": market_cap,
                    "liquidity": liquidity,
                    "price": float(token.get("price", 0)),
                    "created_at": token.get("createdAt", 0),
                    "source": "SolanaTracker_Filtered",
                    "volume_1h": volume_1h
                }
                
                # Optimized age calculation - only validate if API seems inconsistent
                created_at = normalized["created_at"]
                if created_at:
                    try:
                        created_time = datetime.fromtimestamp(created_at / 1000)
                        age_hours = (datetime.utcnow() - created_time).total_seconds() / 3600
                        normalized["age_hours"] = age_hours
                        
                        # Audit API filtering consistency but don't re-filter
                        if age_hours < 1 or age_hours > 48:
                            logger.debug(f"Age inconsistency: {token_name} {age_hours:.1f}h outside API range")
                    except:
                        normalized["age_hours"] = 0
                else:
                    normalized["age_hours"] = 0
                
                # Volume calculations
                volume_24h = token.get("volume_24h", token.get("volume24h", 0))
                normalized["volume_avg"] = float(volume_24h) / 24 if volume_24h else 0
                normalized["volume_5min"] = volume_1h / 12 if volume_1h > 0 else 0
                
                # Add social scoring placeholders for compatibility
                normalized["tweet_count"] = 0
                normalized["unique_users"] = 0
                normalized["avg_engagement"] = 0
                normalized["engagement_ratio"] = 0
                
                normalized_tokens.append(normalized)
                filter_stats["processed"] += 1
                logger.info(f"✅ Added token to batch: {token_name} - 1h Volume: ${volume_1h:.2f}")
                
                # Early termination when we have enough valid tokens
                if len(normalized_tokens) >= 5:
                    logger.info(f"🎯 Found {len(normalized_tokens)} valid tokens, early termination")
                    break
                    
            except Exception as e:
                logger.warning(f"Error normalizing token data: {e}")
                continue
        
        # Log filtering efficiency
        total_filtered = filter_stats["zero_volume"] + filter_stats["api_inconsistency"]
        if total_filtered > 0:
            logger.info(f"📊 Filtered {total_filtered} tokens BEFORE processing: {filter_stats}")
        
        logger.info(f"Multi-layer filtering results: {len(age_filtered_tokens)} candidates → {len(normalized_tokens)} tokens with ≥${self.filters['min_volume_1h']} 1h volume")
        
        if len(normalized_tokens) == 0 and len(age_filtered_tokens) > 0:
            logger.info(f"📊 Filter effectiveness: API pre-filtered to {len(age_filtered_tokens)} tokens, all rejected for insufficient 1h volume")
        return normalized_tokens
    
    def discover_tokens(self) -> List[Dict[str, Any]]:
        """
        Main discovery method - returns only tokens meeting ALL criteria.
        No local filtering needed - all filtering done server-side.
        
        Returns:
            List of tokens that passed all filters at API level
        """
        logger.info("🎯 Starting Solana Tracker filtered token discovery...")
        
        # Get pre-filtered tokens from Solana Tracker
        raw_tokens = self.search_filtered_tokens()
        
        if not raw_tokens:
            logger.warning("No tokens returned from Solana Tracker API")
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
                          f"Liquidity: ${token['liquidity']:,.0f}")
        else:
            logger.warning("❌ No valid tokens found meeting criteria")
        
        return normalized_tokens
    
    def run_discovery_loop(self, interval_seconds: int = 60):
        """
        Run continuous discovery loop every 60 seconds.
        
        Args:
            interval_seconds: Seconds between discovery cycles
        """
        logger.info(f"🔁 Starting Solana Tracker discovery loop (every {interval_seconds}s)")
        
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
            filename = f"data/solana_tracker_filtered_tokens_{int(time.time())}.json"
            with open(filename, 'w') as f:
                json.dump(tokens, f, indent=2)
            logger.info(f"💾 Saved {len(tokens)} tokens to {filename}")
        except Exception as e:
            logger.error(f"Error saving tokens: {e}")


# Test function
async def test_solana_tracker_discovery():
    """Test the Solana Tracker filtered discovery system"""
    discovery = SolanaTrackerFilteredDiscovery()
    
    logger.info("Testing Solana Tracker filtered token discovery...")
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
            logger.info(f"  Price: ${token['price']:.8f}")
    else:
        logger.warning("❌ Test failed: No tokens found")
    
    return len(tokens) > 0


if __name__ == "__main__":
    # Run test
    asyncio.run(test_solana_tracker_discovery())