# Expert Review Part 2 — Old Ladder System, SCALP Purpose, Runner-vs-Swing Classification
**Date:** April 17, 2026
**Author:** System Architect (post-investigation, code-verified)
**Scope:** Three questions: (1) find the old chart/ladder system in the code, (2) define SCALP/SWING/RUNNER and assess if SCALP is needed, (3) fact-check the worry about AI being smart enough to differentiate at entry.

---

## 1) The Old Ladder System — Found, but with a Twist

You said: *"We used to have a system based on the chart, called ladder. We changed it into the current fixed style."*

**Verdict after reading the code: half right.** I found three "old ladder" systems still living in the codebase. They are **per-token adaptive** (not fixed like the current SWING ladder), but **none of them were truly chart-based** (none of them read support/resistance from the chart). They were data-driven by market cap, security score, signal type, and learned patterns.

They are still in the code. They are **bypassed** when `USE_AI_AGENT=true` (current setting). Here is what they do, exactly:

### System A — `enhanced_target_calculator.py` (the "MC-tier ladder")
**File:** `enhanced_target_calculator.py` (197 lines, fully intact, not deleted)
**Function:** `calculate_enhanced_targets(token_data)`

**Logic (lines 88-105):** Picks a base ROI multiplier range based on **current market cap tier**:
```
MC < $50K   → base 5.0x to 10.0x   (very small cap, biggest upside)
MC < $200K  → base 3.0x to 8.0x    (small cap)
MC < $1M    → base 2.0x to 5.0x    (medium cap)
MC > $1M    → base 1.5x to 3.0x    (large cap, capped upside)
```

**Then adjusted (lines 107-152):** by three factors:
- **Security score**: +20% multiplier if security ≥75, -50% if security ≤25
- **Social score**: ±40% adjustment based on social score deviation from 50
- **Age bonus**: +15% if token is <6 hours old (newer = more upside)

**Output:** A pair of `min_target_market_cap` and `max_target_market_cap`, and a single `take_profit_target` set at 60% of the way to max. Plus a fixed -20% stop loss.

**Honest assessment of this system:**
- It IS adaptive per-token (not fixed) — small caps get bigger targets, big caps get smaller ones. That's good.
- It is NOT chart-based — it never looks at resistance levels, never reads candles. It's pure metadata math.
- It produces ONE target market cap, not a multi-step ladder. So calling it a "ladder" is generous.
- It is **abandoned** in the current pipeline. Nothing imports it from the AI agent path. Only the legacy `token_tracker_72h.py` still calls it (for 72h passive tracking, not for live signals).

### System B — `exit_strategy_ai_learning.py` (the "learning ladder")
**File:** `exit_strategy_ai_learning.py:415-452`
**Function:** `get_ai_adjusted_take_profit_levels(token_data)` — explicitly marked **DEPRECATED** (line 418: "This method is being deprecated in favor of dynamic AI decisions")

**Logic:**
```python
base_multipliers = [3.0, 5.0, 8.0]   # +200%, +400%, +700% targets

for each base multiplier:
    if opportunity_score > 0.8:    multiplier *= 1.5 (raise TP2/TP3 more)
    elif opportunity_score < 0.3:  multiplier *= 0.8 (lower targets)
    if timing_confidence > 0.7:    multiplier *= 1.2
    elif timing_confidence < 0.4:  multiplier *= 0.9

→ Returns adjusted ladder, e.g. [3.6, 6.0, 9.6] for high-quality setup
```

**Plus** a separate `should_hold_for_bigger_gains` decision (line 454+): looks at "similar_outcomes" from learning history and decides whether to skip the next TP and hold. **This is the closest thing we ever had to true adaptive exits** — it used past trade outcomes to decide whether to take profit or hold.

**Honest assessment:**
- This is the most sophisticated of the three. It uses learning data, not just static metrics.
- Still NOT chart-based — `opportunity_score` is computed from token metadata (security, social, MC), not chart structure.
- Marked DEPRECATED in code comments. The comment says "deprecated in favor of dynamic AI decisions" — but the "dynamic AI decisions" that replaced it are the **fixed** SWING ladder. So we replaced an adaptive (but non-chart) system with a fixed system. **That's a regression.**

