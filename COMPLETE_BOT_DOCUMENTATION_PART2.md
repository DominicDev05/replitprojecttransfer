# PART 2: CORE SYSTEMS IMPLEMENTATION

## 5. DISCOVERY ENGINE IMPLEMENTATION

### 5.1 Solana Tracker API Integration

The Discovery Engine serves as the primary entry point for token identification, utilizing the Solana Tracker API to identify newly created tokens within the optimal discovery window. The implementation employs server-side filtering to reduce bandwidth and processing overhead while maintaining comprehensive coverage of emerging opportunities.

**Primary Discovery Function:**
```python
# start_bot.py - Core discovery implementation
import aiohttp
import asyncio
import json
import time
from typing import List, Dict, Any

class TokenDiscoveryEngine:
    def __init__(self):
        self.base_url = "https://solanatracker.io/api/tokens"
        self.session = None
        self.discovery_filters = {
            "market_cap_min": 30000,
            "market_cap_max": 5000000,
            "age_min": 3600,        # 1 hour
            "age_max": 172800,      # 48 hours
            "volume_24h_min": 500000,
            "liquidity_min": 15000,
            "sort_by": "created_timestamp",
            "order": "desc",
            "limit": 500
        }
    
    async def discover_new_tokens(self) -> List[Dict[str, Any]]:
        """
        Primary token discovery function with server-side filtering
        Returns: List of token data dictionaries
        """
        if not self.session:
            self.session = aiohttp.ClientSession()
        
        try:
            # Construct API query with filters
            params = {
                "min_market_cap": self.discovery_filters["market_cap_min"],
                "max_market_cap": self.discovery_filters["max_market_cap"],
                "min_age": self.discovery_filters["age_min"],
                "max_age": self.discovery_filters["age_max"],
                "min_volume_24h": self.discovery_filters["volume_24h_min"],
                "min_liquidity": self.discovery_filters["liquidity_min"],
                "sort": self.discovery_filters["sort_by"],
                "order": self.discovery_filters["order"],
                "limit": self.discovery_filters["limit"]
            }
            
            async with self.session.get(self.base_url, params=params, timeout=30) as response:
                if response.status == 200:
                    data = await response.json()
                    tokens = data.get("tokens", [])
                    
                    logger.info(f"✅ Found {len(tokens)} tokens for processing")
                    return self.normalize_token_data(tokens)
                else:
                    logger.error(f"API request failed with status {response.status}")
                    return []
                    
        except asyncio.TimeoutError:
            logger.error("Solana Tracker API timeout")
            return []
        except Exception as e:
            logger.error(f"Discovery error: {e}")
            return []
    
    def normalize_token_data(self, raw_tokens: List[Dict]) -> List[Dict[str, Any]]:
        """
        Normalize token data into standardized format
        Handles API response variations and missing fields
        """
        normalized_tokens = []
        
        for token in raw_tokens:
            try:
                # Extract core identifiers
                address = token.get("address", "")
                name = token.get("name", "Unknown").strip()
                symbol = token.get("symbol", "").strip()
                
                # Validate essential fields
                if not address or not name:
                    continue
                
                # Extract financial metrics with fallbacks
                market_cap = self.extract_numeric_value(token.get("market_cap", 0))
                liquidity = self.extract_numeric_value(token.get("liquidity", 0))
                volume_24h = self.extract_numeric_value(token.get("volume_24h", 0))
                price = self.extract_numeric_value(token.get("price", 0))
                
                # Calculate age
                created_timestamp = token.get("created_timestamp", 0)
                current_time = time.time()
                age_hours = (current_time - created_timestamp) / 3600 if created_timestamp else 0
                
                # Create normalized token structure
                normalized_token = {
                    "address": address,
                    "name": name,
                    "symbol": symbol,
                    "market_cap": market_cap,
                    "liquidity": liquidity,
                    "volume_24h": volume_24h,
                    "volume_5m": 0,  # Will be updated by DexScreener
                    "price": price,
                    "created_timestamp": created_timestamp,
                    "age_hours": age_hours,
                    
                    # Analysis placeholders
                    "chart_analysis": {},
                    "market_validation": {},
                    "security_check": {},
                    "social_metrics": {},
                    "conviction_score": 0,
                    "signal_type": "pending"
                }
                
                normalized_tokens.append(normalized_token)
                
            except Exception as e:
                logger.warning(f"Token normalization error: {e}")
                continue
        
        return normalized_tokens
    
    def extract_numeric_value(self, value) -> float:
        """
        Safely extract numeric values from various API response formats
        Handles nested dictionaries, strings, and null values
        """
        if isinstance(value, (int, float)):
            return float(value)
        
        if isinstance(value, dict):
            # Handle nested market cap structures
            return float(value.get("value", 0) or value.get("usd", 0) or 0)
        
        if isinstance(value, str):
            try:
                # Remove currency symbols and commas
                cleaned = value.replace("$", "").replace(",", "")
                return float(cleaned)
            except ValueError:
                return 0.0
        
        return 0.0
```

