import logging
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

def format_market_cap(value):
    """
    Format market cap with appropriate suffix (K, M, B)
    
    Parameters:
    - value: Numeric market cap value
    
    Returns:
    - str: Formatted market cap string
    """
    if value >= 1_000_000_000:
        return f"${value / 1_000_000_000:.2f}B"
    elif value >= 1_000_000:
        return f"${value / 1_000_000:.2f}M"
    elif value >= 1_000:
        return f"${value / 1_000:.2f}K"
    else:
        return f"${value:.2f}"

def format_token_age(created_at):
    """
    Format token age in a human-readable format
    
    Parameters:
    - created_at: Datetime object of token creation
    
    Returns:
    - str: Formatted token age string
    """
    if not created_at:
        return "Unknown"
    
    now = datetime.now()
    delta = now - created_at
    
    if delta.days > 30:
        months = delta.days // 30
        return f"{months} {'month' if months == 1 else 'months'}"
    elif delta.days > 0:
        return f"{delta.days} {'day' if delta.days == 1 else 'days'}"
    elif delta.seconds // 3600 > 0:
        hours = delta.seconds // 3600
        return f"{hours} {'hour' if hours == 1 else 'hours'}"
    elif delta.seconds // 60 > 0:
        minutes = delta.seconds // 60
        return f"{minutes} {'minute' if minutes == 1 else 'minutes'}"
    else:
        return "Just created"

def truncate_address(address, chars=4):
    """
    Truncate a long address for display
    
    Parameters:
    - address: The full address string
    - chars: Number of characters to keep at start and end
    
    Returns:
    - str: Truncated address
    """
    if not address or len(address) <= chars * 2:
        return address
    
    return f"{address[:chars]}...{address[-chars:]}"

def calculate_risk_level(market_cap, social_score, is_pump_fun, is_dex_screener_paid):
    """
    Calculate risk level (1-5) based on token metrics
    
    Parameters:
    - market_cap: Current market cap
    - social_score: Social score (0-100)
    - is_pump_fun: Whether it's a pump.fun token
    - is_dex_screener_paid: Whether DexScreener is paid
    
    Returns:
    - int: Risk level (1-5)
    """
    risk_level = 3  # Start with medium risk
    
    # Lower risk for larger market cap
    if market_cap > 500_000:
        risk_level -= 1
    elif market_cap < 50_000:
        risk_level += 1
    
    # Lower risk for higher social score
    if social_score > 70:
        risk_level -= 1
    elif social_score < 30:
        risk_level += 1
    
    # Lower risk for pump.fun tokens (they tend to be verified)
    if is_pump_fun:
        risk_level -= 1
    
    # Lower risk if DexScreener is paid
    if is_dex_screener_paid:
        risk_level -= 1
    
    # Ensure risk level is between 1 and 5
    return max(1, min(5, risk_level))
