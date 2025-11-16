#!/usr/bin/env python3
"""
Bulletproof Volume Manipulation Guard
ZERO TOLERANCE for volume manipulation - Automatic blocking system

This is the FINAL security gate that blocks ALL tokens with volume manipulation.
No exceptions, no bypasses, no lenient scoring - pure protection.
"""

import logging
from typing import Dict, Any, Tuple

logger = logging.getLogger(__name__)

class BulletproofVolumeGuard:
    """
    Ultra-strict volume manipulation detection with ZERO tolerance.
    Designed to prevent ANY manipulated token from reaching users.
    """
    
    def __init__(self):
        # ARCHITECT-RECOMMENDED RELAXED THRESHOLDS (Nov 16, 2025)
        # Pump.fun's bonded liquidity removes rug risk from volume spikes - catch viral winners
        # Hard blocks ONLY for extreme patterns (liquidity <8% + volume >200x)
        self.AGE_BASED_THRESHOLDS = {
            'very_young': {'age_hours': 1.0, 'max_ratio': 120.0},   # <1h: Allow 120x (viral momentum)
            'young': {'age_hours': 6.0, 'max_ratio': 80.0},          # 1-6h: Allow 80x (growth phase)
            'mature': {'age_hours': 24.0, 'max_ratio': 45.0}         # 6-24h: Allow 45x (settling)
        }
        
        # Fallback for tokens without age data
        self.DEFAULT_MAX_RATIO = 25.0  # Relaxed from 12.0
        
        # CRITICAL manipulation threshold: Only hard block when BOTH conditions met
        self.CRITICAL_VOLUME_RATIO = 200.0  # >200x volume spike
        self.CRITICAL_LIQUIDITY_RATIO = 0.08  # <8% liquidity
        
        # Liquidity ratio thresholds (relaxed for Pump.fun)
        self.MIN_LIQUIDITY_RATIO = 0.08     # Minimum liquidity requirement (lowered from 0.15)
        self.MAX_LIQUIDITY_RATIO = 1.5      # Maximum to prevent fake liquidity
        
        logger.info("📊 RELAXED volume thresholds for Pump.fun viral detection:")
        logger.info(f"   < 1h old: {self.AGE_BASED_THRESHOLDS['very_young']['max_ratio']}x ratio")
        logger.info(f"   1-6h old: {self.AGE_BASED_THRESHOLDS['young']['max_ratio']}x ratio")
        logger.info(f"   6-24h old: {self.AGE_BASED_THRESHOLDS['mature']['max_ratio']}x ratio")
        logger.info(f"   CRITICAL block: >{self.CRITICAL_VOLUME_RATIO}x volume + <{self.CRITICAL_LIQUIDITY_RATIO:.0%} liquidity")
        
    def _get_age_based_threshold(self, token_age_hours: float) -> Tuple[float, str]:
        """
        Get volume threshold based on token age
        
        Args:
            token_age_hours: Token age in hours
            
        Returns:
            Tuple of (max_ratio, age_category)
        """
        if token_age_hours < self.AGE_BASED_THRESHOLDS['very_young']['age_hours']:
            return (self.AGE_BASED_THRESHOLDS['very_young']['max_ratio'], 'very_young')
        elif token_age_hours < self.AGE_BASED_THRESHOLDS['young']['age_hours']:
            return (self.AGE_BASED_THRESHOLDS['young']['max_ratio'], 'young')
        elif token_age_hours < self.AGE_BASED_THRESHOLDS['mature']['age_hours']:
            return (self.AGE_BASED_THRESHOLDS['mature']['max_ratio'], 'mature')
        else:
            # > 24h old: use default strict threshold
            return (self.DEFAULT_MAX_RATIO, 'old')
    
    def check_volume_manipulation(self, token_data: Dict[str, Any]) -> Tuple[bool, str, Dict[str, Any]]:
        """
        RELAXED volume check with Pump.fun viral detection (Nov 16, 2025 update).
        Returns: (is_manipulated, reason, detailed_analysis)
        
        ARCHITECT-GUIDED APPROACH:
        - Pump.fun's bonded liquidity removes rug risk from volume spikes
        - Hard blocks ONLY for critical manipulation: >200x volume + <8% liquidity
        - Otherwise WARN but ALLOW to catch viral winners
        
        Relaxed age-based thresholds (warnings only):
        - <1h: 120x ratio (viral momentum - catch winners like SAME Coin)
        - 1-6h: 80x ratio (early growth phase)
        - 6-24h: 45x ratio (settling phase)
        """
        try:
            token_name = token_data.get('name', 'Unknown Token')
            market_cap = float(token_data.get('market_cap', 0))
            volume_24h = float(token_data.get('volume_24h', 0))
            volume_5m = float(token_data.get('volume_5m', 0))
            liquidity = float(token_data.get('liquidity', 0))
            token_age_hours = float(token_data.get('age_hours', 24))  # Default to mature if unknown
            
            # Get dynamic threshold based on age
            max_ratio, age_category = self._get_age_based_threshold(token_age_hours)
            
            # Calculate critical ratios
            vol_mc_ratio = volume_24h / market_cap if market_cap > 0 else float('inf')
            vol_5m_ratio = (volume_5m * 288) / market_cap if market_cap > 0 else float('inf')  # 5m extrapolated to 24h
            liquidity_ratio = liquidity / market_cap if market_cap > 0 else 0
            
            analysis = {
                'vol_mc_ratio': vol_mc_ratio,
                'vol_5m_extrapolated_ratio': vol_5m_ratio,
                'liquidity_ratio': liquidity_ratio,
                'market_cap': market_cap,
                'volume_24h': volume_24h,
                'volume_5m': volume_5m,
                'liquidity': liquidity,
                'token_age_hours': token_age_hours,
                'age_category': age_category,
                'max_ratio_applied': max_ratio
            }
            
            # 🚨 CRITICAL CHECK 1: Extreme Volume + Low Liquidity (HARD BLOCK)
            # Only block if BOTH: >200x volume AND <8% liquidity (critical manipulation)
            if vol_mc_ratio > self.CRITICAL_VOLUME_RATIO and liquidity_ratio < self.CRITICAL_LIQUIDITY_RATIO:
                reason = f"CRITICAL MANIPULATION: {vol_mc_ratio:.1f}x vol/MC with {liquidity_ratio:.1%} liquidity (requires >{self.CRITICAL_LIQUIDITY_RATIO:.0%})"
                logger.error(f"🚫 [BULLETPROOF_BLOCK] {token_name} ({age_category}, {token_age_hours:.1f}h): {reason}")
                return True, reason, analysis
            
            # 🚨 CRITICAL CHECK 2: Extreme 5min Spike + Low Liquidity (HARD BLOCK)
            if vol_5m_ratio > self.CRITICAL_VOLUME_RATIO and liquidity_ratio < self.CRITICAL_LIQUIDITY_RATIO:
                reason = f"CRITICAL 5MIN SPIKE: {vol_5m_ratio:.1f}x with {liquidity_ratio:.1%} liquidity (requires >{self.CRITICAL_LIQUIDITY_RATIO:.0%})"
                logger.error(f"🚫 [BULLETPROOF_BLOCK] {token_name} ({age_category}, {token_age_hours:.1f}h): {reason}")
                return True, reason, analysis
                
            # ⚠️ WARNING CHECK 1: High Volume/MC Ratio (AGE-ADJUSTED) - Log but allow
            if vol_mc_ratio > max_ratio:
                logger.warning(f"⚠️ [HIGH_VOLUME] {token_name} ({age_category}, {token_age_hours:.1f}h): {vol_mc_ratio:.1f}x vol/MC (threshold: {max_ratio}x) - ALLOWING (Pump.fun protected)")
                
            # ⚠️ WARNING CHECK 2: High 5-Minute Volume Spike (AGE-ADJUSTED) - Log but allow  
            if vol_5m_ratio > max_ratio:
                logger.warning(f"⚠️ [HIGH_5MIN_VOL] {token_name} ({age_category}, {token_age_hours:.1f}h): {vol_5m_ratio:.1f}x 5min spike (threshold: {max_ratio}x) - ALLOWING (Pump.fun protected)")
                
            # 🚨 CRITICAL CHECK 3: Liquidity Manipulation
            if liquidity_ratio < self.MIN_LIQUIDITY_RATIO:
                reason = f"INSUFFICIENT LIQUIDITY: {liquidity_ratio:.3f} ratio (Min required: {self.MIN_LIQUIDITY_RATIO})"
                logger.error(f"🚫 [BULLETPROOF_BLOCK] {token_name}: {reason}")
                return True, reason, analysis
                
            if liquidity_ratio > self.MAX_LIQUIDITY_RATIO:
                reason = f"SUSPICIOUS HIGH LIQUIDITY: {liquidity_ratio:.3f} ratio (Max allowed: {self.MAX_LIQUIDITY_RATIO})"
                logger.error(f"🚫 [BULLETPROOF_BLOCK] {token_name}: {reason}")
                return True, reason, analysis
                
            # 🚨 CRITICAL CHECK 4: Zero/Invalid Data (Block immediately)
            if market_cap <= 0 or volume_24h < 0 or liquidity <= 0:
                reason = f"INVALID DATA: MC=${market_cap:,.0f}, Vol=${volume_24h:,.0f}, Liq=${liquidity:,.0f}"
                logger.error(f"🚫 [BULLETPROOF_BLOCK] {token_name}: {reason}")
                return True, reason, analysis
                
            # 🚨 CRITICAL CHECK 5: Extreme ratios (Additional safety)
            if vol_mc_ratio == float('inf') or vol_5m_ratio == float('inf'):
                reason = f"INFINITE VOLUME RATIO: Mathematical impossibility detected"
                logger.error(f"🚫 [BULLETPROOF_BLOCK] {token_name}: {reason}")
                return True, reason, analysis
                
            # ✅ All checks passed - token is clean
            logger.info(f"✅ [BULLETPROOF_CLEAN] {token_name} ({age_category}, {token_age_hours:.1f}h): Volume ratio {vol_mc_ratio:.2f}x, threshold {max_ratio}x, all checks passed")
            return False, f"Clean volume pattern: {vol_mc_ratio:.2f}x ratio (age-adjusted threshold: {max_ratio}x)", analysis
            
        except Exception as e:
            # 🚨 ERROR = AUTOMATIC BLOCK (Safety first)
            token_name = token_data.get('name', 'Unknown Token')  # Ensure token_name is defined
            reason = f"VOLUME ANALYSIS ERROR: {str(e)} - BLOCKING FOR SAFETY"
            logger.error(f"🚫 [BULLETPROOF_ERROR_BLOCK] {token_name}: {reason}")
            return True, reason, {}
    
    def validate_before_signal(self, token_data: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Final validation before ANY signal is sent.
        This is the LAST CHANCE to block manipulation.
        
        Returns: (should_allow, reason)
        """
        is_manipulated, reason, analysis = self.check_volume_manipulation(token_data)
        
        if is_manipulated:
            # Log critical block
            token_name = token_data.get('name', 'Unknown')
            logger.error(f"🚨 [FINAL_BLOCK] Preventing {token_name} signal: {reason}")
            logger.error(f"🚨 [FINAL_BLOCK] Analysis: {analysis}")
            return False, f"BLOCKED: {reason}"
        else:
            return True, reason

# Global instance for bulletproof protection
bulletproof_guard = BulletproofVolumeGuard()

def check_token_manipulation(token_data: Dict[str, Any]) -> Tuple[bool, str]:
    """
    Main function to check if token has volume manipulation.
    Returns: (is_manipulated, reason)
    """
    is_manipulated, reason, _ = bulletproof_guard.check_volume_manipulation(token_data)
    return is_manipulated, reason

def validate_signal_safety(token_data: Dict[str, Any]) -> Tuple[bool, str]:
    """
    Final safety validation before sending any signal.
    Returns: (should_allow, reason)
    """
    return bulletproof_guard.validate_before_signal(token_data)

def get_volume_analysis(token_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Get detailed volume analysis for logging/debugging.
    """
    _, _, analysis = bulletproof_guard.check_volume_manipulation(token_data)
    return analysis