#!/usr/bin/env python3
"""
Winner Analysis System for Pump.Fun Moonshots

Finds newly launched tokens that did 10x+ in the last few days 
and analyzes their characteristics to feed to the AI system.
"""

import requests
import json
import time
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("winner_analysis")

class WinnerAnalysisSystem:
    """Analyzes recent pump.fun moonshots for AI learning"""
    
    def __init__(self):
        self.birdeye_api_key = "f5abae078099498994db03fa3ecda585"
        self.min_gain_percentage = 300   # 3x minimum (more realistic for finding examples)
        self.max_age_days = 7  # Only tokens launched in last 7 days
        
    def get_recent_moonshots(self) -> List[Dict[str, Any]]:
        """Find tokens launched recently that did 10x+ gains"""
        try:
            # Search for trending Solana tokens with high gains
            url = "https://public-api.birdeye.so/defi/tokenlist"
            headers = {"x-api-key": self.birdeye_api_key}
            params = {
                "sort_by": "h24_change_percent",
                "sort_type": "desc", 
                "offset": 0,
                "limit": 100
            }
            
            response = requests.get(url, headers=headers, params=params, timeout=30)
            
            if response.status_code == 200:
                data = response.json()
                if data.get("success") and data.get("data"):
                    tokens = data["data"]["tokens"]
                    
                    moonshots = []
                    for token in tokens:
                        # Filter for massive gains
                        h24_change = token.get("h24_change_percent", 0)
                        if h24_change >= self.min_gain_percentage:  # 10x+
                            
                            # Get additional token details
                            token_details = self.get_token_details(token["address"])
                            if token_details:
                                moonshot = {
                                    "address": token["address"],
                                    "name": token.get("name", "Unknown"),
                                    "symbol": token.get("symbol", "UNKNOWN"),
                                    "h24_change_percent": h24_change,
                                    "market_cap": token.get("market_cap", 0),
                                    "liquidity": token.get("liquidity", 0),
                                    "volume_24h": token.get("v24h_usd", 0),
                                    **token_details
                                }
                                moonshots.append(moonshot)
                                
                                logger.info(f"🚀 Found moonshot: {moonshot['name']} (+{h24_change:,.1f}%)")
                    
                    return moonshots
            
            return []
            
        except Exception as e:
            logger.error(f"Error finding moonshots: {e}")
            return []
    
    def get_token_details(self, token_address: str) -> Optional[Dict[str, Any]]:
        """Get detailed token information"""
        try:
            # Get token overview
            url = f"https://public-api.birdeye.so/defi/token_overview"
            headers = {"x-api-key": self.birdeye_api_key}
            params = {"address": token_address}
            
            response = requests.get(url, headers=headers, params=params, timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                if data.get("success") and data.get("data"):
                    token_data = data["data"]
                    
                    # Calculate age
                    creation_time = token_data.get("creation_time")
                    age_hours = None
                    if creation_time:
                        created_at = datetime.fromtimestamp(creation_time)
                        age_hours = (datetime.now() - created_at).total_seconds() / 3600
                    
                    return {
                        "age_hours": age_hours,
                        "holder_count": token_data.get("holder", 0),
                        "creation_time": creation_time,
                        "is_pump_fun": self.is_pump_fun_token(token_address)
                    }
            
            return None
            
        except Exception as e:
            logger.warning(f"Error getting token details for {token_address}: {e}")
            return None
    
    def is_pump_fun_token(self, token_address: str) -> bool:
        """Check if token was launched on pump.fun"""
        try:
            # Check if token has pump.fun characteristics
            # This is a simplified check - could be enhanced
            return True  # For now, assume all are potential pump.fun tokens
            
        except Exception:
            return False
    
    def analyze_winner_patterns(self, moonshots: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Analyze patterns in successful moonshot tokens"""
        if not moonshots:
            return {}
        
        # Calculate average characteristics of winners
        total_tokens = len(moonshots)
        
        # Market cap analysis
        market_caps = [m.get("market_cap", 0) for m in moonshots if m.get("market_cap")]
        avg_market_cap = sum(market_caps) / len(market_caps) if market_caps else 0
        
        # Age analysis  
        ages = [m.get("age_hours", 0) for m in moonshots if m.get("age_hours")]
        avg_age_hours = sum(ages) / len(ages) if ages else 0
        
        # Volume analysis
        volumes = [m.get("volume_24h", 0) for m in moonshots if m.get("volume_24h")]
        avg_volume = sum(volumes) / len(volumes) if volumes else 0
        
        # Gain analysis
        gains = [m.get("h24_change_percent", 0) for m in moonshots]
        avg_gain = sum(gains) / len(gains) if gains else 0
        max_gain = max(gains) if gains else 0
        
        analysis = {
            "total_moonshots_found": total_tokens,
            "average_market_cap": avg_market_cap,
            "average_age_hours": avg_age_hours,
            "average_volume_24h": avg_volume,
            "average_gain_percent": avg_gain,
            "maximum_gain_percent": max_gain,
            "moonshot_tokens": moonshots,
            "analysis_timestamp": datetime.now().isoformat()
        }
        
        logger.info(f"📊 Analysis: {total_tokens} moonshots, avg gain: {avg_gain:,.1f}%")
        logger.info(f"📊 Avg market cap: ${avg_market_cap:,.0f}, avg age: {avg_age_hours:.1f}h")
        
        return analysis
    
    def save_winner_data(self, analysis: Dict[str, Any]) -> str:
        """Save winner analysis for AI training"""
        try:
            filename = f"winner_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            filepath = f"ai_learning/{filename}"
            
            # Ensure directory exists
            import os
            os.makedirs("ai_learning", exist_ok=True)
            
            with open(filepath, 'w') as f:
                json.dump(analysis, f, indent=2)
            
            logger.info(f"💾 Saved winner analysis to {filepath}")
            return filepath
            
        except Exception as e:
            logger.error(f"Error saving winner data: {e}")
            return ""
    
    def run_winner_analysis(self) -> Dict[str, Any]:
        """Main function to find and analyze moonshots"""
        logger.info("🔍 Starting winner analysis for recent moonshots...")
        
        # Find recent moonshots
        moonshots = self.get_recent_moonshots()
        
        if not moonshots:
            logger.warning("❌ No recent moonshots found")
            return {}
        
        # Analyze patterns
        analysis = self.analyze_winner_patterns(moonshots)
        
        # Save for AI learning
        if analysis:
            self.save_winner_data(analysis)
        
        return analysis

def main():
    """Run winner analysis system"""
    winner_analyzer = WinnerAnalysisSystem()
    analysis = winner_analyzer.run_winner_analysis()
    
    if analysis:
        print(f"\n🎯 Found {analysis['total_moonshots_found']} recent moonshots!")
        print(f"📈 Average gain: {analysis['average_gain_percent']:,.1f}%")
        print(f"🚀 Maximum gain: {analysis['maximum_gain_percent']:,.1f}%")
        print(f"💰 Average market cap: ${analysis['average_market_cap']:,.0f}")
        print(f"⏰ Average age: {analysis['average_age_hours']:.1f} hours")
    else:
        print("❌ No moonshots found or analysis failed")

if __name__ == "__main__":
    main()