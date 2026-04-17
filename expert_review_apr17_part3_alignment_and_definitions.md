# Expert Review Part 3 — Alignment Response + Comprehensive Pre-Implementation Definitions
**Date:** April 17, 2026
**Author:** System Architect
**Scope:** (1) Point-by-point response to expert's alignment email, (2) exhaustive list of every definition we must lock down before any code is written. Goal: zero ambiguity going into Phase 1.

---

# Part A — Response to Expert's Email

I've read the expert's reply carefully. We agree on most things. There is **one important push-back** and **three refinements** I need to put on the table before we lock the direction.

## Where I fully agree

| Expert's point | My position | Why |
|---|---|---|
| Current TP system is fundamentally flawed | **Agree, no qualifier** | Verified across all 5 attached trades; fixed-ROI is not market-aware |
| Old ladder was not truly chart-based | **Agree** | Confirmed via code reading — Systems A/B/C were per-token adaptive but never chart-aware |
| AI cannot reliably classify RUNNER at entry | **Agree, strongly** | The AI is a JSON rule-engine, not a chart reader. Trying to make it pre-classify is engineering theatre |
| Option B (mid-trade promotion) is the primary system | **Agree, strongly** | This is the safest path and matches actual market behaviour |
| TP1 = first resistance, TP2 = major resistance, TP3 = trail | **Agree** | This is the correct shape |
| ROI failsafe at +30-35% if no TP1 | **Agree** | Critical for memecoins where chart structure can be sparse |
| Resistance computation needs to be defined | **Agree, this is the #1 unknown** | Without this, the whole rebuild is hand-waving |
| Phase 1 → Phase 2 → Phase 3 sequencing | **Agree** | Don't do them in parallel; each phase teaches us something |

## Where I push back — SCALP mode removal

**Expert's position:** *"SCALP is not necessary right now. Adds complexity, overlaps with weak SWING setups. Remove or disable for now."*

**My position: I disagree with the timing of this removal, not the long-term direction.**

Here is the data the expert may not have weighted:

**SCALP is currently doing real work as a defensive downgrade.** From the deployment logs (Apr 16-17, 31 hours):
- ~80 `SYSTEM_MODE_OVERRIDE: SWING → SCALP` events fired
- Of those, ~75% were `WEAK_NEAR_RESISTANCE`, ~25% were `BEARISH_DECLINING`
- **Zero of those positions used SWING's wider stop (-18%) and looser TP1 (+20%)** — they all got SCALP's tighter stop (-12%) and faster TP1 (+10%).

If we remove SCALP **before the new chart-anchored ladder is in place**, those 80 positions/day fall back onto SWING's wider stop. That's a **larger drawdown per failed setup** than they get today. We'd ship a regression.

**My counter-proposal — sequence matters:**

