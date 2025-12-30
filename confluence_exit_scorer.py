"""
Confluence Exit Scorer - Proactive TA-Based Exit System
December 29, 2025

This module implements a multi-signal confluence system for intelligent profit-taking.
Instead of reacting to "ATH DUMP" after price has already fallen, this system proactively
identifies optimal exit points using technical analysis signals.

CORE PRINCIPLE: The more signals that flash together, the stronger the exit signal.
This is NOT fixed "exit at 161.8% Fib" - it's confluence-based scoring.

SIGNALS AND WEIGHTS (adjusted for memecoin volatility):
- Fibonacci Extension Proximity: 15 pts (how close to 127.2%, 161.8%, 261.8%)
- RSI Divergence Detected: 20 pts (price higher high, RSI lower high)
- Volume Exhaustion: 15 pts (declining volume on rally)
- At Resistance with Rejection: 15 pts (price at S/R zone)
- Trendline Break: 20 pts (ascending support break)
- Bearish Pattern Forming: 15 pts (descending triangle, etc.)
- HOLD Override (bullish continuation): -30 pts (pennant/flag forming)

EXIT THRESHOLDS:
- 0-25: HOLD
- 26-45: Partial 25%
- 46-65: Partial 50%
- 66-85: Partial 75%
- 86+ or support break: Full Exit (emergency)
"""

import logging
import time
from typing import Dict, Any, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


class ExitAction(Enum):
    """Recommended exit action based on confluence score"""
    HOLD = "HOLD"
    PARTIAL_25 = "PARTIAL_25"
    PARTIAL_50 = "PARTIAL_50"
    PARTIAL_75 = "PARTIAL_75"
    FULL_EXIT = "FULL_EXIT"
    EMERGENCY_EXIT = "EMERGENCY_EXIT"


@dataclass
class ConfluenceResult:
    """Result from confluence scoring"""
    total_score: float  # 0-100
    action: ExitAction
    signal_breakdown: Dict[str, float]  # Individual signal scores
    hold_override_active: bool  # True if bullish pattern overriding exit
    hold_override_reason: str  # Why we're holding
    confidence: float  # 0-1 confidence in the recommendation
    reasoning: str  # Human-readable explanation


