import os
from datetime import datetime
from sqlalchemy import Index, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from app import app, db
import logging

logger = logging.getLogger(__name__)

class TokenRejection(db.Model):
    """
    Comprehensive token rejection tracking for bottleneck analysis.
    Records every rejection with detailed metrics and reasons.
    """
    __tablename__ = 'token_rejections'
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Token identification
    token_address = db.Column(db.String(64), nullable=False)
    token_name = db.Column(db.String(200), nullable=False)
    token_symbol = db.Column(db.String(50))
    
    # Rejection details
    rejection_stage = db.Column(db.String(50), nullable=False)  # HARD_FILTER, BOT_VOLUME, CHART_FILTER, etc.
    rejection_reason = db.Column(db.String(500), nullable=False)
    rejection_timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Token metrics at rejection
    market_cap = db.Column(db.Float)
    liquidity = db.Column(db.Float)
    volume_24h = db.Column(db.Float)
    volume_5m = db.Column(db.Float)
    price = db.Column(db.Float)
    
    # Chart metrics
    chart_trend = db.Column(db.String(20))  # bullish, bearish, neutral
    chart_score = db.Column(db.Integer)
    chart_stage = db.Column(db.String(20))  # birth, growth, maturity, decline
    
    # Volume analysis
    volume_mc_ratio = db.Column(db.Float)
    liquidity_mc_ratio = db.Column(db.Float)
    
    # Age data
    token_age_hours = db.Column(db.Float)
    
    # Performance indexes for analysis
    __table_args__ = (
        Index('idx_rejection_stage', 'rejection_stage'),
        Index('idx_rejection_timestamp', 'rejection_timestamp'),
        Index('idx_token_address', 'token_address'),
        Index('idx_market_cap', 'market_cap'),
    )

class TokenProcessingStats(db.Model):
    """
    Daily statistics for processing efficiency analysis.
    """
    __tablename__ = 'processing_stats'
    
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, unique=True)
    
    # Discovery metrics
    tokens_discovered = db.Column(db.Integer, default=0)
    tokens_processed = db.Column(db.Integer, default=0)
    
    # Rejection counts by stage
    hard_filter_rejections = db.Column(db.Integer, default=0)
    bot_volume_rejections = db.Column(db.Integer, default=0)
    chart_filter_rejections = db.Column(db.Integer, default=0)
    market_validation_rejections = db.Column(db.Integer, default=0)
    security_rejections = db.Column(db.Integer, default=0)
    social_rejections = db.Column(db.Integer, default=0)
    
    # Success metrics
    tokens_reaching_social = db.Column(db.Integer, default=0)
    signals_generated = db.Column(db.Integer, default=0)
    
    # Processing efficiency
    avg_processing_time_ms = db.Column(db.Float)
    api_calls_made = db.Column(db.Integer, default=0)
    api_errors = db.Column(db.Integer, default=0)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class RejectionAnalytics(db.Model):
    """
    Aggregated analytics for common rejection patterns.
    """
    __tablename__ = 'rejection_analytics'
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Pattern identification
    rejection_pattern = db.Column(db.String(200), nullable=False)
    pattern_count = db.Column(db.Integer, default=1)
    
    # Associated metrics
    avg_market_cap = db.Column(db.Float)
    avg_liquidity = db.Column(db.Float)
    avg_volume_24h = db.Column(db.Float)
    
    # Time analysis
    first_seen = db.Column(db.DateTime, default=datetime.utcnow)
    last_seen = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Trend analysis
    trend_direction = db.Column(db.String(20))  # increasing, decreasing, stable
    impact_score = db.Column(db.Float)  # How much this pattern affects overall processing

class SystemConfig(db.Model):
    """
    Key-value store for system configuration and state.
    🔥 GOLDEN RULE: Used for storing adaptive conviction state instead of JSON files.
    """
    __tablename__ = 'system_config'
    
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(100), unique=True, nullable=False, index=True)
    value = db.Column(db.Text)  # JSON-serialized data
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class ExitSignal(db.Model):
    """
    Stores all exit/take-profit/sell signals for AI learning.
    Tracks complete lifecycle from entry to exit with all metrics.
    """
    __tablename__ = 'exit_signals'
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Token identification
    token_address = db.Column(db.String(64), nullable=False, index=True)
    token_name = db.Column(db.String(200), nullable=False)
    token_symbol = db.Column(db.String(50))
    
    # Entry metrics
    entry_timestamp = db.Column(db.DateTime, nullable=False)
    entry_price = db.Column(db.Float, nullable=False)
    entry_market_cap = db.Column(db.Float, nullable=False)
    entry_liquidity = db.Column(db.Float)
    
    # AI Learning features - captured at entry for pattern matching
    entry_social_score = db.Column(db.Float)  # Social score (0-100)
    entry_tweet_count = db.Column(db.Integer)  # Number of tweets
    entry_unique_users = db.Column(db.Integer)  # Unique Twitter users
    entry_volume_24h = db.Column(db.Float)  # 24h volume
    entry_age_hours = db.Column(db.Float)  # Token age in hours at entry
    
    # Entry signal details
    entry_signal_type = db.Column(db.String(50))  # EARLY_ENTRY, SNIPER, LEARNING
    signal_category = db.Column(db.String(50))  # HIGH_CONVICTION_SNIPER, etc.
    entry_conviction_score = db.Column(db.Integer)
    entry_ai_confidence = db.Column(db.Float)
    
    # 🔥 FIX Dec 9, 2025: Link to SignalHistory for AI learning data retrieval
    monitoring_session_id = db.Column(db.String(64), index=True)  # Links exit to entry signal
    
    # Exit metrics
    exit_timestamp = db.Column(db.DateTime, nullable=False)
    exit_price = db.Column(db.Float, nullable=False)
    exit_market_cap = db.Column(db.Float)
    
    # Exit signal details
    exit_type = db.Column(db.String(50), nullable=False)  # TAKE_PROFIT, SELL, AI_PARTIAL, AI_FULL
    signal_type = db.Column(db.String(50))  # TP_1, TP_2, TP_3, TP_4, SELL, RUG_DETECTED (for Telegram display)
    exit_roi_pct = db.Column(db.Float, nullable=False)  # ROI at exit
    max_roi_pct = db.Column(db.Float)  # Maximum ROI achieved
    hours_held = db.Column(db.Float)  # Time from entry to exit
    
    # 🆕 POST-EXIT PASSIVE LEARNING: Track what happened AFTER we exited
    peak_mc_after_exit = db.Column(db.Float)  # Highest market cap reached after exit (for missed opportunity detection)
    peak_roi_after_exit = db.Column(db.Float)  # Highest ROI if we had held (passive learning tracker)
    missed_upside_pct = db.Column(db.Float)  # How much profit we missed by exiting (peak_roi - exit_roi)
    
    # 🆕 POSITION TRACKING: Track what % of position was sold at each TP
    percent_to_exit = db.Column(db.Float)  # % of position sold (e.g., 40.0 = 40%)
    weighted_avg_roi = db.Column(db.Float)  # Weighted average ROI across all exits for this token
    tp_sequence = db.Column(db.Integer)  # TP position (1, 2, or 3) for partial exits - fixes Telegram display bug
    
    # AI exit decision context
    ai_exit_reasoning = db.Column(db.Text)  # Why AI decided to exit
    ai_exit_confidence = db.Column(db.Float)  # AI confidence in exit decision
    
    # Technical context at exit
    chart_pattern = db.Column(db.String(50))
    trend_direction = db.Column(db.String(20))
    support_level = db.Column(db.Float)
    resistance_level = db.Column(db.Float)
    
    # Performance category
    outcome_category = db.Column(db.String(20))  # WIN, LOSS, BREAKEVEN

    # 🆕 v1.6 (Apr 22, 2026): per-setup performance tracking. Denormalized
    # from the BUY's SignalHistory row so /admin/setup_performance can group
    # without a join.
    setup_type = db.Column(db.String(50), index=True)
    lifecycle_phase = db.Column(db.String(30), index=True)
    confluence_signals = db.Column(db.Text)  # JSON list of C1..C9 codes
    tp_mode = db.Column(db.String(20))       # SCALP / SWING / RUNNER
    conviction = db.Column(db.String(20))    # FULL / HALF / QUARTER
    setup_entry_price = db.Column(db.Float)  # AI-proposed entry at BUY time
    setup_stop_price = db.Column(db.Float)   # AI-proposed stop at BUY time
    realized_r = db.Column(db.Float)         # (exit - entry) / (entry - stop)

    # 🔥 Jan 17, 2026: Trade Outcome Aggregation Fields (Expert recommendation)
    # These fields enable analysis by ignition bucket, mode, and structure type
    stop_mode = db.Column(db.String(20))  # MODE_A_HARD, MODE_B_SOFT, MODE_C_TRAILING
    structure_type = db.Column(db.String(20))  # TYPE_A (natural), TYPE_B (early team), etc.
    ignition_score = db.Column(db.Integer)  # Raw ignition score (0-100)
    ignition_bucket = db.Column(db.String(20))  # 55-69 (standard), 70+ (runner)
    exit_reason_detail = db.Column(db.String(200))  # Detailed exit reason from LayeredExitSystem
    
    # 📚 Passive Learning Tracker - Post-Exit Performance
    roi_7d_later = db.Column(db.Float)  # ROI 7 days after exit (for missed opportunity detection)
    missed_roi_pct = db.Column(db.Float)  # Missed profit: roi_7d_later - exit_roi_pct (negative = sold too early)
    exit_quality_score = db.Column(db.Float)  # 0-100 quality score: was this a good exit?
    ai_learned_at = db.Column(db.DateTime)  # When passive tracker updated this (for tracking completion)
    learning_outcome = db.Column(db.String(50))  # "sold_too_early", "sold_perfectly", "sold_at_good_time", "could_have_held_longer"
    
    # Indexes for AI learning queries
    __table_args__ = (
        Index('idx_exit_type', 'exit_type'),
        Index('idx_exit_timestamp', 'exit_timestamp'),
        Index('idx_outcome_category', 'outcome_category'),
        Index('idx_entry_signal_type', 'entry_signal_type'),
        Index('idx_ai_learned', 'ai_learned_at'),
        Index('idx_learning_outcome', 'learning_outcome'),
        Index('idx_exit_monitoring_session', 'monitoring_session_id'),
    )

