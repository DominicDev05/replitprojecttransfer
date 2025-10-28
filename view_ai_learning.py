#!/usr/bin/env python3
"""
View AI Learning Progress - Real-time visibility into what your trading bot AI has learned

This script shows:
1. How many exit signals the AI has learned from
2. Win rate and outcome breakdown
3. Average ROI performance
4. Opportunity analysis (did AI exit too early?)
5. Latest exit signal details

Run this anytime to see your AI getting smarter!
"""

from production_logger import get_ai_learning_stats
from models import app, db, ExitSignal
import json

def main():
    print("\n" + "="*80)
    print("🧠 AI LEARNING DASHBOARD")
    print("="*80)
    
    # Get AI learning statistics
    stats = get_ai_learning_stats()
    
    if 'error' in stats:
        print(f"\n❌ Error: {stats['error']}")
        return
    
    if stats['total_exits'] == 0:
        print("\n📭 No exit signals yet")
        print("💡 The AI will start learning after the first TP/SELL signal is sent")
        print("   Once signals start coming in, you'll see:")
        print("   - Win rate and outcome breakdown")
        print("   - Average ROI performance")
        print("   - Pattern learning insights")
        return
    
    # Display statistics
    print(f"\n📊 LEARNING PROGRESS")
    print(f"  Total exits analyzed: {stats['total_exits']}")
    print(f"  Win rate: {stats['win_rate']}%")
    print(f"  {stats['message']}")
    
    print(f"\n🎯 OUTCOME BREAKDOWN")
    print(f"  ✅ Wins (>20% ROI): {stats['outcomes']['wins']}")
    print(f"  ⚖️  Breakeven (0-20%): {stats['outcomes']['breakeven']}")
    print(f"  ❌ Losses (<0%): {stats['outcomes']['losses']}")
    
    print(f"\n🚪 EXIT TYPE DISTRIBUTION")
    print(f"  📈 Take Profits: {stats['exit_types']['take_profits']}")
    print(f"  🛑 Sells: {stats['exit_types']['sells']}")
    
    print(f"\n💰 PERFORMANCE METRICS")
    print(f"  Average ROI at exit: {stats['performance']['avg_roi_at_exit']}%")
    print(f"  Average max ROI potential: {stats['performance']['avg_max_roi_potential']}%")
    print(f"  Average opportunity missed: {stats['performance']['avg_opportunity_missed']}%")
    
    if stats['latest_exit']['token']:
        print(f"\n🕐 LATEST EXIT LEARNED")
        print(f"  Token: {stats['latest_exit']['token']}")
        print(f"  Exit type: {stats['latest_exit']['exit_type']}")
        print(f"  ROI: {stats['latest_exit']['roi']}%")
        print(f"  Timestamp: {stats['latest_exit']['timestamp']}")
    
    # Show detailed learning insights
    print(f"\n🎓 AI LEARNING INSIGHTS")
    with app.app_context():
        # Get recent exits to show learning patterns
        recent_exits = ExitSignal.query.order_by(ExitSignal.exit_timestamp.desc()).limit(5).all()
        
        if recent_exits:
            print(f"\n  Last 5 exits the AI learned from:")
            for i, exit_signal in enumerate(recent_exits, 1):
                outcome_emoji = "✅" if exit_signal.outcome_category == "WIN" else "⚖️" if exit_signal.outcome_category == "BREAKEVEN" else "❌"
                print(f"\n  {i}. {outcome_emoji} {exit_signal.token_symbol} ({exit_signal.exit_type})")
                print(f"     ROI: {exit_signal.exit_roi_pct:.1f}% (max: {exit_signal.max_roi_pct:.1f}%)")
                print(f"     Held: {exit_signal.hours_held:.1f}h | Outcome: {exit_signal.outcome_category}")
                if exit_signal.ai_exit_reasoning:
                    print(f"     AI reasoning: {exit_signal.ai_exit_reasoning[:100]}...")
        
        # Show AI pattern learning
        print(f"\n  🔍 Pattern Analysis:")
        wins_with_patterns = ExitSignal.query.filter(
            ExitSignal.outcome_category == 'WIN',
            ExitSignal.chart_pattern.isnot(None)
        ).count()
        
        losses_with_patterns = ExitSignal.query.filter(
            ExitSignal.outcome_category == 'LOSS',
            ExitSignal.chart_pattern.isnot(None)
        ).count()
        
        print(f"     Chart patterns on wins: {wins_with_patterns}")
        print(f"     Chart patterns on losses: {losses_with_patterns}")
        print(f"     → AI uses these patterns to predict reversal points")
    
    print("\n" + "="*80)
    print("✨ Your AI is continuously learning from every exit to make better decisions!")
    print("   Run this script anytime to see the latest learning progress.")
    print("="*80 + "\n")

if __name__ == "__main__":
    main()
