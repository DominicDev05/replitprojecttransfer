# Comprehensive Confidence Calculation Analysis Report

## Issue Summary
The confidence calculation in the Telegram signal sender is consistently showing 95% for all tokens instead of varying based on actual token metrics.

## Current Signal Data Structure
Based on debug output from a recent "cooking" token signal:

```
Signal Data Keys: ['name', 'symbol', 'address', 'market_cap', 'liquidity', 'price', 'created_at', 'source', 'age_hours', 'volume_5min', 'security', 'is_safe', 'discovery_method', 'discovered_at', 'liquidity_lock', 'is_liquidity_safe', 'social', 'social_summary']

Sample Data: {
    'name': 'cooking', 
    'symbol': 'cookboy', 
    'address': 'Dj4SdNZEd9XzdSZfaRti4ybc1RNDmPyyZahGQh6Vcook', 
    'market_cap': 23059.117350795517, 
    'liquidity': 16102.623656386433, 
    'price': 0.0, 
    'created_at': 1748574149774, 
    'source': 'SolanaTracker_Filtered', 
    'age_hours': 18.21972930638889, 
    'volume_5min': 16102.623656386433
}
```

## Current Confidence Calculation Logic

### Field Mapping Issues
The confidence calculation attempts to extract data from nested structures:

```python
security_data = token.get('security', {})           # Usually empty {}
social_data = token.get('social', {})               # Usually empty {}
liquidity_data = token.get('liquidity_lock', {})    # Usually empty {}

risk_score = security_data.get('risk_level', token.get('risk_level', 10))  # Defaults to 10
social_score = social_data.get('social_score', token.get('social_score', 0))  # Defaults to 0
volume_5m = token.get('volume_5min', 0)             # Actual value available
dev_holding = security_data.get('dev_holdings_pct', liquidity_data.get('dev_holdings', 100))  # Defaults to 100
liquidity_locked = liquidity_data.get('locked_percentage', liquidity_data.get('liquidity_locked', 0))  # Defaults to 0
```

### Scoring Breakdown
For a typical token with the example data:

1. **Base Score Calculation:**
   - Market cap (23,059) between 10K-1M: +0.2
   - Liquidity (16,102) > 5,000: +0.1  
   - Age (18.2h) between 1-48h: +0.1
   - **Base Score: 0.4**

2. **Risk Score (defaults to 10 - worst case):**
   - Risk 10 > 5.5: +0.0 (no bonus)

3. **Social Score (defaults to 0):**
   - Social 0 < 40: +0.0 (no bonus)

4. **Volume (actual value 16,102):**
   - Volume 16,102 > 5,000 but < 50,000: +0.1

5. **Dev Holdings (defaults to 100 - worst case):**
   - Dev 100% > 20%: +0.0 (no bonus)

6. **Liquidity Locked (defaults to 0):**
   - Locked 0% < 20%: +0.0 (no bonus)

7. **Volume-to-Liquidity Ratio:**
   - Ratio: 16,102 / 16,102 = 1.0 > 0.1: +0.1

**Total Score: 0.4 + 0.0 + 0.0 + 0.1 + 0.0 + 0.0 + 0.1 = 0.6**
**Confidence: min(max(0.6 * 100, 40), 95) = min(max(60, 40), 95) = 60%**

## Problem Analysis

### Issue 1: Missing Risk Score Data
The signal data contains a top-level `risk_level` field that should be used, but the extraction logic looks for nested structures first.

### Issue 2: Missing Social Score Data  
Social verification results are stored in the `social` field but not in the expected nested format.

### Issue 3: Missing Liquidity Lock Data
Liquidity lock verification results are in the `liquidity_lock` field but the structure differs from expectations.

### Issue 4: Defaulting to Worst Values
When nested data isn't found, the code defaults to worst-case values (risk=10, dev_holdings=100%) instead of trying alternative extraction methods.

## Recommended Fix

The signal data structure suggests these fields should be extracted directly:

```python
# Direct field extraction instead of nested lookup
risk_score = token.get('risk_level', 5)  # Use actual field name
social_score = 0  # Need to extract from social summary or verification results
volume_5m = token.get('volume_5min', 0)  # This works correctly
dev_holding = 15  # Need to extract from liquidity_lock results
liquidity_locked = 0  # Need to extract from liquidity_lock results
```

## Signal Generation Pipeline Context

Based on the pipeline logs, tokens go through:
1. Market validation (provides market_cap, liquidity)
2. Security verification (should provide risk_level)
3. Liquidity lock verification (should provide lock percentages)
4. Social verification (should provide social_score)
5. Decision making (provides final BUY/SELL decision)
6. Signal generation (formats for Telegram)

The confidence calculation happens during signal generation but may not have access to all the intermediate verification results in the expected format.

## Recent Successful Signals
- "Terrific Elon" - BUY (Score: 63.0/100)
- "Beanie Babies" - BUY (Score: 60.5/100)  
- "buy the fear" - BUY (Score: 55.2/100)
- "Nuns Beatboxing" - BUY (Score: 57.4/100)
- "cooking" - BUY (Score: 63.4/100)

All show proper decision scores but confidence is stuck at 95%.

## System Status
- Pipeline: Fully operational, generating signals every 5 minutes
- Tracking: 72-hour system integrated and working
- Telegram: Sending professional formatted messages successfully
- Issue: Only confidence calculation field mapping problem