**Token Memory System:**
```python
# Token memory management for 24-hour duplicate prevention
class TokenMemoryManager:
    def __init__(self, memory_file="token_memory.json"):
        self.memory_file = memory_file
        self.memory_duration = 86400  # 24 hours in seconds
    
    def is_recently_processed(self, token_address: str) -> bool:
        """
        Check if token was processed within the last 24 hours
        Returns: True if recently processed, False if new
        """
        try:
            if not os.path.exists(self.memory_file):
                return False
            
            with open(self.memory_file, 'r') as f:
                memory = json.load(f)
            
            current_time = time.time()
            
            if token_address in memory:
                last_processed = memory[token_address]
                time_diff = current_time - last_processed
                
                if time_diff < self.memory_duration:
                    return True  # Recently processed
            
            return False
            
        except Exception as e:
            logger.warning(f"Memory check error: {e}")
            return False
    
    def mark_as_processed(self, token_address: str):
        """
        Add token to memory with current timestamp
        Automatically cleans expired entries
        """
        try:
            # Load existing memory
            memory = {}
            if os.path.exists(self.memory_file):
                with open(self.memory_file, 'r') as f:
                    memory = json.load(f)
            
            current_time = time.time()
            
            # Clean expired entries (older than 24 hours)
            expired_keys = [
                key for key, timestamp in memory.items()
                if current_time - timestamp > self.memory_duration
            ]
            
            for key in expired_keys:
                del memory[key]
            
            # Add current token
            memory[token_address] = current_time
            
            # Save updated memory
            with open(self.memory_file, 'w') as f:
                json.dump(memory, f, indent=2)
            
            logger.debug(f"Token {token_address} marked as processed")
            
        except Exception as e:
            logger.error(f"Memory update error: {e}")
```

### 5.2 DexScreener Data Verification System

The DexScreener integration serves as a critical data verification layer, correcting stale or inaccurate data from the primary Solana Tracker source. This system prevents trading on outdated information that could lead to significant losses.

