#!/usr/bin/env python3
"""
Test AI Consensus System End-to-End
=====================================

This script tests the complete consensus flow:
1. Entry AI analyzes token
2. PositionManager calls Exit AI for pre-check
3. Consensus evaluation
4. Database save
5. Logging verification
"""

import asyncio
import json
from models import db, app, PositionContext
from position_manager import position_manager
from super_ai_engine import SuperAIEngine
from decision_maker import IntelligentDecisionMaker

async def test_consensus_system():
    """Test consensus system with sample token data"""
    
    print("="*80)
    print("🧪 TESTING AI CONSENSUS SYSTEM")
    print("="*80)
    print()
    
    # Initialize AI components
    super_ai = SuperAIEngine()
    decision_maker = IntelligentDecisionMaker()
    
    # Test Case 1: High-quality token (both AIs should agree)
    print("TEST CASE 1: High-Quality Token (Expected: APPROVED)")
    print("-" * 80)
    
    good_token_data = {
        'address': 'GoodToken123456789ABCDEF',
        'name': 'MoonShot',
        'symbol': 'MOON',
        'market_cap': 250000,
        'liquidity': 125000,  # 50% of MC - very healthy
        'volume_24h': 500000,  # 2x MC - high volume
        'current_price': 0.001,
        'social_score': 75,
        'chart_score': 4,
        'tweet_count': 25,
        'unique_users': 15,
        'avg_engagement': 450,
        'age_hours': 2
    }
    
    # Entry AI analysis
    entry_result = super_ai.analyze_token(good_token_data)
    conviction_score = decision_maker.calculate_additive_conviction(good_token_data)
    
    print(f"\n📊 Entry AI Result:")
    print(f"   Signal Type: {entry_result['signal_type']}")
    print(f"   Confidence: {entry_result['confidence']:.1f}%")
    print(f"   Conviction Score: {conviction_score}/12")
    print(f"   Reasoning: {entry_result['ai_reasoning'][:100]}...")
    
    # Build position context
    position_context = position_manager.build_context(
        token_data=good_token_data,
        entry_ai_result=entry_result,
        conviction_score=conviction_score
    )
    
    # Evaluate consensus
    approved, updated_context = position_manager.evaluate_consensus(
        position_context=position_context,
        token_data=good_token_data
    )
    
    print(f"\n🤝 Consensus Result:")
    print(f"   Approved: {approved}")
    print(f"   Entry AI: {updated_context['entry_confidence']:.1f}%")
    print(f"   Exit AI: {updated_context.get('exit_precheck_confidence', 0):.1f}%")
    print(f"   Gap: {updated_context.get('consensus_gap', 0):.1f} points")
    print(f"   State: {updated_context['consensus_state']}")
    
    # Save to database
    success = position_manager.save_position_context(updated_context)
    print(f"\n💾 Database Save: {'✅ SUCCESS' if success else '❌ FAILED'}")
    
    print()
    print()
    
    # Test Case 2: Poor-quality token (AIs should disagree)
    print("TEST CASE 2: Poor-Quality Token (Expected: REJECTED)")
    print("-" * 80)
    
    bad_token_data = {
        'address': 'BadToken987654321ZYXWVU',
        'name': 'RugPull',
        'symbol': 'RUG',
        'market_cap': 50000,  # Small
        'liquidity': 5000,    # Only 10% of MC - low
        'volume_24h': 10000,  # Only 0.2x MC - very low
        'current_price': 0.0001,
        'social_score': 25,   # Weak
        'chart_score': -1,    # Bearish
        'tweet_count': 8,
        'unique_users': 4,
        'avg_engagement': 150,
        'age_hours': 0.5
    }
    
    # Entry AI analysis
    entry_result = super_ai.analyze_token(bad_token_data)
    conviction_score = decision_maker.calculate_additive_conviction(bad_token_data)
    
    print(f"\n📊 Entry AI Result:")
    print(f"   Signal Type: {entry_result['signal_type']}")
    print(f"   Confidence: {entry_result['confidence']:.1f}%")
    print(f"   Conviction Score: {conviction_score}/12")
    print(f"   Reasoning: {entry_result['ai_reasoning'][:100]}...")
    
    # Build position context
    position_context = position_manager.build_context(
        token_data=bad_token_data,
        entry_ai_result=entry_result,
        conviction_score=conviction_score
    )
    
    # Evaluate consensus
    approved, updated_context = position_manager.evaluate_consensus(
        position_context=position_context,
        token_data=bad_token_data
    )
    
    print(f"\n🤝 Consensus Result:")
    print(f"   Approved: {approved}")
    print(f"   Entry AI: {updated_context['entry_confidence']:.1f}%")
    print(f"   Exit AI: {updated_context.get('exit_precheck_confidence', 0):.1f}%")
    print(f"   Gap: {updated_context.get('consensus_gap', 0):.1f} points")
    print(f"   State: {updated_context['consensus_state']}")
    
    # Save to database
    success = position_manager.save_position_context(updated_context)
    print(f"\n💾 Database Save: {'✅ SUCCESS' if success else '❌ FAILED'}")
    
    print()
    print()
    
    # Test Case 3: Good token where both AIs agree (Expected: APPROVED)
    print("TEST CASE 3: Both AIs Agree - High Quality Token (Expected: APPROVED)")
    print("-" * 80)
    
    excellent_token_data = {
        'address': 'ExcellentToken123ABC',
        'name': 'GigaChad',
        'symbol': 'GIGA',
        'market_cap': 350000,  # Large
        'liquidity': 200000,    # 57% of MC - excellent
        'volume_24h': 800000,   # 2.3x MC - very high
        'current_price': 0.005,
        'social_score': 85,     # Strong
        'chart_score': 5,       # Very bullish
        'tweet_count': 35,
        'unique_users': 20,
        'avg_engagement': 600,
        'age_hours': 3
    }
    
    # Entry AI analysis
    entry_result = super_ai.analyze_token(excellent_token_data)
    conviction_score = decision_maker.calculate_additive_conviction(excellent_token_data)
    
    print(f"\n📊 Entry AI Result:")
    print(f"   Signal Type: {entry_result['signal_type']}")
    print(f"   Confidence: {entry_result['confidence']:.1f}%")
    print(f"   Conviction Score: {conviction_score}/12")
    print(f"   Reasoning: {entry_result['ai_reasoning'][:100]}...")
    
    # Build position context
    position_context = position_manager.build_context(
        token_data=excellent_token_data,
        entry_ai_result=entry_result,
        conviction_score=conviction_score
    )
    
    # Evaluate consensus
    approved, updated_context = position_manager.evaluate_consensus(
        position_context=position_context,
        token_data=excellent_token_data
    )
    
    print(f"\n🤝 Consensus Result:")
    print(f"   Approved: {approved}")
    print(f"   Entry AI: {updated_context['entry_confidence']:.1f}%")
    print(f"   Exit AI: {updated_context.get('exit_precheck_confidence', 0):.1f}%")
    print(f"   Gap: {updated_context.get('consensus_gap', 0):.1f} points")
    print(f"   State: {updated_context['consensus_state']}")
    
    # Save to database
    success = position_manager.save_position_context(updated_context)
    print(f"\n💾 Database Save: {'✅ SUCCESS' if success else '❌ FAILED'}")
    
    print()
    print()
    
    # Verify database records
    print("DATABASE VERIFICATION")
    print("-" * 80)
    
    with app.app_context():
        all_contexts = PositionContext.query.all()
        print(f"\n📊 Total Position Contexts in DB: {len(all_contexts)}")
        
        approved_count = PositionContext.query.filter_by(consensus_state='approved').count()
        rejected_count = PositionContext.query.filter_by(consensus_state='rejected').count()
        
        print(f"   Approved: {approved_count}")
        print(f"   Rejected: {rejected_count}")
        
        print(f"\n📋 Recent records:")
        recent = PositionContext.query.order_by(PositionContext.id.desc()).limit(5).all()
        for pc in recent:
            print(f"   ID {pc.id}: {pc.token_name} - {pc.consensus_state}")
            print(f"      Entry: {pc.entry_confidence:.1f}%, Exit: {pc.exit_precheck_confidence:.1f}%, Gap: {pc.consensus_gap:.1f}")
    
    print()
    print("="*80)
    print("✅ TEST COMPLETE")
    print("="*80)
    print()
    print("🔍 To verify in production logs, grep for:")
    print("   - 'CONSENSUS_APPROVED'")
    print("   - 'CONSENSUS_REJECTED'")
    print("   - 'AI CONSENSUS'")

if __name__ == "__main__":
    asyncio.run(test_consensus_system())