class PositionContext(db.Model):
    """
    AI Consensus System - Position Context Storage
    
    Stores the complete context of why we entered a position:
    - Entry AI reasoning and confidence
    - Exit AI pre-check results
    - Consensus decision
    
    This allows Exit AI to understand Entry AI's thesis during monitoring.
    """
    __tablename__ = 'position_contexts'
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Token identification
    token_address = db.Column(db.String(64), nullable=False, index=True)
    token_name = db.Column(db.String(200), nullable=False)
    token_symbol = db.Column(db.String(50))
    
    # Entry AI Analysis
    entry_signal_type = db.Column(db.String(50))  # BUY, LEARNING
    entry_confidence = db.Column(db.Float, nullable=False)  # 0-100
    entry_reasoning = db.Column(db.Text, nullable=False)  # Why Entry AI liked this token
    conviction_score = db.Column(db.Integer)  # Decision maker score (0-12)
    
    # Entry metrics
    entry_market_cap = db.Column(db.Float)
    entry_liquidity = db.Column(db.Float)
    entry_price = db.Column(db.Float)
    
    # Exit AI Pre-Check Results
    exit_precheck_confidence = db.Column(db.Float)  # Exit AI's confidence at entry
    exit_precheck_reasoning = db.Column(db.Text)  # Exit AI's opinion
    
    # Consensus Results
    consensus_state = db.Column(db.String(20), nullable=False, index=True)  # approved, rejected, error
    consensus_gap = db.Column(db.Float)  # abs(entry_conf - exit_conf)
    
    # 🌙 Moonshot Detection - AI Learning Data
    moonshot_confidence = db.Column(db.Float)  # 0-100 confidence score
    moonshot_classification = db.Column(db.String(20))  # MOONSHOT, HIGH_POTENTIAL, NORMAL
    moonshot_reasoning = db.Column(db.Text)  # Why classified as moonshot
    buyback_depth_score = db.Column(db.Float)  # 0-100 buyback wall strength
    volume_acceleration_score = db.Column(db.Float)  # 0-100 volume momentum
    holder_accumulation_score = db.Column(db.Float)  # 0-100 holder behavior
    social_velocity_score = db.Column(db.Float)  # 0-100 social engagement trend
    momentum_persistence_score = db.Column(db.Float)  # 0-100 recovery speed
    
    # 📊 Volatility Regime & Real-Time Tracking
    volatility_regime = db.Column(db.String(20))  # HIGH, NORMAL, LOW
    current_roi = db.Column(db.Float)  # Current ROI percentage
    max_roi_pct = db.Column(db.Float)  # Maximum ROI achieved
    dump_from_ath_pct = db.Column(db.Float)  # Drawdown from all-time high
    time_in_trade_minutes = db.Column(db.Float)  # Minutes since entry
    
    # Status tracking
    is_active = db.Column(db.Boolean, default=True, index=True)  # Position still being monitored
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Indexes for querying
    __table_args__ = (
        Index('idx_position_token_active', 'token_address', 'is_active'),
        Index('idx_position_consensus', 'consensus_state'),
        Index('idx_position_created', 'created_at'),
    )

class PassiveLearningState(db.Model):
    """
    Passive Learning Tracker - 7-Day Post-Exit Monitoring
    
    Tracks tokens for 7 days after we exit to learn if we sold too early or at the right time.
    This table is the database persistence layer for the passive tracker JSON files.
    """
    __tablename__ = 'passive_learning_states'
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Token identification
    address = db.Column(db.String(64), unique=True, nullable=False, index=True)
    symbol = db.Column(db.String(50), nullable=False)
    name = db.Column(db.String(200))
    token_name = db.Column(db.String(200))  # Nullable to support existing production data
    
    # Exit information (when we stopped active monitoring)
    exit_time = db.Column(db.DateTime, nullable=False)
    exit_price = db.Column(db.Float, nullable=False)
    exit_market_cap = db.Column(db.Float, nullable=False)
    exit_roi_pct = db.Column(db.Float, nullable=False)
    exit_reason = db.Column(db.String(50))
    
    # Entry information (for reference)
    entry_price = db.Column(db.Float)
    entry_market_cap = db.Column(db.Float)
    entry_time = db.Column(db.DateTime)
    
    # Learning tracking
    learning_start_time = db.Column(db.DateTime, nullable=False, index=True)
    last_check_time = db.Column(db.DateTime, index=True)
    check_count = db.Column(db.Integer, default=0)
    
    # Current state (updated during 7-day tracking)
    current_price = db.Column(db.Float, default=0.0)
    current_market_cap = db.Column(db.Float, default=0.0)
    current_roi_vs_exit = db.Column(db.Float, default=0.0)
    peak_price_after_exit = db.Column(db.Float, default=0.0)
    peak_mc_after_exit = db.Column(db.Float, default=0.0)
    max_roi_after_exit = db.Column(db.Float, default=0.0)
    
    # Movement tracking for "dead" detection
    last_significant_movement_time = db.Column(db.DateTime)
    hours_stagnant = db.Column(db.Float, default=0.0)
    
    # API failure tracking
    consecutive_api_failures = db.Column(db.Integer, default=0)
    max_consecutive_failures = db.Column(db.Integer, default=35)
    
    # Status
    status = db.Column(db.String(20), default='ACTIVE', index=True)
    stop_reason = db.Column(db.String(200))
    
    # AI learning outcome
    learning_outcome = db.Column(db.String(50), index=True)
    
    # Moonshot tracking
    moonshot_confidence_at_exit = db.Column(db.Float, default=0.0)
    moonshot_classification_at_exit = db.Column(db.String(20), default='UNKNOWN')
    moonshot_signals_at_exit = db.Column(JSONB, nullable=False, server_default=text("'[]'::jsonb"), default=list)
    missed_moonshot = db.Column(db.Boolean, nullable=False, server_default=text('false'), default=False)
    
    # 🎓 Dec 17, 2025: Checkpoint tracking for multi-timeframe learning
    # Stores {checkpoint_type: timestamp} e.g. {"30min": 1702828800, "1h": 1702830600}
    completed_checkpoints = db.Column(JSONB, nullable=False, server_default=text("'{}'::jsonb"), default=dict)
    
    # 🎓 Dec 17, 2025: Exit signal ID for checkpoint database linkage
    exit_signal_id = db.Column(db.Integer, db.ForeignKey('exit_signals.id'), nullable=True, index=True)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Indexes for querying
    __table_args__ = (
        Index('idx_pls_address', 'address'),
        Index('idx_pls_status', 'status'),
        Index('idx_pls_learning_start', 'learning_start_time'),
        Index('idx_pls_last_check', 'last_check_time'),
        Index('idx_pls_outcome', 'learning_outcome'),
    )

class HourlyStatistics(db.Model):
    """
    Persistent storage for hourly pipeline statistics.
    Stores a single row that gets updated continuously and reset after each hourly report.
    """
    __tablename__ = 'hourly_statistics'
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Pipeline counters
    discovered = db.Column(db.Integer, default=0)
    validation_passed = db.Column(db.Integer, default=0)
    security_passed = db.Column(db.Integer, default=0)
    volume_blocked = db.Column(db.Integer, default=0)
    chart_blocked = db.Column(db.Integer, default=0)
    market_failed = db.Column(db.Integer, default=0)
    security_failed = db.Column(db.Integer, default=0)
    social_passed = db.Column(db.Integer, default=0)
    social_failed = db.Column(db.Integer, default=0)
    ai_analyzed = db.Column(db.Integer, default=0)
    buy_signals = db.Column(db.Integer, default=0)
    learning_signals = db.Column(db.Integer, default=0)
    total_signals = db.Column(db.Integer, default=0)
    tp_signals = db.Column(db.Integer, default=0)
    sell_signals = db.Column(db.Integer, default=0)
    telegram_sent = db.Column(db.Integer, default=0)
    telegram_failed = db.Column(db.Integer, default=0)
    
    # System metrics
    api_errors = db.Column(db.Integer, default=0)
    rate_limits = db.Column(db.Integer, default=0)
    
    # JSON data (stored as text)
    unique_tokens = db.Column(db.Text, default='[]')  # JSON array
    rejected_reasons = db.Column(db.Text, default='{}')  # JSON object
    top_performers = db.Column(db.Text, default='[]')  # JSON array

    # 4-Stage Pipeline tracking (added Mar 2026 — schema_synchronizer adds missing columns)
    pipeline_entered = db.Column(db.Integer, default=0)     # tokens that entered Stage 1
    stage_distribution = db.Column(db.Text, default='{}')   # {stage_name: count}
    path_split = db.Column(db.Text, default='{}')           # {MOMENTUM/STRUCTURE/BOTH: count}
    signal_tier_counts = db.Column(db.Text, default='{}')   # {STRONG_BUY/BUY/SPECULATIVE: count}
    score_distribution = db.Column(db.Text, default='{}')   # {90_100/75_89/60_74/50_59/below_50: count}
    entry_type_counts = db.Column(db.Text, default='{}')    # {SUPPORT/BREAKOUT/TREND: count}

    # Task #17: All-token score distribution + stage pass counters
    all_score_distribution = db.Column(db.Text, default='{}')  # {0_20/20_40/40_60/60_80/80_plus: count}
    score_sum = db.Column(db.Float, default=0.0)    # sum of all pipeline scores (for avg)
    score_count = db.Column(db.Integer, default=0)  # count of all scored tokens (for avg)
    stage2_passed = db.Column(db.Integer, default=0)    # tokens passing Stage 2
    stage3_passed = db.Column(db.Integer, default=0)    # tokens passing Stage 3

    # Task #19: Lifecycle stage accuracy cache (JSON: {stage: {correct: N, total: N}})
    lifecycle_stage_accuracy_json = db.Column(db.Text, default='{}')

    # Timestamps
    last_report_time = db.Column(db.DateTime, default=datetime.utcnow)
    last_report_slot = db.Column(db.DateTime, default=datetime.utcnow)  # Hour-slot for deduplication
    start_time = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