### System C — `start_bot.py:3034-3043` (the "signal-type ladder")
**Logic (in the legacy LEARNING signal pipeline, bypassed when AI agent is on):**
```python
if signal_type in ['SNIPER', 'HIGH_CONVICTION']:
    multipliers = [1.5, 2.0, 3.0]  # +50/+100/+200% — Aggressive
elif signal_type == 'EARLY_ENTRY':
    multipliers = [1.3, 1.8, 2.5]  # +30/+80/+150% — Moderate
else:  # LEARNING signals
    multipliers = [1.3, 1.5, 2.0]  # +30/+50/+100% — Conservative
```

These multipliers are **price multipliers** (1.5x = +50% ROI), passed into `start_monitoring_token(take_profit_multipliers=multipliers)`. Then `token_monitoring_manager.py:2768` checks if `ai_adjusted_multipliers` are available — if yes, override; if no, use these defaults.

**Honest assessment:**
- This is THREE fixed ladders chosen by signal class. Better than ONE fixed ladder (current SWING) because the class can be matched to expected behaviour.
- Still NOT chart-based.
- The intent was good: SNIPER signals (high-conviction early entries) get aggressive targets; LEARNING signals (lower confidence) get conservative ones. **This is essentially what SCALP/SWING/RUNNER tries to do today, but worse, because the class is determined by signal pipeline, not by chart structure.**

### Summary table — all four systems side by side

| System | Where | Adaptive? | Chart-based? | Status |
|---|---|---|---|---|
| **A — MC-tier calculator** | `enhanced_target_calculator.py` | Yes (by MC + security + social + age) | No | Abandoned on AI path; used by 72h tracker only |
| **B — Learning ladder** | `exit_strategy_ai_learning.py:415` | Yes (by learning data) | No | **Deprecated** (per code comment) |
| **C — Signal-type ladder** | `start_bot.py:3034` | Yes (by signal class) | No | Bypassed when `USE_AI_AGENT=true` |
| **D — Current SWING/SCALP/RUNNER** | `layered_exit_system.py:474` | **No (fully fixed)** | No | **Live** |

**The hard truth: no version of this codebase has ever had a true chart-based TP system.** The "old ladder" you remember is one of A/B/C — they are per-token adaptive but not chart-aware. The current system D is a *regression* from B because it removed the adaptivity without adding chart awareness.

**This is exactly why my proposal in Part 1 (chart-anchored TPs) is genuinely new** — not a return to an old system. It would be the first time the bot actually reads support/resistance levels for exits.

### Should we evaluate System B (the deprecated learning ladder)?
**My honest verdict: no, don't resurrect it.** Two reasons:
1. It depends on `_assess_opportunity_potential` and `_find_similar_token_outcomes`, both of which need a meaningful learning corpus. With <100 logged outcomes since the AI agent took over, the learning data is too sparse to drive exits.
2. It uses 3.0x/5.0x/8.0x base multipliers, which are **way too aggressive for SWING-style trades** (those are runner-tier targets, not swing targets). On the 5 attached signals, every single TP1 at +200% would have been missed.

System B was built for the OLD signal regime (when most signals were SNIPER/HIGH_CONVICTION with explicit moonshot intent). Today's AI agent produces mostly SWING-grade signals. The ladders don't transfer.

**Better path:** build the chart-anchored ladder fresh, reading support/resistance from the chart data we already compute in `ai_data_collector.py`. That's actual chart-based, not metadata-adaptive.

---

## 2) SCALP / SWING / RUNNER — Detailed Definitions, Differentiation, and the SCALP Question

### Definitions (from `layered_exit_system.py` and `ai_prompt_templates.py`)

#### SCALP
**Purpose:** Quick bounce trade. Token is in a weak posture but has a short-term oversold bounce or near-resistance fade opportunity. Get in, take fast profit, get out.
**TP ladder:** +10% (sell 30%), +20% (sell 40%), +30% (sell 20%) — cumulative 90% sold by +30% ROI
**Stop:** -12% hard stop (tight)
**Post-TP trail:** -10% from peak
**Time pressure:** Currently SWING-only at 90 min (no SCALP-specific time limit in code, though spec says "Max 2 hours")
**Entry conditions (per AI prompt):** chosen if `multi_tf_bearish_count >= 2` OR (`near_resistance=true AND breakout_detected=false`) OR (`volume_trend=declining AND structure != higher_lows`)

