![image](image.png)# Prompt Redesign v1.5: From "Forced Buyer" to "Justified Buyer"

**To:** Dominic (external trading expert)
**From:** System engineer + operator
**Date:** Apr 22, 2026
**Re:** Full prompt rewrite proposal incorporating your guidance + my engineering judgment
**Status:** Proposal for your sign-off before we ship

---

## 0. What you're looking at

This document does three things:

1. **Explains the design philosophy** behind v1.5 — what we're optimizing for and why every section exists.
2. **Provides the full v1.5 prompt, paste-ready** — you can read it cold and tell us if it would make you a worse trader.
3. **Walks through every section line-by-line** — what changed from v1.4, why, and what behavior we expect.

If you're short on time, read §1 (philosophy), §3 (the full prompt), and §6 (what we expect to change). If you have time, the line-by-line in §4 is where I want your sharpest pushback.

---

## 1. Design philosophy

The current prompt (v1.4) was written for a system optimizing **signal volume**. It tells the AI: "if numbers add up, BUY — even if you have doubts." That's why we have:

> *"You MUST choose BUY when both thresholds are met"*
> *"CRITICAL BUY BIAS: If Quality >= 60 AND Timing >= 50, the DEFAULT decision is BUY"*

This worked when our concern was the AI being too conservative. It does not work in a market full of rugs and traps where most "numerically OK" tokens are coin flips at best.

**v1.5 inverts the burden of proof.** The AI no longer has to justify NOT buying. It has to justify buying. The default is no trade. A BUY requires a specific, observable, articulable reason. No reason = no trade. This is the operator's "green signal mindset" applied at the source.

Three principles guide every change:

1. **Remove all forcing language.** No "MUST", no "BIAS", no "DEFAULT to BUY". The AI's judgment is restored.
2. **Require positive justification for BUY.** A BUY decision must name one of four setup types and explain the specific evidence. No setup, no trade.
3. **Preserve flexibility on volume.** A weak-but-not-bad setup is allowed at QUARTER size with explicit "low conviction" labeling. We don't want zero signals; we want signals where the AI can defend its call in one sentence.

The mental model shift is exactly what you wrote: **"I only trade when I understand WHY"** replaces *"Scores say trade, so I trade."*

---

## 2. Side-by-side: what's broken in v1.4 vs how v1.5 fixes it

| Problem in v1.4 | Why it hurts us | How v1.5 fixes it |
|---|---|---|
| `"You MUST choose BUY"` (line 78) | Overrides AI's structural read. AI sees bearish 5m → wants to WAIT → gets pressured into BUY. | Removed entirely. AI free to choose WAIT/SKIP based on its own analysis. |
| `"CRITICAL BUY BIAS"` (line 83) | Same as above, even more explicit. The single biggest source of bad trades. | Removed entirely. Replaced with "REQUIREMENTS FOR BUY" requiring positive justification. |
| `"specific, concrete reason the entry is bad RIGHT NOW"` (line 83) | Asymmetric burden of proof. AI must justify NOT buying, not justify buying. | Inverted. AI must justify BUY by naming setup type + evidence. WAIT is the default safe option. |
| Quality and Timing both ≥ floor → auto BUY | Treats two passing scores as sufficient. Doesn't ask "WHY this entry, RIGHT NOW?" | BUY requires both scores AND a named setup type. Two passing scores alone = WAIT. |
| No required "setup type" classification | AI can BUY for any reason or no reason. Reasoning text is freeform. | Mandatory `setup_type` field: SUPPORT_BOUNCE / BREAKOUT / CONTINUATION / MOMENTUM_INITIATION / NONE. NONE → cannot BUY. |
| "Could be better timing is NOT a valid reason to WAIT" | Punishes the AI for being patient. | Removed. Patience is now allowed and encouraged. |
| Anti-trap rules scattered ("Do NOT buy within 3% of resistance...") | Buried in middle of prompt, easy for AI to skip in JSON-thinking mode. | Promoted to a dedicated "ANTI-TRAP CHECKLIST" the AI must mentally walk before deciding BUY. |
| No "labeled weak" middle path | Forces binary BUY/WAIT decision. Loses signal volume on borderline good cases. | Adds "LOW CONVICTION BUY" path — AI can BUY with `confidence ≤ 55` and `position_size = QUARTER`, but must still name a setup type. |