class SignalHistory(db.Model):
    """
    Persistent tracking of ALL signals sent (buy/sell/TP) - survives restarts.
    Single source of truth for duplicate prevention and monitoring state.
    """
    __tablename__ = 'signal_history'
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Token identification
    token_address = db.Column(db.String(64), nullable=False, index=True)
    token_name = db.Column(db.String(200), nullable=False)
    token_symbol = db.Column(db.String(50))
    
    # Signal details
    signal_type = db.Column(db.String(50), nullable=False, index=True)  # BUY, LEARNING, TP_1, TP_2, TP_3, TP_4, SELL
    signal_timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)  # 🔥 ADDED: Missing column for queries
    
    # Signal metrics
    roi_at_signal = db.Column(db.Float)  # ROI when signal was sent
    price_at_signal = db.Column(db.Float)
    market_cap_at_signal = db.Column(db.Float)
    
    # 🆕 Dual-gate scoring at signal (for AI learning - Nov 27, 2025)
    conviction_score = db.Column(db.Integer)  # 0-20 conviction points at signal
    ai_confidence = db.Column(db.Float)  # 0-100 AI confidence at signal
    lifecycle_stage = db.Column(db.String(50))  # Chart lifecycle at signal
    trend_direction = db.Column(db.String(50))  # Chart trend at signal
    
    # 🆕 Exhaustion metrics at entry (Nov 28, 2025 - Entry timing fix)
    exhaustion_score = db.Column(db.Integer)  # 0-100 exhaustion score at entry
    exhaustion_level = db.Column(db.String(20))  # SAFE, CAUTION, DANGER
    
    # 🆕 Final ROI tracking (Nov 29, 2025 - Fix for performance_evaluator.py)
    final_roi = db.Column(db.Float)  # Final ROI when position closed (for win/loss calculation)
    pnl_percentage = db.Column(db.Float)  # PnL percentage (alias for final_roi)
    max_multiplier = db.Column(db.Float, default=1.0)  # Maximum price multiplier achieved
    is_profitable = db.Column(db.Boolean)  # True if signal resulted in profit
    confidence_score = db.Column(db.Float)  # Overall confidence score (0-100)
    
    # 🆕 Similarity matching fields (Dec 6, 2025) - For tight pattern matching
    similarity_score = db.Column(db.Float)  # 0-100 composite similarity score
    similarity_category_matches = db.Column(db.Integer)  # Number of categories matched (0-5)
    pattern_match_count = db.Column(db.Integer)  # Number of truly similar historical patterns
    historical_win_rate = db.Column(db.Float)  # Win rate of similar patterns (0-1)
    
    # 🆕 AI Learning Persistence (Dec 7, 2025) - Full 5-category breakdown for AI learning
    similarity_breakdown = db.Column(db.Text)  # JSON: {market: %, chart: %, social: %, lifecycle: %, security: %}
    conviction_breakdown = db.Column(db.Text)  # JSON: {factors: {}, penalties: {}, boosts: {}, final_score: N}
    
    # 🆕 Entry metrics for AI learning (Dec 8, 2025) - Preserved for TokenPerformance chain
    entry_liquidity = db.Column(db.Float)  # Liquidity at entry
    entry_social_score = db.Column(db.Float)  # Social score (0-100) at entry
    entry_tweet_count = db.Column(db.Integer)  # Number of tweets at entry
    entry_unique_users = db.Column(db.Integer)  # Unique Twitter users at entry
    entry_volume_24h = db.Column(db.Float)  # 24h volume at entry
    entry_age_hours = db.Column(db.Float)  # Token age in hours at entry
    
    # Monitoring state
    monitoring_active = db.Column(db.Boolean, default=True)  # False after SELL or 3rd TP
    tp_count = db.Column(db.Integer, default=0)  # Running count of TP signals
    
    # Session tracking (prevents stale signal checks across restarts)
    monitoring_session_id = db.Column(db.String(64), index=True)  # UUID for each monitoring session
    monitoring_session_start = db.Column(db.DateTime)  # When monitoring session started
    
    # 🆕 Exit confluence data (Dec 29, 2025) - JSON data for confluence exit scoring
    exit_confluence_data = db.Column(db.Text)  # JSON: confluence exit scorer results

    # 🆕 v1.6 (Apr 22, 2026): per-setup signal classification captured at BUY.
    # Mirrored on the close into ExitSignal for /admin/setup_performance.
    setup_type = db.Column(db.String(50), index=True)
    lifecycle_phase = db.Column(db.String(30), index=True)
    confluence_signals = db.Column(db.Text)   # JSON list of C1..C9 codes
    tp_mode = db.Column(db.String(20))        # SCALP / SWING / RUNNER
    conviction = db.Column(db.String(20))     # FULL / HALF / QUARTER
    setup_entry_price = db.Column(db.Float)   # AI-proposed entry price
    setup_stop_price = db.Column(db.Float)    # AI-proposed stop price
    
    # Indexes and constraints for fast lookups and duplicate prevention
    __table_args__ = (
        Index('idx_token_signal_time', 'token_address', 'signal_timestamp'),
        Index('idx_token_monitoring', 'token_address', 'monitoring_active'),
        Index('idx_session_id', 'monitoring_session_id'),
        Index('idx_signal_conviction', 'conviction_score'),
        # Unique constraint to prevent duplicate signals (database-level enforcement)
        db.UniqueConstraint('token_address', 'monitoring_session_id', 'signal_type', 
                          name='uq_token_session_signal'),
    )

class MonitoringSession(db.Model):
    """
    🔥 CRITICAL: Tracks active monitoring sessions for exit AI.
    This table MUST exist for monitoring to work!
    Each row represents an active position being monitored for exit signals.
    """
    __tablename__ = 'monitoring_sessions'
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Session identification
    monitoring_session_id = db.Column(db.String(64), unique=True, nullable=False, index=True)
    
    # Token details
    token_address = db.Column(db.String(64), nullable=False, index=True)
    token_name = db.Column(db.String(200), nullable=False)
    token_symbol = db.Column(db.String(50))
    
    # Entry metrics
    entry_price = db.Column(db.Float, nullable=False)
    entry_market_cap = db.Column(db.Float)
    entry_liquidity = db.Column(db.Float)
    entry_timestamp = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    
    # Signal details
    signal_type = db.Column(db.String(50))  # SNIPER, EARLY_ENTRY, LEARNING
    conviction_score = db.Column(db.Integer)
    ai_confidence = db.Column(db.Float)
    
    # Monitoring state
    monitoring_active = db.Column(db.Boolean, default=True, index=True)
    tp_count = db.Column(db.Integer, default=0)  # Number of TP signals sent
    
    # Take-profit targets
    tp1_target = db.Column(db.Float)
    tp2_target = db.Column(db.Float)
    tp3_target = db.Column(db.Float)
    tp4_target = db.Column(db.Float)  # 4-tier TP system
    
    # Monitoring timestamps
    monitoring_started_at = db.Column(db.DateTime, default=datetime.utcnow)
    monitoring_stopped_at = db.Column(db.DateTime)
    last_check_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # ATH tracking
    all_time_high_price = db.Column(db.Float)
    all_time_high_roi = db.Column(db.Float, default=0.0)
    all_time_high_timestamp = db.Column(db.DateTime)
    highest_roi_seen = db.Column(db.Float, default=0.0)  # Highest ROI during monitoring
    
    # Risk management
    stop_loss_threshold = db.Column(db.Float, default=-50.0)  # Stop loss percentage
    
    # Heartbeat for zombie detection
    last_heartbeat_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    
    # Stop reason (when monitoring ends)
    stop_reason = db.Column(db.String(50))  # SELL_SIGNAL, MAX_TAKE_PROFITS, TIME_EXPIRED, ERROR
    stopped_at = db.Column(db.DateTime)
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Indexes
    __table_args__ = (
        Index('idx_session_active', 'monitoring_active'),
        Index('idx_session_heartbeat', 'last_heartbeat_at'),
        Index('idx_token_active', 'token_address', 'monitoring_active'),
    )

class DiscoveredToken(db.Model):
    """
    Tracks all tokens that have entered the discovery pipeline.
    Prevents duplicate processing and multiple monitoring sessions.
    CRITICAL: This is the FIRST LINE OF DEFENSE against duplicate monitoring sessions.
    """
    __tablename__ = 'discovered_tokens'
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Token identification
    token_address = db.Column(db.String(64), unique=True, nullable=False, index=True)
    token_name = db.Column(db.String(200))
    token_symbol = db.Column(db.String(50))
    
    # Discovery tracking
    first_discovered_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    discovery_count = db.Column(db.Integer, default=1)  # How many times discovered
    last_seen_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Processing outcome
    was_signaled = db.Column(db.Boolean, default=False)  # Was a BUY/LEARNING signal sent?
    signal_type = db.Column(db.String(50))  # BUY, LEARNING, etc.
    signal_sent_at = db.Column(db.DateTime)
    
    # Entry metrics (from first discovery)
    entry_price = db.Column(db.Float)
    entry_market_cap = db.Column(db.Float)
    entry_liquidity = db.Column(db.Float)
    
    # 🆕 Chart analysis at entry (for AI learning - Nov 27, 2025)
    lifecycle_stage = db.Column(db.String(50))  # birth, growth, maturity, peak, decline, death
    trend_direction = db.Column(db.String(50))  # bullish, strong_bullish, bearish, death_spiral, neutral
    trend_score = db.Column(db.Integer)  # -5 to +5 trend strength
    ai_confidence = db.Column(db.Float)  # 0-100 AI confidence score
    conviction_score = db.Column(db.Integer)  # 0-20 conviction points
    
    # Monitoring tracking
    monitoring_started = db.Column(db.Boolean, default=False)
    monitoring_session_id = db.Column(db.String(64))  # Link to SignalHistory
    
    # Outcome tracking
    final_outcome = db.Column(db.String(50))  # WIN, LOSS, MONITORING, REJECTED, etc.
    final_roi = db.Column(db.Float)
    
    __table_args__ = (
        Index('idx_discovered_at', 'first_discovered_at'),
        Index('idx_was_signaled', 'was_signaled'),
        Index('idx_lifecycle_stage', 'lifecycle_stage'),
        Index('idx_trend_direction', 'trend_direction'),
    )

class TelegramAuditLog(db.Model):
    """
    Audit trail for all Telegram messages sent by the bot.
    Enables historical queries and duplicate verification.
    """
    __tablename__ = 'telegram_audit_log'
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Message identification
    message_type = db.Column(db.String(50), nullable=False, index=True)  # HOURLY_REPORT, BUY_SIGNAL, TP_SIGNAL, SELL_SIGNAL
    channel_id = db.Column(db.String(50), nullable=False, index=True)
    
    # Message content
    message_text = db.Column(db.Text, nullable=False)
    message_length = db.Column(db.Integer)
    
    # Token context (for signals)
    token_address = db.Column(db.String(64), index=True)
    token_name = db.Column(db.String(200))
    token_symbol = db.Column(db.String(50))
    signal_type = db.Column(db.String(50), index=True)  # BUY, LEARNING, TP, SELL
    conviction = db.Column(db.Integer)  # Conviction score 0-15
    
    # Delivery status
    status_code = db.Column(db.Integer)  # HTTP status
    success = db.Column(db.Boolean, default=False)
    error_message = db.Column(db.Text)
    
    # Timing
    sent_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    report_hour_slot = db.Column(db.DateTime, index=True)  # For hourly reports, the hour slot (e.g., 2025-10-06 14:00:00)
    
    # Response metadata
    telegram_response = db.Column(db.Text)  # JSON response from Telegram API
    
    __table_args__ = (
        Index('idx_message_type_sent_at', 'message_type', 'sent_at'),
        Index('idx_report_slot', 'report_hour_slot'),
    )

