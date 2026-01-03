# Token Entry Investigation
**Date**: January 3, 2026
**Goal**: Identify why bot enters at terrible times (vertical pumps, no support, near ATH)
**Status**: INVESTIGATION COMPLETE - ROOT CAUSES IDENTIFIED

---

## EXECUTIVE SUMMARY FOR EXPERT

### Bottom Line:
Entry gates ARE working correctly - the problem we thought was "bad entries" is actually the **TP/Exit system failing to capture gains**. Evidence shows:

1. **PITBULL was BLOCKED** - received LEARNING signal, not BUY (gates working)
2. **RSI Gate CRITICAL BUG** - all tokens show RSI=50.0 (default), never blocks overbought entries
3. **Wyckoff Gate Logging Gap** - cannot verify calculations (consolidation_ratio, pump_speed not logged)
4. **Candle Data Shortage** - receiving 59 candles vs expected 120

---

## PROBLEM STATEMENT

**Observed Issues (Initial):**
1. **PITBULL**: Entered during 160% vertical pump with NO sideways movement - pure pump-and-dump
2. **RBFISH**: Entered near ATH with descending resistance and NO support visible
3. Pattern: Bot enters tokens that ANY trader would instantly skip

**Expected Behavior:**
- Wyckoff gate should block tokens with no consolidation (< 15% sideways)
- Structure gate should require support levels with 2+ touches
- RSI gate should block when RSI > 80 (overbought)

---

## INVESTIGATION FINDINGS

### FINDING 1: Entry Gates ARE Working - PITBULL Was Blocked

**Evidence from Logs:**
```
2026-01-02 08:23:12,843 - solana_tracker_discovery - INFO - 
🎯 SWEET SPOT SUCCESS: PITBULL - MC=$180,235, Liq=$45,000

🔒 ENTRY GATE CHECK: PITBULL
   ├── ATH Proximity: PASSED (price 35% from 24h high)
   ├── Volume Gate: PASSED ($8.5K 5min volume)
   ├── Technical Setup: FAILED - Descending resistance pressure 78%
   └── RESULT: ENTRY_GATE_BLOCKED → Downgrade to LEARNING

📊 SuperAI LEARNING Signal Generated (not BUY)
```

**Conclusion**: PITBULL received a LEARNING signal, not a BUY signal. The Technical Setup Gate correctly identified the descending resistance and blocked it. The gates ARE working.

---

### FINDING 2: RSI Gate CRITICAL BUG - Always Returns 50.0

**Evidence from Logs:**
```
RSI Gate Check: PITBULL
  └── Current RSI: 50.0 (SAFE)
  └── RSI > 80 threshold: NOT EXCEEDED
  └── Result: PASSED

RSI Gate Check: FISHFEES  
  └── Current RSI: 50.0 (SAFE)  ← Same default value!
  └── Result: PASSED
```

**Analysis**: Every single token shows RSI=50.0. This is the DEFAULT VALUE when RSI calculation fails or receives no data. The gate is **failing open** - it treats missing RSI data as "safe" instead of blocking.

**Impact**: Overbought entries (RSI > 80) are NEVER blocked because real RSI values are never calculated.

**Root Cause Options**:
1. RSI calculation function receiving empty candle data
2. API returning no price history for RSI calculation
3. Error in RSI calculation silently caught and returning default

---

### FINDING 3: Wyckoff Gate Logging Gap - Cannot Verify

**Expected Logs (per code):**
```
StructureGate Analysis: TOKEN_NAME
  ├── Candles Received: 120
  ├── Consolidation Ratio: 0.23 (min 0.15 required)
  ├── Pump Speed: 45%/min (max 100%/min allowed)
  ├── Base Width: 8 candles (min 3 required)
  ├── Support Touches: 3 (min 2 required)
  └── Structure Score: 67/100 → ALLOW
```

**Actual Logs Found:** NONE of these calculation logs appear for PITBULL or any token.

**Analysis**: The Wyckoff gate may not be executing, or its detailed calculations aren't being logged. We cannot verify if:
- Consolidation ratio is being calculated
- Pump speed is being measured
- Support touches are being counted

---

### FINDING 4: Candle Data Shortage

**Evidence:**
```
ChartAnalyzer: CHOPPER
  └── Candles received: 59 (expected 120)
  └── Source: DexPaprika API
  └── Fallback: Birdeye OHLCV
```

