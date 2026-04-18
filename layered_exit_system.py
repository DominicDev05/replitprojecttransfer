"""
THREE-LAYER EXIT ARCHITECTURE
Expert-approved professional memecoin exit system

Philosophy: "Selling is normal once extended. Holding must be earned."

Layer 0: ROI Autopilot - Hard guarantees (non-negotiable)
Layer 1: Anticipatory Exit - Sell into strength at ROI >= 80%
Layer 2: Contextual Exit - Structure weakening at ROI >= 30%
Layer 3: Defensive Exit - HYBRID STOP-LOSS SYSTEM

🔥 HYBRID STOP-LOSS SYSTEM (Jan 9, 2026)
Expert-approved fix for "cutting winners too early" problem

MODE A (HARD STOP): For objectively weak tokens
- Broken base + no reclaim, cluster risk, volume dying, continuation failed
- Stop at -15% (unchanged)
- Saved us from: Shrimp, Plankton, WhiteShiba

MODE B (SOFT STOP): For healthy but volatile tokens  
- Entry at support, trend intact, no distribution, no cluster danger
- At -15% → enter COOLDOWN (15min) instead of panic selling
- Only hard exit at -22% OR failed reclaim
- Would have saved: TATA (+800%), PEPE (+200%), Hacker (+100%)

MODE C (TRAILING STOP): After taking profits
- After TP1 (+30%): Move stop to breakeven (entry price)
- After TP2 (+50%): Trail at -10% from peak
- Protects profits without killing runners

CRITICAL: This system runs BEFORE legacy exit logic and can OVERRIDE it.
When this system returns an action, legacy HOLD boosts are IGNORED.
"""

import logging
import os
import time
from typing import Dict, Any, Optional, Tuple, List
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)

# 🔥 Feb 1, 2026: Import DipClassifier for behavior-based exit intelligence
DIP_CLASSIFIER_AVAILABLE = False
dip_classifier = None
DipState = None
try:
    from dip_classifier import dip_classifier as _dip_classifier, DipState as _DipState
    dip_classifier = _dip_classifier
    DipState = _DipState
    DIP_CLASSIFIER_AVAILABLE = True
    logger.info("✅ DipClassifier loaded - Behavior-based exit intelligence active")
except ImportError as e:
    logger.warning(f"⚠️ DipClassifier not available: {e}")

# 🔥 Feb 3, 2026: Import MarketPhaseClassifier for context-aware exits
PHASE_CLASSIFIER_AVAILABLE = False
market_phase_classifier = None
MarketPhase = None
try:
    from market_phase_classifier import market_phase_classifier as _phase_classifier, MarketPhase as _MarketPhase
    market_phase_classifier = _phase_classifier
    MarketPhase = _MarketPhase
    PHASE_CLASSIFIER_AVAILABLE = True
    logger.info("✅ MarketPhaseClassifier loaded - Context-aware exit intelligence active")
except ImportError as e:
    logger.warning(f"⚠️ MarketPhaseClassifier not available: {e}")

# Feb 19, 2026: Import RegimeGuard for regime-first exit authority
REGIME_GUARD_AVAILABLE = False
regime_guard_instance = None
try:
    from regime_guard import get_regime_guard
    regime_guard_instance = get_regime_guard()
    REGIME_GUARD_AVAILABLE = True
    logger.info("✅ RegimeGuard loaded - Regime-first exit authority active")
except ImportError as e:
    logger.warning(f"⚠️ RegimeGuard not available: {e}")


class ExitLayer(Enum):
    LAYER0_AUTOPILOT = "LAYER0_AUTOPILOT"
    LAYER1_ANTICIPATORY = "LAYER1_ANTICIPATORY"
    LAYER2_CONTEXTUAL = "LAYER2_CONTEXTUAL"
    LAYER3_DEFENSIVE = "LAYER3_DEFENSIVE"
    HOLD_AUTHORITY = "HOLD_AUTHORITY"


class ExitAction(Enum):
    NO_ACTION = "NO_ACTION"
    TP15 = "TP15"
    TP20 = "TP20"
    TP25 = "TP25"
    TP35 = "TP35"
    TP50 = "TP50"
    TP75 = "TP75"
    FULL_EXIT = "FULL_EXIT"
    HOLD = "HOLD"
    COOLDOWN = "COOLDOWN"  # 🆕 Jan 9: Enter cooldown mode instead of exiting
    TP_DYNAMIC = "TP_DYNAMIC"  # T001 (Mar 2026): Dynamic allocation based on momentum score


class StopMode(Enum):
    """
    🔥 HYBRID STOP-LOSS MODES (Jan 9, 2026)
    Determines which stop-loss behavior applies to this token
    """
    MODE_A_HARD = "MODE_A_HARD"      # Weak token: Hard -15% stop
    MODE_B_SOFT = "MODE_B_SOFT"      # Healthy token: Soft -22% stop with cooldown
    MODE_C_TRAILING = "MODE_C_TRAILING"  # Profit taken: Trailing stop


class ModeCPhase(Enum):
    """
    🔥 MODE C PHASE SYSTEM (Jan 17, 2026) - Expert-approved system
    
    MODE C tokens have TWO internal phases with different behaviors:
    - C1 (EXPANSION): Strong trend, high volatility tolerance, no exits except safety skim
    - C2 (DISTRIBUTION_RISK): Triggered when structure shows weakness, tighter trailing
    """
    C1_EXPANSION = "C1_EXPANSION"        # Strong trend, let it run
    C2_DISTRIBUTION_RISK = "C2_DISTRIBUTION_RISK"  # Structure weakening, tighter stops


class RunnerTier(Enum):
    """
    🔥 Feb 5, 2026: TIERED RUNNER MODE (Expert-approved)
    
    Progressive protection based on max ROI achieved.
    Higher tiers = more protection, less aggressive exits.
    
    Hierarchy: RunnerTier > MarketPhase > Generic TP logic
    """
    NONE = "NONE"                        # Not yet proven (max ROI < 30%)
    PROVEN_WINNER = "PROVEN_WINNER"      # Max ROI >= 30% → No full exit while ROI > 0
    CONFIRMED_RUNNER = "CONFIRMED_RUNNER"  # Max ROI >= 60% → Structural exits only, disable TP3
    MOON_CANDIDATE = "MOON_CANDIDATE"    # Max ROI >= 100% → Lock 15% moon bag forever


@dataclass
class ModeCState:
    """
    🔥 MODE C STATE TRACKER (Jan 17, 2026) - Expert-approved system
    Tracks MODE C runner tokens with structural exit logic
    
    🔥 Jan 19, 2026: Added expansion_armed_at and fired_milestones
    """
    phase: ModeCPhase = ModeCPhase.C1_EXPANSION
    entered_at: float = 0.0          # Timestamp when MODE C started
    expansion_armed_at: float = 0.0  # 🔥 Jan 19: Timestamp when expansion was confirmed
    safety_skim_taken: bool = False  # +40% protection TP taken (10-15%)
    local_high_price: float = 0.0    # Highest price since entry (for trailing)
    local_high_roi: float = 0.0      # Highest ROI since entry
    last_hl_price: float = 0.0       # Last confirmed higher low price
    last_hh_timestamp: float = 0.0   # Last time we made a higher high
    hl_break_count: int = 0          # Count of 5m closes below HL (need 2 for exit)
    max_extension_snapback: bool = False  # True if >300% ROI + 55% retrace in <10min
    exhaustion_exit_taken: bool = False  # True if 50% exhaustion exit was taken
    fired_milestones: set = field(default_factory=set)  # 🔥 Jan 19: Track fired TPs (one-time only)


@dataclass
class CooldownState:
    """
    🔥 COOLDOWN STATE TRACKER (Jan 9, 2026)
    Tracks tokens in MODE_B soft-stop cooldown
    """
    entered_at: float  # Timestamp when cooldown started
    entry_roi: float   # ROI when cooldown was entered (should be around -15%)
    lowest_roi: float  # Lowest ROI seen during cooldown
    highest_roi_recovery: float  # Highest ROI recovery during cooldown
    cooldown_duration: int = 900  # 15 minutes in seconds
    hard_stop_threshold: float = -22.0  # Exit immediately if this is hit
    recovery_threshold: float = -10.0  # If recovers above this, reset cooldown


@dataclass
class ModeBState:
    """
    🔥 MODE B VOLATILITY-AWARE STATE TRACKER (Jan 17, 2026)
    
    Expert recommendation: MODE B tokens are valid but volatile.
    They should NOT die at -15%/-17% automatically.
    
    Volatility-Aware Rules:
    - Allow ONE volatility reset if token reclaims support
    - Require 2x HL break OR -30% from local high after +60% ROI
    - Track support reclaim history
    """
    entered_at: float = 0.0           # Timestamp when MODE B started
    local_high_roi: float = 0.0       # Highest ROI since entry
    local_high_price: float = 0.0     # Highest price since entry
    last_hl_price: float = 0.0        # Last higher low price
    hl_break_count: int = 0           # Count of closes below HL (need 2 for exit)
    support_reclaim_count: int = 0    # How many times support was reclaimed
    volatility_reset_used: bool = False  # TRUE if already used the one reset
    last_support_test: float = 0.0    # Timestamp of last support test
    dip_recovery_count: int = 0       # How many times recovered from dip
    fatigue_exit_taken: bool = False  # 🔥 Feb 3: TRUE if expansion fatigue partial exit taken


# 🔥 Feb 5: Tier ranking for proper numeric comparisons (fixes architect feedback)
RUNNER_TIER_RANK = {
    RunnerTier.NONE: 0,
    RunnerTier.PROVEN_WINNER: 1,
    RunnerTier.CONFIRMED_RUNNER: 2,
    RunnerTier.MOON_CANDIDATE: 3,
}


@dataclass
class RunnerState:
    """
    🔥 Feb 5, 2026: RUNNER STATE TRACKER (Expert-approved)
    
    Tracks runner tier progression and moon bag status.
    Implements the 3-tier system: PROVEN_WINNER → CONFIRMED_RUNNER → MOON_CANDIDATE
    """
    tier: RunnerTier = RunnerTier.NONE
    max_roi_achieved: float = 0.0         # Highest ROI ever reached
    tier_entered_at: float = 0.0          # Timestamp when current tier was reached
    last_hh_timestamp: float = 0.0        # Last higher-high timestamp (for tier decay)
    last_hh_price: float = 0.0            # Last higher-high price
    moon_bag_locked: bool = False         # True if 15% moon bag is locked
    moon_bag_percentage: float = 0.15     # Portion locked (15%)
    position_sold_pct: float = 0.0        # Track how much position has been sold
    reclaim_strength_required: bool = False  # True if pullback > 25%, need strength confirmation
    reclaim_strength_met: bool = False    # True if higher-low or level reclaim confirmed
    deep_pullback_triggered_at: float = 0.0  # Timestamp when deep pullback started


@dataclass
class SupportBreakGraceState:
    """
    🔥 Feb 5, 2026: SUPPORT BREAK GRACE PERIOD (Expert-approved)
    
    Don't exit immediately on support break - wait for confirmation.
    Phase-dependent candle count:
    - EXPANSION: 2 closes below support
    - DISTRIBUTION: 3 closes below support
    
    Also requires volume confirmation (fake breakdowns have low volume).
    """
    break_started_at: float = 0.0         # Timestamp when break was first detected
    break_level: float = 0.0              # Support level that was broken
    consecutive_closes_below: int = 0     # Count of closes below support
    high_volume_break_candles: int = 0    # Count of high-volume breakdown candles
    avg_volume_at_break: float = 0.0      # Average volume when break started


@dataclass
class BreakoutRetestGraceState:
    """
    🔥 Mar 2026: BREAKOUT RETEST GRACE (Task #8)

    After a BREAKOUT_ENTRY, a dip back to the breakout support level is NORMAL
    price action (the token is retesting the breakout as new support).  We should
    NOT exit during this retest window unless the price collapses far below.

    Rules:
    - Window: first 15 minutes after monitoring_start_time
    - Suppress support-break exit when price is 0–20% below breakout_level
    - If price goes >20% below → genuine breakdown, allow exit normally
    - After 15 min window expires → no more suppression (normal logic)
    """
    breakout_level: float = 0.0   # Nearest-support price captured at entry
    initialized: bool = False     # True once we have stored the breakout_level


@dataclass
class RetestState:
    """
    Feb 9, 2026: RETEST STATE DETECTOR (Expert requirement)
    Identifies when price is pulling back toward trendline/support with:
    - Declining volume (not panic selling)
    - No lower-low close (structure intact)
    - Price approaching but not crashing through support/trendline
    
    During RETEST: Block all exits and all TPs. Just observe.
    """
    is_retesting: bool = False
    retest_started_at: float = 0.0
    retest_target: str = ''  # 'trendline', 'support', or 'both'
    retest_level: float = 0.0
    candles_in_retest: int = 0
    max_retest_candles: int = 8  # Max candles before retest expires
    volume_declining: bool = False
    no_lower_low: bool = True


class BucketType(Enum):
    """
    🔥 Feb 6, 2026: BUCKET-BASED EXIT SYSTEM (Expert-Approved)
    
    Position is split into 3 buckets with different exit rules:
    - RISK_OFF (40%): Sells at phase-dynamic TP threshold
    - TREND_FOLLOW (40%): Only structural exits (trendline break + confirmation)
    - MOON_BAG (20%): Only catastrophic or stagnation exits
    """
    RISK_OFF = 'RISK_OFF'
    TREND_FOLLOW = 'TREND_FOLLOW'
    MOON_BAG = 'MOON_BAG'


@dataclass
class BucketState:
    """State tracker for individual position bucket."""
    bucket_type: BucketType
    allocation_pct: float
    sold_pct: float = 0.0
    is_active: bool = True
    exit_reason: str = ''
    sold_at_roi: float = 0.0
    sold_at_time: float = 0.0


@dataclass
class PositionBuckets:
    """
    🔥 Feb 6, 2026: 40/40/20 BUCKET SYSTEM (Expert-Approved)
    
    Splits position into 3 independently-managed buckets:
    - Risk-Off (40%): De-risks at phase-dynamic TP. Max pullback -20%.
    - Trend-Follow (40%): Structural exits only. Max pullback -30%. Time failsafe.
    - Moon Bag (20%): Only exits on catastrophic events or stagnation.
    """
    risk_off: BucketState = field(default_factory=lambda: BucketState(BucketType.RISK_OFF, 0.40))
    trend_follow: BucketState = field(default_factory=lambda: BucketState(BucketType.TREND_FOLLOW, 0.40))
    moon_bag: BucketState = field(default_factory=lambda: BucketState(BucketType.MOON_BAG, 0.20))
    initialized: bool = False
    trendline_hug_candle_count: int = 0
    last_higher_high_time: float = 0.0
    last_tracked_roi: float = 0.0
    entry_avg_volume: float = 0.0


@dataclass
class LayerDecision:
    """Result from a layer evaluation"""
    layer: ExitLayer
    action: ExitAction
    triggered: bool
    signals_fired: List[str]
    reason: str
    bypass_hold: bool = False
    exit_percent: Optional[float] = None  # T001 (Mar 2026): dynamic TP exit %, set by momentum score
    score_breakdown: Optional[dict] = None  # T001 (Mar 2026): momentum score factors for Telegram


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
    # 🔥 Jan 17, 2026: Trade Outcome Aggregation fields
    stop_mode: Optional[str] = None  # MODE_A_HARD, MODE_B_SOFT, MODE_C_TRAILING
    # 🔥 Feb 6, 2026: Bucket status for Telegram signals
    bucket_status: Optional[dict] = None


