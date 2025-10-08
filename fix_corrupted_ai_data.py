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
    """Reclassify outcome with correct profitability logic AND fix learning_roi"""
    final_roi = outcome.get("final_roi", 0)
    max_roi = outcome.get("max_roi", 0)
    exit_reason = outcome.get("exit_reason", "")
    
    # TRUE failures (rug pulls) - BUT ONLY IF ROI IS NEGATIVE
    # If ROI is positive despite "rug_pull" label, trust the ROI (data corruption)
    if exit_reason in ["rug_pull", "liquidity_removed", "token_dead"] and final_roi < 0:
        is_profitable = False
        reason = "rug_pull"
        learning_roi = final_roi  # Use actual ROI for learning (negative)
    # SIMPLE PROFITABILITY (based on ROI)
    elif final_roi >= 30:
        is_profitable = True
        reason = f"profitable_{final_roi:.0f}%"
        learning_roi = final_roi  # 🔧 FIX: Use ACTUAL positive ROI
    elif final_roi >= 10:
        is_profitable = True
        reason = f"modest_profit_{final_roi:.0f}%"
        learning_roi = final_roi  # 🔧 FIX: Use ACTUAL positive ROI
    elif final_roi <= -20:
        is_profitable = False
        reason = f"loss_{final_roi:.0f}%"
        learning_roi = final_roi  # Use actual negative ROI
    else:
        # Marginal (-20 to +10)
        is_profitable = False
        reason = f"marginal_{final_roi:.0f}%"
        learning_roi = final_roi
    
    # Also fix was_major_loss flag
    was_major_loss = final_roi <= -50
    was_10x_plus = max_roi >= 1000
    
    return {
        "is_profitable": is_profitable,
        "learning_roi": learning_roi,
        "was_major_loss": was_major_loss,
        "was_10x_plus": was_10x_plus,
        "reason": reason
    }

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
    learning_roi_fixed = 0
    
    for outcome in outcomes:
        old_profitable = outcome.get("was_profitable", False)
        old_learning_roi = outcome.get("learning_roi", outcome.get("final_roi", 0))
        
        # Get new classification
        classification = reclassify_outcome(outcome)
        new_profitable = classification["is_profitable"]
        new_learning_roi = classification["learning_roi"]
        new_was_major_loss = classification["was_major_loss"]
        new_was_10x_plus = classification["was_10x_plus"]
        reason = classification["reason"]
        
        # Track changes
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
        
        # Track learning_roi fixes
        if old_learning_roi != new_learning_roi and abs(old_learning_roi - new_learning_roi) > 1:
            learning_roi_fixed += 1
            symbol = outcome.get("token_symbol", "Unknown")
            print(f"🔧 FIXED learning_roi: {symbol} from {old_learning_roi:.0f}% → {new_learning_roi:.0f}%")
        
        # Update ALL fields
        outcome["was_profitable"] = new_profitable
        outcome["learning_roi"] = new_learning_roi
        outcome["was_major_loss"] = new_was_major_loss
        outcome["was_10x_plus"] = new_was_10x_plus
        outcome["reclassification_reason"] = reason
        outcome["reclassified_at"] = datetime.now().isoformat()
    
    # Save fixed data
    with open(outcomes_file, 'w') as f:
        json.dump(outcomes, f, indent=2, default=str)
    
    print(f"\n📊 RECLASSIFICATION COMPLETE:")
    print(f"   Total outcomes: {len(outcomes)}")
    print(f"   Profitability changed: {changed_count}")
    print(f"   ✅ Now profitable: {profitable_fixed}")
    print(f"   ❌ Now unprofitable: {unprofitable_fixed}")
    print(f"   🔧 Learning ROI fixed: {learning_roi_fixed}")
    
    # Final stats
    total_profitable = sum(1 for o in outcomes if o.get("was_profitable"))
    total_unprofitable = sum(1 for o in outcomes if not o.get("was_profitable"))
    avg_learning_roi_profitable = sum(o.get("learning_roi", 0) for o in outcomes if o.get("was_profitable")) / max(total_profitable, 1)
    avg_learning_roi_unprofitable = sum(o.get("learning_roi", 0) for o in outcomes if not o.get("was_profitable")) / max(total_unprofitable, 1)
    
    print(f"\n📈 FINAL STATS:")
    print(f"   Profitable: {total_profitable} ({total_profitable/len(outcomes)*100:.1f}%) - Avg learning ROI: {avg_learning_roi_profitable:.1f}%")
    print(f"   Unprofitable: {total_unprofitable} ({total_unprofitable/len(outcomes)*100:.1f}%) - Avg learning ROI: {avg_learning_roi_unprofitable:.1f}%")

if __name__ == "__main__":
    main()
