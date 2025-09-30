#!/usr/bin/env python3
"""Test BuySignalAILearning data loading"""
from buy_signal_ai_learning import BuySignalAILearning

# Initialize the AI system
ai = BuySignalAILearning()

# Check the loaded data
print(f'Total buy outcomes loaded: {len(ai.buy_outcomes)}')
print(f'Learning active: {ai.is_learning_active()}')

# Show some statistics
if ai.buy_outcomes:
    wins = sum(1 for o in ai.buy_outcomes if o.get('sustainable_roi_achieved', False))
    print(f'Wins: {wins}')
    print(f'Losses: {len(ai.buy_outcomes) - wins}')
    print(f'Win rate: {(wins/len(ai.buy_outcomes)*100):.1f}%')
    
    # Show first outcome as example
    print(f'\nFirst outcome:')
    first = ai.buy_outcomes[0]
    print(f'  Token: {first.get("token_name", "Unknown")}')
    print(f'  ROI: {first.get("final_roi", 0):.1f}%')
    print(f'  Market cap: ${first.get("market_cap_at_signal", 0):,.0f}')
