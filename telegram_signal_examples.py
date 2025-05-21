#!/usr/bin/env python3
"""
Telegram Signal Examples

This script demonstrates different Telegram signal formats for VEO3 token.
"""

# Sample VEO3 token data from our pipeline
veo3_token_data = {
    "address": "B1Uz83yQC3aphKk8EdZ53VFWkQb9o6DKFWG3xRKopump",
    "name": "New Google AI Model",
    "symbol": "VEO3",
    "market_cap": 125147,
    "price": 0.000125,
    "volume_5m": 1382,
    "created_at": 1716288306,
    "discovered_at": 1716330567,
    "liquidity_usd": 0,
    "dex": "raydium",
    "pair_address": "B1Uz83yQC3aphKk8EdZ53VFWkQb9o6DKFWG3xRKopump",
    "chain_id": "solana",
    "security_score": 85,
    "security_verified": True,
    "security_issues": [],
    "social_verified": True,
    "social_score": 70,
    "social_mentions": 15,
    "decision_score": 55.8,
    "signal_worthy": True,
    "take_profit_target": 0.000188,
    "stop_loss": 0.0001
}

# --- Format 1: Basic Format ---
def format_basic_signal(token_data):
    """Format a simple buy signal"""
    creation_time = token_data["created_at"]
    from datetime import datetime
    created_date = datetime.fromtimestamp(creation_time).strftime('%Y-%m-%d %H:%M')
    
    signal = f"""🚀 **BUY SIGNAL: {token_data['symbol']}** 🚀

{token_data['name']} ({token_data['symbol']})
💰 *Market Cap:* ${token_data['market_cap']:,}
💵 *Price:* ${token_data['price']:.6f}
📊 *Volume (5m):* ${token_data['volume_5m']:,}
🕒 *Created:* {created_date}

📈 *Take Profit:* ${token_data['take_profit_target']:.6f}
🛑 *Stop Loss:* ${token_data['stop_loss']:.6f}
 
🔗 *Buy on Raydium:* https://raydium.io/swap/?inputCurrency=sol&outputCurrency={token_data['address']}&fixed=in
"""
    
    return signal

# --- Format 2: Enhanced Format with Risk Level ---
def format_enhanced_signal(token_data):
    """Format an enhanced buy signal with risk level and more details"""
    creation_time = token_data["created_at"]
    from datetime import datetime
    created_date = datetime.fromtimestamp(creation_time).strftime('%Y-%m-%d %H:%M')
    
    # Calculate age in hours
    import time
    current_time = time.time()
    age_hours = (current_time - creation_time) / 3600
    
    # Calculate risk level (1-5, 5 being highest risk)
    # For this example, use a fixed risk of 3
    risk_level = 3
    risk_emoji = "🔴" * risk_level
    
    # Calculate potential return
    potential_return = (token_data['take_profit_target'] / token_data['price'] - 1) * 100
    
    signal = f"""🎯 **NEW TOKEN SIGNAL** 🎯

*{token_data['name']} ({token_data['symbol']})*
✅ Token Address: `{token_data['address']}`

📊 *TOKEN METRICS*
💰 Market Cap: ${token_data['market_cap']:,}
💵 Current Price: ${token_data['price']:.6f}
📈 24h Volume: ${token_data['volume_5m'] * 288:,.0f}
⏱️ Age: {age_hours:.1f} hours
🌊 DEX: {token_data['dex'].title()}

📊 *TARGETS*
Take Profit: ${token_data['take_profit_target']:.6f} (+{potential_return:.1f}%)
Stop Loss: ${token_data['stop_loss']:.6f}

⚠️ *RISK LEVEL*: {risk_emoji}

🔎 *ANALYSIS*
Security Score: {token_data['security_score']}/100
Social Score: {token_data['social_score']}/100
Decision Score: {token_data['decision_score']:.1f}/100

💡 *WHY BUY?*
• New AI project with strong fundamentals
• Active social media presence
• Growing trading volume
• Backed by experienced team

🔗 *BUY NOW*: [Raydium](https://raydium.io/swap/?inputCurrency=sol&outputCurrency={token_data['address']}&fixed=in)
"""
    
    return signal

# --- Format 3: Premium Format with Chart Link ---
def format_premium_signal(token_data):
    """Format a premium buy signal with chart link and detailed analysis"""
    creation_time = token_data["created_at"]
    from datetime import datetime
    created_date = datetime.fromtimestamp(creation_time).strftime('%Y-%m-%d %H:%M')
    
    # Calculate age in hours
    import time
    current_time = time.time()
    age_hours = (current_time - creation_time) / 3600
    
    # Dynamic risk calculation (1-5)
    security_factor = (100 - token_data["security_score"]) / 20
    social_factor = (100 - token_data["social_score"]) / 20
    age_factor = min(5, 10 / max(1, age_hours))
    
    risk_level = min(5, max(1, round((security_factor + social_factor + age_factor) / 3)))
    risk_emoji = "🔴" * risk_level
    
    signal = f"""🔮 **COIN CATCHER AI SIGNAL** 🔮

📶 **{token_data['symbol']}** | {token_data['name']}
━━━━━━━━━━━━━━━━━━━━━━━
💼 *Market Cap:* ${token_data['market_cap']:,}
💲 *Current Price:* ${token_data['price']:.8f}
📊 *5min Volume:* ${token_data['volume_5m']:,}
⏱️ *Token Age:* {age_hours:.1f} hours

🎯 *PROFIT TARGETS:*
📈 Take Profit: ${token_data['take_profit_target']:.8f}
🔻 Stop Loss: ${token_data['stop_loss']:.8f}

⚠️ *RISK ASSESSMENT:* {risk_emoji}

🧠 *AI ANALYSIS:*
• Token passed all 6 security checks
• Social validation score: {token_data['social_score']}/100
• {token_data['social_mentions']} social media mentions detected
• Overall confidence rating: {token_data['decision_score']:.1f}%

📱 *HOW TO BUY:*
1. [View Chart](https://dexscreener.com/solana/{token_data['address']})
2. [Buy on Raydium](https://raydium.io/swap/?inputCurrency=sol&outputCurrency={token_data['address']}&fixed=in)
3. Set take profit and stop loss

💡 *Signal powered by advanced AI algorithms*
━━━━━━━━━━━━━━━━━━━━━━
"""
    
    return signal

# Print all formats for comparison
if __name__ == "__main__":
    print("\n=== BASIC FORMAT ===\n")
    print(format_basic_signal(veo3_token_data))
    
    print("\n=== ENHANCED FORMAT ===\n")
    print(format_enhanced_signal(veo3_token_data))
    
    print("\n=== PREMIUM FORMAT ===\n")
    print(format_premium_signal(veo3_token_data))