class ConfluenceExitScorer:
    """
    Calculates confluence score from multiple TA signals to determine optimal exit timing.
    
    This replaces the reactive "ATH DUMP" logic with proactive technical analysis.
    """
    
    # Signal weights (total potential: 100 points)
    WEIGHTS = {
        'fib_proximity': 15,      # Approaching Fibonacci extension
        'rsi_divergence': 20,     # Bearish RSI divergence
        'volume_exhaustion': 15,  # Declining volume on rally
        'at_resistance': 15,      # At resistance zone
        'trendline_break': 20,    # Ascending support broken
        'bearish_pattern': 15,    # Bearish chart pattern forming
    }
    
    # Hold override (subtracts from score)
    HOLD_OVERRIDE_PENALTY = 30
    
    # Exit thresholds (adjusted for memecoin volatility)
    THRESHOLDS = {
        'hold_max': 25,
        'partial_25_max': 45,
        'partial_50_max': 65,
        'partial_75_max': 85,
        # Above 85 or with support break = full/emergency exit
    }
    
    def __init__(self):
        logger.info("🎯 ConfluenceExitScorer initialized")
    
    def calculate_score(
        self,
        tracking_state: Any,
        chart_analysis: Dict[str, Any],
        current_price: float,
        current_roi: float,
    ) -> ConfluenceResult:
        """
        Calculate confluence exit score from all available TA signals.
        
        Args:
            tracking_state: TrackingState object with position info
            chart_analysis: Full chart analysis from ChartAnalyzer
            current_price: Current token price
            current_roi: Current ROI percentage
            
        Returns:
            ConfluenceResult with score, action, and breakdown
        """
        signal_breakdown = {}
        hold_override_active = False
        hold_override_reason = ""
        
        # 🆕 Dec 30, 2025: Debug logging to verify data is flowing
        logger.debug(f"📊 CONFLUENCE INPUT: ROI={current_roi:.1f}%, price={current_price:.8f}")
        logger.debug(f"   has_bearish_divergence={chart_analysis.get('has_bearish_divergence', False)}")
        logger.debug(f"   volume_exhaustion_score={chart_analysis.get('volume_exhaustion_score', 0)}")
        logger.debug(f"   fib_extensions={bool(chart_analysis.get('fib_extensions', {}))}")
        
        # ============================================================
        # SIGNAL 1: Fibonacci Extension Proximity (15 pts max)
        # ============================================================
        fib_score = self._score_fib_proximity(tracking_state, current_price, chart_analysis)
        signal_breakdown['fib_proximity'] = fib_score
        
        # ============================================================
        # SIGNAL 2: RSI Divergence (20 pts max)
        # ============================================================
        rsi_divergence_score = self._score_rsi_divergence(chart_analysis)
        signal_breakdown['rsi_divergence'] = rsi_divergence_score
        
        # ============================================================
        # SIGNAL 3: Volume Exhaustion (15 pts max)
        # ============================================================
        volume_score = self._score_volume_exhaustion(chart_analysis)
        signal_breakdown['volume_exhaustion'] = volume_score
        
        # ============================================================
        # SIGNAL 4: At Resistance (15 pts max)
        # ============================================================
        resistance_score = self._score_at_resistance(chart_analysis, current_price)
        signal_breakdown['at_resistance'] = resistance_score
        
        # ============================================================
        # SIGNAL 5: Trendline Break (20 pts max)
        # ============================================================
        trendline_score = self._score_trendline_break(chart_analysis)
        signal_breakdown['trendline_break'] = trendline_score
        
        # ============================================================
        # SIGNAL 6: Bearish Pattern (15 pts max)
        # ============================================================
        bearish_pattern_score = self._score_bearish_pattern(chart_analysis)
        signal_breakdown['bearish_pattern'] = bearish_pattern_score
        
        # ============================================================
        # HOLD OVERRIDE: Bullish Continuation Pattern (-30 pts)
        # ============================================================
        hold_override_active, hold_override_reason = self._check_hold_override(
            tracking_state, chart_analysis
        )
        
        # Calculate total score
        total_score = sum(signal_breakdown.values())
        
        # Apply hold override penalty
        if hold_override_active:
            total_score = max(0, total_score - self.HOLD_OVERRIDE_PENALTY)
            logger.info(f"🛡️ HOLD OVERRIDE: {hold_override_reason} (-{self.HOLD_OVERRIDE_PENALTY} pts)")
        
        # Determine action based on score
        action = self._determine_action(total_score, trendline_score, tracking_state)
        
        # Calculate confidence
        confidence = self._calculate_confidence(signal_breakdown, total_score)
        
        # Generate reasoning
        reasoning = self._generate_reasoning(signal_breakdown, total_score, action, hold_override_reason)
        
        result = ConfluenceResult(
            total_score=round(total_score, 1),
            action=action,
            signal_breakdown=signal_breakdown,
            hold_override_active=hold_override_active,
            hold_override_reason=hold_override_reason,
            confidence=round(confidence, 2),
            reasoning=reasoning
        )
        
        logger.info(f"📊 CONFLUENCE SCORE: {total_score:.1f}/100 → {action.value}")
        logger.info(f"   📈 Fib: {fib_score:.1f}, RSI Div: {rsi_divergence_score:.1f}, "
                   f"Vol: {volume_score:.1f}, Res: {resistance_score:.1f}, "
                   f"Trend: {trendline_score:.1f}, Pattern: {bearish_pattern_score:.1f}")
        
        return result
    
    def _score_fib_proximity(
        self,
        tracking_state: Any,
        current_price: float,
        chart_analysis: Dict[str, Any]
    ) -> float:
        """Score based on proximity to Fibonacci extension levels"""
        try:
            # Get Fib targets from tracking state or chart analysis
            fib_targets = getattr(tracking_state, 'fib_targets', {}) or {}
            
            # Fallback to chart analysis if tracking state doesn't have them
            if not fib_targets:
                fib_ext = chart_analysis.get('fib_extensions', {})
                if fib_ext:
                    fib_targets = {
                        'ext_127': fib_ext.get('ext_1272', 0),
                        'ext_161': fib_ext.get('ext_1618', 0),
                        'ext_261': fib_ext.get('ext_2618', 0),
                    }
            
            if not fib_targets:
                return 0.0
            
            # Check proximity to each Fib level
            max_score = 0.0
            for level_name, target_price in fib_targets.items():
                if target_price <= 0:
                    continue
                
                # Calculate how close we are (within 10% = full score)
                distance_pct = abs(current_price - target_price) / target_price * 100
                
                if distance_pct <= 3:  # Within 3% = full score
                    score = self.WEIGHTS['fib_proximity']
                elif distance_pct <= 5:  # Within 5% = 80%
                    score = self.WEIGHTS['fib_proximity'] * 0.8
                elif distance_pct <= 10:  # Within 10% = 50%
                    score = self.WEIGHTS['fib_proximity'] * 0.5
                else:
                    score = 0.0
                
                max_score = max(max_score, score)
            
            return max_score
            
        except Exception as e:
            logger.error(f"Error scoring Fib proximity: {e}")
            return 0.0
    
    def _score_rsi_divergence(self, chart_analysis: Dict[str, Any]) -> float:
        """Score based on RSI divergence detection"""
        try:
            # Check for RSI divergence data from chart_analyzer
            rsi_divergence = chart_analysis.get('rsi_divergence', {})
            
            # Quick access field
            has_bearish = chart_analysis.get('has_bearish_divergence', False)
            divergence_strength = chart_analysis.get('divergence_strength', 'none')
            
            if has_bearish or rsi_divergence.get('has_bearish_divergence', False):
                # Map strength to score
                strength_map = {
                    'strong': 1.0,
                    'moderate': 0.7,
                    'weak': 0.4,
                }
                strength_mult = strength_map.get(divergence_strength, 0.5)
                return self.WEIGHTS['rsi_divergence'] * strength_mult
            
            # Fallback: Check RSI level alone (overbought)
            indicators = chart_analysis.get('indicators', {})
            rsi_value = indicators.get('rsi', 50)
            if rsi_value >= 80:  # Extremely overbought (memecoin threshold)
                return self.WEIGHTS['rsi_divergence'] * 0.5
            elif rsi_value >= 70:
                return self.WEIGHTS['rsi_divergence'] * 0.25
            
            return 0.0
            
        except Exception as e:
            logger.error(f"Error scoring RSI divergence: {e}")
            return 0.0
    
    def _score_volume_exhaustion(self, chart_analysis: Dict[str, Any]) -> float:
        """Score based on volume exhaustion (declining volume on rally)"""
        try:
            # Quick access fields from chart_analyzer
            exhaustion_score = chart_analysis.get('volume_exhaustion_score', 0)
            is_exhausted = chart_analysis.get('is_volume_exhausted', False)
            
            # Also check nested volume_exhaustion dict
            volume_exhaustion = chart_analysis.get('volume_exhaustion', {})
            if volume_exhaustion and not exhaustion_score:
                exhaustion_score = volume_exhaustion.get('exhaustion_score', 0)
            
            if exhaustion_score > 0:
                return self.WEIGHTS['volume_exhaustion'] * min(1.0, exhaustion_score)
            
            return 0.0
            
        except Exception as e:
            logger.error(f"Error scoring volume exhaustion: {e}")
            return 0.0
    
    def _score_at_resistance(
        self,
        chart_analysis: Dict[str, Any],
        current_price: float
    ) -> float:
        """Score based on price at resistance zone"""
        try:
            # Check primary resistance
            primary_resistance = chart_analysis.get('primary_resistance', 0)
            resistance_strength = chart_analysis.get('resistance_strength', 'weak')
            
            if primary_resistance <= 0:
                return 0.0
            
            # Calculate distance to resistance
            distance_pct = abs(current_price - primary_resistance) / primary_resistance * 100
            
            # Strength multiplier
            strength_mult = {
                'strong': 1.0,
                'moderate': 0.7,
                'weak': 0.4,
            }.get(resistance_strength, 0.5)
            
            if distance_pct <= 2:  # At resistance
                base_score = self.WEIGHTS['at_resistance']
            elif distance_pct <= 5:  # Near resistance
                base_score = self.WEIGHTS['at_resistance'] * 0.6
            elif distance_pct <= 10:  # Approaching
                base_score = self.WEIGHTS['at_resistance'] * 0.3
            else:
                return 0.0
            
            # Check for rejection (price turned down from resistance)
            if chart_analysis.get('resistance_rejection', False):
                base_score *= 1.3  # 30% bonus for rejection
            
            return min(self.WEIGHTS['at_resistance'], base_score * strength_mult)
            
        except Exception as e:
            logger.error(f"Error scoring at resistance: {e}")
            return 0.0
    
    def _score_trendline_break(self, chart_analysis: Dict[str, Any]) -> float:
        """Score based on ascending support trendline break"""
        try:
            diagonal_analysis = chart_analysis.get('diagonal_analysis', {})
            
            if not diagonal_analysis:
                return 0.0
            
            breakout_type = diagonal_analysis.get('breakout_type', '')
            
            # Bearish breakdown = ascending support broken
            if breakout_type == 'bearish_diagonal_break':
                return self.WEIGHTS['trendline_break']
            
            # Check if at descending resistance (bearish pressure)
            descending_resistance = diagonal_analysis.get('descending_resistance')
            if descending_resistance:
                distance_pct = descending_resistance.get('distance_pct', 100)
                if distance_pct <= 3:  # At descending resistance
                    return self.WEIGHTS['trendline_break'] * 0.5
            
            return 0.0
            
        except Exception as e:
            logger.error(f"Error scoring trendline break: {e}")
            return 0.0
    
    def _score_bearish_pattern(self, chart_analysis: Dict[str, Any]) -> float:
        """Score based on bearish chart pattern detection"""
        try:
            pattern_data = chart_analysis.get('pattern_detection', {})
            
            if not pattern_data:
                return 0.0
            
            pattern_type = pattern_data.get('pattern_type', 'none')
            
            bearish_patterns = {
                'descending_triangle': 1.0,
                'rising_wedge': 0.8,
                'head_and_shoulders': 1.0,
                'double_top': 0.9,
                'distribution': 0.7,
            }
            
            if pattern_type in bearish_patterns:
                return self.WEIGHTS['bearish_pattern'] * bearish_patterns[pattern_type]
            
            return 0.0
            
        except Exception as e:
            logger.error(f"Error scoring bearish pattern: {e}")
            return 0.0
    
    def _check_hold_override(
        self,
        tracking_state: Any,
        chart_analysis: Dict[str, Any]
    ) -> Tuple[bool, str]:
        """Check if bullish continuation pattern should override exit signals"""
        try:
            pattern_state = getattr(tracking_state, 'pattern_state', 'none')
            
            # Check tracking state pattern
            if pattern_state in ['pennant_forming', 'flag_forming', 'triangle_forming']:
                return True, f"Bullish {pattern_state.replace('_', ' ')} - holding for breakout"
            
            # Quick access fields from chart_analyzer
            pattern_type = chart_analysis.get('continuation_pattern_type', 'none')
            is_forming = chart_analysis.get('continuation_pattern_forming', False)
            is_bullish = chart_analysis.get('continuation_pattern_bullish', False)
            
            # Check for bullish continuation pattern forming
            bullish_patterns = ['pennant', 'flag', 'ascending_triangle']
            if pattern_type in bullish_patterns and is_forming and is_bullish:
                return True, f"Bullish {pattern_type} forming - holding for breakout"
            
            # Also check nested pattern_detection dict
            pattern_data = chart_analysis.get('pattern_detection', {})
            if pattern_data:
                nested_type = pattern_data.get('pattern_type', 'none')
                nested_forming = pattern_data.get('is_forming', False)
                nested_bullish = pattern_data.get('is_bullish', False)
                
                if nested_type in bullish_patterns and nested_forming and nested_bullish:
                    return True, f"Bullish {nested_type} forming - holding for breakout"
            
            # Check for strong uptrend momentum (momentum_score is 0-100 scale)
            trend_direction = chart_analysis.get('trend_direction', 'neutral')
            momentum_score = chart_analysis.get('momentum_score', 50)
            
            if trend_direction == 'bullish' and momentum_score >= 75:
                return True, "Strong bullish momentum - holding"
            
            return False, ""
            
        except Exception as e:
            logger.error(f"Error checking hold override: {e}")
            return False, ""
    
    def _determine_action(
        self,
        total_score: float,
        trendline_score: float,
        tracking_state: Any
    ) -> ExitAction:
        """Determine exit action based on score and context"""
        
        # Check for cooldown
        tp_cooldown_until = getattr(tracking_state, 'tp_cooldown_until', 0)
        if tp_cooldown_until > time.time():
            logger.info(f"⏳ TP cooldown active until {tp_cooldown_until - time.time():.0f}s from now")
            return ExitAction.HOLD
        
        # Check if current ROI is below last TP ROI (don't sell lower)
        current_roi = getattr(tracking_state, 'current_roi_pct', 0)
        last_tp_roi = getattr(tracking_state, 'last_tp_roi', 0)
        tp_count = getattr(tracking_state, 'tp_signals_count', 0)
        
        if tp_count > 0 and current_roi < last_tp_roi:
            logger.info(f"📉 Current ROI {current_roi:.1f}% < last TP ROI {last_tp_roi:.1f}% - waiting for new high")
            # Only hold if not an emergency (trendline not broken)
            if trendline_score < self.WEIGHTS['trendline_break']:
                return ExitAction.HOLD
        
        # Emergency exit: Support break with high score
        if trendline_score >= self.WEIGHTS['trendline_break'] and total_score >= 60:
            return ExitAction.EMERGENCY_EXIT
        
        # Score-based actions
        if total_score <= self.THRESHOLDS['hold_max']:
            return ExitAction.HOLD
        elif total_score <= self.THRESHOLDS['partial_25_max']:
            return ExitAction.PARTIAL_25
        elif total_score <= self.THRESHOLDS['partial_50_max']:
            return ExitAction.PARTIAL_50
        elif total_score <= self.THRESHOLDS['partial_75_max']:
            return ExitAction.PARTIAL_75
        else:
            return ExitAction.FULL_EXIT
    
    def _calculate_confidence(
        self,
        signal_breakdown: Dict[str, float],
        total_score: float
    ) -> float:
        """Calculate confidence in the recommendation"""
        # Count how many signals are firing
        active_signals = sum(1 for score in signal_breakdown.values() if score > 0)
        
        # More signals = higher confidence
        signal_confidence = min(1.0, active_signals / 4)  # 4+ signals = full confidence
        
        # Extreme scores = higher confidence
        if total_score < 15 or total_score > 75:
            score_confidence = 0.9
        elif total_score < 25 or total_score > 65:
            score_confidence = 0.7
        else:
            score_confidence = 0.5
        
        return (signal_confidence + score_confidence) / 2
    
    def _generate_reasoning(
        self,
        signal_breakdown: Dict[str, float],
        total_score: float,
        action: ExitAction,
        hold_override_reason: str
    ) -> str:
        """Generate human-readable reasoning for the decision"""
        reasons = []
        
        # List active signals
        for signal_name, score in signal_breakdown.items():
            if score > 0:
                signal_label = signal_name.replace('_', ' ').title()
                reasons.append(f"{signal_label}: +{score:.0f}")
        
        if hold_override_reason:
            reasons.append(f"HOLD: {hold_override_reason}")
        
        reason_str = ", ".join(reasons) if reasons else "No significant signals"
        
        return f"Score {total_score:.0f}/100 → {action.value}. Signals: {reason_str}"


# Singleton instance for direct import
confluence_exit_scorer = ConfluenceExitScorer()

def get_confluence_scorer() -> ConfluenceExitScorer:
    """Get the singleton scorer instance"""
    return confluence_exit_scorer
