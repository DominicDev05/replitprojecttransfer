#!/usr/bin/env python3
"""
Rejection Data Viewer
Simple tool to analyze token rejection patterns and bottlenecks.
"""

import os
import json
import sys
from datetime import date, timedelta
from collections import Counter
from simple_rejection_tracker import SimpleRejectionTracker

def analyze_rejections(days: int = 1):
    """Analyze rejection data for specified days"""
    
    tracker = SimpleRejectionTracker()
    
    print(f"🔍 REJECTION ANALYSIS - LAST {days} DAY{'S' if days != 1 else ''}")
    print("=" * 60)
    
    # Get comprehensive summary
    summary = tracker.get_rejection_summary(days)
    
    if 'error' in summary:
        print(f"❌ Error: {summary['error']}")
        return
    
    print(f"📊 OVERALL STATISTICS")
    print(f"Total Rejections: {summary['total_rejections']}")
    print(f"Files Analyzed: {len(summary['files_analyzed'])}")
    print()
    
    # Stage breakdown
    print(f"📈 REJECTION BY STAGE")
    stage_breakdown = summary['stage_breakdown']
    if stage_breakdown:
        for stage, count in sorted(stage_breakdown.items(), key=lambda x: x[1], reverse=True):
            percentage = (count / summary['total_rejections']) * 100 if summary['total_rejections'] > 0 else 0
            print(f"  {stage}: {count} ({percentage:.1f}%)")
    else:
        print("  No rejection data found")
    print()
    
    # Pattern analysis
    print(f"🎯 TOP REJECTION PATTERNS")
    patterns = summary['pattern_analysis']
    if patterns:
        for i, pattern in enumerate(patterns[:10], 1):
            print(f"  {i}. {pattern['rejection_pattern']}: {pattern['count']} occurrences")
            print(f"     Avg Market Cap: ${pattern['avg_market_cap']:,.0f}")
            print(f"     Avg Liquidity: ${pattern['avg_liquidity']:,.0f}")
            print(f"     First seen: {pattern['first_seen'][:10]}")
            print()
    else:
        print("  No pattern data available")
    
    # Session stats
    session_stats = summary['session_stats']
    print(f"🤖 SESSION STATISTICS")
    print(f"  Start Time: {session_stats['start_time']}")
    print(f"  Rejections Logged: {session_stats['rejections_logged']}")
    print(f"  Processing Rate: {session_stats['rejections_logged']} rejections logged")

def view_raw_rejections(max_records: int = 20):
    """View raw rejection records"""
    
    today = date.today().isoformat()
    rejection_file = os.path.join("rejection_data", f"rejections_{today}.json")
    
    print(f"📋 RAW REJECTION RECORDS (Last {max_records})")
    print("=" * 60)
    
    if not os.path.exists(rejection_file):
        print(f"❌ No rejection data found for today: {rejection_file}")
        return
    
    records = []
    try:
        with open(rejection_file, 'r') as f:
            for line in f:
                try:
                    records.append(json.loads(line.strip()))
                except:
                    continue
    except Exception as e:
        print(f"❌ Error reading {rejection_file}: {e}")
        return
    
    # Show most recent records
    recent_records = records[-max_records:] if len(records) > max_records else records
    
    for i, record in enumerate(recent_records, 1):
        print(f"{i}. {record['token_name']} ({record['token_symbol']})")
        print(f"   Stage: {record['rejection_stage']}")
        print(f"   Reason: {record['rejection_reason']}")
        print(f"   Market Cap: ${record['market_cap']:,.0f}")
        print(f"   Liquidity: ${record['liquidity']:,.0f}")
        print(f"   Time: {record['timestamp'][:19]}")
        print()

def identify_bottlenecks():
    """Identify main bottlenecks in the system"""
    
    tracker = SimpleRejectionTracker()
    summary = tracker.get_rejection_summary(1)  # Today's data
    
    print(f"🚧 BOTTLENECK ANALYSIS")
    print("=" * 60)
    
    if summary['total_rejections'] == 0:
        print("✅ No rejections logged yet today - system may be functioning well!")
        return
    
    stage_breakdown = summary['stage_breakdown']
    
    # Find biggest bottleneck
    if stage_breakdown:
        biggest_bottleneck = max(stage_breakdown.items(), key=lambda x: x[1])
        percentage = (biggest_bottleneck[1] / summary['total_rejections']) * 100
        
        print(f"🎯 PRIMARY BOTTLENECK: {biggest_bottleneck[0]}")
        print(f"   Rejections: {biggest_bottleneck[1]} ({percentage:.1f}% of all rejections)")
        print()
        
        # Provide recommendations based on bottleneck
        recommendations = {
            'HARD_FILTER': [
                "Consider lowering liquidity threshold if missing good tokens",
                "Review market cap range - might be too restrictive",
                "Check age requirements - viral tokens might be younger"
            ],
            'BOT_VOLUME': [
                "Volume/MC ratio filter is catching artificial volume",
                "This is good protection against bot manipulation",
                "Monitor if any legitimate tokens are being filtered out"
            ],
            'CHART_FILTER': [
                "Chart analysis preventing death spiral signals",
                "Good protection against declining tokens",
                "Monitor if blocking too many legitimate opportunities"
            ],
            'MARKET_VALIDATION': [
                "Real-time market validation failing",
                "Check if DexScreener API issues",
                "Tokens might have stale or incorrect data"
            ]
        }
        
        if biggest_bottleneck[0] in recommendations:
            print("💡 RECOMMENDATIONS:")
            for rec in recommendations[biggest_bottleneck[0]]:
                print(f"   • {rec}")
        print()
    
    # Show efficiency metrics
    total_rejections = summary['total_rejections']
    print(f"📊 EFFICIENCY METRICS:")
    print(f"   Total tokens processed: {total_rejections}")
    print(f"   Tokens reaching each stage:")
    
    # Calculate funnel
    for stage in ['HARD_FILTER', 'BOT_VOLUME', 'CHART_FILTER', 'MARKET_VALIDATION', 'SECURITY', 'SOCIAL']:
        rejected_at_stage = stage_breakdown.get(stage, 0)
        remaining = total_rejections - rejected_at_stage
        print(f"     After {stage}: {remaining} tokens remaining")

if __name__ == "__main__":
    if len(sys.argv) > 1:
        if sys.argv[1] == "raw":
            view_raw_rejections()
        elif sys.argv[1] == "bottlenecks":
            identify_bottlenecks()
        elif sys.argv[1].isdigit():
            analyze_rejections(int(sys.argv[1]))
        else:
            print("Usage: python3 view_rejection_data.py [days|raw|bottlenecks]")
    else:
        analyze_rejections(1)  # Default: today's data