class EntryChartPatterns(db.Model):
    """
    Stores chart patterns detected at entry signals for AI learning.
    Enables pattern-based entry analysis: which chart setups led to 100%+ gains vs rugs.
    """
    __tablename__ = 'entry_chart_patterns'
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Link to signal
    token_address = db.Column(db.String(64), nullable=False, index=True)
    token_name = db.Column(db.String(200))  # Nullable to support existing production data
    token_symbol = db.Column(db.String(50))
    signal_timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    signal_type = db.Column(db.String(50))  # BUY, LEARNING, SNIPER
    
    # Candlestick patterns
    candlestick_pattern = db.Column(db.String(100))  # doji, hammer, engulfing, shooting_star, etc.
    candlestick_confidence = db.Column(db.Float)  # 0-1 confidence in pattern detection
    
    # Chart formations
    chart_formation = db.Column(db.String(100))  # head_shoulders, double_top, triangle, flag, wedge
    formation_signal = db.Column(db.String(20))  # bullish, bearish, neutral
    formation_confidence = db.Column(db.Float)
    
    # Technical indicators at entry
    rsi = db.Column(db.Float)  # Relative Strength Index
    rsi_signal = db.Column(db.String(20))  # overbought, oversold, neutral
    trend_direction = db.Column(db.String(20))  # bullish, bearish, neutral
    trend_strength = db.Column(db.Float)  # 0-1
    
    # 🆕 Chart analysis scoring (for AI learning - Nov 27, 2025)
    trend_score = db.Column(db.Integer)  # -5 to +5 trend strength score
    lifecycle_stage = db.Column(db.String(50))  # birth, growth, maturity, peak, decline, death
    peak_distance_pct = db.Column(db.Float)  # % distance from ATH at entry
    h1_change = db.Column(db.Float)  # 1-hour price change % at entry
    h24_change = db.Column(db.Float)  # 24-hour price change % at entry
    
    # Support/Resistance levels
    support_level = db.Column(db.Float)
    resistance_level = db.Column(db.Float)
    entry_position = db.Column(db.String(50))  # at_support, at_resistance, mid_range
    distance_from_support_pct = db.Column(db.Float)
    distance_from_resistance_pct = db.Column(db.Float)
    
    # Fibonacci levels (if applicable)
    fibonacci_retracement = db.Column(db.Float)  # 0.236, 0.382, 0.5, 0.618, 0.786
    at_fibonacci_level = db.Column(db.Boolean)
    
    # Volume analysis
    volume_trend = db.Column(db.String(20))  # increasing, decreasing, stable
    volume_breakout = db.Column(db.Boolean)  # High volume spike?
    
    # Entry timing quality
    entry_quality = db.Column(db.String(20))  # GOOD, FAIR, POOR
    overextended_signals = db.Column(db.Integer)  # Number of overextension warnings
    
    # Outcome tracking (for AI learning)
    final_roi = db.Column(db.Float)  # Final ROI achieved
    max_roi = db.Column(db.Float)  # Maximum ROI hit
    was_profitable = db.Column(db.Boolean)  # > 0% ROI
    hit_target = db.Column(db.Boolean)  # > 100% ROI
    was_rug = db.Column(db.Boolean)  # < -50% ROI
    
    # Pattern success metrics
    pattern_led_to_success = db.Column(db.Boolean)  # Did this pattern setup lead to gains?
    
    # 🆕 Consolidated pattern field (Nov 29, 2025) - Single field for AI learning
    primary_pattern = db.Column(db.String(100))  # Consolidated pattern from candlestick + trend
    
    # 🆕 Primary signal for similarity matching (Dec 6, 2025)
    primary_signal = db.Column(db.String(50))  # bullish, bearish, neutral - derived from formation_signal + trend
    
    # 🆕 AI Learning fields (Dec 2, 2025) - For conviction model training
    ai_confidence = db.Column(db.Float)  # AI confidence percentage at entry (0-100)
    conviction_score = db.Column(db.Integer)  # Conviction score at entry (0-15)
    entry_confidence = db.Column(db.Float)  # Same as ai_confidence, for compatibility
    momentum_score = db.Column(db.Float)  # Price momentum at entry
    volatility = db.Column(db.Float)  # Price volatility at entry
    volume_profile = db.Column(db.String(50))  # increasing, decreasing, stable
    signal_category = db.Column(db.String(50))  # SNIPER, HIGH_CONVICTION, EARLY_ENTRY, DATA_COLLECTION
    
    # 🆕 Data quality flag (Dec 3, 2025) - For onboarding mode
    training_excluded = db.Column(db.Boolean, default=False)  # True = exclude from AI training (corrupted/incomplete data)
    
    # 🆕 Social metrics (Dec 5, 2025) - For AI learning correlation analysis
    social_score = db.Column(db.Float)  # TweetScout social score (0-100) at entry
    tweet_count = db.Column(db.Integer)  # Number of tweets found at entry
    unique_users = db.Column(db.Integer)  # Number of unique users at entry
    
    # 🆕 Dec 9, 2025: New AI learning sub-factors (expanding from 22 to 25)
    # Whale activity indicator - Track large holder buy/sell activity
    whale_activity_tier = db.Column(db.String(20))  # accumulation, neutral, distribution
    whale_buy_ratio = db.Column(db.Float)  # Ratio of whale buys vs sells (0-1, 0.5 = balanced)
    
    # DEX trading pair count - More pairs = more liquidity routes
    dex_pair_count = db.Column(db.Integer)  # Number of DEX trading pairs
    
    # Price velocity - Rate of price change (not just direction)
    price_velocity_h1 = db.Column(db.Float)  # % change per hour (last 1 hour)
    price_velocity_h6 = db.Column(db.Float)  # % change per hour (last 6 hours avg)
    
    # 🆕 Dec 12, 2025: Missing Market category columns for AI learning
    entry_market_cap = db.Column(db.Float)  # Market cap at entry signal
    entry_liquidity = db.Column(db.Float)  # Liquidity at entry signal
    entry_volume_5m = db.Column(db.Float)  # 5-minute volume at entry signal
    
    # 🆕 Dec 12, 2025: Missing Security category columns for AI learning  
    holder_concentration = db.Column(db.Float)  # Top holder concentration % (0-100)
    lp_lock_pct = db.Column(db.Float)  # LP lock percentage (0-100)
    wallet_cluster_risk = db.Column(db.String(20))  # low, medium, high, critical
    
    # 🆕 Dec 12, 2025: Granular sub-classifications for better AI discrimination
    trend_sub = db.Column(db.String(30))  # explosive, strong, moderate, early, consolidating, pullback, dumping
    lifecycle_sub = db.Column(db.String(30))  # at_ath, near_ath, mid_decline, significant_decline, deep_decline
    
    # 🆕 Dec 26, 2025: Diagonal trendline analysis for AI learning
    # Enables learning which diagonal setups led to wins vs losses
    diagonal_pressure = db.Column(db.Float)  # -1 to +1: negative=bearish, positive=bullish
    descending_resistance = db.Column(db.Boolean)  # Is there a descending resistance trendline?
    descending_resistance_slope = db.Column(db.Float)  # Slope of descending resistance
    ascending_support = db.Column(db.Boolean)  # Is there an ascending support trendline?
    ascending_support_slope = db.Column(db.Float)  # Slope of ascending support
    diagonal_breakout_type = db.Column(db.String(30))  # bullish_breakout, bearish_breakdown, None
    resistance_proximity = db.Column(db.String(30))  # near, far, at_resistance
    support_proximity = db.Column(db.String(30))  # near, far, at_support
    
    # Timestamp
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        Index('idx_candlestick_pattern', 'candlestick_pattern'),
        Index('idx_chart_formation', 'chart_formation'),
        Index('idx_entry_quality', 'entry_quality'),
        Index('idx_pattern_success', 'pattern_led_to_success'),
        Index('idx_token_timestamp', 'token_address', 'signal_timestamp'),
        Index('idx_primary_pattern', 'primary_pattern'),
    )

class AIRejection(db.Model):
    """
    AI Rejection Learning System - Tracks tokens rejected by AI for learning from mistakes.
    
    Captures every token the AI decides not to send as a signal, allowing:
    - Manual review of rejected top performers
    - Feedback loop for AI improvement
    - Pattern analysis of what the AI is missing
    """
    __tablename__ = 'ai_rejections'
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Token identification
    token_address = db.Column(db.String(64), nullable=False, index=True)
    token_name = db.Column(db.String(200), nullable=False)
    token_symbol = db.Column(db.String(50))
    
    # Rejection details
    rejection_timestamp = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)
    rejection_reason = db.Column(db.Text, nullable=False)  # Detailed AI reasoning
    rejection_category = db.Column(db.String(50))  # TOO_RISKY, LOW_CONFIDENCE, etc.
    
    # AI scoring at rejection
    ai_confidence = db.Column(db.Float)  # 0-100
    ai_conviction = db.Column(db.Integer)  # 0-20
    
    # Token metrics at rejection
    market_cap = db.Column(db.Float)
    liquidity = db.Column(db.Float)
    price = db.Column(db.Float)
    volume_24h = db.Column(db.Float)
    
    # Social metrics
    social_score = db.Column(db.Float)
    twitter_mentions = db.Column(db.Integer)
    twitter_users = db.Column(db.Integer)
    
    # User feedback system
    marked_as_mistake = db.Column(db.Boolean, default=False, index=True)
    user_feedback = db.Column(db.Text)  # User notes on why AI was wrong
    actual_performance_1h = db.Column(db.Float)  # ROI after 1h (filled manually)
    actual_performance_24h = db.Column(db.Float)  # ROI after 24h (filled manually)
    feedback_timestamp = db.Column(db.DateTime)  # When user marked it
    
    # Learning integration
    added_to_training = db.Column(db.Boolean, default=False)  # Has this been added to AI training data?
    
    # Indexes and constraints for queries (using unique names to avoid conflicts with token_rejections table)
    __table_args__ = (
        Index('idx_ai_rej_timestamp', 'rejection_timestamp'),
        Index('idx_ai_rej_mistake', 'marked_as_mistake'),
        Index('idx_ai_rej_token', 'token_address', 'rejection_timestamp'),
        Index('idx_ai_rej_confidence', 'ai_confidence'),
        # Prevent excessive duplicates: limit to 10 rejections per token per day
        # (allows re-evaluation but prevents unbounded growth)
        Index('idx_ai_rej_dedup', 'token_address', 'rejection_category', 'rejection_timestamp'),
    )

class ExitStrategyAILearning(db.Model):
    """
    AI Exit Strategy Learning System - Pattern storage for Smart Exit AI.
    
    Stores historical patterns learned from exits to improve future timing decisions.
    Enables pattern matching: which chart setups + moonshot signals led to optimal exits.
    """
    __tablename__ = 'exit_strategy_ai_learning'
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Pattern identification
    pattern_hash = db.Column(db.String(64), unique=True, nullable=False, index=True)  # MD5 hash of pattern features
    pattern_description = db.Column(db.Text, nullable=False)  # Human-readable description
    
    # Pattern features (what makes this pattern unique)
    chart_pattern = db.Column(db.String(50))  # Candlestick pattern at exit
    trend_direction = db.Column(db.String(20))  # bullish, bearish, neutral
    rsi_range = db.Column(db.String(20))  # overbought, oversold, neutral
    momentum_state = db.Column(db.String(20))  # increasing, decreasing, stable
    volatility_regime = db.Column(db.String(20))  # HIGH, NORMAL, LOW
    moonshot_classification = db.Column(db.String(20))  # MOONSHOT, HIGH_POTENTIAL, NORMAL
    
    # Performance metrics
    win_rate = db.Column(db.Float)  # Percentage of profitable exits using this pattern
    avg_roi = db.Column(db.Float)  # Average ROI achieved with this pattern
    avg_missed_roi = db.Column(db.Float)  # Average missed ROI (for "sold too early" detection)
    max_roi_achieved = db.Column(db.Float)  # Best ROI using this pattern
    worst_roi = db.Column(db.Float)  # Worst ROI using this pattern
    
    # Learning statistics
    sample_size = db.Column(db.Integer, default=1)  # Number of times this pattern was observed
    confidence_score = db.Column(db.Float)  # AI confidence in this pattern (0-100)
    
    # Exit quality analysis
    avg_exit_quality_score = db.Column(db.Float)  # Average quality score from passive tracker
    sold_too_early_count = db.Column(db.Integer, default=0)  # How many times we exited too early
    sold_at_peak_count = db.Column(db.Integer, default=0)  # How many times we exited at/near peak
    
    # Timestamps
    first_observed = db.Column(db.DateTime, default=datetime.utcnow)
    last_updated = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, index=True)
    
    # Indexes for pattern matching queries
    __table_args__ = (
        Index('idx_pattern_moonshot', 'moonshot_classification'),
        Index('idx_pattern_volatility', 'volatility_regime'),
        Index('idx_pattern_trend', 'trend_direction'),
        Index('idx_pattern_win_rate', 'win_rate'),
        Index('idx_pattern_confidence', 'confidence_score'),
        Index('idx_last_updated', 'last_updated'),
    )

