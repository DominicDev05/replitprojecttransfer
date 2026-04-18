"""
Token Tracking State Management for Take-Profit and Sell Signals

This module handles the persistent state of tokens being monitored after buy signals,
including take-profit levels, monitoring rules, and lifecycle management.
"""

import json
import os
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from enum import Enum
import logging

logger = logging.getLogger(__name__)

class MonitoringStatus(Enum):
    ACTIVE = "ACTIVE"
    STOPPED = "STOPPED"

class StopReason(Enum):
    SELL_SIGNAL = "SELL_SIGNAL"
    MAX_TAKE_PROFITS = "MAX_TAKE_PROFITS"  # 3 TP signals reached
    TIME_EXPIRED = "TIME_EXPIRED"  # 72 hours passed
    NO_ACTIVITY = "NO_ACTIVITY"  # Bot decided to stop due to lack of movement
    MANUAL_STOP = "MANUAL_STOP"
    ERROR = "ERROR"
    SAFETY_FILTER_BLOCK = "SAFETY_FILTER_BLOCK"  # Token now fails safety filters - stop monitoring

@dataclass
class TakeProfitLevel:
    """Individual take-profit level configuration"""
    level: int  # 1, 2, or 3
    target_price: float
    target_multiplier: float  # e.g., 2.5x, 5.0x, 8.0x
    hit: bool = False
    hit_time: Optional[float] = None

