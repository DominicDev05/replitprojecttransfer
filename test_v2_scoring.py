#!/usr/bin/env python3
"""
Test V2 Conviction Scoring System
Reprocess top 30 tokens from past 12 hours to validate V2 scoring
"""

import json
import time
import asyncio
from datetime import datetime, timedelta
from typing import List, Dict, Any
import logging

from decision_maker import IntelligentDecisionMaker
from social_verification import SocialVerificationService
from real_solana_tracker_security import SolanaTrackerSecurity

# Setup logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class V2ScoringTester:
    def __init__(self):
        self.decision_maker = IntelligentDecisionMaker()
        self.social_verifier = SocialVerificationService()
        self.security_checker = SolanaTrackerSecurity()
        
    def load_recent_tokens(self) -> List[Dict[str, Any]]:
        """Load tokens processed in past 12 hours from memory file"""
        try:
            with open('token_memory_24h.json', 'r') as f:
                memory_data = json.load(f)
            
            # Filter tokens from past 12 hours
            cutoff_time = time.time() - (12 * 3600)  # 12 hours ago
            recent_tokens = []
            
            for token_name, timestamp in memory_data.items():
                if timestamp > cutoff_time:
                    recent_tokens.append({
                        'name': token_name,
                        'timestamp': timestamp,
                        'age_hours': (time.time() - timestamp) / 3600
                    })
            
            # Sort by timestamp (most recent first)
            recent_tokens.sort(key=lambda x: x['timestamp'], reverse=True)
            
            logger.info(f"Found {len(recent_tokens)} tokens from past 12 hours")
            return recent_tokens[:30]  # Top 30 most recent
            
        except Exception as e:
            logger.error(f"Error loading token memory: {e}")
            return []
    
    def create_test_token_data(self, token_name: str) -> Dict[str, Any]:
        """Create test token data structure for V2 scoring"""
        return {
            'name': token_name,
            'symbol': token_name[:8].upper(),
            'address': f"test_{hash(token_name) % 1000000}",
            'market_cap': 50000,  # $50K market cap
            'age_minutes': 120,   # 2 hours old
            'volume_5m': 2500,    # $2.5K volume
            'volume_24h': 15000,  # $15K volume
            'price_change_5m': 5.2,
            'price_change_1h': 12.8,
            'price_change_24h': 45.0,
            'risk_score': 3.5,    # Safe token
            'social_metrics': {
                'tweet_count': 25,
                'unique_users': 15,
                'avg_engagement': 450,
                'engagement_ratio': 0.12,
                'army_tag': False,
                'narrative_match': True
            },
            'volume_metrics': {
                'volume_5m': 2500,
                'avg_volume': 1800,
                'volume_spike': True
            },
            'chart_momentum': 'positive'
        }
    
    async def test_v2_scoring(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Test V2 scoring on token list"""
        results = []
        
        logger.info("🎯 Starting V2 Conviction Scoring Test")
        logger.info("=" * 60)
        
        for i, token in enumerate(tokens[:30], 1):
            try:
                # Create test data
                token_data = self.create_test_token_data(token['name'])
                
                logger.info(f"\n[{i}/30] Testing: {token['name']}")
                logger.info(f"Age: {token['age_hours']:.1f}h")
                
                # Test V2 conviction scoring
                conviction_score = self.decision_maker.calculate_conviction_score_v2(token_data)
                
                # Determine signal type
                if conviction_score >= 10:
                    signal_type = "🚨 SNIPER MODE"
                elif conviction_score >= 6:
                    signal_type = "🚨 EARLY ENTRY"
                else:
                    signal_type = "❌ Below Threshold"
                
                result = {
                    'rank': i,
                    'name': token['name'],
                    'age_hours': token['age_hours'],
                    'conviction_score': conviction_score,
                    'signal_type': signal_type,
                    'timestamp': token['timestamp']
                }
                
                results.append(result)
                
                logger.info(f"🎯 Conviction Score: {conviction_score}/12")
                logger.info(f"📊 Signal: {signal_type}")
                
                # Brief delay
                await asyncio.sleep(0.1)
                
            except Exception as e:
                logger.error(f"Error testing {token['name']}: {e}")
                continue
        
        return results
    
    def print_summary(self, results: List[Dict[str, Any]]):
        """Print test summary"""
        logger.info("\n" + "=" * 60)
        logger.info("V2 CONVICTION SCORING TEST RESULTS")
        logger.info("=" * 60)
        
        sniper_count = len([r for r in results if r['conviction_score'] >= 10])
        early_count = len([r for r in results if 6 <= r['conviction_score'] < 10])
        below_count = len([r for r in results if r['conviction_score'] < 6])
        
        logger.info(f"📊 Total Tokens Tested: {len(results)}")
        logger.info(f"🎯 Sniper Mode Signals (≥10): {sniper_count}")
        logger.info(f"⚡ Early Entry Signals (6-9): {early_count}")
        logger.info(f"❌ Below Threshold (<6): {below_count}")
        
        # Top scorers
        top_scorers = sorted(results, key=lambda x: x['conviction_score'], reverse=True)[:10]
        
        logger.info(f"\n🏆 TOP 10 HIGHEST SCORING TOKENS:")
        logger.info("-" * 50)
        for i, token in enumerate(top_scorers, 1):
            logger.info(f"{i:2d}. {token['name'][:20]:20s} | Score: {token['conviction_score']:2d}/12 | {token['signal_type']}")
        
        # Save results
        with open('v2_scoring_test_results.json', 'w') as f:
            json.dump({
                'test_timestamp': time.time(),
                'summary': {
                    'total_tested': len(results),
                    'sniper_signals': sniper_count,
                    'early_entry_signals': early_count,
                    'below_threshold': below_count
                },
                'results': results
            }, f, indent=2)
        
        logger.info(f"\n💾 Results saved to: v2_scoring_test_results.json")

async def main():
    """Main test function"""
    tester = V2ScoringTester()
    
    # Load recent tokens
    tokens = tester.load_recent_tokens()
    
    if not tokens:
        logger.error("No recent tokens found to test")
        return
    
    # Test V2 scoring
    results = await tester.test_v2_scoring(tokens)
    
    # Print summary
    tester.print_summary(results)

if __name__ == "__main__":
    asyncio.run(main())