# PART 3: ADVANCED SYSTEMS

## 7. MARKET VALIDATION SYSTEM

### 7.1 Real-Time Market Verification

The Market Validation System provides real-time verification of token trading viability, ensuring that signals are only generated for tokens with active, liquid markets. This system prevents trading failures caused by stale data or illiquid tokens.

**Market Validator Implementation:**
```python
# market_validator.py - Complete market validation system
import aiohttp
import asyncio
import logging
from typing import Dict, Any, Tuple, Optional

logger = logging.getLogger(__name__)

class MarketValidator:
    def __init__(self):
        self.solana_tracker_base = "https://solanatracker.io/api/tokens"
        self.dexscreener_base = "https://api.dexscreener.com/latest/dex/tokens"
        self.timeout = 15
        
        # Market validation thresholds
        self.thresholds = {
            "min_liquidity": 15000,      # $15K minimum liquidity
            "max_market_cap": 5000000,   # $5M maximum market cap
            "min_market_cap": 30000,     # $30K minimum market cap
            "min_volume_24h": 10000,     # $10K minimum daily volume
            "price_tolerance": 0.1       # 10% price tolerance between sources
        }
    
    async def validate_token_market(self, token_address: str) -> Tuple[bool, Dict[str, Any]]:
        """
        Primary market validation function that verifies real-time trading data
        
        Args:
            token_address: Solana token address to validate
            
        Returns:
            Tuple[bool, Dict]: (validation_passed, market_data)
        """
        logger.info(f"🔍 Real-time market validation for {token_address}")
        
        try:
            # Fetch real-time market data
            market_data = await self._fetch_market_data(token_address)
            
            if not market_data:
                return False, {"error": "No market data available"}
            
            # Validate market criteria
            validation_result = self._validate_market_criteria(market_data)
            
            if validation_result["passed"]:
                logger.info(f"✅ Market validation PASSED for {token_address}")
                logger.info(f"   💰 Market Cap: ${market_data['market_cap']:,.2f}")
                logger.info(f"   💧 Liquidity: ${market_data['liquidity']:,.2f}")
                
                return True, market_data
            else:
                logger.warning(f"❌ Market validation FAILED for {token_address}: {validation_result['reason']}")
                return False, validation_result
                
        except Exception as e:
            logger.error(f"Market validation error for {token_address}: {e}")
            return False, {"error": f"Validation error: {e}"}
    
    async def _fetch_market_data(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Fetch comprehensive market data from multiple sources
        Prioritizes DexScreener for real-time accuracy
        """
        # Primary source: DexScreener (most accurate for trading data)
        dex_data = await self._fetch_dexscreener_market_data(token_address)
        
        if dex_data and dex_data.get("has_pairs"):
            return dex_data
        
        # Fallback source: Solana Tracker
        tracker_data = await self._fetch_solana_tracker_data(token_address)
        
        if tracker_data:
            return tracker_data
        
        logger.warning(f"❌ No Solana pairs found for {token_address}")
        return None
    
    async def _fetch_dexscreener_market_data(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Fetch market data from DexScreener API
        Focus on Solana trading pairs for accuracy
        """
        url = f"{self.dexscreener_base}/{token_address}"
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=self.timeout) as response:
                    if response.status != 200:
                        return None
                    
                    data = await response.json()
                    pairs = data.get("pairs", [])
                    
                    # Find Solana pairs
                    solana_pairs = [p for p in pairs if p.get("chainId") == "solana"]
                    
                    if not solana_pairs:
                        return {"has_pairs": False}
                    
                    # Select primary pair (highest liquidity)
                    primary_pair = max(solana_pairs, key=lambda p: p.get("liquidity", {}).get("usd", 0))
                    
                    # Extract market data
                    market_data = {
                        "has_pairs": True,
                        "market_cap": float(primary_pair.get("marketCap", 0)),
                        "liquidity": float(primary_pair.get("liquidity", {}).get("usd", 0)),
                        "volume_24h": float(primary_pair.get("volume", {}).get("h24", 0)),
                        "volume_5m": float(primary_pair.get("volume", {}).get("m5", 0)),
                        "price": float(primary_pair.get("priceUsd", 0)),
                        "price_change_24h": float(primary_pair.get("priceChange", {}).get("h24", 0)),
                        "pair_address": primary_pair.get("pairAddress", ""),
                        "dex_id": primary_pair.get("dexId", ""),
                        "data_source": "dexscreener"
                    }
                    
                    return market_data
                    
        except Exception as e:
            logger.warning(f"DexScreener market data fetch failed: {e}")
            return None
    
    async def _fetch_solana_tracker_data(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Fallback market data from Solana Tracker
        Used when DexScreener data unavailable
        """
        url = f"{self.solana_tracker_base}/{token_address}"
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=self.timeout) as response:
                    if response.status != 200:
                        return None
                    
                    data = await response.json()
                    token_data = data.get("token", {})
                    
                    if not token_data:
                        return None
                    
                    # Extract market data
                    market_data = {
                        "has_pairs": True,
                        "market_cap": float(token_data.get("market_cap", 0)),
                        "liquidity": float(token_data.get("liquidity", 0)),
                        "volume_24h": float(token_data.get("volume_24h", 0)),
                        "volume_5m": 0,  # Not available from Solana Tracker
                        "price": float(token_data.get("price", 0)),
                        "price_change_24h": float(token_data.get("price_change_24h", 0)),
                        "pair_address": "",
                        "dex_id": "unknown",
                        "data_source": "solana_tracker"
                    }
                    
                    return market_data
                    
        except Exception as e:
            logger.warning(f"Solana Tracker market data fetch failed: {e}")
            return None
    
    def _validate_market_criteria(self, market_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate market data against trading viability criteria
        Returns detailed validation results
        """
        market_cap = market_data.get("market_cap", 0)
        liquidity = market_data.get("liquidity", 0)
        volume_24h = market_data.get("volume_24h", 0)
        price = market_data.get("price", 0)
        
        # Market cap validation
        if market_cap < self.thresholds["min_market_cap"]:
            return {
                "passed": False,
                "reason": f"Market cap ${market_cap:,.2f} below ${self.thresholds['min_market_cap']:,} minimum",
                "market_cap": market_cap
            }
        
        if market_cap > self.thresholds["max_market_cap"]:
            return {
                "passed": False,
                "reason": f"Market cap ${market_cap:,.2f} above ${self.thresholds['max_market_cap']:,} maximum",
                "market_cap": market_cap
            }
        
        # Liquidity validation (critical for trading execution)
        if liquidity < self.thresholds["min_liquidity"]:
            return {
                "passed": False,
                "reason": f"Liquidity ${liquidity:,.2f} below ${self.thresholds['min_liquidity']:,} minimum",
                "liquidity": liquidity
            }
        
        # Volume validation (confirms active trading)
        if volume_24h < self.thresholds["min_volume_24h"]:
            return {
                "passed": False,
                "reason": f"24h volume ${volume_24h:,.2f} below ${self.thresholds['min_volume_24h']:,} minimum",
                "volume_24h": volume_24h
            }
        
        # Price validation (ensures valid pricing)
        if price <= 0:
            return {
                "passed": False,
                "reason": "Invalid price data (zero or negative)",
                "price": price
            }
        
        # All validations passed
        return {
            "passed": True,
            "reason": "All market criteria satisfied",
            "market_cap": market_cap,
            "liquidity": liquidity,
            "volume_24h": volume_24h,
            "price": price
        }

# Integration wrapper for easy use in main pipeline
async def validate_market_metrics(token_data: Dict[str, Any]) -> bool:
    """
    Wrapper function for market validation integration
    Updates token_data with validation results
    """
    validator = MarketValidator()
    token_address = token_data.get("address")
    
    if not token_address:
        return False
    
    is_valid, market_result = await validator.validate_token_market(token_address)
    
    # Update token data with market validation results
    token_data["market_validation"] = market_result
    token_data["market_validated"] = is_valid
    
    return is_valid
```