class ProductionLog(db.Model):
    """
    Real-time production event logging for deployment visibility.
    Enables workspace to see production events, errors, and debugging info.
    Auto-cleanup: Logs older than 7 days are automatically deleted.
    """
    __tablename__ = 'production_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Event classification
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)
    level = db.Column(db.String(20), nullable=False, index=True)  # INFO, WARNING, ERROR, CRITICAL
    event_type = db.Column(db.String(50), nullable=False, index=True)  # token_discovered, db_write, telegram_sent, etc.
    
    # Token context (if applicable)
    token_address = db.Column(db.String(64), index=True)
    token_name = db.Column(db.String(200))
    token_symbol = db.Column(db.String(50))
    
    # Event details
    message = db.Column(db.Text, nullable=False)  # Human-readable message
    details = db.Column(db.Text)  # JSON data for additional context
    
    # Error tracking
    error_type = db.Column(db.String(100))  # Exception type
    stack_trace = db.Column(db.Text)  # Full stack trace for errors
    
    # Performance tracking
    execution_time_ms = db.Column(db.Float)  # How long did operation take
    
    # Indexes for fast queries
    __table_args__ = (
        Index('idx_timestamp_level', 'timestamp', 'level'),
        Index('idx_event_type', 'event_type'),
        Index('idx_token_logs', 'token_address', 'timestamp'),
    )

class TokenPerformance(db.Model):
    """
    Consolidated performance tracking: one row per token with all exits.
    Makes analysis easy: see exactly how much a $10 investment would have returned.
    """
    __tablename__ = 'token_performance'
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Token identification
    token_address = db.Column(db.String(64), unique=True, nullable=False, index=True)
    token_name = db.Column(db.String(200), nullable=False)
    token_symbol = db.Column(db.String(50))
    
    # Entry metrics
    entry_timestamp = db.Column(db.DateTime, nullable=False)
    entry_market_cap = db.Column(db.Float)
    entry_price = db.Column(db.Float)
    
    # AI Learning features - captured at entry for pattern matching
    entry_liquidity = db.Column(db.Float)  # Liquidity at entry
    entry_social_score = db.Column(db.Float)  # Social score (0-100)
    entry_tweet_count = db.Column(db.Integer)  # Number of tweets
    entry_unique_users = db.Column(db.Integer)  # Unique Twitter users
    entry_volume_24h = db.Column(db.Float)  # 24h volume
    entry_age_hours = db.Column(db.Float)  # Token age in hours at entry
    conviction_score = db.Column(db.Integer)  # Conviction score (0-20)
    signal_category = db.Column(db.String(50))  # SNIPER, EARLY_ENTRY, etc.
    
    # 🆕 Dual-gate audit trail (for AI learning - Nov 27, 2025)
    signal_type = db.Column(db.String(50))  # BUY, LEARNING - the actual dual-gate decision
    entry_confidence = db.Column(db.Float)  # 0-100 AI confidence at entry
    lifecycle_stage_at_entry = db.Column(db.String(50))  # Chart lifecycle at entry
    trend_direction_at_entry = db.Column(db.String(50))  # Chart trend at entry
    trend_score_at_entry = db.Column(db.Integer)  # -5 to +5 trend score at entry
    
    # Exit 1 (TP #1 or SELL)
    exit1_timestamp = db.Column(db.DateTime)
    exit1_market_cap = db.Column(db.Float)
    exit1_price = db.Column(db.Float)
    exit1_roi_pct = db.Column(db.Float)
    exit1_type = db.Column(db.String(50))  # TAKE_PROFIT, SELL
    exit1_reason = db.Column(db.Text)  # AI reasoning for exit
    exit1_percent_sold = db.Column(db.Float)  # % of position sold
    
    # Exit 2 (TP #2 or SELL)
    exit2_timestamp = db.Column(db.DateTime)
    exit2_market_cap = db.Column(db.Float)
    exit2_price = db.Column(db.Float)
    exit2_roi_pct = db.Column(db.Float)
    exit2_type = db.Column(db.String(50))
    exit2_reason = db.Column(db.Text)
    exit2_percent_sold = db.Column(db.Float)
    
    # Exit 3 (TP #3 or SELL)
    exit3_timestamp = db.Column(db.DateTime)
    exit3_market_cap = db.Column(db.Float)
    exit3_price = db.Column(db.Float)
    exit3_roi_pct = db.Column(db.Float)
    exit3_type = db.Column(db.String(50))
    exit3_reason = db.Column(db.Text)
    exit3_percent_sold = db.Column(db.Float)
    
    # Overall performance
    total_time_held_hours = db.Column(db.Float)  # From first entry to last exit
    total_roi_pct = db.Column(db.Float)  # Weighted average ROI across all exits
    max_roi_pct = db.Column(db.Float)  # Peak ROI achieved
    
    # Investment calculator: If you invested $10, what would you get?
    investment_10_return = db.Column(db.Float)  # Following bot's exit strategy
    
    # Performance category
    outcome_category = db.Column(db.String(20))  # FAILURE (<0%), LOW_PERFORMER (0-60%), SUCCESSFUL (60%+)
    
    # 🆕 Data quality flag (Dec 3, 2025) - For onboarding mode
    training_excluded = db.Column(db.Boolean, default=False)  # True = exclude from AI training (corrupted/incomplete data)
    
    # 🆕 Similarity matching fields (Dec 6, 2025) - For tight pattern matching
    similarity_score = db.Column(db.Float)  # 0-100 composite similarity score
    similarity_category_matches = db.Column(db.Integer)  # Number of categories matched (0-5)
    entry_candlestick_pattern = db.Column(db.String(100))  # Candlestick pattern at entry
    entry_chart_formation = db.Column(db.String(100))  # Chart formation at entry
    entry_rsi_signal = db.Column(db.String(20))  # RSI signal at entry (overbought/oversold/neutral)
    entry_position = db.Column(db.String(50))  # Position relative to support/resistance
    entry_primary_signal = db.Column(db.String(50))  # Primary signal at entry (bullish/bearish/neutral)
    
    # 🆕 AI Learning Persistence (Dec 7, 2025) - Full 5-category breakdown for AI learning
    similarity_breakdown = db.Column(db.Text)  # JSON: {market: %, chart: %, social: %, lifecycle: %, security: %}
    conviction_breakdown = db.Column(db.Text)  # JSON: {factors: {}, penalties: {}, boosts: {}, final_score: N}
    
    # 🆕 Pattern matching metrics (Dec 8, 2025) - For AI pattern gate learning
    pattern_match_count = db.Column(db.Integer)  # Number of similar historical tokens matched
    historical_win_rate = db.Column(db.Float)  # Win rate of similar tokens (0.0-1.0)
    
    # 🆕 Dec 9, 2025: New AI learning sub-factors (expanding from 22 to 25)
    whale_activity_tier = db.Column(db.String(20))  # accumulation, neutral, distribution
    dex_pair_count = db.Column(db.Integer)  # Number of DEX trading pairs
    price_velocity_h1 = db.Column(db.Float)  # % change per hour (last 1 hour)
    
    # Metadata
    last_updated = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    __table_args__ = (
        Index('idx_performance_outcome', 'outcome_category'),
        Index('idx_performance_roi', 'total_roi_pct'),
        Index('idx_performance_timestamp', 'entry_timestamp'),
    )

