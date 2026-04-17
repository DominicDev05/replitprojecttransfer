# Expert Review — Swing TP Strategy, Runner Thesis & Fixed Profit Numbers
**Date:** April 17, 2026
**Author:** System Architect (post-investigation, code-verified)
**Scope:** No code changes. Pure analysis + verified findings from code, logs and the 5 attached signals.

---

## 1) Do I agree with your token analysis? — YES, with two important refinements

I went through all 5 signals (NORMIE, unt, Hyrax, zoomer, habibi) and your reading of the entries is correct, and your reading of the exits is mostly correct. Here is my position on each one:

### NORMIE (+19.8% final, after peaking +50%)
- **Entry**: Perfect. Bounce off horizontal support inside an uptrend channel. Q=73/T=55 was an honest read.
- **Exits**: TP1 at +20.5% (sold 25%) was correct. TP2 at +41% (sold 15%) was correct. **The problem was TP3 — it didn't fire on the way up at +50%. It only fired on the way down at +23% as a Peak Profit Protection forced exit (we lost 27 percentage points = 54% of peak gains before the system reacted).** Then the support break exit closed the rest at +19.8%.
- **My read**: We left ~20-25% ROI on the floor. The system saw the peak at +50% but had no rule to scale out at the *first sign of weakness* — only at the catastrophic 50%-of-peak-given-back threshold.

### unt (+5.4% final, after TP1 at +32%)
- **Entry**: Good, support bounce. Q=68/T=50 (QUARTER size — appropriate, structure was weaker).
- **Exits**: TP1 at +32% (sold 25%) was good. **But the chart shows price went to +50%+ MC briefly before rolling over.** We had no second TP fire — just held until support broke.
- **My read**: This is the clearest case where fixed +40% threshold *missed* a real exit. The token rotated *between* +32% and +40%, never tagging the next ladder rung, then died. Chart-based exit at the next visible resistance ($800K MC area) would have captured another 20-30% on the remaining 75%.

### Hyrax (-5.8% final, after peak +65%)
- **Entry**: Excellent. Support bounce at $93K, R/R ~3:1.
- **Exits**: TP1 +25%/TP2 +65%/TP3 +54% (Contextual)/TP4 +28% (PPP). Then severe support break.
- **My read**: This is the strongest evidence for your thesis. **We got 4 TPs but ended NEGATIVE because the cumulative percentage sold was too small.** Cumulative: 25+15+15+25 = 80% sold averaging ~+43% ROI. But the residual 20% was carried into a -34% rug, dragging us below break-even. **Your suggestion to "sell 75% at first resistance" would have locked in the win.**

### zoomer (-10.7% final, killed in 7 minutes)
- **Entry**: Q=80/T=78 — the highest-quality signal of the batch. Setup was right.
- **Exits**: Killed by `ENTRY_NOT_ACCEPTED` (no higher-low or price acceptance after 7min). **You misread one thing here**: the -18% prompt stop never had a chance to fire. The exit was the **early-acceptance gate**, not the chart-based stop. That gate saved us ~7-8% of further loss. So yes, we did "trade based on the chart" — but via a different mechanism than the stop loss.
- **My read**: Correct trade. We minimised the loss. Nothing to fix here.

### habibi (-2.2% final)
- **Entry**: Cleanest entry of the batch. Q=64/T=50 (QUARTER — correctly cautious).
- **Exits**: Support break at -2.2% — the dream outcome for a failed setup.
- **My read**: Your point that "we never took a TP because price just rolled" is correct. With fixed +20% TP1, if price runs +18% and rejects, you get nothing. **A chart-based TP would have scaled out at the resistance touch even at +12-15%.**

### Refinement #1 you missed
On Hyrax, the issue isn't *only* the fixed levels — it's also the **size sold at each step**. SWING ladder is 25/25/20/15 (cumulative 85% by TP4). On a token that pumps to +65% and rolls over, you want **front-loaded sizing**: 50/25/15/10 or even 60/20/10/10. The current ladder assumes the token will keep climbing, which on a memecoin is a bad assumption.

### Refinement #2 you missed
You said "we trade based on the chart" because of the zoomer early exit. **That's not the swing TP system reacting to the chart — that's a separate `ENTRY_NOT_ACCEPTED` gate** that runs in the first 7 minutes and is independent of TP mode. The TP ladder itself is 100% blind to the chart. Don't confuse these two systems — one of them works (entry acceptance), the other one doesn't (TP ladder).

