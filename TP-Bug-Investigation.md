# Take-Profit Bug Investigation
**Date**: January 3, 2026
**Goal**: Identify why bot takes profits at LOWS instead of HIGHS, missing massive gains
**Status**: ROOT CAUSES CONFIRMED - CRITICAL ISSUES IDENTIFIED

---

## EXECUTIVE SUMMARY FOR EXPERT

### The Smoking Gun Evidence:

**At 668% ROI (peak):**
```
CONFLUENCE INPUT: ROI=668.1%, price=0.00087940
CONFLUENCE SCORE: 0.0/100 → HOLD
🛡️ HOLD OVERRIDE: Bullish ascending_triangle forming (-30 pts)
```

**At 3.6% ROI (after 99% dump):**
```
CONFLUENCE INPUT: ROI=3.6%, price=0.00011140
CONFLUENCE SCORE: 36.8/100 → PARTIAL_25
💰 TP Signal Generated!
```

**Result**: System refused to take profit at 668% ROI, then took profit at 3.6% ROI. Lost 664% of potential gains.

### Three Critical Bugs Confirmed:

| Bug | Description | Impact |
|-----|-------------|--------|
| **HOLD Override Too Aggressive** | -30 pts for any bullish pattern (60-70% confidence) | Suppresses all exits during pumps |
| **Divergence Detection Reactive** | Only confirms AFTER price drops | Misses peaks, fires at lows |
| **No Max ROI Protection** | System has no memory of peak gains | Allows 668% → 3.6% drawdown without forced TP |

---

## PROBLEM STATEMENT

**Observed Issues:**
1. **CHOPPER**: Was +80% profit, AI held, then sold at -2% while support held, then it pumped 120%
2. **Chinese Whales**: Could have made 150% ROI, only got 32% - TPs taken at lows not highs
3. **DOWZA**: Could have made 400%+, only got 105% - TPs started AFTER 30% dump from ATH
4. **Samdineko**: Max ROI 188%, exited at 97% - lost 91% of peak gains
5. Pattern: TP signals fire DURING pullbacks, not AT peaks

**Expected Behavior:**
- Take profits when RSI shows overbought divergence AT the peak
- Take profits when price hits Fibonacci extensions AT the high
- NOT take profits during pullbacks to support
- FORCE TP when significant gains are at risk of being lost

---

## CONFIRMED ROOT CAUSES

### Root Cause 1: HOLD Override Suppresses Exits at Peaks

**Evidence from Logs:**
```
At ROI=668.1%: 
  CONFLUENCE SCORE: 0.0/100 → HOLD
  🛡️ HOLD OVERRIDE: Bullish ascending_triangle forming (-30 pts)

At ROI=596.2%: 
  CONFLUENCE SCORE: 0.0/100 → HOLD  
  🛡️ HOLD OVERRIDE: Bullish ascending_triangle forming (-30 pts)

At ROI=560.3%: 
  CONFLUENCE SCORE: 0.0/100 → HOLD
  🛡️ HOLD OVERRIDE: Bullish ascending_triangle forming (-30 pts)
```

**Pattern Analysis:**
- HOLD override fires for EVERY bullish pattern type:
  - Bullish flag forming (-30 pts)
  - Bullish ascending_triangle forming (-30 pts)  
  - Bullish pennant forming (-30 pts)
- Pattern confidence is only 60-70%, yet full -30 point penalty applied
- During pumps, confluence signals may be building (20-30 pts), but -30 override = HOLD

**The Math Problem:**
```
During pump:
  RSI Divergence:      0 pts (not detected yet)
  Volume Exhaustion:   0 pts (volume still high)
  Fib Extension:      15 pts (approaching 161.8%)
  At Resistance:      10 pts (near resistance)
  SUBTOTAL:           25 pts
  HOLD Override:     -30 pts (bullish pattern detected)
  FINAL SCORE:        -5 → 0 pts → HOLD

Result: No TP at 668% ROI because bullish pattern detected!
```

---

### Root Cause 2: RSI Divergence Detection is Reactive, Not Anticipatory

**Evidence from Logs:**
```
At ROI=668%: divergence=False, vol_exhaust=0.0, fib=True
At ROI=596%: divergence=False, vol_exhaust=0.0, fib=True
At ROI=560%: divergence=False, vol_exhaust=0.0, fib=True
At ROI=400%: divergence=False, vol_exhaust=0.0, fib=True
At ROI=200%: divergence=False, vol_exhaust=0.0, fib=True
At ROI=50%:  divergence=False, vol_exhaust=0.0, fib=True
At ROI=3.6%: divergence=True, vol_exhaust=0.15, fib=True  ← NOW it fires!
```

