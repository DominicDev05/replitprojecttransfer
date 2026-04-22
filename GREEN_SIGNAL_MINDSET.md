# Green-Signal Mindset: Adding Positive Confirmation to the Buy Pipeline

**To:** External trading expert
**From:** System engineer + operator
**Date:** Apr 22, 2026
**Re:** Architectural shift proposal — moving from negative-only filtering to negative-filter + positive-confirmation
**Status:** Proposal for your review BEFORE we build it

---

## 1. The realization

The bot is currently asymmetric. We have a lot of "this looks bad, don't trade" rules and almost no "this looks good, definitely trade" rules. That makes our default behavior: **"AI says BUY → run a checklist of negatives → if nothing fires, take the trade at QUARTER size."**

The operator put this very plainly: *"We're checking the market saying 'this looks bad, avoid' or 'this is okay, buy.' We also want to see 'this looks good, let's buy', right?"*

That framing is correct, and it explains a structural weakness in the system. **Passing all our negative filters does not equal having edge.** A token can clear the security gate, not be in a downtrend, not be near resistance, not be mid-range, have an OK Q/T score from the AI — and still be a coin flip with no actual catalyst. That's how we end up firing 10 signals/day where 6–7 break even and 3–4 lose big.

This document proposes the architectural fix. We will ship Fixes 1–3 from the previous response first (those stop the bleeding from bad WAIT-upgrades and giveback exits). This is the next layer after that.

---

## 2. Why this matters specifically for memecoins

Negative filtering matters more for memecoins than for stocks/forex because losses are unbounded — a rug goes to -90%, a single 5m candle can drop -30%. So we cannot remove negative filters; one ungated rug eats five winners' profit.

But negative filters ALONE produce a portfolio of trades that all share one property: "nothing was visibly wrong at entry." That is a much weaker condition than "something was visibly right at entry." The first set is dominated by noise; the second set has actual edge.

The right architecture is not "switch from negative to positive." It is **two independent stages**:

