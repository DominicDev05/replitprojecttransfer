#!/usr/bin/env python3
"""
Fix ROI Tracking System

Adds tracking IDs to recent signals and starts proper ROI tracking.
"""

import json
import os
import requests
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("roi_fix")

class ROITrackingFixer:
    """Fix and restart ROI tracking for recent signals"""
    
    def __init__(self):
        self.birdeye_api_key = "f5abae078099498994db03fa3ecda585"
        
    def add_tracking_ids_to_signals(self):
        """Add missing tracking IDs to recent signals"""
        try:
            for date in ["2025-09-07", "2025-09-08"]:
                signals_file = f"signal_performance/signals_{date}.json"
                
                if os.path.exists(signals_file):
                    with open(signals_file, 'r') as f:
                        signals = json.load(f)
                    
                    updated = False
                    for i, signal in enumerate(signals):
                        if (signal.get("telegram_sent") == True and 
                            "tracking_id" not in signal and 
                            signal.get("token_address")):
                            
                            # Create tracking ID
                            token_name = signal.get("token_name", "Unknown").replace(" ", "_")
                            timestamp = signal.get("unix_timestamp") or int(datetime.now().timestamp())
                            tracking_id = f"{token_name}_{timestamp}"
                            
                            signal["tracking_id"] = tracking_id
                            updated = True
                            
                            logger.info(f"✅ Added tracking ID: {tracking_id}")
                    
                    if updated:
                        with open(signals_file, 'w') as f:
                            json.dump(signals, f, indent=2)
                        logger.info(f"💾 Updated {signals_file}")
                        
        except Exception as e:
            logger.error(f"Error adding tracking IDs: {e}")
    
    def get_current_price(self, token_address: str) -> float:
        """Get current token price"""
        try:
            url = f"https://public-api.birdeye.so/defi/price"
            headers = {"x-api-key": self.birdeye_api_key}
            params = {"address": token_address}
            
            response = requests.get(url, headers=headers, params=params, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if data.get("success") and data.get("data"):
                    return float(data["data"]["value"])
            
            return 0.0
            
        except Exception:
            return 0.0
    
    def calculate_roi(self, entry_price: float, current_price: float) -> float:
        """Calculate ROI percentage"""
        if entry_price <= 0:
            return 0.0
        return ((current_price - entry_price) / entry_price) * 100
    
    def update_signal_rois(self):
        """Update ROIs for all recent signals"""
        roi_data = {
            "timestamp": datetime.now().isoformat(),
            "total_signals": 0,
            "profitable_signals": 0,
            "average_roi": 0.0,
            "best_roi": 0.0,
            "worst_roi": 0.0,
            "signals": []
        }
        
        all_rois = []
        
        try:
            for date in ["2025-09-07", "2025-09-08"]:
                signals_file = f"signal_performance/signals_{date}.json"
                
                if os.path.exists(signals_file):
                    with open(signals_file, 'r') as f:
                        signals = json.load(f)
                    
                    for signal in signals:
                        if (signal.get("telegram_sent") == True and 
                            signal.get("token_address") and 
                            signal.get("price_at_signal", 0) > 0):
                            
                            # Get current price
                            current_price = self.get_current_price(signal["token_address"])
                            
                            if current_price > 0:
                                entry_price = signal["price_at_signal"]
                                roi = self.calculate_roi(entry_price, current_price)
                                
                                # Update signal
                                signal.update({
                                    "current_price": current_price,
                                    "current_roi": roi,
                                    "last_updated": datetime.now().isoformat(),
                                    "tracking_status": "active"
                                })
                                
                                roi_data["signals"].append(signal)
                                all_rois.append(roi)
                                
                                logger.info(f"📈 {signal.get('token_name')}: {roi:+.1f}% ROI")
            
            # Calculate summary stats
            if all_rois:
                roi_data["total_signals"] = len(all_rois)
                roi_data["profitable_signals"] = len([r for r in all_rois if r > 0])
                roi_data["average_roi"] = sum(all_rois) / len(all_rois)
                roi_data["best_roi"] = max(all_rois)
                roi_data["worst_roi"] = min(all_rois)
                
                # Save updated ROI data
                with open("roi_tracking/latest_roi.json", 'w') as f:
                    json.dump(roi_data, f, indent=2)
                
                logger.info(f"💾 Updated ROI tracking for {len(all_rois)} signals")
                logger.info(f"📊 Average ROI: {roi_data['average_roi']:.1f}%")
                logger.info(f"🏆 Best: {roi_data['best_roi']:+.1f}% | 💸 Worst: {roi_data['worst_roi']:+.1f}%")
                
                return roi_data
            
        except Exception as e:
            logger.error(f"Error updating ROIs: {e}")
            
        return None

def main():
    """Fix ROI tracking system"""
    logger.info("🔧 Starting ROI tracking fix...")
    
    fixer = ROITrackingFixer()
    
    # Step 1: Add missing tracking IDs
    logger.info("📝 Adding missing tracking IDs...")
    fixer.add_tracking_ids_to_signals()
    
    # Step 2: Update all ROIs
    logger.info("📊 Updating signal ROIs...")
    roi_data = fixer.update_signal_rois()
    
    if roi_data:
        print(f"\n✅ ROI TRACKING FIXED!")
        print(f"📊 Tracked {roi_data['total_signals']} signals")
        print(f"💰 {roi_data['profitable_signals']} profitable")
        print(f"📈 Average ROI: {roi_data['average_roi']:+.1f}%")
        print(f"🏆 Best: {roi_data['best_roi']:+.1f}%")
        print(f"💸 Worst: {roi_data['worst_roi']:+.1f}%")
    else:
        print("❌ Failed to fix ROI tracking")

if __name__ == "__main__":
    main()