@dataclass
class TrackingState:
    """Persistent state for monitoring a token after buy signal"""
    
    # Token identification
    address: str
    symbol: str
    name: str
    
    # Entry information
    entry_time: float  # Unix timestamp
    entry_price: float
    entry_market_cap: int
    
    # Enhanced AI learning context
    entry_liquidity: int = 0
    chart_momentum: str = "neutral"  # bullish/neutral/bearish
    social_strength: int = 50  # 0-100 score
    conviction_score: int = 8  # conviction score used for signal
    signal_type: str = "UNKNOWN"  # SNIPER, EARLY_ENTRY, LEARNING, etc.
    signal_category: str = "UNKNOWN"  # 🔥 Dec 2, 2025: DATA_COLLECTION, CONVICTION_LEARNING, INSUFFICIENT_DATA_COLLECTION, etc.
    ai_confidence: float = 0  # AI confidence percentage (0-100)
    
    # Monitoring state
    status: MonitoringStatus = MonitoringStatus.ACTIVE
    monitoring_deadline: float = 0  # Unix timestamp (entry + 72h)
    
    # Session tracking (prevents stale signal checks)
    monitoring_session_id: str = ""  # UUID for this monitoring session
    monitoring_session_start_time: float = 0  # Unix timestamp when session started
    
    # Price tracking
    max_price_seen: float = 0
    current_price: float = 0
    last_price_update: float = 0
    
    # ATH (All-Time High) Tracking
    ath_price: float = 0  # All-time high price
    ath_timestamp: float = 0  # When ATH was hit
    ath_market_cap: int = 0  # Market cap at ATH
    
    # Market cap tracking (for AI decisions and telegram signals)
    current_market_cap: int = 0
    max_market_cap: int = 0  # Track peak market cap for accurate ROI/drawdown calculations
    
    # Liquidity tracking (for rug pull detection)
    current_liquidity: int = 0  # Current liquidity updated each monitoring cycle
    
    # Take-profit configuration
    take_profit_levels: Optional[List[TakeProfitLevel]] = None
    take_profits_hit: int = 0
    
    # Risk management
    trailing_stop_pct: float = 15.0  # % retracement from high to trigger TP
    hard_stop_pct: float = 100.0     # % loss to trigger sell signal (DISABLED - AI makes ALL exit decisions)
    
    # Signal tracking
    last_signal_time: float = 0
    signals_sent: Optional[List[str]] = None  # Track what signals were sent
    tp_signals_count: int = 0  # Count of TP signals sent (no hard cap — monitoring ends at 100% sold)
    total_sold_pct: float = 0.0  # T005 (Mar 2026): Cumulative % of position sold (0.0–100.0). Monitoring ends when this hits 100.
    tp_fires_count: int = 0  # T002 (Mar 2026): Count of TP levels fired (0-5). Guards dynamic TP to prevent re-firing same level regardless of amount taken.
    worst_drawdown_pct: float = 0.0  # Track worst drawdown from entry for learning classification
    last_ai_decision_time: float = 0  # Track last AI exit decision to avoid spam
    
    # Monitoring control flags
    _should_stop_monitoring: bool = False  # Private flag to force stop monitoring loop
    position_fully_closed: bool = False  # Feb 26, 2026: Set True when 100% SELL fires — hard-stops all further signals

    # Macro Timeframe Filter (Mar 2026)
    macro_trend: str = "NEUTRAL"          # "BULLISH" / "NEUTRAL" / "BEARISH" — from 5m OHLCV
    macro_trend_reason: str = ""          # Human-readable reason from detect_macro_trend()
    macro_trend_last_update: float = 0    # Unix timestamp of last 5m OHLCV fetch
    
    # Feb 26, 2026: Position Confidence Tier (LOW / MEDIUM / HIGH) — drives exit sensitivity
    position_confidence: str = "MEDIUM"  # Derived from conviction score + entry structure quality
    
    ai_tp_mode: str = "SWING"  # Apr 2026: AI-selected TP mode (SCALP/SWING/RUNNER) — set at entry
    runner_breakeven_active: bool = False  # Apr 2026: True after RUNNER TP1 fires — 0% breakeven stop
    breakout_entry_resistance: float = 0  # Apr 2026: Resistance level at entry (for breakout failure detection)
    stagnation_checked: bool = False  # Apr 2026: True after stagnation exit fires (single-fire)
    peak_roi_pct: float = 0.0  # Apr 2026: Highest ROI seen during position (for stagnation check)
    time_pressure_partial_taken: bool = False  # Apr 2026: True after 90min time pressure partial fires

    # ============================================================
    # CHART-ANCHORED TP SYSTEM (Apr 17, 2026)
    # See expert_review_apr17_part7 + part8.
    # Gated by env var USE_CHART_ANCHORED_TP — when off, all fields stay default.
    # tp_zones is the flat dict from chart_resistance_detector.tp_selection_to_state_dict()
    # ============================================================
    tp_zones: Optional[Dict[str, Any]] = None     # {tp1_price, tp1_strength, tp2_price, ..., use_failsafe, ...}
    tp1_fired: bool = False                       # Chart-anchored TP1 has fired
    tp1_fire_roi: float = 0.0                     # ROI at TP1 fire (for trail floor)
    tp1_fire_time: float = 0.0                    # Unix timestamp at TP1 fire
    tp2_fired: bool = False                       # Chart-anchored TP2 has fired
    tp2_fire_time: float = 0.0                    # Unix timestamp at TP2 fire
    runner_promoted: bool = False                 # Phase 2: SWING→RUNNER promotion fired
    runner_promotion_time: float = 0.0            # Unix timestamp at promotion
    runner_promotion_signals: Optional[Dict[str, Any]] = None  # Audit dict for promotion trigger
    recent_5m_candles: Optional[List[Dict[str, Any]]] = None   # Ring buffer (last ~30 candles) for reaction analysis
    
    # 🔧 Jan 21, 2026: FAILSAFE ordering guard - MODE must evaluate before FAILSAFE can fire
    mode_evaluated_this_tick: bool = False  # Reset at start of each monitoring cycle
    current_stop_mode: str = "MODE_B_SOFT"  # Last known stop mode from LayeredExitSystem
    
    # Stop tracking
    stop_reason: Optional[StopReason] = None
    stop_time: Optional[float] = None
    final_price: Optional[float] = None
    final_roi_pct: Optional[float] = None
    
    # ROI Velocity Tracking (for Exit AI improvements)
    roi_history: Optional[List[Dict[str, float]]] = None  # List of {timestamp, roi} snapshots
    
    # Context-Aware TP Scheduler Fields (Nov 2025 - Context-driven TPs)
    context_at_tp1: Optional[Dict[str, Any]] = None  # Chart context snapshot when TP1 fired
    context_at_tp2: Optional[Dict[str, Any]] = None  # Chart context snapshot when TP2 fired
    bearishness_at_tp1: int = 0  # Bearishness score (0-10) when TP1 fired
    highest_price_since_tp1: float = 0  # Track highest price after TP1 for TP2 new-high detection
    highest_price_since_tp2: float = 0  # Track highest price after TP2 for TP3 decisions
    price_at_tp1: float = 0  # Price when TP1 fired (for recovery detection)
    last_tp_time: float = 0  # Timestamp of last TP (for stagnation detection)
    entry_volume_profile: str = "moderate"  # Volume profile at entry (for activity decline detection)
    last_volume_profile: str = "moderate"  # Last known volume profile (for divergence detection)
    
    # 🔥 FIX Jan 3, 2026: Track support levels for real-time break detection
    # Fixes Kurumi, whitepaper where support break was not detected due to cached data
    last_known_support_level: float = 0  # Lock the support level when price was above it
    support_was_above: bool = False  # Track if we were above support (for break detection)
    support_break_detected: bool = False  # Flag to prevent re-triggering
    consumed_resistance_levels: Optional[List[float]] = None  # Resistances where TP was already fired
    
    # ============================================================
    # CONFLUENCE EXIT SYSTEM (Dec 29, 2025)
    # Proactive TA-based exits instead of reactive ATH dump
    # ============================================================
    fib_targets: Optional[Dict[str, float]] = None  # {ext_127: price, ext_161: price, ext_261: price} set at entry
    last_confluence_score: float = 0  # Last calculated confluence exit score (0-100)
    last_confluence_breakdown: Optional[Dict[str, Any]] = None  # Detailed signal breakdown
    pattern_state: str = "none"  # none, pennant_forming, flag_forming, triangle_forming, breakout
    pattern_measured_target: float = 0  # TP target calculated from pattern (flagpole projection)
    tp_cooldown_until: float = 0  # Unix timestamp - prevent rapid-fire TPs
    last_tp_roi: float = 0  # ROI when last TP was taken (prevent taking next TP at lower price)
    last_tp_market_cap: float = 0  # Market cap when last TP was taken
    
    # ============================================================
    # EXHAUSTION EXIT SYSTEM (Jan 4, 2026) - ANTICIPATORY EXITS
    # Sell INTO strength, not AFTER weakness
    # Expert diagnosis: Previous system only reacted after damage was done
    # ============================================================
    exhaustion_tp_fired: bool = False  # Single-fire flag - exhaustion TP only fires ONCE per token
    velocity_history: Optional[List[Dict[str, float]]] = None  # [{timestamp, roi, price_slope}] for deceleration detection
    previous_price_slope: float = 0  # Store previous slope for relative deceleration check
    session_high_price: float = 0  # Session high for ATH proximity detection
    session_high_timestamp: float = 0  # When session high was hit
    last_rsi_value: float = 50  # Track RSI for flattening detection
    rsi_was_high: bool = False  # Track if RSI was previously high (for divergence)
    
    def __post_init__(self):
        """Initialize default values after creation"""
        if self.monitoring_deadline == 0:
            self.monitoring_deadline = self.entry_time + (72 * 3600)  # 72 hours
        
        if self.max_price_seen == 0:
            self.max_price_seen = self.entry_price
            
        if self.current_price == 0:
            self.current_price = self.entry_price
            
        if self.last_price_update == 0:
            self.last_price_update = self.entry_time
        
        # Initialize ATH to entry values
        if self.ath_price == 0:
            self.ath_price = self.entry_price
        if self.ath_timestamp == 0:
            self.ath_timestamp = self.entry_time
        if self.ath_market_cap == 0:
            self.ath_market_cap = self.entry_market_cap
            
        # Initialize current market cap to entry market cap if not set
        if self.current_market_cap == 0:
            self.current_market_cap = self.entry_market_cap
            
        # Initialize max market cap to entry market cap if not set
        if self.max_market_cap == 0:
            self.max_market_cap = self.entry_market_cap
            
        if self.signals_sent is None:
            self.signals_sent = []
            
        if self.take_profit_levels is None:
            self.take_profit_levels = []
            
        if self.roi_history is None:
            self.roi_history = []
        
        # Initialize confluence exit system fields
        if self.fib_targets is None:
            self.fib_targets = {}
        if self.last_confluence_breakdown is None:
            self.last_confluence_breakdown = {}
        
        # 🔥 FIX Jan 3, 2026: Initialize consumed_resistance_levels list
        if self.consumed_resistance_levels is None:
            self.consumed_resistance_levels = []
    
    @property
    def current_roi_pct(self) -> float:
        """Calculate current ROI percentage using market cap (more reliable for elastic-supply tokens)"""
        if self.entry_market_cap == 0:
            return 0.0
        return ((self.current_market_cap - self.entry_market_cap) / self.entry_market_cap) * 100
    
    @property
    def max_roi_pct(self) -> float:
        """Calculate maximum ROI seen using market cap"""
        if self.entry_market_cap == 0:
            return 0.0
        return ((self.max_market_cap - self.entry_market_cap) / self.entry_market_cap) * 100
    
    @property
    def drawdown_from_peak_pct(self) -> float:
        """Calculate current drawdown from peak using market cap"""
        if self.max_market_cap == 0:
            return 0.0
        return ((self.max_market_cap - self.current_market_cap) / self.max_market_cap) * 100
    
    @property
    def ath_roi_pct(self) -> float:
        """Calculate ATH ROI percentage"""
        if self.entry_market_cap == 0 or self.ath_market_cap == 0:
            return 0.0
        return ((self.ath_market_cap - self.entry_market_cap) / self.entry_market_cap) * 100
    
    @property
    def dump_from_ath_pct(self) -> float:
        """Calculate dump percentage from ATH"""
        if self.ath_market_cap == 0:
            return 0.0
        return ((self.ath_market_cap - self.current_market_cap) / self.ath_market_cap) * 100
    
    @property
    def time_since_ath_minutes(self) -> float:
        """Calculate minutes since ATH was hit"""
        if self.ath_timestamp == 0:
            return 0.0
        return (time.time() - self.ath_timestamp) / 60
    
    @property
    def is_dumping_from_ath(self) -> bool:
        """Detect if token is dumping from ATH (>15% dump in < 10 minutes)"""
        dump_pct = self.dump_from_ath_pct
        time_since_ath = self.time_since_ath_minutes
        
        # Rapid dump: >15% down from ATH within 10 minutes
        if dump_pct > 15 and time_since_ath < 10:
            return True
        
        # Severe dump: >25% down from ATH within 30 minutes
        if dump_pct > 25 and time_since_ath < 30:
            return True
        
        return False
    
    @property
    def is_expired(self) -> bool:
        """Check if monitoring period has expired"""
        return time.time() > self.monitoring_deadline
    
    @property
    def should_stop_monitoring(self) -> bool:
        """Check if monitoring should stop based on rules or manual flag"""
        # Check manual stop flag first
        if self._should_stop_monitoring:
            return True
        if self.status == MonitoringStatus.STOPPED:
            return True
        if self.is_expired:
            return True
        # T005 (Mar 2026): Stop only when 100% of position is sold, not on TP count
        if self.total_sold_pct >= 100.0:
            return True
        if any("SELL" in signal for signal in self.signals_sent):
            return True
        if self.stop_reason is not None:
            return True
        return False
    
    @should_stop_monitoring.setter
    def should_stop_monitoring(self, value: bool):
        """Allow manual override of monitoring stop flag"""
        self._should_stop_monitoring = value
    
    @property
    def take_profit_count(self) -> int:
        """Alias for tp_signals_count for backward compatibility"""
        return self.tp_signals_count
    
    def update_price(self, new_price: float) -> bool:
        """Update current price and track maximum. Returns True if max updated."""
        old_max = self.max_price_seen
        self.current_price = new_price
        self.last_price_update = time.time()
        
        # Track ROI history for velocity calculations
        self._record_roi_snapshot()
        
        # Track worst drawdown from entry for learning classification
        current_roi = self.current_roi_pct
        if current_roi < self.worst_drawdown_pct:
            self.worst_drawdown_pct = current_roi
        
        if new_price > self.max_price_seen:
            self.max_price_seen = new_price
            return True
        return False
    
    def _record_roi_snapshot(self):
        """Record current ROI for velocity tracking"""
        current_time = time.time()
        current_roi = self.current_roi_pct
        
        # Add current snapshot
        self.roi_history.append({
            'timestamp': current_time,
            'roi': current_roi
        })
        
        # Keep only last 60 snapshots (30 minutes at 30-second intervals)
        if len(self.roi_history) > 60:
            self.roi_history = self.roi_history[-60:]
    
    def get_roi_velocity(self, window_minutes: int = 5) -> Optional[float]:
        """Calculate ROI velocity (% change per hour) over specified window"""
        if not self.roi_history or len(self.roi_history) < 2:
            return None
        
        current_time = time.time()
        window_seconds = window_minutes * 60
        
        # Find snapshot at start of window
        start_snapshot = None
        for snapshot in reversed(self.roi_history):
            if current_time - snapshot['timestamp'] >= window_seconds:
                start_snapshot = snapshot
                break
        
        if not start_snapshot:
            # Not enough history, use earliest available
            start_snapshot = self.roi_history[0]
        
        # Calculate velocity: (roi_change / time_hours)
        roi_change = self.current_roi_pct - start_snapshot['roi']
        time_delta_hours = (current_time - start_snapshot['timestamp']) / 3600
        
        if time_delta_hours > 0:
            return roi_change / time_delta_hours
        return None
    
    def add_take_profit_level(self, level: int, target_multiplier: float):
        """Add a take-profit level"""
        target_price = self.entry_price * target_multiplier
        tp_level = TakeProfitLevel(
            level=level,
            target_price=target_price,
            target_multiplier=target_multiplier
        )
        self.take_profit_levels.append(tp_level)
        # Sort by level
        self.take_profit_levels.sort(key=lambda x: x.level)
    
    def hit_take_profit(self, level: int) -> bool:
        """Mark a take-profit level as hit. Returns True if successfully hit."""
        for tp in self.take_profit_levels:
            if tp.level == level and not tp.hit:
                tp.hit = True
                tp.hit_time = time.time()
                self.take_profits_hit += 1
                self.signals_sent.append(f"TP{level}")
                self.last_signal_time = time.time()
                return True
        return False
    
    def stop_monitoring(self, reason: StopReason, final_price: Optional[float] = None):
        """Stop monitoring with specified reason"""
        self.status = MonitoringStatus.STOPPED
        self.stop_reason = reason
        self.stop_time = time.time()
        
        # Keep final price for display, but use market cap for ROI
        if final_price:
            self.final_price = final_price
        else:
            self.final_price = self.current_price
        
        # Final ROI is always calculated using current market cap (already set via current_roi_pct property)
        self.final_roi_pct = self.current_roi_pct