1. **Negative filter** (don't lose your shirt): security gate, downtrend block, near-resistance block, mid-range block, falling knife. We have most of this; Fixes 1–3 round it out.
2. **Positive confirmation** (only spend conviction on real setups): require active evidence of edge. **This is what's missing.** Today this layer exists in fragments and is mostly used for sizing-up high-conviction trades, not as a gate that low-conviction trades must clear.

The proposal below adds stage 2 as a real gate.

---

## 3. What positive signals do we already have, and where do they live?

We are not building from scratch. The signals exist; they are just not being used as confirmation gates. An audit of the codebase:

| Signal | Where it lives | Currently used as |
|---|---|---|
| **Breakout detection** | `mode_signals['breakout_detected']` | Input to RUNNER mode classification + exempts from EXTENDED_FROM_SUPPORT block. Not a buy-gate. |
| **Volume expansion** | `mode_signals['volume_trend'] == 'expanding'` | Required for RUNNER mode confidence. Not a buy-gate. |
| **Multi-timeframe alignment** | `mode_signals['multi_tf_alignment']` (0–4) and `multi_tf_bearish_count` | Used to override RUNNER → SWING. Not a buy-gate. |
| **Continuation pattern** | `continuation_entry_detector.py` (HH/HL pullback, breakout retest, flag) | Behind `USE_CONTINUATION_ENTRY` feature flag, currently OFF. Designed but not in production. |
| **Near-support entry** | `mode_signals['support_distance_pct']` < 8 + not downtrend | Used as one of three "entry types" for sizing, but no penalty for absence. |
| **AI Quality / Timing scores** | `data['token_quality']['score']`, `data['entry_timing']['score']` | Used as floors (skip below threshold). NOT used as ceilings (require above threshold for size). |

Every one of these is a real positive signal. Three of them already produce structured data inside `mode_signals`. We just don't use them as a requirement.

---

## 4. The proposed architecture

We introduce a **Positive Confirmation Tier** that runs after negative validation and before the position-size assignment. The tier determines BOTH whether the trade fires AND what size it fires at.

### Tier table

| Tier | Required positive signals | Position size | Expected mix |
|---|---|---|---|
| **A — Conviction** | (Breakout OR continuation valid) AND volume expanding AND MTF alignment ≥ 3 AND Q ≥ 75 AND T ≥ 70 | FULL | ~10% of signals |
| **B — Solid** | At least 2 of: {breakout, continuation, near-support, volume expanding, MTF aligned ≥ 2}, AND Q ≥ 65 AND T ≥ 60 | HALF | ~30% of signals |
| **C — Marginal** | AI BUY + at least 1 positive signal from the set above + Q ≥ 55 AND T ≥ 50 | QUARTER | ~30% of signals |
| **D — No edge** | Passes negatives but ZERO positive signals fire | **SKIP** ← new | ~30% of signals (eliminated) |

The new behavior is the last row. Today, a trade in the "D" bucket goes through at QUARTER size because nothing said no. Under this proposal, **the absence of a green signal is itself a reason to not trade**. We don't punish; we just don't engage.

### Flow

```
AI says BUY
    ↓
Negative validation (existing)
    ↓ (if pass)
Positive confirmation tier (NEW)
    ↓
Tier = A / B / C  → trade at corresponding size
Tier = D          → SKIP with reason NO_POSITIVE_CONFIRMATION
```

### What this is NOT

- **Not a replacement for negative filters.** They run first and have full veto power. A breakout token that is also a confirmed rug still gets blocked. A token in a downtrend that has a beautiful continuation pattern still gets blocked. Stage 1 supremacy is preserved.
- **Not a change to the AI Decision Agent.** The AI still produces BUY/WAIT/SKIP and the Q/T scores. We are adding a layer on top of what it produces, not changing how it produces it.
- **Not a change to exit logic.** Exits remain mode-aware (SCALP/SWING/RUNNER) as today. This is purely an entry-side layer.

---

## 5. Expected impact

**Signal volume:** drops from ~10/day to ~4–6/day. This is the point. The volume cut is mostly the C/D bucket — trades that today fire at QUARTER size with no real edge.

**Win rate on remaining signals:** we expect the average trade to have actual conviction behind it. Hard to estimate without backtest, but the directional claim is: **the median trade improves because we stop diluting our averages with no-edge entries.**

**Risk profile:** unchanged or improved. We are not loosening any negative filter. We are raising the bar on the positive side. Worst case is signal volume too low (we tune thresholds down). Best case is significantly fewer breakeven/loss trades.

**Operator-side:** ~5 signals/day means more capital per signal, less manual filtering load, and a clearer mental model of "every signal the bot sends has a specific reason it looks good."

---

## 6. Sequencing relative to Fixes 1–3

Order matters here:

1. **Ship Fixes 1–3 first** (WAIT→BUY tightening, 5m downtrend extension + falling knife, first-LH exit). These are the bleeding-stoppers. Run for 1 week, measure.
2. **Then build this Positive Confirmation Tier.** Behind a feature flag (`USE_POSITIVE_CONFIRMATION_TIER`, default off). Ramp gradually.
3. **Compare two weeks of data** — Fixes 1–3 alone vs. Fixes 1–3 + this tier. Decide whether to keep the tier on, soften thresholds, or roll back.

The reason for sequencing: if we ship both at once, we cannot tell which change is responsible for the volume drop or the ROI change. Layering them lets us measure each.

---

## 7. Open questions for the expert

1. **Tier composition.** Are the signals in our positive-signal set the right ones for memecoins? In particular — do you weight breakout above continuation, or treat them as equivalent? Is volume expansion a real edge signal on Pump.fun-stage tokens, or does it just confirm what you already see in price?

2. **Threshold calibration on the AI scores.** Tier A demands Q≥75 / T≥70. Tier B demands Q≥65 / T≥60. These are eyeballed. Do you have a view on whether the AI's score distribution is well-calibrated (i.e. is a 75 actually meaningfully different from a 65, or are the scores noisy enough that the bands should be wider)?

3. **The "D bucket" SKIP behavior.** Is "no positive signal = skip" the right call for memecoins, or should D become a MICRO-size trade (1/8 of base) so we still keep some optionality on the unknowns? We previously rejected MICRO; this is the case where it might actually have a role.

4. **Multi-timeframe alignment threshold.** Tier A requires MTF ≥ 3 (out of 4 timeframes bullish). Realistic for 5m-horizon memecoin trades, or too strict on tokens that just launched and don't have 1h data?

---

## 8. Bottom line

The current bot answers "is this trade safe enough to take?" The proposed bot answers two questions in sequence: "is this trade safe enough to take?" AND "is there a specific reason this trade looks good?" Both must be yes. If either is no, we don't trade.

This is a small architectural change with a big behavioral change. We're not rewriting the system. We're adding one tier between the existing negative filter and the existing position-sizer. Most of the signals it consumes are already being computed. We're just promoting them from advisory to required.

If you sign off, the build order is: Fixes 1–3 → measure 1 week → build this tier behind flag → measure 1 week → decide.

— Engineer + Operator
