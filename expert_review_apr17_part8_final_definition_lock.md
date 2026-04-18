# Expert Review Part 8 — Final Definition Lock
**Date:** April 17, 2026
**Author:** System Architect
**Status:** RESPONSE TO EXPERT'S 7 AMBIGUITY GAPS — AWAITING SIGN-OFF
**Scope:** Close every remaining "implied but not deterministic" rule. After this doc is approved, NO trading-logic decisions are open. Build can begin.

---

## 0. How to Read This Document

The expert identified 7 areas where the blueprint is conceptually clear but not implementation-deterministic. For each, this doc provides:

- **The rule** — exact, numeric, no adjectives
- **The pseudocode** — copy-pasteable into the implementation
- **Edge cases** — explicit handling of every failure mode
- **Why this number** — short rationale so we can tune later with context

Every constant in this doc lives in `chart_resistance_detector.py` config block (Part 7 Section 2.1.5) or `layered_exit_system.py` `chart_tp_config` (Part 7 Section 2.5.1). No magic numbers.

---

## 1. GAP #1 — Resistance Selection Logic (TP1 vs TP2 Picking)

### 1.1 The rule

Given N detected resistance zones above entry, pick TP1 and TP2 by this deterministic algorithm:

```
INPUT: zones[] sorted ascending by level, entry_price

STEP 1 — Filter by distance from entry:
    candidates = [z for z in zones if 5% <= (z.level/entry - 1)*100 <= 100%]
    IF candidates is empty:
        return FAILSAFE (reason='NO_RESISTANCE_IN_RANGE_5_TO_100')

STEP 2 — Filter by minimum strength:
    candidates = [z for z in candidates if z.strength_score >= 35]
    IF candidates is empty:
        return FAILSAFE (reason='ALL_RESISTANCE_TOO_WEAK')

STEP 3 — Pick TP1 (lowest qualifying):
    TP1 = candidates[0]

STEP 4 — Pick TP2 from remaining (must be MAJOR or strength >= 60):
    tp2_candidates = [z for z in candidates[1:] 
                      if (z.is_major OR z.strength_score >= 60)
                      AND (z.level/entry - 1)*100 <= 200%]
    IF tp2_candidates is empty:
        TP2 = None  (residual will trail straight from TP1+10%)
    ELSE:
        TP2 = tp2_candidates[0]

STEP 5 — Merge check (TP1 and TP2 too close):
    IF TP2 exists AND (TP2.level - TP1.level) / TP1.level < 10%:
        Drop TP2, set TP1.merged_size_flag = True
        (caller sells 70% at TP1 instead of 50%)

STEP 6 — Quality escalation:
    IF detection_quality == 'PARTIAL' AND TP1.strength_score < 40:
        Set use_failsafe = True
        Keep TP1/TP2 in result for AUDIT logging only
        (failsafe ROI levels override structural levels at fire time)

OUTPUT: TPSelection(tp1, tp2, use_failsafe, failsafe_reason)
```

### 1.2 Edge cases

| Case | Behaviour |
|---|---|
| Only 1 zone exists, in range, strength ≥35 | TP1 = that zone, TP2 = None (trail from TP1+10%) |
| Multiple zones at exactly same distance | Sort tiebreaker: higher strength_score wins |
| All zones below entry (current price > all detected R) | Failsafe (reason='ABOVE_ALL_RESISTANCE_LIKELY_BREAKOUT') |
| Zone within 5% of entry (too close) | Excluded — would fire instantly on noise |
| Zone above +100% (too far for TP1) | Excluded as TP1; eligible as TP2 if within +200% |

### 1.3 Why these numbers

- **5% min distance:** below this, normal candle range triggers TP on entry-tick noise
- **100% max for TP1:** TP1 must be reachable; >100% is a runner outcome, not first profit-take
- **200% max for TP2:** anything beyond is a moonshot; let trail handle it
- **35 minimum strength:** below this, the zone is essentially a single noisy pivot
- **60 strength for TP2 promotion:** TP2 must be a level we'd trade against on its own
- **10% merge threshold:** two TPs within 10% of each other get over-segmented sells

