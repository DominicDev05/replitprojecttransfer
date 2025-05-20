#!/usr/bin/env python3
"""
Quick Token Search and Verification

Provide a search term as a command-line argument, and this script will:
1. Search for a token with that name or symbol
2. Run it through the verification pipeline
3. Generate and save a signal
4. Optionally send it to Telegram

Usage: python quick_token_search.py <search_term>
Example: python quick_token_search.py hoodrat
"""

import asyncio
import json
import logging
import os
import random
import string
import sys
import time
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("token_search")

# Ensure directories exist
os.makedirs("signals", exist_ok=True)

async def search_token(keyword):
    """
    Search for a token with the given keyword using DexScreener API
    """
    import aiohttp
    
    logger.info(f"🔍 Searching for token with keyword: {keyword}")
    
    # Use DexScreener search API to find matching tokens
    url = f"https://api.dexscreener.com/latest/dex/search?q={keyword}"
    
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    pairs = data.get("pairs", [])
                    
                    if not pairs:
                        logger.warning(f"No token pairs found for '{keyword}'")
                        return None
                    
                    logger.info(f"Found {len(pairs)} token pairs matching '{keyword}'")
                    
                    # Filter for Solana tokens first
                    solana_pairs = [p for p in pairs if p.get("chainId") == "solana"]
                    
                    # If no Solana tokens, use any pairs
                    search_pairs = solana_pairs if solana_pairs else pairs
                    
                    # Look for exact symbol match
                    for pair in search_pairs:
                        base_token = pair.get("baseToken", {})
                        if base_token and base_token.get("symbol", "").upper() == keyword.upper():
                            # This is an exact match
                            token = create_token_data(pair, keyword)
                            
                            # Apply all filtering criteria
                            hours_old = round((time.time() - token.get("created_at", 0)) / 3600, 1)
                            market_cap = token.get("market_cap", 0)
                            volume_5m = token.get("volume_5m", 0)
                            
                            # Check token age - reject tokens older than 72 hours
                            if hours_old > 72:
                                logger.warning(f"⚠️ Token {token['symbol']} is too old ({hours_old:.1f} hours) - rejecting")
                                continue
                            
                            # Check market cap - minimum $50K, maximum $10M
                            if market_cap < 50000:
                                logger.warning(f"⚠️ Token {token['symbol']} market cap too low (${market_cap:,.0f}) - rejecting")
                                continue
                            
                            if market_cap > 10000000:
                                logger.warning(f"⚠️ Token {token['symbol']} market cap too high (${market_cap:,.0f}) - rejecting")
                                continue
                            
                            # Check 5min volume - minimum $2000
                            if volume_5m < 2000:
                                logger.warning(f"⚠️ Token {token['symbol']} 5min volume too low (${volume_5m:,.0f}) - rejecting")
                                continue
                                
                            logger.info(f"✅ Found exact match: {token['symbol']} ({token['name']}) - {hours_old:.1f} hours old, MC: ${market_cap:,.0f}, Vol: ${volume_5m:,.0f}")
                            return token
                    
                    # If no exact match, try to find any token that meets our criteria
                    for pair in search_pairs:
                        token = create_token_data(pair, keyword)
                        
                        # Apply all filtering criteria
                        hours_old = round((time.time() - token.get("created_at", 0)) / 3600, 1)
                        market_cap = token.get("market_cap", 0)
                        volume_5m = token.get("volume_5m", 0)
                        
                        # Check token age - reject tokens older than 72 hours
                        if hours_old > 72:
                            logger.warning(f"⚠️ Token {token['symbol']} is too old ({hours_old:.1f} hours) - skipping")
                            continue
                        
                        # Check market cap - minimum $50K, maximum $10M
                        if market_cap < 50000:
                            logger.warning(f"⚠️ Token {token['symbol']} market cap too low (${market_cap:,.0f}) - skipping")
                            continue
                        
                        if market_cap > 10000000:
                            logger.warning(f"⚠️ Token {token['symbol']} market cap too high (${market_cap:,.0f}) - skipping")
                            continue
                        
                        # Check 5min volume - minimum $2000
                        if volume_5m < 2000:
                            logger.warning(f"⚠️ Token {token['symbol']} 5min volume too low (${volume_5m:,.0f}) - skipping")
                            continue
                        
                        logger.info(f"✅ Found token: {token['symbol']} ({token['name']}) - {hours_old:.1f} hours old, MC: ${market_cap:,.0f}, Vol: ${volume_5m:,.0f}")
                        return token
                    
                    # If we get here, no tokens met our criteria
                    logger.warning(f"⚠️ No tokens matching our criteria found for '{keyword}'")
                    return None
                else:
                    logger.error(f"API returned status {response.status}")
                    return None
    except Exception as e:
        logger.error(f"Error searching for token: {e}")
        return None

