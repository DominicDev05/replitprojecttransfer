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
from typing import Dict, Any, Optional, Tuple, List
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)

try:
    from logging_utils import log_exit_decision, log_hold_decision, log_exhaustion_check, log_peak_protection
    LOGGING_UTILS_AVAILABLE = True
except ImportError:
    LOGGING_UTILS_AVAILABLE = False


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
    hold_override_penalty: float  # 🔥 Jan 3, 2026: Actual penalty applied (0-30)
    confidence: float  # 0-1 confidence in the recommendation
    reasoning: str  # Human-readable explanation


class ConfluenceExitScorer:
    """
    Calculates confluence score from multiple TA signals to determine optimal exit timing.
    
    This replaces the reactive "ATH DUMP" logic with proactive technical analysis.
    """
    
    # Signal weights (total potential: 110 points)
    # 🔥 Jan 3, 2026: Added time_pressure for time-based exit pressure
    WEIGHTS = {
        'fib_proximity': 15,      # Approaching Fibonacci extension
        'rsi_divergence': 20,     # Bearish RSI divergence
        'volume_exhaustion': 15,  # Declining volume on rally
        'at_resistance': 15,      # At resistance zone
        'trendline_break': 20,    # Ascending support broken
        'bearish_pattern': 15,    # Bearish chart pattern forming
        'time_pressure': 10,      # 🆕 Time-based exit pressure for memecoins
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
    
    # ============================================================
    # 🔥 EXHAUSTION EXIT SYSTEM (Jan 4, 2026) - ANTICIPATORY EXITS
    # ============================================================
    # Expert diagnosis: "Pros sell INTO strength, not AFTER weakness"
    # This layer runs BEFORE confluence scoring and BYPASSES HOLD override
    # Triggers partial TP (max 50%) when exhaustion signals appear at high ROI
    # Single-fire: Exhaustion TP fires ONCE per token
    # ============================================================
    
    def check_exhaustion_exit(
        self,
        tracking_state: Any,
        chart_analysis: Dict[str, Any],
        current_price: float,
        current_roi: float,
    ) -> Optional[ConfluenceResult]:
        """
        🔥 ANTICIPATORY EXIT: Check for exhaustion signals BEFORE price falls.
        
        This is the missing layer that fixes MPGA-type failures where the bot
        held through +154% peak and only sold at +51% after losing 67% of gains.
        
        Expert rules:
        - Runs BEFORE confluence scoring
        - BYPASSES HOLD override completely (no -30 penalty)
        - Only fires when ROI > 80% AND exhaustion signals present
        - Single-fire per token (exhaustion_tp_fired flag)
        - Max TP50 (never full exit from exhaustion alone)
        - Uses RELATIVE slope detection (deceleration, not absolute weakness)
        
        Returns:
            ConfluenceResult if exhaustion TP triggered, None to continue normal scoring
        """
        try:
            # 🔥 Jan 4, 2026: Get token_name for all logs in this function
            token_name = getattr(tracking_state, 'name', 'Unknown') if tracking_state else 'Unknown'
            
            # Check single-fire flag
            exhaustion_already_fired = getattr(tracking_state, 'exhaustion_tp_fired', False)
            if exhaustion_already_fired:
                return None  # Already fired - skip exhaustion layer
            
            # Only trigger at high ROI (minimum 80%)
            if current_roi < 80:
                return None  # ROI too low for exhaustion exit
            
            # Get exhaustion signals
            exhaustion_score = 0
            exhaustion_signals = []
            
            # ============================================================
            # EXHAUSTION SIGNAL 1: Velocity Decay (1hr vs 5min momentum)
            # If 1hr change is +200% but 5min is only +14%, momentum is dying
            # ============================================================
            h1_change = chart_analysis.get('price_change_1h', 0) or 0
            m5_change = chart_analysis.get('price_change_5m', 0) or 0
            
            # Velocity decay: 1hr pumped but 5min is weak
            if h1_change > 100 and m5_change < 20:
                velocity_decay = True
                exhaustion_score += 25
                exhaustion_signals.append(f"Velocity decay: +{h1_change:.0f}% 1h but only +{m5_change:.1f}% 5m")
                logger.info(f"🔥 EXHAUSTION [{token_name}]: Velocity decay detected (+{h1_change:.0f}% 1h, +{m5_change:.1f}% 5m)")
            elif h1_change > 50 and m5_change < 10:
                velocity_decay = True
                exhaustion_score += 15
                exhaustion_signals.append(f"Velocity decay: +{h1_change:.0f}% 1h but only +{m5_change:.1f}% 5m")
            else:
                velocity_decay = False
            
            # ============================================================
            # EXHAUSTION SIGNAL 2: RSI Flattening (RSI high but not accelerating)
            # ============================================================
            indicators = chart_analysis.get('indicators', {})
            current_rsi = indicators.get('rsi', 50)
            last_rsi = getattr(tracking_state, 'last_rsi_value', 50)
            rsi_was_high = getattr(tracking_state, 'rsi_was_high', False)
            
            # Update tracking state for next cycle
            if hasattr(tracking_state, 'last_rsi_value'):
                tracking_state.last_rsi_value = current_rsi
            if hasattr(tracking_state, 'rsi_was_high'):
                tracking_state.rsi_was_high = current_rsi >= 70
            
            # RSI flattening: Was high (>70), still high, but not making new highs
            rsi_flattening = False
            if rsi_was_high and current_rsi >= 70 and current_rsi < last_rsi:
                rsi_flattening = True
                exhaustion_score += 20
                exhaustion_signals.append(f"RSI flattening: was {last_rsi:.0f}, now {current_rsi:.0f}")
                logger.info(f"🔥 EXHAUSTION [{token_name}]: RSI flattening (was {last_rsi:.0f}, now {current_rsi:.0f})")
            elif current_rsi >= 80:
                # Extremely overbought - add some points
                exhaustion_score += 10
                exhaustion_signals.append(f"RSI extremely overbought: {current_rsi:.0f}")
            
            # ============================================================
            # EXHAUSTION SIGNAL 3: Parabolic Structure (extreme slope loss)
            # ============================================================
            price_slope = chart_analysis.get('price_slope', 0) or 0
            previous_slope = getattr(tracking_state, 'previous_price_slope', 0)
            
            # Update tracking state for next cycle
            if hasattr(tracking_state, 'previous_price_slope'):
                tracking_state.previous_price_slope = price_slope
            
            # RELATIVE deceleration: slope < 60% of previous slope = losing steam
            parabolic_loss = False
            if previous_slope > 0.5 and price_slope > 0:  # Was in strong uptrend
                if price_slope < previous_slope * 0.6:  # Lost 40%+ of momentum
                    parabolic_loss = True
                    exhaustion_score += 25
                    exhaustion_signals.append(f"Parabolic momentum loss: slope {previous_slope:.2f}→{price_slope:.2f}")
                    logger.info(f"🔥 EXHAUSTION [{token_name}]: Parabolic loss (slope {previous_slope:.2f}→{price_slope:.2f})")
            
            # ============================================================
            # EXHAUSTION SIGNAL 4: ATH Proximity + Stall
            # Price near session high but momentum dying
            # ============================================================
            max_price = getattr(tracking_state, 'max_price_seen', current_price)
            session_high = getattr(tracking_state, 'session_high_price', 0)
            
            # Update session high if we're making new highs
            if current_price > session_high:
                if hasattr(tracking_state, 'session_high_price'):
                    tracking_state.session_high_price = current_price
                if hasattr(tracking_state, 'session_high_timestamp'):
                    tracking_state.session_high_timestamp = time.time()
                session_high = current_price
            
            ath_proximity = False
            if session_high > 0:
                distance_from_high_pct = ((session_high - current_price) / session_high) * 100
                # Within 5% of session high AND any other exhaustion signal
                if distance_from_high_pct < 5 and (velocity_decay or rsi_flattening):
                    ath_proximity = True
                    exhaustion_score += 15
                    exhaustion_signals.append(f"ATH proximity with exhaustion: {distance_from_high_pct:.1f}% from high")
                    logger.info(f"🔥 EXHAUSTION [{token_name}]: Near ATH ({distance_from_high_pct:.1f}% away) with exhaustion signals")
            
            # ============================================================
            # DECISION: Trigger exhaustion TP if score meets threshold
            # ============================================================
            # Threshold is ROI-scaled: higher ROI = lower threshold needed
            if current_roi >= 150:
                exhaustion_threshold = 30  # Easier trigger at 150%+
            elif current_roi >= 100:
                exhaustion_threshold = 40
            else:  # 80-100% ROI
                exhaustion_threshold = 50
            
            # 🔥 UNIFIED LOGGING: Exhaustion check result
            if LOGGING_UTILS_AVAILABLE:
                log_exhaustion_check(
                    token_name=token_name,
                    exhaustion_score=exhaustion_score,
                    threshold=exhaustion_threshold,
                    signals=exhaustion_signals,
                    triggered=exhaustion_score >= exhaustion_threshold,
                    current_roi=current_roi
                )
            else:
                logger.info(f"[{token_name} | EXIT | EXHAUSTION | {'💰 TP' if exhaustion_score >= exhaustion_threshold else '⏳ HOLD'}]")
                logger.info(f"   📈 ROI: {current_roi:+.1f}%")
                logger.info(f"   📊 Score: {exhaustion_score}/100 (threshold: {exhaustion_threshold})")
                if exhaustion_signals:
                    logger.info(f"   🎯 Signals: {', '.join(exhaustion_signals)}")
            
            if exhaustion_score >= exhaustion_threshold:
                # 🔥 TRIGGER EXHAUSTION TP
                pass  # Logging already handled above
                
                # Set single-fire flag
                if hasattr(tracking_state, 'exhaustion_tp_fired'):
                    tracking_state.exhaustion_tp_fired = True
                
                # Determine TP level: 25% or 50% based on score
                if exhaustion_score >= 60 or current_roi >= 150:
                    action = ExitAction.PARTIAL_50
                    tp_level = "50%"
                else:
                    action = ExitAction.PARTIAL_25
                    tp_level = "25%"
                
                return ConfluenceResult(
                    total_score=float(exhaustion_score),
                    action=action,
                    signal_breakdown={'exhaustion_exit': float(exhaustion_score)},
                    hold_override_active=False,  # BYPASSES HOLD override
                    hold_override_reason="",
                    hold_override_penalty=0,
                    confidence=0.85,
                    reasoning=f"🔥 EXHAUSTION TP ({tp_level}): {', '.join(exhaustion_signals)} | ROI={current_roi:.1f}%"
                )
            
            return None  # No exhaustion TP - continue to normal confluence
            
        except Exception as e:
            logger.error(f"Error in exhaustion exit check: {e}", exc_info=True)
            return None  # Fail-open: continue to normal confluence on error
    
    def check_peak_protection(
        self,
        tracking_state: Any,
        current_price: float,
        current_roi: float,
    ) -> Optional[ConfluenceResult]:
        """
        🔥 PROACTIVE PEAK PROTECTION (Jan 4, 2026) - DAMAGE CONTROL LAYER
        
        When exhaustion exit didn't fire (or already fired), this layer protects
        remaining gains by triggering TPs when drawdown from peak is too large.
        
        Expert rules:
        - Tiered drawdown thresholds based on peak ROI
        - Peak > 100% ROI: Trigger at 25% drawdown from peak
        - Peak > 200% ROI: Trigger at 20% drawdown from peak  
        - BYPASSES HOLD override (damage control takes priority)
        - Separate from exhaustion TP (can trigger after exhaustion already fired)
        
        Example: MPGA peaked at +154%, this would trigger at 115% ROI (25% drawdown)
        instead of waiting until +51% where 67% of gains were lost.
        
        Returns:
            ConfluenceResult if peak protection triggered, None to continue normal scoring
        """
        try:
            max_price = getattr(tracking_state, 'max_price_seen', current_price)
            entry_price = getattr(tracking_state, 'entry_price', current_price)
            
            if max_price <= entry_price or entry_price <= 0:
                return None  # No meaningful peak yet
            
            # Calculate peak ROI (what we COULD have had)
            peak_roi = ((max_price - entry_price) / entry_price) * 100
            
            # Only trigger peak protection if we had significant gains (peak > 100%)
            if peak_roi < 100:
                return None  # Peak too low - let normal confluence handle
            
            # Calculate drawdown from peak
            if max_price > 0:
                drawdown_from_peak_pct = ((max_price - current_price) / max_price) * 100
            else:
                return None
            
            # Calculate how much of peak gains we've lost
            gains_lost_pct = ((peak_roi - current_roi) / peak_roi) * 100 if peak_roi > 0 else 0
            
            # Tiered thresholds based on peak ROI
            if peak_roi >= 200:
                # Very high peak: protect earlier (20% drawdown threshold)
                drawdown_threshold = 20
                gains_lost_threshold = 30
            elif peak_roi >= 150:
                # High peak: moderate protection (25% drawdown)
                drawdown_threshold = 25
                gains_lost_threshold = 35
            else:  # peak_roi >= 100
                # Good peak: standard protection (30% drawdown)
                drawdown_threshold = 30
                gains_lost_threshold = 40
            
            # 🔥 UNIFIED LOGGING: Peak protection check
            token_name = getattr(tracking_state, 'name', 'Unknown')
            triggered = drawdown_from_peak_pct >= drawdown_threshold and current_roi > 30
            
            if LOGGING_UTILS_AVAILABLE:
                log_peak_protection(
                    token_name=token_name,
                    peak_roi=peak_roi,
                    current_roi=current_roi,
                    drawdown_pct=drawdown_from_peak_pct,
                    threshold_pct=drawdown_threshold,
                    triggered=triggered
                )
            else:
                if triggered:
                    logger.warning(f"[{token_name} | EXIT | PEAK_PROTECTION | 💰 TP]")
                    logger.warning(f"   📈 Peak ROI: {peak_roi:.1f}% → Current: {current_roi:.1f}%")
                    logger.warning(f"   📉 Drawdown: {drawdown_from_peak_pct:.1f}% (threshold: {drawdown_threshold}%)")
                    logger.warning(f"   💔 Gains lost: {gains_lost_pct:.1f}%")
                else:
                    logger.debug(f"[{token_name} | EXIT | PEAK_PROTECTION | ⏳ MONITOR]")
                    logger.debug(f"   Peak={peak_roi:.1f}%, Current={current_roi:.1f}%, Drawdown={drawdown_from_peak_pct:.1f}%")
            
            # Trigger if drawdown exceeds threshold AND we still have gains
            if triggered:
                
                # Determine TP level based on severity
                if gains_lost_pct >= 50 or drawdown_from_peak_pct >= 35:
                    action = ExitAction.PARTIAL_50
                    tp_level = "50%"
                else:
                    action = ExitAction.PARTIAL_25
                    tp_level = "25%"
                
                return ConfluenceResult(
                    total_score=60.0,
                    action=action,
                    signal_breakdown={'peak_protection': 60.0},
                    hold_override_active=False,  # BYPASSES HOLD override
                    hold_override_reason="",
                    hold_override_penalty=0,
                    confidence=0.80,
                    reasoning=f"🛡️ PEAK PROTECTION ({tp_level}): Drawdown {drawdown_from_peak_pct:.1f}% from peak, lost {gains_lost_pct:.1f}% of gains (peak {peak_roi:.1f}% → current {current_roi:.1f}%)"
                )
            
            return None  # No peak protection triggered - continue to normal confluence
            
        except Exception as e:
            logger.error(f"Error in peak protection check: {e}", exc_info=True)
            return None  # Fail-open: continue to normal confluence on error
    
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
        # ============================================================
        # 🔥 EXHAUSTION EXIT: Check FIRST, before confluence scoring
        # This is the anticipatory layer that sells INTO strength
        # ============================================================
        exhaustion_result = self.check_exhaustion_exit(
            tracking_state, chart_analysis, current_price, current_roi
        )
        if exhaustion_result is not None:
            return exhaustion_result  # Early return - exhaustion TP triggered
        
        # ============================================================
        # 🛡️ PEAK PROTECTION: Check SECOND - damage control layer
        # Triggers when significant gains have been lost from peak
        # ============================================================
        peak_protection_result = self.check_peak_protection(
            tracking_state, current_price, current_roi
        )
        if peak_protection_result is not None:
            return peak_protection_result  # Early return - peak protection triggered
        
        signal_breakdown = {}
        hold_override_active = False
        hold_override_reason = ""
        
        # 🆕 Dec 30, 2025: INFO-level logging to verify data flow in production
        # Changed from DEBUG to INFO so it appears in deployment logs
        # 🔥 Jan 4, 2026: Added token_name to all logs for debugging (BOMP investigation fix)
        token_name = getattr(tracking_state, 'name', 'Unknown') if tracking_state else 'Unknown'
        logger.info(f"🎯 CONFLUENCE INPUT [{token_name}]: ROI={current_roi:.1f}%, price={current_price:.8f}")
        logger.info(f"   [{token_name}] divergence={chart_analysis.get('has_bearish_divergence', False)}, vol_exhaust={chart_analysis.get('volume_exhaustion_score', 0)}, fib={bool(chart_analysis.get('fib_extensions', {}))}")
        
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
        
        # ========== FIX Jan 3, 2026: HARD RESISTANCE TP OVERRIDE ==========
        # CRITICAL: Force TP1 when at major resistance with ROI > 30%
        # This fixes whitepaper, TRAX where resistance was hit but no TP fired
        # Expert rule: "You MUST respect visible resistance in memecoins"
        hard_resistance_result = self._check_hard_resistance_tp(
            chart_analysis, current_price, current_roi, tracking_state
        )
        
        if hard_resistance_result['force_tp']:
            logger.warning(f"🚨 HARD RESISTANCE TP TRIGGERED: {hard_resistance_result['reason']}")
            # Return early with forced TP action
            return ConfluenceResult(
                total_score=60.0,  # Score high enough for partial exit
                action=ExitAction.PARTIAL_25,  # Force TP1 (25%)
                signal_breakdown={'hard_resistance_override': 60.0},
                hold_override_active=False,
                hold_override_reason="",
                hold_override_penalty=0,
                confidence=0.9,  # High confidence - this is a hard rule
                reasoning=f"HARD RESISTANCE TP: {hard_resistance_result['reason']}"
            )
        # ========== END FIX ==========
        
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
        # 🔥 EXPERT SUGGESTION #4: Time-Based Exit Pressure
        # Memecoins are time-sensitive - many pumps die due to time
        # After 30min with 50%+ ROI, add exit pressure
        # ============================================================
        time_pressure_score = self._score_time_decay(tracking_state, current_roi)
        signal_breakdown['time_pressure'] = time_pressure_score
        
        # ============================================================
        # HOLD OVERRIDE: Bullish Continuation Pattern (scaled by ROI)
        # 🔥 PHASE 2 FIX (Jan 3, 2026): Override scales DOWN at high ROI
        # Expert diagnosis: -30 pts override fires at 668% ROI, suppressing exits
        # ============================================================
        hold_override_active, hold_override_reason, hold_override_penalty = self._check_hold_override(
            tracking_state, chart_analysis, current_roi
        )
        
        # Calculate total score
        total_score = sum(signal_breakdown.values())
        
        # Apply hold override penalty (now scaled by ROI)
        if hold_override_active and hold_override_penalty > 0:
            total_score = max(0, total_score - hold_override_penalty)
            # 🔥 Jan 4, 2026: Include token_name in HOLD OVERRIDE log for debugging
            logger.info(f"🛡️ HOLD OVERRIDE [{token_name}]: {hold_override_reason} (-{hold_override_penalty:.0f} pts, ROI={current_roi:.1f}%)")
        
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
            hold_override_penalty=hold_override_penalty,  # 🔥 Jan 3, 2026: Store actual penalty for logging
            confidence=round(confidence, 2),
            reasoning=reasoning
        )
        
        # 🔥 UNIFIED LOGGING: Structured exit decision with all signals
        # Format: [TOKEN | EXIT | CONFLUENCE | RESULT]
        triggered_signals = []
        missing_signals = []
        
        for signal_name, score in signal_breakdown.items():
            if score >= 5:  # Signal contributed meaningfully
                triggered_signals.append(f"{signal_name}={score:.0f}")
            else:
                missing_signals.append(signal_name)
        
        if LOGGING_UTILS_AVAILABLE:
            if action == ExitAction.HOLD:
                log_hold_decision(
                    token_name=token_name,
                    current_roi=current_roi,
                    hold_reason=hold_override_reason or "Confluence score too low",
                    confluence_score=total_score,
                    missing_signals=missing_signals[:3],
                    active_protections=["HOLD_OVERRIDE"] if hold_override_active else []
                )
            else:
                log_exit_decision(
                    token_name=token_name,
                    action=action.value,
                    exit_type="CONFLUENCE",
                    current_roi=current_roi,
                    triggered_signals=triggered_signals,
                    confluence_score=total_score,
                    details={
                        'hold_override': hold_override_reason if hold_override_active else None,
                        'confidence': confidence
                    }
                )
        else:
            # Fallback to standardized format
            if action == ExitAction.HOLD:
                logger.info(f"[{token_name} | EXIT | HOLD_DECISION | ⏳ HOLD]")
                logger.info(f"   📈 Current ROI: {current_roi:+.1f}%")
                logger.info(f"   📊 Confluence Score: {total_score:.1f}/110 (needs 26+ for TP)")
                logger.info(f"   💭 Hold Reason: {hold_override_reason or 'Score too low'}")
                logger.info(f"   🎯 Triggered: {', '.join(triggered_signals) or 'None'}")
            else:
                logger.info(f"[{token_name} | EXIT | CONFLUENCE | 💰 {action.value}]")
                logger.info(f"   📈 ROI at exit: {current_roi:+.1f}%")
                logger.info(f"   📊 Confluence Score: {total_score:.1f}/110")
                logger.info(f"   🎯 Triggered Signals: {', '.join(triggered_signals)}")
        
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
    
    def _check_hard_resistance_tp(
        self,
        chart_analysis: Dict[str, Any],
        current_price: float,
        current_roi: float,
        tracking_state: Any
    ) -> Dict[str, Any]:
        """
        🔥 FIX Jan 3, 2026: HARD RESISTANCE TP OVERRIDE
        
        Force TP1 (25%) when at major resistance regardless of other signals.
        This is NOT optional in memecoins - you MUST respect visible resistance.
        
        Fixes: whitepaper, TRAX where resistance was hit but no TP fired
        
        Conditions:
        - Price within 5% of major resistance
        - ROI > 30% (so we're profitable)
        - Haven't already fired a TP at this resistance level
        
        Returns:
            Dict with 'force_tp' (bool), 'reason' (str), 'percent' (float)
        """
        try:
            # Get resistance levels from chart analysis
            primary_resistance = chart_analysis.get('primary_resistance', 0)
            resistance_levels = chart_analysis.get('resistance_levels', [])
            
            # Also check for strong resistance
            if not primary_resistance and resistance_levels:
                primary_resistance = resistance_levels[0] if resistance_levels else 0
            
            # Minimum ROI threshold for forced TP
            MIN_ROI_FOR_HARD_TP = 30.0
            
            # Maximum distance from resistance (5%)
            MAX_DISTANCE_PCT = 5.0
            
            if primary_resistance <= 0:
                return {'force_tp': False, 'reason': 'No resistance data', 'percent': 0}
            
            if current_roi < MIN_ROI_FOR_HARD_TP:
                return {'force_tp': False, 'reason': f'ROI {current_roi:.1f}% < {MIN_ROI_FOR_HARD_TP}%', 'percent': 0}
            
            # Calculate distance to resistance
            distance_pct = abs(current_price - primary_resistance) / primary_resistance * 100
            
            if distance_pct > MAX_DISTANCE_PCT:
                return {'force_tp': False, 'reason': f'Too far from resistance ({distance_pct:.1f}%)', 'percent': 0}
            
            # Check if we already fired a TP at this resistance (prevent re-firing)
            # Track "resistance levels consumed" in tracking state
            consumed_resistances = getattr(tracking_state, 'consumed_resistance_levels', []) or []
            
            # Consider resistances within 3% as "same level"
            for consumed_level in consumed_resistances:
                if consumed_level > 0:
                    consumed_dist = abs(primary_resistance - consumed_level) / consumed_level * 100
                    if consumed_dist <= 3:
                        return {'force_tp': False, 'reason': f'Already TP\'d at this resistance level ({consumed_level})', 'percent': 0}
            
            # All conditions met - FORCE TP!
            resistance_strength = chart_analysis.get('resistance_strength', 'moderate')
            
            return {
                'force_tp': True,
                'reason': f'At {resistance_strength} resistance (${primary_resistance:.8f}, dist={distance_pct:.1f}%), ROI={current_roi:.1f}%',
                'percent': 25,  # Force TP1 (25%)
                'resistance_level': primary_resistance  # For tracking
            }
            
        except Exception as e:
            logger.error(f"Error in hard resistance TP check: {e}")
            return {'force_tp': False, 'reason': f'Error: {e}', 'percent': 0}
    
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
    
    def _score_time_decay(self, tracking_state: Any, current_roi: float) -> float:
        """
        🔥 EXPERT SUGGESTION #4: Time-Based Exit Pressure
        
        Memecoins are time-sensitive. Many pumps die purely due to time,
        and no indicator catches this reliably. Time decay is real in memes.
        
        Logic (scaled to max 10 pts to match WEIGHTS['time_pressure']):
        - ROI > 50% AND time > 30min → 50% of max
        - ROI > 100% AND time > 45min → 75% of max
        - ROI > 200% AND time > 60min → 100% of max
        
        Returns:
            Time-based exit pressure score (0-10 pts max)
        """
        try:
            max_time_score = self.WEIGHTS.get('time_pressure', 10)
            
            # Get time in trade from tracking state
            time_in_trade_hours = getattr(tracking_state, 'time_in_trade_hours', 0)
            if time_in_trade_hours == 0:
                # Try alternative attribute
                start_time = getattr(tracking_state, 'start_time', None)
                if start_time:
                    import time as time_module
                    time_in_trade_hours = (time_module.time() - start_time) / 3600
            
            time_in_trade_minutes = time_in_trade_hours * 60
            
            # Only apply time pressure when in profit
            if current_roi < 50:
                return 0.0
            
            # Graduated time pressure (max 10 pts total)
            # Tier 1: ROI > 50% AND time > 30min → 50% of max (5 pts)
            if current_roi >= 200 and time_in_trade_minutes >= 60:
                score = max_time_score  # Full 10 pts
                logger.info(f"⏱️ TIME DECAY: +{score:.0f} pts (ROI={current_roi:.0f}% ≥200%, time={time_in_trade_minutes:.0f}min ≥60min)")
            elif current_roi >= 100 and time_in_trade_minutes >= 45:
                score = max_time_score * 0.75  # 7.5 pts
                logger.info(f"⏱️ TIME DECAY: +{score:.0f} pts (ROI={current_roi:.0f}% ≥100%, time={time_in_trade_minutes:.0f}min ≥45min)")
            elif current_roi >= 50 and time_in_trade_minutes >= 30:
                score = max_time_score * 0.5  # 5 pts
                logger.info(f"⏱️ TIME DECAY: +{score:.0f} pts (ROI={current_roi:.0f}% ≥50%, time={time_in_trade_minutes:.0f}min ≥30min)")
            else:
                score = 0.0
            
            return min(score, max_time_score)  # Cap at max
            
        except Exception as e:
            logger.error(f"Error calculating time decay: {e}")
            return 0.0
    
    def _check_hold_override(
        self,
        tracking_state: Any,
        chart_analysis: Dict[str, Any],
        current_roi: float = 0
    ) -> Tuple[bool, str, float]:
        """
        Check if bullish continuation pattern should override exit signals.
        
        🔥 PHASE 2 FIX (Jan 3, 2026): ROI-Scaled Override Penalty
        Expert diagnosis: -30 pts override at 668% ROI suppressed all exits.
        
        New behavior:
        - At low ROI (0-50%): Full -30 penalty (let winners run)
        - At medium ROI (50-100%): -20 penalty 
        - At high ROI (100-200%): -10 penalty
        - At very high ROI (200%+): -5 penalty (protect gains!)
        
        Also scales by pattern confidence:
        - Low confidence (<70%): Reduce penalty further
        
        Returns:
            Tuple of (is_active, reason, penalty_amount)
        """
        try:
            # Base penalty - will be scaled down at high ROI
            base_penalty = self.HOLD_OVERRIDE_PENALTY  # 30
            
            # Calculate ROI-based penalty reduction
            # Higher ROI = smaller penalty = easier to exit
            if current_roi >= 200:
                roi_adjusted_penalty = 5  # Almost no override at 200%+
            elif current_roi >= 100:
                roi_adjusted_penalty = 10  # Small override at 100-200%
            elif current_roi >= 50:
                roi_adjusted_penalty = 20  # Medium override at 50-100%
            else:
                roi_adjusted_penalty = base_penalty  # Full override below 50%
            
            pattern_state = getattr(tracking_state, 'pattern_state', 'none')
            
            # Check tracking state pattern
            if pattern_state in ['pennant_forming', 'flag_forming', 'triangle_forming']:
                return True, f"Bullish {pattern_state.replace('_', ' ')} - holding for breakout", roi_adjusted_penalty
            
            # Quick access fields from chart_analyzer
            pattern_type = chart_analysis.get('continuation_pattern_type', 'none')
            is_forming = chart_analysis.get('continuation_pattern_forming', False)
            is_bullish = chart_analysis.get('continuation_pattern_bullish', False)
            pattern_confidence = chart_analysis.get('continuation_pattern_confidence', 70)
            
            # Scale penalty further by pattern confidence
            if pattern_confidence < 70:
                confidence_reduction = (70 - pattern_confidence) / 10  # Up to 4 pts
                roi_adjusted_penalty = max(0, roi_adjusted_penalty - confidence_reduction)
            
            # Check for bullish continuation pattern forming
            bullish_patterns = ['pennant', 'flag', 'ascending_triangle']
            if pattern_type in bullish_patterns and is_forming and is_bullish:
                return True, f"Bullish {pattern_type} forming - holding for breakout", roi_adjusted_penalty
            
            # Also check nested pattern_detection dict
            pattern_data = chart_analysis.get('pattern_detection', {})
            if pattern_data:
                nested_type = pattern_data.get('pattern_type', 'none')
                nested_forming = pattern_data.get('is_forming', False)
                nested_bullish = pattern_data.get('is_bullish', False)
                
                if nested_type in bullish_patterns and nested_forming and nested_bullish:
                    return True, f"Bullish {nested_type} forming - holding for breakout", roi_adjusted_penalty
            
            # Check for strong uptrend momentum (momentum_score is 0-100 scale)
            # 🔥 JAN 7, 2026 FIX: "Strong bullish momentum" must be VALIDATED, not just detected
            # Expert rule: Momentum only valid if:
            # 1. Price is making new highs (not 10%+ below recent peak)
            # 2. Velocity is accelerating, not decelerating
            # 3. No lower highs detected
            trend_direction = chart_analysis.get('trend_direction', 'neutral')
            momentum_score = chart_analysis.get('momentum_score', 50)
            
            if trend_direction == 'bullish' and momentum_score >= 75:
                # 🔥 NEW VALIDATION CHECKS - prevent false "Strong bullish momentum" during dumps
                
                # Check 1: Not far from peak (drawdown < 10%)
                # If we're 10%+ below peak, momentum is suspect
                max_roi = getattr(tracking_state, 'max_roi_pct', current_roi)
                drawdown_from_peak = max_roi - current_roi if max_roi > current_roi else 0
                
                if drawdown_from_peak >= 10:
                    logger.info(f"🚫 MOMENTUM OVERRIDE BLOCKED: Drawdown {drawdown_from_peak:.0f}% from peak - momentum invalid during pullback")
                    return False, "", 0
                
                # Check 2: No lower highs detected
                has_lower_high = chart_analysis.get('has_lower_high', False)
                if has_lower_high:
                    logger.info(f"🚫 MOMENTUM OVERRIDE BLOCKED: Lower high detected - trend weakening")
                    return False, "", 0
                
                # Check 3: At high ROI (>=80%), momentum override is completely disabled
                if current_roi >= 80:
                    logger.info(f"🚫 MOMENTUM OVERRIDE BLOCKED: ROI {current_roi:.0f}% >= 80% - HOLD disabled at high ROI")
                    return False, "", 0
                
                # All validations passed - allow momentum override
                logger.info(f"✅ MOMENTUM OVERRIDE VALID: trend=bullish, score={momentum_score}, drawdown={drawdown_from_peak:.0f}%")
                return True, "Strong bullish momentum - holding", roi_adjusted_penalty
            
            return False, "", 0
            
        except Exception as e:
            logger.error(f"Error checking hold override: {e}")
            return False, "", 0
    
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
