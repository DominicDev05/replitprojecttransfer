#!/usr/bin/env python3
"""
Test the dynamic multiplier calculations for different token scenarios
"""

import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("test_dynamic_multipliers")

def calculate_multipliers(market_cap, volume_5m, age_hours):
    """Calculate dynamic multipliers based on token metrics"""
    # Base multipliers
    min_multiplier = 3.0
    max_multiplier = 10.0
    
    # Adjust based on market cap (smaller caps have higher potential)
    if market_cap < 100000:
        min_multiplier += 2.0
        max_multiplier += 10.0
    elif market_cap < 500000:
        min_multiplier += 1.0
        max_multiplier += 5.0
    
    # Adjust based on age (newer tokens have higher potential)
    if age_hours < 6:
        min_multiplier += 1.5
        max_multiplier += 5.0
    elif age_hours < 24:
        min_multiplier += 0.5
        max_multiplier += 2.0
        
    # Adjust based on volume (higher volume suggests higher potential)
    vol_to_cap_ratio = volume_5m / market_cap if market_cap > 0 else 0
    if vol_to_cap_ratio > 0.05:  # 5% of market cap in 5min is very high
        min_multiplier += 1.0
        max_multiplier += 5.0
    elif vol_to_cap_ratio > 0.01:  # 1% is still significant
        min_multiplier += 0.5
        max_multiplier += 2.0
    
    # Cap maximum multipliers at reasonable limits
    min_multiplier = min(8.0, min_multiplier)
    max_multiplier = min(30.0, max_multiplier)
    max_multiplier = max(min_multiplier * 2, max_multiplier)  # Ensure max is at least 2x min
    
    # Round to 1 decimal place
    min_multiplier = round(min_multiplier, 1)
    max_multiplier = round(max_multiplier, 1)
    
    return min_multiplier, max_multiplier

def test_scenario(name, market_cap, volume_5m, age_hours):
    """Test a specific token scenario and display results"""
    min_mult, max_mult = calculate_multipliers(market_cap, volume_5m, age_hours)
    vol_cap_ratio = (volume_5m / market_cap * 100) if market_cap > 0 else 0
    
    min_target = market_cap * min_mult
    max_target = market_cap * max_mult
    
    print(f"\n=== SCENARIO: {name} ===")
    print(f"Market Cap: ${market_cap:,}")
    print(f"5min Volume: ${volume_5m:,} ({vol_cap_ratio:.2f}% of Market Cap)")
    print(f"Age: {age_hours} hours")
    print(f"Calculated Multipliers: min={min_mult}x, max={max_mult}x")
    print(f"Target Prices: min=${min_target:,.0f}, max=${max_target:,.0f}")

def main():
    """Test various token scenarios"""
    # TIME Token (small cap, fresh, high volume)
    test_scenario(
        "TIME - Early Stage",
        market_cap=80291,
        volume_5m=5191,
        age_hours=1.8
    )
    
    # Medium cap token with decent volume
    test_scenario(
        "Standard Opportunity",
        market_cap=415731,
        volume_5m=7011,
        age_hours=0.4
    )
    
    # Large cap token with moderate volume
    test_scenario(
        "Large Cap Token",
        market_cap=2548420,
        volume_5m=5380,
        age_hours=18.3
    )
    
    # Old token with low volume
    test_scenario(
        "Old Low-Volume Token",
        market_cap=182322,
        volume_5m=297,
        age_hours=27.1
    )
    
    # Extreme case: very small cap with huge volume
    test_scenario(
        "Small Cap with Massive Volume",
        market_cap=50000,
        volume_5m=10000,
        age_hours=1.0
    )

if __name__ == "__main__":
    main()