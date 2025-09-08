#!/usr/bin/env python3
"""
Comprehensive ROI Recovery System

Uses multiple APIs to get current prices for all recent signals and fix tracking.
"""

import json
import os
import requests
import time
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("roi_recovery")

class ComprehensiveROIRecovery:
    """Multi-API ROI recovery system"""
    
    def __init__(self):
        # Multiple API keys and endpoints
        self.apis = {
            'birdeye': {
                'key': 'f5abae078099498994db03fa3ecda585',
                'base': 'https://public-api.birdeye.so/defi'
            },
            'dexscreener': {
                'base': 'https://api.dexscreener.com/latest/dex'
            },
            'jupiter': {
                'base': 'https://price.jup.ag/v4'
            }
        }
        
    def get_price_birdeye(self, token_address: str) -> Optional[float]:
        """Get price from Birdeye API"""
        try:
            url = f"{self.apis['birdeye']['base']}/price"
            headers = {"x-api-key": self.apis['birdeye']['key']}
            params = {"address": token_address}
            
            response = requests.get(url, headers=headers, params=params, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if data.get("success") and data.get("data"):
                    return float(data["data"]["value"])
            
            return None
            
        except Exception as e:
            logger.warning(f"Birdeye API error for {token_address}: {e}")
            return None
    
    def get_price_dexscreener(self, token_address: str) -> Optional[float]:
        """Get price from DexScreener API"""
        try:
            url = f"{self.apis['dexscreener']['base']}/tokens/{token_address}"
            response = requests.get(url, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if data.get('pairs') and len(data['pairs']) > 0:
                    pair = data['pairs'][0]
                    price = pair.get('priceUsd')
                    if price:
                        return float(price)
            
            return None
            
        except Exception as e:
            logger.warning(f"DexScreener API error for {token_address}: {e}")
            return None
    
    def get_price_jupiter(self, token_address: str) -> Optional[float]:
        """Get price from Jupiter API"""
        try:
            url = f"{self.apis['jupiter']['base']}/price"
            params = {"ids": token_address}
            
            response = requests.get(url, params=params, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if data.get('data') and token_address in data['data']:
                    price = data['data'][token_address].get('price')
                    if price:
                        return float(price)
            
            return None
            
        except Exception as e:
            logger.warning(f"Jupiter API error for {token_address}: {e}")
            return None
    
    def get_current_price_multi_api(self, token_address: str) -> Optional[float]:
        """Get current price using multiple APIs with fallbacks"""
        
        # Try each API in order
        apis_to_try = [
            ('dexscreener', self.get_price_dexscreener),
            ('birdeye', self.get_price_birdeye),
            ('jupiter', self.get_price_jupiter)
        ]
        
        for api_name, api_func in apis_to_try:
            try:
                price = api_func(token_address)
                if price and price > 0:
                    logger.info(f"✅ Got price from {api_name}: ${price:.8f}")
                    return price
                    
                # Small delay between API calls
                time.sleep(0.5)
                
            except Exception as e:
                logger.warning(f"❌ {api_name} failed: {e}")
                continue
        
        logger.error(f"❌ All APIs failed for {token_address}")
        return None
    
    def calculate_roi(self, entry_price: float, current_price: float) -> float:
        """Calculate ROI percentage"""
        if entry_price <= 0:
            return 0.0
        return ((current_price - entry_price) / entry_price) * 100
    
    def load_all_recent_signals(self) -> List[Dict[str, Any]]:
        """Load all signals from Sept 7-8"""
        all_signals = []
        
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
                            all_signals.append(signal)
            
            # Remove duplicates by token_address + timestamp
            unique_signals = []
            seen = set()
            
            for signal in all_signals:
                key = f"{signal['token_address']}_{signal.get('timestamp', '')}"
                if key not in seen:
                    seen.add(key)
                    unique_signals.append(signal)
            
            logger.info(f"📊 Loaded {len(unique_signals)} unique signals for ROI recovery")
            return unique_signals
            
        except Exception as e:
            logger.error(f"Error loading signals: {e}")
            return []
    
    def recover_all_rois(self) -> Dict[str, Any]:
        """Recover ROI data for all recent signals"""
        signals = self.load_all_recent_signals()
        
        if not signals:
            logger.error("❌ No signals found to recover")
            return {}
        
        recovery_results = {
            "timestamp": datetime.now().isoformat(),
            "total_signals": len(signals),
            "successful_recoveries": 0,
            "failed_recoveries": 0,
            "profitable_signals": 0,
            "average_roi": 0.0,
            "best_roi": 0.0,
            "worst_roi": 0.0,
            "signals_with_roi": []
        }
        
        all_rois = []
        
        logger.info(f"🔄 Starting ROI recovery for {len(signals)} signals...")
        
        for i, signal in enumerate(signals, 1):
            token_address = signal["token_address"]
            entry_price = signal["price_at_signal"]
            token_name = signal.get("token_name", "Unknown")
            
            logger.info(f"📊 [{i}/{len(signals)}] Recovering ROI for {token_name}...")
            
            # Get current price with multiple API fallbacks
            current_price = self.get_current_price_multi_api(token_address)
            
            if current_price and current_price > 0:
                # Calculate ROI
                roi = self.calculate_roi(entry_price, current_price)
                
                # Update signal with ROI data
                signal.update({
                    "current_price": current_price,
                    "current_roi": roi,
                    "last_updated": datetime.now().isoformat(),
                    "tracking_status": "recovered",
                    "recovery_timestamp": datetime.now().isoformat()
                })
                
                recovery_results["signals_with_roi"].append(signal)
                recovery_results["successful_recoveries"] += 1
                all_rois.append(roi)
                
                logger.info(f"✅ {token_name}: {roi:+.1f}% ROI (${entry_price:.8f} → ${current_price:.8f})")
                
            else:
                signal.update({
                    "tracking_status": "price_unavailable",
                    "recovery_attempt": datetime.now().isoformat()
                })
                recovery_results["failed_recoveries"] += 1
                logger.warning(f"❌ {token_name}: Could not get current price")
            
            # Rate limiting - small delay between requests
            time.sleep(1)
        
        # Calculate summary statistics
        if all_rois:
            recovery_results["profitable_signals"] = len([r for r in all_rois if r > 0])
            recovery_results["average_roi"] = sum(all_rois) / len(all_rois)
            recovery_results["best_roi"] = max(all_rois)
            recovery_results["worst_roi"] = min(all_rois)
        
        # Save recovered data
        self.save_recovered_data(recovery_results)
        
        return recovery_results
    
    def save_recovered_data(self, recovery_results: Dict[str, Any]):
        """Save recovered ROI data"""
        try:
            # Update latest ROI file
            with open("roi_tracking/latest_roi.json", 'w') as f:
                json.dump(recovery_results, f, indent=2)
            
            # Create timestamped backup
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_file = f"roi_tracking/recovered_roi_{timestamp}.json"
            
            with open(backup_file, 'w') as f:
                json.dump(recovery_results, f, indent=2)
            
            logger.info(f"💾 Saved recovered ROI data to {backup_file}")
            
        except Exception as e:
            logger.error(f"Error saving recovered data: {e}")

def main():
    """Run comprehensive ROI recovery"""
    logger.info("🚨 Starting comprehensive ROI recovery...")
    
    recovery = ComprehensiveROIRecovery()
    results = recovery.recover_all_rois()
    
    if results:
        print(f"\n🎯 ROI RECOVERY COMPLETE!")
        print(f"📊 Total signals: {results['total_signals']}")
        print(f"✅ Successful recoveries: {results['successful_recoveries']}")
        print(f"❌ Failed recoveries: {results['failed_recoveries']}")
        print(f"💰 Profitable signals: {results['profitable_signals']}")
        print(f"📈 Average ROI: {results['average_roi']:+.1f}%")
        print(f"🏆 Best ROI: {results['best_roi']:+.1f}%")
        print(f"💸 Worst ROI: {results['worst_roi']:+.1f}%")
        
        success_rate = (results['successful_recoveries'] / results['total_signals']) * 100
        print(f"🎯 Recovery success rate: {success_rate:.1f}%")
    else:
        print("❌ ROI recovery failed")

if __name__ == "__main__":
    main()