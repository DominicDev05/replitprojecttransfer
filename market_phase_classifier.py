"""
MARKET PHASE STATE MACHINE - Context-Aware Exit Intelligence
Created: February 3, 2026

Expert-approved system to classify market phase and make exits CONTEXT-AWARE.

Core Philosophy: "A pullback during expansion is NOT the same as a pullback during distribution."

STATES:
- ACCUMULATION: Sideways base building, waiting for breakout
- EXPANSION: Active uptrend, higher-highs, higher-lows - IGNORE support breaks
- DISTRIBUTION: Topping pattern, lower-highs forming - Support breaks matter
- COLLAPSE: Rug/catastrophic failure - Immediate exit

ASYMMETRIC TRANSITIONS (Expert requirement):
- Fast to enter EXPANSION (1 candle if 2x volume surge)
- Slow to exit EXPANSION (require 2 confirmations)
- Immediate COLLAPSE (no confirmation needed)

This fixes BLM, JEWJITSU, Sad Bunny - all killed by support breaks during valid uptrends.
"""

import logging
import time
from enum import Enum
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


class MarketPhase(Enum):
    """Market phase states - determines exit behavior"""
    ACCUMULATION = "ACCUMULATION"    # Base building, patience mode
    EXPANSION = "EXPANSION"          # Active uptrend - ignore support breaks
    DISTRIBUTION = "DISTRIBUTION"    # Topping - support breaks matter
    COLLAPSE = "COLLAPSE"            # Catastrophic - immediate exit
    UNKNOWN = "UNKNOWN"              # Insufficient data


class TrendState(Enum):
    """Current trend direction"""
    BULLISH = "BULLISH"      # Higher-highs, higher-lows
    BEARISH = "BEARISH"      # Lower-highs, lower-lows
    NEUTRAL = "NEUTRAL"      # Sideways/choppy


class SupportState(Enum):
    """Support level status"""
    HOLDING = "HOLDING"          # Price above support
    TESTING = "TESTING"          # Price at support
    BROKEN = "BROKEN"            # Price below support
    RECLAIMING = "RECLAIMING"    # Price recovering above support


class VolumeState(Enum):
    """Volume trend"""
    EXPANDING = "EXPANDING"      # Volume increasing
    CONTRACTING = "CONTRACTING"  # Volume declining
    NEUTRAL = "NEUTRAL"          # Normal volume


@dataclass
class PhaseTransitionLog:
    """Log entry for phase transition debugging"""
    timestamp: float
    from_phase: MarketPhase
    to_phase: MarketPhase
    reason: str
    blocked: bool = False
    block_reasons: List[str] = field(default_factory=list)


@dataclass
class TokenPhaseState:
    """Complete phase state for a token"""
    token_address: str
    current_phase: MarketPhase = MarketPhase.UNKNOWN
    trend_state: TrendState = TrendState.NEUTRAL
    support_state: SupportState = SupportState.HOLDING
    volume_state: VolumeState = VolumeState.NEUTRAL
    
    phase_entered_at: float = 0.0
    entry_price: float = 0.0
    entry_time: float = 0.0
    
    higher_lows_count: int = 0
    higher_highs_count: int = 0
    lower_highs_count: int = 0
    lower_lows_count: int = 0
    
    last_high: float = 0.0
    last_low: float = 0.0
    local_high_price: float = 0.0
    local_low_price: float = 0.0
    
    hh_fail_count: int = 0
    expansion_confirmation_candles: int = 0
    distribution_confirmation_candles: int = 0
    
    avg_volume: float = 0.0
    recent_volume_ratio: float = 1.0
    
    major_support_price: float = 0.0
    distance_to_support_pct: float = 0.0
    
    bullish_trendline_price: float = 0.0
    bullish_trendline_slope: float = 0.0
    
    transition_history: List[PhaseTransitionLog] = field(default_factory=list)
    last_transition_blocked_reasons: List[str] = field(default_factory=list)


