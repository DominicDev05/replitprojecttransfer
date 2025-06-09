from app import db
from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, Text

class TrackedSignal(db.Model):
    __tablename__ = 'tracked_signals'
    
    id = Column(Integer, primary_key=True)
    token_name = Column(String(255), nullable=False)
    token_symbol = Column(String(50), nullable=False)
    token_address = Column(String(255), nullable=False, unique=True)
    
    # Signal data
    signal_timestamp = Column(DateTime, default=datetime.utcnow, nullable=False)
    signal_type = Column(String(20), nullable=False)  # SNIPER or EARLY_ENTRY
    conviction_score = Column(Integer, nullable=False)  # 0-12
    confidence_percentage = Column(Float, nullable=False)  # Derived from conviction
    
    # Market data at signal time
    market_cap_at_signal = Column(Float, nullable=False)
    volume_5min_at_signal = Column(Float, nullable=False)
    liquidity_at_signal = Column(Float, nullable=False)
    price_at_signal = Column(Float, nullable=True)
    
    # Social metrics
    tweet_count = Column(Integer, nullable=True)
    unique_users = Column(Integer, nullable=True)
    avg_engagement = Column(Float, nullable=True)
    social_score = Column(Float, nullable=True)
    
    # Performance tracking (updated later)
    price_10m = Column(Float, nullable=True)
    price_30m = Column(Float, nullable=True)
    price_1h = Column(Float, nullable=True)
    price_24h = Column(Float, nullable=True)
    
    # ROI calculations
    roi_10m = Column(Float, nullable=True)
    roi_30m = Column(Float, nullable=True)
    roi_1h = Column(Float, nullable=True)
    roi_24h = Column(Float, nullable=True)
    
    # Status tracking
    is_active = Column(Boolean, default=True)
    last_price_update = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)
    
    def __repr__(self):
        return f'<TrackedSignal {self.token_symbol}: {self.conviction_score}/12 at {self.signal_timestamp}>'
    
    def calculate_roi(self, current_price: float, timeframe: str) -> float:
        """Calculate ROI for a given timeframe"""
        if not self.price_at_signal or self.price_at_signal == 0:
            return 0.0
        
        roi = ((current_price - self.price_at_signal) / self.price_at_signal) * 100
        
        # Update the appropriate ROI field
        if timeframe == '10m':
            self.roi_10m = roi
            self.price_10m = current_price
        elif timeframe == '30m':
            self.roi_30m = roi
            self.price_30m = current_price
        elif timeframe == '1h':
            self.roi_1h = roi
            self.price_1h = current_price
        elif timeframe == '24h':
            self.roi_24h = roi
            self.price_24h = current_price
            
        self.last_price_update = datetime.utcnow()
        return roi

class SignalPerformanceMetrics(db.Model):
    __tablename__ = 'signal_performance_metrics'
    
    id = Column(Integer, primary_key=True)
    date = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    # Daily statistics
    total_signals = Column(Integer, default=0)
    sniper_signals = Column(Integer, default=0)
    early_entry_signals = Column(Integer, default=0)
    
    # Performance metrics
    avg_conviction_score = Column(Float, nullable=True)
    avg_roi_10m = Column(Float, nullable=True)
    avg_roi_30m = Column(Float, nullable=True)
    avg_roi_1h = Column(Float, nullable=True)
    avg_roi_24h = Column(Float, nullable=True)
    
    # Success rates (positive ROI)
    success_rate_10m = Column(Float, nullable=True)
    success_rate_30m = Column(Float, nullable=True)
    success_rate_1h = Column(Float, nullable=True)
    success_rate_24h = Column(Float, nullable=True)
    
    # Best/worst performers
    best_performer_24h = Column(String(255), nullable=True)
    best_roi_24h = Column(Float, nullable=True)
    worst_performer_24h = Column(String(255), nullable=True)
    worst_roi_24h = Column(Float, nullable=True)
    
    def __repr__(self):
        return f'<SignalMetrics {self.date.strftime("%Y-%m-%d")}: {self.total_signals} signals>'