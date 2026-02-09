"""
AI-Driven Exit Decision Engine
Makes dynamic, contextual profit-taking decisions based on real-time analysis
"""

import logging
from typing import Dict, Any, Optional, List, Tuple
import time
import json
from dataclasses import dataclass, asdict
import os
from datetime import datetime
from market_correlation_detector import market_correlation_detector
from exit_outcome_tracker import exit_outcome_tracker
from candlestick_pattern_detector import candlestick_detector
from exit_learning_analyzer import exit_learning_analyzer
from dump_depth_predictor import dump_depth_predictor, DumpSeverity
from recovery_potential_scorer import recovery_potential_scorer
from exit_score_composer import exit_score_composer
from dynamic_exit_threshold import dynamic_exit_threshold
from hold_time_decay import hold_time_decay
from technical_exit_guard import technical_exit_guard
from confluence_exit_scorer import confluence_exit_scorer

logger = logging.getLogger(__name__)

# NOTE: Database imports moved inside functions to avoid module-load-time failures
# DB_AVAILABLE flag removed - each function checks database availability at runtime

# 🔥 FIX Nov 30: Pre-import ExitChartPatterns to avoid circular import deadlock during runtime
# This import happens once at module load, not during function calls
try:
    from models import ExitChartPatterns
    EXIT_CHART_PATTERNS_AVAILABLE = True
except ImportError as e:
    logger.warning(f"ExitChartPatterns not available at module load: {e}")
    EXIT_CHART_PATTERNS_AVAILABLE = False
    ExitChartPatterns = None


def sanitize_for_db(value):
    """
    🔥 FIX Jan 4, 2026: Sanitize numpy types to native Python types for database insertion.
    
    Root cause: numpy.float64 values were being serialized as literal 'np.float64(...)' 
    strings in SQL INSERT statements, causing "schema 'np' does not exist" errors.
    
    This fix ensures all numeric values are converted to Python native types 
    before database insertion.
    """
    if value is None:
        return None
    
    # Check for numpy types - use string check to avoid import dependency
    type_name = type(value).__name__
    module_name = type(value).__module__
    
    # Handle numpy numeric types
    if module_name == 'numpy' or type_name.startswith('float') or type_name.startswith('int'):
        if hasattr(value, 'item'):  # numpy arrays/scalars have .item() method
            try:
                return value.item()  # Convert numpy scalar to Python native type
            except (ValueError, AttributeError):
                pass
    
    # Handle specific numpy type names
    if type_name in ('float64', 'float32', 'float16', 'float_'):
        return float(value)
    if type_name in ('int64', 'int32', 'int16', 'int8', 'int_', 'uint64', 'uint32', 'uint16', 'uint8'):
        return int(value)
    if type_name in ('bool_', 'bool8'):
        return bool(value)
    
    # Already a native Python type
    if isinstance(value, (int, float, bool, str)):
        return value
    
    # Fallback: try to convert to float if it looks numeric
    try:
        if hasattr(value, '__float__'):
            return float(value)
    except (TypeError, ValueError):
        pass
    
    return value


def sanitize_list_for_db(data: list) -> list:
    """Recursively sanitize all values in a list for database insertion."""
    if data is None:
        return []
    result = []
    for value in data:
        if isinstance(value, dict):
            result.append(sanitize_dict_for_db(value))
        elif isinstance(value, (list, tuple)):
            result.append(sanitize_list_for_db(list(value)))
        else:
            result.append(sanitize_for_db(value))
    return result


def sanitize_dict_for_db(data: dict) -> dict:
    """Recursively sanitize all values in a dictionary for database insertion."""
    if data is None:
        return {}
    result = {}
    for key, value in data.items():
        if isinstance(value, dict):
            result[key] = sanitize_dict_for_db(value)
        elif isinstance(value, (list, tuple)):
            result[key] = sanitize_list_for_db(list(value))
        else:
            result[key] = sanitize_for_db(value)
    return result

@dataclass
class DecisionEvidence:
    """Evidence and reasoning behind exit decision for traceability and learning"""
    # Market State Classification
    market_state: str  # 'healthy_correction', 'exhaustion_top', 'rug_pull', etc.
    dump_severity: str  # 'minor', 'medium', 'severe'
    expected_dump_pct: float
    recovery_potential: float  # 0-1
    
    # Historical Learning
    historical_cohort_size: int
    historical_recovery_rate: float
    historical_avg_drawdown: float
    historical_missed_upside: float
    
    # Decision Factors
    primary_factors: List[str]  # Top factors that influenced decision
    confidence_breakdown: Dict[str, float]  # Confidence from each component

@dataclass
class ExitDecision:
    """Represents an AI exit decision"""
    action_type: str  # 'partial', 'full', 'trail_adjust', 'hold'
    percent_to_exit: float  # 0-100
    reasoning: str
    confidence: float  # 0-1
    technical_context: Dict[str, Any]
    risk_assessment: Dict[str, Any]
    potential_upside: float
    decision_timestamp: float
    pattern_analysis: Optional[Dict[str, Any]] = None  # Chart pattern analysis for database persistence
    decision_evidence: Optional[DecisionEvidence] = None  # NEW: Full decision evidence for learning
    exit_score_result: Optional[Dict[str, Any]] = None  # NEW: Smart Exit AI score breakdown for learning
    
class TechnicalContextAggregator:
    """Aggregates technical indicators and market context"""
    
    def __init__(self):
        self.logger = logger
        
    def get_technical_context(self, token_data: Dict[str, Any], tracking_state) -> Dict[str, Any]:
        """Get comprehensive technical context for decision making"""
        try:
            current_roi = tracking_state.current_roi_pct
            max_roi = tracking_state.max_roi_pct
            drawdown_from_peak = tracking_state.drawdown_from_peak_pct
            time_in_trade = (time.time() - tracking_state.entry_time) / 3600  # hours
            
            # TP Position Tracking (for intelligent 3-signal strategy)
            tp_signals_sent = getattr(tracking_state, 'tp_signals_count', 0)
            remaining_tp_slots = 3 - tp_signals_sent
            
            # Technical indicators
            context = {
                # Token identification (for smart chart analysis)
                'token_address': token_data.get('address', ''),
                'current_price': token_data.get('current_price', tracking_state.current_price if hasattr(tracking_state, 'current_price') else 0),
                
                # Market data (for ML risk scoring)
                'market_cap': token_data.get('market_cap', 0),
                'liquidity': token_data.get('liquidity', 0),
                'volume_24h': token_data.get('volume_24h', 0),
                
                # Performance metrics
                'current_roi': current_roi,
                'max_roi_achieved': max_roi,
                'drawdown_from_peak': drawdown_from_peak,
                'time_in_trade_hours': time_in_trade,
                
                # TP Position Context (NEW)
                'tp_signals_sent': tp_signals_sent,
                'remaining_tp_slots': remaining_tp_slots,
                'tp_position': f"{tp_signals_sent + 1}/3" if tp_signals_sent < 3 else "3/3",
                
                # ATH (All-Time High) Tracking
                'ath_roi': tracking_state.ath_roi_pct,
                'dump_from_ath_pct': tracking_state.dump_from_ath_pct,
                'time_since_ath_minutes': tracking_state.time_since_ath_minutes,
                'is_dumping_from_ath': tracking_state.is_dumping_from_ath,
                
                # Trend analysis - use chart_momentum from token_data
                'trend_direction': token_data.get('chart_momentum', 'unknown'),
                'trend_strength': self._assess_trend_strength(token_data),
                'momentum_score': self._calculate_momentum_score(token_data, tracking_state),
                
                # ROI Velocity Tracking (Improvement #1)
                'roi_velocity_5min': tracking_state.get_roi_velocity(5),
                'roi_velocity_15min': tracking_state.get_roi_velocity(15),
                'roi_velocity_30min': tracking_state.get_roi_velocity(30),
                'roi_acceleration': self._calculate_roi_acceleration(tracking_state),
                
                # Risk factors
                'volatility_regime': self._assess_volatility_regime(tracking_state),
                'reversal_signals': self._detect_reversal_signals(token_data, tracking_state),
                'multi_timeframe_reversal': self._detect_multi_timeframe_reversal(token_data),
                'resistance_proximity': self._check_resistance_proximity(current_roi, max_roi),
                
                # Market structure
                'volume_profile': self._analyze_volume_profile(token_data),
                'liquidity_health': self._assess_liquidity_health(token_data),
                'social_momentum': token_data.get('social_score', 0),
                'market_correlation': self._detect_market_correlation(token_data),
                
                # Position context
                'profit_velocity': self._calculate_profit_velocity(tracking_state),
                'time_decay_factor': self._calculate_time_decay(time_in_trade),
                
                # 🔥 NEW: Explicit Support/Resistance from ChartAnalyzer (Nov 26, 2025)
                # These feed into Danger Index and exit decisions for smarter exits
                'support_level': token_data.get('support_level', 0),
                'resistance_level': token_data.get('resistance_level', 0),
                'support_strength': token_data.get('support_strength', 'unknown'),
                'resistance_strength': token_data.get('resistance_strength', 'unknown'),
                'resistance_type': token_data.get('resistance_type', 'unknown'),  # historical/fib_extension/psychological
                'support_proximity': token_data.get('support_proximity', 'unknown'),
                'chart_resistance_proximity': token_data.get('resistance_proximity', 'unknown'),  # From chart (vs ROI-based)
                'distance_to_support_pct': token_data.get('distance_to_support_pct', 0),
                'distance_to_resistance_pct': token_data.get('distance_to_resistance_pct', 0),
                'all_support_levels': token_data.get('all_support_levels', []),
                'all_resistance_levels': token_data.get('all_resistance_levels', []),
                'fib_levels': token_data.get('fib_levels', {}),
                'fib_extensions': token_data.get('fib_extensions', {}),  # Forward-looking resistance levels
                'support_score': token_data.get('support_score', 0),  # Multi-factor score (0-10)
                'resistance_score': token_data.get('resistance_score', 0),  # Multi-factor score (0-10)
                'support_strength_label': token_data.get('support_strength_label', 'unknown'),
                'resistance_strength_label': token_data.get('resistance_strength_label', 'unknown'),
                'support_resistance_available': token_data.get('support_resistance_available', False),
                
                # 🆕 PHASE 1 (Dec 26, 2025): Diagonal Trendline Analysis
                # Critical for detecting descending resistance (like COLLA) and trendline flips (like Krill)
                'diagonal_pressure': token_data.get('diagonal_pressure', 0),  # -1 (bearish) to +1 (bullish)
                'descending_resistance': token_data.get('descending_resistance'),  # Dict with slope, distance, etc.
                'ascending_support': token_data.get('ascending_support'),  # Dict with slope, distance, etc.
                'diagonal_breakout': token_data.get('diagonal_breakout', False),  # True if broke above/below diagonal
                'diagonal_breakout_type': token_data.get('diagonal_breakout_type'),  # 'bullish_diagonal_break' or 'bearish_diagonal_break'
                'trendlines_available': token_data.get('trendlines_available', False),
                
                # 🔥 Jan 2, 2026 FIX: Confluence Exit Scorer Data - These were MISSING!
                # Required for TP decisions based on RSI divergence, volume exhaustion, patterns
                'symbol': token_data.get('symbol', tracking_state.symbol if hasattr(tracking_state, 'symbol') else 'UNK'),
                'name': token_data.get('name', tracking_state.name if hasattr(tracking_state, 'name') else 'Unknown'),
                
                # RSI Divergence (bearish warning signal)
                'rsi_divergence': token_data.get('rsi_divergence', {}),
                'has_bearish_divergence': token_data.get('has_bearish_divergence', False),
                'divergence_strength': token_data.get('divergence_strength', 'none'),
                
                # Volume Exhaustion (buyers running out signal)
                'volume_exhaustion': token_data.get('volume_exhaustion', {}),
                'volume_exhaustion_score': token_data.get('volume_exhaustion_score', 0),
                'is_volume_exhausted': token_data.get('is_volume_exhausted', False),
                
                # Pattern Detection (continuation/reversal patterns)
                'pattern_detection': token_data.get('pattern_detection', {}),
                'diagonal_analysis': token_data.get('diagonal_analysis', {}),
                'continuation_pattern_type': token_data.get('continuation_pattern_type', 'none'),
                'continuation_pattern_forming': token_data.get('continuation_pattern_forming', False),
                'continuation_pattern_bullish': token_data.get('continuation_pattern_bullish', False),
                
                # Technical indicators (RSI for overbought check)
                'indicators': token_data.get('indicators', {}),
                'rsi': token_data.get('rsi', 50),
                
                # 🔥 FIX Jan 3, 2026: Pass tracking_state for real-time support break detection
                # Required for Fix #4 - support break detection needs to persist state
                'tracking_state': tracking_state,
            }
            
            return context
            
        except Exception as e:
            logger.error(f"Error getting technical context: {e}")
            return {'error': str(e), 'current_roi': 0}
    
    def _assess_trend_strength(self, token_data: Dict[str, Any]) -> float:
        """Assess trend strength (0-1)"""
        chart_score = token_data.get('chart_score', 0)
        if chart_score is None:
            return 0.5
        
        # Normalize chart score to 0-1
        normalized = max(0, min(1, (chart_score + 5) / 10))  # -5 to 5 -> 0 to 1
        return normalized
    
    def _calculate_momentum_score(self, token_data: Dict[str, Any], tracking_state) -> float:
        """Calculate momentum score based on recent performance"""
        try:
            current_roi = tracking_state.current_roi_pct
            max_roi = tracking_state.max_roi_pct
            
            # Recent momentum = how close we are to recent peak
            if max_roi > 0:
                momentum = current_roi / max_roi
            else:
                momentum = 0.5
                
            # Adjust for volume activity
            volume_mc_ratio = token_data.get('volume_mc_ratio', 0)
            if volume_mc_ratio > 2:  # High activity
                momentum *= 1.2
            elif volume_mc_ratio < 0.5:  # Low activity
                momentum *= 0.8
                
            return max(0, min(1, momentum))
            
        except Exception:
            return 0.5
    
    def _assess_volatility_regime(self, tracking_state) -> str:
        """Assess current volatility regime"""
        drawdown = abs(tracking_state.drawdown_from_peak_pct)
        
        if drawdown < 5:
            regime = 'LOW'
        elif drawdown < 15:
            regime = 'NORMAL'
        else:
            regime = 'HIGH'
        
        # Log volatility regime detection
        logger.info(f"📊 VOLATILITY REGIME: {regime} (drawdown from peak: {drawdown:.1f}%)")
        
        return regime
    
    def _safe_float(self, value, default = 0.0):
        """Safely convert any value to float, handling None, strings, etc.
        
        Args:
            value: Any value to convert
            default: Default value if conversion fails (can be None or float)
        
        Returns:
            float or None (if default is None)
        """
        if value is None:
            return default
        try:
            return float(value)
        except (ValueError, TypeError):
            return default
    
    def _calculate_danger_index(self, context: Dict[str, Any], tracking_state) -> Dict[str, Any]:
        """
        🛡️ ADAPTIVE DANGER INDEX - Replaces fixed time/ROI gates
        
        Evaluates MULTIPLE signals to determine if exit is warranted:
        - Low Danger (< 0.3): Block exits (Billy scenario - normal dip)
        - Moderate Danger (0.3-0.6): Allow exits with caution
        - High Danger (> 0.6): Allow exits even in early trades (real crash)
        
        This is ADAPTIVE - no fixed time/ROI thresholds!
        
        Returns: {
            'danger_score': 0.0-1.0,
            'danger_level': 'LOW' | 'MODERATE' | 'HIGH' | 'CRITICAL',
            'allow_exit': bool,
            'components': {...}  # Breakdown of each factor
        }
        """
        try:
            components = {}
            total_score = 0.0
            
            # ============================================================
            # SIGNAL 1: RECENT PRICE VELOCITY (NOT entry-to-now ROI!)
            # ============================================================
            # This is the KEY fix - we look at RECENT movement, not entry ROI
            # IMPORTANT: roi_velocity is in % per HOUR, not per minute!
            # Example: -3.6% drop in 6 minutes = -36%/hour velocity
            # Example: -50% drop in 5 minutes = -600%/hour velocity
            # CRITICAL: Use _safe_float for all numeric values (handles None, strings, etc)
            roi_velocity_5min = self._safe_float(context.get('roi_velocity_5min'), 0)
            roi_velocity_15min = self._safe_float(context.get('roi_velocity_15min'), 0)
            roi_acceleration = self._safe_float(context.get('roi_acceleration'), 0)
            
            velocity_danger = 0.0
            # RECALIBRATED for %/hour velocity values:
            # Billy scenario: -36%/hour = LOW danger (normal dip)
            # Real crash: -600%/hour = CRITICAL danger
            if roi_velocity_5min < -300:
                velocity_danger = 0.9  # Crashing fast! (>25%/5min)
            elif roi_velocity_5min < -150:
                velocity_danger = 0.6  # Fast decline (>12%/5min)
            elif roi_velocity_5min < -60:
                velocity_danger = 0.3  # Moderate decline (>5%/5min)
            elif roi_velocity_5min < -30:
                velocity_danger = 0.15  # Slight decline (Billy territory: ~3%/5min)
            elif roi_velocity_5min < 0:
                velocity_danger = 0.05  # Minor dip, normal
            else:
                velocity_danger = 0.0  # Rising or flat
            
            # Accelerating decline is extra dangerous (also in %/hour)
            if roi_acceleration < -200:
                velocity_danger = min(1.0, velocity_danger + 0.3)
            elif roi_acceleration < -100:
                velocity_danger = min(1.0, velocity_danger + 0.15)
            
            components['velocity_danger'] = velocity_danger
            # 🔥 Dec 26, 2025: Rebalanced weights to sum to 1.0 including prospective and diagonal danger
            # Weights: velocity=0.20, support=0.17, reversal=0.17, liquidity=0.11, volume=0.08, social=0.04, risk=0.04, prospective=0.10, diagonal=0.09
            total_score += velocity_danger * 0.20  # 20% weight (was 22%)
            
            # ============================================================
            # SIGNAL 2: SUPPORT BREAK / ATH DUMP SEVERITY (Enhanced Nov 26, 2025)
            # ============================================================
            # Now uses EXPLICIT support levels from ChartAnalyzer!
            # CRITICAL: Use _safe_float for type-safe numeric conversions
            dump_from_ath_pct = self._safe_float(context.get('dump_from_ath_pct'), 0)
            time_since_ath = self._safe_float(context.get('time_since_ath_minutes'), 999)
            
            # 🔥 NEW: Check explicit support level break from ChartAnalyzer
            support_proximity = context.get('support_proximity', 'unknown')
            distance_to_support = self._safe_float(context.get('distance_to_support_pct'), 100)
            support_strength = context.get('support_strength', 'unknown')
            support_level = self._safe_float(context.get('support_level'), 0)
            current_price = self._safe_float(context.get('current_price'), 0)
            
            # 🔥 Dec 18, 2025 FIX (BEARCOIN): Get trend direction for support-aware logic
            trend_direction = context.get('trend_direction', 'neutral')
            
            # ========== FIX Jan 3, 2026: REAL-TIME SUPPORT BREAK DETECTION ==========
            # This fixes Kurumi, whitepaper where support breaks were not detected
            # because ChartAnalyzer recalculated a new lower support level
            # 
            # NEW LOGIC: Track last_known_support_level and detect CROSSING below it
            # Once price was above support, we LOCK that level and watch for breaks
            # =====================================================================
            
            support_broken = False
            tracking_state = context.get('tracking_state')  # Access tracking state for persistence
            
            # Get locked support from tracking state (if available)
            last_known_support = getattr(tracking_state, 'last_known_support_level', 0) if tracking_state else 0
            was_above_support = getattr(tracking_state, 'support_was_above', False) if tracking_state else False
            already_detected_break = getattr(tracking_state, 'support_break_detected', False) if tracking_state else False
            
            # Use either ChartAnalyzer's support OR our locked support (whichever is more relevant)
            effective_support = max(support_level, last_known_support) if last_known_support > 0 else support_level
            
            if current_price > 0 and effective_support > 0:
                price_above_effective = current_price >= effective_support * 0.98  # Within 2% = "above"
                
                # STEP 1: Update support tracking state
                if tracking_state:
                    # 🔥 Jan 4, 2026 FIX: Initialize support tracking on FIRST cycle
                    # Previous bug: support_was_above stayed False if token entered already below support
                    # Fix: If this is the first time we're tracking (last_known_support == 0) and we have 
                    # a valid support level, initialize was_above_support = True
                    # Rationale: We entered the position, so we're establishing the baseline support
                    if last_known_support == 0 and support_level > 0:
                        tracking_state.last_known_support_level = support_level
                        tracking_state.support_was_above = True  # Initialize as True on first cycle
                        logger.info(f"📊 SUPPORT TRACKING INITIALIZED: ${support_level:.8f} (was_above_support=True)")
                    elif price_above_effective and support_level > 0:
                        # Lock the support level when we're above it
                        if support_level > last_known_support or last_known_support == 0:
                            tracking_state.last_known_support_level = support_level
                            tracking_state.support_was_above = True
                            logger.debug(f"📊 Locked support level: ${support_level:.8f}")
                    
                # STEP 2: Detect support break (was above, now below)
                if was_above_support and not already_detected_break:
                    if current_price < effective_support * 0.97:  # 3%+ below = confirmed break
                        support_broken = True
                        break_percent = ((effective_support - current_price) / effective_support) * 100
                        logger.warning(f"🚨 REAL-TIME SUPPORT BREAK: Price ${current_price:.8f} broke below locked support ${effective_support:.8f} ({break_percent:.1f}% below)")
                        
                        # Mark as detected to prevent re-triggering
                        if tracking_state:
                            tracking_state.support_break_detected = True
                
                # STEP 3: Also check current ChartAnalyzer support (original logic)
                elif support_level > 0 and current_price < support_level:
                    support_broken = True
                    break_percent = ((support_level - current_price) / support_level) * 100
                    logger.warning(f"⚠️ SUPPORT BREAK DETECTED: Price ${current_price:.8f} below support ${support_level:.8f} ({break_percent:.1f}% below)")
            # ========== END FIX ==========
            
            support_danger = 0.0
            
            # HIGHEST PRIORITY: Explicit support break
            if support_broken:
                if support_strength == 'strong':
                    support_danger = 0.8  # Broke strong support = very bad
                elif support_strength == 'moderate':
                    support_danger = 0.6  # Broke moderate support
                else:
                    support_danger = 0.4  # Broke weak support
                logger.info(f"📊 Support break danger: {support_danger:.2f} (strength={support_strength})")
            
            # 🔥 Dec 18, 2025 FIX (BEARCOIN): AT SUPPORT + BULLISH = PROTECT, NOT DANGER!
            # When price is at support AND trend is bullish, we expect a BOUNCE, not a breakdown
            # Old logic treated at_support as dangerous (0.3) which caused premature sells
            # SAFETY: Still allow exits if velocity is extreme (real crash) - see velocity_danger check
            elif support_proximity == 'at_support':
                if trend_direction == 'bullish' and velocity_danger < 0.6:
                    # BULLISH at support + no extreme velocity = bounce expected, ZERO danger
                    support_danger = 0.0  # Zero danger (not negative to avoid skewing)
                    logger.info(f"🛡️ SUPPORT BOUNCE PROTECTION: At support + bullish trend = HOLD (danger=0)")
                    components['support_bounce_protection'] = True
                else:
                    # BEARISH/NEUTRAL at support OR extreme velocity = breakdown risk
                    support_danger = 0.3  # At support, watching for break
                    reason = f"trend={trend_direction}" if velocity_danger < 0.6 else f"extreme velocity {velocity_danger:.2f}"
                    logger.info(f"📊 At support level - high alert ({reason})")
                    components['support_bounce_protection'] = False
            
            # 🔥 Dec 18, 2025 FIX: NEAR SUPPORT + BULLISH = Reduced danger
            elif support_proximity == 'near_support':
                if trend_direction == 'bullish' and velocity_danger < 0.6:
                    # Approaching support in uptrend = potential bounce zone
                    support_danger = 0.0  # No danger - bounce zone
                    logger.info(f"🛡️ Near support in bullish trend - potential bounce zone")
                else:
                    support_danger = 0.15  # Near support, be cautious
            
            # ATH DUMP (fallback when no explicit support data)
            elif dump_from_ath_pct > 60:
                support_danger = 1.0  # Critical - likely rug
            elif dump_from_ath_pct > 40 and time_since_ath < 15:
                support_danger = 0.7  # Fast crash through support
            elif dump_from_ath_pct > 30 and time_since_ath < 10:
                support_danger = 0.5  # Significant drop
            elif dump_from_ath_pct > 20:
                support_danger = 0.2  # Normal volatility
            else:
                support_danger = 0.0  # Within normal range
            
            components['support_danger'] = support_danger
            components['support_broken'] = support_broken
            components['support_proximity'] = support_proximity
            total_score += support_danger * 0.17  # 17% weight (was 18%)
            
            # ============================================================
            # SIGNAL 3: MULTI-TIMEFRAME REVERSAL CONFIRMATION
            # ============================================================
            # CRITICAL: Use _safe_float for type-safe numeric conversions
            mtf_reversal = context.get('multi_timeframe_reversal') or {}
            timeframes_bearish = int(self._safe_float(mtf_reversal.get('timeframes_bearish'), 0))
            confluence_strength = self._safe_float(mtf_reversal.get('confluence_strength'), 0)
            reversal_confirmed = bool(mtf_reversal.get('reversal_confirmed', False))
            
            reversal_danger = 0.0
            if reversal_confirmed and timeframes_bearish >= 2:
                reversal_danger = 0.8  # Multiple timeframes confirm reversal
            elif timeframes_bearish >= 2:
                reversal_danger = 0.5
            elif confluence_strength > 0.5:
                reversal_danger = 0.4
            elif timeframes_bearish == 1:
                reversal_danger = 0.2
            else:
                reversal_danger = 0.0  # No reversal signals
            
            components['reversal_danger'] = reversal_danger
            total_score += reversal_danger * 0.17  # 17% weight (was 18%)
            
            # ============================================================
            # SIGNAL 4: LIQUIDITY HEALTH (Rug Detection)
            # ============================================================
            # Try multiple sources for liquidity data with _safe_float
            liquidity = self._safe_float(context.get('liquidity'), 0)
            if liquidity == 0:
                liquidity = self._safe_float(getattr(tracking_state, 'current_liquidity', 0), 0)
            
            entry_liquidity = self._safe_float(getattr(tracking_state, 'entry_liquidity', 0), 0)
            
            # CRITICAL FIX: Do NOT copy current liquidity if entry is missing!
            # This defeats rug detection. Instead, use absolute liquidity check.
            # If entry_liquidity is 0/missing, we can't calculate drop%, but we CAN
            # detect critically low liquidity as a danger signal.
            
            liquidity_danger = 0.0
            
            # CASE 1: Liquidity collapsed to $0 = RUG PULL!
            if liquidity <= 0:
                liquidity_danger = 1.0  # Maximum danger
                logger.error(f"🚨 RUG DETECTED: Liquidity is $0!")
            
            # CASE 2: We have entry liquidity baseline - calculate drop%
            elif entry_liquidity > 0:
                liquidity_drop_pct = ((entry_liquidity - liquidity) / entry_liquidity) * 100
                
                if liquidity_drop_pct > 50:
                    liquidity_danger = 1.0  # RUG - liquidity pulled
                    logger.error(f"🚨 RUG: Liquidity dropped {liquidity_drop_pct:.0f}% (${entry_liquidity:,.0f} → ${liquidity:,.0f})")
                elif liquidity_drop_pct > 30:
                    liquidity_danger = 0.7  # Serious liquidity drain
                elif liquidity_drop_pct > 15:
                    liquidity_danger = 0.3
                else:
                    liquidity_danger = 0.0  # Liquidity stable
            
            # CASE 3: No entry baseline - use absolute liquidity threshold
            else:
                # Without baseline, check if current liquidity is critically low
                if liquidity < 5000:  # Less than $5k = very risky
                    liquidity_danger = 0.6
                    logger.warning(f"⚠️ DANGER: Very low liquidity (${liquidity:,.0f}) - no baseline available")
                elif liquidity < 20000:  # Less than $20k = somewhat risky
                    liquidity_danger = 0.3
                else:
                    liquidity_danger = 0.0  # Adequate liquidity
            
            components['liquidity_danger'] = liquidity_danger
            total_score += liquidity_danger * 0.11  # 11% weight (was 12%)
            
            # ============================================================
            # SIGNAL 5: VOLUME PROFILE (Buy Pressure vs Selling)
            # ============================================================
            volume_profile = context.get('volume_profile', 'low')
            
            # Low volume during decline = no buyers = danger
            volume_danger = 0.0
            if volume_profile == 'low' and roi_velocity_5min < 0:
                volume_danger = 0.6  # Declining with no buy pressure
            elif volume_profile == 'moderate' and roi_velocity_5min < -10:
                volume_danger = 0.4  # Moderate selling
            elif volume_profile in ['high', 'explosive'] and roi_velocity_5min > 0:
                volume_danger = 0.0  # High volume buying = healthy
            elif volume_profile in ['high', 'explosive']:
                volume_danger = 0.2  # High volume selling
            else:
                volume_danger = 0.1  # Normal
            
            components['volume_danger'] = volume_danger
            total_score += volume_danger * 0.08  # 8% weight (was 10%)
            
            # ============================================================
            # SIGNAL 6: SOCIAL MOMENTUM SHIFT
            # ============================================================
            # Try multiple sources for social data with _safe_float
            social_momentum = self._safe_float(context.get('social_momentum'), None)
            if social_momentum is None:
                social_momentum = self._safe_float(context.get('social_score'), None)
            if social_momentum is None:
                social_momentum = self._safe_float(getattr(tracking_state, 'social_strength', None), 50)
            # Final fallback to neutral
            if social_momentum is None or social_momentum == 0:
                social_momentum = 50
            
            social_danger = 0.0
            if social_momentum < 20:
                social_danger = 0.4  # Low social = dead token
            elif social_momentum < 40:
                social_danger = 0.2
            else:
                social_danger = 0.0  # Good social momentum
            
            components['social_danger'] = social_danger
            total_score += social_danger * 0.04  # 4% weight (was 5%)
            
            # ============================================================
            # SIGNAL 7: REVERSAL RISK FROM CONTEXT
            # ============================================================
            # CRITICAL: Use _safe_float for type-safe conversions
            reversal_signals = context.get('reversal_signals') or {}
            reversal_risk = str(reversal_signals.get('reversal_risk') or 'low')
            bearish_count = int(self._safe_float(reversal_signals.get('bearish_signals'), 0))
            
            risk_danger = 0.0
            if reversal_risk == 'high':
                risk_danger = 0.7
            elif reversal_risk == 'moderate':
                risk_danger = 0.4
            elif bearish_count >= 2:
                risk_danger = 0.3
            else:
                risk_danger = 0.0
            
            components['risk_danger'] = risk_danger
            total_score += risk_danger * 0.04  # 4% weight (was 5%)
            
            # ============================================================
            # SIGNAL 8: PROSPECTIVE DANGER (Nov 28, 2025 - Exit Timing Fix)
            # ============================================================
            # 🔥 NEW: Detect danger BEFORE the full dump happens
            # Problem: Bot was selling at bottoms (MLG, Quby, Wukong)
            # Root cause: Danger Index only triggered AFTER 20%+ dump
            # Solution: Add early warning signals that detect dumps starting
            
            prospective_danger = 0.0
            prospective_signals = []
            
            # PROSPECTIVE SIGNAL A: Momentum Deceleration
            # If 5min velocity is much slower than 15min velocity = slowing down
            if roi_velocity_5min > -100 and roi_velocity_15min < -100:
                # Was crashing faster, now stabilizing = maybe bottom
                pass  # Don't add danger for recovery
            elif roi_velocity_5min < 0 and roi_velocity_5min < roi_velocity_15min:
                # 5min dropping faster than 15min = accelerating decline
                accel_factor = abs(roi_velocity_5min) / max(abs(roi_velocity_15min), 1)
                if accel_factor > 2:  # Dropping 2x faster now
                    prospective_danger += 0.3
                    prospective_signals.append(f"Accelerating decline ({accel_factor:.1f}x)")
                elif accel_factor > 1.5:
                    prospective_danger += 0.2
                    prospective_signals.append(f"Growing decline ({accel_factor:.1f}x)")
            
            # PROSPECTIVE SIGNAL B: Volume Collapse During Decline
            # Low volume during price drop = no buyers = will keep dropping
            current_volume = self._safe_float(context.get('volume_5min'), 0)
            avg_volume = self._safe_float(context.get('avg_volume_hourly'), 0)
            
            if avg_volume > 0 and roi_velocity_5min < -30:  # Declining
                volume_ratio = current_volume / (avg_volume / 12)  # Expected 5min volume
                if volume_ratio < 0.3:
                    prospective_danger += 0.25
                    prospective_signals.append(f"Volume collapsed to {volume_ratio:.0%} during decline")
                elif volume_ratio < 0.5:
                    prospective_danger += 0.15
                    prospective_signals.append(f"Low volume ({volume_ratio:.0%}) during decline")
            
            # PROSPECTIVE SIGNAL C: Near Support with Bearish Pressure
            # At support level but with negative momentum = likely to break
            if support_proximity == 'at_support' and roi_velocity_5min < -30:
                prospective_danger += 0.25
                prospective_signals.append("Bearish pressure AT support level")
            elif support_proximity == 'near_support' and roi_velocity_5min < -60:
                prospective_danger += 0.15
                prospective_signals.append("Strong bearish pressure NEAR support")
            
            # PROSPECTIVE SIGNAL D: ROI Already Negative but Danger Low
            # If we're in the red but danger score is low, this is a warning sign
            current_roi = self._safe_float(context.get('current_roi'), 0)
            if current_roi < -10 and total_score < 0.25:
                # We're down 10%+ but danger signals haven't triggered yet
                # This often means the dump happened too fast for signals to catch
                prospective_danger += 0.2
                prospective_signals.append(f"ROI {current_roi:.1f}% but danger low (lagging detection)")
            elif current_roi < -5 and total_score < 0.2:
                prospective_danger += 0.1
                prospective_signals.append(f"ROI {current_roi:.1f}% diverging from danger score")
            
            # 🔥 PROSPECTIVE SIGNAL E: SUSTAINED DRAWDOWN (Nov 28, 2025 - Mirage Fix)
            # Problem: Mirage bled for 3 hours with 61.5% drawdown before failsafe triggered
            # Solution: If significant drawdown persists for 20+ minutes, add danger
            # This catches slow-bleed trades BEFORE the emergency failsafe
            drawdown_from_peak = self._safe_float(context.get('drawdown_from_peak'), 0)
            time_since_ath = self._safe_float(context.get('time_since_ath_minutes'), 0)
            
            if drawdown_from_peak >= 35 and time_since_ath >= 20:
                # Severe sustained drawdown - should have recovered by now
                prospective_danger += 0.35
                prospective_signals.append(f"Sustained {drawdown_from_peak:.0f}% drawdown for {time_since_ath:.0f}min")
            elif drawdown_from_peak >= 25 and time_since_ath >= 30:
                # Moderate but prolonged drawdown
                prospective_danger += 0.25
                prospective_signals.append(f"Prolonged {drawdown_from_peak:.0f}% drawdown for {time_since_ath:.0f}min")
            elif drawdown_from_peak >= 20 and current_roi < -15:
                # Drawdown + negative ROI = trouble
                prospective_danger += 0.2
                prospective_signals.append(f"{drawdown_from_peak:.0f}% drawdown with {current_roi:.0f}% ROI")
            
            # Cap prospective danger at 0.4 (it's a supplement, not override)
            prospective_danger = min(0.4, prospective_danger)
            
            if prospective_signals:
                logger.warning(f"⚡ PROSPECTIVE DANGER: {prospective_danger:.2f} - {'; '.join(prospective_signals[:2])}")
            
            components['prospective_danger'] = prospective_danger
            components['prospective_signals'] = prospective_signals
            # 🔥 Dec 26, 2025: Rebalanced weights to sum to 1.0 with diagonal trendlines
            # Total weight budget: 0.20 + 0.17 + 0.17 + 0.11 + 0.08 + 0.04 + 0.04 + 0.10 + 0.09 = 1.00
            # Prospective danger capped at 0.4, so max contribution = 0.4 * 0.10 = 0.04
            # This is an early warning boost that can tip borderline cases without overwhelming
            total_score += prospective_danger * 0.10  # 10% weight (was 13%)
            
            # ============================================================
            # SIGNAL 9: DIAGONAL TRENDLINE PRESSURE (Dec 26, 2025)
            # ============================================================
            # 🆕 PHASE 1: Detect danger from diagonal trendlines
            # - Descending resistance compressing price (like COLLA)
            # - Failed breakout attempts
            # - Near diagonal resistance without breakout = bearish pressure
            
            diagonal_danger = 0.0
            diagonal_signals = []
            
            diagonal_pressure = self._safe_float(context.get('diagonal_pressure'), 0)
            diagonal_breakout = context.get('diagonal_breakout', False)
            diagonal_breakout_type = context.get('diagonal_breakout_type')
            descending_resistance = context.get('descending_resistance')
            ascending_support = context.get('ascending_support')
            
            # BEARISH: Price compressed under descending resistance
            if descending_resistance:
                desc_distance = self._safe_float(descending_resistance.get('distance_pct'), 100)
                if desc_distance < 3 and not diagonal_breakout:
                    # At descending resistance without breakout = very bearish
                    diagonal_danger = 0.4
                    diagonal_signals.append(f"AT descending resistance ({desc_distance:.1f}% away)")
                elif desc_distance < 8:
                    # Near descending resistance = bearish pressure
                    diagonal_danger = 0.2
                    diagonal_signals.append(f"NEAR descending resistance ({desc_distance:.1f}% away)")
            
            # BEARISH: Broke below ascending support (trendline breakdown)
            if diagonal_breakout_type == 'bearish_diagonal_break':
                diagonal_danger = max(diagonal_danger, 0.5)
                diagonal_signals.append("BROKE BELOW ascending support trendline!")
            
            # BULLISH: Breakout above descending resistance = REDUCE danger
            if diagonal_breakout_type == 'bullish_diagonal_break':
                diagonal_danger = 0.0  # Bullish breakout = no danger from diagonals
                diagonal_signals.append("BULLISH breakout above descending resistance")
            
            # Combine with overall diagonal_pressure signal
            if diagonal_pressure < -0.3 and diagonal_danger < 0.3:
                diagonal_danger = max(diagonal_danger, 0.25)
                diagonal_signals.append(f"Diagonal pressure bearish ({diagonal_pressure:.2f})")
            
            if diagonal_signals:
                logger.info(f"📐 DIAGONAL DANGER: {diagonal_danger:.2f} - {'; '.join(diagonal_signals)}")
            
            components['diagonal_danger'] = diagonal_danger
            components['diagonal_signals'] = diagonal_signals
            components['diagonal_pressure'] = diagonal_pressure
            total_score += diagonal_danger * 0.09  # 9% weight for diagonal trendlines
            
            # ============================================================
            # NORMALIZE & CLASSIFY DANGER LEVEL
            # ============================================================
            danger_score = min(1.0, max(0.0, total_score))
            
            # 🚨 CRITICAL OVERRIDE: Force exit on catastrophic signals
            # Some signals (like liquidity = $0) should ALWAYS trigger exit
            # regardless of weighted score. These are "kill switch" conditions.
            force_exit = False
            force_reason = None
            
            if liquidity_danger >= 1.0:
                # LIQUIDITY GONE = RUG PULL - FORCE EXIT!
                force_exit = True
                force_reason = "LIQUIDITY COLLAPSED"
                logger.error(f"🚨 FORCE EXIT: Liquidity collapsed to $0 - overriding danger score!")
            
            if velocity_danger >= 0.9:
                # CRASHING >25%/5min = FORCE EXIT!
                force_exit = True
                force_reason = "PRICE CRASHING"
                logger.error(f"🚨 FORCE EXIT: Price crashing (velocity={roi_velocity_5min:.0f}%/hr) - overriding danger score!")
            
            # Classify danger level
            if force_exit:
                danger_level = 'CRITICAL'
                allow_exit = True  # FORCED override
                danger_score = max(danger_score, 0.7)  # Ensure score reflects critical state
            elif danger_score >= 0.7:
                danger_level = 'CRITICAL'
                allow_exit = True  # ALWAYS allow exit at critical danger
            elif danger_score >= 0.5:
                danger_level = 'HIGH'
                allow_exit = True  # Allow exit for high danger
            elif danger_score >= 0.3:
                danger_level = 'MODERATE'
                allow_exit = True  # Allow exit but with caution
            else:
                danger_level = 'LOW'
                allow_exit = False  # Block exit - Billy scenario
            
            # ============================================================
            # LOGGING FOR TRANSPARENCY
            # ============================================================
            if force_exit:
                logger.error(f"🚨 DANGER INDEX: {danger_score:.2f} ({danger_level}) - FORCE EXIT: {force_reason}")
            else:
                logger.info(f"🎯 DANGER INDEX: {danger_score:.2f} ({danger_level}) - Allow Exit: {allow_exit}")
            # Demote verbose component logs to DEBUG level
            logger.debug(f"   📊 Components: velocity={velocity_danger:.2f}, support={support_danger:.2f} (broken={support_broken}), reversal={reversal_danger:.2f}")
            logger.debug(f"   📊 Components: liquidity={liquidity_danger:.2f}, volume={volume_danger:.2f}, social={social_danger:.2f}, risk={risk_danger:.2f}")
            logger.debug(f"   ⚡ Prospective: {prospective_danger:.2f} signals={len(prospective_signals)}")
            logger.debug(f"   📐 Diagonal: {diagonal_danger:.2f} pressure={diagonal_pressure:.2f} breakout={diagonal_breakout_type or 'none'}")
            if support_level > 0:
                logger.debug(f"   📊 Support/Resistance: support=${support_level:.8f} ({support_strength}), proximity={support_proximity}")
            
            return {
                'danger_score': danger_score,
                'danger_level': danger_level,
                'allow_exit': allow_exit,
                'force_exit': force_exit,
                'force_reason': force_reason,
                'components': components
            }
            
        except Exception as e:
            logger.error(f"❌ Error calculating danger index: {e}")
            # On error, allow exits to be safe
            return {
                'danger_score': 0.5,
                'danger_level': 'MODERATE',
                'allow_exit': True,
                'components': {'error': str(e)}
            }
    
    def _detect_reversal_signals(self, token_data: Dict[str, Any], tracking_state) -> Dict[str, Any]:
        """Detect potential trend reversal signals"""
        signals = {
            'bearish_signals': 0,
            'bullish_signals': 0,
            'reversal_risk': 'low'
        }
        
        try:
            # Check drawdown from peak
            drawdown = tracking_state.drawdown_from_peak_pct
            if drawdown > 20:
                signals['bearish_signals'] += 2
            elif drawdown > 10:
                signals['bearish_signals'] += 1
                
            # Check trend direction vs ROI - use chart_momentum from token_data
            trend = token_data.get('chart_momentum', 'unknown')
            current_roi = tracking_state.current_roi_pct
            
            if trend == 'bearish' and current_roi > 20:
                signals['bearish_signals'] += 2
            elif trend == 'death_spiral':
                signals['bearish_signals'] += 3
            elif trend == 'bullish':
                signals['bullish_signals'] += 1
                
            # Assess overall reversal risk
            total_bearish = signals['bearish_signals']
            if total_bearish >= 3:
                signals['reversal_risk'] = 'high'
            elif total_bearish >= 2:
                signals['reversal_risk'] = 'moderate'
            else:
                signals['reversal_risk'] = 'low'
                
        except Exception as e:
            logger.error(f"Error detecting reversal signals: {e}")
            
        return signals
    
    def _check_resistance_proximity(self, current_roi: float, max_roi: float) -> str:
        """Check proximity to resistance levels"""
        if current_roi >= 180:  # Near 200% (3x)
            return 'major_resistance'
        elif current_roi >= 80:   # Near 100% (2x)
            return 'significant_resistance'
        elif current_roi >= 45:  # Near 50%
            return 'minor_resistance'
        else:
            return 'clear'
    
    def evaluate_resistance_exit_decision(self, context: Dict[str, Any], tracking_state) -> Dict[str, Any]:
        """
        🎯 RESISTANCE-BASED EXIT DECISION MATRIX (Dec 19, 2025)
        
        Implements the professional trading decision framework:
        - At resistance + weak momentum + 2+ rejections → TP
        - At resistance + strong volume + rising momentum → HOLD for breakout
        - Near resistance + first test → WAIT (need confirmation)
        - Resistance broken + retest holds → ADD/HOLD
        
        Returns:
            Dictionary with action recommendation and reasoning
        """
        try:
            # Get resistance data from context
            chart_resistance_proximity = context.get('chart_resistance_proximity', 'unknown')
            
            # 🔍 INFO LOG (Dec 21, 2025): Verify S/R fields are flowing through (changed from debug)
            res_score = context.get('resistance_score', 0)
            res_type = context.get('resistance_type', 'unknown')
            logger.info(f"📊 RESISTANCE EVAL: proximity={chart_resistance_proximity}, type={res_type}, score={res_score:.1f}")
            resistance_strength = context.get('resistance_strength', 'unknown')
            resistance_level = context.get('resistance_level', 0)
            resistance_type = context.get('resistance_type', 'unknown')
            distance_to_resistance = context.get('distance_to_resistance_pct', 100)
            
            # 🎯 NEW: Multi-factor resistance score (0-10 scale)
            resistance_score = context.get('resistance_score', 0)
            resistance_strength_label = context.get('resistance_strength_label', 'unknown')
            
            # Get momentum/volume data
            momentum_score = context.get('momentum_score', 0.5)
            volume_profile = context.get('volume_profile', 'stable')
            roi_velocity_5min = context.get('roi_velocity_5min', 0)
            trend_direction = context.get('trend_direction', 'neutral')
            
            # Track rejection count for this level (from tracking_state if available)
            rejection_count = getattr(tracking_state, 'resistance_rejection_count', 0)
            
            # Default response
            result = {
                'action': 'NONE',
                'confidence': 0.0,
                'reasoning': '',
                'tp_boost': 0.0,
                'hold_boost': 0.0,
                'resistance_proximity': chart_resistance_proximity,
                'resistance_type': resistance_type,
                'resistance_score': resistance_score
            }
            
            # Skip if not near resistance
            if chart_resistance_proximity not in ['at_resistance', 'near_resistance']:
                result['reasoning'] = f"Not near resistance ({chart_resistance_proximity})"
                return result
            
            # === DECISION MATRIX ===
            # Use multi-factor resistance score for smarter decisions
            # 🔧 FIX (Dec 21, 2025): Lowered thresholds for memecoins - historical scores are typically 1-3
            # Score >= 3 = strong level, 1.5-3 = moderate, < 1.5 = weak (was 5/2.5)
            is_strong_resistance = resistance_score >= 3.0 or resistance_strength_label == 'strong'
            is_moderate_resistance = resistance_score >= 1.5 or resistance_strength_label == 'moderate'
            
            # Case 1: At resistance + weak momentum + multiple rejections → TP
            is_weak_momentum = momentum_score < 0.4 or roi_velocity_5min < 0
            is_multiple_rejections = rejection_count >= 2
            is_low_volume = volume_profile in ['low', 'declining']
            
            if chart_resistance_proximity == 'at_resistance':
                # Use resistance score to adjust TP boost intensity
                base_tp_boost = 0.25 if is_moderate_resistance else 0.15
                if is_strong_resistance:
                    base_tp_boost = 0.4
                
                if is_weak_momentum and (is_multiple_rejections or is_low_volume or is_strong_resistance):
                    # Strong TP signal - resistance rejection confirmed
                    result['action'] = 'PARTIAL_TP'
                    result['confidence'] = 0.8
                    result['tp_boost'] = base_tp_boost
                    result['reasoning'] = (f"📉 RESISTANCE REJECTION: at_resistance ({resistance_type}), "
                                          f"score={resistance_score:.1f} ({resistance_strength_label}), "
                                          f"momentum={momentum_score:.2f}, volume={volume_profile}")
                    logger.warning(f"🎯 RESISTANCE TP TRIGGER: {result['reasoning']}")
                    
                elif volume_profile in ['explosive', 'high'] and roi_velocity_5min > 10:
                    # Potential breakout - HOLD (but less confident if strong resistance)
                    hold_boost = 0.2 if is_strong_resistance else 0.3
                    result['action'] = 'HOLD_BREAKOUT'
                    result['confidence'] = 0.6 if is_strong_resistance else 0.7
                    result['hold_boost'] = hold_boost
                    result['reasoning'] = (f"📈 POTENTIAL BREAKOUT: at_resistance ({resistance_type}), "
                                          f"score={resistance_score:.1f}, explosive volume + momentum ({roi_velocity_5min:.1f}%/hr)")
                    logger.info(f"🚀 RESISTANCE BREAKOUT WATCH: {result['reasoning']}")
                    
                else:
                    # First test or uncertain - WAIT (but with mild TP hint for strong resistance)
                    result['action'] = 'WAIT'
                    result['confidence'] = 0.5
                    if is_strong_resistance:
                        result['tp_boost'] = 0.1  # Mild TP consideration for strong resistance
                    result['reasoning'] = (f"⏳ AT RESISTANCE (first test): score={resistance_score:.1f}, "
                                          f"waiting for confirmation")
                    logger.info(f"⏳ RESISTANCE WAIT: {result['reasoning']}")
            
            # Case 2: Near resistance - approaching zone
            elif chart_resistance_proximity == 'near_resistance':
                # Use resistance score to determine caution level
                if (is_strong_resistance or is_moderate_resistance) and trend_direction != 'bullish':
                    # Strong/moderate resistance + not in uptrend = cautious
                    tp_boost = 0.2 if is_strong_resistance else 0.1
                    result['action'] = 'CAUTION'
                    result['confidence'] = 0.6
                    result['tp_boost'] = tp_boost
                    result['reasoning'] = (f"⚠️ APPROACHING RESISTANCE: {distance_to_resistance:.1f}% away, "
                                          f"score={resistance_score:.1f} ({resistance_strength_label})")
                    logger.info(f"⚠️ RESISTANCE APPROACH: {result['reasoning']}")
                else:
                    result['action'] = 'MONITOR'
                    result['reasoning'] = f"📊 Near resistance ({distance_to_resistance:.1f}% away) - monitoring"
                    logger.info(f"📊 RESISTANCE MONITOR: {result['reasoning']}")
            
            return result
            
        except Exception as e:
            logger.error(f"Error in resistance exit decision: {e}")
            return {
                'action': 'NONE',
                'confidence': 0.0,
                'reasoning': f'Error: {e}',
                'tp_boost': 0.0,
                'hold_boost': 0.0
            }
    
    def _analyze_volume_profile(self, token_data: Dict[str, Any]) -> str:
        """Analyze volume profile"""
        volume_mc_ratio = token_data.get('volume_mc_ratio', 0)
        
        if volume_mc_ratio > 3:
            return 'explosive'
        elif volume_mc_ratio > 1.5:
            return 'high'
        elif volume_mc_ratio > 0.5:
            return 'moderate'
        else:
            return 'low'
    
    def _assess_liquidity_health(self, token_data: Dict[str, Any]) -> str:
        """Assess liquidity health"""
        liquidity = token_data.get('liquidity', 0)
        market_cap = token_data.get('market_cap', 1)
        
        if liquidity > 0:
            ratio = liquidity / market_cap
            if ratio > 0.3:
                return 'excellent'
            elif ratio > 0.15:
                return 'good'
            elif ratio > 0.05:
                return 'fair'
            else:
                return 'poor'
        return 'unknown'
    
    def _calculate_profit_velocity(self, tracking_state) -> float:
        """Calculate how fast profits are being made"""
        try:
            time_hours = (time.time() - tracking_state.entry_time) / 3600
            if time_hours > 0:
                return tracking_state.current_roi_pct / time_hours
            return 0
        except:
            return 0
    
    def _calculate_time_decay(self, time_hours: float) -> float:
        """Calculate time decay factor (opportunity cost)"""
        # After 24 hours, opportunity cost increases
        if time_hours > 24:
            return 1.0 + (time_hours - 24) / 24 * 0.1
        return 1.0
    
    def _calculate_roi_acceleration(self, tracking_state) -> Optional[float]:
        """Calculate ROI acceleration (change in velocity)"""
        try:
            vel_5min = tracking_state.get_roi_velocity(5)
            vel_15min = tracking_state.get_roi_velocity(15)
            
            if vel_5min is not None and vel_15min is not None:
                # Positive acceleration = speeding up, negative = slowing down
                return vel_5min - vel_15min
            return None
        except:
            return None
    
    def _detect_multi_timeframe_reversal(self, token_data: Dict[str, Any]) -> Dict[str, Any]:
        """Detect reversal signals across multiple timeframes (Improvement #1)"""
        result = {
            'timeframes_bearish': 0,
            'timeframes_bullish': 0,
            'confluence_strength': 0.0,  # 0-1 score
            'reversal_confirmed': False
        }
        
        try:
            # Get price history with multiple timeframes from token_data
            price_history = token_data.get('price_history', [])
            
            if not price_history:
                return result
            
            # Analyze each timeframe for reversal signals
            bearish_count = 0
            bullish_count = 0
            total_timeframes = 0
            
            # Check 5min, 1h, 4h timeframes (weighted by importance)
            timeframe_weights = {
                'm5': 1.0,   # 5min - most recent, weight 1x
                'h1': 1.5,   # 1hour - intermediate, weight 1.5x
                'h4': 2.0    # 4hour - longer trend, weight 2x
            }
            
            weighted_bearish = 0.0
            weighted_bullish = 0.0
            total_weight = 0.0
            
            for tf_data in price_history:
                timeframe = tf_data.get('timeframe', '')
                change_pct = tf_data.get('change_pct', 0)
                
                if timeframe not in timeframe_weights:
                    continue
                
                weight = timeframe_weights[timeframe]
                total_weight += weight
                total_timeframes += 1
                
                # Bearish signals: negative price change
                if change_pct < -5:  # >5% decline
                    bearish_count += 1
                    weighted_bearish += weight * min(abs(change_pct) / 10, 1.0)
                elif change_pct < -2:  # >2% decline
                    weighted_bearish += weight * 0.5
                
                # Bullish signals: positive price change
                if change_pct > 5:  # >5% gain
                    bullish_count += 1
                    weighted_bullish += weight * min(change_pct / 10, 1.0)
                elif change_pct > 2:  # >2% gain
                    weighted_bullish += weight * 0.5
            
            result['timeframes_bearish'] = bearish_count
            result['timeframes_bullish'] = bullish_count
            
            # Calculate confluence strength (weighted average)
            if total_weight > 0:
                net_signal = (weighted_bearish - weighted_bullish) / total_weight
                result['confluence_strength'] = max(0, min(1, net_signal))
            
            # Reversal confirmed if 2+ timeframes bearish OR strong weighted signal
            if bearish_count >= 2 or result['confluence_strength'] > 0.6:
                result['reversal_confirmed'] = True
            
            return result
            
        except Exception as e:
            logger.error(f"Error detecting multi-timeframe reversal: {e}")
            return result
    
    def _detect_market_correlation(self, token_data: Dict[str, Any]) -> Dict[str, Any]:
        """Detect if similar tokens are dumping (Market Correlation - Improvement #5)"""
        try:
            address = token_data.get('address', '')
            market_cap = token_data.get('market_cap', 0)
            
            if not address or market_cap == 0:
                return {'sector_bearish': False, 'correlation_strength': 0.0}
            
            # Get market correlation analysis
            correlation_data = market_correlation_detector.detect_sector_dump(address, market_cap)
            
            return correlation_data
            
        except Exception as e:
            logger.error(f"Error detecting market correlation: {e}")
            return {'sector_bearish': False, 'correlation_strength': 0.0}