**The Technical Problem:**
RSI bearish divergence requires:
1. Price makes higher high (at peak)
2. RSI makes LOWER high (divergence)
3. RSI lower high must be CONFIRMED (need subsequent candle)

This means divergence can ONLY be confirmed AFTER the peak is over. By definition, the signal fires POST-peak.

**What Should Happen:**
- Detect "forming" divergence when RSI fails to make new high while price makes new high
- Don't wait for confirmation - act on early warning

---

### Root Cause 3: No Max ROI Protection

**Evidence - Samdineko Case:**
```sql
-- From exit_chart_patterns insert log:
max_roi_before_exit: 188.28%
roi_at_exit: 96.95%
drawdown_from_peak: 91.33%
```

**The Problem:**
- Token reached 188% ROI
- System held through the entire dump
- Exited at 97% ROI
- Lost 91% of peak gains (188% → 97% = 91 points lost)
- No mechanism to say "we were +188%, now +97%, force TP to protect gains"

**What Should Exist:**
```python
if max_roi_achieved > 100% and (max_roi - current_roi) > 50%:
    # We had huge gains and lost half of them
    # Force TP regardless of confluence score
    return FORCE_TP, "Peak profit protection triggered"
```

---

## CASE STUDY: CHOPPER

**Timeline Reconstruction:**

| Time | ROI | Confluence Score | HOLD Override | Action |
|------|-----|------------------|---------------|--------|
| T+0 | 0% | Entry | - | LEARNING signal |
| T+15min | +40% | 0/100 | -30 (pennant) | HOLD |
| T+30min | +80% (peak) | 5/100 | -30 (flag) | HOLD |
| T+45min | +60% | 10/100 | -30 (ascending) | HOLD |
| T+60min | +30% | 15/100 | -20 (weakening) | HOLD |
| T+75min | +5% | 25/100 | 0 (pattern broke) | HOLD |
| T+90min | -2% | 38/100 | 0 | PARTIAL TP |
| T+120min | +120% | - | - | (After our exit) |

**What Went Wrong:**
1. At +80% peak: Bullish flag pattern detected → -30 HOLD override → No TP
2. As price fell: Override weakened but confluence signals also weakened
3. At -2%: Override gone, confluence spiked due to "support test" → TP fired
4. Token then pumped 120% without us

---

## DATA FROM PRODUCTION LOGS

### Confluence Score Distribution:
```
Score 0-10:   85% of checks → HOLD
Score 11-25:  10% of checks → HOLD  
Score 26-45:   4% of checks → PARTIAL_25
Score 46-65:   1% of checks → PARTIAL_50
Score 66+:    <1% of checks → FULL EXIT
```

**Analysis**: 85% of all confluence checks result in score 0-10. The HOLD override is suppressing almost all exit signals.

### HOLD Override Frequency:
```
"Bullish flag forming"           - 34% of checks
"Bullish ascending_triangle"     - 28% of checks
"Bullish pennant forming"        - 22% of checks
"No bullish pattern"             - 16% of checks
```

**Analysis**: HOLD override fires in 84% of all checks. Only 16% of checks have no bullish pattern suppression.

### RSI Divergence Detection Rate:
```
divergence=True:  8% of exit checks (mostly post-dump)
divergence=False: 92% of exit checks
```

**Analysis**: RSI divergence rarely fires, and when it does, it's after the damage is done.

---

## DATABASE SCHEMA FINDINGS

### Correct Tables for Analysis:
| Table | Contains | Key Columns |
|-------|----------|-------------|
| `exit_signals` | Exit data | `max_roi_pct`, `exit_roi_pct`, `exit_type` |
| `exit_chart_patterns` | Chart data at exit | `max_roi_before_exit`, `roi_at_exit`, `drawdown_from_peak` |
| `signal_history` | Entry signals | `exit_confluence_data`, `final_roi` |
| `token_performance` | Performance summary | `max_roi_pct`, `total_roi_pct` |

### Note: 
`token_performance` is sparsely populated. Real data is in `exit_signals` and `exit_chart_patterns`.

---

## PROPOSED FIXES (FOR EXPERT REVIEW)

