#!/usr/bin/env python3
"""
Complete AI Learning System

Analyzes the 64 recovered signals to understand performance patterns and improve AI.
"""

import json
import os
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ai_learning")

class CompleteAILearning:
    """Complete AI learning system using recovered ROI data"""
    
    def __init__(self):
        self.roi_file = "roi_tracking/latest_roi.json"
        
    def load_performance_data(self) -> Dict[str, Any]:
        """Load the recovered ROI performance data"""
        try:
            with open(self.roi_file, 'r') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error loading performance data: {e}")
            return {}
    
    def analyze_winners_vs_losers(self, signals: List[Dict]) -> Dict[str, Any]:
        """Deep analysis of what makes winners vs losers"""
        
        # Categorize signals
        big_winners = [s for s in signals if s.get("current_roi", 0) > 50]  # 50%+ gains
        winners = [s for s in signals if 10 <= s.get("current_roi", 0) <= 50]  # 10-50% gains  
        breakeven = [s for s in signals if -10 <= s.get("current_roi", 0) < 10]  # -10% to +10%
        losers = [s for s in signals if -50 <= s.get("current_roi", 0) < -10]  # -10% to -50%
        big_losers = [s for s in signals if s.get("current_roi", 0) < -50]  # >50% losses
        
        def analyze_group(group: List[Dict], name: str) -> Dict[str, Any]:
            if not group:
                return {"count": 0, "name": name}
            
            # Extract all relevant metrics
            market_caps = [s.get("market_cap_at_signal", 0) for s in group]
            liquidities = [s.get("liquidity_at_signal", 0) for s in group]
            ages = [s.get("age_hours_at_signal", 0) for s in group]
            convictions = [s.get("conviction_score", 0) for s in group]
            volumes_24h = [s.get("volume_24h_at_signal", 0) for s in group]
            volumes_5m = [s.get("volume_5min_at_signal", 0) for s in group]
            rois = [s.get("current_roi", 0) for s in group]
            
            return {
                "name": name,
                "count": len(group),
                "avg_roi": sum(rois) / len(rois),
                "avg_market_cap": sum(market_caps) / len(market_caps) if market_caps else 0,
                "avg_liquidity": sum(liquidities) / len(liquidities) if liquidities else 0,
                "avg_age_hours": sum(ages) / len(ages) if ages else 0,
                "avg_conviction": sum(convictions) / len(convictions) if convictions else 0,
                "avg_volume_24h": sum(volumes_24h) / len(volumes_24h) if volumes_24h else 0,
                "avg_volume_5m": sum(volumes_5m) / len(volumes_5m) if volumes_5m else 0,
                "token_names": [s.get("token_name", "Unknown") for s in group]
            }
        
        analysis = {
            "big_winners": analyze_group(big_winners, "Big Winners (50%+)"),
            "winners": analyze_group(winners, "Winners (10-50%)"),
            "breakeven": analyze_group(breakeven, "Breakeven (-10% to +10%)"),
            "losers": analyze_group(losers, "Losers (-10% to -50%)"),
            "big_losers": analyze_group(big_losers, "Big Losers (>50% loss)")
        }
        
        return analysis
    
    def find_winning_patterns(self, analysis: Dict[str, Any]) -> List[str]:
        """Find patterns that distinguish winners from losers"""
        
        patterns = []
        
        big_winners = analysis.get("big_winners", {})
        big_losers = analysis.get("big_losers", {})
        
        if big_winners.get("count", 0) > 0 and big_losers.get("count", 0) > 0:
            
            # Market cap pattern
            winner_mc = big_winners.get("avg_market_cap", 0)
            loser_mc = big_losers.get("avg_market_cap", 0)
            
            if winner_mc > 0 and loser_mc > 0:
                if winner_mc > loser_mc * 1.5:
                    patterns.append(f"HIGHER MARKET CAP WINS: Big winners avg ${winner_mc:,.0f} vs big losers ${loser_mc:,.0f}")
                elif winner_mc < loser_mc * 0.7:
                    patterns.append(f"LOWER MARKET CAP WINS: Big winners avg ${winner_mc:,.0f} vs big losers ${loser_mc:,.0f}")
            
            # Age pattern
            winner_age = big_winners.get("avg_age_hours", 0)
            loser_age = big_losers.get("avg_age_hours", 0)
            
            if winner_age > 0 and loser_age > 0:
                if winner_age > loser_age * 1.5:
                    patterns.append(f"OLDER TOKENS WIN: Big winners avg {winner_age:.1f}h vs big losers {loser_age:.1f}h")
                elif winner_age < loser_age * 0.7:
                    patterns.append(f"FRESHER TOKENS WIN: Big winners avg {winner_age:.1f}h vs big losers {loser_age:.1f}h")
            
            # Conviction pattern
            winner_conv = big_winners.get("avg_conviction", 0)
            loser_conv = big_losers.get("avg_conviction", 0)
            
            if winner_conv > loser_conv:
                patterns.append(f"HIGHER CONVICTION WINS: Big winners avg {winner_conv:.1f} vs big losers {loser_conv:.1f}")
            
            # Liquidity pattern
            winner_liq = big_winners.get("avg_liquidity", 0)
            loser_liq = big_losers.get("avg_liquidity", 0)
            
            if winner_liq > 0 and loser_liq > 0:
                if winner_liq > loser_liq * 1.5:
                    patterns.append(f"HIGHER LIQUIDITY WINS: Big winners avg ${winner_liq:,.0f} vs big losers ${loser_liq:,.0f}")
        
        return patterns
    
    def generate_actionable_recommendations(self, analysis: Dict[str, Any], patterns: List[str]) -> List[str]:
        """Generate specific actionable recommendations"""
        
        recommendations = []
        
        big_winners = analysis.get("big_winners", {})
        winners = analysis.get("winners", {})
        big_losers = analysis.get("big_losers", {})
        
        # Market cap recommendations
        if big_winners.get("count", 0) > 0:
            winner_mc = big_winners.get("avg_market_cap", 0)
            if winner_mc > 300000:  # If winners have high MC
                recommendations.append(f"RAISE minimum market cap filter to ${winner_mc * 0.7:,.0f}")
            elif winner_mc < 200000:  # If winners have low MC
                recommendations.append(f"LOWER maximum market cap filter to ${winner_mc * 1.3:,.0f}")
        
        # Age recommendations
        if big_winners.get("count", 0) > 0:
            winner_age = big_winners.get("avg_age_hours", 0)
            if winner_age > 10:  # If winners are older
                recommendations.append(f"INCREASE minimum age filter to {winner_age * 0.7:.1f} hours")
            elif winner_age < 5:  # If winners are very fresh
                recommendations.append(f"DECREASE maximum age filter to {winner_age * 1.5:.1f} hours")
        
        # Conviction threshold
        if big_winners.get("avg_conviction", 0) > 7:
            winner_conv = big_winners["avg_conviction"]
            recommendations.append(f"RAISE AI threshold to {winner_conv:.1f} (current winners averaged this)")
        
        # Overall performance recommendations
        total_signals = sum(group.get("count", 0) for group in analysis.values())
        profitable_signals = big_winners.get("count", 0) + winners.get("count", 0)
        
        if total_signals > 0:
            win_rate = (profitable_signals / total_signals) * 100
            
            if win_rate < 35:
                recommendations.append("WIN RATE TOO LOW (< 35%): Tighten ALL filters significantly")
            elif win_rate > 65:
                recommendations.append("WIN RATE HIGH (> 65%): Can afford to relax filters for more volume")
        
        return recommendations
    
    def save_complete_analysis(self, performance_data: Dict, analysis: Dict, patterns: List[str], recommendations: List[str]) -> str:
        """Save complete analysis"""
        
        complete_data = {
            "timestamp": datetime.now().isoformat(),
            "summary": {
                "total_signals": performance_data.get("total_signals", 0),
                "successful_recoveries": performance_data.get("successful_recoveries", 0),
                "average_roi": performance_data.get("average_roi", 0),
                "best_roi": performance_data.get("best_roi", 0),
                "worst_roi": performance_data.get("worst_roi", 0)
            },
            "detailed_analysis": analysis,
            "winning_patterns": patterns,
            "actionable_recommendations": recommendations,
            "learning_status": "COMPLETE",
            "next_steps": [
                "Implement recommended filter changes",
                "Monitor performance with new settings", 
                "Repeat learning cycle in 24-48 hours"
            ]
        }
        
        try:
            os.makedirs("ai_learning", exist_ok=True)
            
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"complete_analysis_{timestamp}.json"
            filepath = f"ai_learning/{filename}"
            
            with open(filepath, 'w') as f:
                json.dump(complete_data, f, indent=2)
            
            logger.info(f"💾 Saved complete analysis to {filepath}")
            return filepath
            
        except Exception as e:
            logger.error(f"Error saving analysis: {e}")
            return ""
    
    def run_complete_analysis(self) -> Dict[str, Any]:
        """Run complete AI learning analysis"""
        
        logger.info("🧠 Starting complete AI learning analysis...")
        
        # Load performance data
        performance_data = self.load_performance_data()
        if not performance_data:
            return {}
        
        signals = performance_data.get("signals_with_roi", [])
        if not signals:
            logger.error("❌ No signals with ROI data found")
            return {}
        
        # Deep analysis
        analysis = self.analyze_winners_vs_losers(signals)
        
        # Find patterns
        patterns = self.find_winning_patterns(analysis)
        
        # Generate recommendations
        recommendations = self.generate_actionable_recommendations(analysis, patterns)
        
        # Save everything
        self.save_complete_analysis(performance_data, analysis, patterns, recommendations)
        
        return {
            "performance_data": performance_data,
            "analysis": analysis,
            "patterns": patterns,
            "recommendations": recommendations
        }

