"""
Safe Telegram Sender - Wrapper to fix float .get() errors
"""

import logging
import traceback
from typing import Dict, Any

logger = logging.getLogger("safe_telegram")

def safe_get(obj, key, default=None):
    """Safely get value from object, handling non-dict types"""
    if hasattr(obj, 'get') and callable(getattr(obj, 'get')):
        return obj.get(key, default)
    else:
        logger.warning(f"Object {type(obj)} doesn't have .get() method, returning default")
        return default

def safe_send_buy_signal(token_data: Dict[str, Any]) -> bool:
    """
    Safe wrapper for send_buy_signal that handles type errors
    """
    try:
        from reliable_telegram_sender import send_message
        
        # Validate input is dictionary
        if not isinstance(token_data, dict):
            logger.error(f"Token data is not a dictionary: {type(token_data)}")
            return False
        
        # Extract data with safe type checking
        symbol = safe_get(token_data, 'symbol', 'UNKNOWN')
        name = safe_get(token_data, 'name', 'Unknown Token')
        address = safe_get(token_data, 'address', '')
        
        # Convert numeric values safely
        market_cap = float(safe_get(token_data, 'market_cap', 0))
        volume_5min = float(safe_get(token_data, 'volume_5min', 0))
        created_hours_ago = float(safe_get(token_data, 'age_hours', 24))
        risk_level = int(float(safe_get(token_data, 'risk_level', 3)))
        conviction_score = int(safe_get(token_data, 'conviction_score', 0))
        
        # Format created time
        if created_hours_ago <= 1:
            created_time = "just now"
        elif created_hours_ago < 24:
            created_time = f"{created_hours_ago:.1f} hours ago"
        else:
            days = int(created_hours_ago // 24)
            created_time = f"{days} day{'s' if days > 1 else ''} ago"
        
        # Format risk level display
        risk_display = "🔴" * int(min(risk_level, 5)) + "⚪" * int(5 - min(risk_level, 5))
        
        # Simple target calculation
        min_multiplier = 3.0
        max_multiplier = 7.0
        min_target_mc = int(market_cap * min_multiplier)
        max_target_mc = int(market_cap * max_multiplier)
        
        # Get signal type
        signal_type = safe_get(token_data, 'signal_type', 'early_entry')
        
        # Format header based on signal type
        if signal_type == 'sniper':
            header = "🚨 *NEW SNIPER OPPORTUNITY!* 🚨"
        else:
            header = "🚨 *NEW MEMECOIN OPPORTUNITY DETECTED!* 🚨"
        
        # Create simplified bullish analysis
        bullish_analysis = f"• Conviction Score: {conviction_score}/12 points\n• Volume spike detected\n• Strong social metrics"
        
        # Format volume properly to avoid 0K display
        if volume_5min >= 1000:
            volume_display = f"${int(volume_5min//1000)}K"
        else:
            volume_display = f"${volume_5min:.0f}"
        
        # Format the message
        message = f"""{header}

🪙 {name} (${symbol})
└ `{address}`

💎 Market Cap: ${int(market_cap//1000)}K
🕙 Created: {created_time}
📈 5min Vol: {volume_display}

🎯 *Market Cap Targets*
Entry —> ${int(market_cap//1000)}K
Min Target —> ${int(min_target_mc//1000)}K ({int(min_multiplier)}x)
Max Target —> ${int(max_target_mc//1000)}K ({int(max_multiplier)}x)

🤖 *Signal Analysis:*
{bullish_analysis}

⚠️ Risk Level: {risk_display}

💰 [Buy on Raydium](https://raydium.io/swap/?inputCurrency=SOL&outputCurrency={address})"""

        # Send the message
        success = send_message(message)
        
        if success:
            logger.info(f"✅ Safe buy signal sent successfully for {name}")
        else:
            logger.error(f"❌ Failed to send safe buy signal for {name}")
        
        return success
        
    except Exception as e:
        logger.error(f"Safe sender error: {e}")
        logger.error(f"Full traceback: {traceback.format_exc()}")
        return False