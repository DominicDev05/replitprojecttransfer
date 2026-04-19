# Continuation Entry — Detailed Specification

**Status:** DRAFT — analytical specification, NOT implemented
**Author:** System architecture review
**Date:** April 19, 2026
**Purpose:** Define a third valid entry type (`continuation_entry`) to bridge the structural mismatch between mid-phase token discovery and early-phase entry logic.

---

## 0. Context & Motivation

### Current entry rule (`ai_decision_agent.py` line 270-298)
The system today permits exactly two entry geometries when AI says BUY:

```
near_support  OR  breakout_detected_right_now
```

Anything else triggers `ENTRY_VALIDATION_BLOCK` and downgrades BUY → SKIP.

### Observed problem
Discovery (`solana_tracker_filtered_discovery.py`) surfaces tokens with min_market_cap = $80K. Pump.fun graduation is $69K. **Therefore every token we evaluate has already pumped past graduation.** By the time the AI sees it, the token is typically 50-90% off any visible local support.

The only way such a token can pass entry validation today is by triggering `breakout_detected` in the same evaluation cycle — a narrow timing window most setups miss.

### What `continuation_entry` solves
A continuation entry recognizes that a token in a confirmed uptrend, currently pulling back or consolidating after a recent impulse, is a valid entry — even when not at "support" and not breaking out *right now*. This is the standard "trend continuation" trade taught in every classical TA framework.

---

## 1. Definition of Continuation Entry

### 1.1 Formal definition
A **continuation entry** is valid when **all four** of the following are simultaneously true:

1. **Confirmed uptrend** (Section 3) — the token is in an established upward structure.
2. **One of three pattern types matched** (Section 2) — Breakout Retest, HH/HL Pullback, or Consolidation/Flag.
3. **Volume condition satisfied** (Section 4) — the volume profile is consistent with healthy continuation, not exhaustion.
4. **No risk-control violation** (Section 6) — the setup is not too extended, not capped by close resistance, and has acceptable R/R.

If any of the four fails, `continuation_entry_valid = False`.

### 1.2 How it differs from the existing two entry types

| Property | Support Entry | Breakout Entry | **Continuation Entry** |
|---|---|---|---|
| Distance from support | < 8% | Any | 8-30% (extended but trending) |
| Recent breakout required | No | Yes (this candle) | Optional — covers retest of a 1-3 candle old breakout |
| Trend confirmation required | No | No | **Yes — mandatory** |
| Volume profile required | No | Expansion | Specific to pattern type |
| Entry timing | Bounce off support | Range expansion | Mid-trend continuation |
| Stop placement reference | Just below support | Just below breakout level | Just below pattern low / recent HL |

### 1.3 Mutual exclusivity
The three entry types may **overlap** in any combination. When multiple apply, priority is defined in Section 5.2.

---

## 2. Pattern Types (explicit detection logic)

A continuation entry matches if **at least one** of these three patterns is detected. Each is evaluated independently.

### 2.1 Pattern A — Breakout Retest

**Concept:** A breakout occurred in the last 1-3 candles. Price has pulled back toward the broken level and is currently holding it as new support.

**Detection rules (all must be true):**

| # | Rule | Threshold |
|---|---|---|
| A.1 | A breakout was detected within the last N candles (5m timeframe) | N = 1, 2, or 3 candles |
| A.2 | Current price is within X% above the broken resistance level (now acting as support) | X ≤ 5% |
| A.3 | Current price has NOT closed below the broken level on any 5m candle since breakout | Strict — single close below = invalidation |
| A.4 | Current 5m candle is green OR neutral (close ≥ open × 0.99) | Allows tiny red doji |
| A.5 | The pre-breakout consolidation range was at least Y candles wide | Y ≥ 4 candles |

**What invalidates the retest** (kills A.1-A.5 even if otherwise true):
- Any 5m close below the broken level
- More than 3 candles have elapsed since breakout (pattern is "stale")
- A new lower-high formed after the breakout (failed retest signature)
- Volume on the pullback exceeded volume on the breakout candle (distribution signature)

