#!/usr/bin/env python3
"""
Analyze Production Database - Past 10 Hours
Shows ROI distribution: FAILURES / LOW PERFORMERS / SUCCESSFUL
"""

import os
import psycopg2
from datetime import datetime, timedelta
from collections import defaultdict

def analyze_production_database(hours_back=10, clean_old_data=False):
    """
    Analyze production database for the specified time period
    """
    # Connect to production database
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        print("❌ ERROR: DATABASE_URL not found!")
        return
    
    print(f"{'='*70}")
    print(f"PRODUCTION DATABASE ANALYSIS - PAST {hours_back} HOURS")
    print(f"{'='*70}\n")
    
    try:
        conn = psycopg2.connect(database_url)
        cur = conn.cursor()
        
        # Calculate cutoff time
        cutoff_time = datetime.now() - timedelta(hours=hours_back)
        
        # Get exit signals from the past N hours
        cur.execute("""
            SELECT 
                token_address,
                token_name,
                exit_type,
                exit_roi_pct,
                exit_timestamp
            FROM exit_signals
            WHERE exit_timestamp >= %s
            ORDER BY exit_timestamp DESC
        """, (cutoff_time,))
        
        exit_signals = cur.fetchall()
        
        if not exit_signals:
            print(f"⚠️  NO DATA found in the past {hours_back} hours!")
            print(f"   Cutoff time: {cutoff_time}")
            print(f"   Current time: {datetime.now()}")
            
            # Check when the last signal was
            cur.execute("SELECT MAX(exit_timestamp) FROM exit_signals")
            last_signal = cur.fetchone()[0]
            if last_signal:
                hours_ago = (datetime.now() - last_signal.replace(tzinfo=None)).total_seconds() / 3600
                print(f"   Last signal: {last_signal} ({hours_ago:.1f} hours ago)")
            
            conn.close()
            return
        
        # Analyze ROI distribution by unique token (take final exit ROI)
        token_roi_map = {}  # token_address -> final ROI
        
        for token_addr, token_name, exit_type, roi_pct, exit_ts in exit_signals:
            # Track the latest (most recent) ROI for each token
            if token_addr not in token_roi_map:
                token_roi_map[token_addr] = {
                    'name': token_name,
                    'roi': roi_pct,
                    'exit_type': exit_type,
                    'timestamp': exit_ts
                }
            else:
                # Update if this is a later exit
                if exit_ts > token_roi_map[token_addr]['timestamp']:
                    token_roi_map[token_addr]['roi'] = roi_pct
                    token_roi_map[token_addr]['exit_type'] = exit_type
                    token_roi_map[token_addr]['timestamp'] = exit_ts
        
        # Classify into 3 tiers
        failures = []
        low_performers = []
        successful = []
        
        for token_addr, data in token_roi_map.items():
            roi = data['roi']
            if roi < 0:
                failures.append(data)
            elif roi < 60:  # USER TARGET: 60%+
                low_performers.append(data)
            else:
                successful.append(data)
        
        total_tokens = len(token_roi_map)
        
        # Calculate averages
        avg_failure_roi = sum(d['roi'] for d in failures) / len(failures) if failures else 0
        avg_low_roi = sum(d['roi'] for d in low_performers) / len(low_performers) if low_performers else 0
        avg_success_roi = sum(d['roi'] for d in successful) / len(successful) if successful else 0
        
        # Display results
        print(f"📊 PAST {hours_back} HOURS ANALYSIS")
        print(f"   Time range: {cutoff_time.strftime('%Y-%m-%d %H:%M')} to {datetime.now().strftime('%Y-%m-%d %H:%M')}")
        print(f"   Total exit signals: {len(exit_signals)}")
        print(f"   Unique tokens: {total_tokens}")
        print()
        
        print(f"{'='*70}")
        print("ROI DISTRIBUTION (BY UNIQUE TOKEN)")
        print(f"{'='*70}")
        print(f"❌ FAILURES (< 0%):        {len(failures):3d} tokens ({len(failures)/total_tokens*100:.1f}%) | Avg: {avg_failure_roi:+6.1f}% ROI")
        print(f"⚠️  LOW PERFORMERS (0-60%): {len(low_performers):3d} tokens ({len(low_performers)/total_tokens*100:.1f}%) | Avg: {avg_low_roi:+6.1f}% ROI")
        print(f"✅ SUCCESSFUL (60%+):      {len(successful):3d} tokens ({len(successful)/total_tokens*100:.1f}%) | Avg: {avg_success_roi:+6.1f}% ROI")
        print("━" * 70)
        print(f"TOTAL UNIQUE TOKENS:       {total_tokens:3d}")
        print()
        
        # Show successful tokens
        if successful:
            print(f"{'='*70}")
            print(f"✅ SUCCESSFUL TOKENS (60%+ ROI)")
            print(f"{'='*70}")
            for i, data in enumerate(sorted(successful, key=lambda x: x['roi'], reverse=True), 1):
                print(f"{i:2d}. {data['name'][:25]:25s} {data['roi']:+7.1f}% ROI | {data['exit_type']:12s} | {data['timestamp'].strftime('%H:%M:%S')}")
            print()
        
        # Show low performers
        if low_performers:
            print(f"{'='*70}")
            print(f"⚠️  LOW PERFORMERS (0-60% ROI) - Profitable but below target")
            print(f"{'='*70}")
            for i, data in enumerate(sorted(low_performers, key=lambda x: x['roi'], reverse=True)[:10], 1):
                print(f"{i:2d}. {data['name'][:25]:25s} {data['roi']:+7.1f}% ROI | {data['exit_type']:12s} | {data['timestamp'].strftime('%H:%M:%S')}")
            if len(low_performers) > 10:
                print(f"   ... and {len(low_performers) - 10} more")
            print()
        
        # Show worst failures
        if failures:
            print(f"{'='*70}")
            print(f"❌ WORST FAILURES (< 0% ROI)")
            print(f"{'='*70}")
            for i, data in enumerate(sorted(failures, key=lambda x: x['roi'])[:10], 1):
                print(f"{i:2d}. {data['name'][:25]:25s} {data['roi']:+7.1f}% ROI | {data['exit_type']:12s} | {data['timestamp'].strftime('%H:%M:%S')}")
            if len(failures) > 10:
                print(f"   ... and {len(failures) - 10} more")
            print()
        
        # Clean old data if requested
        if clean_old_data:
            print(f"\n{'='*70}")
            print(f"🗑️  CLEANING DATA OLDER THAN {hours_back} HOURS")
            print(f"{'='*70}")
            
            # Count what will be deleted
            cur.execute("SELECT COUNT(*) FROM signal_history WHERE signal_timestamp < %s", (cutoff_time,))
            old_signals = cur.fetchone()[0]
            
            cur.execute("SELECT COUNT(*) FROM exit_signals WHERE exit_timestamp < %s", (cutoff_time,))
            old_exits = cur.fetchone()[0]
            
            print(f"   Will delete:")
            print(f"   - {old_signals} old signal_history records")
            print(f"   - {old_exits} old exit_signals records")
            
            response = input("\n   Proceed with deletion? (yes/no): ")
            if response.lower() == 'yes':
                cur.execute("DELETE FROM exit_signals WHERE exit_timestamp < %s", (cutoff_time,))
                cur.execute("DELETE FROM signal_history WHERE signal_timestamp < %s", (cutoff_time,))
                conn.commit()
                print(f"   ✅ Deleted {old_exits} exit signals and {old_signals} signal records")
            else:
                print(f"   ❌ Deletion cancelled")
        
        conn.close()
        print(f"\n{'='*70}")
        print("✅ ANALYSIS COMPLETE")
        print(f"{'='*70}")
        
    except Exception as e:
        print(f"❌ ERROR: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    import sys
    
    # Parse arguments
    hours = 10
    clean = False
    
    if len(sys.argv) > 1:
        try:
            hours = int(sys.argv[1])
        except:
            print("Usage: python analyze_production_db.py [hours_back] [--clean]")
            sys.exit(1)
    
    if "--clean" in sys.argv:
        clean = True
    
    analyze_production_database(hours_back=hours, clean_old_data=clean)
