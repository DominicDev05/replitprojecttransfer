# Take-Profit Bug Investigation
**Date**: January 3, 2026
**Goal**: Identify why bot takes profits at LOWS instead of HIGHS, missing massive gains

---

## PROBLEM STATEMENT

**Observed Issues:**
1. **CHOPPER**: Was +80% profit, AI held, then sold at -2% while support held, then it pumped 120%
2. **Chinese Whales**: Could have made 150% ROI, only got 32% - TPs taken at lows not highs
3. **DOWZA**: Could have made 400%+, only got 105% - TPs started AFTER 30% dump from ATH
4. Pattern: TP signals fire DURING pullbacks, not AT peaks

**Expected Behavior:**
- Take profits when RSI shows overbought divergence AT the peak
- Take profits when price hits Fibonacci extensions AT the high
- NOT take profits during pullbacks to support

**Suspected Root Causes (from expert analysis):**
1. TP signals are **reactive** (fire after damage) not **anticipatory** (fire at peaks)
2. **HOLD override (-30 pts)** suppresses exits during pumps, then disappears during dump → TP fires at low
3. **No max ROI memory** - system doesn't remember "we were +80% and now we're +20%"
4. RSI divergence/volume exhaustion detected POST-peak, not AT peak

---

## TP SYSTEM ARCHITECTURE

### Core Component: Confluence Exit Scorer
- **File**: `confluence_exit_scorer.py`
- **Principle**: 6 signals combine for 100 points max, thresholds trigger TP levels

### 6 Signals & Their Weights:
| Signal | Points | What It Measures |
|--------|--------|------------------|
| RSI Divergence | 20 pts | Price higher high, RSI lower high (bearish warning) |
| Trendline Break | 20 pts | Ascending support line breaks |
| Fib Extension Proximity | 15 pts | Price approaching 127.2%, 161.8%, 261.8% extensions |
| Volume Exhaustion | 15 pts | Volume declining while price rallies |
| At Resistance | 15 pts | Price hitting resistance zone with rejection |
| Bearish Pattern | 15 pts | Descending triangle, double top forming |

### HOLD Override:
- **-30 points** if bullish continuation pattern (pennant, flag, ascending triangle) detected
- This SUPPRESSES exits during pumps

### Exit Thresholds:
| Score | Action |
|-------|--------|
| 0-25 | HOLD |
| 26-45 | Partial 25% TP |
| 46-65 | Partial 50% TP |
| 66-85 | Partial 75% TP |
| 86+ | Full Exit |

---

## THE CORE PROBLEM (EXPERT DIAGNOSIS)

### Why TPs Fire at LOWS:

1. **During Pump Phase:**
   - Price going up fast
   - HOLD override active (bullish patterns detected)
   - Confluence score: 50 pts - 30 pts HOLD = 20 pts → HOLD (no TP)

2. **At Peak (ATH):**
   - Price at highest point
   - Still in "pump mode" - HOLD override likely still active
   - RSI divergence not yet confirmed (needs lower RSI high)
   - Volume exhaustion not yet confirmed (needs declining candles)
   - Result: No TP signal fires

3. **During Pullback:**
   - Price dropping from ATH
   - HOLD override disappears (bullish pattern breaks)
   - RSI divergence NOW confirmed (we see the lower high)
   - Volume exhaustion NOW confirmed
   - Confluence score SPIKES
   - Result: TP fires at LOW point of pullback

### Missing Component: Max ROI Memory

The system has NO memory of:
- "We were at +80% ROI 3 minutes ago"
- "We've lost 50% of our unrealized gains"

So when price goes +80% → +30%, system treats +30% as current state, not as "we lost 50 points of profit".

---

## LOG SEARCH KEYWORDS

Search these in deployment logs to understand TP decisions:

### For specific tokens:
```
SEARCH: "CHOPPER"
SEARCH: "Chinese Whales" OR "鲸鱼"
SEARCH: "DOWZA"
```

### Confluence Scorer Activity:
```
SEARCH: "CONFLUENCE SCORE"
SEARCH: "CONFLUENCE INPUT"
SEARCH: "_score_partial_exit"
SEARCH: "confluence_exit_scorer"
```