class TrackingStateManager:
    """Manages persistence and retrieval of tracking states"""
    
    def __init__(self, storage_dir: str = "data/token_tracking"):
        self.storage_dir = storage_dir
        os.makedirs(storage_dir, exist_ok=True)
        logger.info(f"📁 TrackingStateManager initialized with storage: {storage_dir}")
    
    def _get_file_path(self, address: str) -> str:
        """Get file path for token address"""
        return os.path.join(self.storage_dir, f"{address}.json")
    
    def save_state(self, state: TrackingState) -> bool:
        """Save tracking state to disk"""
        try:
            file_path = self._get_file_path(state.address)
            
            # Convert dataclass to dict, handling nested dataclasses
            state_dict = asdict(state)
            
            # Convert enums to strings for JSON serialization
            state_dict['status'] = state.status.value
            if state.stop_reason:
                state_dict['stop_reason'] = state.stop_reason.value
            
            with open(file_path, 'w') as f:
                json.dump(state_dict, f, indent=2)
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to save tracking state for {state.address}: {e}")
            return False
    
    def load_state(self, address: str) -> Optional[TrackingState]:
        """Load tracking state from disk with robust error handling for fresh deployments"""
        try:
            file_path = self._get_file_path(address)
            
            if not os.path.exists(file_path):
                return None
            
            # 🛡️ DEFENSIVE: Guard against corrupted JSON files
            try:
                with open(file_path, 'r') as f:
                    state_dict = json.load(f)
            except json.JSONDecodeError as e:
                logger.error(f"❌ Corrupted tracking file {file_path}: {e}")
                logger.info(f"🗑️ Removing corrupted file: {file_path}")
                os.remove(file_path)
                return None
            except Exception as e:
                logger.error(f"❌ Failed to read tracking file {file_path}: {e}")
                return None
            
            # Convert string enums back to enum objects
            state_dict['status'] = MonitoringStatus(state_dict['status'])
            if state_dict.get('stop_reason'):
                state_dict['stop_reason'] = StopReason(state_dict['stop_reason'])
            
            # Convert take_profit_levels list of dicts back to TakeProfitLevel objects
            if 'take_profit_levels' in state_dict and state_dict['take_profit_levels']:
                tp_levels = []
                for tp_dict in state_dict['take_profit_levels']:
                    tp_level = TakeProfitLevel(**tp_dict)
                    tp_levels.append(tp_level)
                state_dict['take_profit_levels'] = tp_levels
            
            state = TrackingState(**state_dict)
            
            # 🔥 CRITICAL FIX: Double-check signals_sent is a list (prevent SELL signal crash)
            if state.signals_sent is None or not isinstance(state.signals_sent, list):
                logger.warning(f"⚠️ Fixed signals_sent for {address} - was {type(state.signals_sent)}")
                state.signals_sent = []
            
            return state
            
        except Exception as e:
            logger.error(f"❌ Failed to load tracking state for {address}: {e}")
            return None
    
    def delete_state(self, address: str) -> bool:
        """Delete tracking state file"""
        try:
            file_path = self._get_file_path(address)
            if os.path.exists(file_path):
                os.remove(file_path)
            return True
        except Exception as e:
            logger.error(f"❌ Failed to delete tracking state for {address}: {e}")
            return False
    
    def get_all_active_states(self) -> List[TrackingState]:
        """Get all active tracking states with defensive error handling for fresh deployments"""
        active_states = []
        
        try:
            # 🛡️ DEFENSIVE: Ensure storage directory exists (fresh deployments)
            os.makedirs(self.storage_dir, exist_ok=True)
            
            logger.info(f"🔍 Searching for active states in {self.storage_dir}")
            
            # 🛡️ DEFENSIVE: Guard against missing/unreadable directory
            try:
                files = os.listdir(self.storage_dir)
            except FileNotFoundError:
                logger.warning(f"⚠️ Storage directory doesn't exist yet: {self.storage_dir}")
                logger.info("✅ Starting with clean slate (no active positions)")
                return []
            except Exception as e:
                logger.error(f"❌ Cannot read storage directory: {e}")
                logger.info("✅ Starting with clean slate (no active positions)")
                return []
            
            logger.info(f"🔍 Found {len(files)} tracking files")
            
            for filename in files:
                if filename.endswith('.json'):
                    address = filename[:-5]  # Remove .json extension
                    
                    # 🛡️ DEFENSIVE: Each file load is independent - one failure doesn't crash all
                    try:
                        state = self.load_state(address)
                        
                        if state:
                            logger.debug(f"📄 Loaded {state.symbol} ({state.name}) - status: {state.status.value}")
                            if state.status == MonitoringStatus.ACTIVE:
                                active_states.append(state)
                                logger.info(f"✅ Active position found: {state.symbol} at {state.current_roi_pct:+.1f}% ROI")
                    except Exception as e:
                        logger.error(f"❌ Failed to load {filename}: {e}")
                        continue  # Skip corrupted file, continue with others
                        
        except Exception as e:
            logger.error(f"❌ Failed to load active states: {e}", exc_info=True)
            logger.info("✅ Starting with clean slate (no active positions)")
            return []  # Return empty instead of crashing
        
        logger.info(f"📊 Total active positions: {len(active_states)}")
        return active_states
    
    def cleanup_old_states(self, max_age_days: int = 7):
        """Clean up old stopped tracking states"""
        cutoff_time = time.time() - (max_age_days * 24 * 3600)
        cleaned = 0
        
        try:
            for filename in os.listdir(self.storage_dir):
                if filename.endswith('.json'):
                    address = filename[:-5]
                    state = self.load_state(address)
                    
                    if (state and 
                        state.status == MonitoringStatus.STOPPED and
                        state.stop_time and 
                        state.stop_time < cutoff_time):
                        
                        self.delete_state(address)
                        cleaned += 1
                        
            if cleaned > 0:
                logger.info(f"🧹 Cleaned up {cleaned} old tracking states")
                
        except Exception as e:
            logger.error(f"❌ Failed to cleanup old states: {e}")