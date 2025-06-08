#!/usr/bin/env python3
"""
Test Volume Data Fix

This script tests that volume data is correctly preserved through the pipeline
after fixing the social verification module.
"""

import asyncio
from solana_tracker_filtered_discovery import SolanaTrackerFilteredDiscovery
from social_verification import SocialVerifier
from V2_conviction_scoring_complete import make_dual_mode_decision

async def test_complete_pipeline():
    discovery = SolanaTrackerFilteredDiscovery()
    social_verifier = SocialVerifier()
    
    print('Testing complete pipeline with fixed volume data...')
    
    # Get tokens from discovery
    tokens = discovery.discover_tokens()[:2]
    
    for token in tokens:
        print(f'\n=== TESTING TOKEN: {token["symbol"]} ===')
        print(f'Original volume: ${token.get("vol_5min", 0):,.0f}')
        
        # Run social verification
        is_viable, social_details = await social_verifier.verify_token_social(token)
        
        if is_viable:
            print(f'Social verification: PASSED')
            print(f'Volume preserved: ${social_details.get("volume_5min", 0):,.0f}')
            
            # Merge data for conviction scoring
            token_with_social = {**token, **social_details}
            
            # Test conviction scoring
            decision, signal_type, conviction_score, analysis = make_dual_mode_decision(token_with_social)
            
            print(f'\nConviction Score: {conviction_score}/12')
            print(f'Decision: {decision.upper()}')
            print(f'Signal Type: {signal_type}')
            print(f'Volume in analysis: ${token_with_social.get("volume_5min", 0):,.0f}')
        else:
            print(f'Social verification: FAILED')
        
        break  # Test just one token

if __name__ == "__main__":
    asyncio.run(test_complete_pipeline())