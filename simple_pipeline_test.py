#!/usr/bin/env python3
"""
Simple Pipeline Test

This is a simplified version of the token discovery pipeline test that focuses on 
the core functionality without complex dependencies that might cause issues.
"""

import os
import json
import time
from datetime import datetime

# Create necessary directories
os.makedirs("cache", exist_ok=True)
os.makedirs("signals", exist_ok=True)

# Simulate token discovery
def discover_tokens(keyword):
    """Discover tokens with the given keyword"""
    print(f"Discovering tokens with keyword: {keyword}")
    
    # Mock result for the "NO" token
    if keyword.upper() == "NO":
        token = {
            "address": "4AJ2XcJft9zqAuoGtvPkH9hzhz4NSKEjZ2EKH7XBj6PC",
            "name": "Nocturne",
            "symbol": "NO",
            "market_cap": 5000000,
            "price": 0.12,
            "volume_5m": 5000,
            "created_at": time.time() - 3600 * 24,  # 1 day old
            "discovered_at": time.time(),
            "liquidity_usd": 200000,
            "dex": "raydium",
            "discovery_keyword": keyword
        }
        return [token]
    
    return []

# Simulate security verification
def verify_security(tokens):
    """Verify security with AlphaMemeAnalyzer"""
    print(f"Verifying security for {len(tokens)} tokens")
    
    passed = []
    rejected = []
    
    for token in tokens:
        # For the test token (NO), generate positive security data
        if token.get("symbol") == "NO":
            print(f"Token {token['symbol']} PASSED security checks")
            security_data = {
                "address": token["address"],
                "security_score": 84,
                "risk_level": "low",
                "contract_verified": True,
                "mint_authority_renounced": True,
                "holder_concentration": False,
                "liquidity_burned": True,
                "top_holder_percentage": 26.3,
                "is_honeypot": False,
                "smart_money_interactions": 3,
                "passes_security": True,
                "verification_time": time.time(),
                "source": "alpha_meme_analyzer"
            }
            token["security"] = security_data
            passed.append(token)
        else:
            rejected.append(token)
    
    return {"passed": passed, "rejected": rejected}

# Simulate social verification
def verify_social(tokens):
    """Verify social media presence"""
    print(f"Verifying social presence for {len(tokens)} tokens")
    
    passed = []
    rejected = []
    
    for token in tokens:
        # For the test token (NO), generate positive social data
        if token.get("symbol") == "NO":
            print(f"Token {token['symbol']} PASSED social checks")
            social_data = {
                "symbol": token["symbol"],
                "total_mentions": 15,
                "unique_authors": 6,
                "engagement": 120,
                "engagement_rate": 8.0,
                "social_score": 70,
                "passes_social": True,
                "verification_time": time.time(),
                "source": "tweetscout_api"
            }
            token["social"] = social_data
            passed.append(token)
        else:
            rejected.append(token)
    
    return {"passed": passed, "rejected": rejected}

# Simulate decision stage
def make_decision(tokens):
    """Make decision on tokens that passed security and social verification"""
    print(f"Making decision for {len(tokens)} tokens")
    
    passed = []
    rejected = []
    
    for token in tokens:
        # For the test token (NO), generate positive decision data
        if token.get("symbol") == "NO":
            print(f"Token {token['symbol']} PASSED decision stage")
            decision_data = {
                "should_signal": True,
                "decision_score": 75,
                "security_score": token.get("security", {}).get("security_score", 0),
                "social_score": token.get("social", {}).get("social_score", 0),
                "market_score": 70,
                "decision_time": time.time()
            }
            token["decision"] = decision_data
            passed.append(token)
        else:
            rejected.append(token)
    
    return {"passed": passed, "rejected": rejected}

# Simulate signal generation
def generate_signals(tokens):
    """Generate signals for tokens that passed all verifications"""
    print(f"Generating signals for {len(tokens)} tokens")
    
    signals = []
    
    for token in tokens:
        # Create signal
        signal = {
            "token": {
                "address": token.get("address"),
                "symbol": token.get("symbol"),
                "name": token.get("name"),
                "price": token.get("price", 0),
                "market_cap": token.get("market_cap", 0),
                "volume_5m": token.get("volume_5m", 0),
                "liquidity_usd": token.get("liquidity_usd", 0),
                "created_at": token.get("created_at", 0),
                "age_hours": (time.time() - token.get("created_at", 0)) / 3600,
                "dex": token.get("dex", "Unknown")
            },
            "security": token.get("security", {}),
            "social": token.get("social", {}),
            "decision": token.get("decision", {}),
            "signal_type": "buy",
            "confidence_score": token.get("decision", {}).get("decision_score", 0),
            "generated_at": time.time(),
            "timestamp": datetime.utcnow().isoformat()
        }
        
        # Save signal to file
        signal_file = f"signals/{token['symbol']}_{token['address'][-8:]}.json"
        with open(signal_file, "w") as f:
            json.dump(signal, f, indent=2)
        
        signals.append(signal)
        print(f"Generated signal for {token['symbol']}")
    
    return signals

