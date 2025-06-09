"""
Signal Performance Tracker

Tracks all generated signals and their performance over time for ROI analysis.
"""

import logging
import asyncio
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from app import db
from models import TrackedSignal, SignalPerformanceMetrics
import aiohttp
from simple_market_validator import SimpleMarketValidator

logger = logging.getLogger(__name__)

class SignalTracker:
    """
    Tracks signal performance and calculates ROI metrics
    """
    
    def __init__(self):
        """Initialize the signal tracker"""
        self.market_validator = SimpleMarketValidator()
        self.session = None
    
    async def ensure_session(self):
        """Ensure we have an active HTTP session"""
        if not self.session:
            self.session = aiohttp.ClientSession()
    
    async def close(self):
        """Close the HTTP session"""
        if self.session:
            await self.session.close()
            self.session = None
    
    def save_signal(self, token_data: Dict[str, Any], signal_type: str, conviction_score: int) -> bool:
        """
        Save a new signal to the database for tracking
        
        Args:
            token_data: Token data dictionary
            signal_type: SNIPER or EARLY_ENTRY
            conviction_score: Conviction score (0-12)
            
        Returns:
            Success status
        """
        try:
            # Extract data with safe defaults
            token_name = token_data.get('name', 'Unknown')
            token_symbol = token_data.get('symbol', 'UNK')
            token_address = token_data.get('address', '')
            
            # Check if signal already exists
            existing = TrackedSignal.query.filter_by(token_address=token_address).first()
            if existing:
                logger.info(f"Signal already tracked for {token_name}")
                return True
            
            # Create new tracked signal
            signal = TrackedSignal(
                token_name=token_name,
                token_symbol=token_symbol,
                token_address=token_address,
                signal_type=signal_type,
                conviction_score=conviction_score,
                confidence_percentage=conviction_score * 8.33,  # Convert to percentage
                
                # Market data
                market_cap_at_signal=float(token_data.get('market_cap', 0)),
                volume_5min_at_signal=float(token_data.get('volume_5min', 0)),
                liquidity_at_signal=float(token_data.get('liquidity', 0)),
                price_at_signal=float(token_data.get('price', 0)) if token_data.get('price') else None,
                
                # Social metrics
                tweet_count=token_data.get('tweet_count'),
                unique_users=token_data.get('unique_users'),
                avg_engagement=token_data.get('avg_engagement'),
                social_score=token_data.get('social_score')
            )
            
            db.session.add(signal)
            db.session.commit()
            
            logger.info(f"Signal saved: {token_name} ({signal_type}) - Score: {conviction_score}/12")
            return True
            
        except Exception as e:
            logger.error(f"Error saving signal: {e}")
            db.session.rollback()
            return False
    
    async def update_signal_performance(self, token_address: str) -> bool:
        """
        Update performance metrics for a tracked signal
        
        Args:
            token_address: Token contract address
            
        Returns:
            Success status
        """
        try:
            signal = TrackedSignal.query.filter_by(token_address=token_address).first()
            if not signal:
                return False
            
            # Get current market data
            await self.ensure_session()
            market_data = await self.market_validator.validate_token_market_cap(token_address)
            
            if not market_data:
                return False
            
            current_price = market_data.get('price')
            if not current_price or not signal.price_at_signal:
                return False
            
            # Calculate time since signal
            time_diff = datetime.utcnow() - signal.signal_timestamp
            
            # Update appropriate timeframe based on elapsed time
            if time_diff >= timedelta(minutes=10) and signal.roi_10m is None:
                signal.calculate_roi(current_price, '10m')
                
            if time_diff >= timedelta(minutes=30) and signal.roi_30m is None:
                signal.calculate_roi(current_price, '30m')
                
            if time_diff >= timedelta(hours=1) and signal.roi_1h is None:
                signal.calculate_roi(current_price, '1h')
                
            if time_diff >= timedelta(hours=24) and signal.roi_24h is None:
                signal.calculate_roi(current_price, '24h')
            
            db.session.commit()
            logger.info(f"Updated performance for {signal.token_name}")
            return True
            
        except Exception as e:
            logger.error(f"Error updating signal performance: {e}")
            db.session.rollback()
            return False
    
    async def update_all_active_signals(self) -> int:
        """
        Update performance for all active signals
        
        Returns:
            Number of signals updated
        """
        try:
            # Get all active signals that need updates
            active_signals = TrackedSignal.query.filter_by(is_active=True).all()
            updated_count = 0
            
            for signal in active_signals:
                success = await self.update_signal_performance(signal.token_address)
                if success:
                    updated_count += 1
                
                # Deactivate signals older than 24 hours that have all data
                time_diff = datetime.utcnow() - signal.signal_timestamp
                if (time_diff >= timedelta(hours=24) and 
                    signal.roi_24h is not None):
                    signal.is_active = False
                    db.session.commit()
            
            logger.info(f"Updated {updated_count}/{len(active_signals)} active signals")
            return updated_count
            
        except Exception as e:
            logger.error(f"Error updating active signals: {e}")
            return 0
    
    def generate_daily_metrics(self, date: datetime = None) -> bool:
        """
        Generate daily performance metrics
        
        Args:
            date: Date to generate metrics for (defaults to today)
            
        Returns:
            Success status
        """
        try:
            if not date:
                date = datetime.utcnow().date()
            
            # Get all signals for the day
            start_date = datetime.combine(date, datetime.min.time())
            end_date = start_date + timedelta(days=1)
            
            signals = TrackedSignal.query.filter(
                TrackedSignal.signal_timestamp >= start_date,
                TrackedSignal.signal_timestamp < end_date
            ).all()
            
            if not signals:
                logger.info(f"No signals found for {date}")
                return True
            
            # Calculate metrics
            total_signals = len(signals)
            sniper_signals = len([s for s in signals if s.signal_type == 'SNIPER'])
            early_entry_signals = len([s for s in signals if s.signal_type == 'EARLY_ENTRY'])
            
            # Average conviction score
            avg_conviction = sum(s.conviction_score for s in signals) / total_signals
            
            # ROI metrics (only for signals with data)
            roi_10m_data = [s.roi_10m for s in signals if s.roi_10m is not None]
            roi_30m_data = [s.roi_30m for s in signals if s.roi_30m is not None]
            roi_1h_data = [s.roi_1h for s in signals if s.roi_1h is not None]
            roi_24h_data = [s.roi_24h for s in signals if s.roi_24h is not None]
            
            # Create or update metrics record
            existing_metrics = SignalPerformanceMetrics.query.filter_by(date=start_date).first()
            if existing_metrics:
                metrics = existing_metrics
            else:
                metrics = SignalPerformanceMetrics(date=start_date)
            
            metrics.total_signals = total_signals
            metrics.sniper_signals = sniper_signals
            metrics.early_entry_signals = early_entry_signals
            metrics.avg_conviction_score = avg_conviction
            
            # Update ROI averages
            if roi_10m_data:
                metrics.avg_roi_10m = sum(roi_10m_data) / len(roi_10m_data)
                metrics.success_rate_10m = len([x for x in roi_10m_data if x > 0]) / len(roi_10m_data) * 100
            
            if roi_30m_data:
                metrics.avg_roi_30m = sum(roi_30m_data) / len(roi_30m_data)
                metrics.success_rate_30m = len([x for x in roi_30m_data if x > 0]) / len(roi_30m_data) * 100
            
            if roi_1h_data:
                metrics.avg_roi_1h = sum(roi_1h_data) / len(roi_1h_data)
                metrics.success_rate_1h = len([x for x in roi_1h_data if x > 0]) / len(roi_1h_data) * 100
            
            if roi_24h_data:
                metrics.avg_roi_24h = sum(roi_24h_data) / len(roi_24h_data)
                metrics.success_rate_24h = len([x for x in roi_24h_data if x > 0]) / len(roi_24h_data) * 100
                
                # Best/worst performers
                best_signal = max(signals, key=lambda s: s.roi_24h or -float('inf'))
                worst_signal = min(signals, key=lambda s: s.roi_24h or float('inf'))
                
                if best_signal.roi_24h:
                    metrics.best_performer_24h = best_signal.token_name
                    metrics.best_roi_24h = best_signal.roi_24h
                
                if worst_signal.roi_24h:
                    metrics.worst_performer_24h = worst_signal.token_name
                    metrics.worst_roi_24h = worst_signal.roi_24h
            
            if not existing_metrics:
                db.session.add(metrics)
            
            db.session.commit()
            logger.info(f"Generated daily metrics for {date}")
            return True
            
        except Exception as e:
            logger.error(f"Error generating daily metrics: {e}")
            db.session.rollback()
            return False
    
    def get_performance_summary(self, days: int = 7) -> Dict[str, Any]:
        """
        Get performance summary for the last N days
        
        Args:
            days: Number of days to analyze
            
        Returns:
            Performance summary dictionary
        """
        try:
            end_date = datetime.utcnow()
            start_date = end_date - timedelta(days=days)
            
            signals = TrackedSignal.query.filter(
                TrackedSignal.signal_timestamp >= start_date
            ).all()
            
            if not signals:
                return {"error": "No signals found in the specified period"}
            
            # Calculate summary statistics
            total_signals = len(signals)
            sniper_count = len([s for s in signals if s.signal_type == 'SNIPER'])
            early_entry_count = len([s for s in signals if s.signal_type == 'EARLY_ENTRY'])
            
            # ROI statistics
            roi_24h_data = [s.roi_24h for s in signals if s.roi_24h is not None]
            
            summary = {
                "period_days": days,
                "total_signals": total_signals,
                "sniper_signals": sniper_count,
                "early_entry_signals": early_entry_count,
                "avg_conviction_score": sum(s.conviction_score for s in signals) / total_signals,
            }
            
            if roi_24h_data:
                summary.update({
                    "avg_roi_24h": sum(roi_24h_data) / len(roi_24h_data),
                    "success_rate_24h": len([x for x in roi_24h_data if x > 0]) / len(roi_24h_data) * 100,
                    "best_roi_24h": max(roi_24h_data),
                    "worst_roi_24h": min(roi_24h_data),
                    "signals_with_24h_data": len(roi_24h_data)
                })
            
            return summary
            
        except Exception as e:
            logger.error(f"Error generating performance summary: {e}")
            return {"error": str(e)}

# Global tracker instance
signal_tracker = SignalTracker()