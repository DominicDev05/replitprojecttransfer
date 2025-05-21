#!/usr/bin/env python3
"""
Enhanced Target Calculator

This module provides improved market cap and price target calculations
for Solana tokens based on market size, security, social metrics, and age.
"""

import logging
from typing import Dict, Any, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("target_calculator")

def calculate_enhanced_targets(token_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Calculate enhanced market cap and price targets based on token metrics.
    
    Args:
        token_data: Token data including market cap, security score, social score, etc.
        
    Returns:
        Updated token data with target information
    """
    # Extract required metrics
    market_cap = token_data.get('market_cap', 0)
    circulating_supply = token_data.get('circulating_supply', 0)
    current_price = token_data.get('price', 0)
    security_score = token_data.get('security_score', 50)
    social_score = token_data.get('social_score', 50)
    age_hours = token_data.get('age_hours', 24)  # Default to 24 hours if not provided
    
    # If circulating supply is not available, estimate it from market cap and price
    if circulating_supply == 0 and current_price > 0:
        circulating_supply = market_cap / current_price
    
    # If we still don't have circulating supply, set a default for calculations
    if circulating_supply == 0:
        circulating_supply = 1000000000  # 1 billion tokens as default
        logger.warning(f"No circulating supply data for {token_data.get('symbol', 'Unknown')}, using default 1B")
    
    # Step 1: Determine base multiplier range based on market cap size
    base_roi_min, base_roi_max = get_base_roi_multipliers(market_cap)
    
    # Step 2: Adjust multipliers based on security, social, and age factors
    adjusted_roi = adjust_roi_multipliers(base_roi_min, base_roi_max, security_score, social_score, age_hours)
    
    # Step 3: Calculate target market caps
    min_target_market_cap = market_cap * adjusted_roi['min']
    max_target_market_cap = market_cap * adjusted_roi['max']
    
    # Step 4: Calculate target prices (if circulating supply is available)
    min_target_price = min_target_market_cap / circulating_supply if circulating_supply > 0 else 0
    max_target_price = max_target_market_cap / circulating_supply if circulating_supply > 0 else 0
    
    # Calculate a reasonable take profit price (at 60% of the way to max target)
    take_profit_price = current_price + ((max_target_price - current_price) * 0.6)
    
    # Calculate stop loss (20% below entry)
    stop_loss_price = current_price * 0.8
    
    # Calculate ROI percentages
    min_roi_percent = ((min_target_price / current_price) - 1) * 100 if current_price > 0 else 0
    max_roi_percent = ((max_target_price / current_price) - 1) * 100 if current_price > 0 else 0
    take_profit_percent = ((take_profit_price / current_price) - 1) * 100 if current_price > 0 else 0
    
    # Update token data with targets
    token_data.update({
        'min_target_market_cap': min_target_market_cap,
        'max_target_market_cap': max_target_market_cap,
        'min_target_price': min_target_price,
        'max_target_price': max_target_price,
        'take_profit_target': take_profit_price,
        'stop_loss': stop_loss_price,
        'min_roi_percent': min_roi_percent,
        'max_roi_percent': max_roi_percent,
        'take_profit_percent': take_profit_percent,
        'roi_multiplier_min': adjusted_roi['min'],
        'roi_multiplier_max': adjusted_roi['max'],
    })
    
    return token_data

def get_base_roi_multipliers(market_cap: float) -> Tuple[float, float]:
    """
    Get base ROI multiplier range based on market cap size.
    
    Args:
        market_cap: Current market cap in USD
        
    Returns:
        Tuple of (min_multiplier, max_multiplier)
    """
    if market_cap < 50000:  # Very small cap < $50K
        return 5.0, 10.0
    elif market_cap < 200000:  # Small cap $50K-$200K
        return 3.0, 8.0
    elif market_cap < 1000000:  # Medium cap $200K-$1M
        return 2.0, 5.0
    else:  # Large cap > $1M
        return 1.5, 3.0

def adjust_roi_multipliers(base_min: float, base_max: float, 
                         security_score: float, social_score: float, 
                         age_hours: float) -> Dict[str, float]:
    """
    Adjust ROI multipliers based on security, social metrics, and token age.
    
    Args:
        base_min: Base minimum ROI multiplier
        base_max: Base maximum ROI multiplier
        security_score: Security score (0-100)
        social_score: Social score (0-100)
        age_hours: Token age in hours
        
    Returns:
        Dictionary with adjusted 'min' and 'max' multipliers
    """
    # Convert scores to adjustment factors
    # Security: 0-50 score = negative adjustment, 51-100 = positive adjustment
    if security_score > 50:
        # Positive security adjustment (up to +20%)
        security_adjustment = (security_score - 50) / 50 * 0.2  # 0% to 20%
    else:
        # Negative security adjustment (up to -50%)
        security_adjustment = (security_score - 50) / 50 * 0.5  # 0% to -50%
    
    # Social: 0-50 score = negative adjustment, 51-100 = positive adjustment
    if social_score > 50:
        # Positive social adjustment (up to +40%)
        social_adjustment = (social_score - 50) / 50 * 0.4  # 0% to 40%
    else:
        # Negative social adjustment (up to -40%)
        social_adjustment = (social_score - 50) / 50 * 0.4  # 0% to -40%
    
    # Age: Bonus for very new tokens (up to +15% for tokens under 6 hours)
    age_adjustment = max(0, (6 - age_hours) / 6 * 0.15) if age_hours < 6 else 0
    
    # Combine adjustments
    total_adjustment = 1 + security_adjustment + social_adjustment + age_adjustment
    
    # Apply adjustments to base multipliers
    adjusted_min = base_min * total_adjustment
    adjusted_max = base_max * total_adjustment
    
    # Ensure reasonable bounds
    adjusted_min = max(1.2, min(20.0, adjusted_min))  # Cap between 1.2x and 20x
    adjusted_max = max(adjusted_min * 1.5, min(30.0, adjusted_max))  # Cap between min*1.5 and 30x
    
    return {
        'min': adjusted_min,
        'max': adjusted_max
    }

def test_calculator():
    """Test the enhanced target calculator with a sample token"""
    # Sample token data for testing
    token_data = {
        'symbol': 'TEST',
        'name': 'Test Token',
        'market_cap': 80000,  # $80K market cap
        'circulating_supply': 1000000000,  # 1B tokens
        'price': 0.00008,  # $0.00008 per token
        'security_score': 75,  # Good security
        'social_score': 80,  # High social buzz
        'age_hours': 2,  # Very new token
    }
    
    # Calculate targets
    result = calculate_enhanced_targets(token_data)
    
    # Print results
    print(f"\nSample Token: {result['name']} (${result['symbol']})")
    print(f"Market Cap: ${result['market_cap']:,}")
    print(f"Current Price: ${result['price']:.8f}")
    print(f"Age: {result['age_hours']} hours")
    print(f"\nTarget Calculations:")
    print(f"Base ROI Range: {result['roi_multiplier_min']:.2f}x - {result['roi_multiplier_max']:.2f}x")
    print(f"Adjusted for: Security (+{(result['security_score']-50)/50*20:.1f}%), " +
          f"Social (+{(result['social_score']-50)/50*40:.1f}%), " +
          f"Age (+{(6-result['age_hours'])/6*15 if result['age_hours'] < 6 else 0:.1f}%)")
    print(f"\nTarget Market Caps:")
    print(f"Min Target: ${result['min_target_market_cap']:,.0f} ({result['roi_multiplier_min']:.1f}x)")
    print(f"Max Target: ${result['max_target_market_cap']:,.0f} ({result['roi_multiplier_max']:.1f}x)")
    print(f"\nTarget Prices:")
    print(f"Min Price Target: ${result['min_target_price']:.8f} (+{result['min_roi_percent']:.1f}%)")
    print(f"Take Profit: ${result['take_profit_target']:.8f} (+{result['take_profit_percent']:.1f}%)")
    print(f"Max Price Target: ${result['max_target_price']:.8f} (+{result['max_roi_percent']:.1f}%)")
    print(f"Stop Loss: ${result['stop_loss']:.8f} (-20.0%)")
    
    return result

if __name__ == "__main__":
    test_calculator()