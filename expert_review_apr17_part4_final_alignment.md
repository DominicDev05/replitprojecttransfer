# Expert Review Part 4 — Final Alignment, Confidence Assessment, Locked Definitions
**Date:** April 17, 2026
**Author:** System Architect
**Scope:** Response to expert's Part-3 reply. Resolves SCALP question, locks the 4 critical items, gives honest confidence assessment with risk inventory.

---

## 1. Response to Expert's Points

### 1.1 SCALP as Filter (not Mode) — **I agree, with one operational guardrail**

The expert reframed SCALP from "execution mode" to "filter / shield". After re-reading the production data, I think this is the right call. Here is why I'm changing my position from Part 3:

**The data supports the expert.** Of ~80 SWING→SCALP downgrades per day, the trigger reasons are `WEAK_NEAR_RESISTANCE` (~75%) and `BEARISH_DECLINING` (~25%). Those are exactly the setups we should **not be entering at all**, not "enter with tighter exits". My Part 3 argument that SCALP "rescues value" was actually rationalising entries that should never have happened.

**This is also architecturally cleaner.** It removes one entire execution path, eliminates the SCALP/SWING/RUNNER three-way mode logic, and reduces test surface by ~30%.

**My one operational guardrail — signal volume monitoring:**
- Current target: ~10 signals/day
- If we kill ~80 SWING→SCALP-eligible signals/day by filtering them, we may also drop below the 10/day target if too many of our current SWING signals were actually SCALP-class.
- **Mitigation:** add a `BLOCKED_BY_SCALP_FILTER` counter to dashboard. If signal volume drops below 5/day for 3 consecutive days after Phase 1, we re-tune the filter thresholds (not bring SCALP back).

**Conclusion: SCALP-as-filter is approved. SCALP-as-mode is removed in Phase 1.**

### 1.2 Runner Promotion Still Needed — **Agreed, locked**

The expert asked: *"If the TP system is structure-based and reactive, do we still need SWING→RUNNER promotion?"*

His answer is correct: **yes, we still need it.** The reasoning is exactly right: the TP system reacts to price (where to sell) but mode controls behaviour (how much to sell, where to trail, stop tightness). Without promotion:
- Aggressive early sells on tokens that genuinely run
- Trail too tight on the residual

**Locked.** Phase 2 builds promotion as defined in Part 3 Section 6.

### 1.3 Confidence Assessment — **Honest answer below**

The expert asked for a brutally honest read. Here it is.

---

## 2. My Honest Confidence Assessment

The expert is correct that this is a rule-driven system, not a "smart" one. Here is my point-by-point honest read:

### Will it capture more upside than the current system?
**Confidence: HIGH (75%)**

Reasoning: the current system fails by holding past obvious resistance and giving back gains. A system that sells 50% at first overhead resistance is *mathematically guaranteed* to capture more on the failed setups (which are the majority). The downside is we may sell too early on the runners — but mid-trade promotion (Phase 2) is designed exactly to recover that. So the floor is "much better on losers, slightly worse on winners pre-promotion, then promotion captures the winners".

### Will it avoid major mistakes?
**Confidence: MEDIUM-HIGH (65%)**

Reasoning: the system removes the obvious failure mode (holding to fixed +20%/+40% past clear resistance). But it introduces new failure modes (see risk inventory below). The biggest risk: **bad resistance levels = bad TPs**. If we identify a fake pivot as "first resistance" at +12%, we'll sell at +12% and miss the move. This is a real risk, not a theoretical one.

### Will it outperform the current system?
**Confidence: MEDIUM (60%)**

Reasoning: I expect a ~20-40% improvement in average captured ROI per trade in the first 50 trades, then we will need 1-2 iterations of tuning resistance detection thresholds before we hit a sustained 50%+ improvement. The first 50 trades will surface edge cases we didn't anticipate. **I do not expect this to be a "ship it and walk away" upgrade.**

### Where do I see the biggest risks?

**Risk 1: Resistance detection quality on memecoins (HIGH severity, MEDIUM likelihood)**
Memecoin charts are noisy. Pivots can be from a single illiquid wick. Volume signals are sparse for new tokens. We can compute "resistance" but it may be junk. *Mitigation: strict pivot rules (touches ≥2, volume ≥avg, age ≥30 candles), ROI failsafe at +35% as backup.*

**Risk 2: Gap-through behaviour (HIGH severity, HIGH likelihood)**
Memecoins routinely gap +30% in a single 5min candle, blowing past TP1 entirely without giving us time to sell at the level. We then sell at whatever the next tick price is, which may be the local high. *Mitigation: documented in Part 3 Section 2.7 (sell at next tick), but the cost is real and unavoidable in this asset class.*

**Risk 3: Premature TP1 on healthy uptrends (MEDIUM severity, MEDIUM likelihood)**
Our "first resistance" may be a minor pivot in an otherwise strong uptrend. Selling 50% there hurts on the runners. *Mitigation: Phase 2 promotion captures the residual; reaction-based scaling (Option 2c) reduces the sell to 40% on clean breakouts.*