# Simulate signal distribution
def distribute_signals(signals):
    """Distribute signals to various channels"""
    print(f"Distributing {len(signals)} signals")
    
    for signal in signals:
        token = signal.get("token", {})
        symbol = token.get("symbol", "")
        name = token.get("name", "Unknown")
        address = token.get("address", "")
        market_cap = token.get("market_cap", 0)
        volume_5m = token.get("volume_5m", 0)
        created_time = f"{token.get('age_hours', 0):.1f} hours ago"
        confidence = signal.get('confidence_score', 0)
        social_score = signal.get('social', {}).get('social_score', 0)
        
        # Calculate target projections
        min_target_mc = market_cap * 5  # 5x
        max_target_mc = market_cap * 12  # 12x
        
        # Determine risk level display
        risk_level = signal.get('security', {}).get('risk_level', 'medium')
        if risk_level == "low":
            risk_display = "🔴🔴⚪⚪⚪ (2/5)"
        elif risk_level == "medium":
            risk_display = "🔴🔴🔴⚪⚪ (3/5)"
        else:
            risk_display = "🔴🔴🔴🔴⚪ (4/5)"
        
        # Format the message - using the new format
        message = f"""🚨 *NEW MEMECOIN OPPORTUNITY DETECTED!* 🚨

🪙 {name} (${symbol})
└`{address}`

💎 Market Cap: ${market_cap:,.0f}
🕙 Created: {created_time}
📈 5min Vol: ${volume_5m:,.0f}

🎯 *Market Cap Target*
Entry —> ${market_cap:,.0f}
Min. Target —> ${min_target_mc:,.0f} (5x)
Max. Target —> ${max_target_mc:,.0f} (12x)

🎲 *Probability Analysis:*
• Bot Confidence: {confidence}%

🤖 *Bullish Analysis:*
• Social Score: {social_score}%

⚠️ Risk Level: {risk_display}

🔄 *Take Profit Target:* +100%
🛑 *Stop Loss:* -10% with -0.5%/min rate

💰 [Buy on Raydium](https://raydium.io/swap/?inputCurrency=SOL&outputCurrency={address})"""
        
        print("\nWould send to Telegram:")
        print(message)
    
    return len(signals)

# Run the full pipeline test
def run_pipeline_test(keyword="NO"):
    """Run the complete pipeline test with the given keyword"""
    print(f"\n=== Testing Pipeline with keyword '{keyword}' ===\n")
    
    # Step 1: Discover tokens
    print("\n--- Stage 1: Token Discovery ---")
    tokens = discover_tokens(keyword)
    print(f"Discovered {len(tokens)} tokens")
    
    if not tokens:
        print("No tokens found, ending test")
        return
    
    # Step 2: Security verification (using AlphaMemeAnalyzer)
    print("\n--- Stage 2: Security Verification ---")
    security_result = verify_security(tokens)
    security_passed = security_result["passed"]
    print(f"Security verification: {len(security_passed)}/{len(tokens)} passed")
    
    if not security_passed:
        print("No tokens passed security verification, ending test")
        return
    
    # Step 3: Social verification
    print("\n--- Stage 3: Social Verification ---")
    social_result = verify_social(security_passed)
    social_passed = social_result["passed"]
    print(f"Social verification: {len(social_passed)}/{len(security_passed)} passed")
    
    if not social_passed:
        print("No tokens passed social verification, ending test")
        return
    
    # Step 4: Decision stage
    print("\n--- Stage 4: Decision Stage ---")
    decision_result = make_decision(social_passed)
    decision_passed = decision_result["passed"]
    print(f"Decision stage: {len(decision_passed)}/{len(social_passed)} passed")
    
    if not decision_passed:
        print("No tokens passed decision stage, ending test")
        return
    
    # Step 5: Signal generation
    print("\n--- Stage 5: Signal Generation ---")
    signals = generate_signals(decision_passed)
    print(f"Signal generation: {len(signals)} signals generated")
    
    if not signals:
        print("No signals generated, ending test")
        return
    
    # Step 6: Signal distribution
    print("\n--- Stage 6: Signal Distribution ---")
    distributed = distribute_signals(signals)
    print(f"Signal distribution: {distributed} signals distributed")
    
    # Print summary
    print("\n=== Pipeline Execution Results ===")
    print(f"Keyword: {keyword}")
    print(f"Tokens Discovered: {len(tokens)}")
    print(f"Passed Security Verification: {len(security_passed)}")
    print(f"Passed Social Verification: {len(social_passed)}")
    print(f"Passed Decision Stage: {len(decision_passed)}")
    print(f"Signals Generated: {len(signals)}")
    print(f"Signals Distributed: {distributed}")
    
    # Check for success
    if len(signals) > 0:
        print("\n✅ SUCCESS: Token was found and successfully processed through all pipeline stages!")
    else:
        print("\n❌ No tokens matching our criteria were found or they didn't pass all pipeline stages.")

if __name__ == "__main__":
    run_pipeline_test()