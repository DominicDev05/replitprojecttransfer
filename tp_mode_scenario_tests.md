# TP MODE SYSTEM — SCENARIO STRESS TESTS

**Version:** 1.0  
**Date:** April 13, 2026  
**Purpose:** Simulate 7 real-world scenarios step-by-step to expose hidden gaps before building  
**Companion to:** tp_mode_system_specification.md v3.0  

**Expert-Requested Gaps Addressed in This Document:**
1. tp_mode immutability risk → Scenarios 2, 4 show how stop_mode compensates
2. Time-based failure rules → Scenario 4 (sideways), Scenario 3 (slow bleed) — new INACTIVITY rules proposed
3. Sideways tokens → Scenario 4 dedicated to this gap — new rules added
4. Mode signals overfitting → Section 8: signal necessity audit
5. Execution risks → Section 9: slippage, failed txns, partial fills

---

## TABLE OF CONTENTS

1. [Scenario 1: Perfect Runner](#scenario-1)
2. [Scenario 2: Fake Breakout (Misclassified RUNNER)](#scenario-2)
3. [Scenario 3: Slow Bleed](#scenario-3)
4. [Scenario 4: Sideways Chop](#scenario-4)
5. [Scenario 5: Instant Rug](#scenario-5)
6. [Scenario 6: SCALP That Becomes a Moon](#scenario-6)
7. [Scenario 7: Multi-TP Partial Fill Chaos](#scenario-7)
8. [Mode Signals Necessity Audit](#signal-audit)
9. [Execution Risk Rules](#execution-risks)
10. [Gap Summary & Proposed Fixes](#gap-summary)

---

## Scenario 1: Perfect Runner {#scenario-1}

**Setup:** Token launches on Pump.fun, gets early traction, breaks above initial resistance with expanding volume across all timeframes.

### Initial State

```
Token: MoonDog ($MDOG)
Age: 1.8h | MC: $95K | Liq: $12K | Vol5m: $4.2K
TF Trends: 5m=bullish, 15m=bullish, 1h=bullish, 4h=unknown (too young)
Structure: higher_lows on 5m and 15m
Volume: expanding (ratio 2.1x)
RSI: 62 (healthy, not overbought)
Resistance: $0.000180 — price just broke above at $0.000185
Support: $0.000155
Holders: 285, growing, top10=32%
Social: score=72, trending=true
Security: clean, no clusters
```

### Step-by-Step System Behavior

**T+0: Token discovered → Security gate**
- All security checks PASS (clean token)
- No penalties applied
- → Proceeds to AI evaluation

**T+1: Mode signals computed**
```
mode_signals = {
    breakout_detected: true     (price > resistance + volume > 1.5x)
    near_resistance: false      (already broke above)
    multi_tf_alignment: 3       (5m, 15m, 1h all bullish; 4h unknown=excluded)
    multi_tf_bearish_count: 0
    volume_trend: "expanding"   (ratio 2.1x > 1.3)
    structure_type: "higher_lows"
}
```

**T+2: AI evaluates**
```
AI returns: {
    decision: "BUY",
    quality: 82, timing: 78,
    tp_mode: "RUNNER",
    confidence: 80,
    position_size: "FULL",
    reasoning: "RUNNER: breakout above $0.000180 with 2.1x volume, 3/3 TFs bullish,
                higher lows structure, strong social (72). Classic breakout setup."
}
```

**T+3: Backend guardrails**
- RUNNER quality gate: 82 ≥ 75 → PASS
- RUNNER timing gate: 78 ≥ 65 → PASS
- RUNNER volume gate: "expanding" ≠ "declining" → PASS
- RUNNER TF gate: bearish_count 0 < 2 → PASS
- Trade filter check: no conflicting signals → PASS
- Result: tp_mode_final = RUNNER (no override)

**T+4: Signal sent, monitoring starts**
- Entry price: $0.000185
- TP ladder: +30% ($0.000241) → +60% ($0.000296) → +100% ($0.000370) → +150% ($0.000463) → +200% ($0.000555)
- Stop: -15% hard ($0.000157)
- stop_mode: MODE_B (default)

**T+15min: Price reaches $0.000245 (+32.4%)**
- TP1 triggered at +30%
- Momentum score: 85 (strong) → exit % reduced by 50%: sell 8% instead of 15%
- Sold: 8% of position at +30%
- Breakeven stop ACTIVATES (runner_breakeven_active = True)
- stop_mode: candidates for MODE_C promotion (ROI > 30%)

**T+35min: Price reaches $0.000300 (+62.2%)**
- TP2 triggered at +60%
- Momentum score: 78 → exit % reduced: sell 9% instead of 18%
- Sold: 9% of remaining 92% = 8.3% of total
- Cumulative sold: 16.3%
- Trailing stop activates: -10% from peak

**T+55min: Price reaches $0.000380 (+105.4%)**
- TP3 triggered at +100%
- Momentum score: 70 → moderate reduction: sell 15% of remaining
- Remaining: 83.7% → sell 12.6% of total
- Cumulative sold: 28.9%

**T+1h20min: Price peaks at $0.000520 (+181.1%)**
- TP4 triggered at +150%
- Sell 27% of remaining (71.1%) = 19.2% of total
- Cumulative sold: 48.1%
- TP5 at +200% ($0.000555) not yet hit

**T+1h45min: Price starts declining — $0.000470 (+154%)**
- Trailing stop: -10% from peak ($0.000520) = $0.000468
- Price $0.000470 > $0.000468 → still above trail → HOLD

**T+2h: Price drops to $0.000460 (+148.6%)**
- Trail stop: $0.000468
- Price $0.000460 < $0.000468 → TRAIL STOP FIRES
- Moon bag exit: sell remaining 51.9% at +148.6%
- Position fully closed

### Outcome Analysis
```
Total weighted ROI:
  8.0% sold at +30%   = +2.4%
  8.3% sold at +60%   = +5.0%
  12.6% sold at +100% = +12.6%
  19.2% sold at +150% = +28.8%
  51.9% sold at +148%  = +76.8%
  ───────────────────────────
  TOTAL: +125.6% weighted ROI

Compare to old system (single TP ladder with first TP at +30%):
  Would have sold 20% at +30%, then rode rest with -22% hard floor
  Likely captured ~+60% total (sold too much too early)

RUNNER mode captured 2x more profit.
```

### What Went Right
- Mode selection: CORRECT — token was a genuine runner
- Momentum modulation: sold less at each TP when momentum was strong → kept more for the ride
- Trailing stop: caught the top within -10% → clean exit
- Breakeven stop: was ready as safety net (never needed)

### Hidden Risk Exposed
- **NONE for this scenario** — this is the ideal case. The system is designed for this.

---

## Scenario 2: Fake Breakout (Misclassified RUNNER) {#scenario-2}

**Setup:** Token appears to break above resistance with volume, but it's a liquidity grab. Price reverses sharply after the breakout.

### Initial State

```
Token: FakeRocket ($FRKT)
Age: 3.2h | MC: $180K | Liq: $22K | Vol5m: $5.8K
TF Trends: 5m=bullish, 15m=bullish, 1h=neutral, 4h=neutral
Structure: higher_lows on 5m
Volume: expanding (ratio 1.8x) — looks like breakout volume
Resistance: $0.000420 — price just crossed at $0.000428
Support: $0.000380
Holders: 410, growing, top10=35%
Social: score=55
Security: clean
```

### Step-by-Step

**T+0: Mode signals computed**
```
mode_signals = {
    breakout_detected: true      (price > resistance + volume > 1.5x)
    near_resistance: false
    multi_tf_alignment: 4        (5m bullish, 15m bullish, 1h neutral, 4h neutral — all non-bearish)
    multi_tf_bearish_count: 0
    volume_trend: "expanding"
    structure_type: "higher_lows"
}
```

**T+1: AI evaluates**
```
AI returns: {
    decision: "BUY",
    quality: 76, timing: 66,
    tp_mode: "RUNNER",
    confidence: 72,
    reasoning: "RUNNER: breakout above $0.000420 with 1.8x volume, 4/4 TFs non-bearish,
                higher lows. Moderate social but structure is strong."
}
```

**T+2: Backend guardrails**
- RUNNER quality gate: 76 ≥ 75 → PASS (barely)
- RUNNER timing gate: 66 ≥ 65 → PASS (barely)
- All other gates: PASS
- Result: tp_mode_final = RUNNER

**⚠️ RISK FLAG:** Both quality and timing are BARELY above thresholds. This is a marginal RUNNER.

**T+3: Entry at $0.000428**
- TP1: +30% = $0.000556
- Stop: -15% = $0.000364
- stop_mode: MODE_B

**T+8min: Price peaks at $0.000460 (+7.5%)**
- No TP hit (TP1 is at +30%)
- Volume starts declining
- This was the liquidity grab peak

**T+15min: Price drops to $0.000415 (-3.0%)**
- stop_mode evaluation: declining volume + failing to hold breakout
- Momentum decay check: NOT triggered (peak ROI was only +7.5%, needs ≥10%)
- HOLD — no exit signal

**T+25min: Price drops to $0.000395 (-7.7%)**
- Structure check: lower high formed at $0.000460, now below support at $0.000420
- stop_mode: MODE_A candidates? Not yet — need "critical weakness" signal
- MODE_B behavior: -15% soft stop not hit yet
- HOLD

**T+35min: Price drops to $0.000375 (-12.4%)**
- MODE_B: approaching -15% soft stop ($0.000364)
- ⚠️ RUNNER's hard stop is -15% = $0.000364
- HOLD (not at -15% yet)

**T+42min: Price drops to $0.000362 (-15.4%)**
- RUNNER hard stop FIRES at -15%
- FULL EXIT at -15.4%
- Position closed

### Outcome Analysis
```
TOTAL: -15.4% loss

Compare if SCALP had been selected:
  -12% hard stop would have fired at T+30min (~$0.000376)
  Loss: -12% instead of -15.4%
  Difference: 3.4% saved

Compare if SWING had been selected:
  -18% hard floor (not hit yet at -15.4%)
  -15% soft stop + cooldown → similar exit timing
  Loss: approximately same
```

### What Went Wrong
- AI classified as RUNNER but it was a fake breakout (liquidity grab)
- The -15% RUNNER stop is 3% worse than SCALP's -12% stop

### Hidden Gaps Exposed

**GAP 1: No early momentum failure detection**

The system has no rule for: "entered on a breakout → breakout failed within 15 minutes."

If price drops below the breakout level ($0.000420) within 15 minutes of entry, the breakout thesis is DEAD. We shouldn't wait for -15%.

**PROPOSED RULE (NEW):**
```
BREAKOUT FAILURE DETECTION:
  IF tp_mode = RUNNER
  AND breakout_detected was true at entry
  AND entry price was above resistance at entry
  AND current price drops BELOW the entry resistance level
  AND this happens within 20 minutes of entry
  THEN → FULL EXIT immediately (reason: "breakout_failure")
```

This would have exited at $0.000415 (-3.0%) instead of $0.000362 (-15.4%).
**Savings: 12.4% per trade.**

**GAP 2: Marginal RUNNER threshold**

Quality=76 and timing=66 are BARELY above the RUNNER gates (75/65). This token should probably have been SWING.

**PROPOSED RULE (NEW):**
```
MARGINAL RUNNER BUFFER:
  IF quality < 80 OR timing < 70 (within 5 points of threshold)
  THEN → Flag as "marginal RUNNER" in logs
  AND → Apply SWING stop (-18%) instead of RUNNER stop (-15%)
  (Still use RUNNER TP ladder — upside is preserved, downside is tighter)
```

---

## Scenario 3: Slow Bleed {#scenario-3}

**Setup:** Token has decent structure but slowly bleeds 1-2% per monitoring tick with no decisive move. Classic "death by a thousand cuts."

### Initial State

```
Token: SlowDeath ($SDTH)
Age: 4.1h | MC: $145K | Liq: $16K | Vol5m: $2.1K
TF Trends: 5m=neutral, 15m=neutral, 1h=bearish, 4h=unknown
Structure: range (both higher_lows and lower_highs visible)
Volume: steady (ratio 0.95x)
Resistance: $0.000310 (12% above)
Support: $0.000265 (4% below)
Holders: 380, stable, top10=38%
Security: clean
```

### Step-by-Step

**T+0: Mode signals computed**
```
mode_signals = {
    breakout_detected: false
    near_resistance: true        (12% < 15%)
    multi_tf_alignment: 2        (5m neutral, 15m neutral)
    multi_tf_bearish_count: 1    (1h bearish)
    volume_trend: "steady"
    structure_type: "range"
}
```

**T+1: AI evaluates**
```
AI returns: {
    decision: "BUY",
    quality: 62, timing: 58,
    tp_mode: "SWING",
    confidence: 60,
    reasoning: "SWING: range-bound with support nearby (4%), 2/3 TFs non-bearish.
                Moderate quality, entry near range low. Expecting bounce to range high."
}
```

**T+2: Backend guardrails → PASS (standard SWING)**
**T+3: Trade filter check:**
- Conflicting signals check: bearish_count=1, volume="steady", quality=62 → NOT triggered (needs bearish≥2 AND declining AND quality<65)
- PASS

**T+4: Entry at $0.000276**
- TP1: +20% = $0.000331
- Stop: -18% hard floor = $0.000226
- stop_mode: MODE_B

**T+10min: Price $0.000273 (-1.1%)**
- Slight decline. No trigger.
- Volume: declining slightly

**T+20min: Price $0.000270 (-2.2%)**
- Continuing slow decline
- No dramatic moves, no structure breaks
- Momentum decay check: peak ROI was only +0% (never went positive) → needs ≥10% → NOT triggered
- HOLD

**T+30min: Price $0.000268 (-2.9%)**
- Still declining
- Volume now clearly declining (ratio 0.5x)
- No TP anywhere close
- HOLD — nothing triggers

**T+45min: Price $0.000264 (-4.3%)**
- Support ($0.000265) just broke
- Support break check (P5): price >5% below support? $0.000264 is only 0.4% below → NOT triggered (needs >5%)
- Volume confirmation for support break: volume ratio 0.5x < 1.5x required → NOT triggered
- HOLD

**T+1h: Price $0.000260 (-5.8%)**
- Now 1.9% below support — still under the 5% threshold for P5
- Slow bleed continues
- No exit triggers firing

**T+1h30min: Price $0.000255 (-7.6%)**
- 3.8% below support — still under 5% threshold
- MODE_B soft stop at -15% is at $0.000235 — still far away
- HOLD

**T+2h: Price $0.000250 (-9.4%)**
- 5.7% below support → P5 SHOULD fire now
- BUT volume confirmation needed (1.5x avg) — volume is at 0.4x → FAILS
- P5 does NOT fire because volume is too low
- HOLD

**T+3h: Price $0.000242 (-12.3%)**
- 8.7% below support, no volume spike
- Approaching -15% soft stop ($0.000235)
- HOLD

**T+3h20min: Price $0.000235 (-14.9%)**
- MODE_B soft stop at -15% → enters 15-minute cooldown
- If price doesn't recover 3% in 15 min → FULL EXIT

**T+3h35min: Price $0.000233 (-15.6%)**
- No recovery during cooldown
- FULL EXIT at -15.6%

### Outcome Analysis
```
TOTAL: -15.6% loss over 3.5 hours

The token slowly bled for 3.5 HOURS with ZERO positive ROI.
Capital was stuck for 3.5 hours doing nothing.
```

### Hidden Gaps Exposed

**GAP 3: NO INACTIVITY EXIT**

The system has NO rule for: "token has NEVER been positive and is slowly declining."

A token that enters and NEVER shows any upward momentum should be exited much faster.

**PROPOSED RULE (NEW): INACTIVITY / STAGNATION EXIT**
```
STAGNATION EXIT:
  IF time_since_entry > 30 minutes
  AND peak_roi < +3% (never showed real momentum)
  AND current_roi < -3% (underwater)
  AND volume_trend = "declining" OR "steady"
  THEN → FULL EXIT (reason: "stagnation_no_momentum")

ESCALATION:
  IF time_since_entry > 60 minutes
  AND peak_roi < +5% (weak momentum)
  AND current_roi < -2% (underwater)
  THEN → FULL EXIT (reason: "stagnation_extended")
```

With this rule, the slow bleed scenario would have exited at T+30min (~-3.0% to -4.3%) instead of T+3h35min (-15.6%).
**Savings: ~11-12% per trade.**

**GAP 4: SUPPORT BREAK requires volume confirmation — but slow bleeds have NO volume**

The support break exit (P5) requires 1.5x volume confirmation. But slow bleeds specifically DON'T have volume spikes. The support breaks on low volume (sellers giving up, not panic selling).

**PROPOSED RULE MODIFICATION:**
```
SUPPORT BREAK (revised):
  Standard: price >5% below support AND volume > 1.5x → FULL EXIT
  
  NEW — Low-volume support break:
  IF price >5% below support
  AND volume < 0.5x (volume is DYING, not spiking)
  AND time below support > 15 minutes (not just a wick)
  THEN → FULL EXIT (reason: "support_break_exhaustion")
```

This recognizes that low-volume support breaks are ALSO valid exits — they mean buyers have completely disappeared.

---

## Scenario 4: Sideways Chop {#scenario-4}

**Setup:** Token enters and goes absolutely nowhere. Price oscillates in a 3-5% range with no trend. Classic "dead money."

### Initial State

```
Token: FlatLine ($FLAT)
Age: 2.5h | MC: $110K | Liq: $14K | Vol5m: $1.8K
TF Trends: 5m=neutral, 15m=neutral, 1h=neutral, 4h=unknown
Structure: range
Volume: steady (ratio 1.0x)
Resistance: $0.000195 (8% above)
Support: $0.000170 (6% below)
Holders: 310, stable
Security: clean
```

### Step-by-Step

**T+0: Mode signals**
```
mode_signals = {
    breakout_detected: false
    near_resistance: true     (8% < 15%)
    multi_tf_alignment: 3     (5m, 15m, 1h all neutral = non-bearish)
    multi_tf_bearish_count: 0
    volume_trend: "steady"
    structure_type: "range"
}
```

**T+1: AI evaluates**
```
AI returns: {
    decision: "BUY",
    quality: 60, timing: 55,
    tp_mode: "SWING",
    confidence: 58,
    reasoning: "SWING: range-bound accumulation, 3 neutral TFs, steady volume.
                Potential breakout setup. Near lower range."
}
```

**T+2: Backend guardrails → PASS**
**Trade filter:** quality=60, timing=55, confidence=58 — marginal check: quality 55-60 AND timing 50-55 AND confidence < 60 → quality=60 is NOT in 55-60 range (it's the edge, inclusive → needs clarification)

**⚠️ SPEC AMBIGUITY:** Is quality=60 "in range 55-60" or "above range"? This needs to be EXCLUSIVE at top: quality ∈ [55,60) → 60 is NOT marginal. PASS.

**T+3: Entry at $0.000181**
- TP1: +20% = $0.000217
- Stop: -18% hard floor = $0.000148

**T+15min: Price $0.000183 (+1.1%)**
- Slight uptick. HOLD.

**T+30min: Price $0.000179 (-1.1%)**
- Slight downtick. HOLD.

**T+45min: Price $0.000184 (+1.7%)**
- Uptick again. Range behavior. HOLD.

**T+1h: Price $0.000180 (-0.6%)**
- Back to near entry. HOLD.
- Peak ROI: +1.7% — not enough for momentum decay (needs ≥10%)

**T+1h30min: Price $0.000182 (+0.6%)**
- Still chopping. HOLD.

**T+2h: Price $0.000178 (-1.7%)**
- 2 hours in, ROI oscillating between -2% and +2%
- No exit signals triggered
- HOLD

**T+3h: Price $0.000176 (-2.8%)**
- 3 hours. Same pattern. Slowly drifting down.
- HOLD

**T+4h: Price $0.000175 (-3.3%)**
- 4 hours. Dead money.
- HOLD

**T+5h: Price $0.000173 (-4.4%)**
- 5 hours. Very slight downward drift.
- HOLD

**T+6h: SWING time limit fires (P1)**
- Time limit: 6 hours reached
- Current ROI: -4.4%
- P1 says: "evaluate ROI, then exit or continue"
- ROI < 0% → EXIT at -4.4%
- But wait — P1 is lowest priority. What's the actual time-based exit rule?

### Outcome Analysis
```
TOTAL: -4.4% loss over 6 HOURS

Capital stuck for 6 HOURS with zero opportunity captured.
Even though the loss is small, the OPPORTUNITY COST is massive.
In those 6 hours, the system could have traded 2-3 other tokens.
```

### Hidden Gaps Exposed

**GAP 5: TIME LIMITS ARE TOO GENEROUS**

Current time limits: SCALP=2h, SWING=6h, RUNNER=12h

For Pump.fun memecoins, if a token hasn't moved in 1-2 hours, it's probably not going to.

**PROPOSED RULE (NEW): PROGRESSIVE TIME PRESSURE**
```
PROGRESSIVE TIME PRESSURE (applies to all modes):

CHECKPOINT 1 — 45 minutes:
  IF peak_roi < +5%
  AND current_roi between -3% and +3% (going nowhere)
  THEN → ALERT: "Stagnant — evaluating at next checkpoint"

CHECKPOINT 2 — 90 minutes (1.5h):
  IF peak_roi < +5%
  AND current_roi < +2% (still going nowhere)
  THEN:
    SCALP → FULL EXIT (reason: "scalp_time_pressure")
    SWING → Sell 50% (reason: "swing_time_pressure_partial")
    RUNNER → No action yet (runners can consolidate)

CHECKPOINT 3 — 3 hours:
  IF peak_roi < +10%
  AND current_roi < +5%
  THEN:
    ALL MODES → FULL EXIT (reason: "time_pressure_max")

These checkpoints OVERRIDE the mode-specific time limits for tokens that never move.
Mode time limits (2h/6h/12h) remain as absolute maximums for tokens that DO move but haven't completed.
```

With this rule, the SWING sideways chop would exit at T+90min with a partial sell, then fully at T+3h if nothing happens. Capital freed 3 hours earlier.

**GAP 6: NO "RANGE REJECTION" SIGNAL**

The system enters on a "potential breakout" thesis but has no way to detect: "breakout never happened, token is stuck in range."

**PROPOSED RULE (NEW):**
```
RANGE REJECTION:
  IF entry was near range low (within 10% of support)
  AND price has NOT exceeded entry_price + 5% at any point
  AND time_since_entry > 45 minutes
  AND price returns to within 2% of entry
  THEN → Apply "stagnation" classification
  AND → Next checkpoint triggers full exit
```

---

## Scenario 5: Instant Rug {#scenario-5}

**Setup:** Token passes all security checks (clean at entry), but the deployer rugs 2 minutes after our entry.

### Initial State

```
Token: SafeMoon2 ($SM2)
Age: 1.2h | MC: $75K | Liq: $8K | Vol5m: $3.5K
Everything looks decent. Security: clean (deployer wallet is new, no history of rugs)
AI says BUY, SWING mode, quality=70, timing=65
```

### Step-by-Step

**T+0: Entry at $0.000150**
- TP1: +20% = $0.000180
- Stop: -18% = $0.000123

**T+30sec: Normal price movement. $0.000152 (+1.3%)**

**T+90sec: Liquidity removed. Price drops to ~$0.000002**
- Price drop: -98.7% in one tick
- Liquidity: $8K → $0

**T+91sec: Rug detection (P10) fires**
- Liquidity drop > 95% → IMMEDIATE FULL EXIT
- Attempt to sell at market

**T+92sec: Sell transaction submitted**
- Slippage: extreme — market is now 99.9% down
- Transaction may fail (no liquidity to sell into)

### Outcome Analysis
```
TOTAL: ~-98% loss (or -100% if transaction fails)

This is NOT a mode system failure.
This is an execution risk failure.
```

### What the Mode System Got Right
- P10 (Rug Detection) fired immediately — correct priority
- No TP/stop/mode logic interfered — correct

### Hidden Gaps Exposed

**GAP 7: POST-RUG EXECUTION**

When liquidity is removed, selling may be impossible. The system needs to handle:

1. **Failed sell transaction** — What happens? Currently: exception logged, position stays "open" in tracking
2. **Partial fill** — Sell order fills for 10% of position at terrible price
3. **State cleanup** — Position needs to be marked as "RUGGED" and removed from monitoring

**PROPOSED RULE (NEW):**
```
RUG EXECUTION PROTOCOL:
  1. Attempt sell with 50% slippage tolerance (extreme but necessary)
  2. If sell fails → attempt again with 90% slippage
  3. If sell fails again → mark position as RUGGED:
     - Set final_roi = -100%
     - Set exit_reason = "RUG_UNSELLABLE"
     - Stop monitoring immediately
     - Send Telegram alert: "⚠️ RUG — position unsellable, 100% loss"
  4. Log: entry price, rug detection time, sell attempt results
```

**IMPORTANT:** This is NOT a tp_mode gap — it's an execution layer gap. But it's critical to document because mode logic assumes "we can always sell."

---

## Scenario 6: SCALP That Becomes a Moon {#scenario-6}

**Setup:** AI correctly identifies limited setup conditions (bearish higher TFs, declining volume) and assigns SCALP. But the token unexpectedly pumps +150%.

### Initial State

```
Token: SurprisePump ($SPRP)
Age: 5.2h | MC: $200K | Liq: $25K | Vol5m: $2.8K
TF Trends: 5m=bullish, 15m=neutral, 1h=bearish, 4h=bearish
Structure: higher_lows on 5m only
Volume: declining on 15m+ (ratio 0.6x on 15m)
Holders: 520, stable
Security: clean
```

### Step-by-Step

**T+0: Mode signals**
```
mode_signals = {
    breakout_detected: false
    near_resistance: true         (resistance 10% above)
    multi_tf_alignment: 2         (5m bullish, 15m neutral)
    multi_tf_bearish_count: 2     (1h, 4h bearish)
    volume_trend: "declining"     (ratio 0.6x < 0.7)
    structure_type: "higher_lows"
}
```

**T+1: AI evaluates**
```
decision: "BUY", quality: 64, timing: 60,
tp_mode: "SCALP",
reasoning: "SCALP: 2 bearish TFs (1h, 4h), near resistance (10%), declining volume.
            Short-term bounce play off 5m higher lows."
```

**T+2: Entry at $0.000340. SCALP TP ladder: +10/+20/+30%. Stop: -12%.**

**T+12min: Price $0.000378 (+11.2%)**
- TP1 fires at +10%
- SCALP uses FIXED exit %: sell 30% of position
- Sold: 30% at +10%
- Remaining: 70%

**T+25min: Price $0.000412 (+21.2%)**
- TP2 fires at +20%
- Sell 57% of remaining 70% = 40% of total
- Sold cumulative: 70%
- Remaining: 30%

**Something unexpected happens: big social account tweets about the token. Volume explodes.**

**T+35min: Price $0.000450 (+32.4%)**
- TP3 fires at +30%
- Sell 67% of remaining 30% = 20% of total
- Sold cumulative: 90%
- Remaining: 10% (moon bag)
- Moon bag trail: -10% from peak

**T+50min: Price $0.000620 (+82.4%)**
- Token is RUNNING. All 3 SCALP TPs already fired.
- Moon bag (10%) is riding with trailing stop
- stop_mode: promoted to MODE_C (ROI > 40% + strong momentum)

**T+1h10min: Price peaks at $0.000850 (+150%)**
- Moon bag still active, trailing at -10% from peak = $0.000765

**T+1h20min: Price drops to $0.000750 (+120.6%)**
- Trail stop fires: $0.000750 < $0.000765
- Moon bag (10%) exits at +120.6%

### Outcome Analysis
```
Total weighted ROI:
  30% sold at +10%   = +3.0%
  40% sold at +20%   = +8.0%
  20% sold at +30%   = +6.0%
  10% sold at +120%  = +12.0%
  ────────────────────────
  TOTAL: +29.0% weighted ROI

If RUNNER had been selected (tp_mode RUNNER TP ladder):
  15% sold at +30%   = +4.5%
  15% sold at +60%   = +9.0%
  15% sold at +100%  = +15.0%
  15% sold at +150%  = +22.5%
  40% sold at ~+120% = +48.0%  (trail stop)
  ────────────────────────
  TOTAL: +99.0% weighted ROI

SCALP captured +29%, RUNNER would have captured +99%.
DIFFERENCE: 70% left on the table.
```

### What Went Wrong (and What Went Right)

**Wrong:** SCALP sold 90% of the position before the real move started. By the time the token mooned, only 10% was left.

**Right:** The AI classification was CORRECT based on available signals. 2 bearish TFs + declining volume = SCALP by the rules. The social catalyst was unpredictable.

**Right:** Even with wrong mode, the result is still +29%. The old system might have sold 20% at +30% and let the rest ride, getting maybe +40-50%. So SCALP isn't terrible here — it's just not optimal.

### Hidden Gaps Exposed

**GAP 8: NO CATALYST DETECTION / MODE REASSESSMENT**

When a SCALP token suddenly gets a volume explosion (4x+ normal) AFTER entry, the system should recognize the conditions have fundamentally changed.

**However:** Per Section 4.9, tp_mode is IMMUTABLE. And for good reason — changing TP thresholds mid-trade causes chaos.

**What ALREADY handles this (no gap):**
- stop_mode promotes to MODE_C → structural exits instead of hard stops
- Moon bag (10%) captures some of the upside
- Momentum modulation doesn't apply to SCALP (fixed exits) — but this is CORRECT for SCALP's design

**VERDICT:** This is an ACCEPTABLE outcome. Capturing +29% on a "wrong" call is still profitable. The alternative (trying to detect catalysts and switch modes) adds complexity and risk of overreaction.

**The cost of simplicity:** We will occasionally leave money on the table when a SCALP moons. This is the CORRECT tradeoff. The reverse (RUNNER on a token that dumps) costs -15% instead of -12%. Asymmetric risk favors being conservative.

---

## Scenario 7: Multi-TP Partial Fill Chaos {#scenario-7}

**Setup:** TP fires, but the sell transaction fails or partially fills due to slippage/latency.

### Step-by-Step

**T+0: SWING entry at $0.000500. TP1 at +20% = $0.000600.**

**T+15min: Price hits $0.000605 (+21%)**
- TP1 triggered: sell 25% of position
- Sell transaction submitted to Raydium/Jupiter

**T+15min+3sec: Transaction pending**
- Price is now $0.000610 (+22%)
- Transaction takes 3-5 seconds on Solana

**T+15min+5sec: Transaction FAILS**
- Reason: price moved above slippage tolerance
- OR: network congestion, block not included
- Sell order NOT executed

**T+15min+6sec: System detects failed transaction**
- What happens now?

### Current System Behavior (Existing)
The current system retries failed transactions. But the spec doesn't define:
1. How many retries?
2. What if price drops below TP level during retries?
3. What if multiple TPs would have fired during retry window?

### Hidden Gaps Exposed

**GAP 9: TP EXECUTION FAILURE PROTOCOL**

**PROPOSED RULES (NEW):**
```
TP EXECUTION FAILURE:

RETRY POLICY:
  - Max 2 retries per TP level
  - Retry interval: 5 seconds
  - Slippage tolerance: increase by 2% per retry (start at 5%, then 7%, then 9%)

IF ALL RETRIES FAIL:
  - Mark TP as "ATTEMPTED" (not "FIRED")
  - Continue monitoring — TP will re-trigger on next tick if price is still above threshold
  - Log: "TP1_EXECUTION_FAILED: 3 attempts, final slippage [X]%"

PRICE MOVEMENT DURING RETRY:
  - IF price drops below TP level during retry → CANCEL retry, TP is NO LONGER valid for this tick
  - TP will re-trigger next time price crosses the level
  - IF price RISES above NEXT TP level during retry → Execute current TP first, then evaluate next TP on next tick

PARTIAL FILL:
  - IF sell fills for 60%+ of intended amount → treat as COMPLETE (small remainder negligible)
  - IF sell fills for 20-60% → recalculate: sell the remaining needed on next tick
  - IF sell fills for <20% → treat as FAILED, full retry
  - Track: state.tp_partial_filled_pct for accounting

LATENCY TOLERANCE:
  - If TP was triggered at price P but execution happens at price P':
    - If P' > P (favorable slippage): execute at P' — better for us
    - If P' < P AND P' > entry_price (unfavorable but still profitable): execute at P'
    - If P' < entry_price: CANCEL — don't sell at a loss when TP was supposed to be profit
```

---

## 8. Mode Signals Necessity Audit {#signal-audit}

Expert concern: "Are all 6 signals necessary? Fewer = more robust."

### Signal-by-Signal Justification

| # | Signal | Used In Rules | Would Removal Break Anything? | Verdict |
|---|--------|--------------|-------------------------------|---------|
| 1 | `breakout_detected` | RUNNER Step 1 (required), SCALP Step 2 (exclusion), Breakout failure detection (new) | YES — RUNNER can't be identified without it | **KEEP** |
| 2 | `near_resistance` | SCALP Step 2 (trigger condition) | YES — removes key SCALP trigger | **KEEP** |
| 3 | `multi_tf_alignment` | RUNNER Step 1 (≥3 required) | YES — RUNNER needs multi-TF confirmation | **KEEP** |
| 4 | `multi_tf_bearish_count` | SCALP Step 2 (≥2 trigger), RUNNER Step 1 (=0 required), Trade filter (≥2 + declining + quality<65) | YES — used in all three mode rules | **KEEP** |
| 5 | `volume_trend` | RUNNER Step 1 ("expanding" required), SCALP Step 2 ("declining" + bad structure), Trade filter (declining combo), Stagnation exit (new) | YES — volume is critical context | **KEEP** |
| 6 | `structure_type` | SCALP Step 2 (bad structure + declining vol), Trade filter (no_structure + not expanding) | MAYBE — overlaps with raw `higher_lows`/`lower_highs` booleans already in data | **KEEP BUT MONITOR** |

### Verdict

All 6 signals are justified. Each appears in at least 2 rules. `structure_type` is the weakest (could be derived by AI from raw data), but pre-computing it ensures consistency.

**Recommendation:** Keep all 6 for Phase 1. After 50 trades, audit which signals the AI actually references in its reasoning. If `structure_type` is never mentioned, consider removing it.

### What We're NOT Adding (Confirmed)

| Rejected Signal | Why Not |
|----------------|---------|
| `near_support` | Already in `technical.support_distance_pct`. AI can read <5% easily. |
| `is_young_token` | Already in `market.age_hours`. Boolean adds nothing. |
| `price_range_pct` | Secondary signal. Not in any decision rule. |
| `distance_from_session_high_pct` | Derivable from candle data. Not critical. |

---

## 9. Execution Risk Rules {#execution-risks}

Expert's gap: "What about slippage, failed transactions, partial fills, latency delays?"

### 9.1 Slippage Model

Pump.fun tokens have thin liquidity. Slippage is a real cost.

| Market Cap | Typical Slippage (sell 10% of liq) | Impact on TP Accuracy |
|-----------|-----------------------------------|----------------------|
| $50-100K | 3-8% | TP1 at +10% might execute at +4-7% |
| $100-250K | 1-4% | TP1 at +10% executes at +7-9% |
| $250K+ | 0.5-2% | Negligible |

**PROPOSED RULE: SLIPPAGE-ADJUSTED TP TRIGGERS**
```
Do NOT adjust TP thresholds for slippage.

Reason: TP levels should remain clean and predictable.
Instead, account for slippage in EXPECTED OUTCOME calculations only.

When calculating actual trade results:
  actual_roi = sell_price / entry_price - 1  (not the TP threshold)

This means actual_roi may be 1-5% less than the TP level, which is expected.
```

### 9.2 Transaction Failure Handling

(See Scenario 7, Gap 9 for detailed protocol)

Summary of rules:
- Max 2 retries per TP, 5-second intervals
- Increasing slippage tolerance: 5% → 7% → 9%
- Failed TP → re-trigger on next monitoring tick
- Partial fills handled with thresholds (60%+ = complete, 20-60% = supplement, <20% = retry)

### 9.3 Latency Considerations

Solana block time: ~400ms. Transaction confirmation: 1-5 seconds.
Monitoring tick interval: 30-60 seconds (current system).

**Worst case:** Price changes 2-5% between TP trigger and execution.

**RULE:** Accept execution within ±3% of TP trigger price. Beyond that:
- If better (favorable slippage): execute normally
- If worse but still profitable: execute with log warning
- If execution would be at a loss: CANCEL

### 9.4 Position Sizing Interaction

Current position sizes: FULL, HALF, QUARTER.
These are applied at ENTRY, not at TP.

**RULE:** Position size does NOT affect TP execution logic. TP percentages are always "% of remaining position," regardless of initial size.

### 9.5 Concurrent TP Danger

**Scenario:** Price jumps from +18% to +45% in one monitoring tick (30-60sec gap).
Both TP1 (+20%) and TP2 (+40%) should fire.

**RULE:**
```
On each monitoring tick:
  1. Calculate current ROI
  2. Check ALL TP levels from lowest to highest
  3. Fire the HIGHEST TP level that price has crossed
  4. DO NOT fire multiple TPs on same tick
  5. Lower TPs that were "skipped" are marked as "PASSED_THROUGH"
  6. On next tick: if price is still above a lower TP, fire IT then
  
Reason: Trying to execute 2 sells in 1 tick is unreliable.
Fire the highest, then catch up on subsequent ticks.
```

---

## 10. Gap Summary & Proposed Fixes {#gap-summary}

### All Gaps Found

| # | Gap | Scenario | Severity | Proposed Fix | Spec Section to Update |
|---|-----|----------|----------|-------------|----------------------|
| 1 | Breakout failure detection | S2 | HIGH | Exit if price drops below entry resistance within 20 min | 4.5 Risk Management |
| 2 | Marginal RUNNER buffer | S2 | MEDIUM | Flag quality 75-79 / timing 65-69 as marginal, apply SWING stop | 4.8 Guardrails |
| 3 | Stagnation / inactivity exit | S3, S4 | **CRITICAL** | Exit if never >+3% and currently <-3% after 30 min | 4.2 Mode Definitions (all modes) |
| 4 | Low-volume support break | S3 | MEDIUM | Allow support break exit when volume is <0.5x AND time below >15 min | 4.10 Priority System (P5) |
| 5 | Progressive time pressure | S4 | HIGH | Checkpoints at 45min/90min/3h with escalating exits | 4.2 Mode Definitions (time logic) |
| 6 | Range rejection signal | S4 | LOW | Detect "never exceeded entry+5%" + "returned to entry" as stagnation | 4.2 or 4.11 |
| 7 | Post-rug execution protocol | S5 | MEDIUM | Retry with extreme slippage, mark RUGGED if unsellable | 5.2 Data Failure Modes |
| 8 | No catalyst reassessment | S6 | LOW | **ACCEPT as-is** — moon bag captures some upside, MODE_C handles stops | No change needed |
| 9 | TP execution failure protocol | S7 | HIGH | Max 2 retries, increasing slippage, partial fill handling | New: Execution layer section |
| 10 | Concurrent TP handling | S7 | MEDIUM | Fire highest eligible TP per tick, catch up on subsequent ticks | 4.3 Execution Engine |
| 11 | Trade filter boundary ambiguity | S4 | LOW | Clarify: ranges are [inclusive, exclusive) at top | 4.11 clarification |

### Priority Order for Implementation

```
MUST HAVE (blocks correctness):
  Gap 3: Stagnation exit — without this, capital gets stuck for hours
  Gap 5: Progressive time pressure — reinforces Gap 3
  Gap 9: TP execution failure — without this, TPs can silently fail

SHOULD HAVE (improves quality):
  Gap 1: Breakout failure detection — saves 12% per fake breakout
  Gap 4: Low-volume support break — catches slow bleeds
  Gap 7: Post-rug execution — handles unsellable positions

NICE TO HAVE (polish):
  Gap 2: Marginal RUNNER buffer — small improvement
  Gap 10: Concurrent TP handling — rare scenario
  Gap 6: Range rejection — covered by Gap 3/5
  Gap 11: Filter boundary — documentation fix
```

### Expert's 5 Gaps: Resolution Status

| Expert Gap | Resolution |
|-----------|------------|
| 1. tp_mode immutability risk | **VALIDATED** — Scenarios 2 and 6 show stop_mode compensates well. Breakout failure detection (Gap 1) adds early exit for misclassified RUNNERs. Immutability is the RIGHT call. |
| 2. Time-based failure rules | **ADDRESSED** — Gap 3 (stagnation exit) + Gap 5 (progressive time pressure) add hard time rules. These are the MOST IMPACTFUL new rules. |
| 3. Sideways tokens | **ADDRESSED** — Scenario 4 dedicated to this. Gap 3 + Gap 5 + Gap 6 handle sideways chop. Capital freed 3+ hours earlier. |
| 4. Mode signals overfitting | **VALIDATED** — Section 8 audits all 6 signals. Each appears in ≥2 rules. `structure_type` flagged for post-launch monitoring. All 6 justified. |
| 5. Execution risks | **ADDRESSED** — Section 9 covers slippage model, transaction failures, partial fills, latency, concurrent TPs. Gap 7 (rug execution) + Gap 9 (TP failure) are new protocols. |

---

## FINAL ASSESSMENT

### What Would Break This System?

1. **Systematic AI misclassification** — If AI assigns RUNNER to 50% of tokens (should be <20%). Mitigation: mode distribution cap in Section 4.8.1.
2. **All tokens are SCALPs** — If the market shifts to "only quick pumps and dumps." Mitigation: SCALP is the safest mode, this would be fine.
3. **Execution layer failures** — If Solana network is congested and sells fail consistently. Mitigation: Gap 9 retry protocol + slippage tolerance escalation.
4. **Data quality degradation** — If DexScreener/Helius APIs return stale data. Mitigation: existing confidence penalties + trade filter (all-null data → SKIP).

### What Could Fail Silently?

1. **Stagnation with no exit** — ADDRESSED by Gap 3 (stagnation exit)
2. **TP fires but sell fails** — ADDRESSED by Gap 9 (TP execution protocol)
3. **Support breaks on low volume** — ADDRESSED by Gap 4 (low-volume support break)
4. **Mode distribution drift** — ADDRESSED by mode distribution cap (Section 4.8.1)

### Are We Overcomplicating?

**Honest assessment:** The base system (3 modes, TP ladders, stops) is SIMPLE. The complexity is in EDGE CASES (11 gaps, execution rules, time pressure). This complexity is NECESSARY for real trading but can be PHASED:

**Phase 1 (MVP):** 3 modes + TP ladders + stops + stagnation exit + time pressure + basic TP retry
**Phase 2 (Polish):** Breakout failure detection + marginal RUNNER buffer + low-volume support break + rug protocol
**Phase 3 (Optimize):** Mode signal monitoring + catalyst detection + advanced execution

This phasing keeps the initial build manageable while ensuring the most critical gaps are covered.

---

*End of scenario test document. All 7 scenarios simulated. 11 gaps identified. 5 expert concerns addressed. Ready for final expert review before implementation.*