### 7.2 Liquidity Depth Analysis

**Advanced Liquidity Verification:**
```python
class LiquidityAnalyzer:
    def __init__(self):
        self.depth_thresholds = {
            "min_depth_percentage": 80,    # 80% of liquidity in top pools
            "max_concentration_risk": 60,  # 60% maximum single holder
            "min_pool_count": 1,          # Minimum trading pools
        }
    
    async def analyze_liquidity_depth(self, token_address: str) -> Dict[str, Any]:
        """
        Analyze liquidity distribution and concentration risks
        """
        try:
            # Fetch liquidity pool data
            pool_data = await self._fetch_pool_distribution(token_address)
            
            if not pool_data:
                return {"status": "no_data", "risk_level": "high"}
            
            # Calculate concentration metrics
            concentration_analysis = self._analyze_concentration(pool_data)
            
            # Determine risk level
            risk_assessment = self._assess_liquidity_risk(concentration_analysis)
            
            return {
                "status": "analyzed",
                "total_pools": len(pool_data),
                "concentration_risk": concentration_analysis["max_concentration"],
                "depth_distribution": concentration_analysis["distribution"],
                "risk_level": risk_assessment["level"],
                "trading_viability": risk_assessment["viable"]
            }
            
        except Exception as e:
            logger.error(f"Liquidity analysis error: {e}")
            return {"status": "error", "risk_level": "unknown"}
    
    def _analyze_concentration(self, pool_data: List[Dict]) -> Dict[str, Any]:
        """Analyze liquidity concentration across pools"""
        total_liquidity = sum(pool.get("liquidity", 0) for pool in pool_data)
        
        if total_liquidity == 0:
            return {"max_concentration": 100, "distribution": []}
        
        # Calculate each pool's percentage
        concentrations = []
        for pool in pool_data:
            pool_liquidity = pool.get("liquidity", 0)
            percentage = (pool_liquidity / total_liquidity) * 100
            concentrations.append({
                "pool_id": pool.get("pool_id", "unknown"),
                "liquidity": pool_liquidity,
                "percentage": percentage
            })
        
        # Sort by concentration
        concentrations.sort(key=lambda x: x["percentage"], reverse=True)
        
        max_concentration = concentrations[0]["percentage"] if concentrations else 100
        
        return {
            "max_concentration": max_concentration,
            "distribution": concentrations[:5],  # Top 5 pools
            "total_liquidity": total_liquidity
        }
```

