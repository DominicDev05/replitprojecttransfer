#!/usr/bin/env python3
"""
Test the urgent security fixes for WHALES token
"""

import asyncio
import logging
from enhanced_volume_analysis import EnhancedVolumeAnalyzer
from fixed_security_verification import SecureTokenVerifier, verify_signal_confidence

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_whales_fixes():
    """Test all fixes against the WHALES token that got through"""
    
    print("🚨 TESTING URGENT SECURITY FIXES FOR WHALES TOKEN")
    print("=" * 60)
    print()
    
    # WHALES token data that got through the broken system
    whales_data = {
        'name': 'Whales Market🐋',
        'symbol': 'WHALES',
        'address': '5UfAxGRbcF3KMFJauKwq7uteX2kAw6vbqbv81aGom9rb',
        'market_cap': 297480,
        'volume_24h': 24092588,  # $24M volume on $297K market cap = 81x ratio!
        'volume_5m': 1547349,
        'liquidity': 510260,
        'token_age_hours': 1.1
    }
    
    print(f"📊 WHALES Token Data:")
    print(f"   Market Cap: ${whales_data['market_cap']:,}")
    print(f"   24h Volume: ${whales_data['volume_24h']:,}")
    print(f"   Volume/MC Ratio: {whales_data['volume_24h']/whales_data['market_cap']:.1f}x")
    print()
    
    # TEST 1: Fixed Volume Analysis
    print("🔍 TEST 1: FIXED VOLUME ANALYSIS")
    volume_analyzer = EnhancedVolumeAnalyzer()
    should_reject, reason = volume_analyzer.should_reject_token(whales_data)
    
    print(f"   Should Reject: {should_reject}")
    print(f"   Reason: {reason}")
    
    if should_reject:
        print("   ✅ FIXED! Volume analysis now correctly blocks WHALES")
    else:
        print("   ❌ STILL BROKEN! Volume analysis allows WHALES through")
    print()
    
    # TEST 2: Fixed Security Verification
    print("🔒 TEST 2: FIXED SECURITY VERIFICATION")
    security_verifier = SecureTokenVerifier()
    is_safe, security_details = await security_verifier.verify_token_security_goplus(whales_data['address'])
    
    print(f"   Is Safe: {is_safe}")
    print(f"   Security Score: {security_details.get('security_score', 'N/A')}/10")
    print(f"   Risk Factors: {security_details.get('risk_factors', [])}")
    
    if not is_safe:
        print("   ✅ FIXED! Security verification now blocks WHALES")
    else:
        print("   ❌ STILL BROKEN! Security verification allows WHALES through")
    print()
    
    # TEST 3: Confidence Blocking  
    print("🎯 TEST 3: CONFIDENCE BLOCKING")
    
    # Test 0% confidence (what WHALES had)
    should_send, conf_reason = verify_signal_confidence(0.0, whales_data)
    print(f"   0% Confidence - Should Send: {should_send}, Reason: {conf_reason}")
    
    if not should_send:
        print("   ✅ FIXED! 0% confidence signals now blocked")
    else:
        print("   ❌ STILL BROKEN! 0% confidence signals still get through")
    print()
    
    # SUMMARY
    all_fixed = should_reject and not is_safe and not should_send
    
    print("🎯 SUMMARY OF FIXES:")
    print(f"   Volume Analysis Fixed: {'✅' if should_reject else '❌'}")
    print(f"   Security Verification Fixed: {'✅' if not is_safe else '❌'}")
    print(f"   Confidence Blocking Fixed: {'✅' if not should_send else '❌'}")
    print()
    
    if all_fixed:
        print("🎉 ALL FIXES WORKING! WHALES token would now be blocked!")
        print("🛡️ Your trading system is now protected against this rug pull!")
    else:
        print("🚨 CRITICAL: Some fixes still not working - system still vulnerable!")
    
    return all_fixed

if __name__ == "__main__":
    result = asyncio.run(test_whales_fixes())
    print(f"\n🔒 Protection Status: {'SECURE' if result else 'VULNERABLE'}")