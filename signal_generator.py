import logging
from datetime import datetime

logger = logging.getLogger(__name__)

def format_market_cap(market_cap):
    """Format market cap with appropriate suffix (K, M, B)"""
    if market_cap >= 1_000_000_000:
        return f"${market_cap / 1_000_000_000:.2f}B"
    elif market_cap >= 1_000_000:
        return f"${market_cap / 1_000_000:.2f}M"
    elif market_cap >= 1_000:
        return f"${market_cap / 1_000:.2f}K"
    else:
        return f"${market_cap:.2f}"

def generate_risk_circles(risk_level):
    """Generate red circle emojis based on risk level (1-5)"""
    return "🔴" * min(5, max(1, risk_level))

def generate_buy_signal(
    token_name, token_symbol, token_address, market_cap, token_age,
    is_pump_fun, is_dex_screener_paid, vol_5min, min_target_mc, max_target_mc,
    confidence_score, social_score, risk_level
):
    """
    Generate a buy signal message
    
    Parameters:
    - Various token details and targets
    
    Returns:
    - str: Formatted buy signal message
    """
    try:
        # Format market caps
        formatted_mc = format_market_cap(market_cap)
        formatted_min_target = format_market_cap(min_target_mc)
        formatted_max_target = format_market_cap(max_target_mc)
        
        # Format risk circles
        risk_circles = generate_risk_circles(risk_level)
        
        # Build the message
        message = f"""🚨 NEW MEMECOIN OPPORTUNITY DETECTED! 🚨

🪙 {token_name} (${token_symbol})
└{token_address}

💎 Market Cap: {formatted_mc}
🕙 Created: {token_age}"""

        if is_pump_fun:
            message += "\n💊 pump.fun Token"
            
        message += f"\n🦅 DexScreener Paid?: {'✅' if is_dex_screener_paid else '❌'}"
        
        if vol_5min:
            message += f"\n📈5min Vol: ${vol_5min:,.2f}"
        
        message += f"""

🎯 Market Cap Target 
Entry —> {formatted_mc}
Min. Target —> {formatted_min_target} (5x)
Max. Target —> {formatted_max_target} (12x)

🎲 Probability Analysis:
• Bot Confidence: {confidence_score:.1f}%

🤖 Bullish Analysis:
• Social Score: {social_score:.1f}%

⚠️ Risk Level: {risk_circles}/5"""

        return message
    
    except Exception as e:
        logger.error(f"Error generating buy signal: {e}", exc_info=True)
        return "Error generating buy signal"

def generate_take_profit_signal(
    token_id, token_name, token_symbol, token_address, entry_mc, current_mc,
    token_age, gain_x, gain_percent, take_out_percent, new_min_target, new_max_target,
    updated_confidence, social_score, risk_level
):
    """
    Generate a take profit signal message
    
    Parameters:
    - Various token details and performance metrics
    
    Returns:
    - str: Formatted take profit signal message
    """
    try:
        # Format market caps
        formatted_entry_mc = format_market_cap(entry_mc)
        formatted_current_mc = format_market_cap(current_mc)
        formatted_new_min_target = format_market_cap(new_min_target)
        formatted_new_max_target = format_market_cap(new_max_target)
        
        # Format risk circles
        risk_circles = generate_risk_circles(risk_level)
        
        # Build the message
        message = f"""🚨 TAKE PROFIT! 🚨

🪙 {token_name} (${token_symbol})
└{token_address}

💎 Market Cap: {formatted_current_mc}
    └ Called at: {formatted_entry_mc}
🕙 Created: {token_age}
📈 Performance: {gain_x:.2f}x ({gain_percent:.1f}%)
🤑 TAKE OUT {take_out_percent}% 

🎯 UPDATED TARGETS:  
Entry —> {formatted_entry_mc}
Min. Target —> {formatted_new_min_target}
Max. Target —> {formatted_new_max_target}

🎲 Probability Analysis:
• Bot Confidence: {updated_confidence:.1f}%

🤖 Bullish Analysis:
• Social Score: {social_score:.1f}%

⚠️ Risk Level: {risk_circles}/5"""

        return message
    
    except Exception as e:
        logger.error(f"Error generating take profit signal: {e}", exc_info=True)
        return "Error generating take profit signal"