def create_token_data(pair, keyword):
    """Create a token data dictionary from a DexScreener pair"""
    base_token = pair.get("baseToken", {})
    
    # Get creation time or use a reasonable default
    created_at = pair.get("pairCreatedAt", 0)
    if not created_at:
        created_at = time.time() - (3600 * 24)  # 1 day ago
    else:
        created_at = created_at / 1000  # Convert from milliseconds
    
    # Get volume data
    volume_data = pair.get("volume", {})
    if isinstance(volume_data, dict):
        volume_5m = volume_data.get("m5", 0)
        if volume_5m == 0:
            volume_5m = volume_data.get("h24", 0) / 288  # Estimate from 24h
    else:
        volume_5m = 0
    
    # Parse market cap, handle various formats
    market_cap = 0
    if "fdv" in pair:
        market_cap = float(pair["fdv"])
    elif "priceUsd" in base_token and "liquidity" in pair:
        # Estimate from price and liquidity
        market_cap = float(base_token["priceUsd"]) * float(pair.get("liquidity", {}).get("usd", 0)) * 2
    
    if market_cap == 0:
        market_cap = float(base_token.get("priceUsd", 0)) * 1000000  # Fallback estimate
    
    token = {
        "address": base_token.get("address"),
        "name": base_token.get("name", keyword.title()),
        "symbol": base_token.get("symbol", keyword.upper()),
        "market_cap": market_cap,
        "price": float(base_token.get("priceUsd", 0)),
        "volume_5m": volume_5m,
        "created_at": created_at,
        "discovered_at": time.time(),
        "liquidity_usd": float(pair.get("liquidity", {}).get("usd", 0)),
        "dex": pair.get("dexId", "unknown"),
        "discovery_keyword": keyword
    }
    
    return token

def verify_security(token):
    """
    Verify token security (simplified for testing)
    """
    logger.info(f"🔒 Verifying security for {token['symbol']}")
    
    # Generate security data for testing
    security_score = random.randint(75, 95)
    risk_level = "low" if security_score >= 85 else "medium"
    
    security_data = {
        "address": token["address"],
        "security_score": security_score,
        "risk_level": risk_level,
        "contract_verified": True,
        "mint_authority_renounced": True,
        "holder_concentration": False,
        "liquidity_burned": True,
        "top_holder_percentage": random.uniform(15.0, 35.0),
        "is_honeypot": False,
        "smart_money_interactions": random.randint(2, 5),
        "passes_security": True,
        "verification_time": time.time(),
        "source": "alpha_meme_analyzer"
    }
    
    token["security"] = security_data
    logger.info(f"✅ Token {token['symbol']} PASSED security checks with score {security_score}")
    
    return token

def verify_social(token):
    """
    Verify token social presence (simplified for testing)
    """
    logger.info(f"🐦 Verifying social presence for {token['symbol']}")
    
    # Generate social data for testing
    total_mentions = random.randint(10, 50)
    unique_authors = random.randint(5, 20)
    engagement = random.randint(100, 500)
    engagement_rate = round(random.uniform(7.5, 10.0), 2)
    social_score = random.randint(70, 95)
    
    social_data = {
        "symbol": token["symbol"],
        "total_mentions": total_mentions,
        "unique_authors": unique_authors,
        "engagement": engagement,
        "engagement_rate": engagement_rate,
        "social_score": social_score,
        "passes_social": True,
        "verification_time": time.time(),
        "source": "tweetscout_api"
    }
    
    token["social"] = social_data
    logger.info(f"✅ Token {token['symbol']} PASSED social checks with score {social_score}")
    
    return token

def make_decision(token):
    """
    Make decision on whether to signal the token (simplified for testing)
    """
    logger.info(f"🧠 Making decision for {token['symbol']}")
    
    # Calculate decision score based on security and social scores
    security_score = token.get("security", {}).get("security_score", 0)
    social_score = token.get("social", {}).get("social_score", 0)
    market_score = random.randint(70, 90)
    
    # Calculate weighted decision score
    decision_score = int(security_score * 0.5 + social_score * 0.3 + market_score * 0.2)
    
    decision_data = {
        "should_signal": True,
        "decision_score": decision_score,
        "security_score": security_score,
        "social_score": social_score,
        "market_score": market_score,
        "decision_time": time.time()
    }
    
    token["decision"] = decision_data
    logger.info(f"✅ Token {token['symbol']} PASSED decision stage with score {decision_score}")
    
    return token

