import os
from datetime import datetime
from sqlalchemy import Index
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase

class Base(DeclarativeBase):
    pass

# Initialize database
db = SQLAlchemy(model_class=Base)

# Create app for database context
app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL")
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_recycle": 300,
    "pool_pre_ping": True,
}
db.init_app(app)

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
    
    # Entry signal details
    entry_signal_type = db.Column(db.String(50))  # EARLY_ENTRY, SNIPER, LEARNING
    entry_conviction_score = db.Column(db.Integer)
    entry_ai_confidence = db.Column(db.Float)
    
    # Exit metrics
    exit_timestamp = db.Column(db.DateTime, nullable=False)
    exit_price = db.Column(db.Float, nullable=False)
    exit_market_cap = db.Column(db.Float)
    
    # Exit signal details
    exit_type = db.Column(db.String(50), nullable=False)  # TAKE_PROFIT, SELL, AI_PARTIAL, AI_FULL
    exit_roi_pct = db.Column(db.Float, nullable=False)  # ROI at exit
    max_roi_pct = db.Column(db.Float)  # Maximum ROI achieved
    hours_held = db.Column(db.Float)  # Time from entry to exit
    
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
    
    # Indexes for AI learning queries
    __table_args__ = (
        Index('idx_exit_type', 'exit_type'),
        Index('idx_exit_timestamp', 'exit_timestamp'),
        Index('idx_outcome_category', 'outcome_category'),
        Index('idx_entry_signal_type', 'entry_signal_type'),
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
    
    # Signal metrics
    roi_at_signal = db.Column(db.Float)  # ROI when signal was sent
    price_at_signal = db.Column(db.Float)
    market_cap_at_signal = db.Column(db.Float)
    
    # Monitoring state
    monitoring_active = db.Column(db.Boolean, default=True)  # False after SELL or 3rd TP
    tp_count = db.Column(db.Integer, default=0)  # Running count of TP signals
    
    # Session tracking (prevents stale signal checks across restarts)
    monitoring_session_id = db.Column(db.String(64), index=True)  # UUID for each monitoring session
    monitoring_session_start = db.Column(db.DateTime)  # When monitoring session started
    
    # Indexes and constraints for fast lookups and duplicate prevention
    __table_args__ = (
        Index('idx_token_signal_time', 'token_address', 'signal_timestamp'),
        Index('idx_token_monitoring', 'token_address', 'monitoring_active'),
        Index('idx_session_id', 'monitoring_session_id'),
        # Unique constraint to prevent duplicate signals (database-level enforcement)
        db.UniqueConstraint('token_address', 'monitoring_session_id', 'signal_type', 
                          name='uq_token_session_signal'),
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
    
    # Monitoring tracking
    monitoring_started = db.Column(db.Boolean, default=False)
    monitoring_session_id = db.Column(db.String(64))  # Link to SignalHistory
    
    # Outcome tracking
    final_outcome = db.Column(db.String(50))  # WIN, LOSS, MONITORING, REJECTED, etc.
    final_roi = db.Column(db.Float)
    
    __table_args__ = (
        Index('idx_discovered_at', 'first_discovered_at'),
        Index('idx_was_signaled', 'was_signaled'),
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