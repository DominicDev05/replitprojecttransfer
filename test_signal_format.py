#!/usr/bin/env python3
"""
Test Signal Format Display

This script shows exactly how your BUY signals look when formatted.
"""

from datetime import datetime

# Sample data from your actual pipeline
sample_token = {
    "name": "Candle HIGH",
    "symbol": "HIGH", 
    "address": "2pxZjYqC3DnusDbvTPwP8rRR1YA35aGGw398TjZZCNDL",
    "market_cap": 5190485,
    "liquidity": 5138591,
    "age_hours": 3.6
}

# Sample scores from your pipeline
security_score = 50  # Converted from 5.0/10 risk
social_score = 57.1
decision_score = 50.5

# Signal info
emoji = "📈"
signal_type = "BUY"
priority = "MEDIUM"
reasoning = "Promising early-stage token with growing social activity"

def show_current_format():
    """Show the current signal format"""
    name = sample_token["name"]
    symbol = sample_token["symbol"]
    address = sample_token["address"]
    market_cap = sample_token["market_cap"]
    liquidity = sample_token["liquidity"]
    age_hours = sample_token["age_hours"]
    
    # Current format from your decision_and_signal_generator.py
    message = f"""{emoji} {signal_type} - {name} ({symbol})

🏷️ Token Info:
📍 Address: {address[:8]}...{address[-8:]}
💰 Market Cap: ${market_cap:,.0f}
💧 Liquidity: ${liquidity:,.0f}
⏰ Age: {age_hours:.1f} hours

📊 Scores:
🔒 Security: {security_score:.0f}/100
🐦 Social: {social_score:.1f}/100
🎯 Decision: {decision_score:.1f}/100

⚡ Priority: {priority}
🕐 Time: {datetime.now().strftime('%H:%M:%S')}

💡 Analysis: {reasoning}"""
    
    print("=" * 60)
    print("CURRENT BUY SIGNAL FORMAT:")
    print("=" * 60)
    print(message)
    print("=" * 60)

if __name__ == "__main__":
    show_current_format()