class ExitChartPatterns(db.Model):
    """
    Stores chart patterns detected at exit signals for AI learning.
    Enables fully dynamic exits: AI learns which patterns led to dumps vs continued pumps.
    """
    __tablename__ = 'exit_chart_patterns'
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Link to exit signal - Dec 15, 2025: Added exit_signal_id for proper checkpoint linkage
    exit_signal_id = db.Column(db.Integer, db.ForeignKey('exit_signals.id'), nullable=True, index=True)
    token_address = db.Column(db.String(64), nullable=False, index=True)
    token_name = db.Column(db.String(200))  # Nullable to support existing production data
    token_symbol = db.Column(db.String(50))
    exit_timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    exit_type = db.Column(db.String(50))  # TP_1, TP_2, TP_3, SELL
    
    # ROI context at exit
    roi_at_exit = db.Column(db.Float, nullable=False)
    max_roi_before_exit = db.Column(db.Float)
    drawdown_from_peak = db.Column(db.Float)
    
    # Consolidated chart pattern (primary field for AI learning)
    chart_pattern = db.Column(db.String(100))  # Consolidated pattern from candlestick + formation
    
    # Candlestick patterns at exit
    candlestick_pattern = db.Column(db.String(100))
    candlestick_signal = db.Column(db.String(20))  # bearish_reversal, bullish_continuation, etc.
    candlestick_confidence = db.Column(db.Float)
    
    # Chart formations at exit
    chart_formation = db.Column(db.String(100))  # rising_wedge, head_shoulders_top, distribution, etc.
    formation_signal = db.Column(db.String(20))  # bearish, bullish, neutral
    formation_confidence = db.Column(db.Float)
    
    # Technical indicators at exit
    rsi = db.Column(db.Float)
    rsi_signal = db.Column(db.String(20))
    trend_direction = db.Column(db.String(20))
    trend_strength = db.Column(db.Float)
    momentum_score = db.Column(db.Float)
    
    # Support/Resistance at exit
    support_level = db.Column(db.Float)
    resistance_level = db.Column(db.Float)
    exit_position = db.Column(db.String(50))  # at_resistance, breakdown_support, mid_range
    
    # Reversal signals
    reversal_signals_count = db.Column(db.Integer)  # Number of bearish signals
    reversal_risk = db.Column(db.String(20))  # low, moderate, high
    multi_timeframe_reversal = db.Column(db.Boolean)  # Multiple timeframes showing reversal?
    
    # Volume at exit
    volume_trend = db.Column(db.String(20))
    volume_spike = db.Column(db.Boolean)  # Abnormal volume (dump or pump)
    
    # AI decision context
    ai_exit_reasoning = db.Column(db.Text)
    ai_exit_confidence = db.Column(db.Float)
    percent_exited = db.Column(db.Float)  # What % of position was exited
    
    # Outcome tracking (what happened AFTER exit)
    price_7days_later = db.Column(db.Float)  # Did it dump or pump after exit?
    roi_7days_later = db.Column(db.Float)  # ROI if held 7 more days
    was_correct_exit = db.Column(db.Boolean)  # Did it dump after exit (good timing)?
    was_premature = db.Column(db.Boolean)  # Did it pump significantly after exit (bad timing)?
    
    # Pattern effectiveness
    pattern_predicted_correctly = db.Column(db.Boolean)  # Did pattern signal lead to correct outcome?
    
    # 🎯 NEW: 5-Stage Intelligent Profit-Taking Data (Oct 31, 2025)
    # Stage 1: Market State Classification
    market_state = db.Column(db.String(50))  # exhaustion_top, healthy_correction, strong_uptrend, etc.
    
    # Stage 2: Dump Depth Prediction
    dump_severity = db.Column(db.String(20))  # MINOR, MEDIUM, SEVERE
    expected_dump_pct = db.Column(db.Float)  # Predicted dump percentage
    dump_prediction_confidence = db.Column(db.Float)  # 0-1 confidence score
    
    # Stage 3: Recovery Potential Scoring
    recovery_potential = db.Column(db.Float)  # 0-1 score for rebound likelihood
    recovery_classification = db.Column(db.String(20))  # HIGH, MODERATE, LOW, VERY_LOW
    
    # Stage 4: Historical Learning Data
    historical_cohort_size = db.Column(db.Integer)  # Number of similar past patterns
    historical_recovery_rate = db.Column(db.Float)  # % of similar patterns that recovered
    historical_avg_drawdown = db.Column(db.Float)  # Average drawdown from similar patterns
    historical_missed_upside = db.Column(db.Float)  # Average missed gains from similar patterns
    historical_match_confidence = db.Column(db.Float)  # Confidence in historical match
    
    # Stage 5: Decision Reasoning (full traceability)
    decision_primary_factors = db.Column(db.Text)  # JSON list of key factors that drove decision
    
    # 🎯 NEW: Smart Exit AI Learning System (Oct 31, 2025)
    # PART 1: Exit Score Component Breakdown
    exit_score_trend = db.Column(db.Float)  # Trend component (0-1), weight=0.35
    exit_score_structure = db.Column(db.Float)  # Support/resistance structure (0-1), weight=0.30
    exit_score_momentum = db.Column(db.Float)  # Momentum strength (0-1), weight=0.15
    exit_score_volatility = db.Column(db.Float)  # Memecoin volatility normalization, weight=0.05
    exit_score_ml_risk = db.Column(db.Float)  # ML-predicted downside risk, weight=0.15
    exit_score_final = db.Column(db.Float)  # Final weighted exit score (-1 to +1)
    
    # PART 2: Chart-Aware HOLD Boost Data (PEENK Fix)
    is_at_support_in_uptrend = db.Column(db.Boolean)  # KEY FLAG: Price at support + uptrend
    hold_boost_applied = db.Column(db.Boolean, default=False)  # Was HOLD boost applied?
    hold_boost_amount = db.Column(db.Float)  # HOLD score boost (+0.6 to +0.8)
    action_recommendation = db.Column(db.String(50))  # STRONG_HOLD, RIDE_VOLATILITY, CAUTION, SELL_ALL
    action_confidence = db.Column(db.Float)  # Confidence in action (0-1)
    
    # PART 3: Enhanced Technical Context
    trend_structure = db.Column(db.String(50))  # uptrend, downtrend, sideways, choppy
    price_at_support = db.Column(db.Boolean)  # Within ±5% of support
    price_at_resistance = db.Column(db.Boolean)  # Within ±5% of resistance
    momentum_strength = db.Column(db.Float)  # Buying/selling pressure (0-1)
    nearest_support_price = db.Column(db.Float)  # Closest support level
    nearest_resistance_price = db.Column(db.Float)  # Closest resistance level
    
    # 🆕 Phase 1 (Dec 26, 2025): Diagonal Trendline Analysis
    diagonal_pressure = db.Column(db.Float)  # -1 (bearish) to +1 (bullish) from diagonal trendlines
    diagonal_breakout_type = db.Column(db.String(50))  # 'bullish_diagonal_break', 'bearish_diagonal_break', or NULL
    descending_resistance_slope = db.Column(db.Float)  # Slope of descending resistance trendline
    ascending_support_slope = db.Column(db.Float)  # Slope of ascending support trendline
    
    # PART 4: Post-Exit Outcome Tracking (CRITICAL FOR LEARNING)
    roi_1h_after_exit = db.Column(db.Float)  # ROI 1h after exit (identifies premature exits)
    roi_4h_after_exit = db.Column(db.Float)  # ROI 4h after exit
    roi_24h_after_exit = db.Column(db.Float)  # ROI 24h after exit
    price_1h_after_exit = db.Column(db.Float)  # Price 1h after exit
    price_4h_after_exit = db.Column(db.Float)  # Price 4h after exit
    price_24h_after_exit = db.Column(db.Float)  # Price 24h after exit
    was_premature_exit = db.Column(db.Boolean)  # Token pumped >20% after exit
    missed_upside_pct = db.Column(db.Float)  # Upside missed by exiting (PEENK = +19.3%)
    exit_quality_score = db.Column(db.Float)  # Retrospective quality: 1.0=perfect, 0.0=terrible
    
    # PART 5: Context Data for ML Models
    market_cap_at_exit = db.Column(db.Float)  # Market cap at exit
    liquidity_at_exit = db.Column(db.Float)  # Liquidity at exit
    volume_24h_at_exit = db.Column(db.Float)  # 24h volume at exit
    
    # 🆕 Consolidated pattern field (Nov 29, 2025) - Single field for AI learning
    primary_pattern = db.Column(db.String(100))  # Consolidated pattern from candlestick + chart formation
    
    # Timestamp
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        Index('idx_exit_chart_type', 'exit_type'),
        Index('idx_exit_chart_roi', 'roi_at_exit'),
        Index('idx_exit_chart_formation', 'chart_formation'),
        Index('idx_exit_chart_reversal', 'reversal_risk'),
        Index('idx_exit_chart_pattern_correct', 'pattern_predicted_correctly'),
        Index('idx_exit_chart_token_time', 'token_address', 'exit_timestamp'),
        Index('idx_exit_chart_dump_severity', 'dump_severity'),
        Index('idx_exit_chart_recovery', 'recovery_potential'),
        Index('idx_exit_chart_market_state', 'market_state'),
        # Smart Exit AI Learning Indexes
        Index('idx_exit_is_at_support_uptrend', 'is_at_support_in_uptrend'),
        Index('idx_exit_action_recommendation', 'action_recommendation'),
        Index('idx_exit_was_premature', 'was_premature_exit'),
        Index('idx_exit_quality_score', 'exit_quality_score'),
        Index('idx_exit_hold_boost_applied', 'hold_boost_applied'),
        Index('idx_exit_trend_structure', 'trend_structure'),
        Index('idx_exit_primary_pattern', 'primary_pattern'),
    )

class AIExitDecisions(db.Model):
    """
    🧠 AI Exit Decision Audit Trail
    
    Stores every exit decision the AI makes for debugging and learning.
    This is CRITICAL for incident investigation (like bel token disaster).
    Previously stored in JSON files - now in database for SQL queries.
    """
    __tablename__ = 'ai_exit_decisions'
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Token identification
    token_address = db.Column(db.String(64), nullable=False, index=True)
    token_symbol = db.Column(db.String(50))
    token_name = db.Column(db.String(200))
    
    # Decision output
    action_type = db.Column(db.String(50), nullable=False, index=True)  # hold, partial, full, sell
    percent_to_exit = db.Column(db.Float, default=0.0)
    reasoning = db.Column(db.Text)  # AI's explanation
    confidence = db.Column(db.Float)  # 0-1.0
    
    # Scores that led to decision
    exit_score = db.Column(db.Float)  # Best exit action score
    hold_score = db.Column(db.Float)  # Hold action score
    score_gap = db.Column(db.Float)  # exit_score - hold_score
    threshold_required = db.Column(db.Float)  # Dynamic threshold at time of decision
    threshold_met = db.Column(db.Boolean, index=True)  # Did exit score meet threshold?
    ai_confidence_override = db.Column(db.Boolean, default=False)  # Was AI override triggered?
    
    # Position context at decision time
    current_roi = db.Column(db.Float)
    max_roi_achieved = db.Column(db.Float)
    drawdown_from_peak = db.Column(db.Float)
    time_in_trade_hours = db.Column(db.Float)
    tp_signals_sent = db.Column(db.Integer, default=0)
    
    # Technical context
    trend_direction = db.Column(db.String(20))
    momentum_score = db.Column(db.Float)
    roi_velocity_5min = db.Column(db.Float)
    
    # Market context
    current_price = db.Column(db.Float)
    entry_price = db.Column(db.Float)
    market_cap = db.Column(db.Float)
    liquidity = db.Column(db.Float)
    
    # 🔥 NEW: Danger Index columns (Nov 26, 2025)
    # These are CRITICAL for AI learning - was previously calculated but never saved!
    danger_index = db.Column(db.Float)  # Overall danger score 0-1
    danger_level = db.Column(db.String(20))  # LOW, MODERATE, HIGH, CRITICAL
    
    # Danger Index component scores (for learning which signals matter most)
    velocity_danger = db.Column(db.Float)  # 25% weight - recent price velocity
    support_danger = db.Column(db.Float)  # 20% weight - support break severity
    reversal_danger = db.Column(db.Float)  # 20% weight - multi-timeframe reversal
    liquidity_danger = db.Column(db.Float)  # 15% weight - liquidity drop
    volume_danger = db.Column(db.Float)  # 10% weight - low volume during decline
    social_danger = db.Column(db.Float)  # 5% weight - social momentum drop
    risk_danger = db.Column(db.Float)  # 5% weight - overall reversal risk
    
    # 🔥 NEW: Support/Resistance columns (explicit chart levels for AI)
    support_level = db.Column(db.Float)  # Explicit support price
    resistance_level = db.Column(db.Float)  # Explicit resistance price
    support_strength = db.Column(db.String(20))  # strong, moderate, weak
    support_proximity = db.Column(db.String(30))  # at_support, near_support, far_from_support
    support_break_detected = db.Column(db.Boolean, default=False)  # Was support broken?
    
    # 🔥 NEW: Extended velocity/acceleration (for pattern learning)
    roi_velocity_15min = db.Column(db.Float)  # Longer-term velocity
    roi_acceleration = db.Column(db.Float)  # Rate of change of velocity
    
    # 🔥 NEW: ATH tracking columns
    dump_from_ath_pct = db.Column(db.Float)  # How far down from all-time high
    time_since_ath_minutes = db.Column(db.Float)  # Minutes since ATH was reached
    
    # Decision metadata
    decision_timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        Index('idx_ai_exit_decision_token_time', 'token_address', 'decision_timestamp'),
        Index('idx_ai_exit_decision_action', 'action_type'),
        Index('idx_ai_exit_decision_threshold', 'threshold_met'),
        Index('idx_ai_exit_decision_roi', 'current_roi'),
        Index('idx_ai_exit_decision_confidence', 'confidence'),
        Index('idx_ai_exit_decision_danger', 'danger_index'),
        Index('idx_ai_exit_decision_danger_level', 'danger_level'),
        Index('idx_ai_exit_decision_support_break', 'support_break_detected'),
    )

