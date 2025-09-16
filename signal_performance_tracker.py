"""
Signal Performance Tracker

Dedicated system for tracking buy signals and their ROI performance.
Separate from rejection tracking system.
"""

import json
import logging
import os
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional

logger = logging.getLogger(__name__)

class SignalPerformanceTracker:
    """
    Tracks buy signals and their performance metrics for ROI analysis
    """
    
    def __init__(self):
        """Initialize the signal performance tracker"""
        self.signals_dir = "signal_performance"
        self.ensure_directory()
        
    def ensure_directory(self):
        """Ensure signal performance directory exists"""
        if not os.path.exists(self.signals_dir):
            os.makedirs(self.signals_dir)
            
    def log_signal(self, token_data: Dict[str, Any], signal_type: str, conviction_score: int) -> bool:
        """
        Log a buy signal for performance tracking
        
        Args:
            token_data: Token information
            signal_type: SNIPER or EARLY_ENTRY
            conviction_score: Score that triggered signal
            
        Returns:
            Success status
        """
        try:
            today = datetime.now().strftime("%Y-%m-%d")
            signals_file = os.path.join(self.signals_dir, f"signals_{today}.json")
            
            # CRITICAL: Check for duplicates before adding
            token_address = token_data.get('address', '')
            if not token_address:
                logger.error("❌ Cannot log signal without token address")
                return False
                
            # Load existing signals to check for duplicates
            existing_signals = []
            if os.path.exists(signals_file):
                with open(signals_file, 'r') as f:
                    existing_signals = json.load(f)
            
            # Check if token already logged today
            for existing in existing_signals:
                if existing.get('token_address') == token_address:
                    logger.info(f"⏭️ DUPLICATE BLOCKED: {token_data.get('name', 'Unknown')} already logged today")
                    return True  # Return True to indicate "success" (already tracked)
            
            signal_record = {
                "timestamp": datetime.now().isoformat(),
                "token_name": token_data.get('name', 'Unknown'),
                "token_symbol": token_data.get('symbol', 'UNKNOWN'),
                "token_address": token_data.get('address', ''),
                "signal_type": signal_type,
                "conviction_score": conviction_score,
                "confidence_percentage": self._calculate_confidence_percentage(token_data),
                "market_cap_at_signal": token_data.get('market_cap', 0),
                "liquidity_at_signal": token_data.get('liquidity', 0),
                "volume_5min_at_signal": token_data.get('volume_5min', 0),
                "volume_24h_at_signal": token_data.get('volume_24h', 0),
                "price_at_signal": token_data.get('price', 0),
                "age_hours_at_signal": token_data.get('age_hours', 0),
                "social_score": token_data.get('social_score', 0),
                "tweet_count": token_data.get('tweet_count', 0),
                "unique_users": token_data.get('unique_users', 0),
                "avg_engagement": token_data.get('avg_engagement', 0),
                "risk_level": token_data.get('risk_level', 0),
                "chart_trend": token_data.get('chart_trend', 'unknown'),
                "chart_stage": token_data.get('chart_stage', 'unknown'),
                "status": "active",
                "tracking_started": True,
                "telegram_sent": True
            }
            
            # Save to daily file
            signals = []
            if os.path.exists(signals_file):
                with open(signals_file, 'r') as f:
                    signals = json.load(f)
            
            signals.append(signal_record)
            
            with open(signals_file, 'w') as f:
                json.dump(signals, f, indent=2)
                
            logger.info(f"✅ Signal logged for performance tracking: {token_data.get('name', 'Unknown')}")
            
            # Update daily stats
            self._update_daily_stats(today, signal_type)
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to log signal for performance tracking: {e}")
            return False
            
    def _calculate_confidence_percentage(self, token_data: Dict[str, Any]) -> float:
        """
        Calculate confidence percentage from various possible field names and scales
        
        Args:
            token_data: Token information dictionary
            
        Returns:
            Confidence percentage (0-100), clamped and rounded
        """
        try:
            # Priority order: confidence_percentage > confidence > confidence_score
            confidence = None
            
            # 1. Direct confidence_percentage (already 0-100 scale)
            if 'confidence_percentage' in token_data and token_data['confidence_percentage'] is not None:
                confidence = float(token_data['confidence_percentage'])
                
            # 2. confidence field (could be 0-1 or 0-100 scale)
            elif 'confidence' in token_data and token_data['confidence'] is not None:
                conf_val = float(token_data['confidence'])
                # If <= 1, assume it's 0-1 scale and convert to percentage
                confidence = conf_val * 100 if conf_val <= 1.0 else conf_val
                
            # 3. confidence_score field (could be 0-1 or 0-100 scale)
            elif 'confidence_score' in token_data and token_data['confidence_score'] is not None:
                conf_val = float(token_data['confidence_score'])
                # If <= 1, assume it's 0-1 scale and convert to percentage
                confidence = conf_val * 100 if conf_val <= 1.0 else conf_val
                
            # 4. Fallback: derive from conviction_score if available
            elif 'conviction_score' in token_data:
                conviction = token_data.get('conviction_score', 0)
                # Map conviction score (0-12) to confidence percentage (50-98%)
                if conviction > 0:
                    confidence = 50.0 + (conviction * 4.0)  # 50% + 4%*points = 50-98%
                else:
                    confidence = 50.0  # Default moderate confidence
                    
            # 5. Last resort: moderate default
            else:
                confidence = 50.0
                
            # Clamp to [0, 100] and round to 2 decimal places
            confidence = max(0.0, min(100.0, confidence))
            return round(confidence, 2)
            
        except (ValueError, TypeError) as e:
            logger.warning(f"Error calculating confidence percentage: {e}, using default 50%")
            return 50.0
            
    def _update_daily_stats(self, date: str, signal_type: str):
        """Update daily statistics"""
        try:
            stats_file = os.path.join(self.signals_dir, f"stats_{date}.json")
            
            stats = {
                "date": date,
                "total_signals": 0,
                "sniper_signals": 0,
                "early_entry_signals": 0,
                "last_updated": datetime.now().isoformat()
            }
            
            if os.path.exists(stats_file):
                with open(stats_file, 'r') as f:
                    stats = json.load(f)
            
            stats["total_signals"] += 1
            if signal_type == "SNIPER":
                stats["sniper_signals"] += 1
            elif signal_type == "EARLY_ENTRY":
                stats["early_entry_signals"] += 1
                
            stats["last_updated"] = datetime.now().isoformat()
            
            with open(stats_file, 'w') as f:
                json.dump(stats, f, indent=2)
                
        except Exception as e:
            logger.error(f"Failed to update daily stats: {e}")
            
    def get_recent_signals(self, days: int = 7) -> List[Dict[str, Any]]:
        """Get recent signals for analysis"""
        try:
            all_signals = []
            
            for i in range(days):
                date = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
                signals_file = os.path.join(self.signals_dir, f"signals_{date}.json")
                
                if os.path.exists(signals_file):
                    with open(signals_file, 'r') as f:
                        daily_signals = json.load(f)
                        all_signals.extend(daily_signals)
            
            # Sort by timestamp (newest first)
            all_signals.sort(key=lambda x: x.get('timestamp', ''), reverse=True)
            return all_signals
            
        except Exception as e:
            logger.error(f"Failed to get recent signals: {e}")
            return []
            
    def get_performance_summary(self, days: int = 7) -> Dict[str, Any]:
        """Get performance summary for recent signals"""
        try:
            signals = self.get_recent_signals(days)
            
            summary = {
                "period_days": days,
                "total_signals": len(signals),
                "sniper_signals": len([s for s in signals if s.get('signal_type') == 'SNIPER']),
                "early_entry_signals": len([s for s in signals if s.get('signal_type') == 'EARLY_ENTRY']),
                "avg_conviction_score": 0,
                "avg_market_cap": 0,
                "avg_social_score": 0,
                "signals_by_day": {},
                "last_updated": datetime.now().isoformat()
            }
            
            if signals:
                summary["avg_conviction_score"] = sum(s.get('conviction_score', 0) for s in signals) / len(signals)
                summary["avg_market_cap"] = sum(s.get('market_cap_at_signal', 0) for s in signals) / len(signals)
                summary["avg_social_score"] = sum(s.get('social_score', 0) for s in signals) / len(signals)
                
                # Group by day
                for signal in signals:
                    date = signal.get('timestamp', '')[:10]  # YYYY-MM-DD
                    if date not in summary["signals_by_day"]:
                        summary["signals_by_day"][date] = 0
                    summary["signals_by_day"][date] += 1
            
            return summary
            
        except Exception as e:
            logger.error(f"Failed to generate performance summary: {e}")
            return {"error": str(e)}

# Global instance
signal_performance_tracker = SignalPerformanceTracker()