@dataclass
class PhaseClassification:
    """Result of phase classification"""
    phase: MarketPhase
    trend_state: TrendState
    support_state: SupportState
    volume_state: VolumeState
    
    confidence: float
    reasons: List[str]
    
    ignore_support_breaks: bool
    allow_trailing_only: bool
    
    distance_to_support_pct: float
    bullish_trendline_active: bool
    
    hh_fail_count: int
    expansion_fatigue: bool


class MarketPhaseClassifier:
    """
    Market Phase State Machine - Makes exits context-aware.
    
    Core principle: Same price action means different things in different phases.
    -10% during EXPANSION = normal pullback, HOLD
    -10% during DISTRIBUTION = danger signal, EXIT allowed
    
    ASYMMETRIC TRANSITIONS (Expert requirement):
    - ACCUMULATION → EXPANSION: 1 candle if 2x volume surge (fast enter)
    - EXPANSION → DISTRIBUTION: 2 confirmations required (slow exit)
    - ANY → COLLAPSE: Immediate (no confirmation)
    """
    
    VOLUME_SURGE_MULTIPLIER = 2.0
    FAST_EXPANSION_VOLUME_SURGE = 2.0
    
    EXPANSION_CONFIRMATION_FAST = 1
    EXPANSION_CONFIRMATION_NORMAL = 2
    
    DISTRIBUTION_CONFIRMATION_REQUIRED = 2
    
    HL_FORMATION_THRESHOLD_PCT = 1.5
    HH_FORMATION_THRESHOLD_PCT = 1.0
    LH_FORMATION_THRESHOLD_PCT = 1.5
    
    EXPANSION_FATIGUE_HH_FAILS = 2
    EXPANSION_FATIGUE_VOLUME_DECLINE = 0.6
    
    COLLAPSE_LIQUIDITY_DROP_PCT = 40.0
    COLLAPSE_PRICE_DROP_PCT = 50.0
    COLLAPSE_HOLDER_DROP_PCT = 20.0
    
    PHASE_STICKY_MIN_CANDLES = 3
    
    def __init__(self):
        self.token_states: Dict[str, TokenPhaseState] = {}
        logger.info("🔧 MarketPhaseClassifier initialized - Context-aware exit intelligence active")
    
    def get_or_create_state(self, token_address: str, entry_price: float = 0.0) -> TokenPhaseState:
        """Get existing state or create new one"""
        if token_address not in self.token_states:
            self.token_states[token_address] = TokenPhaseState(
                token_address=token_address,
                entry_price=entry_price,
                entry_time=time.time(),
                phase_entered_at=time.time(),
                local_high_price=entry_price,
                local_low_price=entry_price,
            )
            logger.info(f"📊 [PHASE] Created new state for {token_address[:8]}...")
        return self.token_states[token_address]
    
    def classify(
        self,
        token_address: str,
        candles: List[Dict[str, Any]],
        current_price: float,
        current_roi: float,
        liquidity_usd: float = 0.0,
        holder_count: int = 0,
        entry_price: float = 0.0,
        rug_detected: bool = False,
        **kwargs
    ) -> PhaseClassification:
        """
        Classify the current market phase for a token.
        
        Returns classification with:
        - phase: Current market phase
        - ignore_support_breaks: TRUE during EXPANSION
        - allow_trailing_only: TRUE during DISTRIBUTION
        - expansion_fatigue: TRUE if HH fails twice + volume declining
        """
        
        state = self.get_or_create_state(token_address, entry_price)
        reasons = []
        
        if entry_price > 0:
            state.entry_price = entry_price
        
        if not candles or len(candles) < 5:
            return self._create_default_classification(state, reasons, "Insufficient candles")
        
        self._update_price_structure(state, candles, current_price)
        
        self._update_volume_state(state, candles)
        
        self._update_trend_state(state, candles)
        
        self._update_support_state(state, candles, current_price)
        
        self._check_bullish_trendline(state, candles, current_price)
        
        if rug_detected or self._check_collapse_signals(state, liquidity_usd, current_roi):
            self._transition_to_phase(state, MarketPhase.COLLAPSE, "Collapse signals detected", reasons)
        else:
            self._evaluate_phase_transitions(state, candles, current_price, reasons)
        
        expansion_fatigue = self._check_expansion_fatigue(state)
        
        return PhaseClassification(
            phase=state.current_phase,
            trend_state=state.trend_state,
            support_state=state.support_state,
            volume_state=state.volume_state,
            confidence=self._calculate_confidence(state),
            reasons=reasons,
            ignore_support_breaks=(state.current_phase == MarketPhase.EXPANSION),
            allow_trailing_only=(state.current_phase == MarketPhase.DISTRIBUTION),
            distance_to_support_pct=state.distance_to_support_pct,
            bullish_trendline_active=(state.bullish_trendline_price > 0),
            hh_fail_count=state.hh_fail_count,
            expansion_fatigue=expansion_fatigue
        )
    
    def _update_price_structure(self, state: TokenPhaseState, candles: List[Dict], current_price: float):
        """Update higher-high, higher-low, lower-high, lower-low counts"""
        
        if current_price > state.local_high_price:
            state.local_high_price = current_price
            state.hh_fail_count = 0
        
        if state.local_low_price == 0 or current_price < state.local_low_price:
            state.local_low_price = current_price
        
        if len(candles) < 10:
            return
        
        highs = [c.get('high', c.get('h', 0)) for c in candles[-20:] if c.get('high', c.get('h', 0)) > 0]
        lows = [c.get('low', c.get('l', 0)) for c in candles[-20:] if c.get('low', c.get('l', 0)) > 0]
        
        if len(highs) < 5 or len(lows) < 5:
            return
        
        hl_count = 0
        for i in range(1, min(len(lows), 10)):
            if lows[-(i)] > lows[-(i+1)] * (1 + self.HL_FORMATION_THRESHOLD_PCT / 100):
                hl_count += 1
        state.higher_lows_count = hl_count
        
        hh_count = 0
        for i in range(1, min(len(highs), 10)):
            if highs[-(i)] > highs[-(i+1)] * (1 + self.HH_FORMATION_THRESHOLD_PCT / 100):
                hh_count += 1
        state.higher_highs_count = hh_count
        
        lh_count = 0
        for i in range(1, min(len(highs), 10)):
            if highs[-(i)] < highs[-(i+1)] * (1 - self.LH_FORMATION_THRESHOLD_PCT / 100):
                lh_count += 1
        state.lower_highs_count = lh_count
        
        ll_count = 0
        for i in range(1, min(len(lows), 10)):
            if lows[-(i)] < lows[-(i+1)] * (1 - self.HL_FORMATION_THRESHOLD_PCT / 100):
                ll_count += 1
        state.lower_lows_count = ll_count
    
    def _update_volume_state(self, state: TokenPhaseState, candles: List[Dict]):
        """Update volume state - expanding or contracting"""
        
        volumes = [c.get('volume', c.get('v', 0)) for c in candles[-20:] if c.get('volume', c.get('v', 0)) > 0]
        
        if len(volumes) < 5:
            state.volume_state = VolumeState.NEUTRAL
            return
        
        avg_volume = sum(volumes) / len(volumes)
        state.avg_volume = avg_volume
        
        recent_avg = sum(volumes[-5:]) / 5 if len(volumes) >= 5 else avg_volume
        
        if avg_volume > 0:
            state.recent_volume_ratio = recent_avg / avg_volume
        
        if state.recent_volume_ratio > 1.3:
            state.volume_state = VolumeState.EXPANDING
        elif state.recent_volume_ratio < 0.7:
            state.volume_state = VolumeState.CONTRACTING
        else:
            state.volume_state = VolumeState.NEUTRAL
    
    def _update_trend_state(self, state: TokenPhaseState, candles: List[Dict]):
        """Determine if trend is bullish, bearish, or neutral"""
        
        if state.higher_lows_count >= 2 and state.higher_highs_count >= 1:
            state.trend_state = TrendState.BULLISH
        elif state.lower_highs_count >= 2 and state.lower_lows_count >= 1:
            state.trend_state = TrendState.BEARISH
        else:
            state.trend_state = TrendState.NEUTRAL
    
    def _update_support_state(self, state: TokenPhaseState, candles: List[Dict], current_price: float):
        """Track support level and current status"""
        
        lows = [c.get('low', c.get('l', 0)) for c in candles[-30:] if c.get('low', c.get('l', 0)) > 0]
        
        if len(lows) < 5:
            return
        
        sorted_lows = sorted(lows)
        support_candidates = sorted_lows[:5]
        major_support = sum(support_candidates) / len(support_candidates)
        state.major_support_price = major_support
        
        if major_support > 0:
            state.distance_to_support_pct = ((current_price - major_support) / major_support) * 100
        
        tolerance = 0.03
        
        if current_price > major_support * (1 + tolerance):
            state.support_state = SupportState.HOLDING
        elif current_price < major_support * (1 - tolerance):
            state.support_state = SupportState.BROKEN
        else:
            state.support_state = SupportState.TESTING
    
    def _check_bullish_trendline(self, state: TokenPhaseState, candles: List[Dict], current_price: float):
        """Check if bullish trendline is active (connecting higher-lows)"""
        
        if state.higher_lows_count < 2:
            state.bullish_trendline_price = 0
            state.bullish_trendline_slope = 0
            return
        
        lows = [c.get('low', c.get('l', 0)) for c in candles[-20:] if c.get('low', c.get('l', 0)) > 0]
        
        if len(lows) < 10:
            return
        
        swing_lows = []
        for i in range(2, len(lows) - 2):
            if lows[i] < lows[i-1] and lows[i] < lows[i-2] and lows[i] < lows[i+1] and lows[i] < lows[i+2]:
                swing_lows.append((i, lows[i]))
        
        if len(swing_lows) >= 2:
            idx1, low1 = swing_lows[-2]
            idx2, low2 = swing_lows[-1]
            
            if low2 > low1:
                slope = (low2 - low1) / (idx2 - idx1)
                candles_since_last = len(lows) - 1 - idx2
                projected_trendline = low2 + (slope * candles_since_last)
                
                state.bullish_trendline_price = projected_trendline
                state.bullish_trendline_slope = slope
    
    def _check_collapse_signals(self, state: TokenPhaseState, liquidity_usd: float, current_roi: float) -> bool:
        """Check for catastrophic collapse signals - immediate exit"""
        
        if current_roi <= -50:
            return True
        
        return False
    
    def _evaluate_phase_transitions(self, state: TokenPhaseState, candles: List[Dict], current_price: float, reasons: List[str]):
        """
        Evaluate phase transitions with ASYMMETRIC rules:
        - Fast to enter EXPANSION (1 candle if 2x volume)
        - Slow to exit EXPANSION (2 confirmations required)
        """
        
        current_phase = state.current_phase
        
        if current_phase == MarketPhase.UNKNOWN or current_phase == MarketPhase.ACCUMULATION:
            self._check_accumulation_to_expansion(state, candles, reasons)
        
        elif current_phase == MarketPhase.EXPANSION:
            self._check_expansion_to_distribution(state, candles, reasons)
        
        elif current_phase == MarketPhase.DISTRIBUTION:
            self._check_distribution_to_expansion(state, candles, reasons)
            self._check_distribution_to_collapse(state, candles, reasons)
    
    def _check_accumulation_to_expansion(self, state: TokenPhaseState, candles: List[Dict], reasons: List[str]):
        """
        ASYMMETRIC: Fast entry to expansion.
        - With 2x volume surge: 1 candle confirmation
        - Without: 2 candle confirmation
        """
        
        block_reasons = []
        
        has_higher_lows = state.higher_lows_count >= 2
        if not has_higher_lows:
            block_reasons.append(f"insufficient_higher_lows: {state.higher_lows_count}/2")
        
        has_volume_surge = state.recent_volume_ratio >= self.FAST_EXPANSION_VOLUME_SURGE
        
        closes = [c.get('close', c.get('c', 0)) for c in candles[-10:] if c.get('close', c.get('c', 0)) > 0]
        highs = [c.get('high', c.get('h', 0)) for c in candles[-20:] if c.get('high', c.get('h', 0)) > 0]
        
        resistance_broken = False
        if len(highs) >= 10 and len(closes) >= 2:
            old_high = max(highs[:-5]) if len(highs) > 5 else max(highs)
            recent_close = closes[-1]
            if recent_close > old_high:
                resistance_broken = True
        
        if not resistance_broken:
            block_reasons.append("resistance_not_broken")
        
        if has_volume_surge:
            confirmations_needed = self.EXPANSION_CONFIRMATION_FAST
        else:
            confirmations_needed = self.EXPANSION_CONFIRMATION_NORMAL
        
        if has_higher_lows and resistance_broken:
            state.expansion_confirmation_candles += 1
            
            if state.expansion_confirmation_candles >= confirmations_needed:
                volume_note = "with 2x volume surge (FAST)" if has_volume_surge else "normal confirmation"
                self._transition_to_phase(
                    state, 
                    MarketPhase.EXPANSION, 
                    f"Breakout confirmed {volume_note}: {state.higher_lows_count} HLs, resistance broken",
                    reasons
                )
                return
            else:
                block_reasons.append(f"awaiting_confirmation: {state.expansion_confirmation_candles}/{confirmations_needed}")
        else:
            state.expansion_confirmation_candles = 0
        
        if block_reasons:
            state.last_transition_blocked_reasons = block_reasons
            logger.debug(f"📊 [PHASE] EXPANSION blocked: {block_reasons}")
    
    def _check_expansion_to_distribution(self, state: TokenPhaseState, candles: List[Dict], reasons: List[str]):
        """
        ASYMMETRIC: Slow exit from expansion.
        Require 2 confirmations before transitioning to DISTRIBUTION.
        """
        
        block_reasons = []
        
        hh_failed = state.lower_highs_count >= 1
        
        volume_declining = state.volume_state == VolumeState.CONTRACTING
        
        if hh_failed:
            state.hh_fail_count += 1
        else:
            state.hh_fail_count = max(0, state.hh_fail_count - 1)
        
        if hh_failed and volume_declining:
            state.distribution_confirmation_candles += 1
            
            if state.distribution_confirmation_candles >= self.DISTRIBUTION_CONFIRMATION_REQUIRED:
                self._transition_to_phase(
                    state,
                    MarketPhase.DISTRIBUTION,
                    f"Distribution confirmed: HH failed {state.hh_fail_count}x, volume declining",
                    reasons
                )
                return
            else:
                block_reasons.append(f"awaiting_distribution_confirmation: {state.distribution_confirmation_candles}/{self.DISTRIBUTION_CONFIRMATION_REQUIRED}")
        else:
            state.distribution_confirmation_candles = 0
            if not hh_failed:
                block_reasons.append("higher_high_still_forming")
            if not volume_declining:
                block_reasons.append("volume_not_declining")
        
        if block_reasons:
            state.last_transition_blocked_reasons = block_reasons
    
    def _check_distribution_to_expansion(self, state: TokenPhaseState, candles: List[Dict], reasons: List[str]):
        """Check if distribution recovers back to expansion"""
        
        if state.trend_state == TrendState.BULLISH and state.volume_state == VolumeState.EXPANDING:
            if state.higher_lows_count >= 2 and state.higher_highs_count >= 1:
                self._transition_to_phase(
                    state,
                    MarketPhase.EXPANSION,
                    "Recovery: Bullish trend resumed with expanding volume",
                    reasons
                )
    
    def _check_distribution_to_collapse(self, state: TokenPhaseState, candles: List[Dict], reasons: List[str]):
        """Check if distribution turns into collapse"""
        
        if state.lower_lows_count >= 3 and state.volume_state == VolumeState.EXPANDING:
            self._transition_to_phase(
                state,
                MarketPhase.COLLAPSE,
                "Accelerating breakdown: 3+ lower-lows with expanding volume",
                reasons
            )
    
    def _check_expansion_fatigue(self, state: TokenPhaseState) -> bool:
        """
        Check for EXPANSION FATIGUE (Expert requirement):
        - HH fails twice
        - Volume declining
        
        When fatigued: Allow partial de-risk, not full exit
        """
        
        if state.current_phase != MarketPhase.EXPANSION:
            return False
        
        hh_failing = state.hh_fail_count >= self.EXPANSION_FATIGUE_HH_FAILS
        volume_weak = state.recent_volume_ratio < self.EXPANSION_FATIGUE_VOLUME_DECLINE
        
        return hh_failing and volume_weak
    
    def _transition_to_phase(self, state: TokenPhaseState, new_phase: MarketPhase, reason: str, reasons: List[str]):
        """Log and execute phase transition"""
        
        old_phase = state.current_phase
        
        log_entry = PhaseTransitionLog(
            timestamp=time.time(),
            from_phase=old_phase,
            to_phase=new_phase,
            reason=reason,
            blocked=False
        )
        state.transition_history.append(log_entry)
        
        state.current_phase = new_phase
        state.phase_entered_at = time.time()
        state.expansion_confirmation_candles = 0
        state.distribution_confirmation_candles = 0
        state.last_transition_blocked_reasons = []
        
        reasons.append(f"PHASE_TRANSITION: {old_phase.value} → {new_phase.value}: {reason}")
        logger.info(f"📊 [PHASE] {state.token_address[:8]}: {old_phase.value} → {new_phase.value}: {reason}")
    
    def _calculate_confidence(self, state: TokenPhaseState) -> float:
        """Calculate confidence in current phase classification"""
        
        confidence = 0.5
        
        if state.higher_lows_count >= 2:
            confidence += 0.1
        if state.higher_highs_count >= 1:
            confidence += 0.1
        if state.volume_state == VolumeState.EXPANDING:
            confidence += 0.1
        if state.bullish_trendline_price > 0:
            confidence += 0.1
        
        time_in_phase = time.time() - state.phase_entered_at
        if time_in_phase > 300:
            confidence += 0.1
        
        return min(1.0, confidence)
    
    def _create_default_classification(self, state: TokenPhaseState, reasons: List[str], reason: str) -> PhaseClassification:
        """Create default classification when data is insufficient"""
        
        reasons.append(reason)
        
        return PhaseClassification(
            phase=MarketPhase.UNKNOWN,
            trend_state=TrendState.NEUTRAL,
            support_state=SupportState.HOLDING,
            volume_state=VolumeState.NEUTRAL,
            confidence=0.3,
            reasons=reasons,
            ignore_support_breaks=False,
            allow_trailing_only=False,
            distance_to_support_pct=0.0,
            bullish_trendline_active=False,
            hh_fail_count=0,
            expansion_fatigue=False
        )
    
    def get_phase_log(self, token_address: str) -> Dict[str, Any]:
        """Get detailed phase state for logging/debugging"""
        
        if token_address not in self.token_states:
            return {"error": "Token not tracked"}
        
        state = self.token_states[token_address]
        
        return {
            "phase": state.current_phase.value,
            "trend_state": state.trend_state.value,
            "support_state": state.support_state.value,
            "volume_state": state.volume_state.value,
            "higher_lows_count": state.higher_lows_count,
            "higher_highs_count": state.higher_highs_count,
            "lower_highs_count": state.lower_highs_count,
            "hh_fail_count": state.hh_fail_count,
            "expansion_confirmation": state.expansion_confirmation_candles,
            "distribution_confirmation": state.distribution_confirmation_candles,
            "distance_to_support_pct": round(state.distance_to_support_pct, 2),
            "bullish_trendline_active": state.bullish_trendline_price > 0,
            "volume_ratio": round(state.recent_volume_ratio, 2),
            "last_transition_blocked": state.last_transition_blocked_reasons,
            "phase_age_seconds": round(time.time() - state.phase_entered_at, 1)
        }
    
    def cleanup_token(self, token_address: str):
        """Remove token from tracking"""
        if token_address in self.token_states:
            del self.token_states[token_address]
            logger.debug(f"📊 [PHASE] Cleaned up state for {token_address[:8]}...")


market_phase_classifier = MarketPhaseClassifier()