def generate_sell_signal(
    token_id, token_name, token_symbol, token_address, entry_mc, current_mc,
    token_age, gain_x, gain_percent, min_target, max_target, confidence, social_score
):
    """
    Generate a sell signal message
    
    Parameters:
    - Various token details and performance metrics
    
    Returns:
    - str: Formatted sell signal message
    """
    try:
        # Format market caps
        formatted_entry_mc = format_market_cap(entry_mc)
        formatted_current_mc = format_market_cap(current_mc)
        formatted_min_target = format_market_cap(min_target)
        formatted_max_target = format_market_cap(max_target)
        
        # Build the message
        message = f"""🚨 SELL! 🚨

🪙 {token_name} (${token_symbol})
└{token_address}

💎 Market Cap: {formatted_current_mc}
    └ Called at: {formatted_entry_mc}
🕙 Created: {token_age}
📈 Performance: {gain_x:.2f}x ({gain_percent:.1f}%)

🎯 TARGETS:  
Entry —> {formatted_entry_mc}
Min. Target —> {formatted_min_target}
Max. Target —> {formatted_max_target}

🎲 Probability Analysis:
• Bot Confidence: {confidence:.1f}%

🤖 Bullish Analysis:
• Social Score: {social_score:.1f}%

⚠️ Risk Level: 🔴🔴🔴🔴🔴

(We apologize for the bot's poor performance on this trade. We will analyze what went wrong to improve in the future.)"""

        return message
    
    except Exception as e:
        logger.error(f"Error generating sell signal: {e}", exc_info=True)
        return "Error generating sell signal"

def should_take_profit(performance_data):
    """
    Determine if take profit should be triggered
    
    Parameters:
    - performance_data: Dictionary with token performance metrics
    
    Returns:
    - bool: True if take profit should be triggered
    """
    # Get relevant metrics
    price_change = performance_data.get('price_change', 0)
    volume_change = performance_data.get('volume_change', 0)
    social_score_change = performance_data.get('social_score_change', 0)
    is_price_spiking = performance_data.get('is_price_spiking', False)
    
    # Take profit when:
    # 1. Token is up 50% or more
    # 2. Price is spiking
    # 3. Volume is up
    # 4. Or: social hype or price strength is decreasing while in profit
    
    # Condition 1: Token is up 50% or more with good volume
    if price_change >= 50 and volume_change > 0:
        return True
    
    # Condition 2: Price is spiking with good volume
    if is_price_spiking and volume_change > 20:
        return True
    
    # Condition 3: In profit but social hype or price strength decreasing
    if price_change >= 20 and (social_score_change < -10 or volume_change < -20):
        return True
    
    return False

def should_sell(performance_data):
    """
    Determine if sell should be triggered
    
    Parameters:
    - performance_data: Dictionary with token performance metrics
    
    Returns:
    - bool: True if sell should be triggered
    """
    # Get relevant metrics
    price_change = performance_data.get('price_change', 0)
    price_change_rate = performance_data.get('price_change_rate', 0)  # % change per minute
    volume_change = performance_data.get('volume_change', 0)
    social_score = performance_data.get('social_score', 0)
    social_score_change = performance_data.get('social_score_change', 0)
    
    # Sell when:
    # 1. Price, volume, and social score rapidly drop
    # 2. Token shows signs of crashing
    
    # Condition 1: Rapid price drop
    if price_change_rate < -2 and volume_change < -30:  # Losing >2% per minute with volume declining
        return True
    
    # Condition 2: Price dropping with social score collapsing
    if price_change < -10 and social_score_change < -30:
        return True
    
    # Condition 3: Price strength and social score both collapsing
    if price_change < 0 and volume_change < -40 and social_score < 20:
        return True
    
    return False
