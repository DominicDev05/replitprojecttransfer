#!/usr/bin/env python3
"""
🔧 FIX CORRUPTED AI LEARNING DATA
================================
This script reclassifies all buy outcomes using the CORRECTED logic:
- +30% ROI or higher = PROFITABLE (regardless of security flags)
- -20% ROI or worse = UNPROFITABLE
- Simple, based on ACTUAL ROI
"""

import json
import os
from datetime import datetime

def reclassify_outcome(outcome):
    """Reclassify outcome with correct profitability logic"""
    final_roi = outcome.get("final_roi", 0)
    max_roi = outcome.get("max_roi", 0)
    exit_reason = outcome.get("exit_reason", "")
    
    # TRUE failures (rug pulls)
    if exit_reason in ["rug_pull", "liquidity_removed", "token_dead"]:
        return False, "rug_pull"
    
    # SIMPLE PROFITABILITY (based on ROI)
    if final_roi >= 30:
        return True, f"profitable_{final_roi:.0f}%"
    elif final_roi >= 10:
        return True, f"modest_profit_{final_roi:.0f}%"
    elif final_roi <= -20:
        return False, f"loss_{final_roi:.0f}%"
    else:
        # Marginal (-20 to +10)
        return False, f"marginal_{final_roi:.0f}%"

def main():
    outcomes_file = "ai_learning/buy_outcomes.json"
    
    # Load outcomes
    with open(outcomes_file, 'r') as f:
        outcomes = json.load(f)
    
    print(f"📊 Loaded {len(outcomes)} outcomes")
    
    # Backup original
    backup_file = f"ai_learning/buy_outcomes_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(backup_file, 'w') as f:
        json.dump(outcomes, f, indent=2)
    print(f"💾 Backed up to: {backup_file}")
    
    # Reclassify
    changed_count = 0
    profitable_fixed = 0
    unprofitable_fixed = 0
    
    for outcome in outcomes:
        old_profitable = outcome.get("was_profitable", False)
        new_profitable, reason = reclassify_outcome(outcome)
        
        if old_profitable != new_profitable:
            changed_count += 1
            symbol = outcome.get("token_symbol", "Unknown")
            roi = outcome.get("final_roi", 0)
            
            if new_profitable and not old_profitable:
                profitable_fixed += 1
                print(f"✅ FIXED: {symbol} with +{roi:.0f}% ROI now PROFITABLE (was: unprofitable)")
            elif not new_profitable and old_profitable:
                unprofitable_fixed += 1
                print(f"❌ FIXED: {symbol} with {roi:.0f}% ROI now UNPROFITABLE (was: profitable)")
            
            # Update
            outcome["was_profitable"] = new_profitable
            outcome["reclassification_reason"] = reason
            outcome["reclassified_at"] = datetime.now().isoformat()
    
    # Save fixed data
    with open(outcomes_file, 'w') as f:
        json.dump(outcomes, f, indent=2, default=str)
    
    print(f"\n📊 RECLASSIFICATION COMPLETE:")
    print(f"   Total outcomes: {len(outcomes)}")
    print(f"   Changed: {changed_count}")
    print(f"   ✅ Now profitable: {profitable_fixed}")
    print(f"   ❌ Now unprofitable: {unprofitable_fixed}")
    
    # Final stats
    total_profitable = sum(1 for o in outcomes if o.get("was_profitable"))
    total_unprofitable = sum(1 for o in outcomes if not o.get("was_profitable"))
    
    print(f"\n📈 FINAL STATS:")
    print(f"   Profitable: {total_profitable} ({total_profitable/len(outcomes)*100:.1f}%)")
    print(f"   Unprofitable: {total_unprofitable} ({total_unprofitable/len(outcomes)*100:.1f}%)")

if __name__ == "__main__":
    main()
