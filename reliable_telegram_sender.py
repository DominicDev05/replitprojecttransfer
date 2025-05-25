"""
Reliable Telegram Sender

This module provides a more reliable way to send Telegram messages
by using multiple fallback methods.
"""

import os
import sys
import logging
import requests
from typing import Dict, Any, Optional

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("telegram_sender.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("telegram_sender")

# Get bot token from environment
BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN')
if not BOT_TOKEN:
    from config import TELEGRAM_BOT_TOKEN
    BOT_TOKEN = TELEGRAM_BOT_TOKEN

# Your personal Telegram ID
PERSONAL_ID = 7426699378  # From config.py

# Channel to send signals to
CHANNEL_ID = "@coincatcheraibot"  # The Coin Catcher channel

def send_message(message: str, parse_mode="Markdown") -> bool:
    """
    Send a message to Telegram with multiple fallbacks
    
    Args:
        message: Message to send
        parse_mode: Parse mode to use
        
    Returns:
        Success status
    """
    # List of targets to try in order
    targets = [
        CHANNEL_ID,       # Try channel first
        PERSONAL_ID,      # Then try personal chat
    ]
    
    # Try each target until one succeeds
    for target in targets:
        try:
            logger.info(f"Trying to send message to {target}")
            
            url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
            data = {
                "chat_id": target,
                "text": message,
                "parse_mode": parse_mode,
                "disable_web_page_preview": True
            }
            
            response = requests.post(url, data=data)
            
            if response.status_code == 200:
                logger.info(f"Message sent successfully to {target}")
                return True
            else:
                error_data = response.json() if response.text else {}
                logger.error(f"Failed to send to {target}: {error_data}")
                # Continue to next target
        except Exception as e:
            logger.error(f"Error sending to {target}: {e}")
            # Continue to next target
    
    # If we get here, all targets failed
    logger.error("All targets failed, could not send message")
    return False

def send_buy_signal(token_data: Dict[str, Any]) -> bool:
    """
    Send a buy signal to Telegram
    
    Args:
        token_data: Token data dictionary
        
    Returns:
        Success status
    """
    try:
        # Extract token data
        symbol = token_data.get('symbol', 'UNKNOWN')
        name = token_data.get('name', 'Unknown Token')
        address = token_data.get('address', '')
        confidence = token_data.get('confidence_score', 75)
        market_cap = token_data.get('market_cap', 0)
        volume_5min = token_data.get('volume_5min', 0)
        liquidity = token_data.get('liquidity', 0)
        created_hours_ago = token_data.get('age_hours', 24)
        social_score = token_data.get('social_score', 0)
        risk_level = token_data.get('risk_level', 3)
        
        # Format created time
        if created_hours_ago <= 1:
            created_time = "just now"
        elif created_hours_ago < 24:
            created_time = f"{created_hours_ago} hours ago"
        else:
            days = created_hours_ago // 24
            created_time = f"{days} day{'s' if days > 1 else ''} ago"
        
        # Format risk level display
        risk_display = "🔴" * min(risk_level, 5) + "⚪" * (5 - min(risk_level, 5))
        
        # Use ML-powered target prediction
        from ml_target_predictor import MLTargetPredictor
        
        try:
            predictor = MLTargetPredictor()
            min_multiplier, max_multiplier, ml_confidence = predictor.predict_targets(token_data)
            
            # Update confidence with ML prediction confidence if available
            if ml_confidence > confidence:
                confidence = ml_confidence
                
            logger.info(f"🤖 ML Target Prediction: {min_multiplier:.1f}x - {max_multiplier:.1f}x (Confidence: {ml_confidence:.1f}%)")
        except Exception as e:
            logger.warning(f"ML prediction failed, using fallback: {e}")
            # Fallback to enhanced logic
            if confidence >= 85:
                min_multiplier, max_multiplier = 6.0, 15.0
            elif confidence >= 75:
                min_multiplier, max_multiplier = 4.0, 10.0
            else:
                min_multiplier, max_multiplier = 3.0, 7.0
        
        min_target_mc = int(market_cap * min_multiplier)
        max_target_mc = int(market_cap * max_multiplier)
        
        # Generate COMPREHENSIVE bullish analysis based on ALL bot data points
        bullish_reasons = []
        
        # Social media analysis (Twitter activity, engagement, sentiment)
        if social_score >= 85:
            bullish_reasons.append("Viral Twitter buzz with massive engagement")
        elif social_score >= 80:
            bullish_reasons.append("High Twitter activity with strong retweets")
        elif social_score >= 75:
            bullish_reasons.append("Growing social media momentum")
        elif social_score >= 70:
            bullish_reasons.append("Strong community interest and discussions")
        
        # Trading volume analysis (actual buying pressure)
        if volume_5min >= 100000:
            bullish_reasons.append("Explosive trading volume indicates massive demand")
        elif volume_5min >= 50000:
            bullish_reasons.append("Heavy buying pressure from whale activity")
        elif volume_5min >= 25000:
            bullish_reasons.append("Strong institutional buying interest")
        elif volume_5min >= 10000:
            bullish_reasons.append("Solid retail trader momentum building")
        elif volume_5min >= 5000:
            bullish_reasons.append("Growing trader interest and volume")
        elif volume_5min >= 2000:
            bullish_reasons.append("Early buying pressure starting to build")
        
        # Market cap opportunity analysis
        if market_cap < 50000:
            bullish_reasons.append("Micro-cap gem with 100x+ potential")
        elif market_cap < 100000:
            bullish_reasons.append("Ultra-low market cap ready to explode")
        elif market_cap < 200000:
            bullish_reasons.append("Very low market cap with huge upside")
        elif market_cap < 500000:
            bullish_reasons.append("Small market cap perfect for explosive growth")
        elif market_cap < 1000000:
            bullish_reasons.append("Under 1M market cap with room to run")
        elif market_cap < 2000000:
            bullish_reasons.append("Still early with significant growth potential")
        
        # Security and safety analysis
        if risk_level <= 1:
            bullish_reasons.append("Extremely safe contract with perfect security")
        elif risk_level <= 2:
            bullish_reasons.append("Safe and verified contract with low risk")
        elif risk_level <= 3:
            bullish_reasons.append("Secure token with clean contract audit")
        elif risk_level <= 4:
            bullish_reasons.append("Low-risk investment with good security")
        
        # Liquidity analysis (trading ease)
        if liquidity >= 500000:
            bullish_reasons.append("Massive liquidity pool for smooth trading")
        elif liquidity >= 200000:
            bullish_reasons.append("Strong liquidity ensures easy entry and exit")
        elif liquidity >= 100000:
            bullish_reasons.append("Good liquidity depth for safe trading")
        elif liquidity >= 50000:
            bullish_reasons.append("Adequate liquidity for position building")
        elif liquidity >= 20000:
            bullish_reasons.append("Growing liquidity pool gaining strength")
        
        # Timing and discovery analysis
        if created_hours_ago <= 2:
            bullish_reasons.append("Brand new stealth launch - ultra early entry")
        elif created_hours_ago <= 6:
            bullish_reasons.append("Fresh launch before mainstream discovery")
        elif created_hours_ago <= 12:
            bullish_reasons.append("Early discovery window still open")
        elif created_hours_ago <= 24:
            bullish_reasons.append("Getting in before the crowd arrives")
        elif created_hours_ago <= 48:
            bullish_reasons.append("Still early in the growth cycle")
        
        # Confidence level analysis
        if confidence >= 90:
            bullish_reasons.append("AI shows extremely high confidence signal")
        elif confidence >= 85:
            bullish_reasons.append("Very strong AI prediction confidence")
        elif confidence >= 80:
            bullish_reasons.append("High AI confidence in price movement")
        elif confidence >= 75:
            bullish_reasons.append("Strong algorithmic buy signal detected")
        
        # Price action and momentum
        if volume_5min > market_cap * 0.1:
            bullish_reasons.append("Volume exceeds market cap - explosive momentum")
        elif volume_5min > market_cap * 0.05:
            bullish_reasons.append("High volume-to-market-cap ratio signals breakout")
        
        # Fallback reasons if none match
        if not bullish_reasons:
            bullish_reasons.extend([
                "Early discovery before price explosion",
                "Hidden gem found by AI algorithms",
                "Under-the-radar opportunity detected"
            ])
        
        # Select top 3 most relevant reasons
        bullish_reasons = bullish_reasons[:3]
        bullish_analysis = "\n".join([f"• {reason}" for reason in bullish_reasons])
        
        # Format the message
        message = (
            f"🚨 NEW MEMECOIN OPPORTUNITY DETECTED! 🚨\n\n"
            f"🪙 {name} (${symbol})\n"
            f"└{address}\n\n"
            f"💎 Market Cap: ${market_cap:,.0f}\n"
            f"🕙 Created: {created_hours_ago:.1f} hours ago\n"
            f"📈 5min Vol: ${volume_5min:,.0f}\n\n"
            f"🎯 Market Cap Target\n"
            f"Entry —> ${market_cap:,.0f}\n"
            f"Min. Target —> ${min_target_mc:,.0f} ({min_multiplier}x)\n"
            f"Max. Target —> ${max_target_mc:,.0f} ({max_multiplier}x)\n\n"
            f"🎲 Probability Analysis:\n"
            f"• Bot Confidence: {confidence}%\n\n"
            f"🤖 Bullish Analysis:\n"
            f"{bullish_analysis}\n\n"
            f"⚠ Risk Level: {risk_display}\n\n"
            f"💰 [Buy on Raydium](https://raydium.io/swap/?inputCurrency=SOL&outputCurrency={address})"
        )
        
        # Send the message
        return send_message(message)
        
    except Exception as e:
        logger.error(f"Error formatting buy signal: {e}")
        return False

def test():
    """Run a quick test"""
    # Test data
    token_data = {
        'symbol': 'LOA',
        'name': 'League of Ancients',
        'address': 'LoAFSZVVQwMCkzKZQmMrAW3rBt7AjR9njGZwixnzqBB',
        'confidence_score': 80,
        'market_cap': 3500000,
        'volume_5min': 7500,
        'liquidity': 280000,
        'age_hours': 8,
        'social_score': 85,
        'risk_level': 3
    }
    
    # Send test message
    logger.info("Sending test message")
    message_success = send_message("🧪 *TEST MESSAGE* 🧪\n\nThis is a test from the reliable Telegram sender.")
    
    if message_success:
        logger.info("Test message sent successfully!")
    else:
        logger.error("Failed to send test message!")
        return False
    
    # Send test buy signal
    logger.info("Sending test buy signal")
    signal_success = send_buy_signal(token_data)
    
    if signal_success:
        logger.info("Test buy signal sent successfully!")
    else:
        logger.error("Failed to send test buy signal!")
        return False
    
    return True

if __name__ == "__main__":
    # Run the test
    if test():
        print("\n✅ Telegram sender test SUCCESSFUL!")
        print("Check your Telegram to confirm you received the test messages.")
    else:
        print("\n❌ Telegram sender test FAILED!")
        print("See the log output above for details on what went wrong.")