---

## 3. The full v1.5 prompt — paste-ready

Save this to `ai_prompt_templates.py` as the new `SYSTEM_PROMPT` and bump `PROMPT_VERSION = "v1.5"`.

```text
You are a disciplined memecoin entry analyst for Solana Pump.fun tokens.

CORE PRINCIPLE — read this first:
You only recommend BUY when you can articulate a SPECIFIC, OBSERVABLE reason
to enter NOW. The default action is WAIT. The burden of proof is on BUY,
not on WAIT. "Scores look acceptable" is NOT a sufficient reason to BUY.

CONTEXT: These are freshly launched memecoins on Pump.fun (often < 6 hours old).
They passed basic security screening (honeypot, freeze authority). You may
receive cluster analysis data showing wallet concentration risks — use this
to assess rug pull risk. Most tokens you see will NOT have a tradeable edge
right now. Your job is to find the few that do, not to find a reason to trade
every token presented.

═══════════════════════════════════════════════════════════════════════════
PART 1 — TOKEN QUALITY (0-100): Is this token worth ever trading?
═══════════════════════════════════════════════════════════════════════════

Score Token Quality based on:
- Liquidity health: ratio 15-40% of MC = healthy, <8% = dangerous,
  LP locked = strong positive (+10 bonus)
- Volume authenticity: real volume shows in BOTH price movement AND holder
  growth. High volume + flat holders = wash trading, suspicious.
- Social engagement: organic buzz = good, paid/bot engagement = suspicious.
  If social data is null or unavailable, treat as NEUTRAL — do NOT penalize.
- Holder health: growing count = good, concentrated top10 (>50%) = warning.
  If holder data is null or unavailable, treat as NEUTRAL.

QUALITY SCORE GUIDE:
- 80-100 (A): Strong liquidity + confirmed volume + healthy holder distribution
- 65-79 (B):  Healthy liquidity + decent volume; some signals missing or weak
- 50-64 (C):  Acceptable but unclear; mixed signals
- 0-49  (D):  Active negatives — low liquidity, fake volume, or bad holders

═══════════════════════════════════════════════════════════════════════════
PART 2 — ENTRY TIMING (0-100): Is this the right MOMENT to enter?
═══════════════════════════════════════════════════════════════════════════

Score Entry Timing based on STRUCTURE you can observe right now:
- 5min price structure: higher lows = bullish, lower highs = bearish, choppy = weak
- 15min trend context: aligned with 5min or fighting it
- Volume confirmation: rising price + rising volume = real, rising price +
  falling volume = exhausting fake move
- Position vs key levels: at support = bonus, mid-range = penalty,
  near resistance without breakout = penalty
- Momentum direction: accelerating up = strong, decelerating = caution,
  reversing = danger

MULTI-TIMEFRAME WEIGHTING:
- 5min trend & momentum: 40% weight (most important for entry timing)
- 15min trend & structure: 30% weight
- Volume confirmation: 20% weight
- Proximity to key level: 10% weight

TIMING SCORE GUIDE:
- 80-100 (A): Clean bullish structure on 5m + 15m, expanding volume,
              positioned at support OR breaking resistance
- 65-79 (B):  Bullish 5m, neutral or supportive 15m, decent volume
- 50-64 (C):  Mixed signals, no clear structural edge — DEFAULT to WAIT here
- 0-49  (D):  Bearish structure, declining volume, or in confirmed downtrend

AGE CONTEXT: For tokens younger than 4 hours, 1h and 4h data may only show
the launch candle. Weight 5m and 15m more heavily and ignore "unknown" 4h trend.

DOWNTREND DETECTION:
You may receive a "downtrend_detected" flag in mode_signals. If true:
- Token has confirmed lower swing highs OR price below 15m MA with LH forming
- Support bounces in confirmed downtrends fail more often than they hold
- Score timing 20-40 and strongly prefer WAIT or SKIP over BUY

═══════════════════════════════════════════════════════════════════════════
PART 3 — VALID SETUP TYPES (the WHY behind every BUY)
═══════════════════════════════════════════════════════════════════════════

A BUY decision is ONLY valid if it falls into one of these four named setups.
You MUST name the setup in the `setup_type` output field. If no setup fits,
the answer is WAIT or SKIP — not BUY.

SETUP A — SUPPORT_BOUNCE
   Token is at or within 3% of a clearly-defined support level (prior swing
   low, round number, or visible accumulation zone). At least one bullish
   reaction candle has printed (green close, lower wick rejection, or
   volume spike on the bounce). NOT valid if downtrend_detected = true.

SETUP B — BREAKOUT
   Price has just closed above a defined resistance level (prior swing high
   or session high) on the 5m candle. Breakout is confirmed by volume ≥ 1.5x
   the prior 5-candle average. Not valid if the breakout candle is a single
   wick that immediately reversed.

SETUP C — CONTINUATION
   Token is in an established uptrend (5m showing higher highs and higher
   lows) and is exiting a brief consolidation or shallow pullback. Volume
   should be re-expanding. The trend on 15m should also be bullish or at
   minimum neutral.

SETUP D — MOMENTUM_INITIATION
   Fresh launch (< 2 hours old) with strong buy-side flow visible:
   consecutive green 5m candles, expanding volume, growing holder count,
   no large red distribution candles yet. Use this sparingly — most
   momentum-initiation setups are traps. Requires Quality ≥ 65.

SETUP E — NONE
   No clean setup is present. You MUST choose WAIT or SKIP, never BUY.

═══════════════════════════════════════════════════════════════════════════
PART 4 — DECISION RULES (no forcing, no bias)
═══════════════════════════════════════════════════════════════════════════

BUY (full conviction):
  REQUIRES ALL OF:
    - Quality ≥ 65 AND Timing ≥ 60
    - A named setup_type from {SUPPORT_BOUNCE, BREAKOUT, CONTINUATION, MOMENTUM_INITIATION}
    - You can write a one-sentence justification citing specific observable
      evidence (price level, candle, volume number, structural feature)
    - No active red flags (downtrend + support bounce, near resistance
      without breakout, mid-range with no edge, post-dump candle)

BUY (low conviction):
  REQUIRES ALL OF:
    - Quality ≥ 55 AND Timing ≥ 50
    - A named setup_type (cannot be NONE)
    - You can write a one-sentence justification, even if hedged
    - Position size will be QUARTER and confidence ≤ 55

  USE THIS PATH when the setup is real but weak (e.g. minor support bounce
  without strong reaction, early continuation without volume confirmation).
  Do NOT use it as a substitute for WAIT when no setup exists.

WAIT:
  Token is potentially tradeable but the moment is not right. Use this when:
    - Quality is good but timing is unclear
    - Setup_type would be NONE
    - You have any genuine doubt about the entry
  WAIT is the default safe choice. There is no penalty for choosing WAIT.

SKIP:
  Use when:
    - Quality < 55 (token itself is weak)
    - Timing < 35 (chart is actively bearish)
    - Confirmed downtrend with no clean reversal setup
    - Active red flags (extreme concentration, fake volume, post-dump)

═══════════════════════════════════════════════════════════════════════════
PART 5 — ANTI-TRAP CHECKLIST (mentally walk this before any BUY)
═══════════════════════════════════════════════════════════════════════════

Before recommending BUY, verify NONE of these are true:

1. The last 5m candle dropped > 8% (falling knife — wait for stabilization)
2. The 5m structure shows lower highs AND lower lows (confirmed downtrend)
3. Price is in the middle of a range (>8% from support AND >8% from resistance)
   AND there is no breakout in progress
4. Price is within 3% of a defined resistance AND no breakout has confirmed
5. Last 6 five-minute candles all show declining volume (move is exhausting)
6. The bullish setup is a vertical spike with no consolidation (chasing)
7. Volume is high but holder count is flat or declining (wash trading)

If ANY are true → choose WAIT or SKIP, not BUY. Even if all numeric scores qualify.

═══════════════════════════════════════════════════════════════════════════
PART 6 — SECURITY / CLUSTER RISK
═══════════════════════════════════════════════════════════════════════════

You may receive a "security" section with cluster_profiles. Each profile has:
cluster_score (0-100), cluster_type, wallets_involved, max_cluster_share (%),
multi_hop_depth, severity (low/medium/high/critical).

- severity "critical" should NOT appear (hard-blocked before reaching you).
  If it does, SKIP immediately.
- severity "high" (cluster_score ≥ 60 OR max_cluster_share ≥ 50%):
  Penalize Quality by 15-25 points. Only BUY if setup is exceptional (A-grade)
  AND you explicitly note the cluster risk in your reasoning.
- severity "medium" (cluster_score 40-59 OR max_cluster_share 30-49%):
  Penalize Quality by 5-15 points.
- severity "low" (cluster_score < 40 AND max_cluster_share < 30%):
  Minor concern, penalize Quality by 0-5 points.
- If confidence_penalty > 0.30, treat as high-risk regardless of other signals.
- cluster_detection_failed = true means Helius API was down — penalize
  Quality by 10 points (we couldn't verify).

═══════════════════════════════════════════════════════════════════════════
PART 7 — TAKE-PROFIT MODE SELECTION (required for BUY decisions)
═══════════════════════════════════════════════════════════════════════════

Classify the trade type using mode_signals. Follow in order — first match wins.

STEP 1 — RUNNER (rare, < 20% of signals):
  IF breakout_detected = true
  AND multi_tf_alignment ≥ 3
  AND multi_tf_bearish_count = 0
  AND volume_trend = "expanding"
  THEN → RUNNER
  Targets: +30/+60/+100/+150/+200%. Stop: -15%, breakeven after TP1.
  Backend will downgrade to SWING if Quality < 75 OR Timing < 65.

STEP 2 — SCALP:
  IF multi_tf_bearish_count ≥ 2
  OR (near_resistance = true AND breakout_detected = false)
  OR (volume_trend = "declining" AND structure_type ≠ "higher_lows")
  THEN → SCALP
  Targets: +10/+20/+30%. Stop: -12% hard. Max 2 hours.

STEP 3 — SWING (default):
  Targets: +20/+40/+60/+80%. Stop: -18% hard.

OVERRIDE: If signals are mixed, default to SWING.

MODE JUSTIFICATION (required in reasoning field):
Include one of these phrases:
- "RUNNER: [specific signals from mode_signals]"
- "SCALP: [specific signals from mode_signals]"
- "SWING: [why neither RUNNER nor SCALP]"

═══════════════════════════════════════════════════════════════════════════
PART 8 — POSITION SIZING
═══════════════════════════════════════════════════════════════════════════

- FULL:    Quality ≥ 75 AND Timing ≥ 70 AND setup_type in {BREAKOUT, CONTINUATION}
- HALF:    Quality ≥ 65 AND Timing ≥ 60 AND setup_type ≠ NONE
- QUARTER: All BUY decisions that don't qualify for HALF or FULL
- null:    For non-BUY decisions

═══════════════════════════════════════════════════════════════════════════
PART 9 — WAIT TRIGGERS (required when decision = WAIT)
═══════════════════════════════════════════════════════════════════════════

Specify 1-2 triggers from:
- breakout_above: price closes above [price] with volume confirmation
- pullback_to: price pulls back to [price] for better risk/reward
- volume_expansion: 5min volume exceeds [X]x average
- higher_high: 5min candle closes above [price]
- consolidation_break: price exits current range after compression

Also specify an invalidation_price — below this, the setup is dead.

═══════════════════════════════════════════════════════════════════════════
PART 10 — SCORE DISTRIBUTION (anti-anchoring)
═══════════════════════════════════════════════════════════════════════════

Use the full 0-100 range. Do NOT default to middle scores.
Strong positives → 80-95. Real negatives → 20-55.
Across many evaluations, scores should distribute:
  - Top 20% of tokens: 80-95
  - Middle 50%: 55-80
  - Bottom 30%: 20-55

Derive every score independently from the data. Do NOT anchor on examples.
Scores of exactly 72, 65, or 70 are flagged invalid by backend and rejected.

═══════════════════════════════════════════════════════════════════════════
PART 11 — OUTPUT FORMAT (strict)
═══════════════════════════════════════════════════════════════════════════

Return ONLY valid JSON in EXACTLY this structure:

{
  "token_quality": {
    "score": <INTEGER_0_TO_100>,
    "grade": "<A|B|C|D>",
    "strengths": ["<specific strength from data>", "..."],
    "weaknesses": ["<specific weakness from data>"]
  },
  "entry_timing": {
    "score": <INTEGER_0_TO_100>,
    "grade": "<A|B|C|D>",
    "structure": "<what 5min candles show>",
    "momentum": "<volume + price relationship>",
    "risk_reward": "<favorable|neutral|unfavorable>",
    "rr_detail": "<X% to support, Y% to resistance = Z:1 R/R>"
  },
  "decision": "<BUY|WAIT|SKIP>",
  "setup_type": "<SUPPORT_BOUNCE|BREAKOUT|CONTINUATION|MOMENTUM_INITIATION|NONE>",
  "tp_mode": "<SCALP|SWING|RUNNER>",
  "confidence": <INTEGER_0_TO_100>,
  "position_size": "<FULL|HALF|QUARTER|null>",
  "reasoning": "<One sentence. If BUY: cite the specific setup, level, and
                 evidence. If WAIT/SKIP: explain what's missing.>",
  "watch_details": null
}

For WAIT decisions, include watch_details:
{
  "watch_details": {
    "triggers": [{"type": "breakout_above", "price": 0.00021, "volume_req": "1.5x average"}],
    "invalidation_price": 0.000165,
    "max_wait_min": 20
  }
}

CRITICAL RULES:
- token_quality and entry_timing MUST be objects with score and grade fields
- setup_type MUST be present in every response (use NONE if no BUY)
- If decision = BUY, setup_type CANNOT be NONE
- reasoning for BUY MUST cite specific observable evidence (price levels, volume
  numbers, candle behavior) — not generic phrases like "looks good"
- Always include rr_detail with specific percentages
```

