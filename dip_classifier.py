"""
DIP CLASSIFIER MODULE - Behavior-Based Exit Intelligence
Created: February 1, 2026

Expert-approved system to classify dips as NORMAL vs FAILURE based on BEHAVIOR,
not just magnitude. This fixes the core problem of exiting during normal volatility.

Philosophy: "Is this getting worse?" NOT "Is price down?"

STATES:
- EXPANSION: Higher highs, volume up - NO selling allowed
- NORMAL_PULLBACK: -10% to -30% dip, volume declining - NO selling, wait
- BASE_BUILDING: Sideways, equal lows - NO selling, reset stops
- REACCUMULATION: HL forming, volume returning - NO selling, add confidence
- FAILURE: Accelerating lower-lows, volume on red - SELL

The key insight: Memecoins routinely dip 20-30% before pumping 100%+.
Fixed stops at -15%/-22% exit exactly where professionals ENTER.
"""

import logging
import time
from enum import Enum
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


class DipState(Enum):
    """Classification of current price action state"""
    EXPANSION = "EXPANSION"              # Strong uptrend - NO exits
    NORMAL_PULLBACK = "NORMAL_PULLBACK"  # Healthy dip - NO exits, wait
    BASE_BUILDING = "BASE_BUILDING"      # Consolidation - NO exits
    REACCUMULATION = "REACCUMULATION"    # Recovery starting - NO exits
    FAILURE = "FAILURE"                  # Genuine breakdown - EXIT
    UNKNOWN = "UNKNOWN"                  # Insufficient data


@dataclass
class DipClassification:
    """Result of dip classification analysis"""
    state: DipState
    confidence: float  # 0.0 to 1.0
    reasons: List[str]
    should_exit: bool
    failure_signals: int  # Count of failure indicators (need 2+ for FAILURE)
    recovery_signals: int  # Count of recovery indicators
    time_in_state: float  # Seconds in current state
    

@dataclass
class TokenDipState:
    """Tracks dip state for a single token over time"""
    token_address: str
    current_state: DipState = DipState.UNKNOWN
    state_entered_at: float = 0.0
    entry_price: float = 0.0
    entry_time: float = 0.0
    lowest_price: float = 0.0
    lowest_time: float = 0.0
    highest_price_since_entry: float = 0.0
    last_candle_lows: List[float] = field(default_factory=list)
    last_candle_volumes: List[float] = field(default_factory=list)
    consecutive_lower_lows: int = 0
    bounce_attempts: int = 0
    last_bounce_time: float = 0.0
    state_history: List[Tuple[DipState, float]] = field(default_factory=list)


