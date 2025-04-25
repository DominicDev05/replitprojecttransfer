"""
Database Models for the Memecoin Signal Bot

This module defines the database models used to store token data, signals, and pipeline metrics.
"""

from datetime import datetime
from flask_sqlalchemy import SQLAlchemy

# This will be initialized in main.py
db = SQLAlchemy()

class Token(db.Model):
    """Token model for storing discovered tokens"""
    id = db.Column(db.Integer, primary_key=True)
    address = db.Column(db.String(64), unique=True, nullable=False)
    name = db.Column(db.String(128), nullable=True)
    symbol = db.Column(db.String(32), nullable=True)
    creation_time = db.Column(db.DateTime, nullable=True)
    discovery_time = db.Column(db.DateTime, default=datetime.utcnow)
    market_cap = db.Column(db.Float, nullable=True)
    liquidity = db.Column(db.Float, nullable=True)
    price = db.Column(db.Float, nullable=True)
    volume_24h = db.Column(db.Float, nullable=True)
    holders = db.Column(db.Integer, nullable=True)
    creator_address = db.Column(db.String(64), nullable=True)
    security_score = db.Column(db.Integer, nullable=True)
    social_score = db.Column(db.Integer, nullable=True)
    risk_level = db.Column(db.Integer, nullable=True)
    is_filtered = db.Column(db.Boolean, default=False)
    is_security_verified = db.Column(db.Boolean, default=False)
    is_social_verified = db.Column(db.Boolean, default=False)
    has_buy_signal = db.Column(db.Boolean, default=False)
    has_sell_signal = db.Column(db.Boolean, default=False)
    has_take_profit_signal = db.Column(db.Boolean, default=False)
    confidence_score = db.Column(db.Integer, nullable=True)
    last_updated = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def __repr__(self):
        return f"<Token {self.symbol} ({self.address[:8]}...)>"

class Signal(db.Model):
    """Signal model for storing buy/sell/take profit signals"""
    id = db.Column(db.Integer, primary_key=True)
    token_id = db.Column(db.Integer, db.ForeignKey('token.id'), nullable=False)
    token = db.relationship('Token', backref=db.backref('signals', lazy=True))
    signal_type = db.Column(db.String(16), nullable=False)  # BUY, SELL, TAKE_PROFIT
    confidence = db.Column(db.Integer, nullable=True)
    price_at_signal = db.Column(db.Float, nullable=True)
    market_cap_at_signal = db.Column(db.Float, nullable=True)
    volume_at_signal = db.Column(db.Float, nullable=True)
    risk_level = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    sent_to_telegram = db.Column(db.Boolean, default=False)
    message_id = db.Column(db.Integer, nullable=True)  # Telegram message ID if sent

    def __repr__(self):
        return f"<Signal {self.signal_type} for {self.token.symbol} @ {self.price_at_signal}>"

class PipelineMetric(db.Model):
    """Pipeline metrics for tracking performance"""
    id = db.Column(db.Integer, primary_key=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    tokens_discovered = db.Column(db.Integer, default=0)
    tokens_filtered = db.Column(db.Integer, default=0)
    tokens_security_verified = db.Column(db.Integer, default=0)
    tokens_social_verified = db.Column(db.Integer, default=0)
    signals_generated = db.Column(db.Integer, default=0)
    api_errors = db.Column(db.Integer, default=0)
    api_fallbacks_used = db.Column(db.Integer, default=0)
    birdeye_status = db.Column(db.String(16), default="unknown")
    dexscreener_status = db.Column(db.String(16), default="unknown")
    jupiter_status = db.Column(db.String(16), default="unknown")
    pipeline_iteration = db.Column(db.Integer, default=0)
    
    def __repr__(self):
        return f"<PipelineMetric {self.timestamp} - {self.tokens_discovered} discovered>"

class ApiHealthLog(db.Model):
    """API health log for monitoring API status"""
    id = db.Column(db.Integer, primary_key=True)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    api_name = db.Column(db.String(32), nullable=False)
    status = db.Column(db.String(16), nullable=False)  # healthy, degraded, down
    response_time_ms = db.Column(db.Integer, nullable=True)
    error_message = db.Column(db.Text, nullable=True)
    
    def __repr__(self):
        return f"<ApiHealthLog {self.api_name} ({self.status}) @ {self.timestamp}>"