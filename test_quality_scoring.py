#!/usr/bin/env python3
"""
Test script to evaluate token quality scoring
"""

import asyncio
import json
import os
from enhanced_token_discovery import EnhancedTokenDiscovery

DISCOVERED_TOKENS_DIR = "token_cache"
os.makedirs(DISCOVERED_TOKENS_DIR, exist_ok=True)

async def main():
    discovery = EnhancedTokenDiscovery()
    try:
        print("Running enhanced token discovery (limited to 10 tokens)...")
        tokens = await discovery.discover_tokens(max_tokens=10)
        
        if not tokens:
            print("No tokens discovered!")
            return
            
        print(f"\nDiscovered {len(tokens)} tokens")
        
        # Print token stats
        print("\nToken Stats:")
        print("=" * 80)
        
        # Check quality scores
        quality_scores = [t.get("quality_score", 0) for t in tokens]
        avg_quality = sum(quality_scores) / len(quality_scores) if quality_scores else 0
        
        print(f"Average Quality Score: {avg_quality:.1f}/10")
        
        # Check age distribution
        age_hours = [t.get("age_hours", 0) for t in tokens]
        if age_hours:
            print(f"Age Range: {min(age_hours):.1f}h - {max(age_hours):.1f}h")
            
            age_buckets = {
                "<12h": len([a for a in age_hours if a < 12]),
                "12-24h": len([a for a in age_hours if 12 <= a < 24]),
                "24-48h": len([a for a in age_hours if 24 <= a < 48]),
                "48-72h": len([a for a in age_hours if 48 <= a < 72]),
                ">72h": len([a for a in age_hours if a >= 72])
            }
            print(f"Age Distribution: {age_buckets}")
        
        # Print token details
        print("\nTop 5 Discovered Tokens:")
        print("=" * 80)
        
        # Sort by quality score
        sorted_tokens = sorted(tokens, key=lambda x: x.get("quality_score", 0), reverse=True)
        
        for i, token in enumerate(sorted_tokens[:5]):
            print(f"\nToken {i+1}: {token.get('name')} ({token.get('symbol')})")
            print(f"  Address: {token.get('address')}")
            print(f"  Market Cap: ${token.get('market_cap', 0):,.2f}")
            print(f"  Volume 24h: ${token.get('volume_24h', 0):,.2f}")
            print(f"  Age: {token.get('age_hours', 0):.1f} hours")
            print(f"  Quality Score: {token.get('quality_score', 0)}/10")
            print(f"  Memecoin Score: {token.get('memecoin_score', 0)}/10")
            
    finally:
        await discovery.close()

if __name__ == "__main__":
    asyncio.run(main())