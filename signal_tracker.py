"""
Signal Tracker Module

This module handles saving signals to the database and tracking their performance
over time to enable self-learning and continuous improvement.
"""

import json
import time
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
from models import db, SignalHistory

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SignalTracker:
    """
    Tracks signals and their performance in the database
    """
    
    def __init__(self):
        """Initialize the signal tracker"""
        self.logger = logger
        
    def save_signal(self, token_data: Dict[str, Any], strategy_data: Dict[str, Any]) -> Optional[SignalHistory]:
        """
        Save a new signal to the database
        
        Args:
            token_data: Token information from the bot
            strategy_data: Strategy information (targets, stop loss, etc.)
            
        Returns:
            SignalHistory object if successful, None if failed
        """
        try:
            # Extract core token data
            token_address = token_data.get('address', '')
            name = token_data.get('name', 'Unknown')
            symbol = token_data.get('symbol', 'UNK')
            entry_price = token_data.get('price', 0) or token_data.get('price_usd', 0)
            
            # Extract scores
            confidence_score = token_data.get('confidence_score', 75)
            risk_score = token_data.get('risk_score', 5.0)
            social_score = token_data.get('social_score', 50)
            
            # Extract market data
            market_cap = token_data.get('market_cap', 0)
            liquidity = token_data.get('liquidity', 0)
            volume_5m = token_data.get('volume_5min', 0) or token_data.get('volume_5m', 0)
            
            # Extract strategy data
            strategy_type = strategy_data.get('strategy_type', 'Standard')
            stop_loss_pct = strategy_data.get('stop_loss_pct', 10.0)
            
            # Convert take profit targets to JSON string
            take_profit_targets = json.dumps(strategy_data.get('take_profit_targets', ['2x', '5x', '10x']))
            
            # Check if signal already exists
            existing_signal = SignalHistory.query.filter_by(token_address=token_address).first()
            if existing_signal:
                self.logger.warning(f"Signal for {symbol} ({token_address}) already exists, skipping")
                return existing_signal
            
            # Create new signal record
            signal = SignalHistory(
                token_address=token_address,
                name=name,
                symbol=symbol,
                signal_time=datetime.utcnow(),
                
                # Entry data
                entry_price=entry_price,
                market_cap_entry=market_cap,
                confidence_score=confidence_score,
                risk_score=risk_score,
                social_score=social_score,
                liquidity_usd=liquidity,
                volume_5m=volume_5m,
                
                # Strategy data
                strategy_type=strategy_type,
                take_profit_targets=take_profit_targets,
                stop_loss_pct=stop_loss_pct,
                
                # Initialize tracking data
                current_price=entry_price,
                max_price=entry_price,
                min_price=entry_price,
                pnl_percentage=0.0,
                max_drawdown=0.0,
                duration_hours=0.0,
                max_multiplier=1.0,
                
                # Status
                is_active=True,
                is_archived=False
            )
            
            # Save to database
            db.session.add(signal)
            db.session.commit()
            
            self.logger.info(f"✅ Saved signal for {symbol} @ ${entry_price} (Confidence: {confidence_score}%)")
            return signal
            
        except Exception as e:
            self.logger.error(f"❌ Error saving signal: {e}")
            db.session.rollback()
            return None
    
    def update_signal_performance(self, token_address: str, current_price: float) -> bool:
        """
        Update the performance of a signal
        
        Args:
            token_address: Token address to update
            current_price: Current token price
            
        Returns:
            True if successful, False if failed
        """
        try:
            signal = SignalHistory.query.filter_by(
                token_address=token_address,
                is_active=True
            ).first()
            
            if not signal:
                return False
            
            # Calculate time elapsed
            time_elapsed = datetime.utcnow() - signal.signal_time
            signal.duration_hours = time_elapsed.total_seconds() / 3600
            
            # Update current price
            signal.current_price = current_price
            
            # Update min/max prices
            if signal.max_price is None or current_price > signal.max_price:
                signal.max_price = current_price
            if signal.min_price is None or current_price < signal.min_price:
                signal.min_price = current_price
            
            # Calculate PnL percentage
            if signal.entry_price > 0:
                signal.pnl_percentage = ((current_price - signal.entry_price) / signal.entry_price) * 100
                signal.max_multiplier = max(signal.max_multiplier, current_price / signal.entry_price)
            
            # Calculate max drawdown from peak
            if signal.max_price and signal.max_price > 0:
                signal.max_drawdown = min(signal.max_drawdown, 
                                        ((signal.min_price - signal.max_price) / signal.max_price) * 100)
            
            # Update milestone flags
            multiplier = current_price / signal.entry_price if signal.entry_price > 0 else 1.0
            if multiplier >= 2.0:
                signal.hit_2x = True
            if multiplier >= 5.0:
                signal.hit_5x = True
            if multiplier >= 10.0:
                signal.hit_10x = True
            
            # Update profitability status
            if signal.pnl_percentage >= 30:  # 30%+ gain = profitable
                signal.is_profitable = True
                signal.outcome_category = 'success'
            elif signal.pnl_percentage <= -20:  # 20%+ loss = failure
                signal.is_profitable = False
                signal.outcome_category = 'failure'
            elif signal.duration_hours >= 168:  # 1 week stagnant
                if signal.pnl_percentage < 10:
                    signal.outcome_category = 'stagnant'
            
            # Update timestamp
            signal.last_updated = datetime.utcnow()
            
            # Commit changes
            db.session.commit()
            
            return True
            
        except Exception as e:
            self.logger.error(f"❌ Error updating signal performance for {token_address}: {e}")
            db.session.rollback()
            return False
    
    def get_active_signals(self) -> list:
        """
        Get all active signals being tracked
        
        Returns:
            List of active SignalHistory objects
        """
        try:
            return SignalHistory.query.filter_by(is_active=True, is_archived=False).all()
        except Exception as e:
            self.logger.error(f"❌ Error getting active signals: {e}")
            return []
    
    def archive_old_signals(self, days_old: int = 30) -> int:
        """
        Archive signals older than specified days
        
        Args:
            days_old: Number of days after which to archive signals
            
        Returns:
            Number of signals archived
        """
        try:
            cutoff_date = datetime.utcnow() - timedelta(days=days_old)
            
            old_signals = SignalHistory.query.filter(
                SignalHistory.signal_time < cutoff_date,
                SignalHistory.is_active == True
            ).all()
            
            archived_count = 0
            for signal in old_signals:
                signal.is_active = False
                signal.is_archived = True
                signal.final_roi = signal.pnl_percentage
                archived_count += 1
            
            db.session.commit()
            
            self.logger.info(f"📁 Archived {archived_count} old signals")
            return archived_count
            
        except Exception as e:
            self.logger.error(f"❌ Error archiving old signals: {e}")
            db.session.rollback()
            return 0
    
    def get_performance_summary(self) -> Dict[str, Any]:
        """
        Get overall performance summary
        
        Returns:
            Dictionary with performance metrics
        """
        try:
            all_signals = SignalHistory.query.all()
            active_signals = [s for s in all_signals if s.is_active]
            completed_signals = [s for s in all_signals if not s.is_active]
            
            # Calculate metrics for completed signals
            profitable_signals = [s for s in completed_signals if s.is_profitable == True]
            losing_signals = [s for s in completed_signals if s.is_profitable == False]
            
            win_rate = len(profitable_signals) / len(completed_signals) * 100 if completed_signals else 0
            
            avg_winner_roi = sum(s.final_roi or 0 for s in profitable_signals) / len(profitable_signals) if profitable_signals else 0
            avg_loser_roi = sum(s.final_roi or 0 for s in losing_signals) / len(losing_signals) if losing_signals else 0
            
            # Active signals performance
            active_profitable = len([s for s in active_signals if s.pnl_percentage > 0])
            
            return {
                'total_signals': len(all_signals),
                'active_signals': len(active_signals),
                'completed_signals': len(completed_signals),
                'win_rate': round(win_rate, 1),
                'profitable_count': len(profitable_signals),
                'losing_count': len(losing_signals),
                'avg_winner_roi': round(avg_winner_roi, 1),
                'avg_loser_roi': round(avg_loser_roi, 1),
                'active_profitable': active_profitable,
                'active_losing': len(active_signals) - active_profitable,
                'best_performer': max(all_signals, key=lambda s: s.max_multiplier).symbol if all_signals else None,
                'best_multiplier': max(s.max_multiplier for s in all_signals) if all_signals else 0
            }
            
        except Exception as e:
            self.logger.error(f"❌ Error generating performance summary: {e}")
            return {}

# Global instance
signal_tracker = SignalTracker()