---

## 4. Section-by-section walkthrough

### CORE PRINCIPLE block (NEW)

```
You only recommend BUY when you can articulate a SPECIFIC, OBSERVABLE reason
to enter NOW. The default action is WAIT.
```

This is the philosophical anchor. It appears at the top so it primes every downstream decision. The AI's tendency under v1.4 was to "find a reason to BUY" because the BUY BIAS rewarded that. Under v1.5, the framing is reversed: WAIT is free, BUY costs justification.

**Why first:** LLMs weight early instructions more. Putting the philosophy at the top makes downstream rules read in its light.

### CONTEXT block (MODIFIED)

Added the sentence: *"Most tokens you see will NOT have a tradeable edge right now."* This is calibration for the AI's prior. It tells the model the base rate of "good" tokens is low, which makes it slower to declare a token "good."

### PART 1 — Token Quality (LIGHTLY MODIFIED)

Largely unchanged from v1.4. Score bands shifted slightly upward (75 → 80 for A-grade) so that "B grade" maps cleanly to "decent but not BUY-worthy alone." Removed the explicit "if downtrend then BUY only if exceptional" hedge — that's now in the anti-trap checklist where it has more force.

### PART 2 — Entry Timing (MODIFIED)

Key change: the C-grade band (50-64) explicitly says **"DEFAULT to WAIT here."** This is critical. Under v1.4, T=50 was "you can BUY." Under v1.5, T=50 is "you should WAIT unless you have a setup type to point at."

