"""
Centralized Signal Tracker

This module provides a unified tracking system that ALL Telegram senders must use.
No signal should bypass this tracking system.
"""

import json
import os
import logging
from datetime import datetime
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

class CentralizedSignalTracker:
    """
    Centralized tracking system for ALL signals
    """
    
    def __init__(self):
        """Initialize the tracker"""
        self.performance_dir = 'signal_performance'
        self.backup_file = 'emergency_signal_backup.log'
        
        # Ensure directories exist
        os.makedirs(self.performance_dir, exist_ok=True)
    
    def track_signal_attempt(self, 
                           token_data: Dict[str, Any], 
                           telegram_success: bool, 
                           sender_type: str = "unknown") -> bool:
        """
        Track ANY signal attempt from ANY sender
        
        Args:
            token_data: Token data dictionary
            telegram_success: Whether Telegram send was successful
            sender_type: Which sender was used (reliable, client, enhanced, etc.)
            
        Returns:
            Whether tracking was successful
        """
        try:
            # Extract basic token info
            name = token_data.get('name', 'Unknown Token')
            symbol = token_data.get('symbol', 'UNK')
            address = token_data.get('address', '')
            
            # Prepare comprehensive signal data
            signal_data = {
                'timestamp': datetime.now().isoformat(),
                'token_name': name,
                'token_symbol': symbol,
                'token_address': address,
                'signal_type': token_data.get('signal_type', 'EARLY_ENTRY'),
                'conviction_score': self._extract_conviction_score(token_data),
                'confidence_percentage': token_data.get('confidence_score', 0),
                'market_cap_at_signal': token_data.get('market_cap', 0),
                'liquidity_at_signal': token_data.get('liquidity', 0),
                'volume_5min_at_signal': token_data.get('volume_5min', 0),
                'volume_24h_at_signal': token_data.get('volume_24h', 0),
                'price_at_signal': token_data.get('price', 0),
                'age_hours_at_signal': token_data.get('age_hours', 0),
                'social_score': token_data.get('social_score', 0),
                'tweet_count': token_data.get('tweet_count', 0),
                'unique_users': token_data.get('unique_users', 0),
                'avg_engagement': token_data.get('avg_engagement', 0),
                'risk_level': token_data.get('risk_level', 3),
                'chart_trend': token_data.get('chart_trend', 'unknown'),
                'chart_stage': token_data.get('chart_stage', 'unknown'),
                'telegram_sent': telegram_success,
                'sender_type': sender_type,
                'status': 'active',
                'tracking_started': True,
                'min_target_multiplier': token_data.get('min_target_multiplier', 3.0),
                'max_target_multiplier': token_data.get('max_target_multiplier', 8.0),
                'ml_confidence_used': token_data.get('ml_confidence_used', False)
            }
            
            # Save to daily signals file
            today = datetime.now().strftime('%Y-%m-%d')
            signals_file = f'{self.performance_dir}/signals_{today}.json'
            
            # Read existing signals or create new list
            if os.path.exists(signals_file):
                with open(signals_file, 'r') as f:
                    signals_list = json.load(f)
            else:
                signals_list = []
            
            # Add new signal
            signals_list.append(signal_data)
            
            # Save updated signals
            with open(signals_file, 'w') as f:
                json.dump(signals_list, f, indent=2)
            
            # Update stats
            self._update_daily_stats(today, signals_list)
            
            # Log result
            if telegram_success:
                logger.info(f"✅ SIGNAL TRACKED: {name} ({symbol}) sent via {sender_type} - logged to {signals_file}")
            else:
                logger.error(f"❌ FAILED SIGNAL TRACKED: {name} ({symbol}) via {sender_type} - logged to {signals_file}")
            
            return True
            
        except Exception as tracking_error:
            logger.critical(f"🚨 CRITICAL TRACKING FAILURE for {name}: {tracking_error}")
            
            # Emergency backup
            try:
                with open(self.backup_file, 'a') as f:
                    f.write(f"{datetime.now().isoformat()} - SIGNAL: {name} ({symbol}) - {address} - Telegram: {telegram_success} - Sender: {sender_type}\n")
                logger.warning(f"📝 Emergency backup logged for {name}")
                return True
            except:
                logger.critical(f"🔥 COMPLETE TRACKING SYSTEM FAILURE for {name}!")
                return False
    
    def _extract_conviction_score(self, token_data: Dict[str, Any]) -> int:
        """Extract conviction score from various possible fields"""
        # Try different possible field names
        conviction = token_data.get('conviction_score', 0)
        if conviction == 0:
            # Convert from confidence percentage if needed
            confidence = token_data.get('confidence_score', 0)
            if confidence > 0:
                conviction = int(confidence / 8.33)  # Convert percentage to 0-12 scale
        
        return conviction
    
    def _update_daily_stats(self, date: str, signals_list: list) -> None:
        """Update daily statistics"""
        try:
            stats_file = f'{self.performance_dir}/stats_{date}.json'
            total_signals = len(signals_list)
            successful_telegram = sum(1 for s in signals_list if s.get('telegram_sent', False))
            
            # Count by sender type
            sender_stats = {}
            for signal in signals_list:
                sender = signal.get('sender_type', 'unknown')
                if sender not in sender_stats:
                    sender_stats[sender] = {'total': 0, 'successful': 0}
                sender_stats[sender]['total'] += 1
                if signal.get('telegram_sent', False):
                    sender_stats[sender]['successful'] += 1
            
            stats_data = {
                'date': date,
                'total_signals': total_signals,
                'successful_telegram_sends': successful_telegram,
                'telegram_success_rate': (successful_telegram / total_signals * 100) if total_signals > 0 else 0,
                'sender_breakdown': sender_stats,
                'last_updated': datetime.now().isoformat()
            }
            
            with open(stats_file, 'w') as f:
                json.dump(stats_data, f, indent=2)
                
        except Exception as e:
            logger.error(f"Failed to update daily stats: {e}")

# Global tracker instance
signal_tracker = CentralizedSignalTracker()

def track_signal(token_data: Dict[str, Any], telegram_success: bool, sender_type: str = "unknown") -> bool:
    """
    Global function to track any signal from any sender
    
    Args:
        token_data: Token data dictionary
        telegram_success: Whether Telegram send was successful
        sender_type: Which sender was used
        
    Returns:
        Whether tracking was successful
    """
    return signal_tracker.track_signal_attempt(token_data, telegram_success, sender_type)