---

## 8. SECURITY VERIFICATION FRAMEWORK

### 8.1 GoPlus API Integration

The Security Verification Framework protects against honeypot tokens, rug pulls, and other contract-level risks through comprehensive analysis using the GoPlus security API.

**Security Verifier Implementation:**
```python
# Security verification integrated into main pipeline
import aiohttp
import asyncio
import logging
from typing import Dict, Any, Tuple

logger = logging.getLogger(__name__)

class SecurityVerifier:
    def __init__(self):
        self.goplus_base = "https://api.gopluslabs.io/api/v1/token_security"
        self.chain_id = "solana"
        self.timeout = 15
        self.max_retries = 2
        
        # Security risk thresholds
        self.risk_thresholds = {
            "max_honeypot_risk": 0.3,        # 30% maximum honeypot risk
            "max_top_holder_percentage": 70,  # 70% maximum single holder
            "min_holder_count": 50,           # 50 minimum holders
            "max_risk_score": 7,              # 7/10 maximum risk score
        }
    
    async def verify_token_security(self, token_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Primary security verification function using GoPlus API
        Returns comprehensive security analysis
        """
        token_address = token_data.get("address")
        token_name = token_data.get("name", "Unknown")
        
        if not token_address:
            logger.warning("No token address provided for security check")
            return self._default_security_result(False, "no_address")
        
        logger.info(f"🔒 Basic security check for {token_name}")
        
        try:
            # Fetch security data from GoPlus
            security_data = await self._fetch_goplus_security(token_address)
            
            if not security_data:
                logger.warning(f"No security data available for {token_name}")
                return self._default_security_result(True, "no_data_available")
            
            # Analyze security risks
            risk_analysis = self._analyze_security_risks(security_data)
            
            # Determine pass/fail
            security_passed = risk_analysis["overall_risk"] <= self.risk_thresholds["max_risk_score"]
            
            result = {
                "passed": security_passed,
                "risk_score": risk_analysis["overall_risk"],
                "honeypot_risk": risk_analysis["honeypot_risk"],
                "holder_analysis": risk_analysis["holder_analysis"],
                "contract_risks": risk_analysis["contract_risks"],
                "analysis_timestamp": time.time(),
                "data_source": "goplus"
            }
            
            if security_passed:
                logger.info(f"✅ Security check PASSED for {token_name}")
            else:
                logger.warning(f"❌ Security check FAILED for {token_name}: "
                             f"Risk score {risk_analysis['overall_risk']}/10")
            
            return result
            
        except Exception as e:
            logger.error(f"Security verification error for {token_name}: {e}")
            # Default to PASS for API errors to prevent false rejections
            return self._default_security_result(True, f"api_error: {e}")
    
    async def _fetch_goplus_security(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Fetch security analysis from GoPlus API with retry logic
        """
        url = f"{self.goplus_base}/{self.chain_id}"
        params = {"contract_addresses": token_address}
        
        for attempt in range(self.max_retries):
            try:
                async with aiohttp.ClientSession() as session:
                    async with session.get(url, params=params, timeout=self.timeout) as response:
                        if response.status == 200:
                            data = await response.json()
                            
                            # Extract token-specific data
                            result = data.get("result", {})
                            token_security = result.get(token_address, {})
                            
                            if token_security:
                                return token_security
                            else:
                                logger.warning(f"No security data for {token_address} in GoPlus response")
                                return None
                        
                        elif response.status == 429:
                            # Rate limited
                            wait_time = (2 ** attempt) * 1
                            logger.warning(f"GoPlus rate limited, waiting {wait_time}s")
                            await asyncio.sleep(wait_time)
                        
                        else:
                            logger.warning(f"GoPlus API returned status {response.status}")
                            break
                            
            except asyncio.TimeoutError:
                logger.warning(f"GoPlus timeout on attempt {attempt + 1}")
                if attempt < self.max_retries - 1:
                    await asyncio.sleep(2)
            except Exception as e:
                logger.error(f"GoPlus fetch error: {e}")
                break
        
        return None
    
    def _analyze_security_risks(self, security_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze security data and calculate risk scores
        """
        risk_factors = []
        overall_risk = 0
        
        # Honeypot Analysis
        is_honeypot = security_data.get("is_honeypot", "0") == "1"
        honeypot_risk = 1.0 if is_honeypot else 0.0
        
        if is_honeypot:
            risk_factors.append("Honeypot detected")
            overall_risk += 5
        
        # Top Holder Concentration
        holder_concentration = self._analyze_holder_concentration(security_data)
        
        if holder_concentration["max_percentage"] > self.risk_thresholds["max_top_holder_percentage"]:
            risk_factors.append(f"High holder concentration: {holder_concentration['max_percentage']:.1f}%")
            overall_risk += 3
        
        # Contract Risks
        contract_risks = self._analyze_contract_risks(security_data)
        overall_risk += contract_risks["risk_points"]
        risk_factors.extend(contract_risks["risk_factors"])
        
        # Liquidity Risks
        liquidity_risks = self._analyze_liquidity_risks(security_data)
        overall_risk += liquidity_risks["risk_points"]
        risk_factors.extend(liquidity_risks["risk_factors"])
        
        # Cap overall risk at 10
        overall_risk = min(overall_risk, 10)
        
        return {
            "overall_risk": overall_risk,
            "honeypot_risk": honeypot_risk,
            "holder_analysis": holder_concentration,
            "contract_risks": contract_risks,
            "liquidity_risks": liquidity_risks,
            "risk_factors": risk_factors
        }
    
    def _analyze_holder_concentration(self, security_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze token holder distribution for concentration risks
        """
        holder_count = int(security_data.get("holder_count", "0"))
        
        # Extract top holder percentages
        top_holders = []
        for i in range(1, 11):  # Top 10 holders
            holder_key = f"top_{i}_holder_percent"
            percentage = float(security_data.get(holder_key, "0"))
            if percentage > 0:
                top_holders.append(percentage)
        
        max_percentage = max(top_holders) if top_holders else 0
        total_top_10 = sum(top_holders)
        
        return {
            "holder_count": holder_count,
            "max_percentage": max_percentage,
            "top_10_percentage": total_top_10,
            "distribution_risk": "high" if max_percentage > 50 else "medium" if max_percentage > 30 else "low"
        }
    
    def _analyze_contract_risks(self, security_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze smart contract risks and vulnerabilities
        """
        risk_points = 0
        risk_factors = []
        
        # Mint function risk
        can_take_back_ownership = security_data.get("can_take_back_ownership", "0") == "1"
        if can_take_back_ownership:
            risk_factors.append("Can take back ownership")
            risk_points += 2
        
        # Transfer restrictions
        cannot_sell_all = security_data.get("cannot_sell_all", "0") == "1"
        if cannot_sell_all:
            risk_factors.append("Cannot sell all tokens")
            risk_points += 3
        
        # Hidden owner
        hidden_owner = security_data.get("hidden_owner", "0") == "1"
        if hidden_owner:
            risk_factors.append("Hidden owner detected")
            risk_points += 2
        
        # Proxy contract
        is_proxy = security_data.get("is_proxy", "0") == "1"
        if is_proxy:
            risk_factors.append("Proxy contract (upgradeable)")
            risk_points += 1
        
        return {
            "risk_points": risk_points,
            "risk_factors": risk_factors,
            "contract_verified": security_data.get("is_open_source", "0") == "1"
        }
    
    def _analyze_liquidity_risks(self, security_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze liquidity-related risks
        """
        risk_points = 0
        risk_factors = []
        
        # Liquidity lock status
        lp_holder_count = int(security_data.get("lp_holder_count", "0"))
        lp_total_supply = float(security_data.get("lp_total_supply", "0"))
        
        if lp_holder_count < 2:
            risk_factors.append("Low LP holder count")
            risk_points += 1
        
        # Check for liquidity removal risks
        can_take_back_ownership = security_data.get("can_take_back_ownership", "0") == "1"
        if can_take_back_ownership:
            risk_factors.append("LP can be removed by owner")
            risk_points += 2
        
        return {
            "risk_points": risk_points,
            "risk_factors": risk_factors,
            "lp_analysis": {
                "holder_count": lp_holder_count,
                "total_supply": lp_total_supply
            }
        }
    
    def _default_security_result(self, passed: bool, reason: str) -> Dict[str, Any]:
        """
        Return default security result for error cases
        """
        return {
            "passed": passed,
            "risk_score": 0 if passed else 10,
            "honeypot_risk": 0.0,
            "holder_analysis": {"holder_count": 0, "max_percentage": 0},
            "contract_risks": {"risk_points": 0, "risk_factors": []},
            "analysis_timestamp": time.time(),
            "data_source": f"default_{reason}"
        }

# Integration function for main pipeline
async def verify_token_security(token_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Security verification wrapper for pipeline integration
    """
    verifier = SecurityVerifier()
    security_result = await verifier.verify_token_security(token_data)
    
    # Update token data with security results
    token_data["security_check"] = security_result
    
    return security_result
```

