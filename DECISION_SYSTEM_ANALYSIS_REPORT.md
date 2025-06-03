# CoinCatcher Decision System Analysis Report

## Executive Summary

The decision system has multiple structural issues causing signal generation failures. The core problem is inconsistent risk scoring between components and overly complex conviction calculations that don't align with actual token quality.

## Current System Architecture

### 1. Token Processing Pipeline

```
Market Validation → Security Verification → Risk Filter → Liquidity Lock → Social Verification → Decision Making
```

**Stage Details:**
- **Market Validation**: Verifies real trading activity on DexScreener
- **Security Verification**: Returns risk scores (5.0/10 for "no data", up to 10/10 for high risk)
- **Risk Filter**: Rejects tokens with risk >5.0/10 
- **Liquidity Lock**: Verifies liquidity security (60% locked, 30% burned, etc.)
- **Social Verification**: TweetScout API analysis (0-100 social score)
- **Decision Making**: Dual-mode conviction scoring

### 2. Current Risk Score Issues

**Problem**: Two different risk calculations exist:
1. **Security Risk**: 5.0/10 (from security verification) - used for initial filtering
2. **Composite Risk**: Complex calculation in decision maker - was creating 10/10 scores

**Fixed**: Decision maker now uses security verification risk score consistently.

### 3. Conviction Scoring System

The system uses a weighted formula to calculate conviction scores (0-100):

#### Current Weights (Social-Focused):
```python
conviction_weights = {
    "market_fit": 0.25,        # Volume/Market Cap ratio
    "security_trust": 0.10,    # Risk score and safety (reduced)
    "social_buzz": 0.40,       # Quality social engagement (increased)
    "narrative_meta": 0.05,    # Trending narrative alignment (reduced)
    "liquidity_locks": 0.20    # Liquidity and dev lock security
}
```

#### Score Components Analysis:

**1. Market Fit Score (25% weight)**
- Based on volume/market cap ratio
- Formula: `(volume_5min / market_cap) * 100`
- Issue: Most tokens have low 5-minute volume, resulting in low scores

**2. Social Buzz Score (40% weight) - PRIMARY FACTOR**
- Direct from social verification (0-100)
- Currently seeing 70-85/100 scores for passing tokens
- This is the strongest positive contributor

**3. Security Trust Score (10% weight)**
- Inverted risk score: `100 - (risk_score * 10)`
- 5.0/10 risk → 50/100 security score
- Low weight but consistent penalty

**4. Liquidity Locks Score (20% weight)**
- Based on lock percentage, burn percentage, dev holdings
- Most tokens scoring well here (80-100/100)

**5. Narrative Meta Score (5% weight)**
- Minimal impact due to low weight

## Current Scoring Problems

### 1. Market Fit Calculation Issues
```python
volume_5min = token_data.get('volume_5min', 0)  # Often 0 or very low
market_cap = token_data.get('market_cap', 1)
ratio = (volume_5min / market_cap) * 100
```
**Problem**: Most new tokens have minimal 5-minute volume, causing market_fit scores near 0%.

### 2. Age Penalty System
```python
if age_hours <= 1:
    age_score = 100  # Brand new
elif age_hours <= 6:
    age_score = 90   # Very fresh
# ... declining scores for older tokens
```
**Problem**: Age scoring system may be too restrictive for tokens discovered after initial launch.

### 3. Conviction Threshold Mismatch
- **Sniper Mode**: Requires 70+ conviction
- **Early Entry**: Requires 55+ conviction
- **Current Results**: Most tokens scoring 52-65/100 conviction

### 4. Risk Threshold Configuration
- **Security Filter**: Rejects tokens >5.0/10 risk
- **Early Entry Filter**: Also requires ≤5.0/10 risk
- **Result**: Only "no data" tokens (5.0/10) can pass

## Observed Token Performance

### Recent Token Examples:
1. **"stitch cat"**: 70/100 social → 65/100 conviction → Failed (needed 70+ for sniper)
2. **"BLUECOIN"**: 70/100 social → 52/100 conviction → Failed (needed 55+ for early entry)
3. **"Prompt Theory"**: 85/100 social → 62/100 conviction → Failed (needed 70+ for sniper)

### Pattern Analysis:
- Strong social scores (70-85/100) consistently achieved
- Conviction scores consistently 10-15 points below thresholds
- Market fit component dragging down total scores

## Recommended Fixes

### 1. Immediate Fixes

**A. Lower Conviction Thresholds**
```python
self.sniper_conviction_score = 60  # Down from 70
self.early_entry_conviction_score = 45  # Down from 55
```

**B. Adjust Market Fit Calculation**
```python
# Use 24h volume instead of 5min volume
volume_24h = token_data.get('volume_24h', 0)
if volume_24h > 0:
    market_fit_score = min(100, (volume_24h / market_cap) * 10)
else:
    market_fit_score = 20  # Default for new tokens
```

**C. Simplify Age Scoring**
```python
# More forgiving age scoring
if age_hours <= 12:
    age_score = 100
elif age_hours <= 24:
    age_score = 80
elif age_hours <= 48:
    age_score = 60
else:
    age_score = 40
```

### 2. Weight Rebalancing

**Current Issue**: Market fit (25% weight) consistently scores low
**Solution**: Reduce market fit weight, increase social weight

```python
conviction_weights = {
    "market_fit": 0.15,        # Reduced from 0.25
    "security_trust": 0.10,    # Unchanged
    "social_buzz": 0.50,       # Increased from 0.40
    "narrative_meta": 0.05,    # Unchanged
    "liquidity_locks": 0.20    # Unchanged
}
```

### 3. Risk Score Clarification

**Current**: Only tokens with exactly 5.0/10 risk (no data) can pass
**Recommendation**: Create explicit risk categories:
- 0-3.0: Low risk (auto-pass)
- 3.1-5.0: Medium risk (pass with good social scores)
- 5.1-7.0: High risk (reject)
- 7.1-10.0: Very high risk (reject)

## Implementation Priority

1. **High Priority**: Lower conviction thresholds to 60/45
2. **Medium Priority**: Rebalance weights (increase social, decrease market fit)
3. **Low Priority**: Improve market fit calculation using 24h volume

## Expected Outcome

With these fixes, tokens with 70-85/100 social scores should achieve:
- Current: 52-65/100 conviction
- After fixes: 65-80/100 conviction
- Result: Consistent signal generation for quality tokens

## Technical Debt

The decision system has accumulated significant complexity:
- Multiple unused ML components
- Conflicting risk calculations (now fixed)
- Over-engineered weighted formulas
- Legacy code paths

**Recommendation**: Simplify to social-focused scoring with minimal additional factors.