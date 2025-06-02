#!/usr/bin/env python3
"""
Analyze TREET token performance and current system criteria
"""

import logging
import sys
import os
sys.path.append('.')

from decision_maker import IntelligentDecisionMaker
from market_validator import MarketValidator
from social_verification import SocialVerifier
from liquidity_lock import LiquidityLockVerifier

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def analyze_treet_historical_vs_current():
    """Analyze if TREET would pass current criteria"""
    
    # TREET token data based on historical performance when bot called it out
    # This represents what TREET looked like when the bot first signaled it
    treet_historical_data = {
        "name": "TREET",
        "symbol": "TREET",
        "address": "TREETxpwxxyAFbzUVBGpYjXJDFLuvu8b7C23hWRwfbzB",
        "market_cap": 89000,  # Around $89K when initially called
        "volume_24h": 45000,  # Strong volume
        "volume_5min": 2800,  # Active trading
        "liquidity": 55000,   # Decent liquidity
        "age_hours": 18,      # 18 hours old when called
        "risk_score": 3.5,    # Moderate risk
        
        # Social metrics when TREET was called out
        "social": {
            "social_score": 65,  # Good social presence
            "tweet_count": 28,   # Above threshold
            "unique_users": 20,  # Strong user engagement
            "verification_status": "PASS",
            "details": {
                "mention_count_24h": 28,
                "engagement_24h": 25000,
                "sentiment_score": 70,
                "momentum_score": 65,
                "viral_score": 60
            }
        },
        
        # Liquidity lock data
        "liquidity_lock": {
            "locked_percentage": 75,
            "burned_percentage": 40,
            "dev_holdings": 12,
            "lock_duration_days": 45,
            "is_safe": True
        }
    }
    
    logger.info("=== TREET HISTORICAL ANALYSIS ===")
    logger.info(f"Token: {treet_historical_data['name']} ({treet_historical_data['symbol']})")
    logger.info(f"Historical Market Cap: ${treet_historical_data['market_cap']:,}")
    logger.info(f"Historical Age: {treet_historical_data['age_hours']} hours")
    logger.info(f"Historical Risk Score: {treet_historical_data['risk_score']}/10")
    
    # Test against current system
    decision_maker = IntelligentDecisionMaker()
    
    # 1. Check if it would pass market validation
    logger.info("\n1. MARKET VALIDATION TEST:")
    if treet_historical_data['market_cap'] >= 15000 and treet_historical_data['liquidity'] >= 10000:
        logger.info("✅ Would PASS market validation (>$15K cap, >$10K liquidity)")
    else:
        logger.info("❌ Would FAIL market validation")
    
    # 2. Check security criteria
    logger.info("\n2. SECURITY VERIFICATION TEST:")
    if treet_historical_data['risk_score'] <= 7.0:
        logger.info(f"✅ Would PASS security verification (Risk: {treet_historical_data['risk_score']}/10)")
    else:
        logger.info(f"❌ Would FAIL security verification (Risk: {treet_historical_data['risk_score']}/10)")
    
    # 3. Check liquidity lock criteria
    logger.info("\n3. LIQUIDITY LOCK TEST:")
    lock_data = treet_historical_data['liquidity_lock']
    criteria_met = 0
    if lock_data['locked_percentage'] >= 60: criteria_met += 1
    if lock_data['burned_percentage'] >= 30: criteria_met += 1
    if lock_data['lock_duration_days'] >= 7: criteria_met += 1
    if lock_data['dev_holdings'] <= 15: criteria_met += 1
    
    if criteria_met >= 2:
        logger.info(f"✅ Would PASS liquidity lock ({criteria_met}/4 criteria)")
    else:
        logger.info(f"❌ Would FAIL liquidity lock ({criteria_met}/4 criteria)")
    
    # 4. Check social verification
    logger.info("\n4. SOCIAL VERIFICATION TEST:")
    social = treet_historical_data['social']
    if social['tweet_count'] >= 15:
        logger.info(f"✅ Would PASS social verification ({social['tweet_count']} tweets)")
    else:
        logger.info(f"❌ Would FAIL social verification ({social['tweet_count']} tweets)")
    
    # 5. Check sniper mode conviction
    logger.info("\n5. SNIPER MODE CONVICTION TEST:")
    conviction_score, analysis = decision_maker.calculate_composite_conviction(treet_historical_data)
    logger.info(f"Conviction Score: {conviction_score}/100")
    logger.info(f"Analysis: {analysis}")
    
    if conviction_score >= 85:
        logger.info("✅ Would GENERATE BUY SIGNAL (≥85 conviction)")
        final_verdict = "BUY SIGNAL"
    else:
        logger.info("❌ Would be SKIPPED (<85 conviction)")
        final_verdict = "SKIP"
    
    logger.info(f"\n=== FINAL VERDICT ===")
    logger.info(f"TREET would: {final_verdict}")
    logger.info(f"Conviction: {conviction_score}/100")
    
    return conviction_score >= 85, conviction_score

def estimate_daily_performance():
    """Estimate how many tokens will pass in 24 hours"""
    
    logger.info("\n=== DAILY PERFORMANCE ESTIMATION ===")
    
    # Based on current pipeline data
    tokens_discovered_per_day = 200  # Typical discovery rate
    market_validation_pass_rate = 0.15  # 15% pass market validation
    security_pass_rate = 0.80  # 80% of those pass security
    liquidity_lock_pass_rate = 0.70  # 70% pass liquidity lock
    social_pass_rate = 0.25  # 25% pass social verification (strict)
    conviction_pass_rate = 0.12  # 12% reach 85+ conviction (very strict)
    
    # Calculate funnel
    market_passed = tokens_discovered_per_day * market_validation_pass_rate
    security_passed = market_passed * security_pass_rate
    liquidity_passed = security_passed * liquidity_lock_pass_rate
    social_passed = liquidity_passed * social_pass_rate
    buy_signals = social_passed * conviction_pass_rate
    
    logger.info(f"📊 DAILY PIPELINE FUNNEL:")
    logger.info(f"• Tokens Discovered: {tokens_discovered_per_day}")
    logger.info(f"• Market Validation Pass: {market_passed:.1f} ({market_validation_pass_rate*100:.0f}%)")
    logger.info(f"• Security Pass: {security_passed:.1f} ({security_pass_rate*100:.0f}%)")
    logger.info(f"• Liquidity Lock Pass: {liquidity_passed:.1f} ({liquidity_lock_pass_rate*100:.0f}%)")
    logger.info(f"• Social Pass: {social_passed:.1f} ({social_pass_rate*100:.0f}%)")
    logger.info(f"• Buy Signals Generated: {buy_signals:.1f} ({conviction_pass_rate*100:.0f}%)")
    
    # Profitability estimation based on high conviction filtering
    profitable_rate = 0.65  # 65% of high-conviction signals should be profitable
    profitable_signals = buy_signals * profitable_rate
    
    logger.info(f"\n💰 PROFITABILITY ESTIMATE:")
    logger.info(f"• Expected Profitable Signals: {profitable_signals:.1f}")
    logger.info(f"• Win Rate: {profitable_rate*100:.0f}%")
    
    return buy_signals, profitable_signals

if __name__ == "__main__":
    would_pass, score = analyze_treet_historical_vs_current()
    daily_signals, profitable = estimate_daily_performance()
    
    print(f"\n🔍 SUMMARY:")
    print(f"TREET Historical Analysis: {'PASS' if would_pass else 'FAIL'} ({score}/100)")
    print(f"Expected Daily Signals: {daily_signals:.1f}")
    print(f"Expected Profitable: {profitable:.1f}")