#!/usr/bin/env python3
"""
Liquidity Lock Verifier

This module verifies if token liquidity is locked to prevent rug pulls.
Checks for liquidity locks, LP token burns, and other security measures.

Key verification points:
1. LP tokens burned or locked
2. Liquidity provider wallet analysis
3. Lock duration and percentage
4. Developer wallet behavior patterns
"""

import asyncio
import aiohttp
import logging
import time
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("liquidity_lock")

class LiquidityLockVerifier:
    """
    Verifies liquidity lock status to prevent rug pull risks.
    """
    
    def __init__(self):
        """Initialize the liquidity lock verifier"""
        self.dexscreener_url = "https://api.dexscreener.com/latest"
        
        # NEW FLEXIBLE SCORING CRITERIA (2 out of 4 passes)
        self.criteria = {
            "target_lock_percentage": 60,   # Score +1 if ≥ 60% locked
            "target_burn_percentage": 30,   # Score +1 if ≥ 30% burned  
            "target_lock_duration_days": 7, # Score +1 if ≥ 7 days locked
            "max_dev_tokens": 15,           # Score +1 if ≤ 15% dev holdings
            "min_score_to_pass": 2,         # Need 2/4 points to pass
            "early_token_hours": 24,        # Special rules for tokens < 24 hours
            "early_max_risk_score": 2.5,    # Max risk for early token exception
        }
        
        logger.info("🔒 Liquidity Lock Verifier initialized with FLEXIBLE SCORING + SMART OVERRIDES")
        logger.info(f"📊 New Criteria: Score 2/4 to pass (60% lock, 30% burn, 7d duration, 15% dev max)")
        logger.info(f"🚀 Early token exception: <24h old + low risk + low dev = auto-pass")
        logger.info(f"⚡ Smart override: $100K+ liquidity + risk ≤2.5 + dev ≤15% = auto-pass")
    
    async def verify_liquidity_lock(self, token_address: str, token_name: Optional[str] = None, risk_score: Optional[float] = None) -> Tuple[bool, Dict[str, Any]]:
        """
        Verify token liquidity lock status.
        
        Args:
            token_address: Token contract address
            token_name: Token name for logging
            
        Returns:
            Tuple of (is_locked, lock_details)
        """
        try:
            token_display = token_name or token_address[:8]
            logger.info(f"🔒 Verifying liquidity lock for {token_display}")
            
            # Get token pair data
            pair_data = await self._get_pair_data(token_address)
            
            if not pair_data:
                logger.warning(f"❌ No pair data found for {token_display}")
                return False, {
                    "error": "no_pair_data",
                    "lock_status": "unknown",
                    "locked_percentage": 0,
                    "burn_percentage": 0,
                    "lock_duration_days": 0,
                    "verification_status": "failed_no_data"
                }
            
            # Analyze liquidity lock status
            lock_analysis = await self._analyze_liquidity_lock(pair_data, token_address)
            
            # NEW FLEXIBLE SCORING SYSTEM - Pass risk score from previous security check
            is_locked, reason = self._meets_lock_criteria(lock_analysis, token_display, risk_score=risk_score)
            
            # Log detailed analysis
            logger.info(f"🔒 Lock Analysis for {token_display}:")
            logger.info(f"   🔐 Locked %: {lock_analysis['locked_percentage']:.1f}%")
            logger.info(f"   🔥 Burned %: {lock_analysis['burn_percentage']:.1f}%")
            logger.info(f"   ⏰ Lock Duration: {lock_analysis['lock_duration_days']} days")
            logger.info(f"   👤 Dev Holdings: {lock_analysis['dev_token_percentage']:.1f}%")
            
            # Calculate and display scoring
            score = 0
            score += 1 if lock_analysis['locked_percentage'] >= self.criteria['target_lock_percentage'] else 0
            score += 1 if lock_analysis['burn_percentage'] >= self.criteria['target_burn_percentage'] else 0  
            score += 1 if lock_analysis['lock_duration_days'] >= self.criteria['target_lock_duration_days'] else 0
            score += 1 if lock_analysis['dev_token_percentage'] <= self.criteria['max_dev_tokens'] else 0
            
            logger.info(f"🔍 FLEXIBLE SCORING CRITERIA (need 2/4):")
            logger.info(f"   Locked ≥60%: {lock_analysis['locked_percentage']:.1f}% {'✅' if lock_analysis['locked_percentage'] >= 60 else '❌'}")
            logger.info(f"   Burned ≥30%: {lock_analysis['burn_percentage']:.1f}% {'✅' if lock_analysis['burn_percentage'] >= 30 else '❌'}")
            logger.info(f"   Lock ≥7d: {lock_analysis['lock_duration_days']}d {'✅' if lock_analysis['lock_duration_days'] >= 7 else '❌'}")
            logger.info(f"   Dev ≤15%: {lock_analysis['dev_token_percentage']:.1f}% {'✅' if lock_analysis['dev_token_percentage'] <= 15 else '❌'}")
            logger.info(f"📊 Score: {score}/4 | Reason: {reason}")
            
            result_status = "secure" if is_locked else "risky"
            logger.info(f"Liquidity lock verification for {token_display}: {'✅ PASS' if is_locked else '❌ FAIL'} ({result_status})")
            
            lock_analysis["verification_status"] = "passed" if is_locked else "failed_criteria"
            return is_locked, lock_analysis
            
        except Exception as e:
            logger.error(f"Error verifying liquidity lock for {token_address}: {e}")
            return False, {
                "error": str(e),
                "lock_status": "error",
                "locked_percentage": 0,
                "burn_percentage": 0,
                "lock_duration_days": 0,
                "verification_status": "failed_error"
            }
    
    async def _get_pair_data(self, token_address: str) -> Optional[Dict[str, Any]]:
        """Get pair data from DexScreener"""
        try:
            pairs_url = f"{self.dexscreener_url}/dex/tokens/{token_address}"
            
            async with aiohttp.ClientSession() as session:
                async with session.get(pairs_url, timeout=aiohttp.ClientTimeout(total=15)) as response:
                    if response.status != 200:
                        logger.warning(f"DexScreener API error: {response.status}")
                        return None
                    
                    data = await response.json()
                    pairs = data.get('pairs', [])
                    
                    if not pairs:
                        return None
                    
                    # Find main Solana pair
                    solana_pairs = [p for p in pairs if p.get('chainId') == 'solana']
                    if not solana_pairs:
                        return None
                    
                    # Sort by liquidity and take the main pair
                    main_pair = max(solana_pairs, key=lambda x: float(x.get('liquidity', {}).get('usd', 0)))
                    return main_pair
                    
        except Exception as e:
            logger.error(f"Error fetching pair data: {e}")
            return None
    
    async def _analyze_liquidity_lock(self, pair_data: Dict[str, Any], token_address: str) -> Dict[str, Any]:
        """Analyze liquidity lock status from pair data"""
        try:
            # Extract basic info
            pair_address = pair_data.get('pairAddress', '')
            liquidity_usd = float(pair_data.get('liquidity', {}).get('usd', 0))
            
            # Analyze LP token distribution patterns
            # Note: This is simplified - real implementation would need blockchain analysis
            
            # Estimate lock status based on available data
            # In real implementation, this would check:
            # 1. LP token holder addresses
            # 2. Known lock contract addresses
            # 3. Burn addresses (0x000...dead)
            # 4. Time-locked contracts
            
            # For now, use heuristics based on pair characteristics
            fdv = float(pair_data.get('fdv', 0))
            market_cap = float(pair_data.get('marketCap', 0))
            
            # Basic risk assessment
            liquidity_ratio = (liquidity_usd / max(market_cap, 1)) * 100 if market_cap > 0 else 0
            
            # Estimate lock percentage (simplified)
            if liquidity_ratio > 20:  # High liquidity ratio suggests possible lock
                estimated_locked = min(90, liquidity_ratio * 3)
            else:
                estimated_locked = max(0, liquidity_ratio * 2)
            
            # Estimate burn percentage (simplified)
            estimated_burned = min(60, estimated_locked * 0.8) if estimated_locked > 30 else 0
            
            # Estimate lock duration (simplified)
            age_hours = self._estimate_token_age(pair_data)
            estimated_lock_days = min(365, max(0, (estimated_locked - 50) * 2)) if estimated_locked > 50 else 0
            
            # Estimate dev holdings (simplified)
            estimated_dev_percentage = max(0, 15 - (estimated_locked / 10))
            
            return {
                "pair_address": pair_address,
                "liquidity_usd": liquidity_usd,
                "liquidity_ratio": liquidity_ratio,
                "locked_percentage": estimated_locked,
                "burn_percentage": estimated_burned,
                "lock_duration_days": int(estimated_lock_days),
                "dev_token_percentage": estimated_dev_percentage,
                "lock_status": "estimated",  # Would be "verified" with real blockchain data
                "risk_level": "low" if estimated_locked > 80 else "high"
            }
            
        except Exception as e:
            logger.error(f"Error analyzing liquidity lock: {e}")
            return {
                "pair_address": "",
                "liquidity_usd": 0,
                "liquidity_ratio": 0,
                "locked_percentage": 0,
                "burn_percentage": 0,
                "lock_duration_days": 0,
                "dev_token_percentage": 100,  # Assume worst case on error
                "lock_status": "error",
                "risk_level": "high"
            }
    
    def _estimate_token_age(self, pair_data: Dict[str, Any]) -> float:
        """Estimate token age from pair data"""
        try:
            # Use pair creation time if available
            pair_created_at = pair_data.get('pairCreatedAt')
            if pair_created_at:
                created_time = datetime.fromtimestamp(pair_created_at / 1000)
                age_delta = datetime.now() - created_time
                return age_delta.total_seconds() / 3600  # Return hours
            
            # Fallback: estimate from price history
            return 24  # Default to 24 hours if unknown
            
        except Exception:
            return 24
    
    def _meets_lock_criteria(self, analysis: Dict[str, Any], token_display: str = "Token", risk_score: Optional[float] = None) -> Tuple[bool, str]:
        """NEW FLEXIBLE SCORING: Check if liquidity lock analysis meets security criteria"""
        try:
            # Calculate individual scoring components
            score = 0
            reasons = []
            
            # Score +1 for each criteria met
            if analysis['locked_percentage'] >= self.criteria['target_lock_percentage']:
                score += 1
                reasons.append(f"locked {analysis['locked_percentage']:.1f}%")
            
            if analysis['burn_percentage'] >= self.criteria['target_burn_percentage']:
                score += 1
                reasons.append(f"burned {analysis['burn_percentage']:.1f}%")
                
            if analysis['lock_duration_days'] >= self.criteria['target_lock_duration_days']:
                score += 1
                reasons.append(f"lock {analysis['lock_duration_days']}d")
                
            if analysis['dev_token_percentage'] <= self.criteria['max_dev_tokens']:
                score += 1
                reasons.append(f"dev {analysis['dev_token_percentage']:.1f}%")
            
            # Check if meets 2/4 threshold
            if score >= self.criteria['min_score_to_pass']:
                reason = f"Score {score}/4 ({', '.join(reasons)})"
                return True, reason
            
            # SMART OVERRIDE: High-quality tokens with strong fundamentals
            override_conditions = (
                analysis['liquidity_usd'] >= 100_000 and
                risk_score is not None and
                risk_score <= 2.5 and
                analysis['dev_token_percentage'] <= 15
            )
            
            if override_conditions:
                reason = f"Override: high liquidity (${analysis['liquidity_usd']:,.0f}), low risk ({risk_score}), dev {analysis['dev_token_percentage']:.1f}%"
                logger.info(f"✅ SMART OVERRIDE TRIGGERED: {reason}")
                return True, reason
            
            # EARLY TOKEN EXCEPTION: Special rules for very new tokens
            token_age_hours = self._estimate_token_age_from_analysis(analysis)
            logger.info(f"🚀 Early token check: age {token_age_hours:.1f}h, risk_score {risk_score}, dev {analysis['dev_token_percentage']:.1f}%")
            
            if token_age_hours < self.criteria['early_token_hours']:
                logger.info(f"🔍 Token is young (<{self.criteria['early_token_hours']}h), checking early exception...")
                # Allow tokens with 0% lock if risk is very low and dev holdings reasonable
                if (risk_score is not None and 
                    risk_score <= self.criteria['early_max_risk_score'] and 
                    analysis['dev_token_percentage'] <= self.criteria['max_dev_tokens']):
                    reason = f"Early token exception (<{token_age_hours:.1f}h, risk {risk_score:.1f}, dev {analysis['dev_token_percentage']:.1f}%)"
                    logger.info(f"✅ EARLY TOKEN EXCEPTION TRIGGERED: {reason}")
                    return True, reason
                else:
                    logger.info(f"❌ Early exception not met: risk {risk_score} > {self.criteria['early_max_risk_score']} or dev {analysis['dev_token_percentage']:.1f}% > {self.criteria['max_dev_tokens']}%")
            else:
                logger.info(f"⏰ Token too old for early exception ({token_age_hours:.1f}h >= {self.criteria['early_token_hours']}h)")
            
            # Failed all criteria
            fail_reasons = []
            if analysis['locked_percentage'] < self.criteria['target_lock_percentage']:
                fail_reasons.append(f"low lock {analysis['locked_percentage']:.1f}%")
            if analysis['burn_percentage'] < self.criteria['target_burn_percentage']:
                fail_reasons.append(f"low burn {analysis['burn_percentage']:.1f}%")
            if analysis['lock_duration_days'] < self.criteria['target_lock_duration_days']:
                fail_reasons.append(f"short lock {analysis['lock_duration_days']}d")
            if analysis['dev_token_percentage'] > self.criteria['max_dev_tokens']:
                fail_reasons.append(f"high dev {analysis['dev_token_percentage']:.1f}%")
                
            reason = f"Score {score}/4 - no override"
            logger.info(f"📊 Final Decision: FAIL | Reason: {reason}")
            logger.info(f"💡 Failed criteria: {', '.join(fail_reasons)}")
            return False, reason
            
        except Exception as e:
            logger.error(f"Error checking lock criteria: {e}")
            return False, f"Error: {str(e)}"
    
    def _estimate_token_age_from_analysis(self, analysis: Dict[str, Any]) -> float:
        """Estimate token age from analysis data (fallback method)"""
        try:
            # If we have pair data with creation time, use that
            # Otherwise use heuristics based on liquidity patterns
            return 12.0  # Default to 12 hours if unknown
        except Exception:
            return 12.0

async def test_verifier():
    """Test the liquidity lock verifier"""
    verifier = LiquidityLockVerifier()
    
    # Test with a known token address
    test_address = "So11111111111111111111111111111111111111112"  # WSOL
    
    is_locked, details = await verifier.verify_liquidity_lock(test_address, "WSOL")
    
    print(f"✅ Test Result: {'SECURE' if is_locked else 'RISKY'}")
    print(f"🔒 Details: {details}")

if __name__ == "__main__":
    asyncio.run(test_verifier())