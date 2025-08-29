#!/usr/bin/env python3
"""
Migrate Recent Signals to New Tracking System

Move today's signals from the old system to the new signal performance tracker
"""

import json
import os
from datetime import datetime
from signal_performance_tracker import signal_performance_tracker

def migrate_recent_signals():
    """Migrate today's signals to new tracking system"""
    
    print("🔄 MIGRATING RECENT SIGNALS TO NEW TRACKING")
    print("=" * 60)
    
    try:
        # Load main signals file
        if not os.path.exists('tracked_signals.json'):
            print("❌ No tracked_signals.json found")
            return
            
        with open('tracked_signals.json', 'r') as f:
            all_signals = json.load(f)
        
        # Find today's signals (August 29, 2025)
        today_signals = []
        for signal in all_signals:
            timestamp = signal.get('signal_timestamp', '')
            if '2025-08-29' in timestamp:
                today_signals.append(signal)
        
        print(f"📊 Found {len(today_signals)} signals from today")
        
        if not today_signals:
            print("✅ No signals from today to migrate")
            return
        
        # Migrate each signal to new tracking system
        migrated_count = 0
        
        for signal in today_signals:
            try:
                # Convert old format to new format
                token_data = {
                    'name': signal.get('token_name', 'Unknown'),
                    'symbol': signal.get('token_symbol', 'UNKNOWN'),
                    'address': signal.get('token_address', ''),
                    'market_cap': signal.get('market_cap_at_signal', 0),
                    'liquidity': signal.get('liquidity_at_signal', 0),
                    'volume_5min': signal.get('volume_5min_at_signal', 0),
                    'volume_24h': 0,  # Not in old format
                    'price': signal.get('price_at_signal', 0),
                    'age_hours': 0,  # Calculate if needed
                    'social_score': signal.get('social_score', 0),
                    'tweet_count': signal.get('tweet_count', 0),
                    'unique_users': signal.get('unique_users', 0),
                    'avg_engagement': signal.get('avg_engagement', 0),
                    'risk_level': 2,  # Default
                    'chart_trend': 'bullish',  # Assumed
                    'chart_stage': 'growth',  # Assumed
                    'confidence_score': signal.get('confidence_percentage', 83.3)
                }
                
                signal_type = signal.get('signal_type', 'EARLY_ENTRY')
                conviction_score = signal.get('conviction_score', 10)
                
                # Log to new system
                success = signal_performance_tracker.log_signal(token_data, signal_type, conviction_score)
                
                if success:
                    migrated_count += 1
                    token_name = signal.get('token_name', 'Unknown')
                    print(f"   ✅ Migrated: {token_name}")
                else:
                    print(f"   ❌ Failed to migrate: {signal.get('token_name', 'Unknown')}")
                    
            except Exception as e:
                print(f"   ❌ Error migrating signal: {e}")
        
        print(f"\n🎯 MIGRATION COMPLETE:")
        print(f"   Successfully migrated: {migrated_count}/{len(today_signals)} signals")
        print(f"   New tracking system active for future signals")
        
        # Show what was migrated
        if migrated_count > 0:
            print(f"\n📊 Migrated signals can be viewed with:")
            print(f"   python3 view_signal_performance.py today")
            print(f"   python3 view_signal_performance.py recent")
        
    except Exception as e:
        print(f"❌ Migration failed: {e}")

if __name__ == "__main__":
    migrate_recent_signals()