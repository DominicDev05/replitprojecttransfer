#!/usr/bin/env python3
"""
Analyze Missed Winners - Tokens that performed well but were rejected by the bot
Also assess safety of manually adding tokens to successful_outcomes.json
"""

import json
import os
from datetime import datetime

def analyze_token_rejection_journey(token_address, token_name):
    """Trace a token's complete journey through the pipeline"""
    
    print(f"\n{'='*80}")
    print(f"📊 COMPLETE AI ANALYSIS: {token_name}")
    print(f"{'='*80}\n")
    
    # 1. Check if it was signaled
    signal_found = False
    signal_type = None
    
    # Check data/signals directory
    if os.path.exists("data/signals/processed"):
        for file in os.listdir("data/signals/processed"):
            if token_address in file:
                signal_found = True
                if "BUY" in file:
                    signal_type = "BUY"
                elif "LEARNING" in file:
                    signal_type = "LEARNING"
                break
    
    # 2. Check rejection data across ALL files
    rejections = []
    
    if os.path.exists("rejection_data"):
        for filename in os.listdir("rejection_data"):
            if filename.startswith("rejections_") and filename.endswith(".json"):
                filepath = os.path.join("rejection_data", filename)
                with open(filepath, 'r') as f:
                    for line in f:
                        try:
                            rejection = json.loads(line.strip())
                            if rejection.get('token_address') == token_address:
                                rejections.append(rejection)
                        except:
                            pass
    
    # 3. Check successful outcomes
    success_data = None
    if os.path.exists("ai_learning/successful_outcomes.json"):
        with open("ai_learning/successful_outcomes.json", 'r') as f:
            successful = json.load(f)
            for token in successful:
                if token.get('token_address') == token_address:
                    success_data = token
                    break
    
    # 4. Print analysis
    print("🎯 SIGNAL STATUS:")
    if signal_found:
        print(f"   ✅ Signal Generated: {signal_type}")
    else:
        print(f"   ❌ NO SIGNAL - Token was never sent to Telegram")
    
    print(f"\n🚫 REJECTION HISTORY: ({len(rejections)} rejections)")
    if rejections:
        for i, rej in enumerate(rejections, 1):
            timestamp = rej.get('timestamp', 'Unknown')
            stage = rej.get('rejection_stage', 'Unknown')
            reason = rej.get('rejection_reason', 'Unknown')
            mc = rej.get('market_cap', 0)
            print(f"\n   Rejection #{i}:")
            print(f"   ⏰ Time: {timestamp}")
            print(f"   📍 Stage: {stage}")
            print(f"   💡 Reason: {reason}")
            print(f"   💰 Market Cap: ${mc:,.0f}" if mc else "   💰 Market Cap: N/A")
    else:
        print("   ✅ No rejections found - token may have been manually added")
    
    print(f"\n💎 OUTCOME DATA:")
    if success_data:
        print(f"   ✅ In Successful Outcomes")
        print(f"   📈 ROI: {success_data.get('final_roi', 0):.1f}%")
        print(f"   💰 Entry MC: ${success_data.get('entry_market_cap', 0):,.0f}")
        print(f"   💧 Entry Liquidity: ${success_data.get('entry_liquidity', 0):,.0f}")
        print(f"   🎯 Social Score: {success_data.get('social_score', 0)}")
        print(f"   🔥 Conviction: {success_data.get('conviction_score', 0)}")
        print(f"   ⏱️  Hours Held: {success_data.get('hours_held', 0):.2f}h")
    else:
        print("   ❓ Not in successful outcomes")
    
    print("\n" + "="*80)
    
    return {
        'signaled': signal_found,
        'signal_type': signal_type,
        'rejections': rejections,
        'success_data': success_data
    }

