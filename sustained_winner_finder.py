#!/usr/bin/env python3
"""
Sustained Winner Finder

Finds tokens with sustained 300%+ gains over 48 hours (not pump-and-dumps).
"""

import requests
import json
import time
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("sustained_winners")

class SustainedWinnerFinder:
    """Find tokens with sustained gains over 48 hours"""
    
    def __init__(self):
        self.birdeye_api_key = "f5abae078099498994db03fa3ecda585"
        self.min_sustained_gain = 300  # 300% minimum over 48h
        self.time_window_hours = 48    # 48 hour window
        
    def get_trending_tokens_with_history(self) -> List[Dict[str, Any]]:
        """Get trending tokens with price history"""
        try:
            # Get trending tokens from Birdeye
            url = "https://public-api.birdeye.so/defi/tokenlist"
            headers = {"x-api-key": self.birdeye_api_key}
            params = {
                "sort_by": "h24_change_percent",
                "sort_type": "desc",
                "offset": 0,
                "limit": 50
            }
            
            response = requests.get(url, headers=headers, params=params, timeout=30)
            
            if response.status_code == 200:
                data = response.json()
                if data.get("success") and data.get("data"):
                    return data["data"]["tokens"]
            
            return []
            
        except Exception as e:
            logger.error(f"Error getting trending tokens: {e}")
            return []
    
    def get_token_price_history(self, token_address: str) -> Optional[Dict[str, Any]]:
        """Get detailed price history for a token"""
        try:
            # Get 7-day price history
            url = f"https://public-api.birdeye.so/defi/history_price"
            headers = {"x-api-key": self.birdeye_api_key}
            params = {
                "address": token_address,
                "address_type": "token",
                "type": "1H"  # 1 hour intervals
            }
            
            response = requests.get(url, headers=headers, params=params, timeout=30)
            
            if response.status_code == 200:
                data = response.json()
                if data.get("success") and data.get("data"):
                    return data["data"]
            
            return None
            
        except Exception as e:
            logger.warning(f"Error getting price history for {token_address}: {e}")
            return None
    
    def analyze_sustained_growth(self, price_history: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze if token shows sustained growth pattern"""
        items = price_history.get("items", [])
        
        if len(items) < 48:  # Need at least 48 hours of data
            return {"is_sustained": False, "reason": "insufficient_data"}
        
        # Get prices from 48 hours ago and now
        current_price = items[-1]["value"]
        price_48h_ago = items[-48]["value"]
        
        # Calculate 48h gain
        gain_48h = ((current_price - price_48h_ago) / price_48h_ago) * 100
        
        if gain_48h < self.min_sustained_gain:
            return {
                "is_sustained": False,
                "reason": "insufficient_gain",
                "gain_48h": gain_48h
            }
        
        # Check for sustained growth (not pump-and-dump)
        # Look for volatility and consistency
        prices = [item["value"] for item in items[-48:]]
        
        # Calculate volatility (standard deviation)
        mean_price = sum(prices) / len(prices)
        variance = sum((p - mean_price) ** 2 for p in prices) / len(prices)
        volatility = (variance ** 0.5) / mean_price * 100
        
        # Check for major crashes (>50% drops from peak)
        max_price = max(prices)
        min_after_peak = min(prices[prices.index(max_price):])
        max_drawdown = ((max_price - min_after_peak) / max_price) * 100
        
        # Check for consistent upward trend
        # Divide 48h into 8 periods of 6 hours each
        period_size = 6
        periods = []
        for i in range(0, 48, period_size):
            period_prices = prices[i:i+period_size]
            if period_prices:
                periods.append(sum(period_prices) / len(period_prices))
        
        # Count periods with growth
        growing_periods = 0
        for i in range(1, len(periods)):
            if periods[i] > periods[i-1]:
                growing_periods += 1
        
        growth_consistency = growing_periods / (len(periods) - 1) if len(periods) > 1 else 0
        
        # Determine if sustained
        is_sustained = (
            volatility < 100 and  # Not too volatile
            max_drawdown < 70 and  # No massive crashes
            growth_consistency > 0.4  # At least 40% of periods growing
        )
        
        return {
            "is_sustained": is_sustained,
            "gain_48h": gain_48h,
            "volatility": volatility,
            "max_drawdown": max_drawdown,
            "growth_consistency": growth_consistency,
            "current_price": current_price,
            "price_48h_ago": price_48h_ago
        }
    
    def find_sustained_winners(self) -> List[Dict[str, Any]]:
        """Find tokens with sustained 300%+ gains over 48h"""
        logger.info("🔍 Searching for sustained winners (300%+ over 48h)...")
        
        trending_tokens = self.get_trending_tokens_with_history()
        sustained_winners = []
        
        for i, token in enumerate(trending_tokens, 1):
            token_address = token.get("address")
            token_name = token.get("name", "Unknown")
            
            if not token_address:
                continue
            
            logger.info(f"📊 [{i}/{len(trending_tokens)}] Analyzing {token_name}...")
            
            # Get price history
            price_history = self.get_token_price_history(token_address)
            
            if not price_history:
                logger.warning(f"❌ No price history for {token_name}")
                continue
            
            # Analyze for sustained growth
            analysis = self.analyze_sustained_growth(price_history)
            
            if analysis["is_sustained"]:
                winner = {
                    "address": token_address,
                    "name": token_name,
                    "symbol": token.get("symbol", "UNKNOWN"),
                    "market_cap": token.get("market_cap", 0),
                    "liquidity": token.get("liquidity", 0),
                    "volume_24h": token.get("v24h_usd", 0),
                    **analysis,
                    "found_at": datetime.now().isoformat()
                }
                
                sustained_winners.append(winner)
                logger.info(f"🚀 FOUND SUSTAINED WINNER: {token_name} (+{analysis['gain_48h']:.1f}% over 48h)")
            else:
                reason = analysis.get("reason", "failed_sustainability_test")
                logger.info(f"❌ {token_name}: Not sustained ({reason})")
            
            # Rate limiting
            time.sleep(2)
        
        return sustained_winners
    
    def save_sustained_winners(self, winners: List[Dict[str, Any]]) -> str:
        """Save sustained winners for AI learning"""
        try:
            import os
            os.makedirs("ai_learning", exist_ok=True)
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"sustained_winners_{timestamp}.json"
            filepath = f"ai_learning/{filename}"
            
            winner_data = {
                "timestamp": datetime.now().isoformat(),
                "total_found": len(winners),
                "criteria": {
                    "min_gain_48h": self.min_sustained_gain,
                    "time_window_hours": self.time_window_hours,
                    "max_volatility": 100,
                    "max_drawdown": 70,
                    "min_growth_consistency": 0.4
                },
                "winners": winners
            }
            
            with open(filepath, 'w') as f:
                json.dump(winner_data, f, indent=2)
            
            logger.info(f"💾 Saved {len(winners)} sustained winners to {filepath}")
            return filepath
            
        except Exception as e:
            logger.error(f"Error saving sustained winners: {e}")
            return ""

def main():
    """Find sustained winners"""
    finder = SustainedWinnerFinder()
    winners = finder.find_sustained_winners()
    
    if winners:
        print(f"\n🎯 FOUND {len(winners)} SUSTAINED WINNERS!")
        print(f"📊 Criteria: 300%+ gains over 48 hours (not pump-and-dumps)")
        
        for winner in winners:
            print(f"\n🚀 {winner['name']} ({winner['symbol']})")
            print(f"   📈 48h gain: +{winner['gain_48h']:.1f}%")
            print(f"   📊 Volatility: {winner['volatility']:.1f}%")
            print(f"   📉 Max drawdown: {winner['max_drawdown']:.1f}%")
            print(f"   📈 Growth consistency: {winner['growth_consistency']:.1%}")
        
        # Save for AI learning
        finder.save_sustained_winners(winners)
    else:
        print("❌ No sustained winners found")

if __name__ == "__main__":
    main()