#### SWING
**Purpose:** Standard trend play. Token has a healthy structure with room to run to next resistance, and chart shows higher lows or clean breakout potential.
**TP ladder:** +20% (25%), +40% (25%), +60% (20%), +80% (15%) — cumulative 85% sold by +80% ROI
**Stop:** -18% hard stop
**Post-TP trail:** -12% from peak
**Time pressure:** Partial sell at 90 min if ROI > 0
**Entry conditions:** Default if neither RUNNER nor SCALP conditions match.

#### RUNNER
**Purpose:** Token shows breakout into price discovery, expanding volume, multiple timeframes aligned bullish, no bearish signals. Expected to enter a new fair-value-discovery range and possibly 3-5x.
**TP ladder:** +30% (15%), +60% (15%), +100% (15%), +150% (15%), +200% (15%) — cumulative 75% sold by +200% ROI, 25% "moon bag" trailed
**Stop:** -15% hard stop, **moves to breakeven after TP1**
**Post-TP trail:** -10% from peak
**Time pressure:** None (designed to let it run)
**Entry conditions:** `breakout_detected=true AND multi_tf_alignment>=3 AND multi_tf_bearish_count=0 AND volume_trend=expanding`, then backend verifies Q≥75 and T≥65.

### How they differentiate at entry — visual

```
                    SCALP            SWING            RUNNER
Setup posture:      Weak/fading      Neutral-bullish  Strongly bullish
Breakout?           No               Optional         Required (TRUE)
Volume:             Declining/N/A    Any              Required: expanding
TF alignment:       <2               <3               Required: ≥3
Bearish TFs:        Allowed (≥2)     Tolerated        Required: 0
Quality (Q):        Any (typ. 55-65) Any (typ. 60-75) Required: ≥70-75
Timing (T):         Any (typ. 50)    Any (typ. 50-60) Required: ≥65
Default sell at TP1: 30%              25%              15%
Risk profile:       Low (tight stop) Medium           Higher (wider stop)
Reward profile:     +30% max         +80% max         +200%+ uncapped
```

### What's supposed to make each one valuable

- **SCALP** is supposed to **rescue value from weak setups** that we entered anyway (e.g. WAIT→BUY upgrade fires on a decent-but-not-great chart). Fast take-profit, tight stop, exit before momentum dies.
- **SWING** is the **bread-and-butter trade**. Most signals will be SWINGs because most setups are neutral-bullish. Designed for "leg up to next resistance, take profit, manage rest".
- **RUNNER** is the **outlier capture**. Designed to *not exit too early* on the rare token that 3-5x's. The wide TP spread + breakeven stop + no time pressure are all to give the token room to do its thing.

### Do we need SCALP? — The honest answer

**Yes, but not for the reason currently designed.** Here is the problem:

The SCALP mode is currently **almost never chosen by the AI directly** (it's a defensive default). It's mostly assigned by the **System Mode Classifier downgrading SWING → SCALP** when conditions weaken. From logs (Apr 16-17):
- ~80 SWING→SCALP downgrades in 31 hours
- Reason breakdown: ~75% `WEAK_NEAR_RESISTANCE`, ~25% `BEARISH_DECLINING`

So in practice, **SCALP exists primarily to handle "we entered but the chart deteriorated"** scenarios. That IS valuable. Without SCALP, those positions would use SWING's wider stops (-18% vs -12%) and bigger TPs (+20% TP1 vs +10%), and we'd lose more on the failed ones.

**However**, the SCALP TP ladder (+10/+20/+30 with 30/40/20% sells) is still fixed-ROI and has the same fundamental flaw as SWING. It just has tighter numbers.

**My recommendation:** **Keep SCALP, but reframe its purpose.** SCALP should be the "downgraded SWING" target set — same chart-anchored ladder logic as the new SWING I proposed, but with tighter resistance projections (e.g. TP1 at first minor pivot, not first major resistance) and tighter stop. It should still be a distinct mode, just with the same chart-based approach.

**What we should NOT do:** treat SCALP as a separate "bounce trade" entry path. It's not that. It's a "this trade got worse, exit faster" mode. The naming is misleading.

---

## 3) Fact-Checking Your Worry: "Won't loosening gates misclassify SWINGs as RUNNERs?"

Your worry, paraphrased: *"I want the AI to be smart enough to differentiate SWING from RUNNER at entry. If we loosen the gates (option A), we might let SWINGs get classified as RUNNERs, and that's bad."*

This is **a really sharp observation** and you're right to be cautious. Let me fact-check both halves.

### Half 1: "Is the AI smart enough to differentiate at entry?"

**Honest answer: No, not in the way you're imagining.** Here's why, after reading exactly what the AI gets and what it does:

1. **The AI is GPT-4o-mini, not a chart-reading wizard.** It is a language model. It receives the data we collect (`ai_data_collector.py` builds the JSON it sees) and follows the prompt instructions (`ai_prompt_templates.py`).

2. **The AI does NOT see the chart.** It does not get OHLCV candles, it does not get visual chart images. It gets pre-computed booleans and labels:
   - `breakout_detected: true/false`  ← computed by us in `ai_data_collector.py:235`
   - `volume_trend: "expanding" | "steady" | "declining"`  ← computed by us in `ai_data_collector.py:258-264`
   - `multi_tf_alignment: 0..3`  ← computed by us
   - `near_resistance: true/false`  ← computed by us
   - `structure_type: "higher_lows" | etc.`  ← computed by us

3. **The prompt forces the AI into rule-based mode**, not free judgment. From `ai_prompt_templates.py:90-114`, the TP mode selection is literally a 3-step IF/THEN cascade. The AI is told to follow these steps in order, first match wins. There is no room for nuance like "this *feels* like a runner because…".

4. **So when we say "the AI picks SWING or RUNNER", what actually happens:** the AI evaluates our pre-computed booleans against our pre-defined rules. The intelligence is in OUR rule-based feature extraction, not in the AI's judgment. The AI is essentially a JSON-formatted rule engine with some flexibility on borderline cases.

**Conclusion on half 1:** The AI is NOT meaningfully "smart" about RUNNER vs SWING differentiation. Its choice is determined ~95% by the upstream feature flags we compute. If `breakout_detected=true AND volume_trend=expanding AND alignment>=3 AND bearish=0`, the AI will say RUNNER. If any one of those is false, it will say SWING. The "intelligence" is in our breakout detector, our volume trend classifier, our alignment counter — NOT in the language model.

### Half 2: "Will loosening gates cause SWINGs to be misclassified as RUNNERs?"

**Yes, that risk is real.** Specifically:

If we change the gate from `alignment >= 3` to `alignment >= 2`, we let through tokens that have only 2 of 3 timeframes bullish-aligned. That's a meaningfully weaker setup. Some of those will be true mid-pump runners (good) and some will be false-positive choppy uptrends (bad).

If we change `volume_trend == 'expanding'` to `volume_trend in ('expanding', 'steady')`, we let through tokens where volume is flat (not actually accelerating). True runners almost always have expanding volume — flat volume often means the move is exhausted. **This is the riskier change of the two.**

If we drop `T >= 65` to `T >= 55` (only when breakout combo is present), we let through tokens with weaker timing scores. Timing score in our system reflects entry-relative-to-structure quality — lower T means the entry is a bit later or a bit chunkier. For RUNNER mode that uses a wider stop (-15%), a worse entry costs more.

**Combined risk scenario:** A SWING-grade chop pattern (alignment=2, volume=steady, T=58, with a valid breakout candle) gets classified as RUNNER. The wider stop (-15% vs -18%, but with breakeven after TP1), back-loaded sizing (15% at each TP), and no time pressure mean we hold longer with a smaller front-loaded sell. If it doesn't actually run, **we end up worse than we would have on SWING** because the sizing is wrong for a non-runner.

**This is a REAL risk and your worry is well-founded.**

### My revised recommendation given your worry

I now think **Option B (mid-trade RUNNER promotion) is meaningfully better than Option A (loosen gates)** — and you spotted the reason before I did.

Here's why B is safer:

1. **B doesn't pre-classify.** Every token starts as SWING. So no risk of misclassifying a SWING as RUNNER at entry.
2. **B requires the token to PROVE itself.** The promotion to RUNNER trailing only happens AFTER TP1 fires (i.e. token reached at least +20% ROI in current SWING) AND continuation signals appear (HH on increasing volume, above 5min EMA, etc.). At that point we're using REAL price action, not pre-entry guesses.
3. **B captures the actual runners.** The 5 signals you sent show the pattern: NORMIE, unt, Hyrax all reached +30-65% before fading. A real runner would have reached +30%, then made a higher-high with expanding volume. We have that data IN-FLIGHT — we just don't act on it.
4. **The trade-off:** With B, we never get the wide-stop runner profile at entry. We only switch to runner *trailing* on the residual. So we lose the "let the early exposure run wider" benefit of pre-classification. But honestly, given how rare true runners are and how much money we lose on pre-classified misses, this is a fair trade.

**On Option A:** I'd still loosen the gates a tiny bit, but only for the **SWING→RUNNER UPGRADE** path (Layer B / system classifier), NOT for the AI-direct RUNNER pick (Layer A). Specifically:
- Layer A (AI says RUNNER): keep Q≥75, T≥65, expanding volume strict, bearish<2 strict. This protects against AI misclassification at entry.
- Layer B (system upgrades SWING→RUNNER): allow alignment ≥ 2 (instead of 3) IF the token has already shown TP1-level performance. This reinforces option B.

### Why your instinct is exactly right

You said: *"I thought our AI would be smart enough to differentiate them?"*

Your instinct is that **the differentiation requires intelligence**. You're right. But the place to put that intelligence is NOT GPT-4o-mini judging pre-computed flags. The place to put it is in:
- Better upstream feature extraction (our `breakout_detected`, `volume_trend`, `multi_tf_alignment` computations need to be sharp)
- AND in-trade adaptation (option B promotes based on real price action, not predicted price action)

A GPT-4o-mini call on JSON metadata is a poor substitute for either of those. Don't trust the AI to do work that pre-trade feature engineering and in-trade monitoring should do.

---

## 4) Updated Recommendation Summary (for expert sign-off)

1. **TP ladder rebuild:** Chart-anchored levels with front-loaded sizing (50/30/20). Confirmed direction.

2. **Old "ladder" systems:** Do NOT resurrect Systems A/B/C from the codebase. They are per-token adaptive but not chart-aware. The new chart-anchored ladder is the right path; it's a genuine improvement over anything we've ever had.

3. **SCALP mode:** Keep it. Reframe its purpose internally as "downgraded SWING" (same chart-anchored logic, tighter projections, tighter stop). Don't market it as a separate "bounce trade" entry path — that's not how it actually gets used in production.

4. **RUNNER classification — go with Option B (mid-trade promotion).** Your instinct was correct: loosening pre-entry gates risks misclassifying SWINGs as RUNNERs. Option B avoids that entirely by letting price action prove the runner thesis after TP1.

5. **Optional small Option A change:** Loosen ONLY the SWING→RUNNER upgrade path (alignment ≥ 2 instead of 3) and ONLY after TP1 has fired. Keep AI-direct RUNNER gates strict (Q≥75, T≥65, expanding volume strict).

6. **Drop W6 (Peak Profit Protection patience):** Confirmed — this gets fixed automatically by the chart-anchored ladder change. PPP becomes the failsafe, not the primary exit logic.

I will hold on all code changes pending your and the expert's review.

---

## Appendix — File/Line References

### Old ladder systems found in code
- `enhanced_target_calculator.py` — entire file (197 lines), MC-tier calculator, abandoned on AI path
- `exit_strategy_ai_learning.py:415-452` — `get_ai_adjusted_take_profit_levels`, marked DEPRECATED
- `exit_strategy_ai_learning.py:454-482` — `should_hold_for_bigger_gains`, learning-based hold logic
- `start_bot.py:3034-3043` — signal-type ladder (SNIPER/EARLY_ENTRY/LEARNING)
- `token_monitoring_manager.py:2768-2776` — selection between AI-adjusted and default multipliers

### Current SCALP/SWING/RUNNER definitions
- `layered_exit_system.py:468-472` — SCALP ladder
- `layered_exit_system.py:474-479` — SWING ladder
- `layered_exit_system.py:481-487` — RUNNER ladder
- `layered_exit_system.py:495-499` — Per-mode sell percentages
- `layered_exit_system.py:501-505` — Per-mode stop config

### AI prompt + feature extraction
- `ai_prompt_templates.py:90-114` — TP mode selection rules (the IF/THEN cascade given to AI)
- `ai_data_collector.py:235-264` — Where breakout_detected and volume_trend are computed (the upstream "intelligence")
- `ai_decision_agent.py:230-246` — Backend RUNNER override gates
- `ai_decision_agent.py:70-93` — System mode classifier (SWING→RUNNER upgrade and SWING→SCALP downgrade)