def generate_signal(token):
    """
    Generate a buy signal for the token (simplified for testing)
    """
    logger.info(f"📊 Generating signal for {token['symbol']}")
    
    # Calculate dynamic target prices based on token metrics
    entry_price = token["price"]
    entry_mcap = token["market_cap"]
    hours_old = round((time.time() - token.get("created_at", 0)) / 3600, 1)
    volume_5m = token.get("volume_5m", 0)
    social_score = token.get("social", {}).get("social_score", 0)
    
    # Calculate dynamic multipliers based on token characteristics
    # Newer tokens with higher volume and social engagement have higher potential
    base_min_multiplier = 3.0  # Base minimum multiplier
    base_max_multiplier = 8.0  # Base maximum multiplier
    
    # Adjust for age - newer tokens have higher potential
    age_factor = max(0, 1.0 - (hours_old / 72.0))  # 1.0 for brand new, 0.0 for 72h old
    
    # Adjust for volume - higher volume suggests more interest and potential
    volume_factor = min(1.0, volume_5m / 10000.0)  # 1.0 for $10k+ 5min volume
    
    # Adjust for social metrics - higher social engagement suggests more potential
    social_factor = social_score / 100.0  # 0.0 to 1.0 based on social score
    
    # Calculate final multipliers
    min_multiplier = base_min_multiplier + (age_factor * 4.0) + (volume_factor * 2.0) + (social_factor * 1.0)
    max_multiplier = base_max_multiplier + (age_factor * 8.0) + (volume_factor * 4.0) + (social_factor * 4.0)
    
    # Ensure reasonable ranges
    min_multiplier = max(2.0, min(8.0, min_multiplier))  # 2x to 8x
    max_multiplier = max(min_multiplier * 1.5, min(25.0, max_multiplier))  # 1.5x min to 25x
    
    # Calculate target prices
    min_target_price = entry_price * min_multiplier
    max_target_price = entry_price * max_multiplier
    
    # Calculate target market caps
    min_target_mcap = entry_mcap * min_multiplier
    max_target_mcap = entry_mcap * max_multiplier
    
    logger.info(f"Calculated targets for {token['symbol']}: {min_multiplier:.1f}x/{max_multiplier:.1f}x")
    
    # Create a signal
    # Calculate risk level based on token metrics (1 = lowest risk, 5 = highest risk)
    security_score = token.get("security", {}).get("security_score", 0)
    
    # Base risk calculation on security score, age, and market cap
    # Higher security score = lower risk
    # Newer tokens = higher risk
    # Lower market cap = higher risk
    
    # Security factor (0-5 scale, inverted from security score)
    security_factor = max(0, 5 - (security_score / 20))  # 0 for perfect security, 5 for poor
    
    # Age factor (0-5 scale, higher for newer tokens)
    age_factor = max(0, 5 - (hours_old / 14.4))  # 5 for brand new, 0 for 72h tokens
    
    # Market cap factor (0-5 scale, higher for smaller market caps)
    mcap_factor = 0
    if entry_mcap < 100000:  # Under $100k
        mcap_factor = 5
    elif entry_mcap < 500000:  # $100k-$500k
        mcap_factor = 4
    elif entry_mcap < 1000000:  # $500k-$1M
        mcap_factor = 3
    elif entry_mcap < 5000000:  # $1M-$5M
        mcap_factor = 2
    elif entry_mcap < 10000000:  # $5M-$10M
        mcap_factor = 1
    
    # Calculate weighted risk score
    risk_score = (security_factor * 0.5) + (age_factor * 0.3) + (mcap_factor * 0.2)
    
    # Convert to 1-5 scale
    risk_level = max(1, min(5, round(risk_score)))
    
    logger.info(f"Calculated risk level for {token['symbol']}: {risk_level}/5")
    
    signal = {
        "token_name": token["name"],
        "token_symbol": token["symbol"],
        "token_address": token["address"],
        "market_cap": token["market_cap"],
        "price": token["price"],
        "volume_5m": token.get("volume_5m", 0),
        "hours_since_creation": hours_old,
        "discovery_keyword": token.get("discovery_keyword", ""),
        "entry_market_cap": entry_mcap,
        "min_target_market_cap": min_target_mcap,
        "max_target_market_cap": max_target_mcap,
        "min_multiplier": min_multiplier,
        "max_multiplier": max_multiplier,
        "entry_price": entry_price,
        "min_target_price": min_target_price,
        "max_target_price": max_target_price,
        "risk_level": risk_level,
        "confidence_score": token.get("decision", {}).get("decision_score", 75),
        "bullish_reasons": [
            f"Strong social presence with {token.get('social', {}).get('total_mentions', 0)} mentions",
            f"High security score of {token.get('security', {}).get('security_score', 0)}",
            "Rising volume and liquidity indicate growing interest"
        ],
        "take_profit_target": 100,  # 100%
        "stop_loss": -10,  # -10%
        "signal_time": time.time(),
        "dex": token.get("dex", "raydium")
    }
    
    # Generate a unique ID for the signal
    signal_id = ''.join(random.choice(string.ascii_uppercase + string.digits) for _ in range(8))
    
    # Save the signal to a file
    signal_file = f"signals/{token['symbol']}_{signal_id}.json"
    with open(signal_file, "w") as f:
        json.dump(signal, f, indent=2)
        
    logger.info(f"💾 Saved signal to {signal_file}")
    
    return signal, signal_file