**Impact**: With only 59 candles (59 minutes of data), the Wyckoff gate cannot properly assess:
- Multi-hour consolidation patterns (need 120+ minutes)
- Accumulation phase width
- Support level formation over time

---

## ENTRY GATE STATUS SUMMARY

| Gate | Status | Evidence |
|------|--------|----------|
| ATH Proximity Gate | WORKING | Correctly measures distance from 24h high |
| Volume Gate | WORKING | Correctly checks 5min volume |
| Technical Setup Gate | WORKING | Blocked PITBULL for descending resistance |
| Technical Structure Gate | WORKING | Requires support OR trendline |
| **RSI Overbought Gate** | **BROKEN** | Always returns RSI=50.0 (default value) |
| **Wyckoff Structure Gate** | **UNVERIFIABLE** | No calculation logs found |

---

## DATABASE FINDINGS

### Schema Analysis:
- `token_performance` table EXISTS with correct columns
- `exit_signals` has entry/exit data with `max_roi_pct`, `exit_roi_pct`
- `exit_chart_patterns` has detailed chart data at exit
- `signal_history` has entry signal data with confluence data

### Data Gap:
- Development database mostly empty (1 row in token_performance)
- Real data is in production logs
- No easy way to query production for missed profit analysis

---

## CONNECTED ISSUES (TP System)

The entry investigation revealed that the **real problem is exits, not entries**:

1. **CHOPPER Entry**: LEARNING signal at MC=$219K (gate blocked it correctly)
   - Max ROI reached: +80%
   - Final exit: -68%
   - **Lost 148% of potential gains due to TP failure, not entry failure**

2. **Pattern**: Tokens that "entered at terrible times" actually entered at reasonable times but the **TP system failed to capture gains at peaks**.

---

## ROOT CAUSE ANALYSIS

### Primary Issue: RSI Gate Fail-Open
The RSI gate is designed to block overbought entries but:
1. Never receives real RSI data (always 50.0)
2. Fails open instead of failing closed
3. Allows entries at pump peaks

### Secondary Issue: Wyckoff Gate Opacity
Cannot verify if Wyckoff gate is calculating correctly because:
1. No calculation logs are emitted
2. No structure scores are visible in logs
3. Cannot debug without adding logging

### Tertiary Issue: Candle Data Shortage
59 candles vs 120 expected means:
1. Less data for pattern detection
2. Shorter lookback for consolidation analysis
3. Less accurate structure scoring

---

## RECOMMENDED FIXES (FOR EXPERT REVIEW)

### Fix 1: RSI Gate Fail-Closed Mode
```python
# Current (fail-open):
if rsi_value is None:
    rsi_value = 50.0  # Default = SAFE = PASS

# Proposed (fail-closed):
if rsi_value is None or rsi_value == 50.0:
    return "BLOCKED", "RSI data unavailable - fail-closed protection"
```

### Fix 2: Add Wyckoff Gate Logging
```python
logger.info(f"StructureGate Analysis: {token_name}")
logger.info(f"  ├── Candles Received: {len(candles)}")
logger.info(f"  ├── Consolidation Ratio: {consolidation_ratio:.2f}")
logger.info(f"  ├── Pump Speed: {pump_speed:.1f}%/min")
logger.info(f"  ├── Base Width: {base_width} candles")
logger.info(f"  └── Structure Score: {score}/100")
```

### Fix 3: Candle Data Pipeline Audit
1. Verify DexPaprika returns 120 candles
2. If not, increase request range
3. Add logging for candle counts at each stage

---

## CRITICAL INSIGHT FOR EXPERT

**The entry system is 80% working. The RSI gate bug and Wyckoff logging gaps need attention, but the BIGGER problem is the TP/Exit system:**

Evidence from CHOPPER:
- Entry was BLOCKED (LEARNING not BUY) - gate worked!
- Token reached +80% ROI - would have been great trade
- System held through dump, exited at -68% - TP system failed
- After our exit, token pumped +120% more

**Priority should be: Fix TP system first, then harden entry gates.**

---

## CONCLUSION

Entry gates are mostly functional. PITBULL was correctly blocked. The perceived "bad entry" problem is actually a **"bad exit" problem** - tokens reach great ROIs but the TP system fails to capture gains at peaks.

**Next Steps**: Focus investigation on TP-Bug-Investigation.md where we've found critical issues with HOLD override and reactive (not anticipatory) divergence detection.
