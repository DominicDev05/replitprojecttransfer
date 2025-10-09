#!/usr/bin/env python3
"""
Check for duplicate token entries in AI learning database
"""

import json
import os
from collections import defaultdict

def check_duplicates():
    """Check for duplicate tokens in buy_outcomes.json"""
    
    # Load buy_outcomes
    buy_outcomes_path = 'ai_learning/buy_outcomes.json'
    
    if not os.path.exists(buy_outcomes_path):
        print(f"❌ File not found: {buy_outcomes_path}")
        return
    
    with open(buy_outcomes_path, 'r') as f:
        outcomes = json.load(f)
    
    print(f"📊 Loaded {len(outcomes)} total entries from buy_outcomes.json\n")
    
    # Track duplicates by token address
    token_addresses = defaultdict(list)
    
    for i, outcome in enumerate(outcomes):
        address = outcome.get('token_address', 'unknown')
        token_addresses[address].append({
            'index': i,
            'name': outcome.get('token_name', 'Unknown'),
            'symbol': outcome.get('token_symbol', 'Unknown'),
            'entry_time': outcome.get('entry_time', 0),
            'roi': outcome.get('final_roi_pct', 0),
            'tier': outcome.get('outcome_tier', 'UNKNOWN')
        })
    
    # Find duplicates
    duplicates = {addr: entries for addr, entries in token_addresses.items() if len(entries) > 1}
    
    if duplicates:
        print(f"⚠️ FOUND {len(duplicates)} DUPLICATE TOKEN ADDRESSES:\n")
        
        total_duplicate_entries = 0
        for address, entries in duplicates.items():
            print(f"🔁 Token: {entries[0]['name']} ({entries[0]['symbol']})")
            print(f"   Address: {address}")
            print(f"   Duplicate entries: {len(entries)}")
            for entry in entries:
                print(f"      - Index {entry['index']}: ROI {entry['roi']:.1f}%, Tier: {entry['tier']}")
            print()
            total_duplicate_entries += len(entries) - 1
        
        print(f"📊 Summary:")
        print(f"   Total duplicate addresses: {len(duplicates)}")
        print(f"   Total extra entries: {total_duplicate_entries}")
        print(f"   Clean entries: {len(outcomes) - total_duplicate_entries}")
        
        return duplicates
    else:
        print("✅ NO DUPLICATES FOUND - All token addresses are unique!")
        return None

if __name__ == "__main__":
    check_duplicates()