class TokenMonitoringEvents(db.Model):
    """
    📊 Token Monitoring Event Timeline
    
    Stores monitoring events (heartbeats, price checks, ROI updates) for each position.
    Critical for debugging: "Was the bot asleep during the dump?"
    Enables timeline reconstruction and anomaly detection.
    """
    __tablename__ = 'token_monitoring_events'
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Token identification
    token_address = db.Column(db.String(64), nullable=False, index=True)
    monitoring_session_id = db.Column(db.String(64), index=True)
    
    # Event details
    event_type = db.Column(db.String(50), nullable=False, index=True)  # heartbeat, price_check, roi_update, ai_analysis, exit_signal
    event_timestamp = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    
    # Monitoring state at event time
    current_price = db.Column(db.Float)
    current_roi = db.Column(db.Float)
    current_market_cap = db.Column(db.Float)
    max_roi_seen = db.Column(db.Float)
    
    # Event payload (JSON)
    event_data = db.Column(JSONB)  # Flexible JSON storage for event-specific data
    
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        Index('idx_monitoring_event_token_time', 'token_address', 'event_timestamp'),
        Index('idx_monitoring_event_session', 'monitoring_session_id'),
        Index('idx_monitoring_event_type', 'event_type'),
    )


class ExitLearningCheckpoints(db.Model):
    """
    🎓 Exit Learning Checkpoints - Multi-Timeframe Post-Exit Tracking
    
    Records token performance at multiple intervals AFTER we exit:
    30min, 1h, 4h, 8h, 24h, 72h, 7days
    
    This allows AI to learn:
    - Did we sell too early? (token pumped after exit)
    - Did we sell at the right time? (token stayed flat or dropped)
    - What was the ATH after exit and when did it happen?
    - Was the exit pattern a good predictor of future movement?
    
    Dec 15, 2025 - Created for Exit Pattern Learning System
    """
    __tablename__ = 'exit_learning_checkpoints'
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Link to exit signal
    exit_signal_id = db.Column(db.Integer, db.ForeignKey('exit_signals.id'), nullable=False, index=True)
    monitoring_session_id = db.Column(db.String(64), index=True)
    token_address = db.Column(db.String(64), nullable=False, index=True)
    token_symbol = db.Column(db.String(50))
    
    # Exit reference data (snapshot at exit time)
    exit_timestamp = db.Column(db.DateTime, nullable=False)
    exit_price = db.Column(db.Float, nullable=False)
    exit_market_cap = db.Column(db.Float)
    exit_roi_pct = db.Column(db.Float, nullable=False)
    
    # Checkpoint timing
    checkpoint_type = db.Column(db.String(20), nullable=False)  # 30min, 1h, 4h, 8h, 24h, 72h, 7d
    checkpoint_hours = db.Column(db.Float, nullable=False)  # 0.5, 1, 4, 8, 24, 72, 168
    checkpoint_timestamp = db.Column(db.DateTime, nullable=False)
    
    # Current state at checkpoint
    current_price = db.Column(db.Float)
    current_market_cap = db.Column(db.Float)
    current_roi_vs_entry = db.Column(db.Float)  # ROI from our entry to checkpoint time
    roi_vs_exit = db.Column(db.Float)  # How much price moved SINCE we exited
    
    # ATH tracking (from exit to this checkpoint)
    ath_price_since_exit = db.Column(db.Float)  # Highest price reached between exit and checkpoint
    ath_roi_since_exit = db.Column(db.Float)  # ROI if we had held to ATH
    ath_timestamp = db.Column(db.DateTime)  # When ATH occurred
    hours_to_ath = db.Column(db.Float)  # Hours from exit to ATH
    
    # Support/Resistance interaction tracking
    support_level_at_exit = db.Column(db.Float)  # Support level when we exited
    support_touched = db.Column(db.Boolean)  # Did price touch support after exit?
    support_broken = db.Column(db.Boolean)  # Did price break below support?
    resistance_level_at_exit = db.Column(db.Float)  # Resistance when we exited
    resistance_touched = db.Column(db.Boolean)  # Did price touch resistance after exit?
    resistance_broken = db.Column(db.Boolean)  # Did price break above resistance?
    
    # Drawdown tracking
    max_drawdown_since_exit = db.Column(db.Float)  # Worst drawdown after exit (negative = down)
    
    # Learning classification at this checkpoint
    checkpoint_outcome = db.Column(db.String(30))  # MISSED_UPSIDE, OPTIMAL_EXIT, AVOIDED_DUMP
    missed_upside_pct = db.Column(db.Float)  # If MISSED_UPSIDE: how much we missed
    avoided_dump_pct = db.Column(db.Float)  # If AVOIDED_DUMP: how much dump we avoided
    
    # Metadata
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        Index('idx_exit_checkpoint_signal', 'exit_signal_id'),
        Index('idx_exit_checkpoint_type', 'checkpoint_type'),
        Index('idx_exit_checkpoint_token', 'token_address'),
        Index('idx_exit_checkpoint_outcome', 'checkpoint_outcome'),
        UniqueConstraint('exit_signal_id', 'checkpoint_type', name='uq_exit_checkpoint_type'),
    )


class ExitCohortPenalties(db.Model):
    """
    🎯 Exit Cohort Penalties - Aggregated Learning from Similar Exit Patterns
    
    Groups similar exit patterns and calculates penalty weights based on outcomes.
    When AI sees a similar exit pattern in the future, it applies these penalties
    to raise exit thresholds if this pattern historically led to "sold too early".
    
    Cohort grouping by:
    - Exit pattern fingerprint (RSI zone, momentum state, trend, support proximity)
    - Market cap band at exit
    - Exit trigger type (TP, SELL, AI_FULL)
    - Hold time bucket
    
    Dec 15, 2025 - Created for Exit Pattern Learning System
    """
    __tablename__ = 'exit_cohort_penalties'
    
    id = db.Column(db.Integer, primary_key=True)
    
    # Cohort identification (fingerprint)
    cohort_hash = db.Column(db.String(128), nullable=False, unique=True, index=True)
    
    # Cohort defining features
    rsi_zone = db.Column(db.String(20))  # oversold, neutral, overbought
    momentum_state = db.Column(db.String(20))  # strong_up, weak_up, neutral, weak_down, strong_down
    trend_direction = db.Column(db.String(20))  # uptrend, downtrend, sideways
    support_proximity = db.Column(db.String(20))  # at_support, near_support, mid_range, near_resistance, at_resistance
    market_cap_band = db.Column(db.String(20))  # tiny(<100K), small(100-500K), medium(500K-2M), large(>2M)
    exit_trigger_type = db.Column(db.String(20))  # TP_1, TP_2, TP_3, SELL, AI_FULL
    hold_time_bucket = db.Column(db.String(20))  # flash(<1h), short(1-4h), medium(4-24h), long(>24h)
    
    # Aggregated statistics
    sample_size = db.Column(db.Integer, default=0)  # Number of exits in this cohort
    
    # Early exit rate and penalty
    early_exit_count = db.Column(db.Integer, default=0)  # Exits classified as SOLD_TOO_EARLY
    early_exit_rate = db.Column(db.Float, default=0.0)  # % of exits that were too early
    avg_missed_upside = db.Column(db.Float, default=0.0)  # Average % upside missed
    max_missed_upside = db.Column(db.Float, default=0.0)  # Worst case missed upside
    
    # Late exit tracking
    late_exit_count = db.Column(db.Integer, default=0)  # Exits classified as SOLD_TOO_LATE
    late_exit_rate = db.Column(db.Float, default=0.0)
    
    # Optimal exit tracking
    optimal_exit_count = db.Column(db.Integer, default=0)  # Exits classified as OPTIMAL
    optimal_exit_rate = db.Column(db.Float, default=0.0)
    
    # Penalty weights (applied to future exits matching this cohort)
    penalty_weight = db.Column(db.Float, default=0.0)  # 0.0 = no penalty, 1.0 = max penalty
    confidence = db.Column(db.Float, default=0.0)  # Confidence in penalty (based on sample size)
    threshold_boost_pct = db.Column(db.Float, default=0.0)  # How much to raise exit thresholds (e.g., +20%)
    
    # Support-specific learning
    avg_time_to_support_after_exit = db.Column(db.Float)  # Avg hours until support touched after exit
    support_held_rate = db.Column(db.Float)  # % of times support held after exit
    
    # Decay and freshness
    last_updated = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    decay_weight = db.Column(db.Float, default=1.0)  # Decay older data (0.0-1.0)
    
    __table_args__ = (
        Index('idx_cohort_penalty_weight', 'penalty_weight'),
        Index('idx_cohort_early_exit_rate', 'early_exit_rate'),
        Index('idx_cohort_sample_size', 'sample_size'),
        Index('idx_cohort_rsi_momentum', 'rsi_zone', 'momentum_state'),
    )


class DeferAuditLog(db.Model):
    """
    Task #13: Defer Audit System + Truth Layer
    Records every Stage 3 (FK / DT) and Stage 4 (entry-timing) defer with:
    - Numeric trigger detail captured at defer time
    - 5-check Truth Layer: independent market assessment at defer moment
    - Bot expectation fields (Expectation vs Reality comparison)
    - Setup quality score (0-100)
    - Simulated MODE B outcome (filled by background checker)
    """
    __tablename__ = 'defer_audit_log'

    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # Token identification
    token_address = db.Column(db.String(64), nullable=False)
    token_name = db.Column(db.String(200))
    price_at_defer = db.Column(db.Float)
    age_hours = db.Column(db.Float)
    lifecycle_stage = db.Column(db.String(80))
    dexscreener_url = db.Column(db.String(200))

    # Bot expectation at defer time
    bot_lifecycle_stage = db.Column(db.String(80))
    bot_pattern_detected = db.Column(db.String(120))
    bot_trend_assessment = db.Column(db.String(80))

    # Defer classification
    defer_type = db.Column(db.String(10))   # 'FK', 'DT', 'S4'
    defer_reason = db.Column(db.Text)
    defer_detail_json = db.Column(JSONB)    # falling_knife_analysis dict

    # Truth Layer (5 independent checks — computed fresh at defer time)
    truth_trend = db.Column(db.String(20))               # UPTREND / DOWNTREND / NEUTRAL
    truth_hl_score = db.Column(db.Integer)               # -10 to +10
    truth_support_proximity = db.Column(db.Boolean)
    truth_pattern = db.Column(db.String(60))             # NO_PATTERN / ASCENDING_TRIANGLE / BULL_FLAG / HIGHER_LOW_ONLY
    truth_trendline_context = db.Column(db.String(30))   # BELOW_RESISTANCE / ABOVE_SUPPORT / NEUTRAL
    setup_quality_score = db.Column(db.Integer)          # 0-100

    # Candle snapshot for chart rendering (last 30 candles)
    candles_json = db.Column(JSONB)

    # Outcome tracking (filled by background job over 4 hours)
    tracking_prices_json = db.Column(JSONB)   # list of {ts, price} snapshots
    simulated_max_roi = db.Column(db.Float)
    simulated_exit_roi = db.Column(db.Float)
    verdict = db.Column(db.String(25))        # WINNER_MISSED / CORRECT_BLOCK / UNCLEAR
    root_causes_json = db.Column(JSONB)       # array of cause tags
    verdict_detail = db.Column(db.Text)

    __table_args__ = (
        Index('idx_dal_created_at', 'created_at'),
        Index('idx_dal_verdict', 'verdict'),
        Index('idx_dal_defer_type', 'defer_type'),
        Index('idx_dal_token_address', 'token_address'),
    )