### HOLD Override:
```
SEARCH: "HOLD OVERRIDE"
SEARCH: "HOLD override"
SEARCH: "-30 pts"
SEARCH: "bullish pattern"
SEARCH: "pennant"
SEARCH: "flag"
SEARCH: "ascending triangle"
```

### RSI Divergence:
```
SEARCH: "divergence"
SEARCH: "has_bearish_divergence"
SEARCH: "rsi_divergence"
SEARCH: "RSI"
```

### Volume Exhaustion:
```
SEARCH: "volume_exhaustion"
SEARCH: "vol_exhaust"
SEARCH: "declining volume"
```

### TP Signal Decisions:
```
SEARCH: "TAKE PROFIT"
SEARCH: "TP signal"
SEARCH: "TP #1"
SEARCH: "TP #2"
SEARCH: "TP #3"
SEARCH: "partial_score"
```

### Max ROI Tracking:
```
SEARCH: "max_roi"
SEARCH: "peak_roi"
SEARCH: "roi_from_peak"
SEARCH: "unrealized"
```

---

## SQL QUERIES FOR PRODUCTION DATABASE

### Query 1: Get all TP signals with their confluence data
```sql
SELECT 
    tp.token_name,
    tp.entry_timestamp,
    tp.exit_timestamp,
    tp.final_roi_percent,
    tp.max_roi_percent,
    tp.exit_type,
    tp.exit_confluence_data,
    tp.exit_reason
FROM token_performance tp
WHERE tp.exit_type LIKE '%TP%'
ORDER BY tp.exit_timestamp DESC
LIMIT 30;
```

### Query 2: Compare max ROI vs final ROI (missed profit detection)
```sql
SELECT 
    token_name,
    max_roi_percent,
    final_roi_percent,
    (max_roi_percent - final_roi_percent) as missed_profit,
    exit_type,
    exit_reason
FROM token_performance
WHERE max_roi_percent IS NOT NULL
  AND final_roi_percent IS NOT NULL
ORDER BY (max_roi_percent - final_roi_percent) DESC
LIMIT 20;
```

### Query 3: CHOPPER token analysis
```sql
SELECT *
FROM token_performance
WHERE LOWER(token_name) LIKE '%chopper%';

SELECT *
FROM signal_history
WHERE LOWER(token_name) LIKE '%chopper%'
ORDER BY signal_timestamp;
```

### Query 4: Chinese Whales token analysis
```sql
SELECT *
FROM token_performance
WHERE token_name LIKE '%Chinese%' 
   OR token_name LIKE '%Whales%'
   OR token_name LIKE '%鲸鱼%';
```

### Query 5: DOWZA token analysis
```sql
SELECT *
FROM token_performance
WHERE LOWER(token_name) LIKE '%dowza%'
   OR LOWER(token_name) LIKE '%assassin%';
```

### Query 6: Find tokens where we missed > 50% profit
```sql
SELECT 
    token_name,
    max_roi_percent,
    final_roi_percent,
    (max_roi_percent - final_roi_percent) as missed_profit_pct,
    exit_timestamp,
    exit_type
FROM token_performance
WHERE max_roi_percent IS NOT NULL
  AND (max_roi_percent - final_roi_percent) > 50
ORDER BY missed_profit_pct DESC;
```

### Query 7: Check exit signals have confluence data
```sql
SELECT 
    token_name,
    exit_type,
    exit_confluence_data IS NOT NULL as has_confluence_data,
    LENGTH(exit_confluence_data::text) as confluence_data_length
FROM token_performance
WHERE exit_type IS NOT NULL
ORDER BY exit_timestamp DESC
LIMIT 30;
```

---

## INVESTIGATION CHECKLIST

### Step 1: Verify Confluence Scorer is Running
- [ ] Search logs for "CONFLUENCE SCORE" - is it being calculated?
- [ ] Search logs for "CONFLUENCE INPUT" - what data is it receiving?
- [ ] What confluence scores are being output? (should see 0-100 values)

### Step 2: Verify Signal Data Flow
- [ ] Is `has_bearish_divergence` ever TRUE?
- [ ] Is `volume_exhaustion_score` ever > 0?
- [ ] Are Fib extensions being calculated?

### Step 3: Investigate HOLD Override
- [ ] How often is "HOLD OVERRIDE" appearing in logs?
- [ ] Is it suppressing exits during pump phases?
- [ ] When does it disappear - at ATH or after pullback?

