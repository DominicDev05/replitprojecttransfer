"""
Database Models for Coin Catcher Bot

This module contains all database models including the new SignalHistory
table for tracking bot performance and enabling self-learning.
"""

import os
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase

class Base(DeclarativeBase):
    pass

db = SQLAlchemy(model_class=Base)

class SignalHistory(db.Model):
    """
    Signal History table to track all bot recommendations and their performance.
    This enables self-learning and continuous improvement of predictions.
    """
    __tablename__ = 'signal_history'

    id = db.Column(db.Integer, primary_key=True)
    token_address = db.Column(db.String(64), nullable=False, index=True)
    name = db.Column(db.String(128), nullable=False)
    symbol = db.Column(db.String(32), nullable=False)
    signal_time = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    # Signal data at time of recommendation
    entry_price = db.Column(db.Float, nullable=False)
    market_cap_entry = db.Column(db.Float)
    confidence_score = db.Column(db.Float, nullable=False)  # ML prediction score
    risk_score = db.Column(db.Float, nullable=False)
    social_score = db.Column(db.Float, nullable=False)
    liquidity_usd = db.Column(db.Float)
    volume_5m = db.Column(db.Float)
    
    # Strategy data
    strategy_type = db.Column(db.String(64))  # High-Momentum, Strong Growth, etc.
    take_profit_targets = db.Column(db.Text)  # JSON string of targets
    stop_loss_pct = db.Column(db.Float)
    
    # Real-time performance tracking
    current_price = db.Column(db.Float)
    max_price = db.Column(db.Float)
    min_price = db.Column(db.Float)
    pnl_percentage = db.Column(db.Float, default=0.0)
    max_drawdown = db.Column(db.Float, default=0.0)
    duration_hours = db.Column(db.Float, default=0.0)
    
    # Performance milestones
    hit_2x = db.Column(db.Boolean, default=False)
    hit_5x = db.Column(db.Boolean, default=False)
    hit_10x = db.Column(db.Boolean, default=False)
    max_multiplier = db.Column(db.Float, default=1.0)
    
    # Outcome classification
    is_profitable = db.Column(db.Boolean, default=None)  # None=pending, True/False=determined
    outcome_category = db.Column(db.String(32))  # 'success', 'failure', 'rug', 'stagnant'
    final_roi = db.Column(db.Float)  # Final return when signal is closed
    
    # Tracking metadata
    is_active = db.Column(db.Boolean, default=True)  # Still tracking this signal
    is_archived = db.Column(db.Boolean, default=False)  # Moved to archive
    last_updated = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    notes = db.Column(db.Text)
    
    def __repr__(self):
        return f'<SignalHistory {self.symbol} @ ${self.entry_price} ({self.pnl_percentage:.1f}%)>'
    
    def to_dict(self):
        """Convert to dictionary for JSON serialization"""
        return {
            'id': self.id,
            'token_address': self.token_address,
            'name': self.name,
            'symbol': self.symbol,
            'signal_time': self.signal_time.isoformat() if self.signal_time else None,
            'entry_price': self.entry_price,
            'current_price': self.current_price,
            'pnl_percentage': self.pnl_percentage,
            'max_drawdown': self.max_drawdown,
            'confidence_score': self.confidence_score,
            'risk_score': self.risk_score,
            'social_score': self.social_score,
            'is_profitable': self.is_profitable,
            'outcome_category': self.outcome_category,
            'duration_hours': self.duration_hours,
            'strategy_type': self.strategy_type,
            'hit_2x': self.hit_2x,
            'hit_5x': self.hit_5x,
            'hit_10x': self.hit_10x,
            'max_multiplier': self.max_multiplier
        }

class TokenMemory(db.Model):
    """
    24-hour memory of processed tokens to avoid duplicates
    """
    __tablename__ = 'token_memory'
    
    id = db.Column(db.Integer, primary_key=True)
    token_address = db.Column(db.String(64), nullable=False, unique=True, index=True)
    token_name = db.Column(db.String(128))
    token_symbol = db.Column(db.String(32))
    processed_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    outcome = db.Column(db.String(32))  # 'market_fail', 'security_fail', 'social_fail', 'signal_sent'
    
    def __repr__(self):
        return f'<TokenMemory {self.token_symbol} - {self.outcome}>'

class ModelPerformance(db.Model):
    """
    Track ML model performance metrics over time
    """
    __tablename__ = 'model_performance'
    
    id = db.Column(db.Integer, primary_key=True)
    model_version = db.Column(db.String(32), nullable=False)
    evaluation_date = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    
    # Performance metrics
    precision = db.Column(db.Float)
    recall = db.Column(db.Float)
    f1_score = db.Column(db.Float)
    accuracy = db.Column(db.Float)
    
    # Counts
    total_signals = db.Column(db.Integer, default=0)
    true_positives = db.Column(db.Integer, default=0)
    false_positives = db.Column(db.Integer, default=0)
    true_negatives = db.Column(db.Integer, default=0)
    false_negatives = db.Column(db.Integer, default=0)
    
    # ROI tracking
    avg_roi_winners = db.Column(db.Float)
    avg_roi_losers = db.Column(db.Float)
    win_rate = db.Column(db.Float)
    
    notes = db.Column(db.Text)
    
    def __repr__(self):
        return f'<ModelPerformance v{self.model_version} - P:{self.precision:.2f} R:{self.recall:.2f}>'