class TradeAuditLog(db.Model):
    """
    Task #14: Trade Audit System.
    One row per BUY signal — captures the full market snapshot at entry time
    and is later linked to the real outcome stored in exit_signals.
    """
    __tablename__ = 'trade_audit_log'

    id = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # Token identification
    token_address = db.Column(db.String(64), nullable=False)
    token_name    = db.Column(db.String(200))
    entry_price   = db.Column(db.Float)
    age_hours     = db.Column(db.Float)
    dexscreener_url = db.Column(db.String(200))

    # Bot expectations at signal time
    signal_tier        = db.Column(db.String(30))   # STRONG_BUY / BUY / SPECULATIVE
    entry_type         = db.Column(db.String(30))   # BREAKOUT / SUPPORT / TREND / SPECULATIVE
    confirmed_pattern  = db.Column(db.String(80))   # pattern name or None
    pattern_confidence = db.Column(db.Float)        # 0–100
    bot_lifecycle_stage = db.Column(db.String(80))  # Stage1 / Stage2 / etc.
    bot_trend_direction = db.Column(db.String(30))  # BULLISH / BEARISH / NEUTRAL
    entry_score        = db.Column(db.Float)        # 0–100 composite pipeline score
    pressure_score     = db.Column(db.Float)        # 0–100 momentum pressure

    # Truth Layer (5 independent checks — computed fresh at signal time)
    truth_trend             = db.Column(db.String(20))   # UPTREND / DOWNTREND / NEUTRAL
    truth_hl_score          = db.Column(db.Integer)      # -10 to +10
    truth_support_proximity = db.Column(db.Boolean)
    truth_pattern           = db.Column(db.String(60))   # NO_PATTERN / ASCENDING_TRIANGLE / etc.
    truth_trendline_context = db.Column(db.String(30))   # BELOW_RESISTANCE / ABOVE_SUPPORT / NEUTRAL
    setup_quality_score     = db.Column(db.Integer)      # 0–100

    # Candle snapshot for chart rendering (last 30 candles)
    candles_json = db.Column(JSONB)

    # Outcome — filled by background linker after position closes
    exit_signal_id   = db.Column(db.Integer, db.ForeignKey('exit_signals.id'), nullable=True, index=True)
    real_exit_roi_pct = db.Column(db.Float)         # exit_roi_pct from exit_signals
    real_max_roi_pct  = db.Column(db.Float)         # max_roi_pct from exit_signals
    outcome_category  = db.Column(db.String(20))    # WIN / LOSS / BREAKEVEN
    root_causes_json  = db.Column(JSONB)            # list of cause tag strings
    outcome_linked_at = db.Column(db.DateTime)      # timestamp when linker resolved this row

    __table_args__ = (
        Index('idx_tal_created_at',       'created_at'),
        Index('idx_tal_outcome_category', 'outcome_category'),
        Index('idx_tal_token_address',    'token_address'),
        Index('idx_tal_outcome_linked',   'outcome_linked_at'),
    )


class SignalOutcome(db.Model):
    """
    Task #18: Independent 4-hour price tracker for every BUY signal.
    Outcome assigned from price action alone — not from actual exit signals.

    WIN       : peak_roi >= +30% above entry price
    LOSS      : price dropped >= -20% below entry price (trough_roi <= -20)
    BREAKEVEN : after 4 hours, neither threshold was hit
    """
    __tablename__ = 'signal_outcomes'

    id         = db.Column(db.Integer, primary_key=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)

    token_address  = db.Column(db.String(64),  nullable=False, index=True)
    token_name     = db.Column(db.String(200),  nullable=False)
    token_symbol   = db.Column(db.String(50))

    entry_price      = db.Column(db.Float, nullable=False)
    signal_tier      = db.Column(db.String(30))   # STRONG_BUY / BUY / SPECULATIVE
    entry_type       = db.Column(db.String(30))   # SUPPORT / BREAKOUT / TREND
    entry_score      = db.Column(db.Integer)      # 0-100 total pipeline score
    conviction_score = db.Column(db.Integer)
    ai_confidence    = db.Column(db.Float)
    lifecycle_stage  = db.Column(db.String(50))

    tracking_prices_json = db.Column(JSONB)        # [{ts, price}, …]

    outcome      = db.Column(db.String(20), index=True)  # WIN / LOSS / BREAKEVEN / null while pending
    peak_roi     = db.Column(db.Float)    # highest % above entry (positive = good)
    trough_roi   = db.Column(db.Float)    # lowest % reached (negative = bad)
    exit_roi     = db.Column(db.Float)    # % at resolution time
    hold_minutes = db.Column(db.Integer)
    resolved_at  = db.Column(db.DateTime)

    __table_args__ = (
        Index('idx_so_created_at',    'created_at'),
        Index('idx_so_token_address', 'token_address'),
        Index('idx_so_outcome',       'outcome'),
    )


class PipelineOutcomeLog(db.Model):
    """
    Task #21: One row per pipeline evaluation outcome (first evaluation only).
    Powers the hourly evaluation timeline in the admin report.
    Suppresses individual Telegram defer alerts — all info is here.
    outcome_type: HOLDER / FK / DT / S4 / NO_PATTERN / HARD_BLOCK / LOW_SCORE
    """
    __tablename__ = 'pipeline_outcome_log'

    id             = db.Column(db.Integer, primary_key=True)
    evaluated_at   = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    token_name     = db.Column(db.String(200), nullable=False)
    token_address  = db.Column(db.String(64),  nullable=False)
    market_cap_usd = db.Column(db.Float)
    stage_blocked  = db.Column(db.String(40),  nullable=False)
    outcome_type   = db.Column(db.String(20),  nullable=False)
    defer_reason   = db.Column(db.Text)

    __table_args__ = (
        Index('idx_pol_evaluated_at',  'evaluated_at'),
        Index('idx_pol_token_address', 'token_address'),
    )


class AIDecision(db.Model):
    __tablename__ = 'ai_decisions'

    id = db.Column(db.Integer, primary_key=True)
    token_address = db.Column(db.String(64), nullable=False)
    token_name = db.Column(db.String(200))
    token_symbol = db.Column(db.String(50))

    decision = db.Column(db.String(10), nullable=False)
    confidence = db.Column(db.Integer, nullable=False)
    token_quality_score = db.Column(db.Integer)
    token_quality_grade = db.Column(db.String(1))
    entry_timing_score = db.Column(db.Integer)
    entry_timing_grade = db.Column(db.String(1))
    position_size = db.Column(db.String(10))

    reasoning = db.Column(db.Text)
    quality_strengths = db.Column(db.Text)
    quality_weaknesses = db.Column(db.Text)
    timing_structure = db.Column(db.Text)
    timing_momentum = db.Column(db.Text)
    risk_reward = db.Column(db.String(20))

    market_cap = db.Column(db.Float)
    liquidity = db.Column(db.Float)
    volume_24h = db.Column(db.Float)
    volume_5m = db.Column(db.Float)
    price_at_eval = db.Column(db.Float)
    age_hours = db.Column(db.Float)
    holder_count = db.Column(db.Integer)
    top10_concentration = db.Column(db.Float)
    social_score = db.Column(db.Integer)
    rsi = db.Column(db.Float)
    trend_direction = db.Column(db.String(20))

    evaluation_type = db.Column(db.String(15), nullable=False)
    evaluation_number = db.Column(db.Integer, default=1)
    wait_token_id = db.Column(db.Integer)
    previous_decision_id = db.Column(db.Integer)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    data_collection_ms = db.Column(db.Integer)
    ai_call_ms = db.Column(db.Integer)
    total_latency_ms = db.Column(db.Integer)

    model_used = db.Column(db.String(50))
    prompt_version = db.Column(db.String(10))
    api_cost_usd = db.Column(db.Float)

    outcome_roi_1h = db.Column(db.Float)
    outcome_roi_4h = db.Column(db.Float)
    outcome_roi_24h = db.Column(db.Float)
    outcome_category = db.Column(db.String(20))
    outcome_updated_at = db.Column(db.DateTime)

    __table_args__ = (
        Index('idx_ai_dec_token', 'token_address'),
        Index('idx_ai_dec_decision', 'decision'),
        Index('idx_ai_dec_created', 'created_at'),
        Index('idx_ai_dec_eval_type', 'evaluation_type'),
    )


class AIWaitQueue(db.Model):
    __tablename__ = 'ai_wait_queue'

    id = db.Column(db.Integer, primary_key=True)
    token_address = db.Column(db.String(64), nullable=False)
    token_name = db.Column(db.String(200))
    token_symbol = db.Column(db.String(50))

    status = db.Column(db.String(15), nullable=False, default='WAITING')
    priority_score = db.Column(db.Float)

    initial_decision_id = db.Column(db.Integer, nullable=False)
    latest_decision_id = db.Column(db.Integer)

    trigger_conditions = db.Column(db.Text, nullable=False)
    invalidation_condition = db.Column(db.Text)

    evaluation_count = db.Column(db.Integer, default=1)
    price_at_creation = db.Column(db.Float)
    current_price = db.Column(db.Float)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    max_wait_until = db.Column(db.DateTime, nullable=False)
    last_checked_at = db.Column(db.DateTime)
    last_evaluation_at = db.Column(db.DateTime)
    resolved_at = db.Column(db.DateTime)

    resolution_reason = db.Column(db.String(50))

    __table_args__ = (
        Index('idx_ai_wait_token', 'token_address'),
        Index('idx_ai_wait_status', 'status'),
        Index('idx_ai_wait_created', 'created_at'),
    )


class AISystemMetrics(db.Model):
    __tablename__ = 'ai_system_metrics'

    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, unique=True)

    total_evaluations = db.Column(db.Integer, default=0)
    buy_count = db.Column(db.Integer, default=0)
    wait_count = db.Column(db.Integer, default=0)
    skip_count = db.Column(db.Integer, default=0)

    wait_to_buy_conversions = db.Column(db.Integer, default=0)
    wait_expired = db.Column(db.Integer, default=0)
    wait_invalidated = db.Column(db.Integer, default=0)

    trades_completed = db.Column(db.Integer, default=0)
    wins = db.Column(db.Integer, default=0)
    losses = db.Column(db.Integer, default=0)
    avg_win_roi = db.Column(db.Float)
    avg_loss_roi = db.Column(db.Float)

    avg_confidence_winners = db.Column(db.Float)
    avg_confidence_losers = db.Column(db.Float)

    total_api_cost_usd = db.Column(db.Float, default=0)
    total_api_calls = db.Column(db.Integer, default=0)

    avg_total_latency_ms = db.Column(db.Integer)
    max_total_latency_ms = db.Column(db.Integer)

    prompt_version = db.Column(db.String(10))

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        Index('idx_ai_metrics_date', 'date'),
    )