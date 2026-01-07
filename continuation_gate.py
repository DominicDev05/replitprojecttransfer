"""
Continuation Probability Gate - Block Late-Stage Pump Entries
Created: Jan 3, 2026

PURPOSE: Block entries into tokens that have already pumped significantly
AND show no evidence of continuation potential (no reset structure).

This gate ONLY activates after detecting a large recent pump. If no pump
is detected, the token passes automatically (early entry = good).

PHILOSOPHY:
- We're NOT trying to predict pumps or add more indicators
- We're simply asking: "After this pump, is there any structure suggesting continuation?"
- Tokens like RBFISH/SOCAM/GENESIS entered at distribution with no reset = BAD
- Tokens like DOWZA/SOLAMA/Lobster had early entries or reset structure = GOOD

ACTIVATION CONDITION:
- Recent price expansion > X standard deviations above normal volatility
- OR expansion > absolute threshold (e.g., 80% in 20 candles)

RESET STRUCTURE CHECKS (if pump detected):
1. Higher Low: Price dipped after pump but held above prior swing low
2. Base Formation: Sideways consolidation (not immediate continuation/dump)
3. Volume Reset: Volume dropped during consolidation but isn't in monotonic decay
4. Reclaim: Price pulled back and reclaimed a key level

DECISION:
- No pump detected → ALLOW (early entry)
- Pump + reset structure → ALLOW (continuation potential)
- Pump + no reset → BLOCK (late-stage, high risk)
"""

import logging
from typing import Dict, Any, List, Tuple, Optional
from dataclasses import dataclass
from enum import Enum
import statistics

logger = logging.getLogger(__name__)


class ContinuationDecision(Enum):
    """Gate decision outcome"""
    ALLOW_EARLY = "allow_early"          # No pump detected, early entry
    ALLOW_RESET = "allow_reset"          # Pump detected but reset structure found
    BLOCK_NO_RESET = "block_no_reset"    # Pump detected, no reset structure
    ERROR = "error"                       # Analysis error


@dataclass
class ContinuationResult:
    """Result from continuation analysis"""
    decision: ContinuationDecision
    is_blocked: bool
    pump_detected: bool
    pump_size_pct: float              # Size of detected pump
    volatility_multiple: float        # Pump size relative to normal volatility
    has_higher_low: bool              # Reset signal: higher low formed
    has_base: bool                    # Reset signal: consolidation base
    has_volume_reset: bool            # Reset signal: volume compression (not decay)
    has_reclaim: bool                 # Reset signal: reclaimed key level
    reset_signals_count: int          # How many reset signals found
    block_reason: str                 # Why blocked (if applicable)
    reasoning: str                    # Human-readable explanation