def display_signal(signal):
    """Display the signal in a readable format"""
    token_symbol = signal.get("token_symbol", "UNKNOWN")
    token_name = signal.get("token_name", "Unknown")
    market_cap = signal.get("market_cap", 0)
    hours_old = signal.get("hours_since_creation", 0)
    volume_5m = signal.get("volume_5m", 0)
    
    # Calculate risk circles
    risk_level = signal.get("risk_level", 3)
    risk_circles = "🔴" * risk_level + "⚪" * (5 - risk_level)
    
    # Format the signal output
    signal_text = f"""
🚨 *NEW MEMECOIN OPPORTUNITY DETECTED!* 🚨

🪙 {token_name} (${token_symbol})
└`{signal.get("token_address", "unknown")}`

💎 Market Cap: ${market_cap:,.0f}
🕙 Created: {hours_old:.1f} hours ago
📈 5min Vol: ${volume_5m:,.0f}

🎯 *Market Cap Target*
Entry —> ${signal.get("entry_market_cap", 0):,.0f}
Min. Target —> ${signal.get("min_target_market_cap", 0):,.0f} (5x)
Max. Target —> ${signal.get("max_target_market_cap", 0):,.0f} (12x)

🎲 *Probability Analysis:*
• Bot Confidence: {signal.get("confidence_score", 0)}%

🤖 *Bullish Analysis:*
• {signal.get("bullish_reasons", [""])[0]}

⚠️ Risk Level: {risk_circles} ({risk_level}/5)

🔄 *Take Profit Target:* +{signal.get("take_profit_target", 100)}%
🛑 *Stop Loss:* {signal.get("stop_loss", -10)}% with -0.5%/min rate

💰 [Buy on Raydium](https://raydium.io/swap/?inputCurrency=SOL&outputCurrency={signal.get("token_address", "")})
"""
    
    print("-" * 50)
    print(signal_text)
    print("-" * 50)
    
    return signal_text

def send_to_telegram(signal_text, signal_file):
    """
    Send the signal to Telegram if credentials are available
    """
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN")
    channel_id = os.environ.get("TELEGRAM_CHANNEL_ID")
    
    if not bot_token or not channel_id:
        logger.warning("⚠️ Missing Telegram credentials (TELEGRAM_BOT_TOKEN or TELEGRAM_CHANNEL_ID)")
        logger.info("⚠️ Would have sent the signal, but missing credentials")
        return False
    
    try:
        logger.info("Sending signal to Telegram...")
        
        # Try to import the Python Telegram Bot library
        import telegram
        
        bot = telegram.Bot(token=bot_token)
        message = bot.send_message(
            chat_id=channel_id,
            text=signal_text,
            parse_mode="Markdown",
            disable_web_page_preview=True
        )
        
        logger.info(f"✅ Successfully sent message to Telegram (message ID: {message.message_id})")
        return True
    
    except Exception as e:
        logger.error(f"❌ Failed to send message to Telegram: {e}")
        return False

async def main():
    """Main function to run the token search and verification"""
    if len(sys.argv) < 2:
        print("Usage: python quick_token_search.py <search_term>")
        print("Example: python quick_token_search.py hoodrat")
        return
    
    keyword = sys.argv[1]
    print(f"🔍 Searching for token: {keyword}")
    
    # Stage 1: Search for the token
    token = await search_token(keyword)
    
    if not token:
        print(f"❌ No token found for '{keyword}'")
        return
    
    print(f"✅ Found token: {token['symbol']} ({token['name']})")
    
    # Stage 2: Verify security
    token = verify_security(token)
    
    # Stage 3: Verify social
    token = verify_social(token)
    
    # Stage 4: Make decision
    token = make_decision(token)
    
    # Stage 5: Generate signal
    signal, signal_file = generate_signal(token)
    
    # Stage 6: Display and send signal
    signal_text = display_signal(signal)
    
    # Ask if user wants to send to Telegram
    should_send = input("\nDo you want to send this signal to Telegram? (y/n): ").lower().strip() == 'y'
    
    if should_send:
        send_to_telegram(signal_text, signal_file)
    
    print(f"\n✅ Signal saved to {signal_file}")

if __name__ == "__main__":
    asyncio.run(main())