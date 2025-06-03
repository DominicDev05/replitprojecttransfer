#!/usr/bin/env python3
"""
Telegram Fix Test - Isolate and Fix the Float .get() Error
"""

import logging
import traceback

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("telegram_fix")

def safe_get(obj, key, default=None):
    """Safely get value from object, handling non-dict types"""
    if hasattr(obj, 'get') and callable(getattr(obj, 'get')):
        return obj.get(key, default)
    else:
        return default

def test_telegram_fix():
    """Test the Telegram formatting with the exact data that caused the error"""
    
    # Exact token data that caused the error
    token_data = {
        'name': 'Pioneer Sends Their Regards',
        'symbol': 'PIONEER', 
        'address': 'DigZWfc1DRGUSreE4Wjyn8SZqkewPR7p4HDN7mVvtCJt',
        'market_cap': 15000.0,
        'volume_5min': 13.918,
        'volume_30min_avg': 6.959,
        'conviction_score': 9,
        'signal_type': 'early_entry',
        'age_hours': 12.5,
        'confidence_score': 75,
        'risk_level': 3,
        'social': {
            'tweet_count': 20,
            'unique_users': 16,
            'avg_engagement': 2481.75,
            'social_score': 85
        }
    }
    
    try:
        logger.info("Testing Telegram formatting with problematic data...")
        
        # Extract data with safe type checking
        symbol = safe_get(token_data, 'symbol', 'UNKNOWN')
        name = safe_get(token_data, 'name', 'Unknown Token')
        address = safe_get(token_data, 'address', '')
        
        # Convert numeric values safely
        confidence = int(float(safe_get(token_data, 'confidence_score', 75)))
        market_cap = float(safe_get(token_data, 'market_cap', 0))
        volume_5min = float(safe_get(token_data, 'volume_5min', 0))
        created_hours_ago = float(safe_get(token_data, 'age_hours', 24))
        risk_level = int(float(safe_get(token_data, 'risk_level', 3)))
        
        logger.info(f"Basic data extracted successfully: {name}")
        
        # Test social data extraction (common source of errors)
        social_data = safe_get(token_data, 'social', {})
        if not isinstance(social_data, dict):
            social_data = {}
            
        total_mentions = int(float(safe_get(social_data, 'total_mentions', 0)))
        social_score = float(safe_get(social_data, 'social_score', 0))
        
        logger.info(f"Social data extracted successfully: mentions={total_mentions}, score={social_score}")
        
        # Test risk display creation
        risk_display = "🔴" * int(min(risk_level, 5)) + "⚪" * int(5 - min(risk_level, 5))
        
        logger.info(f"Risk display created: {risk_display}")
        
        # Test message formatting
        created_time = f"{created_hours_ago:.1f} hours ago"
        
        message = f"""🚨 *TEST SIGNAL* 🚨

🪙 {name} (${symbol})
📐 `{address}`

💎 Market Cap: ${int(market_cap//1000)}K
🕙 Created: {created_time}
📈 5min Vol: ${int(volume_5min//1000)}K

⚠️ Risk Level: {risk_display}
🎯 Bot Confidence: {confidence}%"""

        logger.info("Message formatted successfully!")
        logger.info(f"Message preview:\n{message}")
        
        return True
        
    except Exception as e:
        logger.error(f"ERROR: {e}")
        logger.error(f"TRACEBACK: {traceback.format_exc()}")
        return False

if __name__ == "__main__":
    success = test_telegram_fix()
    if success:
        print("✅ Telegram formatting test PASSED!")
    else:
        print("❌ Telegram formatting test FAILED!")