def assess_manual_addition_safety():
    """Assess whether manually adding tokens is safe or will corrupt AI"""
    
    print(f"\n{'='*80}")
    print("🔬 MANUAL TOKEN ADDITION - SAFETY ASSESSMENT")
    print(f"{'='*80}\n")
    
    print("❓ QUESTION: Can we manually add top performers to successful_outcomes.json?")
    print()
    
    print("🎯 ANSWER: IT DEPENDS - Here's the breakdown:\n")
    
    print("✅ SAFE IF:")
    print("   1. You have REAL entry metrics from when bot discovered the token")
    print("      - Market cap at entry")
    print("      - Liquidity at entry")
    print("      - Social score at entry")
    print("      - Chart momentum at entry")
    print("      - Conviction score at entry")
    print()
    print("   2. Token was REJECTED by bot but you monitored manually")
    print("      - Check rejection_data to get actual entry metrics")
    print("      - Use the metrics from FIRST rejection (earliest entry point)")
    print()
    
    print("🚫 DANGEROUS IF:")
    print("   1. You FABRICATE or GUESS entry metrics")
    print("      - AI will learn from FAKE patterns")
    print("      - Will corrupt pattern matching")
    print("      - Future signals will be based on false data")
    print()
    print("   2. You use CURRENT metrics instead of ENTRY metrics")
    print("      - AI needs to know what token looked like BEFORE pump")
    print("      - Using post-pump metrics teaches AI wrong patterns")
    print()
    
    print("📋 RECOMMENDATION:")
    print("   For tokens like KAYA that were rejected:")
    print("   1. ✅ Use rejection_data to get ACTUAL entry metrics")
    print("   2. ✅ Add to successful_outcomes.json with those metrics")
    print("   3. ✅ This helps AI learn 'false negative' patterns")
    print()
    print("   For tokens you heard about externally:")
    print("   1. ❌ DON'T add if you don't have entry metrics")
    print("   2. ❌ DON'T fabricate or guess metrics")
    print("   3. ✅ Just track them going forward for real data")
    
    print("\n" + "="*80)

def create_manual_addition_template(token_address):
    """Create a safe template for manually adding a token"""
    
    # Get rejection data for this token from ALL files
    earliest_rejection = None
    
    if os.path.exists("rejection_data"):
        for filename in sorted(os.listdir("rejection_data")):
            if filename.startswith("rejections_") and filename.endswith(".json"):
                filepath = os.path.join("rejection_data", filename)
                with open(filepath, 'r') as f:
                    for line in f:
                        try:
                            rejection = json.loads(line.strip())
                            if rejection.get('token_address') == token_address:
                                if earliest_rejection is None:
                                    earliest_rejection = rejection
                                # Keep earliest rejection (entry point)
                        except:
                            pass
    
    if not earliest_rejection:
        print(f"\n⚠️  Token {token_address} not found in rejection data")
        return None
    
    print(f"\n{'='*80}")
    print("📝 SAFE MANUAL ADDITION TEMPLATE")
    print(f"{'='*80}\n")
    
    template = {
        "timestamp": datetime.now().timestamp(),
        "token_address": earliest_rejection.get('token_address'),
        "token_symbol": earliest_rejection.get('token_symbol'),
        "token_name": earliest_rejection.get('token_name'),
        "entry_market_cap": earliest_rejection.get('market_cap'),
        "entry_liquidity": earliest_rejection.get('liquidity'),
        "social_score": 85,  # Default, adjust if known
        "chart_momentum": "unknown",
        "conviction_score": 5,  # Default, adjust if known
        "final_roi": 0.0,  # USER MUST FILL THIS
        "learning_roi": 0.0,  # USER MUST FILL THIS  
        "max_roi": 0.0,  # USER MUST FILL THIS
        "hours_held": 0.0,  # USER MUST FILL THIS
        "was_10x_plus": False,  # USER MUST SET
        "was_profitable": True,
        "was_major_loss": False,
        "exit_reason": "MANUAL_TRACKING",
        "reclassification_reason": f"manual_addition_rejected_winner",
        "reclassified_at": datetime.now().isoformat(),
        "outcome_tier": "SUCCESSFUL"
    }
    
    print("🎯 ENTRY METRICS (from earliest rejection):")
    print(f"   Market Cap: ${template['entry_market_cap']:,.2f}")
    print(f"   Liquidity: ${template['entry_liquidity']:,.2f}")
    print(f"   Token Age: {earliest_rejection.get('token_age_hours', 0):.2f}h")
    print()
    print("⚠️  YOU NEED TO MANUALLY FILL:")
    print("   - final_roi: What was the final ROI?")
    print("   - max_roi: What was the peak ROI?")
    print("   - hours_held: How long did you hold?")
    print("   - was_10x_plus: Did it do 10x or more?")
    print()
    print("📄 Template JSON:")
    print(json.dumps(template, indent=2))
    print("\n" + "="*80)
    
    return template

if __name__ == "__main__":
    # Analyze Kaya as example
    kaya_address = "6UyNs89oEKK7WPCChnSt1JTnciUC722WCCrzEvStpump"
    kaya_data = analyze_token_rejection_journey(kaya_address, "Kaya")
    
    # Safety assessment
    assess_manual_addition_safety()
    
    # Show template for Kaya
    if kaya_data['rejections']:
        print("\n🔧 EXAMPLE: How to safely add Kaya with REAL metrics:")
        create_manual_addition_template(kaya_address)
    
    print("\n✅ Analysis complete!")