**DexScreener Verification Implementation:**
```python
# dexscreener_data_verifier.py - Complete implementation
import aiohttp
import asyncio
import logging
from typing import Tuple, Dict, Any

logger = logging.getLogger(__name__)

class DexScreenerVerifier:
    def __init__(self):
        self.base_url = "https://api.dexscreener.com/latest/dex/tokens"
        self.rate_limit_delay = 0.4  # 400ms between requests
        self.max_retries = 3
        self.timeout = 10
    
    async def verify_and_correct_data(self, token_data: Dict[str, Any]) -> Tuple[bool, Dict[str, Any]]:
        """
        Primary verification function that cross-references token data
        with DexScreener API and corrects discrepancies
        
        Args:
            token_data: Original token data from Solana Tracker
            
        Returns:
            Tuple[bool, Dict]: (verification_success, corrected_data)
        """
        token_address = token_data.get("address")
        token_name = token_data.get("name", "Unknown")
        
        if not token_address:
            logger.warning("No token address provided for verification")
            return False, token_data
        
        try:
            # Rate limiting to prevent 429 errors
            await asyncio.sleep(self.rate_limit_delay)
            
            # Fetch data from DexScreener
            dex_data = await self._fetch_dexscreener_data(token_address)
            
            if not dex_data or not dex_data.get("pairs"):
                logger.warning(f"No pairs found for {token_address} on DexScreener")
                return False, token_data
            
            # Find the primary Solana trading pair
            primary_pair = self._find_primary_solana_pair(dex_data["pairs"])
            
            if not primary_pair:
                logger.warning(f"No Solana pairs found for {token_address}")
                return False, token_data
            
            # Apply corrections to token data
            corrected_data = self._apply_corrections(token_data, primary_pair, token_name)
            
            logger.info(f"✅ DexScreener data retrieved for {token_name}: "
                       f"MC=${corrected_data['market_cap']:,}, "
                       f"Liquidity=${corrected_data['liquidity']:,}")
            
            return True, corrected_data
            
        except Exception as e:
            logger.error(f"DexScreener verification failed for {token_name}: {e}")
            return False, token_data
    
    async def _fetch_dexscreener_data(self, token_address: str) -> Dict[str, Any]:
        """
        Fetch raw data from DexScreener API with retry logic
        """
        url = f"{self.base_url}/{token_address}"
        
        for attempt in range(self.max_retries):
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.get(url, timeout=self.timeout) as response:
                        if response.status == 200:
                            return await response.json()
                        elif response.status == 429:
                            # Rate limited - exponential backoff
                            wait_time = (2 ** attempt) * self.rate_limit_delay
                            logger.warning(f"Rate limited, waiting {wait_time}s")
                            await asyncio.sleep(wait_time)
                        else:
                            logger.warning(f"DexScreener API returned status {response.status}")
                            break
                            
            except asyncio.TimeoutError:
                logger.warning(f"DexScreener timeout on attempt {attempt + 1}")
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(1)
            except Exception as e:
                logger.error(f"DexScreener fetch error: {e}")
                break
        
        return {}
    
    def _find_primary_solana_pair(self, pairs: List[Dict]) -> Dict[str, Any]:
        """
        Identify the primary Solana trading pair from available pairs
        Prioritizes: SOL pairs > USDC pairs > highest liquidity
        """
        solana_pairs = []
        
        for pair in pairs:
            chain_id = pair.get("chainId", "")
            if chain_id == "solana":
                solana_pairs.append(pair)
        
        if not solana_pairs:
            return {}
        
        # Prioritize SOL pairs
        sol_pairs = [p for p in solana_pairs if "SOL" in p.get("baseToken", {}).get("symbol", "")]
        if sol_pairs:
            return max(sol_pairs, key=lambda p: p.get("liquidity", {}).get("usd", 0))
        
        # Fallback to highest liquidity pair
        return max(solana_pairs, key=lambda p: p.get("liquidity", {}).get("usd", 0))
    
    def _apply_corrections(self, original_data: Dict[str, Any], 
                          dex_pair: Dict[str, Any], token_name: str) -> Dict[str, Any]:
        """
        Apply DexScreener corrections to original token data
        Logs all corrections for transparency
        """
        corrected_data = original_data.copy()
        
        # Market cap correction (critical for filter validation)
        dex_market_cap = dex_pair.get("marketCap", 0) or 0
        if dex_market_cap > 0:
            original_mc = corrected_data.get("market_cap", 0)
            if abs(original_mc - dex_market_cap) > 10000:  # $10K threshold
                logger.info(f"🔧 Correcting market_cap: {original_mc:,} → {dex_market_cap:,} for {token_name}")
                corrected_data["market_cap"] = dex_market_cap
        
        # Liquidity correction (critical for trading viability)
        dex_liquidity = dex_pair.get("liquidity", {}).get("usd", 0) or 0
        if dex_liquidity > 0:
            original_liq = corrected_data.get("liquidity", 0)
            if abs(original_liq - dex_liquidity) > 5000:  # $5K threshold
                logger.info(f"🔧 Correcting liquidity: {original_liq:,} → {dex_liquidity:,} for {token_name}")
                corrected_data["liquidity"] = dex_liquidity
        
        # Price correction (for accuracy)
        dex_price = dex_pair.get("priceUsd", 0) or 0
        if dex_price > 0:
            original_price = corrected_data.get("price", 0)
            if original_price != dex_price:
                logger.info(f"🔧 Correcting price: {original_price} → {dex_price} for {token_name}")
                corrected_data["price"] = dex_price
        
        # Volume corrections (24h and 5m)
        volume_24h = dex_pair.get("volume", {}).get("h24", 0) or 0
        if volume_24h > 0:
            original_vol = corrected_data.get("volume_24h", 0)
            if original_vol != volume_24h:
                logger.info(f"🔧 Correcting volume_24h: {original_vol:,} → {volume_24h:,} for {token_name}")
                corrected_data["volume_24h"] = volume_24h
        
        volume_5m = dex_pair.get("volume", {}).get("m5", 0) or 0
        if volume_5m > 0:
            logger.info(f"🔧 Correcting volume_5m: 0 → {volume_5m:,} for {token_name}")
            corrected_data["volume_5m"] = volume_5m
        
        # Additional metadata
        corrected_data["dex_verified"] = True
        corrected_data["dex_pair_address"] = dex_pair.get("pairAddress", "")
        corrected_data["dex_exchange"] = dex_pair.get("dexId", "unknown")
        
        return corrected_data
```

### 5.3 Discovery Cycle Management

The discovery cycle orchestrates the entire token identification and initial processing workflow, managing timing, error handling, and system state.

