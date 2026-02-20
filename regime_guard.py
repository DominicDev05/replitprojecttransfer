"""
REGIME AUTHORITY LAYER (Feb 19, 2026)

The highest authority before ANY sell decision executes.

Core insight from 50-page performance analysis:
- The bot interprets volatility as risk
- The market uses volatility as continuation fuel
- So the bot exits exactly where professional traders add risk

This module fixes that by making exits REGIME-AWARE instead of DAMAGE-AWARE.

HIERARCHY OF TRUTH:
    Market Phase → Trend Structure → Local Signals → Exit

Before any sell executes, the regime guard checks:
- What phase are we in? (EXPANSION vs DISTRIBUTION vs COLLAPSE)
- Is the trend structure intact? (trendline, higher-lows)
- Is momentum still alive? (volume, HH formation)

During EXPANSION:
    Full exit BLOCKED unless ALL 3 conditions true:
        1. Trendline break (bullish trendline violated)
        2. Momentum collapse (no new HH, momentum decelerating)
        3. Volume contraction OR sell climax

    Exceptions (always allowed):
        - Rug detection (liquidity = 0)
        - -50% absolute disaster floor
        - Honeypot detection

During DISTRIBUTION:
    Exits allowed with normal sensitivity

During COLLAPSE:
    All exits immediately approved
"""

import logging
import time
from dataclasses import dataclass, field
from typing import Dict, Any, Optional, List
from enum import Enum

logger = logging.getLogger(__name__)


class RegimePermissionLevel(Enum):
    ALLOW_ALL = "ALLOW_ALL"
    ALLOW_WITH_CONFIRMATION = "ALLOW_WITH_CONFIRMATION"
    BLOCK_EXITS = "BLOCK_EXITS"
    CATASTROPHIC_OVERRIDE = "CATASTROPHIC_OVERRIDE"


@dataclass
class RegimePermission:
    allow_full_exit: bool
    allow_tp: bool
    permission_level: RegimePermissionLevel
    require_confirmation_count: int = 0
    reasons: List[str] = field(default_factory=list)
    market_phase: str = "UNKNOWN"
    trendline_intact: bool = False
    momentum_alive: bool = False
    volume_healthy: bool = False
    is_expansion_pullback: bool = False


@dataclass
class ExpansionState:
    last_higher_high_time: float = 0.0
    consecutive_lower_highs: int = 0
    volume_declining_candles: int = 0
    trendline_break_confirmed: bool = False
    momentum_collapse_confirmed: bool = False
    volume_collapse_confirmed: bool = False
    pullback_start_price: float = 0.0
    pullback_start_time: float = 0.0
    max_price_in_expansion: float = 0.0
    tp_cooldown_until: float = 0.0
    last_tp_time: float = 0.0