def main():
    """Run complete AI learning analysis"""
    
    ai_learning = CompleteAILearning()
    results = ai_learning.run_complete_analysis()
    
    if results:
        perf = results["performance_data"]
        analysis = results["analysis"]
        patterns = results["patterns"]
        recommendations = results["recommendations"]
        
        print(f"\n🧠 COMPLETE AI LEARNING ANALYSIS")
        print(f"📊 Analyzed {perf['total_signals']} signals")
        print(f"📈 Average ROI: {perf['average_roi']:+.1f}%")
        print(f"🏆 Best: {perf['best_roi']:+.1f}% | 💸 Worst: {perf['worst_roi']:+.1f}%")
        
        print(f"\n📊 PERFORMANCE BREAKDOWN:")
        for group_name, group_data in analysis.items():
            if group_data.get("count", 0) > 0:
                print(f"   {group_data['name']}: {group_data['count']} signals ({group_data['avg_roi']:+.1f}% avg ROI)")
        
        if patterns:
            print(f"\n🔍 WINNING PATTERNS DISCOVERED:")
            for pattern in patterns:
                print(f"   • {pattern}")
        
        if recommendations:
            print(f"\n🎯 ACTIONABLE RECOMMENDATIONS:")
            for rec in recommendations:
                print(f"   • {rec}")
        
        print(f"\n✅ Learning complete - data saved for future improvement!")
        
    else:
        print("❌ AI learning failed")

if __name__ == "__main__":
    main()