**Risk 4: Logic conflict regression (MEDIUM severity, MEDIUM likelihood)**
The existing exit system has 8+ overlapping layers (PPP, time pressure, hybrid stop, regime guard, anticipatory, breakout failure, etc.). Integrating a new TP system without breaking one of those is the highest implementation risk. *Mitigation: Part 3 Section 8 explicitly states the disposition of each, but real bugs will emerge. Plan for 2-3 hotfixes in the first 72h.*

**Risk 5: Backtest absence (MEDIUM severity, HIGH likelihood)**
We don't have a real backtest harness. We will be live-testing on real signals. The 5 attached signals + 30 logged trades I proposed for Phase 3 validation is a thin sample. *Mitigation: aggressive monitoring + the 14-day rollback criterion (>20% ROI drop = rollback).*

**Risk 6: Resistance computation latency (LOW severity, LOW likelihood)**
Computing pivots over 200 candles + filtering for touch-count + volume confirmation per signal adds ~100-300ms latency per AI decision. Currently AI decisions take 2-4 seconds, so this is absorbable. *Mitigation: cache per-token, recompute only on Phase-2 promotion.*

### What I am NOT confident about
- Exact thresholds for "major" vs "minor" resistance — we will iterate
- Whether 50% TP1 sell is correct vs 40% or 60% — needs live data
- Whether 60-min time pressure is the right number — guess based on observation
- Whether the 3-signal continuation rule for promotion is too strict — may need to relax to 2/3

These are tunable parameters, not architectural choices. We will be tuning for 2-4 weeks post-launch.