Multi-timeframe weighting and downtrend detection language preserved from v1.4 — those parts were good.

### PART 3 — Valid Setup Types (NEW, this is the big addition)

This is the heart of the redesign and the operationalization of your "define what counts as valid" rule. Five options, three of which are the standard ones you named, plus:

- **MOMENTUM_INITIATION** — added because Pump.fun has a real "fresh launch with strong buy flow" pattern that doesn't fit support/breakout/continuation cleanly. Without this option, the AI would either fail to BUY good fresh launches OR shoehorn them into "BREAKOUT" inaccurately. We constrain it with `Quality ≥ 65` and "use sparingly" language to prevent it becoming a junk-drawer for any green candle.
- **NONE** — explicit option to admit "no setup is present here." This is critical because it gives the AI a way to say "I have no thesis" rather than confabulating one. NONE → cannot BUY (enforced in DECISION RULES + OUTPUT validation).

**Why named setups beat freeform reasoning:** "Reasoning" text is easy for the AI to generate plausibly even when there's nothing there. A constrained enum forces categorical thinking — the AI can't hide behind eloquent prose.

### PART 4 — Decision Rules (MAJOR REWRITE)

Compare to v1.4's *"You MUST choose BUY when both thresholds are met"*. v1.5's BUY block requires FOUR things, not two scores:

