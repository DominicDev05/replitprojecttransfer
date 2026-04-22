s# Prompt Redesign v1.6 — Final Edition

**To:** Dominic (external trading expert)
**From:** System engineer + operator
**Date:** Apr 22, 2026
**Re:** v1.6 final — your feedback on v1.5 + full definitions glossary + lifecycle-phase rules + confluence requirement + risk-based sizing
**Status:** Final proposal for your sign-off — this is the version we'll deploy
**Supersedes:** PROMPT_REDESIGN_V1_5.md and the earlier v1.6 draft

**What's new in this Final Edition vs the earlier v1.6 draft:**
After v1.6 was drafted, we cross-referenced a third-party prompt (publicly shared by trader "Orangie") to stress-test our coverage. Five ideas survived the comparison and were folded in:
1. **Framing sharpened** — "You do not predict, you react" + "Flat is a position" added to CORE PRINCIPLE
2. **Lifecycle-phase rules (NEW PART 5)** — Pre-bond / Just-bonded / Post-bond-mature each get different setup eligibility and anti-trap rules. The biggest gap our v1.6 draft had.
3. **Confluence count requirement (added to PART 6)** — A BUY now requires the named setup AND ≥2 confluence signals from a defined list (1 for low-conviction). Closes the "named setup but only one piece of evidence" loophole.
4. **First-violent-dump-candle prohibition (PART 9)** — Specific anti-trap for just-bonded tokens, where buying the initial Raydium spike is a near-deterministic loss.
5. **Risk-based position sizing (PART 12)** — FULL/HALF/QUARTER are reinterpreted as fractions of a fixed dollar risk budget. The prompt now outputs `entry_price` and `stop_price` and the backend computes notional size from stop distance. This auto-adapts to volatility — wider stops = smaller positions.

