# Expert Bug Report - January 3, 2026

## Executive Summary

The trading bot sent 4 LEARNING signals in 5 hours, all resulting in significant losses (-48% to -97% ROI). Analysis reveals two critical bugs that allowed bad tokens to pass security and entry gates.

---

## Bug #1: PumpSwap Tokens Bypass Security (NC Token Issue)

### Problem Description
Token "New Currency" (NC) passed security despite:
- NOT being a Pump.fun token
- Having no locked liquidity
- Being on PumpSwap (different DEX)

The security gate incorrectly assumes ALL PumpSwap tokens "graduated" from Pump.fun and are safe.

### Evidence from Production Logs
```
✅ NON-PUMPFUN PASS (PARTIAL): 5LDwJee... - UNKNOWN APIs allowed (critical checks passed)
📍 DEX: pumpswap
```

### Root Cause
File: `pumpfun_security_gate.py`, lines 1993-2004

```python
if has_pumpswap:
    # Token is on PumpSwap - this means it GRADUATED from Pump.fun
    # PumpSwap is the official graduation DEX with locked LP
    origin_details['is_pumpfun_origin'] = True  # ❌ WRONG ASSUMPTION
    origin_details['check_source'] = 'DexScreener (pumpswap pair found - graduated from Pump.fun)'
    origin_details['graduation_status'] = 'graduated_to_pumpswap'
    
    logger.info(f"✅ PUMPFUN ORIGIN VERIFIED: {token_address[:8]} - Has PumpSwap pair (graduated with locked LP)")
    
    # Cache the result
    self._origin_cache[token_address] = (time.time(), True, origin_details)
    return True, origin_details  # ❌ ALLOWS TOKEN WITHOUT VERIFICATION
```

### The Flawed Logic
The code assumes:
1. If a token is on PumpSwap → It must have graduated from Pump.fun
2. If it graduated from Pump.fun → Its LP is locked
3. Therefore → It's safe

**Reality**: Tokens can launch DIRECTLY on PumpSwap without ever being on Pump.fun. These tokens do NOT have locked LP.

### Additional Problem - Partial Pass Logic
File: `pumpfun_security_gate.py`, lines 2176-2185

```python
if not is_pumpfun:
    # Check if critical checks PASSED (on-chain + holders)
    critical_passed = 'on_chain' in passed_checks or 'holders' in passed_checks
    
    if critical_passed:
        # ✅ ALLOW: GoPlus UNKNOWN but critical security checks PASSED
        logger.info(f"✅ NON-PUMPFUN PASS (PARTIAL): {token_address[:8]} - UNKNOWN APIs allowed (critical checks passed)")
```

This allows non-Pump.fun tokens through if basic on-chain checks pass, even without LP verification.

### Suggested Fix Options

**Option A: Block all non-Pump.fun tokens**
```python
if has_pumpswap and not has_pumpfun:
    # PumpSwap token that was NEVER on Pump.fun bonding curve
    # Cannot verify it graduated - could be native PumpSwap (unsafe)
    origin_details['is_pumpfun_origin'] = False
    origin_details['check_source'] = 'DexScreener (pumpswap only - no proof of Pump.fun graduation)'
    origin_details['graduation_status'] = 'UNVERIFIED_PUMPSWAP'
    
    logger.error(f"🚫 BLOCKING PUMPSWAP TOKEN: {token_address[:8]} - No Pump.fun bonding curve history")
    return False, origin_details
```

**Option B: Require Pump.fun API confirmation before allowing PumpSwap**
Only allow PumpSwap tokens if Pump.fun API returns 404 (meaning token WAS on bonding curve but graduated) AND has PumpSwap pair.

---

## Bug #2: RSI Defaults to 50.0 When Data Missing (Upstream Default Problem)

### Problem Description
The RSI Gate correctly detects RSI=50.0 as "unavailable data" and blocks. But RSI is ALWAYS 50.0 because of **upstream default values** in the code, not because of the RSI calculation function itself.