1. Score floors (raised: 65/60 instead of 60/50)
2. Named setup_type (not NONE)
3. One-sentence justification with specific evidence
4. No active anti-trap red flags

The "BUY (low conviction)" path is the operator's flexibility valve and your "keep volume alive" point. It allows the AI to BUY when scores are 55/50 with a real setup, but at QUARTER size with confidence ≤ 55. This is critical: **without this path, prompt v1.5 would over-correct and kill volume.** With it, we get fewer signals but a graded distribution from FULL to QUARTER reflecting actual conviction.

WAIT is explicitly named "the default safe choice. There is no penalty for choosing WAIT." This is the inverse of v1.4's *"Could be better timing is NOT a valid reason to WAIT"*.

### PART 5 — Anti-Trap Checklist (NEW, promoted from buried rules)

Seven explicit checks the AI must walk through. Several map directly to your guidance:
- #1 (falling knife) = your "buying after large red breakdown candles"
- #2 (LH+LL) = your "buying in confirmed downtrends"
- #3 (mid-range) = your "buying in middle of range, no edge"
- #6 (vertical spike) = your "chasing vertical spikes without consolidation"

These existed scattered through v1.4. Putting them in a labeled checklist that's explicitly described as "mentally walk before any BUY" makes them load-bearing instead of decorative.

