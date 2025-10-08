#!/usr/bin/env python3
"""
🔄 REBUILD CONVICTION ADJUSTMENTS
==================================
Recalculates all conviction adjustments from corrected buy_outcomes data
"""

import json
from collections import defaultdict

def rebuild_conviction_adjustments():
    """Rebuild conviction adjustments from corrected outcomes"""
    
    # Load corrected outcomes
    with open('ai_learning/buy_outcomes.json', 'r') as f:
        outcomes = json.load(f)
    
    print(f"📊 Loaded {len(outcomes)} outcomes")
    
    # Initialize adjustments
    adjustments = defaultdict(lambda: {
        "total_signals": 0,
        "profitable_signals": 0,
        "total_roi": 0,
        "max_roi_seen": 0,
        "ten_x_count": 0,
        "avg_roi": 0,
        "success_rate": 0,
        "adjustment_factor": 1.0
    })
    
    # Recalculate from outcomes
    for outcome in outcomes:
        conviction = outcome.get("conviction_score")
        if conviction is None:
            continue
        
        learning_roi = outcome.get("learning_roi", outcome.get("final_roi", 0))
        was_profitable = outcome.get("was_profitable", False)
        was_10x_plus = outcome.get("was_10x_plus", False)
        max_roi = outcome.get("max_roi", 0)
        
        adj = adjustments[conviction]
        adj["total_signals"] += 1
        adj["total_roi"] += learning_roi
        adj["max_roi_seen"] = max(adj["max_roi_seen"], max_roi)
        
        if was_profitable:
            adj["profitable_signals"] += 1
        
        if was_10x_plus:
            adj["ten_x_count"] += 1
    
    # Calculate metrics and adjustment factors
    for conviction, adj in adjustments.items():
        if adj["total_signals"] > 0:
            adj["avg_roi"] = adj["total_roi"] / adj["total_signals"]
            adj["success_rate"] = adj["profitable_signals"] / adj["total_signals"]
            
            # Calculate adjustment factor (same logic as in buy_signal_ai_learning.py)
            if adj["total_signals"] >= 3:
                if adj["ten_x_count"] >= 1 and adj["avg_roi"] > 50:
                    adj["adjustment_factor"] = 1.5  # Boost high-performing scores
                elif adj["success_rate"] > 0.7 and adj["avg_roi"] > 20:
                    adj["adjustment_factor"] = 1.2  # Moderate boost
                elif adj["success_rate"] < 0.3 or adj["avg_roi"] < -30:
                    adj["adjustment_factor"] = 0.7  # Penalize poor performers
                else:
                    adj["adjustment_factor"] = 1.0  # Neutral
    
    # Convert to regular dict for JSON serialization
    adjustments_dict = {str(k): v for k, v in adjustments.items()}
    
    # Save
    with open('ai_learning/conviction_adjustments.json', 'w') as f:
        json.dump(adjustments_dict, f, indent=2)
    
    print(f"\n✅ REBUILT CONVICTION ADJUSTMENTS:")
    for conviction in sorted(adjustments_dict.keys(), key=int):
        adj = adjustments_dict[conviction]
        if adj["total_signals"] > 0:
            print(f"   Conviction {conviction}: {adj['total_signals']} signals, "
                  f"{adj['success_rate']:.1%} success, {adj['avg_roi']:.1f}% avg ROI, "
                  f"factor={adj['adjustment_factor']}")

if __name__ == "__main__":
    rebuild_conviction_adjustments()
