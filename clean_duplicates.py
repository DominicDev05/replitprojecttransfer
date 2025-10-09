#!/usr/bin/env python3
"""
Clean duplicate token entries from AI learning database
Keeps the most complete entry (with tier info) and removes duplicates
"""

import json
import os
from collections import defaultdict
from datetime import datetime

def clean_duplicates():
    """Remove duplicate tokens, keeping the most complete entry"""
    
    # Load buy_outcomes
    buy_outcomes_path = 'ai_learning/buy_outcomes.json'
    
    if not os.path.exists(buy_outcomes_path):
        print(f"❌ File not found: {buy_outcomes_path}")
        return
    
    with open(buy_outcomes_path, 'r') as f:
        outcomes = json.load(f)
    
    print(f"📊 Loaded {len(outcomes)} total entries from buy_outcomes.json\n")
    
    # Create backup
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = f'ai_learning/buy_outcomes_backup_before_dedup_{timestamp}.json'
    with open(backup_path, 'w') as f:
        json.dump(outcomes, f, indent=2)
    print(f"💾 Backup created: {backup_path}\n")
    
    # Group by token address
    token_groups = defaultdict(list)
    
    for i, outcome in enumerate(outcomes):
        address = outcome.get('token_address', 'unknown')
        token_groups[address].append({
            'index': i,
            'data': outcome
        })
    
    # Build clean list (keep best entry per token)
    clean_outcomes = []
    removed_count = 0
    
    for address, entries in token_groups.items():
        if len(entries) == 1:
            # No duplicates, keep it
            clean_outcomes.append(entries[0]['data'])
        else:
            # Duplicates found - keep the best one
            print(f"🔁 Processing duplicates for {entries[0]['data'].get('token_name', 'Unknown')} ({address[:8]}...)")
            print(f"   Found {len(entries)} entries")
            
            # Priority: Keep entry with known tier (not UNKNOWN), then most recent
            tier_priority = {'SUCCESSFUL': 3, 'NORMAL': 2, 'FAILURE': 1, 'UNKNOWN': 0}
            
            best_entry = max(entries, key=lambda e: (
                tier_priority.get(e['data'].get('outcome_tier', 'UNKNOWN'), 0),
                e['data'].get('entry_time', 0)
            ))
            
            clean_outcomes.append(best_entry['data'])
            removed_count += len(entries) - 1
            
            tier = best_entry['data'].get('outcome_tier', 'UNKNOWN')
            print(f"   ✅ Kept: Index {best_entry['index']}, Tier: {tier}")
            print(f"   🗑️ Removed: {len(entries) - 1} duplicate(s)\n")
    
    # Sort by entry time
    clean_outcomes.sort(key=lambda x: x.get('entry_time', 0))
    
    # Save cleaned data
    with open(buy_outcomes_path, 'w') as f:
        json.dump(clean_outcomes, f, indent=2)
    
    print(f"✅ CLEANUP COMPLETE!")
    print(f"   Before: {len(outcomes)} entries")
    print(f"   After: {len(clean_outcomes)} entries")
    print(f"   Removed: {removed_count} duplicates")
    print(f"   Backup: {backup_path}")
    
    # Regenerate tier files
    print(f"\n🔄 Regenerating tier files from cleaned data...")
    failures = [o for o in clean_outcomes if o.get('outcome_tier') == 'FAILURE']
    normal = [o for o in clean_outcomes if o.get('outcome_tier') == 'NORMAL']
    successful = [o for o in clean_outcomes if o.get('outcome_tier') == 'SUCCESSFUL']
    
    with open('ai_learning/failures.json', 'w') as f:
        json.dump(failures, f, indent=2)
    print(f"   ✅ failures.json: {len(failures)} entries")
    
    with open('ai_learning/normal_outcomes.json', 'w') as f:
        json.dump(normal, f, indent=2)
    print(f"   ✅ normal_outcomes.json: {len(normal)} entries")
    
    with open('ai_learning/successful_outcomes.json', 'w') as f:
        json.dump(successful, f, indent=2)
    print(f"   ✅ successful_outcomes.json: {len(successful)} entries")

if __name__ == "__main__":
    clean_duplicates()