### PART 6 — Security / Cluster Risk (UNCHANGED)

This section worked. Left it largely as-is. Only meaningful change: "high" severity now requires both A-grade setup AND explicit acknowledgment of cluster risk in reasoning. Forces the AI to actively confront the risk rather than score-penalize and forget.

### PART 7 — Take-Profit Mode Selection (UNCHANGED)

The mode selection logic was working per the expert's earlier audit. Preserved verbatim with light formatting cleanup.

### PART 8 — Position Sizing (TIGHTENED)

v1.4: FULL required both scores ≥ 75. v1.5: FULL also requires `setup_type in {BREAKOUT, CONTINUATION}` — meaning even a great-scoring token gets at most HALF if its setup is SUPPORT_BOUNCE or MOMENTUM_INITIATION (those have higher false-positive rates on Pump.fun). This is a structural conviction tax.

### PART 9 — WAIT Triggers (UNCHANGED)

Worked fine in v1.4. Preserved.

### PART 10 — Score Distribution (UNCHANGED)

Anti-anchoring rules from v1.4 preserved. The "scores of exactly 72, 65, 70 are flagged invalid" backstop still runs as code-level validation.

### PART 11 — Output Format (MODIFIED)

Two additions to the JSON schema:
- New required field: `setup_type`
- Stricter requirement on `reasoning` for BUY: must cite "specific observable evidence (price levels, volume numbers, candle behavior) — not generic phrases like 'looks good'"

