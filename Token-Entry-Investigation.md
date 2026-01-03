# Token Entry Investigation
**Date**: January 3, 2026
**Goal**: Identify why bot enters at terrible times (vertical pumps, no support, near ATH)

---

## PROBLEM STATEMENT

**Observed Issues:**
1. **PITBULL**: Entered during 160% vertical pump with NO sideways movement - pure pump-and-dump
2. **RBFISH**: Entered near ATH with descending resistance and NO support visible
3. Pattern: Bot enters tokens that ANY trader would instantly skip

**Expected Behavior:**
- Wyckoff gate should block tokens with no consolidation (< 15% sideways)
- Structure gate should require support levels with 2+ touches
- RSI gate should block when RSI > 80 (overbought)

**Suspected Root Causes (from expert analysis):**
1. Gates receiving empty/insufficient candle data
2. Gates fail-open on errors (treat missing data as "passed")
3. Definition mismatch: checking existence not quality of support

---

## ENTRY GATE SYSTEMS

### Gate 1: ATH Proximity Gate
- **File**: `entry_gates.py` → `_check_ath_proximity()`
- **Rule**: Block if price within 25% of 24h ATH
- **Log Keywords**: `ATH Gate`, `peak_distance`

### Gate 2: Volume Gate  
- **File**: `entry_gates.py` → `_check_minimum_volume()`
- **Rule**: Require $5K 5min volume OR 3% volume/MC ratio
- **Log Keywords**: `Volume Gate`, `min_volume`

### Gate 3: Technical Setup Gate
- **File**: `entry_gates.py` → `_check_technical_setup()`
- **Rule**: Block if descending resistance with high pressure
- **Log Keywords**: `Technical Setup Gate`, `diagonal_pressure`, `descending_resistance`

### Gate 4: Technical Structure Gate
- **File**: `entry_gates.py` → `_check_technical_structure()`
- **Rule**: Require support level OR ascending trendline
- **Log Keywords**: `Technical Structure Gate`, `support_levels`, `trendlines`

### Gate 5: Wyckoff Structure Gate (CRITICAL)
- **File**: `structure_gate.py` → `analyze_structure()`
- **Rule**: Block if score 0-25 (no structure), Learning only if 26-50
- **Log Keywords**: `StructureGate`, `Wyckoff`, `consolidation_ratio`, `pump_speed`, `base_width`
- **Expected Data**: 120 candles of 1m OHLCV data

### Gate 6: RSI Overbought Gate (CRITICAL)
- **File**: `entry_gates.py` → `_check_rsi_overbought()`
- **Rule**: Block if RSI > 80
- **Log Keywords**: `RSI Gate`, `rsi_value`, `overbought`

---

## LOG SEARCH KEYWORDS

Search these in deployment logs to find what data each gate actually receives:

### For PITBULL token specifically:
```
SEARCH: "pitbull" OR "PITBULL"
```

### Wyckoff Gate Data Flow:
```
SEARCH: "StructureGate" 
SEARCH: "Wyckoff"
SEARCH: "consolidation_ratio"
SEARCH: "pump_speed"
SEARCH: "base_width"
SEARCH: "support_touches"
SEARCH: "Insufficient candle data"
SEARCH: "Not enough price data"
```

### Entry Gate Results:
```
SEARCH: "Entry gates PASSED"
SEARCH: "Entry gates FAILED"
SEARCH: "ENTRY_GATE_BLOCKED"
SEARCH: "gates for pitbull"
```

### Candle Data Issues:
```
SEARCH: "candle_data"
SEARCH: "DexPaprika"
SEARCH: "Birdeye"
SEARCH: "OHLCV"
SEARCH: "No candles"
SEARCH: "empty candle"
```

### RSI Gate:
```
SEARCH: "RSI Gate"
SEARCH: "rsi_value"
SEARCH: "overbought"
SEARCH: "RSI > 80"
SEARCH: "RSI unavailable"
```

### BUY Signal Decision:
```
SEARCH: "BUY signal"
SEARCH: "LEARNING signal"
SEARCH: "SuperAI"
SEARCH: "entry_decision"
```

---

## SQL QUERIES FOR PRODUCTION DATABASE

Run these on production database to analyze entry patterns:

### Query 1: Get all entry signals with their gate data
```sql
SELECT 
    sh.token_name,
    sh.token_symbol,
    sh.signal_type,
    sh.signal_timestamp,
    sh.entry_price,
    sh.entry_market_cap,
    sh.ai_confidence,
    sh.conviction_score,
    sh.entry_gates_passed,
    sh.chart_data_json,
    tp.final_roi_percent,
    tp.result_type
FROM signal_history sh
LEFT JOIN token_performance tp ON sh.token_address = tp.token_address
WHERE sh.signal_type IN ('BUY', 'LEARNING')
ORDER BY sh.signal_timestamp DESC
LIMIT 50;
```

### Query 2: Find entries that became big losses (entry gate failures)
```sql
SELECT 
    tp.token_name,
    tp.final_roi_percent,
    tp.entry_timestamp,
    sh.entry_gates_passed,
    sh.chart_data_json
FROM token_performance tp
JOIN signal_history sh ON tp.token_address = sh.token_address
WHERE tp.final_roi_percent < -40
ORDER BY tp.final_roi_percent ASC
LIMIT 20;
```

### Query 3: Check if Wyckoff/Structure data exists in recent entries
```sql
SELECT 
    token_name,
    signal_timestamp,
    chart_data_json::text LIKE '%wyckoff%' as has_wyckoff_data,
    chart_data_json::text LIKE '%structure_score%' as has_structure_score,
    chart_data_json::text LIKE '%consolidation%' as has_consolidation_data
FROM signal_history
WHERE signal_type = 'BUY'
ORDER BY signal_timestamp DESC
LIMIT 30;
```

### Query 4: Get PITBULL token entry data specifically
```sql
SELECT *
FROM signal_history
WHERE LOWER(token_name) LIKE '%pitbull%'
   OR LOWER(token_symbol) LIKE '%pitbull%';
```

### Query 5: Get RBFISH token entry data specifically
```sql
SELECT *
FROM signal_history
WHERE LOWER(token_name) LIKE '%rbfish%'
   OR LOWER(token_symbol) LIKE '%rbfish%'
   OR LOWER(token_name) LIKE '%rainbow%fish%';
```

---

## INVESTIGATION CHECKLIST

### Step 1: Verify Data Flow
- [ ] Search logs for "Insufficient candle data" - how often does this appear?
- [ ] Search logs for "StructureGate" - is it being called?
- [ ] Search logs for "consolidation_ratio" - what values are being calculated?
- [ ] For PITBULL: What was the structure score? What candle count was received?

### Step 2: Verify Gate Decisions
- [ ] Search logs for "Entry gates PASSED" for PITBULL - did all gates pass?
- [ ] Search logs for "Entry gates FAILED" - are any tokens being blocked?
- [ ] What is the ratio of PASSED vs FAILED in recent hours?

### Step 3: Check Fail-Open Behavior
- [ ] Search logs for any errors/exceptions in entry_gates.py
- [ ] Search logs for "default" scores being used
- [ ] When candle data is missing, does the gate BLOCK or PASS?

### Step 4: Database Analysis
- [ ] Run Query 1: Do recent BUY signals have chart_data_json populated?
- [ ] Run Query 2: What do losing trades have in their gate data?
- [ ] Run Query 3: How many entries have wyckoff/structure data?

---

## SUSPECTED CODE ISSUES TO VERIFY

### Issue 1: Wyckoff Gate Fail-Open
**File**: `entry_gates.py` line ~265-290
**Check**: When `candle_data` is None or empty, does it return PASS or BLOCK?

### Issue 2: Structure Gate Default Score
**File**: `structure_gate.py` line ~105-108
**Check**: What score is returned when data is insufficient?

### Issue 3: RSI Gate Fail-Open
**File**: `entry_gates.py` line ~300+
**Check**: When RSI data unavailable, does it BLOCK or PASS?

### Issue 4: Candle Data Pipeline
**Files**: `chart_analyzer.py`, `dexpaprika_adapter.py`
**Check**: Is candle_data actually being passed to entry gates?

---

## RESULTS LOG

### Log Search Results:
(Fill in after searching production logs)

| Search Term | Count Found | Sample Finding |
|-------------|-------------|----------------|
| "StructureGate" | | |
| "consolidation_ratio" | | |
| "Entry gates PASSED" | | |
| "Entry gates FAILED" | | |
| "Insufficient candle data" | | |

### SQL Query Results:
(Fill in after running queries)

**Query 1 Result**: 
**Query 2 Result**: 
**Query 3 Result**: 
**Query 4 (PITBULL)**: 
**Query 5 (RBFISH)**: 

---

## CONCLUSIONS

### Working Systems:
- (List after investigation)

### Broken/Bypassed Systems:
- (List after investigation)

### Root Cause:
- (Determine after investigation)

### Recommended Fixes:
- (Define after finding root cause)