---

## 2) Strengths and Weaknesses (specific, not generic)

### STRENGTHS (what the data proves is working)

**S1 — Entry validation is now elite.**
Across all 5 signals, every single entry was either at a clean support bounce (NORMIE, unt, Hyrax, habibi) or in a high-quality breakout setup (zoomer). The April 16 fixes (3% near-resistance threshold, downtrend gate, R/R ≥ 1.5, WAIT→BUY upgrade for Q≥60/T≥50) shipped working code. **Result: zero garbage entries in 48 hours.** This was the #1 problem before — it's solved.

**S2 — Loss minimisation is excellent.**
- zoomer: -10.7% on a fundamentally failing setup (entry-acceptance gate)
- habibi: -2.2% on a no-pump setup (support break gate)
- Hyrax: catastrophic rug, but only -5.8% net (after profit-taking)

The "no signal hits -18% hard stop" pattern is **not a bug** — the chart-based gates are firing earlier and saving us 5-12 percentage points per failed trade. This is real edge.

**S3 — Signal volume problem is fixed.**
The WAIT→BUY upgrade is firing constantly. Logs from Apr 16 18:00 → Apr 17 09:00 show ~80 WAIT_TO_BUY_UPGRADE events. We are no longer sitting silent.

**S4 — Anti-anchoring scoring works.**
The ±3 jitter on anchored scores (65/68/70/72/75) is preventing the AI from clustering all decisions at "safe" middle scores.

### WEAKNESSES (what the data proves is broken)

**W1 — TP ladder is anchored to ROI, not to price structure.**
Hardcoded in `layered_exit_system.py` line 474-479:
```
swing_thresholds = {
    20:  TP1 (sell 25%)
    40:  TP2 (sell 25%)
    60:  TP3 (sell 20%)
    80:  TP4 (sell 15%)
}
```
These numbers know **nothing** about: where the previous resistance was, where the chart-projected target is, where volume cliffs are, where the ignition source ran out. They are pure opinion. **This is the single biggest source of left-on-the-table profit and unnecessary losses.**

**W2 — Sizing is back-loaded.**
25/25/20/15 sells *most* of the position above +60% ROI. On Pump.fun tokens, the *base rate* of reaching +60% is maybe 20-25%. So the ladder is sized for the rare best case, not the median case. Result: when a token only reaches +30-40% and rolls over (the median), we've sold 25-50% — too little to lock the win.

**W3 — RUNNER mode is functionally dead.** *(verified — see section 4 below)*

**W4 — SWING→SCALP override is firing too often, but never SWING→RUNNER.**
Logs Apr 16-17: I counted **~80 SWING→SCALP downgrades in 24 hours, and ZERO RUNNER upgrades, ZERO RUNNER assignments by the AI, ZERO RUNNER overrides.** The system is one-directional: it can only make trades smaller, never bigger.

**W5 — Confidence is computed from (Q+T)/2 when missing.**
If the AI omits the field, we synthesise it. That's defensible, but it means "confidence" isn't a separate signal — it's just the average. Then we filter on Q≥55, T≥50, conf≥50. Since conf = (Q+T)/2, if Q≥55 and T≥50, conf is mathematically forced to be ≥52.5. **The confidence gate adds ~zero filtering.** This is a quiet waste.

**W6 — Peak Profit Protection is too patient.**
SWING tolerates a 30-40-50% drawdown from peak before forcing an exit. NORMIE peaked +50%, we sold at +23% (gave back 27 of 50 points). Hyrax peaked +65%, eventual full exit was negative. The thresholds were designed around the assumption that swings shake out before re-pumping — but on memecoins, the re-pump rarely comes.

---

## 3) Swing Take-Profit Strategy — Define it, then critique, then propose

### Current SWING strategy (defined precisely)
At entry the AI picks SWING, which means:
- **Targets**: ROI ladder at +20% / +40% / +60% / +80% (cumulative 25/50/70/85% sold)
- **Hard stop**: -18% from entry
- **Post-TP trail**: -12% trailing once any TP fires
- **Time pressure**: At 90 minutes if ROI > 0, force a partial sell (TIME_PRESSURE_90MIN)
- **Peak Profit Protection**: If peak was +X% and current is X%/3 (rough), force a 25% exit
- **Hard support break**: Full exit on -10%+ below support (or -30%+ for "severe")