**Required input fields** (already produced by `chart_analyzer.py`):
- `breakout_detected` (current cycle) — *also need* historical breakout flag for last 3 candles
- `swing_highs[]`, `swing_lows[]`
- Recent 5m candle close prices and volumes (last 5+ candles)
- Recent breakout level (the resistance that was broken)

### 2.2 Pattern B — HH/HL Pullback (Trend Continuation)

**Concept:** The token has printed a series of higher highs and higher lows. It is currently in a shallow pullback from the most recent peak. Volume is contracting on the pullback (healthy).

**Detection rules (all must be true):**

| # | Rule | Threshold |
|---|---|---|
| B.1 | At least 2 confirmed higher highs (HH) in last 20 candles | HH = swing high > previous swing high by ≥ 2% |
| B.2 | At least 2 confirmed higher lows (HL) in last 20 candles | HL = swing low > previous swing low by ≥ 1% |
| B.3 | Most recent swing point was a swing high (we are pulling back from it) | Index of last swing high > index of last swing low |
| B.4 | Current price is between Z_low% and Z_high% below the most recent peak | Z_low = 5%, Z_high = 15% |
| B.5 | Pullback has lasted no longer than M candles | M ≤ 8 (5m candles, ~40 min) |
| B.6 | Pullback volume average < impulse volume average × multiplier | multiplier ≤ 0.85 |

**Where:**
- "Impulse" = the candles between the last HL and last HH
- "Pullback" = the candles from the last HH to current

**What invalidates Pattern B:**
- A new lower-low (LL) prints during the pullback → trend break
- Pullback exceeds 15% from peak → too deep, trend likely broken
- Pullback volume rising sharply (≥ impulse volume) → distribution signature
- Pullback has lasted > 8 candles → not a pullback anymore, it's a new range

**Required input fields:**
- `swing_highs[]` and `swing_lows[]` with timestamps/indices
- Current price
- 5m candle volumes (last 15+ candles)
- Most recent peak price

### 2.3 Pattern C — Consolidation / Flag

**Concept:** After a sharp upward move (the "pole"), price has consolidated in a tight range. The token is currently at or breaking the upper edge of the range with returning volume.

**Detection rules (all must be true):**

| # | Rule | Threshold |
|---|---|---|
| C.1 | A sharp upward impulse occurred in the last 20 candles | Defined as a stretch where price rose ≥ 25% in ≤ 8 candles |
| C.2 | Following the impulse, price entered a tight range for K candles | K between 5 and 12 |
| C.3 | Range width (max_high - min_low) / min_low ≤ W% | W ≤ 15% |
| C.4 | Current price is in the upper third of the range | (current - min_low) / (max_high - min_low) ≥ 0.66 |
| C.5 | Volume during consolidation declined vs the impulse, AND is now expanding | Last 2 candles' avg vol > prior 5 candles' avg vol × 1.2 |
| C.6 | Range high has NOT yet been decisively broken | If broken, this is a `breakout_detected` case, not continuation |

**What invalidates Pattern C:**
- Consolidation broke downward (close below range low) — pattern failed
- Range too wide (> 15%) — not a flag, it's a chop zone
- Consolidation lasted too long (> 12 candles) — momentum stale
- Volume continued declining at the upper edge (no commitment)

**Required input fields:**
- 5m candle highs, lows, closes, volumes (last 25+ candles)
- Computed range bounds for the consolidation window

---

## 3. Uptrend Confirmation (mandatory filter)

A continuation entry **CANNOT** be valid without confirmed uptrend. This is the prerequisite that prevents the rule from firing in chop or downtrends.

### 3.1 Uptrend definition (BOTH conditions required)

**Condition 1 — Structural (HH/HL)**
- At least 2 higher highs AND at least 2 higher lows in last 25 candles (5m), OR
- The last 3 swing points show monotonically ascending lows (HL → HL → HL)

**Condition 2 — Moving Average alignment**
- Current price > 10-period 5m EMA, OR
- Current price > VWAP (session) AND VWAP slope positive over last 10 candles

Either of these MA checks satisfies Condition 2.

