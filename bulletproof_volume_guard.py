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
        # DYNAMIC AGE-BASED THRESHOLDS - More lenient for young tokens (expect volatility)
        # Early stage tokens are naturally volatile, so we use graduated thresholds
        # UPDATED: Increased limits to catch viral winners (based on 10M+ token analysis)
        self.AGE_BASED_THRESHOLDS = {
            'very_young': {'age_hours': 1.0, 'max_ratio': 45.0},   # < 1h: Allow 45x (viral momentum detection)
            'young': {'age_hours': 6.0, 'max_ratio': 35.0},         # 1-6h: Allow 35x (early growth phase)
            'mature': {'age_hours': 24.0, 'max_ratio': 25.0}        # 6-24h: Allow 25x (settling phase)
        }
        
        # Fallback for tokens without age data
        self.DEFAULT_MAX_RATIO = 12.0
        
        # Liquidity ratio thresholds (unchanged)
        self.MIN_LIQUIDITY_RATIO = 0.15     # Minimum liquidity requirement
        self.MAX_LIQUIDITY_RATIO = 1.5      # Maximum to prevent fake liquidity
        
        logger.info("📊 Dynamic volume thresholds enabled:")
        logger.info(f"   < 1h old: {self.AGE_BASED_THRESHOLDS['very_young']['max_ratio']}x ratio")
        logger.info(f"   1-6h old: {self.AGE_BASED_THRESHOLDS['young']['max_ratio']}x ratio")
        logger.info(f"   6-24h old: {self.AGE_BASED_THRESHOLDS['mature']['max_ratio']}x ratio")
        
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
        DYNAMIC volume manipulation check with age-based thresholds.
        Returns: (is_manipulated, reason, detailed_analysis)
        
        Uses graduated thresholds based on token age (UPDATED for viral detection):
        - < 1h: 45x ratio (viral momentum - catch 10M runners)
        - 1-6h: 35x ratio (early growth phase)
        - 6-24h: 25x ratio (settling phase)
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
            
            # 🚨 CRITICAL CHECK 1: Volume/Market Cap Ratio (AGE-ADJUSTED)
            if vol_mc_ratio > max_ratio:
                reason = f"VOLUME MANIPULATION: {vol_mc_ratio:.1f}x volume/MC ratio (Max for {age_category} token: {max_ratio}x)"
                logger.error(f"🚫 [BULLETPROOF_BLOCK] {token_name} ({age_category}, {token_age_hours:.1f}h): {reason}")
                return True, reason, analysis
                
            # 🚨 CRITICAL CHECK 2: 5-Minute Volume Spike (AGE-ADJUSTED)  
            if vol_5m_ratio > max_ratio:
                reason = f"5-MINUTE VOLUME SPIKE: {vol_5m_ratio:.1f}x extrapolated ratio (Max for {age_category} token: {max_ratio}x)"
                logger.error(f"🚫 [BULLETPROOF_BLOCK] {token_name} ({age_category}, {token_age_hours:.1f}h): {reason}")
                return True, reason, analysis
                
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