class AIExitDecisionEngine:
    """Main AI decision engine for exit strategies"""
    
    # 🎯 EXIT DECISION THRESHOLD: Ensures exits only happen when bearish signals dominate
    # MEMECOIN-AWARE: Increased from 0.25 to 0.40 to handle -20% to -50% normal volatility
    # Research shows: 30-50% intraday swings are common, bot needs patience to avoid panic selling
    # Exit action must score 0.40+ higher than hold to prevent premature exits during normal dips
    EXIT_SCORE_MARGIN = 0.40  # Memecoin volatility tolerance (was 0.25)
    
    def __init__(self):
        self.logger = logger
        self.context_aggregator = TechnicalContextAggregator()
        self.decisions_history = []
        self.load_historical_decisions()
        
        # 🎓 Load passive learning data for strategic exit timing
        self.passive_learning_outcomes = self._load_passive_learning_data()
        
        self.ai_mode = None  # Will be set based on historical data: 'bootstrap', 'hybrid', or 'full_ai'
        self.historical_pattern_count = 0
        self._determine_ai_mode()
        
        logger.info(f"🧠 AI Exit Decision Engine: {len(self.passive_learning_outcomes)} post-exit learning outcomes loaded")
        logger.info(f"🎯 EXIT_SCORE_MARGIN: {self.EXIT_SCORE_MARGIN} (exit must score {self.EXIT_SCORE_MARGIN:.2f} higher than hold)")
        logger.info(f"🪙 MEMECOIN MODE: Velocity-based exits disabled. Using technical analysis (support/resistance/exhaustion) for exit decisions")
    
    def _log_tp_decision(
        self,
        token_name: str,
        current_roi: float,
        max_roi: float,
        confluence_score: float,
        signals_active: list,
        hold_penalty: float,
        final_action: str,
        trigger_reason: str
    ):
        """
        🔥 EXPERT SUGGESTION #3: Structured TP Decision Logging
        
        Log the "WHY" for every TP decision in a structured format.
        This ensures we never debug blind again and makes future tuning trivial.
        """
        logger.info("=" * 60)
        logger.info(f"📊 TP_DECISION [{token_name}]:")
        logger.info(f"   ROI={current_roi:.1f}%")
        logger.info(f"   MaxROI={max_roi:.1f}%")
        logger.info(f"   Score={confluence_score:.0f}")
        logger.info(f"   Signals={signals_active}")
        logger.info(f"   HoldPenalty=-{hold_penalty:.0f}")
        logger.info(f"   FinalAction={final_action}")
        logger.info(f"   Trigger={trigger_reason}")
        logger.info("=" * 60)
        
    def make_exit_decision(self, token_data: Dict[str, Any], tracking_state) -> ExitDecision:
        """Make intelligent exit decision based on current context"""
        pattern_analysis = None  # Initialize for error handling
        try:
            # Analyze chart patterns ONCE and cache in context to avoid duplicate fetches
            pattern_analysis = self._analyze_exit_chart_patterns(token_data, {})
            
            # 🚨 CRITICAL RUG KILL-SWITCH 🚨
            # Check for liquidity removal (rug pull) before any analysis
            current_liquidity = token_data.get('liquidity', 0)
            if current_liquidity == 0:
                logger.error(f"🚨 RUG PULL DETECTED: {token_data.get('name', 'Unknown')} has ZERO liquidity!")
                logger.error(f"🚨 EMERGENCY EXIT: Overriding all AI decisions - immediate exit required")
                return ExitDecision(
                    action_type='emergency_rug_exit',
                    percent_to_exit=100.0,
                    reasoning='🚨 CRITICAL RUG PULL ALERT: Liquidity removed ($0) - immediate exit required. Token is no longer tradeable.',
                    pattern_analysis=pattern_analysis,  # Include even for emergency exits
                    confidence=1.0,
                    technical_context={'emergency': True, 'liquidity': 0, 'rug_detected': True},
                    risk_assessment={'risk_level': 'CRITICAL', 'rug_pull': True},
                    potential_upside=0.0,
                    decision_timestamp=time.time(),
                    exit_score_result=None  # No Smart Exit AI data for emergency exits
                )
            
            # Additional safety check for very low liquidity
            if current_liquidity > 0 and current_liquidity < 5000:
                logger.warning(f"⚠️ LOW LIQUIDITY WARNING: {token_data.get('name', 'Unknown')} liquidity: ${current_liquidity:,.0f}")
                # Continue with analysis but flag as high risk
            
            # Get technical context
            context = self.context_aggregator.get_technical_context(token_data, tracking_state)
            
            # 🚨 REAL-TIME SUPPORT BREAK KILL-SWITCH (Jan 4, 2026) 🚨
            # Expert fix for $meme: Bot held while price crashed 74K → 44K because cached chart data
            # never showed the support break. This layer compares LIVE price directly against 
            # tracked support, bypassing all caches and HOLD overrides.
            # Logic: If we were above support and now we're >5% below it, SELL IMMEDIATELY
            live_price = token_data.get('current_price', token_data.get('price', 0))
            if live_price == 0:
                live_price = token_data.get('priceUsd', 0)
            tracked_support = getattr(tracking_state, 'last_known_support_level', 0) if tracking_state else 0
            was_above_support = getattr(tracking_state, 'support_was_above', False) if tracking_state else False
            
            if live_price > 0 and tracked_support > 0 and was_above_support:
                percent_below_support = ((tracked_support - live_price) / tracked_support) * 100
                
                # 🔧 Jan 23, 2026: TIME GATE for Support Break Kill-Switch
                # PENGUJAK sold at -25.4% after only 1.5 min because KILL-SWITCH had no cooldown
                # Memecoins have normal entry volatility - need 10 min for reliable support detection
                # After 10 min, chart analyzer has enough data for meaningful support levels
                time_in_trade_hours = context.get('time_in_trade_hours', 0)
                time_in_trade_min = time_in_trade_hours * 60
                KILL_SWITCH_MIN_TIME = 10.0  # Minimum 10 minutes before KILL-SWITCH can fire
                
                if percent_below_support >= 5.0:  # 5%+ below tracked support = confirmed break
                    token_name = token_data.get('name', 'Unknown')
                    current_roi = context.get('current_roi', 0)
                    
                    # 🚨 SEVERE BREAK OVERRIDE: 30%+ below support = catastrophic collapse, bypass time gate
                    # Even in first 10 min, 30%+ collapse is likely rug/exploit, not normal volatility
                    SEVERE_BREAK_THRESHOLD = 30.0
                    is_severe_break = percent_below_support >= SEVERE_BREAK_THRESHOLD
                    
                    # Check if we've met the minimum time requirement OR severe break override
                    if time_in_trade_min < KILL_SWITCH_MIN_TIME and not is_severe_break:
                        logger.warning(f"⚠️ KILL-SWITCH SKIPPED (time gate): {token_name} is {percent_below_support:.1f}% below support but only {time_in_trade_min:.1f}min in trade (<{KILL_SWITCH_MIN_TIME}min)")
                        logger.warning(f"⚠️ ROI: {current_roi:.1f}% | ALLOWING ENTRY VOLATILITY - AI will make decision")
                        # Continue to AI scoring instead of forcing exit
                    elif is_severe_break:
                        # SEVERE BREAK - bypass time gate for catastrophic collapses
                        logger.error(f"🚨 SEVERE SUPPORT BREAK KILL-SWITCH! (bypassed time gate)")
                        logger.error(f"🚨 {token_name}: Live price ${live_price:.8f} is {percent_below_support:.1f}% below support (>={SEVERE_BREAK_THRESHOLD}% = catastrophic)")
                        logger.error(f"🚨 ROI: {current_roi:.1f}% | Time: {time_in_trade_min:.1f}min | FORCING EMERGENCY EXIT")
                        
                        return ExitDecision(
                            action_type='sell',
                            percent_to_exit=100.0,
                            reasoning=f'🚨 SEVERE SUPPORT BREAK: Price ${live_price:.8f} collapsed {percent_below_support:.1f}% below support (catastrophic >{SEVERE_BREAK_THRESHOLD}% threshold). Likely rug/exploit. Emergency exit.',
                            pattern_analysis=pattern_analysis,
                            confidence=1.0,
                            technical_context={
                                'support_break_killswitch': True,
                                'severe_break': True,
                                'live_price': live_price,
                                'tracked_support': tracked_support,
                                'percent_below_support': percent_below_support,
                                'current_roi': current_roi,
                                'was_above_support': was_above_support,
                                'time_in_trade_min': time_in_trade_min
                            },
                            risk_assessment={'risk_level': 'CATASTROPHIC', 'support_broken': True, 'severe_collapse': True, 'bypass_hold_override': True},
                            potential_upside=0.0,
                            decision_timestamp=time.time(),
                            exit_score_result=None  # Bypassed AI scoring - emergency exit
                        )
                    else:
                        # Feb 9, 2026: TRENDLINE AUTHORITY + RUNNER CHECK before kill-switch
                        # If bullish trendline is intact, this is likely a retest, not a breakdown
                        chart_data = context.get('chart_analysis', {}) or {}
                        has_bullish_tl = False
                        
                        # Check diagonal trendline
                        diagonal = chart_data.get('diagonal_analysis', {})
                        if isinstance(diagonal, dict) and diagonal.get('ascending_support'):
                            tl = diagonal['ascending_support']
                            if isinstance(tl, dict) and tl.get('touches', 0) >= 2:
                                tl_value = tl.get('current_value', 0)
                                if tl_value > 0 and live_price >= tl_value * 0.95:
                                    has_bullish_tl = True
                        
                        # Fallback: higher-low proxy
                        if not has_bullish_tl:
                            candles = chart_data.get('candles', [])
                            if isinstance(candles, list) and len(candles) >= 5:
                                lows = [c.get('low', 0) for c in candles[-6:] if isinstance(c, dict) and c.get('low', 0) > 0]
                                if len(lows) >= 4:
                                    hl_count = sum(1 for i in range(1, len(lows)) if lows[i] > lows[i-1] * 0.995)
                                    if hl_count >= 3:
                                        proxy_level = min(lows[-2:])
                                        if live_price >= proxy_level * 0.95:
                                            has_bullish_tl = True
                        
                        # Check runner status (CONFIRMED_RUNNER = +60% max ROI)
                        is_runner = False
                        if tracking_state:
                            max_roi = getattr(tracking_state, 'max_roi_pct', 0) or 0
                            if max_roi >= 60:
                                is_runner = True
                        
                        if has_bullish_tl:
                            # Trendline intact - this is likely a retest, NOT a breakdown
                            logger.warning(f"📐 KILL-SWITCH BLOCKED (trendline authority): {token_name} is {percent_below_support:.1f}% below support BUT bullish trendline intact")
                            logger.warning(f"📐 Treating as RETEST, not breakdown. Continuing to AI scoring.")
                        elif is_runner and percent_below_support < 15.0:
                            # Runner with moderate support break - partial exit only, not full
                            logger.warning(f"🏃 KILL-SWITCH SOFTENED (runner protection): {token_name} is {percent_below_support:.1f}% below support, runner status → partial exit")
                            return ExitDecision(
                                action_type='sell',
                                percent_to_exit=40.0,
                                reasoning=f'🏃 RUNNER SUPPORT BREAK: Price {percent_below_support:.1f}% below support. Runner protection → 40% risk-off exit only (not full). Trend-follow + moon bag continue.',
                                pattern_analysis=pattern_analysis,
                                confidence=0.8,
                                technical_context={
                                    'support_break_killswitch': True,
                                    'runner_protected': True,
                                    'live_price': live_price,
                                    'tracked_support': tracked_support,
                                    'percent_below_support': percent_below_support,
                                    'current_roi': current_roi,
                                    'was_above_support': was_above_support,
                                    'time_in_trade_min': time_in_trade_min
                                },
                                risk_assessment={'risk_level': 'HIGH', 'support_broken': True, 'runner_protected': True},
                                potential_upside=0.0,
                                decision_timestamp=time.time(),
                                exit_score_result=None
                            )
                        else:
                            # No trendline, not a runner - kill-switch fires
                            # Feb 9, 2026: BUCKET-AWARE KILL-SWITCH
                            # Moderate breaks (5-15%): Risk-off bucket exit only (40%)
                            # Heavy breaks (15%+): Full exit through all buckets
                            if percent_below_support < 15.0:
                                logger.error(f"🚨 SUPPORT BREAK KILL-SWITCH (bucket-aware: risk-off exit)!")
                                logger.error(f"🚨 {token_name}: {percent_below_support:.1f}% below support → 40% risk-off exit (trend-follow + moon bag continue)")
                                
                                return ExitDecision(
                                    action_type='sell',
                                    percent_to_exit=40.0,
                                    reasoning=f'🚨 SUPPORT BREAK: Price {percent_below_support:.1f}% below support. Bucket-aware exit → 40% risk-off only. Trend-follow + moon bag continue monitoring.',
                                    pattern_analysis=pattern_analysis,
                                    confidence=0.9,
                                    technical_context={
                                        'support_break_killswitch': True,
                                        'bucket_aware': True,
                                        'exit_bucket': 'risk_off',
                                        'live_price': live_price,
                                        'tracked_support': tracked_support,
                                        'percent_below_support': percent_below_support,
                                        'current_roi': current_roi,
                                        'was_above_support': was_above_support,
                                        'time_in_trade_min': time_in_trade_min
                                    },
                                    risk_assessment={'risk_level': 'HIGH', 'support_broken': True, 'bucket_aware': True},
                                    potential_upside=0.0,
                                    decision_timestamp=time.time(),
                                    exit_score_result=None
                                )
                            else:
                                logger.error(f"🚨 HEAVY SUPPORT BREAK KILL-SWITCH!")
                                logger.error(f"🚨 {token_name}: Live price ${live_price:.8f} is {percent_below_support:.1f}% below tracked support ${tracked_support:.8f}")
                                logger.error(f"🚨 ROI: {current_roi:.1f}% | Time: {time_in_trade_min:.1f}min | FULL EXIT (>15% below support)")
                                
                                return ExitDecision(
                                    action_type='sell',
                                    percent_to_exit=100.0,
                                    reasoning=f'🚨 HEAVY SUPPORT BREAK: Price ${live_price:.8f} crashed {percent_below_support:.1f}% below support. Structure destroyed. Full exit.',
                                    pattern_analysis=pattern_analysis,
                                    confidence=1.0,
                                    technical_context={
                                        'support_break_killswitch': True,
                                        'live_price': live_price,
                                        'tracked_support': tracked_support,
                                        'percent_below_support': percent_below_support,
                                        'current_roi': current_roi,
                                        'was_above_support': was_above_support,
                                        'time_in_trade_min': time_in_trade_min
                                    },
                                    risk_assessment={'risk_level': 'CRITICAL', 'support_broken': True, 'bypass_hold_override': True},
                                    potential_upside=0.0,
                                    decision_timestamp=time.time(),
                                    exit_score_result=None
                                )
                elif percent_below_support >= 3.0:
                    # 3-5% below = warning, log but continue to AI scoring
                    logger.warning(f"⚠️ SUPPORT BREAK WARNING: Price {percent_below_support:.1f}% below tracked support - monitoring closely")
            
            # 🔥 HARD DRAWDOWN GUARD: Deterministic exit before score evaluation
            # ARCHITECT FIX: Only applies AFTER significant time/profit - prevents panic sells during entry volatility
            # Gates: (1) time_in_trade >= 60 min AND (2) max_roi >= 50%
            # Prevents SPACECAT/67dude style panic exits where normal -30% dips triggered guard in first 10 minutes
            current_roi = context.get('current_roi', 0)
            time_in_trade_hours = context.get('time_in_trade_hours', 0)
            max_roi = tracking_state.max_roi_pct if hasattr(tracking_state, 'max_roi_pct') else current_roi
            ath_roi = tracking_state.all_time_high_roi if hasattr(tracking_state, 'all_time_high_roi') else current_roi
            drawdown_from_ath = ath_roi - current_roi if ath_roi > current_roi else 0
            
            # GATED DRAWDOWN PROTECTION: Only force exit if drawdown >20% AND both safety gates are met
            # Gate 1: Time in trade >= 60 minutes (prevent entry volatility panic)
            # Gate 2: Max ROI >= 50% (only protect real profits, not entry noise)
            if drawdown_from_ath > 20:
                time_gate_met = time_in_trade_hours >= 1.0  # 60+ minutes
                profit_gate_met = max_roi >= 50.0  # Had real profits to protect
                
                if time_gate_met and profit_gate_met:
                    # BOTH gates met - this is protecting real profits after significant hold time
                    logger.error(f"🚨 HARD DRAWDOWN GUARD TRIGGERED!")
                    logger.error(f"🚨 ATH ROI: +{ath_roi:.1f}% → Current: +{current_roi:.1f}% = {drawdown_from_ath:.1f}% drawdown")
                    logger.error(f"🚨 Gates: Time={time_in_trade_hours:.1f}h (>=1h ✓), Max ROI={max_roi:.1f}% (>=50% ✓)")
                    logger.error(f"🚨 OVERRIDE: Forcing immediate exit - protecting capital after major drawdown from real profits")
                    
                    return ExitDecision(
                        action_type='sell',
                        percent_to_exit=100.0,
                        reasoning=f'🚨 HARD DRAWDOWN GUARD: Dropped {drawdown_from_ath:.1f}% from ATH ROI (+{ath_roi:.1f}% → +{current_roi:.1f}%). Time in trade: {time_in_trade_hours:.1f}h, Max ROI: {max_roi:.1f}%. Both protection gates met - forcing exit to protect capital.',
                        pattern_analysis=pattern_analysis,
                        confidence=1.0,
                        technical_context={'drawdown_guard': True, 'ath_roi': ath_roi, 'current_roi': current_roi, 'drawdown': drawdown_from_ath, 'time_hours': time_in_trade_hours, 'max_roi': max_roi},
                        risk_assessment={'risk_level': 'CRITICAL', 'drawdown_exceeded': True, 'gates_met': True},
                        potential_upside=0.0,
                        decision_timestamp=time.time(),
                        exit_score_result=None  # Bypassed AI scoring
                    )
                elif time_gate_met or profit_gate_met:
                    # Only ONE gate met - suggest partial exit but don't force 100%
                    logger.warning(f"⚠️ DRAWDOWN WARNING: {drawdown_from_ath:.1f}% drawdown detected but gates not fully met")
                    logger.warning(f"⚠️ Time={time_in_trade_hours:.1f}h ({'✓' if time_gate_met else '✗'} >=1h), Max ROI={max_roi:.1f}% ({'✓' if profit_gate_met else '✗'} >=50%)")
                    logger.warning(f"⚠️ Allowing AI scoring to continue - will recommend partial exit if appropriate")
                    # Continue to AI scoring - don't force exit
                else:
                    # NEITHER gate met - this is normal memecoin entry volatility!
                    logger.info(f"📊 Early-trade drawdown: {drawdown_from_ath:.1f}% from ATH (Time: {time_in_trade_hours*60:.0f}min, Max ROI: {max_roi:.1f}%)")
                    logger.info(f"📊 NORMAL MEMECOIN VOLATILITY - Gates not met, continuing with AI analysis")
                    # Continue to AI scoring - this is expected memecoin behavior
            
            # 🔥 PHASE 1: PEAK PROFIT PROTECTION (Jan 3, 2026)
            # Expert analysis: System allows 668% → 3.6% drawdown without forced TP
            # This layer protects gains BEFORE they're lost, overriding confluence score
            # Logic: "We were at +X%, now we've lost Y% of those gains → Force TP to protect"
            peak_protection_result = self._check_peak_profit_protection(
                max_roi=max_roi,
                current_roi=current_roi,
                time_in_trade_hours=time_in_trade_hours,
                token_name=token_data.get('name', 'Unknown'),
                pattern_analysis=pattern_analysis
            )
            
            if peak_protection_result:
                return peak_protection_result
            
            # 🔥 EXPERT SUGGESTION #1: HARD TRAILING FLOOR (Safety Net)
            # After +100% ROI, NEVER allow more than 40% giveback
            # This is UNCONDITIONAL survival logic - a seatbelt, not a strategy
            hard_floor_result = self._check_hard_trailing_floor(
                max_roi=max_roi,
                current_roi=current_roi,
                token_name=token_data.get('name', 'Unknown'),
                pattern_analysis=pattern_analysis
            )
            
            if hard_floor_result:
                return hard_floor_result
            
            # Add cached pattern analysis to context (fetched once above)
            if pattern_analysis:
                context['pattern_analysis'] = pattern_analysis
            
            # 🔥 THREE-LAYER EXIT SYSTEM (Jan 7, 2026) 🔥
            # Expert-approved architecture that runs BEFORE legacy scoring
            # Philosophy: "Selling is normal once extended. Holding must be earned."
            # Layers: 0=Autopilot, 1=Anticipatory, 2=Contextual, 3=Defensive
            try:
                from layered_exit_system import get_layered_exit_system, ExitAction
                
                layered_system = get_layered_exit_system()
                token_name = token_data.get('name', 'Unknown')
                entry_price = tracking_state.entry_price if hasattr(tracking_state, 'entry_price') else 0
                
                # Prepare chart analysis dict from pattern_analysis and context
                # 🔥 Jan 7, 2026 FIX: Prioritize tracking_state data over context defaults
                # Architect diagnosis: Layers 1-3 returned NO_ACTION because signals were
                # extracted from context defaults instead of tracking_state telemetry
                tracked_support = getattr(tracking_state, 'last_known_support_level', 0) if tracking_state else 0
                tracked_rsi = getattr(tracking_state, 'last_rsi_value', 50) if tracking_state else 50
                
                chart_analysis_dict = {
                    'rsi': context.get('rsi', tracked_rsi),
                    'rsi_slope': context.get('rsi_slope', 0),
                    'trend_direction': context.get('trend_direction', 'neutral'),
                    'has_lower_high': context.get('has_lower_high', False),
                    'continuation_failed': context.get('continuation_failed', False),
                    'descending_resistance': context.get('descending_resistance', False),
                    'at_resistance': context.get('at_resistance', False),
                    'resistance_rejection_count': context.get('resistance_rejection_count', 0),
                    'higher_high_failed': context.get('higher_high_failed', False),
                    'consecutive_lower_highs': context.get('consecutive_lower_highs', 0),
                    'support_test_count': context.get('support_test_count', 0),
                    'nearest_support': tracked_support if tracked_support > 0 else context.get('nearest_support', 0),
                    'new_high_in_2_candles': context.get('new_high_in_2_candles', False),
                    'continuation_pattern_forming': context.get('continuation_pattern_forming', False),
                    'continuation_pattern_bullish': context.get('continuation_pattern_bullish', False),
                }
                
                # Add pattern analysis data if available
                if pattern_analysis:
                    chart_analysis_dict.update({
                        'rsi': pattern_analysis.get('rsi', chart_analysis_dict['rsi']),
                        'trend_direction': pattern_analysis.get('trend_direction', chart_analysis_dict['trend_direction']),
                    })
                
                # Prepare technical context
                tech_ctx = {
                    'momentum_1h': context.get('momentum_1h', 0),
                    'momentum_5m': context.get('momentum_5m', 0),
                    'price_change_1h': context.get('price_change_1h', 0),
                    'volume_expanding': context.get('volume_expanding', False),
                    'volume_trend': context.get('volume_trend', 'stable'),
                }
                
                # Run layered exit evaluation
                layered_result = layered_system.evaluate(
                    token_address=token_data.get('address', ''),
                    token_name=token_name,
                    current_roi=current_roi,
                    max_roi=max_roi,
                    peak_roi=ath_roi,
                    current_price=live_price if live_price > 0 else token_data.get('current_price', 0),
                    entry_price=entry_price,
                    tracking_state=tracking_state,
                    chart_analysis=chart_analysis_dict,
                    technical_context=tech_ctx
                )
                
                # If layered system triggered an action (not just HOLD), return it
                if layered_result.action not in [ExitAction.HOLD, ExitAction.NO_ACTION]:
                    # Check TP spacing first
                    can_tp, spacing_reason = layered_system.can_take_tp(token_data.get('address', ''))
                    
                    if can_tp:
                        # Convert to ExitDecision
                        action_type_map = {
                            ExitAction.TP15: 'partial',
                            ExitAction.TP25: 'partial',
                            ExitAction.TP35: 'partial',
                            ExitAction.TP50: 'partial',
                            ExitAction.TP75: 'partial',
                            ExitAction.FULL_EXIT: 'sell',
                        }
                        
                        action_type = action_type_map.get(layered_result.action, 'partial')
                        
                        # Record the TP for cooldown tracking
                        layered_system.record_tp(
                            token_data.get('address', ''),
                            layered_result.percent_to_exit,
                            layered_result.layer_triggered
                        )
                        
                        logger.info(f"🎯 [LAYERED EXIT SYSTEM] {token_name} → {layered_result.layer_triggered.value}: {layered_result.action.value}")
                        logger.info(f"   Reason: {layered_result.reason}")
                        logger.info(f"   HOLD Blocked: {layered_result.hold_blocked}")
                        if layered_result.hold_block_reasons:
                            logger.info(f"   Block Reasons: {'; '.join(layered_result.hold_block_reasons)}")
                        
                        return ExitDecision(
                            action_type=action_type,
                            percent_to_exit=layered_result.percent_to_exit,
                            reasoning=f'🎯 LAYERED EXIT: {layered_result.reason}',
                            pattern_analysis=pattern_analysis,
                            confidence=0.95,
                            technical_context={
                                'layered_exit_system': True,
                                'layer_triggered': layered_result.layer_triggered.value,
                                'signals': layered_result.signals,
                                'hold_blocked': layered_result.hold_blocked,
                                'current_roi': current_roi,
                                'max_roi': max_roi,
                                # 🔥 Jan 17, 2026: Trade Outcome Aggregation
                                'stop_mode': layered_result.stop_mode,
                                'exit_reason_detail': layered_result.reason,
                                'bucket_status': layered_result.bucket_status
                            },
                            risk_assessment={'risk_level': 'CONTROLLED', 'layered_exit': True},
                            potential_upside=0.0,
                            decision_timestamp=time.time(),
                            exit_score_result={'layered_system': True, 'layer': layered_result.layer_triggered.value}
                        )
                    else:
                        logger.info(f"⏳ [LAYERED EXIT] TP Spacing: {spacing_reason} - continuing to legacy scoring")
                
                # If HOLD was blocked but no action taken, log it for visibility
                elif layered_result.hold_blocked:
                    logger.warning(f"⚠️ [LAYERED EXIT] HOLD blocked for {token_name}: {'; '.join(layered_result.hold_block_reasons)}")
                    logger.warning(f"⚠️ No layer triggered action, continuing to legacy scoring with HOLD restrictions")
                    # Store hold_blocked in context so legacy scoring can respect it
                    context['layered_hold_blocked'] = True
                    context['layered_hold_block_reasons'] = layered_result.hold_block_reasons
                
            except Exception as e:
                logger.error(f"❌ Layered exit system error: {e} - falling back to legacy scoring")
            
            # 🌙 MOONSHOT DETECTION: Calculate moonshot confidence to identify 10x-100x potential
            # This influences exit strategy: High confidence = wider TP ladder + require stronger exit signals
            try:
                from moonshot_detector import moonshot_detector
                moonshot_result = moonshot_detector.calculate_moonshot_confidence(context, token_data)
                context['moonshot_confidence'] = moonshot_result['confidence']
                context['moonshot_classification'] = moonshot_result['classification']
                context['moonshot_signals'] = moonshot_result['signals']
                context['moonshot_reasoning'] = moonshot_result['reasoning']
                logger.info(f"🌙 Moonshot detection successful: {moonshot_result['classification']} ({moonshot_result['confidence']:.0%})")
            except Exception as e:
                # Fallback: If moonshot detection fails, continue with NORMAL classification
                logger.warning(f"⚠️ Moonshot detection failed: {e} - using NORMAL classification")
                context['moonshot_confidence'] = 0.0
                context['moonshot_classification'] = 'NORMAL'
                context['moonshot_signals'] = {}
                context['moonshot_reasoning'] = f'Detection failed: {e}'
            
            # 💾 SAVE MOONSHOT & VOLATILITY DATA TO DATABASE
            # Update position_contexts with real-time monitoring data for AI learning
            try:
                from models import app, db, PositionContext
                
                # Get individual moonshot signal scores from moonshot_signals dict
                moonshot_signals = context.get('moonshot_signals', {})
                
                # Build update dict with all monitoring data
                update_data = {
                    'moonshot_confidence': context.get('moonshot_confidence', 0.0),
                    'moonshot_classification': context.get('moonshot_classification', 'NORMAL'),
                    'moonshot_reasoning': context.get('moonshot_reasoning', ''),
                    'buyback_depth_score': moonshot_signals.get('buyback_depth', 0.0),
                    'volume_acceleration_score': moonshot_signals.get('volume_acceleration', 0.0),
                    'holder_accumulation_score': moonshot_signals.get('holder_accumulation', 0.0),
                    'social_velocity_score': moonshot_signals.get('social_velocity', 0.0),
                    'momentum_persistence_score': moonshot_signals.get('momentum_persistence', 0.0),
                    'volatility_regime': context.get('volatility_regime', 'NORMAL'),
                    'current_roi': context.get('current_roi', 0.0),
                    'max_roi_pct': getattr(tracking_state, 'all_time_high_roi', context.get('current_roi', 0.0)),
                    'dump_from_ath_pct': context.get('dump_from_ath_pct', 0.0),
                    'time_in_trade_minutes': context.get('time_in_trade_hours', 0.0) * 60  # Convert hours to minutes
                }
                
                with app.app_context():
                    # Find position_contexts row for this token
                    position_ctx = PositionContext.query.filter_by(
                        token_address=token_data.get('address'),
                        is_active=True
                    ).first()
                    
                    if position_ctx:
                        # Update all fields
                        for field, value in update_data.items():
                            setattr(position_ctx, field, value)
                        
                        db.session.commit()
                        logger.info(f"💾 Saved moonshot data for {token_data.get('symbol')}: {context.get('moonshot_classification')} ({context.get('moonshot_confidence', 0):.0%})")
                    else:
                        logger.warning(f"⚠️ No active position_contexts found for {token_data.get('symbol')} - skipping moonshot data save")
                        
            except Exception as e:
                logger.error(f"❌ Failed to save moonshot data to position_contexts: {e}")
                # Continue execution - don't fail exit decision if DB update fails
            
            # 🔄 BOOTSTRAP MODE: Disabled - Let Smart Exit AI handle all decisions
            # Bootstrap mode previously used fixed ROI thresholds (40%, 80%, 150%)
            # This was WRONG - it overrode the smart exit AI's dynamic chart-based decisions
            # Now: Smart Exit AI runs for ALL tokens regardless of historical data size
            
            # Analyze potential actions
            potential_actions = self._evaluate_potential_actions(context, tracking_state, token_data)
            
            # Select best action
            best_action = self._select_best_action(potential_actions, context)
            
            # Create DecisionEvidence if available from decision process
            decision_evidence = None
            if '_decision_evidence' in context:
                evidence_data = context['_decision_evidence']
                historical_profile = evidence_data.get('historical_profile')
                
                decision_evidence = DecisionEvidence(
                    market_state=self._classify_market_state(context),
                    dump_severity=evidence_data.get('dump_severity', 'unknown'),
                    expected_dump_pct=evidence_data.get('expected_dump_pct', 0),
                    recovery_potential=evidence_data.get('recovery_potential', 0.5),
                    historical_cohort_size=historical_profile.cohort_size if historical_profile else 0,
                    historical_recovery_rate=historical_profile.recovery_rate if historical_profile else 0.5,
                    historical_avg_drawdown=historical_profile.average_drawdown if historical_profile else 0,
                    historical_missed_upside=historical_profile.missed_upside_avg if historical_profile else 0,
                    primary_factors=list(evidence_data.get('dump_details', {}).get('factors', {}).keys()) if evidence_data.get('dump_details') else [],
                    confidence_breakdown={
                        'dump_prediction': evidence_data.get('dump_confidence', 0.5),
                        'historical_match': historical_profile.confidence if historical_profile else 0
                    }
                )
            
            # 🔥 FIX Dec 15, 2025: Add percent_to_exit to exit_score_result BEFORE creating ExitDecision
            # This ensures unified_sender.py can extract percent_to_exit from exit_score_result
            # for accurate partial exit tracking in token_performance table
            exit_score_result = context.get('exit_score_result', {})
            if exit_score_result is None:
                exit_score_result = {}
            exit_score_result['percent_to_exit'] = best_action['percent']
            context['exit_score_result'] = exit_score_result
            
            # Create decision
            decision = ExitDecision(
                action_type=best_action['type'],
                percent_to_exit=best_action['percent'],
                reasoning=best_action['reasoning'],
                pattern_analysis=pattern_analysis,  # Include for database persistence
                confidence=best_action['confidence'],
                technical_context=context,
                risk_assessment=best_action['risk_assessment'],
                potential_upside=best_action['upside_potential'],
                decision_timestamp=time.time(),
                decision_evidence=decision_evidence,  # NEW: Include full evidence trail
                exit_score_result=exit_score_result  # 🔥 FIX: Now includes percent_to_exit
            )
            
            # 🔥 Nov 27, 2025 - Pnut Fix: Partial exits are now blocked upstream in _evaluate_potential_actions
            # when ROI < 0. The AI only sees HOLD or FULL SELL as options when in the red.
            # No conversion needed here - AI's decision is already correct.
            
            # Log decision for learning - save to production database
            self._log_decision(decision, token_data, tracking_state, context)
            
            # Track exit outcome for continuous improvement (Improvement #6)
            if decision.action_type in ['partial', 'full']:
                exit_outcome_tracker.record_exit_decision(
                    decision_data={
                        'address': token_data.get('address', ''),
                        'symbol': token_data.get('symbol', 'UNKNOWN'),
                        'action_type': decision.action_type,
                        'percent_to_exit': decision.percent_to_exit
                    },
                    context=context,
                    tracking_state=tracking_state
                )
            
            # 🔥 CRITICAL LOGGING: Final exit decision before return (audit trail)
            logger.info(f"🎯 [FINAL EXIT DECISION] {token_data.get('name', 'Unknown')} → ACTION: {decision.action_type.upper()}, EXIT %: {decision.percent_to_exit:.0f}%, CONFIDENCE: {decision.confidence:.2f}")
            logger.info(f"💬 [EXIT REASONING] {decision.reasoning[:200]}...")
            
            return decision
            
        except Exception as e:
            logger.error(f"Error making exit decision: {e}")
            return self._create_hold_decision(f"Error in decision making: {e}", pattern_analysis)
    
    def _determine_ai_mode(self):
        """Determine AI mode based on historical pattern data count"""
        try:
            from models import app, db, ExitChartPatterns
            
            with app.app_context():
                # Count historical exit patterns in database
                self.historical_pattern_count = db.session.query(ExitChartPatterns).count()
                
                # Determine mode based on pattern count
                if self.historical_pattern_count < 10:
                    self.ai_mode = 'bootstrap'
                    logger.warning(f"🔄 [BOOTSTRAP MODE] Only {self.historical_pattern_count} historical exit patterns - using baseline ROI thresholds")
                elif self.historical_pattern_count < 50:
                    self.ai_mode = 'hybrid'
                    logger.info(f"🔀 [HYBRID MODE] {self.historical_pattern_count} historical exit patterns - combining AI (20%) + baseline (80%)")
                else:
                    self.ai_mode = 'full_ai'
                    logger.info(f"🤖 [FULL AI MODE] {self.historical_pattern_count} historical exit patterns - AI-driven with safety rails")
                
        except Exception as e:
            logger.error(f"❌ Error determining AI mode: {e}")
            # Fallback to bootstrap mode on error
            self.ai_mode = 'bootstrap'
            self.historical_pattern_count = 0
            logger.warning("⚠️ Falling back to BOOTSTRAP MODE due to error")
    
    def _get_bootstrap_exit_threshold(self, context: Dict[str, Any]) -> Optional[float]:
        """
        DEPRECATED: Bootstrap mode disabled - Smart Exit AI handles ALL exit decisions
        
        Previous behavior (WRONG):
        - Used fixed ROI thresholds (40%, 80%, 150%)
        - Overrode smart exit AI's dynamic chart-based decisions
        - Created fixed TP ladders that ignored market conditions
        
        Correct behavior (NOW):
        - Smart Exit AI analyzes charts in real-time using continuation/exhaustion framework
        - Takes profits when charts show bearish reversal (NOT at fixed ROI levels)
        - Uses multi-timeframe confirmation (5m, 1h, 4h) to prevent panic sells
        - Moonshot awareness reduces exit urgency (-30% for MOONSHOT, -15% for HIGH_POTENTIAL)
        
        This function always returns None to let Smart Exit AI handle everything.
        """
        # Always return None - let Smart Exit AI make all decisions based on chart analysis
        return None
    
    def _evaluate_potential_actions(self, context: Dict[str, Any], tracking_state, token_data: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        """Evaluate all potential actions"""
        actions = []
        current_roi = context.get('current_roi', 0)
        
        # Action 1: Hold (default)
        hold_score = self._score_hold_action(context, tracking_state)
        actions.append({
            'type': 'hold',
            'percent': 0,
            'score': hold_score,
            'reasoning': self._generate_hold_reasoning(context),
            'confidence': hold_score,
            'risk_assessment': {'risk_level': 'moderate'},
            'upside_potential': context.get('momentum_score', 0.5)
        })
        
        # Action 2: Partial exit (20-60%) - ONLY when in profit!
        # 🔥 Nov 27, 2025 - Pnut Fix: You can't "take profit" when there's no profit
        # If ROI < 0, don't even offer partial as an option - AI only sees HOLD or FULL SELL
        # This prevents AI confusion and ensures accurate learning data
        if current_roi >= 0:
            partial_score = self._score_partial_exit(context, tracking_state, token_data)
            percent = self._calculate_optimal_partial_percent(context)
            actions.append({
                'type': 'partial',
                'percent': percent,
                'score': partial_score,
                'reasoning': self._generate_partial_exit_reasoning(context, percent),
                'confidence': partial_score,
                'risk_assessment': self._assess_partial_exit_risk(context),
                'upside_potential': context.get('momentum_score', 0.5) * 0.7  # Reduced after partial
            })
        else:
            logger.debug(f"📉 Partial exit NOT offered: ROI is negative ({current_roi:.1f}%) - only HOLD or SELL available")
        
        # Action 3: Full exit
        # 🎯 DYNAMIC SCORING: Always consider full exit - let scoring decide based on exhaustion signals
        full_score = self._score_full_exit(context, tracking_state, token_data)
        actions.append({
            'type': 'full',
            'percent': 100,
            'score': full_score,
            'reasoning': self._generate_full_exit_reasoning(context),
            'confidence': full_score,
            'risk_assessment': {'risk_level': 'low'},
            'upside_potential': 0
        })
        
        return actions
    
    def _calculate_continuation_exhaustion_scores(self, context: Dict[str, Any], tracking_state) -> Tuple[float, float]:
        """
        🎯 Core AI Exit Framework: Continuation vs Exhaustion Scoring
        
        Returns (continuation_score, exhaustion_score) both 0-1
        - High continuation = bullish momentum, hold for bigger gains
        - High exhaustion = reversal signals, time to exit
        - Convergence = partial exit territory
        
        This replaces hardcoded ROI thresholds with dynamic condition-based scoring.
        """
        continuation_score = 0.0
        exhaustion_score = 0.0
        
        # === CONTINUATION FACTORS (Bullish signals to hold) ===
        
        # 1. Momentum strength
        momentum = context.get('momentum_score', 0.5)
        if momentum > 0.8:
            continuation_score += 0.25  # Very strong momentum
        elif momentum > 0.6:
            continuation_score += 0.15  # Good momentum
        elif momentum >= 0.4:  # 🪙 MEMECOIN FIX: Neutral momentum = still holding structure
            continuation_score += 0.10  # Baseline continuation (not breaking down)
        elif momentum < 0.3:
            exhaustion_score += 0.15  # Losing momentum
        
        # 2. Trend strength and direction
        trend_strength = context.get('trend_strength', 0.5)
        
        # 🔍 DEBUG LOGGING: Show actual values for production diagnosis
        logger.debug(f"   Momentum: {momentum:.2f}, Trend: {trend_strength:.2f}")
        if trend_strength > 0.7:
            continuation_score += 0.20  # Strong uptrend
        elif trend_strength >= 0.4:  # 🪙 MEMECOIN FIX: Neutral trend = consolidation, not breakdown
            continuation_score += 0.10  # Baseline continuation (structure intact)
        elif trend_strength < 0.3:
            exhaustion_score += 0.20  # Weak/downtrend
        
        # 3. ROI velocity (profit rate acceleration)
        # 🪙 MEMECOIN FIX: Only track POSITIVE velocity (accelerating gains)
        # Negative velocity (-10 to -50%/hr) is NORMAL memecoin volatility - don't penalize!
        roi_velocity_5min = context.get('roi_velocity_5min', 0)
        roi_velocity_15min = context.get('roi_velocity_15min', 0)
        if roi_velocity_5min and roi_velocity_15min:
            if roi_velocity_5min > 20 and roi_velocity_15min > 15:
                continuation_score += 0.25  # Accelerating gains
            # REMOVED: elif roi_velocity_5min < -10 penalty (normal memecoin volatility!)
        
        # 4. Volume profile
        volume_profile = context.get('volume_profile', 'stable')
        if volume_profile == 'increasing':
            continuation_score += 0.10
        elif volume_profile == 'decreasing':
            exhaustion_score += 0.10
        
        # 5. Liquidity health
        liquidity_health = context.get('liquidity_health', 'moderate')
        if liquidity_health == 'strong':
            continuation_score += 0.10
        elif liquidity_health == 'weak':
            exhaustion_score += 0.15
        
        # === EXHAUSTION FACTORS (Bearish signals to exit) ===
        
        # 6. Reversal signals
        reversal_signals = context.get('reversal_signals', {})
        bearish_signals = reversal_signals.get('bearish_signals', 0)
        if bearish_signals >= 3:
            exhaustion_score += 0.30  # Strong reversal pattern
        elif bearish_signals >= 2:
            exhaustion_score += 0.15
        
        # 7. Multi-timeframe reversal
        multi_tf_reversal = context.get('multi_timeframe_reversal', False)
        if multi_tf_reversal:
            exhaustion_score += 0.20  # Reversal across multiple timeframes
        
        # 8. Drawdown from peak
        drawdown = abs(context.get('drawdown_from_peak', 0))
        if drawdown > 25:
            exhaustion_score += 0.25  # Significant dump from peak
        elif drawdown > 15:
            exhaustion_score += 0.15
        
        # 9. ATH dump detection
        is_dumping_from_ath = context.get('is_dumping_from_ath', False)
        dump_from_ath = context.get('dump_from_ath_pct', 0)
        if is_dumping_from_ath and dump_from_ath > 20:
            exhaustion_score += 0.20
        
        # 10. Resistance proximity
        resistance_proximity = context.get('resistance_proximity', 'far')
        if resistance_proximity == 'at_resistance':
            exhaustion_score += 0.15  # Hitting resistance
        
        # Normalize scores to 0-1 range
        continuation_score = min(1.0, continuation_score)
        exhaustion_score = min(1.0, exhaustion_score)
        
        logger.info(f"📊 AI Scores - Continuation: {continuation_score:.2f}, Exhaustion: {exhaustion_score:.2f}")
        
        # 🪙 MEMECOIN DECISION CONTEXT
        if continuation_score > exhaustion_score:
            logger.info(f"   ✅ Bullish momentum intact (continuation dominates)")
        else:
            logger.warning(f"   ⚠️ Technical breakdown detected (exhaustion dominates)")
        
        return (continuation_score, exhaustion_score)
    
    def _apply_multi_timeframe_confirmation(self, context: Dict[str, Any]) -> float:
        """
        🎯 MULTI-TIMEFRAME CONFIRMATION LOGIC
        
        Prevents panic sells when only short-term (5m) is bearish but higher timeframes (1h, 4h) are still bullish.
        This is THE critical fix for preventing early exits like KB token (-8% on seconds chart).
        
        Logic:
        - If 5m is down but 1h/4h are flat/up → STRONG BOOST (temporary dip in uptrend)
        - If 5m/1h down but 4h is up → MODERATE BOOST (correction in longer uptrend)
        - If all timeframes down → NO BOOST (genuine reversal, allow exit)
        
        Returns:
            float: 0.0 to 1.0 boost to add to hold score
        """
        try:
            price_history = context.get('price_history', [])
            if not price_history:
                return 0.0
            
            # Extract timeframe data
            tf_signals = {}
            for tf_data in price_history:
                tf = tf_data.get('timeframe', '')
                change_pct = tf_data.get('change_pct', 0)
                
                if tf in ['m5', 'h1', 'h4']:
                    # Classify as bullish (+2%), bearish (-2%), or neutral
                    if change_pct > 2:
                        tf_signals[tf] = 'BULLISH'
                    elif change_pct < -2:
                        tf_signals[tf] = 'BEARISH'
                    else:
                        tf_signals[tf] = 'NEUTRAL'
            
            # Get each timeframe signal
            m5_signal = tf_signals.get('m5', 'UNKNOWN')
            h1_signal = tf_signals.get('h1', 'UNKNOWN')
            h4_signal = tf_signals.get('h4', 'UNKNOWN')
            
            # Calculate boost based on timeframe alignment
            boost = 0.0
            
            # SCENARIO 1: 5m bearish but 1h/4h bullish/neutral (temporary dip in uptrend)
            if m5_signal == 'BEARISH' and h1_signal in ['BULLISH', 'NEUTRAL'] and h4_signal in ['BULLISH', 'NEUTRAL']:
                boost = 0.6  # STRONG BOOST - don't panic sell on temporary dip!
                logger.info(f"   🎯 MTF Scenario 1: 5m down but 1h/4h holding → Temporary dip in uptrend")
                logger.info(f"      5m: {m5_signal}, 1h: {h1_signal}, 4h: {h4_signal}")
            
            # SCENARIO 2: 5m/1h bearish but 4h still bullish/neutral (correction in longer uptrend)
            elif m5_signal == 'BEARISH' and h1_signal == 'BEARISH' and h4_signal in ['BULLISH', 'NEUTRAL']:
                boost = 0.4  # MODERATE BOOST - correction in longer uptrend
                logger.info(f"   🎯 MTF Scenario 2: 5m/1h down but 4h holding → Correction in uptrend")
                logger.info(f"      5m: {m5_signal}, 1h: {h1_signal}, 4h: {h4_signal}")
            
            # SCENARIO 3: All bullish (strong continuation)
            elif m5_signal in ['BULLISH', 'NEUTRAL'] and h1_signal in ['BULLISH', 'NEUTRAL'] and h4_signal in ['BULLISH', 'NEUTRAL']:
                boost = 0.3  # BASELINE BOOST - all timeframes agree, hold strong
                logger.info(f"   🎯 MTF Scenario 3: All timeframes bullish/neutral → Strong hold")
                logger.info(f"      5m: {m5_signal}, 1h: {h1_signal}, 4h: {h4_signal}")
            
            # SCENARIO 4: All bearish (genuine reversal - NO BOOST)
            elif m5_signal == 'BEARISH' and h1_signal == 'BEARISH' and h4_signal == 'BEARISH':
                boost = 0.0  # NO BOOST - all timeframes confirm reversal, allow exit
                logger.warning(f"   ⚠️ MTF Scenario 4: All timeframes bearish → Genuine reversal confirmed")
                logger.warning(f"      5m: {m5_signal}, 1h: {h1_signal}, 4h: {h4_signal}")
            
            # SCENARIO 5: Mixed signals (use caution)
            else:
                boost = 0.1  # MINIMAL BOOST - unclear picture
                logger.debug(f"   🤔 MTF Scenario 5: Mixed signals → Slight hold bias")
                logger.debug(f"      5m: {m5_signal}, 1h: {h1_signal}, 4h: {h4_signal}")
            
            return boost
            
        except Exception as e:
            logger.error(f"Error in multi-timeframe confirmation: {e}")
            return 0.0
    
    def _score_hold_action(self, context: Dict[str, Any], tracking_state) -> float:
        """Score the hold action using Continuation vs Exhaustion framework + Smart Chart Analysis"""
        # Get core AI scores
        continuation_score, exhaustion_score = self._calculate_continuation_exhaustion_scores(context, tracking_state)
        
        # HOLD score = high when continuation dominates
        score = continuation_score - (exhaustion_score * 0.7)  # Exhaustion reduces hold score
        
        current_roi = context.get('current_roi', 0)
        time_in_trade_hours = context.get('time_in_trade_hours', 0)
        
        # 🎯 MULTI-TIMEFRAME CONFIRMATION: Prevent panic sells when only short-term is bearish
        # This is THE KEY FIX for preventing early exits like KB token (-8% on seconds chart)
        mtf_boost = self._apply_multi_timeframe_confirmation(context)
        if mtf_boost > 0:
            score += mtf_boost
            logger.info(f"🎯 MULTI-TIMEFRAME HOLD BOOST: +{mtf_boost:.2f} (higher timeframes still bullish - don't panic sell!)")
        
        # Store exit_score_result for database persistence
        exit_score_result = None
        
        # 🎯 SMART CHART ANALYSIS: Enhance scoring with technical analysis (support/resistance, trends)
        # This addresses the PEENK issue: bot exited at -2.3%, but chart showed support + uptrend → now up 17%!
        try:
            token_address = context.get('token_address', '')
            current_price = context.get('current_price', 0)
            
            if token_address and current_price > 0:
                # Get token data for exit score composer
                token_data = {
                    'address': token_address,
                    'market_cap': context.get('market_cap', 0),
                    'liquidity': context.get('liquidity', 0),
                    'volume_24h': context.get('volume_24h', 0),
                    'social_score': context.get('social_momentum', 0)
                }
                
                # Calculate smart exit score with chart analysis
                exit_score_result = exit_score_composer.calculate_exit_score(
                    token_address, current_price, token_data, tracking_state, context
                )
                
                # Store in context for later retrieval
                context['exit_score_result'] = exit_score_result
                
                # Extract chart-aware insights
                chart_action = exit_score_result.get('action', 'RIDE_VOLATILITY')
                exit_score_value = exit_score_result.get('exit_score', 0.0)
                hold_boost_applied = exit_score_result.get('hold_boost_applied', False)
                tech_scores = exit_score_result.get('technical_scores', {})
                
                # Phase 1 Redesign (Nov 20): LEARNED hold boost caps from 368 exit performance
                # REMOVED: Fixed 50%/25% ROI breakpoints
                # NOW: Data-driven caps based on optimal exit points learned from historical data
                if hold_boost_applied:
                    roi_pct = context.get('current_roi', 0)
                    tp_count = context.get('tp_signals_sent', 0)
                    time_in_position_minutes = context.get('time_in_position_minutes', 0)
                    
                    # Get learned ROI targets to determine boost caps
                    try:
                        from adaptive_thresholds import adaptive_thresholds
                        roi_targets = adaptive_thresholds.get_roi_targets()
                        
                        # Learned breakpoints (not fixed 50%/25%)
                        high_roi_threshold = roi_targets.get('tp1_roi', 80.0)  # Learned TP1 level
                        low_roi_threshold = roi_targets.get('tp3_roi', 25.0)   # Learned TP3 level
                        
                        # Cap boost based on learned optimal exit points
                        if roi_pct >= high_roi_threshold:
                            # At learned high ROI level → Should exit, minimal boost
                            chart_boost = 0.15  # Absolute cap - NO time decay applied
                            logger.info(f"📊 HOLD BOOST CAPPED (LEARNED): +{chart_boost:.2f} (ROI={roi_pct:.1f}% ≥ {high_roi_threshold:.1f}% learned threshold)")
                            
                        # Full boost when below learned low threshold AND no TPs fired
                        elif roi_pct < low_roi_threshold and tp_count == 0:
                            original_boost = 0.8  # Full boost for early positions
                            
                            # Apply time decay
                            decayed_boost, decay_factor, decay_reasoning = hold_time_decay.apply_decay_to_boost(
                                original_boost,
                                time_in_position_minutes,
                                tp_count,
                                roi_pct
                            )
                            
                            chart_boost = decayed_boost
                            logger.info(f"📊 CHART-AWARE HOLD BOOST: +{original_boost:.2f} → +{chart_boost:.2f} after decay (ROI={roi_pct:.1f}% < {low_roi_threshold:.1f}% learned threshold)")
                            logger.info(f"   Support: {tech_scores.get('nearest_support')}, Trend: {tech_scores.get('trend_structure')}")
                            
                            if decay_factor < 1.0:
                                logger.info(f"   ⏰ Time decay: {decay_factor:.0%} (age={time_in_position_minutes:.0f}m) - {decay_reasoning}")
                            
                        # Moderate boost for mid-range (between learned thresholds) or after TPs
                        else:
                            original_boost = 0.4
                            
                            # Apply time decay
                            decayed_boost, decay_factor, decay_reasoning = hold_time_decay.apply_decay_to_boost(
                                original_boost,
                                time_in_position_minutes,
                                tp_count,
                                roi_pct
                            )
                            
                            chart_boost = decayed_boost
                            logger.info(f"📊 HOLD BOOST REDUCED: +{original_boost:.2f} → +{chart_boost:.2f} after decay (ROI={roi_pct:.1f}%, TPs={tp_count})")
                            
                            if decay_factor < 1.0:
                                logger.info(f"   ⏰ Time decay: {decay_factor:.0%} (age={time_in_position_minutes:.0f}m) - {decay_reasoning}")
                    
                    except Exception as e:
                        logger.error(f"❌ Failed to get learned ROI caps: {e} - using default 0.15 boost")
                        chart_boost = 0.15
                    
                    score += chart_boost
                
                # Enhance score based on exit score composer's analysis
                # High exit score (bullish) = boost hold, low exit score (bearish) = reduce hold
                elif chart_action == 'STRONG_HOLD':
                    score += 0.4
                    logger.info(f"📊 Chart Analysis: STRONG_HOLD signal (+0.4 to hold score)")
                elif chart_action == 'RIDE_VOLATILITY':
                    # Normal memecoin volatility - don't panic exit
                    score += 0.2
                    logger.debug(f"📊 Chart Analysis: Normal volatility - ride it out (+0.2)")
                elif chart_action == 'SELL_ALL':
                    # Chart shows genuine dump - reduce hold score
                    score -= 0.6
                    logger.warning(f"📊 Chart Analysis: SELL_ALL signal (-0.6 to hold score)")
                
                # Log comprehensive exit score breakdown for debugging
                logger.info(f"   Exit Score: {exit_score_value:.2f}, Action: {chart_action}, Confidence: {exit_score_result.get('confidence', 0):.2f}")
                
        except Exception as e:
            logger.warning(f"Smart chart analysis failed: {e}, continuing with base scoring")
        
        # 🪙 MEMECOIN HOLD STRATEGY: Trust continuation/exhaustion + technical analysis
        # Research: Degens hold through -20% to -50% dips for 100x gains
        # Only exit when: Exhaustion > Continuation AND technical breakdown confirmed
        
        # Get continuation vs exhaustion from earlier calculation
        continuation_score_value = continuation_score if 'continuation_score' in locals() else 0.5
        
        # 📊 TECHNICAL BREAKDOWN CHECK: Only boost hold if uptrend intact
        # This prevents holding through genuine breakdowns while allowing normal volatility
        if continuation_score_value > exhaustion_score:  # Uptrend with normal dip
            # Continuation dominates = bullish structure intact despite price dip
            momentum_boost = (continuation_score_value - exhaustion_score) * 0.5
            score += momentum_boost
            logger.info(f"📈 BULLISH STRUCTURE INTACT: Continuation {continuation_score_value:.2f} > Exhaustion {exhaustion_score:.2f} (+{momentum_boost:.2f} hold boost)")
        else:
            # Exhaustion dominates = technical breakdown, reduce hold bias
            breakdown_penalty = (exhaustion_score - continuation_score_value) * 0.3
            score -= breakdown_penalty
            logger.warning(f"📉 TECHNICAL BREAKDOWN: Exhaustion {exhaustion_score:.2f} > Continuation {continuation_score_value:.2f} (-{breakdown_penalty:.2f} hold penalty)")
        
        # 🪙 MEMECOIN NORMAL VOLATILITY BOOST: -5% to -50% is expected volatility, not a rug
        # Research: 30-50% intraday swings are common, -20% to -50% dips often precede +100-500% pumps
        # ⚠️ CRITICAL GUARD: Only apply boost if bullish structure intact (continuation > exhaustion)
        # If exhaustion dominates, this is a real breakdown - don't override with volatility boost!
        dump_from_ath_pct = context.get('dump_from_ath_pct', 0)
        
        # Only boost if continuation >= exhaustion (technical structure still bullish)
        if continuation_score_value >= exhaustion_score:
            if -5 >= current_roi >= -25 and dump_from_ath_pct <= 25:
                # We're down 5-25% but bullish structure intact = NORMAL VOLATILITY DIP
                volatility_boost = 0.50  # Strong boost to hold through normal dips
                score += volatility_boost
                logger.info(f"🪙 MEMECOIN VOLATILITY BOOST: +{volatility_boost:.2f} (ROI: {current_roi:.1f}%, ATH dip: {dump_from_ath_pct:.1f}% - normal dip with bullish structure)")
            elif -25 >= current_roi >= -50 and dump_from_ath_pct <= 40:
                # Deep dip but bullish structure intact = still normal memecoin volatility
                deep_dip_boost = 0.30
                score += deep_dip_boost
                logger.info(f"🪙 DEEP DIP TOLERANCE: +{deep_dip_boost:.2f} (ROI: {current_roi:.1f}%, ATH dip: {dump_from_ath_pct:.1f}% - steep dip but structure holds)")
        else:
            # Exhaustion dominates = technical breakdown, DO NOT apply volatility boost
            logger.warning(f"⚠️ TECHNICAL BREAKDOWN: Exhaustion {exhaustion_score:.2f} > Continuation {continuation_score_value:.2f} - volatility boost blocked, allowing exit")
        
        # Learn from similar historical patterns
        similar_holds = self._find_similar_hold_patterns(context)
        if similar_holds:
            historical_success_rate = similar_holds.get('success_rate', 0.5)
            score = score * 0.5 + historical_success_rate * 0.5  # Blend with historical data
        
        # Positive factors for holding
        momentum = context.get('momentum_score', 0.5)
        trend_strength = context.get('trend_strength', 0.5)
        
        score += momentum * 0.3
        score += trend_strength * 0.2
        
        # 🪙 MEMECOIN VELOCITY HANDLING
        # Only boost hold on POSITIVE velocity (gains accelerating)
        # DO NOT penalize negative velocity - it's normal memecoin volatility!
        roi_velocity_5min = context.get('roi_velocity_5min')
        
        if roi_velocity_5min is not None:
            # Positive velocity = ROI increasing, favor holding
            if roi_velocity_5min > 10:  # >10% per hour growth
                score += 0.25
            elif roi_velocity_5min > 0:
                score += 0.1
            # REMOVED: Negative velocity penalties (normal memecoin behavior!)
        
        # REMOVED: roi_acceleration penalties (also causes panic exits on normal volatility)
        
        # Negative factors from chart analysis
        reversal_risk = context.get('reversal_signals', {}).get('reversal_risk', 'low')
        if reversal_risk == 'high':
            score -= 0.4
        elif reversal_risk == 'moderate':
            score -= 0.2
            
        # Resistance proximity from chart patterns
        resistance = context.get('resistance_proximity', 'clear')
        if resistance == 'major_resistance':
            score -= 0.3
        elif resistance == 'significant_resistance':
            score -= 0.1
        
        # 🆕 Dec 28, 2025: SMART TECHNICAL ANALYSIS INTEGRATION
        # Integrate accumulation zone, RSI divergence, and volume trend analysis
        # These prevent premature exits (Blue Whale/Duve) and catch tops (Daycare Owners)
        try:
            token_address = context.get('token_address', '')
            current_price = context.get('current_price', 0)
            support_level = context.get('support_level', 0)
            resistance_level = context.get('resistance_level', 0)
            price_history = context.get('price_history', [])
            volume_history = context.get('volume_history', [])
            
            if token_address and current_price > 0:
                # Import detection functions (these are synchronous and don't use async sessions)
                from chart_analyzer import ChartAnalyzer
                analyzer = ChartAnalyzer()  # Session is lazy-loaded, not created in __init__
                
                # === ACCUMULATION ZONE DETECTION ===
                # Boost hold score when in accumulation pattern (higher lows between S/R)
                if support_level > 0 and resistance_level > 0 and price_history:
                    accumulation_result = analyzer.detect_accumulation_zone(
                        prices=price_history,
                        current_price=current_price,
                        support_level=support_level,
                        resistance_level=resistance_level
                    )
                    
                    context['accumulation_analysis'] = accumulation_result
                    
                    if accumulation_result.get('is_accumulating'):
                        # In accumulation zone - STRONG HOLD signal
                        accum_confidence = accumulation_result.get('confidence', 0)
                        accum_boost = 0.35 * accum_confidence  # Up to +0.35 boost
                        score += accum_boost
                        
                        trend_type = accumulation_result.get('trend_within_range', 'consolidation')
                        logger.info(f"📈 ACCUMULATION ZONE HOLD BOOST: +{accum_boost:.2f}")
                        logger.info(f"   Pattern: {trend_type}, Higher lows: {accumulation_result.get('higher_lows_count', 0)}")
                        logger.info(f"   Confidence: {accum_confidence:.0%}, Range: {accumulation_result.get('range_width_pct', 0):.1f}%")
                        
                        if accumulation_result.get('breakout_imminent'):
                            logger.info(f"   ⚡ BREAKOUT IMMINENT: Price near resistance after accumulation - HOLD for breakout!")
                            score += 0.15  # Extra boost for potential breakout
                
                # === RSI DIVERGENCE DETECTION ===
                # Bearish divergence = reduce hold (momentum weakening despite price increase)
                # Bullish divergence = boost hold (selling pressure weakening)
                if price_history and len(price_history) >= 14:
                    rsi_result = analyzer.detect_rsi_divergence(prices=price_history)
                    context['rsi_divergence'] = rsi_result
                    
                    if rsi_result.get('has_bearish_divergence'):
                        # BEARISH DIVERGENCE: Price up but momentum fading - prepare for exit
                        strength = rsi_result.get('divergence_strength', 'weak')
                        if strength == 'strong':
                            score -= 0.40
                            logger.warning(f"⚠️ STRONG BEARISH RSI DIVERGENCE: -{0.40:.2f} hold penalty")
                        elif strength == 'moderate':
                            score -= 0.25
                            logger.warning(f"⚠️ MODERATE BEARISH RSI DIVERGENCE: -{0.25:.2f} hold penalty")
                        else:
                            score -= 0.10
                            logger.warning(f"⚠️ WEAK BEARISH RSI DIVERGENCE: -{0.10:.2f} hold penalty")
                        logger.warning(f"   Momentum fading despite price increase - consider partial exit")
                        
                    elif rsi_result.get('has_bullish_divergence'):
                        # BULLISH DIVERGENCE: Selling pressure weakening - hold for reversal
                        strength = rsi_result.get('divergence_strength', 'weak')
                        if strength == 'strong':
                            score += 0.30
                            logger.info(f"📈 STRONG BULLISH RSI DIVERGENCE: +{0.30:.2f} hold boost")
                        elif strength == 'moderate':
                            score += 0.20
                            logger.info(f"📈 MODERATE BULLISH RSI DIVERGENCE: +{0.20:.2f} hold boost")
                        else:
                            score += 0.10
                            logger.info(f"📈 WEAK BULLISH RSI DIVERGENCE: +{0.10:.2f} hold boost")
                        logger.info(f"   Selling pressure weakening - hold for potential reversal")
                
                # === VOLUME TREND ANALYSIS ===
                # Distribution warning: Price up + volume down = weak trend, exit
                # Healthy rally: Price up + volume up = strong trend, hold
                if volume_history and price_history and len(volume_history) >= 5:
                    volume_result = analyzer.analyze_volume_trend(
                        volumes=volume_history,
                        prices=price_history
                    )
                    context['volume_analysis'] = volume_result
                    
                    if volume_result.get('distribution_warning'):
                        # DISTRIBUTION: Price rising but volume falling = sellers exiting
                        score -= 0.30
                        logger.warning(f"⚠️ DISTRIBUTION WARNING: -{0.30:.2f} hold penalty")
                        logger.warning(f"   Price rising but volume declining ({volume_result.get('volume_change_pct', 0):.1f}%) - weak trend")
                        
                    elif volume_result.get('accumulation_signal'):
                        # HEALTHY RALLY: Price and volume both rising
                        score += 0.20
                        logger.info(f"📈 HEALTHY RALLY: +{0.20:.2f} hold boost")
                        logger.info(f"   Price and volume both rising - strong trend confirmation")
                
                # === SMART TP AT RESISTANCE WITH CONFLUENCE ===
                # Only suggest exit at resistance if combined with bearish signals
                distance_to_resistance = context.get('distance_to_resistance_pct', 100)
                at_resistance = distance_to_resistance < 5  # Within 5% of resistance
                
                if at_resistance:
                    confluence_signals = 0
                    confluence_reasons = []
                    
                    # Check for confluence of bearish signals
                    if context.get('rsi_divergence', {}).get('has_bearish_divergence'):
                        confluence_signals += 1
                        confluence_reasons.append('RSI divergence')
                    
                    if context.get('volume_analysis', {}).get('distribution_warning'):
                        confluence_signals += 1
                        confluence_reasons.append('declining volume')
                    
                    # Check RSI overbought (>70)
                    current_rsi = context.get('rsi', 50)
                    if current_rsi > 70:
                        confluence_signals += 1
                        confluence_reasons.append(f'RSI overbought ({current_rsi:.0f})')
                    
                    # 🆕 WYCKOFF UPTHRUST DETECTION
                    # False breakout above resistance that quickly reverses = distribution top
                    ath_roi = context.get('ath_roi', 0)
                    dump_from_ath = context.get('dump_from_ath_pct', 0)
                    if ath_roi > 50 and dump_from_ath > 10:
                        # Had significant gains, now dumping from ATH = potential upthrust
                        confluence_signals += 1
                        confluence_reasons.append(f'Wyckoff upthrust (ATH {ath_roi:.0f}%, now -{dump_from_ath:.0f}%)')
                    
                    # 🆕 PATTERN COMPLETION DETECTION
                    # Double top, head & shoulders, rising wedge = bearish reversal patterns
                    try:
                        from technical_pattern_analyzer import TechnicalPatternAnalyzer
                        pattern_analyzer = TechnicalPatternAnalyzer()
                        
                        if price_history and len(price_history) >= 10:
                            # Convert price_history to expected format if needed
                            if isinstance(price_history[0], (int, float)):
                                price_data = [{'price': p} for p in price_history]
                            else:
                                price_data = price_history
                            
                            pattern_result = pattern_analyzer._detect_chart_patterns(price_data)
                            patterns = pattern_result.get('patterns', [])
                            
                            for pattern in patterns:
                                pattern_type = pattern.get('pattern', '')
                                confidence = pattern.get('confidence', 0)
                                signal = pattern.get('signal', '')
                                
                                # Strong bearish patterns with high confidence count as exit signals
                                if signal == 'bearish' and confidence >= 0.6:
                                    if pattern_type in ['double_top', 'head_and_shoulders', 'descending_triangle', 'rising_wedge']:
                                        confluence_signals += 1
                                        confluence_reasons.append(f'{pattern_type.replace("_", " ")} ({confidence:.0%} conf)')
                                        logger.warning(f"⚠️ BEARISH PATTERN: {pattern_type} detected ({confidence:.0%} confidence)")
                                        break  # Only count one pattern
                    except Exception as e:
                        logger.debug(f"Pattern detection failed: {e}")
                    
                    # Apply confluence-based exit pressure
                    if confluence_signals >= 3:
                        # STRONG CONFLUENCE: Multiple bearish signals at resistance = reduce hold significantly
                        score -= 0.50
                        logger.warning(f"🎯 STRONG EXIT CONFLUENCE AT RESISTANCE: -{0.50:.2f} hold penalty")
                        logger.warning(f"   {confluence_signals} signals: {', '.join(confluence_reasons)}")
                        logger.warning(f"   Consider partial profit-taking at resistance!")
                    elif confluence_signals >= 2:
                        score -= 0.30
                        logger.warning(f"⚠️ MODERATE EXIT CONFLUENCE AT RESISTANCE: -{0.30:.2f}")
                        logger.warning(f"   {confluence_signals} signals: {', '.join(confluence_reasons)}")
                    elif confluence_signals >= 1:
                        score -= 0.15
                        logger.info(f"📊 WEAK EXIT CONFLUENCE AT RESISTANCE: -{0.15:.2f}")
                        logger.info(f"   {confluence_signals} signals: {', '.join(confluence_reasons)}")
                    else:
                        # At resistance but no bearish confluence - hold for potential breakout
                        logger.info(f"📈 AT RESISTANCE BUT NO BEARISH CONFLUENCE - holding for potential breakout")
                
        except Exception as e:
            logger.warning(f"Smart technical analysis integration failed: {e}")
        
        # 🛡️ CRITICAL FIX: EARLY TRADE HOLD PROTECTION - Clamp minimum hold score for new trades
        # Root cause: Hold score decayed to ~0.05 in 6 minutes on negative ROI → panic sells
        # Solution: Enforce minimum hold score of 0.50 for first 15 minutes when ROI > -10%
        # This prevents small dips from triggering exits in new positions
        time_in_trade_hours = context.get('time_in_trade_hours', 0)
        time_in_trade_minutes = time_in_trade_hours * 60
        current_roi = context.get('current_roi', 0)
        
        EARLY_TRADE_PROTECTION_MINUTES = 15.0
        EARLY_TRADE_MIN_HOLD_SCORE = 0.50
        MAX_LOSS_FOR_EARLY_PROTECTION = -10.0  # Only protect if not deeply red
        
        if time_in_trade_minutes < EARLY_TRADE_PROTECTION_MINUTES and current_roi > MAX_LOSS_FOR_EARLY_PROTECTION:
            if score < EARLY_TRADE_MIN_HOLD_SCORE:
                logger.info(f"🛡️ EARLY TRADE HOLD BOOST: Clamping hold score {score:.2f} → {EARLY_TRADE_MIN_HOLD_SCORE:.2f} "
                           f"(time={time_in_trade_minutes:.0f}m < {EARLY_TRADE_PROTECTION_MINUTES}m, ROI={current_roi:.1f}% > {MAX_LOSS_FOR_EARLY_PROTECTION}%)")
                logger.info(f"   → Small dips are normal in early trades. Give position time to develop.")
                score = EARLY_TRADE_MIN_HOLD_SCORE
        
        return max(0, min(1, score))
    
    def _check_peak_profit_protection(
        self,
        max_roi: float,
        current_roi: float,
        time_in_trade_hours: float,
        token_name: str,
        pattern_analysis: Optional[Dict[str, Any]] = None
    ) -> Optional[ExitDecision]:
        """
        🔥 PHASE 1: PEAK PROFIT PROTECTION (Jan 3, 2026)
        
        Expert diagnosis: System allows 668% → 3.6% drawdown without forced TP.
        This layer tracks peak ROI and forces partial exits when too much profit is being lost.
        
        Key insight: The system "forgets" it was ever at +668% and treats +3.6% as neutral.
        This function adds MEMORY to protect gains before they're completely lost.
        
        Thresholds (tunable):
        - max_roi >= 200% AND lost 30%+ of peak → Force 75% TP
        - max_roi >= 100% AND lost 40%+ of peak → Force 50% TP
        - max_roi >= 50% AND lost 50%+ of peak → Force 25% TP
        
        Returns:
            ExitDecision if protection triggered, None otherwise
        """
        if max_roi <= 0:
            return None
        
        # 🔥 SAFEGUARD (Jan 3, 2026): Only protect REMAINING PROFITS
        # If current_roi is negative, we've lost ALL profits - no protection needed
        # (regular exit logic will handle negative ROI exits)
        if current_roi < 0:
            logger.info(f"🛡️ PEAK PROTECTION [{token_name}]: Skipped - current ROI {current_roi:.1f}% is negative (no profits to protect)")
            return None
        
        profit_lost = max_roi - current_roi
        profit_lost_pct = (profit_lost / max_roi * 100) if max_roi > 0 else 0
        
        time_in_trade_minutes = time_in_trade_hours * 60
        
        logger.info(f"🛡️ PEAK PROTECTION CHECK [{token_name}]: max_roi={max_roi:.1f}%, current={current_roi:.1f}%, lost={profit_lost:.1f}% ({profit_lost_pct:.0f}% of peak)")
        
        if max_roi >= 200 and profit_lost_pct >= 30:
            logger.warning(f"🚨 PEAK PROTECTION TRIGGERED [{token_name}]: Lost {profit_lost_pct:.0f}% of {max_roi:.0f}% peak!")
            logger.warning(f"🚨 ACTION: Force 75% TP to protect remaining gains")
            
            # 🔥 EXPERT SUGGESTION #3: Structured TP Decision Logging
            self._log_tp_decision(
                token_name=token_name,
                current_roi=current_roi,
                max_roi=max_roi,
                confluence_score=0,  # N/A for peak protection
                signals_active=['PEAK_PROTECTION_TIER1'],
                hold_penalty=0,
                final_action='PARTIAL_75',
                trigger_reason=f'Lost {profit_lost_pct:.0f}% of {max_roi:.0f}% peak gains'
            )
            
            return ExitDecision(
                action_type='partial',
                percent_to_exit=75.0,
                reasoning=f"🛡️ PEAK PROFIT PROTECTION: Was +{max_roi:.0f}% ROI, now +{current_roi:.0f}%. Lost {profit_lost:.0f}% ({profit_lost_pct:.0f}% of peak gains). Forcing 75% exit to protect capital.",
                pattern_analysis=pattern_analysis,
                confidence=0.95,
                technical_context={
                    'peak_protection_triggered': True,
                    'max_roi': max_roi,
                    'current_roi': current_roi,
                    'profit_lost': profit_lost,
                    'profit_lost_pct': profit_lost_pct,
                    'protection_tier': 'TIER_1_200PCT'
                },
                risk_assessment={'risk_level': 'HIGH', 'protection_triggered': True},
                potential_upside=current_roi * 0.25,
                decision_timestamp=time.time(),
                exit_score_result=None
            )
        
        if max_roi >= 100 and profit_lost_pct >= 40:
            logger.warning(f"⚠️ PEAK PROTECTION TRIGGERED [{token_name}]: Lost {profit_lost_pct:.0f}% of {max_roi:.0f}% peak!")
            logger.warning(f"⚠️ ACTION: Force 50% TP to protect remaining gains")
            
            self._log_tp_decision(
                token_name=token_name,
                current_roi=current_roi,
                max_roi=max_roi,
                confluence_score=0,
                signals_active=['PEAK_PROTECTION_TIER2'],
                hold_penalty=0,
                final_action='PARTIAL_50',
                trigger_reason=f'Lost {profit_lost_pct:.0f}% of {max_roi:.0f}% peak gains'
            )
            
            return ExitDecision(
                action_type='partial',
                percent_to_exit=50.0,
                reasoning=f"🛡️ PEAK PROFIT PROTECTION: Was +{max_roi:.0f}% ROI, now +{current_roi:.0f}%. Lost {profit_lost:.0f}% ({profit_lost_pct:.0f}% of peak gains). Forcing 50% exit to protect capital.",
                pattern_analysis=pattern_analysis,
                confidence=0.90,
                technical_context={
                    'peak_protection_triggered': True,
                    'max_roi': max_roi,
                    'current_roi': current_roi,
                    'profit_lost': profit_lost,
                    'profit_lost_pct': profit_lost_pct,
                    'protection_tier': 'TIER_2_100PCT'
                },
                risk_assessment={'risk_level': 'MEDIUM-HIGH', 'protection_triggered': True},
                potential_upside=current_roi * 0.50,
                decision_timestamp=time.time(),
                exit_score_result=None
            )
        
        if max_roi >= 50 and profit_lost_pct >= 50:
            logger.warning(f"⚠️ PEAK PROTECTION TRIGGERED [{token_name}]: Lost {profit_lost_pct:.0f}% of {max_roi:.0f}% peak!")
            logger.warning(f"⚠️ ACTION: Force 25% TP to protect remaining gains")
            
            self._log_tp_decision(
                token_name=token_name,
                current_roi=current_roi,
                max_roi=max_roi,
                confluence_score=0,
                signals_active=['PEAK_PROTECTION_TIER3'],
                hold_penalty=0,
                final_action='PARTIAL_25',
                trigger_reason=f'Lost {profit_lost_pct:.0f}% of {max_roi:.0f}% peak gains'
            )
            
            return ExitDecision(
                action_type='partial',
                percent_to_exit=25.0,
                reasoning=f"🛡️ PEAK PROFIT PROTECTION: Was +{max_roi:.0f}% ROI, now +{current_roi:.0f}%. Lost {profit_lost:.0f}% ({profit_lost_pct:.0f}% of peak gains). Forcing 25% exit to protect capital.",
                pattern_analysis=pattern_analysis,
                confidence=0.85,
                technical_context={
                    'peak_protection_triggered': True,
                    'max_roi': max_roi,
                    'current_roi': current_roi,
                    'profit_lost': profit_lost,
                    'profit_lost_pct': profit_lost_pct,
                    'protection_tier': 'TIER_3_50PCT'
                },
                risk_assessment={'risk_level': 'MEDIUM', 'protection_triggered': True},
                potential_upside=current_roi * 0.75,
                decision_timestamp=time.time(),
                exit_score_result=None
            )
        
        logger.info(f"   → Peak protection NOT triggered (thresholds not met)")
        return None
    
    def _check_hard_trailing_floor(
        self,
        max_roi: float,
        current_roi: float,
        token_name: str,
        pattern_analysis: Optional[Dict[str, Any]] = None
    ) -> Optional[ExitDecision]:
        """
        🔥 EXPERT SUGGESTION #1: Hard Trailing Floor (Safety Net)
        
        After +100% ROI, NEVER allow more than 40% giveback.
        This is UNCONDITIONAL survival logic - a seatbelt, not a strategy.
        
        Unlike peak protection which has conditional tiers, this is an 
        ABSOLUTE RULE that protects against edge cases, bugs, and timing gaps.
        
        Rules:
        - max_roi >= 100%: min_allowed_roi = max_roi * 0.6 (40% max drawdown)
        - max_roi >= 50%: min_allowed_roi = max_roi * 0.5 (50% max drawdown)
        
        Returns:
            ExitDecision if floor breached, None otherwise
        """
        if max_roi < 50:
            return None  # No floor for small gains
        
        if current_roi < 0:
            return None  # Handled by other logic
        
        # Calculate minimum allowed ROI based on peak
        if max_roi >= 100:
            min_allowed_roi = max_roi * 0.60  # Keep at least 60% of gains
            max_drawdown_pct = 40
        else:  # max_roi >= 50
            min_allowed_roi = max_roi * 0.50  # Keep at least 50% of gains
            max_drawdown_pct = 50
        
        if current_roi < min_allowed_roi:
            actual_drawdown_pct = ((max_roi - current_roi) / max_roi * 100) if max_roi > 0 else 0
            
            logger.warning(f"🛑 HARD TRAILING FLOOR [{token_name}]: ROI {current_roi:.1f}% breached floor {min_allowed_roi:.1f}%")
            logger.warning(f"🛑 Max ROI was {max_roi:.1f}%, current is {current_roi:.1f}% ({actual_drawdown_pct:.0f}% drawdown > {max_drawdown_pct}% limit)")
            logger.warning(f"🛑 ACTION: Force 100% EXIT to preserve remaining gains")
            
            self._log_tp_decision(
                token_name=token_name,
                current_roi=current_roi,
                max_roi=max_roi,
                confluence_score=0,
                signals_active=['HARD_TRAILING_FLOOR'],
                hold_penalty=0,
                final_action='FULL_EXIT',
                trigger_reason=f'Breached floor {min_allowed_roi:.0f}% (max drawdown {max_drawdown_pct}%)'
            )
            
            return ExitDecision(
                action_type='full',
                percent_to_exit=100.0,
                reasoning=f"🛑 HARD TRAILING FLOOR: Max ROI was +{max_roi:.0f}%, floor is +{min_allowed_roi:.0f}%. Current +{current_roi:.0f}% breached floor. Unconditional exit to preserve capital.",
                pattern_analysis=pattern_analysis,
                confidence=0.99,
                technical_context={
                    'hard_floor_triggered': True,
                    'max_roi': max_roi,
                    'current_roi': current_roi,
                    'min_allowed_roi': min_allowed_roi,
                    'floor_type': 'TRAILING_40PCT' if max_roi >= 100 else 'TRAILING_50PCT'
                },
                risk_assessment={'risk_level': 'CRITICAL', 'floor_breached': True},
                potential_upside=0,
                decision_timestamp=time.time(),
                exit_score_result=None
            )
        
        logger.debug(f"   → Hard floor check: ROI {current_roi:.1f}% above floor {min_allowed_roi:.1f}%")
        return None
    
    def _analyze_exit_chart_patterns(self, token_data: Dict[str, Any], context: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Analyze chart patterns at exit decision point
        Compare current patterns to historical exit outcomes
        Returns pattern analysis with exit urgency score
        """
        try:
            # Get price history
            price_history = token_data.get('price_history', [])
            
            # If not provided, try to fetch
            if not price_history or len(price_history) < 3:
                from chart_analyzer import ChartAnalyzer
                import asyncio
                
                token_address = token_data.get('address', '')
                if not token_address:
                    return None
                
                analyzer = ChartAnalyzer()
                try:
                    # Use asyncio.run() to avoid event loop issues
                    price_data = asyncio.run(analyzer.get_price_history(token_address))
                    
                    if price_data and len(price_data) >= 3:
                        prices = [p.get('price', p.get('current_price', 0)) for p in price_data]
                    else:
                        return None
                except Exception as e:
                    logger.debug(f"Could not fetch price history for exit pattern: {e}")
                    return None
            else:
                if isinstance(price_history[0], dict):
                    prices = [p.get('price', 0) for p in price_history]
                else:
                    prices = price_history
            
            # Detect candlestick patterns
            pattern_analysis = candlestick_detector.detect_patterns(prices)
            
            # 🔥 FIX (Nov 29, 2025): ALWAYS return valid pattern_analysis dict
            # Previously returned None when no patterns detected, causing exit_chart_patterns to never save
            # Now we use trend-based fallback when no candlestick patterns are detected
            if not pattern_analysis:
                pattern_analysis = {
                    'primary_signal': 'neutral',
                    'primary_pattern': 'none',
                    'confidence': 0.0,
                    'patterns': [],
                    'pattern_count': 0
                }
            
            # Get current ROI for pattern context
            current_roi = context.get('current_roi', 0)
            
            # Compare current pattern to historical exits at similar ROI
            pattern_score = self._score_exit_pattern_match(pattern_analysis, current_roi)
            
            # 🔥 FIX: Build complete result with all fields needed for database persistence
            # This ensures exit_chart_patterns always gets populated
            result = {
                'pattern_signal': pattern_analysis.get('primary_signal', 'neutral'),
                'primary_pattern': pattern_analysis.get('primary_pattern', 'none'),  # 🔥 NEW: Pattern name for DB
                'pattern_confidence': pattern_analysis.get('confidence', 0),
                'patterns_detected': pattern_analysis.get('patterns', []),
                'detected_patterns': pattern_analysis.get('patterns', []),  # 🔥 FIX: Alias for DB persistence
                'pattern_count': pattern_analysis.get('pattern_count', 0),
                'exit_urgency_score': pattern_score,  # 0-1 score for exit urgency
                'historical_match_count': 0,  # Will be set by _score_exit_pattern_match
                # 🔥 NEW: Additional fields for complete DB persistence
                'chart_formation': pattern_analysis.get('primary_pattern', 'none'),
                'support_level': context.get('support_level', 0.0),
                'resistance_level': context.get('resistance_level', 0.0),
                'exit_position': self._determine_exit_position(prices, current_roi) if prices else 'mid_range',
                'reversal_risk': context.get('reversal_risk', 'low'),
                'multi_timeframe_reversal': context.get('multi_timeframe_reversal', {}).get('reversal_confirmed', False),
                'volume_trend': context.get('volume_trend', 'stable'),
                'volume_spike': context.get('volume_spike', False),
                'ai_reasoning': f"Exit pattern analysis at {current_roi:.1f}% ROI",
                'percent_exited': context.get('percent_exited', 0.0)
            }
            
            logger.info(f"📊 EXIT Pattern Analysis: {result['pattern_signal']} "
                       f"(pattern: {result['primary_pattern']}, confidence: {result['pattern_confidence']:.2f}, "
                       f"urgency: {result['exit_urgency_score']:.2f})")
            
            return result
            
        except Exception as e:
            logger.error(f"Error analyzing exit chart patterns: {e}")
            # 🔥 FIX: Return minimal pattern instead of None to ensure DB persistence
            return {
                'pattern_signal': 'neutral',
                'primary_pattern': 'error',
                'pattern_confidence': 0.0,
                'patterns_detected': [],
                'detected_patterns': [],
                'pattern_count': 0,
                'exit_urgency_score': 0.5,
                'historical_match_count': 0,
                'chart_formation': 'error',
                'support_level': 0.0,
                'resistance_level': 0.0,
                'exit_position': 'unknown',
                'reversal_risk': 'unknown',
                'multi_timeframe_reversal': False,
                'volume_trend': 'unknown',
                'volume_spike': False,
                'ai_reasoning': f"Error in pattern analysis: {str(e)[:100]}",
                'percent_exited': 0.0
            }
    
    def _determine_exit_position(self, prices: list, current_roi: float) -> str:
        """
        🔥 FIX (Nov 29, 2025): Determine exit position relative to price range
        Returns: 'near_high', 'near_low', 'mid_range', or 'unknown'
        """
        try:
            if not prices or len(prices) < 2:
                return 'unknown'
            
            current_price = prices[-1]
            high_price = max(prices)
            low_price = min(prices)
            
            if high_price == low_price:
                return 'mid_range'
            
            # Calculate position as percentage of range
            position_pct = (current_price - low_price) / (high_price - low_price)
            
            if position_pct >= 0.8:
                return 'near_high'
            elif position_pct <= 0.2:
                return 'near_low'
            else:
                return 'mid_range'
        except Exception as e:
            logger.debug(f"Error determining exit position: {e}")
            return 'unknown'
    
    def _score_exit_pattern_match(self, pattern_analysis: Dict[str, Any], current_roi: float) -> float:
        """
        Compare current exit pattern to historical outcomes
        Returns 0-1 score for exit urgency based on pattern matches
        """
        try:
            pattern_signal = pattern_analysis.get('primary_signal', 'neutral')
            pattern_confidence = pattern_analysis.get('confidence', 0)
            
            # Base urgency from pattern type
            urgency_score = 0.0
            
            if pattern_signal == 'bearish':
                # Bearish pattern = higher urgency to exit
                urgency_score = 0.5 + (pattern_confidence * 0.4)  # 0.5-0.9
                
                # Check if similar bearish patterns led to dumps at this ROI
                from exit_strategy_ai_learning import exit_strategy_ai
                
                # Find exits with similar ROI that had bearish patterns
                similar_exits = []
                for outcome in exit_strategy_ai.exit_outcomes:
                    outcome_roi = outcome.get('roi_at_exit', 0)
                    if abs(outcome_roi - current_roi) < 30:  # Within 30% ROI
                        # Check if it dumped after exit (was correct timing)
                        was_correct = outcome.get('was_correct_sell', False)
                        if was_correct:
                            similar_exits.append(outcome)
                
                if similar_exits and len(similar_exits) >= 3:
                    # Historical pattern: bearish patterns at this ROI led to dumps
                    # Increase urgency
                    urgency_score += 0.2
                    logger.info(f"🔴 PATTERN MATCH: {len(similar_exits)} similar exits dumped after bearish pattern at ~{current_roi:.0f}% ROI")
            
            elif pattern_signal == 'bullish':
                # Bullish pattern = lower urgency (hold longer)
                urgency_score = max(0, 0.4 - (pattern_confidence * 0.3))  # 0.1-0.4
                logger.info(f"🟢 Bullish pattern detected - reducing exit urgency")
            
            else:
                # Neutral
                urgency_score = 0.5
            
            return min(1.0, max(0.0, urgency_score))
            
        except Exception as e:
            logger.error(f"Error scoring exit pattern match: {e}")
            return 0.5
    
    def _score_partial_exit(self, context: Dict[str, Any], tracking_state, token_data: Optional[Dict[str, Any]] = None) -> float:
        """Score partial exit action using Continuation vs Exhaustion framework"""
        current_roi = context.get('current_roi', 0)
        time_in_trade_hours = context.get('time_in_trade_hours', 0)
        time_in_trade_minutes = time_in_trade_hours * 60
        
        # 🎯 ADAPTIVE DANGER INDEX - Replaces fixed time/ROI gates!
        # Instead of "12% AND 20 min" fixed thresholds, we evaluate multiple signals:
        # - Recent price velocity (NOT entry ROI!)
        # - Support breaks / ATH dump severity
        # - Multi-timeframe reversal confirmation
        # - Liquidity health
        # - Volume profile (buy pressure vs selling)
        # - Social momentum
        danger_result = self.context_aggregator._calculate_danger_index(context, tracking_state)
        
        # 📊 TELEMETRY: Save danger index to context for learning/monitoring
        context['danger_index'] = danger_result['danger_score']
        context['danger_level'] = danger_result['danger_level']
        context['danger_components'] = danger_result['components']
        
        if not danger_result['allow_exit']:
            # LOW DANGER - Block exit to prevent panic sells (Billy scenario)
            # This is ADAPTIVE: based on actual danger signals, not fixed time/ROI!
            logger.info(f"🛡️ DANGER INDEX PROTECTION (PARTIAL): Blocking exit - danger={danger_result['danger_score']:.2f} ({danger_result['danger_level']})")
            logger.info(f"   → No real danger signals detected. This prevents panic sells on normal dips.")
            return 0.05  # Very low score - force HOLD when danger is low
        else:
            logger.info(f"⚠️ DANGER INDEX: Exit allowed - danger={danger_result['danger_score']:.2f} ({danger_result['danger_level']})")
        
        # Get core AI scores
        continuation_score, exhaustion_score = self._calculate_continuation_exhaustion_scores(context, tracking_state)
        
        # PARTIAL score = high when scores converge (uncertainty territory)
        # Start with exhaustion as base, reduce if continuation still strong
        score = exhaustion_score - (continuation_score * 0.4)
        
        # === CHART PATTERN ANALYSIS (NEW - CRITICAL) ===
        # Use cached pattern analysis from context (fetched once per decision)
        pattern_analysis = context.get('pattern_analysis')
        if pattern_analysis:
            exit_urgency = pattern_analysis.get('exit_urgency_score', 0.5)
            # Add urgency to partial exit score (max +0.4)
            score += (exit_urgency - 0.5) * 0.8  # Convert 0-1 to -0.4 to +0.4
            logger.info(f"📊 Pattern urgency adjustment: {(exit_urgency - 0.5) * 0.8:+.2f}")
        
        # Learn from similar successful partial exits in history
        similar_partials = self._find_similar_partial_exit_patterns(context, current_roi)
        if similar_partials:
            # If similar patterns successfully exited at this level, boost score
            avg_success_roi = similar_partials.get('avg_exit_roi', 0)
            pattern_match_strength = similar_partials.get('match_strength', 0)
            
            if current_roi >= avg_success_roi * 0.9:  # Near historical exit point
                score += 0.3 * pattern_match_strength
            
        # Increase score if approaching ROI where similar tokens reversed
        reversal_patterns = self._find_reversal_patterns_at_roi(current_roi)
        if reversal_patterns:
            score += 0.2 * reversal_patterns.get('reversal_likelihood', 0)
        
        # 🎯 RESISTANCE-BASED EXIT DECISION (Dec 19, 2025)
        # Professional trading: TP at resistance + weak momentum, HOLD for breakout
        resistance_decision = self.context_aggregator.evaluate_resistance_exit_decision(context, tracking_state)
        
        if resistance_decision['action'] == 'PARTIAL_TP':
            # Resistance rejection confirmed - boost TP score
            score += resistance_decision['tp_boost']
            logger.warning(f"🎯 RESISTANCE TP BOOST: +{resistance_decision['tp_boost']:.2f} - {resistance_decision['reasoning']}")
        elif resistance_decision['action'] == 'HOLD_BREAKOUT':
            # Potential breakout - reduce TP score (hold for bigger move)
            score -= resistance_decision['hold_boost']
            logger.info(f"🚀 BREAKOUT HOLD: -{resistance_decision['hold_boost']:.2f} - {resistance_decision['reasoning']}")
        elif resistance_decision['action'] == 'CAUTION':
            # Approaching resistance - mild TP consideration
            score += resistance_decision['tp_boost']
            logger.info(f"⚠️ RESISTANCE CAUTION: +{resistance_decision['tp_boost']:.2f} - {resistance_decision['reasoning']}")
        
        # Store resistance decision in context for logging/learning
        context['resistance_decision'] = resistance_decision
        
        # 🆕 Dec 29, 2025: CONFLUENCE EXIT SCORING - Proactive TP at Technical Levels
        # This REPLACES reactive ATH DUMP exits with PROACTIVE Fib-level exits
        # TrashWhale Fix: Instead of waiting for 30%+ dump, TP at Fib 1.618 + RSI divergence + volume exhaustion
        try:
            # Build chart_analysis from context fields (populated from token_data)
            # 🆕 Dec 30, 2025: Added primary_resistance, resistance_strength for confluence scorer
            chart_analysis = {
                'resistance_level': context.get('resistance_level', 0),
                'support_level': context.get('support_level', 0),
                # CRITICAL: Confluence scorer expects 'primary_resistance' not 'resistance_level'
                'primary_resistance': context.get('resistance_level', 0),
                'resistance_strength': context.get('resistance_strength', 'weak'),
                'fib_extensions': context.get('fib_extensions', {}),
                'fib_levels': context.get('fib_levels', {}),
                'distance_to_resistance_pct': context.get('distance_to_resistance_pct', 0),
                'distance_to_support_pct': context.get('distance_to_support_pct', 0),
                'trend_direction': context.get('trend_direction', 'neutral'),
                'momentum_score': context.get('momentum_score', 50),
                'diagonal_pressure': context.get('diagonal_pressure', 0),
                'support_resistance_available': context.get('support_resistance_available', False),
                'indicators': context.get('indicators', {}),
                # 🆕 Dec 30, 2025: RSI divergence - use quick-access fields from token_data (merged in monitoring manager)
                'has_bearish_divergence': context.get('has_bearish_divergence', False),
                'divergence_strength': context.get('divergence_strength', 'none'),
                'rsi_divergence': context.get('rsi_divergence', {}),
                # 🆕 Dec 30, 2025: Volume exhaustion - use quick-access fields
                'volume_exhaustion': context.get('volume_exhaustion', {}),
                'volume_exhaustion_score': context.get('volume_exhaustion_score', 0),
                'is_volume_exhausted': context.get('is_volume_exhausted', False),
                # 🆕 Dec 30, 2025: Pattern detection and diagonal analysis
                'pattern_detection': context.get('pattern_detection', {}),
                'diagonal_analysis': context.get('diagonal_analysis', {}),
                'continuation_pattern_type': context.get('continuation_pattern_type', 'none'),
                'continuation_pattern_forming': context.get('continuation_pattern_forming', False),
                'continuation_pattern_bullish': context.get('continuation_pattern_bullish', False),
            }
            
            from confluence_exit_scorer import ExitAction
            
            # 🆕 Dec 30, 2025: Log confluence evaluation with data quality info
            # Note: Confluence scorer uses chart_analysis data (RSI divergence, volume, etc.)
            # which is derived from Birdeye's 120 OHLCV candles in chart_analyzer
            has_fib = bool(chart_analysis.get('fib_extensions'))
            has_sr = chart_analysis.get('support_resistance_available', False)
            has_divergence = chart_analysis.get('has_bearish_divergence', False)
            vol_exhaust = chart_analysis.get('volume_exhaustion_score', 0)
            logger.info(f"🔄 CONFLUENCE EVAL: {context.get('symbol', 'UNK')} | fib={has_fib}, sr={has_sr}, divergence={has_divergence}, vol_exhaust={vol_exhaust:.1f}")
            
            confluence_result = confluence_exit_scorer.calculate_score(
                tracking_state=tracking_state,
                chart_analysis=chart_analysis,
                current_price=context.get('current_price', 0),
                current_roi=current_roi
            )
            
            # Store for learning/debugging (convert dataclass to dict for serialization)
            from dataclasses import asdict
            confluence_dict = asdict(confluence_result)
            # Convert enum to string for JSON serialization
            confluence_dict['action'] = confluence_result.action.value
            context['confluence_exit_result'] = confluence_dict
            
            # Check if confluence scorer recommends partial or full TP (not HOLD)
            action = confluence_result.action
            confluence_score_val = confluence_result.total_score
            confluence_confidence = confluence_result.confidence
            reasoning = confluence_result.reasoning
            
            # === EMERGENCY EXIT: Bypass scoring, force maximum exit pressure ===
            if action == ExitAction.EMERGENCY_EXIT:
                # Support break with high confluence = CRITICAL, set score very high
                score = 2.0  # Override all other scoring - guarantee exit
                logger.error(f"🚨 CONFLUENCE EMERGENCY EXIT: Score override to 2.0 - {reasoning}")
                context['confluence_emergency_exit'] = True
                
            # === FULL EXIT: Strong proactive TP signal ===
            elif action == ExitAction.FULL_EXIT:
                # Strong confluence for full exit - set score high to exceed thresholds
                score = max(score + 1.0, 1.5)  # Ensure it wins over hold
                logger.warning(f"🎯 CONFLUENCE FULL EXIT: Score boosted to {score:.2f} - {reasoning}")
                
            # === PARTIAL TPs: Graduated boosts based on confluence strength ===
            elif action in [ExitAction.PARTIAL_25, ExitAction.PARTIAL_50, ExitAction.PARTIAL_75]:
                # Map partial action to TP boost
                partial_boosts = {
                    ExitAction.PARTIAL_25: (0.20, 0.35),  # (low_conf, high_conf)
                    ExitAction.PARTIAL_50: (0.30, 0.50),
                    ExitAction.PARTIAL_75: (0.40, 0.65),
                }
                low_boost, high_boost = partial_boosts.get(action, (0.20, 0.35))
                
                # Scale by confidence
                if confluence_confidence >= 0.7:
                    tp_boost = high_boost
                    logger.warning(f"🎯 CONFLUENCE {action.value} (HIGH): +{tp_boost:.2f} - {reasoning}")
                elif confluence_confidence >= 0.5:
                    tp_boost = (low_boost + high_boost) / 2
                    logger.warning(f"🎯 CONFLUENCE {action.value} (MOD): +{tp_boost:.2f} - {reasoning}")
                else:
                    tp_boost = low_boost
                    logger.info(f"🎯 CONFLUENCE {action.value} (LOW): +{tp_boost:.2f} - {reasoning}")
                
                score += tp_boost
                
                # Store recommended exit percentage in context for downstream use
                exit_pct_map = {
                    ExitAction.PARTIAL_25: 25,
                    ExitAction.PARTIAL_50: 50,
                    ExitAction.PARTIAL_75: 75,
                }
                context['confluence_recommended_exit_pct'] = exit_pct_map.get(action, 25)
                
                # Log contributing signals
                signal_breakdown = confluence_result.signal_breakdown
                active_signals = [s for s, v in signal_breakdown.items() if v > 0]
                if active_signals:
                    logger.info(f"   Confluence signals: {', '.join(active_signals)}")
                    
            elif action == ExitAction.HOLD and confluence_result.hold_override_active:
                # Hold override from bullish continuation pattern
                hold_reason = confluence_result.hold_override_reason
                if hold_reason:
                    score -= 0.25  # Reduce exit pressure when bullish pattern forming
                    logger.info(f"📐 CONFLUENCE HOLD: -{0.25:.2f} - {hold_reason}")
                    context['confluence_hold_override'] = True
            
            # 🔥 EXPERT SUGGESTION #3: Structured TP Logging for ALL confluence decisions
            if action != ExitAction.HOLD:
                signal_breakdown = confluence_result.signal_breakdown
                active_signals = [s for s, v in signal_breakdown.items() if v > 0]
                
                # 🔥 Jan 3, 2026: Use actual penalty from result (not estimated)
                actual_hold_penalty = confluence_result.hold_override_penalty
                
                self._log_tp_decision(
                    token_name=context.get('symbol', 'Unknown'),
                    current_roi=current_roi,
                    max_roi=context.get('max_roi_achieved', current_roi),
                    confluence_score=confluence_score_val,
                    signals_active=active_signals,
                    hold_penalty=actual_hold_penalty,
                    final_action=action.value,
                    trigger_reason=reasoning[:100] if reasoning else 'Confluence exit'
                )
                    
        except Exception as e:
            logger.warning(f"Confluence exit scoring failed: {e}", exc_info=True)
        
        # 🚨 INTERIM GUARDRAIL (Dec 22, 2025): Force partial TP when dump_from_ath > 20%
        # Root cause: Resistance system returns "far_from_resistance" 100% of time (uses % data, not candles)
        # Result: Bot waits for 40%+ ATH dumps, causing -25% to -37% exits
        # Fix: If resistance is unknown/far AND dump > 20%, force partial exit consideration
        dump_from_ath_pct = context.get('dump_from_ath_pct', 0)
        resistance_proximity = context.get('chart_resistance_proximity', 'unknown')
        
        # Only apply guardrail if resistance system is not providing useful data
        resistance_unknown = resistance_proximity in ['far_from_resistance', 'unknown', None]
        
        if resistance_unknown and dump_from_ath_pct > 20 and current_roi > 5:
            # 20%+ dump from ATH with profit = take partial profits (resistance system broken)
            guardrail_boost = 0.35
            score += guardrail_boost
            logger.warning(f"🛡️ ATH GUARDRAIL (Resistance Unknown): +{guardrail_boost:.2f} - "
                          f"dump_from_ath={dump_from_ath_pct:.1f}%, ROI={current_roi:.1f}%, "
                          f"resistance={resistance_proximity} → Forcing partial TP consideration")
        elif resistance_unknown and dump_from_ath_pct > 15 and current_roi < 0:
            # 15%+ dump and in negative ROI = urgent exit consideration
            guardrail_boost = 0.30
            score += guardrail_boost
            logger.warning(f"🛡️ LOSS PREVENTION GUARDRAIL: +{guardrail_boost:.2f} - "
                          f"dump_from_ath={dump_from_ath_pct:.1f}%, ROI={current_roi:.1f}% (loss), "
                          f"resistance={resistance_proximity} → Early exit consideration")
        
        # ROI Velocity Analysis (Improvement #2)
        roi_velocity_5min = context.get('roi_velocity_5min')
        roi_velocity_15min = context.get('roi_velocity_15min')
        roi_acceleration = context.get('roi_acceleration')
        
        # Slowing momentum = good time for partial exit
        if roi_velocity_5min is not None:
            if roi_velocity_5min < 0:  # Negative velocity
                score += 0.2
            elif roi_velocity_5min < 5:  # Slowing down
                score += 0.1
        
        if roi_acceleration is not None and roi_acceleration < -5:
            # Decelerating significantly = take some profit
            score += 0.25
        
        # Multi-Timeframe Reversal Analysis (Improvement #1)
        mtf_reversal = context.get('multi_timeframe_reversal', {})
        if mtf_reversal.get('reversal_confirmed', False):
            # Multiple timeframes showing bearish = strong partial exit signal
            score += 0.3
        elif mtf_reversal.get('confluence_strength', 0) > 0.4:
            # Moderate confluence = take some profit
            score += 0.15
        
        # ATH Dump Detection (MEMECOIN-AWARE: -20% to -50% is NORMAL volatility!)
        # 🔥 ARCHITECT FIX: High liquidity + high volume = normal volatility even with -40% pullbacks
        # Issue: 67 dude had -31% pullback with 31% liquidity + massive volume but got panic sold
        # Research shows: 30-50% intraday swings are common, only 8% of coins survive 60 days
        is_dumping_from_ath = context.get('is_dumping_from_ath', False)
        dump_from_ath_pct = context.get('dump_from_ath_pct', 0)
        time_since_ath = context.get('time_since_ath_minutes', 999)
        
        # Get liquidity and volume ratios to detect high-activity pumps
        # 🚨 SECURITY FIX: Use LATEST data from context, not stale token_data
        liquidity = context.get('liquidity', 0)
        market_cap = context.get('market_cap', 1)
        
        liquidity_ratio = liquidity / max(market_cap, 1)
        
        # Use volume_profile from context (already calculated from volume_mc_ratio)
        volume_profile = context.get('volume_profile', 'low')
        
        # 🚨 SECURITY: Verify liquidity hasn't collapsed (check entry vs current)
        entry_liquidity = tracking_state.entry_liquidity if hasattr(tracking_state, 'entry_liquidity') else liquidity
        liquidity_drop_pct = 0
        if entry_liquidity > 0:
            liquidity_drop_pct = ((entry_liquidity - liquidity) / entry_liquidity) * 100
        
        # Liquidity must be BOTH high AND stable (not draining)
        # Pump.fun tokens: Liquidity is locked, so >30% drop = real rug
        high_liquidity = (liquidity_ratio >= 0.20) and (liquidity_drop_pct < 30)  # <30% drop from entry
        high_volume = volume_profile in ['explosive', 'high', 'moderate']  # Volume >0.5x MC (50%)
        
        # Get multi-timeframe analysis for gating moderate dumps
        mtf_reversal = context.get('multi_timeframe_reversal', {})
        timeframes_bearish = mtf_reversal.get('timeframes_bearish', 0)
        
        if dump_from_ath_pct > 60:
            # CRITICAL RUG TERRITORY: >60% dump = likely rug pull (immediate exit, no confirmation needed)
            score += 0.6
            logger.error(f"🚨 CRITICAL RUG DUMP: {dump_from_ath_pct:.1f}% dump from ATH - likely rug pull!")
        elif dump_from_ath_pct > 40 and time_since_ath < 10:
            # ARCHITECT FIX: Check if this is a high-activity pump before treating as severe dump
            if high_liquidity and high_volume:
                # High activity + good liquidity = this is just normal memecoin volatility!
                logger.info(f"🚀 NORMAL PUMP VOLATILITY: {dump_from_ath_pct:.1f}% pullback BUT liquidity={liquidity_ratio:.1%}, volume={volume_profile}")
                logger.info(f"🚀 High activity = healthy pump cycle, not a dump! Holding position.")
                # NO score penalty - this is normal behavior for active memecoins
            else:
                # Low liquidity or low volume + big pullback = genuine concern
                score += 0.35
                logger.warning(f"⚠️ SEVERE ATH DUMP: {dump_from_ath_pct:.1f}% dump in {time_since_ath:.1f} minutes (low liquidity/volume)")
        elif dump_from_ath_pct > 30 and time_since_ath < 10:
            # 🎯 ARCHITECT FIX: <=40% pullbacks within 10 min + high activity = NORMAL memecoin behavior
            if high_liquidity and high_volume:
                # High activity regime = pullbacks are normal, don't panic!
                logger.info(f"🚀 HEALTHY PULLBACK: {dump_from_ath_pct:.1f}% dip with excellent fundamentals (liq={liquidity_ratio:.1%}, vol={volume_profile})")
                logger.info(f"🚀 This is normal memecoin volatility in an active pump - HOLDING")
                # NO score penalty - let the pump continue!
            elif timeframes_bearish >= 2:
                # Low activity + multiple bearish timeframes = genuine concern
                score += 0.20
                logger.info(f"📉 Moderate ATH dump: {dump_from_ath_pct:.1f}% dump in {time_since_ath:.1f} minutes + {timeframes_bearish} bearish timeframes")
            else:
                # Normal volatility in uptrend - HOLD and let it recover
                logger.info(f"✅ HEALTHY DIP: {dump_from_ath_pct:.1f}% dump but only {timeframes_bearish}/3 timeframes bearish - normal correction")
        elif dump_from_ath_pct <= 30:
            # NORMAL MEMECOIN VOLATILITY: <=30% is standard volatility
            # Research: 30-50% intraday swings are common, don't panic!
            logger.info(f"✅ Normal volatility: {dump_from_ath_pct:.1f}% dip from ATH (within normal range)")
            # No score penalty - this is expected behavior
        
        # Market Correlation Analysis (Improvement #5)
        market_corr = context.get('market_correlation', {})
        if market_corr.get('sector_bearish', False):
            # Sector-wide dump = exit before it hits this token
            score += 0.35
            logger.info(f"🔴 SECTOR DUMP DETECTED: {market_corr.get('tokens_dumping', 0)}/{market_corr.get('similar_tokens_tracked', 0)} similar tokens dumping")
        elif market_corr.get('dump_percentage', 0) > 40:
            # Moderate sector weakness
            score += 0.2
            
        # Risk factors increase partial exit attractiveness  
        reversal_risk = context.get('reversal_signals', {}).get('reversal_risk', 'low')
        if reversal_risk == 'high':
            score += 0.3
        elif reversal_risk == 'moderate':
            score += 0.15
            
        # 🎯 FIX PANIC SELLS: Volatility regime now REQUIRES multi-timeframe bearish confirmation
        # This prevents "high volatility regime" alone from triggering exits during healthy uptrends
        volatility = context.get('volatility_regime', 'low')
        if volatility == 'high':
            # High volatility detected - REQUIRE multi-timeframe bearish confirmation
            if timeframes_bearish >= 2:  # At least 2 timeframes must be bearish
                score += 0.2
                logger.info(f"⚠️ HIGH VOLATILITY: Confirmed by {timeframes_bearish} bearish timeframes - adding exit urgency")
            else:
                # High volatility but healthy trend - normal memecoin behavior!
                logger.info(f"✅ HEALTHY VOLATILITY: High volatility regime but only {timeframes_bearish}/3 timeframes bearish - normal memecoin swings")
        elif volatility == 'moderate':
            # Moderate volatility - only add penalty if at least 1 timeframe is bearish
            if timeframes_bearish >= 1:
                score += 0.1
                logger.info(f"📊 MODERATE VOLATILITY: {timeframes_bearish} bearish timeframe(s) - minor exit consideration")
            else:
                logger.info(f"✅ NORMAL VOLATILITY: Moderate regime with {timeframes_bearish} bearish timeframes - healthy trading")
        
        # 🌙 MOONSHOT PROTECTION: Reduce exit urgency for high-confidence moonshot tokens
        # This prevents exiting $ERROR-style tokens at 80% when they can do 10x (1000%)
        moonshot_confidence = context.get('moonshot_confidence', 0.0)
        moonshot_classification = context.get('moonshot_classification', 'UNKNOWN')
        
        if moonshot_classification == 'MOONSHOT':
            # MOONSHOT: Dramatically reduce exit urgency (allow -50% dips as normal)
            score -= 0.30  # Major reduction
            logger.info(f"🌙 MOONSHOT PROTECTION: Reduced exit urgency by 30% (confidence: {moonshot_confidence:.0%})")
            logger.info(f"   Reasoning: {context.get('moonshot_reasoning', 'N/A')}")
        elif moonshot_classification == 'HIGH_POTENTIAL':
            # HIGH_POTENTIAL: Moderate reduction in exit urgency
            score -= 0.15  # Moderate reduction
            logger.info(f"📈 HIGH POTENTIAL: Reduced exit urgency by 15% (confidence: {moonshot_confidence:.0%})")
        
        return max(0, min(1, score))
    
    def _score_full_exit(self, context: Dict[str, Any], tracking_state, token_data: Optional[Dict[str, Any]] = None) -> float:
        """Score full exit action using Continuation vs Exhaustion framework"""
        current_roi = context.get('current_roi', 0)
        time_in_trade_hours = context.get('time_in_trade_hours', 0)
        time_in_trade_minutes = time_in_trade_hours * 60
        
        # 🎯 ADAPTIVE DANGER INDEX - Replaces fixed time/ROI gates!
        # Instead of "12% AND 20 min" fixed thresholds, we evaluate multiple signals
        # The danger index considers: velocity, support breaks, reversals, liquidity, volume, social
        danger_result = self.context_aggregator._calculate_danger_index(context, tracking_state)
        
        # 📊 TELEMETRY: Save danger index to context for learning/monitoring
        context['danger_index'] = danger_result['danger_score']
        context['danger_level'] = danger_result['danger_level']
        context['danger_components'] = danger_result['components']
        
        # For FULL exits, we need HIGHER danger threshold (more conservative)
        # Full exits are more serious than partial - need stronger danger signal
        FULL_EXIT_DANGER_THRESHOLD = 0.4  # Higher than partial (0.3)
        
        if danger_result['danger_score'] < FULL_EXIT_DANGER_THRESHOLD:
            # LOW/MODERATE DANGER - Block FULL exit (partial might still be allowed)
            logger.info(f"🛡️ DANGER INDEX PROTECTION (FULL): Blocking full exit - danger={danger_result['danger_score']:.2f} < {FULL_EXIT_DANGER_THRESHOLD}")
            logger.info(f"   → Full exits require higher danger threshold. Consider partial exit instead.")
            return 0.05  # Very low score - force HOLD for full exits when danger is low
        else:
            logger.info(f"⚠️ DANGER INDEX (FULL): Exit allowed - danger={danger_result['danger_score']:.2f} ({danger_result['danger_level']})")
        
        # 🔥 Dec 18, 2025 FIX (BEARCOIN): SUPPORT PROTECTION - Block full exits at support in bullish trend
        # This check comes AFTER danger calculation so we can respect high danger signals
        support_proximity = context.get('support_proximity', 'unknown')
        trend_direction = context.get('trend_direction', 'neutral')
        support_broken = danger_result['components'].get('support_broken', False)
        velocity_danger = danger_result['components'].get('velocity_danger', 0)
        liquidity_danger = danger_result['components'].get('liquidity_danger', 0)
        
        # Only apply protection if: at/near support + bullish + no critical danger signals
        if support_proximity in ['at_support', 'near_support'] and trend_direction == 'bullish':
            # Check for critical danger signals that bypass protection
            if support_broken:
                logger.warning(f"⚠️ SUPPORT PROTECTION BYPASSED: Support broken - allowing exit")
            elif liquidity_danger >= 0.7:
                logger.warning(f"⚠️ SUPPORT PROTECTION BYPASSED: Liquidity crisis ({liquidity_danger:.2f}) - allowing exit")
            elif velocity_danger >= 0.6:
                logger.warning(f"⚠️ SUPPORT PROTECTION BYPASSED: Extreme velocity ({velocity_danger:.2f}) - allowing exit")
            elif danger_result['danger_score'] >= 0.6:
                logger.warning(f"⚠️ SUPPORT PROTECTION BYPASSED: High danger ({danger_result['danger_score']:.2f}) - allowing exit")
            else:
                # APPLY PROTECTION: Moderate danger at support in uptrend = wait for bounce
                logger.info(f"🛡️ SUPPORT BOUNCE BLOCK: Blocking FULL exit - {support_proximity} in {trend_direction} trend")
                logger.info(f"   → Danger {danger_result['danger_score']:.2f} is moderate. Waiting to see if support holds.")
                logger.info(f"   → Only SUPPORT BREAK or HIGH DANGER (>=0.6) will trigger exit!")
                return 0.05  # Low score = force HOLD at support in uptrend
        
        # Get core AI scores
        continuation_score, exhaustion_score = self._calculate_continuation_exhaustion_scores(context, tracking_state)
        
        # FULL EXIT score = high when exhaustion dominates (reversal confirmed)
        score = exhaustion_score - (continuation_score * 0.6)  # Strong continuation can override exhaustion
        
        # === CHART PATTERN ANALYSIS (NEW - CRITICAL) ===
        # Use cached pattern analysis from context (fetched once per decision)
        pattern_analysis = context.get('pattern_analysis')
        if pattern_analysis:
            exit_urgency = pattern_analysis.get('exit_urgency_score', 0.5)
            pattern_signal = pattern_analysis.get('pattern_signal', 'neutral')
            
            if pattern_signal == 'bearish' and exit_urgency > 0.7:
                # Strong bearish pattern = boost full exit score significantly
                score += 0.5
                logger.warning(f"🔴 Strong bearish pattern detected - boosting full exit urgency")
            elif exit_urgency > 0.6:
                score += 0.3
            elif exit_urgency < 0.3:
                # Bullish pattern = reduce full exit urgency
                score -= 0.2
        
        # Learn from historical full exits - when did they work best?
        similar_full_exits = self._find_similar_full_exit_patterns(context)
        if similar_full_exits:
            success_rate = similar_full_exits.get('success_rate', 0)
            if success_rate > 0.7:  # Strong historical success
                score += 0.3
        
        # 🪙 MEMECOIN VOLATILITY AWARENESS: Velocity-based exits disabled
        # Research shows: -20% to -50% dips are NORMAL in memecoin trading
        # Degens hold through -50% swings for +100-500% pumps
        # Velocity panic = selling the dip before the pump!
        #
        # Instead: Trust technical analysis (support/resistance breakdown)
        roi_velocity_5min = context.get('roi_velocity_5min')
        
        # 🚨 RUG DETECTION ONLY: Extreme velocity crash (liquidity likely removed)
        # Note: Separate liquidity monitoring already detects actual rugs
        if roi_velocity_5min is not None and roi_velocity_5min < -80:  # -80%/hr = catastrophic
            # This is beyond normal volatility - probable liquidity event
            score += 0.5
            logger.error(f"🚨 CATASTROPHIC VELOCITY: {roi_velocity_5min:.1f}%/hr - probable liquidity crisis!")
        
        # REMOVED: Normal velocity penalties (-10 to -50) that caused panic exits
        # Memecoin volatility is 50x Bitcoin - these swings are expected behavior!
        
        # Multi-Timeframe Reversal Analysis (Improvement #1)
        mtf_reversal = context.get('multi_timeframe_reversal', {})
        timeframes_bearish = mtf_reversal.get('timeframes_bearish', 0)
        confluence_strength = mtf_reversal.get('confluence_strength', 0)
        
        if timeframes_bearish >= 3:  # All timeframes bearish
            score += 0.5
        elif mtf_reversal.get('reversal_confirmed', False):
            score += 0.35
        elif confluence_strength > 0.5:
            score += 0.2
        
        # ATH Dump Detection (MEMECOIN-AWARE: -20% to -50% is NORMAL!)
        # 🔥 ARCHITECT FIX: High liquidity + high volume = normal volatility even with -40% pullbacks
        # Only panic on REAL rugs (>60%) or severe dumps (>40% with low liquidity), not normal volatility
        is_dumping_from_ath = context.get('is_dumping_from_ath', False)
        dump_from_ath_pct = context.get('dump_from_ath_pct', 0)
        time_since_ath = context.get('time_since_ath_minutes', 999)
        
        # Get liquidity and volume ratios (reuse from partial exit logic above)
        # 🚨 SECURITY FIX: Use LATEST data from context, not stale token_data
        liquidity = context.get('liquidity', 0)
        market_cap = context.get('market_cap', 1)
        
        liquidity_ratio = liquidity / max(market_cap, 1)
        
        # Use volume_profile from context (already calculated)
        volume_profile = context.get('volume_profile', 'low')
        
        # 🚨 SECURITY: Verify liquidity hasn't collapsed
        entry_liquidity = tracking_state.entry_liquidity if hasattr(tracking_state, 'entry_liquidity') else liquidity
        liquidity_drop_pct = 0
        if entry_liquidity > 0:
            liquidity_drop_pct = ((entry_liquidity - liquidity) / entry_liquidity) * 100
        
        # Liquidity must be BOTH high AND stable (not draining)
        # Pump.fun tokens: Liquidity is locked, so >30% drop = real rug
        high_liquidity = (liquidity_ratio >= 0.20) and (liquidity_drop_pct < 30)
        high_volume = volume_profile in ['explosive', 'high', 'moderate']  # Volume >0.5x MC
        
        # 🔥 FIX Dec 12, 2025 (PEPELVIN): Support-aware exit logic
        # Don't exit at -25% ATH if price is ABOVE support - wait for support test!
        # Only add exit penalty AFTER support breaks
        support_level = context.get('support_level', 0)
        current_price = context.get('current_price', 0)
        support_proximity = context.get('support_proximity', 'unknown')
        support_strength = context.get('support_strength', 'unknown')
        
        # Determine if price is still above support (potential bounce zone)
        price_above_support = False
        if support_level > 0 and current_price > 0:
            price_above_support = current_price > support_level
            distance_above_support = ((current_price - support_level) / support_level) * 100 if support_level > 0 else 0
        else:
            distance_above_support = 0
        
        # Detect support break: price below support level
        support_broken = support_level > 0 and current_price > 0 and current_price < support_level
        
        if is_dumping_from_ath:
            # Rapid dump from ATH - STRONG full exit signal ONLY on severe dumps
            if dump_from_ath_pct > 60:
                # RUG PULL territory (>60% dump) - EXIT IMMEDIATELY regardless of support
                score += 0.6
                logger.error(f"🚨 RUG PULL DETECTED: {dump_from_ath_pct:.1f}% dump from ATH!")
            elif dump_from_ath_pct > 40:
                # ARCHITECT FIX: Check liquidity + volume before treating as severe dump
                if high_liquidity and high_volume:
                    # High activity = this is normal volatility, not a dump!
                    logger.info(f"🚀 NORMAL PUMP VOLATILITY (FULL EXIT): {dump_from_ath_pct:.1f}% pullback with excellent fundamentals")
                    # NO score penalty - high activity regime protects against panic
                elif support_broken:
                    # 🔥 Support BROKEN + severe dump = genuine exit signal
                    score += 0.5
                    logger.error(f"🚨 SEVERE ATH DUMP + SUPPORT BROKEN: {dump_from_ath_pct:.1f}% dump, support ${support_level:.8f} broken - FULL EXIT RECOMMENDED")
                elif price_above_support:
                    # 🔥 FIX Dec 12: Price still ABOVE support - HOLD and wait for support test
                    # NO penalty - user feedback: "Don't sell BEFORE hitting support"
                    logger.info(f"✅ ABOVE SUPPORT (SEVERE): {dump_from_ath_pct:.1f}% dump from ATH, but price ${current_price:.8f} still above support ${support_level:.8f} ({distance_above_support:.1f}% buffer) - HOLDING for support test")
                elif support_proximity == 'at_support':
                    # At support - high alert, small penalty
                    score += 0.15
                    logger.warning(f"⚠️ AT SUPPORT (SEVERE): {dump_from_ath_pct:.1f}% dump, price at support ${support_level:.8f} - watching for break")
                else:
                    # Low liquidity/volume + >40% dump = genuine severe dump (no support data)
                    score += 0.5
                    logger.error(f"🚨 SEVERE ATH DUMP: {dump_from_ath_pct:.1f}% dump in {time_since_ath:.1f} minutes - FULL EXIT RECOMMENDED (low liquidity/volume)")
            elif dump_from_ath_pct > 25:
                # 🎯 ARCHITECT FIX: Check high activity regime first
                if high_liquidity and high_volume:
                    # High activity = pullback is normal memecoin behavior
                    logger.info(f"🚀 HEALTHY VOLATILITY (FULL EXIT): {dump_from_ath_pct:.1f}% dip with excellent fundamentals - holding position")
                    # NO score penalty - high activity overrides dump detection
                elif support_broken:
                    # 🔥 FIX Dec 12: Support BROKEN - now we exit!
                    score += 0.35  # Stronger penalty when support breaks
                    logger.warning(f"⚠️ SUPPORT BROKEN: {dump_from_ath_pct:.1f}% dump from ATH, price ${current_price:.8f} below support ${support_level:.8f} - EXIT RECOMMENDED")
                elif price_above_support:
                    # 🔥 FIX Dec 12: Price still ABOVE support - HOLD and let it test!
                    # User feedback: "Don't sell BEFORE hitting support - only AFTER breaking it"
                    logger.info(f"✅ ABOVE SUPPORT: {dump_from_ath_pct:.1f}% dump from ATH, but price ${current_price:.8f} still above support ${support_level:.8f} ({distance_above_support:.1f}% buffer) - HOLDING for support test")
                    # NO exit penalty - let price test support first
                elif support_proximity == 'at_support':
                    # At support - high alert, watching for break
                    score += 0.1  # Small penalty, prepare for potential exit
                    logger.warning(f"⚠️ AT SUPPORT: {dump_from_ath_pct:.1f}% dump, price at support ${support_level:.8f} - watching for break")
                elif timeframes_bearish >= 2:
                    # Low activity + multiple bearish timeframes = caution (fallback when no support data)
                    score += 0.25
                    logger.warning(f"⚠️ MODERATE ATH DUMP: {dump_from_ath_pct:.1f}% dump + {timeframes_bearish} bearish timeframes - caution warranted")
                else:
                    # Normal volatility in uptrend - HOLD and let it recover
                    logger.info(f"✅ HEALTHY VOLATILITY: {dump_from_ath_pct:.1f}% dip but only {timeframes_bearish}/3 timeframes bearish - normal correction in uptrend")
            # else: <25% is NORMAL memecoin volatility, no exit penalty!
        
        # Market Correlation Analysis (Improvement #5)
        market_corr = context.get('market_correlation', {})
        if market_corr.get('sector_bearish', False):
            # Sector-wide dump = STRONG full exit signal
            score += 0.5
            logger.warning(f"⚠️ SECTOR DUMP: {market_corr.get('dump_percentage', 0):.0f}% of similar tokens dumping")
        elif market_corr.get('correlation_strength', 0) > 0.6:
            # Strong bearish correlation
            score += 0.3
        
        # Strong signals for full exit
        reversal_risk = context.get('reversal_signals', {}).get('reversal_risk', 'low')
        if reversal_risk == 'high':
            score += 0.5
            
        # Death spiral or very bearish from chart analysis - FIX: read from correct location
        trend = context.get('trend_direction', 'unknown')
        if trend == 'death_spiral':
            score += 0.6
        elif trend == 'bearish':
            score += 0.3
            
        # Major resistance from chart patterns
        resistance = context.get('resistance_proximity', 'clear')
        if resistance == 'major_resistance':
            score += 0.3
            
        return max(0, min(1, score))
    
    def _log_exit_decision_context(self, context: Dict[str, Any], actions: List[Dict[str, Any]]) -> None:
        """
        📊 COMPREHENSIVE EXIT DECISION LOGGING
        Logs all factors influencing the exit decision for production debugging
        
        🔥 FIX (Dec 3, 2025): Use `or 0` pattern instead of dict.get() defaults
        because .get('key', 0) returns None if key exists with None value!
        """
        try:
            logger.info("=" * 80)
            logger.info("🧠 AI EXIT DECISION ANALYSIS")
            logger.info("=" * 80)
            
            # Performance Metrics - Use (x or 0) to handle None values
            logger.info(f"📈 PERFORMANCE:")
            logger.info(f"   Current ROI: {(context.get('current_roi') or 0):.1f}%")
            logger.info(f"   Max ROI: {(context.get('max_roi_achieved') or 0):.1f}%")
            logger.info(f"   Drawdown from Peak: {(context.get('drawdown_from_peak') or 0):.1f}%")
            logger.info(f"   ATH ROI: {(context.get('ath_roi') or 0):.1f}%")
            logger.info(f"   Dump from ATH: {(context.get('dump_from_ath_pct') or 0):.1f}%")
            logger.debug(f"   Time in Trade: {(context.get('time_in_trade_hours') or 0):.2f}h")
            
            # Multi-Timeframe Analysis - VERBOSE, demoted to DEBUG
            logger.debug(f"⏰ MULTI-TIMEFRAME ANALYSIS:")
            price_history = context.get('price_history') or []
            if price_history:
                for tf_data in price_history:
                    tf = tf_data.get('timeframe') or ''
                    change = tf_data.get('change_pct') or 0
                    volume = tf_data.get('volume') or 0
                    signal = "🟢 UP" if change > 2 else ("🔴 DOWN" if change < -2 else "⚪ FLAT")
                    logger.debug(f"   {tf.upper():6s}: {signal} {change:+.1f}% | Vol: ${volume:,.0f}")
            else:
                logger.debug(f"   ⚠️ No multi-timeframe data available")
            
            # Multi-Timeframe Reversal Signals
            mtf_reversal = context.get('multi_timeframe_reversal') or {}
            if mtf_reversal:
                logger.debug(f"🔄 MULTI-TIMEFRAME REVERSAL:")
                logger.debug(f"   Bearish TFs: {mtf_reversal.get('timeframes_bearish') or 0}")
                logger.debug(f"   Bullish TFs: {mtf_reversal.get('timeframes_bullish') or 0}")
                logger.debug(f"   Confluence Strength: {(mtf_reversal.get('confluence_strength') or 0):.2f}")
                logger.debug(f"   Reversal Confirmed: {mtf_reversal.get('reversal_confirmed') or False}")
            
            # Momentum & Trend - VERBOSE, demoted to DEBUG
            logger.debug(f"📊 MOMENTUM & TREND:")
            logger.debug(f"   Trend Direction: {context.get('trend_direction') or 'unknown'}")
            logger.debug(f"   Trend Strength: {(context.get('trend_strength') or 0):.2f}")
            logger.debug(f"   Momentum Score: {(context.get('momentum_score') or 0):.2f}")
            logger.debug(f"   ROI Velocity 5m: {(context.get('roi_velocity_5min') or 0):.1f}%/hr")
            logger.debug(f"   ROI Velocity 15m: {(context.get('roi_velocity_15min') or 0):.1f}%/hr")
            
            # Market Conditions - VERBOSE, demoted to DEBUG
            logger.debug(f"🌐 MARKET CONDITIONS:")
            logger.debug(f"   Volume Profile: {context.get('volume_profile') or 'unknown'}")
            logger.debug(f"   Liquidity Health: {context.get('liquidity_health') or 'unknown'}")
            logger.debug(f"   Volatility Regime: {context.get('volatility_regime') or 'unknown'}")
            
            # Action Scores - VERBOSE, demoted to DEBUG
            logger.debug(f"🎯 ACTION SCORES:")
            for action in actions:
                action_type = (action.get('type') or 'unknown').upper()
                score = action.get('score') or 0
                confidence = action.get('confidence') or 0
                logger.debug(f"   {action_type:8s}: Score={score:.3f}, Confidence={confidence:.3f}")
            
            logger.debug("=" * 80)
            
        except Exception as e:
            logger.error(f"Error logging exit decision context: {e}")
    
    def _select_best_action(self, actions: List[Dict[str, Any]], context: Dict[str, Any]) -> Dict[str, Any]:
        """Select the best action from evaluated options using AI learning + exit threshold"""
        # 📊 LOG COMPREHENSIVE DECISION CONTEXT
        self._log_exit_decision_context(context, actions)
        
        # 🎓 Dec 15, 2025: Apply cohort penalties from exit pattern learning
        cohort_penalty = self._apply_cohort_penalty(context, actions)
        
        # Find hold and exit actions
        hold_action = next((a for a in actions if a['type'] == 'hold'), None)
        exit_actions = [a for a in actions if a['type'] in ['partial', 'full']]
        
        if not hold_action:
            # Fallback: if no hold action found, use old logic
            best_action = max(actions, key=lambda x: x['score'])
        else:
            hold_score = hold_action['score']
            
            # 🚨 ENHANCEMENT #2: Calculate dynamic exit threshold based on context
            # Higher ROI, longer time, more TPs = lower threshold (easier to exit)
            # 🔥 CRITICAL FIX (Nov 24, 2025): Pass exit_score to enable AI Confidence Override
            # This fixes bel disaster where AI had 0.94 exit confidence but 0.55 threshold blocked it
            best_exit_score = max([a['score'] for a in exit_actions], default=0.0)
            context['exit_score'] = best_exit_score  # Add to context for threshold calculation
            
            # 🎓 Dec 15, 2025: Add cohort penalty data to context for threshold adjustment
            if cohort_penalty:
                context['cohort_penalty'] = cohort_penalty
            
            threshold_result = dynamic_exit_threshold.calculate_threshold(context)
            dynamic_threshold = threshold_result['threshold']
            
            # 🎯 EXIT THRESHOLD: Exit action must score significantly higher than hold
            # This prevents premature exits when scores are close (e.g., 0.51 vs 0.49)
            # Now using DYNAMIC threshold instead of fixed 0.40
            valid_exits = [
                a for a in exit_actions 
                if a['score'] > (hold_score + dynamic_threshold)
            ]
            
            if valid_exits:
                # Choose highest scoring exit that meets threshold
                best_action = max(valid_exits, key=lambda x: x['score'])
                logger.info(f"✅ EXIT THRESHOLD PASSED (Enhancement #2 - Nov 20, 2025)")
                logger.info(f"   🎯 {best_action['type'].upper()} Score: {best_action['score']:.3f}")
                logger.info(f"   🛡️ HOLD Score: {hold_score:.3f}")
                logger.info(f"   📊 Dynamic Threshold: {dynamic_threshold:.3f} (vs 0.40 fixed)")
                logger.info(f"   ✅ Gap: {(best_action['score'] - hold_score):.3f} (exceeds {dynamic_threshold:.3f} threshold)")
                logger.info(f"   📍 Threshold Reasoning: {threshold_result['reasoning']}")
                logger.info(f"   🎲 ROI={threshold_result['roi_pct']:.1f}%, Time={threshold_result['time_in_position_minutes']:.0f}m, TPs={threshold_result['tp_count']}")
                logger.info(f"   📍 Exit Reasoning: {best_action.get('reasoning', 'No reasoning')}")
            else:
                # No exit meets threshold - default to hold
                best_action = hold_action
                best_exit_score = max([a['score'] for a in exit_actions]) if exit_actions else 0
                score_gap = best_exit_score - hold_score if exit_actions else 0
                logger.info(f"🛡️ EXIT THRESHOLD NOT MET (Enhancement #2 - Nov 20, 2025) - HOLDING")
                logger.info(f"   📉 Best Exit Score: {best_exit_score:.3f}")
                logger.info(f"   🛡️ HOLD Score: {hold_score:.3f}")
                logger.info(f"   ❌ Gap: {score_gap:.3f} (need: {dynamic_threshold:.3f})")
                logger.info(f"   📊 Dynamic Threshold: {dynamic_threshold:.3f} (vs 0.40 fixed)")
                logger.info(f"   📍 Threshold Reasoning: {threshold_result['reasoning']}")
                logger.info(f"   🎲 ROI={threshold_result['roi_pct']:.1f}%, Time={threshold_result['time_in_position_minutes']:.0f}m, TPs={threshold_result['tp_count']}")
                logger.info(f"   📍 Hold Reasoning: {hold_action.get('reasoning', 'No reasoning')}")
        
        # Add learning from similar historical situations
        historical_context = self._get_similar_historical_contexts(context)
        if historical_context:
            best_action = self._adjust_action_with_historical_learning(best_action, historical_context)
        
        # 🛡️ TECHNICAL EXIT GUARD (Dec 27, 2025)
        # Before finalizing exit, consult the TechnicalExitGuard to check:
        # 1. Support/resistance position
        # 2. Chart patterns (triangles, H&S, etc.)
        # 3. Trendline direction
        # 4. Consecutive TP prevention at support zones
        # 5. Historical pattern matching
        if best_action['type'] in ['partial', 'full']:
            token_address = context.get('token_address', '')
            tp_number = context.get('tp_signals_sent', 0) + 1
            
            verdict = technical_exit_guard.evaluate_exit(
                token_address=token_address,
                context=context,
                tracking_state=None,  # Will use context data
                exit_type=best_action['type'],
                tp_number=tp_number
            )
            
            # Store verdict in context for logging
            context['technical_verdict'] = verdict.to_dict()
            
            if not verdict.allow_exit:
                # Technical analysis blocks exit - override to HOLD
                logger.warning(f"🛡️ TECHNICAL GUARD OVERRIDE: {best_action['type'].upper()} → HOLD")
                logger.warning(f"   Reason: {verdict.reason}")
                
                # Switch to hold action with enhanced reasoning
                if hold_action:
                    blocked_action = best_action['type']
                    hold_action['reasoning'] = (
                        f"🛡️ TECHNICAL GUARD: {blocked_action.upper()} blocked - {verdict.reason}. "
                        f"Pattern: {verdict.pattern_detected or 'none'} ({verdict.pattern_signal}), "
                        f"Support: {verdict.support_status}, Trendline: {verdict.trendline_signal}"
                    )
                    best_action = hold_action
            else:
                # Exit allowed - record TP taken for consecutive TP tracking
                if best_action['type'] == 'partial':
                    technical_exit_guard.record_tp_taken(token_address, tp_number)
                
                logger.info(f"✅ TECHNICAL GUARD APPROVED: {best_action['type'].upper()}")
                logger.info(f"   Reason: {verdict.reason}")
        
        return best_action
    
    def _apply_cohort_penalty(self, context: Dict[str, Any], actions: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
        """
        🎓 Dec 15, 2025: Apply cohort penalties from exit pattern learning
        
        Looks up the current exit pattern in the cohort penalty database and applies
        adjustments if this pattern historically led to "sold too early".
        
        Effects:
        - Boosts HOLD score if cohort has high early_exit_rate
        - Reduces exit scores proportionally to penalty_weight
        - Logs the applied penalty for transparency
        
        Returns cohort penalty data if found, None otherwise
        """
        try:
            from exit_cohort_aggregator import exit_cohort_aggregator
            
            # Build pattern data from context
            # 🔧 Dec 15, 2025 FIX: Align context keys - check both naming conventions
            pattern_data = {
                'rsi': context.get('rsi'),
                'momentum_score': context.get('momentum_score'),
                'trend_direction': context.get('trend_direction'),
                # Handle both naming conventions: distance_from_support_pct and distance_to_support_pct
                'distance_to_support_pct': context.get('distance_from_support_pct') or context.get('distance_to_support_pct'),
                'distance_to_resistance_pct': context.get('distance_from_resistance_pct') or context.get('distance_to_resistance_pct'),
                'market_cap': context.get('current_market_cap') or context.get('market_cap'),
                'exit_type': context.get('pending_exit_type', 'UNKNOWN'),  # What type of exit we're considering
                'hours_held': context.get('time_in_position_minutes', 0) / 60 if context.get('time_in_position_minutes') else None,
            }
            
            # Look up cohort penalty
            cohort_penalty = exit_cohort_aggregator.get_penalty_for_pattern(pattern_data)
            
            if not cohort_penalty:
                return None
            
            # Check if penalty is significant enough to apply
            if cohort_penalty['penalty_weight'] < 0.1:
                logger.debug(f"🎓 Cohort penalty too small ({cohort_penalty['penalty_weight']:.2f}) - not applying")
                return cohort_penalty
            
            # Apply penalty to actions
            penalty_weight = cohort_penalty['penalty_weight']
            early_exit_rate = cohort_penalty['early_exit_rate']
            avg_missed_upside = cohort_penalty['avg_missed_upside']
            threshold_boost = cohort_penalty['threshold_boost_pct']
            
            logger.info(f"🎓 COHORT PENALTY APPLIED (Exit Pattern Learning)")
            logger.info(f"   Cohort: {cohort_penalty['cohort_hash'][:8]}... ({cohort_penalty['sample_size']} samples)")
            logger.info(f"   Early Exit Rate: {early_exit_rate:.0%}")
            logger.info(f"   Avg Missed Upside: {avg_missed_upside:.1f}%")
            logger.info(f"   Penalty Weight: {penalty_weight:.2f}")
            logger.info(f"   Threshold Boost: +{threshold_boost:.0f}%")
            
            # Boost HOLD action score
            for action in actions:
                if action['type'] == 'hold':
                    old_score = action['score']
                    # Boost hold score by penalty weight (max +0.3)
                    hold_boost = min(0.3, penalty_weight * 0.5)
                    action['score'] += hold_boost
                    action['reasoning'] = f"{action.get('reasoning', '')} [COHORT PENALTY: +{hold_boost:.2f} hold boost - {early_exit_rate:.0%} early exits in similar patterns]"
                    logger.info(f"   🛡️ HOLD score boosted: {old_score:.3f} → {action['score']:.3f} (+{hold_boost:.2f})")
                
                elif action['type'] in ['partial', 'full']:
                    old_score = action['score']
                    # Reduce exit score by penalty weight (max -0.2)
                    exit_penalty = min(0.2, penalty_weight * 0.3)
                    action['score'] -= exit_penalty
                    action['reasoning'] = f"{action.get('reasoning', '')} [COHORT PENALTY: -{exit_penalty:.2f} - learned from {early_exit_rate:.0%} early exits]"
                    logger.info(f"   📉 {action['type'].upper()} score reduced: {old_score:.3f} → {action['score']:.3f} (-{exit_penalty:.2f})")
            
            return cohort_penalty
            
        except Exception as e:
            logger.error(f"❌ Failed to apply cohort penalty: {e}")
            return None
    
    def _calculate_optimal_partial_percent(self, context: Dict[str, Any]) -> float:
        """
        Calculate optimal exit percentage using tiered allocation curve
        Integrates: dump depth prediction + recovery potential + historical learning
        
        🚨 CRITICAL: This function is for PARTIAL exits only - NEVER return 100%!
        100% exits should use action_type='full', not 'partial'
        """
        # 🚨 EMERGENCY OVERRIDE: Liquidity removal / rug pull (FIXED: Check actual LP DELTAS, not just == 0)
        # NOTE: Even for emergencies, partial exits max out at 85% to leave room for slippage/recovery
        # A TRUE rug pull (liquidity = 0) should trigger action_type='full', not 'partial'
        current_liquidity = context.get('current_liquidity', 0)
        entry_liquidity = context.get('entry_liquidity', 0)
        base_percent = 50.0  # Default partial exit percentage
        
        # CRITICAL FIX: Only trigger rug alert if liquidity ACTUALLY DROPPED >60%
        # Don't trigger on API errors or missing data (current_liquidity == 0 doesn't mean rug!)
        if entry_liquidity > 0 and current_liquidity > 0:
            liquidity_drop_pct = ((entry_liquidity - current_liquidity) / entry_liquidity) * 100
            if liquidity_drop_pct > 60:
                # REAL rug pull: >60% liquidity removal
                logger.error(f"🚨 RUG PULL: Liquidity dropped {liquidity_drop_pct:.1f}% (${entry_liquidity:,.0f} → ${current_liquidity:,.0f})")
                base_percent = 85.0
        # NOTE: Removed false trigger on current_liquidity == 0 (API errors aren't rugs!)
        # 🚨 ATH DUMP OVERRIDE - Only on SEVERE dumps (>40%), not normal volatility
        # Research: -20% to -50% dips are NORMAL memecoin volatility, don't panic!
        elif context.get('dump_from_ath_pct', 0) > 60:
            # RUG PULL TERRITORY: >60% dump from ATH = likely rug
            logger.error(f"🚨 RUG PULL ALERT: {context.get('dump_from_ath_pct', 0):.1f}% dump from ATH - base 85%")
            base_percent = 85.0
        elif context.get('dump_from_ath_pct', 0) > 40:
            # SEVERE dump (>40%) - aggressive exit
            logger.warning(f"⚠️ SEVERE DUMP: {context.get('dump_from_ath_pct', 0):.1f}% dump from ATH - base 75%")
            base_percent = 75.0
        else:
            # Normal conditions - use tiered allocation curve
            # === STAGE 1: Query Historical Learning ===
            historical_profile = exit_learning_analyzer.find_similar_exits(context)
            
            # === STAGE 2: Predict Dump Depth ===
            dump_severity, dump_confidence, dump_details = dump_depth_predictor.predict_dump_depth(
                context, historical_profile
            )
            expected_dump_pct = dump_details.get('expected_dump_pct', 25.0)
            
            # === STAGE 3: Score Recovery Potential ===
            recovery_potential = recovery_potential_scorer.score_recovery_potential(
                context, historical_profile
            )
            
            # === STAGE 4: Tiered Exit Allocation Curve ===
            # Map (dump_severity, recovery_potential) → exit percentage
            
            if dump_severity == DumpSeverity.SEVERE:
                # SEVERE dump expected (>35%)
                if recovery_potential < 0.3:
                    # Severe dump + low recovery = FULL EXIT
                    base_percent = 85.0
                    logger.warning(f"🔴 SEVERE DUMP + LOW RECOVERY: {expected_dump_pct:.0f}% dump expected, {recovery_potential:.0%} recovery - exiting {base_percent:.0f}%")
                elif recovery_potential < 0.5:
                    # Severe dump + moderate recovery = LARGE EXIT
                    base_percent = 70.0
                    logger.warning(f"🟠 SEVERE DUMP + MODERATE RECOVERY: {expected_dump_pct:.0f}% dump expected - exiting {base_percent:.0f}%")
                else:
                    # Severe dump + high recovery = SIGNIFICANT EXIT
                    base_percent = 55.0
                    logger.info(f"🟡 SEVERE DUMP + HIGH RECOVERY: {expected_dump_pct:.0f}% dump expected but recovery likely - exiting {base_percent:.0f}%")
            
            elif dump_severity == DumpSeverity.MEDIUM:
                # MEDIUM dump expected (15-35%)
                if recovery_potential < 0.3:
                    # Medium dump + low recovery = LARGE EXIT
                    base_percent = 60.0
                    logger.info(f"🟠 MEDIUM DUMP + LOW RECOVERY: {expected_dump_pct:.0f}% dump expected - exiting {base_percent:.0f}%")
                elif recovery_potential < 0.5:
                    # Medium dump + moderate recovery = MODERATE EXIT
                    base_percent = 45.0
                    logger.info(f"🟡 MEDIUM DUMP + MODERATE RECOVERY: {expected_dump_pct:.0f}% dump expected - exiting {base_percent:.0f}%")
                else:
                    # Medium dump + high recovery = BALANCED EXIT
                    base_percent = 30.0
                    logger.info(f"🟢 MEDIUM DUMP + HIGH RECOVERY: {expected_dump_pct:.0f}% dump expected but strong recovery - exiting {base_percent:.0f}%")
            
            else:  # DumpSeverity.MINOR
                # MINOR dump expected (0-15%)
                if recovery_potential < 0.3:
                    # Minor dump + low recovery = MODERATE EXIT
                    base_percent = 40.0
                    logger.info(f"🟡 MINOR DUMP + LOW RECOVERY: {expected_dump_pct:.0f}% dip expected - exiting {base_percent:.0f}%")
                elif recovery_potential < 0.5:
                    # Minor dump + moderate recovery = SMALL EXIT
                    base_percent = 25.0
                    logger.info(f"🟢 MINOR DUMP + MODERATE RECOVERY: {expected_dump_pct:.0f}% dip expected - exiting {base_percent:.0f}%")
                else:
                    # Minor dump + high recovery = MINIMAL EXIT
                    base_percent = 15.0
                    logger.info(f"🟢 MINOR DUMP + HIGH RECOVERY: {expected_dump_pct:.0f}% dip expected, strong recovery likely - exiting {base_percent:.0f}%")
            
            # === STAGE 5: Store Decision Evidence ===
            # Cache evidence for DecisionEvidence creation
            context['_decision_evidence'] = {
                'dump_severity': dump_severity.value,
                'expected_dump_pct': expected_dump_pct,
                'recovery_potential': recovery_potential,
                'dump_confidence': dump_confidence,
                'historical_profile': historical_profile,
                'dump_details': dump_details
            }
        
        # 🎯 CRITICAL FIX: Partial exits should be true partials, not full exits
        # For PARTIAL exit action, cap at reasonable partial percentages
        # Full exits (100%) should use the 'full' action type, not 'partial'
        
        # Calculate position-aware exit based on TP number
        tp_signals_sent = context.get('tp_signals_sent', 0)
        
        # Apply stricter bounds for partial exits to ensure we're actually doing partials
        if tp_signals_sent == 0:
            # First TP: Exit 25-50% maximum (keep majority of position)
            final_percent = max(25.0, min(50.0, base_percent))
        elif tp_signals_sent == 1:
            # Second TP: Exit 30-60% of REMAINING (which is ~20-40% of original if first was 33%)
            final_percent = max(30.0, min(60.0, base_percent))
        else:
            # Third TP: Can exit larger portion of remaining
            final_percent = max(40.0, min(85.0, base_percent))
        
        logger.info(f"🎯 FINAL EXIT PERCENTAGE: {final_percent:.0f}% of current position (TP #{tp_signals_sent + 1}/3, tiered allocation curve)")
        
        return final_percent
    
    def _generate_hold_reasoning(self, context: Dict[str, Any]) -> str:
        """Generate reasoning for hold decision"""
        current_roi = context.get('current_roi', 0)
        momentum = context.get('momentum_score', 0.5)
        trend_strength = context.get('trend_strength', 0.5)
        
        reasons = []
        
        if momentum > 0.7:
            reasons.append("strong momentum continues")
        if trend_strength > 0.6:
            reasons.append("trend remains strong")
        if current_roi < 30:
            reasons.append("early in potential move")
            
        if not reasons:
            reasons.append("no clear exit signals")
            
        return f"Hold position: {', '.join(reasons)}. ROI: +{current_roi:.1f}%"
    
    def _should_suggest_moon_bag(self, context: Dict[str, Any]) -> bool:
        """Detect if moon bag strategy is warranted on final TP"""
        tp_signals_sent = context.get('tp_signals_sent', 0)
        
        # Only consider moon bag on 3rd TP
        if tp_signals_sent != 2:
            return False
            
        # Check upside indicators
        momentum = context.get('momentum_score', 0)
        social_momentum = context.get('social_momentum', 0)
        trend_strength = context.get('trend_strength', 0)
        roi_velocity_5min = context.get('roi_velocity_5min', 0)
        
        # Strong upside indicators suggest moon bag
        strong_indicators = 0
        
        if momentum > 0.7:  # Strong momentum
            strong_indicators += 1
        if social_momentum > 70:  # High social activity
            strong_indicators += 1
        if trend_strength > 0.7:  # Strong bullish trend
            strong_indicators += 1
        if roi_velocity_5min and roi_velocity_5min > 5:  # Positive velocity
            strong_indicators += 1
            
        # Suggest moon bag if 2+ strong indicators
        return strong_indicators >= 2
    
    def _generate_partial_exit_reasoning(self, context: Dict[str, Any], percent: float) -> str:
        """Generate reasoning for partial exit"""
        current_roi = context.get('current_roi', 0)
        reversal_risk = context.get('reversal_signals', {}).get('reversal_risk', 'low')
        volatility = context.get('volatility_regime', 'low')
        resistance = context.get('resistance_proximity', 'clear')
        tp_position = context.get('tp_position', '1/3')
        
        # ATH metrics
        is_dumping_from_ath = context.get('is_dumping_from_ath', False)
        dump_from_ath_pct = context.get('dump_from_ath_pct', 0)
        ath_roi = context.get('ath_roi', 0)
        
        reasons = []
        
        # 🔧 CRITICAL FIX: Don't say "TP" (Take Profit) when ROI is negative!
        # "TP X/3" on a losing position is confusing and incorrect
        # Use "Cut loss" for negative ROI, "TP X/3" for positive ROI
        if current_roi >= 0:
            # Positive ROI - this is a Take Profit
            reasons.append(f"TP {tp_position}")
            
            # 🌙 Moon Bag Advisory (Only on 3rd TP and when in profit)
            if self._should_suggest_moon_bag(context):
                reasons.append("💼 MOON BAG: Consider keeping remainder for potential moonshot")
        else:
            # Negative ROI - this is a Cut Loss, NOT a Take Profit!
            reasons.append(f"Cut loss")
        
        # ATH dump detection
        # ATH dump detection - MEMECOIN-AWARE (partial exit messaging)
        if is_dumping_from_ath:
            if dump_from_ath_pct > 60:
                reasons.append(f"🚨 RUG PULL: -{dump_from_ath_pct:.1f}% from ATH ({ath_roi:.0f}%)")
            elif dump_from_ath_pct > 40:
                reasons.append(f"🚨 SEVERE DUMP: -{dump_from_ath_pct:.1f}% from ATH ({ath_roi:.0f}%)")
            elif dump_from_ath_pct > 25:
                reasons.append(f"⚠️ ATH DUMP: -{dump_from_ath_pct:.1f}% from ATH ({ath_roi:.0f}%)")
            elif dump_from_ath_pct > 15:
                reasons.append(f"dump from ATH: -{dump_from_ath_pct:.1f}%")
        
        if reversal_risk in ['moderate', 'high']:
            reasons.append(f"{reversal_risk} reversal risk")
        if volatility == 'high':
            reasons.append("high volatility regime")
        if resistance in ['significant_resistance', 'major_resistance']:
            reasons.append(f"approaching {resistance.replace('_', ' ')}")
        if current_roi > 100:
            reasons.append("substantial gains achieved")
            
        if len(reasons) == 1:  # Only TP position, add generic reason
            reasons.append("prudent risk management")
        
        # Format ROI with proper +/- sign
        roi_sign = "+" if current_roi >= 0 else ""
        return f"Take {percent:.0f}% profits: {', '.join(reasons)}. Current ROI: {roi_sign}{current_roi:.1f}%"
    
    def _generate_full_exit_reasoning(self, context: Dict[str, Any]) -> str:
        """Generate reasoning for full exit"""
        current_roi = context.get('current_roi', 0)
        reversal_risk = context.get('reversal_signals', {}).get('reversal_risk', 'low')
        
        # ATH metrics
        is_dumping_from_ath = context.get('is_dumping_from_ath', False)
        dump_from_ath_pct = context.get('dump_from_ath_pct', 0)
        ath_roi = context.get('ath_roi', 0)
        
        reasons = []
        
        # ATH dump detection - MEMECOIN-AWARE messaging
        if is_dumping_from_ath:
            if dump_from_ath_pct > 60:
                reasons.append(f"🚨 RUG PULL: -{dump_from_ath_pct:.1f}% from ATH ({ath_roi:.0f}%)")
            elif dump_from_ath_pct > 40:
                reasons.append(f"🚨 SEVERE ATH DUMP: -{dump_from_ath_pct:.1f}% from ATH ({ath_roi:.0f}%)")
            elif dump_from_ath_pct > 25:
                reasons.append(f"⚠️ Moderate dump: -{dump_from_ath_pct:.1f}% from ATH ({ath_roi:.0f}%)")
            # else: <25% is normal, don't mention it as a concern
        
        if reversal_risk == 'high':
            reasons.append("high reversal risk detected")
        
        # FIX: Use correct key 'trend_direction' from context
        chart_trend = context.get('trend_direction', 'unknown')
        if chart_trend == 'death_spiral':
            reasons.append("death spiral pattern")
        elif chart_trend == 'bearish':
            reasons.append("bearish trend confirmed")
            
        if not reasons:
            reasons.append("risk management")
        
        # Format ROI with proper +/- sign
        roi_sign = "+" if current_roi >= 0 else ""
        return f"Full exit: {', '.join(reasons)}. Final ROI: {roi_sign}{current_roi:.1f}%"
    
    def _assess_partial_exit_risk(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Assess risk of partial exit"""
        momentum = context.get('momentum_score', 0.5)
        
        if momentum > 0.7:
            risk_level = 'moderate'  # Might miss more upside
        else:
            risk_level = 'low'
            
        return {
            'risk_level': risk_level,
            'upside_risk': momentum > 0.7,
            'downside_protection': True
        }
    
    def _classify_recovery(self, recovery_score: float) -> str:
        """Classify recovery potential score into categories"""
        if recovery_score >= 0.7:
            return 'HIGH'
        elif recovery_score >= 0.5:
            return 'MODERATE'
        elif recovery_score >= 0.3:
            return 'LOW'
        else:
            return 'VERY_LOW'
    
    def _classify_market_state(self, context: Dict[str, Any]) -> str:
        """Classify current market state for decision evidence"""
        # Check for rug pull
        if context.get('current_liquidity', 0) == 0:
            return 'rug_pull'
        
        # Check for ATH dump (MEMECOIN-AWARE thresholds)
        if context.get('is_dumping_from_ath', False):
            dump_pct = context.get('dump_from_ath_pct', 0)
            if dump_pct > 60:
                return 'rug_pull'
            elif dump_pct > 40:
                return 'severe_ath_dump'
            elif dump_pct > 25:
                return 'ath_correction'
            # else: <25% is normal volatility, not a concerning scenario
        
        # Check reversal risk
        reversal_risk = context.get('reversal_signals', {}).get('reversal_risk', 'low')
        mtf_reversal = context.get('multi_timeframe_reversal', {})
        
        if reversal_risk == 'high' and mtf_reversal.get('reversal_confirmed', False):
            return 'exhaustion_top'
        elif reversal_risk == 'moderate':
            return 'moderate_correction'
        
        # Check momentum
        momentum = context.get('momentum_score', 0.5)
        trend_strength = context.get('trend_strength', 0.5)
        
        if momentum > 0.7 and trend_strength > 0.6:
            return 'strong_uptrend'
        elif momentum > 0.5:
            return 'healthy_correction'
        else:
            return 'weakening_trend'
    
    def _create_hold_decision(self, reasoning: str, pattern_analysis: Optional[Dict[str, Any]] = None) -> ExitDecision:
        """Create default hold decision"""
        return ExitDecision(
            action_type='hold',
            percent_to_exit=0,
            reasoning=reasoning,
            pattern_analysis=pattern_analysis,  # Include for database persistence
            confidence=0.5,
            technical_context={},
            risk_assessment={'risk_level': 'unknown'},
            potential_upside=0.5,
            decision_timestamp=time.time(),
            exit_score_result=None  # No Smart Exit AI data for hold decisions
        )
    
    def _log_decision(self, decision: ExitDecision, token_data: Dict[str, Any], tracking_state, context: Dict[str, Any]):
        """Log decision for learning - saves to production database for AI learning"""
        try:
            # 💾 SAVE TO PRODUCTION DATABASE (primary storage for AI learning)
            self._save_decision_to_database(decision, token_data, tracking_state, context)
            
            # 🔄 BACKWARDS COMPATIBILITY: Also append to in-memory list for existing learning functions
            # TODO: Migrate all learning functions to query database directly, then remove this
            decision_record = {
                'decision': asdict(decision),
                'token_context': {
                    'symbol': token_data.get('symbol', 'UNKNOWN'),
                    'address': token_data.get('address', ''),
                    'entry_price': getattr(tracking_state, 'entry_price', 0),
                    'current_price': getattr(tracking_state, 'current_price', 0),
                    'market_cap': token_data.get('current_market_cap', getattr(tracking_state, 'current_market_cap', 0)),
                    'entry_market_cap': token_data.get('entry_market_cap', getattr(tracking_state, 'entry_market_cap', 0)),
                    'liquidity': token_data.get('liquidity', 0),
                    'trend_direction': token_data.get('chart_momentum', 'unknown')
                },
                'tracking_state': {
                    'entry_time': getattr(tracking_state, 'entry_time', 0),
                    'current_roi': getattr(tracking_state, 'current_roi_pct', 0),
                    'max_roi': getattr(tracking_state, 'max_roi_pct', 0),
                    'drawdown': getattr(tracking_state, 'drawdown_from_peak_pct', 0)
                },
                'decision_timestamp': time.time()
            }
            self.decisions_history.append(decision_record)
            
            # Keep only last 100 decisions in memory (reduce memory footprint)
            if len(self.decisions_history) > 100:
                self.decisions_history = self.decisions_history[-100:]
            
            logger.info(f"🧠 AI Decision: {decision.action_type} - {decision.reasoning[:100]}")
            
        except Exception as e:
            logger.error(f"Error logging decision: {e}")
    
    def _get_similar_historical_contexts(self, current_context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Find similar historical contexts for learning - queries database first"""
        # Simplified similarity search - can be enhanced with ML techniques
        similar = []
        current_roi = current_context.get('current_roi', 0)
        
        # Get recent decisions from database (with fallback to in-memory)
        recent_decisions = self._get_decisions_for_learning(limit=20)
        
        for record in recent_decisions:
            historical_roi = record.get('tracking_state', {}).get('current_roi', 0)
            if abs(historical_roi - current_roi) < 30:  # Similar ROI range
                similar.append(record)
        
        return similar
    
    def _adjust_action_with_historical_learning(self, action: Dict[str, Any], historical_contexts: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Adjust action based on historical learning"""
        # This is where we can implement more sophisticated learning
        # For now, just log that we're considering historical context
        if historical_contexts:
            logger.info(f"🧠 Considering {len(historical_contexts)} similar historical contexts")
            
        return action
    
    def _find_similar_hold_patterns(self, context: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Find similar historical hold patterns to learn from - queries database first"""
        try:
            current_roi = context.get('current_roi', 0)
            trend = context.get('trend_direction', 'unknown')
            
            similar_holds = []
            
            # Get recent hold decisions from database (with fallback to in-memory)
            recent_holds = self._get_decisions_for_learning(limit=200, action_type='hold')
            
            for record in recent_holds:
                decision = record.get('decision', {})
                if decision.get('action_type') != 'hold':
                    continue
                    
                hist_roi = record.get('tracking_state', {}).get('current_roi', 0)
                # Use stored trend from token_context
                hist_trend = record.get('token_context', {}).get('trend_direction', 'unknown')
                
                # Similar ROI range (±20%) and similar trend
                if abs(hist_roi - current_roi) < 20:
                    # Accept if trends match or if either is unknown
                    if trend == hist_trend or trend == 'unknown' or hist_trend == 'unknown':
                        similar_holds.append(record)
            
            if not similar_holds:
                return None
            
            # Calculate success rate: did holding lead to higher ROI?
            # Use max_roi as proxy for "what happened next"
            success_count = 0
            for hold_record in similar_holds:
                hist_current_roi = hold_record.get('tracking_state', {}).get('current_roi', 0)
                hist_max_roi = hold_record.get('tracking_state', {}).get('max_roi', 0)
                
                # Success if max ROI exceeded current by 10%+ (holding paid off)
                if hist_max_roi > hist_current_roi + 10:
                    success_count += 1
            
            success_rate = success_count / len(similar_holds) if similar_holds else 0.5
            
            logger.info(f"🧠 Found {len(similar_holds)} similar hold patterns, success rate: {success_rate:.1%}")
            
            return {
                'success_rate': success_rate,
                'pattern_count': len(similar_holds)
            }
            
        except Exception as e:
            logger.error(f"Error finding similar hold patterns: {e}")
            return None
    
    def _find_similar_partial_exit_patterns(self, context: Dict[str, Any], current_roi: float) -> Optional[Dict[str, Any]]:
        """Find similar successful partial exit patterns - queries database first"""
        try:
            similar_exits = []
            
            # Get recent partial exit decisions from database (with fallback to in-memory)
            recent_partials = self._get_decisions_for_learning(limit=100, action_type='partial')
            
            for record in recent_partials:
                decision = record.get('decision', {})
                if decision.get('action_type') != 'partial':
                    continue
                
                hist_roi = record.get('tracking_state', {}).get('current_roi', 0)
                hist_max_roi = record.get('tracking_state', {}).get('max_roi', 0)
                
                # Similar ROI range (±25%)
                if abs(hist_roi - current_roi) < 25:
                    similar_exits.append({
                        'exit_roi': hist_roi,
                        'max_roi': hist_max_roi,
                        'success': hist_max_roi <= hist_roi + 10  # Exited near top
                    })
            
            if not similar_exits:
                return None
            
            # Calculate average successful exit ROI
            successful_exits = [e for e in similar_exits if e['success']]
            if not successful_exits:
                return None
                
            avg_exit_roi = sum(e['exit_roi'] for e in successful_exits) / len(successful_exits)
            match_strength = len(successful_exits) / len(similar_exits)
            
            return {
                'avg_exit_roi': avg_exit_roi,
                'match_strength': match_strength,
                'pattern_count': len(successful_exits)
            }
            
        except Exception as e:
            logger.error(f"Error finding partial exit patterns: {e}")
            return None
    
    def _find_reversal_patterns_at_roi(self, current_roi: float) -> Optional[Dict[str, Any]]:
        """Find where similar tokens reversed from current ROI level - queries database first"""
        try:
            reversals = []
            
            # Get recent decisions from database (with fallback to in-memory)
            recent_decisions = self._get_decisions_for_learning(limit=100)
            
            for record in recent_decisions:
                hist_current_roi = record.get('tracking_state', {}).get('current_roi', 0)
                hist_max_roi = record.get('tracking_state', {}).get('max_roi', 0)
                hist_drawdown = record.get('tracking_state', {}).get('drawdown', 0)
                
                # Was this token near current ROI at peak before reversal?
                if hist_max_roi > current_roi * 0.9 and hist_max_roi < current_roi * 1.1:
                    if hist_drawdown > 20:  # Significant reversal
                        reversals.append({
                            'peak_roi': hist_max_roi,
                            'reversal_size': hist_drawdown
                        })
            
            if not reversals:
                return None
            
            # Calculate reversal likelihood
            reversal_likelihood = min(1.0, len(reversals) / 10)  # More reversals = higher risk
            
            return {
                'reversal_likelihood': reversal_likelihood,
                'reversal_count': len(reversals)
            }
            
        except Exception as e:
            logger.error(f"Error finding reversal patterns: {e}")
            return None
    
    def _find_similar_full_exit_patterns(self, context: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Find similar full exit patterns and their success - queries database first"""
        try:
            reversal_risk = context.get('reversal_signals', {}).get('reversal_risk', 'low')
            current_roi = context.get('current_roi', 0)
            
            similar_full_exits = []
            
            # Get recent full exit decisions from database (with fallback to in-memory)
            recent_full_exits = self._get_decisions_for_learning(limit=100, action_type='full')
            
            for record in recent_full_exits:
                decision = record.get('decision', {})
                if decision.get('action_type') != 'full':
                    continue
                
                hist_roi = record.get('tracking_state', {}).get('current_roi', 0)
                hist_max_roi = record.get('tracking_state', {}).get('max_roi', 0)
                hist_risk = decision.get('technical_context', {}).get('reversal_signals', {}).get('reversal_risk', 'low')
                
                # Similar risk profile and ROI
                if hist_risk == reversal_risk and abs(hist_roi - current_roi) < 30:
                    # Success if exited near peak (within 15%)
                    success = hist_max_roi <= hist_roi + 15
                    similar_full_exits.append({
                        'exit_roi': hist_roi,
                        'success': success
                    })
            
            if not similar_full_exits:
                return None
            
            success_count = sum(1 for e in similar_full_exits if e['success'])
            success_rate = success_count / len(similar_full_exits)
            
            return {
                'success_rate': success_rate,
                'pattern_count': len(similar_full_exits)
            }
            
        except Exception as e:
            logger.error(f"Error finding full exit patterns: {e}")
            return None
    
    def load_historical_decisions(self):
        """
        Load historical decisions for learning - queries database first
        Maintains backwards compatibility with JSON files
        """
        try:
            # Try loading from database first (preferred)
            db_decisions = self._query_recent_decisions_from_database(limit=200)
            
            if db_decisions:
                self.decisions_history = db_decisions
                logger.info(f"📚 Loaded {len(self.decisions_history)} historical exit decisions from database")
                return
            
            # Fallback to JSON file (backwards compatibility)
            decisions_file = "data/ai_exit_decisions.json"
            if os.path.exists(decisions_file):
                with open(decisions_file, 'r') as f:
                    self.decisions_history = json.load(f)
                logger.info(f"📚 Loaded {len(self.decisions_history)} historical exit decisions from JSON file")
            else:
                self.decisions_history = []
                logger.info("📚 No historical decisions found - starting fresh")
                
        except Exception as e:
            logger.error(f"Error loading decisions history: {e}")
            self.decisions_history = []
    
    def _load_passive_learning_data(self) -> List[Dict[str, Any]]:
        """
        Load post-exit learning data from database AND passive learning tracker.
        This data shows what happened to tokens AFTER we exited - crucial for learning if exits were too early/late.
        
        🆕 Dec 15, 2025: Added database loading for passive_learning_states table.
        The AI now learns from "sold too early" mistakes like Dumplings (+100% exit → +250% potential).
        """
        learning_outcomes = []
        db_loaded_count = 0
        
        try:
            # 🆕 PRIMARY: Load from database (passive_learning_states table)
            try:
                from models import app, db, PassiveLearningState
                
                with app.app_context():
                    # Query all passive learning records with exit data
                    passive_records = db.session.query(PassiveLearningState).filter(
                        PassiveLearningState.max_roi_after_exit.isnot(None)
                    ).all()
                    
                    for record in passive_records:
                        exit_roi = record.exit_roi_pct or 0
                        max_roi_after = record.max_roi_after_exit or 0
                        missed_upside = max_roi_after - exit_roi if max_roi_after > exit_roi else 0
                        
                        # 🎯 Classify exit quality based on missed upside
                        # If we could have made 50%+ more by holding, we sold too early
                        if missed_upside >= 50:
                            exit_quality = 'sold_too_early'
                        elif missed_upside >= 20:
                            exit_quality = 'sold_slightly_early'
                        elif max_roi_after < exit_roi * 0.5:
                            exit_quality = 'sold_perfectly'  # Token dumped after we sold
                        else:
                            exit_quality = 'sold_ok'
                        
                        outcome = {
                            'address': record.address,
                            'symbol': record.symbol,
                            'name': record.name,
                            'exit_roi_pct': exit_roi,
                            'exit_market_cap': record.exit_market_cap,
                            'peak_mc_after_exit': record.peak_mc_after_exit or 0,
                            'max_roi_after_exit': max_roi_after,
                            'missed_upside_pct': missed_upside,
                            'exit_quality': exit_quality,
                            'learning_outcome': record.learning_outcome or exit_quality,
                            'exit_reason': record.exit_reason,
                            'data_source': 'database'
                        }
                        learning_outcomes.append(outcome)
                        db_loaded_count += 1
                    
                    if db_loaded_count > 0:
                        sold_too_early = sum(1 for o in learning_outcomes if o.get('exit_quality') == 'sold_too_early')
                        sold_perfectly = sum(1 for o in learning_outcomes if o.get('exit_quality') == 'sold_perfectly')
                        logger.info(f"🎓 [DATABASE] Loaded {db_loaded_count} passive learning records")
                        logger.info(f"   ⚠️ Sold too early: {sold_too_early} times (missed 50%+ upside)")
                        logger.info(f"   ✅ Sold perfectly: {sold_perfectly} times (token dumped after)")
                        
            except Exception as e:
                logger.warning(f"⚠️ Could not load passive learning from database: {e}")
            
            # FALLBACK: Load from passive learning directory (JSON files for each token)
            learning_dir = "data/passive_learning"
            json_loaded_count = 0
            seen_addresses = {o.get('address') for o in learning_outcomes}
            
            if os.path.exists(learning_dir):
                for filename in os.listdir(learning_dir):
                    if filename.endswith('.json'):
                        filepath = os.path.join(learning_dir, filename)
                        try:
                            with open(filepath, 'r') as f:
                                outcome = json.load(f)
                                # Only add if not already loaded from database
                                if outcome.get('address') not in seen_addresses:
                                    outcome['data_source'] = 'json_file'
                                    learning_outcomes.append(outcome)
                                    json_loaded_count += 1
                        except Exception as e:
                            logger.error(f"Error loading {filename}: {e}")
                
                if json_loaded_count > 0:
                    logger.info(f"🎓 [FILES] Added {json_loaded_count} passive learning outcomes from JSON files")
            
            logger.info(f"🎓 TOTAL: {len(learning_outcomes)} passive learning outcomes loaded for exit AI")
            return learning_outcomes
            
        except Exception as e:
            logger.error(f"Error loading passive learning data: {e}")
            return []
    
    def _get_strategic_exit_threshold(self, context: Dict[str, Any], tracking_state) -> float:
        """
        🎓 Use passive learning data to determine optimal minimum ROI threshold.
        Learns from past exits: if we've exited too early historically, raise the threshold.
        """
        # Get current position context
        tp_signals_sent = context.get('tp_signals_sent', 0)
        momentum_score = context.get('momentum_score', 0.5)
        trend_strength = context.get('trend_strength', 0.5)
        
        # Base thresholds for each TP position (conservative starting points)
        BASE_THRESHOLDS = {
            0: 30,   # TP1: Wait for at least +30% ROI
            1: 60,   # TP2: Wait for at least +60% ROI
            2: 100,  # TP3: Wait for at least +100% ROI
        }
        
        base_threshold = BASE_THRESHOLDS.get(tp_signals_sent, 30)
        
        # 🎓 AI LEARNING: Analyze passive learning outcomes to adjust threshold
        if len(self.passive_learning_outcomes) >= 3:
            # Find similar exits that were too early
            early_exits = []
            for outcome in self.passive_learning_outcomes:
                if outcome.get('learning_outcome') == 'sold_too_early':
                    exit_roi = outcome.get('exit_roi_pct', 0)
                    peak_after_exit = outcome.get('peak_mc_after_exit', 0)
                    exit_mc = outcome.get('exit_market_cap', 1)
                    
                    if peak_after_exit > exit_mc:
                        missed_upside_pct = ((peak_after_exit / exit_mc) - 1) * 100
                        early_exits.append({
                            'exit_roi': exit_roi,
                            'missed_upside': missed_upside_pct
                        })
            
            # If we have consistent pattern of early exits, raise threshold
            if len(early_exits) >= 2:
                avg_early_exit_roi = sum(e['exit_roi'] for e in early_exits) / len(early_exits)
                avg_missed_upside = sum(e['missed_upside'] for e in early_exits) / len(early_exits)
                
                if avg_missed_upside > 50:  # Consistently missing 50%+ upside
                    # Raise threshold above historical early exit level
                    adjusted_threshold = max(base_threshold, avg_early_exit_roi * 1.5)
                    logger.info(f"🎓 AI Learning: Raising exit threshold to +{adjusted_threshold:.0f}% (learned from {len(early_exits)} early exits, avg missed: +{avg_missed_upside:.0f}%)")
                    return adjusted_threshold
        
        # If strong momentum, wait longer (don't exit into a pump)
        if momentum_score > 0.7 and trend_strength > 0.6:
            adjusted_threshold = base_threshold * 1.2
            logger.info(f"🚀 Strong momentum detected - raising exit threshold to +{adjusted_threshold:.0f}%")
            return adjusted_threshold
        
        logger.info(f"📊 Using base exit threshold: +{base_threshold:.0f}% (TP {tp_signals_sent + 1}/3)")
        return base_threshold
    
    def _save_decision_to_database(self, decision: ExitDecision, token_data: Dict[str, Any], tracking_state, context: Dict[str, Any]):
        """
        Save AI exit decision to production database
        Uses separate module to avoid circular import (app.py → models.py → this file)
        """
        token_symbol = token_data.get('symbol', 'UNKNOWN')
        
        try:
            # 🔍 LOG: Attempting database save
            logger.info(f"[DB] 📝 Attempting to save AI decision for {token_symbol} ({decision.action_type})")
            
            # Import from separate module (NO CIRCULAR DEPENDENCY)
            from ai_decision_database_queries import save_ai_decision_to_database
            
            logger.info(f"[DB] ✅ Import successful - module loaded")
            
            # Calculate time in trade
            entry_time = getattr(tracking_state, 'entry_time', time.time())
            time_in_trade_hours = (time.time() - entry_time) / 3600
            
            # Get scores from decision evidence if available
            exit_score = None
            hold_score = None
            score_gap = None
            threshold_required = None
            threshold_met = False
            ai_confidence_override = False
            
            if decision.exit_score_result:
                exit_score = decision.exit_score_result.get('best_exit_score', 0)
                hold_score = decision.exit_score_result.get('hold_score', 0)
                score_gap = decision.exit_score_result.get('score_gap', 0)
                threshold_info = decision.exit_score_result.get('threshold_info', {})
                threshold_required = threshold_info.get('threshold_used', 0)
                threshold_met = decision.exit_score_result.get('should_exit', False)
                ai_confidence_override = threshold_info.get('ai_confidence_override_triggered', False)
            
            # Build decision data dict for separate module
            decision_data = {
                # Token identification
                'token_address': token_data.get('address', ''),
                'token_symbol': token_symbol,
                'token_name': token_data.get('name', ''),
                
                # Decision output
                'action_type': decision.action_type,
                'percent_to_exit': decision.percent_to_exit,
                'reasoning': decision.reasoning[:500] if decision.reasoning else '',
                'confidence': decision.confidence,
                
                # Scores that led to decision
                'exit_score': exit_score,
                'hold_score': hold_score,
                'score_gap': score_gap,
                'threshold_required': threshold_required,
                'threshold_met': threshold_met,
                'ai_confidence_override': ai_confidence_override,
                
                # Position context at decision time
                'current_roi': getattr(tracking_state, 'current_roi_pct', 0),
                'max_roi_achieved': getattr(tracking_state, 'max_roi_pct', 0),
                'drawdown_from_peak': getattr(tracking_state, 'drawdown_from_peak_pct', 0),
                'time_in_trade_hours': time_in_trade_hours,
                'tp_signals_sent': getattr(tracking_state, 'tp_signals_count', 0),
                
                # Technical context
                'trend_direction': token_data.get('chart_momentum', 'unknown'),
                'momentum_score': context.get('momentum_score', 0.5),
                'roi_velocity_5min': context.get('roi_velocity_5min', 0),
                
                # Market context
                'current_price': getattr(tracking_state, 'current_price', 0),
                'entry_price': getattr(tracking_state, 'entry_price', 0),
                'market_cap': token_data.get('current_market_cap', 0),
                'liquidity': token_data.get('liquidity', 0),
                
                # 🔥 NEW: Danger Index data (Nov 26, 2025) - CRITICAL for AI learning!
                'danger_index': context.get('danger_index', 0),
                'danger_level': context.get('danger_level', 'unknown'),
                
                # Danger Index component scores (for learning which signals matter)
                'velocity_danger': context.get('danger_components', {}).get('velocity_danger', 0),
                'support_danger': context.get('danger_components', {}).get('support_danger', 0),
                'reversal_danger': context.get('danger_components', {}).get('reversal_danger', 0),
                'liquidity_danger': context.get('danger_components', {}).get('liquidity_danger', 0),
                'volume_danger': context.get('danger_components', {}).get('volume_danger', 0),
                'social_danger': context.get('danger_components', {}).get('social_danger', 0),
                'risk_danger': context.get('danger_components', {}).get('risk_danger', 0),
                
                # 🔥 NEW: Support/Resistance data (explicit chart levels)
                'support_level': context.get('support_level', 0),
                'resistance_level': context.get('resistance_level', 0),
                'support_strength': context.get('support_strength', 'unknown'),
                'support_proximity': context.get('support_proximity', 'unknown'),
                'support_break_detected': context.get('support_break_detected', False),
                
                # 🔥 NEW: Extended velocity/acceleration
                'roi_velocity_15min': context.get('roi_velocity_15min', 0),
                'roi_acceleration': context.get('roi_acceleration', 0),
                
                # 🔥 NEW: ATH tracking
                'dump_from_ath_pct': context.get('dump_from_ath_pct', 0),
                'time_since_ath_minutes': context.get('time_since_ath_minutes', 0),
            }
            
            logger.info(f"[DB] 📦 Decision data prepared - calling save function")
            
            # Save to database using separate module (avoids circular import)
            success = save_ai_decision_to_database(decision_data)
            
            if success:
                logger.info(f"[DB] ✅ SAVE SUCCESSFUL for {token_symbol} - row added to ai_exit_decisions table")
            else:
                logger.error(f"[DB] ❌ SAVE FAILED for {token_symbol} - function returned False")
            
        except ImportError as e:
            # Module not found
            logger.error(f"[DB] ❌ Failed to import database save module: {e}", exc_info=True)
        except Exception as e:
            # Other errors
            logger.error(f"[DB] ❌ Database save via module failed: {e}", exc_info=True)
    
    def _query_recent_decisions_from_database(self, limit: int = 100, action_type: str = None) -> List[Dict[str, Any]]:
        """
        Query recent AI decisions from production database for learning
        Uses separate module to avoid circular import (app.py → models.py → this file)
        """
        try:
            # Import from separate module (NO CIRCULAR DEPENDENCY)
            # ai_decision_database_queries.py can safely import app.py because it's not in the import chain
            from ai_decision_database_queries import query_recent_ai_decisions
            
            # Execute query using separate module
            decisions = query_recent_ai_decisions(limit=limit, action_type=action_type)
            
            if decisions:
                logger.debug(f"📊 Queried {len(decisions)} decisions from database via separate module")
            
            return decisions
                
        except ImportError as e:
            # Module not found
            logger.warning(f"⚠️ Failed to import database query module: {e}", exc_info=True)
            return []
        except Exception as e:
            # Other errors
            logger.warning(f"⚠️ Database query via module failed: {e}", exc_info=True)
            return []
    
    def _get_decisions_for_learning(self, limit: int = 100, action_type: str = None) -> List[Dict[str, Any]]:
        """
        Get recent decisions for learning - tries database first, falls back to in-memory list
        Provides smooth migration path from in-memory to database
        """
        # Try database first
        db_decisions = self._query_recent_decisions_from_database(limit=limit, action_type=action_type)
        
        if db_decisions:
            logger.debug(f"📊 Using {len(db_decisions)} decisions from database for learning")
            return db_decisions
        
        # Fallback to in-memory list (backwards compatibility)
        logger.debug(f"📊 Falling back to {len(self.decisions_history)} in-memory decisions for learning")
        
        # Filter by action type if specified
        if action_type:
            filtered = [r for r in self.decisions_history if r.get('decision', {}).get('action_type') == action_type]
            return filtered[-limit:] if len(filtered) > limit else filtered
        
        return self.decisions_history[-limit:] if len(self.decisions_history) > limit else self.decisions_history
    
    def save_exit_pattern_to_database(self, pattern_analysis: Optional[Dict[str, Any]], 
                                     token_data: Dict[str, Any], 
                                     exit_signal_id: int,
                                     exit_type: str,
                                     roi_at_exit: float,
                                     db_session,
                                     decision_evidence: Optional['DecisionEvidence'] = None,
                                     exit_score_result: Optional[Dict[str, Any]] = None) -> bool:
        """
        Save exit chart patterns to database for AI learning
        
        Args:
            pattern_analysis: Pattern analysis from _analyze_exit_chart_patterns()
            token_data: Token information
            exit_signal_id: ID of the exit signal record
            exit_type: Type of exit (TP_1, TP_2, SELL, etc.)
            roi_at_exit: ROI percentage at exit
            db_session: Database session
            
        Returns:
            True if saved successfully, False otherwise
        """
        try:
            logger.error(f"🔥 [PATTERN-TRACE-1] ENTERED save_exit_pattern_to_database for signal {exit_signal_id}")
            if not pattern_analysis:
                logger.debug(f"No exit pattern analysis to save for signal {exit_signal_id}")
                return False
            
            # 🔥 FIX Nov 30: Use pre-imported ExitChartPatterns to avoid circular import deadlock
            logger.error(f"🔥 [PATTERN-TRACE-2] Checking ExitChartPatterns availability...")
            if not EXIT_CHART_PATTERNS_AVAILABLE or ExitChartPatterns is None:
                logger.error(f"❌ ExitChartPatterns not available - cannot save exit pattern")
                return False
            logger.error(f"🔥 [PATTERN-TRACE-3] ExitChartPatterns is available, proceeding...")
            
            # 🔥 FIX Jan 4, 2026: Sanitize all input dicts to convert numpy types to native Python types
            # Root cause: numpy.float64 values were being serialized as 'np.float64(...)' in SQL
            token_data = sanitize_dict_for_db(token_data)
            pattern_analysis = sanitize_dict_for_db(pattern_analysis)
            if exit_score_result:
                exit_score_result = sanitize_dict_for_db(exit_score_result)
            
            # Extract detected patterns
            detected_patterns = pattern_analysis.get('detected_patterns', [])
            primary_pattern = detected_patterns[0] if detected_patterns else {}
            
            # Get pattern signal (bearish_reversal, bullish_continuation, etc.)
            pattern_signal = pattern_analysis.get('pattern_signal', 'neutral')
            
            logger.error(f"🔥 [PATTERN-TRACE-3.5] About to create ExitChartPatterns object (pattern_signal={pattern_signal})")
            
            # 🔥 FIX Jan 4, 2026: Sanitize DecisionEvidence fields that may contain numpy types
            de_expected_dump_pct = sanitize_for_db(decision_evidence.expected_dump_pct) if decision_evidence else None
            de_recovery_potential = sanitize_for_db(decision_evidence.recovery_potential) if decision_evidence else None
            de_historical_cohort_size = sanitize_for_db(decision_evidence.historical_cohort_size) if decision_evidence else None
            de_historical_recovery_rate = sanitize_for_db(decision_evidence.historical_recovery_rate) if decision_evidence else None
            de_historical_avg_drawdown = sanitize_for_db(decision_evidence.historical_avg_drawdown) if decision_evidence else None
            de_historical_missed_upside = sanitize_for_db(decision_evidence.historical_missed_upside) if decision_evidence else None
            de_dump_prediction_confidence = sanitize_for_db(decision_evidence.confidence_breakdown.get('dump_prediction')) if decision_evidence and decision_evidence.confidence_breakdown else None
            de_historical_match_confidence = sanitize_for_db(decision_evidence.confidence_breakdown.get('historical_match')) if decision_evidence and decision_evidence.confidence_breakdown else None
            
            # Extract pattern data matching database schema
            exit_pattern = ExitChartPatterns(
                # 🔗 Dec 15, 2025: Link to exit signal for proper checkpoint aggregation
                exit_signal_id=exit_signal_id,
                # Token identification
                token_address=token_data.get('address', ''),
                token_symbol=token_data.get('symbol', ''),
                exit_timestamp=datetime.utcnow(),
                exit_type=exit_type,
                
                # ROI context
                roi_at_exit=roi_at_exit,
                max_roi_before_exit=token_data.get('max_roi', roi_at_exit),
                drawdown_from_peak=max(0, token_data.get('max_roi', roi_at_exit) - roi_at_exit),
                
                # Candlestick patterns
                candlestick_pattern=primary_pattern.get('pattern', 'none') if primary_pattern else 'none',
                candlestick_signal=pattern_signal,
                candlestick_confidence=primary_pattern.get('confidence', 0.5) if primary_pattern else 0.5,
                
                # Chart formations
                chart_formation=pattern_analysis.get('chart_formation', None),
                formation_signal=pattern_signal,
                formation_confidence=pattern_analysis.get('exit_urgency_score', 0.5),
                
                # Technical indicators
                rsi=token_data.get('rsi', 50.0),
                rsi_signal='overbought' if token_data.get('rsi', 50) > 70 else ('oversold' if token_data.get('rsi', 50) < 30 else 'neutral'),
                trend_direction=token_data.get('trend_direction', 'neutral'),
                trend_strength=token_data.get('trend_score', 0.5) / 100.0 if token_data.get('trend_score', 0) > 1 else token_data.get('trend_score', 0.5),
                momentum_score=token_data.get('momentum_score', 0.5),
                
                # Support/Resistance
                support_level=pattern_analysis.get('support_level', 0.0),
                resistance_level=pattern_analysis.get('resistance_level', 0.0),
                exit_position=pattern_analysis.get('exit_position', 'mid_range'),
                
                # Reversal signals
                reversal_signals_count=len([p for p in detected_patterns if 'reversal' in p.get('pattern', '').lower()]),
                reversal_risk=pattern_analysis.get('reversal_risk', 'low'),
                multi_timeframe_reversal=pattern_analysis.get('multi_timeframe_reversal', False),
                
                # Volume
                volume_trend=pattern_analysis.get('volume_trend', 'stable'),
                volume_spike=pattern_analysis.get('volume_spike', False),
                
                # AI exit reasoning
                ai_exit_reasoning=pattern_analysis.get('ai_reasoning', 'Pattern-based exit decision')[:500],
                ai_exit_confidence=pattern_analysis.get('exit_urgency_score', 0.5),
                percent_exited=pattern_analysis.get('percent_exited', 100.0),
                
                # 🎯 NEW: 5-Stage Intelligent Profit-Taking Data
                # 🔥 FIX Jan 4, 2026: Use pre-sanitized variables to avoid numpy serialization issues
                market_state=decision_evidence.market_state if decision_evidence else None,
                dump_severity=decision_evidence.dump_severity if decision_evidence else None,
                expected_dump_pct=de_expected_dump_pct,
                dump_prediction_confidence=de_dump_prediction_confidence,
                recovery_potential=de_recovery_potential,
                recovery_classification=self._classify_recovery(de_recovery_potential) if de_recovery_potential is not None else None,
                historical_cohort_size=de_historical_cohort_size,
                historical_recovery_rate=de_historical_recovery_rate,
                historical_avg_drawdown=de_historical_avg_drawdown,
                historical_missed_upside=de_historical_missed_upside,
                historical_match_confidence=de_historical_match_confidence,
                decision_primary_factors=json.dumps(list(decision_evidence.primary_factors)) if decision_evidence and decision_evidence.primary_factors else None,
                
                # 🎯 SMART EXIT AI LEARNING DATA (Oct 31, 2025)
                # Part 1: Exit Score Component Breakdown
                exit_score_trend=exit_score_result.get('technical_scores', {}).get('trend_score') if exit_score_result else None,
                exit_score_structure=exit_score_result.get('technical_scores', {}).get('structure_score') if exit_score_result else None,
                exit_score_momentum=exit_score_result.get('technical_scores', {}).get('momentum_score') if exit_score_result else None,
                exit_score_volatility=exit_score_result.get('component_scores', {}).get('volatility') if exit_score_result else None,
                exit_score_ml_risk=exit_score_result.get('component_scores', {}).get('ml_risk') if exit_score_result else None,
                exit_score_final=exit_score_result.get('exit_score') if exit_score_result else None,
                
                # Part 2: Chart-Aware HOLD Boost Data (PEENK Fix)
                is_at_support_in_uptrend=exit_score_result.get('technical_scores', {}).get('is_at_support_in_uptrend') if exit_score_result else None,
                hold_boost_applied=exit_score_result.get('hold_boost_applied') if exit_score_result else False,
                hold_boost_amount=0.8 if exit_score_result and exit_score_result.get('hold_boost_applied') else None,  # +0.8 when applied
                action_recommendation=exit_score_result.get('action') if exit_score_result else None,
                action_confidence=exit_score_result.get('confidence') if exit_score_result else None,
                
                # Part 3: Enhanced Technical Context
                trend_structure=exit_score_result.get('technical_scores', {}).get('trend_structure') if exit_score_result else None,
                price_at_support=exit_score_result.get('technical_scores', {}).get('price_at_support') if exit_score_result else None,
                price_at_resistance=exit_score_result.get('technical_scores', {}).get('price_at_resistance') if exit_score_result else None,
                momentum_strength=exit_score_result.get('technical_scores', {}).get('momentum_strength') if exit_score_result else None,
                nearest_support_price=exit_score_result.get('technical_scores', {}).get('nearest_support') if exit_score_result else None,
                nearest_resistance_price=exit_score_result.get('technical_scores', {}).get('nearest_resistance') if exit_score_result else None,
                
                # 🆕 Phase 1 (Dec 26, 2025): Diagonal Trendline Analysis
                # Try exit_score_result first, fallback to token_data (from token_monitoring_manager)
                diagonal_pressure=(exit_score_result.get('technical_scores', {}).get('diagonal_pressure') if exit_score_result else None) or token_data.get('diagonal_pressure'),
                diagonal_breakout_type=(exit_score_result.get('technical_scores', {}).get('diagonal_breakout_type') if exit_score_result else None) or token_data.get('diagonal_breakout_type'),
                descending_resistance_slope=(exit_score_result.get('technical_scores', {}).get('descending_resistance_slope') if exit_score_result else None) or (token_data.get('descending_resistance', {}) or {}).get('slope'),
                ascending_support_slope=(exit_score_result.get('technical_scores', {}).get('ascending_support_slope') if exit_score_result else None) or (token_data.get('ascending_support', {}) or {}).get('slope'),
                
                # Part 4: Post-Exit Outcome Tracking (will be filled by background tracker)
                roi_1h_after_exit=None,  # Filled by post_exit_outcome_tracker.py
                roi_4h_after_exit=None,
                roi_24h_after_exit=None,
                price_1h_after_exit=None,
                price_4h_after_exit=None,
                price_24h_after_exit=None,
                was_premature_exit=None,  # Calculated after outcomes tracked
                missed_upside_pct=None,
                exit_quality_score=None,  # Retrospective quality score
                
                # Part 5: Context Data for ML Models
                market_cap_at_exit=token_data.get('market_cap', 0.0),
                liquidity_at_exit=token_data.get('liquidity', 0.0),
                volume_24h_at_exit=token_data.get('volume_24h', 0.0)
            )
            
            logger.error(f"🔥 [PATTERN-TRACE-4] ExitChartPatterns object created, about to add to session")
            db_session.add(exit_pattern)
            logger.error(f"🔥 [PATTERN-TRACE-5] Added to session (no flush - caller will commit)")
            # 🔥 FIX Nov 30: REMOVED flush() - it was BLOCKING because unified_sender already has
            # pending ExitSignal in session. Let caller's commit() handle both inserts together.
            logger.error(f"🔥 [PATTERN-TRACE-6] Pattern added to transaction, returning True")
            
            # Log Smart Exit AI data save - FIX: Handle None values safely
            if exit_score_result:
                # 🔥 FIX: Safe formatting to prevent TypeError on None values
                trend_val = exit_pattern.exit_score_trend if exit_pattern.exit_score_trend is not None else 0.0
                struct_val = exit_pattern.exit_score_structure if exit_pattern.exit_score_structure is not None else 0.0
                final_val = exit_pattern.exit_score_final if exit_pattern.exit_score_final is not None else 0.0
                logger.info(f"🧠 SMART EXIT AI: Saved exit pattern with 29 learning columns (exit_type={exit_type}, ROI={roi_at_exit:.1f}%)")
                logger.info(f"📊 Exit Scores: trend={trend_val:.3f}, structure={struct_val:.3f}, final={final_val:.3f}")
                logger.info(f"🎯 Action: {exit_pattern.action_recommendation}, HOLD boost={exit_pattern.hold_boost_applied}, at_support_uptrend={exit_pattern.is_at_support_in_uptrend}")
            else:
                logger.info(f"✅ Saved exit pattern to database: {pattern_signal} (exit_type={exit_type}, ROI={roi_at_exit:.1f}%)")
            
            logger.error(f"🔥 [PATTERN-TRACE-7] RETURNING TRUE from save_exit_pattern_to_database")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to save exit pattern to database: {e}", exc_info=True)
            try:
                db_session.rollback()
            except:
                pass
            return False

class ExitAIPrecheck:
    """
    Exit AI Pre-Check System for Consensus Gating
    
    This evaluates tokens at ENTRY time (not exit time) to answer:
    "If I just bought this token, would I immediately sell it?"
    
    Used by PositionManager to achieve Entry/Exit AI consensus.
    """
    
    def __init__(self):
        self.logger = logger
        self.exit_engine: Optional['AIExitDecisionEngine'] = None  # Will be set to ai_exit_engine after initialization
    
    def evaluate_entry_candidate(self,
                                 token_data: Dict[str, Any],
                                 entry_context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Evaluate token from Exit AI perspective at entry time.
        
        Args:
            token_data: Current token data
            entry_context: Entry AI's analysis context
        
        Returns:
            {
                'confidence': float (0-100),
                'reasoning': str,
                'would_hold': bool
            }
        """
        try:
            token_name = token_data.get('name', 'Unknown')
            entry_confidence = entry_context.get('entry_confidence', 50)
            entry_reasoning = entry_context.get('entry_reasoning', '')
            
            self.logger.info(f"🔍 [EXIT AI PRE-CHECK] Evaluating {token_name}")
            self.logger.info(f"   Entry AI says: {entry_confidence:.1f}% confident")
            
            # Assess token from Exit AI perspective
            market_cap = token_data.get('market_cap', 0)
            liquidity = token_data.get('liquidity', 0)
            volume_24h = token_data.get('volume_24h', 0)
            price = token_data.get('current_price', 0)
            
            # Start with neutral confidence
            confidence = 50.0
            reasons = []
            red_flags = []
            
            # Factor 1: Liquidity Health (critical for exit ability)
            if liquidity > 0 and market_cap > 0:
                liq_ratio = liquidity / market_cap
                if liq_ratio >= 0.5:  # Very healthy
                    confidence += 15
                    reasons.append(f"Strong liquidity {liq_ratio:.1%} of MC")
                elif liq_ratio >= 0.3:  # Acceptable
                    confidence += 8
                    reasons.append(f"Adequate liquidity {liq_ratio:.1%}")
                elif liq_ratio < 0.15:  # Concerning
                    confidence -= 10
                    red_flags.append(f"Low liquidity {liq_ratio:.1%} - risky exit")
            
            # Factor 2: Volume Activity (can we actually sell?)
            if volume_24h > 0 and market_cap > 0:
                vol_ratio = volume_24h / market_cap
                if vol_ratio >= 2.0:  # Very active
                    confidence += 10
                    reasons.append(f"High volume {vol_ratio:.1f}x MC")
                elif vol_ratio >= 1.0:  # Active
                    confidence += 5
                    reasons.append(f"Good volume {vol_ratio:.1f}x")
                elif vol_ratio < 0.3:  # Low activity
                    confidence -= 8
                    red_flags.append(f"Low volume {vol_ratio:.1f}x - hard to exit")
            
            # Factor 3: Market Cap Size (too small = risky)
            if market_cap > 0:
                if market_cap >= 300000:  # Decent size
                    confidence += 8
                    reasons.append(f"Healthy MC ${market_cap/1000:.0f}K")
                elif market_cap >= 150000:  # Acceptable
                    confidence += 3
                elif market_cap < 80000:  # Very risky
                    confidence -= 12
                    red_flags.append(f"Tiny MC ${market_cap/1000:.0f}K - high risk")
            
            # Factor 4: Chart Momentum (from Entry AI's perspective)
            chart_score = token_data.get('chart_score', 0)
            if chart_score is not None:
                if chart_score > 3:
                    confidence += 10
                    reasons.append(f"Strong chart momentum {chart_score}")
                elif chart_score > 0:
                    confidence += 5
                elif chart_score < -2:
                    confidence -= 8
                    red_flags.append(f"Weak chart momentum {chart_score}")
            
            # Factor 5: Social Proof (reduces rug risk)
            social_score = token_data.get('social_score', 0)
            if social_score >= 70:
                confidence += 8
                reasons.append(f"Strong social {social_score}")
            elif social_score >= 50:
                confidence += 4
            elif social_score < 30:
                confidence -= 5
                red_flags.append(f"Weak social {social_score}")
            
            # Factor 6: Entry AI Conviction Alignment
            # If Entry AI is very confident, give Exit AI slight positive bias
            if entry_confidence >= 70:
                confidence += 5
                reasons.append(f"Entry AI high confidence {entry_confidence:.0f}%")
            elif entry_confidence < 50:
                confidence -= 3
                red_flags.append(f"Entry AI low confidence {entry_confidence:.0f}%")
            
            # Clamp confidence to 0-100 range
            confidence = max(0, min(100, confidence))
            
            # Decision: Would Exit AI hold this token?
            would_hold = confidence >= 50  # Neutral or better
            
            # Build reasoning string
            if would_hold:
                reasoning = f"Exit AI would HOLD this token ({confidence:.1f}% confident). "
                reasoning += "Positive factors: " + ", ".join(reasons[:3]) if reasons else "No major concerns"
                if red_flags:
                    reasoning += f". Minor concerns: {', '.join(red_flags[:2])}"
            else:
                reasoning = f"Exit AI would NOT HOLD this token ({confidence:.1f}% confident). "
                reasoning += "Red flags: " + ", ".join(red_flags[:3]) if red_flags else "Multiple concerns"
                if reasons:
                    reasoning += f". Some positives: {', '.join(reasons[:2])}"
            
            self.logger.info(f"   Exit AI: {confidence:.1f}% confident → {'WOULD HOLD' if would_hold else 'WOULD NOT HOLD'}")
            self.logger.info(f"   Reasoning: {reasoning[:150]}...")
            
            return {
                'confidence': confidence,
                'reasoning': reasoning,
                'would_hold': would_hold
            }
            
        except Exception as e:
            self.logger.error(f"Error in Exit AI pre-check: {e}", exc_info=True)
            
            # Default to cautious on error
            return {
                'confidence': 40.0,
                'reasoning': f"Exit AI error during pre-check: {str(e)}",
                'would_hold': False
            }

# Global instances
ai_exit_engine = AIExitDecisionEngine()
exit_ai_precheck = ExitAIPrecheck()
exit_ai_precheck.exit_engine = ai_exit_engine  # Link to main engine

# Create a global singleton for position_manager to import
class ExitDecisionEngineWrapper:
    """Wrapper to expose evaluate_entry_candidate globally"""
    def evaluate_entry_candidate(self, token_data, entry_context):
        return exit_ai_precheck.evaluate_entry_candidate(token_data, entry_context)

exit_decision_engine = ExitDecisionEngineWrapper()