### What would make me MORE confident
1. A backtest harness against ≥200 historical trades (we don't have this; building one is a separate ~1 week project)
2. Independent validation of resistance detection on ~20 known charts where we manually mark levels
3. A staged rollout (Phase 1 on 50% of signals, current system on 50%, A/B compare) — but our infra doesn't support this cleanly

---

## 3. Locked Definitions — The 4 Items Expert Asked to Finalize

These are the items the expert explicitly named for final confirmation. All defaults from Part 3 are now FINAL unless the expert objects to a specific number.

### 3.1 Resistance Computation — LOCKED

| Parameter | Final Value |
|---|---|
| Primary timeframe | 5min candles |
| Confirmation timeframe | 15min candles |
| Lookback depth | 200 × 5min (~16h) and 100 × 15min (~25h) |
| Pivot definition | 3-bar pivot: candle high > both neighbours |
| Minimum pivot strength | High ≥1.5% above local 10-candle average |
| Touch count for "real" resistance | ≥2 touches within ±2% price band |
| Volume confirmation | Touch volume ≥ average of 10 surrounding candles |
| Zone width | ±2% band around the level |
| Major resistance qualifier | ≥3 touches OR rejection wick ≥5% OR coincides with prior ATH |
| Maximum search distance for TP1 | +100% from entry |
| Maximum search distance for TP2 | +200% from entry |
| Minimum TP1 distance from entry | +5% (skip closer pivots as noise) |
| Psychological levels | Round MC ($100K, $250K, $500K, $1M) get +1 strength bonus |
| Recompute frequency | At entry only (locked for trade duration) |
| Phase 2 exception | Recompute TP2 only when RUNNER promotion fires |
| No-resistance fallback | ROI failsafe ladder (TP1=+35%, TP2=+70%, trail) |
| Insufficient candle history (<30 candles) | Use ROI fallback ladder, log `chart_data_insufficient` |
| API failure at entry | Use ROI emergency ladder (+25/+50/+80), flag trade |

### 3.2 TP Structure Rules — LOCKED

| Parameter | Final Value |
|---|---|
| TP1 trigger | Price reaches 95% of first-resistance zone OR +35% ROI failsafe (whichever first) |
| TP1 sell % | 50% baseline |
| TP1 reaction adjustment | +10% (sell 60%) on wick rejection / RSI>75 / declining volume; -10% (sell 40%) on clean breakout + expanding volume |
| TP1 wick vs close | First wick triggers (touch is sufficient) |
| TP1 reaction analysis window | 2 candles after trigger |
| TP1 too-close-to-TP2 merge | If TP2 within +10% of TP1, merge: TP1 sells 70%, TP2 dropped |
| TP1 gap-through handling | Sell configured % at next available tick |
| TP2 trigger | Price reaches 95% of major-resistance zone |
| TP2 sell % | 30% baseline (same Option 2c reaction-based scaling) |
| No TP2 identified | Skip directly to trailing on residual after TP1 |
| TP3 / Trailing trigger | Immediately after TP2 fires; if no TP2, after TP1 once price moves +10% beyond TP1 |
| Trail % from peak | -12% (SWING) / -10% (RUNNER-promoted) |
| Trail uses peak ROI | Yes (not peak price) |
| Trail uses close | Yes (not wick) |
| Trail floor | Never give back below +5% ROI on residual after TP1 fired |
| Hard residual hold cap | 6 hours from entry; force exit at 80% sold |

### 3.3 Runner Promotion Logic — LOCKED

| Parameter | Final Value |
|---|---|
| Earliest eligibility | After TP1 has fired (structural OR failsafe) |
| Latest eligibility | Within 30 min of TP1 fire |
| Continuation signal A | Higher high formed on 5min within 15 min of TP1 |
| Continuation signal B | HH candle volume > 1.5× avg of 10 prior candles |
| Continuation signal C | Price holding above 5min EMA20 for ≥3 consecutive candles |
| Required signals for promotion | All 3 (A AND B AND C) |
| Effect: stop | Tightens to -10% from peak; entry breakeven floor activates |
| Effect: TP2 | Cancelled if not yet fired; new TP2 set at +100% ROI OR next major resistance, whichever closer |
| Effect: residual size | Becomes 25% (was 20%) |
| Downgrade allowed? | No — once promoted, stays promoted until exit |
| Notification | Telegram message: "🚀 RUNNER PROMOTION: continuation confirmed" |
| Logging | All 3 signal values + timestamp logged for audit |

### 3.4 SCALP Handling (as Filter) — LOCKED

| Parameter | Final Value |
|---|---|
| SCALP execution mode | **REMOVED in Phase 1** |
| SCALP downgrade logic | **Repurposed as pre-entry filter** |
| Filter trigger A | `multi_tf_bearish_count >= 2` AND `near_resistance=true` |
| Filter trigger B | `near_resistance=true` AND `breakout_detected=false` AND `volume_trend=declining` |
| Filter trigger C | `multi_tf_bearish_count >= 3` AND `volume_trend=declining` |
| Filter action | BLOCK signal (do not send), log `BLOCKED_BY_SCALP_FILTER` with trigger letter |
| Volume monitoring | Dashboard counter for blocked-by-filter signals |
| Re-tune trigger | If signal volume <5/day for 3 consecutive days, loosen filter (don't restore SCALP mode) |
| Existing SCALP code | Removed from `_tp_mode_stop_config`, `swing_thresholds`, system mode classifier |

---

## 4. What Changes from Part 3 Based on This Reply

| Part 3 position | Updated position |
|---|---|
| Keep SCALP as execution mode through Phase 1.5 | **Reversed**: SCALP becomes filter in Phase 1 |
| Section 10 (SCALP Mode) | Replaced by Section 3.4 above (filter) |
| Item 17.7 in "explicitly keeping" | Removed |
| `_tp_mode_stop_config` SCALP entry | Remove |
| `swing_thresholds` SCALP key | Remove |
| System mode classifier downgrade path | Convert from mode-change to entry-filter |

All other Part 3 definitions stand as written.

---

## 5. Implementation Readiness Statement

We are **ready to begin Phase 1 implementation** with the following sign-off requirements:

**MUST be confirmed by expert before code starts:**
- All values in tables 3.1, 3.2, 3.3, 3.4 above (or specific objections noted)
- The risk inventory in Section 2 (acknowledgement, not necessarily mitigation)
- The "remove SCALP entirely" decision (final, no rollback)

**Will be confirmed during code review (not blocking):**
- Logging field names, dashboard metric names
- Exact Telegram message phrasings
- Code structure / file organisation choices

**Phase 1 deliverables (estimated 2-3 days of focused work):**
1. New `chart_resistance_detector.py` module (Section 3.1 implementation)
2. Refactor `layered_exit_system.py`: replace `swing_thresholds` with chart-anchored TP1/TP2 logic
3. Refactor `_tp_mode_stop_config`: remove SCALP, add structural-vs-failsafe distinction
4. Add SCALP filter to `ai_decision_agent.py` pre-BUY validation
5. Update `production_logger` with new event types
6. Update Telegram signal templates

**Phase 2 follow-up (estimated 2 days, starts after Phase 1 has 20+ trades):**
1. Runner promotion logic (Section 3.3)
2. Phase-2 TP2 recompute on promotion
3. Promotion notification

**Phase 3 (estimated 14 days runtime):**
1. Live monitoring against rollback criterion (>20% ROI drop = revert)
2. Tuning of resistance thresholds based on actual data
3. SCALP filter volume guardrail check

---

## 6. Final Statement to Expert

We are aligned. Specifically:

✅ Structure-based TP system — confirmed direction
✅ Option B mid-trade promotion — confirmed primary
✅ SCALP as filter (not mode) — confirmed, my Part 3 position reversed
✅ Resistance computation — locked per Section 3.1
✅ TP rules — locked per Section 3.2
✅ Runner promotion — locked per Section 3.3
✅ SCALP filter — locked per Section 3.4

**Honest confidence:** HIGH on capturing more upside, MEDIUM-HIGH on avoiding mistakes, MEDIUM on outperformance in first 50 trades. Will need 2-4 weeks of tuning post-launch.

**Biggest risks:** resistance detection quality on memecoins, gap-through behaviour, premature TP1 on healthy uptrends, logic conflicts with existing exit layers.

If you confirm the locked tables in Sections 3.1-3.4, I will start Phase 1 immediately on receipt of your reply.