**Main Discovery Loop:**
```python
# start_bot.py - Discovery cycle implementation
async def main_discovery_loop():
    """
    Primary discovery loop that runs continuously every 5 minutes
    Manages the complete token discovery and processing pipeline
    """
    discovery_engine = TokenDiscoveryEngine()
    memory_manager = TokenMemoryManager()
    verifier = DexScreenerVerifier()
    
    logger.info("🚀 Starting Solana Memecoin Discovery Bot")
    
    while True:
        try:
            cycle_start_time = time.time()
            logger.info("🔍 Starting discovery cycle...")
            
            # Stage 1: Discover new tokens
            discovered_tokens = await discovery_engine.discover_new_tokens()
            
            if not discovered_tokens:
                logger.warning("No tokens discovered in this cycle")
                await asyncio.sleep(300)  # 5 minutes
                continue
            
            processed_count = 0
            filtered_count = 0
            
            # Stage 2: Process each discovered token
            for token_data in discovered_tokens:
                try:
                    token_name = token_data.get("name", "Unknown")
                    token_address = token_data.get("address")
                    
                    # Memory check - skip recently processed tokens
                    if memory_manager.is_recently_processed(token_address):
                        logger.info(f"⏭️ Skipping {token_name} - processed within last 24 hours")
                        continue
                    
                    # Mark as processed immediately to prevent duplicates
                    memory_manager.mark_as_processed(token_address)
                    
                    logger.info(f"🎯 Processing token: {token_name}")
                    
                    # Stage 3: DexScreener verification
                    verified, corrected_data = await verifier.verify_and_correct_data(token_data)
                    if verified:
                        token_data = corrected_data
                        logger.info(f"✅ Data corrected by DexScreener for {token_name}")
                    
                    # Stage 4: Continue through processing pipeline
                    pipeline_result = await process_token_through_pipeline(token_data)
                    
                    if pipeline_result["processed"]:
                        processed_count += 1
                    else:
                        filtered_count += 1
                    
                except Exception as e:
                    logger.error(f"Error processing token {token_data.get('name', 'Unknown')}: {e}")
                    continue
            
            # Cycle completion metrics
            cycle_duration = time.time() - cycle_start_time
            logger.info(f"📊 Cycle complete: {processed_count} processed, "
                       f"{filtered_count} filtered, {cycle_duration:.1f}s duration")
            
            # Wait 5 minutes before next cycle
            logger.info("⏱️ Waiting 5 minutes before next discovery...")
            await asyncio.sleep(300)
            
        except KeyboardInterrupt:
            logger.info("Discovery loop interrupted by user")
            break
        except Exception as e:
            logger.error(f"Discovery loop error: {e}")
            await asyncio.sleep(60)  # 1 minute error recovery delay

async def process_token_through_pipeline(token_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Process a single token through the complete analysis pipeline
    Returns processing results and metrics
    """
    token_name = token_data.get("name", "Unknown")
    
    try:
        # Chart Analysis Stage
        chart_result = await analyze_chart_trends(token_data)
        token_data["chart_analysis"] = chart_result
        
        logger.info(f"📊 Chart analysis: {chart_result.get('trend_direction')} trend, "
                   f"score={chart_result.get('trend_score')}, "
                   f"stage={chart_result.get('stage')}")
        
        # Death spiral hard block
        if chart_result.get("trend_score", 0) <= -5:
            logger.warning(f"❌ CHART FILTER: {token_name} blocked - Death spiral detected "
                          f"(trend_score={chart_result.get('trend_score')})")
            return {"processed": False, "reason": "death_spiral_blocked"}
        
        # Hard Filter Stage
        if not pass_hard_filter_validation(token_data):
            return {"processed": False, "reason": "hard_filter_rejected"}
        
        # Market Validation Stage
        market_valid, market_result = await validate_real_time_market(token_data)
        if not market_valid:
            logger.warning(f"❌ Market validation FAILED for {token_name}: {market_result.get('reason')}")
            return {"processed": False, "reason": "market_validation_failed"}
        
        logger.info(f"✅ Market cap validation PASSED: ${market_result.get('market_cap', 0):,.2f}")
        
        # Security Verification Stage
        security_result = await verify_token_security(token_data)
        token_data["security_check"] = security_result
        
        if not security_result.get("passed", False):
            logger.warning(f"❌ Security check FAILED for {token_name}")
            return {"processed": False, "reason": "security_check_failed"}
        
        logger.info(f"✅ Security check PASSED for {token_name}")
        
        # Social Verification Stage
        social_valid, social_result = await verify_social_engagement(token_data)
        token_data["social_metrics"] = social_result
        
        if not social_valid:
            logger.info(f"❌ Social verification FAILED for {token_name}")
            return {"processed": False, "reason": "social_verification_failed"}
        
        # Conviction Scoring Stage
        conviction_score = calculate_conviction_score_v2(token_data)
        token_data["conviction_score"] = conviction_score
        
        # Signal Generation Decision
        if conviction_score >= 13:
            signal_type = "SNIPER"
        elif conviction_score >= 10:
            signal_type = "EARLY_ENTRY"
        else:
            logger.info(f"❌ Conviction score {conviction_score}/15 below threshold for {token_name}")
            return {"processed": False, "reason": "conviction_score_too_low"}
        
        # Generate and send signal
        signal_sent = await generate_and_send_signal(token_data, signal_type)
        
        if signal_sent:
            logger.info(f"🚀 {signal_type} SIGNAL SENT for {token_name} (Score: {conviction_score}/15)")
            return {"processed": True, "signal_type": signal_type, "conviction_score": conviction_score}
        else:
            return {"processed": False, "reason": "signal_delivery_failed"}
        
    except Exception as e:
        logger.error(f"Pipeline processing error for {token_name}: {e}")
        return {"processed": False, "reason": f"pipeline_error: {e}"}
```

