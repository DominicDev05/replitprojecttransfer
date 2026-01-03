# Continuation Probability Gate Investigation

Created: Jan 3, 2026

## Problem Statement

From manual trade review, roughly half of losing trades were structurally late-stage or pump-and-dump entries. These tokens entered near distribution or end-of-cycle and never had real continuation potential, even with perfect exits.

### Bad Entries (Late-Stage / Pump-Dumps)
- RBFISH - Very bad entry at ATH
- SOCAM - Very bad, end of pump-and-dump
- GENESIS - Pump-and-dump, very bad
- POKU - Bad entry, pump-and-dump
- SHIP - Bad entry, pump-and-dump
- laying - Bad entry, before entry was P&D then bled out
- HNYA - Very bad, minutes before 90% dump
- sawmali - Bad entry at ATH
- HALON - Bad entry
- TEPE - Bad entry near ATH, never pumped
- MMC - Very bad, pump-and-dump
- AHAB - Very bad, near ATH never pumped
- Fireplace - Bad entry near top, never pumped
- BIGWHALE - Mid entry, chart looked fake

### Good Entries (Early / Reset Structure)
- DOWZA - Perfect entry
- SOLAMA - Perfect entry
- Lobster - Perfect, huge pump
- HORSE - Perfect entry
- CHOPPER - Good entry
- Chinese Whales - Great entry
- Pitbull - Dipped after buy (timing issue, not structure)
- KREDO - Good entry
- Yoshi - Good entry near support, pumped later
- MG - Good entry
- WHALEFAN - Good entry, just never pumped
- DECLOUD - Good entry
- FPS - Okay entry, token just never pumped

## Root Cause

The bad entries share this pattern:
1. **Large recent vertical expansion** - Token already pumped significantly
2. **Entry at distribution / end-of-cycle** - Entering near the top
3. **No reset structure** - No higher-low, reclaim, or base forming
4. **Volume fading** - Distribution (sellers exhausting) instead of consolidation

The good entries either:
- Had **early entry** before the pump
- Showed **reset structure** after first leg (higher low, base, reclaim)
- Had **continuation potential** due to structural setup

## Solution: Continuation Probability Gate

A simple gate that ONLY activates after detecting a significant recent pump. If no pump is detected, the token passes automatically (early entry = good).

### Gate Logic

```
1. PUMP DETECTION (volatility-adjusted)
   - Calculate recent price expansion (low to high in last 20 candles)
   - Compare to baseline volatility (candle-to-candle movement before pump window)
   - Pump detected if:
     a) Expansion >= 80% (absolute trigger), OR
     b) Expansion >= 50% AND >= 2.5x normal volatility

2. IF NO PUMP DETECTED:
   → ALLOW (early entry)

3. IF PUMP DETECTED, CHECK RESET STRUCTURE:
   - Higher Low: Price dipped after peak but held above prior swing low
   - Base Formation: Sideways consolidation (4+ candles, <20% range)
   - Volume Reset: Volume compression (stable low volume), not monotonic decay
   - Reclaim: Price dropped below key level then recovered above it

4. DECISION:
   - Reset signals >= 1 → ALLOW (continuation potential)
   - Reset signals = 0 → BLOCK (late-stage, high risk)
```

### Thresholds

| Parameter | Value | Rationale |
|-----------|-------|-----------|
| pump_volatility_multiplier | 2.5x | Pump must be 2.5x normal volatility to trigger gate |
| pump_absolute_min_pct | 50% | Minimum move to even consider as pump |
| pump_absolute_trigger_pct | 80% | 80%+ always triggers regardless of volatility |
| pump_lookback_candles | 20 | Check last 20 1-minute candles |
| higher_low_min_dip_pct | 10% | Must dip at least 10% to form valid higher low |
| higher_low_tolerance_pct | 5% | HL can be within 5% of prior low |
| base_min_candles | 4 | At least 4 candles of consolidation |
| base_max_range_pct | 20% | Base range must be <20% |
| volume_decay_threshold | 0.7 | <70% of prior = decay |
| volume_compression_min_candles | 3 | Need 3+ candles of stable volume |
| min_reset_signals | 1 | Need at least 1 reset signal to allow |

### Why Volatility-Adjusted?

Fixed percentage thresholds would over-trigger on naturally volatile small caps. A 50% move in a token with 10% average candle swings is normal. A 50% move in a token with 2% average swings is a massive pump.

By comparing to baseline volatility, we:
- Avoid blocking legitimate volatile tokens with healthy growth
- Catch abnormal vertical spikes that indicate distribution

### Why Volume Compression vs Decay?

**Distribution (Bad)**: Each candle has lower volume than the last
- Sellers exhausting inventory
- Buyers fading
- Price will dump

**Compression (Good)**: Volume drops but stabilizes at low level
- Consolidation phase
- Waiting for next catalyst
- Healthy before next leg

### Integration

The gate is wired into `entry_gates.py` as Gate 8, after the RSI gate:

```python
# Gate 8: Continuation Probability Gate (Jan 3, 2026) - NEW
continuation_result = self._check_continuation_probability(candle_data, token_data)
if not continuation_result[0]:
    rejection_reasons.append(continuation_result[1])
```

### Logging

Every decision is logged with full context:
- Pump size and volatility multiple
- All 4 reset signals (higher_low, base, volume_reset, reclaim)
- Block reason (if blocked)
- Decision reasoning

Example logs:
```
✅ CONTINUATION GATE: ALLOW (early entry) - No pump detected, expansion=35.2%
✅ CONTINUATION GATE: ALLOW (reset found) - Pump +82.1%, signals: higher_low, base
🚫 CONTINUATION GATE: BLOCK - LATE_STAGE_PUMP: +127.3% pump detected (3.2x volatility) with no reset structure (0/1 signals)
```

### Fail-Closed Behavior

Like other gates, this gate fails closed:
- No candle data → BLOCK
- Analysis error → BLOCK

This ensures we never accidentally enter late-stage pumps due to data issues.

## Expected Results

### Tokens that SHOULD be blocked:
- RBFISH (ATH entry, no reset)
- SOCAM (end of P&D, no reset)
- GENESIS (P&D, no reset)
- POKU (P&D, no reset)
- SHIP (P&D, no reset)

### Tokens that SHOULD NOT be blocked:
- DOWZA (early entry OR reset structure)
- SOLAMA (early entry OR reset structure)
- Lobster (early entry OR reset structure)
- HORSE (early entry OR reset structure)
- Any token with higher low, base, volume reset, or reclaim after pump

## Tuning Notes

If the gate is too aggressive (blocking good entries):
1. Increase `pump_absolute_trigger_pct` (default 80%)
2. Increase `pump_volatility_multiplier` (default 2.5x)
3. Decrease `min_reset_signals` to 0 (would require explicit confirmation to block)

If the gate is too lenient (allowing bad entries):
1. Decrease thresholds
2. Increase `min_reset_signals` to 2
3. Add stricter base/volume requirements

## Version History

| Date | Change | Reason |
|------|--------|--------|
| Jan 3, 2026 | Initial implementation | Block late-stage pump entries identified in manual trade review |