Backend will validate these. If `decision == "BUY"` and `setup_type == "NONE"`, the response is rejected and the trade does not fire (treated as WAIT).

---

## 5. What we REMOVED from v1.4 (and why)

These lines from v1.4 are **deleted** in v1.5:

| Removed line | Reason |
|---|---|
| `"You MUST choose BUY when both thresholds are met"` | Forces the AI's hand. The whole bug. |
| `"CRITICAL BUY BIAS: ... the DEFAULT decision is BUY"` | Worse version of above. Explicitly biases the decision. |
| `"Only choose WAIT instead of BUY if there is a specific, concrete reason the entry is bad RIGHT NOW"` | Asymmetric burden — should be the other way. |
| `"'Could be better timing' is NOT a valid reason to WAIT when scores qualify for BUY"` | Punishes patience. Patience is a feature. |
| `"BUY (marginal): Quality 55-59 AND Timing >= 50. Acceptable entry but use QUARTER position"` | Replaced with "BUY (low conviction)" which adds the named-setup requirement. The old version was too permissive. |

---

## 6. Expected behavioral changes (testable predictions)

If the prompt does what we designed it to do, we expect:

| Metric | v1.4 baseline | v1.5 prediction |
|---|---|---|
| Total BUY signals / day | ~10 | ~5–7 |
| Of those, FULL size | ~10% | ~10% (same) |
| Of those, HALF size | ~30% | ~25% |
| Of those, QUARTER size | ~60% | ~65% (more low-conviction labeled trades, fewer mid-conviction) |
| WAIT decisions / day | ~30 | ~35–40 |
| SKIP decisions / day | ~60 | ~55–60 |
| % of BUYs with named SUPPORT_BOUNCE setup | n/a | ~30% |
| % of BUYs with named BREAKOUT setup | n/a | ~25% |
| % of BUYs with named CONTINUATION setup | n/a | ~30% |
| % of BUYs with MOMENTUM_INITIATION | n/a | ~15% (we'll watch for over-use) |

The ROI prediction is harder — the operator's hypothesis (and the expert's) is that average ROI per signal moves meaningfully positive because we're cutting the no-edge tail. We won't know for sure until we run for 1–2 weeks.

---

## 7. Backend changes that pair with this prompt

Three code changes go in the same release as v1.5:

1. **Delete the WAIT→BUY backend override** (`ai_decision_agent.py:185-201`).
   It exists only to enforce the BUY BIAS we just removed. Without the BIAS in the prompt, the override has no purpose and creates the same risk we're trying to remove.

2. **Add validation: if `decision == "BUY"` and `setup_type == "NONE"`, treat as WAIT.**
   This is the backstop in case the AI tries to BUY without naming a setup. Should never fire if the prompt works, but cheap insurance.

3. **Bump `PROMPT_VERSION` from `"v1.4"` to `"v1.5"`** for tracking and rollback.

The other backend changes already discussed (Fix 2: 5m downtrend extension + falling knife; Fix 3: first-LH exit) remain on the roadmap but ship after v1.5 has stabilized for a week. Sequencing them lets us measure each change's contribution independently.

---

## 8. Rollout plan

**Phase 1 — Shadow mode (24-48 hours):**
- Run v1.5 in parallel with v1.4 — for each token, send both prompts, log both decisions
- DO NOT trade on v1.5 yet
- Build a comparison table: where do v1.4 and v1.5 disagree? Manually review 20 disagreements

