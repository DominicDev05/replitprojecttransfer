#!/usr/bin/env python3
"""
Token Failure Analysis Script

Analyzes why recommended tokens performed poorly despite high conviction scores.
"""

import json
from datetime import datetime

def analyze_token_failures():
    """Analyze poor performing tokens from our signals"""
    
    # Load tracked signals
    with open('tracked_signals.json', 'r') as f:
        signals = json.load(f)
    
    print("FAILURE ANALYSIS - Recent Poor Performing Tokens:")
    print("=" * 60)
    
    failed_tokens = []
    for signal in signals[-20:]:  # Last 20 signals
        timestamp = signal.get('timestamp', 0)
        dt = datetime.fromtimestamp(timestamp)
        peak_roi = signal.get('peak_roi', 1.0)
        roi_pct = (peak_roi - 1) * 100
        
        token_analysis = {
            'name': signal.get('name', 'Unknown'),
            'address': signal.get('address', ''),
            'entry_mc': signal.get('entry_market_cap', 0),
            'peak_roi_pct': roi_pct,
            'timestamp': dt.strftime('%Y-%m-%d %H:%M'),
            'current_mc': signal.get('last_market_cap', 0),
            'decline_pct': ((signal.get('last_market_cap', 0) / signal.get('entry_market_cap', 1)) - 1) * 100 if signal.get('entry_market_cap', 0) > 0 else 0
        }
        
        failed_tokens.append(token_analysis)
        
        print(f"Token: {token_analysis['name']}")
        print(f"  Entry MC: ${token_analysis['entry_mc']:,.0f}")
        print(f"  Current MC: ${token_analysis['current_mc']:,.0f}")
        print(f"  Peak ROI: {token_analysis['peak_roi_pct']:+.1f}%")
        print(f"  Current Decline: {token_analysis['decline_pct']:+.1f}%")
        print(f"  Signal Time: {token_analysis['timestamp']}")
        print("-" * 40)
    
    # Analysis summary
    total_tokens = len(failed_tokens)
    avg_peak_roi = sum(t['peak_roi_pct'] for t in failed_tokens) / total_tokens
    avg_decline = sum(t['decline_pct'] for t in failed_tokens) / total_tokens
    
    print(f"\nSUMMARY:")
    print(f"Total analyzed: {total_tokens}")
    print(f"Average peak ROI: {avg_peak_roi:.1f}%")
    print(f"Average current decline: {avg_decline:.1f}%")
    
    return failed_tokens

if __name__ == "__main__":
    analyze_token_failures()