### Evidence from Production Logs
```
⚠️ RSI Gate [Flying Cocaine Dictator]: RSI=50.0 exactly - likely default value, treating as unavailable
🚫 RSI Gate [Flying Cocaine Dictator]: RSI_DATA_UNAVAILABLE: Cannot assess overbought risk without RSI data - BLOCKED for safety

⚠️ RSI Gate [One Rainmaker]: RSI=50.0 exactly - likely default value, treating as unavailable
🚫 RSI Gate [One Rainmaker]: RSI_DATA_UNAVAILABLE: Cannot assess overbought risk without RSI data - BLOCKED for safety
```

ALL tokens in the last 5 hours show RSI=50.0 exactly.

### Root Cause: Upstream Defaults to 50.0

The RSI calculation function (chart_analyzer.py, lines 444-485) now correctly returns `None` when data is insufficient. **This is NOT the bug.**

The bug is that **downstream code defaults RSI to 50 when not set**:

#### Location 1: chart_analyzer.py, line 2010
```python
def _analyze_entry_timing(self, indicators: Dict[str, Any], prices: List[float], current_price: float) -> Dict[str, Any]:
    # ...
    rsi = indicators.get('rsi', 50)  # ❌ Defaults to 50 if RSI calculation failed/returned None
```

#### Location 2: chart_analyzer.py, line 2428
```python
# In analyze_chart() return dict:
{
    # ...
    'rsi': indicators.get('rsi', 50),  # ❌ Defaults to 50 if not set
    'rsi_overbought': indicators.get('rsi_overbought', False),
    'rsi_oversold': indicators.get('rsi_oversold', False),
}
```

### The Data Flow Issue

1. **RSI calculation** (`_calculate_rsi`) is called with price data
2. If prices are empty or insufficient → returns `None`
3. `indicators['rsi']` is never set (stays missing)
4. Later, `indicators.get('rsi', 50)` defaults to 50
5. Entry gate sees RSI=50.0 exactly → treats as unavailable → BLOCKS

**The question is: WHY are prices empty/insufficient?**

### Evidence Needed from Logs

Search deployment logs for these patterns to trace WHY price data is missing:

```
"RSI calculation: insufficient data"
"OHLCV"
"dexpaprika"
"birdeye"
"candle"
"prices list has"
```

### Suggested Fix Options

**Option A: Change defaults from 50 to None (recommended)**
```python
# chart_analyzer.py line 2010
rsi = indicators.get('rsi')  # Returns None if not set (don't default to 50)

# chart_analyzer.py line 2428
'rsi': indicators.get('rsi'),  # None instead of 50
```

Then update entry_gates.py to handle None explicitly:
```python
if rsi is None:
    # RSI data unavailable - handle appropriately
```

**Option B: Add logging to trace price data flow**
Add debug logs in `calculate_indicators()` to see if prices list is empty:
```python
logger.info(f"RSI DEBUG: {token_name} - prices list has {len(prices)} items")
```

**Option C: Investigate OHLCV data fetching**
Check if DexPaprika/Birdeye API is returning candle data. The OHLCV fetch is at:
- chart_analyzer.py, line 190: `candles = await dexpaprika.get_ohlcv(token_address, "1m", limit)`
- chart_analyzer.py, line 211: Birdeye fallback

If OHLCV APIs are failing, no prices = no RSI = defaults to 50.

---

## Bug #3: Entry Gates Don't Apply to LEARNING Signals

### Problem Description
All 4 bad tokens were sent as LEARNING signals. The entry gates (RSI, Wyckoff, Continuation) ran and said "BLOCK", but the tokens still got through because:

**LEARNING signals bypass gate blocks entirely.**

### Evidence from Production Logs
```
# Gates said BLOCK:
🚫 RSI Gate [Flying Cocaine Dictator]: RSI_DATA_UNAVAILABLE - BLOCKED for safety
⚠️ Wyckoff Gate [Flying Cocaine Dictator]: Score=40/100, Quality=weak_structure

# But signal was STILL sent:
📚 LEARNING SIGNAL - DATA COLLECTION 📚
🪙 Flying Cocaine Dictator ($FCD)
```

### Root Cause: Signal Type Determined BEFORE Gate Checks Applied