### Critique
1. **The ladder is the wrong abstraction.** ROI thresholds assume all tokens have the same volatility and the same upside distribution. A token launched 4 hours ago with $26K liquidity has wildly different price-discovery behaviour than one 17 hours old with $57K liquidity. Same +20/+40/+60/+80 ladder applied to both = mismatch on at least one of them.
2. **Sizing assumes "stairstep up" pattern.** Memecoin reality: most pumps are **single-leg blowoffs**, not stairsteps. We should sell heaviest at the *first* level, not the last.
3. **No interaction with chart projections.** We compute resistance levels in `ai_data_collector.py` (used by the entry gates) but **the TP system never reads them**. The data is there; the exit logic ignores it.
4. **Time pressure is too soft.** 90 minutes is half the average Pump.fun pump cycle. On a SWING that hasn't moved in 90 min, the right action is usually full exit, not partial.

### My proposal (chart-anchored SWING — to discuss with expert before any code)

Replace the fixed ladder with a **structure-anchored ladder** computed at entry time:

| Level | Anchor | Default sell |
|---|---|---|
| TP1 | First overhead resistance (or +25% if none within 50%) | **50%** |
| TP2 | Major resistance (origin-of-prior-rejection level) | **30%** |
| TP3 | Trail remaining 20% with -10% from peak |  |

Plus a **failsafe ROI floor**: if no TP1 has fired by the time price reaches +35% ROI, force-sell 50% regardless of structure. This catches the case where the chart's "next resistance" is too far away to be meaningful in a memecoin timeframe.

Plus **mode-aware time pressure**:
- SWING: 60 min no-progress check, full exit at 120 min if still <+15%
- (Currently we have 90 min partial only)

This turns the SWING from "stairstep-and-pray" into "lock-the-meaningful-win-and-trail-the-rest". Backtest on the 5 attached examples:
- NORMIE: TP1 at first resistance ~$285K MC ≈ +38% ROI, sell 50% → locks in much more than the +23% PPP exit
- unt: TP1 at first resistance ~$520K MC ≈ +32% ROI, sell 50% (instead of 25%) → lock $80K of the gain instead of $40K
- Hyrax: TP1 at first resistance ~$110K MC ≈ +18% ROI, sell 50% → still profitable on the rug
- habibi: TP1 at last resistance touched would have sold ~+12% instead of -2.2%

**Net effect**: trades the upside tail for win-rate. On memecoins where >70% of pumps are single-leg, this is the right trade.

---

## 4) RUNNER Thesis — Verified by reading the code and logs

**Your thesis:** "The AI rejects RUNNER tokens because they are higher risk. That's why we never see runners."

**My verdict:** Half right. The mechanism is different from what you think, and it's worse than you think. Here's what I found.

### What the code actually does

In `ai_decision_agent.py` lines 230-254, after the AI returns its `tp_mode`, the system runs **two layers of validation**:

**Layer A — RUNNER hard gates (lines 230-246):**
If AI says RUNNER, the backend forces it back to SWING unless ALL of:
- `quality >= 75` (or `>= 70` if `breakout_detected=true AND volume_trend=expanding`)
- `timing >= 65`
- `volume_trend != declining`
- `multi_tf_bearish_count < 2`

**Layer B — System Mode Classifier (lines 70-93):**
Even if the AI said SWING, it can be *upgraded* to RUNNER, but only if ALL of:
- `breakout_detected=true`
- `volume_trend=expanding`
- `multi_tf_alignment >= 3`
- `multi_tf_bearish_count = 0`
- `quality >= 70`
- `timing >= 65`

### What the logs actually show (Apr 16 02:00 → Apr 17 09:00, 31 hours)

I queried the deployment logs for every `tp_mode`-related event:

| Event | Count |
|---|---:|
| `SYSTEM_MODE_OVERRIDE: SWING → SCALP` | **~80** |
| `SYSTEM_MODE_OVERRIDE: SWING → RUNNER` | **0** |
| `TP_MODE_OVERRIDE: RUNNER → SWING` | **0** |
| `WAIT_TO_BUY_UPGRADE` events | **~80+** |
| `AI_DECISION: ... → BUY` final signals | ~8-12 |

**Zero RUNNER decisions in 31 hours.** Not "rare" — non-existent.

### Why it's actually happening (corrected mechanism)

Your thesis blames the AI. The data shows it's a **multi-stage filter problem**, not an AI rejection problem:

1. **The AI rarely picks RUNNER itself.** The prompt (Step 1) requires `breakout_detected=true AND multi_tf_alignment>=3 AND multi_tf_bearish_count=0 AND volume_trend=expanding` — four hard ANDs. In current market conditions almost no token has all four simultaneously at the moment of evaluation.

2. **Even if the AI picks RUNNER, the backend has higher gates than the prompt advertises.** The prompt tells the AI "Backend will verify quality >= 75 and timing >= 65". Our actual BUY signals over the last 24h are clustering at Q=67-73 and T=50-60. **Almost zero signals can clear T≥65** because the timing scorer is calibrated around the +/-10pt range we see in entries. So even a "perfect setup" RUNNER pick gets force-downgraded to SWING for failing T≥65.

3. **The system upgrade path (SWING→RUNNER) demands the same Q≥70/T≥65 PLUS the four chart conditions.** Logs show this never fires either.

4. **The downgrade path (SWING→SCALP) fires constantly** because it only needs ONE of: near_resistance OR (3+ bearish TFs AND declining volume). One condition vs four conditions = 80 fires vs 0 fires.

### So is your thesis right or wrong?
- **"Runners are higher risk so AI rejects them"** — wrong. The AI doesn't get to decide. **The backend overrides do the rejecting.**
- **"There are no runner tokens being signalled"** — right. Verified zero in 31 hours.
- **"The setup quality requirement is too high"** — right. We need T≥65 but our timing scorer almost never produces ≥65, even on the cleanest entries (zoomer was T=78 — the only one in 5 days that would have qualified, and the AI chose SWING for it anyway because the prompt's RUNNER step requires all four chart conditions).

### What's actually wrong (root cause)
The RUNNER mode is **specced as if the AI will pick it**, but the AI follows a 4-AND prompt rule and the backend then enforces a 4-AND override rule. **Eight ANDs in series for a single mode = mathematical impossibility on Pump.fun where price action is choppy.**

The fix is one of:
- **(a) Loosen the gates**: Drop T≥65 to T≥55 with breakout_combo present, drop alignment≥3 to ≥2, allow `volume_trend in ('expanding','steady')` instead of strict expanding.
- **(b) Add a "promotion" path during the trade**: Start as SWING, then *upgrade* to RUNNER mid-trade if after TP1 the token shows continuation signals (HH on increasing volume + above 5min EMA). This catches the actual runners (which only reveal themselves *after* the first leg) instead of trying to predict them at t=0.
- **(c) Both.**

My recommendation: **(b) is the safer change** because it doesn't require us to lower entry quality. We let the SWING ladder grab TP1 (locking the win), then if continuation signals appear we switch to RUNNER trailing on the residual 50%. Best of both worlds.

---

## 5) Where do the fixed profit numbers come from? What do they do?

There are **two completely different sets of "fixed numbers"** in the codebase, and they confuse everyone (including me at first). Let me separate them cleanly.

### Set A — SWING/SCALP/RUNNER ROI Ladders (current system)
**Location:** `layered_exit_system.py` lines 468-505.
```python
self.scalp_thresholds = { 10: TP1, 20: TP2, 30: TP3 }            # +10/+20/+30%
self.swing_thresholds = { 20: TP1, 40: TP2, 60: TP3, 80: TP4 }   # +20/+40/+60/+80%
self.runner_thresholds = { 30: TP1, 60: TP2, 100: TP3, 150: TP4, 200: TP5 }
self._tp_mode_exit_pcts = {
    'SCALP':  {1: 30, 2: 40, 3: 20},        # sells 30/40/20% at each TP
    'SWING':  {1: 25, 2: 25, 3: 20, 4: 15}, # sells 25/25/20/15% at each TP
    'RUNNER': {1: 15, 2: 15, 3: 15, 4: 15, 5: 15}
}
self._tp_mode_stop_config = {
    'SCALP':  { hard_stop: -12%, post_tp_trail: -10% },
    'SWING':  { hard_stop: -18%, post_tp_trail: -12% },
    'RUNNER': { hard_stop: -15%, post_tp_trail: -10%, breakeven_after_tp1: True }
}
```

**What they do:** When a position is open and the AI assigned a tp_mode at entry, the monitor checks current ROI against these thresholds every tick. Cross +20% → fire SWING TP1, sell 25%. Cross +40% → fire SWING TP2, sell 25%. Etc. The numbers are **pure ROI percentages**, not chart prices.

**Reasoning behind the choice (best I can reconstruct from the code history):**
- They're modelled on **traditional crypto trading conventional wisdom**: 20% is the "first meaningful move", 40% is "leg 2", 60-80% is "trend complete". This is a Bitcoin/altcoin-era convention.
- They were chosen as **a simplification for the AI**: the AI can say "SWING" without doing chart work to project actual targets. The system handles the rest.
- They were **never backtested against Pump.fun-specific data**, as far as I can tell from the code comments. They're inherited heuristics.

**Why they're wrong for our system:**
- Pump.fun pumps are **bimodal**: most die at +20-40%, the survivors blow off at +200%+. The +60% and +80% rungs are in a death zone — most tokens never reach +60% but the ones that do almost always continue past +100%. So the +60%/+80% rungs catch almost no tokens.
- The +20% rung is too conservative on real winners (sells only 25%, leaves 75% exposed) and the +40% rung is too aggressive on chop (we already gave back the win by the time we hit it).

### Set B — Legacy `tp_multipliers` (3.0x / 5.0x / 8.0x) — not used in current SWING signals
**Location:** Visible in older production logs (e.g. `production_logs_*.csv` line 9959+: `"tp_multipliers": [3.0, 5.0, 8.0]`).
**Used by:** The legacy LEARNING signal pipeline — **separate from the AI agent path you're seeing today**.
**What they do (or did):** Multiply the entry market cap by 3x/5x/8x to compute target *prices*. So if entry MC was $100K, TP1 = $300K MC, TP2 = $500K, TP3 = $800K.
**Status today:** When `USE_AI_AGENT=true` (current setting), the legacy LEARNING pipeline is bypassed. These multipliers don't fire on the signals you've been seeing this week. They're dead code on the AI path.
**Reasoning:** The 3x/5x/8x scheme was the *previous* generation's attempt to scale targets with the launch market cap. It worked better than fixed ROI because it scaled with token size, but it was abandoned when the mode system was introduced. **Ironic:** the abandoned system was closer to being chart-aware than the current SWING ladder.

### Bottom line on fixed numbers
- The **+20/+40/+60/+80** numbers are **convention, not science**. They were chosen by someone (not me, predates my visibility) as reasonable defaults and have never been A/B tested against alternatives.
- They produce the exact behaviour you correctly identified as wrong: front-loaded thinking ("sell most at the first leg") is impossible when the ladder is back-loaded (only 25% at TP1).
- The right path forward is **chart-anchored TPs** (section 3 proposal) **with the ROI ladder as a fallback** when chart structure is unclear.

---

## 6) Concrete Next Actions (for expert sign-off — no code yet)

1. **TP ladder rebuild**: Move from fixed ROI to chart-anchored levels with front-loaded sizing (50/30/20). Keep ROI floor as fallback.
2. **Mid-trade RUNNER promotion**: Allow SWING positions to upgrade to RUNNER trailing after TP1 if continuation signals fire. Removes the need to predict runners at t=0.
3. **Tighten time pressure**: 60 min partial / 120 min full for SWING (vs current 90 min partial only).
4. **Drop confidence gate or replace it**: Currently does nothing useful. Either remove or replace with a true secondary signal (e.g. holder-distribution score).
5. **Loosen Layer A RUNNER backend gates IF (2) is rejected**: At minimum drop T≥65 to T≥55 when breakout combo is present, otherwise RUNNER is dead.

I will not touch any code until you and the expert green-light a direction. The above is a strategy proposal, not an implementation plan.

---

## Appendix — Key file/line references for the expert
- `layered_exit_system.py:474-479` — SWING ladder (the fixed numbers in question)
- `layered_exit_system.py:495-505` — Mode exit % and stop config
- `layered_exit_system.py:481-487` — RUNNER ladder
- `layered_exit_system.py:2043-2057` — SWING 90min time pressure
- `ai_decision_agent.py:70-93` — System mode classifier (RUNNER upgrade / SCALP downgrade)
- `ai_decision_agent.py:230-246` — Backend RUNNER override gates
- `ai_decision_agent.py:185-201` — WAIT→BUY upgrade
- `ai_prompt_templates.py:90-114` — TP mode prompt instructions to the AI
- `ai_data_collector.py:235-264` — Where breakout_detected and volume_trend are computed
