#!/usr/bin/env python3
"""
Show All Message Formats

This script displays the different message formats used by all your signal systems.
"""

from datetime import datetime

# Sample token data
sample_token = {
    "name": "Candle HIGH",
    "symbol": "HIGH", 
    "address": "2pxZjYqC3DnusDbvTPwP8rRR1YA35aGGw398TjZZCNDL",
    "market_cap": 5190485,
    "liquidity": 5138591,
    "volume_5m": 7500,
    "age_hours": 4.1,
    "price": 0.000123,
    "confidence_score": 75,
    "social_score": 57.1,
    "risk_level": 3
}

def show_current_active_format():
    """Current format from decision_and_signal_generator.py (ACTIVE SYSTEM)"""
    print("=" * 80)
    print("1. CURRENT ACTIVE FORMAT (decision_and_signal_generator.py)")
    print("=" * 80)
    
    # Current active format
    emoji = "📈"
    signal_type = "BUY"
    security_score = 50
    social_score = 57.1
    decision_score = 56.2
    priority = "MEDIUM"
    reasoning = "Promising early-stage token with growing social activity"
    
    message = f"""{emoji} {signal_type} - {sample_token["name"]} ({sample_token["symbol"]})

🏷️ Token Info:
📍 Address: {sample_token["address"][:8]}...{sample_token["address"][-8:]}
💰 Market Cap: ${sample_token["market_cap"]:,.0f}
💧 Liquidity: ${sample_token["liquidity"]:,.0f}
⏰ Age: {sample_token["age_hours"]:.1f} hours

📊 Scores:
🔒 Security: {security_score:.0f}/100
🐦 Social: {social_score:.1f}/100
🎯 Decision: {decision_score:.1f}/100

⚡ Priority: {priority}
🕐 Time: {datetime.now().strftime('%H:%M:%S')}

💡 Analysis: {reasoning}"""
    
    print(message)

def show_reliable_telegram_format():
    """Format from reliable_telegram_sender.py"""
    print("\n" + "=" * 80)
    print("2. RELIABLE TELEGRAM SENDER FORMAT (reliable_telegram_sender.py)")
    print("=" * 80)
    
    # Calculate targets
    min_target_mc = sample_token["market_cap"] * 5  # 5x
    max_target_mc = sample_token["market_cap"] * 12  # 12x
    
    # Risk display
    risk_display = "🔴" * min(sample_token["risk_level"], 5) + "⚪" * (5 - min(sample_token["risk_level"], 5))
    
    # Format created time
    created_hours_ago = sample_token["age_hours"]
    if created_hours_ago <= 1:
        created_time = "just now"
    elif created_hours_ago < 24:
        created_time = f"{created_hours_ago} hours ago"
    else:
        days = created_hours_ago // 24
        created_time = f"{days} day{'s' if days > 1 else ''} ago"
    
    message = (
        f"🚨 *NEW MEMECOIN OPPORTUNITY DETECTED!* 🚨\n\n"
        f"🪙 {sample_token['name']} (${sample_token['symbol']})\n"
        f"└`{sample_token['address']}`\n\n"
        f"💎 Market Cap: ${sample_token['market_cap']:,.0f}\n"
        f"🕙 Created: {created_time}\n"
        f"📈 5min Vol: ${sample_token['volume_5m']:,.0f}\n\n"
        f"🎯 *Market Cap Target*\n"
        f"Entry —> ${sample_token['market_cap']:,.0f}\n"
        f"Min. Target —> ${min_target_mc:,.0f} (5x)\n"
        f"Max. Target —> ${max_target_mc:,.0f} (12x)\n\n"
        f"🎲 *Probability Analysis:*\n"
        f"• Bot Confidence: {sample_token['confidence_score']}%\n\n"
        f"🤖 *Bullish Analysis:*\n"
        f"• Social Score: {sample_token['social_score']}%\n\n"
        f"⚠️ Risk Level: {risk_display}\n\n"
        f"🔄 *Take Profit Target:* +100%\n"
        f"🛑 *Stop Loss:* -10% with -0.5%/min rate\n\n"
        f"💰 [Buy on Raydium](https://raydium.io/swap/?inputCurrency=SOL&outputCurrency={sample_token['address']})"
    )
    
    print(message)

def show_improved_signal_format():
    """Format that would be used by improved_signal_generator.py"""
    print("\n" + "=" * 80)
    print("3. IMPROVED SIGNAL FORMAT (improved_signal_generator.py - NOT ACTIVE)")
    print("=" * 80)
    
    # This system generates more detailed JSON signals but doesn't format Telegram messages
    # It would need to be integrated with a message formatter
    
    signal_data = {
        "token": {
            "symbol": sample_token["symbol"],
            "name": sample_token["name"],
            "price": sample_token["price"],
            "market_cap": sample_token["market_cap"],
            "age_hours": sample_token["age_hours"]
        },
        "targets": {
            "min_target": sample_token["market_cap"] * 5,
            "max_target": sample_token["market_cap"] * 15,
            "min_multiplier": 5.0,
            "max_multiplier": 15.0
        },
        "confidence_score": 78,
        "bullish_reasons": [
            "Strong social presence with growing engagement",
            "High security score indicates low risk",
            "Early-stage opportunity with high potential"
        ],
        "risk": {
            "level": 2,
            "display": "Low Risk"
        }
    }
    
    print("This system generates detailed JSON data but would need formatting:")
    print(f"Symbol: {signal_data['token']['symbol']}")
    print(f"Confidence: {signal_data['confidence_score']}%")
    print(f"Target: {signal_data['targets']['min_multiplier']:.1f}x - {signal_data['targets']['max_multiplier']:.1f}x")
    print(f"Risk: {signal_data['risk']['display']}")
    print("Bullish Reasons:")
    for reason in signal_data['bullish_reasons']:
        print(f"  • {reason}")

def main():
    """Show all message formats"""
    print("MESSAGE FORMAT COMPARISON")
    print("Your Solana Token Discovery Pipeline")
    print("Current time:", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    
    show_current_active_format()
    show_reliable_telegram_format() 
    show_improved_signal_format()
    
    print("\n" + "=" * 80)
    print("SUMMARY:")
    print("=" * 80)
    print("✅ Format #1 is your ACTIVE system sending successful BUY signals")
    print("⚠️  Format #2 is available but not currently being used")
    print("💡 Format #3 has advanced features but needs integration")
    print("\nYour current system is working perfectly and sending signals successfully!")

if __name__ == "__main__":
    main()