class DipClassifier:
    """
    Behavior-based dip classification system.
    
    Core principle: Exit based on BEHAVIOR (is it getting worse?), not MAGNITUDE (is it down X%?).
    
    This fixes the problem where MoltNet, Moltmint, Open.fun were all sold during
    normal pullbacks that later recovered 70-160%.
    """
    
    # Configuration
    STABILIZATION_WINDOW_MINUTES = 15  # No exits during this window except catastrophic
    MIN_CANDLES_FOR_ANALYSIS = 5       # Need at least 5 candles to classify
    FAILURE_SIGNALS_REQUIRED = 2       # Need 2+ failure signals to classify as FAILURE
    
    # Thresholds for failure detection
    ACCELERATING_LL_THRESHOLD = 3      # 3+ consecutive lower-lows = accelerating
    VOLUME_ON_RED_MULTIPLIER = 1.5     # Volume 1.5x+ on red candles = selling pressure
    NO_BOUNCE_WINDOW_MINUTES = 10      # No bounce attempt in 10 min = weak
    NEW_LOW_EVERY_N_CANDLES = 3        # New low every 3 candles = accelerating
    
    # Thresholds for recovery detection
    BOUNCE_THRESHOLD_PERCENT = 5.0     # 5%+ bounce from low = recovery attempt
    HL_FORMATION_THRESHOLD = 0.02      # 2% higher than previous low = higher-low
    
    def __init__(self):
        self.token_states: Dict[str, TokenDipState] = {}
        logger.info("🔧 DipClassifier initialized - Behavior-based exit intelligence active")
    
    def get_or_create_state(self, token_address: str, entry_price: float = 0.0) -> TokenDipState:
        """Get existing state or create new one for a token"""
        if token_address not in self.token_states:
            state = TokenDipState(
                token_address=token_address,
                entry_price=entry_price,
                entry_time=time.time(),
                highest_price_since_entry=entry_price,
                lowest_price=entry_price
            )
            self.token_states[token_address] = state
            logger.debug(f"📊 [DipClassifier] Created new state for {token_address[:16]}")
        return self.token_states[token_address]
    
    def update_candle_data(self, token_address: str, candle_low: float, candle_volume: float, current_price: float):
        """Update state with new candle data"""
        state = self.get_or_create_state(token_address)
        
        # Track lows (keep last 10)
        state.last_candle_lows.append(candle_low)
        if len(state.last_candle_lows) > 10:
            state.last_candle_lows.pop(0)
        
        # Track volumes (keep last 10)
        state.last_candle_volumes.append(candle_volume)
        if len(state.last_candle_volumes) > 10:
            state.last_candle_volumes.pop(0)
        
        # Update highs/lows
        if current_price > state.highest_price_since_entry:
            state.highest_price_since_entry = current_price
        if current_price < state.lowest_price or state.lowest_price == 0:
            state.lowest_price = current_price
            state.lowest_time = time.time()
        
        # Track consecutive lower-lows
        if len(state.last_candle_lows) >= 2:
            if state.last_candle_lows[-1] < state.last_candle_lows[-2] * 0.99:  # 1% tolerance
                state.consecutive_lower_lows += 1
            else:
                state.consecutive_lower_lows = 0
        
        # Track bounce attempts
        if state.lowest_price > 0:
            bounce_pct = ((current_price - state.lowest_price) / state.lowest_price) * 100
            if bounce_pct >= self.BOUNCE_THRESHOLD_PERCENT:
                if time.time() - state.last_bounce_time > 60:  # New bounce (not same one)
                    state.bounce_attempts += 1
                    state.last_bounce_time = time.time()
    
    def classify(
        self,
        token_address: str,
        current_price: float,
        entry_price: float,
        candles: List[Dict[str, Any]],
        current_roi: float,
        minutes_held: float
    ) -> DipClassification:
        """
        Classify the current dip state based on behavior analysis.
        
        Args:
            token_address: Token contract address
            current_price: Current token price
            entry_price: Entry price when position was opened
            candles: List of recent OHLCV candles
            current_roi: Current ROI percentage
            minutes_held: Minutes since entry
            
        Returns:
            DipClassification with state, confidence, and exit recommendation
        """
        state = self.get_or_create_state(token_address, entry_price)
        
        failure_signals = 0
        recovery_signals = 0
        reasons = []
        
        # Not enough data - default to UNKNOWN (no exit)
        if len(candles) < self.MIN_CANDLES_FOR_ANALYSIS:
            return DipClassification(
                state=DipState.UNKNOWN,
                confidence=0.3,
                reasons=["Insufficient candle data for classification"],
                should_exit=False,
                failure_signals=0,
                recovery_signals=0,
                time_in_state=0
            )
        
        # =========================================================================
        # CHECK 1: Accelerating Lower-Lows (FAILURE signal)
        # =========================================================================
        consecutive_ll = self._count_consecutive_lower_lows(candles)
        if consecutive_ll >= self.ACCELERATING_LL_THRESHOLD:
            failure_signals += 1
            reasons.append(f"ACCELERATING_LL: {consecutive_ll} consecutive lower-lows")
            logger.debug(f"🔻 [DipClassifier] {token_address[:16]}: {consecutive_ll} consecutive lower-lows")
        
        # =========================================================================
        # CHECK 2: Volume Rising on Red Candles (FAILURE signal)
        # =========================================================================
        if self._check_volume_on_red(candles):
            failure_signals += 1
            reasons.append("VOLUME_ON_RED: Selling pressure increasing")
            logger.debug(f"🔻 [DipClassifier] {token_address[:16]}: Volume rising on red candles")
        
        # =========================================================================
        # CHECK 3: No Bounce Attempt (FAILURE signal)
        # =========================================================================
        minutes_since_low = (time.time() - state.lowest_time) / 60 if state.lowest_time > 0 else 0
        if state.lowest_price > 0 and minutes_since_low > self.NO_BOUNCE_WINDOW_MINUTES:
            bounce_from_low = ((current_price - state.lowest_price) / state.lowest_price) * 100 if state.lowest_price > 0 else 0
            if bounce_from_low < self.BOUNCE_THRESHOLD_PERCENT:
                failure_signals += 1
                reasons.append(f"NO_BOUNCE: {minutes_since_low:.0f}min since low, only {bounce_from_low:.1f}% recovery")
        
        # =========================================================================
        # CHECK 4: New Low Every N Candles (FAILURE signal)
        # =========================================================================
        if self._check_new_low_every_n(candles, self.NEW_LOW_EVERY_N_CANDLES):
            failure_signals += 1
            reasons.append(f"CONSISTENT_LL: Making new lows every {self.NEW_LOW_EVERY_N_CANDLES} candles")
        
        # =========================================================================
        # RECOVERY SIGNALS
        # =========================================================================
        
        # Higher-low forming?
        if self._check_higher_low_forming(candles):
            recovery_signals += 1
            reasons.append("HIGHER_LOW: Bullish structure forming")
        
        # Volume declining on dip? (healthy pullback)
        if self._check_volume_declining(candles):
            recovery_signals += 1
            reasons.append("VOLUME_DECLINING: Healthy pullback (sellers exhausting)")
        
        # Bounce attempt detected?
        if state.bounce_attempts > 0:
            recovery_signals += 1
            reasons.append(f"BOUNCE_ATTEMPTS: {state.bounce_attempts} recovery attempts")
        
        # Price stabilizing?
        if self._check_price_stabilizing(candles):
            recovery_signals += 1
            reasons.append("PRICE_STABLE: Volatility contracting (base building)")
        
        # =========================================================================
        # CLASSIFY STATE
        # =========================================================================
        
        # FAILURE: 2+ failure signals AND fewer recovery signals
        if failure_signals >= self.FAILURE_SIGNALS_REQUIRED and failure_signals > recovery_signals:
            final_state = DipState.FAILURE
            should_exit = True
            confidence = min(0.5 + (failure_signals * 0.15), 0.95)
            logger.warning(f"🔴 [DipClassifier] {token_address[:16]}: FAILURE state ({failure_signals} failure vs {recovery_signals} recovery)")
        
        # EXPANSION: Positive ROI and making higher highs
        elif current_roi > 10 and self._check_higher_highs(candles):
            final_state = DipState.EXPANSION
            should_exit = False
            confidence = 0.85
            reasons.append("EXPANSION: Strong uptrend, no exits allowed")
        
        # REACCUMULATION: Was down, now showing recovery signs
        elif current_roi < 0 and recovery_signals >= 2:
            final_state = DipState.REACCUMULATION
            should_exit = False
            confidence = 0.75
            reasons.append("REACCUMULATION: Recovery forming, hold position")
        
        # BASE_BUILDING: Sideways, low volatility
        elif self._check_price_stabilizing(candles):
            final_state = DipState.BASE_BUILDING
            should_exit = False
            confidence = 0.70
            reasons.append("BASE_BUILDING: Consolidation, wait for breakout")
        
        # NORMAL_PULLBACK: Default for dips without failure signals
        else:
            final_state = DipState.NORMAL_PULLBACK
            should_exit = False
            confidence = 0.65
            reasons.append("NORMAL_PULLBACK: Standard volatility, no exit")
        
        # Track state transition
        if state.current_state != final_state:
            state.state_history.append((final_state, time.time()))
            state.state_entered_at = time.time()
            state.current_state = final_state
        
        time_in_state = time.time() - state.state_entered_at if state.state_entered_at > 0 else 0
        
        return DipClassification(
            state=final_state,
            confidence=confidence,
            reasons=reasons,
            should_exit=should_exit,
            failure_signals=failure_signals,
            recovery_signals=recovery_signals,
            time_in_state=time_in_state
        )
    
    def _count_consecutive_lower_lows(self, candles: List[Dict[str, Any]]) -> int:
        """Count consecutive lower-lows in recent candles"""
        if len(candles) < 2:
            return 0
        
        consecutive = 0
        for i in range(len(candles) - 1, 0, -1):
            current_low = candles[i].get('low', candles[i].get('l', 0))
            prev_low = candles[i-1].get('low', candles[i-1].get('l', 0))
            
            if current_low < prev_low * 0.99:  # 1% tolerance
                consecutive += 1
            else:
                break
        
        return consecutive
    
    def _check_volume_on_red(self, candles: List[Dict[str, Any]]) -> bool:
        """Check if volume is increasing on red candles (selling pressure)"""
        if len(candles) < 3:
            return False
        
        red_volumes = []
        for c in candles[-5:]:
            open_p = c.get('open', c.get('o', 0))
            close_p = c.get('close', c.get('c', 0))
            volume = c.get('volume', c.get('v', 0))
            
            if close_p < open_p:  # Red candle
                red_volumes.append(volume)
        
        if len(red_volumes) < 2:
            return False
        
        # Check if recent red volume > earlier red volume
        avg_early = sum(red_volumes[:len(red_volumes)//2]) / max(len(red_volumes)//2, 1)
        avg_late = sum(red_volumes[len(red_volumes)//2:]) / max(len(red_volumes) - len(red_volumes)//2, 1)
        
        return avg_late > avg_early * self.VOLUME_ON_RED_MULTIPLIER
    
    def _check_new_low_every_n(self, candles: List[Dict[str, Any]], n: int) -> bool:
        """Check if making new lows consistently"""
        if len(candles) < n * 2:
            return False
        
        new_low_count = 0
        running_low = float('inf')
        
        for i, c in enumerate(candles[-n*3:]):
            low = c.get('low', c.get('l', 0))
            if low < running_low:
                running_low = low
                new_low_count += 1
        
        # If making new lows in majority of windows, it's accelerating
        return new_low_count >= (len(candles[-n*3:]) // n)
    
    def _check_higher_low_forming(self, candles: List[Dict[str, Any]]) -> bool:
        """Check if a higher-low pattern is forming"""
        if len(candles) < 5:
            return False
        
        lows = [c.get('low', c.get('l', 0)) for c in candles[-5:]]
        
        # Find the lowest point
        min_idx = lows.index(min(lows))
        
        # Check if subsequent lows are higher
        if min_idx < len(lows) - 2:
            subsequent_lows = lows[min_idx+1:]
            if all(l > lows[min_idx] * (1 + self.HL_FORMATION_THRESHOLD) for l in subsequent_lows):
                return True
        
        return False
    
    def _check_volume_declining(self, candles: List[Dict[str, Any]]) -> bool:
        """Check if volume is declining (healthy pullback, sellers exhausting)"""
        if len(candles) < 5:
            return False
        
        volumes = [c.get('volume', c.get('v', 0)) for c in candles[-5:]]
        
        # Check if recent volumes are lower than earlier
        avg_early = sum(volumes[:2]) / 2
        avg_late = sum(volumes[-2:]) / 2
        
        return avg_late < avg_early * 0.7  # 30%+ volume decline
    
    def _check_price_stabilizing(self, candles: List[Dict[str, Any]]) -> bool:
        """Check if price volatility is contracting (base building)"""
        if len(candles) < 5:
            return False
        
        ranges = []
        for c in candles[-5:]:
            high = c.get('high', c.get('h', 0))
            low = c.get('low', c.get('l', 0))
            if low > 0:
                ranges.append((high - low) / low * 100)
        
        if len(ranges) < 3:
            return False
        
        # Check if recent ranges are smaller than earlier (volatility contracting)
        avg_early = sum(ranges[:2]) / 2
        avg_late = sum(ranges[-2:]) / 2
        
        return avg_late < avg_early * 0.6  # 40%+ range contraction
    
    def _check_higher_highs(self, candles: List[Dict[str, Any]]) -> bool:
        """Check if making higher highs (expansion phase)"""
        if len(candles) < 3:
            return False
        
        highs = [c.get('high', c.get('h', 0)) for c in candles[-5:]]
        
        # Count higher-highs
        hh_count = 0
        for i in range(1, len(highs)):
            if highs[i] > highs[i-1] * 1.01:  # 1% higher
                hh_count += 1
        
        return hh_count >= 2
    
    def is_in_stabilization_window(self, minutes_held: float) -> bool:
        """Check if position is still in the stabilization window (no exits except catastrophic)"""
        return minutes_held < self.STABILIZATION_WINDOW_MINUTES
    
    def cleanup_token(self, token_address: str):
        """Remove state for a token that's no longer being monitored"""
        if token_address in self.token_states:
            del self.token_states[token_address]
            logger.debug(f"🧹 [DipClassifier] Cleaned up state for {token_address[:16]}")


# Global singleton instance
dip_classifier = DipClassifier()
