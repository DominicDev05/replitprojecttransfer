#!/usr/bin/env python3
"""
Test the fixed security verification system with the Gold Card rug pull token
"""

import asyncio
import logging
from fixed_security_verification import verify_token_security, verify_signal_confidence

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_security_fix():
    """Test the fixed security system"""
    
    print("🔒 TESTING FIXED SECURITY VERIFICATION SYSTEM")
    print("=" * 60)
    print()
    
    # Test the Gold Card rug pull token
    gold_card_address = "BLcQMTT8w2aSGdvhr1B2KYoKZnjKrXcTnjG4LGb8rZYw"
    
    print(f"Testing Gold Card rug pull: {gold_card_address}")
    print()
    
    try:
        is_safe, security_details = await verify_token_security(gold_card_address)
        
        print(f"✅ Security check completed:")
        print(f"   Token Address: {gold_card_address}")
        print(f"   Is Safe: {is_safe}")
        print(f"   Security Score: {security_details.get('security_score', 'N/A')}/10")
        print(f"   Risk Factors: {security_details.get('risk_factors', [])}")
        print(f"   Analysis: {security_details.get('analysis_summary', 'N/A')}")
        print()
        
        if not is_safe:
            print("🚨 EXCELLENT! The rug pull was correctly detected and blocked!")
        else:
            print("❌ PROBLEM! The rug pull was NOT detected - security system needs fixing!")
        
    except Exception as e:
        print(f"❌ Security verification error: {e}")
    
    print()
    print("🔍 Testing 0% confidence blocking:")
    
    # Test confidence blocking
    test_token_data = {'name': 'TestToken', 'symbol': 'TEST'}
    
    # Test 0% confidence (should block)
    should_send, reason = verify_signal_confidence(0.0, test_token_data)
    print(f"   0% confidence: Should send = {should_send}, Reason = {reason}")
    
    # Test 5% confidence (should block)
    should_send, reason = verify_signal_confidence(5.0, test_token_data)
    print(f"   5% confidence: Should send = {should_send}, Reason = {reason}")
    
    # Test 15% confidence (should allow)
    should_send, reason = verify_signal_confidence(15.0, test_token_data)
    print(f"   15% confidence: Should send = {should_send}, Reason = {reason}")
    
    print()
    print("🎯 SECURITY FIX TEST COMPLETE!")

if __name__ == "__main__":
    asyncio.run(test_security_fix())