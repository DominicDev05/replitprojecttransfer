"""
Test the message parser with a sample Solbix message
"""

from message_parser import parse_signal_message

# Sample Solbix message
sample_message = """
🚨 Solbix Signal Alert 🚨

Token: *SolMoon (SLMN)*
Contract: `SOLANAtp4pubACpKEn5MO5I6pCDAcDQjw6nRJ0cx9rnH`

📊 Market Stats:
• Market Cap: $695K
• 5min Vol: $53K
• Age: 11 hours
• Top Holder: <35%

✅ Security Checks:
• Liquidity Burned: ✅
• Mint Disabled: ✅
• Honeypot Risk: Low

🔍 Analysis:
• Risk Level: 2/5
• Confidence Score: 78%
• Social Score: 85/100

🚀 Buy on Jupiter: https://jup.ag/swap/SOL-SLMN

Not financial advice. DYOR.
"""

# Parse the message
parsed_data = parse_signal_message(sample_message)

# Print the results
print("\nParsed Message Data:")
print("-" * 50)
for key, value in parsed_data.items():
    print(f"{key}: {value}")

# Check if it meets our criteria
criteria = {
    'min_market_cap': 70000,
    'max_market_cap': 11000000,
    'min_volume': 10000,
    'max_top_holder': 35,
    'min_confidence': 70,
    'min_social_score': 50,
    'max_risk_level': 2
}

meets_criteria = (
    parsed_data.get('market_cap', 0) >= criteria['min_market_cap'] and
    parsed_data.get('market_cap', 0) <= criteria['max_market_cap'] and
    parsed_data.get('vol_5min', 0) >= criteria['min_volume'] and
    parsed_data.get('top_holder_pct', 100) <= criteria['max_top_holder'] and
    parsed_data.get('confidence_score', 0) >= criteria['min_confidence'] and
    parsed_data.get('social_score', 0) >= criteria['min_social_score'] and
    parsed_data.get('risk_level', 5) <= criteria['max_risk_level'] and
    parsed_data.get('liquidity_burned', False) and
    parsed_data.get('mint_disabled', False)
)

print("\nDoes it meet our criteria?", "Yes" if meets_criteria else "No")

# Print what criteria it fails
if not meets_criteria:
    print("\nFailed criteria:")
    if parsed_data.get('market_cap', 0) < criteria['min_market_cap']:
        print(f"❌ Market cap too low (< {criteria['min_market_cap']})")
    elif parsed_data.get('market_cap', 0) > criteria['max_market_cap']:
        print(f"❌ Market cap too high (> {criteria['max_market_cap']})")
        
    if parsed_data.get('vol_5min', 0) < criteria['min_volume']:
        print(f"❌ 5-minute volume too low (< {criteria['min_volume']})")
        
    if parsed_data.get('top_holder_pct', 100) > criteria['max_top_holder']:
        print(f"❌ Top holder concentration too high (> {criteria['max_top_holder']}%)")
        
    if parsed_data.get('confidence_score', 0) < criteria['min_confidence']:
        print(f"❌ Confidence score too low (< {criteria['min_confidence']}%)")
        
    if parsed_data.get('social_score', 0) < criteria['min_social_score']:
        print(f"❌ Social score too low (< {criteria['min_social_score']})")
        
    if parsed_data.get('risk_level', 5) > criteria['max_risk_level']:
        print(f"❌ Risk level too high (> {criteria['max_risk_level']})")
        
    if not parsed_data.get('liquidity_burned', False):
        print("❌ Liquidity not burned")
        
    if not parsed_data.get('mint_disabled', False):
        print("❌ Mint function not disabled")