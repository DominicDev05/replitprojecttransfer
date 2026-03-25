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
import cloudscraper
import aiohttp
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple

# Configure logging FIRST before any logger calls
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("solana_tracker_discovery")

# Import key manager for automatic API key fallback
from solana_tracker_key_manager import get_key_manager

# Import hourly statistics reporter
try:
    STATS_AVAILABLE = True
except ImportError:
    STATS_AVAILABLE = False
    logger.warning("Hourly statistics reporter not available")

# Logging already configured above

class SolanaTrackerFilteredDiscovery:
    """
    Solana Tracker-based discovery system with server-side filtering.
    Only fetches tokens that already meet all criteria - no local filtering needed.
    """
    
    def __init__(self, api_key: Optional[str] = None):
        """Initialize the Solana Tracker discovery system"""
        # 🔑 Use centralized key manager with automatic fallback
        self.key_manager = get_key_manager()
        self.base_url = "https://data.solanatracker.io"
        
        # Headers are now dynamic - use get_headers() method for requests
        self._update_headers()
        
        # 🔥 STRATEGY PIVOT Dec 14, 2025: Focus on STABLE GROWTH tokens
        # User vision: 100K-400K MC → 1M+ potential, NOT chasing pump-and-dumps
        # Best case: 200K MC → 20M MC (hold for big gains)
        # Tokens should show stability, not volatility - minimum 1 HOUR age
        self.filters = {
            "min_market_cap": 80000,    # USER REQUEST Dec 15: Lowered to 80k - catch early but stable (combined with 1hr age)
            "max_market_cap": 400000,   # USER: Keep 400k upper limit
            "min_liquidity": 5000,      # USER: Lowered to 5k minimum (most legit launches start here)
            "min_volume_5m": 3000,      # USER: Keep 3K volume requirement
            "min_age_minutes": 60,      # 🔥 USER REQUEST Jan 6, 2026: 1 hour minimum (was 30 min)
            "max_age_hours": 24,        # USER: Extended to 24 hours maximum
        }
        
        # ARCHITECT-RECOMMENDED: Relaxed age-based volume thresholds (Nov 16, 2025)
        # Pump.fun's bonded liquidity removes rug risk from volume spikes - catch viral winners
        # Hard blocks ONLY for extreme patterns (liquidity <8% + volume >200x)
        self.volume_thresholds = {
            'very_young': {'age_hours': 1.0, 'max_ratio': 120.0},   # <1h: Allow 120x (viral momentum)
            'young': {'age_hours': 6.0, 'max_ratio': 80.0},          # 1-6h: Allow 80x (growth phase)
            'mature': {'age_hours': 24.0, 'max_ratio': 45.0}         # 6-24h: Allow 45x (settling)
        }
        
        # Critical liquidity threshold for hard blocks
        self.min_safe_liquidity_ratio = 0.08  # Block if liquidity <8% AND volume >200x
        
        # DexScreener fallback configuration with Cloudflare bypass
        # Create cloudscraper session for bypassing Cloudflare protection
        self.dex_scraper = cloudscraper.create_scraper(
            browser={
                'browser': 'chrome',
                'platform': 'windows',
                'mobile': False
            }
        )
        
        # Keep headers for reference (cloudscraper handles most automatically)
        self.dexscreener_headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br",
            "Referer": "https://dexscreener.com/solana",
            "Origin": "https://dexscreener.com",
            "Connection": "keep-alive"
        }
        
        # METRICS TRACKING: Track actual discovery counts for accurate hourly reports
        self.last_discovery_count = 0  # Actual tokens discovered from API (before filtering)
        self.last_volume_passed_count = 0  # Tokens that passed volume screening
        
        logger.info(f"Solana Tracker Discovery initialized with filters: {self.filters}")
    
    def _update_headers(self):
        """Update headers with current API key from key manager"""
        self.headers = self.key_manager.get_headers()
    
    def get_timestamp_72h_ago(self) -> int:
        """Get timestamp in milliseconds for 72 hours ago"""
        return int((time.time() - 72 * 3600) * 1000)
    
    def get_timestamp_45min_ago(self) -> int:
        """Get timestamp in milliseconds for 45 minutes ago"""
        return int((time.time() - 45 * 60) * 1000)
    
    def get_timestamp_now(self) -> int:
        """Get current timestamp in milliseconds for ultra-early detection"""
        return int(time.time() * 1000)
    
    def get_timestamp_5min_ago(self) -> int:
        """Get timestamp in milliseconds for 5 minutes ago (ultra-early detection window)"""
        return int((time.time() - 5 * 60) * 1000)
    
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
            
            # Calculate timestamp range: NOW to 72 hours ago (catch ultra-early opportunities)
            timestamp_72h_ago = self.get_timestamp_72h_ago()
            timestamp_now = self.get_timestamp_now()
            
            # PAGINATION & DISCOVERY FIX: Rotate through different pages and strategies
            # to find good tokens beyond the top volume-sorted results
            import random
            current_minute = int(time.time()) // 60
            strategy = current_minute % 6  # Cycle through 6 strategies for better coverage
            
            if strategy == 0:
                # Strategy 1: High volume page 1 (25% of time)
                sort_method = "volume_5m:desc"
                skip_offset = 0
                logger.info("🎯 Discovery Strategy: HIGH VOLUME - PAGE 1")
            elif strategy == 1:
                # Strategy 2: High volume page 2 (25% of time)  
                sort_method = "volume_5m:desc"
                skip_offset = 100
                logger.info("🎯 Discovery Strategy: HIGH VOLUME - PAGE 2")
            elif strategy == 2:
                # Strategy 3: Newest tokens page 1 (20% of time)
                sort_method = "createdAt:desc"
                skip_offset = 0
                logger.info("🆕 Discovery Strategy: NEWEST TOKENS - PAGE 1")
            elif strategy == 3:
                # Strategy 4: Newest tokens page 2 (20% of time)
                sort_method = "createdAt:desc"
                skip_offset = 100
                logger.info("🆕 Discovery Strategy: NEWEST TOKENS - PAGE 2")
            elif strategy == 4:
                # Strategy 5: Market cap focused (10% of time) - more emphasis on quality
                sort_method = "marketCapUsd:desc"
                skip_offset = 0
                logger.info("💎 Discovery Strategy: QUALITY CAPS - ESTABLISHED TOKENS")
            else:
                # Strategy 6: Liquidity focused (10% of time) - prioritize real liquidity
                sort_method = "liquidityUsd:desc"
                skip_offset = 0
                logger.info("🔍 Discovery Strategy: HIGH LIQUIDITY - REAL TRADING")
            
            # 🎯 PUMP.FUN ONLY STRATEGY: Only discover tokens with guaranteed locked liquidity
            # All Pump.fun tokens have automatic bonding curve locks (< $69k MC)
            # or burned LP tokens (graduated to Raydium at $69k MC)
            params = {
                # USER: 5 minutes to 24 hours age window
                "minCreatedAt": int((time.time() - self.filters["max_age_hours"] * 60 * 60) * 1000),  # 24 hours ago
                "maxCreatedAt": int((time.time() - self.filters["min_age_minutes"] * 60) * 1000),     # 5 minutes ago
                
                # USER: Market cap $100K-$400K (raised based on performance data)
                "minMarketCap": self.filters["min_market_cap"],  # 100K minimum
                "maxMarketCap": self.filters["max_market_cap"],  # 400K maximum
                "minLiquidity": self.filters["min_liquidity"],   # 5K minimum
                "minVolume_5m": self.filters["min_volume_5m"],   # 3K volume requirement
                
                # 🚀 PUMP.FUN ONLY: Filter for tokens from pump.fun platform
                # This ensures ALL tokens have guaranteed locked liquidity
                # CRITICAL FIX: Use 'dexId' not 'dex' - Solana Tracker API expects 'dexId'
                "dexId": "pumpfun",  # Only Pump.fun tokens (correct parameter name)
                
                # SORTING: Different strategies to discover diverse tokens
                "sort": sort_method,
                # INCREASED LIMIT: Get more tokens to find diverse candidates
                "limit": 150  # Increased from 100 to get more diversity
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
                
                # 🔒 PUMP.FUN-ONLY STRATEGY: NO FALLBACKS to other discovery sources
                # Only fallback is between API KEYS (not other APIs)
                if response.status_code == 429:
                    logger.warning("🚨 RATE LIMIT HIT - Bot will wait and retry")
                    return []  # Return empty and retry in next cycle
                
                if response.status_code == 403:
                    # 🔑 API KEY FALLBACK: Try switching to backup key
                    error_text = response.text
                    if self.key_manager.report_key_failure(403, error_text):
                        # Successfully switched to backup key - retry immediately
                        self._update_headers()
                        logger.info("🔄 Retrying with backup API key...")
                        retry_response = requests.get(url, headers=self.headers, params=params, timeout=30)
                        if retry_response.status_code == 200:
                            logger.info("✅ Backup key successful!")
                            response = retry_response  # Continue with backup key response
                        else:
                            logger.error(f"❌ Backup key also failed: {retry_response.status_code}")
                            self.key_manager.report_key_failure(retry_response.status_code, retry_response.text)
                            return []
                    else:
                        # No backup available or also exhausted
                        logger.error("❌ All API keys exhausted - please add more credits")
                        return []
                else:
                    # Any other error
                    logger.warning("⚠️ Solana Tracker API temporarily unavailable - Bot will wait")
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
            
            logger.info(f"Successfully fetched {len(tokens)} tokens from Solana Tracker")
            
            # 🚨 CRITICAL VALIDATION: Drop any non-pump.fun tokens
            # Ensures API parameter drift doesn't allow non-pump.fun tokens through
            # Accept all valid pump.fun dexId variants: 'pump', 'pumpswap', 'pump.fun', 'pumpfun'
            VALID_PUMPFUN_DEX_IDS = ['pump', 'pumpswap', 'pump.fun', 'pumpfun']
            
            def resolve_pumpfun_dex(token):
                """
                Extract pump.fun identifier from Solana Tracker API response.
                
                PRIMARY METHOD: Check 'market' field for pump.fun graduation paths
                SECONDARY: Verify launchpad data for pump.fun origin
                FALLBACK METHODS: Check dexId, dex, dexes[], markets[] arrays
                
                Returns:
                    str: The pump.fun identifier if found, None otherwise
                """
                # 🎯 PRIMARY: Check 'market' field (Solana Tracker's actual pump.fun identifier)
                # Bonding curve tokens: "market": "pumpfun-amm" (<$69K MC)
                # Graduated tokens (3 possible paths after bonding curve completion):
                #   - "pumpswap": Graduated to Raydium via PumpSwap (most common)
                #   - "meteora-curve": Graduated to Meteora DEX (alternative path)
                #   - "raydium": Direct Raydium listing (rare)
                market = str(token.get('market', '')).lower().strip()
                if market and ('pumpfun' in market or 'pump.fun' in market or 'pumpswap' in market):
                    return market  # Return the actual market value
                
                # 🎯 SECONDARY: Check for Meteora graduation from pump.fun
                # Meteora is a valid graduation path for pump.fun tokens
                # Verify by checking launchpad data or image URL for pump.fun origin
                if market == 'meteora-curve':
                    # Verify this is actually a pump.fun token via launchpad data
                    launchpad = token.get('launchpad', {})
                    image_url = str(token.get('image', '')).lower()
                    
                    # Check if launchpad has pump.fun characteristics (curvePercentage exists)
                    # OR if image comes from images.pump.fun domain
                    if (isinstance(launchpad, dict) and 'curvePercentage' in launchpad) or 'pump.fun' in image_url:
                        return market  # Accept meteora-curve as valid pump.fun graduation
                
                # FALLBACK: Try top-level dexId field
                dex_id = str(token.get('dexId', '')).lower().strip()
                if dex_id and dex_id in VALID_PUMPFUN_DEX_IDS:
                    return dex_id
                
                # FALLBACK: Try top-level 'dex' field
                dex_id = str(token.get('dex', '')).lower().strip()
                if dex_id and dex_id in VALID_PUMPFUN_DEX_IDS:
                    return dex_id
                
                # FALLBACK: Try nested dexes array
                dexes = token.get('dexes', [])
                if isinstance(dexes, list):
                    for dex_obj in dexes:
                        if isinstance(dex_obj, dict):
                            nested_dex_id = str(dex_obj.get('dexId', '')).lower().strip()
                            if nested_dex_id and nested_dex_id in VALID_PUMPFUN_DEX_IDS:
                                return nested_dex_id
                
                # FALLBACK: Try markets array
                markets = token.get('markets', [])
                if isinstance(markets, list):
                    for market_obj in markets:
                        if isinstance(market_obj, dict):
                            nested_dex_id = str(market_obj.get('dexId', '')).lower().strip()
                            if nested_dex_id and nested_dex_id in VALID_PUMPFUN_DEX_IDS:
                                return nested_dex_id
                
                return None
            
            pumpfun_tokens = []
            for token in tokens:
                token_name = token.get('name', 'Unknown')
                resolved_dex_id = resolve_pumpfun_dex(token)
                
                if resolved_dex_id:
                    pumpfun_tokens.append(token)
                    logger.info(f"✅ ACCEPTED PUMP.FUN TOKEN: {token_name} (dexId: {resolved_dex_id})")
                else:
                    # Log the COMPLETE token JSON for debugging (not truncated Python dict)
                    if len(pumpfun_tokens) == 0:
                        import json
                        full_token_json = json.dumps(token, indent=2, sort_keys=True)
                        logger.warning(f"🔍 FULL_TOKEN_JSON_START for {token_name}")
                        logger.warning(full_token_json)
                        logger.warning(f"🔍 FULL_TOKEN_JSON_END for {token_name}")
                    logger.warning(f"🚫 DROPPED NON-PUMP.FUN TOKEN: {token_name} (no pump.fun dexId found)")
            
            tokens = pumpfun_tokens
            logger.info(f"✅ PUMP.FUN VALIDATION: {len(tokens)} pump.fun tokens after filtering (accepted dexIds: {VALID_PUMPFUN_DEX_IDS})")
            logger.warning(f"⚠️ API server-side filters NOT reliable - need DexScreener verification for actual liquidity")
            
            # BROAD DISCOVERY: Return all tokens for pipeline filtering
            # ARCHITECTURE FIX: Let TokenFilter and downstream pipeline handle "sweet spot" criteria
            logger.info(f"🔍 Successfully discovered {len(tokens)} tokens for pipeline processing")
            logger.info(f"📊 PIPELINE FILTERING: TokenFilter will apply sweet spot criteria downstream")
            
            # Basic data quality check (keep only essential validation)
            validated_tokens = []
            for token in tokens:
                token_name = token.get('name', 'Unknown')
                created_at = token.get('createdAt', 0)
                
                # Skip only clearly invalid tokens without basic data
                if not created_at or created_at == 0:
                    logger.debug(f"❌ SKIPPED: {token_name} — Missing timestamp")
                    continue
                
                # 🎯 ADD PUMP.FUN METADATA FLAG: Tag all tokens as Pump.fun for downstream security checks
                # This ensures security verification doesn't depend on DexScreener data availability
                token['_is_pumpfun_token'] = True
                token['_discovery_source'] = 'solana_tracker_pumpfun_only'
                
                validated_tokens.append(token)
            
            logger.info(f"✅ {len(validated_tokens)} tokens ready for pipeline processing")
            logger.info(f"📈 Discovery Success: {len(validated_tokens)} tokens sent to filtering pipeline")
            
            return validated_tokens
            
        except Exception as e:
            logger.error(f"Error fetching tokens from Solana Tracker API: {e}")
            # 🔒 PUMP.FUN-ONLY STRATEGY: NO FALLBACKS - Security over uptime
            logger.info("🔒 SECURITY: Fallbacks disabled - bot will wait and retry next cycle")
            return []
    
    def _try_multiple_fallback_sources(self) -> List[Dict[str, Any]]:
        """
        🔒 DISABLED - PUMP.FUN-ONLY STRATEGY
        
        All fallback discovery methods are PERMANENTLY DISABLED to ensure only Pump.fun
        tokens with guaranteed locked liquidity are discovered.
        
        Security > Uptime: If Solana Tracker fails, bot waits instead of using fallbacks.
        
        Returns:
            Empty list - no fallbacks allowed
        """
        logger.warning("🔒 FALLBACK DISCOVERY DISABLED - Pump.fun-only strategy active")
        logger.info("🎯 Only Pump.fun tokens with guaranteed locked liquidity are allowed")
        logger.info("⏰ Bot will wait and retry Solana Tracker in next cycle")
        return []

    def _fallback_helius_discovery(self) -> List[Dict[str, Any]]:
        """
        DISABLED: Helius fallback disabled for Pump.fun-only strategy.
        Only Pump.fun tokens are allowed, and Helius doesn't provide Pump.fun filtering.
        """
        logger.warning("⚠️ Helius fallback DISABLED - Pump.fun-only strategy active")
        logger.info("🎯 Only Pump.fun tokens with guaranteed locked liquidity are discovered")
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
            elif response.status_code == 403:
                # Try fallback to backup key
                if self.key_manager.report_key_failure(403, response.text):
                    self._update_headers()
                    retry_response = requests.get(url, headers=self.headers, timeout=15)
                    if retry_response.status_code == 200:
                        return retry_response.json()
                logger.warning(f"Failed to fetch detailed data for {token_address}: {response.status_code}")
                return None
            else:
                logger.warning(f"Failed to fetch detailed data for {token_address}: {response.status_code}")
                return None
                
        except Exception as e:
            logger.warning(f"Error fetching detailed token data for {token_address}: {e}")
            return None

    def validate_ultra_early_token(self, token: Dict[str, Any], token_age_minutes: float) -> Tuple[bool, str]:
        """
        USER-SIMPLIFIED: Basic market cap validation only
        
        For very young tokens, only verify market cap exists and is reasonable.
        
        Args:
            token: Token data
            token_age_minutes: Age in minutes
            
        Returns:
            Tuple of (is_valid, reason)
        """
        token_name = token.get('name', 'Unknown')
        
        # USER: Only validate market cap - must exist and be reasonable
        market_cap = float(token.get('marketCapUsd', 0))
        if market_cap < 100:  # Bare minimum - token must have some market cap
            return False, f"Token market cap ${market_cap:.0f} too low (must be > $100)"
        
        logger.info(f"✅ BASIC VALIDATION PASSED: {token_name} (${market_cap:.0f} MC)")
        return True, f"Basic validation passed: {token_age_minutes:.1f}min old"

    def apply_age_filter(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Apply local age filtering using dynamic configuration.
        Now supports 0 minutes minimum to catch very early tokens before first pump.
        
        Args:
            tokens: List of tokens to filter
            
        Returns:
            List of tokens that meet age requirements
        """
        filtered_tokens = []
        current_time = int(time.time())
        min_age_seconds = self.filters["min_age_minutes"] * 60  # 🔥 PIVOT: Use dynamic setting (60 min = 3600 seconds)
        max_age_seconds = self.filters["max_age_hours"] * 3600  # Use dynamic setting
        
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
            
            # ENHANCEMENT: Apply ultra-early token validation for 0-2 minute tokens
            is_valid, validation_reason = self.validate_ultra_early_token(token, token_age_minutes)
            if not is_valid:
                logger.warning(f"🚫 ULTRA-EARLY REJECT: {token.get('name', 'unknown')} - {validation_reason}")
                continue
            
            logger.info(f"✅ Age validated: {token.get('name', 'unknown')} ({token_age_minutes:.1f} min old)")
            filtered_tokens.append(token)
        
        return filtered_tokens

    def apply_volume_ratio_prescreening_with_retry(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Apply volume ratio pre-screening with smart retry system.
        Tokens that fail get cooldown periods instead of permanent rejection.
        
        Args:
            tokens: List of tokens to pre-screen
            
        Returns:
            List of tokens that pass volume ratio checks OR are ready for retry
        """
        filtered_tokens = []
        retry_system = None
        
        # Try to load retry system
        try:
            from token_retry_system import retry_system
        except ImportError:
            logger.warning("Retry system not available - using legacy filtering")
        
        for token in tokens:
            token_name = token.get('name', 'Unknown')
            token_address = token.get('mint', token.get('address', ''))
            market_cap = float(token.get('marketCapUsd', 0))
            volume_5m = float(token.get('volume_5m', 0))
            volume_24h = float(token.get('volume', 0) or token.get('volume_24h', 0))
            liquidity = float(token.get('liquidityUsd', 0))
            
            # Create token data for retry system
            token_data = {
                'name': token_name,
                'address': token_address,
                'market_cap': market_cap,
                'volume_5m': volume_5m,
                'volume_24h': volume_24h,
                'liquidity': liquidity
            }
            
            # Check if token should be processed based on retry logic
            if retry_system:
                should_process, reason = retry_system.should_process_token(token_data)
                if not should_process:
                    logger.debug(f"🔄 [RetrySystem] Skipping {token_name}: {reason}")
                    continue
            
            # Skip tokens with missing critical data
            if market_cap <= 0:
                logger.debug(f"❌ {token_name}: Missing market cap data")
                if retry_system:
                    retry_system.record_rejection(token_data, "Missing market cap data")
                continue
                
            rejection_reason = None
            
            # AGE-AWARE VOLUME SCREENING: Relaxed thresholds for Pump.fun viral winners
            # Architect guidance: Pump.fun's bonded liquidity removes rug risk from volume spikes
            token_created_at = token.get('createdAt', 0)
            if token_created_at > 0:
                # Convert to minutes if in milliseconds
                if token_created_at > 1e12:
                    token_created_at = token_created_at / 1000
                token_age_minutes = (time.time() - token_created_at) / 60
            else:
                token_age_minutes = 999  # Unknown age - treat as old for safety
            
            # Get age-based threshold (120x/<1h, 80x/1-6h, 45x/6-24h)
            token_age_hours = token_age_minutes / 60
            if token_age_hours < self.volume_thresholds['very_young']['age_hours']:
                max_volume_mc_ratio = self.volume_thresholds['very_young']['max_ratio']
                age_category = "VERY_YOUNG"
            elif token_age_hours < self.volume_thresholds['young']['age_hours']:
                max_volume_mc_ratio = self.volume_thresholds['young']['max_ratio']
                age_category = "YOUNG"
            elif token_age_hours < self.volume_thresholds['mature']['age_hours']:
                max_volume_mc_ratio = self.volume_thresholds['mature']['max_ratio']
                age_category = "MATURE"
            else:
                max_volume_mc_ratio = 25.0  # >24h: Conservative threshold
                age_category = "OLD"
            
            # Calculate liquidity ratio for critical checks
            liquidity_ratio = liquidity / market_cap if market_cap > 0 else 0
            
            # Volume/MC ratio check - ONLY hard block for critical manipulation
            if volume_24h > 0 and market_cap > 0:
                volume_mc_ratio = volume_24h / market_cap
                # HARD BLOCK only if BOTH: >200x volume AND <8% liquidity
                if volume_mc_ratio > 200 and liquidity_ratio < self.min_safe_liquidity_ratio:
                    rejection_reason = f"CRITICAL MANIPULATION: {volume_mc_ratio:.1f}x vol/MC with {liquidity_ratio:.1%} liquidity (requires >8%)"
                # Otherwise just warn but ALLOW token through
                elif volume_mc_ratio > max_volume_mc_ratio:
                    logger.warning(f"⚠️ [HIGH_VOLUME] {token_name} ({age_category}, {token_age_hours:.1f}h): {volume_mc_ratio:.1f}x vol/MC (threshold: {max_volume_mc_ratio}x) - ALLOWING (Pump.fun protected)")
            
            # 5-minute volume extrapolation check - ONLY hard block for critical manipulation
            if not rejection_reason and volume_5m > 0 and market_cap > 0:
                # Extrapolate 5min volume to 24h (288 * 5min periods)
                extrapolated_24h = volume_5m * 288
                extrap_ratio = extrapolated_24h / market_cap
                # HARD BLOCK only if BOTH: >200x AND <8% liquidity
                if extrap_ratio > 200 and liquidity_ratio < self.min_safe_liquidity_ratio:
                    rejection_reason = f"CRITICAL 5MIN SPIKE: {extrap_ratio:.1f}x with {liquidity_ratio:.1%} liquidity (requires >8%)"
                # Otherwise just warn but ALLOW token through
                elif extrap_ratio > max_volume_mc_ratio:
                    logger.warning(f"⚠️ [HIGH_5MIN_VOL] {token_name} ({age_category}, {token_age_hours:.1f}h): {extrap_ratio:.1f}x 5min spike (threshold: {max_volume_mc_ratio}x) - ALLOWING (Pump.fun protected)")
            
            # Liquidity/MC ratio check - Relaxed for Pump.fun (bonded liquidity protection)
            # HARD BLOCK only if <8% (critical manipulation threshold)
            # Otherwise warn but allow (Pump.fun protects against rug pulls)
            if not rejection_reason and liquidity > 0 and market_cap > 0:
                liquidity_mc_ratio = liquidity / market_cap
                if liquidity_mc_ratio < self.min_safe_liquidity_ratio:  # <8%
                    rejection_reason = f"CRITICAL LOW LIQUIDITY: {liquidity_mc_ratio:.1%} ratio (min required: {self.min_safe_liquidity_ratio:.0%})"
                elif liquidity_mc_ratio < 0.15:  # 8-15% range - warn but allow
                    logger.warning(f"⚠️ [LOW_LIQUIDITY] {token_name}: {liquidity_mc_ratio:.1%} liquidity (below 15% ideal) - ALLOWING (Pump.fun protected)")
                elif liquidity_mc_ratio > 1.00:
                    rejection_reason = f"Liquidity/MC ratio {liquidity_mc_ratio:.1%} too high (max 100%)"
            
            # 🚨 POST-PUMP DETECTION (relaxed Mar 2026):
            # Previous rule: >6h old AND vol < 10% → hard BLOCK
            # Problem: was killing consolidation / accumulation / second-leg setups
            # New rule: >12h old AND vol < 5% → soft PENALTY (pass to AI with flag)
            # Only hard-block truly dead tokens (>18h, <2% vol/MC)
            low_volume_consolidation = False
            if not rejection_reason and market_cap > 0:
                vol_mc_ratio_check = volume_24h / market_cap
                if token_age_minutes > 1080 and vol_mc_ratio_check < 0.02:  # >18h AND <2% = genuinely dead
                    rejection_reason = f"DEAD_TOKEN: {token_age_minutes/60:.1f}h old, {vol_mc_ratio_check:.3f}x vol/MC — no trading activity"
                elif token_age_minutes > 720 and vol_mc_ratio_check < 0.05:  # >12h AND <5% = likely consolidating
                    # Pass through with penalty flag — AI will apply confidence reduction
                    low_volume_consolidation = True
                    logger.info(
                        f"⚠️ [LOW_VOL_CONSOLIDATION] {token_name}: {token_age_minutes/60:.1f}h old, "
                        f"{vol_mc_ratio_check:.3f}x vol/MC — passing to AI with penalty flag"
                    )

            # Handle rejection or acceptance
            if rejection_reason:
                logger.info(f"🚫 PRE-SCREEN BLOCK: {token_name} - {rejection_reason}")
                if retry_system:
                    retry_system.record_rejection(token_data, rejection_reason)
            else:
                # Token passed all pre-screening checks
                vol_mc_ratio = volume_24h/market_cap if market_cap > 0 else 0
                liq_mc_ratio = liquidity/market_cap if market_cap > 0 else 0

                if low_volume_consolidation:
                    token['low_volume_consolidation'] = True  # AI scoring will apply -20% confidence penalty
                
                if market_cap >= 150000 and market_cap <= 400000:
                    logger.info(f"🎯 SWEET SPOT SUCCESS: {token_name} - MC=${market_cap:,.0f}, Vol/MC: {vol_mc_ratio:.1f}x, Age: {token_age_minutes:.1f}m - EXACTLY THE B2F WINDOW!")
                else:
                    logger.info(f"✅ PRE-SCREEN PASS: {token_name} - Volume/MC: {vol_mc_ratio:.1f}x, Liquidity/MC: {liq_mc_ratio:.1f}%")
                filtered_tokens.append(token)
        
        logger.info(f"📊 Volume pre-screening: {len(tokens)} → {len(filtered_tokens)} tokens passed")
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
        
        # Apply volume ratio pre-screening with retry system to filter out obvious pump & dumps
        volume_filtered_tokens = self.apply_volume_ratio_prescreening_with_retry(age_filtered_tokens)
        logger.info(f"Volume pre-screening: {len(age_filtered_tokens)} → {len(volume_filtered_tokens)} tokens")
        
        # METRICS: Track volume passed count for accurate hourly reports
        self.last_volume_passed_count = len(volume_filtered_tokens)
        
        normalized_tokens = []
        
        for token in volume_filtered_tokens:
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
                
                # 🔥 CRITICAL FIX (Jan 12, 2026): Calculate age properly with ms detection
                if normalized["created_at"]:
                    try:
                        created_at_raw = normalized["created_at"]
                        # Detect milliseconds (> year 2001 in ms = 1e12)
                        if created_at_raw > 1e12:
                            created_at_seconds = created_at_raw / 1000
                        else:
                            created_at_seconds = created_at_raw
                        
                        current_time = time.time()
                        age_seconds = max(0, current_time - created_at_seconds)  # Clamp to >= 0
                        age_minutes = age_seconds / 60
                        age_hours = age_seconds / 3600
                        
                        normalized["age_hours"] = age_hours
                        normalized["token_age_minutes"] = age_minutes  # 🔥 Critical for entry_gates
                    except Exception as e:
                        logger.warning(f"Age calculation error for {normalized.get('name', 'Unknown')}: {e}")
                        normalized["age_hours"] = 0
                        normalized["token_age_minutes"] = 0
                else:
                    normalized["age_hours"] = 0
                    normalized["token_age_minutes"] = 0
                
                # Add real volume data from API response
                normalized["vol_5min"] = float(token.get("volume_5m", 0))  # Use actual 5-minute volume
                normalized["volume_5min"] = float(token.get("volume_5m", 0))  # Backward compatibility
                normalized["volume_30min_avg"] = float(token.get("volume_30m", 0))  # 30-minute volume for ratio calc
                
                # Carry forward penalty flags set during pre-screening
                if token.get('low_volume_consolidation'):
                    normalized['low_volume_consolidation'] = True  # AI stage will apply -20% confidence penalty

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
        # 🔥 CRITICAL FIX: Memory now contains contract addresses only (not token names)
        try:
            from token_memory_utils import load_discovered_token_memory
            discovered_memory = load_discovered_token_memory()
            processed_addresses = set(discovered_memory.keys())  # These are contract addresses now
            logger.info(f"📚 Loaded {len(processed_addresses)} already-processed token addresses from memory")
        except Exception as e:
            logger.warning(f"Failed to load token memory: {e}")
            processed_addresses = set()
        
        # Load retry system for smart cooldowns
        try:
            from token_retry_system import retry_system
            retry_stats = retry_system.get_retry_stats()
            logger.info(f"🔄 Retry system: {retry_stats['active_retries']} ready, {retry_stats['awaiting_retry']} cooling down, {retry_stats['permanently_blocked']} blocked")
        except Exception as e:
            logger.warning(f"Failed to load retry system: {e}")
            retry_system = None
        
        # Get pre-filtered tokens from Solana Tracker
        raw_tokens = self.search_filtered_tokens()
        
        if not raw_tokens:
            logger.warning("No tokens returned from Solana Tracker API")
            self.last_discovery_count = 0
            self.last_volume_passed_count = 0
            return []
        
        # METRICS: Track actual discovery count (before any filtering)
        self.last_discovery_count = len(raw_tokens)
        
        # Normalize the data (includes age + volume filtering)
        normalized_tokens = self.normalize_token_data(raw_tokens)
        
        # IMPROVED DISCOVERY: Mix new tokens + re-evaluation of old tokens
        new_tokens = []
        re_eval_tokens = []
        
        for token in normalized_tokens:
            token_name = token.get('name', '')
            token_address = token.get('address', '')
            
            # Check if token was seen before (by CONTRACT ADDRESS only)
            # 🔥 CRITICAL FIX: Only check contract address, NOT token name
            is_previously_seen = (token_address in processed_addresses or 
                                self._is_address_processed(token_address))
            
            if not is_previously_seen:
                # Completely new token - always process
                token['is_reevaluation'] = False
                new_tokens.append(token)
            else:
                # Previously seen token - add to re-evaluation candidates
                # USER REQUIREMENT: Process ALL tokens in batch - no artificial limits!
                # This ensures promising tokens like Bjorn aren't skipped
                token['is_reevaluation'] = True
                re_eval_tokens.append(token)
        
        # Combine new tokens + re-evaluation tokens
        final_tokens = new_tokens + re_eval_tokens
        
        # Log enhanced discovery results
        original_count = len(normalized_tokens)
        new_count = len(new_tokens)
        re_eval_count = len(re_eval_tokens)
        total_processing = len(final_tokens)
        
        logger.info(f"🔍 ENHANCED DISCOVERY RESULTS:")
        logger.info(f"   API returned: {original_count} tokens")
        logger.info(f"   NEW tokens: {new_count} tokens")
        logger.info(f"   Re-evaluation candidates: {re_eval_count} tokens")
        logger.info(f"   TOTAL for processing: {total_processing} tokens")
        
        # Log results for both new and re-evaluation
        if final_tokens:
            logger.info(f"✅ Found {total_processing} tokens for processing (NEW + RE-EVAL)!")
            
            # Show top results
            for i, token in enumerate(final_tokens[:3]):
                token_type = "NEW" if token in new_tokens else "RE-EVAL"
                logger.info(f"{token_type} Token {i+1}: {token['name']} ({token['symbol']}) - "
                          f"Age: {token['age_hours']:.1f}h, "
                          f"Market Cap: ${token['market_cap']:,.0f}, "
                          f"Liquidity: ${token['liquidity']:,.0f}")
        else:
            logger.warning("❌ No tokens found for processing")
        
        return final_tokens
    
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
        DISABLED: DexScreener fallback disabled for Pump.fun-only strategy.
        
        Reason: Cannot verify Pump.fun provenance with 100% certainty using
        DexScreener metadata alone (vanity address spoofing theoretical risk).
        
        Only Solana Tracker API with "dex":"pump" parameter provides guaranteed
        Pump.fun-only filtering at the source.
        """
        logger.warning("⚠️ DexScreener fallback DISABLED - Pump.fun-only strategy active")
        logger.info("🎯 Only Solana Tracker API with dex:pump parameter is used")
        logger.info("💡 If Solana Tracker is down, wait for it to recover for guaranteed Pump.fun tokens")
        return []
    
    def _fallback_dexscreener_discovery_DISABLED(self) -> List[Dict[str, Any]]:
        """
        DISABLED FALLBACK - Kept for reference only.
        Fallback discovery using DexScreener API when Solana Tracker fails.
        Applies the same sweet spot filters to DexScreener trending tokens.
        """
        try:
            logger.info("🔄 FALLBACK: Using DexScreener trending API for token discovery")
            logger.info("🛡️ Using Cloudscraper to bypass Cloudflare protection")
            
            # Get trending tokens from DexScreener using cloudscraper (bypasses Cloudflare)
            trending_url = "https://api.dexscreener.com/latest/dex/trending"
            
            response = self.dex_scraper.get(trending_url, timeout=30)
            
            if response.status_code != 200:
                logger.error(f"DexScreener trending API error {response.status_code}: {response.text}")
                return []
            
            trending_data = response.json()
            
            # Extract Solana pairs - PUMP.FUN ONLY
            solana_pairs = []
            for pair in trending_data.get("pairs", []):
                if pair.get("chainId") == "solana":
                    # 🎯 PUMP.FUN ONLY: Filter for pump.fun/pumpswap tokens
                    # Use SAME logic as lock detection for consistency
                    dex_id = str(pair.get("dexId", "")).lower()
                    token_address = str(pair.get("baseToken", {}).get("address", ""))
                    
                    # Check 1: Active Pump.fun tokens
                    is_pump_fun = dex_id in ['pump', 'pumpswap', 'pump.fun']
                    
                    # Check 2: Graduated Pump.fun tokens (Raydium with "pump" address suffix)
                    is_graduated_pump = (dex_id == 'raydium' and token_address.endswith('pump'))
                    
                    if not (is_pump_fun or is_graduated_pump):
                        # Skip non-Pump.fun tokens
                        continue
                    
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
        logger.warning("BirdEye fallback not implemented, returning empty list")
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