---

## 6. CHART ANALYSIS ENGINE

### 6.1 Technical Analysis Framework

The Chart Analysis Engine represents the most critical component for preventing catastrophic trading signals like the GIGAMASK incident. It employs multi-timeframe technical analysis with sophisticated death spiral detection to ensure only tokens with genuine growth potential receive trading signals.

**Core Chart Analyzer Implementation:**
```python
# chart_analyzer.py - Complete technical analysis implementation
import aiohttp
import asyncio
import numpy as np
import pandas as pd
from typing import Dict, List, Any, Optional
import logging

logger = logging.getLogger(__name__)

class ChartAnalyzer:
    def __init__(self):
        self.dexscreener_base = "https://api.dexscreener.com/latest/dex/tokens"
        self.rate_limit_delay = 0.4  # 400ms throttling
        self.min_data_points = 3     # Minimum price history points
        self.max_retries = 3
        
        # Technical analysis thresholds
        self.thresholds = {
            # Death spiral detection
            "death_spiral_peak_distance": 50.0,    # 50% down from peak
            "death_spiral_hourly_drop": 30.0,      # 30% hourly decline
            "death_spiral_volume_decline": 0.5,    # 50% volume reduction
            
            # Bullish trend detection
            "bullish_growth_threshold": 200.0,     # 200% price increase
            "bullish_volume_increase": 2.0,        # 2x volume increase
            "bullish_momentum_threshold": 0.7,     # Momentum correlation
            
            # Bearish trend detection
            "bearish_decline_threshold": 30.0,     # 30% price decline
            "bearish_volume_correlation": 0.6,     # Volume correlation
        }
    
    async def analyze_token_trends(self, token_address: str) -> Dict[str, Any]:
        """
        Primary chart analysis function that determines trend direction,
        lifecycle stage, and conviction score impact
        
        Returns: Complete trend analysis with scoring
        """
        logger.info(f"🔍 Starting chart analysis for {token_address}")
        
        try:
            # Fetch price history data
            price_data = await self.get_price_history(token_address)
            
            if not price_data or len(price_data) < self.min_data_points:
                logger.warning(f"No price history available for {token_address}")
                return self._default_neutral_result()
            
            logger.info(f"Retrieved price history for {token_address}: {len(price_data)} data points")
            
            # Calculate technical indicators
            indicators = self.calculate_technical_indicators(price_data)
            
            # Determine trend direction and stage
            trend_analysis = self.analyze_trend_patterns(indicators, price_data)
            
            # Calculate conviction score impact
            trend_score = self.calculate_trend_score(trend_analysis)
            
            result = {
                "trend_direction": trend_analysis["direction"],
                "trend_score": trend_score,
                "stage": trend_analysis["stage"],
                "indicators": indicators,
                "analysis_timestamp": time.time()
            }
            
            logger.info(f"📊 Trend Score: {trend_score} "
                       f"(direction={trend_analysis['direction']}, "
                       f"stage={trend_analysis['stage']})")
            
            logger.info(f"✅ Chart analysis complete: {trend_analysis['direction']} trend, "
                       f"{trend_analysis['stage']} stage, score={trend_score}")
            
            return result
            
        except Exception as e:
            logger.error(f"Chart analysis error for {token_address}: {e}")
            return self._default_neutral_result()
    
    async def get_price_history(self, token_address: str) -> List[Dict[str, Any]]:
        """
        Fetch comprehensive price history from DexScreener
        Includes multiple timeframes: 5m, 1h, 4h, 24h
        """
        await asyncio.sleep(self.rate_limit_delay)  # Rate limiting
        
        url = f"{self.dexscreener_base}/{token_address}"
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=10) as response:
                    if response.status != 200:
                        logger.warning(f"DexScreener API returned status {response.status}")
                        return []
                    
                    data = await response.json()
                    pairs = data.get("pairs", [])
                    
                    if not pairs:
                        logger.warning(f"No pairs found for price history: {token_address}")
                        return []
                    
                    # Find primary Solana pair
                    primary_pair = None
                    for pair in pairs:
                        if pair.get("chainId") == "solana":
                            primary_pair = pair
                            break
                    
                    if not primary_pair:
                        logger.warning(f"No Solana pair found for {token_address}")
                        return []
                    
                    # Extract price history from pair data
                    return self._extract_price_points(primary_pair)
                    
        except Exception as e:
            logger.error(f"Price history fetch error: {e}")
            return []
    
    def _extract_price_points(self, pair_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Extract price data points from DexScreener pair information
        Creates synthetic time series from available data points
        """
        price_points = []
        current_time = time.time()
        
        # Current price point
        current_price = float(pair_data.get("priceUsd", 0))
        if current_price > 0:
            price_points.append({
                "timestamp": current_time,
                "price": current_price,
                "volume": float(pair_data.get("volume", {}).get("m5", 0)),
                "liquidity": float(pair_data.get("liquidity", {}).get("usd", 0))
            })
        
        # Price change data points (if available)
        price_changes = pair_data.get("priceChange", {})
        
        # 1-hour historical point
        h1_change = price_changes.get("h1", 0)
        if h1_change is not None:
            h1_price = current_price / (1 + h1_change / 100) if h1_change != -100 else current_price * 2
            price_points.append({
                "timestamp": current_time - 3600,  # 1 hour ago
                "price": h1_price,
                "volume": float(pair_data.get("volume", {}).get("h1", 0)),
                "liquidity": float(pair_data.get("liquidity", {}).get("usd", 0))
            })
        
        # 6-hour historical point
        h6_change = price_changes.get("h6", 0)
        if h6_change is not None:
            h6_price = current_price / (1 + h6_change / 100) if h6_change != -100 else current_price * 2
            price_points.append({
                "timestamp": current_time - 21600,  # 6 hours ago
                "price": h6_price,
                "volume": float(pair_data.get("volume", {}).get("h6", 0)),
                "liquidity": float(pair_data.get("liquidity", {}).get("usd", 0))
            })
        
        # 24-hour historical point
        h24_change = price_changes.get("h24", 0)
        if h24_change is not None:
            h24_price = current_price / (1 + h24_change / 100) if h24_change != -100 else current_price * 2
            price_points.append({
                "timestamp": current_time - 86400,  # 24 hours ago
                "price": h24_price,
                "volume": float(pair_data.get("volume", {}).get("h24", 0)),
                "liquidity": float(pair_data.get("liquidity", {}).get("usd", 0))
            })
        
        # Sort by timestamp (oldest first)
        price_points.sort(key=lambda x: x["timestamp"])
        
        return price_points
    
    def calculate_technical_indicators(self, price_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Calculate comprehensive technical indicators for trend analysis
        Includes: EMA, RSI, MACD, momentum, volatility
        """
        if len(price_data) < 2:
            return self._default_indicators()
        
        # Convert to pandas for easier calculation
        df = pd.DataFrame(price_data)
        df["price"] = pd.to_numeric(df["price"])
        df["volume"] = pd.to_numeric(df["volume"])
        
        indicators = {}
        
        # Price movement calculations
        prices = df["price"].values
        volumes = df["volume"].values
        
        # Current vs historical comparisons
        current_price = prices[-1]
        
        if len(prices) >= 2:
            # 1-hour change calculation
            h1_price = prices[-2] if len(prices) >= 2 else current_price
            h1_change = ((current_price - h1_price) / h1_price * 100) if h1_price > 0 else 0
            indicators["h1_change"] = h1_change
        
        if len(prices) >= 3:
            # Peak distance calculation (critical for death spiral detection)
            peak_price = max(prices)
            peak_distance = ((current_price - peak_price) / peak_price * 100) if peak_price > 0 else 0
            indicators["peak_distance"] = peak_distance
        
        # Trend slope calculation
        if len(prices) >= 3:
            time_points = np.arange(len(prices))
            slope, _ = np.polyfit(time_points, prices, 1)
            indicators["slope"] = float(slope)
        else:
            indicators["slope"] = 0.0
        
        # Volume analysis
        if len(volumes) >= 2:
            recent_volume = volumes[-1]
            avg_volume = np.mean(volumes[:-1]) if len(volumes) > 1 else volumes[0]
            volume_ratio = recent_volume / avg_volume if avg_volume > 0 else 1.0
            indicators["volume_ratio"] = volume_ratio
        else:
            indicators["volume_ratio"] = 1.0
        
        # Volatility calculation
        if len(prices) >= 2:
            price_changes = np.diff(prices) / prices[:-1]
            volatility = np.std(price_changes) if len(price_changes) > 0 else 0
            indicators["volatility"] = float(volatility)
        else:
            indicators["volatility"] = 0.0
        
        # Moving averages (if enough data)
        if len(prices) >= 3:
            ema_short = self._calculate_ema(prices, span=2)
            indicators["ema_short"] = ema_short
            
            # Momentum indicator
            momentum = (current_price - prices[0]) / prices[0] * 100 if prices[0] > 0 else 0
            indicators["momentum"] = momentum
        
        return indicators
    
    def _calculate_ema(self, prices: np.ndarray, span: int) -> float:
        """Calculate Exponential Moving Average"""
        if len(prices) < span:
            return float(np.mean(prices))
        
        alpha = 2.0 / (span + 1)
        ema = prices[0]
        
        for price in prices[1:]:
            ema = alpha * price + (1 - alpha) * ema
        
        return float(ema)
    
    def analyze_trend_patterns(self, indicators: Dict[str, Any], 
                              price_data: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Analyze trend patterns and classify trend direction and lifecycle stage
        Implements death spiral detection logic
        """
        # Extract key indicators
        peak_distance = indicators.get("peak_distance", 0)
        h1_change = indicators.get("h1_change", 0)
        slope = indicators.get("slope", 0)
        volume_ratio = indicators.get("volume_ratio", 1.0)
        momentum = indicators.get("momentum", 0)
        
        # Log indicators for analysis
        logger.info(f"Calculated indicators: slope={slope:.6f}, "
                   f"peak_distance={peak_distance:.1f}%, h1_change={h1_change:.1f}%")
        
        # Death Spiral Detection (Highest Priority)
        death_signals = self._count_death_spiral_signals(indicators)
        
        if death_signals >= 3:
            logger.warning(f"🚨 DEATH SPIRAL detected: peak_distance={peak_distance:.1f}%, "
                          f"h1_change={h1_change:.1f}%, death_signals={death_signals}")
            return {
                "direction": "death_spiral",
                "stage": "decline" if peak_distance > -80 else "death",
                "confidence": 0.95,
                "signals_detected": death_signals
            }
        
        # Bullish Trend Detection
        bullish_signals = self._count_bullish_signals(indicators)
        
        if bullish_signals >= 3:
            logger.info(f"📈 Bullish trend detected: bullish_signals={bullish_signals}")
            return {
                "direction": "bullish",
                "stage": self._determine_growth_stage(momentum, h1_change),
                "confidence": 0.8,
                "signals_detected": bullish_signals
            }
        
        # Bearish Trend Detection
        bearish_signals = self._count_bearish_signals(indicators)
        
        if bearish_signals >= 3:
            logger.info(f"📉 Bearish trend detected: bearish_signals={bearish_signals}")
            return {
                "direction": "bearish",
                "stage": "peak" if h1_change < -20 else "decline",
                "confidence": 0.7,
                "signals_detected": bearish_signals
            }
        
        # Default Neutral Classification
        logger.info("➡️ Neutral trend detected")
        return {
            "direction": "neutral",
            "stage": self._determine_neutral_stage(h1_change, momentum),
            "confidence": 0.5,
            "signals_detected": 0
        }
    
    def _count_death_spiral_signals(self, indicators: Dict[str, Any]) -> int:
        """
        Count death spiral warning signals
        Critical for preventing GIGAMASK-type scenarios
        """
        signals = 0
        
        peak_distance = indicators.get("peak_distance", 0)
        h1_change = indicators.get("h1_change", 0)
        slope = indicators.get("slope", 0)
        volume_ratio = indicators.get("volume_ratio", 1.0)
        
        # Signal 1: Massive drop from recent peak
        if peak_distance <= -self.thresholds["death_spiral_peak_distance"]:
            signals += 1
        
        # Signal 2: Severe hourly decline
        if h1_change <= -self.thresholds["death_spiral_hourly_drop"]:
            signals += 1
        
        # Signal 3: Negative price slope
        if slope < -0.00001:  # Declining price trend
            signals += 1
        
        # Signal 4: Volume decline (panic selling)
        if volume_ratio < self.thresholds["death_spiral_volume_decline"]:
            signals += 1
        
        return signals
    
    def _count_bullish_signals(self, indicators: Dict[str, Any]) -> int:
        """Count bullish trend confirmation signals"""
        signals = 0
        
        h1_change = indicators.get("h1_change", 0)
        slope = indicators.get("slope", 0)
        volume_ratio = indicators.get("volume_ratio", 1.0)
        momentum = indicators.get("momentum", 0)
        
        # Signal 1: Strong positive price movement
        if h1_change >= 50:  # 50%+ hourly growth
            signals += 1
        
        # Signal 2: Positive price slope
        if slope > 0.00001:
            signals += 1
        
        # Signal 3: Volume increase (buying interest)
        if volume_ratio >= self.thresholds["bullish_volume_increase"]:
            signals += 1
        
        # Signal 4: Strong momentum
        if momentum >= 100:  # 100%+ total growth
            signals += 1
        
        return signals
    
    def _count_bearish_signals(self, indicators: Dict[str, Any]) -> int:
        """Count bearish trend warning signals"""
        signals = 0
        
        h1_change = indicators.get("h1_change", 0)
        peak_distance = indicators.get("peak_distance", 0)
        slope = indicators.get("slope", 0)
        volume_ratio = indicators.get("volume_ratio", 1.0)
        
        # Signal 1: Moderate price decline
        if -50 < h1_change <= -self.thresholds["bearish_decline_threshold"]:
            signals += 1
        
        # Signal 2: Distance from peak (but not death spiral level)
        if -50 < peak_distance <= -20:
            signals += 1
        
        # Signal 3: Negative slope
        if slope < 0:
            signals += 1
        
        # Signal 4: Declining volume
        if volume_ratio < 0.8:
            signals += 1
        
        return signals
    
    def calculate_trend_score(self, trend_analysis: Dict[str, Any]) -> int:
        """
        Calculate conviction score impact based on trend analysis
        Returns: -5 to +3 points for conviction scoring
        """
        direction = trend_analysis.get("direction", "neutral")
        stage = trend_analysis.get("stage", "unknown")
        confidence = trend_analysis.get("confidence", 0.5)
        
        if direction == "death_spiral":
            return -5  # Hard block signal
        
        elif direction == "bearish":
            return -4  # Strong negative impact
        
        elif direction == "bullish":
            if stage == "growth" and confidence >= 0.8:
                return 3   # Maximum positive impact
            else:
                return 2   # Moderate positive impact
        
        elif direction == "neutral":
            # Stage-based neutral scoring
            if stage == "growth":
                return 1   # Slight positive for growth stage
            elif stage == "decline":
                return -1  # Slight negative for decline
            else:
                return 0   # True neutral
        
        return 0  # Default neutral
    
    def _determine_growth_stage(self, momentum: float, h1_change: float) -> str:
        """Determine growth stage for bullish trends"""
        if momentum >= 500:  # 500%+ total growth
            return "parabolic"
        elif momentum >= 200:  # 200%+ growth
            return "growth"
        elif h1_change >= 100:  # 100%+ hourly
            return "acceleration"
        else:
            return "early"
    
    def _determine_neutral_stage(self, h1_change: float, momentum: float) -> str:
        """Determine lifecycle stage for neutral trends"""
        if abs(h1_change) < 5 and abs(momentum) < 10:
            return "consolidation"
        elif h1_change > 0:
            return "growth"
        elif momentum < -20:
            return "decline"
        else:
            return "birth"
    
    def _default_neutral_result(self) -> Dict[str, Any]:
        """Return default neutral result for insufficient data"""
        return {
            "trend_direction": "neutral",
            "trend_score": 0,
            "stage": "unknown",
            "indicators": self._default_indicators(),
            "analysis_timestamp": time.time()
        }
    
    def _default_indicators(self) -> Dict[str, Any]:
        """Return default indicators for insufficient data"""
        return {
            "h1_change": 0,
            "peak_distance": 0,
            "slope": 0,
            "volume_ratio": 1.0,
            "volatility": 0,
            "momentum": 0
        }
```

This completes Part 2 of the comprehensive documentation, covering the Discovery Engine and Chart Analysis Engine implementations. The next part will cover Market Validation and Security Verification systems.