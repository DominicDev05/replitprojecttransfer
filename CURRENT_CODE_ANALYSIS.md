# Complete Code Analysis for Confidence Calculation

## Current Confidence Calculation Code (telegram_signal_sender.py lines 86-166)

```python
def calculate_confidence(self, token: Dict[str, Any]) -> int:
    """
    Calculate bot confidence percentage using additive scoring
    
    Args:
        token: Token data
        
    Returns:
        Confidence percentage (0-100)
    """
    score = 0.0
    
    # Get token metrics with proper field mapping for signal data
    # Extract from nested structures if needed
    security_data = token.get('security', {})
    social_data = token.get('social', {})
    liquidity_data = token.get('liquidity_lock', {})
    
    risk_score = security_data.get('risk_level', token.get('risk_level', 10))
    social_score = social_data.get('social_score', token.get('social_score', 0))
    volume_5m = token.get('volume_5min', 0)
    dev_holding = security_data.get('dev_holdings_pct', liquidity_data.get('dev_holdings', 100))
    liquidity_locked = liquidity_data.get('locked_percentage', liquidity_data.get('liquidity_locked', 0))
    
    # Use a base score derived from token quality metrics
    market_cap = token.get('market_cap', 0)
    liquidity = token.get('liquidity', 0)
    age_hours = token.get('age_hours', 0)
    
    # Calculate base confidence from available data
    base_score = 0.0
    
    # Market stability indicators
    if market_cap > 10000 and market_cap < 1000000:  # Sweet spot range
        base_score += 0.2
    if liquidity > 5000:
        base_score += 0.1
    if age_hours > 1 and age_hours < 48:  # Not too new, not too old
        base_score += 0.1
    
    # Start with base score from market quality
    score = base_score
    
    # Additive scoring system
    if risk_score <= 2.0:
        score += 0.3
    elif risk_score <= 4.0:
        score += 0.2
    elif risk_score <= 5.5:
        score += 0.1
        
    if social_score >= 60:
        score += 0.2
    elif social_score >= 40:
        score += 0.1
        
    if volume_5m >= 50000:
        score += 0.2
    elif volume_5m >= 5000:
        score += 0.1
        
    if dev_holding <= 10:
        score += 0.1
    elif dev_holding <= 20:
        score += 0.05
        
    if liquidity_locked >= 50:
        score += 0.1
    elif liquidity_locked >= 20:
        score += 0.05
    
    # Additional confidence from volume-to-liquidity ratio
    if liquidity > 0 and volume_5m > 0:
        ratio = volume_5m / liquidity
        if ratio > 0.1:  # Good volume relative to liquidity
            score += 0.1
    
    # Convert to percentage and ensure reasonable range
    confidence = int(min(max(score * 100, 40), 95))  # Minimum 40%, maximum 95%
    return confidence
```

## Actual Signal Data Structure

Based on debug output from successful signals:

```python
{
    'name': 'cooking',
    'symbol': 'cookboy', 
    'address': 'Dj4SdNZEd9XzdSZfaRti4ybc1RNDmPyyZahGQh6Vcook',
    'market_cap': 23059.117350795517,
    'liquidity': 16102.623656386433,
    'price': 0.0,
    'created_at': 1748574149774,
    'source': 'SolanaTracker_Filtered',
    'age_hours': 18.21972930638889,
    'volume_5min': 16102.623656386433,
    'security': {},  # Usually empty
    'is_safe': True,
    'discovery_method': 'SolanaTracker',
    'discovered_at': 1748574149774,
    'liquidity_lock': {},  # Usually empty  
    'is_liquidity_safe': True,
    'social': {},  # Usually empty
    'social_summary': 'Some text summary'
}
```

## Problem Analysis

### Current Logic Issues:
1. **Nested data extraction fails** - security, social, liquidity_lock fields are empty dictionaries
2. **Risk score defaults to 10** (worst case) when not found in nested structure
3. **Social score defaults to 0** when not found in nested structure  
4. **Dev holdings defaults to 100%** (worst case) when not found
5. **Liquidity locked defaults to 0%** when not found

### Actual Score Calculation for Example Token:
- Base score: 0.4 (market + liquidity + age bonuses)
- Risk score: 10 → no bonus (0.0)
- Social score: 0 → no bonus (0.0) 
- Volume: 16,102 → small bonus (0.1)
- Dev holdings: 100% → no bonus (0.0)
- Liquidity locked: 0% → no bonus (0.0)
- Volume ratio: 1.0 → bonus (0.1)
- **Total: 0.6 → 60% confidence**

But the system shows 95%, indicating the maximum is being reached somehow.

## Pipeline Integration Points

The signal data comes from `main.py` where tokens pass through:

1. `market_validator.py` - Provides market_cap, liquidity data
2. `integrated_security_verifier.py` - Should provide risk assessment
3. `liquidity_lock_verifier.py` - Should provide lock percentages
4. `social_verification.py` - Should provide social scores
5. `decision_maker.py` - Provides BUY/SELL decision
6. `telegram_signal_sender.py` - Formats and calculates confidence

## Missing Data Integration

The verification modules produce results but they may not be properly integrated into the signal data structure that reaches the confidence calculation.

## Recommended Investigation Steps

1. Check how verification results are stored in the signal data
2. Verify the exact field names and structure used by each verification module
3. Trace data flow from verification to signal generation
4. Add debugging to see actual values being used in confidence calculation
5. Fix field mapping to use correct data sources

## Target Calculation Code (lines 250-266)

```python
# Enhanced scoring system with better target spread
score = (
    (confidence * 2.0) + 
    (min(social, 100) / 100 * 1.5) + 
    (min(volume, 100000) / 50000) - 
    (risk * 0.3)
)

# Ensure meaningful target spread
base_multiplier = max(1.8, 1.5 + (score * 0.5))
spread = max(0.8, confidence * 1.2 + (social / 100 * 0.8))

min_mult = round(base_multiplier, 1)
max_mult = round(base_multiplier + spread, 1)

# Ensure minimum spread between targets
if max_mult - min_mult < 0.5:
    max_mult = min_mult + 0.8
```

This code also depends on the confidence calculation working correctly.