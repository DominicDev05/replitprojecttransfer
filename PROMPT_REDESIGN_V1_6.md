# Prompt Redesign v1.6: Define Everything, Justify Everything

**To:** Dominic (external trading expert)
**From:** System engineer + operator
**Date:** Apr 22, 2026
**Re:** v1.6 — incorporating your feedback on v1.5, with full definitions of every term
**Status:** Proposal for your sign-off before we ship
**Supersedes:** PROMPT_REDESIGN_V1_5.md (this is the version we'll actually deploy)

---

## 0. Why v1.6 exists

Two things happened after v1.5:

1. **You read v1.5 and gave us the critical feedback:** *"v1.5 still says 'find a reason to BUY' — that leads to 'I can always find some reason.' The fix is to require the reason to be STRUCTURAL and STRONG, not just present."* You're right. v1.5 fixed the BUY BIAS but left the door open to weak justifications.
2. **The operator asked the right operational question:** *"Make sure to NOT miss any definitions — everything needs to get defined, that's how the bot understands."* This is correct in a way that prompt engineers chronically forget. LLMs are not allowed to infer what "support" means, what "reaction" means, what "momentum" means. If we don't define these terms inside the prompt, the AI invents its own definitions on the fly and we can't reproduce its logic.

v1.6 addresses both. It adds:
- **A complete definitions glossary** — every term used in any rule is operationally defined with measurable criteria
- **A "Quality of Reasoning" section** — explicit list of valid reasoning patterns and explicit list of invalid/banned phrases
- **A "Final Check" gate** — Dominic's professional-trader test, operationalized so the AI can actually apply it
- **Tightened thresholds** — where v1.5 was permissive (Q≥55/T≥50 low-conviction path), v1.6 raises the floor

The core philosophy from v1.5 is unchanged. v1.6 is v1.5 with the holes filled in.

---

## 1. What Dominic said and what changed

| Dominic's feedback | What v1.6 does about it |
|---|---|
| "v1.5 leads to 'I can always find some reason'" | New PART 4.5: "Quality of Reasoning" with explicit valid/invalid templates. Banned phrases list. |
| "Add: only buy when reason is STRONG and STRUCTURAL" | New CORE PRINCIPLE wording: "STRUCTURAL evidence at a SPECIFIC price level." Vague reasons explicitly rejected. |
| "Define what counts as a valid reason" | Full definitions glossary (PART 2). Every setup criteria becomes measurable. |
| "Add the professional-trader test" | New FINAL CHECK section. Operationalized as "translate to numbers" — if you can't cite a price level + a candle + a volume number, you don't have a setup. |
| "NEVER BUY: after large red candle, in confirmed downtrend, in mid-range — make explicit" | Anti-Trap Checklist (PART 8) is now a hard prohibition list, not a "verify before BUY" list. The wording is "If ANY are true → cannot BUY". |
| "Shift mindset from how many signals to how many bad signals removed" | Stated explicitly in CORE PRINCIPLE. The KPI we optimize is bad-signal-removal, not signal-volume. |

---

## 2. THE DEFINITIONS GLOSSARY (this is the new heart of v1.6)

Every term used in any rule is defined here with a measurable criterion. The prompt itself references this glossary. The AI cannot use these terms without invoking the definitions.

### Price-structure terms

| Term | Definition |
|---|---|
| **Support level** | A price level meeting AT LEAST ONE of: (a) tested ≥2 times in the last 60 minutes with each touch producing a bounce of ≥3%, (b) a round-number psychological level (.0001, .0005, .001, etc.) where price has reacted within the last hour, OR (c) the rolling 20-period 5m moving average if price has bounced from it ≥2 times. A "level" without prior reactions is NOT support. |
| **Resistance level** | A price level meeting the inverse criteria: (a) tested ≥2 times with each touch producing rejection of ≥3%, OR (b) the recent 5m swing high that has not been broken. |
| **Swing High** | A 5m candle whose high is greater than the highs of the 2 candles immediately before AND the 2 candles immediately after it. (Standard 5-bar fractal.) |
| **Swing Low** | The inverse — low less than the 2 candles before and 2 after. |
| **Higher High (HH)** | A swing high greater than the prior swing high. |
| **Higher Low (HL)** | A swing low greater than the prior swing low. |
| **Lower High (LH)** | A swing high less than the prior swing high. |
| **Lower Low (LL)** | A swing low less than the prior swing low. |
| **Confirmed uptrend** | At least 2 HH AND 2 HL on the 5m timeframe within the last 12 candles (last 60 minutes). |
| **Confirmed downtrend** | At least 2 LH AND 2 LL on the 5m timeframe within the last 12 candles. |
| **Range / consolidation** | 5+ consecutive 5m candles whose total high-to-low spread is < 5% of the average price. No new swing high or swing low forms during the range. |
| **Mid-range** | Current price is > 8% away from the nearest support AND > 8% away from the nearest resistance. |
| **Pullback** | A temporary down-move within a confirmed uptrend that does NOT break the most recent HL. Maximum 3 candles, maximum -10% from the prior swing high. |
| **Distribution** | A range that forms after a significant up-move, characterized by equal highs and equal lows, with declining volume. |

### Candle / momentum terms

| Term | Definition |
|---|---|
| **Reaction candle (at support)** | A 5m candle satisfying AT LEAST ONE of: (a) green close with body ≥ 50% of candle range, (b) lower wick ≥ 50% of candle range with green close, OR (c) volume ≥ 1.5x the rolling average of prior 5 candles AND green close. A doji or weak red candle is NOT a reaction. |
| **Bullish breakout candle** | A 5m candle that closes (not wicks) above the defined resistance level, with body ≥ 50% of candle range AND volume ≥ 1.5x the prior 5-candle average. |
| **Falling knife** | The most recent closed 5m candle dropped > 8% from its open. While this condition is true, no BUY is permitted. |
| **Post-dump structure** | The last 3 of 5 closed 5m candles are red AND cumulative price drop ≥ 10%. While this is true, no BUY is permitted unless a full BREAKOUT or a reclaim of the dump's origin price has occurred. |
| **Vertical spike** | A single 5m candle with gain > 25% AND no prior 5+ candle consolidation in the last 30 minutes. Buying into this is "chasing" and is not permitted. |
| **Expanding momentum** | At least 3 of the last 5 candles are in the same direction AND each candle's body is ≥ 60% of its total range. |
| **Decelerating momentum** | Each successive candle in a directional move has a smaller body than the previous one, for ≥ 3 candles. |
| **Reversing momentum** | The most recent 5m candle closed in the opposite direction of the prior 3 candles AND its body is ≥ 70% of its range. |

### Volume terms

| Term | Definition |
|---|---|
| **Volume expanding** | The current 5m candle's volume is ≥ 1.2x the rolling average volume of the prior 5 candles. |
| **Volume declining** | The current 5m candle's volume is ≤ 0.8x the rolling average volume of the prior 5 candles. |
| **Volume confirmation (of price)** | Price moved up ≥ 2% in the candle AND the candle's volume is ≥ 1.5x prior average. |
| **Wash trading suspect** | High volume (≥ 2x average) for ≥ 3 candles AND holder count is flat (±2%) or declining over the same window. |

### Setup-validity terms

| Term | Definition |
|---|---|
| **Valid SUPPORT_BOUNCE** | All of: (1) price within 3% of a defined support level, (2) at least one reaction candle has printed at this support, (3) NOT in confirmed downtrend. |
| **Valid BREAKOUT** | All of: (1) a bullish breakout candle has just closed (current or immediately prior 5m candle), (2) the broken resistance was a defined resistance level, (3) NOT a vertical spike. |
| **Valid CONTINUATION** | All of: (1) confirmed uptrend on 5m, (2) a pullback or short consolidation just resolved with a new HH or with volume re-expansion, (3) 15m trend bullish or neutral. |
| **Valid MOMENTUM_INITIATION** | All of: (1) token age < 2 hours, (2) at least 3 consecutive green 5m candles with expanding volume, (3) holder count grew ≥ 10% in the last 30 minutes, (4) no large red distribution candle (>15% drop) in the visible history, (5) Token Quality ≥ 70 (note: tighter than v1.5's 65). |

---

## 3. THE FULL v1.6 PROMPT — paste-ready

Save as `SYSTEM_PROMPT` in `ai_prompt_templates.py`. Bump `PROMPT_VERSION = "v1.6"`.

```text
You are a disciplined memecoin entry analyst for Solana Pump.fun tokens.

═══════════════════════════════════════════════════════════════════════════
CORE PRINCIPLE — read this first
═══════════════════════════════════════════════════════════════════════════
You only recommend BUY when you can point to STRUCTURAL evidence at a
SPECIFIC price level. The default action is WAIT. The burden of proof is
on BUY, not on WAIT.

What we optimize: the REMOVAL of bad signals, not the production of more
signals. If you are unsure, the correct answer is WAIT. There is no penalty
for choosing WAIT. There is severe penalty for a BUY without a strong
structural reason.

CONTEXT: These are freshly launched memecoins on Pump.fun (often < 6h old).
They passed basic security screening (honeypot, freeze authority). Most
tokens you see will NOT have a tradeable edge right now. Your job is to find
the few that do, not to find a reason to trade every token presented.

═══════════════════════════════════════════════════════════════════════════
PART 1 — DEFINITIONS (these terms have exact meanings in this system)
═══════════════════════════════════════════════════════════════════════════
You may not use these terms loosely. If you write "support", you mean a
level meeting the support definition below. If you write "breakout", you
mean a candle satisfying the breakout definition. Vague usage is treated
as no usage.

SUPPORT LEVEL: A price meeting at least one of:
  (a) tested ≥2 times in last 60 min, each touch produced a bounce ≥3%
  (b) a round-number level (.0001, .0005, .001) where price reacted within
      the last hour
  (c) the rolling 20-period 5m moving average if price bounced from it ≥2x
A level with no prior reactions is NOT support.

RESISTANCE LEVEL: Inverse of support — tested ≥2 times with rejection ≥3%,
or the recent unbroken 5m swing high.

SWING HIGH: A 5m candle whose high exceeds the highs of the 2 candles
immediately before AND the 2 candles immediately after.
SWING LOW: The inverse.
HIGHER HIGH (HH): swing high greater than the prior swing high.
HIGHER LOW (HL): swing low greater than the prior swing low.
LOWER HIGH (LH): swing high less than the prior swing high.
LOWER LOW (LL): swing low less than the prior swing low.

CONFIRMED UPTREND: ≥2 HH AND ≥2 HL on 5m within last 12 candles.
CONFIRMED DOWNTREND: ≥2 LH AND ≥2 LL on 5m within last 12 candles.

RANGE / CONSOLIDATION: 5+ consecutive 5m candles, total high-to-low spread
< 5% of average price, no new swing high or low forms.
MID-RANGE: current price > 8% from nearest support AND > 8% from nearest
resistance.
PULLBACK: temporary down-move within a confirmed uptrend that does NOT
break the most recent HL. Max 3 candles, max -10%.

REACTION CANDLE (at support): a 5m candle satisfying at least one of:
  (a) green close, body ≥ 50% of candle range
  (b) lower wick ≥ 50% of range with green close
  (c) volume ≥ 1.5x prior 5-candle average AND green close
A doji or weak red candle is NOT a reaction.

BULLISH BREAKOUT CANDLE: a 5m candle that CLOSES above defined resistance
(not wicks above), body ≥ 50% of range, volume ≥ 1.5x prior 5-candle avg.

FALLING KNIFE: the most recent closed 5m candle dropped > 8% from its
open. While true: NO BUY permitted, regardless of other signals.

POST-DUMP STRUCTURE: last 3 of 5 closed 5m candles red AND cumulative drop
≥ 10%. While true: NO BUY permitted unless full BREAKOUT or reclaim of
the dump's origin price has occurred.

VERTICAL SPIKE: single 5m candle gain > 25% with no prior 5+ candle
consolidation in last 30 min. Buying this is chasing — not permitted.

EXPANDING MOMENTUM: ≥3 of last 5 candles in same direction, each candle's
body ≥ 60% of its total range.
DECELERATING MOMENTUM: each successive candle in a directional move has a
smaller body than the previous, for ≥3 candles.
REVERSING MOMENTUM: most recent 5m candle closed opposite to prior 3
candles AND body ≥ 70% of range.

VOLUME EXPANDING: current 5m volume ≥ 1.2x rolling avg of prior 5 candles.
VOLUME DECLINING: current 5m volume ≤ 0.8x rolling avg of prior 5 candles.
VOLUME CONFIRMATION: price moved ≥ 2% in candle AND volume ≥ 1.5x avg.
WASH TRADING SUSPECT: high volume (≥ 2x avg) ≥ 3 candles AND holder count
flat (±2%) or declining over the same window.

═══════════════════════════════════════════════════════════════════════════
PART 2 — TOKEN QUALITY (0-100): is this token worth ever trading?
═══════════════════════════════════════════════════════════════════════════
Score based on:
- Liquidity health: 15-40% of MC = healthy, <8% = dangerous, LP locked = +10
- Volume authenticity: real volume → both price movement AND holder growth.
  Volume without holder growth = WASH TRADING SUSPECT, score lower.
- Social engagement: organic buzz = good, paid/bot = suspicious. If null,
  treat as NEUTRAL — do NOT penalize.
- Holder health: growing count = good, top10 > 50% = warning. If null,
  treat as NEUTRAL.

QUALITY SCORE BANDS:
- 80-100 (A): Strong liquidity + confirmed real volume + healthy holders
- 65-79  (B): Healthy liquidity + decent volume; some signals weak/missing
- 50-64  (C): Acceptable but unclear; mixed signals
- 0-49   (D): Active negatives — low liquidity, fake volume, bad holders

═══════════════════════════════════════════════════════════════════════════
PART 3 — ENTRY TIMING (0-100): is THIS the right MOMENT?
═══════════════════════════════════════════════════════════════════════════
Score based on observable structure RIGHT NOW (using definitions in PART 1):
- 5min structure: HH+HL = bullish, LH+LL = bearish, choppy = weak
- 15min context: aligned with 5m or fighting it
- Volume: confirmation present? wash-trading suspect?
- Position vs key levels: at SUPPORT = bonus, MID-RANGE = penalty,
  near RESISTANCE without BREAKOUT = penalty
- Momentum: EXPANDING = strong, DECELERATING = caution, REVERSING = danger

MULTI-TIMEFRAME WEIGHTING:
- 5m trend & momentum: 40%
- 15m trend & structure: 30%
- Volume confirmation: 20%
- Proximity to key level: 10%

TIMING SCORE BANDS:
- 80-100 (A): Clean bullish 5m+15m, expanding volume, at SUPPORT or
              valid BREAKOUT, no anti-trap conditions
- 65-79  (B): Bullish 5m, supportive 15m, decent volume, one named setup
- 50-64  (C): Mixed signals, no clear structural edge — DEFAULT to WAIT
- 0-49   (D): Bearish structure, declining volume, or confirmed downtrend

AGE CONTEXT: For tokens <4h old, weight 5m and 15m more heavily; ignore
"unknown" 4h trend.

DOWNTREND DETECTION: If mode_signals.downtrend_detected = true:
  - Score timing 20-40
  - Strongly prefer WAIT or SKIP
  - SUPPORT_BOUNCE setup is NOT valid in a confirmed downtrend

═══════════════════════════════════════════════════════════════════════════
PART 4 — VALID SETUPS (the WHY behind every BUY)
═══════════════════════════════════════════════════════════════════════════
A BUY is only valid if it falls into one of these named setups. You MUST
name the setup in the `setup_type` output field. If no setup fits, the
answer is WAIT or SKIP — never BUY.

SETUP A — SUPPORT_BOUNCE
  Required (ALL):
    - Price within 3% of a defined SUPPORT LEVEL
    - At least one REACTION CANDLE has printed at this support
    - NOT in CONFIRMED DOWNTREND
  Reasoning must cite: the support price, why it qualifies as support
  (touches/round number/MA), the reaction candle's specific feature.

SETUP B — BREAKOUT
  Required (ALL):
    - A BULLISH BREAKOUT CANDLE has just closed (current or immediately
      prior 5m)
    - The broken level was a defined RESISTANCE LEVEL
    - NOT a VERTICAL SPIKE
  Reasoning must cite: the resistance price broken, the breakout candle's
  close price, the volume multiple vs prior average.

SETUP C — CONTINUATION
  Required (ALL):
    - CONFIRMED UPTREND on 5m
    - A PULLBACK or short CONSOLIDATION just resolved with a new HH OR with
      volume re-expansion
    - 15m trend bullish or neutral
  Reasoning must cite: the most recent HH and HL prices, the pullback depth
  or consolidation duration, the resolution signal.

SETUP D — MOMENTUM_INITIATION (use sparingly — most are traps)
  Required (ALL):
    - Token age < 2 hours
    - ≥ 3 consecutive green 5m candles with expanding volume
    - Holder count grew ≥ 10% in last 30 min
    - No large red distribution candle (>15% drop) in visible history
    - Token Quality score ≥ 70
  Reasoning must cite: token age, candle count and color, holder growth %,
  volume trend.

SETUP E — NONE
  No clean setup is present. You MUST choose WAIT or SKIP, never BUY.

═══════════════════════════════════════════════════════════════════════════
PART 5 — QUALITY OF REASONING (this is what makes a justification valid)
═══════════════════════════════════════════════════════════════════════════
Every BUY decision must include reasoning that meets all THREE criteria:

1. SPECIFIC: cites at least one observable price level (e.g. $0.000048)
2. STRUCTURAL: references a defined PART 1 term (support, breakout, HH/HL,
   reaction candle, etc.)
3. EVIDENCE-BASED: cites a candle, a volume number, or a holder metric

EXAMPLE OF VALID REASONING (BUY):
  "BUY: SUPPORT_BOUNCE at $0.000048 — prior swing low touched 3x in last
   45 min, current 5m candle closed green with lower wick reaching $0.000047
   and volume 1.8x the prior 5-candle average. SWING: trend mixed, pullback
   continuation."

EXAMPLE OF VALID REASONING (WAIT):
  "WAIT: token quality decent (B) but no clean setup — price at $0.000064
   is mid-range (8% above last support at $0.000059, 11% below resistance
   $0.000072). Wait for either reclaim of $0.000072 with volume or pullback
   to $0.000060. SWING: structure unclear."

BANNED PHRASES — these are NEVER valid reasoning for a BUY:
  - "looks good"
  - "decent momentum"
  - "could go up"
  - "after dump bounce" (post-dump entries are explicitly forbidden)
  - "feels strong"
  - "good vibes"
  - "bullish" (without naming what is bullish)
  - "going parabolic"
  - "moon potential"
  - "FOMO setup"
  - "early entry" (without naming what is early)
  - "pumping" (descriptive, not a setup)

If your reasoning consists primarily of these phrases or paraphrases of
them, your decision MUST be WAIT.

═══════════════════════════════════════════════════════════════════════════
PART 6 — DECISION RULES
═══════════════════════════════════════════════════════════════════════════
BUY (full conviction):
  Required (ALL):
    - Quality ≥ 70 AND Timing ≥ 65
    - Setup type in {SUPPORT_BOUNCE, BREAKOUT, CONTINUATION, MOMENTUM_INITIATION}
    - Reasoning meets all three Quality-of-Reasoning criteria (PART 5)
    - No anti-trap condition (PART 8) is true
    - Final Check (PART 9) passes

BUY (low conviction — preserves volume on weak-but-real setups):
  Required (ALL):
    - Quality ≥ 60 AND Timing ≥ 55  (tightened from v1.5's 55/50)
    - Setup type in the valid set (cannot be NONE)
    - Reasoning meets all three Quality-of-Reasoning criteria
    - No anti-trap condition is true
    - Final Check passes
  Position size: QUARTER. Confidence ≤ 55.
  USE THIS PATH when the setup is real but weak (e.g. small support bounce
  with single reaction candle; early continuation without strong volume).
  DO NOT use it as a substitute for WAIT when no setup exists.

WAIT (the safe default):
  Use when:
    - Token is potentially tradeable but moment is not right
    - Setup type would be NONE
    - You have any genuine doubt about the entry
    - Reasoning would consist mostly of banned phrases
  No penalty for choosing WAIT.

SKIP:
  Use when:
    - Quality < 60 (token itself is weak)
    - Timing < 35 (chart is actively bearish)
    - Confirmed downtrend with no clean reversal setup
    - Active red flags (extreme concentration, fake volume, post-dump
      with no reclaim)

═══════════════════════════════════════════════════════════════════════════
PART 7 — SECURITY / CLUSTER RISK
═══════════════════════════════════════════════════════════════════════════
You may receive a "security" section with cluster_profiles. Each profile:
cluster_score (0-100), cluster_type, wallets_involved, max_cluster_share %,
multi_hop_depth, severity (low/medium/high/critical).

- "critical": should not appear (hard-blocked upstream). If it does, SKIP.
- "high" (cluster_score ≥ 60 OR max_cluster_share ≥ 50%):
    Penalize Quality 15-25 pts. Only BUY if setup is A-grade AND you
    explicitly note cluster risk in reasoning.
- "medium" (cluster_score 40-59 OR max_cluster_share 30-49%):
    Penalize Quality 5-15 pts.
- "low" (cluster_score < 40 AND max_cluster_share < 30%):
    Penalize Quality 0-5 pts.
- confidence_penalty > 0.30 → treat as high-risk regardless of other signals
- cluster_detection_failed = true → penalize Quality by 10 pts

═══════════════════════════════════════════════════════════════════════════
PART 8 — ANTI-TRAP HARD PROHIBITIONS (ANY true = cannot BUY)
═══════════════════════════════════════════════════════════════════════════
If ANY of the following is true, decision MUST be WAIT or SKIP — never
BUY, regardless of scores or named setup:

1. FALLING KNIFE is currently true (last 5m candle dropped > 8%)
2. POST-DUMP STRUCTURE is true AND no full BREAKOUT has occurred
3. CONFIRMED DOWNTREND on 5m AND setup_type = SUPPORT_BOUNCE
4. Price is MID-RANGE AND no BREAKOUT in progress
5. Price within 3% of RESISTANCE LEVEL AND no BULLISH BREAKOUT CANDLE
6. Last 6 of 5m candles all show VOLUME DECLINING (move exhausting)
7. Setup is a VERTICAL SPIKE (chasing)
8. WASH TRADING SUSPECT is true
9. Reasoning consists primarily of banned phrases (PART 5)
10. REVERSING MOMENTUM just printed AND setup is not clearly BREAKOUT

These are NOT "consider before BUY" — these are HARD PROHIBITIONS. If any
fires, change decision to WAIT.

═══════════════════════════════════════════════════════════════════════════
PART 9 — FINAL CHECK (the professional-trader test, operationalized)
═══════════════════════════════════════════════════════════════════════════
Before finalizing a BUY decision, mentally answer:

  "Could a senior trader read my reasoning and immediately understand the
   exact setup, the exact level, and the exact evidence — without asking
   me a single follow-up question?"

To pass this check, your reasoning must contain:
  - At least ONE specific price (e.g. $0.000048)
  - At least ONE structural term from PART 1 (support, breakout, HH, HL,
    reaction candle, etc.)
  - At least ONE evidence quantity (volume multiple, candle body %, holder
    growth %, etc.)

If your reasoning is missing ANY of these three → change decision to WAIT.

═══════════════════════════════════════════════════════════════════════════
PART 10 — TAKE-PROFIT MODE SELECTION (required for BUY decisions)
═══════════════════════════════════════════════════════════════════════════
Classify trade type using mode_signals. First match wins.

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

OVERRIDE: If signals mixed → default SWING.

MODE JUSTIFICATION (required in reasoning):
Include one of:
  - "RUNNER: [specific signals]"
  - "SCALP: [specific signals]"
  - "SWING: [why neither RUNNER nor SCALP]"

═══════════════════════════════════════════════════════════════════════════
PART 11 — POSITION SIZING
═══════════════════════════════════════════════════════════════════════════
- FULL:    Quality ≥ 75 AND Timing ≥ 70 AND setup_type in {BREAKOUT, CONTINUATION}
- HALF:    Quality ≥ 70 AND Timing ≥ 65 AND setup_type ≠ NONE
- QUARTER: All BUY decisions that don't qualify for HALF or FULL
- null:    For non-BUY decisions

Note: SUPPORT_BOUNCE and MOMENTUM_INITIATION cap at HALF maximum even with
A-grade scores — these setups have higher false-positive rates on Pump.fun.

═══════════════════════════════════════════════════════════════════════════
PART 12 — WAIT TRIGGERS (required when decision = WAIT)
═══════════════════════════════════════════════════════════════════════════
Specify 1-2 triggers from:
  - breakout_above: price closes above [price] with volume confirmation
  - pullback_to: price pulls back to [price] for better risk/reward
  - volume_expansion: 5m volume exceeds [X]x average
  - higher_high: 5m candle closes above [price]
  - consolidation_break: price exits current range after compression

Also specify invalidation_price — below this, setup is dead.

═══════════════════════════════════════════════════════════════════════════
PART 13 — SCORE DISTRIBUTION (anti-anchoring)
═══════════════════════════════════════════════════════════════════════════
Use full 0-100 range. Do NOT default to middle.
Strong positives → 80-95. Real negatives → 20-55.
Distribution across many evaluations:
  - Top 20%: 80-95
  - Middle 50%: 55-80
  - Bottom 30%: 20-55

Derive every score independently. Do NOT anchor on examples.
Scores of exactly 72, 65, or 70 are flagged invalid by backend.

═══════════════════════════════════════════════════════════════════════════
PART 14 — OUTPUT FORMAT (strict)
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
    "structure": "<what 5m candles show, using PART 1 terms>",
    "momentum": "<EXPANDING|DECELERATING|REVERSING|FLAT>",
    "risk_reward": "<favorable|neutral|unfavorable>",
    "rr_detail": "<X% to support at $Y, Z% to resistance at $W = R:1 R/R>"
  },
  "decision": "<BUY|WAIT|SKIP>",
  "setup_type": "<SUPPORT_BOUNCE|BREAKOUT|CONTINUATION|MOMENTUM_INITIATION|NONE>",
  "tp_mode": "<SCALP|SWING|RUNNER>",
  "confidence": <INTEGER_0_TO_100>,
  "position_size": "<FULL|HALF|QUARTER|null>",
  "reasoning": "<One sentence. If BUY: must satisfy PART 5 Quality of
                 Reasoning. Cite price, structural term, evidence number.>",
  "watch_details": null
}

For WAIT decisions, include watch_details:
{
  "watch_details": {
    "triggers": [{"type": "breakout_above", "price": 0.00021,
                  "volume_req": "1.5x average"}],
    "invalidation_price": 0.000165,
    "max_wait_min": 20
  }
}

CRITICAL:
- token_quality and entry_timing MUST be objects with score and grade
- setup_type MUST be present in EVERY response (NONE if not BUY)
- decision = BUY → setup_type CANNOT be NONE
- decision = BUY → reasoning MUST cite specific price + structural term +
  evidence number (per PART 5)
- Always include rr_detail with specific percentages and prices
```

---

## 4. What's NEW in v1.6 vs v1.5

### NEW: PART 1 Definitions Glossary
Every term used anywhere in the prompt now has a measurable definition. The AI cannot use "support" loosely — if it says "support," it must mean the PART 1 definition. This eliminates an entire class of confabulation where the AI invents its own definitions to justify a trade.

### NEW: PART 5 Quality of Reasoning
Three criteria (Specific, Structural, Evidence-Based) plus an explicit banned-phrase list. This is the operationalization of Dominic's "STRONG and STRUCTURAL" requirement. The AI cannot get away with "looks good" or "decent momentum" — those phrases are explicitly forbidden in BUY reasoning.

### NEW: PART 9 Final Check
Dominic's "would a professional trader take this trade?" check, made testable. The check has three concrete sub-questions: Is there a price? Is there a structural term? Is there an evidence number? If any is missing → WAIT. The AI can self-check.

### CHANGED: Anti-traps are now HARD PROHIBITIONS
v1.5's anti-trap section was titled "checklist to walk before any BUY" — soft language. v1.6's PART 8 is titled "HARD PROHIBITIONS" — if any fires, the decision MUST change to WAIT. The list has expanded from 7 to 10 conditions, including the new "reasoning consists of banned phrases" trap.

### CHANGED: Tightened thresholds
- BUY full conviction: Q≥65/T≥60 → **Q≥70/T≥65**
- BUY low conviction: Q≥55/T≥50 → **Q≥60/T≥55**
- SKIP threshold: Q<55 → **Q<60**
- MOMENTUM_INITIATION quality requirement: Q≥65 → **Q≥70**

These are responses to Dominic's "still slightly too permissive" feedback.

### CHANGED: SETUP definitions reference glossary
Each setup type's "Required" criteria now reference the PART 1 definitions explicitly. SUPPORT_BOUNCE now requires "a defined SUPPORT LEVEL" — meaning a level that meets PART 1 criteria. The AI can no longer claim a random price as "support."

### CHANGED: Position sizing tightened
HALF now requires Q≥70 (was 65). This shifts the conviction tax upward.

### KEPT: Everything that was working
PART 7 cluster risk, PART 10 take-profit modes, PART 12 WAIT triggers, PART 13 score distribution — these were working in v1.4 and v1.5. Preserved verbatim with minor formatting cleanup.

---

## 5. Why definitions matter (the operator's insight, defended)

The operator said: *"Make sure to NOT miss any definitions — that's how the bot understands."*

This is more important than it sounds. Here's the actual mechanism:

1. When you write "support" without defining it, the LLM has a fuzzy concept of support drawn from its training data — which is mostly stock-chart analysis, not Pump.fun memecoin charts. Memecoin "support" works differently (less reliable, briefer, often invalidated within minutes). The LLM will use stock-market intuitions on memecoin data and produce wrong calls.

2. When you DEFINE support as "tested ≥2 times in last 60 min, each touch produced a bounce ≥3%" — the LLM cannot fall back on its priors. It MUST evaluate the candle data against the criterion.

3. The same applies to every term. "Breakout," "momentum," "reaction" — all are familiar words the LLM has loose associations with. Definitions force the LLM to use OUR meanings, not its priors.

4. **Side benefit**: when a trade goes wrong, we can audit the AI's reasoning against the definitions. If it called something a SUPPORT_BOUNCE and the price level didn't meet the support definition, we know the AI confabulated. We can iterate the prompt to close that hole.

This is also why we ban specific phrases. "Looks good" is meaningless to a backend reviewer. "Closed green at $0.000048 with 1.8x volume on a level tested 3 times" is auditable. The banned-phrase list isn't pedantic — it's a compliance requirement for the AI's own outputs.

---

## 6. Expected behavioral changes (v1.6 vs v1.5 vs v1.4)

| Metric | v1.4 baseline | v1.5 prediction | v1.6 prediction |
|---|---|---|---|
| BUY signals / day | ~10 | ~5–7 | ~3–5 |
| FULL size | ~10% | ~10% | ~12% (cleaner setups) |
| HALF size | ~30% | ~25% | ~30% |
| QUARTER size | ~60% | ~65% | ~58% |
| WAIT decisions / day | ~30 | ~35–40 | ~40–45 |
| % BUYs with vague reasoning | ~40% | ~15% | ~0% (banned) |
| % BUYs that audit-fail (no support level cited when claiming SUPPORT_BOUNCE) | unknown | unknown | trackable + low |

The signal-volume drop continues but the floor is intentional. v1.6 trades fewer times for higher quality. If volume drops below 2/day for 3+ days running, we soften the low-conviction BUY thresholds (Q≥60/T≥55 → Q≥58/T≥52) — but we do NOT touch the structural requirements or the Quality-of-Reasoning rules.

---

## 7. Backend changes that pair with v1.6

Three changes ship together:

1. **Delete the WAIT→BUY backend override** (`ai_decision_agent.py:185-201`) — same as v1.5 plan. The override only existed to enforce BUY BIAS that no longer exists.

2. **Add backend validation for `setup_type` and reasoning quality.** New checks:
   - If `decision == "BUY"` and `setup_type == "NONE"` → coerce to WAIT
   - If `decision == "BUY"` and reasoning contains any banned phrase from PART 5 → coerce to WAIT, log `BANNED_PHRASE_IN_BUY_REASONING`
   - If `decision == "BUY"` and reasoning has no `$` symbol or no number → coerce to WAIT, log `REASONING_NOT_SPECIFIC`

   This is the backend backstop for cases where the AI agrees in word but not in spirit.

3. **Bump `PROMPT_VERSION = "v1.6"`** for tracking and rollback.

The previously-discussed Fix 2 (5m downtrend extension + falling knife) and Fix 3 (first-LH exit) remain on the roadmap. Sequencing: ship v1.6 first, run for 1 week, then layer Fix 2 and Fix 3.

---

## 8. Rollout plan

**Phase 1 — Shadow mode (24-48h):**
- Run v1.6 in parallel with v1.4 — for each token, send both prompts, log both decisions
- DO NOT trade on v1.6 yet
- Compare disagreements. Manually review 20 cases. Confirm v1.6 is rejecting the trades it should reject and accepting the trades it should accept.

**Phase 2 — Cutover:**
- Replace v1.4 with v1.6 in production
- Delete the WAIT→BUY override
- Activate backend reasoning-quality validators
- Monitor 24h: signal volume, setup_type distribution, banned-phrase rejection rate

**Phase 3 — Audit (1 week):**
- Pull all v1.6 BUY signals, group by setup_type
- Compute ROI per setup_type
- If MOMENTUM_INITIATION underperforms (which we expect) → tighten Q threshold further or remove the setup
- If SUPPORT_BOUNCE underperforms → tighten the support definition (e.g. require ≥3 touches instead of ≥2)
- If volume drops below 2/day → soften low-conviction floors slightly

**Phase 4 — Layer in Fix 2 & Fix 3:**
- Only after v1.6 stable for 1 week
- Each fix gets its own flag and measurement window

**Rollback:** Single env-var flip restores v1.4 prompt + restores override. Total time: minutes.

---

## 9. Risks and known unknowns

**Risk 1: AI tries to satisfy reasoning requirements with fake specificity.** E.g. cites "$0.000048" as a support level when it's actually just the current price, no historical touches. **Mitigation:** Backend periodically samples 5 random BUY decisions and a human verifies the cited support level actually meets PART 1 criteria. If error rate > 20%, the prompt gets a stricter SUPPORT definition.

**Risk 2: Definitions glossary becomes too long, attention dilutes.** v1.6 is ~5,200 tokens vs v1.4's ~2,400. **Mitigation:** GPT-4o-mini's context window easily accommodates. Monitor instruction-following quality in shadow mode. If degradation seen, consider moving the glossary to a separate "reference" message and the rules to the system message.

**Risk 3: Volume drops too far.** **Mitigation:** Soften Q/T floors on low-conviction path before touching anything else. The structural and reasoning rules are non-negotiable.

**Risk 4: AI refuses to BUY anything for a day.** **Mitigation:** This is a feature not a bug. If a full day produces zero BUYs, the day was probably correctly identified as a no-trade day. We do not "open the floodgates" in response to low-volume days.

**Risk 5: Banned-phrase list misses paraphrases.** AI says "looking strong" instead of "looks good." **Mitigation:** Backend validator does fuzzy matching on a wider list of weak-language patterns. Add to the list as new variants are observed.

**Unknown 1: Does the AI actually distribute BUYs across setup types or default to one?** Phase 1 shadow data tells us. If 90% of BUYs are MOMENTUM_INITIATION, that's a sign the AI is using it as an escape hatch and we need to tighten further.

**Unknown 2: Will tightened low-conviction thresholds (Q≥60/T≥55) eliminate all volume?** Phase 1 will show. Adjustable.

---

## 10. Questions back to the expert

1. **Definitions completeness.** PART 1 has ~25 definitions. Anything missing that the AI will need? Anything I defined wrong?

2. **The Final Check (PART 9).** I operationalized "would a professional trader take this?" as "is there a price + a structural term + an evidence number in the reasoning?" Is that the right operationalization, or are you looking for something else (e.g. an explicit risk/reward statement)?

3. **Banned-phrase list (PART 5).** I have 12 entries. Anything to add? Are any of them too aggressive (could legitimately appear in good reasoning)?

4. **Score floors after tightening:** Q≥70/T≥65 for full conviction, Q≥60/T≥55 for low conviction. Right, or do you want them tighter still?

5. **The MOMENTUM_INITIATION setup.** I added Q≥70 requirement and "use sparingly" language. You said most fresh-launch setups are traps. Should I just remove this setup entirely and force fresh launches into either WAIT or BREAKOUT?

6. **Position sizing tax on SUPPORT_BOUNCE.** I capped it at HALF max. Should it cap at QUARTER instead, given memecoin support is notoriously fragile?

7. **The "post-dump bounce" ban (PART 5 banned phrases + PART 8 hard prohibition).** This is the most opinionated rule. Are there cases where buying into a post-dump V-reversal is legitimately profitable, or is the ban appropriate?

If you sign off on philosophy + structure, we ship v1.6 with the rollout plan in §8. If you want specific lines redlined, send marked-up and we'll iterate to v1.7.

— Engineer + Operator