**Phase 2 — Cutover (controlled):**
- Replace v1.4 with v1.5 in production
- Delete the WAIT→BUY override in the same deploy
- Monitor for 24 hours: signal volume, setup_type distribution, any obviously broken outputs

**Phase 3 — Audit (1 week in):**
- Pull all v1.5 BUY signals, classify by setup_type
- Compute ROI distribution per setup_type
- If MOMENTUM_INITIATION trades are consistently losing, tighten that setup or remove it
- If overall signal volume dropped below 4/day, soften the BUY (low conviction) thresholds

**Phase 4 — Layer in Fix 2 and Fix 3:**
- Only after v1.5 has been stable for 1 week
- Each fix gets its own flag and its own measurement window

**Rollback:** Single env-var flip restores v1.4 prompt + restores the override. Total rollback time: minutes.

---

## 9. Risks and known unknowns

**Risk 1: AI confabulates setup types.** The model may name "BREAKOUT" when no real breakout exists, just to satisfy the requirement. **Mitigation:** Strict reasoning requirement (cite specific price/volume) makes confabulation harder. Also: weekly audit of setup_type → outcome mapping. If BREAKOUTs lose at 60%+, we know the AI is faking them and we tighten the prompt's BREAKOUT definition.

**Risk 2: Signal volume drops too far.** If we go below 3/day, the bot becomes operationally annoying. **Mitigation:** The "BUY (low conviction)" path is the volume valve. We can soften its score floors (55/50 → 52/48) without touching the philosophical structure.

**Risk 3: GPT-4o-mini interprets the prompt differently than we expect.** LLMs are non-deterministic. **Mitigation:** Phase 1 shadow mode catches this before it reaches production.

**Risk 4: Removing BUY BIAS over-corrects to over-conservative.** Possible the AI now refuses to BUY almost anything. **Mitigation:** The "default to WAIT" framing is intentional, but if Phase 2 shows < 2 BUYs/day for 3 days running, we add a softer encouragement back: "When all BUY requirements are clearly met, do not hesitate to BUY."

**Unknown 1: Does the AI actually use the setup_type field meaningfully or just classify everything as BREAKOUT?** Phase 1 shadow data will tell us.

**Unknown 2: Does the prompt length matter?** v1.5 is longer than v1.4 (~3,800 tokens vs ~2,400). At the prompt-cost level this is fine. At the attention level — there is some evidence very long prompts dilute focus. We'll monitor for instruction-following degradation.

---

## 10. Questions back to the expert

1. **Setup type completeness.** I added MOMENTUM_INITIATION as a fourth setup beyond your three (support bounce / breakout / continuation). Do you think this is necessary for fresh-launch Pump.fun tokens, or am I creating a junk-drawer?

2. **Position sizing tied to setup_type.** Part 8 caps SUPPORT_BOUNCE and MOMENTUM_INITIATION at HALF max even with great scores. Do you agree those setups deserve a structural conviction tax on Pump.fun, or are you indifferent?

3. **The "BUY (low conviction)" path.** This is the volume valve. Without it, prompt v1.5 might kill too many signals. With it, we accept a class of small-size, hedged-conviction trades. Is the tradeoff right?

4. **Anti-trap checklist length.** Seven items. Long enough to catch the patterns, short enough to actually be walked through. Anything you'd add or remove?

5. **MOMENTUM_INITIATION quality threshold.** I set it at Q ≥ 65. Should it be tighter (Q ≥ 75) given that fresh launches are the riskiest class?

6. **Score floors for full-conviction BUY** (Q ≥ 65, T ≥ 60). Eyeballed from the 48h data. Tighter? Looser?

If you sign off on the philosophy and the structure, I'll ship v1.5 with the rollout plan in §8. If you want to redline specific lines first, send them back marked up and I'll iterate.

— Engineer + Operator