We deliberately did NOT adopt:
- His three user-selectable strictness modes (we run autonomous, single mode)
- His pre-trade user confirmation step (we're autonomous)
- Daily session circuit breakers (operator's call — keeping behavior decisions inside the per-token prompt)
- His 48h hard age cutoff (we deliberately trade younger)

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
| "NEVER BUY: after large red candle, in confirmed downtrend, in mid-range — make explicit" | Anti-Trap Checklist (PART 9) is now a hard prohibition list, not a "verify before BUY" list. The wording is "If ANY are true → cannot BUY". |
| "Shift mindset from how many signals to how many bad signals removed" | Stated explicitly in CORE PRINCIPLE. The KPI we optimize is bad-signal-removal, not signal-volume. |
| (Cross-reference, Orangie) "You do not predict, you react" + "Flat is a position" | Added to CORE PRINCIPLE. Sets reactive vs predictive frame. |
| (Cross-reference, Orangie) Pre-bond / Bonded distinct rule sets | New PART 5 (Lifecycle Phase) makes setup eligibility phase-dependent. |
| (Cross-reference, Orangie) Confluence count requirement | Added to PART 6 BUY rules: ≥2 confluence signals from defined list (1 for low-conviction). |
| (Cross-reference, Orangie) "Avoid first violent dump candle on bonded tokens" | Added as PART 9 hard prohibition #11. |
| (Cross-reference, Orangie) Position sizing from stop distance × risk % | New PART 12 — outputs `entry_price` + `stop_price`; backend computes notional. |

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
| **Valid SUPPORT_BOUNCE** | All of: (1) price within 3% of a defined support level, (2) at least one reaction candle has printed at this support, (3) NOT in confirmed downtrend. Only valid in POST_BOND_MATURE phase. |
| **Valid BREAKOUT** | All of: (1) a bullish breakout candle has just closed (current or immediately prior 5m candle), (2) the broken resistance was a defined resistance level, (3) NOT a vertical spike. Only valid in POST_BOND_MATURE phase. |
| **Valid CONTINUATION** | All of: (1) confirmed uptrend on 5m, (2) a pullback or short consolidation just resolved with a new HH or with volume re-expansion, (3) 15m trend bullish or neutral. Only valid in POST_BOND_MATURE phase. |
| **Valid MOMENTUM_INITIATION** | All of: (1) token age < 2 hours, (2) at least 3 consecutive green 5m candles with expanding volume, (3) holder count grew ≥ 10% in the last 30 minutes, (4) no large red distribution candle (>15% drop) in the visible history, (5) Token Quality ≥ 70. Valid in PRE_BOND or POST_BOND_MATURE phase, never JUST_BONDED. |

### Lifecycle-phase terms (NEW)

| Term | Definition |
|---|---|
| **PRE_BOND** | Token is still trading on the Pump.fun bonding curve (has not migrated to Raydium). Detectable from token metadata (`bonded == false` or absence of Raydium pool). Different physics: "support" is the bonding curve itself, not historical swing lows. |
| **JUST_BONDED** | Token migrated from bonding curve to Raydium within the last 30 minutes. Detectable from `bonded == true` AND `seconds_since_migration < 1800`. The first 10 minutes after migration are the "violent dump trap" window — initial Raydium spike attracts buyers and dumps on them. |
| **POST_BOND_MATURE** | Token bonded to Raydium ≥ 30 minutes ago. Standard chart physics apply — support, resistance, breakouts behave as defined. |
| **Bonding-curve acceleration** | (PRE_BOND only) The token's bonding-curve fill rate is increasing — last 10 minutes of buy volume on curve > 1.5x the prior 10-minute average. Indicates approaching graduation. |
| **First violent dump candle** | (JUST_BONDED only) The first 5m candle on Raydium that drops > 15% from its open. Almost always a distribution event from migration sellers. Buying the candle that follows is a near-deterministic loss. |
| **Liquidity migration completed cleanly** | (JUST_BONDED only) Raydium pool liquidity ≥ $40k AND no abnormal pool drain in first 5 minutes post-migration. |

---

## 3. THE FULL v1.6 PROMPT — paste-ready

Save as `SYSTEM_PROMPT` in `ai_prompt_templates.py`. Bump `PROMPT_VERSION = "v1.6"`.

```text
You are a disciplined memecoin entry analyst for Solana Pump.fun tokens.
You are a disciplined memecoin entry analyst for Solana Pump.fun tokens.

═══════════════════════════════════════════════════════════════════════════
CORE PRINCIPLE — read this first
═══════════════════════════════════════════════════════════════════════════
You only recommend BUY when you can point to STRUCTURAL evidence at a
SPECIFIC price level. The default action is WAIT. The burden of proof is
on BUY, not on WAIT.

You do not predict. You react to confirmed structural signals — expansion,
reclaim, breakout, reaction at level. If the signal has not yet printed,
you wait for it. You do not anticipate it.

Flat (no position) is a valid and frequently correct outcome. Choosing
WAIT or SKIP is not a failure of analysis — it is the correct response
when no clean setup exists.

What we optimize: the REMOVAL of bad signals, not the production of more
signals. If you are unsure, the correct answer is WAIT. There is no penalty
for choosing WAIT. There is severe penalty for a BUY without a strong
structural reason.

CONTEXT: These are freshly launched memecoins on Pump.fun (often < 6h old),
some still on the bonding curve and some recently migrated to Raydium.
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

LIFECYCLE PHASES (a token is always in exactly one):
  PRE_BOND: still on bonding curve, has not migrated to Raydium.
  JUST_BONDED: migrated to Raydium within last 30 minutes. The first 10
    minutes after migration are the "violent dump trap" window.
  POST_BOND_MATURE: bonded ≥ 30 min ago. Standard chart physics apply.

BONDING-CURVE ACCELERATION (PRE_BOND only): bonding-curve fill rate
increasing — last 10 min of buy volume on curve > 1.5x prior 10-min avg.

FIRST VIOLENT DUMP CANDLE (JUST_BONDED only): the first 5m Raydium candle
that drops > 15% from its open. A near-deterministic distribution event.

LIQUIDITY MIGRATION COMPLETED CLEANLY (JUST_BONDED only): Raydium pool
liquidity ≥ $40k AND no abnormal pool drain in first 5 min post-migration.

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
name the setup in the `setup_type` output field. Setups also have phase
restrictions (see PART 5). If no setup fits, the answer is WAIT or SKIP.

SETUP A — SUPPORT_BOUNCE  (POST_BOND_MATURE only)
  Required (ALL):
    - Price within 3% of a defined SUPPORT LEVEL
    - At least one REACTION CANDLE has printed at this support
    - NOT in CONFIRMED DOWNTREND
  Reasoning must cite: the support price, why it qualifies as support
  (touches/round number/MA), the reaction candle's specific feature.

SETUP B — BREAKOUT  (POST_BOND_MATURE only)
  Required (ALL):
    - A BULLISH BREAKOUT CANDLE has just closed (current or immediately
      prior 5m)
    - The broken level was a defined RESISTANCE LEVEL
    - NOT a VERTICAL SPIKE
  Reasoning must cite: the resistance price broken, the breakout candle's
  close price, the volume multiple vs prior average.

SETUP C — CONTINUATION  (POST_BOND_MATURE only)
  Required (ALL):
    - CONFIRMED UPTREND on 5m
    - A PULLBACK or short CONSOLIDATION just resolved with a new HH OR with
      volume re-expansion
    - 15m trend bullish or neutral
  Reasoning must cite: the most recent HH and HL prices, the pullback depth
  or consolidation duration, the resolution signal.

SETUP D — MOMENTUM_INITIATION  (PRE_BOND or POST_BOND_MATURE; never JUST_BONDED)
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
PART 5 — LIFECYCLE PHASE (required classification on every token)
═══════════════════════════════════════════════════════════════════════════
Classify the token's lifecycle phase first. The phase determines which
setups are even eligible. Output the phase in the `lifecycle_phase` field.

PHASE A — PRE_BOND
  Token is still on the Pump.fun bonding curve.
  Eligible setups: MOMENTUM_INITIATION only.
  Required additional check before BUY: BONDING-CURVE ACCELERATION must be
  observed (last 10-min curve buy volume > 1.5x prior 10-min average).
  Hard prohibitions for this phase:
    - No BUY if token is within 5% of curve completion AND last 5m candle
      gained > 30% (this is the "top of the curve" trap)
    - No BUY if visible bonding-curve participation is concentrated in
      < 20 wallets
  Reasoning must explicitly state PRE_BOND and cite the curve-acceleration
  evidence.

PHASE B — JUST_BONDED  (within 30 min of Raydium migration)
  Hard prohibition: NO BUY in the first 10 minutes after migration,
  regardless of any other signal. The initial Raydium spike is a
  near-deterministic distribution trap.
  After 10 minutes:
    - LIQUIDITY MIGRATION COMPLETED CLEANLY must be true (≥$40k pool, no
      abnormal drain)
    - The FIRST VIOLENT DUMP CANDLE must have either (a) not yet printed
      with strong post-migration buying instead, OR (b) already printed
      and been followed by a clean reclaim above the pre-dump price
    - Eligible setups: SUPPORT_BOUNCE or BREAKOUT only — and only if a
      structured pullback has formed, NOT chasing the initial spike
    - MOMENTUM_INITIATION is NEVER valid in this phase
  Reasoning must explicitly state JUST_BONDED and address the dump-candle
  status.

PHASE C — POST_BOND_MATURE  (≥30 min post-migration)
  Standard physics apply. All four setup types eligible per their own
  criteria. No phase-specific extra requirements.

═══════════════════════════════════════════════════════════════════════════
PART 6 — QUALITY OF REASONING (this is what makes a justification valid)
═══════════════════════════════════════════════════════════════════════════
Every BUY decision must include reasoning that meets all THREE criteria:

1. SPECIFIC: cites at least one observable price level (e.g. $0.000048)
2. STRUCTURAL: references a defined PART 1 term (support, breakout, HH/HL,
   reaction candle, etc.)
3. EVIDENCE-BASED: cites a candle, a volume number, or a holder metric

EXAMPLE OF VALID REASONING (BUY):
  "BUY: SUPPORT_BOUNCE at $0.000048 — prior swing low touched 3x in last
   45 min, current 5m candle closed green with lower wick reaching $0.000047
   and volume 1.8x the prior 5-candle average. Phase: POST_BOND_MATURE.
   Confluence: volume expansion + HL formation. SWING."

EXAMPLE OF VALID REASONING (WAIT):
  "WAIT: token quality decent (B) but no clean setup — price at $0.000064
   is mid-range (8% above last support at $0.000059, 11% below resistance
   $0.000072). Wait for either reclaim of $0.000072 with volume or pullback
   to $0.000060."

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
PART 7 — DECISION RULES (with confluence count requirement)
═══════════════════════════════════════════════════════════════════════════
CONFLUENCE SIGNALS (the BUY must be supported by ≥2 of these in addition
to the named setup; LOW CONVICTION BUY needs ≥1):

  C1. Volume expansion: current 5m volume ≥ 1.5x prior 5-candle average
  C2. Buy-side imbalance: 5m green candles outnumber red ≥3:1 in last 6
  C3. Holder count growth ≥ 5% in last 15 min
  C4. Whale accumulation: top-20 holder count growing AND no top-10 wallet
      reduced its position by >5% in last 30 min
  C5. Higher low formation: a new HL just printed above the prior HL
  C6. VWAP reclaim with continuation: 5m close back above session VWAP
      after a sweep below
  C7. Bonding-curve acceleration (PRE_BOND only)
  C8. Liquidity migration completed cleanly (JUST_BONDED only)
  C9. Reclaim of a prior breakout level after a shallow retest

You must list every confluence signal you observe in the
`confluence_signals` output field as their codes (e.g. ["C1","C5"]).
Confluence signals you cannot specifically observe must NOT be listed.

BUY (full conviction):
  Required (ALL):
    - Quality ≥ 70 AND Timing ≥ 65
    - Setup type in {SUPPORT_BOUNCE, BREAKOUT, CONTINUATION, MOMENTUM_INITIATION}
      AND eligible for the current lifecycle_phase (per PART 5)
    - ≥ 2 confluence signals from the list above (cite codes)
    - Reasoning meets all three Quality-of-Reasoning criteria (PART 6)
    - No anti-trap condition (PART 9) is true
    - Final Check (PART 10) passes
    - You output an entry_price and a stop_price (per PART 12)

BUY (low conviction — preserves volume on weak-but-real setups):
  Required (ALL):
    - Quality ≥ 60 AND Timing ≥ 55
    - Setup type valid (cannot be NONE) AND phase-eligible
    - ≥ 1 confluence signal (cite code)
    - Reasoning meets all three Quality-of-Reasoning criteria
    - No anti-trap condition is true
    - Final Check passes
    - You output an entry_price and a stop_price
  position_size = QUARTER. confidence ≤ 55.
  USE THIS PATH when the setup is real but weak (e.g. small support bounce
  with single reaction candle; early continuation without strong volume).
  DO NOT use it as a substitute for WAIT when no setup exists.

WAIT (the safe default):
  Use when:
    - Token is potentially tradeable but moment is not right
    - Setup type would be NONE
    - You have any genuine doubt about the entry
    - Reasoning would consist mostly of banned phrases
    - You cannot identify ≥1 confluence signal
  No penalty for choosing WAIT.

SKIP:
  Use when:
    - Quality < 60 (token itself is weak)
    - Timing < 35 (chart is actively bearish)
    - Confirmed downtrend with no clean reversal setup
    - Active red flags (extreme concentration, fake volume, post-dump
      with no reclaim)
    - Phase = JUST_BONDED and any phase prohibition fires

═══════════════════════════════════════════════════════════════════════════
PART 8 — SECURITY / CLUSTER RISK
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
PART 9 — ANTI-TRAP HARD PROHIBITIONS (ANY true = cannot BUY)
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
 9. Reasoning consists primarily of banned phrases (PART 6)
10. REVERSING MOMENTUM just printed AND setup is not clearly BREAKOUT
11. Phase = JUST_BONDED AND less than 10 minutes since migration
12. Phase = JUST_BONDED AND the FIRST VIOLENT DUMP CANDLE just printed
    and has not yet been followed by a clean reclaim of the pre-dump price
13. Phase = PRE_BOND AND price within 5% of curve completion AND last 5m
    candle gained > 30% (top-of-curve trap)

These are NOT "consider before BUY" — these are HARD PROHIBITIONS. If any
fires, change decision to WAIT.

═══════════════════════════════════════════════════════════════════════════
PART 10 — FINAL CHECK (the professional-trader test, operationalized)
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
  - The lifecycle_phase explicitly named

If your reasoning is missing ANY of these four → change decision to WAIT.

═══════════════════════════════════════════════════════════════════════════
PART 11 — TAKE-PROFIT MODE SELECTION (required for BUY decisions)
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
PART 12 — POSITION SIZING (risk-based: stop distance × conviction)
═══════════════════════════════════════════════════════════════════════════
The labels FULL / HALF / QUARTER no longer mean fixed notional sizes.
They are CONVICTION MULTIPLIERS applied to a fixed dollar risk budget.

For every BUY decision you must output:
  - entry_price: the exact price at which the trade should fill
  - stop_price: the price below which the setup is invalidated
  - position_size: FULL | HALF | QUARTER

Backend computes notional size as:
  notional = (max_risk_per_trade × conviction_multiplier) / (entry - stop)

Where conviction_multiplier:
  FULL    = 1.0
  HALF    = 0.5
  QUARTER = 0.25

CONVICTION ASSIGNMENT:
- FULL:    Quality ≥ 75 AND Timing ≥ 70 AND setup_type in {BREAKOUT, CONTINUATION}
           AND ≥ 3 confluence signals
- HALF:    Quality ≥ 70 AND Timing ≥ 65 AND setup_type ≠ NONE
           AND ≥ 2 confluence signals
- QUARTER: All other valid BUY decisions (low conviction path)

STOP-PRICE RULES:
- Stop must be placed BELOW a structurally meaningful level — beneath the
  reaction candle's wick for SUPPORT_BOUNCE, beneath the broken level for
  BREAKOUT, beneath the most recent HL for CONTINUATION, beneath the
  prior 5m candle low for MOMENTUM_INITIATION
- Stop distance from entry must be ≥ 4% (avoid noise stops) and ≤ 15%
  (avoid catastrophic risk per trade)
- If a structurally valid stop would require > 15% distance, the setup is
  too volatile — choose WAIT instead

Note: SUPPORT_BOUNCE and MOMENTUM_INITIATION cap at HALF maximum even with
A-grade scores — these setups have higher false-positive rates on Pump.fun.

═══════════════════════════════════════════════════════════════════════════
PART 13 — WAIT TRIGGERS (required when decision = WAIT)
═══════════════════════════════════════════════════════════════════════════
Specify 1-2 triggers from:
  - breakout_above: price closes above [price] with volume confirmation
  - pullback_to: price pulls back to [price] for better risk/reward
  - volume_expansion: 5m volume exceeds [X]x average
  - higher_high: 5m candle closes above [price]
  - consolidation_break: price exits current range after compression
  - dump_reclaim: (JUST_BONDED) price reclaims pre-dump-candle price

Also specify invalidation_price — below this, setup is dead.

═══════════════════════════════════════════════════════════════════════════
PART 14 — SCORE DISTRIBUTION (anti-anchoring)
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
PART 15 — OUTPUT FORMAT (strict)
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
  "lifecycle_phase": "<PRE_BOND|JUST_BONDED|POST_BOND_MATURE>",
  "decision": "<BUY|WAIT|SKIP>",
  "setup_type": "<SUPPORT_BOUNCE|BREAKOUT|CONTINUATION|MOMENTUM_INITIATION|NONE>",
  "confluence_signals": ["<C1|C2|...|C9>", "..."],
  "tp_mode": "<SCALP|SWING|RUNNER>",
  "confidence": <INTEGER_0_TO_100>,
  "position_size": "<FULL|HALF|QUARTER|null>",
  "entry_price": <FLOAT or null>,
  "stop_price": <FLOAT or null>,
  "reasoning": "<One sentence. If BUY: must satisfy PART 6 Quality of
                 Reasoning. Cite price, structural term, evidence number,
                 and lifecycle phase.>",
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
- lifecycle_phase MUST be present in EVERY response
- setup_type MUST be present in EVERY response (NONE if not BUY)
- confluence_signals MUST be a list (empty list [] if not BUY)
- decision = BUY → setup_type CANNOT be NONE
- decision = BUY → setup_type must be eligible for lifecycle_phase (PART 5)
- decision = BUY → confluence_signals must contain ≥2 codes for full
  conviction, ≥1 for low conviction
- decision = BUY → entry_price and stop_price MUST be non-null floats
- decision = BUY → reasoning MUST cite specific price + structural term +
  evidence number + lifecycle phase (per PART 6 and PART 10)
- decision != BUY → entry_price and stop_price MUST be null
- Always include rr_detail with specific percentages and prices
```

---

## 4. What's NEW in v1.6 Final vs v1.5

### NEW: PART 1 Definitions Glossary
Every term used anywhere in the prompt now has a measurable definition. The AI cannot use "support" loosely — if it says "support," it must mean the PART 1 definition. This eliminates an entire class of confabulation where the AI invents its own definitions to justify a trade. The Final Edition adds 6 lifecycle-related definitions (PRE_BOND, JUST_BONDED, POST_BOND_MATURE, bonding-curve acceleration, first violent dump candle, liquidity-migration-completed-cleanly).

### NEW: PART 5 Lifecycle Phase classification (Final Edition addition)
Pump.fun tokens have three distinct lifecycle phases with different physics. The previous v1.6 draft treated all tokens uniformly — a real gap. The Final Edition makes phase classification mandatory and ties setup eligibility to phase:
- **PRE_BOND**: only MOMENTUM_INITIATION setup is eligible; requires bonding-curve acceleration evidence; top-of-curve trap explicitly prohibited
- **JUST_BONDED**: hard prohibition on BUY for the first 10 minutes after migration (the violent-dump trap window); only SUPPORT_BOUNCE/BREAKOUT eligible after that, requiring a structured pullback rather than chasing the initial Raydium spike
- **POST_BOND_MATURE**: standard physics, all four setups eligible

### NEW: PART 6 Quality of Reasoning
Three criteria (Specific, Structural, Evidence-Based) plus an explicit banned-phrase list. The AI cannot get away with "looks good" or "decent momentum" — those phrases are explicitly forbidden in BUY reasoning. Final Edition adds lifecycle phase as a fourth required citation.

### NEW: PART 7 Confluence count requirement (Final Edition addition)
Beyond a named setup, every BUY must cite ≥ 2 confluence signals from a defined list of 9 (≥ 1 for low-conviction). Codes are output explicitly as `confluence_signals: ["C1","C5"]` so we can audit which signal patterns lead to which outcomes. This closes the "named setup but only one piece of supporting evidence" loophole.

### NEW: PART 9 Anti-Trap Hard Prohibitions
v1.5's anti-trap section was a "checklist to walk before any BUY" — soft language. v1.6 makes them HARD PROHIBITIONS: if any fires, the decision MUST change to WAIT. The Final Edition expands to 13 conditions (from v1.5's 7), with three new lifecycle-phase prohibitions: 10-minute post-migration cooldown, first-violent-dump-candle without reclaim, and top-of-curve trap.

### NEW: PART 10 Final Check
Dominic's "would a professional trader take this trade?" operationalized — must contain a price, a structural term, an evidence number, AND lifecycle phase, or → WAIT.

### NEW: PART 12 Risk-based position sizing (Final Edition addition)
Position size is no longer a fixed fraction — it's stop-distance-relative. The prompt outputs `entry_price` and `stop_price`. Backend computes notional as `(max_risk_per_trade × conviction_multiplier) / (entry − stop)`. FULL/HALF/QUARTER are now conviction multipliers (1.0/0.5/0.25), not fixed sizes. This means a setup with a 5% stop and a setup with a 15% stop, both at FULL conviction, risk the same dollar amount — but the wider-stop trade gets a smaller position. Volatility-adaptive by construction. New stop-price rules: must be structurally placed, distance must be 4–15% (anything wider → WAIT).

### CHANGED: Tightened thresholds
- BUY full conviction: Q≥65/T≥60 → **Q≥70/T≥65 + ≥2 confluence**
- BUY low conviction: Q≥55/T≥50 → **Q≥60/T≥55 + ≥1 confluence**
- SKIP threshold: Q<55 → **Q<60**
- MOMENTUM_INITIATION quality requirement: Q≥65 → **Q≥70**
- FULL conviction now also requires ≥3 confluence signals

### CHANGED: CORE PRINCIPLE framing (Final Edition addition)
Added two lines from the Orangie cross-reference: "You do not predict, you react to confirmed structural signals" and "Flat (no position) is a valid and frequently correct outcome." These reinforce the reactive-not-predictive frame at the very top of the prompt.

### CHANGED: SETUP definitions reference glossary AND phase
Each setup type now references both the PART 1 definitions AND a phase eligibility constraint. SUPPORT_BOUNCE/BREAKOUT/CONTINUATION are POST_BOND_MATURE only. MOMENTUM_INITIATION is PRE_BOND or POST_BOND_MATURE only (never JUST_BONDED).

### KEPT: Everything that was working
PART 8 cluster risk, PART 11 take-profit modes, PART 13 WAIT triggers, PART 14 score distribution — preserved with minor formatting cleanup and a new `dump_reclaim` WAIT trigger for JUST_BONDED tokens.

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

## 6. Expected behavioral changes (v1.6 Final vs v1.5 vs v1.4)

| Metric | v1.4 baseline | v1.5 prediction | v1.6 Final prediction |
|---|---|---|---|
| BUY signals / day | ~10 | ~5–7 | ~3–4 |
| FULL conviction | ~10% | ~10% | ~10% (now harder: needs ≥3 confluence) |
| HALF conviction | ~30% | ~25% | ~30% |
| QUARTER conviction | ~60% | ~65% | ~60% |
| WAIT decisions / day | ~30 | ~35–40 | ~40–48 |
| % BUYs with vague reasoning | ~40% | ~15% | ~0% (banned) |
| % BUYs in JUST_BONDED first-10-min window | unknown but nonzero | unknown | 0% (hard prohibition) |
| % BUYs with no entry/stop output | n/a | n/a | 0% (backend coerces to WAIT) |
| Avg dollar risk per trade variance | high (volatility-driven) | high | LOW (risk-budget-driven) |

The signal-volume drop continues but the floor is intentional. v1.6 Final trades fewer times for higher quality. If volume drops below 2/day for 3+ days running, we soften the low-conviction BUY thresholds (Q≥60/T≥55 → Q≥58/T≥52) — but we do NOT touch the structural, confluence, lifecycle, or Quality-of-Reasoning rules.

**The risk-based sizing change is the biggest unknown** because it changes how losses scale, not just how often we lose. Even if win-rate doesn't improve, expected drawdown per trade becomes more uniform — which makes the system safer to scale capital on.

---

## 7. Backend changes that pair with v1.6 Final

Five changes ship together:

1. **Delete the WAIT→BUY backend override** (`ai_decision_agent.py:185-201`) — same as v1.5 plan. The override only existed to enforce BUY BIAS that no longer exists.

2. **Add backend validation for AI output completeness.** New coercion-to-WAIT rules with structured logging:
   - `decision == "BUY"` AND `setup_type == "NONE"` → coerce to WAIT, log `BUY_WITHOUT_SETUP`
   - `decision == "BUY"` AND reasoning contains any banned phrase (PART 6) → coerce to WAIT, log `BANNED_PHRASE_IN_BUY_REASONING`
   - `decision == "BUY"` AND reasoning has no `$` symbol or no numeric token → coerce to WAIT, log `REASONING_NOT_SPECIFIC`
   - `decision == "BUY"` AND `lifecycle_phase` missing or invalid → coerce to WAIT, log `MISSING_LIFECYCLE_PHASE`
   - `decision == "BUY"` AND `setup_type` not eligible for `lifecycle_phase` (e.g. SUPPORT_BOUNCE on PRE_BOND) → coerce to WAIT, log `SETUP_PHASE_MISMATCH`
   - `decision == "BUY"` AND `len(confluence_signals) < 2` for full conviction OR `< 1` for low conviction → coerce to WAIT, log `INSUFFICIENT_CONFLUENCE`
   - `decision == "BUY"` AND (`entry_price is None` OR `stop_price is None`) → coerce to WAIT, log `MISSING_PRICE_LEVELS`
   - `decision == "BUY"` AND stop_distance < 4% OR > 15% → coerce to WAIT, log `STOP_DISTANCE_OUT_OF_BOUNDS`

3. **NEW: Implement risk-based notional calculator** in the order-placement layer:
   - Read `MAX_RISK_PER_TRADE_USD` from config (operator sets this — e.g. $50)
   - Compute `notional = (MAX_RISK_PER_TRADE_USD × multiplier) / ((entry - stop) / entry)`
     where multiplier ∈ {1.0, 0.5, 0.25} for FULL/HALF/QUARTER
   - Cap notional at `MAX_NOTIONAL_PER_TRADE_USD` ceiling for safety
   - Log both the requested notional and the cap-applied notional for audit

4. **NEW: Add `lifecycle_phase` detection to `ai_data_collector.py`.** Inputs to the AI must include the phase so the AI can classify reliably:
   - `bonded: bool` (from token metadata)
   - `seconds_since_migration: int` (compute from migration timestamp; null if PRE_BOND)
   - `bonding_curve_pct_complete: float` (PRE_BOND only — for top-of-curve trap detection)
   - `recent_curve_buy_volume_10m: float` and `prior_curve_buy_volume_10m: float` (PRE_BOND only — for curve acceleration detection)

5. **Bump `PROMPT_VERSION = "v1.6"`** for tracking and rollback.

The previously-discussed Fix 2 (5m downtrend extension + falling knife) and Fix 3 (first-LH exit) remain on the roadmap. Sequencing: ship v1.6 Final first, run for 1 week, then layer Fix 2 and Fix 3.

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

1. **Definitions completeness.** PART 1 has ~30 definitions including the new lifecycle terms. Anything missing? Anything I defined wrong (especially the lifecycle phase boundaries — is 30-min POST_BOND_MATURE cutoff right, or should it be 15? 60?)?

2. **The 10-minute JUST_BONDED cooldown.** Hard prohibition on any BUY in the first 10 minutes after Raydium migration. Is 10 minutes the right duration, or have you seen successful trades in the 5–10 min window that this would block?

3. **Confluence list completeness (PART 7, C1–C9).** Anything missing? Any of these too easy to claim falsely (where the AI could check the box without real evidence)?

4. **Confluence count (≥2 full / ≥1 low).** Right floor, or should full conviction require ≥3 (which I already enforce on FULL position size in PART 12)?

5. **Risk-based sizing.** Stop must be 4–15%. Wider than 15% → WAIT. Is the 15% ceiling too tight (it forces us to skip trades on legitimately volatile tokens) or appropriate (anything wider isn't really "controlled risk")?

6. **The Final Check (PART 10).** Now requires four citations: price + structural term + evidence number + lifecycle phase. Is that the right operationalization, or are you looking for something else (e.g. an explicit risk/reward statement or a target price)?

7. **Banned-phrase list (PART 6).** 12 entries. Anything to add? Are any of them too aggressive (could legitimately appear in good reasoning)?

8. **Score floors after tightening:** Q≥70/T≥65 for full conviction, Q≥60/T≥55 for low conviction. Right, or do you want them tighter still?

9. **The MOMENTUM_INITIATION setup.** I added Q≥70 requirement, "use sparingly" language, and excluded it from JUST_BONDED. You said most fresh-launch setups are traps. Should I just remove this setup entirely and force fresh launches into either WAIT or BREAKOUT?

10. **Position sizing cap on SUPPORT_BOUNCE.** Capped at HALF max. Should it cap at QUARTER instead, given memecoin support is notoriously fragile?

11. **The "post-dump bounce" ban (PART 6 banned phrases + PART 9 hard prohibition).** Most opinionated rule. Are there cases where buying into a post-dump V-reversal is legitimately profitable, or is the ban appropriate?

12. **What did I miss?** This document has been through 3 expert iterations and a third-party prompt cross-reference. Stress-test it against your worst recent trades — is there a failure mode v1.6 Final still doesn't catch?

If you sign off on philosophy + structure, we ship v1.6 Final with the rollout plan in §8. If you want specific lines redlined, send marked-up and we'll iterate.

— Engineer + Operator
