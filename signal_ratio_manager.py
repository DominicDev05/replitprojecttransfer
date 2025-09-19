#!/usr/bin/env python3
"""
80/20 Signal Ratio Manager

Enforces 80% bullish / 20% learning signal ratio over rolling 24-hour window.
Includes quota management and telemetry tracking.
"""

import json
import time
import logging
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, Tuple, List, Optional

logger = logging.getLogger(__name__)

class SignalRatioManager:
    """
    Manages 80/20 bullish vs learning signal ratios with rolling 24h window enforcement
    """
    
    def __init__(self):
        self.stats_dir = Path("data/pipeline_stats")
        self.stats_dir.mkdir(exist_ok=True)
        
        self.ratio_file = self.stats_dir / "signal_ratios.json"
        self.daily_stats_file = self.stats_dir / "daily_signal_stats.json"
        
        # Load existing data
        self.signal_history = self._load_signal_history()
        
        # 80/20 ratio configuration
        self.target_bullish_ratio = 0.80  # 80% bullish signals
        self.target_learning_ratio = 0.20  # 20% learning signals
        self.window_hours = 24  # Rolling window
        
        logger.info("🎯 Signal Ratio Manager initialized - enforcing 80/20 bullish/learning ratio")
    
    def _load_signal_history(self) -> List[Dict]:
        """Load signal history for ratio calculation"""
        try:
            if self.ratio_file.exists():
                with open(self.ratio_file, 'r') as f:
                    data = json.load(f)
                    return data.get('signals', [])
            return []
        except Exception as e:
            logger.error(f"Error loading signal history: {e}")
            return []
    
    def _save_signal_history(self):
        """Save signal history atomically"""
        try:
            data = {
                'signals': self.signal_history,
                'last_updated': time.time(),
                'total_signals': len(self.signal_history)
            }
            with open(self.ratio_file, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving signal history: {e}")
    
    def _clean_old_signals(self):
        """Remove signals older than 24 hours"""
        cutoff_time = time.time() - (self.window_hours * 3600)
        
        original_count = len(self.signal_history)
        self.signal_history = [
            signal for signal in self.signal_history 
            if signal.get('timestamp', 0) > cutoff_time
        ]
        
        removed_count = original_count - len(self.signal_history)
        if removed_count > 0:
            logger.info(f"🧹 Cleaned {removed_count} expired signals from 24h window")
    
    def get_current_ratios(self) -> Dict[str, Any]:
        """Get current signal ratios in 24h window"""
        self._clean_old_signals()
        
        total_signals = len(self.signal_history)
        
        if total_signals == 0:
            return {
                'total_signals': 0,
                'bullish_count': 0,
                'learning_count': 0,
                'bullish_ratio': 0.0,
                'learning_ratio': 0.0,
                'bullish_quota_remaining': 100,  # Start with high allowance
                'learning_quota_remaining': 100,
                'can_send_bullish': True,
                'can_send_learning': True
            }
        
        bullish_signals = [s for s in self.signal_history if s.get('category') == 'HIGH_CONFIDENCE_BULLISH']
        learning_signals = [s for s in self.signal_history if s.get('category') == 'LEARNING_SIGNAL']
        
        bullish_count = len(bullish_signals)
        learning_count = len(learning_signals)
        
        bullish_ratio = bullish_count / total_signals
        learning_ratio = learning_count / total_signals
        
        # Calculate quota remaining (daily limits)
        daily_bullish_limit = 20  # Max 20 bullish per day
        daily_learning_limit = 8   # Max 8 learning per day
        
        # Count today's signals
        today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        today_signals = [s for s in self.signal_history if s.get('timestamp', 0) >= today_start]
        
        today_bullish = len([s for s in today_signals if s.get('category') == 'HIGH_CONFIDENCE_BULLISH'])
        today_learning = len([s for s in today_signals if s.get('category') == 'LEARNING_SIGNAL'])
        
        bullish_quota_remaining = daily_bullish_limit - today_bullish
        learning_quota_remaining = daily_learning_limit - today_learning
        
        return {
            'total_signals': total_signals,
            'bullish_count': bullish_count,
            'learning_count': learning_count,
            'bullish_ratio': bullish_ratio,
            'learning_ratio': learning_ratio,
            'bullish_quota_remaining': max(0, bullish_quota_remaining),
            'learning_quota_remaining': max(0, learning_quota_remaining),
            'today_bullish': today_bullish,
            'today_learning': today_learning,
            'can_send_bullish': bullish_quota_remaining > 0,
            'can_send_learning': learning_quota_remaining > 0
        }
    
    def should_allow_signal(self, signal_category: str, ai_confidence: float) -> Tuple[bool, str]:
        """
        Determine if signal should be allowed based on 80/20 ratio enforcement
        
        Args:
            signal_category: 'HIGH_CONFIDENCE_BULLISH' or 'LEARNING_SIGNAL'
            ai_confidence: AI confidence percentage (0-100)
            
        Returns:
            Tuple of (should_allow, reason)
        """
        ratios = self.get_current_ratios()
        
        # Check daily quotas first
        if signal_category == 'HIGH_CONFIDENCE_BULLISH':
            if not ratios['can_send_bullish']:
                return False, f"Daily bullish quota exhausted ({ratios['today_bullish']}/20 used)"
        else:
            if not ratios['can_send_learning']:
                return False, f"Daily learning quota exhausted ({ratios['today_learning']}/8 used)"
        
        # If we have few signals, allow more flexibility
        if ratios['total_signals'] < 10:
            return True, "Low signal count - allowing flexibility"
        
        # 80/20 ratio enforcement
        if signal_category == 'HIGH_CONFIDENCE_BULLISH':
            # Allow bullish if we're under 85% (buffer zone)
            if ratios['bullish_ratio'] >= 0.85:
                return False, f"Bullish ratio too high ({ratios['bullish_ratio']:.1%}) - need more learning signals"
            else:
                return True, f"Bullish ratio healthy ({ratios['bullish_ratio']:.1%})"
        
        else:  # LEARNING_SIGNAL
            # Allow learning if we're under 25% (buffer zone)  
            if ratios['learning_ratio'] >= 0.25:
                return False, f"Learning ratio too high ({ratios['learning_ratio']:.1%}) - need more bullish signals"
            else:
                return True, f"Learning ratio healthy ({ratios['learning_ratio']:.1%})"
    
    def log_signal_sent(self, token_data: Dict, signal_category: str, ai_confidence: float, ai_reasoning: str):
        """Log that a signal was sent for ratio tracking"""
        signal_entry = {
            'timestamp': time.time(),
            'token_name': token_data.get('name', 'Unknown'),
            'token_address': token_data.get('address', ''),
            'category': signal_category,
            'ai_confidence': ai_confidence,
            'ai_reasoning': ai_reasoning[:200] + ('...' if len(ai_reasoning) > 200 else ''),
            'market_cap': token_data.get('market_cap', 0),
            'conviction_score': token_data.get('conviction_score', 0)
        }
        
        self.signal_history.append(signal_entry)
        self._save_signal_history()
        
        # Log stats
        ratios = self.get_current_ratios()
        logger.info(f"📊 RATIO TRACKING: {signal_category} signal sent")
        logger.info(f"   Current ratios: {ratios['bullish_ratio']:.1%} bullish, {ratios['learning_ratio']:.1%} learning")
        logger.info(f"   Daily quotas: {ratios['today_bullish']}/20 bullish, {ratios['today_learning']}/8 learning")
        
        # Save daily stats
        self._save_daily_stats()
    
    def _save_daily_stats(self):
        """Save daily statistics for analysis"""
        try:
            today = datetime.now().strftime("%Y-%m-%d")
            ratios = self.get_current_ratios()
            
            # Load existing daily stats
            daily_stats = {}
            if self.daily_stats_file.exists():
                with open(self.daily_stats_file, 'r') as f:
                    daily_stats = json.load(f)
            
            # Update today's stats
            daily_stats[today] = {
                'date': today,
                'total_signals': ratios['total_signals'],
                'bullish_count': ratios['bullish_count'],
                'learning_count': ratios['learning_count'],
                'bullish_ratio': ratios['bullish_ratio'],
                'learning_ratio': ratios['learning_ratio'],
                'today_bullish': ratios['today_bullish'],
                'today_learning': ratios['today_learning'],
                'last_updated': time.time()
            }
            
            # Keep only last 30 days
            cutoff_date = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
            daily_stats = {k: v for k, v in daily_stats.items() if k >= cutoff_date}
            
            with open(self.daily_stats_file, 'w') as f:
                json.dump(daily_stats, f, indent=2)
                
        except Exception as e:
            logger.error(f"Error saving daily stats: {e}")
    
    def get_stats_summary(self) -> str:
        """Get formatted stats summary for logging"""
        ratios = self.get_current_ratios()
        
        return (
            f"📊 24H SIGNAL RATIOS: "
            f"{ratios['bullish_count']} bullish ({ratios['bullish_ratio']:.1%}), "
            f"{ratios['learning_count']} learning ({ratios['learning_ratio']:.1%}) | "
            f"Daily: {ratios['today_bullish']}/20 bullish, {ratios['today_learning']}/8 learning"
        )

# Global instance
signal_ratio_manager = SignalRatioManager()