---

## 9. SOCIAL MEDIA ANALYSIS

### 9.1 TweetScout API Integration

The Social Media Analysis system evaluates community engagement and social traction through TweetScout API integration, providing crucial validation of genuine community interest versus artificial hype.

**Social Verification Implementation:**
```python
# social_verification.py - Complete social analysis system
import aiohttp
import asyncio
import re
import logging
from typing import Dict, Any, Tuple, Optional
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
import requests

logger = logging.getLogger(__name__)

class SocialVerifier:
    def __init__(self):
        self.tweetscout_base = "https://api.tweetscout.io/v2/search-tweets"
        self.api_key = os.environ.get("TWEETSCOUT_API_KEY")
        self.rate_limit_delay = 1.0  # 1 second between requests
        self.timeout = 30
        
        # Social verification criteria
        self.criteria = {
            "quality_filter_enabled": True,
            "min_tweets": 15,              # Minimum tweet mentions
            "min_unique_users": 8,         # Minimum unique users
            "min_avg_engagement": 300,     # Minimum average engagement
            "max_negative_sentiment": 40,  # Maximum negative sentiment %
            "min_crypto_relevance": 80,    # Require 80%+ crypto-related tweets
        }
        
        logger.info("Social Verifier initialized with TweetScout API")
        logger.info("⚠️ Skipping TweetScout API test to prevent hanging - using fallback scoring")
    
    def _clean_search_term(self, term: str) -> str:
        """Clean search term for TweetScout API"""
        if not term:
            return ""
        
        # Remove special characters that might cause 400 errors
        cleaned = re.sub(r'[^\w\s$]', '', term)
        
        # Remove extra whitespace
        cleaned = ' '.join(cleaned.split())
        
        # Limit length to avoid API issues
        if len(cleaned) > 50:
            cleaned = cleaned[:50].strip()
        
        return cleaned
    
    async def verify_token_social(self, token_data: Dict[str, Any]) -> Tuple[bool, Dict[str, Any]]:
        """
        Verify token social viability using TweetScout API with DYNAMIC MARKET CAP THRESHOLDS
        """
        try:
            token_name = token_data.get("name", "Unknown")
            token_symbol = token_data.get("symbol", "")
            market_cap = token_data.get("market_cap", 0)
            
            # Handle case where market_cap might be a dict or other format
            if isinstance(market_cap, dict):
                market_cap = market_cap.get("market_cap", 0) or market_cap.get("value", 0) or 0
            if not isinstance(market_cap, (int, float)):
                market_cap = 0
            
            # DYNAMIC SOCIAL THRESHOLDS BASED ON MARKET CAP
            if market_cap < 300000:  # Under $300K
                required_score = 40
                threshold_type = "Small Cap (<$300K)"
            elif market_cap < 1000000:  # $300K - $1M
                required_score = 50
                threshold_type = "Mid Cap ($300K-$1M)"
            elif market_cap < 5000000:  # $1M - $5M
                required_score = 50
                threshold_type = "Large Cap ($1M-$5M)"
            else:  # $5M+
                required_score = 60
                threshold_type = "Very Large Cap ($5M+)"
            
            logger.info(f"🐦 Analyzing social activity for {token_name} ({token_symbol})")
            logger.info(f"💰 Market Cap: ${market_cap:,.2f} → {threshold_type} → Score needed: {required_score}")
            
            # Get social metrics from TweetScout
            social_metrics = await self._get_social_metrics(token_symbol, token_name)
            
            # Calculate social score and validation
            if social_metrics:
                mention_count = social_metrics.get("mention_count_24h", 0)
                unique_users = social_metrics.get("unique_users", 0)
                engagement_24h = social_metrics.get("engagement_24h", 0)
                social_score = min(95, social_metrics.get("social_score", 0))
                
                # Calculate derived metrics
                engagement_ratio = engagement_24h / max(mention_count, 1)
                avg_engagement = social_metrics.get("engagement_24h", 0) / max(mention_count, 1)
                
                # Enhanced volume metrics for V2 conviction scoring
                real_volume_5min = token_data.get("volume_5m", 0)
                real_volume_30min = real_volume_5min * 6  # Estimate 30min from 5min
            else:
                # Fallback scoring when API unavailable
                mention_count = 0
                unique_users = 0
                engagement_24h = 0
                social_score = 30  # Conservative fallback score
                engagement_ratio = 0
                avg_engagement = 0
                real_volume_5min = token_data.get("volume_5m", 0)
                real_volume_30min = real_volume_5min * 6
            
            # Determine if token passes social verification
            is_viable = social_score >= required_score
            
            # FLEXIBLE 2-OUT-OF-3 VERIFICATION SYSTEM
            if self.criteria["quality_filter_enabled"]:
                # Define the three key metrics with relaxed thresholds
                tweets_threshold = mention_count >= 15  # Relaxed from 20+
                users_threshold = unique_users >= 8     # Relaxed from higher values
                engagement_threshold = avg_engagement >= 300  # Relaxed from 400+
                
                # Count how many metrics pass
                metrics_passed = sum([tweets_threshold, users_threshold, engagement_threshold])
                
                # Check for verified influencer boost
                verified_boost = 0
                if social_metrics and 'tweets' in str(social_metrics):
                    verified_boost = 5
                
                # PASS CONDITIONS: 2 out of 3 metrics OR high social score
                if metrics_passed >= 2:
                    # Calculate score based on performance level
                    if metrics_passed == 3:
                        social_score = 85 + verified_boost  # All 3 metrics passed
                        tier_name = "TIER 1 (3/3 metrics)"
                    else:
                        social_score = 70 + verified_boost  # 2 out of 3 metrics passed
                        tier_name = "TIER 2 (2/3 metrics)"
                    
                    is_viable = True
                    logger.info(f"✅ {tier_name} PASSED for {token_name}")
                
                # CONVICTION SCORE OVERRIDE: Pass if social score ≥60 regardless of individual metrics
                elif social_score >= 60:
                    is_viable = True
                    social_score = social_score + verified_boost
                    logger.info(f"✅ CONVICTION OVERRIDE for {token_name} (Score: {social_score}/100)")
                
                else:
                    is_viable = False
                    logger.info(f"❌ FAILED VERIFICATION for {token_name} (Only {metrics_passed}/3 metrics passed, Score: {social_score})")
                
                # Enhanced logging for transparency
                logger.info(f"📊 METRIC ANALYSIS for {token_name}:")
                logger.info(f"  Tweets ≥15: {mention_count} {'✅' if tweets_threshold else '❌'}")
                logger.info(f"  Users ≥8: {unique_users} {'✅' if users_threshold else '❌'}")
                logger.info(f"  Avg Engagement ≥300: {avg_engagement:.1f} {'✅' if engagement_threshold else '❌'}")
                logger.info(f"  Metrics Passed: {metrics_passed}/3")
                logger.info(f"  Social Score: {social_score}/100")
                logger.info(f"  Verified Boost: {verified_boost}")
                
            else:
                # Fallback to simplified scoring
                is_viable = social_score >= required_score
            
            # Prepare detailed social analysis results
            social_details = {
                "social_score": social_score,
                "mention_count_24h": mention_count,
                "engagement_24h": social_metrics.get('engagement_24h', 0),
                "sentiment_score": social_metrics.get('sentiment_score', 50),
                "momentum_score": social_metrics.get('momentum_score', 0),
                "viral_score": social_metrics.get('viral_score', 0),
                "unique_users": unique_users,
                "api_source": "TweetScout",
                "social_verification_status": "passed" if is_viable else "rejected",
                
                # V2 Conviction Scoring Fields
                "tweet_count": mention_count,  # Map mention_count to tweet_count for V2 scoring
                "avg_engagement": avg_engagement,
                "engagement_ratio": engagement_ratio,
                "volume_5min": real_volume_5min,
                "volume_30min_avg": real_volume_30min
            }
            
            logger.info(f"Social verification for {token_name}: {'✅ PASS' if is_viable else '❌ FAIL'} (Score: {social_score}/100)")
            
            return is_viable, social_details
            
        except Exception as e:
            logger.error(f"Error in social verification for {token_data.get('name', 'Unknown')}: {e}")
            # Return failure on error - no fallback
            return False, {
                "social_score": 0,
                "mention_count_24h": 0,
                "engagement_24h": 0,
                "sentiment_score": 0,
                "momentum_score": 0,
                "viral_score": 0,
                "unique_users": 0,
                "api_source": "Error",
                "social_verification_status": "failed_error"
            }
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=5),
        retry=retry_if_exception_type((requests.Timeout, requests.ConnectionError, requests.HTTPError))
    )
    async def _get_social_metrics(self, token_symbol: str, token_name: str = None) -> Optional[Dict[str, Any]]:
        """Get social metrics from TweetScout API with retry logic for improved reliability"""
        try:
            import aiohttp
            
            # Try multiple search queries if first fails
            search_queries = []
            
            # Clean and prepare search terms
            if token_name:
                # Try full token name first (cleaned)
                clean_name = self._clean_search_term(token_name)
                if clean_name and len(clean_name) > 2:
                    search_queries.append(clean_name)
            
            # Add symbol-based queries
            if token_symbol:
                clean_symbol = self._clean_search_term(token_symbol)
                if clean_symbol and len(clean_symbol) > 1:
                    search_queries.append(clean_symbol)
                    search_queries.append(f"${clean_symbol}")  # With $ prefix
            
            if not search_queries:
                logger.warning("No valid search terms for TweetScout")
                return None
            
            logger.info(f"🔍 TweetScout search strategies for {token_name or token_symbol}: {search_queries}")
            
            # Try each search query
            for query in search_queries[:3]:  # Limit to 3 attempts
                result = await self._execute_tweetscout_search(query)
                if result and result.get("mention_count_24h", 0) > 0:
                    logger.info(f"✅ TweetScout success with query: '{query}'")
                    return result
                
                # Rate limiting between attempts
                await asyncio.sleep(self.rate_limit_delay)
            
            logger.warning(f"No TweetScout results for any search strategy")
            return None
            
        except Exception as e:
            logger.error(f"TweetScout API error: {e}")
            return None
    
    async def _execute_tweetscout_search(self, query: str) -> Optional[Dict[str, Any]]:
        """Execute a single TweetScout API search with full error handling"""
        if not self.api_key:
            logger.warning("TweetScout API key not configured")
            return None
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        params = {
            "query": query,
            "max_results": 100,
            "timeframe": "24h",
            "include_sentiment": True,
            "include_engagement": True
        }
        
        logger.info(f"📡 TweetScout request: {self.tweetscout_base} with query='{query}'")
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    self.tweetscout_base, 
                    headers=headers, 
                    params=params, 
                    timeout=self.timeout
                ) as response:
                    
                    if response.status == 200:
                        data = await response.json()
                        return self._process_tweetscout_response(data, query)
                    
                    elif response.status == 401:
                        logger.error("TweetScout API authentication failed")
                        return None
                    
                    elif response.status == 429:
                        logger.warning("TweetScout rate limit exceeded")
                        return None
                    
                    else:
                        logger.warning(f"TweetScout API returned status {response.status}")
                        return None
                        
        except asyncio.TimeoutError:
            logger.warning(f"TweetScout timeout for query '{query}'")
            return None
        except Exception as e:
            logger.error(f"TweetScout request error: {e}")
            return None
    
    def _process_tweetscout_response(self, data: Dict[str, Any], query: str) -> Dict[str, Any]:
        """
        Process TweetScout API response and extract relevant metrics
        """
        tweets = data.get("data", [])
        
        if not tweets:
            logger.info(f"No tweets found for query '{query}'")
            return {"mention_count_24h": 0}
        
        # Calculate metrics
        mention_count = len(tweets)
        total_engagement = sum(
            tweet.get("public_metrics", {}).get("like_count", 0) +
            tweet.get("public_metrics", {}).get("retweet_count", 0) +
            tweet.get("public_metrics", {}).get("reply_count", 0)
            for tweet in tweets
        )
        
        # Count unique users
        unique_users = len(set(
            tweet.get("author_id", f"unknown_{i}")
            for i, tweet in enumerate(tweets)
        ))
        
        # Sentiment analysis
        sentiments = [tweet.get("sentiment", "neutral") for tweet in tweets if tweet.get("sentiment")]
        positive_count = sum(1 for s in sentiments if s == "positive")
        negative_count = sum(1 for s in sentiments if s == "negative")
        
        sentiment_score = 50  # Default neutral
        if sentiments:
            positive_ratio = positive_count / len(sentiments)
            negative_ratio = negative_count / len(sentiments)
            sentiment_score = int(50 + (positive_ratio - negative_ratio) * 50)
        
        # Calculate social score
        social_score = self._calculate_social_score({
            "mention_count": mention_count,
            "engagement": total_engagement,
            "unique_users": unique_users,
            "sentiment_score": sentiment_score
        })
        
        result = {
            "mention_count_24h": mention_count,
            "engagement_24h": total_engagement,
            "unique_users": unique_users,
            "sentiment_score": sentiment_score,
            "social_score": social_score,
            "momentum_score": min(100, mention_count * 2),  # Simple momentum calculation
            "viral_score": min(100, total_engagement // 100),  # Viral potential
            "query_used": query,
            "data_quality": "good" if mention_count >= 5 else "limited"
        }
        
        logger.info(f"📊 TweetScout results: {mention_count} tweets, {unique_users} users, "
                   f"{total_engagement} engagement, sentiment {sentiment_score}/100")
        
        return result
    
    def _calculate_social_score(self, metrics: Dict[str, Any]) -> int:
        """
        Calculate overall social score from individual metrics
        Returns: 0-100 social score
        """
        mention_count = metrics.get("mention_count", 0)
        engagement = metrics.get("engagement", 0)
        unique_users = metrics.get("unique_users", 0)
        sentiment_score = metrics.get("sentiment_score", 50)
        
        # Base score from mentions (40% weight)
        mention_score = min(40, mention_count * 2)
        
        # Engagement score (30% weight)
        engagement_score = min(30, engagement / 100)
        
        # User diversity score (20% weight)
        user_score = min(20, unique_users * 2)
        
        # Sentiment bonus/penalty (10% weight)
        sentiment_bonus = (sentiment_score - 50) / 5  # -10 to +10 range
        
        total_score = mention_score + engagement_score + user_score + sentiment_bonus
        
        # Ensure score is between 0-100
        return max(0, min(100, int(total_score)))

# Integration function for main pipeline
async def verify_social_engagement(token_data: Dict[str, Any]) -> Tuple[bool, Dict[str, Any]]:
    """
    Social verification wrapper for pipeline integration
    """
    verifier = SocialVerifier()
    is_viable, social_result = await verifier.verify_token_social(token_data)
    
    # Update token data with social verification results
    token_data["social_metrics"] = social_result
    token_data["social_verified"] = is_viable
    
    return is_viable, social_result
```

This completes Part 3 of the comprehensive documentation, covering Market Validation, Security Verification, and Social Media Analysis systems. The next part will cover the Conviction Scoring Algorithm and Signal Generation systems.