class LayeredExitSystem:
    """
    Three-layer exit architecture that trades like an expert memecoin distributor.
    
    Runs in strict priority order:
    1. Layer 0 (ROI Autopilot) - Hard guarantees
    2. Layer 1 (Anticipatory) - Sell into strength
    3. Layer 2 (Contextual) - Structure weakening
    4. Layer 3 (Defensive) - HYBRID STOP-LOSS SYSTEM
    
    🔥 HYBRID STOP-LOSS SYSTEM (Jan 9, 2026):
    - MODE A (HARD): Weak tokens → -15% hard stop (unchanged)
    - MODE B (SOFT): Healthy tokens → cooldown at -15%, exit at -22%
    - MODE C (TRAILING): After TP1 → breakeven, after TP2 → -10% trailing
    
    HOLD is only checked AFTER layers 0-3 and can be BLOCKED at high ROI.
    """
    
    def __init__(self):
        self.tp_history: Dict[str, List[Dict]] = {}
        
        # 🆕 Jan 9, 2026: Cooldown state tracker for MODE_B tokens
        self.cooldown_states: Dict[str, CooldownState] = {}
        
        # 🆕 Jan 9, 2026: Track stop mode classification per token
        self.token_stop_modes: Dict[str, StopMode] = {}
        
        # 🔥 Jan 17, 2026: MODE C state tracker for runner tokens
        self.mode_c_states: Dict[str, ModeCState] = {}
        
        # 🔥 Jan 17, 2026: MODE B volatility-aware state tracker
        self.mode_b_states: Dict[str, ModeBState] = {}
        
        # 🔥 Jan 17, 2026: MODE C STRUCTURAL EXIT CONFIG (Expert-approved)
        # Replaces fixed percentage TPs with structure-based exits for runners
        self.mode_c_config = {
            'safety_skim_roi': 40.0,           # +40% → sell 10-15% for risk-off
            'safety_skim_pct': 12.0,           # Sell 12% of position (between 10-15%)
            'hl_break_count_required': 2,      # 2 consecutive 5m closes below HL to exit
            'volume_collapse_ratio': 0.40,     # Volume <40% of rolling avg = collapse
            'hh_timeout_minutes': 15,          # No HH for 15min → C2 phase
            'c1_max_drawdown_pct': 35.0,       # C1: allow -35% from local high
            'c2_max_drawdown_pct': 28.0,       # 🔥 Jan 19: Changed from 25% to 28%
            'disaster_stop_pct': -45.0,        # Absolute floor: -45% ROI (non-negotiable)
            'max_extension_roi': 300.0,        # Trigger snapback check above +300% ROI
            'snapback_retrace_pct': 55.0,      # 55% retrace in <10min = force C2
            'snapback_time_window_min': 10.0,  # Time window for snapback detection
            # 🔥 Jan 17, 2026: POSITION EXHAUSTION RULE (Expert recommendation)
            # Mega runners often bleed for hours - this protects monster gains
            'exhaustion_roi_threshold': 400.0,  # Only trigger exhaustion check above +400% ROI
            'exhaustion_no_hh_minutes': 45.0,   # No HH for 45-60min = exhaustion
            'exhaustion_volume_decline': 0.60,  # Volume trend <60% of avg = declining
            'exhaustion_staged_exit_pct': 50.0, # Sell 50% on exhaustion, trail rest
            # 🔥 Jan 19, 2026: EXPANSION BREATHING ROOM (Expert recommendation)
            # Let expansion breathe before any exits
            'expansion_min_duration_min': 10.0,  # Disable exits for first 10 min after expansion trigger
            # 🔥 Jan 19, 2026: RUNNER DYNAMIC DRAWDOWN (Expert recommendation)
            # Big runners (peak ≥150%) get more room to breathe
            'runner_threshold_roi': 150.0,     # ROI threshold to qualify as runner
            'c2_runner_max_drawdown_pct': 45.0,  # Big runners: -45% from peak (not -28%)
            # 🔥 Jan 19, 2026: EXPANSION MILESTONES (Expert recommendation)
            # One-time profit taking at key levels
            'expansion_milestones': [
                (60, 10),   # +60% ROI → skim 10%
                (120, 15),  # +120% ROI → skim 15%
                (250, 25),  # +250% ROI → skim 25%
            ],
        }
        
        # 🔥 Jan 23, 2026: MODE-AWARE TP THRESHOLDS (Expert recommendation)
        # T001 (Mar 2026): 5-TP LADDER WITH DYNAMIC ALLOCATION
        # TP1–TP4 use ExitAction.TP_DYNAMIC — exit % is determined at fire time by _compute_momentum_score()
        # TP5 is always FULL_EXIT (non-skippable, position closed regardless of momentum)
        # Guard: tp_fires_count counter (not cumulative %) — fires_count < tp_number to allow fire
        self.mode_a_thresholds = {
            25:  {'action': ExitAction.TP_DYNAMIC, 'cumulative': 20, 'tp_number': 1},   # MODE_A TP1
            40:  {'action': ExitAction.TP_DYNAMIC, 'cumulative': 35, 'tp_number': 2},   # MODE_A TP2
            65:  {'action': ExitAction.TP_DYNAMIC, 'cumulative': 50, 'tp_number': 3},   # MODE_A TP3
            90:  {'action': ExitAction.TP_DYNAMIC, 'cumulative': 65, 'tp_number': 4},   # MODE_A TP4
            130: {'action': ExitAction.FULL_EXIT,  'cumulative': 100, 'tp_number': 5},  # MODE_A TP5: forced full exit
        }

        self.mode_b_thresholds = {
            30:  {'action': ExitAction.TP_DYNAMIC, 'cumulative': 20, 'tp_number': 1},   # MODE_B TP1
            55:  {'action': ExitAction.TP_DYNAMIC, 'cumulative': 35, 'tp_number': 2},   # MODE_B TP2
            85:  {'action': ExitAction.TP_DYNAMIC, 'cumulative': 50, 'tp_number': 3},   # MODE_B TP3
            130: {'action': ExitAction.TP_DYNAMIC, 'cumulative': 65, 'tp_number': 4},   # MODE_B TP4
            180: {'action': ExitAction.FULL_EXIT,  'cumulative': 100, 'tp_number': 5},  # MODE_B TP5: forced full exit
        }

        self.mode_c_thresholds = {
            40:  {'action': ExitAction.TP_DYNAMIC, 'cumulative': 20, 'tp_number': 1},   # MODE_C TP1
            80:  {'action': ExitAction.TP_DYNAMIC, 'cumulative': 35, 'tp_number': 2},   # MODE_C TP2
            130: {'action': ExitAction.TP_DYNAMIC, 'cumulative': 50, 'tp_number': 3},   # MODE_C TP3
            200: {'action': ExitAction.TP_DYNAMIC, 'cumulative': 65, 'tp_number': 4},   # MODE_C TP4
            300: {'action': ExitAction.FULL_EXIT,  'cumulative': 100, 'tp_number': 5},  # MODE_C TP5: forced full exit (runners breathe)
        }
        
        # Default thresholds (fallback)
        self.autopilot_thresholds = self.mode_b_thresholds

        self.scalp_thresholds = {
            10:  {'action': ExitAction.TP_DYNAMIC, 'cumulative': 30, 'tp_number': 1},
            20:  {'action': ExitAction.TP_DYNAMIC, 'cumulative': 70, 'tp_number': 2},
            30:  {'action': ExitAction.TP_DYNAMIC, 'cumulative': 90, 'tp_number': 3},
        }

        self.swing_thresholds = {
            20:  {'action': ExitAction.TP_DYNAMIC, 'cumulative': 25, 'tp_number': 1},
            40:  {'action': ExitAction.TP_DYNAMIC, 'cumulative': 50, 'tp_number': 2},
            60:  {'action': ExitAction.TP_DYNAMIC, 'cumulative': 70, 'tp_number': 3},
            80:  {'action': ExitAction.TP_DYNAMIC, 'cumulative': 85, 'tp_number': 4},
        }

        self.runner_thresholds = {
            30:  {'action': ExitAction.TP_DYNAMIC, 'cumulative': 15, 'tp_number': 1},
            60:  {'action': ExitAction.TP_DYNAMIC, 'cumulative': 30, 'tp_number': 2},
            100: {'action': ExitAction.TP_DYNAMIC, 'cumulative': 45, 'tp_number': 3},
            150: {'action': ExitAction.TP_DYNAMIC, 'cumulative': 60, 'tp_number': 4},
            200: {'action': ExitAction.TP_DYNAMIC, 'cumulative': 75, 'tp_number': 5},
        }

        self._tp_mode_map = {
            'SCALP': self.scalp_thresholds,
            'SWING': self.swing_thresholds,
            'RUNNER': self.runner_thresholds,
        }

        self._tp_mode_exit_pcts = {
            'SCALP': {1: 30, 2: 40, 3: 20},
            'SWING': {1: 25, 2: 25, 3: 20, 4: 15},
            'RUNNER': {1: 15, 2: 15, 3: 15, 4: 15, 5: 15},
        }

        self._tp_mode_stop_config = {
            'SCALP': {'hard_stop': -12.0, 'post_tp_trail': -10.0},
            'SWING': {'hard_stop': -18.0, 'post_tp_trail': -12.0},
            'RUNNER': {'hard_stop': -15.0, 'post_tp_trail': -10.0, 'breakeven_after_tp1': True},
        }
        
        # 🔥 Jan 9, 2026: Relaxed anticipatory signals at lower ROI ranges
        # Since we now take profits earlier, we can be more aggressive with anticipatory exits
        self.anticipatory_signal_requirements = {
            (30, 60): 3,   # 🆕 Added - at lower ROI, need 3 signals
            (60, 120): 2,  # 🔥 Relaxed from 3 to 2
            (120, 200): 1, # 🔥 Relaxed from 2 to 1
            (200, float('inf')): 1
        }
        
        # 🆕 Jan 9, 2026: HYBRID STOP-LOSS CONFIG
        self.hybrid_stop_config = {
            'mode_a_threshold': -15.0,     # Hard stop for weak tokens
            'mode_b_soft_threshold': -15.0,  # Enter cooldown at this level
            'mode_b_hard_threshold': -22.0,  # Hard exit even in cooldown
            'mode_b_cooldown_duration': 900,  # 15 minutes
            'mode_b_recovery_reset': -10.0,   # Reset cooldown if recovers above this
            'mode_c_breakeven_after_tp1': True,  # Move stop to entry after TP1
            'mode_c_trailing_pct': 10.0,  # Trail 10% from peak after TP2
        }
        
        # 🔥 Jan 17, 2026: MODE B VOLATILITY-AWARE EXIT CONFIG (Expert recommendation)
        # MODE B tokens are valid but volatile - don't kill them at -15%/-17%
        # 🔧 Jan 23, 2026: Added post-TP tightening (Expert recommendation)
        # 🔥 Feb 1, 2026: MAJOR OVERHAUL - Behavior-based exits, not magnitude-based
        # Expert recommendation: Exit based on "is it getting worse?" not "is it down X%?"
        self.mode_b_config = {
            'hl_break_count_required': 5,      # 🔥 Feb 1: Increased from 2 to 5 (was too aggressive)
            'stabilization_window_minutes': 15,  # 🔥 Feb 1: No exits during first 15 min except catastrophic
            'drawdown_roi_threshold': 60.0,    # Only use drawdown exit after +60% ROI
            'max_drawdown_from_peak': 30.0,    # -30% from local high after +60% ROI
            'support_reclaim_window_sec': 300,  # 5 min window for support reclaim
            'allow_volatility_reset': True,    # Allow ONE volatility reset
            'dip_recovery_threshold': -10.0,   # If recovers above -10% after dip, count as reclaim
            # 🔧 Jan 23, 2026: Post-TP drawdown tightening (Expert recommendation)
            # After taking ANY profit, tighten the allowed retrace from peak
            'post_tp_max_drawdown_pct': 25.0,  # After TP, only allow -25% from peak (not -30%)
            'post_tp_min_roi_floor': 5.0,      # Never give back below +5% ROI after TP
        }
        
        # 🔥 Jan 17, 2026: POST-ENTRY P&D RECLASSIFICATION (Expert recommendation)
        # Catch klodchain-style second-cycle P&D tokens that looked valid at entry
        self.post_entry_pd_config = {
            'detection_window_minutes': 30.0,  # Only check in first 20-30 min after entry
            'prior_pump_threshold_pct': 200.0, # Prior pump >200% = suspicious
            'volume_decline_ratio': 0.30,      # Post-entry volume <30% of ignition volume
            'no_hh_minutes': 15.0,             # No HH within 15 min = dead
        }
        
        # Track post-entry P&D detection state per token
        self.post_entry_pd_triggered: Dict[str, bool] = {}

        self._stagnation_fired: set = set()
        self._breakout_failure_fired: set = set()
        self._time_pressure_partial_fired: set = set()
        self._time_pressure_full_fired: set = set()
        
        # =====================================================================
        # 🔥 Feb 5, 2026: EXPERT-APPROVED 9-FIX IMPLEMENTATION
        # Addresses systematic issues causing missed gains (67% of tokens went 50%+ after exit)
        # =====================================================================
        
        # FIX 1: Support Break Grace Period - Phase-dependent candle confirmation
        self.runner_states: Dict[str, RunnerState] = {}
        self.support_break_grace_states: Dict[str, SupportBreakGraceState] = {}
        self.retest_states: Dict[str, RetestState] = {}
        # 🔥 Mar 2026 (Task #8): Breakout retest grace + universal +20% TP
        self.breakout_retest_states: Dict[str, BreakoutRetestGraceState] = {}
        self.universal_tp20_fired: set = set()  # Tokens where universal +20% partial TP has fired
        
        self.support_break_grace_config = {
            'candles_by_phase': {
                'ACCUMULATION': 3,
                'EXPANSION': 2,      # Fast response during expansion (expert adjustment)
                'DISTRIBUTION': 3,
                'COLLAPSE': 1,       # Immediate exit during collapse
                'UNKNOWN': 3,
            },
            'volume_confirmation_multiplier': 1.5,  # Only count candles with volume >= 1.5x avg
        }
        
        # FIX 2, 3, 7, 8, 9: Runner Tier System with Moon Bag
        self.runner_tier_config = {
            'proven_winner_threshold': 30.0,     # +30% = PROVEN_WINNER
            'confirmed_runner_threshold': 60.0,  # +60% = CONFIRMED_RUNNER
            'moon_candidate_threshold': 100.0,   # +100% = MOON_CANDIDATE
            'moon_bag_pct': 15.0,                # Lock 15% forever
            'tier_decay_no_hh_minutes': 45.0,    # Downgrade if no HH in 45 min (expert addition)
            'deep_pullback_threshold': 25.0,     # >25% pullback requires reclaim strength (expert addition)
            # FIX 7: Runner full exit exception conditions
            'allow_full_exit_if': {
                'trendline_broken': True,
                'no_reclaim_candles': 3,         # No reclaim within 3 candles
                'volume_expanding_red': True,    # Volume expanding on red candles
            },
        }
        
        # FIX 4: Distance-to-Support with capped tolerance (expert adjustment)
        self.distance_to_support_config = {
            'air_tolerance_multiplier': 0.4,     # extra_tolerance = air_pct * 0.4
            'max_extra_tolerance': 12.0,         # Cap at 12% extra tolerance
            'base_tolerance': 15.0,              # Base pullback tolerance
        }
        
        # FIX 6: Phase-Aware TPs - Different TP levels based on market phase
        # Runner tier OVERRIDES phase logic (hierarchy: Tier > Phase > Generic)
        self.phase_aware_tp_config = {
            'ACCUMULATION': {'TP1': 25, 'TP2': 50, 'TP3': 75, 'TP3_enabled': True},
            'EXPANSION': {'TP1': 40, 'TP2': 70, 'TP3': 100, 'TP3_enabled': True},   # Widen during expansion
            'DISTRIBUTION': {'TP1': 15, 'TP2': 30, 'TP3': 50, 'TP3_enabled': True},  # Tighten during distribution
            'COLLAPSE': None,  # No TPs, just SELL
            'UNKNOWN': {'TP1': 25, 'TP2': 50, 'TP3': 75, 'TP3_enabled': True},
        }
        
        # FIX 2 Override: CONFIRMED_RUNNER overrides phase TP config
        self.runner_tier_tp_overrides = {
            'CONFIRMED_RUNNER': {
                'tp3_enabled': False,            # Disable TP3 entirely
                'tp2_action': 'PARTIAL_ONLY',    # TP2 = partial only
                'exit_mode': 'STRUCTURAL_ONLY',  # Only structural exits (trendline break)
            },
            'MOON_CANDIDATE': {
                'tp3_enabled': False,
                'tp2_action': 'PARTIAL_ONLY',
                'exit_mode': 'STRUCTURAL_ONLY',
                'moon_bag_active': True,         # 15% locked forever
            },
        }
        
        # =====================================================================
        # 🔥 Feb 6, 2026: BUCKET-BASED EXIT SYSTEM (Expert-Approved)
        # 40% Risk-Off / 40% Trend-Follow / 20% Moon Bag
        # Replaces percentage-driven exits with structure-driven bucket management
        # =====================================================================
        self.position_buckets: Dict[str, PositionBuckets] = {}
        
        self.bucket_config = {
            'risk_off_allocation': 0.40,
            'trend_follow_allocation': 0.40,
            'moon_bag_allocation': 0.20,
            'risk_off_tp_expansion': 50.0,
            'risk_off_tp_distribution': 30.0,
            'risk_off_tp_default': 40.0,
            'risk_off_max_pullback': -20.0,
            'trend_follow_max_pullback': -30.0,
            'moon_bag_stagnation_minutes': 120,
            'moon_bag_volume_collapse_ratio': 0.30,
            'trendline_hug_max_candles': 8,
            'trendline_hug_proximity_pct': 4.0,
        }
    
    def _check_post_entry_pd_reclassification(
        self,
        token_address: str,
        token_name: str,
        current_roi: float,
        chart_analysis: Dict[str, Any],
        technical_context: Dict[str, Any],
        tracking_state: Any
    ) -> Optional[LayerDecision]:
        """
        🔥 POST-ENTRY P&D RECLASSIFICATION (Jan 17, 2026) - Expert recommendation
        
        Catch klodchain-style second-cycle P&D tokens that looked valid at entry.
        Only active during first 20-30 minutes after entry.
        
        Kill Switch Triggers (ALL must be true):
        1. Prior pump >200% before entry
        2. Post-entry volume <30% of ignition volume
        3. No HH within 15 min of entry
        
        Action:
        - If already negative ROI: FULL EXIT
        - If positive ROI: Downgrade MODE_C to MODE_B (tighter stops)
        """
        # Skip if already triggered for this token
        if self.post_entry_pd_triggered.get(token_address, False):
            return None
        
        config = self.post_entry_pd_config
        
        # Check if we're within the detection window
        monitoring_start_minutes = self._get_token_age_minutes(tracking_state)
        detection_window = config.get('detection_window_minutes', 30.0)
        
        if monitoring_start_minutes > detection_window:
            # Past detection window - no longer check
            return None
        
        # Get prior pump data
        prior_pump_pct = chart_analysis.get('pump_from_launch', 0) or \
                         technical_context.get('prior_pump_pct', 0) or 0
        
        # Get volume comparison
        ignition_volume = technical_context.get('ignition_volume', 0) or \
                         chart_analysis.get('entry_volume', 0) or 0
        current_volume = chart_analysis.get('volume_5min', 0) or \
                        technical_context.get('current_volume', 0) or 0
        
        # Check time since last HH
        mode_c_state = self.mode_c_states.get(token_address)
        time_since_hh_min = 0
        if mode_c_state and mode_c_state.last_hh_timestamp > 0:
            time_since_hh_min = (time.time() - mode_c_state.last_hh_timestamp) / 60
        
        # Check thresholds
        prior_pump_threshold = config.get('prior_pump_threshold_pct', 200.0)
        volume_decline_ratio = config.get('volume_decline_ratio', 0.30)
        no_hh_minutes = config.get('no_hh_minutes', 15.0)
        
        # Calculate volume ratio
        volume_ratio = current_volume / ignition_volume if ignition_volume > 0 else 1.0
        
        # Check all three P&D conditions
        has_prior_pump = prior_pump_pct >= prior_pump_threshold
        has_volume_decline = volume_ratio < volume_decline_ratio
        has_no_hh = time_since_hh_min >= no_hh_minutes or (mode_c_state is None and monitoring_start_minutes >= no_hh_minutes)
        
        if has_prior_pump and has_volume_decline and has_no_hh:
            # Mark as triggered to avoid repeated checks
            self.post_entry_pd_triggered[token_address] = True
            
            logger.warning(f"   ⚠️ [{token_name}] POST-ENTRY P&D DETECTED: prior pump {prior_pump_pct:.0f}%, vol ratio {volume_ratio*100:.0f}%, no HH {time_since_hh_min:.0f}min")
            
            # Log decision
            try:
                from decision_logger import DecisionLogger
                DecisionLogger.log_decision(
                    token_id=token_name,
                    stage="MONITORING | POST_ENTRY_PD",
                    decision="❌ BLOCK",
                    reason=f"P&D reclassified: prior pump {prior_pump_pct:.0f}% + vol {volume_ratio*100:.0f}% + no HH {time_since_hh_min:.0f}min"
                )
            except ImportError:
                pass
            
            # Decision based on current ROI
            if current_roi <= 0:
                # Negative ROI - immediate exit
                logger.warning(f"   🚫 [{token_name}] POST-ENTRY P&D: Negative ROI {current_roi:.1f}% → IMMEDIATE EXIT")
                return LayerDecision(
                    layer=ExitLayer.LAYER3_DEFENSIVE,
                    action=ExitAction.FULL_EXIT,
                    triggered=True,
                    signals_fired=[
                        f"POST_ENTRY_PD: Prior pump {prior_pump_pct:.0f}%",
                        f"Volume collapsed to {volume_ratio*100:.0f}% of ignition",
                        f"No HH for {time_since_hh_min:.0f}min",
                        f"ROI negative {current_roi:.1f}% → EXIT"
                    ],
                    reason=f"POST-ENTRY P&D KILL SWITCH: Second-cycle P&D detected, negative ROI → FULL EXIT",
                    bypass_hold=True
                )
            else:
                # Positive ROI - downgrade to MODE_B (will use tighter stops)
                logger.warning(f"   📉 [{token_name}] POST-ENTRY P&D: Positive ROI {current_roi:.1f}% → downgrading to MODE_B")
                # Force MODE_B classification on next cycle
                self.token_stop_modes[token_address] = StopMode.MODE_B_SOFT
                # Don't exit yet, but log the downgrade
                return None  # Continue with MODE_B logic
        
        return None
    
    def _classify_stop_mode(
        self,
        token_address: str,
        token_name: str,
        chart_analysis: Dict[str, Any],
        technical_context: Dict[str, Any],
        tracking_state: Any
    ) -> Tuple[StopMode, List[str]]:
        """
        🔥 MODE CLASSIFICATION (Jan 9, 2026)
        
        Determines which stop-loss behavior applies to this token.
        
        Returns: (StopMode, list of reasons for classification)
        
        Decision Tree:
        1. If TP2+ taken → MODE_C (trailing stop at -10% from peak)
        2. If TP1 taken → MODE_C with breakeven stop
        3. If ANY CRITICAL signal → MODE_A (hard -15% stop)
        4. If 2+ weakness signals → MODE_A (hard -15% stop)
        5. Otherwise → MODE_B (soft -22% stop with 15min cooldown)
        
        CRITICAL SIGNALS (any one triggers MODE_A):
        - Continuation gate failed
        - Distribution detected (>60% confidence)
        - Cluster risk DANGER or CRITICAL
        - Base broken without reclaim
        
        NON-CRITICAL WEAKNESS SIGNALS (need 2+ for MODE_A):
        - Cluster risk HIGH (contributes but not alone)
        - Volume dying (< 50% of average)
        - RSI oversold with falling slope
        - 2+ consecutive lower highs
        
        MODE_B (SOFT) applies when token is healthy:
        - No critical signals
        - Less than 2 weakness signals
        - Gets cooldown protection at -15% before hard exit at -22%
        """
        reasons = []
        
        # =========================================================================
        # 🔥 PRIORITY 0: Force MODE C at high ROI (Jan 10, 2026) - Runner protection
        # Winners must be treated as winners, not potential losers
        # =========================================================================
        current_roi = technical_context.get('roi', 0)
        
        if current_roi >= 40:
            reasons.append(f"🔥 FORCED MODE_C: ROI={current_roi:.1f}% ≥40% → Runner protection enabled")
            logger.info(f"   🚀 [{token_name}] MODE_C FORCED: ROI {current_roi:.1f}% triggers runner protection")
            return StopMode.MODE_C_TRAILING, reasons
        
        # =========================================================================
        # PRIORITY 1: Check if we've taken profits → MODE_C (TRAILING)
        # =========================================================================
        cumulative_tp = self._get_cumulative_tp_pct(token_address)
        
        if cumulative_tp >= 25:  # TP1+ taken (TP1=25% skim)
            reasons.append(f"TP1+ taken (cumulative {cumulative_tp:.0f}%) → trailing/breakeven stop")
            return StopMode.MODE_C_TRAILING, reasons
        
        # =========================================================================
        # PRIORITY 2: Check for weakness signals → MODE_A (HARD STOP)
        # 
        # 🔥 FIX (Jan 9, 2026): Critical signals trigger MODE_A IMMEDIATELY
        # Other signals require 2+ to trigger MODE_A
        # =========================================================================
        critical_signals = []  # These alone trigger MODE_A
        weakness_signals = []  # These need 2+ to trigger MODE_A
        
        # -------------------------------------------------------------------------
        # CRITICAL SIGNALS (any one of these → immediate MODE_A)
        # -------------------------------------------------------------------------
        
        # Check continuation gate failure - CRITICAL
        continuation_failed = chart_analysis.get('continuation_failed', False)
        continuation_gate = chart_analysis.get('continuation_gate', 'UNKNOWN')
        if continuation_failed or continuation_gate == 'FAIL':
            critical_signals.append("continuation_failed")
        
        # Check distribution detection - CRITICAL
        is_distribution = chart_analysis.get('is_distribution_phase', False)
        distribution_confidence = chart_analysis.get('distribution_confidence', 0)
        if is_distribution or distribution_confidence > 60:
            critical_signals.append(f"distribution_detected({distribution_confidence:.0f}%)")
        
        # Check cluster risk - CRITICAL for DANGER/CRITICAL
        cluster_risk = None
        if hasattr(tracking_state, 'cluster_risk'):
            cluster_risk = tracking_state.cluster_risk
        elif isinstance(tracking_state, dict):
            cluster_risk = tracking_state.get('cluster_risk')
        
        if cluster_risk in ['DANGER', 'CRITICAL']:
            critical_signals.append(f"cluster_risk={cluster_risk}")
        elif cluster_risk == 'HIGH':
            weakness_signals.append(f"cluster_risk={cluster_risk}")  # HIGH is not critical alone
        
        # Check base broken without reclaim - CRITICAL
        base_broken = chart_analysis.get('base_broken', False)
        base_reclaimed = chart_analysis.get('base_reclaimed', False)
        if base_broken and not base_reclaimed:
            critical_signals.append("base_broken_no_reclaim")
        
        # -------------------------------------------------------------------------
        # NON-CRITICAL WEAKNESS SIGNALS (need 2+ for MODE_A)
        # -------------------------------------------------------------------------
        
        # Check volume dying
        volume_ratio = technical_context.get('volume_ratio', 1.0)
        if volume_ratio < 0.5:  # Less than 50% of average volume
            weakness_signals.append(f"volume_dying({volume_ratio:.1f}x)")
        
        # Check RSI oversold with falling slope
        rsi = chart_analysis.get('rsi', 50)
        rsi_slope = chart_analysis.get('rsi_slope', 0)
        if rsi < 30 and rsi_slope < 0:
            weakness_signals.append(f"rsi_oversold_falling({rsi:.0f})")
        
        # Check for lower highs (trend breaking)
        consecutive_lower_highs = chart_analysis.get('consecutive_lower_highs', 0)
        if consecutive_lower_highs >= 2:
            weakness_signals.append(f"lower_highs_x{consecutive_lower_highs}")
        
        # =========================================================================
        # DECISION:
        # - Any CRITICAL signal → MODE_A immediately
        # - 2+ weakness signals → MODE_A
        # - Otherwise → MODE_B (healthy token)
        # =========================================================================
        
        # Critical signals trigger MODE_A immediately
        if critical_signals:
            all_signals = critical_signals + weakness_signals
            reasons.append(f"CRITICAL WEAKNESS: {', '.join(critical_signals)}")
            if weakness_signals:
                reasons.append(f"Also: {', '.join(weakness_signals)}")
            logger.warning(f"🔴 [MODE_A] {token_name}: Hard stop (CRITICAL) - {', '.join(critical_signals)}")
            return StopMode.MODE_A_HARD, reasons
        
        # 2+ non-critical signals → MODE_A
        if len(weakness_signals) >= 2:
            reasons.append(f"WEAK TOKEN: {', '.join(weakness_signals)}")
            logger.warning(f"🔴 [MODE_A] {token_name}: Hard stop mode - {', '.join(weakness_signals)}")
            return StopMode.MODE_A_HARD, reasons
        
        if len(weakness_signals) == 1:
            reasons.append(f"Minor weakness: {weakness_signals[0]} (not enough for MODE_A)")
        
        # =========================================================================
        # DEFAULT: MODE_B (SOFT STOP)
        # Token is healthy, give it wiggle room
        # =========================================================================
        healthy_signals = []
        
        # Check if entry was at support
        at_support = chart_analysis.get('at_support', False)
        near_support = chart_analysis.get('near_support', False)
        if at_support or near_support:
            healthy_signals.append("near_support")
        
        # Check trend intact
        trend_direction = chart_analysis.get('trend_direction', 'neutral')
        if trend_direction in ['bullish', 'up', 'neutral']:
            healthy_signals.append(f"trend_{trend_direction}")
        
        # Check momentum
        momentum_5m = technical_context.get('momentum_5m', 0)
        if momentum_5m > 0:
            healthy_signals.append("positive_momentum")
        
        reasons.append(f"HEALTHY TOKEN: {', '.join(healthy_signals) if healthy_signals else 'no weakness signals'}")
        logger.info(f"🟡 [MODE_B] {token_name}: Soft stop mode - cooldown enabled")
        return StopMode.MODE_B_SOFT, reasons
    
    def _manage_cooldown(
        self,
        token_address: str,
        token_name: str,
        current_roi: float
    ) -> Tuple[Optional[ExitAction], str]:
        """
        🔥 COOLDOWN WATCHDOG (Jan 9, 2026)
        
        Manages cooldown state for MODE_B tokens.
        
        Returns:
        - (FULL_EXIT, reason) if should exit now
        - (COOLDOWN, reason) if should stay in cooldown
        - (None, reason) if cooldown ended (recovered or expired)
        """
        if token_address not in self.cooldown_states:
            # Enter cooldown
            self.cooldown_states[token_address] = CooldownState(
                entered_at=time.time(),
                entry_roi=current_roi,
                lowest_roi=current_roi,
                highest_roi_recovery=current_roi
            )
            logger.warning(f"🟡 [COOLDOWN] {token_name}: Entered cooldown at ROI {current_roi:.1f}% (15min timer started)")
            return ExitAction.COOLDOWN, f"Entered cooldown at ROI {current_roi:.1f}%"
        
        state = self.cooldown_states[token_address]
        
        # Update tracking
        state.lowest_roi = min(state.lowest_roi, current_roi)
        state.highest_roi_recovery = max(state.highest_roi_recovery, current_roi)
        
        time_in_cooldown = time.time() - state.entered_at
        time_remaining = state.cooldown_duration - time_in_cooldown
        
        # =========================================================================
        # CHECK 1: Hard stop at -22% regardless of cooldown
        # =========================================================================
        if current_roi <= state.hard_stop_threshold:
            del self.cooldown_states[token_address]
            logger.error(f"🔴 [COOLDOWN] {token_name}: HARD STOP at {current_roi:.1f}% <= {state.hard_stop_threshold}%")
            return ExitAction.FULL_EXIT, f"Cooldown HARD STOP: ROI {current_roi:.1f}% <= {state.hard_stop_threshold}%"
        
        # =========================================================================
        # CHECK 2: Recovery above -10% → reset/exit cooldown
        # =========================================================================
        if current_roi >= state.recovery_threshold:
            del self.cooldown_states[token_address]
            logger.info(f"🟢 [COOLDOWN] {token_name}: Recovered to {current_roi:.1f}% >= {state.recovery_threshold}% - cooldown cleared!")
            return None, f"Recovered from cooldown (ROI now {current_roi:.1f}%)"
        
        # =========================================================================
        # CHECK 3: Cooldown timer expired without recovery
        # =========================================================================
        if time_in_cooldown >= state.cooldown_duration:
            del self.cooldown_states[token_address]
            # If still below -15% after 15 minutes, this is genuine weakness
            if current_roi <= self.hybrid_stop_config['mode_b_soft_threshold']:
                logger.warning(f"🔴 [COOLDOWN] {token_name}: Timer expired at {current_roi:.1f}% - failed to recover")
                return ExitAction.FULL_EXIT, f"Cooldown expired: Failed to recover (ROI still {current_roi:.1f}%)"
            else:
                logger.info(f"🟡 [COOLDOWN] {token_name}: Timer expired but improved to {current_roi:.1f}%")
                return None, f"Cooldown expired with improvement (ROI {current_roi:.1f}%)"
        
        # =========================================================================
        # Still in cooldown - continue monitoring
        # =========================================================================
        logger.info(f"🟡 [COOLDOWN] {token_name}: In cooldown - ROI {current_roi:.1f}% | {time_remaining:.0f}s remaining | lowest={state.lowest_roi:.1f}%")
        return ExitAction.COOLDOWN, f"In cooldown ({time_remaining:.0f}s left) - watching for recovery"
    
    def _calculate_trailing_stop(
        self,
        token_address: str,
        current_roi: float,
        peak_roi: float,
        entry_price: float
    ) -> Tuple[float, str]:
        """
        🔥 MODE_C TRAILING STOP CALCULATOR (Jan 9, 2026)
        
        Calculates the stop-loss level for tokens where we've taken profits.
        
        Returns: (stop_threshold as ROI %, reason)
        """
        cumulative_tp = self._get_cumulative_tp_pct(token_address)
        
        # 🆕 Feb 20, 2026: Simplified 2-tier TP progression (0 → 25% skim → 100% full exit)
        if cumulative_tp >= 100:
            # Full exit already taken - trailing from peak (safety fallback)
            trailing_stop = peak_roi - self.hybrid_stop_config['mode_c_trailing_pct']
            return trailing_stop, f"Trailing stop: {trailing_stop:.1f}% (peak {peak_roi:.1f}% - 10%)"
        
        elif cumulative_tp >= 25:
            # TP1 taken (25% skim): Breakeven stop on remaining 75%
            return 0.0, "Breakeven stop (TP1 taken - 25% skimmed)"
        
        # No TPs taken - shouldn't be called in MODE_C, but fallback to base
        return -15.0, "Default -15% stop (no TPs taken)"
    
    def _check_hybrid_stop(
        self,
        token_name: str,
        token_address: str,
        current_roi: float,
        peak_roi: float,
        entry_price: float,
        stop_mode: StopMode,
        mode_reasons: List[str],
        tracking_state: Any,
        chart_analysis: Dict[str, Any]
    ) -> Optional[LayerDecision]:
        """
        🔥 HYBRID STOP-LOSS SYSTEM (Jan 9, 2026)
        
        Unified stop-loss handler that replaces the old failsafe.
        Uses mode classification to determine behavior.
        
        Returns:
        - LayerDecision with FULL_EXIT if should exit now
        - LayerDecision with COOLDOWN if entering/in cooldown (MODE_B only)
        - None if stop not triggered
        """
        
        # =========================================================================
        # MODE_C: STRUCTURAL EXITS ONLY (Jan 17, 2026)
        # 🔥 Expert-approved: MODE_C stops are handled by _evaluate_mode_c_structural_exit
        # This means NO -15%/-17%/-22% stops for runners - only structure dictates exits
        # The structural exit system handles: HL breaks, volume collapse, disaster stop
        # =========================================================================
        if stop_mode == StopMode.MODE_C_TRAILING:
            # MODE_C tokens use structural exits, not the old trailing stop system
            # Log for debugging but don't take any action here
            logger.debug(f"🟢 [MODE_C] {token_name}: Hybrid stop skipped - structural exit system handles MODE_C")
            return None  # Let structural exit system handle everything
        
        # =========================================================================
        # MODE_A: HARD STOP (weak token)
        # =========================================================================
        if stop_mode == StopMode.MODE_A_HARD:
            _ai_tp = getattr(tracking_state, 'ai_tp_mode', None) if tracking_state else None
            if _ai_tp and _ai_tp in self._tp_mode_stop_config:
                hard_stop = self._tp_mode_stop_config[_ai_tp]['hard_stop']
            else:
                hard_stop = self.hybrid_stop_config['mode_a_threshold']  # -15%
            
            if current_roi <= hard_stop:
                logger.warning(f"🔴 [MODE_A] {token_name}: HARD STOP HIT at ROI {current_roi:.1f}% <= {hard_stop}%")
                
                # Get token age for logging
                token_age_minutes = self._get_token_age_minutes(tracking_state)
                
                # Log decision
                try:
                    from decision_logger import DecisionLogger
                    DecisionLogger.exit_force(
                        token_id=token_name,
                        roi=current_roi,
                        token_age_minutes=int(token_age_minutes),
                        details={
                            "mode": "MODE_A_HARD",
                            "threshold": hard_stop,
                            "reasons": mode_reasons
                        }
                    )
                except ImportError:
                    pass
                
                return LayerDecision(
                    layer=ExitLayer.LAYER3_DEFENSIVE,
                    action=ExitAction.FULL_EXIT,
                    triggered=True,
                    signals_fired=[
                        f"MODE_A: {', '.join(mode_reasons)}",
                        f"ROI {current_roi:.1f}% <= hard stop {hard_stop}%"
                    ],
                    reason=f"HARD STOP (weak token): ROI {current_roi:.1f}% <= {hard_stop}% | {', '.join(mode_reasons)}",
                    bypass_hold=True
                )
            
            return None
        
        # =========================================================================
        # MODE_B: VOLATILITY-AWARE STRUCTURAL EXITS (Jan 17, 2026)
        # Expert recommendation: MODE B tokens are valid but volatile
        # Don't kill them at -15%/-17% automatically
        # =========================================================================
        if stop_mode == StopMode.MODE_B_SOFT:
            return self._evaluate_mode_b_volatility_aware(
                token_address=token_address,
                token_name=token_name,
                current_roi=current_roi,
                peak_roi=peak_roi,
                current_price=chart_analysis.get('current_price', 0),
                chart_analysis=chart_analysis,
                technical_context={'roi': current_roi},  # Pass technical context
                tracking_state=tracking_state
            )
        
        # Unknown mode - shouldn't happen
        logger.error(f"⚠️ [HYBRID] {token_name}: Unknown stop mode {stop_mode}")
        return None
    
    def _evaluate_mode_b_volatility_aware(
        self,
        token_address: str,
        token_name: str,
        current_roi: float,
        peak_roi: float,
        current_price: float,
        chart_analysis: Dict[str, Any],
        technical_context: Dict[str, Any],
        tracking_state: Any
    ) -> Optional[LayerDecision]:
        """
        🔥 MODE B VOLATILITY-AWARE EXITS (Jan 17, 2026) - Expert recommendation
        🔥 Feb 1, 2026: MAJOR OVERHAUL - Behavior-based exits, not magnitude-based
        
        MODE B tokens are structurally valid but volatile.
        They should NOT die at -15%/-17%/-22% during NORMAL VOLATILITY.
        
        Expert recommendation: "Is this getting worse?" NOT "Is it down X%?"
        
        NEW EXIT PHILOSOPHY (Feb 1, 2026):
        1. STABILIZATION WINDOW (first 15 min): NO exits except catastrophic
        2. BEHAVIOR-BASED EXITS: Use DipClassifier to detect FAILURE state
        3. STRUCTURE BREAK: Require 5 candles (not 2) to confirm
        4. -50% ABSOLUTE FLOOR: Replaces -22% (memecoins routinely dip 20-30%)
        
        This fixes MoltNet, Moltmint, Open.fun premature exits.
        """
        config = self.mode_b_config
        
        # Get or create MODE B state
        state = self.mode_b_states.get(token_address)
        if not state:
            state = ModeBState(entered_at=time.time())
            self.mode_b_states[token_address] = state
        
        # Track local high
        if current_roi > state.local_high_roi:
            state.local_high_roi = current_roi
        if current_price > state.local_high_price:
            state.local_high_price = current_price
        
        signals = []
        
        # =========================================================================
        # 🔥 Feb 3, 2026: MARKET PHASE CLASSIFICATION (Expert-approved)
        # Get current market phase for CONTEXT-AWARE exits
        # During EXPANSION: Ignore support breaks, only exit on trendline break
        # During DISTRIBUTION: Support breaks matter
        # =========================================================================
        current_market_phase = None
        phase_classification = None
        ignore_support_breaks = False
        expansion_fatigue = False
        distance_to_support_pct = 0.0
        
        if PHASE_CLASSIFIER_AVAILABLE and market_phase_classifier is not None:
            try:
                candles = chart_analysis.get('candles', [])
                entry_price = tracking_state.entry_price if tracking_state else current_price
                
                phase_classification = market_phase_classifier.classify(
                    token_address=token_address,
                    candles=candles,
                    current_price=current_price,
                    current_roi=current_roi,
                    entry_price=entry_price,
                    rug_detected=chart_analysis.get('rug_detected', False)
                )
                
                current_market_phase = phase_classification.phase
                ignore_support_breaks = phase_classification.ignore_support_breaks
                expansion_fatigue = phase_classification.expansion_fatigue
                distance_to_support_pct = phase_classification.distance_to_support_pct
                
                # Log phase state for debugging (Phase 0 observability)
                phase_log = market_phase_classifier.get_phase_log(token_address)
                logger.debug(f"📊 [PHASE] {token_name}: phase={current_market_phase.value if current_market_phase else 'N/A'}, "
                           f"ignore_support={ignore_support_breaks}, fatigue={expansion_fatigue}, "
                           f"dist_to_support={distance_to_support_pct:.1f}%")
                
                # Log if phase transition was blocked
                if phase_log.get('last_transition_blocked'):
                    logger.debug(f"📊 [PHASE] {token_name}: Transition blocked - {phase_log['last_transition_blocked']}")
                    
            except Exception as e:
                logger.warning(f"⚠️ [PHASE] {token_name}: Phase classification error: {e}")
        
        # COLLAPSE phase = immediate exit (no waiting)
        if current_market_phase == MarketPhase.COLLAPSE if MarketPhase else False:
            signals.append("PHASE_COLLAPSE: Catastrophic market phase detected")
            logger.error(f"🚨 [MODE_B] {token_name}: COLLAPSE phase detected - immediate exit")
            
            return LayerDecision(
                layer=ExitLayer.LAYER3_DEFENSIVE,
                action=ExitAction.FULL_EXIT,
                triggered=True,
                signals_fired=signals,
                reason=f"MODE_B PHASE COLLAPSE: Catastrophic market conditions → EMERGENCY EXIT",
                bypass_hold=True
            )
        
        # Calculate minutes held
        minutes_held = (time.time() - state.entered_at) / 60 if state.entered_at > 0 else 0
        stabilization_window = config.get('stabilization_window_minutes', 15)
        
        # =========================================================================
        # 🔥 Feb 2, 2026: "WAS PROFITABLE" PROTECTION (fixes LOLITA, Juice premature exits)
        # Once a token reaches +30%+, it has EARNED TRUST
        # Don't allow full exit while still profitable - only partial exits/trailing
        # =========================================================================
        proven_winner_threshold = 30.0  # Token must have reached +30% to be "proven"
        is_proven_winner = state.local_high_roi >= proven_winner_threshold
        is_still_profitable = current_roi > 0
        
        if is_proven_winner and is_still_profitable:
            logger.debug(f"🏆 [MODE_B] {token_name}: PROVEN WINNER protection active (max ROI was +{state.local_high_roi:.1f}%, currently +{current_roi:.1f}%) - full exits blocked while profitable")
        
        # =========================================================================
        # 🔥 Feb 1, 2026: STABILIZATION WINDOW CHECK (FIRST 15 MINUTES)
        # During stabilization: ONLY catastrophic exits allowed:
        # - ROI <= -50% (catastrophic price drop)
        # - Liquidity collapse (>40% drop)
        # - Holder exodus (>20% drop)
        # - Rug detection signals
        # =========================================================================
        in_stabilization_window = minutes_held < stabilization_window
        
        if in_stabilization_window:
            logger.debug(f"⏳ [MODE_B] {token_name}: In stabilization window ({minutes_held:.1f}/{stabilization_window}min) - only catastrophic exits allowed")
            
            # CHECK 1: Catastrophic price drop (-50%)
            catastrophic_threshold = -50.0
            if current_roi <= catastrophic_threshold:
                signals.append(f"CATASTROPHIC_STOP: ROI {current_roi:.1f}% <= {catastrophic_threshold}% during stabilization")
                logger.error(f"🚨 [MODE_B] {token_name}: CATASTROPHIC STOP at {current_roi:.1f}% (even during stabilization)")
                
                try:
                    from decision_logger import DecisionLogger
                    DecisionLogger.exit_force(
                        token_id=token_name,
                        roi=current_roi,
                        token_age_minutes=int(minutes_held),
                        details={"mode": "MODE_B_CATASTROPHIC", "threshold": catastrophic_threshold}
                    )
                except ImportError:
                    pass
                
                return LayerDecision(
                    layer=ExitLayer.LAYER3_DEFENSIVE,
                    action=ExitAction.FULL_EXIT,
                    triggered=True,
                    signals_fired=signals,
                    reason=f"MODE_B CATASTROPHIC: ROI {current_roi:.1f}% <= {catastrophic_threshold}% → EMERGENCY EXIT",
                    bypass_hold=True
                )
            
            # CHECK 2: Liquidity collapse (>40% drop from entry)
            liquidity_drop = chart_analysis.get('liquidity_change_pct', 0)
            if liquidity_drop <= -40:
                signals.append(f"LIQUIDITY_COLLAPSE: Liquidity dropped {liquidity_drop:.1f}% during stabilization")
                logger.error(f"🚨 [MODE_B] {token_name}: LIQUIDITY COLLAPSE ({liquidity_drop:.1f}%) - bypassing stabilization window")
                
                return LayerDecision(
                    layer=ExitLayer.LAYER3_DEFENSIVE,
                    action=ExitAction.FULL_EXIT,
                    triggered=True,
                    signals_fired=signals,
                    reason=f"MODE_B LIQUIDITY COLLAPSE: {liquidity_drop:.1f}% drop → EMERGENCY EXIT",
                    bypass_hold=True
                )
            
            # CHECK 3: Holder exodus (>20% drop)
            holder_change = chart_analysis.get('holder_change_pct', 0)
            if holder_change <= -20:
                signals.append(f"HOLDER_EXODUS: Holders dropped {holder_change:.1f}% during stabilization")
                logger.error(f"🚨 [MODE_B] {token_name}: HOLDER EXODUS ({holder_change:.1f}%) - bypassing stabilization window")
                
                return LayerDecision(
                    layer=ExitLayer.LAYER3_DEFENSIVE,
                    action=ExitAction.FULL_EXIT,
                    triggered=True,
                    signals_fired=signals,
                    reason=f"MODE_B HOLDER EXODUS: {holder_change:.1f}% drop → EMERGENCY EXIT",
                    bypass_hold=True
                )
            
            # CHECK 4: Rug detection flags
            is_rug_detected = chart_analysis.get('rug_detected', False) or chart_analysis.get('honeypot_detected', False)
            if is_rug_detected:
                signals.append("RUG_DETECTED: Rug/honeypot signals during stabilization")
                logger.error(f"🚨 [MODE_B] {token_name}: RUG DETECTED - bypassing stabilization window")
                
                return LayerDecision(
                    layer=ExitLayer.LAYER3_DEFENSIVE,
                    action=ExitAction.FULL_EXIT,
                    triggered=True,
                    signals_fired=signals,
                    reason=f"MODE_B RUG DETECTED → EMERGENCY EXIT",
                    bypass_hold=True
                )
            
            # No catastrophic signals - continue holding during stabilization window
            return None
        
        # =========================================================================
        # 🔥 Feb 1, 2026: BEHAVIOR-BASED EXIT CHECK (DipClassifier)
        # Only exit if DipClassifier says FAILURE (2+ failure signals)
        # =========================================================================
        dip_state_is_failure = False
        dip_classifier_available_for_token = False
        
        if DIP_CLASSIFIER_AVAILABLE and dip_classifier is not None:
            try:
                candles = chart_analysis.get('candles', [])
                
                # Fallback: if candles missing, we can't use DipClassifier
                if not candles or len(candles) < 5:
                    logger.debug(f"⚠️ [MODE_B] {token_name}: Insufficient candles ({len(candles) if candles else 0}), using legacy logic")
                else:
                    dip_classifier_available_for_token = True
                    classification = dip_classifier.classify(
                        token_address=token_address,
                        current_price=current_price,
                        entry_price=tracking_state.entry_price if tracking_state else current_price,
                        candles=candles,
                        current_roi=current_roi,
                        minutes_held=minutes_held
                    )
                    
                    # Track if we're in failure state (for behavioral floor check)
                    dip_state_is_failure = (classification.state == DipState.FAILURE)
                    
                    if dip_state_is_failure and classification.should_exit:
                        # 🔥 Feb 2: Check proven winner protection before exiting
                        if is_proven_winner and is_still_profitable:
                            logger.info(f"🏆 [MODE_B] {token_name}: DIP FAILURE blocked - Proven winner (max +{state.local_high_roi:.1f}%) still profitable at +{current_roi:.1f}%")
                            # Don't exit - proven winner protection takes precedence
                        else:
                            signals.append(f"DIP_CLASSIFIER_FAILURE: {classification.failure_signals} failure signals")
                            signals.extend(classification.reasons)
                            logger.warning(f"🔴 [MODE_B] {token_name}: DipClassifier FAILURE state - {classification.reasons}")
                            
                            try:
                                from decision_logger import DecisionLogger
                                DecisionLogger.exit_force(
                                    token_id=token_name,
                                    roi=current_roi,
                                    token_age_minutes=int(minutes_held),
                                    details={
                                        "mode": "MODE_B_DIP_FAILURE",
                                        "failure_signals": classification.failure_signals,
                                        "recovery_signals": classification.recovery_signals,
                                        "reasons": classification.reasons
                                    }
                                )
                            except ImportError:
                                pass
                            
                            return LayerDecision(
                                layer=ExitLayer.LAYER3_DEFENSIVE,
                                action=ExitAction.FULL_EXIT,
                                triggered=True,
                                signals_fired=signals,
                                reason=f"MODE_B DIP FAILURE: Behavior-based exit ({classification.failure_signals} failure signals) → FULL EXIT",
                                bypass_hold=True
                            )
                    else:
                        logger.debug(f"🟢 [MODE_B] {token_name}: DipClassifier state={classification.state.value}, NOT exiting (failure={classification.failure_signals}, recovery={classification.recovery_signals})")
            except Exception as e:
                logger.warning(f"⚠️ [MODE_B] {token_name}: DipClassifier error: {e}, falling back to legacy logic")
        
        # =========================================================================
        # CHECK 1: GRADUATED STOPS (-35% with failure behavior, -50% absolute)
        # 🔥 Feb 1, 2026: Raised from -22% to -35%/-50% (memecoins need room)
        # -35% exits ONLY if DipClassifier shows failure OR candles unavailable
        # =========================================================================
        absolute_floor = -50.0  # Absolute maximum loss - always exit
        behavioral_floor = -35.0  # Exit at -35% only if also showing failure behavior
        
        # BEHAVIORAL FLOOR: Exit at -35% if showing failure behavior
        if current_roi <= behavioral_floor and current_roi > absolute_floor:
            # Only exit at -35% if DipClassifier shows FAILURE or wasn't available
            should_exit_at_behavioral = dip_state_is_failure or not dip_classifier_available_for_token
            
            if should_exit_at_behavioral:
                reason_suffix = "with FAILURE behavior" if dip_state_is_failure else "(fallback: no candles for DipClassifier)"
                signals.append(f"BEHAVIORAL_FLOOR: ROI {current_roi:.1f}% <= {behavioral_floor}% {reason_suffix}")
                logger.warning(f"🔴 [MODE_B] {token_name}: BEHAVIORAL FLOOR at {current_roi:.1f}% {reason_suffix}")
                
                try:
                    from decision_logger import DecisionLogger
                    DecisionLogger.exit_force(
                        token_id=token_name,
                        roi=current_roi,
                        token_age_minutes=int(minutes_held),
                        details={"mode": "MODE_B_BEHAVIORAL_FLOOR", "threshold": behavioral_floor, "dip_failure": dip_state_is_failure}
                    )
                except ImportError:
                    pass
                
                return LayerDecision(
                    layer=ExitLayer.LAYER3_DEFENSIVE,
                    action=ExitAction.FULL_EXIT,
                    triggered=True,
                    signals_fired=signals,
                    reason=f"MODE_B BEHAVIORAL FLOOR: ROI {current_roi:.1f}% <= {behavioral_floor}% {reason_suffix} → FULL EXIT",
                    bypass_hold=True
                )
            else:
                logger.debug(f"🟡 [MODE_B] {token_name}: At {current_roi:.1f}% but DipClassifier NOT showing failure - holding (waiting for recovery)")
        
        # ABSOLUTE FLOOR: Always exit at -50%
        if current_roi <= absolute_floor:
            signals.append(f"ABSOLUTE_FLOOR: ROI {current_roi:.1f}% <= {absolute_floor}%")
            logger.error(f"🚨 [MODE_B] {token_name}: ABSOLUTE FLOOR HIT at {current_roi:.1f}%")
            
            try:
                from decision_logger import DecisionLogger
                DecisionLogger.exit_force(
                    token_id=token_name,
                    roi=current_roi,
                    token_age_minutes=int(minutes_held),
                    details={"mode": "MODE_B_ABSOLUTE_FLOOR", "threshold": absolute_floor}
                )
            except ImportError:
                pass
            
            return LayerDecision(
                layer=ExitLayer.LAYER3_DEFENSIVE,
                action=ExitAction.FULL_EXIT,
                triggered=True,
                signals_fired=signals,
                reason=f"MODE_B ABSOLUTE FLOOR: ROI {current_roi:.1f}% <= {absolute_floor}% → FULL EXIT",
                bypass_hold=True
            )
        
        # =========================================================================
        # CHECK 2: STRUCTURE BREAK (5x HL break - increased from 2)
        # 🔥 Feb 1, 2026: Increased from 2 to 5 candles to confirm real breakdown
        # =========================================================================
        last_hl = chart_analysis.get('last_higher_low', 0) or chart_analysis.get('nearest_support', 0)
        if last_hl > 0:
            state.last_hl_price = last_hl
        
        if state.last_hl_price > 0 and current_price < state.last_hl_price * 0.98:
            state.hl_break_count += 1
        else:
            # Support reclaimed - potential volatility reset
            if state.hl_break_count > 0 and not state.volatility_reset_used:
                state.support_reclaim_count += 1
                state.dip_recovery_count += 1
                logger.info(f"🟢 [MODE_B] {token_name}: Support reclaimed (reclaim #{state.support_reclaim_count})")
                
                # Use volatility reset if available
                if config.get('allow_volatility_reset', True) and state.hl_break_count <= 2:
                    state.volatility_reset_used = True
                    state.hl_break_count = 0
                    logger.info(f"🔄 [MODE_B] {token_name}: Volatility reset used - HL break count cleared")
            
            state.hl_break_count = 0
        
        hl_break_required = config.get('hl_break_count_required', 5)  # 🔥 Feb 1: Changed from 2 to 5
        if state.hl_break_count >= hl_break_required:
            # =========================================================================
            # 🔥 Feb 3, 2026: PHASE-AWARE STRUCTURE BREAK (Expert-approved)
            # During EXPANSION phase: IGNORE support/HL breaks entirely
            # Only bullish trendline break matters during a pump
            # This fixes BLM, JEWJITSU, Sad Bunny - all killed during valid uptrends
            # =========================================================================
            
            # Check if we should ignore support breaks (EXPANSION phase)
            if ignore_support_breaks:
                logger.info(f"🛡️ [MODE_B] {token_name}: STRUCTURE BREAK IGNORED - EXPANSION phase (support breaks don't matter during pumps)")
                # Reset break count - we're in expansion, support breaks are normal
                state.hl_break_count = 0
                # Don't exit - during EXPANSION, only trendline breaks matter
            
            # 🔥 Feb 2, 2026: EXPANSION STATE PROTECTION (fixes LOLITA bug)
            # If token is in EXPANSION state (higher highs, volume up), DO NOT exit
            # Structure break should never fire on clearly bullish tokens
            elif not ignore_support_breaks:  # Only check DipClassifier if phase didn't already catch it
                dip_state_is_expansion = False
                if DIP_CLASSIFIER_AVAILABLE and dip_classifier is not None:
                    try:
                        candles = chart_analysis.get('candles', [])
                        if candles and len(candles) >= 5:
                            classification = dip_classifier.classify(
                                token_address=token_address,
                                current_price=current_price,
                                entry_price=tracking_state.entry_price if tracking_state else current_price,
                                candles=candles,
                                current_roi=current_roi,
                                minutes_held=minutes_held
                            )
                            if classification.state == DipState.EXPANSION:
                                dip_state_is_expansion = True
                    except Exception as e:
                        logger.debug(f"DipClassifier check for EXPANSION failed: {e}")
                
                if dip_state_is_expansion:
                    logger.info(f"🛡️ [MODE_B] {token_name}: STRUCTURE BREAK BLOCKED - Token is in EXPANSION state (higher highs, volume up)")
                    # Don't exit - token is still bullish despite HL break count
                
                elif is_proven_winner and is_still_profitable:
                    # 🔥 Feb 2: Proven winner protection - don't full exit while profitable
                    logger.info(f"🏆 [MODE_B] {token_name}: STRUCTURE BREAK BLOCKED - Proven winner (max +{state.local_high_roi:.1f}%) still profitable at +{current_roi:.1f}%")
                    # Don't exit - this token has earned trust, wait until it goes negative

                elif runner_state and runner_state.tier in [RunnerTier.CONFIRMED_RUNNER, RunnerTier.MOON_CANDIDATE]:
                    # T006 (Mar 2026): CONFIRMED_RUNNER MODE_B block
                    # Expert: "This single rule dramatically increases big winners."
                    # CONFIRMED_RUNNER (ROI ≥ 60%) blocks MODE_B structure break UNLESS
                    # dominant support ALSO fails simultaneously (not just HL count).
                    _cr_dom_structure = chart_analysis.get('dominant_structure', {})
                    _cr_dom_sup = _cr_dom_structure.get('dominant_support', {}) if isinstance(_cr_dom_structure, dict) else {}
                    _cr_dom_price = _cr_dom_sup.get('price', 0) if isinstance(_cr_dom_sup, dict) else 0
                    _cr_dom_strength = _cr_dom_sup.get('support_strength', 999) if isinstance(_cr_dom_sup, dict) else 999
                    _cr_required_str = _cr_dom_sup.get('required_strength', 2.0) if isinstance(_cr_dom_sup, dict) else 2.0

                    # Dominant support failed: price significantly below it AND level is strong
                    _dom_sup_broken = (_cr_dom_price > 0 and
                                       current_price < _cr_dom_price * 0.97 and
                                       _cr_dom_strength >= _cr_required_str)

                    if not _dom_sup_broken:
                        logger.info(f"🚀 [MODE_B] {token_name}: CONFIRMED_RUNNER BLOCK — "
                                   f"MODE_B exit disabled (tier={runner_state.tier.value}, "
                                   f"ROI=+{current_roi:.0f}%). Dominant support intact or weak level.")
                    else:
                        logger.warning(f"⚠️ [MODE_B] {token_name}: CONFIRMED_RUNNER but DOMINANT support broke — "
                                      f"allowing structure break evaluation (dom_sup={_cr_dom_price:.8f})")
                        # Fall through to standard structure break evaluation below

                else:
                    # 🔥 Feb 23, 2026: STRENGTHENED STRUCTURE BREAK with dominant support + trendline authority
                    # 🔥 Feb 26, 2026: Trendline memory (T002) + Compression detection (T003) + Confidence (T004)

                    # Gate 1: Bullish trendline intact = HARD BLOCK (retest, not failure)
                    # Pass state for trendline memory — preserves TL through short retests
                    _btl_active, _btl_level = self._check_bullish_trendline_active(chart_analysis, state=state)
                    
                    # T004: Confidence-based trendline margin (HIGH confidence = wider margin)
                    _position_confidence = getattr(state, 'position_confidence', 'MEDIUM')
                    if _position_confidence == 'HIGH':
                        _btl_margin = 0.92  # 8% below trendline allowed for HIGH confidence entries
                    elif _position_confidence == 'LOW':
                        _btl_margin = 0.97  # Only 3% below trendline for LOW confidence
                    else:
                        _btl_margin = 0.95  # Default: 5% margin
                    
                    _btl_blocks = _btl_active and current_price > _btl_level * _btl_margin
                    if _btl_blocks:
                        logger.info(f"📐 [MODE_B] {token_name}: STRUCTURE BREAK BLOCKED — Bullish TL intact at {_btl_level:.8f} "
                                    f"(retest, confidence={_position_confidence}, margin={int((1-_btl_margin)*100)}%)")
                        state.hl_break_count = max(0, state.hl_break_count - 1)
                        if hasattr(state, 'structure_break_persist_count'):
                            state.structure_break_persist_count = 0
                        if hasattr(state, 'structure_break_first_seen'):
                            delattr(state, 'structure_break_first_seen')

                    # Gate 1b: Compression state = BLOCK (T003)
                    # Price compressing against resistance with rising floor = do NOT exit
                    elif not _btl_blocks:
                        _is_compressing, _compress_reason = self._detect_compression_state(chart_analysis)
                        if _is_compressing:
                            _compress_start = getattr(state, '_compression_start_time', None)
                            if _compress_start is None:
                                state._compression_start_time = time.time()
                                _compress_start = state._compression_start_time
                            _compress_minutes = (time.time() - _compress_start) / 60.0
                            if _compress_minutes <= 15:  # Max 15 min compression block
                                logger.info(f"🔲 [MODE_B] {token_name}: COMPRESSION STATE BLOCK — {_compress_reason} "
                                            f"({_compress_minutes:.1f}min, max=15min)")
                                state.hl_break_count = max(0, state.hl_break_count - 1)
                                if hasattr(state, 'structure_break_persist_count'):
                                    state.structure_break_persist_count = 0
                                if hasattr(state, 'structure_break_first_seen'):
                                    delattr(state, 'structure_break_first_seen')
                                _btl_blocks = True  # Treat same as TL block for flow below
                            else:
                                logger.info(f"⏰ [MODE_B] {token_name}: Compression timeout ({_compress_minutes:.1f}min > 15min) — allowing re-evaluation")
                        else:
                            if hasattr(state, '_compression_start_time'):
                                delattr(state, '_compression_start_time')

                    if not _btl_blocks:
                        # Gate 2: Persistence - require 5+ minutes instead of 3 evaluations
                        if not hasattr(state, 'structure_break_persist_count'):
                            state.structure_break_persist_count = 0
                        if not hasattr(state, 'structure_break_first_seen'):
                            state.structure_break_first_seen = time.time()
                        state.structure_break_persist_count += 1
                        
                        minutes_since_first_break = (time.time() - state.structure_break_first_seen) / 60.0
                        
                        # Gate 3: Check DOMINANT support (not minor levels)
                        # T001 (Mar 2026): Support Strength Scoring — only strong multi-touch
                        # levels with high market memory can qualify as exit triggers.
                        # Single-touch fresh levels (Pikachu/DOODENG issue) are ignored.
                        macro_confirms_break = True
                        dominant_structure = chart_analysis.get('dominant_structure', {})
                        if isinstance(dominant_structure, dict) and dominant_structure.get('dominant_support'):
                            dom_sup = dominant_structure['dominant_support']
                            dom_sup_price = dom_sup.get('price', 0)
                            dom_sup_touches = dom_sup.get('touches', 0) if isinstance(dom_sup, dict) else 0
                            dom_sup_score = dom_sup.get('dominance_score', 0) if isinstance(dom_sup, dict) else 0

                            # T001: Check support_strength score if available
                            dom_sup_strength = dom_sup.get('support_strength', None)
                            dom_sup_required = dom_sup.get('required_strength', 2.0)
                            # Trendline modifier: require 20% stronger support to exit when TL active
                            _tl_active_for_strength, _ = self._check_bullish_trendline_active(chart_analysis)
                            if _tl_active_for_strength:
                                dom_sup_required *= 1.2

                            # T004 (Mar 2026): Fix support strength type mismatch
                            # dom_sup_strength can be a string ('unknown','strong') or float depending on code path.
                            # String vs float comparison raises TypeError silently → support_is_strong_enough = True always.
                            # Fix: use pre-computed is_strong_enough bool from chart_analyzer (never a string).
                            support_is_strong_enough = True
                            _is_strong_precomputed = dom_sup.get('is_strong_enough', None)
                            if _is_strong_precomputed is not None:
                                support_is_strong_enough = bool(_is_strong_precomputed)
                                if not support_is_strong_enough:
                                    logger.info(f"📊 [MODE_B] {token_name}: Support strength INSUFFICIENT "
                                               f"(is_strong_enough=False, touches={dom_sup_touches}) — "
                                               f"weak level, not a valid exit trigger")
                            elif dom_sup_strength is not None and isinstance(dom_sup_strength, (int, float)):
                                support_is_strong_enough = dom_sup_strength >= dom_sup_required
                                if not support_is_strong_enough:
                                    logger.info(f"📊 [MODE_B] {token_name}: Support strength INSUFFICIENT "
                                               f"(strength={dom_sup_strength:.1f} < required={dom_sup_required:.1f}) — "
                                               f"weak 1-touch level, not a valid exit trigger")

                            if dom_sup_price > 0 and current_price > dom_sup_price * 1.05:
                                macro_confirms_break = False
                                logger.info(f"🏗️ [MODE_B] {token_name}: DOMINANT support at {dom_sup_price:.8f} still holds "
                                          f"(price {((current_price/dom_sup_price-1)*100):.1f}% above, touches={dom_sup_touches}, score={dom_sup_score:.1f})")
                            elif not support_is_strong_enough:
                                # Level exists but is too weak (single-touch, no volume reaction)
                                macro_confirms_break = False
                                logger.info(f"📊 [MODE_B] {token_name}: Support break BLOCKED — level too weak "
                                           f"(strength={dom_sup_strength:.1f} < {dom_sup_required:.1f})")
                        
                        # T004 (Feb 26, 2026): Confidence-based thresholds
                        _pos_conf = getattr(state, 'position_confidence', 'MEDIUM')
                        if _pos_conf == 'HIGH':
                            persist_threshold = 7      # HIGH: needs 7 evals before firing
                            time_threshold_minutes = 7.0
                        elif _pos_conf == 'LOW':
                            persist_threshold = 3      # LOW: fires faster (3 evals)
                            time_threshold_minutes = 2.0
                        else:
                            persist_threshold = 5      # MEDIUM: default 5 evals, 5 min
                            time_threshold_minutes = 5.0
                        
                        if state.structure_break_persist_count < persist_threshold:
                            logger.info(f"⏳ [MODE_B] {token_name}: Structure break persistence {state.structure_break_persist_count}/{persist_threshold} ({minutes_since_first_break:.1f}min) - waiting")
                        elif minutes_since_first_break < time_threshold_minutes:
                            logger.info(f"⏳ [MODE_B] {token_name}: Structure break time {minutes_since_first_break:.1f}/{time_threshold_minutes:.0f}min - too soon to confirm")
                        elif not macro_confirms_break and current_roi > -15:
                            logger.info(f"🏗️ [MODE_B] {token_name}: Structure break BLOCKED by DOMINANT support (intact, ROI {current_roi:.0f}%)")
                            state.structure_break_persist_count = max(0, state.structure_break_persist_count - 1)
                        else:
                            signals.append(f"HL_BREAK: {state.hl_break_count} consecutive closes below HL ({state.last_hl_price:.8f})")
                            signals.append(f"PERSIST: {state.structure_break_persist_count} evals over {minutes_since_first_break:.1f}min, DOMINANT_CONFIRMS: {macro_confirms_break}")
                            logger.warning(f"🛑 [MODE_B] {token_name}: STRUCTURE BREAK CONFIRMED - {state.hl_break_count}x HL breaks, {minutes_since_first_break:.1f}min, dominant break={macro_confirms_break}")
                            
                            try:
                                from decision_logger import DecisionLogger
                                DecisionLogger.exit_force(
                                    token_id=token_name,
                                    roi=current_roi,
                                    token_age_minutes=int(minutes_held),
                                    details={"mode": "MODE_B_HL_BREAK", "hl_breaks": state.hl_break_count, "persist": state.structure_break_persist_count, "minutes": minutes_since_first_break}
                                )
                            except ImportError:
                                pass
                            
                            return LayerDecision(
                                layer=ExitLayer.LAYER3_DEFENSIVE,
                                action=ExitAction.FULL_EXIT,
                                triggered=True,
                                signals_fired=signals,
                                reason=f"MODE_B STRUCTURE BREAK: {state.hl_break_count} HL breaks over {minutes_since_first_break:.1f}min, dominant confirms={macro_confirms_break} → FULL EXIT",
                                bypass_hold=True
                            )
        
        # =========================================================================
        # 🔥 Feb 3, 2026: EXPANSION FATIGUE CHECK (Expert requirement)
        # If HH fails twice AND volume declining during EXPANSION → partial de-risk
        # This prevents overstaying tops without killing the position entirely
        # ONLY fires during EXPANSION phase (not DISTRIBUTION/COLLAPSE)
        # =========================================================================
        is_expansion_phase = (current_market_phase == MarketPhase.EXPANSION) if (PHASE_CLASSIFIER_AVAILABLE and MarketPhase) else False
        if expansion_fatigue and is_expansion_phase and current_roi > 20:
            # Only trigger if we're reasonably profitable and showing fatigue signs
            logger.info(f"⚠️ [MODE_B] {token_name}: EXPANSION FATIGUE detected (HH failed 2x, volume declining)")
            
            # Check if we've already taken fatigue exit
            fatigue_exit_taken = getattr(state, 'fatigue_exit_taken', False)
            
            if not fatigue_exit_taken:
                state.fatigue_exit_taken = True
                signals.append(f"EXPANSION_FATIGUE: HH failed twice + volume declining at +{current_roi:.0f}% ROI")
                logger.warning(f"📉 [MODE_B] {token_name}: EXPANSION FATIGUE → Partial de-risk (25%)")
                
                return LayerDecision(
                    layer=ExitLayer.LAYER3_DEFENSIVE,
                    action=ExitAction.TP25,  # 25% partial exit
                    triggered=True,
                    signals_fired=signals,
                    reason=f"EXPANSION FATIGUE: HH failed twice + volume declining → Partial de-risk 25%",
                    bypass_hold=False  # Don't bypass hold - this is just de-risk
                )
        
        # =========================================================================
        # CHECK 3: DRAWDOWN FROM PEAK (after reaching +60% ROI)
        # -30% from local high triggers exit (or -25% if TP already taken)
        # 🔧 Jan 23, 2026: Tighten after ANY TP taken (Expert recommendation)
        # =========================================================================
        drawdown_roi_threshold = config.get('drawdown_roi_threshold', 60.0)
        
        # 🔧 Jan 23, 2026: Use tighter drawdown if TP already taken
        cumulative_tp_pct = self._get_cumulative_tp_pct(token_address)
        if cumulative_tp_pct > 0:
            max_drawdown = config.get('post_tp_max_drawdown_pct', 25.0)
            min_roi_floor = config.get('post_tp_min_roi_floor', 5.0)
            drawdown_roi_threshold = 30.0  # Lower threshold after TP - activate protection earlier
            logger.debug(f"🛡️ [MODE_B] {token_name}: Post-TP protection active - tighter {max_drawdown}% drawdown limit, floor at +{min_roi_floor}%")
        else:
            max_drawdown = config.get('max_drawdown_from_peak', 30.0)
            min_roi_floor = None
        
        if state.local_high_roi >= drawdown_roi_threshold:
            drawdown_from_peak = ((state.local_high_roi - current_roi) / state.local_high_roi * 100) if state.local_high_roi > 0 else 0
            
            # 🔧 Jan 23, 2026: Also check absolute floor after TP
            floor_breached = min_roi_floor is not None and current_roi < min_roi_floor
            if floor_breached:
                signals.append(f"POST_TP_FLOOR: ROI {current_roi:.0f}% fell below +{min_roi_floor}% floor after TP")
                logger.warning(f"🛡️ [MODE_B] {token_name}: POST-TP FLOOR BREACH - ROI {current_roi:.0f}% < +{min_roi_floor}% floor")
                
                return LayerDecision(
                    layer=ExitLayer.LAYER3_DEFENSIVE,
                    action=ExitAction.FULL_EXIT,
                    triggered=True,
                    signals_fired=signals,
                    reason=f"POST-TP FLOOR BREACH: ROI {current_roi:.0f}% fell below +{min_roi_floor}% after taking profits → FULL EXIT",
                    bypass_hold=True
                )
            
            if drawdown_from_peak >= max_drawdown:
                # T002 (Mar 2026): ADAPTIVE PEAK PROFIT PROTECTION
                # Replace fixed 70% safety override with regime-tier scaling:
                #   Strong trend (expansion + TL + HH/HL forming) → allow 70% drawdown
                #   Trendline only (no confirmed expansion)        → allow 50% drawdown
                #   No trend signals                              → allow 30% drawdown (tighter)
                # Safety fuse: volume collapse + large bearish candle → override scaling immediately
                expansion_blocks = False

                # Compute trend_strength_factor from current regime
                bullish_tl_active_dd, _ = self._check_bullish_trendline_active(chart_analysis)
                hh_hl_forming = chart_analysis.get('higher_highs_count', 0) > 0 and chart_analysis.get('higher_lows_count', 0) > 0

                if ignore_support_breaks and bullish_tl_active_dd and hh_hl_forming:
                    trend_strength_factor = 1.8   # Full expansion: allow ~70% drawdown
                    adaptive_dd_threshold = 70.0
                elif bullish_tl_active_dd:
                    trend_strength_factor = 1.3   # Trendline only: allow ~50% drawdown
                    adaptive_dd_threshold = 50.0
                else:
                    trend_strength_factor = 0.8   # Weak/no trend: tighten to ~30% drawdown
                    adaptive_dd_threshold = 30.0

                # Safety fuse: sudden catastrophic collapse overrides all scaling
                candles = chart_analysis.get('candles', [])
                _safety_fuse_triggered = False
                if candles and len(candles) >= 2:
                    last_candle = candles[-1]
                    last_vol = last_candle.get('volume', 0)
                    avg_vol_10 = 0
                    recent_vols = [c.get('volume', 0) for c in candles[-11:-1] if c.get('volume', 0) > 0]
                    if recent_vols:
                        avg_vol_10 = sum(recent_vols) / len(recent_vols)
                    last_close = last_candle.get('close', 0)
                    last_open = last_candle.get('open', last_close)
                    candle_body_pct = abs(last_close - last_open) / last_open if last_open > 0 else 0
                    _atr_diffs = [abs(candles[-i].get('close', 0) - candles[-i-1].get('close', 0)) / candles[-i-1].get('close', 1)
                                  for i in range(1, min(len(candles), 6)) if candles[-i-1].get('close', 0) > 0]
                    _avg_atr_pct = sum(_atr_diffs) / len(_atr_diffs) if _atr_diffs else 0.03
                    volume_collapsed = last_vol < avg_vol_10 * 0.4 if avg_vol_10 > 0 else False
                    large_bearish_candle = (last_close < last_open) and (candle_body_pct > 2 * _avg_atr_pct)
                    if volume_collapsed and large_bearish_candle:
                        _safety_fuse_triggered = True
                        logger.warning(f"🚨 [MODE_B] {token_name}: SAFETY FUSE — volume collapse + large bearish candle "
                                      f"({candle_body_pct:.1%} body > 2×ATR {_avg_atr_pct:.1%}) → disabling adaptive protection")

                if not _safety_fuse_triggered and drawdown_from_peak < adaptive_dd_threshold:
                    expansion_blocks = True
                    logger.info(f"🛡️ [MODE_B] {token_name}: DRAWDOWN EXIT BLOCKED - "
                               f"regime_factor={trend_strength_factor:.1f}, adaptive_threshold={adaptive_dd_threshold:.0f}% "
                               f"(drawdown {drawdown_from_peak:.0f}% < {adaptive_dd_threshold:.0f}%)")
                    signals.append(f"DRAWDOWN_BLOCKED: regime_factor={trend_strength_factor:.1f}, "
                                  f"threshold={adaptive_dd_threshold:.0f}% (drawdown {drawdown_from_peak:.0f}%)")
                
                if not expansion_blocks:
                    signals.append(f"DRAWDOWN: {drawdown_from_peak:.0f}% from peak ({state.local_high_roi:.0f}% → {current_roi:.0f}%)")
                    tp_note = " (POST-TP tightened)" if cumulative_tp_pct > 0 else ""
                    logger.warning(f"📉 [MODE_B] {token_name}: DRAWDOWN EXIT{tp_note} - {drawdown_from_peak:.0f}% from {state.local_high_roi:.0f}% peak")
                    
                    try:
                        from decision_logger import DecisionLogger
                        DecisionLogger.exit_force(
                            token_id=token_name,
                            roi=current_roi,
                            token_age_minutes=0,
                            details={"mode": "MODE_B_DRAWDOWN", "peak_roi": state.local_high_roi, "drawdown_pct": drawdown_from_peak, "post_tp": cumulative_tp_pct > 0}
                        )
                    except ImportError:
                        pass
                    
                    return LayerDecision(
                        layer=ExitLayer.LAYER3_DEFENSIVE,
                        action=ExitAction.FULL_EXIT,
                        triggered=True,
                        signals_fired=signals,
                        reason=f"MODE_B DRAWDOWN{tp_note}: -{drawdown_from_peak:.0f}% from {state.local_high_roi:.0f}% peak → FULL EXIT",
                        bypass_hold=True
                    )
        
        # =========================================================================
        # CHECK 4: SOFT THRESHOLD - COOLDOWN MODE (legacy, but with volatility awareness)
        # =========================================================================
        soft_threshold = self.hybrid_stop_config['mode_b_soft_threshold']  # -15%
        
        if current_roi <= soft_threshold:
            # Check if already in cooldown
            if token_address in self.cooldown_states:
                action, reason = self._manage_cooldown(token_address, token_name, current_roi)
                
                if action == ExitAction.FULL_EXIT:
                    # Check volatility reset before exiting
                    if not state.volatility_reset_used and state.dip_recovery_count > 0:
                        state.volatility_reset_used = True
                        del self.cooldown_states[token_address]  # Clear cooldown
                        logger.info(f"🔄 [MODE_B] {token_name}: Volatility reset used at cooldown exit - continuing monitoring")
                        return None
                    
                    return LayerDecision(
                        layer=ExitLayer.LAYER3_DEFENSIVE,
                        action=ExitAction.FULL_EXIT,
                        triggered=True,
                        signals_fired=[f"MODE_B: Cooldown exit (volatility reset exhausted)", reason],
                        reason=f"COOLDOWN EXIT: {reason}",
                        bypass_hold=True
                    )
                
                elif action == ExitAction.COOLDOWN:
                    return LayerDecision(
                        layer=ExitLayer.LAYER3_DEFENSIVE,
                        action=ExitAction.COOLDOWN,
                        triggered=True,
                        signals_fired=[f"MODE_B: {reason}"],
                        reason=reason,
                        bypass_hold=False
                    )
                else:
                    # Recovered - count as dip recovery
                    state.dip_recovery_count += 1
                    logger.info(f"🟢 [MODE_B] {token_name}: {reason} (dip recovery #{state.dip_recovery_count})")
                    return None
            
            # Not in cooldown yet - enter with awareness
            action, reason = self._manage_cooldown(token_address, token_name, current_roi)
            logger.warning(f"🟡 [MODE_B] {token_name}: ROI {current_roi:.1f}% hit soft threshold - {reason}")
            
            return LayerDecision(
                layer=ExitLayer.LAYER3_DEFENSIVE,
                action=ExitAction.COOLDOWN,
                triggered=True,
                signals_fired=[
                    f"MODE_B: Volatile token entering cooldown",
                    f"ROI {current_roi:.1f}% <= soft threshold {soft_threshold}%",
                    f"Volatility reset available: {'YES' if not state.volatility_reset_used else 'NO (used)'}"
                ],
                reason=reason,
                bypass_hold=False
            )
        
        # No exit triggered - log status periodically
        if hasattr(self, '_mode_b_log_counter'):
            self._mode_b_log_counter[token_address] = self._mode_b_log_counter.get(token_address, 0) + 1
            if self._mode_b_log_counter[token_address] % 10 == 0:
                logger.debug(f"🟡 [MODE_B] {token_name}: ROI={current_roi:.1f}% peak={state.local_high_roi:.1f}% HL_breaks={state.hl_break_count} Reset={'used' if state.volatility_reset_used else 'avail'}")
        else:
            self._mode_b_log_counter = {token_address: 1}
        
        return None
    
    def _check_chart_anchored_tp(
        self,
        token_address: str,
        token_name: str,
        current_price: float,
        current_roi: float,
        peak_roi: float,
        tracking_state,
    ):
        """
        🆕 Apr 17, 2026: Chart-anchored TP execution (Phase 1, gated).

        Logic (per Part 8 §3):
          - TP1: when price >= tp1_price → 50% sell (70% if tp1_merged); set tp1_fired
          - TP2: when tp1_fired AND price >= tp2_price → 30% sell; set tp2_fired
          - Failsafe: if use_failsafe (no zones) → ROI-based TPs (+35% / +70%)
          - Hard trail floor after TP1: if drawdown_from_peak > 12% → exit remainder
          - Returns LayerDecision or None.
        """
        try:
            zones = getattr(tracking_state, 'tp_zones', None) or {}
            use_failsafe = bool(zones.get('use_failsafe'))
            tp1_fired = bool(getattr(tracking_state, 'tp1_fired', False))
            tp2_fired = bool(getattr(tracking_state, 'tp2_fired', False))

            # Hard trail floor after TP1 fires (locks profits)
            if tp1_fired and not tp2_fired:
                drawdown_from_peak = peak_roi - current_roi if peak_roi > current_roi else 0
                if drawdown_from_peak >= 12.0:
                    return LayerDecision(
                        layer=ExitLayer.LAYER0_AUTOPILOT,
                        action=ExitAction.SELL_FULL,
                        triggered=True,
                        signals_fired=[
                            f"CHART_TP_TRAIL_FLOOR: peak={peak_roi:.1f}% roi={current_roi:.1f}% dd={drawdown_from_peak:.1f}%"
                        ],
                        reason=f"CHART-ANCHORED TRAIL FLOOR: -12% drawdown from peak after TP1",
                        bypass_hold=True,
                        exit_percent=100.0,
                    )

            # Failsafe path: pure ROI ladder
            if use_failsafe:
                fs_tp1 = float(zones.get('failsafe_tp1_roi', 35.0))
                fs_tp2 = float(zones.get('failsafe_tp2_roi', 70.0))
                if not tp1_fired and current_roi >= fs_tp1:
                    tracking_state.tp1_fired = True
                    tracking_state.tp1_fire_roi = current_roi
                    tracking_state.tp1_fire_time = time.time()
                    return LayerDecision(
                        layer=ExitLayer.LAYER0_AUTOPILOT,
                        action=ExitAction.TP_DYNAMIC,
                        triggered=True,
                        signals_fired=[f"CHART_TP_FAILSAFE_TP1: roi={current_roi:.1f}% >= {fs_tp1:.1f}%"],
                        reason=f"CHART FAILSAFE TP1: +{current_roi:.1f}% → 50% exit",
                        bypass_hold=True,
                        exit_percent=50.0,
                    )
                if tp1_fired and not tp2_fired and current_roi >= fs_tp2:
                    tracking_state.tp2_fired = True
                    tracking_state.tp2_fire_time = time.time()
                    return LayerDecision(
                        layer=ExitLayer.LAYER0_AUTOPILOT,
                        action=ExitAction.TP_DYNAMIC,
                        triggered=True,
                        signals_fired=[f"CHART_TP_FAILSAFE_TP2: roi={current_roi:.1f}% >= {fs_tp2:.1f}%"],
                        reason=f"CHART FAILSAFE TP2: +{current_roi:.1f}% → 30% exit",
                        bypass_hold=True,
                        exit_percent=30.0,
                    )
                return None

            # Structure-anchored path
            tp1_price = zones.get('tp1_price')
            tp2_price = zones.get('tp2_price')
            tp1_merged = bool(zones.get('tp1_merged'))

            if not tp1_fired and tp1_price and current_price >= float(tp1_price):
                tracking_state.tp1_fired = True
                tracking_state.tp1_fire_roi = current_roi
                tracking_state.tp1_fire_time = time.time()
                exit_pct = 70.0 if tp1_merged else 50.0
                return LayerDecision(
                    layer=ExitLayer.LAYER0_AUTOPILOT,
                    action=ExitAction.TP_DYNAMIC,
                    triggered=True,
                    signals_fired=[
                        f"CHART_TP1: price={current_price:.8f} >= tp1={float(tp1_price):.8f} merged={tp1_merged}"
                    ],
                    reason=f"CHART TP1 hit (+{current_roi:.1f}%) → {exit_pct:.0f}% exit",
                    bypass_hold=True,
                    exit_percent=exit_pct,
                )

            if tp1_fired and not tp2_fired and tp2_price and current_price >= float(tp2_price):
                tracking_state.tp2_fired = True
                tracking_state.tp2_fire_time = time.time()
                return LayerDecision(
                    layer=ExitLayer.LAYER0_AUTOPILOT,
                    action=ExitAction.TP_DYNAMIC,
                    triggered=True,
                    signals_fired=[
                        f"CHART_TP2: price={current_price:.8f} >= tp2={float(tp2_price):.8f}"
                    ],
                    reason=f"CHART TP2 hit (+{current_roi:.1f}%) → 30% exit",
                    bypass_hold=True,
                    exit_percent=30.0,
                )
            return None
        except Exception as e:
            logger.warning(f"_check_chart_anchored_tp failed for {token_name}: {e}")
            return None

    def _check_stagnation_exit(
        self,
        token_address: str,
        token_name: str,
        current_roi: float,
        peak_roi: float,
        tracking_state: Any,
    ) -> Optional[LayerDecision]:
        if token_address in self._stagnation_fired:
            return None

        age_minutes = self._get_token_age_minutes(tracking_state)
        if age_minutes < 30:
            return None

        effective_peak = peak_roi
        ts_peak = getattr(tracking_state, 'peak_roi_pct', None) if tracking_state else None
        if ts_peak is not None and ts_peak > effective_peak:
            effective_peak = ts_peak

        if effective_peak < 3.0 and current_roi < -3.0:
            self._stagnation_fired.add(token_address)
            logger.warning(
                f"🧊 [{token_name}] STAGNATION EXIT: peak_roi={effective_peak:.1f}%<+3%, "
                f"roi={current_roi:.1f}%<-3%, age={age_minutes:.0f}min>30 → FULL EXIT"
            )
            return LayerDecision(
                layer=ExitLayer.LAYER3_DEFENSIVE,
                action=ExitAction.FULL_EXIT,
                triggered=True,
                signals_fired=[
                    f"STAGNATION: peak={effective_peak:.1f}%, roi={current_roi:.1f}%, age={age_minutes:.0f}min"
                ],
                reason=(
                    f"STAGNATION EXIT: Token never gained traction (peak {effective_peak:.1f}%, "
                    f"now {current_roi:.1f}%, {age_minutes:.0f}min) → FULL EXIT"
                ),
                bypass_hold=True,
            )
        return None

    def _check_breakout_failure_exit(
        self,
        token_address: str,
        token_name: str,
        current_price: float,
        tracking_state: Any,
    ) -> Optional[LayerDecision]:
        if token_address in self._breakout_failure_fired:
            return None

        tp_mode = getattr(tracking_state, 'ai_tp_mode', None) if tracking_state else None
        if tp_mode != 'RUNNER':
            return None

        age_minutes = self._get_token_age_minutes(tracking_state)
        if age_minutes > 20:
            return None

        resistance = getattr(tracking_state, 'breakout_entry_resistance', None) if tracking_state else None
        if not resistance or resistance <= 0:
            return None

        if current_price < resistance:
            self._breakout_failure_fired.add(token_address)
            logger.warning(
                f"💥 [{token_name}] BREAKOUT FAILURE: RUNNER price {current_price:.8f} "
                f"< entry resistance {resistance:.8f} within {age_minutes:.0f}min → FULL EXIT"
            )
            return LayerDecision(
                layer=ExitLayer.LAYER3_DEFENSIVE,
                action=ExitAction.FULL_EXIT,
                triggered=True,
                signals_fired=[
                    f"BREAKOUT_FAILURE: price<resistance({resistance:.8f}) at {age_minutes:.0f}min"
                ],
                reason=(
                    f"BREAKOUT FAILURE: RUNNER price dropped below entry resistance "
                    f"({current_price:.8f} < {resistance:.8f}) within {age_minutes:.0f}min → FULL EXIT"
                ),
                bypass_hold=True,
            )
        return None

    def _check_time_pressure(
        self,
        token_address: str,
        token_name: str,
        current_roi: float,
        tracking_state: Any,
    ) -> Optional[LayerDecision]:
        tp_mode = getattr(tracking_state, 'ai_tp_mode', None) if tracking_state else None
        age_minutes = self._get_token_age_minutes(tracking_state)

        if (token_address not in self._time_pressure_partial_fired
                and tp_mode == 'SWING' and age_minutes >= 90 and current_roi > 0):
            self._time_pressure_partial_fired.add(token_address)
            logger.warning(
                f"⏰ [{token_name}] TIME PRESSURE PARTIAL: SWING at {age_minutes:.0f}min, "
                f"roi={current_roi:.1f}% → 50% exit"
            )
            return LayerDecision(
                layer=ExitLayer.LAYER3_DEFENSIVE,
                action=ExitAction.TP_DYNAMIC,
                triggered=True,
                signals_fired=[
                    f"TIME_PRESSURE_90MIN: SWING age={age_minutes:.0f}min, roi={current_roi:.1f}%"
                ],
                reason=(
                    f"TIME PRESSURE: SWING position open {age_minutes:.0f}min (>90min) "
                    f"with roi={current_roi:.1f}% → 50% partial exit"
                ),
                bypass_hold=True,
                exit_percent=50.0,
            )

        if (token_address not in self._time_pressure_full_fired
                and age_minutes >= 180):
            self._time_pressure_full_fired.add(token_address)
            logger.warning(
                f"⏰ [{token_name}] TIME PRESSURE FULL: {tp_mode or 'N/A'} at {age_minutes:.0f}min, "
                f"roi={current_roi:.1f}% → FULL EXIT"
            )
            return LayerDecision(
                layer=ExitLayer.LAYER3_DEFENSIVE,
                action=ExitAction.FULL_EXIT,
                triggered=True,
                signals_fired=[
                    f"TIME_PRESSURE_3H: {tp_mode or 'N/A'} age={age_minutes:.0f}min"
                ],
                reason=(
                    f"TIME PRESSURE: Position open {age_minutes:.0f}min (>3h) "
                    f"with roi={current_roi:.1f}% → FULL EXIT (all modes)"
                ),
                bypass_hold=True,
            )

        return None

    def _check_runner_dynamic_stop(
        self,
        token_address: str,
        token_name: str,
        current_roi: float,
        peak_roi: float,
        tracking_state: Any,
    ) -> Optional[LayerDecision]:
        tp_mode = getattr(tracking_state, 'ai_tp_mode', None) if tracking_state else None
        if tp_mode != 'RUNNER':
            return None

        tp_fires = getattr(tracking_state, 'tp_fires_count', 0) if tracking_state else 0

        if tp_fires >= 2:
            trail_pct = 10.0
            drawdown = peak_roi - current_roi
            if drawdown >= trail_pct and peak_roi > 0:
                logger.warning(
                    f"📉 [{token_name}] RUNNER TRAIL STOP: peak={peak_roi:.1f}%, "
                    f"roi={current_roi:.1f}%, drawdown={drawdown:.1f}% >= {trail_pct}% → FULL EXIT"
                )
                return LayerDecision(
                    layer=ExitLayer.LAYER3_DEFENSIVE,
                    action=ExitAction.FULL_EXIT,
                    triggered=True,
                    signals_fired=[
                        f"RUNNER_TRAIL: peak={peak_roi:.1f}%, drawdown={drawdown:.1f}%>={trail_pct}%"
                    ],
                    reason=(
                        f"RUNNER TRAILING STOP: Drawdown {drawdown:.1f}% from peak "
                        f"{peak_roi:.1f}% exceeds {trail_pct}% trail → FULL EXIT"
                    ),
                    bypass_hold=True,
                )
        elif tp_fires >= 1:
            runner_be = getattr(tracking_state, 'runner_breakeven_active', False) if tracking_state else False
            if not runner_be and hasattr(tracking_state, 'runner_breakeven_active'):
                tracking_state.runner_breakeven_active = True
                logger.info(f"🔒 [{token_name}] RUNNER BREAKEVEN: TP1 taken → stop moved to breakeven")

            if runner_be and current_roi <= 0:
                logger.warning(
                    f"🔒 [{token_name}] RUNNER BREAKEVEN HIT: roi={current_roi:.1f}% <= 0% → FULL EXIT"
                )
                return LayerDecision(
                    layer=ExitLayer.LAYER3_DEFENSIVE,
                    action=ExitAction.FULL_EXIT,
                    triggered=True,
                    signals_fired=[
                        f"RUNNER_BREAKEVEN: roi={current_roi:.1f}%<=0% after TP1"
                    ],
                    reason=(
                        f"RUNNER BREAKEVEN STOP: ROI {current_roi:.1f}% hit breakeven "
                        f"(0%) after TP1 → FULL EXIT"
                    ),
                    bypass_hold=True,
                )
        return None

    def _get_token_age_minutes(self, tracking_state: Any) -> float:
        """Helper to get token age in minutes from tracking state"""
        monitoring_start = None
        if hasattr(tracking_state, 'monitoring_start_time'):
            monitoring_start = tracking_state.monitoring_start_time
        elif isinstance(tracking_state, dict):
            monitoring_start = tracking_state.get('monitoring_start_time')
        
        if monitoring_start:
            try:
                if isinstance(monitoring_start, (int, float)):
                    return (time.time() - monitoring_start) / 60
                else:
                    return (time.time() - monitoring_start.timestamp()) / 60
            except Exception:
                pass
        return 0
    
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

        # 🔥 Mar 2026 (Task #8): Capture breakout level AT ENTRY TIME (first evaluate() call).
        # We store nearest_support the very first time evaluate() is called for this token.
        # This ensures the breakout_level is the support price at entry, not at the moment
        # the support-break event is later detected (which could be a different support level).
        if token_address and token_address not in self.breakout_retest_states:
            _entry_ctx = (chart_analysis or {}).get('entry_context', None)
            if not _entry_ctx and hasattr(tracking_state, 'entry_context'):
                _entry_ctx = getattr(tracking_state, 'entry_context', None)
            if _entry_ctx == 'BREAKOUT_ENTRY':
                _entry_sup = (chart_analysis or {}).get('nearest_support', 0) or 0
                if _entry_sup > 0:
                    self.breakout_retest_states[token_address] = BreakoutRetestGraceState(
                        breakout_level=float(_entry_sup),
                        initialized=True,
                    )
                    logger.debug(
                        f"📐 [{token_name}] BREAKOUT_RETEST_GRACE: Entry breakout level "
                        f"captured at {_entry_sup:.8f} (from first evaluate() call)"
                    )

        # ============================================================================
        # 🔥 HYBRID STOP-LOSS SYSTEM (Jan 9, 2026) - Replaces old failsafe
        # 
        # MODE_A (HARD): Weak tokens → -15% hard stop
        # MODE_B (SOFT): Healthy tokens → cooldown at -15%, exit at -22%  
        # MODE_C (TRAILING): After TP1 → breakeven, after TP2 → -10% trailing
        #
        # This fires BEFORE other layer checks for ROI in danger zone.
        # ============================================================================
        
        # Classify the token's stop mode
        stop_mode, mode_reasons = self._classify_stop_mode(
            token_address, token_name, chart_analysis, technical_context, tracking_state
        )
        self.token_stop_modes[token_address] = stop_mode
        
        # =========================================================================
        # 🔥 Feb 5, 2026: RUNNER TIER UPDATE (Expert-approved FIX 2, 8, 9)
        # Update runner tier based on max ROI, handle tier decay, check deep pullbacks
        # =========================================================================
        runner_state = self._update_runner_tier(
            token_address, token_name, current_roi, current_price, chart_analysis
        )
        
        # Extract market phase for regime guard and phase-aware exits
        market_phase = chart_analysis.get('market_phase', 'UNKNOWN')
        if not market_phase or market_phase == '':
            market_phase = 'UNKNOWN'
        
        # =========================================================================
        # Feb 9, 2026: RETEST STATE DETECTION
        # When price is retesting trendline/support with declining volume and
        # no lower-low, block ALL exits and TPs. Just observe.
        # =========================================================================
        retest_state = self._detect_retest_state(
            token_address, token_name, current_price, chart_analysis
        )
        
        if retest_state.is_retesting:
            logger.info(f"📐 [{token_name}] IN RETEST: Blocking all exits/TPs (target: {retest_state.retest_target}, candle {retest_state.candles_in_retest}/{retest_state.max_retest_candles})")
            
            hold_decision = LayerDecision(
                layer=ExitLayer.HOLD_AUTHORITY,
                action=ExitAction.HOLD,
                triggered=False,
                signals_fired=[f"RETEST_IMMUNITY: Pullback to {retest_state.retest_target} with declining volume, no lower-low"],
                reason=f"RETEST STATE: Price retesting {retest_state.retest_target} - all exits/TPs blocked",
                bypass_hold=False
            )
            layer_decisions.append(hold_decision)
            
            stop_mode_str = None
            if token_address:
                sm = self.token_stop_modes.get(token_address)
                if sm:
                    stop_mode_str = sm.value
            
            return LayeredExitResult(
                action=ExitAction.HOLD,
                percent_to_exit=0,
                layer_triggered=ExitLayer.HOLD_AUTHORITY,
                reason=f"RETEST IMMUNITY: Pulling back to {retest_state.retest_target} (vol declining, no lower-low) - observing",
                signals=[f"RETEST_IMMUNITY"],
                hold_blocked=False,
                hold_block_reasons=[],
                layer_decisions=layer_decisions,
                stop_mode=stop_mode_str
            )
        
        # =========================================================================
        # Feb 9, 2026: DISTANCE-TO-SUPPORT EXIT TOLERANCE
        # When entry is far from support (40%+), allow larger pullbacks before exit
        # This prevents panic sells when normal retests happen after high entries
        # =========================================================================
        support_level = chart_analysis.get('nearest_support', 0) or chart_analysis.get('support_level', 0) or 0
        dist_to_support_pct = 0.0
        if support_level > 0 and entry_price > 0:
            dist_to_support_pct = ((entry_price - support_level) / support_level) * 100 if support_level > 0 else 0
        
        if dist_to_support_pct > 40 and current_roi > -35:
            expected_pullback = min(dist_to_support_pct * 0.6, 35.0)
            if current_roi < 0 and abs(current_roi) < expected_pullback:
                bullish_tl_active_dist, _ = self._check_bullish_trendline_active(chart_analysis)
                if bullish_tl_active_dist:
                    logger.info(f"📏 [{token_name}] DISTANCE TOLERANCE: Entry {dist_to_support_pct:.0f}% above support, pullback {current_roi:.1f}% within expected range ({expected_pullback:.0f}%), trendline intact → HOLD")
        
        # =========================================================================
        # Feb 19, 2026: REGIME GUARD - TOP-LEVEL EXIT AUTHORITY
        # Before ANY exit fires, the regime guard checks if the market phase
        # allows it. During EXPANSION, exits are blocked unless 3 conditions met.
        # This is stored and used by _create_result to enforce regime rules.
        # =========================================================================
        regime_permission = None
        if REGIME_GUARD_AVAILABLE and regime_guard_instance:
            is_rug = chart_analysis.get('rug_detected', False) or chart_analysis.get('honeypot', False)
            regime_permission = regime_guard_instance.evaluate(
                token_address=token_address,
                token_name=token_name,
                market_phase=market_phase,
                current_roi=current_roi,
                current_price=current_price,
                entry_price=entry_price,
                chart_analysis=chart_analysis,
                is_rug_detected=is_rug,
                is_honeypot=chart_analysis.get('honeypot', False)
            )
        
        # Store regime permission for use in _create_result
        if not hasattr(self, '_current_regime_permissions'):
            self._current_regime_permissions = {}
        self._current_regime_permissions[token_address] = regime_permission

        # =========================================================================
        # 🔥 POST-ENTRY P&D RECLASSIFICATION (Jan 17, 2026) - Expert recommendation
        # Catch klodchain-style second-cycle P&D tokens in first 20-30 min
        # =========================================================================
        pd_result = self._check_post_entry_pd_reclassification(
            token_address, token_name, current_roi, chart_analysis, 
            technical_context, tracking_state
        )
        if pd_result is not None:
            layer_decisions.append(pd_result)
            return self._create_result(pd_result, layer_decisions, token_address, current_roi, chart_analysis)
        
        # Check hybrid stop system if we're in danger zone
        hybrid_result = self._check_hybrid_stop(
            token_name, token_address, current_roi, peak_roi, entry_price,
            stop_mode, mode_reasons, tracking_state, chart_analysis
        )
        if hybrid_result is not None:
            layer_decisions.append(hybrid_result)
            # If action is COOLDOWN, we don't exit - continue monitoring
            if hybrid_result.action != ExitAction.COOLDOWN:
                return self._create_result(hybrid_result, layer_decisions, token_address, current_roi, chart_analysis)
        # ============================================================================

        stagnation = self._check_stagnation_exit(
            token_address, token_name, current_roi, peak_roi, tracking_state
        )
        if stagnation is not None:
            layer_decisions.append(stagnation)
            return self._create_result(stagnation, layer_decisions, token_address, current_roi, chart_analysis)

        breakout_fail = self._check_breakout_failure_exit(
            token_address, token_name, current_price, tracking_state
        )
        if breakout_fail is not None:
            layer_decisions.append(breakout_fail)
            return self._create_result(breakout_fail, layer_decisions, token_address, current_roi, chart_analysis)

        runner_stop = self._check_runner_dynamic_stop(
            token_address, token_name, current_roi, peak_roi, tracking_state
        )
        if runner_stop is not None:
            layer_decisions.append(runner_stop)
            return self._create_result(runner_stop, layer_decisions, token_address, current_roi, chart_analysis)

        time_pressure = self._check_time_pressure(
            token_address, token_name, current_roi, tracking_state
        )
        if time_pressure is not None:
            layer_decisions.append(time_pressure)
            return self._create_result(time_pressure, layer_decisions, token_address, current_roi, chart_analysis)

        cumulative_tp_pct = self._get_cumulative_tp_pct(token_address)
        drawdown_from_peak = peak_roi - current_roi if peak_roi > current_roi else 0

        # ─────────────────────────────────────────────────────────────────────────
        # 🔥 Mar 2026 (Task #8): UNIVERSAL +20% PARTIAL TP
        # Fires a 30% exit for tokens WITHOUT an AI-assigned TP mode.
        # 🔥 Apr 14, 2026: SKIPPED when ai_tp_mode is set (SCALP/SWING/RUNNER)
        # so the mode-specific TP ladder in _evaluate_layer0_autopilot actually
        # controls execution. Without this gate, Universal TP fires at +20%
        # before SWING TP1 at +20% ever runs, making mode TPs dead code.
        # Guard: self.universal_tp20_fired set — fires ONCE per position.
        # ─────────────────────────────────────────────────────────────────────────
        # 🆕 Apr 17, 2026: CHART-ANCHORED TP (Phase 1, gated)
        # Owns TP execution when state.tp_zones is set. Suppresses Universal TP20
        # and the mode TP ladder paths below.
        _ch_tp_enabled = os.environ.get('USE_CHART_ANCHORED_TP', 'false').lower() == 'true'
        _ch_tp_zones = getattr(tracking_state, 'tp_zones', None) if tracking_state else None
        _has_chart_tp = _ch_tp_enabled and _ch_tp_zones and isinstance(_ch_tp_zones, dict)

        if _has_chart_tp:
            ch_decision = self._check_chart_anchored_tp(
                token_address, token_name, current_price, current_roi,
                peak_roi, tracking_state
            )
            if ch_decision is not None:
                layer_decisions.append(ch_decision)
                if ch_decision.triggered:
                    return self._create_result(
                        ch_decision, layer_decisions, token_address, current_roi, chart_analysis
                    )

        _has_ai_tp_mode = getattr(tracking_state, 'ai_tp_mode', None) if tracking_state else None
        # Suppress Universal TP20 entirely when chart-anchored TP owns execution
        if _has_chart_tp:
            _has_ai_tp_mode = _has_ai_tp_mode or 'CHART_ANCHORED'
        if (current_roi >= 20.0
                and token_address
                and token_address not in self.universal_tp20_fired
                and not _has_ai_tp_mode):
            self.universal_tp20_fired.add(token_address)
            logger.info(
                f"🎯 [AUTOPILOT/UNIVERSAL] {token_name}: Universal +20% partial TP fired "
                f"(ROI +{current_roi:.1f}%) → selling 30% of position (floor TP, all modes)"
            )
            universal_tp_decision = LayerDecision(
                layer=ExitLayer.LAYER0_AUTOPILOT,
                action=ExitAction.TP_DYNAMIC,
                triggered=True,
                signals_fired=[f"UNIVERSAL_TP20: ROI +{current_roi:.1f}% → 30% exit (floor TP, all modes)"],
                reason=f"UNIVERSAL +20% PARTIAL TP: ROI +{current_roi:.1f}% → selling 30% (floor before mode TP ladder)",
                bypass_hold=True,
                exit_percent=30.0,
            )
            layer_decisions.append(universal_tp_decision)
            _univ_result = self._create_result(universal_tp_decision, layer_decisions, token_address, current_roi, chart_analysis)
            # Fix 3: If regime guard converted this TP to HOLD, roll back the fired flag
            # so the universal TP can retry on the next evaluate() tick (when conditions allow).
            if _univ_result.action == ExitAction.HOLD:
                self.universal_tp20_fired.discard(token_address)
                logger.info(
                    f"🛡️ [{token_name}] UNIVERSAL_TP20: Regime guard blocked TP → "
                    f"flag rolled back (will retry next tick)"
                )
            return _univ_result

        # =========================================================================
        # 🔥 MODE_C STRUCTURAL EXIT SYSTEM (Jan 17, 2026) - Expert-approved
        # Replace fixed TPs with structure-based exits for runner tokens
        # Expert rule: "Winners should be exited by weakness, not by percentages"
        # =========================================================================
        is_mode_c_runner = stop_mode == StopMode.MODE_C_TRAILING
        
        if is_mode_c_runner:
            # MODE_C: Use new structural exit system instead of fixed percentage TPs
            # This evaluates: safety skim, HL breaks, volume collapse, drawdown, disaster stop
            layer0 = self._evaluate_mode_c_structural_exit(
                token_address, token_name, current_roi, current_price,
                chart_analysis, technical_context, tracking_state
            )
            
            # Log MODE C phase for telemetry
            state = self.mode_c_states.get(token_address)
            if state:
                phase_str = "C1_EXPANSION" if state.phase == ModeCPhase.C1_EXPANSION else "C2_DISTRIBUTION"
                logger.info(f"   🚀 [{token_name}] MODE_C {phase_str}: ROI={current_roi:.1f}%, Peak={state.local_high_roi:.1f}%, HL_breaks={state.hl_break_count}")
        else:
            # Non-MODE_C tokens (MODE_A/MODE_B): standard autopilot TP schedule
            # 🔥 Jan 23, 2026: Pass stop_mode for MODE-aware TP thresholds
            _tp_mode = getattr(tracking_state, 'ai_tp_mode', None) if tracking_state else None
            layer0 = self._evaluate_layer0_autopilot(
                token_name, current_roi, max_roi, cumulative_tp_pct, stop_mode,
                chart_analysis=chart_analysis,
                token_address=token_address,
                entry_price=entry_price,
                state=tracking_state,
                tp_mode=_tp_mode
            )
        
        layer_decisions.append(layer0)
        self._log_layer_decision(token_name, layer0)
        
        if layer0.triggered:
            return self._create_result(layer0, layer_decisions, token_address, current_roi, chart_analysis)
        
        layer1 = self._evaluate_layer1_anticipatory(
            token_name, current_roi, peak_roi, drawdown_from_peak,
            chart_analysis, technical_context, tracking_state
        )
        layer_decisions.append(layer1)
        self._log_layer_decision(token_name, layer1)
        
        if layer1.triggered:
            return self._create_result(layer1, layer_decisions, token_address, current_roi, chart_analysis)
        
        momentum_decay = self._evaluate_momentum_decay_exit(
            token_name, token_address, current_roi, peak_roi,
            chart_analysis, technical_context, tracking_state
        )
        if momentum_decay is not None:
            layer_decisions.append(momentum_decay)
            self._log_layer_decision(token_name, momentum_decay)
            if momentum_decay.triggered:
                return self._create_result(momentum_decay, layer_decisions, token_address, current_roi, chart_analysis)

        layer2 = self._evaluate_layer2_contextual(
            token_name, current_roi, peak_roi, drawdown_from_peak,
            chart_analysis, technical_context, tracking_state
        )
        layer_decisions.append(layer2)
        self._log_layer_decision(token_name, layer2)
        
        if layer2.triggered:
            return self._create_result(layer2, layer_decisions, token_address, current_roi, chart_analysis)
        
        layer3 = self._evaluate_layer3_defensive(
            token_name, current_roi, max_roi, current_price, entry_price,
            chart_analysis, tracking_state
        )
        layer_decisions.append(layer3)
        self._log_layer_decision(token_name, layer3)
        
        if layer3.triggered:
            return self._create_result(layer3, layer_decisions, token_address, current_roi, chart_analysis)
        
        hold_decision, hold_blocked, hold_block_reasons = self._check_hold_authority(
            token_name, current_roi, peak_roi, drawdown_from_peak,
            chart_analysis, technical_context
        )
        layer_decisions.append(hold_decision)
        self._log_layer_decision(token_name, hold_decision)
        
        # 🔥 Jan 17, 2026: Get stop_mode for trade outcome aggregation
        stop_mode_str = stop_mode.value if stop_mode else None
        
        return LayeredExitResult(
            action=ExitAction.HOLD,
            percent_to_exit=0,
            layer_triggered=ExitLayer.HOLD_AUTHORITY,
            reason=hold_decision.reason,
            signals=[],
            hold_blocked=hold_blocked,
            hold_block_reasons=hold_block_reasons,
            layer_decisions=layer_decisions,
            stop_mode=stop_mode_str
        )
    
    def _compute_momentum_score(
        self,
        chart_analysis: Dict[str, Any],
        current_roi: float,
        state=None
    ) -> Dict[str, Any]:
        """
        T001 (Mar 2026): MOMENTUM SCORE — drives dynamic TP allocation.

        Returns dict: {'score': int 0–100, 'reasoning': str, 'factors': dict}

        High score (≥75) = strong momentum → take less, hold the runner.
        Low score (<15)  = fading momentum → take more, protect capital.

        Five factors (max 80 raw points, normalised to 0–100):
          1. Macro trend (5m candles, 30-candle slope)  : +30 / 0 / -20
          2. Volume trend (last 5 vs prior 5)           : +20 / 0 / -15
          3. Candle structure (last closed candle)       : +15 / +10 / 0 / -15
          4. TL status                                   : +15 / +5 / -5
          5. Price velocity (3-candle close slope)       : +20 / +8 / -10
        """
        score = 0
        factors = {}
        reasons = []

        try:
            candles = chart_analysis.get('candles', []) if chart_analysis else []
            candles = [c for c in candles if isinstance(c, dict)] if isinstance(candles, list) else []

            # Factor 1: Macro trend — 30-candle slope of closes
            macro_pts = 0
            if len(candles) >= 6:
                closes = [c.get('close', 0) for c in candles[-30:] if c.get('close', 0) > 0]
                if len(closes) >= 4:
                    mid = len(closes) // 2
                    avg_first = sum(closes[:mid]) / mid
                    avg_last = sum(closes[mid:]) / (len(closes) - mid)
                    if avg_first > 0:
                        trend_pct = (avg_last - avg_first) / avg_first * 100
                        if trend_pct > 3:
                            macro_pts = 30
                            reasons.append("macro↑")
                        elif trend_pct > -1:
                            macro_pts = 0
                            reasons.append("macro~")
                        else:
                            macro_pts = -20
                            reasons.append("macro↓")
            factors['macro'] = macro_pts
            score += macro_pts

            # Factor 2: Volume trend — last 5 vs prior 5 candles
            vol_pts = 0
            if len(candles) >= 10:
                vols = [c.get('volume', 0) for c in candles[-10:] if c.get('volume', 0) > 0]
                if len(vols) >= 8:
                    avg_recent = sum(vols[-5:]) / 5
                    avg_prior = sum(vols[:5]) / 5
                    if avg_prior > 0:
                        vol_ratio = avg_recent / avg_prior
                        if vol_ratio > 1.10:
                            vol_pts = 20
                            reasons.append("vol↑")
                        elif vol_ratio >= 0.90:
                            vol_pts = 0
                            reasons.append("vol~")
                        else:
                            vol_pts = -15
                            reasons.append("vol↓")
            factors['volume'] = vol_pts
            score += vol_pts

            # Factor 3: Candle structure — last closed candle
            candle_pts = 0
            if len(candles) >= 2:
                prev = candles[-2]
                last = candles[-1]
                o, h, l, c_ = (last.get('open', 0), last.get('high', 0),
                                last.get('low', 0), last.get('close', 0))
                if o > 0 and h > l and h > 0:
                    body = abs(c_ - o)
                    rng = h - l
                    upper_wick = h - max(o, c_)
                    lower_wick = min(o, c_) - l
                    is_green = c_ > o
                    if is_green and rng > 0 and upper_wick < rng * 0.30:
                        candle_pts = 15
                        reasons.append("bull_candle")
                    elif (lower_wick > body * 2 and upper_wick < body * 0.5 and rng > 0):
                        candle_pts = 10
                        reasons.append("hammer")
                    elif (not is_green and body > 0):
                        prev_o, prev_c = prev.get('open', 0), prev.get('close', 0)
                        if prev_c > prev_o and body > abs(prev_c - prev_o):
                            candle_pts = -15
                            reasons.append("bear_engulf")
            factors['candle'] = candle_pts
            score += candle_pts

            # Factor 4: TL status
            tl_pts = -5
            try:
                tl_active, _ = self._check_bullish_trendline_active(chart_analysis, state=state)
                if tl_active:
                    is_retesting = getattr(state, 'is_retesting', False) if state else False
                    if is_retesting:
                        tl_pts = 5
                        reasons.append("tl_retest")
                    else:
                        tl_pts = 15
                        reasons.append("tl_intact")
                else:
                    reasons.append("no_tl")
            except Exception:
                reasons.append("tl_err")
            factors['trendline'] = tl_pts
            score += tl_pts

            # Factor 5: Price velocity — 3-candle close slope
            vel_pts = -10
            if len(candles) >= 3:
                recent_closes = [c.get('close', 0) for c in candles[-3:] if c.get('close', 0) > 0]
                if len(recent_closes) >= 3 and recent_closes[0] > 0:
                    slope_pct = (recent_closes[-1] - recent_closes[0]) / recent_closes[0] * 100
                    if slope_pct > 2.0:
                        vel_pts = 20
                        reasons.append(f"vel+{slope_pct:.1f}%")
                    elif slope_pct > 0.5:
                        vel_pts = 8
                        reasons.append(f"vel+{slope_pct:.1f}%")
                    else:
                        vel_pts = -10
                        reasons.append(f"vel{slope_pct:.1f}%")
            factors['velocity'] = vel_pts
            score += vel_pts

            # Factor 6: Consolidation / Accumulation bonus
            # Healthy consolidation above support looks like "fading momentum" to Factors 2 & 5
            # (volume declining, velocity flat) but is actually accumulation, NOT exhaustion.
            # Conditions: TL intact + tight price range over last 5 candles + volume declining.
            # Adding +20 so the score stays in the 18–28% exit range instead of firing 40%.
            consol_pts = 0
            try:
                tl_active_consol, _ = self._check_bullish_trendline_active(chart_analysis, state=state)
                if tl_active_consol and len(candles) >= 5:
                    recent_5 = candles[-5:]
                    highs_5 = [c.get('high', 0) for c in recent_5 if c.get('high', 0) > 0]
                    lows_5 = [c.get('low', 0) for c in recent_5 if c.get('low', 0) > 0]
                    if highs_5 and lows_5:
                        avg_price = (max(highs_5) + min(lows_5)) / 2
                        price_range_pct = (max(highs_5) - min(lows_5)) / avg_price * 100 if avg_price > 0 else 100
                        # Vol already computed in Factor 2
                        vol_declining = factors.get('volume', 0) < 0
                        tight_range = price_range_pct < 8.0
                        if tight_range and vol_declining:
                            consol_pts = 20
                            reasons.append(f"consolidation_bonus(range={price_range_pct:.1f}%)")
            except Exception:
                pass
            factors['consolidation'] = consol_pts
            score += consol_pts

        except Exception as e:
            logger.debug(f"_compute_momentum_score error: {e}")

        score = max(0, min(100, score + 30))  # shift baseline: raw 0 → score 30
        return {
            'score': score,
            'reasoning': ' | '.join(reasons) if reasons else 'no_data',
            'factors': factors
        }

    def _evaluate_layer0_autopilot(
        self,
        token_name: str,
        current_roi: float,
        max_roi: float,
        cumulative_tp_pct: float,
        stop_mode: StopMode = None,
        chart_analysis: Dict[str, Any] = None,
        token_address: str = None,
        entry_price: float = 0,
        state=None,
        tp_mode: str = None
    ) -> LayerDecision:
        """
        Layer 0: ROI Autopilot - Hard guarantees (non-negotiable)
        
        These are GUARANTEES, not suggestions. They ALWAYS execute.
        
        🔥 Jan 23, 2026: MODE-AWARE TP THRESHOLDS (Expert recommendation)
        Different modes get different TP levels based on token quality:
        
        MODE_A (weak tokens): Exit earlier (25%, 40%, 60%, 100%)
        MODE_B (standard): Standard levels (30%, 50%, 75%, 120%, 180%)
        MODE_C (runners): Let them run (40%, 80%, 150%, 300%, 500%)
        
        This ensures weak tokens get profits locked early while runners breathe.
        
        🔥 FIX (Jan 9, 2026): TP2 SKIPPING BUG
        Previously, if ROI jumped from 30% to 75%, it would skip TP2 because
        the loop found TP1 first. Now we find the HIGHEST applicable threshold
        and work backwards to ensure no TPs are skipped.
        """
        signals = []
        
        # Feb 9, 2026: PULLBACK-AWARE TP LOGIC
        # Block TPs during red candles when bullish trendline is intact
        if chart_analysis:
            candles = chart_analysis.get('candles', [])
            if isinstance(candles, list) and len(candles) >= 2:
                last_candle = candles[-1] if isinstance(candles[-1], dict) else {}
                is_red = last_candle.get('close', 0) < last_candle.get('open', 0)
                
                if is_red:
                    bullish_tl_active, _ = self._check_bullish_trendline_active(chart_analysis)
                    if bullish_tl_active:
                        logger.info(f"🚫 [{token_name}] TP BLOCKED: Red candle + bullish trendline intact = pullback, not exit opportunity")
                        return LayerDecision(
                            layer=ExitLayer.LAYER0_AUTOPILOT,
                            action=ExitAction.NO_ACTION,
                            triggered=False,
                            signals_fired=[f"PULLBACK_TP_BLOCK: Red candle during active bullish trendline"],
                            reason=f"TP blocked: red candle with bullish trendline intact (pullback, not distribution)",
                            bypass_hold=False
                        )
        
        if tp_mode and tp_mode in self._tp_mode_map:
            thresholds = self._tp_mode_map[tp_mode]
            mode_name = f"TP_{tp_mode}"
            logger.debug(f"   [{token_name}] Using AI TP mode: {tp_mode}")
        elif stop_mode == StopMode.MODE_A_HARD:
            thresholds = self.mode_a_thresholds
            mode_name = "MODE_A"
        elif stop_mode == StopMode.MODE_C_TRAILING:
            thresholds = self.mode_c_thresholds
            mode_name = "MODE_C"
        else:
            thresholds = self.mode_b_thresholds
            mode_name = "MODE_B"
        
        # 🆕 FIX 5+6 (Feb 20, 2026): Structure-governed TP with momentum acceleration
        # TPs are now gated by structure: during EXPANSION with intact trendline, TPs are deferred
        # Momentum acceleration: if ROI velocity is >5%/min, defer TP to capture runners
        structure_blocks_tp = False
        momentum_acceleration = False
        if chart_analysis:
            bullish_tl_active, _ = self._check_bullish_trendline_active(chart_analysis)
            market_phase = chart_analysis.get('market_phase', 'UNKNOWN')
            
            candles = chart_analysis.get('candles', [])
            roi_velocity = 0
            if isinstance(candles, list) and len(candles) >= 3:
                recent_closes = [c.get('close', 0) for c in candles[-3:] if isinstance(c, dict) and c.get('close', 0) > 0]
                if len(recent_closes) >= 2 and recent_closes[0] > 0:
                    roi_velocity = ((recent_closes[-1] - recent_closes[0]) / recent_closes[0]) * 100
            
            if market_phase == 'EXPANSION' and bullish_tl_active:
                structure_blocks_tp = True
                logger.info(f"🛡️ [{token_name}] TP DEFERRED: EXPANSION phase with intact bullish trendline")
            
            if roi_velocity > 5.0:
                momentum_acceleration = True
                logger.info(f"🚀 [{token_name}] TP DEFERRED: Momentum acceleration {roi_velocity:.1f}%/3candles")
            
            # 🆕 Feb 20, 2026: VELOCITY COLLAPSE OVERRIDE
            # If upward speed suddenly dies → allow TP even in expansion
            # Prevents holding through peaks where momentum exhausts
            if structure_blocks_tp and isinstance(candles, list) and len(candles) >= 6:
                earlier_closes = [c.get('close', 0) for c in candles[-6:-3] if isinstance(c, dict) and c.get('close', 0) > 0]
                recent_closes_vc = [c.get('close', 0) for c in candles[-3:] if isinstance(c, dict) and c.get('close', 0) > 0]
                if len(earlier_closes) >= 2 and len(recent_closes_vc) >= 2:
                    earlier_velocity = ((earlier_closes[-1] - earlier_closes[0]) / earlier_closes[0]) * 100 if earlier_closes[0] > 0 else 0
                    recent_velocity = ((recent_closes_vc[-1] - recent_closes_vc[0]) / recent_closes_vc[0]) * 100 if recent_closes_vc[0] > 0 else 0
                    
                    if earlier_velocity > 3.0 and recent_velocity < 0.5:
                        structure_blocks_tp = False
                        momentum_acceleration = False
                        logger.warning(f"⚡ [{token_name}] VELOCITY COLLAPSE OVERRIDE: Speed dropped from {earlier_velocity:.1f}%→{recent_velocity:.1f}%/3candles → TPs ALLOWED")
        
        # T007 (Mar 2026): STRUCTURE-AWARE TP1 — take profit just before resistance wall
        # When identified resistance is between +10% and +50% above entry, set TP1 to
        # min(resistance_roi * 0.97, mode_tp1_roi) — takes profit just before the wall
        # only when resistance is CLOSER than the scheduled TP1.
        # If resistance is far (>50%) or not identified → scheduled TP1 wins unchanged.
        # Volume breakout exception: if current 3-candle volume > 3x average, skip resistance TP
        # because strong volume momentum often pushes through resistance cleanly.
        # Expert formula: TP1 = min(resistance * 0.97, fixed_tp) — preserves runners.
        try:
            if entry_price > 0 and chart_analysis:
                _resistance_level_t7 = float(
                    chart_analysis.get('resistance_price', 0)
                    or chart_analysis.get('resistance_level', 0)
                    or 0
                )
                if _resistance_level_t7 > entry_price:
                    _resistance_roi_t7 = (_resistance_level_t7 - entry_price) / entry_price * 100
                    if 10 <= _resistance_roi_t7 <= 50:
                        # Volume breakout exception: skip if strong volume momentum
                        _vol_breakout_t7 = False
                        _ca_t7 = chart_analysis.get('candles', [])
                        if isinstance(_ca_t7, list) and len(_ca_t7) >= 6:
                            _recent_vols_t7 = [c.get('volume', 0) for c in _ca_t7[-3:] if isinstance(c, dict)]
                            _older_vols_t7  = [c.get('volume', 0) for c in _ca_t7[-6:-3] if isinstance(c, dict)]
                            _avg_recent = sum(_recent_vols_t7) / max(1, len(_recent_vols_t7))
                            _avg_older  = sum(_older_vols_t7)  / max(1, len(_older_vols_t7))
                            if _avg_older > 0 and _avg_recent > _avg_older * 3.0:
                                _vol_breakout_t7 = True
                                logger.info(f"🚀 [{token_name}] STRUCTURE_TP1 SKIPPED: Volume breakout ({_avg_recent:.0f} vs {_avg_older:.0f} avg) — resistance may be broken, holding for higher TP")

                        if not _vol_breakout_t7:
                            _structure_tp1_roi = _resistance_roi_t7 * 0.97  # 3% cushion before resistance
                            # Adjust TP1 threshold to be min(structure_tp1, mode_tp1)
                            _mode_tp1_threshold = min(thresholds.keys())  # Lowest threshold = TP1
                            if _structure_tp1_roi < _mode_tp1_threshold:
                                # Resistance is BELOW the scheduled TP1 — advance TP1 to take before wall
                                thresholds = dict(thresholds)  # Copy to avoid mutating class-level dict
                                _old_tp1_config = thresholds.pop(_mode_tp1_threshold)
                                thresholds[_structure_tp1_roi] = _old_tp1_config
                                logger.info(
                                    f"🎯 [{token_name}] STRUCTURE_TP1: Resistance at +{_resistance_roi_t7:.0f}% — "
                                    f"advancing TP1 from +{_mode_tp1_threshold:.0f}% → +{_structure_tp1_roi:.0f}% "
                                    f"(97% of resistance, {_resistance_roi_t7*0.03:.1f}% cushion)"
                                )
                            else:
                                logger.debug(
                                    f"   [{token_name}] STRUCTURE_TP1: resistance +{_resistance_roi_t7:.0f}% "
                                    f"> TP1 +{_mode_tp1_threshold:.0f}% — scheduled TP1 fires first, no change"
                                )
        except Exception as _e_t7:
            logger.debug(f"Structure TP1 error for {token_name}: {_e_t7}")

        # 🔥 FIX: Find the highest ROI threshold we've reached
        applicable_thresholds = []
        for roi_threshold, tp_config in thresholds.items():
            if current_roi >= roi_threshold:
                applicable_thresholds.append((roi_threshold, tp_config))
        
        applicable_thresholds.sort(key=lambda x: x[0])
        
        for roi_threshold, tp_config in applicable_thresholds:
            # T001 (Mar 2026): NEW GUARD — use tp_fires_count, not cumulative_tp_pct
            # This cleanly handles dynamic amounts: once a TP level fires, it never fires again
            # regardless of how much % was actually taken at that level.
            tp_number = tp_config.get('tp_number', 99)
            fires_so_far = getattr(state, 'tp_fires_count', 0)
            if tp_number <= fires_so_far:
                continue  # This TP level already fired — skip

            tp_level = list(thresholds.keys()).index(roi_threshold) + 1
            action = tp_config.get('action', ExitAction.FULL_EXIT)

            # T004 (Mar 2026): Runner Mode — skip TP3 for CONFIRMED_RUNNER tokens
            if tp_level == 3 and token_address:
                _runner_state = self.runner_states.get(token_address)
                if _runner_state and _runner_state.tier in [RunnerTier.CONFIRMED_RUNNER, RunnerTier.MOON_CANDIDATE]:
                    logger.info(f"🏃 [{token_name}] RUNNER MODE: TP3 SKIPPED — tier={_runner_state.tier.value}, ROI +{current_roi:.0f}%")
                    signals.append(f"RUNNER_MODE_TP3_SKIP: tier={_runner_state.tier.value}")
                    continue

            if structure_blocks_tp and current_roi < 150:
                logger.info(f"🛡️ [{token_name}] TP{tp_level} BLOCKED by structure (EXPANSION + TL intact, ROI +{current_roi:.0f}%)")
                signals.append(f"TP_STRUCTURE_BLOCK: EXPANSION + trendline intact")
                continue

            if momentum_acceleration and current_roi < 200:
                logger.info(f"🚀 [{token_name}] TP DEFERRED by momentum acceleration at ROI +{current_roi:.0f}%")
                signals.append(f"TP_MOMENTUM_DEFER: Velocity too high to sell")
                continue

            signals.append(f"[{mode_name}] ROI {current_roi:.0f}% >= {roi_threshold}% threshold (TP{tp_level}, fires={fires_so_far})")

            if action == ExitAction.TP_DYNAMIC:
                momentum = self._compute_momentum_score(chart_analysis or {}, current_roi, state)
                score = momentum.get('score', 35)
                reasoning = momentum.get('reasoning', 'no data')

                if tp_mode and tp_mode in self._tp_mode_exit_pcts:
                    base_pct = self._tp_mode_exit_pcts[tp_mode].get(tp_number, 20)
                    if score >= 75:
                        exit_pct = max(8, int(base_pct * 0.5))
                    elif score >= 55:
                        exit_pct = max(10, int(base_pct * 0.7))
                    else:
                        exit_pct = base_pct
                    dynamic_reason = f"TP_{tp_mode}_TP{tp_level}: score={score} ({reasoning}) → {exit_pct}% exit (base={base_pct}%)"
                else:
                    _score_map = sorted([(75, 8), (55, 15), (35, 22), (15, 30), (0, 40)], reverse=True)
                    exit_pct = next((pct for threshold, pct in _score_map if score >= threshold), 60)
                    dynamic_reason = f"DYNAMIC_TP{tp_level}: score={score} ({reasoning}) → {exit_pct}% exit"
                exit_label = f"DYNAMIC_SKIM ({exit_pct}%)"
                logger.info(f"🎯 [AUTOPILOT/{mode_name}] {token_name}: TP{tp_level} triggered at ROI +{current_roi:.0f}% → {exit_label} | {reasoning}")
                if state is not None:
                    state.tp_fires_count += 1
                signals.append(dynamic_reason)
                return LayerDecision(
                    layer=ExitLayer.LAYER0_AUTOPILOT,
                    action=ExitAction.TP_DYNAMIC,
                    triggered=True,
                    signals_fired=signals,
                    reason=f"[{mode_name}] AUTOPILOT TP{tp_level}: ROI +{current_roi:.0f}% >= {roi_threshold}% → {exit_label}",
                    bypass_hold=True,
                    exit_percent=float(exit_pct),
                    score_breakdown=momentum.get('factors', {})
                )
            else:
                # FULL_EXIT (TP5 or legacy non-dynamic)
                exit_label = "FULL_EXIT (100%)"
                logger.info(f"🎯 [AUTOPILOT/{mode_name}] {token_name}: TP{tp_level} triggered at ROI +{current_roi:.0f}% → {exit_label}")
                if state is not None:
                    state.tp_fires_count += 1
                return LayerDecision(
                    layer=ExitLayer.LAYER0_AUTOPILOT,
                    action=action,
                    triggered=True,
                    signals_fired=signals,
                    reason=f"[{mode_name}] AUTOPILOT TP{tp_level}: ROI +{current_roi:.0f}% >= {roi_threshold}% → {exit_label} (structure-governed)",
                    bypass_hold=True
                )

        return LayerDecision(
            layer=ExitLayer.LAYER0_AUTOPILOT,
            action=ExitAction.NO_ACTION,
            triggered=False,
            signals_fired=[f"[{mode_name}] ROI {current_roi:.0f}% - all applicable TPs taken (fires={getattr(state, 'tp_fires_count', 0)})"],
            reason=f"No {mode_name} autopilot threshold met (ROI: {current_roi:.0f}%, tp_fires={getattr(state, 'tp_fires_count', 0)})",
            bypass_hold=False
        )
    
    def _evaluate_mode_c_structural_exit(
        self,
        token_address: str,
        token_name: str,
        current_roi: float,
        current_price: float,
        chart_analysis: Dict[str, Any],
        technical_context: Dict[str, Any],
        tracking_state: Any
    ) -> LayerDecision:
        """
        🔥 MODE C STRUCTURAL EXIT SYSTEM (Jan 17, 2026) - Expert-approved
        
        For MODE C (runner) tokens, replaces fixed percentage TPs with structure-based exits.
        Only exits when market structure breaks, not at arbitrary percentages.
        
        Exit Triggers (any ONE triggers exit):
        1. 2 consecutive 5m closes below previous HL (structure break)
        2. Volume <40% of rolling 15m avg + price fails to make HH (exhaustion)
        3. -25% from local high AFTER >200% run (C2 phase only)
        4. -45% ROI absolute disaster stop (non-negotiable)
        
        Safety Skim:
        - At +40% ROI: Sell 10-15% for risk-off (protection, not profit)
        - Then let structure dictate ALL remaining exits
        
        Phase Transitions:
        - C1 → C2 when: no HH for 15min, or max extension snapback detected
        """
        signals = []
        config = self.mode_c_config
        
        state = self.mode_c_states.get(token_address)
        if not state:
            state = ModeCState(entered_at=time.time(), expansion_armed_at=time.time())
            self.mode_c_states[token_address] = state
        
        if current_price > state.local_high_price:
            state.local_high_price = current_price
            state.last_hh_timestamp = time.time()
            state.hl_break_count = 0
        
        if current_roi > state.local_high_roi:
            state.local_high_roi = current_roi
        
        # 🔥 Jan 19, 2026: EXPANSION BREATHING ROOM (Expert recommendation)
        # Don't exit for first 10 min after expansion trigger - let it breathe
        expansion_min_duration = config.get('expansion_min_duration_min', 10.0)
        expansion_age_min = (time.time() - state.expansion_armed_at) / 60 if state.expansion_armed_at > 0 else 0
        
        if expansion_age_min < expansion_min_duration and current_roi >= 0:
            # Still in expansion breathing room - only allow disaster stop
            disaster_stop = config.get('disaster_stop_pct', -45.0)
            if current_roi <= disaster_stop:
                # Allow disaster stop even during breathing
                pass
            else:
                logger.debug(f"   ⏳ [{token_name}] MODE_C expansion breathing: {expansion_age_min:.1f}min < {expansion_min_duration}min - exits disabled")
                return LayerDecision(
                    layer=ExitLayer.HOLD_AUTHORITY,
                    action=ExitAction.HOLD,
                    triggered=False,
                    signals_fired=[f"Expansion breathing: {expansion_age_min:.1f}min < {expansion_min_duration}min required"],
                    reason=f"MODE_C expansion phase ({expansion_age_min:.1f}min) - exits disabled until {expansion_min_duration}min",
                    bypass_hold=False
                )
        
        disaster_stop = config.get('disaster_stop_pct', -45.0)
        if current_roi <= disaster_stop:
            signals.append(f"DISASTER_STOP: ROI {current_roi:.1f}% <= {disaster_stop}%")
            logger.warning(f"   🚨 [{token_name}] MODE_C DISASTER STOP: ROI {current_roi:.1f}% hit absolute floor")
            # Log telemetry with default values for variables not yet calculated
            self._log_mode_c_telemetry(token_name, token_address, state, current_roi, current_price, 
                                       technical_context.get('volume_ratio', 1.0), False, 0.0, "DISASTER_STOP_EXIT")
            return LayerDecision(
                layer=ExitLayer.LAYER0_AUTOPILOT,
                action=ExitAction.FULL_EXIT,
                triggered=True,
                signals_fired=signals,
                reason=f"MODE_C DISASTER: ROI {current_roi:.1f}% <= {disaster_stop}% → FULL EXIT",
                bypass_hold=True
            )
        
        if state.local_high_roi >= config.get('max_extension_roi', 300.0):
            retrace_pct = ((state.local_high_roi - current_roi) / state.local_high_roi) * 100 if state.local_high_roi > 0 else 0
            time_since_high = (time.time() - state.last_hh_timestamp) / 60
            
            if retrace_pct >= config.get('snapback_retrace_pct', 55.0) and time_since_high <= config.get('snapback_time_window_min', 10.0):
                state.max_extension_snapback = True
                state.phase = ModeCPhase.C2_DISTRIBUTION_RISK
                signals.append(f"MAX_EXTENSION_SNAPBACK: {retrace_pct:.0f}% retrace in {time_since_high:.1f}min from {state.local_high_roi:.0f}% peak")
                logger.warning(f"   ⚠️ [{token_name}] MODE_C MAX EXTENSION SNAPBACK → C2")
        
        time_since_hh_min = (time.time() - state.last_hh_timestamp) / 60 if state.last_hh_timestamp > 0 else 0
        hh_timeout = config.get('hh_timeout_minutes', 15)
        
        if state.phase == ModeCPhase.C1_EXPANSION and time_since_hh_min >= hh_timeout:
            state.phase = ModeCPhase.C2_DISTRIBUTION_RISK
            signals.append(f"NO_HH_TIMEOUT: No higher high for {time_since_hh_min:.0f}min → C2")
            logger.info(f"   📊 [{token_name}] MODE_C C1→C2: No HH for {time_since_hh_min:.0f}min")
        
        last_hl = chart_analysis.get('last_higher_low', 0) or technical_context.get('support_level', 0)
        if last_hl > 0:
            state.last_hl_price = last_hl
        
        close_below_hl = False
        if state.last_hl_price > 0 and current_price < state.last_hl_price * 0.98:
            close_below_hl = True
            state.hl_break_count += 1
        else:
            state.hl_break_count = 0
        
        hl_break_required = config.get('hl_break_count_required', 2)
        if state.hl_break_count >= hl_break_required:
            signals.append(f"HL_BREAK: {state.hl_break_count} consecutive closes below HL ({state.last_hl_price:.8f})")
            logger.warning(f"   🛑 [{token_name}] MODE_C STRUCTURE BREAK: {state.hl_break_count}x closes below HL")
            self._log_mode_c_telemetry(token_name, token_address, state, current_roi, current_price, volume_ratio, close_below_hl, time_since_hh_min, "HL_BREAK_EXIT")
            return LayerDecision(
                layer=ExitLayer.LAYER0_AUTOPILOT,
                action=ExitAction.FULL_EXIT,
                triggered=True,
                signals_fired=signals,
                reason=f"MODE_C STRUCTURE BREAK: {state.hl_break_count} closes below HL → FULL EXIT",
                bypass_hold=True
            )
        
        volume_ratio = technical_context.get('volume_ratio', 1.0)
        has_hh = current_price >= state.local_high_price * 0.98
        volume_collapse_threshold = config.get('volume_collapse_ratio', 0.40)
        
        if volume_ratio < volume_collapse_threshold and not has_hh and state.phase == ModeCPhase.C2_DISTRIBUTION_RISK:
            signals.append(f"VOLUME_COLLAPSE: {volume_ratio*100:.0f}% of avg + no HH in C2")
            logger.warning(f"   📉 [{token_name}] MODE_C VOLUME COLLAPSE in C2: {volume_ratio*100:.0f}% vol + no HH")
            self._log_mode_c_telemetry(token_name, token_address, state, current_roi, current_price, volume_ratio, close_below_hl, time_since_hh_min, "VOLUME_COLLAPSE_EXIT")
            return LayerDecision(
                layer=ExitLayer.LAYER0_AUTOPILOT,
                action=ExitAction.TP50,
                triggered=True,
                signals_fired=signals,
                reason=f"MODE_C VOLUME COLLAPSE: {volume_ratio*100:.0f}% volume + no HH in C2 → TP50",
                bypass_hold=True
            )
        
        # =========================================================================
        # C1/C2 DRAWDOWN CHECKS - Phase-aware volatility tolerance
        # C1: Allow more drawdown (runners need room to breathe)
        # C2: Tighter drawdown (distribution phase = protect profits)
        # =========================================================================
        drawdown_from_peak = ((state.local_high_roi - current_roi) / state.local_high_roi * 100) if state.local_high_roi > 0 else 0
        
        if state.phase == ModeCPhase.C1_EXPANSION and state.local_high_roi >= 100:
            c1_max_drawdown = config.get('c1_max_drawdown_pct', 35.0)
            if drawdown_from_peak >= c1_max_drawdown:
                signals.append(f"C1_DRAWDOWN: {drawdown_from_peak:.0f}% from peak ({state.local_high_roi:.0f}% → {current_roi:.0f}%)")
                logger.warning(f"   📉 [{token_name}] MODE_C C1 DRAWDOWN EXIT: -{drawdown_from_peak:.0f}% from peak (threshold {c1_max_drawdown}%)")
                self._log_mode_c_telemetry(token_name, token_address, state, current_roi, current_price, volume_ratio, close_below_hl, time_since_hh_min, "C1_DRAWDOWN_EXIT")
                return LayerDecision(
                    layer=ExitLayer.LAYER0_AUTOPILOT,
                    action=ExitAction.FULL_EXIT,
                    triggered=True,
                    signals_fired=signals,
                    reason=f"MODE_C C1 DRAWDOWN: -{drawdown_from_peak:.0f}% from {state.local_high_roi:.0f}% peak → FULL EXIT",
                    bypass_hold=True
                )
        
        if state.phase == ModeCPhase.C2_DISTRIBUTION_RISK and state.local_high_roi >= 100:
            # 🔥 Jan 19, 2026: RUNNER DYNAMIC DRAWDOWN (Expert recommendation)
            # Big runners (peak ≥150%) get more room to breathe
            runner_threshold = config.get('runner_threshold_roi', 150.0)
            if state.local_high_roi >= runner_threshold:
                max_drawdown = config.get('c2_runner_max_drawdown_pct', 45.0)
                logger.debug(f"   🚀 [{token_name}] MODE_C RUNNER MODE: Peak {state.local_high_roi:.0f}% - using {max_drawdown}% drawdown limit")
            else:
                max_drawdown = config.get('c2_max_drawdown_pct', 28.0)
            
            if drawdown_from_peak >= max_drawdown:
                signals.append(f"C2_DRAWDOWN: {drawdown_from_peak:.0f}% from peak ({state.local_high_roi:.0f}% → {current_roi:.0f}%)")
                logger.warning(f"   📉 [{token_name}] MODE_C C2 DRAWDOWN EXIT: -{drawdown_from_peak:.0f}% from peak (threshold {max_drawdown}%)")
                self._log_mode_c_telemetry(token_name, token_address, state, current_roi, current_price, volume_ratio, close_below_hl, time_since_hh_min, "C2_DRAWDOWN_EXIT")
                return LayerDecision(
                    layer=ExitLayer.LAYER0_AUTOPILOT,
                    action=ExitAction.FULL_EXIT,
                    triggered=True,
                    signals_fired=signals,
                    reason=f"MODE_C C2 DRAWDOWN: -{drawdown_from_peak:.0f}% from {state.local_high_roi:.0f}% peak → FULL EXIT",
                    bypass_hold=True
                )
        
        # =========================================================================
        # POSITION EXHAUSTION RULE (Jan 17, 2026) - Expert recommendation
        # Mega runners often bleed for hours after peak - this protects monster gains
        # Trigger: ROI >400% + no HH for 45-60min + declining volume → staged exit
        # =========================================================================
        exhaustion_roi_threshold = config.get('exhaustion_roi_threshold', 400.0)
        exhaustion_no_hh_minutes = config.get('exhaustion_no_hh_minutes', 45.0)
        exhaustion_volume_decline = config.get('exhaustion_volume_decline', 0.60)
        
        if (state.local_high_roi >= exhaustion_roi_threshold and 
            not state.exhaustion_exit_taken and
            time_since_hh_min >= exhaustion_no_hh_minutes and
            volume_ratio < exhaustion_volume_decline):
            
            state.exhaustion_exit_taken = True
            signals.append(f"POSITION_EXHAUSTION: peak {state.local_high_roi:.0f}% + no HH for {time_since_hh_min:.0f}min + vol {volume_ratio*100:.0f}%")
            logger.warning(f"   🔋 [{token_name}] MODE_C POSITION EXHAUSTION: peak {state.local_high_roi:.0f}%, no HH {time_since_hh_min:.0f}min, vol {volume_ratio*100:.0f}% → staged exit 50%")
            self._log_mode_c_telemetry(token_name, token_address, state, current_roi, current_price, volume_ratio, close_below_hl, time_since_hh_min, "EXHAUSTION_EXIT")
            
            return LayerDecision(
                layer=ExitLayer.LAYER0_AUTOPILOT,
                action=ExitAction.TP50,  # Sell 50%, trail the rest
                triggered=True,
                signals_fired=signals,
                reason=f"MODE_C EXHAUSTION: Peak {state.local_high_roi:.0f}% + no HH {time_since_hh_min:.0f}min + declining vol → TP50 (trail rest)",
                bypass_hold=True
            )
        
        safety_skim_roi = config.get('safety_skim_roi', 40.0)
        safety_skim_pct = config.get('safety_skim_pct', 12.0)
        
        if current_roi >= safety_skim_roi and not state.safety_skim_taken:
            state.safety_skim_taken = True
            signals.append(f"SAFETY_SKIM: ROI {current_roi:.0f}% >= {safety_skim_roi:.0f}% → sell {safety_skim_pct:.0f}% for risk-off")
            logger.info(f"   💰 [{token_name}] MODE_C SAFETY SKIM: +{current_roi:.0f}% → selling {safety_skim_pct:.0f}% for protection")
            self._log_mode_c_telemetry(token_name, token_address, state, current_roi, current_price, volume_ratio, close_below_hl, time_since_hh_min, "SAFETY_SKIM")
            return LayerDecision(
                layer=ExitLayer.LAYER0_AUTOPILOT,
                action=ExitAction.TP15,
                triggered=True,
                signals_fired=signals,
                reason=f"MODE_C SAFETY SKIM: ROI +{current_roi:.0f}% → TP15 for risk-off (structure dictates rest)",
                bypass_hold=True
            )
        
        # =========================================================================
        # 🔥 Jan 19, 2026: EXPANSION MILESTONES (Expert recommendation)
        # One-time profit taking at key expansion levels - fired_milestones tracks fired
        # =========================================================================
        expansion_milestones = config.get('expansion_milestones', [(60, 10), (120, 15), (250, 25)])
        for roi_threshold, skim_pct in expansion_milestones:
            milestone_key = f"milestone_{roi_threshold}"
            if current_roi >= roi_threshold and milestone_key not in state.fired_milestones:
                state.fired_milestones.add(milestone_key)
                # Determine exit action based on skim percentage
                if skim_pct <= 10:
                    exit_action = ExitAction.TP10
                elif skim_pct <= 15:
                    exit_action = ExitAction.TP15
                else:
                    exit_action = ExitAction.TP25
                
                signals.append(f"EXPANSION_MILESTONE: ROI {current_roi:.0f}% >= {roi_threshold}% → skim {skim_pct}%")
                logger.info(f"   🎯 [{token_name}] MODE_C MILESTONE: +{current_roi:.0f}% hit +{roi_threshold}% → skimming {skim_pct}%")
                self._log_mode_c_telemetry(token_name, token_address, state, current_roi, current_price, volume_ratio, close_below_hl, time_since_hh_min, f"MILESTONE_{roi_threshold}")
                return LayerDecision(
                    layer=ExitLayer.LAYER0_AUTOPILOT,
                    action=exit_action,
                    triggered=True,
                    signals_fired=signals,
                    reason=f"MODE_C MILESTONE: +{current_roi:.0f}% >= +{roi_threshold}% → TP{skim_pct} (one-time)",
                    bypass_hold=True
                )
        
        phase_str = "C1_EXPANSION" if state.phase == ModeCPhase.C1_EXPANSION else "C2_DISTRIBUTION"
        signals.append(f"MODE_C {phase_str}: Structure intact, ROI={current_roi:.0f}%, peak={state.local_high_roi:.0f}%")
        
        # 🔥 Jan 17, 2026: MODE C Telemetry Logging
        self._log_mode_c_telemetry(
            token_name=token_name,
            token_address=token_address,
            state=state,
            current_roi=current_roi,
            current_price=current_price,
            volume_ratio=volume_ratio,
            close_below_hl=close_below_hl,
            time_since_hh_min=time_since_hh_min,
            decision="HOLD"
        )
        
        return LayerDecision(
            layer=ExitLayer.LAYER0_AUTOPILOT,
            action=ExitAction.NO_ACTION,
            triggered=False,
            signals_fired=signals,
            reason=f"MODE_C {phase_str}: No structural exit signal (ROI: {current_roi:.0f}%, peak: {state.local_high_roi:.0f}%)",
            bypass_hold=False
        )
    
    def _log_mode_c_telemetry(
        self,
        token_name: str,
        token_address: str,
        state: 'ModeCState',
        current_roi: float,
        current_price: float,
        volume_ratio: float,
        close_below_hl: bool,
        time_since_hh_min: float,
        decision: str
    ):
        """
        🔥 Jan 17, 2026: MODE C Telemetry Logging
        🔥 Jan 19, 2026: Added expansion_armed_at, fired_milestones, expansion_age
        
        Logs all MODE C state for debugging and observability.
        For HOLD decisions: logs every 5 cycles to avoid spam.
        For EXIT decisions: always logs immediately.
        
        Required fields logged:
        - Phase (C1/C2)
        - ROI (current, peak, drawdown)
        - Volume ratio
        - HL break count + last_hl price
        - Time since HH + last_hh_timestamp
        - expansion_armed_at, expansion_age, fired_milestones
        - Decision + reason
        """
        try:
            is_exit = decision != "HOLD"
            
            # For HOLD decisions, only log every 5th cycle to reduce spam
            if not is_exit:
                if not hasattr(self, '_mode_c_log_counter'):
                    self._mode_c_log_counter = {}
                
                counter = self._mode_c_log_counter.get(token_address, 0) + 1
                self._mode_c_log_counter[token_address] = counter
                
                if counter % 5 != 0:
                    return
            
            phase_str = "C1" if state.phase == ModeCPhase.C1_EXPANSION else "C2"
            drawdown_from_peak = ((state.local_high_roi - current_roi) / state.local_high_roi * 100) if state.local_high_roi > 0 else 0
            
            # Format timestamps for logging
            last_hh_ts = "never" if state.last_hh_timestamp == 0 else f"{state.last_hh_timestamp:.0f}"
            
            # 🔥 Jan 19, 2026: Calculate expansion age and format armed_at timestamp
            expansion_age_min = (time.time() - state.expansion_armed_at) / 60 if state.expansion_armed_at > 0 else 0
            expansion_armed_ts = f"{state.expansion_armed_at:.0f}" if state.expansion_armed_at > 0 else "never"
            fired_milestones_str = ','.join(sorted(state.fired_milestones)) if state.fired_milestones else 'none'
            
            telemetry_msg = (
                f"📊 MODE_C [{token_name}] "
                f"| Phase: {phase_str} "
                f"| ROI: {current_roi:+.0f}% (peak: {state.local_high_roi:+.0f}%, DD: {drawdown_from_peak:.0f}%) "
                f"| Vol: {volume_ratio*100:.0f}% "
                f"| HL: cnt={state.hl_break_count} last={state.last_hl_price:.8f} "
                f"| HH: ago={time_since_hh_min:.0f}min ts={last_hh_ts} "
                f"| Skim: {'✓' if state.safety_skim_taken else '✗'} "
                f"| ExpArmed: ts={expansion_armed_ts} age={expansion_age_min:.0f}min "
                f"| Milestones: {fired_milestones_str} "
                f"| Decision: {decision}"
            )
            
            if is_exit:
                logger.warning(telemetry_msg)  # Exits use warning level
            else:
                logger.info(telemetry_msg)
            
            # Always log to decision logger for exits or significant state changes
            if is_exit or phase_str == "C2" or state.hl_break_count > 0 or time_since_hh_min > 10:
                try:
                    from decision_logger import DecisionLogger
                    decision_type = DecisionLogger.EXIT_SL if "EXIT" in decision else "⚡ HOLD"
                    DecisionLogger.log_decision(
                        token_id=token_name,
                        stage="EXIT | MODE_C" if is_exit else "MONITORING | MODE_C",
                        decision=decision_type if is_exit else f"⚡ {phase_str}",
                        reason=f"ROI:{current_roi:+.0f}% Peak:{state.local_high_roi:+.0f}% Vol:{volume_ratio*100:.0f}% HL:{state.last_hl_price:.8f} HLBreak:{state.hl_break_count} NoHH:{time_since_hh_min:.0f}min | {decision}"
                    )
                except ImportError:
                    pass
        except Exception as e:
            logger.debug(f"⚠️ MODE C telemetry error (non-fatal): {e}")
    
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
    
    def _evaluate_momentum_decay_exit(
        self,
        token_name: str,
        token_address: str,
        current_roi: float,
        peak_roi: float,
        chart_analysis: Dict[str, Any],
        technical_context: Dict[str, Any],
        tracking_state: Any
    ) -> Optional[LayerDecision]:
        """
        MOMENTUM DECAY EXIT (Apr 2026)
        
        Catches tokens that pumped and are now stalling with dying volume.
        This exits BEFORE support breaks — the key pattern that killed trades
        like Low-Key (+31% peak → -23.7% final) and IRyS (+5% → -24.5%).
        
        Trigger conditions (ALL must be true):
        1. Token has pumped (peak_roi >= 10%)
        2. Currently in profit or small loss (ROI > -5%)
        3. Volume dropped 30%+ from recent average
        4. Price stalling (<3% movement over recent candles)
        
        Action: Force exit 50% of remaining position.
        Only fires once per token.
        """
        if not hasattr(self, '_momentum_decay_fired'):
            self._momentum_decay_fired = set()

        if token_address in self._momentum_decay_fired:
            return None

        if peak_roi < 10.0:
            return None

        if current_roi < -5.0:
            return None

        drawdown = peak_roi - current_roi
        if drawdown < 3.0:
            return None

        candles = chart_analysis.get('candles', []) if chart_analysis else []
        candles = [c for c in candles if isinstance(c, dict)] if isinstance(candles, list) else []

        if len(candles) < 6:
            return None

        recent_3 = candles[-3:]
        prior_3 = candles[-6:-3]

        recent_vol = sum(c.get('volume', 0) for c in recent_3)
        prior_vol = sum(c.get('volume', 0) for c in prior_3)

        if prior_vol <= 0:
            return None

        vol_change_pct = ((recent_vol - prior_vol) / prior_vol) * 100

        if vol_change_pct > -30:
            return None

        recent_closes = [c.get('close', 0) for c in recent_3 if c.get('close', 0) > 0]
        if len(recent_closes) < 2:
            return None

        price_range_pct = 0
        if min(recent_closes) > 0:
            price_range_pct = ((max(recent_closes) - min(recent_closes)) / min(recent_closes)) * 100

        if price_range_pct > 3.0:
            return None

        self._momentum_decay_fired.add(token_address)

        logger.warning(
            f"⚡ [{token_name}] MOMENTUM DECAY EXIT: Peak ROI +{peak_roi:.1f}%, "
            f"current +{current_roi:.1f}%, volume dropped {vol_change_pct:.0f}%, "
            f"price stalling ({price_range_pct:.1f}% range) → selling 50%"
        )

        return LayerDecision(
            layer=ExitLayer.LAYER2_CONTEXTUAL,
            action=ExitAction.TP50,
            triggered=True,
            signals_fired=[
                f"MOMENTUM_DECAY: volume {vol_change_pct:.0f}% (3-candle vs prior 3)",
                f"PRICE_STALL: {price_range_pct:.1f}% range over last 3 candles",
                f"DRAWDOWN: peak +{peak_roi:.1f}% → current +{current_roi:.1f}%",
            ],
            reason=f"MOMENTUM DECAY: Volume collapsed {vol_change_pct:.0f}% + price stalling at +{current_roi:.1f}% (peak was +{peak_roi:.1f}%) → TP50% before support breaks",
            bypass_hold=True,
            exit_percent=50.0,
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
        ⚠️ DEPRECATED (Jan 9, 2026) - Replaced by _check_hybrid_stop()
        
        This function is kept for backwards compatibility but is no longer called.
        The new HYBRID STOP-LOSS SYSTEM provides:
        - MODE_A (HARD): Same -15% stop for weak tokens
        - MODE_B (SOFT): Cooldown for healthy tokens (would have saved TATA, PEPE, Hacker)
        - MODE_C (TRAILING): Breakeven/trailing stops after taking profits
        
        See _check_hybrid_stop() for the new implementation.
        """
        logger.warning(f"⚠️ [DEPRECATED] _check_failsafe_override called for {token_name} - this should use _check_hybrid_stop instead")
        return None  # No longer used
    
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
        Layer 3: Defensive Exit - SUPPORT BREAKS ONLY
        
        🔥 Jan 9, 2026: STOP-LOSS moved to HYBRID STOP-LOSS SYSTEM
        This layer now ONLY handles support breaks as a backup.
        The main stop-loss logic is in _check_hybrid_stop() which runs first.
        
        Hybrid System handles:
        - MODE_A (HARD): -15% stop for weak tokens
        - MODE_B (SOFT): Cooldown at -15%, exit at -22% for healthy tokens
        - MODE_C (TRAILING): Breakeven after TP1, trailing after TP2
        
        This layer only handles:
        - Support break detection (price > 5% below identified support)
        """
        signals_detected = []
        
        # 🔍 Log current stop mode for debugging
        token_address = chart_analysis.get('token_address', 'unknown')
        stop_mode = self.token_stop_modes.get(token_address, 'UNKNOWN')
        logger.debug(f"🔍 [LAYER3] {token_name}: stop_mode={stop_mode}, current_roi={current_roi:.2f}%, max_roi={max_roi:.2f}%")
        
        # =========================================================================
        # SUPPORT BREAK DETECTION (with FIX 1 & 5 grace period)
        # 🔥 Feb 6, 2026: TRENDLINE AUTHORITY - Bullish trendline overrides support breaks
        # =========================================================================
        support_level = chart_analysis.get('nearest_support', 0)
        # 🆕 Feb 20, 2026: Entry context adjusts support break threshold
        entry_context = chart_analysis.get('entry_context', None)
        if not entry_context and hasattr(tracking_state, 'entry_context'):
            entry_context = getattr(tracking_state, 'entry_context', 'BREAKOUT_ENTRY')
        if not entry_context:
            entry_context = 'BREAKOUT_ENTRY'
        support_break_mult = 0.88 if entry_context == 'MOMENTUM_ENTRY' else (0.95 if entry_context == 'SUPPORT_ENTRY' else 0.92)
        if support_level > 0 and current_price < support_level * support_break_mult:
            percent_below = ((support_level - current_price) / support_level) * 100

            # 🔥 Mar 2026 (Task #8): BREAKOUT RETEST GRACE WINDOW
            # A post-breakout dip back to the breakout level is normal price action.
            # Suppress the exit for BREAKOUT_ENTRY tokens within the first 15 min
            # as long as price hasn't fallen >20% below the breakout support.
            if self._check_breakout_retest_grace(
                token_address, token_name, current_price, support_level,
                entry_context, tracking_state, max_roi=max_roi
            ):
                return LayerDecision(
                    layer=ExitLayer.LAYER3_DEFENSIVE,
                    action=ExitAction.NO_ACTION,
                    triggered=False,
                    signals_fired=signals_detected + [
                        f"BREAKOUT_RETEST_GRACE: {percent_below:.1f}% below breakout level "
                        f"(≤20%, within 15-min window) → HOLD (retest, not breakdown)"
                    ],
                    reason=(
                        f"BREAKOUT RETEST: Price {percent_below:.1f}% below breakout level — "
                        f"suppressing support-break exit (normal post-breakout retest)"
                    ),
                    bypass_hold=False
                )

            signals_detected.append(f"support_break: {percent_below:.1f}% below")
            
            # 🔥 Feb 6, 2026: TRENDLINE AUTHORITY CHECK
            # T001 (Mar 2026): Pass tracking_state for TL memory — prevents fake invalidation
            # during healthy retests when one chart refresh fails to detect the TL.
            bullish_tl_active, tl_level = self._check_bullish_trendline_active(chart_analysis, state=tracking_state)
            
            if bullish_tl_active and current_price > tl_level * 0.95:
                logger.info(f"📐 [{token_name}] TRENDLINE AUTHORITY: Support broke but bullish TL intact at {tl_level:.6f}")
                logger.info(f"   Price {current_price:.6f} > TL {tl_level:.6f} (within {((current_price/tl_level - 1)*100):.1f}%) → HOLD")
                signals_detected.append(f"TRENDLINE_AUTHORITY: Bullish TL overrides support break")
                
                proximity = self._pullback_proximity_classifier(current_price, chart_analysis)
                if proximity == 'NEAR_SUPPORT':
                    logger.info(f"📐 [{token_name}] Near support with bullish TL - treating as retest, HOLD")
                    signals_detected.append(f"PROXIMITY: NEAR_SUPPORT with active TL → retest")
            elif bullish_tl_active and current_price <= tl_level * 0.95:
                logger.warning(f"📐 [{token_name}] Price BELOW trendline ({current_price:.6f} < {tl_level*0.95:.6f}) - trendline break, evaluating exit")
                signals_detected.append(f"TRENDLINE_BREAK: Price below bullish TL")
                
                market_phase = chart_analysis.get('market_phase', 'UNKNOWN')
                volume_data = chart_analysis.get('recent_volumes', [])
                
                should_exit, grace_reason = self._check_support_break_grace_period(
                    token_address, token_name, current_price, support_level,
                    market_phase, volume_data
                )
                
                if should_exit:
                    # Mar 2026 (ZOO fix): Before exiting on TL break, check if the dominant
                    # horizontal support is still intact. If price broke the ascending TL but
                    # is still well above a solid horizontal support level, this is a retest of
                    # the channel support — NOT a structural breakdown. Hold and tighten failsafe.
                    _hor_protected = False
                    try:
                        _dom_struct = chart_analysis.get('dominant_structure', {}) if chart_analysis else {}
                        _dom_sup = _dom_struct.get('dominant_support', {}) if isinstance(_dom_struct, dict) else {}
                        _hor_sup_price = float(_dom_sup.get('price', 0)) if isinstance(_dom_sup, dict) else 0
                        _hor_strength = float(_dom_sup.get('support_strength', 0)) if isinstance(_dom_sup, dict) else 0
                        _hor_required = float(_dom_sup.get('required_strength', 2.0)) if isinstance(_dom_sup, dict) else 2.0
                        if _hor_sup_price > 0 and _hor_strength >= _hor_required and current_price > _hor_sup_price * 0.97:
                            # Horizontal support is still intact and validated — check for bounce candle
                            _candles_for_bounce = chart_analysis.get('candles', []) if chart_analysis else []
                            _last_candle = _candles_for_bounce[-1] if isinstance(_candles_for_bounce, list) and _candles_for_bounce else {}
                            _bounce_confirmed = (
                                isinstance(_last_candle, dict) and
                                _last_candle.get('close', 0) > _last_candle.get('open', 0)
                            )
                            if _bounce_confirmed:
                                _hor_protected = True
                                logger.warning(
                                    f"📐🟡 [ZOO-GUARD] {token_name}: TL broke but horizontal support "
                                    f"at {_hor_sup_price:.6f} still intact (price {current_price:.6f} > "
                                    f"sup {_hor_sup_price * 0.97:.6f}) + bounce candle → treating as retest, HOLD"
                                )
                                signals_detected.append(f"ZOO_GUARD: TL broke but horizontal support intact → HOLD")
                    except Exception as _zoo_err:
                        logger.debug(f"ZOO-guard check failed: {_zoo_err}")

                    if _hor_protected:
                        pass  # Fall through — do NOT return FULL_EXIT, let normal AI scoring continue
                    else:
                        logger.warning(f"🔴 [LAYER3] {token_name}: TRENDLINE + SUPPORT BREAK CONFIRMED - {grace_reason}")
                        return LayerDecision(
                            layer=ExitLayer.LAYER3_DEFENSIVE,
                            action=ExitAction.FULL_EXIT,
                            triggered=True,
                            signals_fired=signals_detected + [f"GRACE_PERIOD: {grace_reason}"],
                            reason=f"TRENDLINE + SUPPORT BREAK: {grace_reason} → FULL EXIT",
                            bypass_hold=True
                        )
                else:
                    logger.info(f"🟡 [LAYER3] {token_name}: TL break grace period - {grace_reason}")
                    signals_detected.append(f"GRACE_PERIOD: {grace_reason}")
            else:
                # No bullish trendline detected → original support break logic
                market_phase = chart_analysis.get('market_phase', 'UNKNOWN')
                volume_data = chart_analysis.get('recent_volumes', [])
                
                should_exit, grace_reason = self._check_support_break_grace_period(
                    token_address, token_name, current_price, support_level,
                    market_phase, volume_data
                )
                
                if should_exit:
                    logger.warning(f"🔴 [LAYER3] {token_name}: SUPPORT BREAK CONFIRMED - {grace_reason}")
                    return LayerDecision(
                        layer=ExitLayer.LAYER3_DEFENSIVE,
                        action=ExitAction.FULL_EXIT,
                        triggered=True,
                        signals_fired=signals_detected + [f"GRACE_PERIOD: {grace_reason}"],
                        reason=f"SUPPORT BREAK: {grace_reason} → FULL EXIT",
                        bypass_hold=True
                    )
                else:
                    logger.info(f"🟡 [LAYER3] {token_name}: Support break GRACE PERIOD - {grace_reason}")
                    signals_detected.append(f"GRACE_PERIOD: {grace_reason}")
        
        # =========================================================================
        # NO STOP-LOSS CHECK HERE - Handled by _check_hybrid_stop()
        # =========================================================================
        
        return LayerDecision(
            layer=ExitLayer.LAYER3_DEFENSIVE,
            action=ExitAction.NO_ACTION,
            triggered=False,
            signals_fired=[f"Support intact (stop-loss handled by hybrid system)"],
            reason=f"No support break detected (ROI {current_roi:.1f}%)",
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
        """
        Clear all token state when position is fully closed.
        
        🔥 Jan 9, 2026: Also clears cooldown state and stop mode classification
        🔥 Feb 5, 2026: Also clears runner state and support break grace state
        """
        if token_address in self.tp_history:
            del self.tp_history[token_address]
        
        # 🆕 Clear cooldown state
        if token_address in self.cooldown_states:
            del self.cooldown_states[token_address]
        
        # 🆕 Clear stop mode classification
        if token_address in self.token_stop_modes:
            del self.token_stop_modes[token_address]
        
        # 🔥 Feb 5: Clear runner state
        if token_address in self.runner_states:
            del self.runner_states[token_address]
        
        # 🔥 Feb 5: Clear support break grace state
        if token_address in self.support_break_grace_states:
            del self.support_break_grace_states[token_address]
        
        if token_address in self.retest_states:
            del self.retest_states[token_address]
        # 🔥 Mar 2026 (Task #8): Clear breakout retest grace state + universal TP flag
        if token_address in self.breakout_retest_states:
            del self.breakout_retest_states[token_address]
        self.universal_tp20_fired.discard(token_address)
        self._stagnation_fired.discard(token_address)
        self._breakout_failure_fired.discard(token_address)
        self._time_pressure_partial_fired.discard(token_address)
        self._time_pressure_full_fired.discard(token_address)
    
    # =========================================================================
    # 🔥 Feb 5, 2026: EXPERT-APPROVED 9-FIX IMPLEMENTATION METHODS
    # =========================================================================
    
    def _get_or_create_runner_state(self, token_address: str) -> RunnerState:
        """Get existing runner state or create new one"""
        if token_address not in self.runner_states:
            self.runner_states[token_address] = RunnerState()
        return self.runner_states[token_address]
    
    def _update_runner_tier(
        self, 
        token_address: str, 
        token_name: str,
        current_roi: float, 
        current_price: float,
        chart_analysis: Dict[str, Any]
    ) -> RunnerState:
        """
        🔥 FIX 2: Update runner tier based on max ROI achieved.
        
        Tier progression:
        - NONE → PROVEN_WINNER at +30%
        - PROVEN_WINNER → CONFIRMED_RUNNER at +60%
        - CONFIRMED_RUNNER → MOON_CANDIDATE at +100%
        
        🔥 FIX 9: Tier decay if no new higher-high in 45 minutes
        """
        state = self._get_or_create_runner_state(token_address)
        config = self.runner_tier_config
        
        # Update max ROI
        if current_roi > state.max_roi_achieved:
            state.max_roi_achieved = current_roi
        
        # Update higher-high tracking
        if current_price > state.last_hh_price:
            state.last_hh_price = current_price
            state.last_hh_timestamp = time.time()
        
        old_tier = state.tier
        
        # Tier progression based on max ROI (using numeric ranks for proper comparison)
        current_rank = RUNNER_TIER_RANK[state.tier]
        
        if state.max_roi_achieved >= config['moon_candidate_threshold'] and current_rank < RUNNER_TIER_RANK[RunnerTier.MOON_CANDIDATE]:
            state.tier = RunnerTier.MOON_CANDIDATE
            state.tier_entered_at = time.time()
            state.moon_bag_locked = True
            logger.info(f"🌙 [{token_name}] TIER UPGRADE: → MOON_CANDIDATE (max +{state.max_roi_achieved:.0f}%) - 15% moon bag locked!")
        elif state.max_roi_achieved >= config['confirmed_runner_threshold'] and current_rank < RUNNER_TIER_RANK[RunnerTier.CONFIRMED_RUNNER]:
            # A2 (Mar 2026): Expert — require structure confirmation alongside ROI.
            # ROI alone can fire on P&D spikes. Need at least one of: BTL active, volume expansion, higher lows.
            _btl_active = bool(
                chart_analysis.get('diagonal_analysis', {}).get('ascending_support')
                if isinstance(chart_analysis.get('diagonal_analysis'), dict) else False
            )
            _vol_ratio = float(chart_analysis.get('volume_ratio', 1.0) or 1.0)
            _higher_lows = int(chart_analysis.get('higher_lows_count', 0) or 0) >= 1
            if _btl_active or _vol_ratio >= 1.3 or _higher_lows:
                state.tier = RunnerTier.CONFIRMED_RUNNER
                state.tier_entered_at = time.time()
                logger.info(f"🏃 [{token_name}] TIER UPGRADE: → CONFIRMED_RUNNER (max +{state.max_roi_achieved:.0f}%, btl={_btl_active}, vol={_vol_ratio:.1f}x, hl={_higher_lows})")
            else:
                logger.warning(f"⚠️ [{token_name}] CONFIRMED_RUNNER BLOCKED: ROI +{state.max_roi_achieved:.0f}% but no structure (btl={_btl_active}, vol={_vol_ratio:.1f}x, hl={_higher_lows}) — waiting for structure")
        elif state.max_roi_achieved >= config['proven_winner_threshold'] and current_rank < RUNNER_TIER_RANK[RunnerTier.PROVEN_WINNER]:
            state.tier = RunnerTier.PROVEN_WINNER
            state.tier_entered_at = time.time()
            logger.info(f"🏆 [{token_name}] TIER UPGRADE: → PROVEN_WINNER (max +{state.max_roi_achieved:.0f}%) - No full exit while profitable!")
        
        # 🔥 FIX 9: Time-based tier decay (expert addition)
        if state.tier != RunnerTier.NONE and state.last_hh_timestamp > 0:
            minutes_since_hh = (time.time() - state.last_hh_timestamp) / 60
            decay_threshold = config['tier_decay_no_hh_minutes']
            
            if minutes_since_hh >= decay_threshold:
                # Downgrade tier by one level (but never below PROVEN_WINNER floor)
                if state.tier == RunnerTier.MOON_CANDIDATE:
                    state.tier = RunnerTier.CONFIRMED_RUNNER
                    state.tier_entered_at = time.time()
                    logger.warning(f"📉 [{token_name}] TIER DECAY: MOON_CANDIDATE → CONFIRMED_RUNNER (no HH for {minutes_since_hh:.0f}min)")
                elif state.tier == RunnerTier.CONFIRMED_RUNNER:
                    state.tier = RunnerTier.PROVEN_WINNER
                    state.tier_entered_at = time.time()
                    logger.warning(f"📉 [{token_name}] TIER DECAY: CONFIRMED_RUNNER → PROVEN_WINNER (no HH for {minutes_since_hh:.0f}min)")
                # PROVEN_WINNER is the floor - doesn't decay further
        
        # 🔥 FIX 8: Check for deep pullback requiring reclaim strength
        pullback_from_peak = state.max_roi_achieved - current_roi if state.max_roi_achieved > 0 else 0
        deep_pullback_threshold = config['deep_pullback_threshold']
        
        if pullback_from_peak >= deep_pullback_threshold and not state.reclaim_strength_required:
            state.reclaim_strength_required = True
            state.reclaim_strength_met = False
            state.deep_pullback_triggered_at = time.time()
            logger.warning(f"⚠️ [{token_name}] DEEP PULLBACK: -{pullback_from_peak:.0f}% from peak - Reclaim strength required!")
        
        # Check if reclaim strength is met (higher-low or level reclaim)
        if state.reclaim_strength_required and not state.reclaim_strength_met:
            higher_lows = chart_analysis.get('higher_lows_count', 0) or 0
            support_reclaimed = chart_analysis.get('support_reclaimed', False)
            
            if higher_lows >= 1 or support_reclaimed:
                state.reclaim_strength_met = True
                state.reclaim_strength_required = False
                logger.info(f"✅ [{token_name}] RECLAIM STRENGTH MET: {'Higher-low formed' if higher_lows >= 1 else 'Support reclaimed'}")
        
        return state
    
    def _check_runner_tier_protection(
        self,
        token_address: str,
        token_name: str,
        current_roi: float,
        proposed_action: ExitAction,
        chart_analysis: Dict[str, Any]
    ) -> Tuple[bool, str, Optional[ExitAction]]:
        """
        🔥 FIX 2, 3, 7: Check if runner tier protection blocks the proposed exit.
        
        Returns: (should_block, reason, modified_action)
        - should_block: True if exit should be blocked
        - reason: Explanation for blocking
        - modified_action: Alternative action if exit is modified (e.g., partial instead of full)
        """
        state = self.runner_states.get(token_address)
        if not state or state.tier == RunnerTier.NONE:
            return False, "No runner tier protection", None
        
        config = self.runner_tier_config
        
        # 🔥 FIX 8: If reclaim strength required but not met, allow exit
        if state.reclaim_strength_required and not state.reclaim_strength_met:
            return False, "Deep pullback without reclaim strength - exit allowed", None
        
        # 🔥 FIX 7: Check runner full exit exception
        if proposed_action == ExitAction.FULL_EXIT:
            allow_full_exit = self._check_runner_full_exit_exception(token_address, chart_analysis)
            if allow_full_exit:
                return False, "Runner full exit exception triggered (trendline break + no reclaim + volume)", None
        
        # PROVEN_WINNER protection: No full exit while ROI > 0
        if state.tier == RunnerTier.PROVEN_WINNER:
            if proposed_action == ExitAction.FULL_EXIT and current_roi > 0:
                return True, f"PROVEN_WINNER protection: No full exit while ROI > 0 (current: +{current_roi:.0f}%)", ExitAction.TP50
        
        # CONFIRMED_RUNNER protection: Block ALL full exits + percentage TPs
        # Only structural exits (trendline break + volume + no reclaim) allowed
        if state.tier == RunnerTier.CONFIRMED_RUNNER:
            if proposed_action == ExitAction.FULL_EXIT and current_roi > -20:
                return True, f"CONFIRMED_RUNNER protection: FULL EXIT BLOCKED (only catastrophic/structural allowed, ROI: +{current_roi:.0f}%)", ExitAction.TP25
            if proposed_action in [ExitAction.TP75, ExitAction.TP50, ExitAction.TP35]:
                if self._check_runner_full_exit_exception(token_address, chart_analysis):
                    return False, "", proposed_action
                else:
                    return True, f"CONFIRMED_RUNNER protection: STRUCTURAL EXITS ONLY (blocking {proposed_action.value})", ExitAction.HOLD
        
        # 🔥 FIX 3: MOON_CANDIDATE protection: Moon bag logic
        # T006 (Mar 2026): Moon bag exits ONLY on triple-confirmation:
        #   dominant_support broken AND trendline broken AND momentum collapse
        # User decision: strict triple-confirmation (liquidity is protected at gate level)
        if state.tier == RunnerTier.MOON_CANDIDATE and state.moon_bag_locked:
            # Calculate remaining position after accounting for sold portions
            remaining_position = 1.0 - state.position_sold_pct
            moon_bag_pct = state.moon_bag_percentage  # 15%

            if proposed_action == ExitAction.FULL_EXIT:
                # Check triple-confirmation before allowing FULL_EXIT on moon bag
                tl_broken = chart_analysis.get('bullish_trendline_broken', False)
                # Dominant support broken
                _mb_dom_structure = chart_analysis.get('dominant_structure', {})
                _mb_dom_sup = _mb_dom_structure.get('dominant_support', {}) if isinstance(_mb_dom_structure, dict) else {}
                _mb_dom_price = _mb_dom_sup.get('price', 0) if isinstance(_mb_dom_sup, dict) else 0
                _mb_strength = _mb_dom_sup.get('support_strength', 999) if isinstance(_mb_dom_sup, dict) else 999
                _mb_req = _mb_dom_sup.get('required_strength', 2.0) if isinstance(_mb_dom_sup, dict) else 2.0
                dom_sup_broken = (_mb_dom_price > 0 and current_price < _mb_dom_price * 0.97 and _mb_strength >= _mb_req)
                # Momentum collapse
                momentum_collapsed, collapse_reason = self._detect_momentum_collapse(chart_analysis)

                triple_confirmed = tl_broken and dom_sup_broken and momentum_collapsed

                if triple_confirmed:
                    logger.warning(f"🌙💀 [{token_name}] MOON BAG TRIPLE-CONFIRMATION: "
                                  f"TL broken={tl_broken}, dom_sup broken={dom_sup_broken}, "
                                  f"momentum_collapse={momentum_collapsed} → allowing full exit")
                    return False, "MOON_CANDIDATE: Triple-confirmation failure — moon bag exit allowed", None
                else:
                    logger.info(f"🌙 [{token_name}] MOON BAG ACTIVE: FULL_EXIT blocked — "
                               f"triple-confirmation not met (TL={tl_broken}, dom_sup={dom_sup_broken}, "
                               f"momentum_collapse={momentum_collapsed}) | {collapse_reason}")
                    return True, f"MOON_CANDIDATE protection: 15% moon bag — triple-confirmation required", ExitAction.TP75
            
            # For other exit actions, check if we'd go below moon bag threshold
            exit_pct_map = {
                ExitAction.TP75: 0.75, ExitAction.TP50: 0.50, 
                ExitAction.TP35: 0.35, ExitAction.TP25: 0.25, ExitAction.TP15: 0.15
            }
            exit_pct = exit_pct_map.get(proposed_action, 0)
            
            if exit_pct > 0:
                position_after_exit = remaining_position * (1 - exit_pct)
                if position_after_exit < moon_bag_pct:
                    # Would go below moon bag - convert to smaller exit or HOLD
                    max_safe_exit_pct = max(0, (remaining_position - moon_bag_pct) / remaining_position) if remaining_position > 0 else 0
                    if max_safe_exit_pct >= 0.50:
                        return True, f"MOON_CANDIDATE: Limited exit to preserve moon bag", ExitAction.TP50
                    elif max_safe_exit_pct >= 0.25:
                        return True, f"MOON_CANDIDATE: Limited exit to preserve moon bag", ExitAction.TP25
                    else:
                        return True, f"MOON_CANDIDATE: HOLD to preserve moon bag", ExitAction.HOLD
        
        return False, "Runner tier allows exit", None
    
    def _check_runner_full_exit_exception(
        self,
        token_address: str,
        chart_analysis: Dict[str, Any]
    ) -> bool:
        """
        🔥 FIX 7: Runner full exit exception (expert requirement)
        
        Even proven winners can be fully exited IF:
        - Trendline is broken
        - No reclaim within 3 candles
        - Volume is expanding on red candles
        
        This prevents riding winners into full round-trips.
        """
        config = self.runner_tier_config.get('allow_full_exit_if', {})
        
        # Check trendline broken
        trendline_broken = chart_analysis.get('bullish_trendline_broken', False)
        if not trendline_broken:
            return False
        
        # Check no reclaim (3+ candles below broken trendline)
        candles_below_trendline = chart_analysis.get('candles_below_trendline', 0) or 0
        no_reclaim_threshold = config.get('no_reclaim_candles', 3)
        if candles_below_trendline < no_reclaim_threshold:
            return False
        
        # Check volume expanding on red
        volume_expanding = chart_analysis.get('volume_expanding', False)
        recent_candles_red = chart_analysis.get('recent_candles_bearish', 0) or 0
        volume_on_red = volume_expanding and recent_candles_red >= 2
        
        if not volume_on_red:
            return False
        
        logger.warning(f"⚠️ Runner full exit exception triggered: trendline broken + {candles_below_trendline} candles below + volume expanding red")
        return True

    def _detect_momentum_collapse(self, chart_analysis: Dict[str, Any]) -> Tuple[bool, str]:
        """
        T006 (Mar 2026): Momentum Collapse Detector for moon bag exits.

        Three-condition confirmation required (all must be true):
          1. volume_falling:    last 5c avg volume < prior 5c avg by >30% (distribution drying up)
          2. range_shrinking:   candle high-low range shrinking 3 consecutive candles (energy leaving)
          3. lower_highs_forming: 2+ lower highs in last 6 candles (momentum ceiling dropping)

        Early warning (logged but not a hard condition):
          delta_volume:  last candle volume < 40% of 10-candle avg (early distribution signal)

        Returns: (collapse_confirmed: bool, reason: str)
        """
        try:
            candles = chart_analysis.get('candles', [])
            if not candles or len(candles) < 12:
                return False, "insufficient_data"

            closes = [c.get('close', 0) for c in candles if c.get('close', 0) > 0]
            highs = [c.get('high', c.get('close', 0)) for c in candles]
            lows = [c.get('low', c.get('close', 0)) for c in candles]
            volumes = [c.get('volume', 0) for c in candles]

            # Condition 1: Volume falling — last 5 vs prior 5
            vol_last5 = [v for v in volumes[-5:] if v > 0]
            vol_prior5 = [v for v in volumes[-10:-5] if v > 0]
            vol_avg_last = sum(vol_last5) / len(vol_last5) if vol_last5 else 0
            vol_avg_prior = sum(vol_prior5) / len(vol_prior5) if vol_prior5 else 1
            volume_falling = vol_avg_last < vol_avg_prior * 0.70  # 30% drop

            # Early warning: last candle volume vs 10-period avg
            recent_vols = [v for v in volumes[-11:-1] if v > 0]
            avg_vol_10 = sum(recent_vols) / len(recent_vols) if recent_vols else 1
            last_vol = volumes[-1] if volumes else 0
            delta_volume_early = last_vol < avg_vol_10 * 0.40

            # Condition 2: Range shrinking — 3 consecutive contracting candles
            recent_ranges = [abs(highs[i] - lows[i]) for i in range(-4, 0) if i < len(highs)]
            range_shrinking = (
                len(recent_ranges) >= 3 and
                recent_ranges[-1] < recent_ranges[-2] < recent_ranges[-3]
            )

            # Condition 3: Lower highs forming — 2+ lower highs in last 6 candles
            last6_highs = [highs[i] for i in range(-6, 0) if abs(i) <= len(highs)]
            lower_high_count = sum(1 for i in range(1, len(last6_highs)) if last6_highs[i] < last6_highs[i-1])
            lower_highs_forming = lower_high_count >= 2

            collapse_confirmed = volume_falling and range_shrinking and lower_highs_forming

            details = (f"vol_falling={volume_falling}({vol_avg_last:.0f}<{vol_avg_prior:.0f}), "
                      f"range_shrinking={range_shrinking}, "
                      f"lower_highs={lower_highs_forming}({lower_high_count}/5), "
                      f"delta_vol_early={delta_volume_early}")

            if collapse_confirmed:
                logger.warning(f"💀 [MOMENTUM COLLAPSE] Confirmed: {details}")
            elif delta_volume_early:
                logger.info(f"⚠️ [MOMENTUM COLLAPSE] Early warning (delta_vol): {details}")

            return collapse_confirmed, details

        except Exception as e:
            logger.debug(f"Momentum collapse detection error: {e}")
            return False, f"error: {e}"

    # =====================================================================
    # 🔥 Feb 6, 2026: BUCKET-BASED EXIT SYSTEM METHODS (Expert-Approved)
    # 40/40/20 position management with structure-driven exits
    # =====================================================================
    
    def _initialize_buckets(self, token_address: str, entry_volume: float = 0.0) -> PositionBuckets:
        config = self.bucket_config
        buckets = PositionBuckets(
            risk_off=BucketState(BucketType.RISK_OFF, config['risk_off_allocation']),
            trend_follow=BucketState(BucketType.TREND_FOLLOW, config['trend_follow_allocation']),
            moon_bag=BucketState(BucketType.MOON_BAG, config['moon_bag_allocation']),
            initialized=True,
            last_higher_high_time=time.time(),
            entry_avg_volume=entry_volume,
        )
        self.position_buckets[token_address] = buckets
        logger.info(f"🪣 BUCKETS INITIALIZED: Risk-Off 40% | Trend-Follow 40% | Moon Bag 20%")
        return buckets
    
    def _route_through_buckets(
        self, token_address: str, token_name: str,
        proposed_action: ExitAction, proposed_pct: float,
        current_roi: float, current_price: float,
        chart_analysis: Dict[str, Any], market_phase: str,
        buckets: PositionBuckets
    ) -> Tuple[ExitAction, float, str]:
        config = self.bucket_config
        
        if self._is_catastrophic_exit(proposed_action, chart_analysis):
            remaining = self._get_remaining_position_pct(buckets)
            self._mark_all_buckets_sold(buckets, current_roi, 'CATASTROPHIC')
            return ExitAction.FULL_EXIT, remaining, f'CATASTROPHIC: All buckets liquidated ({remaining:.0f}% remaining)'
        
        if buckets.risk_off.is_active:
            risk_off_tp = self._get_risk_off_tp_threshold(market_phase)
            
            if current_roi >= risk_off_tp:
                should_delay, delay_reason = self._should_delay_tp(current_roi, chart_analysis, market_phase)
                if should_delay:
                    logger.info(f"🚫 [{token_name}] {delay_reason} at ROI +{current_roi:.0f}%")
                    return ExitAction.HOLD, 0, f'RISK_OFF: TP delayed ({delay_reason})'
                
                buckets.risk_off.is_active = False
                buckets.risk_off.sold_pct = 1.0
                buckets.risk_off.sold_at_roi = current_roi
                buckets.risk_off.sold_at_time = time.time()
                buckets.risk_off.exit_reason = f'RISK_OFF TP at +{current_roi:.0f}% (threshold: +{risk_off_tp:.0f}%)'
                pct_to_sell = buckets.risk_off.allocation_pct * 100
                logger.info(f"🪣 [{token_name}] RISK-OFF SOLD: {pct_to_sell:.0f}% at +{current_roi:.0f}% ROI")
                return ExitAction.TP25, pct_to_sell, buckets.risk_off.exit_reason
            
            if current_roi <= config['risk_off_max_pullback']:
                buckets.risk_off.is_active = False
                buckets.risk_off.sold_pct = 1.0
                buckets.risk_off.sold_at_roi = current_roi
                buckets.risk_off.sold_at_time = time.time()
                buckets.risk_off.exit_reason = f'RISK_OFF STOP at {current_roi:.0f}% (max pullback: {config["risk_off_max_pullback"]}%)'
                pct_to_sell = buckets.risk_off.allocation_pct * 100
                logger.info(f"🪣 [{token_name}] RISK-OFF STOP-LOSS: {pct_to_sell:.0f}% at {current_roi:.0f}% ROI")
                return ExitAction.TP25, pct_to_sell, buckets.risk_off.exit_reason
        
        if buckets.trend_follow.is_active and not buckets.risk_off.is_active:
            if self._is_structural_exit(token_address, chart_analysis):
                buckets.trend_follow.is_active = False
                buckets.trend_follow.sold_pct = 1.0
                buckets.trend_follow.sold_at_roi = current_roi
                buckets.trend_follow.sold_at_time = time.time()
                buckets.trend_follow.exit_reason = f'TREND_FOLLOW structural exit at +{current_roi:.0f}%'
                pct_to_sell = buckets.trend_follow.allocation_pct * 100
                logger.info(f"🪣 [{token_name}] TREND-FOLLOW STRUCTURAL EXIT: {pct_to_sell:.0f}% at +{current_roi:.0f}% ROI")
                return ExitAction.TP25, pct_to_sell, buckets.trend_follow.exit_reason
            
            tl_hug = self._check_trendline_hug_failsafe(token_address, current_price, chart_analysis, buckets)
            if tl_hug:
                buckets.trend_follow.is_active = False
                buckets.trend_follow.sold_pct = 1.0
                buckets.trend_follow.sold_at_roi = current_roi
                buckets.trend_follow.sold_at_time = time.time()
                buckets.trend_follow.exit_reason = f'TREND_FOLLOW time failsafe: hugging TL {buckets.trendline_hug_candle_count} candles'
                pct_to_sell = buckets.trend_follow.allocation_pct * 100
                logger.info(f"🪣 [{token_name}] TREND-FOLLOW TIME FAILSAFE: {pct_to_sell:.0f}% at +{current_roi:.0f}% ROI")
                return ExitAction.TP25, pct_to_sell, buckets.trend_follow.exit_reason
            
            if current_roi <= config['trend_follow_max_pullback']:
                buckets.trend_follow.is_active = False
                buckets.trend_follow.sold_pct = 1.0
                buckets.trend_follow.sold_at_roi = current_roi
                buckets.trend_follow.sold_at_time = time.time()
                buckets.trend_follow.exit_reason = f'TREND_FOLLOW STOP at {current_roi:.0f}%'
                pct_to_sell = buckets.trend_follow.allocation_pct * 100
                logger.info(f"🪣 [{token_name}] TREND-FOLLOW STOP-LOSS: {pct_to_sell:.0f}% at {current_roi:.0f}% ROI")
                return ExitAction.TP25, pct_to_sell, buckets.trend_follow.exit_reason
            
            if proposed_action in [ExitAction.TP15, ExitAction.TP20, ExitAction.TP25, ExitAction.TP35, ExitAction.TP50, ExitAction.TP75]:
                logger.info(f"🪣 [{token_name}] TREND_FOLLOW: blocking {proposed_action.value} (non-structural, waiting for trendline break)")
                return ExitAction.HOLD, 0, f'TREND_FOLLOW: blocking {proposed_action.value} (non-structural)'
        
        if buckets.moon_bag.is_active and not buckets.trend_follow.is_active and not buckets.risk_off.is_active:
            stagnation = self._check_moon_bag_stagnation(token_address, chart_analysis, buckets)
            if stagnation:
                buckets.moon_bag.is_active = False
                buckets.moon_bag.sold_pct = 1.0
                buckets.moon_bag.sold_at_roi = current_roi
                buckets.moon_bag.sold_at_time = time.time()
                buckets.moon_bag.exit_reason = f'MOON_BAG stagnation exit at +{current_roi:.0f}%'
                pct_to_sell = buckets.moon_bag.allocation_pct * 100
                logger.info(f"🌙 [{token_name}] MOON BAG STAGNATION EXIT: {pct_to_sell:.0f}% at +{current_roi:.0f}% ROI")
                return ExitAction.TP15, pct_to_sell, buckets.moon_bag.exit_reason
            
            if proposed_action != ExitAction.HOLD and proposed_action != ExitAction.NO_ACTION and proposed_action != ExitAction.COOLDOWN:
                logger.info(f"🌙 [{token_name}] MOON_BAG: holding (only stagnation/catastrophic can exit)")
                return ExitAction.HOLD, 0, f'MOON_BAG: holding (only stagnation/catastrophic can exit)'
        
        return proposed_action, proposed_pct, 'BUCKET: no override'
    
    def _get_risk_off_tp_threshold(self, market_phase: str) -> float:
        config = self.bucket_config
        if market_phase == 'EXPANSION':
            return config['risk_off_tp_expansion']
        elif market_phase == 'DISTRIBUTION':
            return config['risk_off_tp_distribution']
        return config['risk_off_tp_default']
    
    def _is_structural_exit(self, token_address: str, chart_analysis: Dict[str, Any]) -> bool:
        return self._check_runner_full_exit_exception(token_address, chart_analysis)
    
    def _is_catastrophic_exit(self, proposed_action: ExitAction, chart_analysis: Dict[str, Any]) -> bool:
        if proposed_action == ExitAction.FULL_EXIT:
            reason = str(chart_analysis.get('exit_reason', ''))
            catastrophic_keywords = ['rug', 'honeypot', 'liquidity_collapse', 'CATASTROPHIC', 'RUG_DETECTED']
            if any(kw.lower() in reason.lower() for kw in catastrophic_keywords):
                return True
        security = chart_analysis.get('security_analysis', {})
        if isinstance(security, dict):
            if security.get('is_honeypot', False) or security.get('rug_detected', False):
                return True
        return False
    
    def _check_trendline_hug_failsafe(
        self, token_address: str, current_price: float,
        chart_analysis: Dict[str, Any], buckets: PositionBuckets
    ) -> bool:
        config = self.bucket_config
        bullish_tl_active, tl_level = self._check_bullish_trendline_active(chart_analysis)
        
        if not bullish_tl_active or tl_level <= 0:
            buckets.trendline_hug_candle_count = 0
            return False
        
        if current_price <= 0:
            return False
        
        proximity_pct = abs(current_price - tl_level) / tl_level * 100
        
        if proximity_pct <= config['trendline_hug_proximity_pct']:
            buckets.trendline_hug_candle_count += 1
            if buckets.trendline_hug_candle_count >= config['trendline_hug_max_candles']:
                logger.warning(f"⏰ TRENDLINE HUG FAILSAFE: {buckets.trendline_hug_candle_count} candles near TL without bounce")
                return True
        else:
            buckets.trendline_hug_candle_count = 0
        
        return False
    
    def _check_moon_bag_stagnation(
        self, token_address: str, chart_analysis: Dict[str, Any],
        buckets: PositionBuckets
    ) -> bool:
        config = self.bucket_config
        
        minutes_since_hh = (time.time() - buckets.last_higher_high_time) / 60 if buckets.last_higher_high_time > 0 else 0
        if minutes_since_hh < config['moon_bag_stagnation_minutes']:
            return False
        
        current_volume = chart_analysis.get('current_volume', 0) or 0
        entry_volume = buckets.entry_avg_volume
        if entry_volume > 0:
            volume_ratio = current_volume / entry_volume
            if volume_ratio < config['moon_bag_volume_collapse_ratio']:
                logger.warning(f"🌙 MOON BAG STAGNATION: No HH for {minutes_since_hh:.0f}min, volume {volume_ratio:.0%} of entry")
                return True
        elif minutes_since_hh >= config['moon_bag_stagnation_minutes'] * 1.5:
            logger.warning(f"🌙 MOON BAG STAGNATION (no volume data): No HH for {minutes_since_hh:.0f}min")
            return True
        
        return False
    
    def _get_remaining_position_pct(self, buckets: PositionBuckets) -> float:
        remaining = 0.0
        if buckets.risk_off.is_active:
            remaining += buckets.risk_off.allocation_pct * 100
        if buckets.trend_follow.is_active:
            remaining += buckets.trend_follow.allocation_pct * 100
        if buckets.moon_bag.is_active:
            remaining += buckets.moon_bag.allocation_pct * 100
        return remaining
    
    def _mark_all_buckets_sold(self, buckets: PositionBuckets, roi: float, reason: str):
        for bucket in [buckets.risk_off, buckets.trend_follow, buckets.moon_bag]:
            if bucket.is_active:
                bucket.is_active = False
                bucket.sold_pct = 1.0
                bucket.sold_at_roi = roi
                bucket.sold_at_time = time.time()
                bucket.exit_reason = reason
    
    def _detect_retest_state(
        self, token_address: str, token_name: str,
        current_price: float, chart_analysis: Dict[str, Any]
    ) -> RetestState:
        """
        Feb 9, 2026: RETEST STATE DETECTOR
        Detects when price is pulling back toward support/trendline in a healthy way.
        
        RETEST = Price moving toward trendline/support AND volume declining AND no lower-low close
        During RETEST: No exits, No TPs - only observe.
        """
        if token_address not in self.retest_states:
            self.retest_states[token_address] = RetestState()
        
        state = self.retest_states[token_address]
        candles = chart_analysis.get('candles', [])
        
        if not isinstance(candles, list) or len(candles) < 4:
            state.is_retesting = False
            return state
        
        bullish_tl_active, tl_level = self._check_bullish_trendline_active(chart_analysis)
        support_level = chart_analysis.get('nearest_support', 0) or chart_analysis.get('support_level', 0) or 0
        
        retest_target_level = 0.0
        retest_target_name = ''
        
        if bullish_tl_active and tl_level > 0:
            retest_target_level = tl_level
            retest_target_name = 'trendline'
            if support_level > 0 and abs(tl_level - support_level) / max(tl_level, 1) < 0.05:
                retest_target_name = 'both'
        elif support_level > 0:
            retest_target_level = support_level
            retest_target_name = 'support'
        
        if retest_target_level <= 0:
            state.is_retesting = False
            return state
        
        distance_above = (current_price - retest_target_level) / retest_target_level if retest_target_level > 0 else 999
        approaching = 0 <= distance_above <= 0.15
        
        not_crashed = current_price >= retest_target_level * 0.97
        
        last_candles = candles[-4:]
        volumes = [c.get('volume', 0) for c in last_candles if isinstance(c, dict)]
        volume_declining = False
        if len(volumes) >= 3:
            avg_early = sum(volumes[:2]) / 2 if volumes[:2] else 1
            latest = volumes[-1] if volumes else 0
            volume_declining = latest < avg_early * 0.85
        
        lows = [c.get('low', 0) for c in last_candles if isinstance(c, dict) and c.get('low', 0) > 0]
        no_lower_low = True
        if len(lows) >= 3:
            if lows[-1] < lows[-2] * 0.98:
                no_lower_low = False
        
        last_candle = candles[-1] if candles else {}
        is_red = last_candle.get('close', 0) < last_candle.get('open', 0) if isinstance(last_candle, dict) else False
        
        # 🆕 FIX 4 (Feb 20, 2026): Soften trendline retest detection
        # When touching a bullish trendline, we only need approach + not crashed
        # Volume declining and no-lower-low are bonuses, not requirements for TL touch
        is_tl_touch = (retest_target_name in ['trendline', 'both'] and 
                       approaching and not_crashed and 
                       distance_above <= 0.05)
        
        is_retest = is_tl_touch or (approaching and not_crashed and volume_declining and no_lower_low)
        
        if is_retest:
            if not state.is_retesting:
                state.is_retesting = True
                state.retest_started_at = time.time()
                state.retest_target = retest_target_name
                state.retest_level = retest_target_level
                state.candles_in_retest = 1
                logger.info(f"📐 [{token_name}] RETEST DETECTED: Pulling back to {retest_target_name} at {retest_target_level:.6f}")
                logger.info(f"   Volume declining: {volume_declining}, No lower-low: {no_lower_low}")
            else:
                state.candles_in_retest += 1
                logger.debug(f"📐 [{token_name}] RETEST continues: candle {state.candles_in_retest}/{state.max_retest_candles}")
            
            if state.candles_in_retest >= state.max_retest_candles:
                logger.warning(f"📐 [{token_name}] RETEST EXPIRED: {state.candles_in_retest} candles without bounce")
                state.is_retesting = False
        else:
            if state.is_retesting:
                if current_price > retest_target_level * 1.03:
                    logger.info(f"📐 [{token_name}] RETEST SUCCEEDED: Bounced above {retest_target_name}")
                else:
                    logger.info(f"📐 [{token_name}] RETEST ENDED: Conditions no longer met")
                state.is_retesting = False
                state.candles_in_retest = 0
        
        state.volume_declining = volume_declining
        state.no_lower_low = no_lower_low
        
        return state

    def _check_bullish_trendline_active(self, chart_analysis: Dict[str, Any], state=None) -> Tuple[bool, float]:
        """
        Feb 26, 2026: Enhanced with trendline memory (T002).
        If state is passed, previously confirmed trendlines are remembered even
        when chart refresh doesn't return them (prevents fake invalidation during retests).
        """
        diagonal = chart_analysis.get('diagonal_analysis', {})
        found_level = 0.0
        if isinstance(diagonal, dict) and diagonal.get('ascending_support'):
            trendline = diagonal['ascending_support']
            touches = trendline.get('touches', 0) if isinstance(trendline, dict) else 0
            if touches >= 2:
                current_value = trendline.get('current_value', 0) or trendline.get('expected_level', 0)
                if current_value > 0:
                    logger.debug(f"📐 Bullish TL active (diagonal): {touches} touches, level={current_value:.6f}")
                    if state is not None:
                        state._confirmed_tl_level = current_value
                        state._confirmed_tl_time = time.time()
                        state._confirmed_tl_margin_override = 0  # full-strength TL — use normal 6% margin
                    return True, current_value
                found_level = current_value
            elif touches == 1:
                # T004 (Mar 2026): MISSILE FIX — 1-touch trendline + rising lows = semi-confirmed TL
                # A single confirmed touch on the ascending_support + ≥2 higher lows in last 10 candles
                # activates TL memory with a tighter 4% margin (vs normal 6%).
                # This prevents premature "TL gone" signals after the first bounce.
                tl_level_1t = trendline.get('current_value', 0) or trendline.get('expected_level', 0) if isinstance(trendline, dict) else 0
                if tl_level_1t > 0:
                    _candles_10 = chart_analysis.get('candles', [])
                    if isinstance(_candles_10, list) and len(_candles_10) >= 3:
                        _lows_10 = [c.get('low', 0) for c in _candles_10[-10:] if isinstance(c, dict) and c.get('low', 0) > 0]
                        _hl_count = sum(1 for i in range(1, len(_lows_10)) if _lows_10[i] > _lows_10[i-1] * 0.998)
                        if _hl_count >= 2:
                            logger.info(f"📐 [TL SEMI-CONFIRMED] 1 touch + {_hl_count} higher lows → activating TL memory at {tl_level_1t:.8f} (4% margin)")
                            if state is not None:
                                state._confirmed_tl_level = tl_level_1t
                                state._confirmed_tl_time = time.time()
                                state._confirmed_tl_margin_override = 4.0  # T004: tighter margin for semi-confirmed TL
                            return True, tl_level_1t

        candles = chart_analysis.get('candles', [])
        if isinstance(candles, list) and len(candles) >= 5:
            lows = [c.get('low', 0) for c in candles[-6:] if isinstance(c, dict) and c.get('low', 0) > 0]
            if len(lows) >= 4:
                higher_low_count = sum(1 for i in range(1, len(lows)) if lows[i] > lows[i-1] * 0.995)
                if higher_low_count >= 3:
                    proxy_level = min(lows[-2:])
                    logger.debug(f"📐 Bullish TL active (proxy): {higher_low_count} higher-lows, proxy level={proxy_level:.6f}")
                    if state is not None:
                        state._confirmed_tl_level = proxy_level
                        state._confirmed_tl_time = time.time()
                    return True, proxy_level
        
        # Feb 26, 2026: Trendline Memory — if we had a confirmed trendline recently,
        # don't declare it gone just because one chart refresh didn't detect it.
        # This prevents AUTISM-style false "no trendline" during healthy retests.
        if state is not None:
            confirmed_level = getattr(state, '_confirmed_tl_level', 0)
            confirmed_time = getattr(state, '_confirmed_tl_time', 0)
            if confirmed_level > 0 and confirmed_time > 0:
                age_minutes = (time.time() - confirmed_time) / 60.0
                current_price = chart_analysis.get('current_price', 0) or confirmed_level
                if current_price > 0:
                    distance_pct = abs(current_price - confirmed_level) / current_price * 100
                    # T004 (Mar 2026): Use override margin from 1-touch semi-confirmed TL (4% tighter)
                    _margin_override = getattr(state, '_confirmed_tl_margin_override', 0)
                    memory_margin = _margin_override if _margin_override > 0 else max(6.0, distance_pct * 1.2)
                    if distance_pct <= memory_margin and age_minutes <= 30:
                        logger.info(f"📐 [TL MEMORY] Trendline preserved at {confirmed_level:.8f} "
                                    f"(retest, price within {distance_pct:.1f}%, margin={memory_margin:.1f}%, age={age_minutes:.1f}min)")
                        return True, confirmed_level
                    elif age_minutes > 30:
                        state._confirmed_tl_level = 0
                        state._confirmed_tl_time = 0
                        state._confirmed_tl_margin_override = 0
        
        return False, 0.0

    def _detect_compression_state(self, chart_analysis: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Feb 26, 2026 (T003): Detect market compression physics — range shrinking + rising support
        + stable resistance. Works for ascending triangles, wedges, flags, coils.
        
        Returns (is_compressing, reason_str).
        When True: MODE_B exits should be blocked (compression precedes breakout).
        Has a 15-minute timeout to prevent getting stuck in dead tokens.
        """
        candles = chart_analysis.get('candles', [])
        if not isinstance(candles, list) or len(candles) < 12:
            return False, "Insufficient candle data for compression check"
        
        try:
            recent = candles[-6:]
            older = candles[-12:-6]
            
            # --- Check 1: Range shrinking ---
            recent_ranges = []
            for c in recent:
                if isinstance(c, dict):
                    h = c.get('high', 0)
                    lo = c.get('low', 0)
                    if h > 0 and lo > 0:
                        recent_ranges.append(h - lo)
            
            older_ranges = []
            for c in older:
                if isinstance(c, dict):
                    h = c.get('high', 0)
                    lo = c.get('low', 0)
                    if h > 0 and lo > 0:
                        older_ranges.append(h - lo)
            
            if not recent_ranges or not older_ranges:
                return False, "No range data available"
            
            avg_recent_range = sum(recent_ranges) / len(recent_ranges)
            avg_older_range = sum(older_ranges) / len(older_ranges)
            
            if avg_older_range <= 0:
                return False, "Zero older range (data error)"
            
            range_ratio = avg_recent_range / avg_older_range
            range_shrinking = range_ratio < 0.65  # Recent range < 65% of older range
            
            if not range_shrinking:
                return False, f"Range not shrinking (ratio={range_ratio:.2f}, need <0.65)"
            
            # --- Check 2: Support rising (higher lows in recent candles) ---
            recent_lows = [c.get('low', 0) for c in recent if isinstance(c, dict) and c.get('low', 0) > 0]
            if len(recent_lows) < 3:
                return False, "Insufficient low data"
            
            higher_low_count = sum(1 for i in range(1, len(recent_lows)) if recent_lows[i] >= recent_lows[i-1] * 0.99)
            support_rising = higher_low_count >= 2  # At least 2 of 5 transitions are higher lows
            
            if not support_rising:
                return False, f"Support not rising (HL count={higher_low_count}, need >= 2)"
            
            # --- Check 3: Resistance stable (flat ceiling) ---
            recent_highs = sorted([c.get('high', 0) for c in recent if isinstance(c, dict) and c.get('high', 0) > 0], reverse=True)
            if len(recent_highs) >= 2:
                top_high = recent_highs[0]
                second_high = recent_highs[1]
                if top_high > 0:
                    resistance_spread = abs(top_high - second_high) / top_high * 100
                    resistance_stable = resistance_spread < 8.0  # Highs within 8% = stable ceiling
                else:
                    resistance_stable = True
            else:
                resistance_stable = True
            
            if not resistance_stable:
                return False, f"Resistance not stable (spread={resistance_spread:.1f}%)"
            
            reason = (f"COMPRESSION: range_ratio={range_ratio:.2f}, "
                      f"higher_lows={higher_low_count}, resistance_stable={resistance_stable}")
            return True, reason
            
        except Exception as e:
            logger.debug(f"Compression state detection error: {e}")
            return False, f"Error: {e}"
    
    def _pullback_proximity_classifier(self, current_price: float, chart_analysis: Dict[str, Any]) -> str:
        bullish_tl_active, tl_level = self._check_bullish_trendline_active(chart_analysis)
        
        support = chart_analysis.get('support_level', 0) or 0
        resistance = chart_analysis.get('resistance_level', 0) or 0
        
        support_ref = max(tl_level, support) if bullish_tl_active else support
        
        if support_ref <= 0 or resistance <= 0 or current_price <= 0:
            return 'UNKNOWN'
        
        dist_to_support = abs(current_price - support_ref) / current_price
        dist_to_resistance = abs(resistance - current_price) / current_price
        
        if dist_to_support < dist_to_resistance:
            return 'NEAR_SUPPORT'
        return 'NEAR_RESISTANCE'
    
    def _should_delay_tp(self, current_roi: float, chart_analysis: Dict[str, Any], market_phase: str) -> Tuple[bool, str]:
        if market_phase != 'EXPANSION':
            return False, 'Not in expansion'
        
        candles = chart_analysis.get('candles', [])
        if not isinstance(candles, list) or len(candles) < 3:
            return False, 'Insufficient candle data'
        
        last_3 = candles[-3:]
        current_green = last_3[-1].get('close', 0) > last_3[-1].get('open', 0)
        
        volumes = [c.get('volume', 0) for c in last_3]
        avg_prev = sum(volumes[:-1]) / max(len(volumes) - 1, 1)
        volume_rising = volumes[-1] > avg_prev * 1.2 if avg_prev > 0 else False
        
        highs = [c.get('high', 0) for c in last_3]
        making_highs = highs[-1] >= max(highs[:-1]) * 0.99 if highs[:-1] else False
        
        conditions = sum([current_green, volume_rising, making_highs])
        if conditions >= 2:
            return True, f'EXPANSION TP DELAY: {conditions}/3 pump signals (green={current_green}, vol_up={volume_rising}, new_high={making_highs})'
        return False, 'Expansion but weak pump signals'
    
    def _check_breakout_retest_grace(
        self,
        token_address: str,
        token_name: str,
        current_price: float,
        support_level: float,
        entry_context: str,
        tracking_state: Any,
        max_roi: float = 0.0,
    ) -> bool:
        """
        🔥 Mar 2026 (Task #8): BREAKOUT RETEST GRACE WINDOW

        After a BREAKOUT_ENTRY, a price dip back to the breakout support level
        is standard price action — the token is retesting the breakout zone as
        new support before continuing higher.  We must NOT exit during this
        retest window unless the collapse is severe.

        Returns True  → suppress the support-break exit (retest in progress)
        Returns False → allow normal exit logic to proceed

        Logic:
        1. Only applies to BREAKOUT_ENTRY context (not MOMENTUM or SUPPORT entries).
        2. Only active for the first 15 minutes of monitoring (monitoring_start_time).
        3. Breakout level was captured AT ENTRY TIME in evaluate() — not here.
           This method falls back to support_level only if not yet initialized.
        4. Requires max_roi > 0: confirms the token actually broke out (was above
           entry price) before falling back. Tokens that only go down from entry
           (immediate reversal) exit normally — no grace protection.
        5. Suppresses exit when current_price is 0–20% below breakout_level.
        6. Genuine breakdown (>20% below) still triggers exit normally.
        7. After 15-minute window expires → no more suppression.
        """
        if entry_context != 'BREAKOUT_ENTRY':
            return False

        # Fix 2: Gate on confirmed prior breakout. If price never rose above entry
        # (max_roi <= 0), the token immediately reversed — no retest suppression.
        if max_roi <= 0:
            return False

        # Determine elapsed time since monitoring started
        monitoring_start = None
        if hasattr(tracking_state, 'monitoring_start_time'):
            monitoring_start = tracking_state.monitoring_start_time
        elif isinstance(tracking_state, dict):
            monitoring_start = tracking_state.get('monitoring_start_time')

        if monitoring_start is None:
            return False

        elapsed_minutes = (time.time() - monitoring_start) / 60.0
        if elapsed_minutes > 15.0:
            return False  # Window expired — normal logic resumes

        # Get grace state (should already be initialized by evaluate() at entry time)
        grace = self.breakout_retest_states.get(token_address)
        if grace is None or not grace.initialized:
            # Fallback: initialize here if evaluate() missed it (e.g. non-BREAKOUT entry
            # that later acquired BREAKOUT context)
            if support_level <= 0:
                return False
            if token_address not in self.breakout_retest_states:
                self.breakout_retest_states[token_address] = BreakoutRetestGraceState()
            grace = self.breakout_retest_states[token_address]
            if not grace.initialized:
                grace.breakout_level = float(support_level)
                grace.initialized = True
                logger.debug(
                    f"📐 [{token_name}] BREAKOUT_RETEST_GRACE: Fallback — capturing "
                    f"breakout level at {support_level:.8f}"
                )

        if grace.breakout_level <= 0:
            return False

        # Measure how far below the breakout level price has fallen
        pct_below = (grace.breakout_level - current_price) / grace.breakout_level * 100

        if 0 < pct_below <= 20.0:
            logger.info(
                f"📐 [{token_name}] BREAKOUT_RETEST_GRACE: Suppressing exit — "
                f"price {pct_below:.1f}% below breakout level {grace.breakout_level:.8f} "
                f"(≤20%, within 15-min window, {elapsed_minutes:.1f} min elapsed, "
                f"peak_roi=+{max_roi:.1f}%) → HOLD (retest, not breakdown)"
            )
            return True  # Suppress exit
        else:
            if pct_below > 20.0:
                logger.warning(
                    f"📐 [{token_name}] BREAKOUT_RETEST_GRACE: NOT suppressing — "
                    f"price {pct_below:.1f}% below breakout level (>20% = genuine breakdown)"
                )
            return False

    def _check_support_break_grace_period(
        self,
        token_address: str,
        token_name: str,
        current_price: float,
        support_level: float,
        market_phase: str,
        candles: List[Dict[str, Any]],
        avg_volume: float
    ) -> Tuple[bool, str]:
        """
        🔥 FIX 1 & 5: Support Break Grace Period with Volume Confirmation
        
        Don't exit immediately on support break - require confirmation:
        - EXPANSION: 2 consecutive closes below support
        - DISTRIBUTION: 3 consecutive closes below support
        
        Also requires HIGH VOLUME (>= 1.5x avg) on breakdown candles.
        Low-volume breaks are likely fake breakdowns.
        
        Returns: (exit_confirmed, reason)
        """
        config = self.support_break_grace_config
        
        # Get required candles based on phase
        candles_required = config['candles_by_phase'].get(market_phase, 3)
        volume_multiplier = config['volume_confirmation_multiplier']
        
        # Check if price is below support
        is_below_support = current_price < support_level * 0.98  # 2% tolerance
        
        # Get or create grace state
        if token_address not in self.support_break_grace_states:
            self.support_break_grace_states[token_address] = SupportBreakGraceState()
        grace_state = self.support_break_grace_states[token_address]
        
        if is_below_support:
            # Initialize break state if not already started
            if grace_state.break_level == 0:
                grace_state.break_started_at = time.time()
                grace_state.break_level = support_level
                grace_state.avg_volume_at_break = avg_volume
                grace_state.consecutive_closes_below = 0
                grace_state.high_volume_break_candles = 0
                logger.info(f"🔴 [{token_name}] Support break detected at {support_level:.8f} - Starting grace period ({candles_required} candles required)")
            
            # Increment consecutive closes below support
            grace_state.consecutive_closes_below += 1
            
            # 🔥 FIX 5: Check volume confirmation
            if candles and len(candles) > 0:
                latest_volume = candles[-1].get('volume', candles[-1].get('v', 0)) or 0
                if avg_volume > 0 and latest_volume >= avg_volume * volume_multiplier:
                    grace_state.high_volume_break_candles += 1
                    logger.debug(f"📊 [{token_name}] High-volume breakdown candle: {latest_volume:.0f} >= {avg_volume * volume_multiplier:.0f}")
            
            # Check if exit is confirmed
            has_enough_closes = grace_state.consecutive_closes_below >= candles_required
            has_volume_confirmation = grace_state.high_volume_break_candles >= 1  # At least 1 high-volume candle
            
            if has_enough_closes and has_volume_confirmation:
                reason = f"Support break CONFIRMED: {grace_state.consecutive_closes_below} closes below + volume confirmation"
                logger.warning(f"🛑 [{token_name}] {reason}")
                # Reset grace state
                self.support_break_grace_states[token_address] = SupportBreakGraceState()
                return True, reason
            elif has_enough_closes and not has_volume_confirmation:
                reason = f"Support break ({grace_state.consecutive_closes_below} closes) but LOW VOLUME - likely fake breakdown, HOLDING"
                logger.info(f"🟡 [{token_name}] {reason}")
                return False, reason
            else:
                reason = f"Support break grace period: {grace_state.consecutive_closes_below}/{candles_required} closes"
                logger.debug(f"⏳ [{token_name}] {reason}")
                return False, reason
        else:
            # Price reclaimed support - reset grace state
            if grace_state.break_level > 0:
                logger.info(f"🟢 [{token_name}] Support RECLAIMED - grace period reset")
                self.support_break_grace_states[token_address] = SupportBreakGraceState()
            return False, "Price above support"
    
    def _get_adjusted_pullback_tolerance(
        self,
        token_address: str,
        entry_price: float,
        nearest_support: float
    ) -> float:
        """
        🔥 FIX 4: Calculate adjusted pullback tolerance based on distance to support.
        
        Formula (expert-approved with cap):
        extra_tolerance = min(air_beneath_pct * 0.4, 12%)
        adjusted_tolerance = base_tolerance + extra_tolerance
        """
        config = self.distance_to_support_config
        base_tolerance = config['base_tolerance']
        
        if nearest_support <= 0 or entry_price <= 0:
            return base_tolerance
        
        # Calculate air beneath (distance from entry to support)
        air_beneath_pct = ((entry_price - nearest_support) / entry_price) * 100
        
        if air_beneath_pct <= 0:
            return base_tolerance
        
        # Apply capped tolerance scaling
        extra_tolerance = min(
            air_beneath_pct * config['air_tolerance_multiplier'],
            config['max_extra_tolerance']
        )
        
        adjusted_tolerance = base_tolerance + extra_tolerance
        
        logger.debug(f"📏 Adjusted tolerance: base {base_tolerance}% + extra {extra_tolerance:.1f}% (air: {air_beneath_pct:.1f}%) = {adjusted_tolerance:.1f}%")
        
        return adjusted_tolerance
    
    def _get_phase_aware_tp_config(
        self,
        token_address: str,
        market_phase: str
    ) -> Optional[Dict[str, Any]]:
        """
        🔥 FIX 6: Get TP configuration based on market phase with runner tier override.
        
        Hierarchy: Runner Tier > Market Phase > Generic
        
        Returns TP config with TP1, TP2, TP3 levels and whether TP3 is enabled.
        """
        # Check for runner tier override first (FIX 2)
        runner_state = self.runner_states.get(token_address)
        
        if runner_state and runner_state.tier in [RunnerTier.CONFIRMED_RUNNER, RunnerTier.MOON_CANDIDATE]:
            tier_override = self.runner_tier_tp_overrides.get(runner_state.tier.value)
            if tier_override:
                # Return phase config but with tier modifications
                phase_config = self.phase_aware_tp_config.get(market_phase)
                if phase_config:
                    modified_config = phase_config.copy()
                    modified_config['TP3_enabled'] = tier_override.get('tp3_enabled', True)
                    modified_config['exit_mode'] = tier_override.get('exit_mode', 'NORMAL')
                    modified_config['tier_override'] = runner_state.tier.value
                    return modified_config
        
        # Otherwise return phase-based config
        return self.phase_aware_tp_config.get(market_phase)
    
    def _create_result(
        self,
        decision: LayerDecision,
        layer_decisions: List[LayerDecision],
        token_address: Optional[str] = None,
        current_roi: float = 0.0,
        chart_analysis: Optional[Dict[str, Any]] = None
    ) -> LayeredExitResult:
        """
        Create final result from a triggered layer decision.
        
        🔥 Feb 5, 2026: Now applies runner tier protection (FIX 2, 3, 7)
        before returning exit decisions.
        """
        percent_map = {
            ExitAction.TP15: 15,
            ExitAction.TP20: 20,
            ExitAction.TP25: 25,
            ExitAction.TP35: 35,
            ExitAction.TP50: 50,
            ExitAction.TP75: 75,
            ExitAction.FULL_EXIT: 100,
            ExitAction.HOLD: 0,
            ExitAction.NO_ACTION: 0,
            ExitAction.COOLDOWN: 0,
            ExitAction.TP_DYNAMIC: getattr(decision, 'exit_percent', 28) or 28,  # T001: dynamic — use whatever score computed
        }
        
        final_action = decision.action
        final_reason = decision.reason
        final_signals = decision.signals_fired.copy() if decision.signals_fired else []
        
        # Define exit actions that trigger runner protection (all non-hold actions)
        exit_actions = [
            ExitAction.FULL_EXIT, ExitAction.TP75, ExitAction.TP50,
            ExitAction.TP35, ExitAction.TP25, ExitAction.TP20, ExitAction.TP15,
            ExitAction.TP_DYNAMIC,  # T001: dynamic TP is also an exit action
        ]
        
        # 🔥 Feb 5, 2026: Apply runner tier protection (FIX 2, 3, 7)
        # Applies to ALL exit actions - moon bag ignores ALL normal exit logic
        if token_address and final_action in exit_actions:
            runner_state = self.runner_states.get(token_address)
            if runner_state and runner_state.tier != RunnerTier.NONE:
                chart = chart_analysis or {}
                should_block, block_reason, modified_action = self._check_runner_tier_protection(
                    token_address, 
                    f"{token_address[:8]}...",  # Token name fallback
                    current_roi,
                    final_action,
                    chart
                )
                
                if should_block and modified_action:
                    logger.info(f"🛡️ Runner tier protection: {final_action.value} → {modified_action.value} ({block_reason})")
                    final_signals.append(f"RUNNER_PROTECTION: {block_reason}")
                    final_action = modified_action
                    final_reason = f"{final_reason} → Modified by {block_reason}"
        
        # 🔥 Feb 5, 2026: Update position_sold_pct when exits are taken
        # This is critical for moon bag floor enforcement
        if token_address and final_action in exit_actions:
            runner_state = self.runner_states.get(token_address)
            if runner_state:
                exit_pct = percent_map.get(final_action, 0) / 100.0
                remaining_before = 1.0 - runner_state.position_sold_pct
                sold_amount = remaining_before * exit_pct
                runner_state.position_sold_pct += sold_amount
                logger.debug(f"📊 Position tracking: Sold {sold_amount*100:.1f}%, total sold now {runner_state.position_sold_pct*100:.1f}%")
        
        # =====================================================================
        # Feb 19, 2026: REGIME GUARD ENFORCEMENT (Replaces bucket system)
        # All exits must pass regime guard approval. During EXPANSION,
        # exits are blocked unless structural breakdown confirmed.
        # SELL = 100% always. No more partial bucket exits.
        # =====================================================================
        if token_address and hasattr(self, '_current_regime_permissions'):
            regime_perm = self._current_regime_permissions.get(token_address)
            if regime_perm and final_action in exit_actions:
                from regime_guard import RegimePermissionLevel
                
                if regime_perm.permission_level == RegimePermissionLevel.BLOCK_EXITS:
                    is_tp_action = final_action in [ExitAction.TP15, ExitAction.TP20, ExitAction.TP25, ExitAction.TP35, ExitAction.TP50, ExitAction.TP75, ExitAction.TP_DYNAMIC]
                    
                    if is_tp_action and not regime_perm.allow_tp:
                        logger.warning(f"🛡️ REGIME GUARD BLOCKED TP: {final_action.value} blocked during {regime_perm.market_phase} (pullback/cooldown)")
                        final_action = ExitAction.HOLD
                        final_reason = f"REGIME GUARD: TP blocked during expansion pullback/cooldown | Original: {final_reason}"
                        final_signals.append(f"REGIME_BLOCK: TP blocked in {regime_perm.market_phase}")
                    elif is_tp_action and regime_perm.allow_tp:
                        logger.info(f"✅ REGIME GUARD: TP {final_action.value} allowed (expansion, no pullback)")
                        if REGIME_GUARD_AVAILABLE and regime_guard_instance:
                            regime_guard_instance.activate_tp_cooldown(token_address, token_address[:8])
                    elif not is_tp_action:
                        logger.warning(f"🛡️ REGIME GUARD BLOCKED EXIT: {final_action.value} blocked during {regime_perm.market_phase} ({', '.join(regime_perm.reasons[:1])})")
                        final_action = ExitAction.HOLD
                        final_reason = f"REGIME GUARD: Exit blocked during expansion | {', '.join(regime_perm.reasons[:1])}"
                        final_signals.append(f"REGIME_BLOCK: {regime_perm.market_phase}")
                
                elif regime_perm.permission_level == RegimePermissionLevel.ALLOW_WITH_CONFIRMATION:
                    logger.info(f"⚠️ REGIME GUARD: Exit {final_action.value} allowed with caution ({regime_perm.market_phase})")
                    final_signals.append(f"REGIME_CAUTION: {regime_perm.market_phase}")
        
        # Feb 19, 2026: SELL = 100% always (no more bucket partial exits)
        # When the bot says sell, it sells everything
        if final_action == ExitAction.FULL_EXIT:
            final_pct_override = 100
        elif final_action in [ExitAction.TP15, ExitAction.TP20, ExitAction.TP25, ExitAction.TP35, ExitAction.TP50, ExitAction.TP75]:
            final_pct_override = percent_map.get(final_action, 15)
        elif final_action == ExitAction.TP_DYNAMIC:
            # T001: Use the dynamic exit_percent computed by _compute_momentum_score
            final_pct_override = percent_map.get(ExitAction.TP_DYNAMIC, 28)
        else:
            final_pct_override = 0
        
        # 🔥 Jan 17, 2026: Get stop_mode for trade outcome aggregation
        stop_mode_str = None
        if token_address:
            stop_mode = self.token_stop_modes.get(token_address)
            if stop_mode:
                stop_mode_str = stop_mode.value
        
        final_pct = final_pct_override if 'final_pct_override' in dir() else percent_map.get(final_action, 0)
        
        return LayeredExitResult(
            action=final_action,
            percent_to_exit=final_pct,
            layer_triggered=decision.layer,
            reason=final_reason,
            signals=final_signals,
            hold_blocked=decision.bypass_hold,
            hold_block_reasons=["Layer bypassed HOLD"] if decision.bypass_hold else [],
            layer_decisions=layer_decisions,
            stop_mode=stop_mode_str,
            bucket_status=None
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
                elif decision.action in [ExitAction.TP15, ExitAction.TP20, ExitAction.TP25, ExitAction.TP35, ExitAction.TP50, ExitAction.TP75]:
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