### 3.2 Disqualifiers (any single one kills uptrend status)

- A confirmed lower high (LH) in the last 5 candles — trend break warning
- A confirmed lower low (LL) anywhere in last 15 candles — uptrend broken
- 3+ consecutive red 5m candles with declining lows
- Current price below the most recent confirmed HL (we've broken structure)
- 15m timeframe shows downtrend (`downtrend_detected = True` from existing system)
- 1h timeframe shows close < 1h-open AND lower wick > body (rejection from above)

### 3.3 Edge case — fresh trends (insufficient swing history)

If the token has < 2 confirmed swing highs/lows (e.g., very young token, < 30 minutes of data):
- Uptrend confirmation falls back to: "current price > VWAP AND last 5 candles show net positive % change ≥ +10%"
- If even this fallback cannot evaluate, `continuation_entry_valid = False`

---

## 4. Volume Conditions

Volume is interpreted differently per pattern. We define three discrete states.

### 4.1 Volume state definitions

Let `vol_recent` = average 5m volume over last 3 candles. Let `vol_prior` = average 5m volume over the 7 candles before that.

| State | Definition |
|---|---|
| `expanding` | vol_recent ≥ vol_prior × 1.20 |
| `steady` | 0.80 ≤ (vol_recent / vol_prior) < 1.20 |
| `declining` | vol_recent < vol_prior × 0.80 |

### 4.2 Per-pattern volume requirement

| Pattern | Required volume state | Notes |
|---|---|---|
| A — Breakout Retest | `expanding` OR `steady` | Pullback volume must be < breakout candle volume (separate check, rule A invalidator) |
| B — HH/HL Pullback | `declining` during pullback, `expanding` or `steady` on the latest 1-2 candles | Healthy pullback contracts; entry near pullback end shows return of bids |
| C — Consolidation/Flag | `declining` during consolidation, `expanding` on last 2 candles | Required by rule C.5 directly |

### 4.3 Universal volume floor (all patterns)

Regardless of pattern, the absolute volume must be sufficient:
- vol_recent (3-candle avg) ≥ $5,000 USD equivalent per 5m candle
- If below this floor, set `continuation_entry_valid = False` regardless of pattern match (token is too illiquid; "continuation" is meaningless)

---

## 5. Entry Validation Integration

### 5.1 Updated entry rule

The current logic in `ai_decision_agent.py` (lines 280-296) becomes:

```
PSEUDO-CODE (for spec review only):

if downtrend AND not breakout AND near_support:
    block: DOWNTREND_SUPPORT_BOUNCE
elif near_resistance AND not breakout:
    block: NEAR_RESISTANCE_NO_BREAKOUT
elif sup_dist > 25 AND not breakout AND not continuation_entry_valid:    # ← THRESHOLD CHANGE: 15 → 25
    block: EXTENDED_FROM_SUPPORT                                          # ← AND new continuation exception
elif mid_range AND not breakout AND not continuation_entry_valid:        # ← new continuation exception
    block: MID_RANGE_NO_EDGE
elif rr_ratio < 1.5 AND not continuation_entry_valid:                    # ← new continuation exception
    block: BAD_RR_RATIO
else:
    PASS
```

The single new boolean `continuation_entry_valid` exempts a BUY from `EXTENDED_FROM_SUPPORT`, `MID_RANGE_NO_EDGE`, and `BAD_RR_RATIO` blocks. It does NOT exempt from `DOWNTREND_SUPPORT_BOUNCE` or `NEAR_RESISTANCE_NO_BREAKOUT` — those remain hard blocks because they conflict with the trend-continuation premise.

### 5.2 Priority when multiple entry types apply

If two or more of {near_support, breakout_detected, continuation_entry_valid} are True simultaneously, the priority for stop placement and TP zone selection is:

1. **Breakout** (highest) — most precise stop reference (just below breakout level)
2. **Near support** — stop just below support
3. **Continuation** (lowest) — stop just below pattern low (HL for B, range low for C, broken level for A)

Priority only matters for stop/TP reference. The BUY decision passes regardless of which entry type qualified it.

### 5.3 Logging fields (for observability)

When continuation_entry_valid = True, log:
- `entry_type = continuation`
- `continuation_pattern = A | B | C`
- `uptrend_source = HH_HL | EMA | VWAP | combined`
- `volume_state = expanding | steady | declining`
- `pullback_depth_pct = X.X` (Pattern B only)
- `range_position_pct = X.X` (Pattern C only)
- `candles_since_breakout = N` (Pattern A only)

---

## 6. Risk Controls (mandatory blockers)

Even if a pattern matches and trend is confirmed, **continuation entry is BLOCKED** when any of these fire:

### 6.1 Distance-from-peak cap

- If current price is **> 30% above** the most recent confirmed HL → BLOCK
  - Rationale: too extended even for continuation; risk of buying the top of a parabolic move

### 6.2 Resistance proximity

- If a confirmed resistance level exists within **3% above** current price → BLOCK
  - Rationale: no upside room; same logic as `NEAR_RESISTANCE_NO_BREAKOUT` for support entries
- Exception: if Pattern A (breakout retest) and the "resistance" is actually the just-broken level acting as support → not a block

### 6.3 R/R floor

- Even with continuation exemption from `BAD_RR_RATIO`, enforce a minimum R/R of **1.2:1** specifically for continuation entries
  - Rationale: relaxes the support-entry 1.5:1 rule (since we're trading mid-trend, not bouncing) but keeps a floor

### 6.4 Structure quality

- If `structure_score` (existing field) < 50 for continuation candidates → BLOCK
  - Rationale: continuation entries depend on clean trend structure; weak structure invalidates the premise

### 6.5 Market cap stagnation

- If 1h % change < +5% AND pattern is B or C → BLOCK
  - Rationale: a "continuation" without a recent up-move to continue is just a flat sideways entry

### 6.6 Multi-timeframe sanity

- If 15m timeframe shows `downtrend_detected = True` → BLOCK regardless of 5m pattern
- If 1h timeframe is bearish (close < open AND lower wick dominant) → BLOCK

---

## 7. Edge Cases (explicit handling)

### 7.1 Fake breakouts (Pattern A)
- **Definition:** Breakout candle high > resistance, but the next candle closes back below it.
- **Handling:** A.3 already invalidates this (any 5m close below broken level kills the retest).
- **Additional check:** if breakout candle's volume was < average of prior 10 candles, treat as suspicious — set continuation_entry_valid = False even if A.1-A.5 pass.

### 7.2 Failed retests (Pattern A)
- **Definition:** Price retests broken level but immediately forms a lower high after.
- **Handling:** A.4 (current candle must be green/neutral) catches some cases. Add explicit check: if the candle immediately before current is red AND closed in lower half of its range AND made a lower high vs the breakout candle high → BLOCK.

### 7.3 Choppy/sideways markets
- **Definition:** No clear HH/HL structure; price oscillating in a range without trend.
- **Handling:** Section 3 uptrend confirmation fails (no HH/HL, EMA flat). Continuation cannot trigger. Pattern C also requires the impulse precondition (C.1) which is absent in chop.

### 7.4 Low-volume continuations
- **Handling:** Section 4.3 universal volume floor (≥ $5K per 5m candle) blocks these. Pattern-specific volume rules (Section 4.2) further restrict.

### 7.5 Fast pumps (large candles)
- **Definition:** Token prints 1-2 candles of +30% each, then stalls.
- **Handling:**
  - Section 6.1 (distance-from-peak cap, 30%) catches the top.
  - Pattern B requires 5-15% pullback depth (B.4); if no pullback yet, pattern doesn't match.
  - Pattern C requires consolidation of ≥ 5 candles (C.2); a 1-2 candle pause doesn't qualify.
- **Net result:** fast pumps cannot trigger continuation entry until they consolidate or pull back.

### 7.6 Insufficient candle history
- **Definition:** Token < 30 minutes old, fewer than 6 5m candles available.
- **Handling:**
  - Pattern A requires last 3 candles + breakout history → may not be evaluable; return False.
  - Pattern B requires 20-candle window → return False.
  - Pattern C requires 20-candle window for impulse + range → return False.
  - Section 3.3 fallback uptrend may apply, but with no pattern, continuation cannot trigger.
- **Net result:** young tokens default to existing support/breakout logic.

### 7.7 Gap candles (missing data)
- **Definition:** Some 5m candles missing from the OHLCV feed.
- **Handling:** If > 1 missing candle in the evaluation window, set continuation_entry_valid = False and log `INSUFFICIENT_CANDLE_DATA`.

### 7.8 Wick-dominated candles
- **Definition:** Candle body < 20% of (high - low).
- **Handling:** Doji/wick candles should NOT count as confirmation candles for A.4 (current candle green/neutral). Require body ≥ 30% of total range for any "current candle" check.

### 7.9 Inverted volume (buy/sell imbalance unknown)
- **Definition:** Volume data available but no buy/sell breakdown.
- **Handling:** Spec uses raw volume only; buy/sell ratio is not required. If buy/sell data IS available, prefer states where buy_volume / total_volume ≥ 0.55 in last 3 candles.

### 7.10 Multiple pattern matches
- **Handling:** continuation_entry_valid = True if ANY of A/B/C pass. Log all matched patterns. For stop/TP reference, use the pattern with the most precise level (priority: A > B > C).

---

## 8. Interaction with Scoring System

### 8.1 Score thresholds (no change to AI prompt)

The current backend thresholds remain:
- Quality ≥ 55
- Timing ≥ 50
- Confidence ≥ 50

**Continuation entry does NOT lower these thresholds.** The AI must still produce a qualifying score for the BUY decision; continuation only changes whether that BUY survives entry validation.

### 8.2 Optional Quality bonus (recommended)

When continuation_entry_valid = True AND pattern = A (breakout retest) — the highest-confidence continuation type — apply a +5 bonus to the displayed timing score for logging/observability. Does NOT change the underlying AI score, just annotates it.

### 8.3 Position sizing interaction

Existing position sizing (FULL/HALF/QUARTER) uses Q+T scores. Continuation entries should additionally apply this rule:

| Continuation pattern | Position size cap |
|---|---|
| A — Breakout Retest | No cap (use existing Q+T sizing) |
| B — HH/HL Pullback | Cap at HALF (regardless of Q+T) |
| C — Consolidation/Flag | Cap at HALF (regardless of Q+T) |

Rationale: pattern A is the highest-conviction continuation type (clear level, recent confirmation). B and C have more room for interpretation, so size more conservatively until win-rate data validates them.

### 8.4 TP mode interaction

Continuation entries should NOT auto-promote to RUNNER mode. The system mode classifier (`replit.md` System Mode Classifier section) requires breakout + expanding vol + 3TF alignment for RUNNER. Continuation entries that meet these criteria still qualify; ones that don't, default to SWING. SCALP downgrade rules still apply normally.

---

## 9. Expected Impact

### 9.1 Signal volume estimate

Based on the ~3-hour log window analyzed (20+ WAIT→BUY upgrades all blocked by ENTRY_VALIDATION):

| Block reason | Frequency in window | Expected continuation rescue rate |
|---|---|---|
| EXTENDED_FROM_SUPPORT (~80%) | 16 cases | ~40-50% would match Pattern B or C |
| MID_RANGE_NO_EDGE (~10%) | 2 cases | ~30% would match Pattern C |
| BAD_RR_RATIO (~10%) | 2 cases | ~20% would match Pattern A retest |

**Projected effect:** roughly 6-9 additional BUYs per ~3-hour window → **~5-8 additional signals per day**.

Combined with the existing 1-2 signals/day, this approaches the user-stated target of ~10 signals/day.

### 9.2 Win-rate projection

This is where honest uncertainty must be acknowledged:

- **Best case:** continuation entries are textbook trades; win rate similar to current (~target 80%) or slightly better since trend is already confirmed.
- **Realistic case:** continuation entries have a slightly lower win rate (~65-75%) but higher average R/R per trade because we're entering with momentum already established.
- **Worst case:** false positives in pattern detection (especially Pattern B) trigger BUYs at local tops just before pullback exhaustion. Win rate drops to ~55-60%.

**Mitigation:** the position-size caps in Section 8.3 (HALF for B/C) limit downside if win rate disappoints. The 30% extension cap (Section 6.1) and resistance proximity check (Section 6.2) cap individual loss size.

### 9.3 Validation plan (post-implementation)

After deployment, instrument and track for at least 7 days:
- Continuation entries grouped by pattern (A/B/C)
- Win rate per pattern
- Average R/R realized per pattern
- False-positive rate (entries that hit stop within 30 min)
- Comparison against support/breakout entry win rates from same window

If pattern B or C shows < 50% win rate after 20 trades, consider tightening their thresholds or removing them. Pattern A is least at risk because it requires confirmed prior breakout.

### 9.4 Signals NOT addressed by this change

Continuation entry does NOT help with:
- Tokens that pumped > 30% then stalled with no pullback (caught by Section 6.1)
- Tokens in confirmed downtrends (caught by Section 6.6)
- Tokens with no recent impulse (caught by Section 6.5)
- Tokens with too-close resistance (caught by Section 6.2)

These remain valid SKIPs. The change is targeted at the specific geometry "trending up, mid-pullback, healthy volume" — which is exactly what a Pump.fun winner mid-cycle looks like.

---

## 10. Summary of Changes Required (for implementation phase)

This section is the blueprint for the eventual implementation task. Listed here only for review completeness — **NOT being built in this spec.**

| File | Change | Estimated lines |
|---|---|---|
| `chart_analyzer.py` | Add detection for Patterns A/B/C; add HH/HL counter and pullback metrics; expose `continuation_entry_valid`, `continuation_pattern`, `pullback_depth_pct`, `range_position_pct`, `candles_since_breakout` in mode_signals | ~250-350 |
| `ai_decision_agent.py` | Modify entry validator (lines 280-296): change `> 15` to `> 25`, add `not continuation_entry_valid` exemption to three rules | ~10-15 |
| `ai_decision_agent.py` | Add Section 6 risk-control checks before allowing continuation exemption | ~30-50 |
| `ai_data_collector.py` | Ensure last 25 5m candles + volume + swing data are passed to chart_analyzer | ~10-20 |
| `production_logger.py` | Add log event types: `continuation_entry_valid`, `continuation_pattern_matched`, `continuation_blocked_by_risk_control` | ~15 |
| `unified_sender.py` | Add entry-type indicator to signal messages (e.g., "Entry: Continuation [Retest]") | ~20 |

**Total estimated implementation:** ~350-500 lines across 5 files. Single feature flag gate recommended (`USE_CONTINUATION_ENTRY` env var, default false during initial validation).

---

## 11. Open Questions for Reviewer

Before implementation, please confirm or override the following decisions:

1. **Threshold tuning:** the 30% distance-from-peak cap (Section 6.1) is a guess. Should this be tighter (25%) or looser (35%)?
2. **Pullback depth (B.4):** 5-15% range. Some Pump.fun winners show shallower (3-5%) or deeper (15-25%) pullbacks. Adjust?
3. **Position-size cap (8.3):** is HALF appropriate for Pattern B/C or should it be QUARTER initially?
4. **Pattern C strictness:** the consolidation requirement (5-12 candles, < 15% wide) may be too strict for fast Pump.fun timeframes. Loosen to 3-15 candles?
5. **Should continuation entries respect a separate cooldown** (e.g., no continuation entry within 10 min of a previous SKIP/SELL on same token)?
6. **Mode classifier interaction:** should a confirmed Pattern A automatically allow RUNNER promotion (it's the strongest continuation signal) or stay at SWING?
7. **Optional bonus check:** should the AI prompt itself be informed when `continuation_entry_valid = True` so it can factor this into its own confidence? Or keep it as a backend-only post-hoc gate (current proposal)?

---

## End of Specification

This document is purely analytical. No code has been changed. Awaiting reviewer feedback before producing implementation tasks.
