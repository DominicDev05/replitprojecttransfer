"""
THREE-LAYER EXIT ARCHITECTURE
Expert-approved professional memecoin exit system

Philosophy: "Selling is normal once extended. Holding must be earned."

Layer 0: ROI Autopilot - Hard guarantees (non-negotiable)
Layer 1: Anticipatory Exit - Sell into strength at ROI >= 80%
Layer 2: Contextual Exit - Structure weakening at ROI >= 30%
Layer 3: Defensive Exit - Stop-loss and support breaks

CRITICAL: This system runs BEFORE legacy exit logic and can OVERRIDE it.
When this system returns an action, legacy HOLD boosts are IGNORED.
"""

import logging
import time
from typing import Dict, Any, Optional, Tuple, List
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


class ExitLayer(Enum):
    LAYER0_AUTOPILOT = "LAYER0_AUTOPILOT"
    LAYER1_ANTICIPATORY = "LAYER1_ANTICIPATORY"
    LAYER2_CONTEXTUAL = "LAYER2_CONTEXTUAL"
    LAYER3_DEFENSIVE = "LAYER3_DEFENSIVE"
    HOLD_AUTHORITY = "HOLD_AUTHORITY"


class ExitAction(Enum):
    NO_ACTION = "NO_ACTION"
    TP15 = "TP15"
    TP25 = "TP25"
    TP35 = "TP35"
    TP50 = "TP50"
    TP75 = "TP75"
    FULL_EXIT = "FULL_EXIT"
    HOLD = "HOLD"


@dataclass
class LayerDecision:
    """Result from a layer evaluation"""
    layer: ExitLayer
    action: ExitAction
    triggered: bool
    signals_fired: List[str]
    reason: str
    bypass_hold: bool = False


@dataclass
class LayeredExitResult:
    """Final result from the layered exit system"""
    action: ExitAction
    percent_to_exit: float
    layer_triggered: ExitLayer
    reason: str
    signals: List[str]
    hold_blocked: bool
    hold_block_reasons: List[str]
    layer_decisions: List[LayerDecision]


