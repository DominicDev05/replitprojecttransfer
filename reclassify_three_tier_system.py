#!/usr/bin/env python3
"""
3-Tier Classification System with Deduplication
Reclassifies buy outcomes into: Failures (<0%), Normal (0-50%), Successful (50%+)
Removes duplicate token entries (keeps best outcome per unique token address)
"""

import json
import os
from datetime import datetime
from typing import Dict, List, Any

def deduplicate_outcomes(outcomes: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Remove duplicate token entries (same address)
    Keep the BEST outcome for each unique token address
    """
    token_map = {}
    
    for outcome in outcomes:
        address = outcome.get('token_address', '')
        if not address:
            continue
            
        roi = outcome.get('final_roi', 0)
        
        # If token not seen before, add it
        if address not in token_map:
            token_map[address] = outcome
        else:
            # Keep the better outcome (higher ROI)
            existing_roi = token_map[address].get('final_roi', 0)
            if roi > existing_roi:
                token_map[address] = outcome
                print(f"   🔄 Updated {outcome.get('token_symbol')} from {existing_roi:+.1f}% to {roi:+.1f}% ROI")
    
    return list(token_map.values())

def classify_three_tier(outcomes: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """
    Classify outcomes into 3 tiers based on ROI:
    - Failures: ROI < 0%
    - Low Performers: ROI 0-60% (below target - discouraged)
    - Successful: ROI >= 60% (USER GOAL: 60%+)
    """
    failures = []
    normal = []  # Renamed to low_performers in logic, but keep variable name for compatibility
    successful = []
    
    for outcome in outcomes:
        roi = outcome.get('final_roi', 0)
        
        # Add classification field
        if roi < 0:
            outcome['outcome_tier'] = 'FAILURE'
            failures.append(outcome)
        elif roi < 60:  # 🔥 CHANGED FROM 50 TO 60: User wants 60%+ ROI minimum
            outcome['outcome_tier'] = 'LOW_PERFORMER'
            normal.append(outcome)
        else:
            outcome['outcome_tier'] = 'SUCCESSFUL'
            successful.append(outcome)
    
    return {
        'failures': failures,
        'normal': normal,
        'successful': successful
    }

def main():
    print("=" * 70)
    print("3-TIER CLASSIFICATION SYSTEM WITH DEDUPLICATION")
    print("=" * 70)
    
    # Load existing data
    buy_outcomes_file = "ai_learning/buy_outcomes.json"
    with open(buy_outcomes_file, 'r') as f:
        outcomes = json.load(f)
    
    print(f"\n📊 Original data: {len(outcomes)} total entries")
    
    # Step 1: Deduplicate
    print(f"\n🔍 STEP 1: Deduplicating (removing same-token duplicates)...")
    deduplicated = deduplicate_outcomes(outcomes)
    duplicates_removed = len(outcomes) - len(deduplicated)
    print(f"   ✅ Removed {duplicates_removed} duplicate entries")
    print(f"   ✅ Unique tokens: {len(deduplicated)}")
    
    # Step 2: Classify into 3 tiers
    print(f"\n📋 STEP 2: Classifying into 3 tiers...")
    classified = classify_three_tier(deduplicated)
    
    failures = classified['failures']
    normal = classified['normal']
    successful = classified['successful']
    
    print(f"\n{'='*70}")
    print("FINAL 3-TIER DISTRIBUTION (DEDUPLICATED)")
    print(f"{'='*70}")
    print(f"❌ FAILURES (< 0%):           {len(failures):3d} tokens ({len(failures)/len(deduplicated)*100:.1f}%)")
    print(f"⚠️  LOW PERFORMERS (0-60%):    {len(normal):3d} tokens ({len(normal)/len(deduplicated)*100:.1f}%)")
    print(f"✅ SUCCESSFUL (60%+):         {len(successful):3d} tokens ({len(successful)/len(deduplicated)*100:.1f}%)")
    print(f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    print(f"TOTAL UNIQUE TOKENS:      {len(deduplicated):3d}")
    
    # Calculate statistics
    if failures:
        avg_failure_roi = sum(o['final_roi'] for o in failures) / len(failures)
        print(f"\n❌ Failures avg ROI: {avg_failure_roi:.1f}%")
    
    if normal:
        avg_normal_roi = sum(o['final_roi'] for o in normal) / len(normal)
        print(f"⚠️  Low Performers avg ROI: {avg_normal_roi:.1f}%")
    
    if successful:
        avg_successful_roi = sum(o['final_roi'] for o in successful) / len(successful)
        print(f"✅ Successful avg ROI: {avg_successful_roi:.1f}%")
    
    # Show successful tokens
    print(f"\n{'='*70}")
    print(f"SUCCESSFUL TOKENS (60%+ ROI) - USER TARGET PATTERNS")
    print(f"{'='*70}")
    for i, outcome in enumerate(sorted(successful, key=lambda x: x['final_roi'], reverse=True), 1):
        symbol = outcome.get('token_symbol', 'Unknown')
        roi = outcome.get('final_roi', 0)
        mc = outcome.get('entry_market_cap', 0)
        print(f"{i:2d}. {symbol:12s} {roi:+6.1f}% ROI | Entry MC: ${mc:,.0f}")
    
    # Create backup
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_file = f"ai_learning/snapshots/buy_outcomes_before_3tier_{timestamp}.json"
    os.makedirs("ai_learning/snapshots", exist_ok=True)
    
    with open(backup_file, 'w') as f:
        json.dump(outcomes, f, indent=2)
    print(f"\n💾 Backup saved: {backup_file}")
    
    # Save deduplicated data back to main file
    with open(buy_outcomes_file, 'w') as f:
        json.dump(deduplicated, f, indent=2)
    print(f"✅ Saved deduplicated data to: {buy_outcomes_file}")
    
    # Save tier-specific files for AI learning
    with open("ai_learning/failures.json", 'w') as f:
        json.dump(failures, f, indent=2)
    
    with open("ai_learning/normal_outcomes.json", 'w') as f:
        json.dump(normal, f, indent=2)
    
    with open("ai_learning/successful_outcomes.json", 'w') as f:
        json.dump(successful, f, indent=2)
    
    print(f"\n📁 Created tier-specific files:")
    print(f"   - ai_learning/failures.json")
    print(f"   - ai_learning/normal_outcomes.json")
    print(f"   - ai_learning/successful_outcomes.json")
    
    print(f"\n{'='*70}")
    print("✅ 3-TIER RECLASSIFICATION COMPLETE!")
    print(f"{'='*70}")

if __name__ == "__main__":
    main()
