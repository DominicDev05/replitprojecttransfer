#!/usr/bin/env python3
"""
Regenerate tier files from updated buy_outcomes.json
Critical fix: Tier files were stale, causing AI to use outdated pattern matching
"""

import json
import os
from datetime import datetime

def regenerate_tier_files():
    """Regenerate failures.json, normal_outcomes.json, successful_outcomes.json from buy_outcomes.json"""
    
    # Load updated buy_outcomes
    with open('ai_learning/buy_outcomes.json', 'r') as f:
        all_outcomes = json.load(f)
    
    print(f"📊 Loaded {len(all_outcomes)} total outcomes from buy_outcomes.json")
    
    # Separate by tier
    failures = []
    normal = []
    successful = []
    unknown = []
    
    for outcome in all_outcomes:
        tier = outcome.get('outcome_tier', 'UNKNOWN')
        
        if tier == 'FAILURE':
            failures.append(outcome)
        elif tier == 'NORMAL':
            normal.append(outcome)
        elif tier == 'SUCCESSFUL':
            successful.append(outcome)
        else:
            unknown.append(outcome)
    
    print(f"\n📋 Tier Distribution:")
    print(f"  FAILURES: {len(failures)}")
    print(f"  NORMAL: {len(normal)}")
    print(f"  SUCCESSFUL: {len(successful)}")
    print(f"  UNKNOWN: {len(unknown)}")
    
    # Backup old files
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_dir = 'ai_learning/snapshots'
    os.makedirs(backup_dir, exist_ok=True)
    
    for filename in ['failures.json', 'normal_outcomes.json', 'successful_outcomes.json']:
        filepath = f'ai_learning/{filename}'
        if os.path.exists(filepath):
            backup_path = f'{backup_dir}/{filename}.backup_{timestamp}'
            with open(filepath, 'r') as f:
                old_data = json.load(f)
            with open(backup_path, 'w') as f:
                json.dump(old_data, f, indent=2)
            print(f"💾 Backed up {filename} to {backup_path} ({len(old_data)} entries)")
    
    # Write new tier files
    with open('ai_learning/failures.json', 'w') as f:
        json.dump(failures, f, indent=2)
    print(f"\n✅ Created failures.json with {len(failures)} entries")
    
    with open('ai_learning/normal_outcomes.json', 'w') as f:
        json.dump(normal, f, indent=2)
    print(f"✅ Created normal_outcomes.json with {len(normal)} entries")
    
    with open('ai_learning/successful_outcomes.json', 'w') as f:
        json.dump(successful, f, indent=2)
    print(f"✅ Created successful_outcomes.json with {len(successful)} entries")
    
    # Show what changed
    print(f"\n🔄 Changes from old tier files:")
    
    old_failures_path = f'{backup_dir}/failures.json.backup_{timestamp}'
    if os.path.exists(old_failures_path):
        with open(old_failures_path) as f:
            old_failures = json.load(f)
        print(f"  Failures: {len(old_failures)} → {len(failures)} ({len(failures) - len(old_failures):+d})")
    
    old_normal_path = f'{backup_dir}/normal_outcomes.json.backup_{timestamp}'
    if os.path.exists(old_normal_path):
        with open(old_normal_path) as f:
            old_normal = json.load(f)
        print(f"  Normal: {len(old_normal)} → {len(normal)} ({len(normal) - len(old_normal):+d})")
    
    old_successful_path = f'{backup_dir}/successful_outcomes.json.backup_{timestamp}'
    if os.path.exists(old_successful_path):
        with open(old_successful_path) as f:
            old_successful = json.load(f)
        print(f"  Successful: {len(old_successful)} → {len(successful)} ({len(successful) - len(old_successful):+d})")
    
    print(f"\n✅ Tier files regenerated successfully!")
    print(f"🎯 AI will now use UPDATED pattern matching with correct failure patterns")

if __name__ == "__main__":
    regenerate_tier_files()