1. **Phase 1**: Build chart-anchored ladder for SWING. **Keep SCALP active using its current fixed config** during this phase. (No new code on SCALP, just don't break it.)

2. **Phase 1.5 — checkpoint**: Once new SWING is live for ~50 trades, evaluate:
   - Is the chart-anchored TP1 firing fast enough on the weak setups that currently get downgraded to SCALP?
   - Is the structural stop on weak SWING setups tight enough vs the fixed -12% SCALP stop?
   - Are the SWING→SCALP downgrades still adding value, or are they redundant?

3. **Phase 2 / 3**: If the data says SCALP is now redundant → remove. If not → either keep as defensive downgrade or rebuild SCALP with chart-anchored logic too.

**Why I'm being strict on this:** removing SCALP today is a guess. Removing it after 50 trades on the new system is a data-driven decision. We've had too many "remove this, it'll be fine" changes that turned into 24-hour-rollback events. Let's not do another one.

**If the expert insists SCALP must go in Phase 1**, my hard requirement is: the new chart-anchored SWING must produce a SCALP-equivalent stop tightening AUTOMATICALLY on `near_resistance + declining_volume` setups. Otherwise we just transferred the problem.

## Refinement 1 — TP1 sell percentage: 50%, not 40-50%

Expert proposed **TP1 = 40-50% sell**. I am pushing for **50% as the floor, with the option to go higher** based on rejection strength (which is the expert's own concept).

**Reasoning:** From the 5 attached trades, the median outcome is "reach +30-50% ROI then fade to break-even or worse". On every one of those, a 50% TP1 sell would have been the right call. A 40% sell leaves more on the table when (as is typical) the token doesn't reach TP2.

**Concrete proposal:**
- **Default TP1 sell: 50%**
- **+10% adjustment (so 60%) if any of:** wick rejection at TP1 level, RSI > 75 at TP1, declining volume on the approach
- **-10% adjustment (so 40%) if:** clean breakout above TP1 with expanding volume (price acting like it wants to continue)

This operationalises the expert's "sell INTO resistance, adjust based on rejection strength" without leaving it as a fuzzy concept.

## Refinement 2 — "Sell INTO resistance" needs a concrete definition

Expert wrote: *"sell INTO resistance — adjust based on rejection strength."*

I love the concept but **as written it is not implementable**. Two engineers will interpret "sell into resistance" three different ways. Concrete options:

- **Option 2a (simple):** Trigger TP1 when price crosses 95% of the resistance level. Sell the configured %. One trigger, one sell.
- **Option 2b (true scaling):** Sell in tranches as price approaches: 20% at 90% of resistance, another 20% at 95%, another 10% at the level. Total = 50%.
- **Option 2c (reaction-based):** Trigger at 95% of resistance. Then watch the next 2 candles. If wick rejection → sell 60%. If clean break → sell 30% and watch for continuation. If sideways → sell 50%.

**My recommendation: Option 2c.** It matches the expert's spirit ("adjust based on rejection strength"), it's still implementable, and it doesn't fragment the order book with tranche selling that adds latency.

**We must pick ONE of these before code is written.** Otherwise it's a guaranteed ambiguity bug.

## Refinement 3 — TP3 trailing: -10% or mode-aware?

Expert proposed: *"trail with -10% to -15% from peak"*.

The current system already has `_tp_mode_stop_config` with `post_tp_trail`:
- SCALP: -10%
- SWING: -12%
- RUNNER: -10% (with breakeven after TP1)

**I propose:** Use **-12% from peak** for SWING residual after TP2. If/when the position is promoted to RUNNER (Phase 2), tighten to -10% AND move stop to breakeven. This matches the existing RUNNER spec and keeps consistency.

**Why not -15%:** memecoin retracements past -10% from local high almost never recover. Wider trail just gives back gains on already-mature positions.

---

# Part B — The Comprehensive Pre-Implementation Definitions List

This is the master list. **Every item below is a decision we MUST make and document before any code is written.** If we forget one, it becomes a runtime bug or a silent assumption.

I've grouped them by component. **Each has my recommended default in `[brackets]` so we have a starting point — none are final until you and the expert confirm.**

## 1. Resistance & Support Detection

1.1 **Candle source** — which timeframe(s)? `[5min primary, 15min for confirmation]`
1.2 **Candle history depth** — how far back? `[Last 200 candles on 5min = ~16h, last 100 on 15min = ~25h]`
1.3 **Pivot definition** — what counts as a swing high? `[3-bar pivot: candle high > both neighbours' highs]`
1.4 **Minimum pivot strength** — discard noise? `[Pivot must be ≥1.5% above local average]`
1.5 **Touch count for "real" resistance** — `[≥2 touches within ±2% zone]`
1.6 **Volume confirmation at level** — `[Touch must have volume ≥ avg of 10 surrounding candles]`
1.7 **Resistance "zone" width tolerance** — exact price or band? `[±2% band around the level]`
1.8 **Major vs minor classification** — `[Major = ≥3 touches OR rejection wick ≥5% OR coincides with prior ATH]`
1.9 **No-resistance fallback** — what if nothing within range? `[Use ROI failsafe at +35%]`
1.10 **Maximum search distance** — `[Don't consider resistance beyond +100% from entry as TP1, beyond +200% as TP2]`
1.11 **Minimum search distance** — too-close resistance? `[Skip TP1 candidates within +5% of entry]`
1.12 **Psychological level handling** — `[Round MC numbers ($100K, $250K, $500K, $1M) get +1 strength bonus]`
1.13 **Recomputation frequency** — at entry only or live? `[Compute at entry, lock for the trade. Recompute only if Phase 2 promotion fires]`
1.14 **Data unavailability fallback** — chart data missing at entry? `[Use ROI ladder +25/+50/+80% as emergency fallback, log it]`
1.15 **New token edge case** — <30 candles available? `[Use ROI fallback ladder, do not pretend chart-based]`

## 2. TP1 Behaviour

2.1 **TP1 trigger condition** — `[Price reaches 95% of identified first-resistance zone]`
2.2 **TP1 sell percentage** — `[50% baseline, ±10% per refinement 1 above]`
2.3 **TP1 confirmation** — wick OK or close required? `[Touch is sufficient — first wick triggers]`
2.4 **TP1 below entry edge case** — what if first "overhead" resistance is below current entry? `[Impossible by definition; if data anomaly, log error and use ROI fallback]`
2.5 **TP1 too close to TP2** — `[If TP2 within +10% of TP1, merge: TP1 sells 70%, TP2 dropped]`
2.6 **TP1 reaction analysis window** — Option 2c above? `[2 candles after trigger]`
2.7 **TP1 already-skipped scenario** — price gaps past TP1 to +60% without intermediate fill — `[Fire TP1 at next tick, sell configured % at current price]`

## 3. TP2 Behaviour

3.1 **TP2 trigger condition** — `[Price reaches 95% of identified major-resistance zone]`
3.2 **TP2 sell percentage** — `[30% of original position]`
3.3 **TP2 reaction analysis** — same scaling as TP1? `[Yes, same Option 2c logic]`
3.4 **No TP2 identified** — `[Skip directly to trailing on residual after TP1]`
3.5 **TP2 fires before TP1 (gap)** — `[Sell TP1+TP2 sizes combined at current price]`

## 4. TP3 / Trailing Residual

4.1 **Trail trigger** — when does trailing start? `[Immediately after TP2 fires; if no TP2, after TP1 once price moves +10% beyond TP1]`
4.2 **Trail percentage** — `[-12% from peak ROI for SWING residual; -10% if RUNNER-promoted]`
4.3 **Trail uses peak ROI or peak price** — `[Peak ROI — simpler, matches existing system]`
4.4 **Trail uses wick or close** — `[Close only — avoids wick stop-outs]`
4.5 **Trail floor** — never give back below what? `[Never below +5% ROI on residual after TP1 has fired]`
4.6 **Hard cap on residual hold time** — `[6 hours max from entry; force exit at 80% sold if still holding]`

## 5. ROI Failsafe

5.1 **Trigger ROI level** — `[+35% ROI without any TP firing]`
5.2 **Sell percentage on failsafe** — `[50% — matches TP1 baseline]`
5.3 **What happens to TP2/TP3 after failsafe fires** — `[Failsafe BECOMES TP1; TP2 cancelled, residual goes straight to trailing]`
5.4 **Failsafe interaction with structural TP1 if both eligible** — `[Structural TP1 wins if its level is below +35% ROI; failsafe wins above]`

## 6. SWING → RUNNER Promotion (Phase 2)

6.1 **Earliest promotion eligibility** — `[Only AFTER TP1 has fired (structural OR failsafe)]`
6.2 **Latest promotion eligibility** — `[Within 30 min of TP1 fire]`
6.3 **Continuation signal definition** — what counts as "continuation"?
   - `[(a) Higher high formed on 5min within 15 min of TP1, AND]`
   - `[(b) Volume on the HH candle > 1.5× avg of 10 prior candles, AND]`
   - `[(c) Price holding above 5min EMA20 for ≥3 candles]`
   - `[All 3 required for promotion]`
6.4 **Promotion effect — what changes:**
   - `[Stop tightens to -10% from peak (was -12%)]`
   - `[TP2 level cancelled; new TP2 set at +100% ROI or next major resistance, whichever is closer]`
   - `[Trailing residual becomes 25% (was 20%)]`
   - `[Stop moves to breakeven on entry-relative basis (entry price floor)]`
6.5 **Can we DOWNGRADE from RUNNER back to SWING** — `[No. Once promoted, stays promoted until exit]`
6.6 **Promotion notification** — Telegram signal? `[Yes, "RUNNER PROMOTION: continuation confirmed"]`
6.7 **Promotion logging** — `[Log all 3 signal values + promotion timestamp for audit]`

## 7. Stop-Loss System

7.1 **Hard initial stop** — `[-18% from entry for SWING (unchanged)]`
7.2 **Post-TP1 stop behaviour** — `[Move stop to -8% from entry (not breakeven yet — too tight on memecoin volatility)]`
7.3 **Post-TP2 stop behaviour** — `[Move stop to entry breakeven]`
7.4 **Post-promotion (RUNNER) stop** — `[Stop moves to entry breakeven immediately]`
7.5 **Support break override** — does support-break still take precedence? `[Yes, support break with -10% violation = full exit regardless of mode/state]`
7.6 **Severe support break** — `[Yes, -30%+ below support = emergency full exit, unchanged]`

## 8. Existing Exit System Integration

8.1 **Peak Profit Protection (PPP)** — keep, modify, remove? `[Keep as failsafe ONLY: fires at -50% from peak ROI if no other exit triggered. New TP system should make this cosmetic.]`
8.2 **90-min time pressure** — `[Replace with: "force ROI failsafe trigger at 60 min if ROI <+15%, full exit at 120 min if ROI <+10%". Mode-aware]`
8.3 **Stagnation exit** — `[Keep, applies pre-TP1 only. After TP1, trailing handles it]`
8.4 **Breakout failure exit** — `[Keep, applies pre-TP1 only]`
8.5 **Hybrid stop-loss (MODE_A/B/C)** — `[DEPRECATE. Use only `_tp_mode_stop_config`. Resolves the long-standing logic conflict in `layered_exit_system.py:1085`]`
8.6 **Regime guard authority layer** — `[Keep, but: pass-through TP1 trigger (don't override the structural TP1 fire)]`
8.7 **Universal +20% TP** — currently skipped for mode tokens — `[Keep skipped. New TP1 replaces it]`
8.8 **Anticipatory exit** — `[Keep pre-TP1 only. After TP1, trailing handles it]`
8.9 **ENTRY_NOT_ACCEPTED 7-min gate** — `[Keep unchanged. This is gold and saved us on zoomer]`

## 9. Position Sizing Interaction

9.1 **Does FULL/HALF/QUARTER from AI affect TP percentages?** — `[No. TP percentages are of the position, regardless of size. QUARTER position selling 50% at TP1 = selling 50% of QUARTER = 12.5% of full reference]`
9.2 **Should QUARTER positions get different TP triggers?** — `[No. Same triggers, just smaller absolute sells]`

## 10. SCALP Mode (deferred per Part A)

10.1 **Phase 1 status** — `[Keep active with current fixed config. Don't touch.]`
10.2 **Phase 1.5 evaluation criteria** — `[Compare 50 SWING-downgrade-eligible trades on new system vs SCALP behaviour. If new SWING produces equivalent stop tightening within 10% performance variance, deprecate SCALP]`
10.3 **Long-term decision** — `[Deferred to Phase 2 review. NOT a Phase 1 deliverable.]`

## 11. Data Pipeline & Reliability

11.1 **Chart data API source** — `[DexPaprika primary (already in use), BirdEye fallback]`
11.2 **Cache TTL for resistance computation** — `[60 sec at entry; static for trade duration unless promotion]`
11.3 **Failure mode if API unavailable at entry** — `[Use ROI emergency ladder +25/+50/+80, flag the trade as `chart_data_unavailable`]`
11.4 **Live recomputation policy** — `[Phase 1: no live recompute. Phase 2 (promotion): recompute TP2 only when promotion fires]`

## 12. Edge Cases (the bug-hunt list)

12.1 **Pre-pumped token entered late** — chart shows distribution structure → `[Resistance below entry; system uses ROI fallback]`
12.2 **Sideways consolidation post-entry** — no TP fires, no break → `[60-min time pressure check kicks in (per 8.2)]`
12.3 **Flash crash at entry** — -15% in 60 sec → `[Hard stop -18% may not trigger if rebound. ENTRY_NOT_ACCEPTED catches this]`
12.4 **Pump beyond TP3** — runner residual makes new high `[Trailing -10/-12% handles it; no manual extension needed]`
12.5 **Resistance at exactly entry price** — `[Treat as no resistance, use next-up resistance or ROI fallback]`
12.6 **Multiple resistance levels stacked tightly** — `[Use lowest as TP1, highest in cluster as TP2]`
12.7 **Post-TP1 immediate dump to entry** — `[Stop at -8% from entry (per 7.2) catches it]`

## 13. Logging & Observability (so we can audit decisions)

13.1 `[Log: at entry, the computed TP1 level, TP2 level, resistance source (which pivots), confidence]`
13.2 `[Log: each TP fire, with reason — structural / failsafe / promotion]`
13.3 `[Log: promotion attempts and what signals fired/missed]`
13.4 `[Log: chart data fallback usage]`
13.5 `[Add new dashboard metric: "% of trades where structural TP1 fired vs failsafe TP1"]`

## 14. Telegram Signal Format Changes

14.1 **Entry signal** — `[Update from "TP: 📈 SWING (+20/+40/+60/+80%)" to "TP1: $X (50% sell), TP2: $Y (30% sell), Trail rest"]`
14.2 **TP fire message** — `[Include resistance context: "TP1 at first resistance $X — sold 50%"]`
14.3 **Promotion notification** — `[New message type: "🚀 RUNNER PROMOTION: continuation confirmed, TP2 raised to $X"]`
14.4 **Failsafe TP fire** — `[Distinguish: "TP1 (ROI failsafe at +35%): no clear resistance, locking 50%"]`

## 15. Validation & Backtest Plan (Phase 3)

15.1 **Backtest dataset** — `[Replay the 5 attached signals + last 30 logged trades through new TP logic in dry-run mode]`
15.2 **Success metrics** — `[Avg captured ROI per trade, % of peak captured, max drawdown per trade, win rate, # of "missed continuation" cases]`
15.3 **Trial period length** — `[14 days minimum live before final go/no-go on Phase 2 promotion]`
15.4 **Rollback criteria** — `[If avg captured ROI drops >20% vs current system, rollback Phase 1]`

## 16. What we are EXPLICITLY removing

16.1 `[Fixed swing_thresholds dict in layered_exit_system.py:474-479 — replaced by chart-anchored compute]`
16.2 `[The default fallback `autopilot_thresholds = mode_b_thresholds` (line 466) for SWING — no longer reachable]`
16.3 `[The 90-min partial sell logic (line 2043-2057) — replaced by 60/120 min mode-aware logic per 8.2]`
16.4 `[Hybrid MODE_A/B/C stop config use for SWING — replaced by `_tp_mode_stop_config` exclusively per 8.5]`

## 17. What we are EXPLICITLY keeping

17.1 `[ENTRY_NOT_ACCEPTED 7-min gate (zoomer-saver)]`
17.2 `[Support break exit logic (independent of TP system)]`
17.3 `[Severe support break -30% emergency exit]`
17.4 `[Anti-cluster, anti-rug security gates (pre-entry)]`
17.5 `[WAIT→BUY upgrade system (already shipped, working)]`
17.6 `[Entry validation gates (downtrend, near_resistance, R/R) — already shipped]`
17.7 `[SCALP mode in current form (per Part A) — at least through Phase 1.5]`

---

# Part C — Recap of Changes vs Expert's Plan

| Expert's plan | My final position |
|---|---|
| Phase 1: Replace fixed ladder with structure-based | **Agree** — locked |
| Phase 2: SWING→RUNNER promotion | **Agree** — locked |
| Phase 3: Validation + live evaluation | **Agree, with explicit rollback criteria (item 15.4)** |
| Remove SCALP in Phase 1 | **Push back: defer to Phase 1.5 evaluation** |
| TP1 sell 40-50% | **Push back: 50% baseline, ±10% reaction-adjusted** |
| "Sell INTO resistance" | **Need concrete option (recommend Option 2c — reaction-based)** |
| Trail -10% to -15% | **Recommend -12% SWING / -10% RUNNER (matches existing config)** |
| Define resistance computation | **Done — see section 1, ~15 sub-decisions to confirm** |
| Define promotion conditions | **Done — see section 6, 3-signal AND-rule** |
| Integrate with existing exit system | **Done — see section 8, 9 sub-decisions to confirm** |

---

# Final Statement

We have **78 specific decisions** to lock down before code is written. None of them are huge alone, but together they ARE the trading engine. If even three of them are left as "we'll figure it out in code", we'll ship bugs.

I am **ready to start Phase 1** the moment we have sign-off on:
- Section 1 (resistance detection — most critical)
- Section 2-5 (TP1/2/3/failsafe — the core ladder)
- Section 7 (stop-loss interaction)
- Section 8 (existing exit system integration — biggest risk of regression)
- Section 16/17 (what we remove/keep — explicit, no surprises)

The rest (sections 6, 10-15) can finalise during Phase 2 / 3.

Awaiting your and the expert's go/no-go on each item. I will not write a single line of code until all 78 are confirmed or have a documented "use the default" stamp.
