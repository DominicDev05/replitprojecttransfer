# TP MODE SYSTEM — FULL SPECIFICATION DOCUMENT

**Version:** 1.0  
**Date:** April 13, 2026  
**Status:** SPECIFICATION — NOT YET APPROVED FOR IMPLEMENTATION  
**Authors:** Development Team  
**Audience:** Expert Advisor for critical review  

---

## TABLE OF CONTENTS

1. [Problem Statement](#1-problem-statement)
2. [Current System — Exact State](#2-current-system)
3. [Proposed System — Full Specification](#3-proposed-system)
   - 3.1 [AI Output Schema (Strict)](#31-ai-output-schema)
   - 3.2 [Mode Definitions (Full Spec)](#32-mode-definitions)
   - 3.3 [Execution Engine Logic](#33-execution-engine)
   - 3.4 [State Machine / Lifecycle](#34-state-machine)
   - 3.5 [Risk Management](#35-risk-management)
   - 3.6 [Event System](#36-event-system)
   - 3.7 [Conflict Resolution (Priority Hierarchy)](#37-conflict-resolution)
4. [Failure Handling](#4-failure-handling)
5. [Data & Feedback System](#5-data-feedback)
6. [Self-Criticism — What Could Go Wrong](#6-self-criticism)
7. [Open Questions for Expert](#7-open-questions)

---

## 1. PROBLEM STATEMENT

### What Happens Now (The Failure Pattern)

The bot discovers a token, the AI says "BUY," monitoring starts, and the exit system runs a fixed TP ladder.

**The TP ladder (MODE_B, what 80%+ of tokens get):**
- TP1: +30% ROI → sell ~20% (dynamic)
- TP2: +55% ROI → sell ~15%
- TP3: +85% ROI → sell ~15%
- TP4: +130% ROI → sell ~15%
- TP5: +180% ROI → sell 100%
- Stop: -15% cooldown, -22% hard floor

**What actually happens with Pump.fun tokens:**
- 70-80% of tokens pump 10-25% and reverse. They NEVER reach TP1 at +30%.
- The bot holds through the reversal because no TP triggers.
- The token hits the stop-loss at -15% to -22%.
- Result: We had a winning position that became a loss.

**Evidence (12 trades):**

| Token | Peak ROI | Final ROI | TP1 at +30% Hit? | What should have happened |
|-------|----------|-----------|-------------------|--------------------------|
| Tortellini | +109% | +78% | YES (4/5 TPs) | Correct — runner, TP ladder worked |
| Kai Ken | +20% | +10.6% | NO | Should have sold 70%+ at +20% |
| HOPPY | +5% | -3.4% | NO | Should have had tighter stop |
| CLOD | 0% | -36.7% | NO | Should have stopped at -12% |
| MMIWG2S | +21% | -5.2% | NO | Should have sold 70%+ at +20% |
| Happy Horse | 0% | -31.9% | NO | Should have been blocked (cluster) |
| Low-Key | +31% | -23.7% | BARELY (+31% ≈ +30%) | Should have taken TP earlier |
| IRyS | +5% | -24.5% | NO | Should have had tighter stop |
| GEM ALARM | 0% | -40.5% | NO | Should have stopped at -5% (below support) |
| ADAMITY | +20% | -11% | NO | Should have sold 70%+ at +20% near resistance |
| EDWARD | +14% | -14.1% | NO | Should have had tighter stop |
| Baby Bull | +5% | -15.9% | NO | Valid loss, but -12% stop saves 4% |

**Win rate: 2/12 (17%).** 10 of 12 tokens never reached the first meaningful TP.

### Root Cause

The bot has no trade plan at entry. It treats a quick bounce off support the same as a genuine breakout. Professional traders define the trade type BEFORE entering:
- "This is a bounce play — I'm in for 15%, stop at -8%"
- "This is a trend trade — I'm in for 50%, stop at -15%"
- "This is a breakout — I'm letting it run, stop at breakeven after first target"

Our bot just says "BUY" and applies a one-size-fits-all TP ladder that's optimized for 100%+ runners. Since runners are rare (~15-20% of signals), the system bleeds money on the other 80%.

---

## 2. CURRENT SYSTEM — EXACT STATE {#2-current-system}

### 2.1 AI Output Schema (Current)

```json
{
    "token_quality": {
        "score": 0-100,          // REQUIRED
        "grade": "A|B|C|D",      // REQUIRED
        "strengths": ["..."],    // REQUIRED
        "weaknesses": ["..."]    // REQUIRED
    },
    "entry_timing": {
        "score": 0-100,          // REQUIRED
        "grade": "A|B|C|D",      // REQUIRED
        "structure": "string",   // REQUIRED
        "momentum": "string",    // REQUIRED
        "risk_reward": "favorable|neutral|unfavorable",  // REQUIRED
        "rr_detail": "string"    // OPTIONAL (but requested)
    },
    "decision": "BUY|WAIT|SKIP",   // REQUIRED — hard fail if missing
    "tp_mode": "SCALP|SWING|RUNNER|null",  // OPTIONAL — defaults to SWING
    "confidence": 0-100,            // OPTIONAL — calculated from scores if missing
    "position_size": "FULL|HALF|QUARTER|null",  // OPTIONAL — defaults to QUARTER
    "reasoning": "string",          // OPTIONAL — defaults to "No reasoning provided"
    "watch_details": null | {...}   // REQUIRED for WAIT, null for BUY/SKIP
}
```

### 2.2 AI Validation Layer (Current)

When the AI returns a response, the following validation occurs:

| Check | Condition | Action |
|-------|-----------|--------|
| JSON parse fail | Cannot parse response | Return None, retry once |
| Missing `decision` | Field absent | Return None (hard fail) |
| Invalid decision value | Not BUY/WAIT/SKIP | Return None (hard fail) |
| Missing `confidence` | Field absent | Calculate as avg(quality_score, timing_score) |
| Missing `reasoning` | Field absent | Default to "No reasoning provided" |
| Missing `tp_mode` | Field absent | Default to "SWING" |
| Invalid `tp_mode` | Not SCALP/SWING/RUNNER | Default to "SWING" |
| Missing `position_size` | Field absent for BUY | Default to "QUARTER" |
| Score anchoring (72/65/70) | Any score exactly matches old example | Apply ±3 random jitter |
| BUY + quality < 60 | AI says BUY but quality too low | Override to SKIP |
| BUY + timing < 60 | AI says BUY but timing too low | Override to SKIP |
| BUY + confidence < 60 | AI says BUY but confidence too low | Override to SKIP |
| RUNNER + quality < 75 | AI assigns RUNNER to weak token | Downgrade to SWING |
| RUNNER + timing < 65 | AI assigns RUNNER with bad timing | Downgrade to SWING |
| WAIT without triggers | AI says WAIT but no triggers | Hard fail (return None) |
| WAIT without invalidation_price | AI says WAIT but no exit condition | Hard fail (return None) |

### 2.3 Post-AI Gates in start_bot.py (Current)

After the AI returns BUY and passes validation, these gates still apply:

| Gate | Condition | Action |
|------|-----------|--------|
| Quality floor | quality_score < 55 | Demote to SKIP |
| Confidence floor | ai_confidence < 50% | Demote to SKIP |
| Stale price check | Price moved >15% since AI analysis | Block BUY |
| Deduplication | Same token signaled recently | Block BUY |

### 2.4 Position Sizing (Current)

| AI Scores | Position Size | Confidence Tier |
|-----------|--------------|-----------------|
| Quality ≥ 75 AND Timing ≥ 75 | FULL (1.0x) | HIGH |
| Quality ≥ 55 AND Timing ≥ 55 | HALF (0.5x) | MEDIUM |
| Otherwise | QUARTER (0.25x) | LOW |

### 2.5 Exit System Layers (Current Priority Order)

```
1. Rug Detection           → FULL EXIT (liquidity drop 95%+, zero liquidity)
2. Hard Pain Cap            → FULL EXIT (loss > 35% with no recovery)
3. Stop Mode Classification → Assigns MODE_A / MODE_B / MODE_C
4. Retest Immunity          → If in retest → BLOCK all exits and TPs
5. Regime Guard             → Can block exits during global expansion
6. Hybrid Stop-Loss         → MODE_A: -15% hard, MODE_B: -15% cooldown → -22% hard, MODE_C: structural only
7. Layer 0: ROI Autopilot   → TP ladder (mode-specific thresholds)
8. Layer 1: Anticipatory    → Sell into strength at ROI ≥80% with weakness signals
9. Momentum Decay Exit      → Volume -30% AND price stall after pump (≥10% peak)
10. Layer 2: Contextual     → Structure weakening (descending resistance, failed higher highs) at ROI ≥20%
11. Layer 3: Defensive      → Support break (price >5% below identified support)
12. Hold Authority          → Final check: should token be held despite signals?
```

### 2.6 Stop Mode Classification (Current — Reactive)

Determined AFTER entry based on what happens to the token:

**MODE_C (Runner) — triggered by:**
- ROI ≥ 40% (forced) OR
- Cumulative TP ≥ 25% taken (TP1 hit)

**MODE_A (Hard Stop) — triggered by:**
- ANY critical signal: continuation failed, distribution >60%, cluster risk DANGER/CRITICAL, base broken without reclaim
- OR 2+ weakness signals: cluster risk HIGH, volume ratio <0.5, RSI <30 falling, 2+ consecutive lower highs

**MODE_B (Soft Stop) — default:**
- No critical signals, <2 weakness signals

### 2.7 What's Working vs What's Not

**Working:**
- Exit timing (sells at right structural moments)
- Security gate (blocks most rugs)
- Anti-anchoring (scores now varied)
- Momentum decay exit (catches post-pump stalls)

**Not working:**
- TP ladder too high for 80% of tokens (TP1 at +30% misses 10-25% moves)
- Same stop-loss for all trade types (-15% to -22% regardless of setup quality)
- No trade plan at entry (bot doesn't know if this is a bounce, trend, or breakout)
- AI provides no setup classification the exit system can act on

---

## 3. PROPOSED SYSTEM — FULL SPECIFICATION {#3-proposed-system}

### 3.1 AI Output Schema (Strict) {#31-ai-output-schema}

#### 3.1.1 New Field: `tp_mode`

Added to the existing schema (no other fields change):

```json
{
    "tp_mode": {
        "type": ["string", "null"],
        "enum": ["SCALP", "SWING", "RUNNER", null],
        "description": "Required for BUY decisions. Optional for WAIT/SKIP."
    }
}
```

#### 3.1.2 Validation Rules for `tp_mode`

| Scenario | AI Returns | Bot Action | Result |
|----------|-----------|------------|--------|
| BUY + valid mode | `"tp_mode": "SCALP"` | Accept as-is | Mode = SCALP |
| BUY + null/missing | `"tp_mode": null` | Default to SWING | Mode = SWING |
| BUY + invalid string | `"tp_mode": "BOUNCE"` | Default to SWING | Mode = SWING |
| BUY + RUNNER but quality < 75 | `"tp_mode": "RUNNER"` | Downgrade | Mode = SWING |
| BUY + RUNNER but timing < 65 | `"tp_mode": "RUNNER"` | Downgrade | Mode = SWING |
| WAIT + any mode | `"tp_mode": "SCALP"` | Store for later | Used if WAIT converts to BUY |
| SKIP + any mode | `"tp_mode": "SCALP"` | Ignore | Not used |

**Key principle:** `tp_mode` NEVER causes a rejection or failure. If invalid or missing, it silently defaults to SWING. This field can only CONSTRAIN (via RUNNER guardrail), never BLOCK.

#### 3.1.3 AI → Bot → Exit System Mapping

This is the exact data flow — no ambiguity:

```
AI returns JSON
    ↓
ai_decision_agent.py: _parse_and_validate()
    - Extract tp_mode string
    - Validate against enum [SCALP, SWING, RUNNER]
    - Invalid/missing → default "SWING"
    - RUNNER + (quality < 75 OR timing < 65) → downgrade to "SWING"
    - Store in result dict: result['tp_mode'] = validated_mode
    ↓
start_bot.py: after BUY decision passes all gates
    - token_data['ai_tp_mode'] = ai_result.get('tp_mode', 'SWING')
    - Pass to start_monitoring_token(ai_tp_mode=token_data['ai_tp_mode'])
    ↓
token_monitoring_manager.py: start_monitoring_token()
    - state.ai_tp_mode = ai_tp_mode  (stored in TrackingState)
    - This value is IMMUTABLE for the entire monitoring session
    ↓
layered_exit_system.py: evaluate()
    - Read tp_mode from tracking_state.ai_tp_mode
    - Select appropriate TP ladder based on mode
    - Select appropriate stop thresholds based on mode
    - Mode is read-only — never modified during monitoring
```

#### 3.1.4 Full Schema With All Fields (For Reference)

```json
{
    "type": "object",
    "properties": {
        "token_quality": {
            "type": "object",
            "properties": {
                "score": {"type": "integer", "minimum": 0, "maximum": 100},
                "grade": {"type": "string", "enum": ["A", "B", "C", "D"]},
                "strengths": {"type": "array", "items": {"type": "string"}},
                "weaknesses": {"type": "array", "items": {"type": "string"}}
            },
            "required": ["score", "grade", "strengths", "weaknesses"]
        },
        "entry_timing": {
            "type": "object",
            "properties": {
                "score": {"type": "integer", "minimum": 0, "maximum": 100},
                "grade": {"type": "string", "enum": ["A", "B", "C", "D"]},
                "structure": {"type": "string"},
                "momentum": {"type": "string"},
                "risk_reward": {"type": "string", "enum": ["favorable", "neutral", "unfavorable"]},
                "rr_detail": {"type": "string"}
            },
            "required": ["score", "grade", "structure", "momentum", "risk_reward"]
        },
        "decision": {"type": "string", "enum": ["BUY", "WAIT", "SKIP"]},
        "tp_mode": {"type": ["string", "null"], "enum": ["SCALP", "SWING", "RUNNER", null]},
        "confidence": {"type": "integer", "minimum": 0, "maximum": 100},
        "position_size": {"type": ["string", "null"], "enum": ["FULL", "HALF", "QUARTER", null]},
        "reasoning": {"type": "string"},
        "watch_details": {"type": ["object", "null"]}
    },
    "required": ["token_quality", "entry_timing", "decision", "confidence", "reasoning"]
}
```

---

### 3.2 Mode Definitions (Full Spec) {#32-mode-definitions}

#### 3.2.1 SCALP MODE

**Definition:** A short-duration trade targeting 10-30% ROI where the token is expected to make a limited move and reverse.

**AI Selection Criteria (quantified):**
- Higher timeframes (1h, 4h) are bearish OR neutral with downward bias
- Token is within 15% of a resistance level (ceiling visible)
- Volume is declining or flat on 15m+ timeframes
- Social engagement score < 50
- Setup type: bounce off support, range reclaim, mean reversion

**Entry Conditions:**
- Standard AI BUY gates apply (quality ≥ 55, confidence ≥ 50)
- No additional restrictions for SCALP — any passing BUY can be SCALP

**TP Ladder:**

| Level | ROI Trigger | Action | Sell % of REMAINING position | Cumulative Sold |
|-------|------------|--------|------------------------------|-----------------|
| TP1 | +10% | TP_DYNAMIC | 30% of remaining (= 30% of total) | 30% |
| TP2 | +20% | TP_DYNAMIC | 57% of remaining (= 40% of total) | 70% |
| TP3 | +30% | TP_DYNAMIC | 67% of remaining (= 20% of total) | 90% |
| Moon bag | Trail -10% from peak | FULL_EXIT | 100% of remaining (= 10% of total) | 100% |

**Exit percentage modulation:**
- SCALP uses FIXED exit percentages at each TP level. No momentum modulation.
- Rationale: The entire point of SCALP is "take profit fast." If momentum is strong on a SCALP, that's good — sell the planned amount. Don't reduce.
- CHALLENGE TO THIS DECISION: Is this correct? Or should strong momentum cause the bot to sell less, effectively "upgrading" the SCALP behavior? See Question Q2 in Section 7.

**Stop Logic:**
- Hard stop at -12%. No cooldown, no behavior-based exit. Price hits -12% ROI → FULL EXIT immediately.
- Rationale: SCALP is a short, defined play. If it's down -12%, the thesis is broken. Waiting for -22% (current MODE_B) is a 10% additional loss for no reason.
- IMPORTANT: This -12% stop OVERRIDES the current stop mode classification. Even if the hybrid stop system would give MODE_B (cooldown at -15%), SCALP forces -12% hard stop.

**Time Logic:**
- Maximum monitoring duration: 2 hours.
- If no TP has triggered after 2 hours: evaluate current ROI.
  - If ROI > 0%: sell 100% at market (profitable but stalling).
  - If ROI between 0% and -5%: sell 100% (dead money, move on).
  - If ROI < -5%: stop-loss logic handles it.
- Rationale: SCALP is a quick play. If nothing happens in 2 hours, the thesis is dead.
- CHALLENGE: Is 2 hours correct? Pump.fun tokens can consolidate for 3-4 hours before moving. See Question Q3 in Section 7.

**Edge Cases:**

| Scenario | What Happens |
|----------|-------------|
| Token pumps +50% (SCALP was wrong) | TP1 at +10% sells 30%, TP2 at +20% sells 40%, TP3 at +30% sells 20%. Moon bag (10%) rides to +50% with -10% trail from peak. Total captured: ~+23% weighted avg. Not great vs SWING, but still profitable. |
| Token drops immediately after entry | -12% hard stop. Maximum loss: -12%. |
| Token stalls at +8% for 1 hour | Time-based exit at 2h if no TP hit. But +8% is below TP1 (+10%), so it would exit at +8% on the time rule. |
| Token hits +10%, sells 30%, then reverses | Remaining 70% hits -12% stop. Net result: 30% × +10% = +3%, 70% × -12% = -8.4%. Total: -5.4%. Better than current -15% to -22% full loss. |
| Support breaks 2% below entry | -12% stop catches it. If chart-based stops are added later (Phase 2), would exit at -2% instead. |

#### 3.2.2 SWING MODE

**Definition:** A medium-duration trade targeting 20-60% ROI where the token has healthy trend structure with room to move.

**AI Selection Criteria (quantified):**
- At least 5m AND 15m timeframes show bullish or neutral structure
- Volume is moderate and steady (not collapsing, not spiking vertically)
- Token has a higher-low structure visible on 5m or 15m chart
- Support/resistance range offers 30-60% upside
- Social engagement score 30-70 (moderate activity)

**Entry Conditions:**
- Standard AI BUY gates apply
- Default mode — any BUY where AI doesn't specify or specifies invalid mode gets SWING

**TP Ladder:**

| Level | ROI Trigger | Action | Sell % of REMAINING | Cumulative Sold |
|-------|------------|--------|---------------------|-----------------|
| TP1 | +20% | TP_DYNAMIC | 25% of remaining (= 25% of total) | 25% |
| TP2 | +40% | TP_DYNAMIC | 33% of remaining (= 25% of total) | 50% |
| TP3 | +60% | TP_DYNAMIC | 40% of remaining (= 20% of total) | 70% |
| TP4 | +80% | TP_DYNAMIC | 50% of remaining (= 15% of total) | 85% |
| Moon bag | Trail -12% from peak | FULL_EXIT | 100% of remaining (= 15% of total) | 100% |

**Exit percentage modulation:**
- SWING uses momentum-modulated exit percentages. If momentum score ≥ 75 (strong), reduce exit % by 30% (sell less, let it run). If momentum score < 35 (weak), increase exit % by 25% (sell more, protect profits).
- Example: TP1 base is 25%. Strong momentum → sell 17%. Weak momentum → sell 31%.
- Rationale: SWING tokens might turn into runners. Momentum modulation lets us adapt without requiring a mode change.

**Stop Logic:**
- MODE_B behavior: soft stop at -15% (enter 15-min cooldown), hard floor at -22%.
- OVERRIDE: If `tp_mode = SWING`, change the hard floor from -22% to -18%.
- Rationale: -18% gives enough room for memecoin volatility but is tighter than the current -22%.
- After TP1 taken: tighten max drawdown from peak to -15% (instead of -25%). This means if the token hit +20% (TP1), we will not let it go below +5%.

**Time Logic:**
- Maximum monitoring duration: 6 hours (standard — same as current system).
- No special time-based exits for SWING. The existing TP/stop/momentum decay system handles all exits.

**Edge Cases:**

| Scenario | What Happens |
|----------|-------------|
| Token pumps +100% (SWING was conservative) | TP1-4 capture most of the move. Moon bag (15%) rides to +100% with -12% trail. After TP4 at +80%, remaining 15% exits when price drops 12% from peak. Total captured: ~+50% weighted avg. |
| Token drops to -18% immediately | Hard floor exit at -18%. Maximum loss: -18%. |
| Token pumps +25%, takes TP1, then stalls | Momentum decay exit fires (volume -30%, price stall). Sells 50% of remaining 75% = 37.5%. Net: 25% sold at +20% + 37.5% sold at ~+15% (where stall detected) = still profitable. |
| MODE_C promotion happens | If token hits +40% ROI (or TP1 taken + strong momentum), stop_mode promotes to MODE_C. TP mode (SWING) is still used for TP thresholds, but stop-loss switches to structural (MODE_C behavior). See conflict resolution in Section 3.7. |

#### 3.2.3 RUNNER MODE

**Definition:** A high-conviction breakout trade targeting 60-200%+ ROI where multi-timeframe alignment and volume expansion suggest a major move.

**AI Selection Criteria (quantified):**
- 3+ timeframes bullish or neutral (no bearish higher TFs)
- Volume is expanding (current volume > 1.5x average on 15m or 1h)
- Holder growth is positive (more buyers than sellers in recent window)
- Social engagement score > 60
- Price structure shows breakout above prior resistance with volume confirmation

**Entry Conditions:**
- Standard AI BUY gates apply PLUS:
  - quality_score ≥ 75 (enforced by backend — AI can suggest RUNNER but backend demotes if score too low)
  - timing_score ≥ 65 (enforced by backend)
- If AI suggests RUNNER but scores don't meet thresholds → downgrade to SWING silently
- Expected frequency: < 20% of BUY signals. If > 20% in a 24h period, flag in hourly report.

**TP Ladder:**

| Level | ROI Trigger | Action | Sell % of REMAINING | Cumulative Sold |
|-------|------------|--------|---------------------|-----------------|
| TP1 | +30% | TP_DYNAMIC | 15% of remaining (= 15% of total) | 15% |
| TP2 | +60% | TP_DYNAMIC | 18% of remaining (= 15% of total) | 30% |
| TP3 | +100% | TP_DYNAMIC | 21% of remaining (= 15% of total) | 45% |
| TP4 | +150% | TP_DYNAMIC | 27% of remaining (= 15% of total) | 60% |
| TP5 | +200% | TP_DYNAMIC | 38% of remaining (= 15% of total) | 75% |
| Moon bag | Trail -10% from peak | FULL_EXIT | 100% of remaining (= 25% of total) | 100% |

**Exit percentage modulation:**
- RUNNER uses aggressive momentum modulation. If momentum score ≥ 75, exit % drops by 50% (sell HALF the planned amount). If momentum score < 35, use full base amount.
- Example: TP1 base is 15%. Strong momentum → sell 8%. This lets the position ride longer.
- Rationale: RUNNER is about capturing 100%+ moves. Over-selling on the way up defeats the purpose.

**Stop Logic (3 phases):**

| Phase | Condition | Stop Level |
|-------|-----------|-----------|
| Phase 1: Pre-TP1 | No TP taken yet | -15% hard stop |
| Phase 2: Post-TP1 | TP1 taken (sold 15%) | Breakeven (0% ROI) — never lose money after first profit |
| Phase 3: Post-TP2 | TP2 taken (sold 30%) | Trail -10% from peak ROI |

**Implementation detail for breakeven stop:** After TP1 fires, set `state.runner_breakeven_active = True`. In the hybrid stop check, if `tp_mode == RUNNER` AND `runner_breakeven_active == True` AND `current_roi <= 0%`, trigger FULL_EXIT with reason "RUNNER breakeven stop."

**Time Logic:**
- Maximum monitoring duration: 12 hours (extended — runners need time).
- No time-based exit for RUNNER unless all TPs are exhausted.
- If all 5 TPs have fired AND the moon bag trail hasn't triggered after 12 hours, exit remaining at market.

**Edge Cases:**

| Scenario | What Happens |
|----------|-------------|
| Token is actually a SCALP (AI misclassified) | -15% hard stop pre-TP1. Loss: -15%. This is 3% worse than SCALP's -12% stop. Acceptable risk for the upside of correctly identifying runners. |
| Token pumps +35%, takes TP1, then drops to 0% | TP1 sells 15% at +30%. Breakeven stop activates. Remaining 85% exits at 0%. Net: 15% × +30% = +4.5% profit. Still positive. |
| Token pumps +300% | TP1-5 fire progressively. Moon bag (25%) catches the parabolic move. Total captured: ~+110% weighted avg. This is the jackpot scenario. |
| MODE_C promotion | RUNNER tokens will naturally get promoted to MODE_C after TP1. MODE_C structural exits (higher-low breaks, volume collapse) become the stop mechanism. RUNNER TP thresholds continue to be used for profit-taking levels. No conflict. |

---

### 3.3 Execution Engine Logic {#33-execution-engine}

#### 3.3.1 Signal Processing Flow

```
[Token passes security gate]
    ↓
[AI evaluates token]
    ↓
[AI returns: decision, tp_mode, scores, reasoning]
    ↓
[VALIDATION LAYER]
    ├── Parse tp_mode → validate enum → default SWING if invalid
    ├── RUNNER guardrail: demote if quality < 75 OR timing < 65
    ├── Score validation: BUY requires quality ≥ 60, timing ≥ 60, confidence ≥ 60
    └── Result: validated {decision, tp_mode, scores, position_size}
    ↓
[POST-AI GATES]
    ├── Quality floor: quality < 55 → SKIP
    ├── Confidence floor: confidence < 50 → SKIP
    ├── Stale price: price moved >15% → BLOCK
    └── Deduplication: already signaled → BLOCK
    ↓
[BUY SIGNAL SENT TO TELEGRAM]
    - Display: tp_mode with emoji and target levels
    - Display: quality/timing scores, position size, reasoning
    ↓
[START MONITORING]
    - Create TrackingState with ai_tp_mode set (IMMUTABLE)
    - tp_mode is stored and never changed during the position's lifetime
    - Initialize monitoring session with session_id
    ↓
[MONITORING LOOP — every 15-300 seconds]
    - Fetch price, market cap, liquidity
    - Run exit system evaluate() with tracking_state
    - tp_mode read from tracking_state → selects TP ladder
    - Stop mode classified reactively (MODE_A/B/C) as before
    - EXIT or HOLD decision made
```

#### 3.3.2 How `tp_mode` Integrates Into Exit Evaluation

The exit system's `evaluate()` function currently selects TP thresholds based on `stop_mode`. With tp_mode, the selection logic changes:

```
CURRENT:
    if stop_mode == MODE_A → use mode_a_thresholds (+25/+40/+65/+90/+130)
    if stop_mode == MODE_B → use mode_b_thresholds (+30/+55/+85/+130/+180)
    if stop_mode == MODE_C → use structural exit (no fixed thresholds)

PROPOSED:
    if tracking_state.ai_tp_mode exists AND is valid:
        if stop_mode == MODE_C:
            # MODE_C still uses structural exit system for STOP behavior
            # BUT TP thresholds come from tp_mode (SCALP/SWING/RUNNER)
            # This is the ONLY overlap — see Section 3.7 for conflict resolution
            use tp_mode thresholds for TP levels
            use MODE_C structural exit for stop behavior
        else:
            use tp_mode thresholds for BOTH TP levels AND stop levels
    else:
        fall back to current stop_mode-based thresholds (backwards compatible)
```

#### 3.3.3 Position Sizing (Unchanged)

Position sizing remains driven by quality + timing scores, NOT by tp_mode:

| Scores | Size | Rationale |
|--------|------|-----------|
| Quality ≥ 75 AND Timing ≥ 75 | FULL | High conviction regardless of mode |
| Quality ≥ 55 AND Timing ≥ 55 | HALF | Moderate conviction |
| Otherwise | QUARTER | Low conviction |

SCALP tokens can be FULL size if scores are high. RUNNER tokens can be QUARTER size if scores are marginal (but RUNNER requires quality ≥ 75, so minimum size is typically HALF).

---

### 3.4 State Machine / Lifecycle {#34-state-machine}

#### 3.4.1 Position Lifecycle States

```
┌─────────┐     TP or stop      ┌──────────┐
│  ENTRY  │ ───triggers───────→ │  EXITED  │
│         │                     │          │
└────┬────┘                     └──────────┘
     │
     │ monitoring starts
     ▼
┌──────────────┐
│ EARLY PHASE  │ ← First 5 minutes. Limited exits allowed.
│              │   Only: rug detection, hard pain cap, -12% SCALP stop
│              │   Retest immunity may be active
└──────┬───────┘
       │
       │ 5 minutes elapsed OR TP1 hit OR stop hit
       ▼
┌──────────────┐
│ ACTIVE PHASE │ ← Main trading phase. All exits enabled.
│              │   Stop mode classification runs every tick.
│              │   TP ladder applies based on tp_mode.
│              │   Momentum decay exit active.
└──────┬───────┘
       │
       │ TP1 triggered (any mode)
       ▼
┌──────────────┐
│ PROFIT PHASE │ ← At least one TP taken.
│              │   SCALP: continue taking TPs aggressively
│              │   SWING: tighten trailing stop, continue TPs
│              │   RUNNER: move stop to breakeven, continue TPs
│              │   MODE_C promotion may activate
└──────┬───────┘
       │
       │ (ONLY for RUNNER/SWING with strong momentum)
       │ Multiple TPs taken + momentum still strong
       ▼
┌──────────────┐
│ RUNNER PHASE │ ← MODE_C structural exit system takes over stops.
│              │   TP thresholds still from tp_mode.
│              │   Moon bag trailing stop active.
│              │   Only structural breaks cause exit.
└──────┬───────┘
       │
       │ All triggers fire OR stop hit OR time limit
       ▼
┌──────────────┐
│    EXITED    │ ← Position fully closed.
│              │   Final ROI recorded.
│              │   tp_mode accuracy logged.
└──────────────┘
```

#### 3.4.2 State Transition Rules

| From | To | Trigger | Conditions |
|------|----|---------|------------|
| ENTRY | EARLY PHASE | Monitoring starts | Always |
| EARLY PHASE | ACTIVE PHASE | Time > 5min OR TP1 hit OR stop hit | Automatic |
| EARLY PHASE | EXITED | Rug detection, hard pain cap, SCALP -12% stop | Emergency only |
| ACTIVE PHASE | PROFIT PHASE | First TP fires | cumulative_tp > 0 |
| ACTIVE PHASE | EXITED | Stop-loss hit (mode-specific threshold) | ROI ≤ stop level |
| ACTIVE PHASE | EXITED | Time limit (SCALP: 2h, SWING: 6h, RUNNER: 12h) | No TP taken + time exceeded + ROI evaluation |
| PROFIT PHASE | RUNNER PHASE | MODE_C promotion + tp_mode is SWING or RUNNER | ROI ≥ 40% OR strong momentum after TP1 |
| PROFIT PHASE | EXITED | All TPs taken + trailing stop triggered | Moon bag exit |
| PROFIT PHASE | EXITED | Stop-loss hit (post-TP tightened) | ROI ≤ post-TP stop level |
| RUNNER PHASE | EXITED | Structural breakdown (higher-low breaks) | MODE_C exit criteria met |
| RUNNER PHASE | EXITED | Moon bag trailing stop triggered | Trail -10% from peak |
| ANY | EXITED | Rug detection | Liquidity drop >95% |
| ANY | EXITED | Hard pain cap | ROI < -35% with no recovery |

#### 3.4.3 State Tracking in TrackingState

New fields needed:

```python
# TP Mode (set at entry, IMMUTABLE)
ai_tp_mode: str = "SWING"           # SCALP, SWING, or RUNNER

# Lifecycle state (derived from conditions, not stored directly)
# Lifecycle is computed each tick based on:
#   - time since entry (EARLY vs ACTIVE)
#   - tp_fires_count > 0 (PROFIT)
#   - stop_mode == MODE_C AND tp_fires_count > 0 (RUNNER PHASE)

# RUNNER-specific
runner_breakeven_active: bool = False  # Set True after RUNNER TP1 fires
```

---

### 3.5 Risk Management {#35-risk-management}

#### 3.5.1 Maximum Loss Per Trade

| Mode | Pre-TP Max Loss | Post-TP1 Max Loss | Post-TP2 Max Loss |
|------|----------------|-------------------|-------------------|
| SCALP | -12% (hard stop) | -12% on remaining 70% (net: ~-5% total after +10% TP1 profit) | -12% on remaining 30% (net: positive after TP1+TP2 profits) |
| SWING | -18% (hard floor) | -15% drawdown from peak (floor at ~+5% after TP1 at +20%) | -15% drawdown from peak |
| RUNNER | -15% (hard stop) | 0% (breakeven stop) | Trail -10% from peak (minimum breakeven) |

**Worst case losses:**
- SCALP: -12% of position value
- SWING: -18% of position value
- RUNNER: -15% of position value (pre-TP1)

Compare to current system: -22% (MODE_B hard floor). All three modes are tighter.

#### 3.5.2 Position Sizing (unchanged)

Stays based on quality + timing scores. Not affected by tp_mode.

#### 3.5.3 Exposure Limits (unchanged)

Maximum 5 concurrent positions (existing limit). Not affected by tp_mode.

---

### 3.6 Event System {#36-event-system}

#### 3.6.1 Events and Their Actions

| Event | How Detected | Which Modes Affected | Action |
|-------|-------------|---------------------|--------|
| **TP_LEVEL_HIT** | current_roi ≥ tp_threshold AND tp not already fired | ALL | Sell configured % of remaining position. Update tp_fires_count. |
| **HARD_STOP_HIT** | current_roi ≤ mode stop threshold | ALL | FULL EXIT. Log stop reason. |
| **BREAKEVEN_STOP_HIT** | current_roi ≤ 0% AND runner_breakeven_active | RUNNER only | FULL EXIT. Log "runner breakeven." |
| **TRAILING_STOP_HIT** | current_roi < (peak_roi - trail_pct) AND all TPs exhausted | ALL (different trail %) | EXIT remaining (moon bag). |
| **SUPPORT_BREAK** | price > 5% below identified support | ALL | FULL EXIT (existing Layer 3). |
| **RUG_DETECTED** | liquidity drop > 95% OR zero liquidity | ALL | FULL EXIT immediately. |
| **HARD_PAIN_CAP** | ROI < -35% with no recovery signs | ALL | FULL EXIT immediately. |
| **MOMENTUM_DECAY** | volume -30% + price range <3% over 3 candles + peak ≥ 10% + drawdown ≥ 3% | ALL | Sell 50% of remaining. Fires once. |
| **TIME_LIMIT** | monitoring_duration > mode limit (SCALP: 2h, SWING: 6h, RUNNER: 12h) | ALL | Evaluate ROI → exit or continue (see mode specs). |
| **MODE_C_PROMOTION** | ROI ≥ 40% OR TP1 taken + strong momentum | SWING, RUNNER | Stop mode changes to MODE_C. TP thresholds unchanged. Structural exits take over stops. |
| **STRUCTURAL_BREAKDOWN** | 2+ consecutive HL breaks (MODE_C) | SWING, RUNNER (in RUNNER PHASE) | FULL EXIT. |
| **RETEST_DETECTED** | Declining volume + no lower-low + near support | ALL | BLOCK all exits until retest resolves (max 8 candles). |

#### 3.6.2 Event Priority (Conflict Resolution — See Also 3.7)

Events are evaluated in this exact order. First triggered event wins:

```
Priority 1: RUG_DETECTED               → FULL EXIT (non-negotiable)
Priority 2: HARD_PAIN_CAP              → FULL EXIT (non-negotiable)
Priority 3: HARD_STOP_HIT              → FULL EXIT (non-negotiable, mode-specific threshold)
Priority 4: BREAKEVEN_STOP_HIT         → FULL EXIT (RUNNER only, after TP1)
Priority 5: RETEST_DETECTED            → BLOCK all lower priorities
Priority 6: STRUCTURAL_BREAKDOWN       → FULL EXIT (MODE_C/RUNNER PHASE only)
Priority 7: TP_LEVEL_HIT               → PARTIAL EXIT (sell configured %)
Priority 8: MOMENTUM_DECAY             → PARTIAL EXIT (sell 50%)
Priority 9: TRAILING_STOP_HIT          → EXIT remaining (moon bag)
Priority 10: TIME_LIMIT                → CONDITIONAL EXIT (evaluate ROI)
```

---

### 3.7 Conflict Resolution (Priority Hierarchy) {#37-conflict-resolution}

#### 3.7.1 Core Rule: tp_mode Controls TP Targets, stop_mode Controls Stop Behavior

These are SEPARATE concerns:
- `tp_mode` (SCALP/SWING/RUNNER): Decides WHEN to take profit (at what ROI levels) and how much to sell
- `stop_mode` (MODE_A/MODE_B/MODE_C): Decides HOW to handle losses (hard stop vs cooldown vs structural)

They coexist. They do not replace each other.

#### 3.7.2 Specific Conflicts and Resolutions

**Conflict 1: TP signal triggers BUT momentum is strong**

| Mode | Resolution |
|------|-----------|
| SCALP | Take the TP at full base percentage. SCALP does not modulate for momentum. Rationale: the point of SCALP is to take profit fast. |
| SWING | Take the TP at reduced percentage (momentum modulation applies). If momentum score ≥ 75, sell 30% less than base. Rationale: SWING tokens might run further. |
| RUNNER | Take the TP at heavily reduced percentage (momentum modulation × 0.5). If momentum score ≥ 75, sell only 50% of base. Rationale: RUNNER is about letting winners run. |

**Conflict 2: tp_mode says SCALP (-12% stop) but stop_mode says MODE_B (-15% cooldown, -22% hard)**

Resolution: **tp_mode wins for the stop threshold.** The SCALP -12% hard stop overrides MODE_B's -15% cooldown. Rationale: tp_mode is the trade plan. The trade plan says "this is a quick play with tight stop." MODE_B's -15% cooldown is designed for tokens that might recover — but SCALP explicitly doesn't believe in recovery.

**Conflict 3: tp_mode says SCALP but stop_mode classifies as MODE_A (critical weakness)**

Resolution: **Use the TIGHTER of the two stops.** SCALP = -12%. MODE_A = -15%. SCALP is tighter, so SCALP wins. If a future mode had a stop looser than MODE_A, MODE_A would win (always use the tighter stop).

Rule: `effective_stop = max(tp_mode_stop, stop_mode_stop)` where max means "closest to zero" (least loss).

**Conflict 4: Token gets MODE_C promotion (runner behavior) but tp_mode is SCALP**

Resolution: **tp_mode thresholds still apply for TP levels.** MODE_C changes the STOP behavior (structural exits instead of fixed %), not the TP targets. A SCALP token that somehow hits +40% and gets MODE_C will:
- Continue using SCALP TP thresholds (+10/+20/+30 — already mostly fired by +40%)
- Use MODE_C structural exit for stop behavior (since the token is clearly running)
- Moon bag (10%) gets MODE_C protection

This is correct because: if a "SCALP" is up +40%, the AI misclassified it. MODE_C promotion is the system's self-correction.

**Conflict 5: RETEST_DETECTED while TP should fire**

Resolution: **RETEST blocks TP.** This is existing behavior and is correct. During a retest (declining volume, no lower-low), all TPs are paused. When the retest resolves (bounce or break), TPs resume.

**Conflict 6: MOMENTUM_DECAY fires while TP would also fire on same tick**

Resolution: **TP fires first (higher priority).** TP_LEVEL_HIT (Priority 7) is higher than MOMENTUM_DECAY (Priority 8). If ROI hits a TP threshold on the same tick that momentum decay triggers, the TP sells its configured % first. On the next tick, momentum decay can fire on the remaining position.

---

## 4. FAILURE HANDLING {#4-failure-handling}

### 4.1 AI Failure Modes

| Failure | Detection | Action | Fallback |
|---------|-----------|--------|----------|
| API timeout | OpenAI call takes > 30 seconds | Track error, retry once | If 3+ errors in 10 min → fallback mode (all tokens skip AI) |
| Invalid JSON | json.loads() fails | Retry once with explicit "return JSON only" prompt | If retry fails → SKIP decision |
| Missing `decision` field | Validation check | Return None (hard fail) | Token is SKIPPED (not retried) |
| Missing `tp_mode` field | Validation check | Default to SWING | No retry needed — silent default |
| Invalid `tp_mode` value | Not in SCALP/SWING/RUNNER enum | Default to SWING | No retry needed — silent default |
| RUNNER on weak token | Quality < 75 or timing < 65 | Downgrade to SWING | Logged as TP_MODE_OVERRIDE |
| AI fallback mode active | 3+ API errors in 10-min window | All tokens bypass AI entirely | Route through legacy pipeline (Stages 1-4) |
| Fallback recovery | 5 minutes after last error | Try API again with next token | If success → exit fallback mode |

**Key principle:** tp_mode failure NEVER blocks a trade. It always silently defaults to SWING. This is by design — SWING is the safest middle ground and is essentially the current system's behavior, so defaulting to it is risk-neutral.

### 4.2 Data Failure Modes

| Failure | Detection | Action | Fallback |
|---------|-----------|--------|----------|
| Price fetch fails | DexScreener API error | Retry after 30 seconds | If 3 consecutive failures → skip this monitoring tick |
| Chart analysis fails | ChartAnalyzer exception | Continue without chart data | TP/stop based on ROI only (chart-based features disabled) |
| Support level unknown | chart_result has no support_level | Support break detection disabled | Other exit layers still active |
| Liquidity data missing | API returns 0 or null | Rug detection uses price-only heuristic | 95% price drop in 1 tick → treat as rug |
| Holder data unavailable | Helius API failure | 15% confidence penalty + continue | AI agent receives null for holder data (treated as neutral) |

### 4.3 State Consistency Failures

| Failure | Detection | Action |
|---------|-----------|--------|
| tp_mode not set in TrackingState | `getattr(state, 'ai_tp_mode', None)` returns None | Use SWING thresholds (backwards compatible) |
| tp_fires_count inconsistent | More TP fires than threshold levels | Cap at max TP level for mode, ignore further TPs |
| runner_breakeven_active but not RUNNER | Flag set but mode is SCALP/SWING | Ignore flag (only checked when tp_mode == RUNNER) |
| State file corrupt on restart | JSON decode fails | Re-initialize state from database signal_history record |

### 4.4 Conflicting Signal Handling

| Conflict | Resolution |
|----------|-----------|
| Good structure + bad volume | AI should weight this in scoring. If AI still says BUY, let tp_mode handle exit strategy. SCALP for bad volume, SWING for good volume. |
| Bullish 5m + bearish 1h | Classic SCALP setup. AI prompt explicitly says "if higher TFs bearish → almost always SCALP." |
| Rising price + rising cluster risk | Security gate handles this before AI. If cluster passes security, AI sees the risk profile. If cluster risk increases AFTER entry, stop_mode handles it (MODE_A classification). |
| Post-TP profit erosion | After taking profit, drawdown rules tighten. SCALP: hard stop unchanged. SWING: max drawdown from peak tightens to -15%. RUNNER: breakeven stop activates. |

---

## 5. DATA & FEEDBACK SYSTEM {#5-data-feedback}

### 5.1 Per-Trade Logging (New Fields)

Add to `ai_decisions` table:

| Field | Type | Description |
|-------|------|-------------|
| `tp_mode` | String(10) | AI-selected mode: SCALP, SWING, RUNNER |
| `tp_mode_override` | String(10) | If mode was changed (e.g., RUNNER → SWING) |
| `tp_mode_override_reason` | String(100) | Why it was changed (e.g., "QUALITY_BELOW_75") |

Add to signal_history / monitoring records:

| Field | Type | Description |
|-------|------|-------------|
| `ai_tp_mode` | String(10) | Mode used for this position |
| `tp1_roi` | Float | ROI when TP1 fired (null if never hit) |
| `tp2_roi` | Float | ROI when TP2 fired |
| `tp3_roi` | Float | ROI when TP3 fired |
| `peak_roi` | Float | Maximum ROI during position |
| `final_roi` | Float | ROI at exit |
| `exit_reason` | String(50) | How position was closed |
| `monitoring_duration_min` | Float | How long position was monitored |

### 5.2 Daily Aggregate Metrics (New)

Add to `ai_system_metrics` table or new table:

| Metric | How Calculated | Purpose |
|--------|---------------|---------|
| `scalp_count` | Count of SCALP signals per day | Mode distribution |
| `swing_count` | Count of SWING signals per day | Mode distribution |
| `runner_count` | Count of RUNNER signals per day | Mode distribution |
| `scalp_win_rate` | SCALP signals with final_roi > 0 / total SCALP | Mode accuracy |
| `swing_win_rate` | Same for SWING | Mode accuracy |
| `runner_win_rate` | Same for RUNNER | Mode accuracy |
| `scalp_avg_roi` | Average final ROI for SCALP signals | Mode profitability |
| `swing_avg_roi` | Average final ROI for SWING signals | Mode profitability |
| `runner_avg_roi` | Average final ROI for RUNNER signals | Mode profitability |
| `missed_profit_avg` | Average of (peak_roi - captured_roi) | Are we selling too early? |
| `given_back_avg` | Average of (tp_roi_at_last_tp - final_roi) when final < last_tp | Are we holding too long after TPs? |

### 5.3 Hourly Report Additions

Add to the AI Agent section of the hourly report:

```
🎯 TP MODES (24h):
   SCALP: 6 signals | Win: 67% | Avg ROI: +8.2%
   SWING: 3 signals | Win: 33% | Avg ROI: +12.1%
   RUNNER: 1 signal  | Win: 100% | Avg ROI: +52.0%
   Mode overrides: 2 (RUNNER→SWING)

📊 PROFIT ANALYSIS:
   Avg missed profit: 12% (peak vs captured)
   Avg given-back: 8% (last TP vs final)
```

### 5.4 Calibration Triggers

| Condition | What It Means | Action |
|-----------|--------------|--------|
| Any mode > 70% of signals in 24h | AI is defaulting to one mode (anchoring) | Alert in hourly report. Review prompt. Possible anti-anchoring fix needed. |
| SCALP win rate < 40% over 20+ trades | SCALP stops too tight or TP too aggressive | Review -12% stop. Consider loosening to -15%. Review TP1 (+10%) — maybe +15%. |
| SWING win rate < 30% over 20+ trades | SWING not capturing enough | Review TP1 at +20% — is it too high? Consider +15%. |
| RUNNER win rate < 25% over 10+ trades | RUNNER assigned to wrong tokens | Raise RUNNER guardrail: quality ≥ 80, timing ≥ 70. |
| missed_profit_avg > 30% for SCALP | AI misclassifying runners as SCALP | Review SCALP criteria. Consider adding moon bag upgrade. |
| given_back_avg > 20% for SWING | TPs too far apart or stops too loose | Tighten SWING TP spacing or trailing stop. |

### 5.5 Evaluation Frequency

| What | Frequency | Who |
|------|-----------|-----|
| Hourly report (mode distribution) | Every hour | Automatic |
| Win rate per mode | After every 10 trades | Automatic (computed in report) |
| Threshold adjustment review | Weekly (manual) | Human expert |
| Mode criteria review | After 50 trades | Human expert with data |

---

## 6. SELF-CRITICISM — WHAT COULD GO WRONG {#6-self-criticism}

### 6.1 "Can the AI REALLY distinguish modes reliably?"

**Honest assessment: UNCERTAIN.**

Evidence FOR:
- The anti-anchoring fix produces varied scores (67, 75, 60, 64 in latest batch). If scores can vary, modes can vary.
- The criteria are based on objective data the AI receives: timeframe directions, volume numbers, holder counts, social scores. These are numbers, not subjective feelings.

Evidence AGAINST:
- We JUST discovered the AI was copying example values for every token. Mode selection could suffer the same anchoring.
- GPT-4o-mini is a small, fast model. It may not understand chart patterns well enough to distinguish "bounce off support" from "trend continuation."
- The reasoning text is still generic ("strong liquidity and social engagement") — suggesting shallow analysis.

**Risk mitigation:**
1. Monitor mode distribution hourly. Flag if any mode > 70% in 24h.
2. Default to SWING (safest) on any failure or ambiguity.
3. Backend guardrails prevent RUNNER misassignment (quality ≥ 75 required).
4. Even if AI anchors on SWING 60% of the time: SWING thresholds (+20/+40/+60/+80) are BETTER than current MODE_B (+30/+55/+85/+130). We still improve.

**Worst case impact:** AI always picks SWING. We essentially just replace the current TP ladder with a slightly better one. No harm done, small improvement. System can only improve from here, never get worse.

### 6.2 "Are we overfitting to 12 trades?"

**Honest assessment: YES, probably.**

12 trades is not enough to draw statistical conclusions. The next 12 might show:
- 5 genuine runners (invalidates aggressive SCALP focus)
- All tokens pumping 30-50% (SWING would be optimal, SCALP too aggressive)
- Market conditions change entirely

**Risk mitigation:**
1. The 3-mode system is flexible by design. It doesn't assume a distribution — the AI adapts to what it sees.
2. Calibration triggers (Section 5.4) will alert us if mode accuracy is poor.
3. We start with SWING as default (safest). SCALP and RUNNER are used only when the AI has clear evidence.

### 6.3 "Are the thresholds arbitrary?"

**Honest assessment: PARTIALLY.**

- SCALP TP1 at +10%: Based on observation that bounce plays give 10-25%. But +10% might be too early — maybe +15% is better.
- SCALP stop at -12%: Based on "tighter than current -22% but room for volatility." But why -12% and not -10% or -15%?
- SWING stop at -18%: Based on "tighter than -22% but wider than SCALP's -12%." But the exact number is somewhat arbitrary.
- RUNNER breakeven after TP1: This is a well-established trading principle and is NOT arbitrary.

**The honest truth:** All percentage-based thresholds are educated guesses until we have data. The STRUCTURE of the system (different modes with different TPs and stops) is sound. The SPECIFIC NUMBERS will need calibration after 30-50 trades.

**What would be better:** Chart-based thresholds (stop below support, TP at resistance) instead of fixed percentages. But this adds significant complexity and depends on chart analysis accuracy. Recommended for Phase 2 after basic TP modes are validated.

### 6.4 "What if the dynamic exit % modulation adds more harm than good?"

In the current code, when a TP level triggers, the exit percentage is modulated by momentum score. For SCALP, I initially proposed modulating, but Section 3.2.1 now specifies FIXED percentages for SCALP.

For SWING and RUNNER, modulation means:
- Strong momentum → sell less at each TP level
- This could lead to still holding 60%+ of the position when the token reverses

**Counter-argument:** The existing MODE_C promotion already handles this. If a SWING token has strong momentum, it gets MODE_C, which uses structural exits (higher-low breaks) instead of fixed stops. The remaining position is protected by structure, not by a percentage.

**Remaining risk:** What if momentum is "strong" but actually peaking? The momentum score would say "don't sell," but the token is about to reverse. This is the fundamental limitation of momentum-based systems — they're lagging indicators.

**Mitigation:** Momentum decay exit catches this specific pattern (volume dropping + price stalling = momentum dying).

### 6.5 "What about the SCALP time-limit exit?"

Section 3.2.1 proposes: exit SCALP positions after 2 hours if no TP hit.

**Challenge:** This could force exits at -3% when the token is about to move. Pump.fun tokens can consolidate for hours before breaking out.

**Counter-challenge:** If a SCALP token hasn't moved in 2 hours, the AI's thesis was wrong. Holding longer is not the SCALP philosophy — that's a SWING behavior. If we want to hold longer, the AI should have classified it as SWING.

**My position:** The time limit is correct for SCALP conceptually, but 2 hours might be too aggressive. Could be 3-4 hours instead. This needs expert input.

### 6.6 "What if we build this and the AI's mode selection provides zero alpha?"

This is the nuclear worst case: the AI's mode selection is random noise. SCALP/SWING/RUNNER are assigned with no correlation to actual token behavior.

**Impact:** Random assignment means:
- Some runners get SCALP (exit too early, miss profits)
- Some scalps get RUNNER (hold too long, take bigger losses)
- Net effect: roughly zero improvement, possibly slightly worse

**Why I think this WON'T happen:**
1. Even if the AI doesn't perfectly classify, it has SOME signal. Bearish 1h + weak volume = more likely SCALP. This isn't hard to detect from the data.
2. The RUNNER guardrail (quality ≥ 75) means low-quality tokens CAN'T get RUNNER. This alone provides useful filtering.
3. Default SWING is better than current MODE_B thresholds. Even random assignment of 30% SCALP + 30% RUNNER around a SWING base should be roughly neutral.

**But I could be wrong.** This is why the monitoring system (Section 5) is critical. After 30 trades, we will KNOW if modes add value.

---

## 7. OPEN QUESTIONS FOR EXPERT {#7-open-questions}

### Q1: Should SCALP Use Fixed or Modulated Exit Percentages?

**Current proposal:** SCALP uses FIXED exit percentages (no momentum modulation).
**Alternative:** SCALP uses light modulation (strong momentum → sell 15% less).
**My preference:** Fixed. SCALP means "take profit fast." If we start modulating, we're diluting the SCALP philosophy.
**Risk of fixed:** If a SCALP token turns into a runner, we sell too aggressively. But the 10% moon bag provides partial protection.

### Q2: Is the RUNNER Guardrail Strict Enough?

**Current:** RUNNER requires quality ≥ 75 AND timing ≥ 65.
**Alternative 1:** Raise to quality ≥ 80 AND timing ≥ 70 (stricter — fewer RUNNERS, but more accurate).
**Alternative 2:** Add volume requirement: 15m volume must be above average (cannot be RUNNER with declining volume).
**My preference:** Start with current guardrail. Tighten after data if RUNNER win rate < 25%.

### Q3: Is the SCALP Time Limit Correct?

**Current proposal:** 2 hours, then evaluate and exit.
**Alternative 1:** 3 hours (more room for consolidation).
**Alternative 2:** No time limit for SCALP — let stop-loss and other exits handle it.
**Alternative 3:** Time limit only applies if ROI < +5% (if it's moving, let it continue).
**My preference:** Alternative 3. If the token is up +7% but hasn't hit TP1 (+10%) yet after 2 hours, don't exit — it's moving in the right direction. Only time-exit if it's stalling near zero.

### Q4: Should We Start With 2 Modes or 3?

**Current proposal:** SCALP + SWING + RUNNER from day one.
**Alternative:** SCALP + SWING only. Add RUNNER after 50 trades of data.
**Argument for 3:** RUNNER is already partially handled by MODE_C promotion (existing system). Adding RUNNER mode just makes it predictive instead of reactive. Low additional risk.
**Argument for 2:** Simpler. Less for the AI to get wrong. SWING with MODE_C promotion already covers the runner case.
**My preference:** Start with 3. RUNNER guardrail is strict enough to prevent misassignment. If we start with 2, we lose the breakeven-after-TP1 feature (which is RUNNER-specific and very valuable).

### Q5: Should Stops Be Chart-Based (Below Support) or Fixed Percentage?

**Current proposal:** Fixed percentage (-12%, -18%, -15%).
**Alternative:** Stop at X% below nearest support level.
**Advantage of chart-based:** GEM ALARM's support was ~5% below entry. A chart-based stop would have exited at -5% instead of -40%.
**Disadvantage of chart-based:** Requires accurate support detection. If ChartAnalyzer misidentifies support, the stop is wrong.
**My preference:** Start with fixed percentages. Add chart-based stops in Phase 2 after validating that the ChartAnalyzer's support levels are reliable. Could implement as: `effective_stop = max(fixed_mode_stop, support_level - 5%)` — use whichever is tighter.

### Q6: How Should We Handle the Code Already Written?

**Context:** 7 files were changed prematurely (before this spec was written).
**Option A:** Keep the code and modify to match this spec.
**Option B:** Revert all changes and rebuild from this spec.
**My preference:** Option A — the basic plumbing (schema field, validation, state field, data flow) is correct. The specific thresholds and behaviors need adjustment based on this spec and expert feedback. A full revert would waste the correct structural work.

### Q7: Should the Moon Bag Have a Minimum Hold Time?

**Not currently specified.** After all TPs fire, the moon bag (10% SCALP, 15% SWING, 25% RUNNER) rides with a trailing stop.
**Question:** Should the moon bag be forced to hold for at least X minutes after the last TP, to avoid immediate trailing-stop-out on a normal pullback after the TP sell?
**My instinct:** Yes, 5-10 minutes minimum hold. But this adds complexity.

### Q8: What Happens to the Existing Universal +20% TP?

**Current system has a Universal +20% TP that sells 30% of any position at +20% regardless of mode.**
**Problem:** This conflicts with SCALP (which already has TP2 at +20%) and RUNNER (which doesn't want to sell 30% at +20%).
**Proposal:** Remove the Universal +20% TP when tp_mode is active. Each mode has its own first TP. The universal TP is only for legacy pipeline tokens (when USE_AI_AGENT is false).
**Risk:** Legacy tokens lose the +20% safety net. But legacy pipeline is rarely used now.

---

*End of specification document. Every decision, threshold, edge case, and failure mode defined above needs expert review before implementation begins.*