class RegimeGuard:
    """
    Regime Authority Layer - sits ABOVE all exit decisions.
    
    Before any sell fires, it must pass through this guard.
    During EXPANSION phase, exits are heavily restricted.
    """
    
    CATASTROPHIC_ROI_FLOOR = -50.0
    LOSS_OVERRIDE_FLOOR = -35.0
    MAX_PULLBACK_IN_EXPANSION = 35.0
    TP_COOLDOWN_SECONDS = 300
    
    def __init__(self):
        self.expansion_states: Dict[str, ExpansionState] = {}
    
    def get_or_create_state(self, token_address: str) -> ExpansionState:
        if token_address not in self.expansion_states:
            self.expansion_states[token_address] = ExpansionState()
        return self.expansion_states[token_address]
    
    def evaluate(
        self,
        token_address: str,
        token_name: str,
        market_phase: str,
        current_roi: float,
        current_price: float,
        entry_price: float,
        chart_analysis: Dict[str, Any],
        is_rug_detected: bool = False,
        is_honeypot: bool = False,
        proposed_exit_reason: str = ""
    ) -> RegimePermission:
        """
        Main evaluation - called before ANY exit decision executes.
        
        Returns RegimePermission telling the exit system what it's allowed to do.
        """
        
        if is_rug_detected or is_honeypot:
            logger.warning(f"🚨 [{token_name}] REGIME GUARD: CATASTROPHIC OVERRIDE (rug/honeypot)")
            return RegimePermission(
                allow_full_exit=True,
                allow_tp=True,
                permission_level=RegimePermissionLevel.CATASTROPHIC_OVERRIDE,
                reasons=["RUG/HONEYPOT: Immediate exit approved"],
                market_phase=market_phase
            )
        
        if current_roi <= self.CATASTROPHIC_ROI_FLOOR:
            logger.warning(f"🚨 [{token_name}] REGIME GUARD: CATASTROPHIC OVERRIDE (ROI {current_roi:.1f}% <= {self.CATASTROPHIC_ROI_FLOOR}%)")
            return RegimePermission(
                allow_full_exit=True,
                allow_tp=True,
                permission_level=RegimePermissionLevel.CATASTROPHIC_OVERRIDE,
                reasons=[f"DISASTER FLOOR: ROI {current_roi:.1f}% below {self.CATASTROPHIC_ROI_FLOOR}%"],
                market_phase=market_phase
            )
        
        # 🆕 Feb 20, 2026: LOSS OVERRIDE at -35% with momentum confirmation
        # Prevents exit paralysis when multiple blockers stack up
        # At -35% loss + negative momentum → bypass ALL blockers
        if current_roi <= self.LOSS_OVERRIDE_FLOOR:
            momentum_negative = not self._check_momentum_alive(chart_analysis, self.get_or_create_state(token_address))
            if momentum_negative:
                logger.warning(f"🚨 [{token_name}] REGIME GUARD: LOSS OVERRIDE (ROI {current_roi:.1f}% <= {self.LOSS_OVERRIDE_FLOOR}% + momentum negative)")
                return RegimePermission(
                    allow_full_exit=True,
                    allow_tp=True,
                    permission_level=RegimePermissionLevel.CATASTROPHIC_OVERRIDE,
                    reasons=[f"LOSS OVERRIDE: ROI {current_roi:.1f}% below {self.LOSS_OVERRIDE_FLOOR}% with negative momentum → bypass all blockers"],
                    market_phase=market_phase
                )
            else:
                logger.info(f"⚠️ [{token_name}] REGIME GUARD: ROI {current_roi:.1f}% below {self.LOSS_OVERRIDE_FLOOR}% but momentum still alive - allowing phase evaluation")
        
        phase_upper = (market_phase or "UNKNOWN").upper()
        
        if phase_upper == "EXPANSION":
            return self._evaluate_expansion(
                token_address, token_name, current_roi, current_price,
                entry_price, chart_analysis, proposed_exit_reason
            )
        elif phase_upper == "DISTRIBUTION":
            return self._evaluate_distribution(
                token_address, token_name, current_roi, chart_analysis
            )
        elif phase_upper == "COLLAPSE":
            return RegimePermission(
                allow_full_exit=True,
                allow_tp=True,
                permission_level=RegimePermissionLevel.ALLOW_ALL,
                reasons=["COLLAPSE phase: All exits approved"],
                market_phase=phase_upper
            )
        else:
            return self._evaluate_unknown_phase(
                token_address, token_name, current_roi, chart_analysis
            )
    
    def _evaluate_expansion(
        self,
        token_address: str,
        token_name: str,
        current_roi: float,
        current_price: float,
        entry_price: float,
        chart_analysis: Dict[str, Any],
        proposed_exit_reason: str
    ) -> RegimePermission:
        """
        EXPANSION phase evaluation - the most critical logic.
        
        During expansion, exits are BLOCKED unless 3 conditions met:
        1. Trendline break
        2. Momentum collapse
        3. Volume contraction or sell climax
        """
        state = self.get_or_create_state(token_address)
        reasons = []
        
        trendline_intact = self._check_trendline_intact(chart_analysis)
        momentum_alive = self._check_momentum_alive(chart_analysis, state)
        volume_healthy = self._check_volume_healthy(chart_analysis, state)
        
        trendline_broken = not trendline_intact
        momentum_collapsed = not momentum_alive
        volume_collapsed = not volume_healthy
        
        if current_price > state.max_price_in_expansion:
            state.max_price_in_expansion = current_price
            state.last_higher_high_time = time.time()
        
        pullback_from_peak = 0.0
        if state.max_price_in_expansion > 0:
            pullback_from_peak = ((state.max_price_in_expansion - current_price) / state.max_price_in_expansion) * 100
        
        is_expansion_pullback = (
            pullback_from_peak > 0 and
            pullback_from_peak < self.MAX_PULLBACK_IN_EXPANSION and
            (trendline_intact or momentum_alive)
        )
        
        tp_on_cooldown = time.time() < state.tp_cooldown_until
        
        # 🆕 Feb 20, 2026: MOMENTUM COLLAPSE DETECTOR
        # Detects slow-bleed tops: sideways price + falling volume + shrinking volatility
        # Prevents holding through distribution disguised as consolidation
        momentum_collapse_detected = self._detect_momentum_collapse(chart_analysis, token_name)
        if momentum_collapse_detected and current_roi > -10:
            reasons.append(f"MOMENTUM COLLAPSE DETECTED: Sideways price + falling volume + shrinking volatility → exits allowed")
            logger.warning(f"💀 [{token_name}] REGIME GUARD: MOMENTUM COLLAPSE in EXPANSION - slow bleed detected, exits ALLOWED")
            return RegimePermission(
                allow_full_exit=True,
                allow_tp=True,
                permission_level=RegimePermissionLevel.ALLOW_WITH_CONFIRMATION,
                require_confirmation_count=1,
                reasons=reasons,
                market_phase="EXPANSION",
                trendline_intact=trendline_intact,
                momentum_alive=False,
                volume_healthy=False,
                is_expansion_pullback=False
            )
        
        conditions_met = sum([trendline_broken, momentum_collapsed, volume_collapsed])
        
        if conditions_met >= 3:
            reasons.append(f"EXPANSION EXIT APPROVED: All 3 conditions met (TL broken + momentum collapsed + volume collapsed)")
            logger.warning(f"🔓 [{token_name}] REGIME GUARD: EXPANSION EXIT APPROVED - all 3 conditions met")
            return RegimePermission(
                allow_full_exit=True,
                allow_tp=True,
                permission_level=RegimePermissionLevel.ALLOW_ALL,
                reasons=reasons,
                market_phase="EXPANSION",
                trendline_intact=False,
                momentum_alive=False,
                volume_healthy=False,
                is_expansion_pullback=False
            )
        
        if conditions_met >= 2:
            reasons.append(f"EXPANSION CAUTION: 2/3 conditions met ({self._describe_conditions(trendline_broken, momentum_collapsed, volume_collapsed)})")
            logger.info(f"⚠️ [{token_name}] REGIME GUARD: 2/3 exit conditions in EXPANSION - exits allowed with confirmation")
            return RegimePermission(
                allow_full_exit=True,
                allow_tp=True,
                permission_level=RegimePermissionLevel.ALLOW_WITH_CONFIRMATION,
                require_confirmation_count=1,
                reasons=reasons,
                market_phase="EXPANSION",
                trendline_intact=trendline_intact,
                momentum_alive=momentum_alive,
                volume_healthy=volume_healthy,
                is_expansion_pullback=is_expansion_pullback
            )
        
        allow_tp = not tp_on_cooldown and not is_expansion_pullback
        
        if is_expansion_pullback:
            reasons.append(f"EXPANSION PULLBACK: {pullback_from_peak:.1f}% from peak, {'TL intact' if trendline_intact else 'momentum alive'} → exits BLOCKED")
            logger.info(f"🛡️ [{token_name}] REGIME GUARD: EXPANSION PULLBACK ({pullback_from_peak:.1f}% from peak) - exits BLOCKED")
        elif tp_on_cooldown:
            cooldown_remaining = state.tp_cooldown_until - time.time()
            reasons.append(f"TP COOLDOWN: {cooldown_remaining:.0f}s remaining, momentum still strong → TPs blocked")
            logger.info(f"⏸️ [{token_name}] REGIME GUARD: TP COOLDOWN ({cooldown_remaining:.0f}s left)")
        else:
            reasons.append(f"EXPANSION HOLD: Only {conditions_met}/3 exit conditions met → exits BLOCKED, TPs allowed on green candles")
        
        logger.info(f"🛡️ [{token_name}] REGIME GUARD: EXPANSION - TL:{'intact' if trendline_intact else 'BROKEN'}, Mom:{'alive' if momentum_alive else 'DEAD'}, Vol:{'healthy' if volume_healthy else 'WEAK'} → {'BLOCK' if not allow_tp else 'TP OK'}")
        
        return RegimePermission(
            allow_full_exit=False,
            allow_tp=allow_tp,
            permission_level=RegimePermissionLevel.BLOCK_EXITS,
            reasons=reasons,
            market_phase="EXPANSION",
            trendline_intact=trendline_intact,
            momentum_alive=momentum_alive,
            volume_healthy=volume_healthy,
            is_expansion_pullback=is_expansion_pullback
        )
    
    def _evaluate_distribution(
        self,
        token_address: str,
        token_name: str,
        current_roi: float,
        chart_analysis: Dict[str, Any]
    ) -> RegimePermission:
        """DISTRIBUTION: exits allowed with normal sensitivity"""
        reasons = ["DISTRIBUTION phase: Exits allowed with normal sensitivity"]
        logger.info(f"📉 [{token_name}] REGIME GUARD: DISTRIBUTION - exits allowed")
        return RegimePermission(
            allow_full_exit=True,
            allow_tp=True,
            permission_level=RegimePermissionLevel.ALLOW_ALL,
            reasons=reasons,
            market_phase="DISTRIBUTION"
        )
    
    def _evaluate_unknown_phase(
        self,
        token_address: str,
        token_name: str,
        current_roi: float,
        chart_analysis: Dict[str, Any]
    ) -> RegimePermission:
        """UNKNOWN/ACCUMULATION: moderate protection"""
        trendline_intact = self._check_trendline_intact(chart_analysis)
        
        if trendline_intact and current_roi > -15:
            reasons = ["UNKNOWN/ACCUMULATION with trendline intact: Exits need confirmation"]
            return RegimePermission(
                allow_full_exit=False,
                allow_tp=True,
                permission_level=RegimePermissionLevel.ALLOW_WITH_CONFIRMATION,
                require_confirmation_count=1,
                reasons=reasons,
                market_phase="UNKNOWN",
                trendline_intact=True
            )
        
        return RegimePermission(
            allow_full_exit=True,
            allow_tp=True,
            permission_level=RegimePermissionLevel.ALLOW_ALL,
            reasons=["UNKNOWN phase, no trendline protection: Exits allowed"],
            market_phase="UNKNOWN"
        )
    
    def _check_trendline_intact(self, chart_analysis: Dict[str, Any]) -> bool:
        """Check if bullish trendline is still intact"""
        if not chart_analysis:
            return False
        
        diagonal = chart_analysis.get('diagonal_analysis', {})
        if isinstance(diagonal, dict):
            ascending = diagonal.get('ascending_support')
            if isinstance(ascending, dict) and ascending.get('touches', 0) >= 2:
                tl_value = ascending.get('current_value', 0)
                current_price_approx = chart_analysis.get('current_price', 0)
                if not current_price_approx:
                    candles = chart_analysis.get('candles', [])
                    if candles and isinstance(candles[-1], dict):
                        current_price_approx = candles[-1].get('close', 0)
                
                if tl_value > 0 and current_price_approx > 0:
                    if current_price_approx >= tl_value * 0.95:
                        return True
        
        candles = chart_analysis.get('candles', [])
        if isinstance(candles, list) and len(candles) >= 6:
            lows = [c.get('low', 0) for c in candles[-8:] if isinstance(c, dict) and c.get('low', 0) > 0]
            if len(lows) >= 4:
                hl_count = sum(1 for i in range(1, len(lows)) if lows[i] > lows[i-1] * 0.995)
                if hl_count >= 3:
                    return True
        
        return False
    
    def _check_momentum_alive(self, chart_analysis: Dict[str, Any], state: ExpansionState) -> bool:
        """Check if upward momentum is still present"""
        if not chart_analysis:
            return False
        
        candles = chart_analysis.get('candles', [])
        if not isinstance(candles, list) or len(candles) < 5:
            return True
        
        recent = candles[-8:] if len(candles) >= 8 else candles
        highs = [c.get('high', 0) for c in recent if isinstance(c, dict) and c.get('high', 0) > 0]
        
        if len(highs) < 3:
            return True
        
        max_high = max(highs)
        max_idx = highs.index(max_high)
        
        if max_idx >= len(highs) - 3:
            state.consecutive_lower_highs = 0
            return True
        
        lower_high_count = 0
        for i in range(max_idx + 1, len(highs)):
            if highs[i] < highs[i-1]:
                lower_high_count += 1
        
        if lower_high_count >= 3:
            state.consecutive_lower_highs = lower_high_count
            return False
        
        time_since_hh = time.time() - state.last_higher_high_time if state.last_higher_high_time > 0 else 0
        if time_since_hh > 600 and state.consecutive_lower_highs >= 2:
            return False
        
        return True
    
    def _check_volume_healthy(self, chart_analysis: Dict[str, Any], state: ExpansionState) -> bool:
        """Check if volume supports continuation"""
        if not chart_analysis:
            return True
        
        candles = chart_analysis.get('candles', [])
        if not isinstance(candles, list) or len(candles) < 6:
            return True
        
        recent = candles[-6:]
        volumes = [c.get('volume', 0) for c in recent if isinstance(c, dict)]
        
        if len(volumes) < 4:
            return True
        
        earlier_avg = sum(volumes[:3]) / 3 if sum(volumes[:3]) > 0 else 1
        later_avg = sum(volumes[3:]) / len(volumes[3:]) if sum(volumes[3:]) > 0 else 0
        
        if earlier_avg > 0 and later_avg < earlier_avg * 0.3:
            state.volume_declining_candles += 1
            if state.volume_declining_candles >= 3:
                return False
        else:
            state.volume_declining_candles = max(0, state.volume_declining_candles - 1)
        
        green_vols = []
        red_vols = []
        for c in recent:
            if not isinstance(c, dict):
                continue
            vol = c.get('volume', 0)
            if c.get('close', 0) >= c.get('open', 0):
                green_vols.append(vol)
            else:
                red_vols.append(vol)
        
        if red_vols and green_vols:
            avg_red = sum(red_vols) / len(red_vols)
            avg_green = sum(green_vols) / len(green_vols)
            if avg_red > avg_green * 2.5:
                return False
        
        return True
    
    def _detect_momentum_collapse(self, chart_analysis: Dict[str, Any], token_name: str) -> bool:
        """
        🆕 Feb 20, 2026: MOMENTUM COLLAPSE DETECTOR
        
        Detects slow-bleed tops where:
        1. Price is sideways (low range relative to ATR)
        2. Volume is falling (recent < earlier average)
        3. Volatility is shrinking (candle ranges getting smaller)
        
        This catches distribution disguised as consolidation and prevents
        holding through slow descents that don't trigger normal exits.
        """
        if not chart_analysis:
            return False
        
        candles = chart_analysis.get('candles', [])
        if not isinstance(candles, list) or len(candles) < 8:
            return False
        
        recent = candles[-8:]
        
        closes = [c.get('close', 0) for c in recent if isinstance(c, dict) and c.get('close', 0) > 0]
        if len(closes) < 6:
            return False
        
        avg_close = sum(closes) / len(closes)
        if avg_close <= 0:
            return False
        max_deviation = max(abs(c - avg_close) / avg_close * 100 for c in closes)
        price_sideways = max_deviation < 5.0
        
        volumes = [c.get('volume', 0) for c in recent if isinstance(c, dict)]
        if len(volumes) < 6:
            return False
        earlier_vol = sum(volumes[:4]) / 4 if sum(volumes[:4]) > 0 else 1
        later_vol = sum(volumes[4:]) / len(volumes[4:]) if len(volumes[4:]) > 0 else 0
        volume_falling = later_vol < earlier_vol * 0.5
        
        ranges = []
        for c in recent:
            if isinstance(c, dict):
                h = c.get('high', 0)
                l = c.get('low', 0)
                if h > 0 and l > 0:
                    ranges.append((h - l) / l * 100)
        
        if len(ranges) < 6:
            return False
        earlier_range = sum(ranges[:4]) / 4 if ranges[:4] else 1
        later_range = sum(ranges[4:]) / len(ranges[4:]) if ranges[4:] else 0
        volatility_shrinking = later_range < earlier_range * 0.4
        
        signals = sum([price_sideways, volume_falling, volatility_shrinking])
        
        if signals >= 3:
            logger.info(f"💀 [{token_name}] MOMENTUM COLLAPSE: sideways={price_sideways} (dev {max_deviation:.1f}%), "
                       f"vol_falling={volume_falling} ({later_vol:.0f} vs {earlier_vol:.0f}), "
                       f"vol_shrink={volatility_shrinking} ({later_range:.2f}% vs {earlier_range:.2f}%)")
            return True
        
        return False
    
    def activate_tp_cooldown(self, token_address: str, token_name: str):
        """
        Called AFTER a TP fires. Activates cooldown if momentum is still strong.
        Prevents taking multiple TPs during an active impulse move.
        """
        state = self.get_or_create_state(token_address)
        state.tp_cooldown_until = time.time() + self.TP_COOLDOWN_SECONDS
        state.last_tp_time = time.time()
        logger.info(f"⏸️ [{token_name}] TP COOLDOWN ACTIVATED: {self.TP_COOLDOWN_SECONDS}s cooldown after TP")
    
    def should_block_tp_momentum(
        self,
        token_address: str,
        token_name: str,
        chart_analysis: Dict[str, Any]
    ) -> bool:
        """
        Check if TP should be blocked because momentum is still strong.
        Called before TP execution.
        
        Block TP when:
        - Still making higher highs
        - Volume rising
        - No expansion fatigue
        """
        state = self.get_or_create_state(token_address)
        
        if time.time() < state.tp_cooldown_until:
            logger.info(f"⏸️ [{token_name}] TP BLOCKED: Cooldown active ({state.tp_cooldown_until - time.time():.0f}s left)")
            return True
        
        if not chart_analysis:
            return False
        
        candles = chart_analysis.get('candles', [])
        if not isinstance(candles, list) or len(candles) < 4:
            return False
        
        last_3 = candles[-3:]
        green_count = sum(1 for c in last_3 if isinstance(c, dict) and c.get('close', 0) > c.get('open', 0))
        
        highs = [c.get('high', 0) for c in last_3 if isinstance(c, dict)]
        making_hh = len(highs) >= 2 and all(highs[i] >= highs[i-1] * 0.99 for i in range(1, len(highs)))
        
        volumes = [c.get('volume', 0) for c in last_3 if isinstance(c, dict)]
        vol_rising = len(volumes) >= 2 and volumes[-1] > volumes[0] * 0.8
        
        if green_count >= 2 and making_hh and vol_rising:
            logger.info(f"⏸️ [{token_name}] TP BLOCKED: Active impulse ({green_count} green candles, HH forming, volume strong)")
            return True
        
        return False
    
    def cleanup_token(self, token_address: str):
        """Remove state when token monitoring ends"""
        self.expansion_states.pop(token_address, None)
    
    def _describe_conditions(self, tl_broken: bool, mom_collapsed: bool, vol_collapsed: bool) -> str:
        parts = []
        if tl_broken:
            parts.append("TL broken")
        if mom_collapsed:
            parts.append("momentum collapsed")
        if vol_collapsed:
            parts.append("volume collapsed")
        return ", ".join(parts) if parts else "none"


regime_guard = RegimeGuard()


def get_regime_guard() -> RegimeGuard:
    """Get the singleton instance"""
    return regime_guard