class LayeredExitSystem:
    """
    Three-layer exit architecture that trades like an expert memecoin distributor.
    
    Runs in strict priority order:
    1. Layer 0 (ROI Autopilot) - Hard guarantees
    2. Layer 1 (Anticipatory) - Sell into strength
    3. Layer 2 (Contextual) - Structure weakening
    4. Layer 3 (Defensive) - Stop-loss
    
    HOLD is only checked AFTER layers 0-3 and can be BLOCKED at high ROI.
    """
    
    def __init__(self):
        self.tp_history: Dict[str, List[Dict]] = {}
        
        # 🔥 Jan 9, 2026: Added lower TP thresholds to capture mid-grade moves
        # Expert recommendation: boobs hit +50% three times but never took profit
        # because the lowest threshold was 75%. Now we start taking profits at +30%.
        self.autopilot_thresholds = {
            30: {'action': ExitAction.TP15, 'cumulative': 15},   # 🆕 First profit at +30%
            50: {'action': ExitAction.TP25, 'cumulative': 40},   # 🆕 More at +50% (would have saved boobs)
            75: {'action': ExitAction.TP15, 'cumulative': 55},   # Original threshold, now TP15 more
            120: {'action': ExitAction.TP25, 'cumulative': 80},  # Adjusted cumulative
            180: {'action': ExitAction.TP35, 'cumulative': 100}, # Full exit at +180%
        }
        
        # 🔥 Jan 9, 2026: Relaxed anticipatory signals at lower ROI ranges
        # Since we now take profits earlier, we can be more aggressive with anticipatory exits
        self.anticipatory_signal_requirements = {
            (30, 60): 3,   # 🆕 Added - at lower ROI, need 3 signals
            (60, 120): 2,  # 🔥 Relaxed from 3 to 2
            (120, 200): 1, # 🔥 Relaxed from 2 to 1
            (200, float('inf')): 1
        }
    
    def evaluate(
        self,
        token_address: str,
        token_name: str,
        current_roi: float,
        max_roi: float,
        peak_roi: float,
        current_price: float,
        entry_price: float,
        tracking_state: Any,
        chart_analysis: Dict[str, Any],
        technical_context: Dict[str, Any]
    ) -> LayeredExitResult:
        """
        Main evaluation function - runs all layers in priority order.
        
        Returns a LayeredExitResult with the action to take.
        """
        layer_decisions = []
        
        # ============================================================================
        # 🔥 FAILSAFE OVERRIDE (Jan 7, 2026) - Non-negotiable circuit breaker
        # This fires BEFORE any layer checks. No debate, no HOLD override.
        # Guarantees we NEVER ride garbage to -60%.
        #
        # Rule: IF ROI <= -15% AND token_age < 4h → FORCE EXIT
        # ============================================================================
        failsafe_result = self._check_failsafe_override(
            token_name, token_address, current_roi, tracking_state
        )
        if failsafe_result is not None:
            layer_decisions.append(failsafe_result)
            return self._create_result(failsafe_result, layer_decisions)
        # ============================================================================
        
        cumulative_tp_pct = self._get_cumulative_tp_pct(token_address)
        drawdown_from_peak = peak_roi - current_roi if peak_roi > current_roi else 0
        
        layer0 = self._evaluate_layer0_autopilot(
            token_name, current_roi, max_roi, cumulative_tp_pct
        )
        layer_decisions.append(layer0)
        self._log_layer_decision(token_name, layer0)
        
        if layer0.triggered:
            return self._create_result(layer0, layer_decisions)
        
        layer1 = self._evaluate_layer1_anticipatory(
            token_name, current_roi, peak_roi, drawdown_from_peak,
            chart_analysis, technical_context, tracking_state
        )
        layer_decisions.append(layer1)
        self._log_layer_decision(token_name, layer1)
        
        if layer1.triggered:
            return self._create_result(layer1, layer_decisions)
        
        layer2 = self._evaluate_layer2_contextual(
            token_name, current_roi, peak_roi, drawdown_from_peak,
            chart_analysis, technical_context, tracking_state
        )
        layer_decisions.append(layer2)
        self._log_layer_decision(token_name, layer2)
        
        if layer2.triggered:
            return self._create_result(layer2, layer_decisions)
        
        layer3 = self._evaluate_layer3_defensive(
            token_name, current_roi, max_roi, current_price, entry_price,
            chart_analysis, tracking_state
        )
        layer_decisions.append(layer3)
        self._log_layer_decision(token_name, layer3)
        
        if layer3.triggered:
            return self._create_result(layer3, layer_decisions)
        
        hold_decision, hold_blocked, hold_block_reasons = self._check_hold_authority(
            token_name, current_roi, peak_roi, drawdown_from_peak,
            chart_analysis, technical_context
        )
        layer_decisions.append(hold_decision)
        self._log_layer_decision(token_name, hold_decision)
        
        return LayeredExitResult(
            action=ExitAction.HOLD,
            percent_to_exit=0,
            layer_triggered=ExitLayer.HOLD_AUTHORITY,
            reason=hold_decision.reason,
            signals=[],
            hold_blocked=hold_blocked,
            hold_block_reasons=hold_block_reasons,
            layer_decisions=layer_decisions
        )
    
    def _evaluate_layer0_autopilot(
        self,
        token_name: str,
        current_roi: float,
        max_roi: float,
        cumulative_tp_pct: float
    ) -> LayerDecision:
        """
        Layer 0: ROI Autopilot - Hard guarantees (non-negotiable)
        
        These are GUARANTEES, not suggestions. They ALWAYS execute.
        
        Thresholds (expert-approved Jan 7, 2026):
        +75%  → TP15 (take first profit early)
        +120% → TP25 (cumulative 40%)
        +180% → TP35 (cumulative 75%)
        +250% → TP25 more (full exit unless making new ATH)
        """
        signals = []
        
        for roi_threshold, tp_config in sorted(self.autopilot_thresholds.items()):
            if current_roi >= roi_threshold and cumulative_tp_pct < tp_config['cumulative']:
                action = tp_config['action']
                signals.append(f"ROI {current_roi:.0f}% >= {roi_threshold}% threshold")
                signals.append(f"Cumulative TP {cumulative_tp_pct:.0f}% < {tp_config['cumulative']}%")
                
                return LayerDecision(
                    layer=ExitLayer.LAYER0_AUTOPILOT,
                    action=action,
                    triggered=True,
                    signals_fired=signals,
                    reason=f"AUTOPILOT: ROI +{current_roi:.0f}% hit {roi_threshold}% threshold → {action.value}",
                    bypass_hold=True
                )
        
        return LayerDecision(
            layer=ExitLayer.LAYER0_AUTOPILOT,
            action=ExitAction.NO_ACTION,
            triggered=False,
            signals_fired=[f"ROI {current_roi:.0f}% below thresholds or TPs already taken"],
            reason=f"No autopilot threshold met (ROI: {current_roi:.0f}%, cumulative TP: {cumulative_tp_pct:.0f}%)",
            bypass_hold=False
        )
    
    def _evaluate_layer1_anticipatory(
        self,
        token_name: str,
        current_roi: float,
        peak_roi: float,
        drawdown_from_peak: float,
        chart_analysis: Dict[str, Any],
        technical_context: Dict[str, Any],
        tracking_state: Any
    ) -> LayerDecision:
        """
        Layer 1: Anticipatory Exit - Sell INTO strength, not AFTER weakness
        
        🔥 Jan 9, 2026: Lowered activation from 60% to 30% to match new TP thresholds
        Active when ROI >= 30%
        
        Signal requirements (ROI-scaled):
        - 30-60%: 3 signals required
        - 60-120%: 2 signals required (relaxed from 3)
        - 120-200%: 1 signal (relaxed from 2)
        - 200%+: 1 strong signal
        
        NO HOLD override allowed at this layer.
        """
        if current_roi < 30:
            return LayerDecision(
                layer=ExitLayer.LAYER1_ANTICIPATORY,
                action=ExitAction.NO_ACTION,
                triggered=False,
                signals_fired=[f"ROI {current_roi:.0f}% < 30% - Layer 1 not active"],
                reason="Anticipatory layer requires ROI >= 30%",
                bypass_hold=False
            )
        
        signals_detected = []
        
        momentum_1h = technical_context.get('momentum_1h', 0)
        momentum_5m = technical_context.get('momentum_5m', 0)
        if momentum_1h > 0 and momentum_5m < momentum_1h * 0.5:
            signals_detected.append("velocity_decay")
        
        rsi = chart_analysis.get('rsi', 50)
        rsi_slope = chart_analysis.get('rsi_slope', 0)
        if rsi > 70 and rsi_slope <= 0:
            signals_detected.append("rsi_flattening")
        
        price_change_1h = technical_context.get('price_change_1h', 0)
        if price_change_1h > 50 and current_roi > 100:
            signals_detected.append("parabolic_structure")
        
        if peak_roi > 0 and current_roi >= peak_roi * 0.95:
            signals_detected.append("near_session_high")
        
        trend_direction = chart_analysis.get('trend_direction', 'neutral')
        has_lower_high = chart_analysis.get('has_lower_high', False)
        if has_lower_high or trend_direction == 'weakening':
            signals_detected.append("first_lower_high")
        
        continuation_failed = chart_analysis.get('continuation_failed', False)
        if continuation_failed:
            signals_detected.append("failed_continuation")
        
        required_signals = 3
        for (roi_min, roi_max), req in self.anticipatory_signal_requirements.items():
            if roi_min <= current_roi < roi_max:
                required_signals = req
                break
        
        signals_met = len(signals_detected) >= required_signals
        
        if signals_met:
            action = ExitAction.TP25
            return LayerDecision(
                layer=ExitLayer.LAYER1_ANTICIPATORY,
                action=action,
                triggered=True,
                signals_fired=signals_detected,
                reason=f"ANTICIPATORY: {len(signals_detected)}/{required_signals} exhaustion signals at +{current_roi:.0f}% ROI → {action.value}",
                bypass_hold=True
            )
        
        return LayerDecision(
            layer=ExitLayer.LAYER1_ANTICIPATORY,
            action=ExitAction.NO_ACTION,
            triggered=False,
            signals_fired=signals_detected,
            reason=f"Only {len(signals_detected)}/{required_signals} signals (need more for ROI {current_roi:.0f}%)",
            bypass_hold=False
        )
    
    def _evaluate_layer2_contextual(
        self,
        token_name: str,
        current_roi: float,
        peak_roi: float,
        drawdown_from_peak: float,
        chart_analysis: Dict[str, Any],
        technical_context: Dict[str, Any],
        tracking_state: Any
    ) -> LayerDecision:
        """
        Layer 2: Contextual Exit - Structure weakening
        
        🔥 Jan 9, 2026: Enhanced with Distribution TP Rule per expert
        Active when ROI >= 20% (lowered from 30% to catch distribution earlier)
        
        Triggers:
        - Negative trendline forming
        - Rejection at resistance (2x fails = distribution TP)
        - Failure to make higher highs
        - Repeated support tests
        
        🆕 DISTRIBUTION TP RULE (Expert recommendation):
        If price hits same resistance 2x, fails to break, AND volume drops → TP50%
        This would have saved the boobs trade which hit +50% three times.
        """
        # 🔥 Lowered activation threshold from 30% to 20%
        if current_roi < 20:
            return LayerDecision(
                layer=ExitLayer.LAYER2_CONTEXTUAL,
                action=ExitAction.NO_ACTION,
                triggered=False,
                signals_fired=[f"ROI {current_roi:.0f}% < 20% - Layer 2 not active"],
                reason="Contextual layer requires ROI >= 20%",
                bypass_hold=False
            )
        
        signals_detected = []
        
        descending_resistance = chart_analysis.get('descending_resistance', False)
        if descending_resistance:
            signals_detected.append("descending_resistance")
        
        at_resistance = chart_analysis.get('at_resistance', False)
        rejection_count = chart_analysis.get('resistance_rejection_count', 0)
        volume_declining = technical_context.get('volume_declining', False) or chart_analysis.get('volume_declining', False)
        
        # 🆕 DISTRIBUTION TP RULE (Jan 9, 2026 v2): Expert recommendation
        # If hit resistance 2x + volume declining → This is distribution, exit NOW
        # boobs hit +50% THREE times and we never took profit - this would have saved it
        
        # 🔥 ROBUST REJECTION COUNTING: Multiple sources to detect repeated failures
        # Problem: chart_analysis['resistance_rejection_count'] may be 0 even when rejections happened
        # Solution: Use multiple indicators to infer rejection count
        
        # Source 1: Explicit rejection count from chart analysis
        inferred_rejection_count = rejection_count
        
        # Source 2: If at resistance now, that's at least 1
        if at_resistance:
            inferred_rejection_count = max(inferred_rejection_count, 1)
        
        # Source 3: Consecutive lower highs = repeated failures to break resistance
        consecutive_lower_highs = chart_analysis.get('consecutive_lower_highs', 0)
        if consecutive_lower_highs >= 1:
            inferred_rejection_count = max(inferred_rejection_count, consecutive_lower_highs + 1)
        
        # Source 4: If we've hit high ROI multiple times (peak tracking)
        peak_roi = chart_analysis.get('peak_roi', current_roi)
        times_near_peak = chart_analysis.get('times_near_peak', 0)
        # If current ROI is within 10% of peak and we've been here before, count as rejection
        if peak_roi > 0 and current_roi >= (peak_roi * 0.9):
            if times_near_peak >= 2:
                inferred_rejection_count = max(inferred_rejection_count, times_near_peak)
        
        # Source 5: RSI divergence - price trying to go up but RSI not confirming
        bearish_divergence = technical_context.get('bearish_divergence', False) or chart_analysis.get('bearish_divergence', False)
        if bearish_divergence and at_resistance:
            inferred_rejection_count = max(inferred_rejection_count, 2)  # Divergence = strong rejection signal
        
        # Use the inferred count
        rejection_count = inferred_rejection_count
        
        # Log the rejection count for debugging
        if rejection_count >= 1:
            logger.info(f"   🔍 [LAYER2] {token_name}: Inferred rejection count = {rejection_count} (sources: chart={chart_analysis.get('resistance_rejection_count', 0)}, at_res={at_resistance}, lower_highs={consecutive_lower_highs})")
        
        # 🔥 PRIORITY CHECK: Distribution detection (exits immediately if triggered)
        if rejection_count >= 2:
            signals_detected.append(f"resistance_rejection_x{rejection_count}")
            
            # If volume is declining OR we've hit resistance 3+ times, this is distribution
            # boobs hit 50% THREE times - even without explicit volume data, 3x rejection = exit
            if volume_declining or rejection_count >= 3:
                if volume_declining:
                    signals_detected.append("distribution_volume_decline")
                logger.warning(f"   🔔 [LAYER2] {token_name}: Distribution detected - {rejection_count}x resistance rejection" + (" + volume decline" if volume_declining else " (3x rejection threshold)"))
                # Force immediate TP50 regardless of other signals
                return LayerDecision(
                    layer=ExitLayer.LAYER2_CONTEXTUAL,
                    action=ExitAction.TP50,
                    triggered=True,
                    signals_fired=signals_detected,
                    reason=f"DISTRIBUTION TP: {rejection_count}x resistance rejection" + (" + declining volume" if volume_declining else " (forced at 3x)") + " → TP50% (save profits before dump)",
                    bypass_hold=True
                )
        
        # Add as regular signal if not distribution-level (1 rejection = warning)
        if rejection_count >= 1:
            if f"resistance_rejection_x{rejection_count}" not in signals_detected:
                signals_detected.append("resistance_hit")
        
        higher_high_failed = chart_analysis.get('higher_high_failed', False)
        consecutive_lower_highs = chart_analysis.get('consecutive_lower_highs', 0)
        if higher_high_failed or consecutive_lower_highs >= 2:
            signals_detected.append("failed_higher_high")
        
        support_test_count = chart_analysis.get('support_test_count', 0)
        if support_test_count >= 3:
            signals_detected.append("repeated_support_tests")
        
        # 🆕 Check for volume imbalance (more sells than buys)
        buy_sell_ratio = technical_context.get('buy_sell_ratio', 1.0)
        if buy_sell_ratio < 0.7:  # More than 30% more sells than buys
            signals_detected.append("sell_pressure")
        
        # Trigger if 2+ signals detected
        if len(signals_detected) >= 2:
            action = ExitAction.TP25 if current_roi < 50 else ExitAction.TP50
            return LayerDecision(
                layer=ExitLayer.LAYER2_CONTEXTUAL,
                action=action,
                triggered=True,
                signals_fired=signals_detected,
                reason=f"CONTEXTUAL: Structure weakening ({', '.join(signals_detected)}) → {action.value}",
                bypass_hold=True
            )
        
        # 🆕 Single strong signal with high ROI should still trigger (relaxed requirement)
        if len(signals_detected) >= 1 and current_roi >= 40:
            action = ExitAction.TP15
            return LayerDecision(
                layer=ExitLayer.LAYER2_CONTEXTUAL,
                action=action,
                triggered=True,
                signals_fired=signals_detected,
                reason=f"CONTEXTUAL: Early weakness at +{current_roi:.0f}% ({', '.join(signals_detected)}) → {action.value}",
                bypass_hold=True
            )
        
        return LayerDecision(
            layer=ExitLayer.LAYER2_CONTEXTUAL,
            action=ExitAction.NO_ACTION,
            triggered=False,
            signals_fired=signals_detected,
            reason=f"Structure holding - {len(signals_detected)} weakness signals (need 2, or 1 at ROI≥40%)",
            bypass_hold=False
        )
    
    def _check_failsafe_override(
        self,
        token_name: str,
        token_address: str,
        current_roi: float,
        tracking_state: Any
    ) -> Optional[LayerDecision]:
        """
        🔥 FAILSAFE OVERRIDE (Jan 7, 2026)
        
        Non-negotiable circuit breaker that fires BEFORE any layer checks.
        No debate, no HOLD override. Guarantees we NEVER ride garbage to -60%.
        
        Rule: IF ROI <= -15% AND token_age < 4h → FORCE EXIT
        
        This is the ultimate safety net when all other layers fail.
        """
        # Get token age from tracking state
        monitoring_start = None
        if hasattr(tracking_state, 'monitoring_start_time'):
            monitoring_start = tracking_state.monitoring_start_time
        elif isinstance(tracking_state, dict):
            monitoring_start = tracking_state.get('monitoring_start_time')
        
        # Calculate token age in minutes
        token_age_minutes = 0
        if monitoring_start:
            try:
                if isinstance(monitoring_start, (int, float)):
                    token_age_minutes = (time.time() - monitoring_start) / 60
                else:
                    # Already in datetime format
                    token_age_minutes = (time.time() - monitoring_start.timestamp()) / 60
            except Exception:
                token_age_minutes = 0
        
        # FAILSAFE CONDITIONS:
        # 1. ROI <= -15%
        # 2. Token age < 4 hours (240 minutes)
        FAILSAFE_ROI_THRESHOLD = -15
        FAILSAFE_MAX_AGE_MINUTES = 240  # 4 hours
        
        if current_roi <= FAILSAFE_ROI_THRESHOLD and token_age_minutes < FAILSAFE_MAX_AGE_MINUTES:
            logger.error(f"🚨🚨🚨 [FAILSAFE] {token_name}: FORCE EXIT TRIGGERED! 🚨🚨🚨")
            logger.error(f"🚨 [FAILSAFE] ROI {current_roi:.2f}% <= {FAILSAFE_ROI_THRESHOLD}% AND age {token_age_minutes:.0f}min < {FAILSAFE_MAX_AGE_MINUTES}min")
            logger.error(f"🚨 [FAILSAFE] This is a NON-NEGOTIABLE circuit breaker - no layers, no debate, no HOLD override")
            
            # Import decision logger for unified logging
            try:
                from decision_logger import DecisionLogger
                DecisionLogger.exit_force(
                    token_id=token_name,
                    roi=current_roi,
                    token_age_minutes=int(token_age_minutes),
                    details={
                        "threshold": FAILSAFE_ROI_THRESHOLD,
                        "max_age": FAILSAFE_MAX_AGE_MINUTES,
                        "address": token_address[:8]
                    }
                )
            except ImportError:
                pass
            
            return LayerDecision(
                layer=ExitLayer.LAYER3_DEFENSIVE,  # Use Layer 3 enum for compatibility
                action=ExitAction.FULL_EXIT,
                triggered=True,
                signals_fired=[
                    f"FAILSAFE: ROI {current_roi:.1f}% <= {FAILSAFE_ROI_THRESHOLD}%",
                    f"FAILSAFE: Age {token_age_minutes:.0f}min < {FAILSAFE_MAX_AGE_MINUTES}min (4h)",
                    "FAILSAFE: Non-negotiable circuit breaker"
                ],
                reason=f"FAILSAFE FORCE EXIT: ROI {current_roi:.1f}% at {token_age_minutes:.0f}min age → IMMEDIATE EXIT (no debate)",
                bypass_hold=True
            )
        
        # Failsafe not triggered - return None to continue normal layer evaluation
        return None
    
    def _evaluate_layer3_defensive(
        self,
        token_name: str,
        current_roi: float,
        max_roi: float,
        current_price: float,
        entry_price: float,
        chart_analysis: Dict[str, Any],
        tracking_state: Any
    ) -> LayerDecision:
        """
        Layer 3: Defensive Exit - Stop-loss and support breaks
        
        🔥 Jan 7, 2026 TIGHTENED: User requirement - max 15% loss
        Three-tier stop-loss:
        - ROI >= +100%: Stop at -8% (had huge profits, protect them aggressively)
        - ROI >= +50%: Stop at -10% (had good profits, protect them)
        - ROI < +50%: Stop at -15% (base tier - never lose more than 15%)
        
        This layer should almost NEVER be the first exit.
        """
        signals_detected = []
        
        # 🔥 TIGHTENED STOP-LOSS (Jan 7, 2026): User wants max -15% loss
        if max_roi >= 100:
            stop_loss_threshold = -8
            signals_detected.append(f"profit_tier_stop: -8% (had +{max_roi:.0f}%)")
        elif max_roi >= 50:
            stop_loss_threshold = -10
            signals_detected.append(f"profit_tier_stop: -10% (had +{max_roi:.0f}%)")
        else:
            stop_loss_threshold = -15
            signals_detected.append(f"base_tier_stop: -15%")
        
        # 🔥 DEBUG LOGGING (Jan 7, 2026): Log threshold comparison for debugging
        logger.info(f"🔍 [LAYER3 DEBUG] {token_name}: current_roi={current_roi:.2f}%, max_roi={max_roi:.2f}%, threshold={stop_loss_threshold}%")
        logger.info(f"🔍 [LAYER3 DEBUG] {token_name}: Check {current_roi:.2f} <= {stop_loss_threshold} = {current_roi <= stop_loss_threshold}")
        
        if current_roi <= stop_loss_threshold:
            logger.warning(f"🚨 [LAYER3 TRIGGER] {token_name}: STOP-LOSS HIT! ROI {current_roi:.2f}% <= {stop_loss_threshold}% → FULL EXIT")
            return LayerDecision(
                layer=ExitLayer.LAYER3_DEFENSIVE,
                action=ExitAction.FULL_EXIT,
                triggered=True,
                signals_fired=signals_detected + [f"ROI {current_roi:.1f}% <= {stop_loss_threshold}%"],
                reason=f"DEFENSIVE STOP-LOSS: ROI {current_roi:.1f}% hit stop at {stop_loss_threshold}% → FULL EXIT",
                bypass_hold=True
            )
        
        support_level = chart_analysis.get('nearest_support', 0)
        if support_level > 0 and current_price < support_level * 0.95:
            percent_below = ((support_level - current_price) / support_level) * 100
            signals_detected.append(f"support_break: {percent_below:.1f}% below")
            
            return LayerDecision(
                layer=ExitLayer.LAYER3_DEFENSIVE,
                action=ExitAction.FULL_EXIT,
                triggered=True,
                signals_fired=signals_detected,
                reason=f"DEFENSIVE SUPPORT BREAK: Price {percent_below:.1f}% below support → FULL EXIT",
                bypass_hold=True
            )
        
        logger.info(f"🔍 [LAYER3 PASS] {token_name}: ROI {current_roi:.2f}% > {stop_loss_threshold}% - No stop-loss trigger")
        return LayerDecision(
            layer=ExitLayer.LAYER3_DEFENSIVE,
            action=ExitAction.NO_ACTION,
            triggered=False,
            signals_fired=signals_detected,
            reason=f"No defensive triggers (ROI {current_roi:.1f}% > stop {stop_loss_threshold}%)",
            bypass_hold=False
        )
    
    def _check_hold_authority(
        self,
        token_name: str,
        current_roi: float,
        peak_roi: float,
        drawdown_from_peak: float,
        chart_analysis: Dict[str, Any],
        technical_context: Dict[str, Any]
    ) -> Tuple[LayerDecision, bool, List[str]]:
        """
        HOLD Authority Check - HOLD must EARN the right to override exits
        
        HOLD is BLOCKED when:
        - ROI >= 80% (HOLD has NO authority at high ROI)
        - ROI 60-80% AND no Continuation Proof
        - Drawdown from peak > 10%
        - Momentum decelerating
        
        Continuation Proof requires AT LEAST ONE of:
        - New high in last 2 candles
        - Volume expanding
        - Breakout continuation pattern
        """
        hold_blocked = False
        block_reasons = []
        
        if current_roi >= 80:
            hold_blocked = True
            block_reasons.append(f"ROI {current_roi:.0f}% >= 80% - HOLD disabled at high ROI")
        
        if 60 <= current_roi < 80:
            has_continuation_proof = self._check_continuation_proof(chart_analysis, technical_context)
            if not has_continuation_proof:
                hold_blocked = True
                block_reasons.append(f"ROI {current_roi:.0f}% in 60-80% range with NO continuation proof")
        
        if drawdown_from_peak > 10:
            hold_blocked = True
            block_reasons.append(f"Drawdown {drawdown_from_peak:.0f}% from peak > 10%")
        
        momentum_1h = technical_context.get('momentum_1h', 0)
        momentum_5m = technical_context.get('momentum_5m', 0)
        if momentum_1h > 0 and momentum_5m < momentum_1h * 0.6:
            hold_blocked = True
            block_reasons.append("Momentum decelerating (5m < 60% of 1h)")
        
        has_lower_high = chart_analysis.get('has_lower_high', False)
        if has_lower_high:
            hold_blocked = True
            block_reasons.append("Lower high detected - trend weakening")
        
        if hold_blocked:
            reason = f"HOLD BLOCKED: {'; '.join(block_reasons)}"
        else:
            reason = f"HOLD ALLOWED: ROI {current_roi:.0f}%, momentum OK, no lower highs"
        
        decision = LayerDecision(
            layer=ExitLayer.HOLD_AUTHORITY,
            action=ExitAction.HOLD if not hold_blocked else ExitAction.NO_ACTION,
            triggered=not hold_blocked,
            signals_fired=block_reasons if hold_blocked else ["All hold conditions met"],
            reason=reason,
            bypass_hold=False
        )
        
        return decision, hold_blocked, block_reasons
    
    def _check_continuation_proof(
        self,
        chart_analysis: Dict[str, Any],
        technical_context: Dict[str, Any]
    ) -> bool:
        """
        Continuation Proof - Required for HOLD at 60-80% ROI
        
        At least ONE of:
        - New high in last 2 candles
        - Volume expanding
        - Breakout continuation pattern
        """
        made_new_high = chart_analysis.get('new_high_in_2_candles', False)
        if made_new_high:
            return True
        
        volume_expanding = technical_context.get('volume_expanding', False)
        volume_trend = technical_context.get('volume_trend', 'stable')
        if volume_expanding or volume_trend == 'increasing':
            return True
        
        continuation_pattern = chart_analysis.get('continuation_pattern_forming', False)
        pattern_bullish = chart_analysis.get('continuation_pattern_bullish', False)
        if continuation_pattern and pattern_bullish:
            return True
        
        return False
    
    def _get_cumulative_tp_pct(self, token_address: str) -> float:
        """Get cumulative TP percentage taken for this token"""
        if token_address not in self.tp_history:
            return 0
        
        total = sum(tp.get('percent', 0) for tp in self.tp_history[token_address])
        return min(total, 100)
    
    def record_tp(self, token_address: str, percent: float, layer: ExitLayer):
        """Record a TP taken for TP spacing and cumulative tracking"""
        if token_address not in self.tp_history:
            self.tp_history[token_address] = []
        
        self.tp_history[token_address].append({
            'percent': percent,
            'layer': layer.value,
            'timestamp': time.time()
        })
    
    def can_take_tp(self, token_address: str, min_candles: int = 2) -> Tuple[bool, str]:
        """
        TP Spacing Rule: Block new TP for 2 candles minimum after any TP
        
        Prevents TP clustering and selling all at one bad wick.
        
        Using 2-minute candles, so minimum 4 minutes between TPs.
        """
        if token_address not in self.tp_history or not self.tp_history[token_address]:
            return True, "No previous TPs"
        
        last_tp = self.tp_history[token_address][-1]
        time_since_last = time.time() - last_tp['timestamp']
        min_seconds = min_candles * 120
        
        if time_since_last < min_seconds:
            remaining = min_seconds - time_since_last
            return False, f"TP cooldown: {remaining:.0f}s remaining (min {min_candles} candles)"
        
        return True, "TP spacing OK"
    
    def clear_token(self, token_address: str):
        """Clear TP history when position is fully closed"""
        if token_address in self.tp_history:
            del self.tp_history[token_address]
    
    def _create_result(
        self,
        decision: LayerDecision,
        layer_decisions: List[LayerDecision]
    ) -> LayeredExitResult:
        """Create final result from a triggered layer decision"""
        percent_map = {
            ExitAction.TP15: 15,
            ExitAction.TP25: 25,
            ExitAction.TP35: 35,
            ExitAction.TP50: 50,
            ExitAction.TP75: 75,
            ExitAction.FULL_EXIT: 100,
            ExitAction.HOLD: 0,
            ExitAction.NO_ACTION: 0
        }
        
        return LayeredExitResult(
            action=decision.action,
            percent_to_exit=percent_map.get(decision.action, 0),
            layer_triggered=decision.layer,
            reason=decision.reason,
            signals=decision.signals_fired,
            hold_blocked=decision.bypass_hold,
            hold_block_reasons=["Layer bypassed HOLD"] if decision.bypass_hold else [],
            layer_decisions=layer_decisions
        )
    
    def _log_layer_decision(self, token_name: str, decision: LayerDecision):
        """
        Structured logging for each layer decision.
        
        Format: [TOKEN | MONITORING | LAYER | RESULT]
        Uses DecisionLogger for unified output.
        """
        result_emoji = "✅" if decision.triggered else "➖"
        
        if decision.action == ExitAction.HOLD:
            result_str = "HOLD ALLOWED"
        elif decision.action == ExitAction.NO_ACTION:
            result_str = "NO ACTION"
        else:
            result_str = decision.action.value
        
        # Use DecisionLogger for triggered decisions
        if decision.triggered:
            try:
                from decision_logger import DecisionLogger
                layer_name = decision.layer.value
                
                if decision.action == ExitAction.FULL_EXIT:
                    # Check if this is a failsafe or regular stop-loss
                    if "FAILSAFE" in decision.reason:
                        DecisionLogger.log_decision(
                            token_id=token_name,
                            stage=f"EXIT | FAILSAFE",
                            decision=DecisionLogger.EXIT_FORCE,
                            reason=decision.reason
                        )
                    else:
                        DecisionLogger.log_decision(
                            token_id=token_name,
                            stage=f"EXIT | {layer_name}",
                            decision=DecisionLogger.EXIT_SL,
                            reason=decision.reason
                        )
                elif decision.action in [ExitAction.TP15, ExitAction.TP25, ExitAction.TP35, ExitAction.TP50, ExitAction.TP75]:
                    DecisionLogger.log_decision(
                        token_id=token_name,
                        stage=f"EXIT | {layer_name}",
                        decision=DecisionLogger.EXIT_TP,
                        reason=decision.reason
                    )
            except ImportError:
                pass
        
        # Existing logging
        logger.info(f"[{token_name} | MONITORING | {decision.layer.value} | {result_emoji} {result_str}]")
        
        if decision.signals_fired:
            signals_str = ", ".join(decision.signals_fired[:3])
            if len(decision.signals_fired) > 3:
                signals_str += f" (+{len(decision.signals_fired) - 3} more)"
            logger.info(f"  Signals: {signals_str}")
        
        if decision.triggered:
            logger.info(f"  Reason: {decision.reason}")


layered_exit_system = LayeredExitSystem()


def get_layered_exit_system() -> LayeredExitSystem:
    """Get the singleton instance"""
    return layered_exit_system
