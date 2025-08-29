#!/usr/bin/env python3
"""
Signal Performance Viewer

View and analyze buy signal performance data
"""

import sys
import json
import os
from datetime import datetime, timedelta
from signal_performance_tracker import signal_performance_tracker

def main():
    """Main function to view signal performance"""
    
    if len(sys.argv) > 1:
        command = sys.argv[1].lower()
    else:
        command = "today"
    
    print("🚀 SIGNAL PERFORMANCE ANALYSIS")
    print("=" * 60)
    
    if command == "today":
        show_today_signals()
    elif command == "week" or command == "7":
        show_weekly_performance()
    elif command == "summary":
        show_performance_summary()
    elif command == "recent":
        show_recent_signals()
    else:
        show_help()

def show_today_signals():
    """Show today's signals"""
    today = datetime.now().strftime("%Y-%m-%d")
    signals_file = f"signal_performance/signals_{today}.json"
    
    if os.path.exists(signals_file):
        with open(signals_file, 'r') as f:
            signals = json.load(f)
        
        print(f"📊 TODAY'S SIGNALS ({today}):")
        print(f"   Total signals: {len(signals)}")
        
        for i, signal in enumerate(signals, 1):
            name = signal.get('token_name', 'Unknown')
            signal_type = signal.get('signal_type', 'Unknown')
            conviction = signal.get('conviction_score', 0)
            timestamp = signal.get('timestamp', '')[:16]
            
            print(f"   {i}. {name} | {signal_type} | Score: {conviction} | {timestamp}")
    else:
        print(f"❌ No signals found for today ({today})")

def show_weekly_performance():
    """Show weekly performance summary"""
    summary = signal_performance_tracker.get_performance_summary(7)
    
    print("📈 WEEKLY PERFORMANCE SUMMARY:")
    print(f"   Total signals: {summary.get('total_signals', 0)}")
    print(f"   Sniper signals: {summary.get('sniper_signals', 0)}")
    print(f"   Early entry signals: {summary.get('early_entry_signals', 0)}")
    print(f"   Average conviction: {summary.get('avg_conviction_score', 0):.1f}")
    print(f"   Average market cap: ${summary.get('avg_market_cap', 0):,.0f}")
    print(f"   Average social score: {summary.get('avg_social_score', 0):.1f}")
    
    signals_by_day = summary.get('signals_by_day', {})
    if signals_by_day:
        print("\n📅 SIGNALS BY DAY:")
        for date, count in sorted(signals_by_day.items()):
            print(f"   {date}: {count} signals")

def show_recent_signals():
    """Show recent signals with details"""
    signals = signal_performance_tracker.get_recent_signals(7)
    
    print(f"📋 RECENT SIGNALS (last 7 days):")
    print(f"   Total found: {len(signals)}")
    
    for i, signal in enumerate(signals[:10], 1):  # Show top 10
        name = signal.get('token_name', 'Unknown')
        symbol = signal.get('token_symbol', 'Unknown')
        signal_type = signal.get('signal_type', 'Unknown')
        conviction = signal.get('conviction_score', 0)
        market_cap = signal.get('market_cap_at_signal', 0)
        timestamp = signal.get('timestamp', '')[:16]
        
        print(f"\n   {i}. {name} ({symbol})")
        print(f"      Type: {signal_type} | Conviction: {conviction}")
        print(f"      Market Cap: ${market_cap:,.0f}")
        print(f"      Time: {timestamp}")

def show_performance_summary():
    """Show comprehensive performance summary"""
    summary_1d = signal_performance_tracker.get_performance_summary(1)
    summary_7d = signal_performance_tracker.get_performance_summary(7)
    
    print("📊 COMPREHENSIVE PERFORMANCE SUMMARY:")
    print(f"\n📅 TODAY:")
    print(f"   Signals: {summary_1d.get('total_signals', 0)}")
    
    print(f"\n📅 LAST 7 DAYS:")
    print(f"   Total signals: {summary_7d.get('total_signals', 0)}")
    print(f"   Daily average: {summary_7d.get('total_signals', 0) / 7:.1f}")
    print(f"   Sniper vs Early Entry: {summary_7d.get('sniper_signals', 0)} vs {summary_7d.get('early_entry_signals', 0)}")

def show_help():
    """Show help information"""
    print("🔧 USAGE:")
    print("   python3 view_signal_performance.py [command]")
    print("\n📋 COMMANDS:")
    print("   today    - Show today's signals")
    print("   week/7   - Show weekly performance")
    print("   recent   - Show recent signals with details")
    print("   summary  - Show comprehensive summary")

if __name__ == "__main__":
    main()