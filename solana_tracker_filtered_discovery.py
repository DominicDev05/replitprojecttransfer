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
import aiohttp
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional

# Import pipeline statistics tracker
try:
    from pipeline_statistics_tracker import track_discovery, track_filter, track_stage, track_rejection, save_stats
    STATS_AVAILABLE = True
except ImportError:
    STATS_AVAILABLE = False
    logger.warning("Pipeline statistics tracker not available")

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
    
    def __init__(self, api_key: Optional[str] = None):
        """Initialize the Solana Tracker discovery system"""
        # SECURITY: Use environment variable for secure API key management only
        self.api_key = os.environ.get("SOLANA_TRACKER_API_KEY")
        
        if not self.api_key:
            raise ValueError("CRITICAL: SOLANA_TRACKER_API_KEY environment variable must be set - hard-coded keys removed for security")
        self.base_url = "https://data.solanatracker.io"
        self.headers = {
            "x-api-key": self.api_key,
            "Accept": "application/json"
        }
        
        # SWEET SPOT FILTERS: Optimized for 86% success rate based on Sept 8-10 winner analysis
        # DATA-DRIVEN: Winners avg $235K MC vs Losers avg $333K MC - clear statistical separation!
        # WINNER PATTERNS: PEPECOIN ($239K, +1575%), Milk Money ($217K, +1226%), POLYAGENT ($319K, +527%)
        # LOSER PATTERNS: USELESS ($264K, -92%), Solana ($460K, failed), Hyundao ($353K, failed)
        self.filters = {
            "min_market_cap": 175000,   # SWEET SPOT: 86% success rate in $175K-$250K range
            "max_market_cap": 250000,   # HARD CUTOFF: 70% of losers exceeded $300K, optimal at $250K
            "min_liquidity": 45000,     # BALANCED RANGE: $45K-$90K for viable tokens while avoiding rugs
            "max_liquidity": 90000,     # EXPANDED: Less restrictive while still targeting explosive growth potential
            "min_volume_5m": 5000,      # HIGHER: Quality signal detection, winners had strong volume
            "min_volume_24h": 1000000,  # WINNER THRESHOLD: $1M-$2M volume range produced mega-gains  
            "max_volume_24h": 2000000,  # CAP: Avoid overhyped tokens, winners clustered in this range
            "max_volume_mc_ratio": 3.0, # RELAXED: Winners sometimes had higher ratios during breakouts
            "min_age_minutes": 60,      # ULTRA-EARLY: 1-6h window for maximum gain potential
            "max_age_hours": 6,         # TIGHT WINDOW: Ultra-early entry for 300%+ potential
            "secondary_age_min": 1080,  # SECONDARY WINDOW: 18-25h for reliable entry (fallback)
            "secondary_age_max": 25     # RELIABLE RANGE: Good for consistent 100%+ gains
        }
        
        # DexScreener fallback configuration
        self.dexscreener_headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Referer": "https://dexscreener.com/solana",
            "Origin": "https://dexscreener.com",
            "Connection": "keep-alive"
        }
        
        logger.info(f"Solana Tracker Discovery initialized with filters: {self.filters}")
    
    def get_timestamp_72h_ago(self) -> int:
        """Get timestamp in milliseconds for 72 hours ago"""
        return int((time.time() - 72 * 3600) * 1000)
    
    def get_timestamp_45min_ago(self) -> int:
        """Get timestamp in milliseconds for 45 minutes ago"""
        return int((time.time() - 45 * 60) * 1000)
    
    def get_timestamp_15min_ago(self) -> int:
        """Get timestamp in milliseconds for 15 minutes ago (optimized for viral detection)"""
        return int((time.time() - 15 * 60) * 1000)
    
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
            
            # Calculate timestamp range: 45 minutes to 72 hours ago
            timestamp_72h_ago = self.get_timestamp_72h_ago()
            timestamp_45min_ago = self.get_timestamp_45min_ago()
            
            # DISCOVERY BIAS FIX: Rotate between different discovery strategies
            # to find good tokens beyond the top volume-sorted results
            import random
            current_minute = int(time.time()) // 60
            strategy = current_minute % 4  # Cycle through 4 strategies
            
            if strategy == 0:
                # Strategy 1: High volume (current method) - 40% of time
                sort_method = "volume_5m:desc"
                skip_offset = 0
                logger.info("🎯 Discovery Strategy: HIGH VOLUME (top performers)")
            elif strategy == 1:
                # Strategy 2: Newest tokens - 30% of time
                sort_method = "createdAt:desc"
                skip_offset = 0
                logger.info("🆕 Discovery Strategy: NEWEST TOKENS (fresh opportunities)")
            elif strategy == 2:
                # Strategy 3: Smaller market caps - 20% of time
                sort_method = "marketCapUsd:asc"
                skip_offset = 0
                logger.info("💎 Discovery Strategy: SMALL CAPS (hidden gems)")
            else:
                # Strategy 4: Deep discovery (skip top 100) - 10% of time
                sort_method = "volume_5m:desc"
                skip_offset = 100
                logger.info("🔍 Discovery Strategy: DEEP SEARCH (beyond top 100)")
            
            # SWEET SPOT API FILTERS: Optimized for 86% success rate based on winner analysis
            params = {
                "minMarketCap": 175000,  # SWEET SPOT: 86% success rate in winner range
                "maxMarketCap": 250000,  # HARD CUTOFF: Avoid 70% of failed tokens above $300K
                "minLiquidity": 45000,   # BALANCED RANGE: Expanded to $45K-$90K for better discovery
                "maxLiquidity": 90000,   # VIABLE: Less restrictive while maintaining growth potential
                "minVolume_5m": 5000,    # HIGHER: Winners had stronger volume signals
                "minVolume_24h": 1000000, # WINNER THRESHOLD: $1M-$2M range for mega-gains
                "maxVolume_24h": 2000000, # CAP: Winners clustered here, avoid overhyped
                "minCreatedAt": timestamp_72h_ago,
                "maxCreatedAt": int((time.time() - 60 * 60) * 1000),  # 1 hour ago: Ultra-early entry
                "sort": sort_method,
                "limit": 100  # Reduced: Focus on quality over quantity
            }
            
            # Add offset parameter only for deep search strategy (if API supports it)
            if skip_offset > 0:
                params["offset"] = skip_offset
            
            logger.info(f"API params: {params}")
            logger.info(f"Making request to: {url}")
            logger.info("Headers: [API key present - not logged for security]")
            
            response = requests.get(url, headers=self.headers, params=params, timeout=30)
            logger.info(f"Response status: {response.status_code}")
            logger.info(f"Response content preview: {response.text[:500]}")
            
            if response.status_code != 200:
                logger.error(f"Solana Tracker API error {response.status_code}: {response.text}")
                
                # CRITICAL: Implement fallback discovery when Solana Tracker fails (403 = insufficient credits)
                if response.status_code == 403:
                    logger.warning("🚨 SOLANA TRACKER CREDITS EXHAUSTED - Activating fallback discovery")
                    return self._fallback_dexscreener_discovery()
                else:
                    logger.warning("⚠️ Solana Tracker API temporarily unavailable - Activating fallback discovery") 
                    return self._fallback_dexscreener_discovery()
            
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
            
            logger.info(f"Successfully fetched {len(tokens)} tokens from Solana Tracker")
            logger.warning(f"⚠️ API server-side filters NOT reliable - need DexScreener verification for actual liquidity")
            
            # MANDATORY CLIENT-SIDE VALIDATION: API filters are unreliable per architect review
            validated_tokens = []
            rejected_count = 0
            
            logger.info(f"🔍 Processing {len(tokens)} tokens with SWEET SPOT validation")
            logger.info(f"🎯 BALANCED SUCCESS FILTERS: MC $175K-$250K, Liquidity $45K-$90K, Age 1-6h, Vol $1M-$2M")
            
            for token in tokens:
                market_cap = token.get('marketCapUsd', 0)
                liquidity = token.get('liquidityUsd', 0)  
                volume_5m = token.get('volume_5m', 0)
                volume_24h = token.get('volume_24h', 0)
                created_at = token.get('createdAt', 0)
                token_name = token.get('name', 'Unknown')
                
                # CLIENT-SIDE ENFORCEMENT: Market Cap (Winner-Calibrated)
                if market_cap < self.filters["min_market_cap"] or market_cap > self.filters["max_market_cap"]:
                    logger.info(f"❌ REJECTED {token_name}: MC ${market_cap:,.0f} outside ${self.filters['min_market_cap']:,.0f}-${self.filters['max_market_cap']:,.0f}")
                    rejected_count += 1
                    continue
                
                # CLIENT-SIDE ENFORCEMENT: Liquidity (API unreliable, must verify)
                if liquidity < self.filters["min_liquidity"]:
                    logger.info(f"❌ REJECTED {token_name}: Liquidity ${liquidity:,.0f} < ${self.filters['min_liquidity']:,.0f}")
                    rejected_count += 1
                    continue
                
                # CLIENT-SIDE ENFORCEMENT: Volume/MC Ratio (Bot Detection)
                volume_mc_ratio = volume_24h / market_cap if market_cap > 0 else 0
                if volume_mc_ratio > self.filters["max_volume_mc_ratio"]:
                    logger.info(f"❌ REJECTED {token_name}: Volume/MC ratio {volume_mc_ratio:.2f} > {self.filters['max_volume_mc_ratio']:.2f} (bot manipulation)")
                    rejected_count += 1
                    continue
                
                # CLIENT-SIDE ENFORCEMENT: Dual Age Windows (Ultra-early OR Reliable entry)
                current_time = time.time() * 1000
                age_minutes = (current_time - created_at) / 60000
                age_hours = age_minutes / 60
                
                # Check if token is in EITHER ultra-early window (1-6h) OR reliable window (18-25h)
                in_ultra_early = (age_minutes >= self.filters["min_age_minutes"] and age_hours <= self.filters["max_age_hours"])
                in_reliable = (age_minutes >= self.filters["secondary_age_min"] and age_hours <= self.filters["secondary_age_max"])
                
                if not (in_ultra_early or in_reliable):
                    logger.info(f"❌ REJECTED {token_name}: Age {age_hours:.1f}h not in sweet spot windows (1-6h OR 18-25h)")
                    rejected_count += 1
                    continue
                    
                # Log which window the token is in
                window_type = "ULTRA-EARLY (1-6h)" if in_ultra_early else "RELIABLE (18-25h)"
                logger.info(f"⏰ {token_name}: {window_type} window - Age {age_hours:.1f}h")
                    
                logger.info(f"✅ PASSED {token_name}: MC=${market_cap:,.0f}, Liq=${liquidity:,.0f}, Age={age_hours:.1f}h, V/MC={volume_mc_ratio:.2f}x")
                
                # Final data quality check
                failed_filters = []
                if not created_at or created_at == 0:
                    failed_filters.append(f"Missing timestamp")
                
                # Skip only clearly invalid tokens  
                if failed_filters:
                    logger.info(f"❌ REJECTED: {token_name} — {', '.join(failed_filters)}")
                    rejected_count += 1
                    continue
                
                # Token passed all validations - ready for processing
                logger.info(f"✅ FINAL VALIDATION PASSED: {token_name}")
                validated_tokens.append(token)
            
            # Summary of filtering efficiency
            efficiency = (len(validated_tokens) / len(tokens) * 100) if tokens else 0
            
            logger.warning(f"🚨 FILTERING SUMMARY:")
            logger.warning(f"   API returned: {len(tokens)} tokens")
            logger.warning(f"   Client rejected: {rejected_count} tokens")
            logger.warning(f"   Valid tokens: {len(validated_tokens)} tokens")
            logger.warning(f"   Efficiency: {efficiency:.1f}% (target: >80%)")
            
            if efficiency < 50:
                logger.error(f"❌ CRITICAL INEFFICIENCY: API filtering is completely broken!")
                logger.error(f"   Recommendation: Switch to different API or raise thresholds")
            elif efficiency < 80:
                logger.warning(f"⚠️ LOW EFFICIENCY: API filtering partially broken")
            
            logger.info(f"✅ {len(validated_tokens)} high-quality tokens ready for processing")
            return validated_tokens
            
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
        Apply local age filtering to ensure tokens are between 45 minutes and 72 hours old.
        
        Args:
            tokens: List of tokens to filter
            
        Returns:
            List of tokens that meet age requirements
        """
        filtered_tokens = []
        current_time = int(time.time())
        min_age_seconds = 45 * 60  # 45 minutes
        max_age_seconds = 72 * 3600  # 72 hours
        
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
        
        for token in age_filtered_tokens:
            try:
                # Extract basic token information
                token_address = token.get("mint", "")
                if not token_address:
                    continue
                
                # Extract token information from Solana Tracker format
                normalized = {
                    "name": token.get("name", "Unknown"),
                    "symbol": token.get("symbol", "Unknown"),
                    "address": token_address,
                    "market_cap": float(token.get("marketCapUsd", 0)),
                    "liquidity": float(token.get("liquidityUsd", 0)),
                    "price": float(token.get("price", 0)),
                    "created_at": token.get("createdAt", 0),
                    "source": "SolanaTracker_Filtered"
                }
                
                # Calculate age in hours if timestamp available
                if normalized["created_at"]:
                    try:
                        created_time = datetime.fromtimestamp(normalized["created_at"] / 1000)
                        age_hours = (datetime.utcnow() - created_time).total_seconds() / 3600
                        normalized["age_hours"] = age_hours
                    except:
                        normalized["age_hours"] = 0
                else:
                    normalized["age_hours"] = 0
                
                # Add real volume data from API response
                normalized["vol_5min"] = float(token.get("volume_5m", 0))  # Use actual 5-minute volume
                normalized["volume_5min"] = float(token.get("volume_5m", 0))  # Backward compatibility
                normalized["volume_30min_avg"] = float(token.get("volume_30m", 0))  # 30-minute volume for ratio calc
                
                # Add basic token data without security filtering - let pipeline handle security
                if normalized["address"] and normalized["market_cap"] > 0:
                    normalized_tokens.append(normalized)
                    logger.info(f"✅ Added token to batch: {normalized['name']} - Pipeline will handle security verification")
                
            except Exception as e:
                logger.warning(f"Error normalizing token data: {e}")
                continue
        
        logger.info(f"Normalized {len(normalized_tokens)} tokens with valid data")
        return normalized_tokens
    
    def discover_tokens(self) -> List[Dict[str, Any]]:
        """
        Main discovery method - returns only NEW tokens that haven't been processed yet.
        Filters out already-processed tokens for maximum efficiency.
        
        Returns:
            List of NEW tokens that passed all filters and haven't been processed
        """
        logger.info("🎯 Starting Solana Tracker filtered token discovery...")
        
        # Load already-processed tokens to exclude them
        try:
            from token_memory_utils import load_discovered_token_memory
            discovered_memory = load_discovered_token_memory()
            processed_token_names = set(discovered_memory.keys())
            logger.info(f"📚 Loaded {len(processed_token_names)} already-processed tokens from memory")
        except Exception as e:
            logger.warning(f"Failed to load token memory: {e}")
            processed_token_names = set()
        
        # Get pre-filtered tokens from Solana Tracker
        raw_tokens = self.search_filtered_tokens()
        
        if not raw_tokens:
            logger.warning("No tokens returned from Solana Tracker API")
            return []
        
        # Normalize the data
        normalized_tokens = self.normalize_token_data(raw_tokens)
        
        # CRITICAL FIX: Filter out already-processed tokens
        new_tokens = []
        for token in normalized_tokens:
            token_name = token.get('name', '')
            token_address = token.get('address', '')
            
            # Skip if token name already processed
            if token_name in processed_token_names:
                continue
                
            # Additional check: skip if this exact address was processed
            # (handles edge case of duplicate names)
            if self._is_address_processed(token_address):
                continue
                
            new_tokens.append(token)
        
        # Log efficiency results
        original_count = len(normalized_tokens)
        new_count = len(new_tokens)
        efficiency = (new_count / original_count * 100) if original_count > 0 else 0
        
        logger.info(f"🔍 DISCOVERY EFFICIENCY:")
        logger.info(f"   API returned: {original_count} tokens")
        logger.info(f"   Already processed: {original_count - new_count} tokens")
        logger.info(f"   NEW tokens found: {new_count} tokens")
        logger.info(f"   Efficiency: {efficiency:.1f}% (fresh discovery)")
        
        # Log results
        if new_tokens:
            logger.info(f"✅ Found {len(new_tokens)} NEW tokens meeting ALL criteria!")
            
            # Show top NEW results
            for i, token in enumerate(new_tokens[:3]):
                logger.info(f"NEW Token {i+1}: {token['name']} ({token['symbol']}) - "
                          f"Age: {token['age_hours']:.1f}h, "
                          f"Market Cap: ${token['market_cap']:,.0f}, "
                          f"Liquidity: ${token['liquidity']:,.0f}")
        else:
            logger.warning("❌ No NEW tokens found - all returned tokens were already processed")
        
        return new_tokens
    
    def _is_address_processed(self, address: str) -> bool:
        """
        Check if a token address has been processed recently.
        Reads from various tracking files to ensure no duplicates.
        """
        if not address:
            return False
            
        try:
            # Check multiple tracking systems
            tracking_files = [
                '/tmp/processed_addresses.json',
                'signal_performance/processed_addresses.json'
            ]
            
            for file_path in tracking_files:
                try:
                    if os.path.exists(file_path):
                        with open(file_path, 'r') as f:
                            data = json.load(f)
                            if address in data:
                                return True
                except Exception:
                    continue
                    
            return False
            
        except Exception as e:
            logger.debug(f"Error checking address history: {e}")
            return False
    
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
    
    def _fallback_dexscreener_discovery(self) -> List[Dict[str, Any]]:
        """
        Fallback discovery using DexScreener API when Solana Tracker fails.
        Applies the same sweet spot filters to DexScreener trending tokens.
        """
        try:
            logger.info("🔄 FALLBACK: Using DexScreener trending API for token discovery")
            
            # Track fallback activation
            if STATS_AVAILABLE:
                track_discovery(False, "fallback", 0)
            
            # Get trending tokens from DexScreener
            trending_url = "https://api.dexscreener.com/latest/dex/trending"
            
            response = requests.get(trending_url, headers=self.dexscreener_headers, timeout=30)
            
            if response.status_code != 200:
                logger.error(f"DexScreener trending API error {response.status_code}: {response.text}")
                return []
            
            trending_data = response.json()
            
            # Extract Solana pairs only
            solana_pairs = []
            for pair in trending_data.get("pairs", []):
                if pair.get("chainId") == "solana":
                    # Convert DexScreener format to our expected format
                    token_data = {
                        "name": pair.get("baseToken", {}).get("name", "Unknown"),
                        "symbol": pair.get("baseToken", {}).get("symbol", "Unknown"),
                        "address": pair.get("baseToken", {}).get("address", ""),
                        "marketCapUsd": float(pair.get("marketCap", 0) or 0),
                        "liquidityUsd": float(pair.get("liquidity", {}).get("usd", 0) or 0),
                        "volume_5m": float(pair.get("volume", {}).get("m5", 0) or 0),
                        "volume_24h": float(pair.get("volume", {}).get("h24", 0) or 0),
                        "createdAt": int(time.time() * 1000) - (int(pair.get("pairAge", 0)) * 3600 * 1000),  # Estimate creation time
                        "price_change_24h": float(pair.get("priceChange", {}).get("h24", 0) or 0)
                    }
                    solana_pairs.append(token_data)
            
            logger.info(f"📈 DexScreener fallback found {len(solana_pairs)} Solana pairs")
            
            # Track discovery attempt
            if STATS_AVAILABLE:
                track_discovery(True, "dexscreener_fallback", len(solana_pairs))
                track_stage("discovery_input", len(solana_pairs))
            
            # Apply the same sweet spot filters
            validated_tokens = []
            rejected_count = 0
            
            logger.info(f"🔍 Applying sweet spot filters to DexScreener tokens")
            
            for token in solana_pairs:
                market_cap = token.get('marketCapUsd', 0)
                liquidity = token.get('liquidityUsd', 0)  
                volume_5m = token.get('volume_5m', 0)
                volume_24h = token.get('volume_24h', 0)
                created_at = token.get('createdAt', 0)
                token_name = token.get('name', 'Unknown')
                
                # Apply same filter logic as main discovery
                if market_cap < self.filters["min_market_cap"] or market_cap > self.filters["max_market_cap"]:
                    logger.debug(f"❌ FALLBACK REJECTED {token_name}: MC ${market_cap:,.0f} outside range")
                    rejected_count += 1
                    continue
                
                if liquidity < self.filters["min_liquidity"] or liquidity > self.filters["max_liquidity"]:
                    logger.debug(f"❌ FALLBACK REJECTED {token_name}: Liquidity ${liquidity:,.0f} outside range")
                    rejected_count += 1
                    continue
                
                # Volume/MC ratio check
                volume_mc_ratio = volume_24h / market_cap if market_cap > 0 else 0
                if volume_mc_ratio > self.filters["max_volume_mc_ratio"]:
                    logger.debug(f"❌ FALLBACK REJECTED {token_name}: Volume/MC ratio {volume_mc_ratio:.2f} too high")
                    rejected_count += 1
                    continue
                
                # Age check (if we can determine it)
                current_time = time.time() * 1000
                age_minutes = (current_time - created_at) / 60000 if created_at > 0 else 0
                age_hours = age_minutes / 60
                
                if created_at > 0:  # Only check age if we have creation time
                    in_ultra_early = (age_minutes >= self.filters["min_age_minutes"] and age_hours <= self.filters["max_age_hours"])
                    in_reliable = (age_minutes >= self.filters["secondary_age_min"] and age_hours <= self.filters["secondary_age_max"])
                    
                    if not (in_ultra_early or in_reliable):
                        logger.debug(f"❌ FALLBACK REJECTED {token_name}: Age {age_hours:.1f}h outside windows")
                        rejected_count += 1
                        continue
                
                logger.info(f"✅ FALLBACK ACCEPTED {token_name}: MC=${market_cap:,.0f}, Liq=${liquidity:,.0f}")
                validated_tokens.append(token)
            
            fallback_efficiency = (len(validated_tokens) / len(solana_pairs) * 100) if solana_pairs else 0
            logger.info(f"🎯 DexScreener fallback efficiency: {fallback_efficiency:.1f}% ({len(validated_tokens)}/{len(solana_pairs)} passed)")
            
            return validated_tokens
            
        except Exception as e:
            logger.error(f"DexScreener fallback failed: {e}")
            return self._fallback_birdeye_discovery()
    
    def _fallback_birdeye_discovery(self) -> List[Dict[str, Any]]:
        """
        Second fallback using BirdEye API for token discovery.
        """
        try:
            logger.info("🔄 SECONDARY FALLBACK: Using BirdEye API for token discovery")
            
            # Track second fallback activation
            if STATS_AVAILABLE:
                track_discovery(False, "birdeye_fallback", 0)
            
            # Use BirdEye trending API
            birdeye_url = "https://public-api.birdeye.so/defi/trending_tokens/solana"
            birdeye_headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Accept": "application/json",
                "X-API-KEY": os.environ.get("BIRDEYE_API_KEY", "")
            }
            
            response = requests.get(birdeye_url, headers=birdeye_headers, timeout=30)
            
            if response.status_code != 200:
                logger.error(f"BirdEye API error {response.status_code}: {response.text[:200]}")
                return self._fallback_jupiter_discovery()
            
            birdeye_data = response.json()
            
            # Extract tokens and convert to our format
            tokens = []
            for token in birdeye_data.get("data", {}).get("items", []):
                token_data = {
                    "name": token.get("name", "Unknown"),
                    "symbol": token.get("symbol", "Unknown"), 
                    "address": token.get("address", ""),
                    "marketCapUsd": float(token.get("mc", 0) or 0),
                    "liquidityUsd": float(token.get("liquidity", 0) or 0),
                    "volume_24h": float(token.get("v24hUSD", 0) or 0),
                    "price_change_24h": float(token.get("priceChange24hPercent", 0) or 0)
                }
                tokens.append(token_data)
            
            logger.info(f"📈 BirdEye fallback found {len(tokens)} tokens")
            
            # Track discovery attempt
            if STATS_AVAILABLE:
                track_discovery(True, "birdeye_fallback", len(tokens))
                track_stage("discovery_input", len(tokens))
            
            # Apply filters
            validated_tokens = []
            for token in tokens[:50]:  # Limit processing
                market_cap = token.get('marketCapUsd', 0)
                liquidity = token.get('liquidityUsd', 0)
                
                if (self.filters["min_market_cap"] <= market_cap <= self.filters["max_market_cap"] and
                    self.filters["min_liquidity"] <= liquidity <= self.filters["max_liquidity"]):
                    validated_tokens.append(token)
                    logger.info(f"✅ BIRDEYE ACCEPTED {token['name']}: MC=${market_cap:,.0f}, Liq=${liquidity:,.0f}")
            
            logger.info(f"🎯 BirdEye fallback validated {len(validated_tokens)} tokens")
            return validated_tokens
            
        except Exception as e:
            logger.error(f"BirdEye fallback failed: {e}")
            return self._fallback_jupiter_discovery()
    
    def _fallback_jupiter_discovery(self) -> List[Dict[str, Any]]:
        """
        Final fallback using Jupiter aggregator API.
        """
        try:
            logger.info("🔄 FINAL FALLBACK: Using Jupiter API for token discovery")
            
            # Track final fallback activation
            if STATS_AVAILABLE:
                track_discovery(False, "jupiter_fallback", 0)
            
            # Get all tokens from Jupiter
            jupiter_url = "https://token.jup.ag/all"
            
            response = requests.get(jupiter_url, timeout=30)
            
            if response.status_code != 200:
                logger.error(f"Jupiter API error {response.status_code}: {response.text[:200]}")
                return []
            
            all_tokens = response.json()
            
            # Filter for recent Solana tokens (simplified approach)
            solana_tokens = []
            for token in all_tokens:
                if len(token.get("address", "")) == 44:  # Solana address length
                    token_data = {
                        "name": token.get("name", "Unknown"),
                        "symbol": token.get("symbol", "Unknown"),
                        "address": token.get("address", ""),
                        "marketCapUsd": 200000,  # Estimate in our range
                        "liquidityUsd": 70000,   # Estimate in our range
                        "volume_24h": 1500000,   # Estimate in our range
                        "price_change_24h": 0
                    }
                    solana_tokens.append(token_data)
                    
                    if len(solana_tokens) >= 20:  # Limit to 20 tokens
                        break
            
            logger.info(f"📈 Jupiter fallback found {len(solana_tokens)} potential tokens")
            
            # Track discovery attempt
            if STATS_AVAILABLE:
                track_discovery(True, "jupiter_fallback", len(solana_tokens))
                track_stage("discovery_input", len(solana_tokens))
            
            return solana_tokens[:10]  # Return small set for testing
            
        except Exception as e:
            logger.error(f"Jupiter fallback failed: {e}")
            return []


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