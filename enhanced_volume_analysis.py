#!/usr/bin/env python3
"""
Enhanced Volume Analysis - Sophisticated volume multiplier system
Prevents rug tokens from getting through with proper volume pattern analysis
"""

import logging
import time
from typing import Dict, Any, Tuple
import statistics

logger = logging.getLogger(__name__)

class EnhancedVolumeAnalyzer:
    def __init__(self):
        """Initialize enhanced volume analysis with anti-rug protection"""
        self.volume_history = {}  # Track volume patterns
        
    def analyze_volume_patterns(self, token_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Sophisticated volume analysis to detect organic vs manipulated volume
        Returns detailed analysis including rug risk assessment
        """
        try:
            address = token_data.get('address', '')
            market_cap = float(token_data.get('market_cap', 0))
            volume_24h = float(token_data.get('volume_24h', 0))
            volume_5m = float(token_data.get('volume_5m', 0))
            liquidity = float(token_data.get('liquidity', 0))
            age_hours = float(token_data.get('token_age_hours', 0))
            
            # Calculate key ratios
            vol_mc_ratio = volume_24h / market_cap if market_cap > 0 else 0
            vol_5m_mc_ratio = (volume_5m * 288) / market_cap if market_cap > 0 else 0  # Extrapolate 5m to 24h
            liquidity_ratio = liquidity / market_cap if market_cap > 0 else 0
            
            # Volume pattern analysis
            analysis = {
                'vol_mc_ratio': vol_mc_ratio,
                'vol_5m_extrapolated_ratio': vol_5m_mc_ratio,
                'liquidity_ratio': liquidity_ratio,
                'volume_pattern': 'unknown',
                'rug_risk': 'medium',
                'organic_score': 0,
                'manipulation_signals': [],
                'volume_health': 'unknown',
                'recommended_action': 'reject'
            }
            
            # 1. ORGANIC VOLUME DETECTION (Good signs) - MEMECOIN OPTIMIZED
            organic_signals = []
            manipulation_signals = []
            
            # Healthy volume patterns (STRICT ANTI-RUG)
            if 0.1 <= vol_mc_ratio <= 3.0:  # STRICT: Max 3x volume/MC ratio
                organic_signals.append("healthy_volume_ratio")
            
            # More lenient liquidity ratio for memecoins  
            if 0.05 <= liquidity_ratio <= 2.0:  # Much broader range
                organic_signals.append("balanced_liquidity")
                
            # Reduced age requirement for memecoins
            if age_hours >= 0.5:  # Reduced from 2.0 to 0.5 hours
                organic_signals.append("token_maturity")
                
            # More lenient volume consistency
            if vol_5m_mc_ratio > 0 and (abs(vol_mc_ratio - vol_5m_mc_ratio) < vol_mc_ratio * 0.5):
                organic_signals.append("volume_consistency")
            
            # Additional memecoin-friendly signals
            if vol_mc_ratio >= 0.5:  # Any reasonable volume
                organic_signals.append("has_trading_activity")
            
            # 2. MANIPULATION DETECTION (Red flags)
            
            # Extreme volume spikes (STRICT ANTI-RUG)  
            if vol_mc_ratio > 5.0:  # STRICT: Flag anything above 5x as manipulation
                manipulation_signals.append(f"extreme_volume_spike_{vol_mc_ratio:.1f}x")
                
            if vol_5m_mc_ratio > 10.0:  # STRICT: Flag 5min volume spikes above 10x
                manipulation_signals.append(f"suspicious_5m_volume_{vol_5m_mc_ratio:.1f}x")
            
            # Low liquidity with high volume (pump and dump)
            if liquidity_ratio < 0.05 and vol_mc_ratio > 10.0:
                manipulation_signals.append("low_liquidity_high_volume")
                
            # Very new token with extreme volume (RELAXED FOR MEMECOINS)
            if age_hours < 0.2 and vol_mc_ratio > 150.0:  # Much more lenient
                manipulation_signals.append("instant_volume_manipulation")
                
            # Liquidity too high (fake liquidity)
            if liquidity_ratio > 2.0:
                manipulation_signals.append("suspicious_high_liquidity")
            
            # 3. CALCULATE ORGANIC SCORE (0-100)
            organic_score = 0
            
            # Bonus for organic signals
            organic_score += len(organic_signals) * 20
            
            # Penalty for manipulation signals  
            organic_score -= len(manipulation_signals) * 25
            
            # Age bonus (MEMECOIN-FRIENDLY)
            if age_hours >= 6.0:
                organic_score += 15
            elif age_hours >= 1.0:  # Reduced from 2.0 to 1.0
                organic_score += 10  # Increased from 5 to 10
            elif age_hours >= 0.25:  # New tier for very new tokens  
                organic_score += 5
                
            # Volume pattern bonus (MEMECOIN-OPTIMIZED)
            if 1.0 <= vol_mc_ratio <= 60.0:  # Broader range for memecoins
                organic_score += 20
            elif vol_mc_ratio <= 100.0:  # Moderate bonus for high but not extreme volume
                organic_score += 10
                
            organic_score = max(0, min(100, organic_score))
            
            # 4. DETERMINE VOLUME PATTERN
            if organic_score >= 70:
                volume_pattern = "organic_growth"
                volume_health = "healthy"
            elif organic_score >= 40:
                volume_pattern = "mixed_signals"  
                volume_health = "caution"
            else:
                volume_pattern = "manipulation_suspected"
                volume_health = "unhealthy"
                
            # 5. RUG RISK ASSESSMENT
            if len(manipulation_signals) >= 3:
                rug_risk = "very_high"
            elif len(manipulation_signals) >= 2:
                rug_risk = "high"
            elif len(manipulation_signals) >= 1:
                rug_risk = "medium"
            else:
                rug_risk = "low"
                
            # 6. RECOMMENDATION (MEMECOIN-OPTIMIZED THRESHOLDS)
            if organic_score >= 30 and rug_risk in ["low", "medium"]:  # Reduced from 40
                recommended_action = "allow"
            elif organic_score >= 15 and rug_risk == "low":  # Reduced from 20
                recommended_action = "caution_allow"
            elif organic_score >= 10 and len(manipulation_signals) == 0:  # Reduced from 15
                recommended_action = "caution_allow"  # Allow if no manipulation detected
            else:
                recommended_action = "reject"
                
            # Update analysis
            analysis.update({
                'volume_pattern': volume_pattern,
                'rug_risk': rug_risk,
                'organic_score': organic_score,
                'manipulation_signals': manipulation_signals,
                'organic_signals': organic_signals,
                'volume_health': volume_health,
                'recommended_action': recommended_action
            })
            
            logger.info(f"📊 Volume analysis for {token_data.get('name', 'Unknown')}: "
                       f"Score={organic_score}/100, Risk={rug_risk}, Action={recommended_action}")
                       
            return analysis
            
        except Exception as e:
            logger.error(f"Volume analysis error: {e}")
            return {
                'vol_mc_ratio': 0,
                'organic_score': 0,
                'rug_risk': 'very_high',
                'recommended_action': 'reject',
                'error': str(e)
            }
    
    def should_reject_token(self, token_data: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Main filter function - returns (should_reject, reason)
        Replaces simple volume/MC ratio check with sophisticated analysis
        """
        analysis = self.analyze_volume_patterns(token_data)
        
        action = analysis.get('recommended_action', 'reject')
        rug_risk = analysis.get('rug_risk', 'very_high')
        organic_score = analysis.get('organic_score', 0)
        manipulation_signals = analysis.get('manipulation_signals', [])
        
        if action == 'reject':
            if manipulation_signals:
                primary_reason = manipulation_signals[0].replace('_', ' ')
                reason = f"Volume manipulation detected: {primary_reason} (Score: {organic_score}/100)"
            else:
                reason = f"Low organic volume score: {organic_score}/100 (minimum: 15)"
            return True, reason
            
        elif action == 'caution_allow':
            logger.warning(f"⚠️ CAUTION: Allowing {token_data.get('name')} with organic score {organic_score}/100")
            return False, f"Caution allow: Score {organic_score}/100"
        else:
            return False, f"Healthy volume: Score {organic_score}/100"

# Global instance
volume_analyzer = EnhancedVolumeAnalyzer()

def analyze_token_volume(token_data: Dict[str, Any]) -> Dict[str, Any]:
    """Analyze token volume patterns"""
    return volume_analyzer.analyze_volume_patterns(token_data)

def should_reject_for_volume(token_data: Dict[str, Any]) -> Tuple[bool, str]:
    """Check if token should be rejected based on volume analysis"""
    return volume_analyzer.should_reject_token(token_data)