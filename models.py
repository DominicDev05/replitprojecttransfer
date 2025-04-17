"""
Database models for the Solana token discovery system
"""

from datetime import datetime
from app import db

class Token(db.Model):
    """
    Token model representing a discovered Solana token
    """
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=True)
    symbol = db.Column(db.String(50), nullable=True)
    address = db.Column(db.String(200), unique=True, nullable=False)
    price_usd = db.Column(db.Float, nullable=True)
    market_cap = db.Column(db.Float, nullable=True)
    liquidity_usd = db.Column(db.Float, nullable=True)
    volume_24h = db.Column(db.Float, nullable=True)
    price_change_24h = db.Column(db.Float, nullable=True)
    created_at = db.Column(db.DateTime, nullable=True)
    discovery_time = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    discovery_source = db.Column(db.String(100), nullable=True)
    last_updated = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Security and verification metrics
    verified = db.Column(db.Boolean, default=False)
    security_score = db.Column(db.Integer, nullable=True)  # 0-100
    social_score = db.Column(db.Integer, nullable=True)    # 0-100
    liquidity_locked = db.Column(db.Boolean, nullable=True)
    mint_disabled = db.Column(db.Boolean, nullable=True)
    
    # Trading signals status
    signal_status = db.Column(db.String(50), default="discovered")  # discovered, verified, buy, take_profit, sell
    confidence_score = db.Column(db.Integer, nullable=True)  # 0-100
    risk_level = db.Column(db.Integer, nullable=True)  # 1-5
    price_target_min = db.Column(db.Float, nullable=True)
    price_target_max = db.Column(db.Float, nullable=True)
    signal_time = db.Column(db.DateTime, nullable=True)
    
    # JSON fields for complex data
    metrics_data = db.Column(db.JSON, nullable=True)  # Detailed metrics
    security_data = db.Column(db.JSON, nullable=True)  # Detailed security data
    social_data = db.Column(db.JSON, nullable=True)  # Social metrics
    
    def __repr__(self):
        return f"<Token {self.symbol} ({self.address[:10]}...)>"
    
    def to_dict(self):
        """Convert token to dictionary for API responses"""
        return {
            'id': self.id,
            'name': self.name,
            'symbol': self.symbol,
            'address': self.address,
            'price_usd': self.price_usd,
            'market_cap': self.market_cap,
            'liquidity_usd': self.liquidity_usd,
            'volume_24h': self.volume_24h,
            'price_change_24h': self.price_change_24h,
            'discovery_time': self.discovery_time.isoformat() if self.discovery_time else None,
            'discovery_source': self.discovery_source,
            'security_score': self.security_score,
            'social_score': self.social_score,
            'signal_status': self.signal_status,
            'confidence_score': self.confidence_score,
            'risk_level': self.risk_level
        }

class TradingSignal(db.Model):
    """
    Trading signal model representing buy/sell/take_profit signals for tracked tokens
    """
    id = db.Column(db.Integer, primary_key=True)
    token_id = db.Column(db.Integer, db.ForeignKey('token.id'), nullable=False)
    token = db.relationship('Token', backref=db.backref('signals', lazy=True))
    
    signal_type = db.Column(db.String(50), nullable=False)  # buy, take_profit, sell
    price_usd = db.Column(db.Float, nullable=True)
    market_cap = db.Column(db.Float, nullable=True)
    confidence_score = db.Column(db.Integer, nullable=True)  # 0-100
    reason = db.Column(db.String(255), nullable=True)
    metrics_data = db.Column(db.JSON, nullable=True)  # Detailed metrics at signal time
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    sent = db.Column(db.Boolean, default=False)
    
    def __repr__(self):
        return f"<TradingSignal {self.signal_type} for {self.token_id} at {self.created_at}>"
    
    def to_dict(self):
        """Convert signal to dictionary for API responses"""
        return {
            'id': self.id,
            'token_id': self.token_id,
            'token_symbol': self.token.symbol if self.token else None,
            'token_address': self.token.address if self.token else None,
            'signal_type': self.signal_type,
            'price_usd': self.price_usd,
            'market_cap': self.market_cap,
            'confidence_score': self.confidence_score,
            'reason': self.reason,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'sent': self.sent
        }

class DiscoveryRun(db.Model):
    """
    Record of token discovery pipeline runs
    """
    id = db.Column(db.Integer, primary_key=True)
    source = db.Column(db.String(100), nullable=False)  # birdeye, dexscreener, jupiter, etc.
    tokens_found = db.Column(db.Integer, default=0)
    tokens_saved = db.Column(db.Integer, default=0)  # Tokens that passed filtering
    start_time = db.Column(db.DateTime, default=datetime.utcnow)
    end_time = db.Column(db.DateTime, nullable=True)
    status = db.Column(db.String(50), default="running")  # running, completed, failed
    error_message = db.Column(db.Text, nullable=True)
    
    def __repr__(self):
        return f"<DiscoveryRun {self.source} at {self.start_time}>"