### Step 4: Check TP Timing vs Price Action
- [ ] For CHOPPER: When was TP called vs when was ATH?
- [ ] For DOWZA: When was first TP vs when was the 400K peak?
- [ ] Are TPs consistently late (after price drop)?

### Step 5: Database Analysis
- [ ] Run Query 2: How much profit are we missing on average?
- [ ] Run Query 6: How many tokens had > 50% missed profit?
- [ ] Do exit records have confluence_data populated?

---

## SUSPECTED CODE ISSUES TO VERIFY

### Issue 1: HOLD Override Too Aggressive
**File**: `confluence_exit_scorer.py` → `_check_hold_override()`
**Check**: Is -30 pts too much? Is it triggering too often during pumps?

### Issue 2: RSI Divergence Detection Lag
**File**: `confluence_exit_scorer.py` → `_score_rsi_divergence()`
**Check**: Does it require confirmation (completed divergence) or does it detect forming divergence?

### Issue 3: Volume Exhaustion Lag
**File**: `confluence_exit_scorer.py` → `_score_volume_exhaustion()`
**Check**: How many declining volume candles required? Is this too slow?

### Issue 4: No Trailing Stop Logic
**Files**: `ai_exit_decision_engine.py`, `token_monitoring_manager.py`
**Check**: Is there any "we lost X% from peak, take profit" logic? (Likely missing)

### Issue 5: Missing Max ROI Protection
**File**: `token_monitoring_manager.py`
**Check**: When max_roi > 80% and current_roi drops to 30%, is there forced TP logic?

---

## POTENTIAL FIXES TO EVALUATE

### Fix 1: Add Trailing Stop Based on Peak ROI
When `max_roi - current_roi > 30%` AND `max_roi > 50%`:
→ Force partial TP regardless of confluence score

### Fix 2: Reduce HOLD Override Penalty
Change from -30 pts to -15 pts to make exits easier during pumps

### Fix 3: Add "ATH Proximity" Signal
When price within 5% of session high AND RSI > 70:
→ Add +15 pts to confluence score (anticipatory exit)

### Fix 4: Add "Profit Lock" Threshold
When `max_roi > 100%`:
→ Ignore HOLD override (take profits to lock gains)

### Fix 5: Faster Divergence Detection
Detect "forming" divergence (2 candles) not just "confirmed" divergence (3+ candles)

---

## RESULTS LOG

### Log Search Results:
(Fill in after searching production logs)

| Search Term | Count Found | Sample Finding |
|-------------|-------------|----------------|
| "CONFLUENCE SCORE" | | |
| "HOLD OVERRIDE" | | |
| "has_bearish_divergence" | | |
| "volume_exhaustion" | | |
| "TP #1" | | |

### SQL Query Results:
(Fill in after running queries)

**Query 1 (TP signals)**: 
**Query 2 (missed profit)**: 
**Query 3 (CHOPPER)**: 
**Query 4 (Chinese Whales)**: 
**Query 5 (DOWZA)**: 
**Query 6 (>50% missed)**: 

---

## CONCLUSIONS

### Working Systems:
- (List after investigation)

### Broken/Failing Systems:
- (List after investigation)

### Root Cause:
- (Determine after investigation)

### Recommended Fixes:
- (Prioritized list after finding root cause)

---

## CHOPPER CASE STUDY (DETAILED)

Based on chart provided:
- **Buy**: ~220K market cap area
- **Peak**: Reached ~311K (+80% area)
- **Strong Support**: Blue line at 220K (multiple touches, very strong)
- **Sell**: At 220K support (-2%)
- **After Sell**: Pumped to 530K (+120% from our sell point)

### Questions to Answer:
1. What was confluence score at 311K peak? (Should have been HIGH for TP)
2. Was HOLD override active at peak? (Likely yes, suppressing TP)
3. What was confluence score at 220K sell point? (Likely SPIKED because support "tested")
4. Why did trendline break signal fire at support (false signal)?

### Expected Logs to Find:
```
SEARCH: "CHOPPER" AND "CONFLUENCE"
SEARCH: "CHOPPER" AND "HOLD OVERRIDE"
SEARCH: "CHOPPER" AND "TP"
```
