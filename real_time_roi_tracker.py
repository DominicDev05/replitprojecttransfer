"""
Real-Time ROI Tracker for Signal Performance

Continuously monitors signal performance and feeds results back to AI for learning.
"""

import os
import json
import time
import requests
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import asyncio

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("roi_tracker")

class RealTimeROITracker:
    """Real-time ROI tracking system with AI feedback"""
    
    def __init__(self):
        self.signals_dir = "signal_performance"
        self.roi_data = {}
        self.tracking_active = True
        self.birdeye_api_key = os.getenv("BIRDEYE_API_KEY", "f5abae078099498994db03fa3ecda585")
        
        # Ensure directories exist
        os.makedirs(self.signals_dir, exist_ok=True)
        os.makedirs("roi_tracking", exist_ok=True)
        
        logger.info("🎯 Real-Time ROI Tracker initialized")
    
    def get_current_price(self, token_address: str) -> Optional[float]:
        """Get current token price from Birdeye API"""
        try:
            url = f"https://public-api.birdeye.so/defi/price"
            headers = {"x-api-key": self.birdeye_api_key}
            params = {"address": token_address}
            
            response = requests.get(url, headers=headers, params=params, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if data.get("success") and data.get("data"):
                    return float(data["data"]["value"])
            
            return None
            
        except Exception as e:
            logger.error(f"Error getting price for {token_address}: {e}")
            return None
    
    def calculate_roi(self, entry_price: float, current_price: float) -> float:
        """Calculate ROI percentage"""
        if entry_price <= 0:
            return 0.0
        
        return ((current_price - entry_price) / entry_price) * 100
    
    def load_active_signals(self) -> List[Dict[str, Any]]:
        """Load all active signals from signal performance files"""
        active_signals = []
        
        try:
            # Load signals from today and yesterday
            for days_ago in [0, 1]:
                date = (datetime.now() - timedelta(days=days_ago)).strftime("%Y-%m-%d")
                signals_file = os.path.join(self.signals_dir, f"signals_{date}.json")
                
                if os.path.exists(signals_file):
                    with open(signals_file, 'r') as f:
                        signals = json.load(f)
                        
                    # Filter for signals sent to telegram (actual signals)
                    for signal in signals:
                        if (signal.get("telegram_sent") == True and 
                            signal.get("token_address") and 
                            signal.get("price_at_signal", 0) > 0):
                            active_signals.append(signal)
            
            logger.info(f"📊 Loaded {len(active_signals)} active signals for tracking")
            return active_signals
            
        except Exception as e:
            logger.error(f"Error loading active signals: {e}")
            return []
    
    def update_signal_roi(self, signal: Dict[str, Any]) -> Dict[str, Any]:
        """Update ROI for a single signal"""
        try:
            token_address = signal.get("token_address")
            entry_price = signal.get("price_at_signal", 0)
            
            if not token_address or entry_price <= 0:
                return signal
            
            # Get current price
            current_price = self.get_current_price(token_address)
            
            if current_price:
                # Calculate ROI
                roi = self.calculate_roi(entry_price, current_price)
                
                # Update signal with current data
                signal.update({
                    "current_price": current_price,
                    "current_roi": roi,
                    "last_updated": datetime.now().isoformat(),
                    "tracking_status": "active"
                })
                
                # Log significant changes
                if abs(roi) > 10:  # Log if ROI > 10% (up or down)
                    logger.info(f"📈 {signal.get('token_name', 'Unknown')}: {roi:+.1f}% ROI")
                
                return signal
            else:
                signal["tracking_status"] = "price_unavailable"
                return signal
                
        except Exception as e:
            logger.error(f"Error updating ROI for signal: {e}")
            signal["tracking_status"] = "error"
            return signal
    
    def save_roi_data(self, signals: List[Dict[str, Any]]):
        """Save updated ROI data"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            roi_file = f"roi_tracking/roi_snapshot_{timestamp}.json"
            
            # Prepare summary data
            summary = {
                "timestamp": datetime.now().isoformat(),
                "total_signals": len(signals),
                "profitable_signals": len([s for s in signals if s.get("current_roi", 0) > 0]),
                "average_roi": sum([s.get("current_roi", 0) for s in signals]) / len(signals) if signals else 0,
                "signals": signals
            }
            
            # Save to file
            with open(roi_file, 'w') as f:
                json.dump(summary, f, indent=2)
            
            # Also update the latest ROI file
            with open("roi_tracking/latest_roi.json", 'w') as f:
                json.dump(summary, f, indent=2)
            
            logger.info(f"💾 ROI data saved: {len(signals)} signals tracked")
            
        except Exception as e:
            logger.error(f"Error saving ROI data: {e}")
    
    def feed_performance_to_ai(self, roi_summary: Dict[str, Any]):
        """Feed performance data back to AI learning system"""
        try:
            # Update AI learning system with performance data
            ai_feedback = {
                "timestamp": datetime.now().isoformat(),
                "performance_data": roi_summary,
                "learning_points": []
            }
            
            # Analyze performance for learning
            avg_roi = roi_summary.get("average_roi", 0)
            profitable_ratio = roi_summary.get("profitable_signals", 0) / max(roi_summary.get("total_signals", 1), 1)
            
            if avg_roi > 20:
                ai_feedback["learning_points"].append("Strong performance - current parameters working well")
            elif avg_roi < -10:
                ai_feedback["learning_points"].append("Poor performance - need to adjust selection criteria")
            
            if profitable_ratio > 0.6:
                ai_feedback["learning_points"].append("Good success rate - maintain current filtering")
            elif profitable_ratio < 0.4:
                ai_feedback["learning_points"].append("Low success rate - increase filtering strictness")
            
            # Save AI feedback
            with open("ai_learning/performance_feedback.json", 'w') as f:
                json.dump(ai_feedback, f, indent=2)
            
            logger.info(f"🤖 AI feedback generated: {len(ai_feedback['learning_points'])} learning points")
            
        except Exception as e:
            logger.error(f"Error feeding performance to AI: {e}")
    
    async def run_tracking_cycle(self):
        """Run one complete tracking cycle"""
        try:
            logger.info("🔄 Starting ROI tracking cycle...")
            
            # Load active signals
            active_signals = self.load_active_signals()
            
            if not active_signals:
                logger.info("📭 No active signals to track")
                return
            
            # Update ROI for each signal
            updated_signals = []
            for signal in active_signals:
                updated_signal = self.update_signal_roi(signal)
                updated_signals.append(updated_signal)
                
                # Small delay to avoid API rate limits
                await asyncio.sleep(0.5)
            
            # Calculate summary
            profitable = len([s for s in updated_signals if s.get("current_roi", 0) > 0])
            avg_roi = sum([s.get("current_roi", 0) for s in updated_signals]) / len(updated_signals)
            
            roi_summary = {
                "total_signals": len(updated_signals),
                "profitable_signals": profitable,
                "success_rate": profitable / len(updated_signals) * 100,
                "average_roi": avg_roi,
                "signals": updated_signals
            }
            
            # Save ROI data
            self.save_roi_data(updated_signals)
            
            # Feed to AI learning system
            self.feed_performance_to_ai(roi_summary)
            
            logger.info(f"✅ ROI tracking complete: {profitable}/{len(updated_signals)} profitable ({profitable/len(updated_signals)*100:.1f}%), Avg ROI: {avg_roi:+.1f}%")
            
        except Exception as e:
            logger.error(f"Error in tracking cycle: {e}")
    
    async def start_continuous_tracking(self, interval_minutes: int = 5):
        """Start continuous ROI tracking"""
        logger.info(f"🚀 Starting continuous ROI tracking (every {interval_minutes} minutes)")
        
        # Ensure AI learning directory exists
        os.makedirs("ai_learning", exist_ok=True)
        
        while self.tracking_active:
            try:
                await self.run_tracking_cycle()
                
                # Wait for next cycle
                await asyncio.sleep(interval_minutes * 60)
                
            except Exception as e:
                logger.error(f"Error in continuous tracking: {e}")
                await asyncio.sleep(60)  # Wait 1 minute before retrying

# Global tracker instance
roi_tracker = RealTimeROITracker()

# Functions for integration
def start_roi_tracking():
    """Start ROI tracking in background"""
    asyncio.create_task(roi_tracker.start_continuous_tracking())

def track_signal_roi(signal_data: Dict[str, Any]) -> Dict[str, Any]:
    """Track ROI for a single signal (synchronous)"""
    return roi_tracker.update_signal_roi(signal_data)

def get_latest_performance() -> Optional[Dict[str, Any]]:
    """Get latest performance summary"""
    try:
        with open("roi_tracking/latest_roi.json", 'r') as f:
            return json.load(f)
    except:
        return None

if __name__ == "__main__":
    # Run standalone tracking
    asyncio.run(roi_tracker.start_continuous_tracking())