#!/usr/bin/env python3
"""
Re-evaluate buy_outcomes.json database:
Move tokens with -20%+ drawdown violations from normal/successful to failures
"""

import json
import os
from datetime import datetime

def reclassify_drawdown_violations():
    """Reclassify tokens that violated -20% drawdown rule"""
    
    # Load current outcomes
    outcomes_file = 'ai_learning/buy_outcomes.json'
    with open(outcomes_file, 'r') as f:
        outcomes = json.load(f)
    
    print(f"📊 Loaded {len(outcomes)} total outcomes")
    
    # Create backup
    backup_file = f'ai_learning/snapshots/buy_outcomes_before_drawdown_reclass_{datetime.now().strftime("%Y%m%d_%H%M%S")}.json'
    os.makedirs('ai_learning/snapshots', exist_ok=True)
    with open(backup_file, 'w') as f:
        json.dump(outcomes, f, indent=2)
    print(f"💾 Backup created: {backup_file}")
    
    # Track reclassifications
    reclassified = []
    
    for outcome in outcomes:
        tier = outcome.get('outcome_tier', 'UNKNOWN')
        final_roi = outcome.get('final_roi', 0)
        max_roi = outcome.get('max_roi', 0)
        token_name = outcome.get('token_name', 'Unknown')
        
        # Only check NORMAL and SUCCESSFUL tiers
        if tier not in ['NORMAL', 'SUCCESSFUL']:
            continue
        
        # Calculate drawdown metrics
        implied_drawdown = final_roi - max_roi if max_roi > final_roi else 0
        
        # Reclassification Rules:
        # 1. Large drawdown from peak (>20%) suggests stop-loss violation
        # 2. If ended with low/negative ROI after pumping, definitely violated rules
        should_reclassify = False
        reason = ""
        
        if implied_drawdown < -20:
            # Token crashed >20% from peak
            if final_roi < 30:
                # Ended below profitability threshold after crashing
                should_reclassify = True
                reason = f"Drawdown violation: crashed {implied_drawdown:.1f}% from peak, ended at {final_roi:.1f}% ROI"
            elif implied_drawdown < -30:
                # Massive crash even if recovered somewhat
                should_reclassify = True
                reason = f"Major drawdown violation: crashed {implied_drawdown:.1f}% from peak"
        
        if final_roi < -20 and tier in ['NORMAL', 'SUCCESSFUL']:
            # Ended in major loss but somehow marked as normal/successful
            should_reclassify = True
            reason = f"Data integrity: {tier} tier with {final_roi:.1f}% final ROI"
        
        if should_reclassify:
            old_tier = tier
            outcome['outcome_tier'] = 'FAILURE'
            outcome['was_profitable'] = False
            outcome['user_success_category'] = 'failure'
            outcome['is_user_failure'] = True
            outcome['is_user_success'] = False
            outcome['reclassification_reason'] = reason
            outcome['reclassified_at'] = datetime.now().isoformat()
            outcome['previous_tier'] = old_tier
            
            reclassified.append({
                'name': token_name,
                'old_tier': old_tier,
                'final_roi': final_roi,
                'max_roi': max_roi,
                'drawdown': implied_drawdown,
                'reason': reason
            })
    
    # Save updated outcomes
    with open(outcomes_file, 'w') as f:
        json.dump(outcomes, f, indent=2)
    
    print(f"\n✅ Reclassification complete!")
    print(f"🔄 Reclassified {len(reclassified)} tokens from NORMAL/SUCCESSFUL to FAILURE\n")
    
    # Show reclassified tokens
    if reclassified:
        print("📋 Reclassified tokens:")
        for item in reclassified:
            print(f"\n• {item['name']} ({item['old_tier']} → FAILURE)")
            print(f"  Final ROI: {item['final_roi']:.1f}%, Max ROI: {item['max_roi']:.1f}%")
            print(f"  Drawdown: {item['drawdown']:.1f}%")
            print(f"  Reason: {item['reason']}")
    
    # Show updated tier distribution
    tier_counts = {}
    for outcome in outcomes:
        tier = outcome.get('outcome_tier', 'UNKNOWN')
        tier_counts[tier] = tier_counts.get(tier, 0) + 1
    
    print(f"\n📊 Updated Tier Distribution:")
    for tier, count in sorted(tier_counts.items()):
        pct = (count / len(outcomes)) * 100
        print(f"  {tier}: {count} ({pct:.1f}%)")
    
    return reclassified

if __name__ == "__main__":
    reclassified = reclassify_drawdown_violations()
    print(f"\n✅ Database cleanup complete - {len(reclassified)} tokens reclassified")