class ContinuationGate:
    """
    Blocks late-stage pump entries with no continuation potential.
    
    Only activates after detecting a significant recent pump.
    Allows entry if reset structure is found after the pump.
    """
    
    # Configuration thresholds
    THRESHOLDS = {
        # Pump detection (volatility-adjusted)
        'pump_volatility_multiplier': 2.5,  # Pump must be 2.5x normal volatility
        'pump_absolute_min_pct': 50,        # Minimum 50% move to be considered a pump
        'pump_absolute_trigger_pct': 80,    # 80%+ move always triggers pump detection
        'pump_lookback_candles': 20,        # Look for pump in last 20 candles
        
        # Higher low detection
        'higher_low_min_dip_pct': 10,       # Must dip at least 10% to form higher low
        'higher_low_tolerance_pct': 5,      # Higher low can be within 5% of prior low
        
        # Base formation
        'base_min_candles': 4,              # At least 4 candles of consolidation
        'base_max_range_pct': 20,           # Base range must be <20% to be consolidation
        
        # Volume reset detection
        'volume_decay_threshold': 0.7,      # Each candle <70% of prior = monotonic decay
        'volume_compression_min_candles': 3, # Need 3+ candles of stable low volume
        
        # Reset requirements
        'min_reset_signals': 2,             # Need at least 2 reset signals to allow (Jan 3 fix: increased from 1)
        
        # Distribution phase detection (Jan 3, 2026)
        'distribution_check_candles': 6,    # Check last 6 post-pump candles for LH+LL
    }
    
    def __init__(self):
        logger.info("🔄 ContinuationGate initialized - Late-stage pump filtering active")
    
    def evaluate(
        self,
        candle_data: List[Dict[str, Any]],
        current_price: float = 0
    ) -> ContinuationResult:
        """
        Evaluate if token has continuation potential after any recent pump.
        
        Args:
            candle_data: List of 1m OHLCV candles (oldest to newest)
            current_price: Current token price
            
        Returns:
            ContinuationResult with decision and analysis details
        """
        try:
            # Validate input
            if not candle_data or len(candle_data) < 10:
                logger.warning("⚠️ Insufficient candle data for continuation analysis")
                return self._create_error_result("Insufficient candle data")
            
            # Extract prices and volumes
            closes = [c.get('close', 0) for c in candle_data if c.get('close', 0) > 0]
            highs = [c.get('high', 0) for c in candle_data if c.get('high', 0) > 0]
            lows = [c.get('low', 0) for c in candle_data if c.get('low', 0) > 0]
            volumes = [c.get('volume', 0) for c in candle_data]
            
            if len(closes) < 10:
                return self._create_error_result("Not enough price data")
            
            # Step 1: Detect if there was a significant recent pump
            pump_detected, pump_size_pct, volatility_multiple, pump_apex_index = self._detect_pump(closes)
            
            if not pump_detected:
                # No pump = early entry = ALLOW
                result = ContinuationResult(
                    decision=ContinuationDecision.ALLOW_EARLY,
                    is_blocked=False,
                    pump_detected=False,
                    pump_size_pct=pump_size_pct,
                    volatility_multiple=volatility_multiple,
                    has_higher_low=False,
                    has_base=False,
                    has_volume_reset=False,
                    has_reclaim=False,
                    reset_signals_count=0,
                    block_reason="",
                    reasoning=f"No significant pump detected (expansion={pump_size_pct:.1f}%, vol_mult={volatility_multiple:.1f}x). Early entry allowed."
                )
                logger.info(f"✅ CONTINUATION GATE: ALLOW (early entry) - No pump detected, expansion={pump_size_pct:.1f}%")
                return result
            
            # ========== CONTEXTUAL DISTRIBUTION DETECTION (Jan 7, 2026) ==========
            # CRITICAL: Check if we're in an active dump - now requires 2+ signals
            # This protects Echo/early while blocking RUNNER/FLOW type dumps
            in_distribution = self._detect_distribution_phase(highs, lows, pump_apex_index, closes, volumes)
            
            if in_distribution:
                block_reason = f"CONTEXTUAL_DISTRIBUTION: +{pump_size_pct:.1f}% pump detected with 2+ distribution signals (dump phase)"
                result = ContinuationResult(
                    decision=ContinuationDecision.BLOCK_NO_RESET,
                    is_blocked=True,
                    pump_detected=True,
                    pump_size_pct=pump_size_pct,
                    volatility_multiple=volatility_multiple,
                    has_higher_low=False,
                    has_base=False,
                    has_volume_reset=False,
                    has_reclaim=False,
                    reset_signals_count=0,
                    block_reason=block_reason,
                    reasoning=f"Pump detected (+{pump_size_pct:.1f}%) with 2+ contextual distribution signals. Entry blocked to prevent buying into dump."
                )
                logger.warning(f"🚫 CONTINUATION GATE: BLOCK (contextual distribution) - {block_reason}")
                return result
            # ========== END FIX ==========
            
            # Step 2: Pump detected but NOT in distribution - check for reset structure
            # IMPORTANT: Only analyze POST-PUMP candles for reset signals
            post_pump_closes = closes[pump_apex_index + 1:] if pump_apex_index + 1 < len(closes) else closes[-5:]
            post_pump_lows = lows[pump_apex_index + 1:] if pump_apex_index + 1 < len(lows) else lows[-5:]
            post_pump_volumes = volumes[pump_apex_index + 1:] if pump_apex_index + 1 < len(volumes) else volumes[-5:]
            
            # Use post-pump data for reset signals (fixes bug where pre-pump consolidation was counted as reset)
            has_higher_low = self._check_higher_low(post_pump_lows, post_pump_closes) if len(post_pump_closes) >= 5 else False
            has_base = self._check_base_formation(post_pump_closes) if len(post_pump_closes) >= 4 else False
            has_volume_reset = self._check_volume_reset(post_pump_volumes) if len(post_pump_volumes) >= 6 else False
            has_reclaim = self._check_reclaim(post_pump_closes, post_pump_lows) if len(post_pump_closes) >= 5 else False
            
            reset_signals_count = sum([has_higher_low, has_base, has_volume_reset, has_reclaim])
            
            # Step 3: Make decision
            min_signals = self.THRESHOLDS['min_reset_signals']
            
            if reset_signals_count >= min_signals:
                # Reset structure found = ALLOW
                signals_str = []
                if has_higher_low: signals_str.append("higher_low")
                if has_base: signals_str.append("base")
                if has_volume_reset: signals_str.append("vol_reset")
                if has_reclaim: signals_str.append("reclaim")
                
                result = ContinuationResult(
                    decision=ContinuationDecision.ALLOW_RESET,
                    is_blocked=False,
                    pump_detected=True,
                    pump_size_pct=pump_size_pct,
                    volatility_multiple=volatility_multiple,
                    has_higher_low=has_higher_low,
                    has_base=has_base,
                    has_volume_reset=has_volume_reset,
                    has_reclaim=has_reclaim,
                    reset_signals_count=reset_signals_count,
                    block_reason="",
                    reasoning=f"Pump detected (+{pump_size_pct:.1f}%) but reset structure found: [{', '.join(signals_str)}]. Continuation potential exists."
                )
                logger.info(f"✅ CONTINUATION GATE: ALLOW (reset found) - Pump +{pump_size_pct:.1f}%, signals: {', '.join(signals_str)}")
                return result
            
            else:
                # No reset structure = BLOCK
                block_reason = f"LATE_STAGE_PUMP: +{pump_size_pct:.1f}% pump detected ({volatility_multiple:.1f}x volatility) with no reset structure (0/{min_signals} signals)"
                
                result = ContinuationResult(
                    decision=ContinuationDecision.BLOCK_NO_RESET,
                    is_blocked=True,
                    pump_detected=True,
                    pump_size_pct=pump_size_pct,
                    volatility_multiple=volatility_multiple,
                    has_higher_low=has_higher_low,
                    has_base=has_base,
                    has_volume_reset=has_volume_reset,
                    has_reclaim=has_reclaim,
                    reset_signals_count=reset_signals_count,
                    block_reason=block_reason,
                    reasoning=f"Pump detected (+{pump_size_pct:.1f}%, {volatility_multiple:.1f}x normal volatility) but NO reset structure. Higher_low={has_higher_low}, Base={has_base}, Vol_reset={has_volume_reset}, Reclaim={has_reclaim}. Late-stage entry blocked."
                )
                logger.warning(f"🚫 CONTINUATION GATE: BLOCK - {block_reason}")
                return result
                
        except Exception as e:
            logger.error(f"Error in continuation analysis: {e}")
            return self._create_error_result(f"Analysis error: {e}")
    
    def _detect_pump(self, closes: List[float]) -> Tuple[bool, float, float, int]:
        """
        Detect if there was a significant recent pump.
        
        Uses volatility-adjusted detection to avoid over-triggering
        on naturally volatile small caps.
        
        Returns:
            (pump_detected, pump_size_pct, volatility_multiple, pump_apex_index)
        """
        lookback = min(self.THRESHOLDS['pump_lookback_candles'], len(closes))
        recent_closes = closes[-lookback:]
        
        if len(recent_closes) < 5:
            return False, 0.0, 0.0, len(closes) - 1
        
        # Calculate recent price range
        recent_low = min(recent_closes)
        recent_high = max(recent_closes)
        
        if recent_low <= 0:
            return False, 0.0, 0.0, len(closes) - 1
        
        # Calculate pump size (low to high)
        pump_size_pct = ((recent_high - recent_low) / recent_low) * 100
        
        # Find the pump apex index (where the peak occurred in the original closes array)
        peak_idx_in_window = recent_closes.index(recent_high)
        pump_apex_index = len(closes) - lookback + peak_idx_in_window
        
        # Calculate normal volatility (using older candles if available)
        volatility_multiple = 1.0
        
        if len(closes) > lookback + 10:
            # Use candles before the lookback window to establish baseline
            baseline_closes = closes[:-lookback][-20:]  # 20 candles before pump window
            
            if len(baseline_closes) >= 5:
                # Calculate baseline volatility using candle-to-candle returns
                returns = []
                for i in range(1, len(baseline_closes)):
                    if baseline_closes[i-1] > 0:
                        ret = abs(baseline_closes[i] - baseline_closes[i-1]) / baseline_closes[i-1] * 100
                        returns.append(ret)
                
                if returns:
                    avg_volatility = statistics.mean(returns)
                    std_volatility = statistics.stdev(returns) if len(returns) > 1 else avg_volatility
                    
                    # Normal range = avg + 2*std (per candle), scaled to pump window
                    expected_range = (avg_volatility + 2 * std_volatility) * lookback * 0.5
                    
                    if expected_range > 0:
                        volatility_multiple = pump_size_pct / expected_range
        
        # Determine if this qualifies as a pump
        pump_detected = False
        
        # Condition 1: Absolute threshold (always a pump if huge)
        if pump_size_pct >= self.THRESHOLDS['pump_absolute_trigger_pct']:
            pump_detected = True
            
        # Condition 2: Volatility-adjusted (large relative to normal movement)
        elif pump_size_pct >= self.THRESHOLDS['pump_absolute_min_pct']:
            if volatility_multiple >= self.THRESHOLDS['pump_volatility_multiplier']:
                pump_detected = True
        
        return pump_detected, pump_size_pct, volatility_multiple, pump_apex_index
    
    def _detect_distribution_phase(self, highs: List[float], lows: List[float], pump_apex_index: int, 
                                     closes: List[float] = None, volumes: List[float] = None) -> bool:
        """
        🔥 EXPERT CONTEXTUAL DISTRIBUTION DETECTION (Jan 7, 2026)
        
        Block ONLY when 2+ distribution signals are present:
        1. Lower high formed after pump peak
        2. Distance from prior high >= 10%
        3. Price below resistance (prior pump peak)
        4. Trend slope <= 0 (price decreasing over time)
        5. Volume increases on down candles (distribution selling)
        
        This protects Echo/early (shallow pullbacks) while blocking RUNNER/FLOW (clear distribution).
        
        Args:
            highs: All candle highs
            lows: All candle lows
            pump_apex_index: Index where the pump peaked
            closes: Optional - all closes for trend slope
            volumes: Optional - all volumes for volume analysis
            
        Returns:
            True if currently in distribution phase (BLOCK entry) - requires 2+ signals
        """
        try:
            distribution_signals = []
            
            # Get only the candles AFTER the pump apex
            post_pump_highs = highs[pump_apex_index + 1:]
            post_pump_lows = lows[pump_apex_index + 1:]
            
            # Need at least 4 candles after pump to detect distribution pattern
            check_candles = self.THRESHOLDS['distribution_check_candles']
            if len(post_pump_highs) < 4 or len(post_pump_lows) < 4:
                logger.debug(f"Not enough post-pump candles for distribution check: {len(post_pump_highs)}")
                return False  # Not enough data, don't block
            
            # Take the last N candles for analysis (time-normalized)
            recent_highs = post_pump_highs[-check_candles:] if len(post_pump_highs) >= check_candles else post_pump_highs
            recent_lows = post_pump_lows[-check_candles:] if len(post_pump_lows) >= check_candles else post_pump_lows
            
            if len(recent_highs) < 4:
                return False
            
            # ========== SIGNAL 1: Lower highs formed ==========
            lower_high_count = 0
            for i in range(1, len(recent_highs)):
                if recent_highs[i] < recent_highs[i-1]:
                    lower_high_count += 1
            
            # Count lower lows
            lower_low_count = 0
            for i in range(1, len(recent_lows)):
                if recent_lows[i] < recent_lows[i-1]:
                    lower_low_count += 1
            
            total_comparisons = len(recent_highs) - 1
            if total_comparisons <= 0:
                return False
                
            lh_ratio = lower_high_count / total_comparisons
            ll_ratio = lower_low_count / total_comparisons
            
            # SIGNAL 1: Majority of candles showing lower highs (>=60%)
            if lh_ratio >= 0.6:
                distribution_signals.append(f"lower_high_pattern ({lh_ratio:.0%})")
            
            # ========== SIGNAL 2: Distance from prior high >= 10% ==========
            pump_high = highs[pump_apex_index]
            current_high = recent_highs[-1]
            distance_from_peak = ((pump_high - current_high) / pump_high) * 100 if pump_high > 0 else 0
            
            if distance_from_peak >= 10:
                distribution_signals.append(f"distance_from_peak ({distance_from_peak:.1f}%)")
            
            # ========== SIGNAL 3: Price below resistance (pump peak) ==========
            if current_high < pump_high * 0.95:  # At least 5% below peak
                distribution_signals.append("price_below_resistance")
            
            # ========== SIGNAL 4: Trend slope <= 0 (if closes available) ==========
            if closes:
                post_pump_closes = closes[pump_apex_index + 1:]
                if len(post_pump_closes) >= 4:
                    recent_closes = post_pump_closes[-check_candles:] if len(post_pump_closes) >= check_candles else post_pump_closes
                    # Simple trend: compare first half average to second half average
                    # Guard against empty halves and division by zero
                    mid = len(recent_closes) // 2
                    if mid >= 1 and len(recent_closes) >= 2:  # Need at least 2 candles total
                        first_half = recent_closes[:mid]
                        second_half = recent_closes[mid:]
                        
                        if first_half and second_half:  # Both halves non-empty
                            first_half_avg = sum(first_half) / len(first_half)
                            second_half_avg = sum(second_half) / len(second_half)
                            
                            if first_half_avg > 0 and second_half_avg < first_half_avg:
                                slope_pct = ((second_half_avg - first_half_avg) / first_half_avg) * 100
                                distribution_signals.append(f"negative_trend_slope ({slope_pct:.1f}%)")
            
            # ========== SIGNAL 5: Bearish volume (volume on down moves) ==========
            if volumes and closes:
                post_pump_volumes = volumes[pump_apex_index + 1:]
                post_pump_closes = closes[pump_apex_index + 1:]
                if len(post_pump_volumes) >= 4 and len(post_pump_closes) >= 4:
                    # Calculate volume on red candles vs green candles
                    recent_vols = post_pump_volumes[-check_candles:] if len(post_pump_volumes) >= check_candles else post_pump_volumes
                    recent_cls = post_pump_closes[-check_candles:] if len(post_pump_closes) >= check_candles else post_pump_closes
                    
                    red_volume = 0
                    green_volume = 0
                    for i in range(1, len(recent_cls)):
                        if recent_cls[i] < recent_cls[i-1]:  # Red candle
                            red_volume += recent_vols[i] if i < len(recent_vols) else 0
                        else:  # Green candle
                            green_volume += recent_vols[i] if i < len(recent_vols) else 0
                    
                    # If red volume is higher than green volume by 20%+, it's distribution selling
                    if red_volume > green_volume * 1.2:
                        distribution_signals.append("bearish_volume_imbalance")
            
            # ========== FINAL DECISION: Require 2+ signals ==========
            signal_count = len(distribution_signals)
            is_distribution = signal_count >= 2
            
            if is_distribution:
                logger.warning(f"🔴 [CONTEXTUAL DISTRIBUTION] BLOCKED - {signal_count} signals detected: {', '.join(distribution_signals)}")
                logger.warning(f"   LH/LL ratios: {lower_high_count}/{total_comparisons} LH ({lh_ratio:.0%}), {lower_low_count}/{total_comparisons} LL ({ll_ratio:.0%})")
            else:
                logger.debug(f"Distribution check: {signal_count} signals ({', '.join(distribution_signals) if distribution_signals else 'none'}) - ALLOWING (need 2+)")
            
            return is_distribution
            
        except Exception as e:
            logger.error(f"Distribution phase detection error: {e}")
            return False  # Don't block on error
    
    def _check_higher_low(self, lows: List[float], closes: List[float]) -> bool:
        """
        Check if price formed a higher low after the peak.
        
        Higher low = price dipped but held above prior swing low.
        This indicates buyers stepping in at higher levels = bullish.
        """
        if len(lows) < 10:
            return False
        
        try:
            # Find the peak (highest close in recent candles)
            lookback = min(20, len(closes))
            recent_closes = closes[-lookback:]
            peak_idx = len(closes) - lookback + recent_closes.index(max(recent_closes))
            
            # Need at least 5 candles after peak to check for higher low
            if peak_idx >= len(closes) - 5:
                return False  # Peak too recent
            
            # Get the low before the peak (prior swing low)
            pre_peak_lows = lows[:peak_idx]
            if not pre_peak_lows:
                return False
            prior_swing_low = min(pre_peak_lows[-10:]) if len(pre_peak_lows) >= 10 else min(pre_peak_lows)
            
            # Get the low after the peak
            post_peak_lows = lows[peak_idx:]
            if not post_peak_lows:
                return False
            post_peak_low = min(post_peak_lows)
            
            # Check if there was a meaningful dip
            peak_price = closes[peak_idx]
            dip_pct = ((peak_price - post_peak_low) / peak_price) * 100
            
            if dip_pct < self.THRESHOLDS['higher_low_min_dip_pct']:
                return False  # Didn't dip enough to form higher low
            
            # Check if post-peak low is higher than prior swing low
            tolerance = self.THRESHOLDS['higher_low_tolerance_pct'] / 100
            if post_peak_low >= prior_swing_low * (1 - tolerance):
                return True
                
        except Exception as e:
            logger.debug(f"Higher low check error: {e}")
        
        return False
    
    def _check_base_formation(self, closes: List[float]) -> bool:
        """
        Check if there's a consolidation base forming.
        
        Base = sideways price action with tight range.
        Not immediate continuation OR immediate dump.
        """
        if len(closes) < 8:
            return False
        
        try:
            min_candles = self.THRESHOLDS['base_min_candles']
            max_range = self.THRESHOLDS['base_max_range_pct']
            
            # Look at most recent candles for base
            recent_closes = closes[-min(10, len(closes)):]
            
            # Check rolling windows for consolidation
            for window_start in range(len(recent_closes) - min_candles + 1):
                window = recent_closes[window_start:window_start + min_candles]
                
                window_high = max(window)
                window_low = min(window)
                
                if window_low > 0:
                    range_pct = ((window_high - window_low) / window_low) * 100
                    
                    if range_pct <= max_range:
                        # Found a consolidation window
                        return True
                        
        except Exception as e:
            logger.debug(f"Base formation check error: {e}")
        
        return False
    
    def _check_volume_reset(self, volumes: List[float]) -> bool:
        """
        Check if volume has reset (compression) vs monotonic decay (distribution).
        
        Distribution = each candle has lower volume than the last (sellers exhausting)
        Compression = volume dropped but stabilized (healthy consolidation)
        """
        if len(volumes) < 6:
            return False
        
        try:
            recent_volumes = volumes[-10:]
            
            # Check for monotonic decay (bad - distribution)
            decay_threshold = self.THRESHOLDS['volume_decay_threshold']
            decay_count = 0
            
            for i in range(1, len(recent_volumes)):
                if recent_volumes[i-1] > 0:
                    ratio = recent_volumes[i] / recent_volumes[i-1]
                    if ratio < decay_threshold:
                        decay_count += 1
            
            # If most candles show decay, this is distribution
            if decay_count >= len(recent_volumes) * 0.6:
                return False  # Monotonic decay = distribution
            
            # Check for volume compression (good - consolidation)
            # Look for stable low volume period
            min_candles = self.THRESHOLDS['volume_compression_min_candles']
            
            if len(recent_volumes) >= min_candles:
                # Get average volume from recent period
                avg_vol = statistics.mean(recent_volumes) if recent_volumes else 0
                
                # Check if there's a window with stable, reduced volume
                for window_start in range(len(recent_volumes) - min_candles + 1):
                    window = recent_volumes[window_start:window_start + min_candles]
                    
                    # All volumes in window should be relatively stable
                    if all(v > 0 for v in window):
                        window_std = statistics.stdev(window) if len(window) > 1 else 0
                        window_mean = statistics.mean(window)
                        
                        # Low coefficient of variation = stable volume
                        if window_mean > 0 and (window_std / window_mean) < 0.5:
                            return True
                            
        except Exception as e:
            logger.debug(f"Volume reset check error: {e}")
        
        return False
    
    def _check_reclaim(self, closes: List[float], lows: List[float]) -> bool:
        """
        Check if price pulled back and reclaimed a key level.
        
        Reclaim = price dropped below a level, then recovered above it.
        This shows buying pressure and continuation potential.
        """
        if len(closes) < 10:
            return False
        
        try:
            # Find a key level (approximate - use median of recent prices)
            recent_closes = closes[-15:]
            key_level = statistics.median(recent_closes)
            
            # Look for reclaim pattern: above → below → above
            above_key = False
            went_below = False
            reclaimed = False
            
            for i, close in enumerate(closes[-10:]):
                if close > key_level * 1.02:  # Above key level (with tolerance)
                    if went_below:
                        reclaimed = True
                        break
                    above_key = True
                elif close < key_level * 0.98:  # Below key level
                    if above_key:
                        went_below = True
            
            return reclaimed
            
        except Exception as e:
            logger.debug(f"Reclaim check error: {e}")
        
        return False
    
    def _create_error_result(self, error_message: str) -> ContinuationResult:
        """Create a fail-closed error result (blocks entry when analysis fails)"""
        return ContinuationResult(
            decision=ContinuationDecision.ERROR,
            is_blocked=True,  # FAIL-CLOSED: Block on error
            pump_detected=False,
            pump_size_pct=0.0,
            volatility_multiple=0.0,
            has_higher_low=False,
            has_base=False,
            has_volume_reset=False,
            has_reclaim=False,
            reset_signals_count=0,
            block_reason=f"ANALYSIS_ERROR: {error_message}",
            reasoning=f"Analysis failed: {error_message}. Blocking entry for safety."
        )


# Singleton instance for easy access
continuation_gate = ContinuationGate()
