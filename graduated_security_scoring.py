#!/usr/bin/env python3
"""
GRADUATED SECURITY RISK SCORING SYSTEM
=======================================

Instead of hard blocking tokens, this assigns risk points and lets AI/social decide.

Risk Points:
  -3: No locked liquidity (high risk)
  -2: < 10 LP holders (medium risk)  
  -2: LP unlocks < 24h (medium risk)
  +3: Locked LP 1+ month (safe)
  +2: Renounced contract (safe)

Pass everything to AI/social if risk score >= -3 (not obviously a rug).
AI conviction filters it later.
"""

import logging
import time
from typing import Dict, Any, Tuple, Optional

logger = logging.getLogger(__name__)


class GraduatedSecurityScoring:
    """
    Graduated security risk scoring system
    Assigns risk points instead of hard blocking
    """
    
    def __init__(self):
        """Initialize graduated security scoring"""
        self.min_risk_threshold = -3  # Pass if >= -3 (not total rug obvious)
        
        # Critical blocks (still hard reject obvious scams)
        self.critical_blocks = ['HONEYPOT_DETECTED', 'CANNOT_SELL', 'FREEZE_AUTHORITY_PRESENT']
        
        logger.info("📊 Graduated Security Risk Scoring initialized")
        logger.info(f"   Min risk threshold: {self.min_risk_threshold} (pass if >= -3)")
        logger.info(f"   Critical auto-blocks: {', '.join(self.critical_blocks)}")
    
    def calculate_risk_score(self, goplus_data: Dict[str, Any], dexscreener_data: Optional[Dict[str, Any]] = None) -> Tuple[int, Dict[str, Any]]:
        """
        Calculate graduated risk score for a token
        
        Args:
            goplus_data: Raw GoPlus API response
            dexscreener_data: Optional DexScreener data for cross-checking
            
        Returns:
            Tuple of (risk_score, scoring_details)
        """
        risk_score = 0
        score_breakdown = []
        risk_factors = []
        
        # CRITICAL: Hard reject honeypots and tokens you can't sell
        is_honeypot = goplus_data.get('is_honeypot', '0')
        if is_honeypot == '1':
            risk_factors.append("HONEYPOT_DETECTED")
            score_breakdown.append("🚨 HONEYPOT: CRITICAL BLOCK")
            logger.error(f"🚨 HONEYPOT DETECTED - HARD REJECT")
            return -999, {
                'risk_score': -999,
                'pass_to_ai': False,
                'score_breakdown': score_breakdown,
                'risk_factors': risk_factors,
                'block_reason': 'CRITICAL: Honeypot detected',
                'holder_count': int(goplus_data.get('holder_count', '0')),
                'lp_holder_count': int(goplus_data.get('lp_holder_count', '0')),
                'lp_locked': False,
                'ownership_renounced': False,
                'buy_tax': float(goplus_data.get('buy_tax', 0)),
                'sell_tax': float(goplus_data.get('sell_tax', 0)),
                'timestamp': int(time.time())
            }
        
        can_sell_all = goplus_data.get('can_sell_all', '1')
        if can_sell_all != '1':
            risk_factors.append("CANNOT_SELL")
            score_breakdown.append("🚨 CANNOT SELL: CRITICAL BLOCK")
            logger.error(f"🚨 CANNOT SELL - HARD REJECT")
            return -999, {
                'risk_score': -999,
                'pass_to_ai': False,
                'score_breakdown': score_breakdown,
                'risk_factors': risk_factors,
                'block_reason': 'CRITICAL: Cannot sell tokens',
                'holder_count': int(goplus_data.get('holder_count', '0')),
                'lp_holder_count': int(goplus_data.get('lp_holder_count', '0')),
                'lp_locked': False,
                'ownership_renounced': False,
                'buy_tax': float(goplus_data.get('buy_tax', 0)),
                'sell_tax': float(goplus_data.get('sell_tax', 0)),
                'timestamp': int(time.time())
            }
        
        # CRITICAL: Hard reject tokens with freeze authority (creator can freeze all transfers)
        freeze_authority = goplus_data.get('freeze_authority', '0')
        if freeze_authority == '1':
            risk_factors.append("FREEZE_AUTHORITY_PRESENT")
            score_breakdown.append("🚨 FREEZE AUTHORITY: CRITICAL BLOCK (creator can freeze all transfers)")
            logger.error(f"🚨 FREEZE AUTHORITY PRESENT - HARD REJECT (instant rug risk)")
            logger.info(f"🔒 Security Check: FREEZE_AUTHORITY={freeze_authority} - REJECTING")
            return -999, {
                'risk_score': -999,
                'pass_to_ai': False,
                'score_breakdown': score_breakdown,
                'risk_factors': risk_factors,
                'block_reason': 'CRITICAL: Freeze authority present - creator can freeze all transfers',
                'holder_count': 0,
                'lp_holder_count': 0,
                'lp_locked': False,
                'ownership_renounced': False,
                'buy_tax': 0,
                'sell_tax': 0
            }
        
        # Check liquidity lock status AND amount AND duration
        # CRITICAL: GoPlus returns "0" for MISSING data, not actual 0 holders
        # Only values > 0 are reliable - treat "0" as uncertain/missing
        lp_holder_count_raw = goplus_data.get('lp_holder_count')
        if lp_holder_count_raw is None or lp_holder_count_raw == '' or lp_holder_count_raw == '0':
            lp_holder_count = None  # Missing/"0" data - treat as UNCERTAIN
            logger.info(f"🔍 lp_holder_count is MISSING/ZERO - treating as uncertain (GoPlus uses '0' for missing data)")
        else:
            try:
                lp_holder_count = int(lp_holder_count_raw)
                logger.info(f"🔍 lp_holder_count = {lp_holder_count} (explicit value from API)")
            except (ValueError, TypeError):
                lp_holder_count = None  # Invalid data - treat as UNCERTAIN
                logger.warning(f"⚠️ Invalid lp_holder_count format: {lp_holder_count_raw}")
        
        lp_locked = False
        lp_lock_duration_days = None
        MIN_LP_LOCK_AMOUNT = 60000  # $60K minimum locked liquidity
        MIN_SAFE_LOCK_DAYS = 30  # 30+ days lock required for safety
        
        # CRITICAL: Track if ANY locked liquidity exists (for hard requirement check later)
        has_any_locked_liquidity = False
        logger.info(f"🔍 [LP LOCK TRACKING] Initialized has_any_locked_liquidity=False")
        
        # Check LP holders for lock duration from GoPlus
        lp_holders = goplus_data.get('lp_holders', [])
        logger.info(f"🔍 [LP LOCK TRACKING] GoPlus lp_holders count: {len(lp_holders) if lp_holders else 0}")
        
        if lp_holders and isinstance(lp_holders, list):
            current_time = int(time.time())
            
            for holder in lp_holders:
                # Check for lock/locker indicators
                holder_tag = holder.get('tag', '').lower()
                logger.info(f"🔍 [LP LOCK TRACKING] Checking holder tag: '{holder_tag}'")
                
                if 'lock' in holder_tag or 'locker' in holder_tag:
                    # Found a locked holder - this counts as "some" locked liquidity
                    has_any_locked_liquidity = True
                    logger.info(f"🔒 GoPlus detected LP lock tag: {holder_tag}")
                    logger.info(f"🔍 [LP LOCK TRACKING] SET has_any_locked_liquidity=TRUE (GoPlus lock tag)")
                    
                    # Check unlock time for duration scoring
                    unlock_time = holder.get('unlock_time', 0)
                    if unlock_time:
                        try:
                            unlock_timestamp = int(unlock_time)
                            days_until_unlock = (unlock_timestamp - current_time) / 86400  # seconds to days
                            lp_lock_duration_days = max(lp_lock_duration_days or 0, days_until_unlock)
                            logger.info(f"🔒 LP lock found: {days_until_unlock:.1f} days remaining")
                        except (ValueError, TypeError):
                            logger.warning(f"⚠️ Invalid unlock_time format: {unlock_time}")
        
        # Check DexScreener for lock status first
        logger.info(f"🔍 [LP LOCK TRACKING] Before DexScreener check: has_any_locked_liquidity={has_any_locked_liquidity}")
        
        if dexscreener_data:
            from dexscreener_data_verifier import DexScreenerDataVerifier
            verifier = DexScreenerDataVerifier()
            is_locked_dex, lock_reason = verifier.is_liquidity_locked_dexscreener(dexscreener_data)
            logger.info(f"🔍 [LP LOCK TRACKING] DexScreener lock status: is_locked={is_locked_dex}, reason='{lock_reason}'")
            
            if is_locked_dex:
                # LP is locked - now verify AMOUNT locked is sufficient
                liquidity_usd = dexscreener_data.get('liquidity', {}).get('usd', 0)
                
                # Safety: Convert to float and handle None/null values
                try:
                    liquidity_usd = float(liquidity_usd) if liquidity_usd is not None else 0.0
                except (TypeError, ValueError):
                    liquidity_usd = 0.0
                
                if liquidity_usd >= MIN_LP_LOCK_AMOUNT:
                    lp_locked = True
                    has_any_locked_liquidity = True  # CRITICAL: Track that we found locked LP
                    logger.info(f"🔍 [LP LOCK TRACKING] SET has_any_locked_liquidity=TRUE (DexScreener ${liquidity_usd:,.0f} >= ${MIN_LP_LOCK_AMOUNT:,.0f})")
                    
                    # CRITICAL: Check lock DURATION (not just amount)
                    if lp_lock_duration_days is not None:
                        if lp_lock_duration_days >= MIN_SAFE_LOCK_DAYS:
                            # Safe: 30+ days lock
                            score_breakdown.append(f"✅ LP LOCKED ${liquidity_usd:,.0f} for {lp_lock_duration_days:.0f} days: +5 points")
                            risk_score += 5
                            logger.info(f"🔒 [LP LOCK] SAFE: ${liquidity_usd:,.0f} locked for {lp_lock_duration_days:.0f} days: +5 points")
                        elif lp_lock_duration_days >= 7:
                            # Medium risk: 7-30 days lock
                            risk_factors.append(f"SHORT_LP_LOCK_{lp_lock_duration_days:.0f}_DAYS")
                            score_breakdown.append(f"⚠️ LP locked ${liquidity_usd:,.0f} but only {lp_lock_duration_days:.0f} days: -3 points")
                            risk_score -= 3
                            logger.warning(f"⚠️ LP lock expires in {lp_lock_duration_days:.0f} days (need {MIN_SAFE_LOCK_DAYS}+): -3 points")
                        else:
                            # High risk: < 7 days lock
                            risk_factors.append(f"VERY_SHORT_LP_LOCK_{lp_lock_duration_days:.0f}_DAYS")
                            score_breakdown.append(f"❌ LP locked ${liquidity_usd:,.0f} but expires in {lp_lock_duration_days:.0f} days: -5 points")
                            risk_score -= 5
                            logger.error(f"❌ LP lock expires in {lp_lock_duration_days:.0f} days (very short): -5 points")
                    else:
                        # Unknown duration - proceed with caution (no duration penalty but also no duration bonus)
                        score_breakdown.append(f"✅ LP LOCKED ${liquidity_usd:,.0f} (duration unknown): +1 point")
                        risk_score += 1
                        has_any_locked_liquidity = True  # CRITICAL: Track that we found locked LP
                        logger.info(f"✅ LP LOCKED ${liquidity_usd:,.0f} (duration unknown): +1 point")
                        logger.info(f"🔍 [LP LOCK TRACKING] SET has_any_locked_liquidity=TRUE (DexScreener locked, duration unknown)")
                else:
                    # LP locked but amount too small - still counts as "some" locked LP (prevents hard reject)
                    lp_locked = False  # Not enough for optimal scoring
                    has_any_locked_liquidity = True  # But at least SOME LP is locked (prevents rug)
                    risk_factors.append(f"LP_LOCK_TOO_SMALL_${liquidity_usd:.0f}")
                    score_breakdown.append(f"⚠️ LP locked but only ${liquidity_usd:,.0f} < ${MIN_LP_LOCK_AMOUNT:,.0f}: -3 points")
                    risk_score -= 3
                    logger.warning(f"⚠️ LP locked but only ${liquidity_usd:,.0f} (need ${MIN_LP_LOCK_AMOUNT:,.0f}): -3 points")
                    logger.info(f"🔍 [LP LOCK TRACKING] SET has_any_locked_liquidity=TRUE (DexScreener locked but < $60K)")
        
        # If not locked via DexScreener, check GoPlus holder count
        # Track whether we can CONFIRM the liquidity is unlocked (vs just missing data)
        confirmed_unlocked = False
        
        if not lp_locked:
            if lp_holder_count is None:
                # Missing/null/"0" data = UNCERTAIN (not confirmed unlocked)
                # Note: GoPlus returns "0" for missing data, so this is the most common case
                risk_factors.append("LP_HOLDER_COUNT_MISSING")
                score_breakdown.append("⚠️ LP holder count unknown: -2 points (uncertain)")
                risk_score -= 2
                logger.warning(f"⚠️ LP holder count missing/zero (uncertain lock status): -2 points")
            elif lp_holder_count > 5:
                # Multiple holders = LP not locked in contract (CONFIRMED UNLOCKED)
                confirmed_unlocked = True
                risk_factors.append(f"LP_NOT_LOCKED_{lp_holder_count}_HOLDERS")
                score_breakdown.append(f"❌ Confirmed {lp_holder_count} LP holders: CRITICAL (not locked)")
                risk_score -= 3
                logger.error(f"❌ CONFIRMED {lp_holder_count} LP holders (not locked): -3 points")
            else:
                # 1-5 holders = likely locked but not confirmed (UNCERTAIN, not confirmed unlocked)
                risk_factors.append(f"LOW_LP_HOLDERS_{lp_holder_count}")
                score_breakdown.append(f"⚠️ {lp_holder_count} LP holders: -2 points (medium risk)")
                risk_score -= 2
                logger.warning(f"⚠️ {lp_holder_count} LP holders (likely locked): -2 points")
        
        # Check holder count
        holder_count = int(goplus_data.get('holder_count', '0'))
        if holder_count < 10:
            risk_factors.append(f"LOW_HOLDER_COUNT_{holder_count}")
            score_breakdown.append(f"⚠️ < 10 holders ({holder_count}): -2 points")
            risk_score -= 2
            logger.warning(f"⚠️ Low holder count ({holder_count}): -2 points")
        
        # Check ownership renounced (POSITIVE)
        owner_address = goplus_data.get('owner_address', '')
        is_renounced = (not owner_address or owner_address == '0x0000000000000000000000000000000000000000')
        if is_renounced:
            score_breakdown.append("✅ Renounced contract: +2 points")
            risk_score += 2
            logger.info(f"✅ Renounced contract: +2 points")
        else:
            risk_factors.append("OWNERSHIP_NOT_RENOUNCED")
            score_breakdown.append("⚠️ Ownership not renounced: noted")
            logger.warning(f"⚠️ Ownership not renounced")
        
        # Check for ability to take back ownership
        can_take_back = goplus_data.get('can_take_back_ownership', '0')
        if can_take_back == '1':
            risk_factors.append("CAN_TAKE_BACK_OWNERSHIP")
            score_breakdown.append("⚠️ Can take back ownership: -1 point")
            risk_score -= 1
            logger.warning(f"⚠️ Can take back ownership: -1 point")
        
        # Check liquidity amount
        # CRITICAL: GoPlus returns "0" for MISSING data, not actual 0 liquidity
        # Only penalize if we have CONFIRMED zero liquidity from a reliable source
        liquidity_info = goplus_data.get('lp_total_supply', '0')
        if liquidity_info and liquidity_info != '0' and float(liquidity_info) == 0:
            # Only penalize if we have explicit non-zero value that equals 0 (rare)
            risk_factors.append("NO_LIQUIDITY")
            score_breakdown.append("❌ No liquidity: -2 points")
            risk_score -= 2
            logger.warning(f"❌ No liquidity (confirmed): -2 points")
        elif not liquidity_info or liquidity_info == '0':
            # GoPlus "0" or missing = uncertain, don't penalize
            logger.info(f"ℹ️ Liquidity data missing/uncertain (value='{liquidity_info}') - no penalty")
        
        # Check buy/sell tax
        buy_tax = float(goplus_data.get('buy_tax', '0'))
        sell_tax = float(goplus_data.get('sell_tax', '0'))
        if buy_tax > 0.10 or sell_tax > 0.10:  # >10% tax
            risk_factors.append(f"HIGH_TAX_BUY_{buy_tax}_SELL_{sell_tax}")
            score_breakdown.append(f"⚠️ High tax (buy:{buy_tax*100:.0f}%, sell:{sell_tax*100:.0f}%): -1 point")
            risk_score -= 1
            logger.warning(f"⚠️ High tax: -1 point")
        
        # 🚨 HARD BLOCK: CONFIRMED UNLOCKED LIQUIDITY
        # Distinguish between "missing lock data" (uncertain) vs "confirmed unlocked" (rug risk)
        # confirmed_unlocked = True when lp_holder_count == 0 OR lp_holder_count > 5
        # This prevents rugs while still allowing tokens with missing/uncertain lock data
        logger.info(f"🔍 [LP LOCK TRACKING] FINAL CHECK: has_any_locked_liquidity={has_any_locked_liquidity}, confirmed_unlocked={confirmed_unlocked}")
        
        if confirmed_unlocked:
            risk_factors.append("CONFIRMED_UNLOCKED_LIQUIDITY_HARD_BLOCK")
            score_breakdown.append("🚨 CONFIRMED UNLOCKED LIQUIDITY: CRITICAL BLOCK (rug risk)")
            logger.error(f"🚨 CONFIRMED UNLOCKED LIQUIDITY - HARD REJECT (prevents rugs)")
            logger.info(f"🔒 [LP LOCK] CONFIRMED unlocked (lp_holder_count={lp_holder_count}) - REJECTING")
            return -999, {
                'risk_score': -999,
                'pass_to_ai': False,
                'score_breakdown': score_breakdown,
                'risk_factors': risk_factors,
                'block_reason': f'CRITICAL: Confirmed unlocked liquidity (lp_holder_count={lp_holder_count}) - high rug pull risk',
                'holder_count': holder_count,
                'lp_holder_count': lp_holder_count,
                'lp_locked': False,
                'has_any_locked_liquidity': False,
                'ownership_renounced': is_renounced,
                'buy_tax': buy_tax,
                'sell_tax': sell_tax,
                'timestamp': int(time.time())
            }
        elif not has_any_locked_liquidity:
            # Missing/uncertain lock data - allow through with score penalty
            logger.warning(f"⚠️ UNCERTAIN LP LOCK STATUS - Relying on risk score to filter")
            logger.info(f"🔒 [LP LOCK] Uncertain lock status (lp_holder_count={lp_holder_count}), allowing through based on score (risk_score={risk_score})")
        
        # Determine if we pass to AI stage
        pass_to_ai = risk_score >= self.min_risk_threshold
        
        scoring_details = {
            'risk_score': risk_score,
            'pass_to_ai': pass_to_ai,
            'score_breakdown': score_breakdown,
            'risk_factors': risk_factors,
            'holder_count': holder_count,
            'lp_holder_count': lp_holder_count,
            'lp_locked': lp_locked,
            'has_any_locked_liquidity': has_any_locked_liquidity,  # CRITICAL: Propagate for defensive check
            'ownership_renounced': is_renounced,
            'buy_tax': buy_tax,
            'sell_tax': sell_tax,
            'timestamp': int(time.time())
        }
        
        # Log result
        if pass_to_ai:
            logger.info(f"✅ PASS TO AI: Risk score {risk_score} >= {self.min_risk_threshold}")
            logger.info(f"   Breakdown: {' | '.join(score_breakdown)}")
        else:
            logger.warning(f"⚠️ BLOCK: Risk score {risk_score} < {self.min_risk_threshold}")
            logger.warning(f"   Breakdown: {' | '.join(score_breakdown)}")
        
        return risk_score, scoring_details
    
    async def verify_token_with_risk_scoring(self, token_address: str, goplus_data: Dict[str, Any], dexscreener_data: Optional[Dict[str, Any]] = None) -> Tuple[bool, int, Dict[str, Any]]:
        """
        Verify token using graduated risk scoring
        
        Args:
            token_address: Token address
            goplus_data: GoPlus API data
            dexscreener_data: Optional DexScreener data
            
        Returns:
            Tuple of (pass_to_ai, risk_score, scoring_details)
        """
        logger.info(f"📊 [GRADUATED SCORING] Starting risk calculation for {token_address[:8]}...")
        
        risk_score, scoring_details = self.calculate_risk_score(goplus_data, dexscreener_data)
        
        pass_to_ai = scoring_details['pass_to_ai']
        
        scoring_details['token_address'] = token_address
        scoring_details['verification_type'] = 'graduated_risk_scoring'
        
        logger.info(f"📊 [GRADUATED SCORING] Completed for {token_address[:8]}: risk_score={risk_score}, pass_to_ai={pass_to_ai}")
        logger.info(f"📊 [SCORE BREAKDOWN] {' | '.join(scoring_details.get('score_breakdown', []))}")
        
        return pass_to_ai, risk_score, scoring_details


# Global instance
graduated_scorer = GraduatedSecurityScoring()


async def verify_token_with_risk_scoring(token_address: str, goplus_data: Dict[str, Any], dexscreener_data: Optional[Dict[str, Any]] = None) -> Tuple[bool, int, Dict[str, Any]]:
    """
    Main function for graduated risk scoring
    
    Args:
        token_address: Token address
        goplus_data: GoPlus API data
        dexscreener_data: Optional DexScreener data
        
    Returns:
        Tuple of (pass_to_ai, risk_score, scoring_details)
    """
    return await graduated_scorer.verify_token_with_risk_scoring(token_address, goplus_data, dexscreener_data)