---

## 2. GAP #2 — Resistance Strength Scoring

### 2.1 The rule

Single deterministic score 0–100 per zone:

```python
strength_score = (
    score_touches +        # 0-30
    score_volume +         # 0-20
    score_rejection +      # 0-20
    score_recency +        # 0-15
    score_15m_confirm +    # 0-10
    score_psych_level      # 0-5
)
# Total: max 100
```

### 2.2 Each component (deterministic formulas)

```python
# TOUCHES (0-30): linear, capped at 5 touches
score_touches = min(zone.touches, 5) * 6
# 1 touch = 6, 2 = 12, 3 = 18, 4 = 24, 5+ = 30

# VOLUME (0-20): ratio of avg touch volume to overall avg volume, capped at 2x
vol_ratio = zone.avg_touch_volume / chart_avg_volume
score_volume = min(vol_ratio, 2.0) * 10
# 1.0x = 10, 1.5x = 15, 2.0x+ = 20

# REJECTION (0-20): max wick rejection at zone (high - max(open,close)) / high
# Capped at 10% wick
score_rejection = min(zone.max_rejection_pct, 10.0) * 2
# 2% wick = 4, 5% = 10, 10%+ = 20

# RECENCY (0-15): inverse of age in candles, full points if <100 candles old
IF zone.age_candles <= 100:
    score_recency = 15
ELIF zone.age_candles <= 200:
    score_recency = 15 - (zone.age_candles - 100) * 0.10  # decay 0.10/candle
ELSE:
    score_recency = 5  # floor

# 15M CONFIRMATION (0-10): binary
IF any 15m candle high falls within zone band:
    score_15m_confirm = 10
ELSE:
    score_15m_confirm = 0

# PSYCH LEVEL (0-5): binary
IF zone.level is within 3% of any of [100K, 250K, 500K, 1M] MC:
    score_psych_level = 5
ELSE:
    score_psych_level = 0
```

### 2.3 Worked example

Zone at $0.000180 (above current $0.000150):
- 4 pivot touches → score_touches = 24
- Avg touch vol 1.8x avg → score_volume = 18
- Max wick rejection 6% → score_rejection = 12
- Most recent touch 50 candles ago → score_recency = 15
- 15m candle high at $0.000178 (within ±2% band) → score_15m_confirm = 10
- Doesn't coincide with psych MC level → score_psych_level = 0

**Total strength_score = 79** → Major (≥3 touches), strong TP candidate.

### 2.4 Major classification (binary, separate from score)

```python
zone.is_major = (
    zone.touches >= 3
    OR zone.max_rejection_pct >= 5.0
    OR zone.coincides_with_ath
)
```

Note: a zone can have strength=58 but still be major (e.g., 1 strong wick at ATH). Scoring and major classification are independent inputs to TP selection.

---

## 3. GAP #3 — Breakout vs Rejection Rules at TP

### 3.1 The rule (when price reaches TP1 or TP2 trigger)

When `current_price >= trigger_price` (where `trigger_price = zone.level * 0.95`), look at the next 2 closed 5m candles to classify reaction:

```python
def classify_reaction(state, zone_level, candles_5m_since_trigger):
    """
    Returns: 'STRONG_BREAKOUT' | 'WEAK_REJECTION' | 'SIDEWAYS'
    """
    # Need at least 2 closed candles to classify
    IF len(candles_5m_since_trigger) < 2:
        return 'SIDEWAYS'  # default — sell baseline %
    
    last_2 = candles_5m_since_trigger[-2:]
    prior_10 = candles_5m_since_trigger[-12:-2]  # 10 candles before reaction window
    avg_prior_vol = mean(c.volume for c in prior_10) if prior_10 else last_2[0].volume
    
    # STRONG_BREAKOUT (clean continuation through resistance)
    closes_above_zone = sum(1 for c in last_2 if c.close > zone_level)
    vol_expanding = last_2[1].volume > 1.2 * avg_prior_vol
    
    IF closes_above_zone == 2 AND vol_expanding:
        return 'STRONG_BREAKOUT'
    
    # WEAK_REJECTION (wick into zone, close below, no volume)
    has_rejection_wick = any(
        c.high > zone_level * 1.02 AND c.close < zone_level
        for c in last_2
    )
    vol_declining = last_2[1].volume < 0.9 * avg_prior_vol
    
    IF has_rejection_wick AND (vol_declining OR not vol_expanding):
        return 'WEAK_REJECTION'
    
    # Default
    return 'SIDEWAYS'
```

