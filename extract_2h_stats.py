#!/usr/bin/env python3
"""
Extract pipeline statistics for the past 2 hours
"""
import json
from datetime import datetime, timedelta
import re

def extract_2h_pipeline_stats():
    # Calculate 2-hour window
    now = datetime.utcnow()
    window_start = now - timedelta(hours=2)
    
    print(f"📊 PIPELINE STATISTICS (Last 2 Hours)")
    print(f"⏰ Time Window: {window_start.strftime('%H:%M')} - {now.strftime('%H:%M')} UTC")
    print("=" * 60)
    
    # Track rejections by stage
    rejections_by_stage = {}
    tokens_processed = set()
    total_discovered = 0
    
    # Read rejection data for today
    try:
        with open('rejection_data/rejections_2025-09-15.json', 'r') as f:
            for line_num, line in enumerate(f):
                if not line.strip():
                    continue
                try:
                    data = json.loads(line.strip())
                    
                    # Parse timestamp
                    timestamp_str = data.get('timestamp', '')
                    if 'T' in timestamp_str:
                        timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
                        if timestamp.tzinfo:
                            timestamp = timestamp.replace(tzinfo=None)
                    else:
                        continue
                    
                    # Check if within 2-hour window
                    if timestamp >= window_start and timestamp <= now:
                        stage = data.get('rejection_stage', 'UNKNOWN')
                        token = data.get('token_address', '')
                        
                        # Track unique tokens processed
                        tokens_processed.add(token)
                        
                        # Count rejections by stage (deduplicate)
                        key = f"{token}:{stage}"
                        if key not in rejections_by_stage:
                            rejections_by_stage[key] = {
                                'stage': stage,
                                'token': token,
                                'reason': data.get('rejection_reason', ''),
                                'timestamp': timestamp
                            }
                        
                except json.JSONDecodeError:
                    continue
                except Exception as e:
                    continue
    except FileNotFoundError:
        print("❌ No rejection data found for today")
        return
    
    # Count rejections per stage
    stage_counts = {}
    for entry in rejections_by_stage.values():
        stage = entry['stage']
        stage_counts[stage] = stage_counts.get(stage, 0) + 1
    
    # Extract discovery stats from logs
    try:
        with open('/tmp/logs/Start_application_20250915_162005_912.log', 'r') as f:
            content = f.read()
            
            # Find discovery cycles in the past 2 hours
            pattern = r'(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}),\d+ - solana_tracker_discovery - INFO - Successfully fetched (\d+) tokens'
            matches = re.findall(pattern, content)
            
            discovery_count = 0
            for timestamp_str, count in matches:
                try:
                    timestamp = datetime.strptime(timestamp_str, '%Y-%m-%d %H:%M:%S')
                    if timestamp >= window_start and timestamp <= now:
                        discovery_count += int(count)
                except:
                    continue
            
            total_discovered = discovery_count
    except Exception as e:
        print(f"Warning: Could not read log file: {e}")
    
    # Pipeline stages in order
    pipeline_stages = [
        'DISCOVERY',
        'DEXSCREENER_VERIFICATION', 
        'CHART_FILTER',
        'VOLUME_ANALYSIS', 
        'MARKET_VALIDATION',
        'SECURITY_VERIFICATION',
        'SOCIAL_VERIFICATION',
        'AI_ANALYSIS',
        'CONVICTION',
        'TELEGRAM'
    ]
    
    print(f"🔍 DISCOVERY STAGE:")
    print(f"   ✅ Total tokens discovered: {total_discovered}")
    print(f"   🔄 Unique tokens processed: {len(tokens_processed)}")
    print()
    
    print("📊 PIPELINE STAGE BREAKDOWN:")
    tokens_remaining = total_discovered
    
    for stage in pipeline_stages:
        failed = stage_counts.get(stage, 0)
        if stage == 'DISCOVERY':
            passed = total_discovered
            print(f"   {stage:<25} ✅ {passed:>3} passed  ❌ {0:>3} failed")
        else:
            passed = max(0, tokens_remaining - failed)
            tokens_remaining = passed
            if failed > 0 or passed > 0:
                print(f"   {stage:<25} ✅ {passed:>3} passed  ❌ {failed:>3} failed")
    
    print()
    print("🚨 TOP REJECTION REASONS:")
    reasons = {}
    for entry in rejections_by_stage.values():
        reason = entry['reason'][:50] + "..." if len(entry['reason']) > 50 else entry['reason']
        reasons[reason] = reasons.get(reason, 0) + 1
    
    for reason, count in sorted(reasons.items(), key=lambda x: x[1], reverse=True)[:5]:
        print(f"   • {reason} ({count}x)")
    
    print()
    print("⚡ RECENT ACTIVITY:")
    # Show most recent entries
    recent_entries = sorted(rejections_by_stage.values(), key=lambda x: x['timestamp'], reverse=True)[:3]
    for entry in recent_entries:
        time_str = entry['timestamp'].strftime('%H:%M:%S')
        print(f"   {time_str} - {entry['stage']}: {entry['reason'][:40]}...")

if __name__ == "__main__":
    extract_2h_pipeline_stats()