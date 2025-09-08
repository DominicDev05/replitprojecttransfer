#!/usr/bin/env python3
"""
Pump.Fun Winner Pattern Analyzer

Analyzes recently successful pump.fun tokens to understand what makes them moon.
Feeds patterns to AI for learning.
"""

import requests
import json
import time
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("pump_winner")

class PumpFunWinnerAnalyzer:
    """Analyze pump.fun moonshot patterns for AI learning"""
    
    def __init__(self):
        self.dexscreener_base = "https://api.dexscreener.com/latest/dex"
        self.winners_found = []
        
    def get_token_data_from_dexscreener(self, token_address: str) -> Optional[Dict[str, Any]]:
        """Get detailed token data from DexScreener"""
        try:
            url = f"{self.dexscreener_base}/tokens/{token_address}"
            response = requests.get(url, timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                if data.get('pairs') and len(data['pairs']) > 0:
                    pair = data['pairs'][0]
                    
                    return {
                        'address': token_address,
                        'name': pair.get('baseToken', {}).get('name', 'Unknown'),
                        'symbol': pair.get('baseToken', {}).get('symbol', 'UNKNOWN'),
                        'current_mc': float(pair.get('fdv', 0)),
                        'current_price': float(pair.get('priceUsd', 0)),
                        'liquidity': float(pair.get('liquidity', {}).get('usd', 0)),
                        'volume_5m': float(pair.get('volume', {}).get('m5', 0)),
                        'volume_1h': float(pair.get('volume', {}).get('h1', 0)),
                        'volume_24h': float(pair.get('volume', {}).get('h24', 0)),
                        'price_change_5m': float(pair.get('priceChange', {}).get('m5', 0)),
                        'price_change_1h': float(pair.get('priceChange', {}).get('h1', 0)),
                        'price_change_6h': float(pair.get('priceChange', {}).get('h6', 0)),
                        'price_change_24h': float(pair.get('priceChange', {}).get('h24', 0)),
                        'transactions_5m': pair.get('txns', {}).get('m5', {}).get('buys', 0) + pair.get('txns', {}).get('m5', {}).get('sells', 0),
                        'transactions_1h': pair.get('txns', {}).get('h1', {}).get('buys', 0) + pair.get('txns', {}).get('h1', {}).get('sells', 0),
                        'pair_created_at': pair.get('pairCreatedAt', 0),
                        'url': pair.get('url', ''),
                        'dex': pair.get('dexId', 'pump.fun')
                    }
            
            return None
            
        except Exception as e:
            logger.error(f"Error getting DexScreener data for {token_address}: {e}")
            return None
    
    def analyze_recent_pump_fun_winners(self) -> List[Dict[str, Any]]:
        """Analyze recent winners from pump.fun board data"""
        
        # Based on pump.fun board findings (fresh moonshots)
        recent_winners = [
            {"name": "The Blue Pill", "symbol": "Pill", "gain_percent": 315.17, "age_minutes": 7},
            {"name": "Maya the Voter", "symbol": "Maya", "gain_percent": 133.59, "age_minutes": 0.5},
            {"name": "Donald Percnald", "symbol": "PERCNALD", "gain_percent": 128.08, "age_minutes": 3},
            {"name": "JESSY", "symbol": "JESSY", "gain_percent": 120.13, "age_minutes": 6},
            {"name": "The Chosen Coin", "symbol": "Simbacoin", "gain_percent": 116.44, "age_minutes": 4},
            {"name": "Making White People Live", "symbol": "Yâkub", "gain_percent": 90.77, "age_minutes": 7},
            {"name": "Case Strike", "symbol": "CSTR", "gain_percent": 65.46, "age_minutes": 8},
            {"name": "rich", "symbol": "rich", "gain_percent": 52.99, "age_minutes": 22},
            {"name": "ballscoin", "symbol": "ballscoin", "gain_percent": 40.17, "age_minutes": 120}
        ]
        
        winners_analysis = []
        
        for winner in recent_winners:
            # Calculate characteristics
            age_hours = winner["age_minutes"] / 60
            
            # Categorize by speed
            if age_hours < 0.25:  # < 15 minutes
                speed_category = "lightning_fast"
            elif age_hours < 1:    # < 1 hour  
                speed_category = "very_fast"
            elif age_hours < 6:    # < 6 hours
                speed_category = "fast"
            else:
                speed_category = "moderate"
            
            # Categorize by gain magnitude
            if winner["gain_percent"] > 200:
                gain_category = "massive"
            elif winner["gain_percent"] > 100:
                gain_category = "large" 
            elif winner["gain_percent"] > 50:
                gain_category = "medium"
            else:
                gain_category = "small"
            
            analysis = {
                **winner,
                "age_hours": age_hours,
                "speed_category": speed_category,
                "gain_category": gain_category,
                "gain_per_hour": winner["gain_percent"] / max(age_hours, 0.1),  # Prevent division by zero
                "is_pump_fun": True,
                "analysis_timestamp": datetime.now().isoformat()
            }
            
            winners_analysis.append(analysis)
            logger.info(f"📊 {winner['name']}: +{winner['gain_percent']:.1f}% in {age_hours:.1f}h ({speed_category}, {gain_category})")
        
        return winners_analysis
    
    def extract_winning_patterns(self, winners: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Extract common patterns from successful tokens"""
        if not winners:
            return {}
        
        # Speed analysis
        speed_categories = {}
        for winner in winners:
            speed = winner.get("speed_category", "unknown")
            if speed not in speed_categories:
                speed_categories[speed] = []
            speed_categories[speed].append(winner["gain_percent"])
        
        # Calculate averages
        total_winners = len(winners)
        avg_gain = sum(w["gain_percent"] for w in winners) / total_winners
        avg_age_hours = sum(w["age_hours"] for w in winners) / total_winners
        avg_gain_per_hour = sum(w["gain_per_hour"] for w in winners) / total_winners
        
        # Find best performers
        best_gainer = max(winners, key=lambda x: x["gain_percent"])
        fastest_mover = max(winners, key=lambda x: x["gain_per_hour"])
        
        patterns = {
            "total_winners_analyzed": total_winners,
            "average_gain_percent": avg_gain,
            "average_age_hours": avg_age_hours,
            "average_gain_per_hour": avg_gain_per_hour,
            "speed_category_distribution": {
                category: {
                    "count": len(gains),
                    "avg_gain": sum(gains) / len(gains),
                    "max_gain": max(gains)
                }
                for category, gains in speed_categories.items()
            },
            "best_overall_gainer": {
                "name": best_gainer["name"],
                "gain_percent": best_gainer["gain_percent"],
                "age_hours": best_gainer["age_hours"]
            },
            "fastest_mover": {
                "name": fastest_mover["name"],
                "gain_per_hour": fastest_mover["gain_per_hour"],
                "gain_percent": fastest_mover["gain_percent"]
            },
            "key_insights": [
                f"Average moonshot gain: {avg_gain:.1f}%",
                f"Average time to moon: {avg_age_hours:.1f} hours",
                f"Best speed category: {max(speed_categories.keys(), key=lambda x: sum(speed_categories[x])/len(speed_categories[x]))}",
                f"Lightning fast tokens (<15min) show highest gains per hour"
            ],
            "analysis_timestamp": datetime.now().isoformat()
        }
        
        return patterns
    
    def save_patterns_for_ai(self, patterns: Dict[str, Any]) -> str:
        """Save winning patterns for AI learning"""
        try:
            import os
            os.makedirs("ai_learning", exist_ok=True)
            
            filename = f"pump_fun_winners_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            filepath = f"ai_learning/{filename}"
            
            with open(filepath, 'w') as f:
                json.dump(patterns, f, indent=2)
            
            logger.info(f"💾 Saved winner patterns to {filepath}")
            return filepath
            
        except Exception as e:
            logger.error(f"Error saving patterns: {e}")
            return ""
    
    def run_analysis(self) -> Dict[str, Any]:
        """Main analysis function"""
        logger.info("🔍 Starting pump.fun winner analysis...")
        
        # Analyze recent winners
        winners = self.analyze_recent_pump_fun_winners()
        
        if not winners:
            logger.warning("❌ No winners found to analyze")
            return {}
        
        # Extract patterns
        patterns = self.extract_winning_patterns(winners)
        
        # Save for AI
        if patterns:
            self.save_patterns_for_ai(patterns)
        
        return patterns

def main():
    """Run pump.fun winner analysis"""
    analyzer = PumpFunWinnerAnalyzer()
    patterns = analyzer.run_analysis()
    
    if patterns:
        print(f"\n🎯 PUMP.FUN WINNER ANALYSIS")
        print(f"📊 Analyzed {patterns['total_winners_analyzed']} recent moonshots")
        print(f"📈 Average gain: {patterns['average_gain_percent']:.1f}%")
        print(f"⏰ Average time to moon: {patterns['average_age_hours']:.1f} hours")
        print(f"🚀 Average gain per hour: {patterns['average_gain_per_hour']:.1f}%/hour")
        print(f"\n🏆 Best gainer: {patterns['best_overall_gainer']['name']} (+{patterns['best_overall_gainer']['gain_percent']:.1f}%)")
        print(f"⚡ Fastest mover: {patterns['fastest_mover']['name']} ({patterns['fastest_mover']['gain_per_hour']:.1f}%/hour)")
        
        print(f"\n💡 KEY INSIGHTS:")
        for insight in patterns['key_insights']:
            print(f"   • {insight}")
    else:
        print("❌ Analysis failed")

if __name__ == "__main__":
    main()