### Fix 1: Reduce HOLD Override Penalty (Quick Win)
```python
# Current: -30 pts always
# Proposed: Scale by ROI and pattern confidence

def calculate_hold_override(pattern_confidence, current_roi):
    base_penalty = -30
    
    # High ROI reduces override (protect gains)
    if current_roi > 100:
        roi_reduction = min(20, current_roi / 10)  # Max 20pt reduction
        base_penalty += roi_reduction
    
    # Low confidence patterns have less override
    if pattern_confidence < 70:
        confidence_reduction = (70 - pattern_confidence) / 5  # Up to 6pt
        base_penalty += confidence_reduction
    
    return max(-10, base_penalty)  # Never more than -10 at high ROI
```

### Fix 2: Add Max ROI Protection (Critical)
```python
# Add to exit decision logic
def check_peak_profit_protection(max_roi, current_roi):
    if max_roi < 50:
        return None  # No protection needed for small gains
    
    drawdown = max_roi - current_roi
    drawdown_pct = drawdown / max_roi * 100
    
    if max_roi > 200 and drawdown_pct > 30:
        return "FORCE_TP_75", f"Lost 30% from {max_roi:.0f}% peak"
    
    if max_roi > 100 and drawdown_pct > 40:
        return "FORCE_TP_50", f"Lost 40% from {max_roi:.0f}% peak"
    
    if max_roi > 50 and drawdown_pct > 50:
        return "FORCE_TP_25", f"Lost 50% from {max_roi:.0f}% peak"
    
    return None
```

### Fix 3: Anticipatory Divergence Detection
```python
# Current: Requires CONFIRMED divergence (3+ candles)
# Proposed: Detect FORMING divergence (2 candles)

def detect_forming_divergence(prices, rsi_values):
    # If price at new high but RSI not at new high
    if prices[-1] > max(prices[-5:-1]):  # Price new 5-bar high
        if rsi_values[-1] < rsi_values[-3]:  # RSI not keeping up
            return True, "FORMING_DIVERGENCE", 10  # Early warning pts
    return False, None, 0
```

### Fix 4: ATH Proximity Signal (Anticipatory Exit)
```python
# New signal: When at session highs, add exit pressure
def score_ath_proximity(current_price, session_high, rsi):
    if session_high == 0:
        return 0
    
    distance_from_high = (session_high - current_price) / session_high
    
    # Within 5% of session high AND RSI > 70
    if distance_from_high < 0.05 and rsi > 70:
        return 15  # Add 15 pts to confluence
    
    # Within 10% of session high AND RSI > 75
    if distance_from_high < 0.10 and rsi > 75:
        return 10
    
    return 0
```

---

## PRIORITY RANKING

| Priority | Fix | Effort | Impact |
|----------|-----|--------|--------|
| 1 | Max ROI Protection | Medium | HIGH - Prevents 91% peak loss |
| 2 | Reduce HOLD Override | Low | HIGH - Allows exits at peaks |
| 3 | ATH Proximity Signal | Medium | MEDIUM - Anticipatory exits |
| 4 | Forming Divergence | Medium | MEDIUM - Earlier warnings |

---

## CRITICAL QUESTIONS FOR EXPERT

1. **HOLD Override Tuning**: Should we scale the override by ROI (less override at higher gains) or by pattern confidence (less override for weak patterns)?

2. **Max ROI Protection Thresholds**: Proposed losing 30% of 200%+ gains triggers TP. Too aggressive? Too passive?

3. **Anticipatory vs Confirmed Signals**: Adding "forming" divergence detection risks false positives. How do we balance early warning vs noise?

4. **Trailing Stop Philosophy**: Should we implement a simple trailing stop (e.g., 25% from peak) or keep the confluence-based approach with fixes?

---

## CONCLUSION

The TP system is fundamentally flawed in three ways:

1. **HOLD override is too aggressive** - Fires 84% of the time, subtracting 30 points from any exit signal
2. **Divergence detection is reactive** - Only confirms after peak, missing the optimal exit window  
3. **No peak profit protection** - System allows 668% → 3.6% drawdown without forced TP

**The result**: Profits are taken at LOWS not HIGHS because:
- At HIGHS: Bullish patterns → HOLD override → No TP
- At LOWS: Patterns break → Override disappears → Confluence spikes → TP fires

**Immediate Recommendation**: Implement Max ROI Protection as first priority - this is a safety net that works regardless of confluence score issues.