### 3.2 Sell adjustments (apply to baseline)

```python
# Baselines
TP1_BASELINE = 50%
TP2_BASELINE = 30%

# Adjustments by reaction
IF reaction == 'STRONG_BREAKOUT':
    sell_pct = baseline - 10  # hold more for continuation
ELIF reaction == 'WEAK_REJECTION':
    sell_pct = baseline + 10  # take more, structure failing
ELSE:  # SIDEWAYS
    sell_pct = baseline

# Special case: tp1_merged
IF state.tp_zones.tp1_merged:
    sell_pct = 70  # overrides baseline+adjustment
```

### 3.3 Reaction window timing

- **Wait window:** up to 2 closed 5m candles (10 minutes max) after trigger fires
- **No infinite wait:** if 10 minutes elapse with no clear classification, default to SIDEWAYS and execute baseline sell
- **Gap-through case:** if `current_price >= zone_level * 1.10` on first tick (price gapped 10%+ past trigger), skip reaction analysis — execute SIDEWAYS sell immediately, log `chart_tp_gap_through`

### 3.4 Edge cases

| Case | Behaviour |
|---|---|
| Price reaches trigger then immediately drops -5% before window completes | Execute SIDEWAYS sell at current price (don't wait for full window if losing money) |
| Volume data missing for prior_10 baseline | Fall back to last_2[0].volume as baseline — log WARN |
| Trigger fires on first candle ever monitored | Use SIDEWAYS (no prior context to classify) |

---

## 4. GAP #4 — Runner Promotion Conditions

### 4.1 The rule (Phase 2)

ALL three signals must be true within the eligibility window:

```python
def check_runner_promotion(state, candles_5m_since_tp1):
    # Eligibility window
    IF not state.tp1_fired OR state.runner_promoted:
        return False
    minutes_since_tp1 = (now - state.tp1_fire_time).total_seconds() / 60
    IF minutes_since_tp1 > 30:
        return False
    
    # Need at least 3 candles since TP1 (15 minutes of data)
    IF len(candles_5m_since_tp1) < 3:
        return False
    
    # ─── SIGNAL A: Higher High ─────────────────────────────
    # The post-TP1 max high must exceed pre-TP1 max high by ≥3%
    pre_tp1_high = max(c.high for c in candles_5m_pre_tp1[-20:])  # last 20 pre-TP1 candles
    post_tp1_high = max(c.high for c in candles_5m_since_tp1[:6])  # first 6 post (30min)
    signal_a = (post_tp1_high - pre_tp1_high) / pre_tp1_high >= 0.03
    
    # ─── SIGNAL B: Volume Expansion ─────────────────────────
    # The HH candle's volume must be ≥1.5x the avg of 10 candles before HH
    IF signal_a:
        hh_idx = argmax(c.high for c in candles_5m_since_tp1[:6])
        hh_candle = candles_5m_since_tp1[hh_idx]
        prior_10 = (candles_5m_pre_tp1 + candles_5m_since_tp1[:hh_idx])[-10:]
        avg_vol = mean(c.volume for c in prior_10)
        signal_b = hh_candle.volume >= 1.5 * avg_vol
    ELSE:
        signal_b = False
    
    # ─── SIGNAL C: EMA20 Hold ───────────────────────────────
    # Price closes above 5m EMA20 for ≥3 consecutive candles
    ema20 = compute_ema(all_candles_5m, period=20)
    last_3_closes = [c.close for c in all_candles_5m[-3:]]
    last_3_emas = ema20[-3:]
    signal_c = all(close > ema for close, ema in zip(last_3_closes, last_3_emas))
    
    return signal_a AND signal_b AND signal_c
```

### 4.2 Definitions (the expert's specific questions)

| Question | Answer |
|---|---|
| **What % is a "higher high"?** | ≥3% above the pre-TP1 max-high of the last 20 candles |
| **What timeframe for HH?** | 5-minute candles, measured within first 30 minutes after TP1 fire |
| **What counts as volume expansion?** | The HH candle's volume must be ≥1.5x the rolling 10-candle avg of candles immediately preceding it |
| **How long must continuation persist?** | EMA20 hold for ≥3 consecutive 5m candles (15 minutes minimum) |
| **What's the eligibility window?** | TP1 must have fired within last 30 minutes; promotion can only fire once |

### 4.3 Effects when promotion fires

```python
def apply_runner_promotion(state, chart_data):
    state.runner_promoted = True
    state.runner_promotion_time = now()
    
    # 1. Stop tightens to entry breakeven
    state.stop_price = state.entry_price
    
    # 2. Trail tightens to 10% from peak (was 12% for SWING)
    # (handled in trail check via state.runner_promoted flag)
    
    # 3. Recompute TP2 if not yet fired
    IF not state.tp2_fired:
        zones = detect_zones(chart_data.candles_5m, chart_data.candles_15m, chart_data.current_price)
        # Find next major resistance above current TP1, OR +100% ROI, whichever closer
        runner_tp2_struct = next(
            (z.level for z in zones.resistance_zones 
             if z.level > state.entry_price * 1.30 AND z.is_major),
            None
        )
        runner_tp2_roi = state.entry_price * 2.0  # +100% ROI
        IF runner_tp2_struct:
            state.tp_zones.tp2_price = min(runner_tp2_struct, runner_tp2_roi)
        ELSE:
            state.tp_zones.tp2_price = runner_tp2_roi
        state.tp_zones.tp2_source = 'runner_promotion_recompute'
    
    # 4. Notification
    send_runner_promotion_telegram(state)
    log_event('runner_promoted', signals_audit_dict)
```

### 4.4 Edge cases

| Case | Behaviour |
|---|---|
| 2/3 signals true | NOT promoted (AND-rule, no partial promotion) |
| All 3 signals true at minute 31 (1 min late) | NOT promoted (window expired) |
| Already promoted, signals fire again | Ignored (no re-promotion) |
| TP1 fired via failsafe, not structural | STILL eligible for promotion (failsafe TP1 fire still counts as TP1) |
| Signal A true but EMA20 not yet computable (<20 candles) | NOT promoted (signal C cannot evaluate) |

---

## 5. GAP #5 — Fallback Interaction Priority

### 5.1 The rule

When TP1 fires, the priority is determined ONCE at signal-creation time and locked for the trade's lifetime:

```python
# At signal creation (in ai_decision_agent.py):
tp_selection = select_tp_zones(zones_result, entry_price)
state.tp_zones = {
    'use_failsafe': tp_selection.use_failsafe,
    'tp1_price': tp_selection.tp1.level if tp_selection.tp1 else None,
    'tp2_price': tp_selection.tp2.level if tp_selection.tp2 else None,
    'failsafe_tp1_roi': 35.0,
    'failsafe_tp2_roi': 70.0,
    ...
}
```

**Priority at TP fire time:**

```python
def determine_tp1_trigger(state):
    IF state.tp_zones.use_failsafe:
        # Failsafe path — use ROI
        return state.entry_price * (1 + 35/100)
    ELSE:
        # Structural path — use zone level (95% of zone)
        return state.tp_zones.tp1_price * 0.95
```

### 5.2 Conflict resolution table

| Scenario | Active Trigger | Why |
|---|---|---|
| `use_failsafe=False`, structural TP1 at +25% | +25% (structural) | Structure available, use it |
| `use_failsafe=False`, structural TP1 at +50% | +50% (structural) | Same |
| `use_failsafe=True` (no structure detected) | +35% (failsafe) | No structure, ROI failsafe |
| `use_failsafe=False`, structural TP1 at +25%, but price never reaches +25% | Trail/stop/time-pressure handles exit | TP1 just doesn't fire |
| `use_failsafe=False`, structural TP1 at +25%, but +35% ROI hit first (gap up) | +25% (structural) — fires at next tick when price ≥ +25% trigger | Structural path doesn't have ROI fallback mid-trade — that would be flip-flopping |
| `use_failsafe=False`, structural TP1 at +80%, price ranges +30 to +50% for hours | TP1 doesn't fire; trail/time-pressure exits | Structure said TP1 was at +80%; we trust the structure |

### 5.3 Critical rule

**Once `use_failsafe` is set at signal creation, it is IMMUTABLE for the trade.** No mid-trade flipping. This prevents oscillation and makes audit trails clean.

The ONLY way structural and failsafe interact mid-trade is through the **trail/time-pressure/stop-loss** layers, which fire regardless of which TP path is active.

### 5.4 What if structural TP1 is way too high (e.g., +90%)?

This is a `select_tp_zones` design question, answered in Section 1.1 Step 1: zones above +100% from entry are EXCLUDED. So a "structural TP1 at +90%" can happen but it's bounded.

If the operator wants a tighter TP1 cap (e.g., 60%), change `TP1_MAX_DISTANCE_PCT` in config — single line.

---

## 6. GAP #6 — Timeframe Consistency

### 6.1 The rule

| Purpose | Primary Timeframe | Secondary | Rationale |
|---|---|---|---|
| Zone detection (pivots) | 5-minute | 15-minute (confirmation only) | 5m gives enough granularity for memecoin moves; 15m filters noise |
| Strength scoring | 5-minute | 15-minute (+10 confirm bonus) | Same data source |
| Reaction analysis (post-TP) | 5-minute | — | Short window (10 min); 5m is the only useful resolution |
| Runner promotion signals | 5-minute | — | Same |
| EMA20 (signal C of promotion) | 5-minute | — | Same |
| Stop-loss support | 5-minute | — | Same |
| Trail stop (peak ROI tracking) | tick-level (every monitor cycle) | — | Trail must respond fast |

### 6.2 Multi-timeframe conflict resolution

The detector internally combines 5m and 15m as follows:

```python
# Zone detection — 5m only (primary)
zones_5m = extract_pivots_and_group(candles_5m)

# 15m confirmation — additive bonus only, never contradictory
for zone in zones_5m:
    if any(c.high in zone.band for c in candles_15m):
        zone.strength_score += 10  # CONFIRM bonus
        zone.confirmed_15m = True
```

**No conflicts possible by design:** 15m can only ADD confirmation; it cannot remove a 5m-detected zone. This makes behaviour deterministic.

### 6.3 What if 5m and 15m disagree?

| 5m says | 15m says | Result |
|---|---|---|
| Strong zone at $X | No touch at $X | Zone exists, no +10 bonus |
| Strong zone at $X | Confirms touch at $X | Zone exists, +10 bonus |
| No zone at $X | Strong rejection at $X | NOT a zone (5m is primary) — but candles_15m will eventually become candles_5m on the next tick, so the zone will appear |

This means the system is **5m-anchored**. The 15m timeframe is purely confirmatory.

### 6.4 Why 5m primary

- Memecoin moves complete in 30-90 minutes typically; 5m gives 6-18 candles of resolution per move
- 1m is too noisy; multiple "pivots" per real swing
- 15m alone misses entry/exit windows
- Existing detector (`ai_data_collector.py:144`) already uses 5m — no migration needed

---

## 7. GAP #7 — Low-Structure Cases (Choppy/Noisy Charts)

### 7.1 The rule

The detector classifies every chart into ONE of three quality states. The state determines fallback behaviour:

```python
def classify_detection_quality(zones_result, current_price):
    res_in_range = [z for z in zones_result.resistance_zones 
                    if 5% <= (z.level/current_price - 1)*100 <= 100%
                    AND z.strength_score >= 35]
    sup_present = len(zones_result.support_zones) > 0
    
    # STRONG: usable resistance + at least one major
    IF len(res_in_range) >= 1 AND any(z.is_major for z in res_in_range) AND sup_present:
        return 'STRONG'
    
    # PARTIAL: some structure but missing major resistance OR low strength
    IF len(res_in_range) >= 1 AND sup_present:
        return 'PARTIAL'
    
    # INSUFFICIENT: no usable structure
    return 'INSUFFICIENT'
```

### 7.2 Behaviour by quality

| Quality | TP Behaviour | Stop Behaviour | Notes |
|---|---|---|---|
| **STRONG** | Structural TP1 + TP2 from chart | Structural support + mode-aware stop | Normal path |
| **PARTIAL** | Structural TP1 IF strength≥40, else failsafe; TP2 from chart if available | Structural support if present, else mode-aware stop | Mixed — log warning |
| **INSUFFICIENT** | Failsafe TP1 +35% / TP2 +70% | Mode-aware stop only (no structural support) | Pure ROI mode, log warning |

### 7.3 Choppy/noisy chart specific handling

The pivot detector ALREADY handles this:

1. **Volume filter** (`MIN_VOLUME_RATIO = 0.7`) drops illiquid wicks that create false pivots
2. **Min pivot strength** (`MIN_PIVOT_STRENGTH_PCT = 1.5`) requires the pivot high to exceed local average by 1.5% — filters micro-noise
3. **Zone grouping** (`ZONE_BAND_PCT = 2%`) merges noise into single zones with `touches` count showing how messy the zone is

If despite filters the chart is still pure noise, `classify_detection_quality` returns INSUFFICIENT and we use failsafe ROI.

### 7.4 "No clear resistance" examples

| Chart pattern | Detector output | TP behaviour |
|---|---|---|
| Token freshly launched, 20 candles, monotonic up | INSUFFICIENT (no pivots formed) | Failsafe +35%/+70% |
| Token in ATH discovery (always making new highs) | INSUFFICIENT (nothing above current) | Failsafe |
| Token in tight range ±3% for 100 candles | PARTIAL (zones detected but all <5% from entry, filtered out) | Failsafe |
| Token chopping ±15% with 5 false pivots | STRONG or PARTIAL (pivots aggregate into zones) | Structural |
| Token with 1 mega-rejection at 4% wick, 80 candles ago | PARTIAL (1 major zone, low recency) | Structural TP1 (it's the only level), failsafe-eligible if strength<40 |

### 7.5 Insufficient-history specifics

```python
IF len(candles_5m) < MIN_CANDLES_5M (=30):
    return ChartZonesResult(
        detection_quality='INSUFFICIENT',
        fallback_reason='SHORT_HISTORY',
        ...
    )
```

This means: any token with <2.5 hours of 5m candle history defaults to ROI failsafe. This is the right call for new launches.

---

## 8. Cross-Cutting: All Constants In One Place

For the implementer, here is the COMPLETE list of constants this system uses. Single source: `chart_resistance_detector.py` and `layered_exit_system.py`. No magic numbers anywhere else.

### 8.1 In `chart_resistance_detector.py`

```python
# ─── Pivot detection ─────────────────────────
PIVOT_NEIGHBOR_COUNT = 2
MIN_PIVOT_STRENGTH_PCT = 1.5
MIN_VOLUME_RATIO = 0.7

# ─── Zone grouping ───────────────────────────
ZONE_BAND_PCT = 0.02

# ─── Strength scoring weights ────────────────
WEIGHT_TOUCHES = 30
WEIGHT_VOLUME = 20
WEIGHT_REJECTION = 20
WEIGHT_RECENCY = 15
WEIGHT_15M_CONFIRM = 10
WEIGHT_PSYCH = 5

# ─── Touches caps ────────────────────────────
TOUCHES_CAP = 5
VOLUME_RATIO_CAP = 2.0
REJECTION_PCT_CAP = 10.0
RECENCY_FULL_CANDLES = 100
RECENCY_DECAY_END_CANDLES = 200
RECENCY_FLOOR = 5

# ─── Major classification ────────────────────
MAJOR_TOUCH_COUNT = 3
MAJOR_REJECTION_PCT = 5.0

# ─── TP selection ────────────────────────────
TP1_MIN_DISTANCE_PCT = 5.0
TP1_MAX_DISTANCE_PCT = 100.0
TP2_MAX_DISTANCE_PCT = 200.0
TP1_MIN_STRENGTH = 35
TP2_MIN_STRENGTH = 60
TP_MERGE_THRESHOLD_PCT = 10.0
PARTIAL_TP1_FAILSAFE_THRESHOLD = 40

# ─── Failsafe ROIs ───────────────────────────
TP_FAILSAFE_TP1_ROI = 35.0
TP_FAILSAFE_TP2_ROI = 70.0

# ─── History requirements ────────────────────
MIN_CANDLES_5M = 30

# ─── Psychological levels ────────────────────
PSYCH_MC_LEVELS = [100_000, 250_000, 500_000, 1_000_000]
PSYCH_LEVEL_TOLERANCE_PCT = 3.0
```

### 8.2 In `layered_exit_system.py` `chart_tp_config`

```python
# ─── TP sell sizing ──────────────────────────
TP1_SELL_BASELINE = 0.50
TP2_SELL_BASELINE = 0.30
TP1_MERGED_SELL = 0.70
SELL_ADJUSTMENT_STRONG_BREAKOUT = -0.10
SELL_ADJUSTMENT_WEAK_REJECTION = +0.10

# ─── Reaction window ─────────────────────────
REACTION_WINDOW_CANDLES = 2
GAP_THROUGH_THRESHOLD_PCT = 10.0

# ─── Trail config ────────────────────────────
TRAIL_PCT_SWING = 12.0
TRAIL_PCT_RUNNER = 10.0
TRAIL_FLOOR_ROI = 5.0

# ─── Residual cap ────────────────────────────
RESIDUAL_MAX_HOURS = 6.0

# ─── TP trigger ──────────────────────────────
TP_TRIGGER_PROXIMITY_PCT = 0.05  # fire at 95% of zone

# ─── Time pressure ───────────────────────────
TP_PARTIAL_EXIT_MIN = 60
TP_PARTIAL_EXIT_ROI_THRESHOLD = 15.0
TP_FULL_EXIT_MIN = 120
TP_FULL_EXIT_ROI_THRESHOLD = 10.0

# ─── Runner promotion (Phase 2) ──────────────
PROMOTION_WINDOW_MIN = 30
PROMOTION_HH_PCT = 0.03         # 3% above pre-TP1 high
PROMOTION_HH_LOOKBACK = 20      # last 20 pre-TP1 candles
PROMOTION_HH_LOOKAHEAD = 6      # first 6 post-TP1 candles (30min)
PROMOTION_VOL_RATIO = 1.5
PROMOTION_VOL_LOOKBACK = 10
PROMOTION_EMA_PERIOD = 20
PROMOTION_EMA_HOLD_CANDLES = 3
RUNNER_TP2_STRUCT_MIN_PCT = 30  # next major must be >+30% above entry
RUNNER_TP2_ROI_FLOOR = 100.0    # +100% ROI as ceiling
```

**Total: ~50 named constants. All tunable. None magic.**

---

## 9. Determinism Audit Checklist

For the expert: every "what if" question that could come up at runtime must have an answer. This table proves we're done:

| Question | Answer (Section reference) |
|---|---|
| What if 5 zones are detected, all in range? | TP1 = lowest, TP2 = first major above (Section 1.1) |
| What if zone strength is exactly 35? | Included in candidates (≥ comparison) (Section 1.1) |
| What if TP1 zone is at exactly 100% from entry? | Included (≤ comparison) (Section 1.1) |
| What if TP2 candidate is at exactly 200%? | Included (≤ comparison) (Section 1.1) |
| What if TP1 and TP2 are at exactly 10% apart? | Merged (< comparison) (Section 1.1) |
| What if zone has 5 touches but all on same candle? | Impossible — pivots are unique candle indices (Section 2.1) |
| What if vol_ratio is 2.5x? | Capped at 2.0x → 20 pts (Section 2.2) |
| What if zone age is >200 candles? | Floor 5 pts (Section 2.2) |
| What if 15m candles missing entirely? | confirm_bonus = 0, no error (Section 2.2) |
| What if reaction window has 1 candle? | Default SIDEWAYS (Section 3.1) |
| What if reaction window has 0 candles (impossible but)? | Default SIDEWAYS (Section 3.1) |
| What if price gaps from entry to +50% on first tick? | Gap-through path: SIDEWAYS sell immediately (Section 3.3) |
| What if all 3 promotion signals fire at minute 31? | NOT promoted, log "promotion_window_expired" (Section 4.4) |
| What if promotion fires once, signals fire again 5min later? | Ignored (state.runner_promoted=True is sticky) (Section 4.4) |
| What if structural TP1 at +25% but price hits +35% before reaching +25%? | Impossible — price must cross +25% first to reach +35% (linear) (Section 5.2) |
| What if structural TP1 fires, then ROI hits +50% with no TP2? | Trail handles it (Section 5.2 row 6) |
| What if 5m and 15m disagree? | 5m wins (Section 6.3) |
| What if token has 25 candles? | INSUFFICIENT, failsafe (Section 7.5) |
| What if every detected zone has strength <35? | Failsafe (Section 1.1 Step 2) |
| What if no zones detected at all? | INSUFFICIENT, failsafe (Section 7.4) |

**Every box checked. No ambiguity remains.**

---

## 10. What This Means for the Build

The expert's 7 ambiguity gaps were real and well-spotted. They are now closed:

| Gap | Status | Section |
|---|---|---|
| 1. Resistance selection logic | LOCKED | §1 |
| 2. Resistance strength scoring | LOCKED | §2 |
| 3. Breakout vs rejection rules | LOCKED | §3 |
| 4. Runner promotion conditions | LOCKED | §4 |
| 5. Fallback interaction | LOCKED | §5 |
| 6. Timeframe consistency | LOCKED | §6 |
| 7. Low-structure cases | LOCKED | §7 |

**Combined with Part 7 blueprint, the implementation is now fully deterministic.** Every if/else, every constant, every threshold has a single defined value. No engineer (including future-me) needs to make a judgement call mid-implementation.

### Estimated impact on Part 7 plan

- **No new files needed** — all rules fit in the planned `chart_resistance_detector.py` and `layered_exit_system.py` config blocks
- **No timeline change** — still 5 active days / 30-day wall clock
- **Risk reduction:** medium → medium-low (ambiguity was the highest residual risk)

---

## 11. Single Sentence to the Expert

> *"All 7 ambiguity gaps closed with deterministic numeric rules — 50 named constants, 20+ edge cases explicitly defined, every 'what if' answered with a section reference. Awaiting your final go-ahead to begin Phase 1 implementation."*

---

## 12. Complete Sign-Off Bundle

The build can begin once the expert confirms:

1. ✅ Part 4 Sections 3.1–3.4 (4 locked tables: resistance computation, TP rules, runner promotion, SCALP filter)
2. ✅ Part 7 (full blueprint: files, phases, rollback, timeline)
3. ✅ Part 8 (this doc — definition lock for the 7 gaps)

A "yes to all 3" unblocks immediate code work. Phase 1 first commit within 24 hours of confirmation.
