"""
Dump Depth Predictor
Predicts how deep a potential dump will be based on technical signals
Classifies dumps as MINOR (0-15%), MEDIUM (15-35%), or SEVERE (>35%)
"""

import logging
from typing import Dict, Any, Tuple
from enum import Enum

logger = logging.getLogger(__name__)

class DumpSeverity(Enum):
    """Classification of expected dump depth"""
    MINOR = "minor"      # 0-15% expected dump
    MEDIUM = "medium"    # 15-35% expected dump  
    SEVERE = "severe"    # >35% expected dump

class DumpDepthPredictor:
    """Predicts dump depth based on reversal strength, liquidity, and historical outcomes"""
    
    def __init__(self):
        self.logger = logger
    
    def predict_dump_depth(self, context: Dict[str, Any], historical_profile: Any = None) -> Tuple[DumpSeverity, float, Dict[str, Any]]:
        """
        Predict how deep a potential dump will be
        
        Args:
            context: Technical context (reversal signals, liquidity, etc.)
            historical_profile: Optional historical data from ExitLearningAnalyzer
        
        Returns:
            (severity, confidence, details) tuple:
            - severity: MINOR/MEDIUM/SEVERE classification
            - confidence: 0-1 score for prediction confidence
            - details: Breakdown of contributing factors
        """
        try:
            # Initialize scoring
            dump_score = 0.0  # 0-10 scale, higher = more severe dump expected
            factors = {}
            
            # === FACTOR 1: Multi-Timeframe Reversal Strength ===
            mtf_reversal = context.get('multi_timeframe_reversal', {})
            timeframes_bearish = mtf_reversal.get('timeframes_bearish', 0)
            confluence_strength = mtf_reversal.get('confluence_strength', 0)
            
            if timeframes_bearish >= 3:
                dump_score += 3.0  # All timeframes bearish = severe dump signal
                factors['mtf_reversal'] = 'all_timeframes_bearish'
            elif mtf_reversal.get('reversal_confirmed', False):
                dump_score += 2.0  # Confirmed reversal
                factors['mtf_reversal'] = 'reversal_confirmed'
            elif confluence_strength > 0.6:
                dump_score += 1.5  # Strong bearish confluence
                factors['mtf_reversal'] = 'strong_confluence'
            
            # === FACTOR 2: ROI Velocity & Acceleration ===
            roi_velocity_5min = context.get('roi_velocity_5min')
            roi_acceleration = context.get('roi_acceleration')
            
            if roi_velocity_5min is not None:
                if roi_velocity_5min < -20:
                    dump_score += 2.5  # Rapid price decline
                    factors['velocity'] = 'rapid_decline'
                elif roi_velocity_5min < -10:
                    dump_score += 1.5  # Significant decline
                    factors['velocity'] = 'significant_decline'
                elif roi_velocity_5min < 0:
                    dump_score += 0.5  # Moderate decline
                    factors['velocity'] = 'moderate_decline'
            
            if roi_acceleration is not None and roi_acceleration < -10:
                dump_score += 1.5  # Accelerating downward
                factors['acceleration'] = 'accelerating_down'
            
            # === FACTOR 3: ATH Dump Detection (MEMECOIN-AWARE) ===
            # Research: -20% to -50% ATH dips are NORMAL memecoin volatility
            # Only severe dumps (>60%) indicate real rugs, not normal volatility
            is_dumping_from_ath = context.get('is_dumping_from_ath', False)
            dump_from_ath_pct = context.get('dump_from_ath_pct', 0)
            
            if is_dumping_from_ath:
                if dump_from_ath_pct > 60:
                    dump_score += 3.0  # RUG PULL territory (>60% dump)
                    factors['ath_dump'] = 'rug_pull'
                elif dump_from_ath_pct > 40:
                    dump_score += 2.0  # Severe ATH dump (40-60%)
                    factors['ath_dump'] = 'severe'
                elif dump_from_ath_pct > 25:
                    dump_score += 1.0  # Moderate ATH dump (25-40%)
                    factors['ath_dump'] = 'moderate'
                # else: <25% is normal memecoin volatility, no penalty
            
            # === FACTOR 4: Liquidity Health ===
            liquidity_health = context.get('liquidity_health', 'unknown')
            
            if liquidity_health == 'poor':
                dump_score += 2.0  # Low liquidity = bigger dumps
                factors['liquidity'] = 'poor'
            elif liquidity_health == 'fair':
                dump_score += 1.0
                factors['liquidity'] = 'fair'
            
            # === FACTOR 5: Sector Correlation (Market-Wide Dump) ===
            market_corr = context.get('market_correlation', {})
            sector_bearish = market_corr.get('sector_bearish', False)
            dump_percentage = market_corr.get('dump_percentage', 0)
            
            if sector_bearish:
                dump_score += 2.5  # Sector-wide dump
                factors['sector_dump'] = f"{dump_percentage:.0f}%_tokens_dumping"
            elif dump_percentage > 40:
                dump_score += 1.5  # Moderate sector weakness
                factors['sector_dump'] = 'moderate'
            
            # === FACTOR 6: Reversal Risk Assessment ===
            reversal_risk = context.get('reversal_signals', {}).get('reversal_risk', 'low')
            
            if reversal_risk == 'high':
                dump_score += 2.0
                factors['reversal_risk'] = 'high'
            elif reversal_risk == 'moderate':
                dump_score += 1.0
                factors['reversal_risk'] = 'moderate'
            
            # === FACTOR 7: Historical Outcomes ===
            if historical_profile:
                avg_historical_dump = historical_profile.average_drawdown
                
                if avg_historical_dump > 30:
                    dump_score += 2.0  # History shows severe dumps
                    factors['historical'] = f'avg_{avg_historical_dump:.0f}%_dump'
                elif avg_historical_dump > 15:
                    dump_score += 1.0  # History shows moderate dumps
                    factors['historical'] = f'avg_{avg_historical_dump:.0f}%_dump'
            
            # === CLASSIFY SEVERITY ===
            # Score ranges: 0-3 = MINOR, 3-7 = MEDIUM, 7+ = SEVERE
            if dump_score >= 7:
                severity = DumpSeverity.SEVERE
                expected_dump_pct = 40 + (dump_score - 7) * 5  # 40-60%+
            elif dump_score >= 3:
                severity = DumpSeverity.MEDIUM
                expected_dump_pct = 15 + (dump_score - 3) * 5  # 15-35%
            else:
                severity = DumpSeverity.MINOR
                expected_dump_pct = dump_score * 5  # 0-15%
            
            # Calculate confidence (higher score = higher confidence)
            confidence = min(1.0, dump_score / 10)
            
            logger.info(f"📉 DUMP PREDICTION: {severity.value.upper()} "
                       f"(score: {dump_score:.1f}/10, ~{expected_dump_pct:.0f}% expected dump)")
            logger.info(f"   Contributing factors: {factors}")
            
            return severity, confidence, {
                'severity': severity.value,
                'dump_score': dump_score,
                'expected_dump_pct': expected_dump_pct,
                'confidence': confidence,
                'factors': factors
            }
            
        except Exception as e:
            logger.error(f"Error predicting dump depth: {e}")
            # Default to medium severity on error
            return DumpSeverity.MEDIUM, 0.5, {
                'severity': 'medium',
                'dump_score': 5.0,
                'expected_dump_pct': 25.0,
                'confidence': 0.5,
                'factors': {'error': str(e)}
            }


# Singleton instance
dump_depth_predictor = DumpDepthPredictor()
