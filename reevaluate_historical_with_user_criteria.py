#!/usr/bin/env python3
"""
Re-evaluate all historical AI learning data using the user's practical success criteria
"""

import json
import logging
from datetime import datetime
from user_success_criteria_evaluator import user_evaluator

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("reevaluation")

def reevaluate_all_historical_data():
    """Re-evaluate all historical tokens using user's practical criteria"""
    
    # Load historical data
    try:
        with open('ai_learning/buy_outcomes.json', 'r') as f:
            historical_outcomes = json.load(f)
        logger.info(f"📚 Loaded {len(historical_outcomes)} historical token outcomes")
    except FileNotFoundError:
        logger.warning("❌ No historical data found")
        return
    
    # Re-evaluate each token
    user_successes = 0
    user_mixed = 0
    user_failures = 0
    reevaluated_outcomes = []
    
    logger.info("🔍 Re-evaluating all tokens using user's practical criteria...")
    
    for i, outcome in enumerate(historical_outcomes):
        # Extract data for user evaluation
        token_data = {
            'market_cap': outcome.get('entry_market_cap', 0),
            'symbol': outcome.get('token_symbol', 'Unknown'),
            'name': outcome.get('token_name', 'Unknown')
        }
        
        roi_data = {
            'final_roi': outcome.get('final_roi', 0),
            'max_roi': outcome.get('max_roi', 0),
            'holding_time_minutes': outcome.get('hours_held', 0) * 60,
            'exit_reason': outcome.get('exit_reason', 'unknown')
        }
        
        # Apply user's criteria
        user_evaluation = user_evaluator.evaluate_token_by_user_criteria(token_data, roi_data)
        
        # Count categories
        if user_evaluation['is_user_success']:
            user_successes += 1
        elif user_evaluation['is_user_mixed']:
            user_mixed += 1
        else:
            user_failures += 1
        
        # Update outcome with user evaluation
        outcome.update(user_evaluation)
        
        # Override the learning classification to match user's criteria
        outcome['was_profitable'] = user_evaluation['is_user_success']  # Only clear successes count as profitable
        outcome['learning_roi'] = outcome['final_roi'] if user_evaluation['is_user_success'] else min(-30, -abs(outcome['final_roi']))
        
        reevaluated_outcomes.append(outcome)
    
    # Save updated data
    backup_file = f"ai_learning/buy_outcomes_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(backup_file, 'w') as f:
        json.dump(historical_outcomes, f, indent=2)
    logger.info(f"💾 Backed up original data to {backup_file}")
    
    with open('ai_learning/buy_outcomes.json', 'w') as f:
        json.dump(reevaluated_outcomes, f, indent=2)
    logger.info("💾 Saved re-evaluated data with user criteria")
    
    # Calculate statistics
    total = len(historical_outcomes)
    
    logger.info("=" * 60)
    logger.info("📊 COMPLETE RE-EVALUATION RESULTS:")
    logger.info("=" * 60)
    logger.info(f"Total tokens re-evaluated: {total}")
    logger.info(f"✅ User successes: {user_successes} ({user_successes/total*100:.1f}%)")
    logger.info(f"✅❌ Mixed results: {user_mixed} ({user_mixed/total*100:.1f}%)")
    logger.info(f"❌ User failures: {user_failures} ({user_failures/total*100:.1f}%)")
    logger.info("")
    logger.info(f"🎯 USER SUCCESS RATE (clear): {user_successes/total*100:.1f}%")
    logger.info(f"🎯 USER SUCCESS RATE (including mixed): {(user_successes + user_mixed)/total*100:.1f}%")
    logger.info("")
    logger.info("🔄 AI will now learn from user's practical profit-opportunity approach!")
    
    return {
        'total': total,
        'user_successes': user_successes,
        'user_mixed': user_mixed,
        'user_failures': user_failures,
        'clear_success_rate': user_successes/total*100,
        'total_success_rate': (user_successes + user_mixed)/total*100
    }

if __name__ == "__main__":
    reevaluate_all_historical_data()