The signal routing happens in `super_ai_engine.py` (lines 733-840). The logic determines signal_type based on:
- Pattern matches (insufficient data → LEARNING)
- Confidence thresholds
- Conviction scores
- Pattern routing

**But entry gates are NOT checked here.** The gates run separately and their BLOCK decisions are ignored for LEARNING signals.

#### Code Flow (super_ai_engine.py):

**Line 738-768: Insufficient data bypass**
```python
insufficient_data = pattern_result.get('similar_count', 0) < 5
if insufficient_data:
    signal_type = "LEARNING"  # ❌ Forced to LEARNING, gates ignored
    category = "INSUFFICIENT_DATA_COLLECTION"
    # ... returns immediately, never checks gates
    return result
```

**Line 804-811: Pattern gate not met → LEARNING**
```python
elif not pattern_allows_buy:
    signal_type = "LEARNING"  # ❌ Downgraded to LEARNING, gates ignored
    category = "PATTERN_LEARNING"
```

**Line 824-829: Low confidence → LEARNING**
```python
elif final_confidence >= 50:
    signal_type = "LEARNING"  # ❌ Data collection mode, gates ignored
    category = "DATA_COLLECTION"
```

### Where Gates ARE Checked (but too late)

Entry gates run in `entry_gates.py` but their results are only used to:
1. Downgrade BUY → LEARNING (not block entirely)
2. Add warnings to logs (no enforcement)

The gate results are NOT passed back to super_ai_engine to prevent signal emission.

### Impact
- Bad tokens (pump-dumps, no liquidity, weak structure) still get sent as LEARNING signals
- Users may trade these "learning" signals and lose money
- 4 out of 4 signals in the last 5 hours were LEARNING signals that should have been BLOCKED
- Defeats the purpose of the safety gates

### Suggested Fix

**Option A: Check gates BEFORE signal emission (recommended)**

In the signal emission pipeline (likely in `start_bot.py` or `unified_sender.py`), add gate check:
```python
# BEFORE sending any signal (including LEARNING):
gate_results = await check_entry_gates(token_data)

if gate_results.any_blocked:
    logger.warning(f"🚫 GATE BLOCKED - No signal will be sent: {token_name}")
    logger.warning(f"   Block reasons: {gate_results.block_reasons}")
    return  # Don't emit ANY signal

# Only emit signal if all gates passed
await send_signal(token_data)
```

**Option B: Return gate results to super_ai_engine**

Modify super_ai_engine to receive gate results and use them in routing:
```python
# If ANY gate explicitly BLOCKED, force REJECT instead of LEARNING
if gate_results.any_hard_block:
    signal_type = "REJECT"
    category = "GATE_BLOCKED"
    ai_reasoning = f"Entry gates blocked: {gate_results.block_reasons}"
```

**Option C: Raise LEARNING threshold**

If gates can't be enforced, at least require higher quality for LEARNING:
- Wyckoff score ≥ 50 (currently allows any score)
- RSI must be available (not 50.0 default)
- Only tokens from Pump.fun origin (not PumpSwap)

---

## Summary of Issues

| Bug | Severity | Impact | Fix Difficulty |
|-----|----------|--------|----------------|
| #1 PumpSwap bypass | CRITICAL | Allows non-Pump.fun rugs | Medium |
| #2 RSI always 50.0 | HIGH | All tokens blocked by RSI or no RSI protection | Needs investigation |
| #3 Gates bypass LEARNING | HIGH | Bad tokens still get signaled | Easy |

---

## Files to Review

1. `pumpfun_security_gate.py` - Lines 1993-2004, 2176-2185
2. `chart_analyzer.py` - Lines 385-398, 444-485
3. `entry_gates.py` - Lines 641-672
4. OHLCV data fetching code (dexpaprika adapter, birdeye fallback)

---

## Log Keywords to Search

For Bug #2 (RSI data):
```
"RSI calculation"
"insufficient data"
"OHLCV"
"dexpaprika"
"candles"
"prices"
```

For Bug #1 (Security):
```
"NON-PUMPFUN PASS"
"pumpswap"
"graduation"
"origin verified"
```

For Bug #3 (Gate bypass):
```
"LEARNING"
"BLOCKED"
"gate"
```
