# Expert Review Part 7 — Full Implementation Blueprint
**Date:** April 17, 2026
**Author:** System Architect
**Status:** READY FOR EXPERT SIGN-OFF — IMPLEMENTATION FROZEN UNTIL APPROVED
**Scope:** Complete, end-to-end engineering plan for the chart-anchored TP rebuild. Every file, every function, every parameter, every test, every rollback step. No "we'll figure it out" anywhere.

---

## 0. Executive Summary

We are replacing the fixed-ROI TP ladder with a **chart-anchored, structure-driven exit system** that:
1. Reads actual support/resistance from the chart (extending the working detector at `ai_data_collector.py:144-177`)
2. Sells at price levels that matter (TP1 = first overhead resistance, TP2 = major resistance)
3. Trails the residual after structural exits
4. Falls back to ROI-based exit (+35%) when structure is unclear
5. Can promote SWING → RUNNER mid-trade based on real continuation signals (not pre-trade prediction)
6. Removes SCALP as an execution mode and reuses its logic as a pre-entry filter

**Effort:** ~2-3 days of focused implementation + 14-day live validation
**New code:** ~600 lines new, ~400 lines refactored
**Files touched:** 8 production files, 3 new files
**Risk:** MEDIUM (logic-conflict risk in `layered_exit_system.py` is the main concern)
**Rollback:** Single env-var flag (`USE_CHART_ANCHORED_TP=false`) instantly reverts to existing fixed ladder

---

## 1. Architecture Overview

### 1.1 Component diagram (data flow)

```
┌────────────────────┐
│  DexPaprika /      │
│  BirdEye candles   │ (existing data source)
└─────────┬──────────┘
          │
          ▼
┌────────────────────────────────────┐
│  chart_resistance_detector.py      │ ← NEW MODULE
│  - detect_resistance_zones()       │
│  - detect_support_zones()          │
│  - select_tp1_tp2()                │
│  - compute_strength_score()        │
└─────────┬──────────────────────────┘
          │  returns: {tp1_zone, tp2_zone, support_zone,
          │            confidence, fallback_used}
          ▼
┌────────────────────────────────────┐
│  ai_decision_agent.py              │ ← MODIFIED
│  - SCALP filter (pre-BUY block)    │
│  - attaches TP zones to BUY result │
└─────────┬──────────────────────────┘
          │  returns: BUY decision + tp_zones
          ▼
┌────────────────────────────────────┐
│  start_bot.py / signal pipeline    │ (existing)
│  - sends Telegram signal           │
│  - starts monitoring               │
└─────────┬──────────────────────────┘
          │
          ▼
┌────────────────────────────────────┐
│  layered_exit_system.py            │ ← HEAVILY MODIFIED
│  - chart-anchored TP triggers      │
│  - ROI failsafe at +35%            │
│  - mode-aware stop config          │
│  - runner promotion logic (Phase 2)│
└─────────┬──────────────────────────┘
          │  exit decisions
          ▼
┌────────────────────────────────────┐
│  unified_sender.py                 │ ← MODIFIED (formats)
│  - TP fire messages                │
│  - promotion notifications         │
└────────────────────────────────────┘
```

### 1.2 What's new vs reused

**NEW (3 files):**
- `chart_resistance_detector.py` — the chart structure analyser
- `chart_resistance_detector_validator.py` — offline validation harness against manually-marked charts
- `tests/test_chart_resistance_detector.py` — unit + integration tests

**MODIFIED (8 files):**
- `ai_data_collector.py` — extend `_get_support_resistance` to return zones with metadata
- `ai_decision_agent.py` — add SCALP-as-filter pre-BUY block; attach `tp_zones` to BUY result
- `layered_exit_system.py` — replace `swing_thresholds`, add chart-trigger logic, runner promotion
- `token_monitoring_manager.py` — pass `tp_zones` into monitor state; persist for recovery
- `token_tracking_state.py` — add `tp_zones` and `runner_promoted` fields to state
- `unified_sender.py` — new Telegram message templates
- `production_logger.py` — new event types for audit trail
- `start_bot.py` — wire new SCALP filter blocks into signal pipeline

**REMOVED / DEPRECATED:**
- `layered_exit_system.py:468-472` — `scalp_thresholds` (SCALP is no longer a mode)
- `layered_exit_system.py:474-479` — `swing_thresholds` (replaced by chart-anchored)
- `layered_exit_system.py` — universal +20% TP fallback path (already skipped for mode tokens)
- Hybrid stop MODE_A/B/C use for SWING (kept for legacy MODE_A weak-token path; SWING uses `_tp_mode_stop_config` exclusively)

**KEPT (untouched, do not modify):**
- `super_ai_engine.py` (LOCKED file)
- `adaptive_conviction_system.py` (LOCKED file)
- `buy_signal_ai_learning.py` (LOCKED file)
- All security gates (`pumpfun_security_gate.py`, etc.)
- ENTRY_NOT_ACCEPTED 7-min gate
- Support break exit logic
- Severe support break -30% emergency exit
- WAIT→BUY upgrade system
- Entry validation gates (downtrend, near-resistance, R/R)

---

## 2. Phase 1 — Resistance Detector + TP1/TP2 Logic

**Duration:** 1.5 days
**Goal:** Working chart-anchored TP1/TP2 in production for SWING-mode trades. Runner promotion deferred to Phase 2.
**Behind feature flag:** `USE_CHART_ANCHORED_TP` (default: false initially, flipped after validator passes)

### 2.1 New module: `chart_resistance_detector.py`

**Location:** project root
**Estimated size:** 320 lines
**Dependencies:** None new (uses stdlib only)

#### 2.1.1 Public API

```python
def detect_zones(
    candles_5m: list[dict],
    candles_15m: list[dict],
    current_price: float,
    entry_price: float | None = None,
) -> ChartZonesResult:
    """
    Returns ranked resistance and support zones with metadata.
    """

def select_tp_zones(
    zones_result: ChartZonesResult,
    entry_price: float,
) -> TPSelection:
    """
    From all detected resistance zones, pick TP1 and TP2 per locked rules.
    Returns TPSelection with explicit fallback flag if no usable structure.
    """
```

#### 2.1.2 Data classes

```python
@dataclass
class ResistanceZone:
    level: float                  # mid-price of zone
    band_low: float               # level * 0.98
    band_high: float              # level * 1.02
    touches: int                  # number of pivot members
    avg_touch_volume: float       # mean volume across touch candles
    max_rejection_pct: float      # largest wick rejection in zone
    age_candles: int              # candles since most recent touch
    coincides_with_ath: bool
    coincides_with_psych_level: bool
    strength_score: float         # 0-100
    is_major: bool
    source_pivot_indices: list[int]  # for audit logging

@dataclass
class SupportZone:
    # mirror of ResistanceZone, used by stop-loss + entry validation
    ...

@dataclass
class ChartZonesResult:
    resistance_zones: list[ResistanceZone]   # sorted asc by level
    support_zones: list[SupportZone]          # sorted desc by level
    detection_quality: str                    # 'STRONG' | 'PARTIAL' | 'INSUFFICIENT'
    fallback_reason: str | None               # populated if INSUFFICIENT
    candles_used_5m: int
    candles_used_15m: int

@dataclass
class TPSelection:
    tp1: ResistanceZone | None
    tp2: ResistanceZone | None
    use_failsafe: bool
    failsafe_reason: str | None
    failsafe_tp1_roi: float                   # +35.0 if failsafe
    failsafe_tp2_roi: float                   # +70.0 if failsafe
```

#### 2.1.3 Algorithm — `detect_zones()`

```
INPUT: candles_5m (last 200), candles_15m (last 100)

1. VALIDATE:
   - If candles_5m < 30: return INSUFFICIENT, fallback_reason='SHORT_HISTORY'
   - If any candle missing high/low/volume: skip and continue with rest

2. EXTRACT 5-point pivot highs from candles_5m:
   - For i in range(2, len-2):
     - If high[i] > all 4 neighbors AND high[i] >= 1.015 * mean(high[i-5:i+5]):
       - Add (price=high[i], volume=vol[i], wick_pct=(high[i]-max(open[i],close[i]))/high[i], age=len-i)

3. EXTRACT 5-point pivot lows similarly.

4. FILTER pivots by VOLUME:
   - Compute avg_vol = mean(all volumes)
   - Drop pivots where pivot.volume < 0.7 * avg_vol  (filter illiquid wicks)

5. GROUP pivots into ZONES (±2% band):
   - Sort pivots by price
   - For each pivot, find or create zone where pivot is within ±2% of zone mid
   - Update zone mid as touches accumulate (running mean)
   - Aggregate: touches, avg_touch_volume, max_wick, latest_age

6. CONFIRM with 15m candles:
   - For each zone, count 15m highs that fall within zone band
   - If 15m confirms ≥1 touch: zone.touches += 0.5 (weighted bonus)

7. SCORE each zone (strength_score 0-100):
   - touches: 30 pts (capped at 5 touches)
   - avg_touch_volume vs avg_vol: 20 pts (linear up to 2x)
   - max_rejection_pct: 20 pts (linear up to 10%)
   - age recency: 15 pts (newer = higher; full pts if <100 candles old)
   - 15m confirmation bonus: 10 pts
   - psych_level coincidence: 5 pts

8. CLASSIFY MAJOR:
   - is_major = (touches >= 3) OR (max_rejection_pct >= 5.0) OR coincides_with_ath

9. SPLIT:
   - resistance_zones = zones with mid > current_price
   - support_zones = zones with mid < current_price
   - Sort resistance asc, support desc

10. QUALITY:
    - STRONG if ≥1 major resistance within +100% AND ≥1 support
    - PARTIAL if some structure but missing major resistance
    - INSUFFICIENT if no usable resistance within +100%

RETURN ChartZonesResult
```

#### 2.1.4 Algorithm — `select_tp_zones()`

```
INPUT: ChartZonesResult, entry_price

1. If detection_quality == 'INSUFFICIENT':
   return TPSelection(use_failsafe=True, failsafe_reason='NO_STRUCTURE',
                      failsafe_tp1_roi=35, failsafe_tp2_roi=70)

2. Filter resistance_zones to those within +5% to +100% of entry_price.
   If empty:
     return failsafe (reason='NO_RESISTANCE_IN_RANGE')

3. SELECT TP1:
   - Take FIRST zone in filtered list (lowest above entry).
   - This is TP1.

4. SELECT TP2:
   - From remaining zones (above TP1), filter by:
     - is_major = True, OR
     - strength_score >= 60
   - If none: TP2 = None
   - Else: TP2 = first matching zone within +200% of entry

5. MERGE-IF-TOO-CLOSE:
   - If TP2 exists AND (TP2.level - TP1.level) / TP1.level < 0.10:
     - Drop TP2, mark TP1 with merged_size_flag = True
     - (caller will sell 70% at TP1 instead of 50%)

6. PARTIAL QUALITY ESCALATION:
   - If quality == 'PARTIAL' AND TP1.strength_score < 40:
     - Set use_failsafe=True (TP1 too weak to trust)
     - Keep zones in result for logging audit

RETURN TPSelection
```

#### 2.1.5 Configuration constants (top of file, single source of truth)

```python
# Pivot detection
PIVOT_NEIGHBOR_COUNT = 2          # 5-point pivot
MIN_PIVOT_STRENGTH_PCT = 1.5      # high must exceed local avg by 1.5%
MIN_VOLUME_RATIO = 0.7            # filter pivots with <0.7x avg volume

# Zone grouping
ZONE_BAND_PCT = 0.02              # ±2%

# Strength scoring weights
WEIGHT_TOUCHES = 30
WEIGHT_VOLUME = 20
WEIGHT_REJECTION = 20
WEIGHT_RECENCY = 15
WEIGHT_15M_CONFIRM = 10
WEIGHT_PSYCH = 5

# Major classification
MAJOR_TOUCH_COUNT = 3
MAJOR_REJECTION_PCT = 5.0

# TP selection
TP1_MIN_DISTANCE_PCT = 5.0
TP1_MAX_DISTANCE_PCT = 100.0
TP2_MAX_DISTANCE_PCT = 200.0
TP_MERGE_THRESHOLD_PCT = 10.0
TP_FAILSAFE_TP1_ROI = 35.0
TP_FAILSAFE_TP2_ROI = 70.0
PARTIAL_TP1_MIN_STRENGTH = 40

# History requirements
MIN_CANDLES_5M = 30
PSYCH_MC_LEVELS = [100_000, 250_000, 500_000, 1_000_000]
PSYCH_LEVEL_TOLERANCE_PCT = 3.0
```

### 2.2 New module: `chart_resistance_detector_validator.py`

**Location:** project root (development tool, not imported by production)
**Estimated size:** 150 lines
**Goal:** Run detector against historical charts with manually-marked levels; report match accuracy.

```python
def validate_against_marked_charts(
    marked_charts_path: str = '.local/marked_charts.json'
) -> ValidationReport:
    """
    Load JSON file with format:
      [{
        token_address, snapshot_ts, candles_5m, candles_15m, current_price,
        human_marked_resistances: [price1, price2, ...],
        human_marked_supports: [price1, price2, ...]
      }, ...]

    For each chart:
      - Run detect_zones()
      - For each human-marked level: check if any detected zone is within ±3%
      - Compute precision (detected zones with human match / total detected)
      - Compute recall (human levels matched by detection / total human)

    Return:
      - per-chart match metrics
      - overall precision, recall, F1
      - flagged charts where match < 50%
    """
```

**Acceptance gate (BLOCKING for Phase 1 launch):**
- Run validator on ≥20 historical charts (we collect from logs over 1 day)
- Manually mark levels on each (operator + me, ~30 min total)
- Required: **overall recall ≥ 80%**, **precision ≥ 60%**
- If fails: tune constants in section 2.1.5 and re-run

### 2.3 Modify `ai_data_collector.py`

**Function:** `_get_support_resistance` (lines 144-177)
**Action:** WRAP existing logic to call new detector if available; fall back to legacy

```python
def _get_support_resistance(candles, candles_15m=None):
    if not candles or len(candles) < 10:
        return {'support': None, 'resistance': None}

    # 🆕 If chart-anchored TP enabled, use new detector
    if os.environ.get('USE_CHART_ANCHORED_TP', 'false').lower() == 'true':
        from chart_resistance_detector import detect_zones
        try:
            zones = detect_zones(candles, candles_15m or [], current_price=candles[-1]['close'])
            return {
                'support': zones.support_zones[0].level if zones.support_zones else None,
                'resistance': zones.resistance_zones[0].level if zones.resistance_zones else None,
                'support_distance_pct': ...,
                'resistance_distance_pct': ...,
                # 🆕 Full zone metadata for downstream consumers
                'zones_result': zones,
                'detection_quality': zones.detection_quality,
            }
        except Exception as e:
            logger.warning(f"Chart detector failed, fallback to legacy: {e}")
            # fall through to legacy path

    # ... existing legacy code unchanged ...
```

**Lines added:** ~20
**Lines modified:** 0 (wrapping only)
**Risk:** LOW — fallback preserves legacy behaviour on exception

### 2.4 Modify `ai_decision_agent.py`

#### 2.4.1 Add SCALP-as-filter (per Part 4 Section 3.4)

Insert NEW function before `evaluate_token` (around line 370):

```python
def _check_scalp_filter(mode_signals: dict) -> tuple[bool, str | None]:
    """
    Returns (should_block, reason).
    Implements Part 4 Section 3.4 locked filter triggers.
    """
    bearish = mode_signals.get('multi_tf_bearish_count', 0)
    near_res = mode_signals.get('near_resistance', False)
    breakout = mode_signals.get('breakout_detected', False)
    vol_trend = mode_signals.get('volume_trend', 'unknown')

    # Trigger A
    if bearish >= 2 and near_res:
        return True, 'SCALP_FILTER_A_BEARISH_NEAR_RES'
    # Trigger B
    if near_res and not breakout and vol_trend == 'declining':
        return True, 'SCALP_FILTER_B_NEAR_RES_NO_BREAKOUT_DECLINING'
    # Trigger C
    if bearish >= 3 and vol_trend == 'declining':
        return True, 'SCALP_FILTER_C_HEAVY_BEARISH_DECLINING'
    return False, None
```

In `evaluate_token`, after AI returns BUY decision, before sending:

```python
# 🆕 SCALP-as-filter block
if ai_result['decision'] == 'BUY':
    blocked, reason = _check_scalp_filter(mode_signals)
    if blocked:
        ai_result['decision'] = 'SKIP'
        ai_result['original_decision'] = 'BUY'
        ai_result['skip_reason'] = reason
        prod_log.signal_decision(
            event='blocked_by_scalp_filter',
            details={'reason': reason, 'mode_signals': mode_signals}
        )
```

#### 2.4.2 Attach TP zones to BUY result

After SCALP filter passes:

```python
if ai_result['decision'] == 'BUY':
    # 🆕 Compute and attach TP zones for downstream monitoring
    from chart_resistance_detector import select_tp_zones
    zones_result = data_packet.get('chart_data', {}).get('zones_result')
    if zones_result:
        tp_selection = select_tp_zones(zones_result, entry_price=current_price)
        ai_result['tp_zones'] = {
            'tp1_price': tp_selection.tp1.level if tp_selection.tp1 else None,
            'tp1_strength': tp_selection.tp1.strength_score if tp_selection.tp1 else None,
            'tp1_touches': tp_selection.tp1.touches if tp_selection.tp1 else None,
            'tp2_price': tp_selection.tp2.level if tp_selection.tp2 else None,
            'tp2_strength': tp_selection.tp2.strength_score if tp_selection.tp2 else None,
            'use_failsafe': tp_selection.use_failsafe,
            'failsafe_reason': tp_selection.failsafe_reason,
            'tp1_merged': bool(tp_selection.tp1 and not tp_selection.tp2 and ...),
        }
```

**Lines added:** ~60
**Risk:** LOW — additive only

### 2.5 Heavily modify `layered_exit_system.py`

This is the highest-risk file. Approach: **add new chart-anchored path beside existing fixed ladder; gate with feature flag; remove fixed path AFTER 14-day validation**.

#### 2.5.1 New configuration (add near line 505)

```python
# 🆕 Chart-anchored TP config
self.chart_tp_config = {
    'tp1_sell_baseline': 0.50,
    'tp1_sell_adjustment_strong': -0.10,   # clean breakout → sell 40%
    'tp1_sell_adjustment_weak': +0.10,     # rejection → sell 60%
    'tp2_sell_baseline': 0.30,
    'tp2_sell_adjustment_strong': -0.10,
    'tp2_sell_adjustment_weak': +0.10,
    'trail_pct_swing': 12.0,
    'trail_pct_runner': 10.0,
    'trail_floor_roi': 5.0,                # never trail below +5% after TP1
    'residual_max_hours': 6.0,
    'failsafe_tp1_roi': 35.0,
    'failsafe_tp1_sell': 0.50,
    'failsafe_tp2_roi': 70.0,
    'failsafe_tp2_sell': 0.30,
    'tp_trigger_proximity_pct': 0.05,      # fire at 95% of zone level
    'reaction_window_candles': 2,
    'gap_through_force_sell_pct': 0.50,
}

# 🆕 Mode-aware time pressure (replaces 90-min fixed)
self.time_pressure_config = {
    'partial_exit_min': 60,                # at 60min, force ROI failsafe if ROI < 15%
    'partial_exit_roi_threshold': 15.0,
    'full_exit_min': 120,                  # at 120min, exit if ROI < 10%
    'full_exit_roi_threshold': 10.0,
}
```

#### 2.5.2 New method: `_check_chart_anchored_tp`

Add new method around line 2000:

```python
def _check_chart_anchored_tp(
    self,
    state: TokenMonitorState,
    current_price: float,
    current_roi: float,
) -> ExitDecision | None:
    """
    Chart-anchored TP logic. Returns ExitDecision if TP1/TP2/trail/failsafe fires,
    else None (caller continues to other layers).
    Phase 1: SWING mode only. Phase 2 adds RUNNER post-promotion behaviour.
    """
    tp_zones = state.tp_zones
    if not tp_zones:
        # No tp_zones = legacy trade or feature flag off; skip
        return None

    cfg = self.chart_tp_config
    use_failsafe = tp_zones.get('use_failsafe', False)

    # ─── Determine effective TP1 ─────────────────────────────
    if use_failsafe:
        tp1_trigger_price = state.entry_price * (1 + cfg['failsafe_tp1_roi'] / 100)
        tp1_sell_pct = cfg['failsafe_tp1_sell']
        tp1_source = 'failsafe'
    else:
        tp1_zone_price = tp_zones['tp1_price']
        tp1_trigger_price = tp1_zone_price * (1 - cfg['tp_trigger_proximity_pct'])
        tp1_sell_pct = cfg['tp1_sell_baseline']
        tp1_source = 'structural'

    # ─── TP1 fire check ──────────────────────────────────────
    if not state.tp1_fired and current_price >= tp1_trigger_price:
        # Reaction-based adjustment (Option 2c)
        adjustment = self._analyze_tp1_reaction(state, current_price)
        # adjustment ∈ {'strong_breakout', 'weak_rejection', 'sideways'}
        if adjustment == 'strong_breakout':
            tp1_sell_pct += cfg['tp1_sell_adjustment_strong']
        elif adjustment == 'weak_rejection':
            tp1_sell_pct += cfg['tp1_sell_adjustment_weak']
        # Merge bonus
        if tp_zones.get('tp1_merged'):
            tp1_sell_pct = 0.70

        return ExitDecision(
            action=ExitAction.TP_DYNAMIC,
            sell_pct=tp1_sell_pct * 100,
            reason=f'CHART_TP1_{tp1_source.upper()}',
            metadata={
                'trigger_price': tp1_trigger_price,
                'zone_level': tp_zones.get('tp1_price'),
                'reaction': adjustment,
                'source': tp1_source,
            }
        )

    # ─── TP2 fire check ──────────────────────────────────────
    if state.tp1_fired and not state.tp2_fired:
        if use_failsafe:
            tp2_trigger_price = state.entry_price * (1 + cfg['failsafe_tp2_roi'] / 100)
            tp2_sell_pct = cfg['failsafe_tp2_sell']
            tp2_source = 'failsafe'
        elif tp_zones.get('tp2_price'):
            tp2_trigger_price = tp_zones['tp2_price'] * (1 - cfg['tp_trigger_proximity_pct'])
            tp2_sell_pct = cfg['tp2_sell_baseline']
            tp2_source = 'structural'
        else:
            tp2_trigger_price = None  # no TP2; trail straight from TP1+10%

        if tp2_trigger_price and current_price >= tp2_trigger_price:
            # ... same reaction-based adjustment as TP1 ...
            return ExitDecision(action=ExitAction.TP_DYNAMIC, sell_pct=tp2_sell_pct*100, ...)

    # ─── Trailing on residual ────────────────────────────────
    if state.tp2_fired or (state.tp1_fired and current_roi >= state.tp1_fire_roi + 10):
        trail_pct = cfg['trail_pct_runner'] if state.runner_promoted else cfg['trail_pct_swing']
        peak_roi = state.peak_roi
        drawdown_from_peak = peak_roi - current_roi
        if drawdown_from_peak >= trail_pct:
            # Floor check
            if current_roi >= cfg['trail_floor_roi']:
                return ExitDecision(
                    action=ExitAction.FULL_EXIT,
                    sell_pct=100,
                    reason='CHART_TRAIL_STOP',
                    metadata={'trail_pct': trail_pct, 'drawdown': drawdown_from_peak, 'peak_roi': peak_roi}
                )

    # ─── Residual hold cap (6h) ──────────────────────────────
    elapsed_hours = (now() - state.entry_time).total_seconds() / 3600
    if elapsed_hours >= cfg['residual_max_hours'] and state.tp1_fired:
        return ExitDecision(action=ExitAction.FULL_EXIT, sell_pct=100, reason='RESIDUAL_HOLD_CAP_6H')

    return None
```

#### 2.5.3 New helper: `_analyze_tp1_reaction`

```python
def _analyze_tp1_reaction(self, state, current_price) -> str:
    """
    Look at last 2 candles since TP1 trigger to classify reaction.
    Returns 'strong_breakout' | 'weak_rejection' | 'sideways'.
    """
    recent = state.recent_5m_candles[-2:]
    if len(recent) < 2:
        return 'sideways'

    closes_above = sum(1 for c in recent if c['close'] > state.tp_zones['tp1_price'])
    has_wick = any(c['high'] > state.tp_zones['tp1_price'] * 1.02 and c['close'] < state.tp_zones['tp1_price'] for c in recent)
    vol_expanding = recent[-1]['volume'] > 1.2 * recent[0]['volume']

    if closes_above == 2 and vol_expanding:
        return 'strong_breakout'
    if has_wick and not vol_expanding:
        return 'weak_rejection'
    return 'sideways'
```

#### 2.5.4 Wire into existing exit decision flow

Find the main exit-decision loop (around line 1700-1900). Insert chart-anchored check **EARLY** in the priority chain, **AFTER** support break / severe support break (those keep priority) but **BEFORE** old `swing_thresholds` check:

```python
# Existing checks in priority order:
# 1. Severe support break (-30%) → immediate exit  [KEEP]
# 2. Support break (-10%) → exit                   [KEEP]
# 3. ENTRY_NOT_ACCEPTED 7-min gate                  [KEEP]
# 4. Hybrid stop (MODE_A weak token)                [KEEP only for MODE_A]

# 🆕 5. Chart-anchored TP (if enabled and tp_zones present)
if os.environ.get('USE_CHART_ANCHORED_TP', 'false').lower() == 'true':
    decision = self._check_chart_anchored_tp(state, current_price, current_roi)
    if decision:
        return decision

# 6. Legacy mode-based ladder (SWING/RUNNER fixed)  [KEEP for unflagged trades + RUNNER pre-Phase2]
# 7. Universal +20% TP (skipped for mode tokens)    [KEEP behaviour]
# 8. PPP / Hard trailing floor                       [DEMOTE to failsafe-only]
# 9. Time pressure                                   [REPLACE with new mode-aware]
```

#### 2.5.5 Modify time pressure (lines ~2043-2057)

Replace existing 90-min logic with config-driven version using `self.time_pressure_config`. Mode-aware: SWING uses standard 60/120; RUNNER-promoted skips time pressure entirely.

#### 2.5.6 Demote PPP and Hard Trailing Floor

These remain as last-resort failsafes only. They should never fire if chart-anchored TP works correctly. Instrument with logging when they DO fire so we can detect TP system bugs.

#### 2.5.7 Lines summary for `layered_exit_system.py`

- Add: `chart_tp_config` dict (~25 lines)
- Add: `time_pressure_config` dict (~10 lines)
- Add: `_check_chart_anchored_tp` method (~80 lines)
- Add: `_analyze_tp1_reaction` helper (~20 lines)
- Add: priority-chain wiring (~10 lines)
- Modify: time pressure block (~15 lines changed)
- Modify: PPP/trailing floor logging (~10 lines)
- Total: ~170 lines added/modified

### 2.6 Modify `token_tracking_state.py`

Add fields to `TokenMonitorState`:

```python
@dataclass
class TokenMonitorState:
    # ... existing ...
    tp_zones: dict | None = None              # 🆕 attached at signal creation
    tp1_fired: bool = False                   # 🆕
    tp1_fire_roi: float = 0.0                 # 🆕
    tp1_fire_time: datetime | None = None     # 🆕
    tp2_fired: bool = False                   # 🆕
    tp2_fire_time: datetime | None = None     # 🆕
    runner_promoted: bool = False             # 🆕 (Phase 2)
    runner_promotion_time: datetime | None = None  # 🆕 (Phase 2)
    runner_promotion_signals: dict | None = None   # 🆕 (Phase 2 audit)
    recent_5m_candles: list[dict] = field(default_factory=list)  # 🆕 ring buffer for reaction analysis
```

Update `to_dict` and `from_dict` for persistence/recovery (existing pattern in file).

**Lines added:** ~30

### 2.7 Modify `token_monitoring_manager.py`

In `start_monitoring_token` (around line 2620), accept new param `tp_zones=None` and persist:

```python
async def start_monitoring_token(
    self, address, ..., tp_zones=None,  # 🆕
):
    ...
    state = TokenMonitorState(...)
    state.tp_zones = tp_zones  # 🆕 attach
    ...
```

In `start_bot.py` signal pipeline, pass `tp_zones` from AI result into `start_monitoring_token`:

```python
monitoring_started = await token_monitor_manager.start_monitoring_token(
    ...,
    tp_zones=ai_result.get('tp_zones'),  # 🆕
    ...
)
```

**Lines added:** ~10

### 2.8 Modify `unified_sender.py` — Telegram message templates

#### 2.8.1 Entry signal (BUY)

**Current format:**
```
TP: 📈 SWING (+20/+40/+60/+80%)
```

**New format (when tp_zones present and structural):**
```
🎯 TP1: $0.000123 (50% sell) — first resistance, 3 touches
🎯 TP2: $0.000189 (30% sell) — major resistance
📉 Trail rest -12% from peak after TP2
🛡️ Failsafe: +35% if structure invalidates
```

**New format (failsafe mode):**
```
⚠️ Chart structure unclear — using ROI failsafe
🎯 TP1: +35% (50% sell)
🎯 TP2: +70% (30% sell)
📉 Trail rest -12% from peak
```

#### 2.8.2 TP fire message

```
🎯 TP1 HIT: ${price} (sold 50%) — at first resistance ${zone_level}
   ROI: +{roi}% | Reaction: {reaction}
```

#### 2.8.3 Failsafe TP fire

```
🎯 TP1 HIT (ROI failsafe at +35%): no clear structure, locked 50%
```

#### 2.8.4 Trail stop fire

```
📉 TRAIL EXIT: ${price} | Peak ROI: +{peak}% | Final: +{final}%
```

**Lines added:** ~50

### 2.9 Modify `production_logger.py` — new event types

Add events:
- `chart_tp_zones_computed` (at signal creation; log full zones_result)
- `chart_tp_fired` (TP1/TP2 fire with metadata)
- `chart_tp_failsafe_used` (when failsafe triggers; severity = WARN)
- `chart_tp_gap_through` (when current_price gaps far past trigger)
- `blocked_by_scalp_filter` (entry blocked by SCALP filter)
- `chart_detector_fallback` (detector exception, fell back to legacy)

**Lines added:** ~30

### 2.10 Tests for Phase 1

#### 2.10.1 `tests/test_chart_resistance_detector.py` (~250 lines)

Test cases:

1. **Basic detection** — synthetic candles with 3 clear pivot highs → returns 3 zones with correct levels
2. **Volume filter** — pivot with 0.3x avg volume → excluded
3. **Zone grouping** — 5 pivots within ±2% → grouped into 1 zone with touches=5
4. **15m confirmation** — 5m zone with matching 15m level → +0.5 touch bonus
5. **Major classification** — zone with 4 touches → is_major=True
6. **Major from rejection wick** — zone with single 7% wick → is_major=True
7. **TP1 selection** — first resistance above entry within +5% to +100% range
8. **TP1 too close** — first resistance at +3% from entry → skipped, next chosen
9. **TP1 too far** — only resistance at +120% → use failsafe
10. **TP2 merge** — TP1 at +20%, TP2 at +25% (within 10%) → merged, sell 70%
11. **No structure** — flat candles with no pivots → INSUFFICIENT, failsafe
12. **Insufficient history** — <30 candles → INSUFFICIENT, failsafe
13. **Psychological level bonus** — zone near $250K MC → +5 strength
14. **All-time-high coincidence** — zone matches ATH → is_major=True
15. **Edge: missing high/low fields** — gracefully skip bad candle, use rest

#### 2.10.2 `tests/test_layered_exit_chart_tp.py` (~200 lines)

Test cases:
1. **TP1 structural fire** — price reaches 95% of TP1 zone → TP_DYNAMIC sell 50%
2. **TP1 reaction strong** — clean breakout in 2 candles → sell adjusted to 40%
3. **TP1 reaction weak** — rejection wick → sell adjusted to 60%
4. **TP1 merged** — tp1_merged flag → sell 70%
5. **TP1 failsafe fires at +35%** — no zones, use_failsafe=True → fires
6. **TP2 structural fire after TP1** — second resistance hit
7. **No TP2 → trail from TP1+10%**
8. **Trail stop fire** — drawdown from peak ≥ 12% (SWING) → full exit
9. **Trail floor** — drawdown ≥ 12% but ROI <5% → no fire (floor protection)
10. **Residual hold cap** — 6h elapsed after TP1 → force exit
11. **Gap through TP1** — price jumps from entry to +50% in one tick → fires immediately at next tick
12. **Feature flag off** — chart-anchored skipped, legacy ladder used
13. **No tp_zones in state** — chart-anchored skipped, legacy ladder used

#### 2.10.3 `tests/test_scalp_filter.py` (~80 lines)

Test all 3 filter triggers + happy path (no block).

### 2.11 Phase 1 acceptance criteria (BLOCKING for live)

1. ✅ All Phase 1 unit tests pass (`pytest tests/test_chart_resistance_detector.py tests/test_layered_exit_chart_tp.py tests/test_scalp_filter.py`)
2. ✅ Validator harness shows recall ≥80%, precision ≥60% on ≥20 manually-marked charts
3. ✅ Code review checklist completed (see section 6.1)
4. ✅ Feature flag `USE_CHART_ANCHORED_TP=true` set on staging for 24h, no exceptions in logs
5. ✅ Telegram messages render correctly (visual review of 5 staging signals)
6. ✅ Existing tests still pass (`pytest tests/`)
7. ✅ Rollback procedure tested (flip flag to false, verify legacy path resumes)

---

## 3. Phase 2 — SWING → RUNNER Mid-Trade Promotion

**Duration:** 1 day
**Prerequisite:** Phase 1 has run live for ≥7 days with ≥20 trades, no critical bugs
**Goal:** Capture runners that prove themselves after TP1

### 3.1 Modifications to `layered_exit_system.py`

#### 3.1.1 New method: `_check_runner_promotion`

```python
def _check_runner_promotion(
    self,
    state: TokenMonitorState,
    current_price: float,
    chart_data: dict,
) -> bool:
    """
    Returns True if all 3 continuation signals fire AND we're in promotion window.
    Per Part 4 Section 3.3 locked rules.
    """
    # Eligibility window
    if not state.tp1_fired or state.runner_promoted:
        return False

    minutes_since_tp1 = (now() - state.tp1_fire_time).total_seconds() / 60
    if minutes_since_tp1 > 30:
        return False

    # Signal A: Higher high on 5m within 15min of TP1
    candles_5m = chart_data['candles_5m']
    candles_since_tp1 = [c for c in candles_5m if c['timestamp'] >= state.tp1_fire_time]
    if len(candles_since_tp1) < 3:
        return False
    pre_tp1_high = max(c['high'] for c in candles_5m if c['timestamp'] < state.tp1_fire_time)
    post_tp1_highs = [c['high'] for c in candles_since_tp1[:3]]  # within 15min = 3 5m candles
    signal_a = max(post_tp1_highs) > pre_tp1_high

    # Signal B: HH candle volume > 1.5x avg of 10 prior candles
    if signal_a:
        hh_idx = post_tp1_highs.index(max(post_tp1_highs))
        hh_candle = candles_since_tp1[hh_idx]
        prior_10 = candles_5m[-13:-3]  # 10 candles before HH
        avg_vol = sum(c['volume'] for c in prior_10) / len(prior_10)
        signal_b = hh_candle['volume'] >= 1.5 * avg_vol
    else:
        signal_b = False

    # Signal C: Price above 5min EMA20 for ≥3 consecutive candles
    ema20 = self._compute_ema(candles_5m, period=20)
    last_3 = candles_5m[-3:]
    signal_c = all(c['close'] > ema20[i] for i, c in enumerate(last_3, start=len(ema20)-3))

    if signal_a and signal_b and signal_c:
        # Promote!
        state.runner_promoted = True
        state.runner_promotion_time = now()
        state.runner_promotion_signals = {
            'signal_a_pre_tp1_high': pre_tp1_high,
            'signal_a_post_tp1_max_high': max(post_tp1_highs),
            'signal_b_hh_volume': hh_candle['volume'],
            'signal_b_avg_volume': avg_vol,
            'signal_c_ema20': ema20[-1],
        }
        # Trigger side effects
        self._apply_runner_promotion_effects(state, chart_data)
        # Send notification
        from unified_sender import send_runner_promotion
        send_runner_promotion(state)
        # Log
        prod_log.event('runner_promoted', state.runner_promotion_signals)
        return True

    return False

def _apply_runner_promotion_effects(self, state, chart_data):
    """Per Part 4 Section 3.3 effects."""
    # 1. Trail tightens to -10% (handled in trail check via state.runner_promoted)
    # 2. Recompute TP2 if not yet fired
    if not state.tp2_fired:
        from chart_resistance_detector import detect_zones
        zones = detect_zones(chart_data['candles_5m'], chart_data['candles_15m'], chart_data['current_price'])
        # Find next major resistance OR +100% ROI, whichever closer
        runner_tp2_price_struct = None
        for zone in zones.resistance_zones:
            if zone.level > state.entry_price * 1.30 and zone.is_major:  # above current TP1
                runner_tp2_price_struct = zone.level
                break
        runner_tp2_price_roi = state.entry_price * 2.0  # +100% ROI
        new_tp2_price = min(runner_tp2_price_struct, runner_tp2_price_roi) if runner_tp2_price_struct else runner_tp2_price_roi
        state.tp_zones['tp2_price'] = new_tp2_price
        state.tp_zones['tp2_source'] = 'runner_promotion_recompute'
    # 3. Stop moves to entry breakeven (handled in stop check via state.runner_promoted)
```

#### 3.1.2 Wire into exit decision flow

In `_check_chart_anchored_tp`, after TP1 has fired but before TP2 logic:

```python
if state.tp1_fired and not state.runner_promoted:
    self._check_runner_promotion(state, current_price, chart_data)
    # If promoted, state.tp_zones now has updated TP2; continue normal flow
```

### 3.2 New `unified_sender.py` template

```python
def send_runner_promotion(state):
    msg = f"""
🚀 RUNNER PROMOTION
${state.symbol} promoted to RUNNER mode
✅ Higher high formed
✅ Volume expansion confirmed (1.5x+)
✅ Price holding above EMA20

📈 New TP2: ${state.tp_zones['tp2_price']}
🛡️ Stop tightened to entry breakeven
📉 Trail: -10% from peak
"""
    # send to admin channel
```

### 3.3 Phase 2 tests (~150 lines)

- Promotion fires when all 3 signals present
- Promotion blocked if TP1 not yet fired
- Promotion blocked if >30min after TP1
- Promotion blocked if any 1 of 3 signals missing
- Promotion can only fire once (no re-promotion)
- Effects: stop moves to BE, trail tightens to 10%, TP2 recomputes
- No downgrade allowed (once RUNNER, stays RUNNER)

### 3.4 Phase 2 acceptance criteria

1. ✅ All Phase 2 tests pass
2. ✅ Phase 1 has been live ≥7 days with no critical bugs
3. ✅ At least 20 Phase 1 trades completed
4. ✅ Promotion fire rate target: 5-10% of Phase 1+2 trades
5. ✅ Code review on Phase 2 changes

---

## 4. Phase 3 — Live Validation & Tuning

**Duration:** 14 days runtime
**Goal:** Validate against rollback criterion; tune detector parameters

### 4.1 Daily monitoring checklist

Each day, review:
- Total signals sent
- BLOCKED_BY_SCALP_FILTER count (target: doesn't drop signals below 5/day for 3 consecutive days)
- TP1 structural vs failsafe ratio (target: structural >60%)
- Average TP1 fire ROI
- TP2 reach rate (target: 25-40%)
- Runner promotion fire rate (target: 5-10%)
- Any `chart_detector_fallback` events (should be rare)
- Any `RESIDUAL_HOLD_CAP_6H` fires (should be rare)
- Compare 14-day rolling average captured ROI to pre-launch baseline

### 4.2 Rollback criterion (HARD AUTO-REVERT)

**Trigger:** 14-day rolling average captured ROI per trade drops >20% vs pre-launch baseline (baseline = average of last 14 days before launch).

**Action:** Set env var `USE_CHART_ANCHORED_TP=false`, restart workflow. Existing tp_zones-bearing trades continue with chart logic; new trades use legacy ladder.

**Manual override:** Operator can flip flag at any time via Replit secrets UI.

### 4.3 Tuning loop

Each week:
- Review per-trade audit logs for the worst 5 trades
- Identify pattern: bad TP1 selection? Premature trail? Failsafe over-firing?
- Tune ONE parameter at a time (in `chart_resistance_detector.py` constants or `chart_tp_config`)
- Document change in `TUNING_LOG.md`
- Run validator harness against marked charts to ensure no regression

### 4.4 Soft thresholds for parameter tuning

If observed:
- TP1 fire ROI < 60% of peak ROI on average → selling too late, tighten TP1 trigger to 90% of zone
- TP1 fire ROI > 85% of peak ROI on average → selling too early, loosen TP1 trigger to 98% of zone
- Failsafe usage > 50% → detector too strict, lower MIN_VOLUME_RATIO from 0.7 to 0.6
- Runner promotion < 2% of trades → relax to 2/3 signals required
- Runner promotion > 20% of trades → tighten signal B to 1.8x volume

---

## 5. Removed/Deprecated Code Inventory

After Phase 1 has been stable for 30 days, REMOVE (separate cleanup PR):

| Code | Location | Reason |
|---|---|---|
| `scalp_thresholds` dict | `layered_exit_system.py:468-472` | SCALP no longer a mode |
| SCALP entries in `_tp_mode_map`, `_tp_mode_exit_pcts`, `_tp_mode_stop_config` | `layered_exit_system.py:489-505` | Same |
| SCALP downgrade path in system mode classifier | `ai_decision_agent.py:_system_classify_mode` | Replaced by filter |
| `swing_thresholds` dict | `layered_exit_system.py:474-479` | Replaced by chart-anchored |
| Universal +20% TP fallback (already skipped for mode tokens) | wherever it lives | Dead code |

**Until 30-day stability:** keep dead code in place (commented or guarded by flag) so we can rollback.

---

## 6. Quality Gates

### 6.1 Code review checklist (before Phase 1 merge)

- [ ] All locked tables in Part 4 Sections 3.1-3.4 implemented exactly as specified (line-by-line trace)
- [ ] No silent fallbacks: every fallback path logs WARN with explicit reason
- [ ] All new constants in single config dict (no magic numbers in logic)
- [ ] Feature flag `USE_CHART_ANCHORED_TP` correctly gates ALL new code paths
- [ ] State persistence: tp_zones round-trip through to_dict/from_dict correctly
- [ ] Recovery: tokens already monitoring on workflow restart still resume correctly
- [ ] No modifications to LOCKED files (super_ai_engine, adaptive_conviction, buy_signal_ai_learning)
- [ ] No modifications to ENTRY_NOT_ACCEPTED 7-min gate
- [ ] Telegram messages tested visually (not just unit-tested)
- [ ] Logging: every TP fire, failsafe, fallback, promotion attempt logged with full audit context

### 6.2 Pre-launch validator gate (HARD)

- Run `chart_resistance_detector_validator.py` against ≥20 manually-marked charts
- Recall ≥80%, precision ≥60%
- If FAILS: tune constants, do NOT launch

### 6.3 Staging soak (24h minimum)

- Set `USE_CHART_ANCHORED_TP=true` on staging
- Watch for any uncaught exceptions
- Verify ≥5 signals processed end-to-end
- Visual check of Telegram messages

---

## 7. Rollback Plan

### 7.1 Soft rollback (1-trade granularity, no restart)

Currently in-flight trades with tp_zones continue with chart logic. New trades use legacy ladder if env var is off.

**Steps:**
1. Set `USE_CHART_ANCHORED_TP=false` in Replit secrets
2. Restart workflow `Start application`
3. New trades immediately use legacy `swing_thresholds`
4. In-flight trades continue with their attached tp_zones (no mid-trade switch)

### 7.2 Hard rollback (revert all in-flight)

If chart logic is misfiring on in-flight trades:

1. Set `USE_CHART_ANCHORED_TP=false`
2. Restart workflow
3. Manually run SQL: `UPDATE token_monitor_state SET tp_zones = NULL WHERE active = true;`
4. In-flight trades fall back to legacy ladder on next state load

### 7.3 Code revert

If a bug is in the new code itself:

1. `git revert <phase1_commit_hash>`
2. Push to main
3. Workflow auto-restarts on push

### 7.4 Communication

- If rollback fires automatically (per Section 4.2), send Telegram admin alert: "Chart-anchored TP auto-reverted: 14d ROI down X%"
- If manual rollback, log reason in `TUNING_LOG.md`

---

## 8. Timeline & Effort

| Phase | Effort | Calendar |
|---|---|---|
| **Phase 1 — Build** | 1.5 days focused work | Day 1-2 |
| **Phase 1 — Validator harness + chart marking** | 0.5 day | Day 2 |
| **Phase 1 — Tests** | 0.5 day | Day 3 |
| **Phase 1 — Staging soak** | 24h | Day 3-4 |
| **Phase 1 — Live launch (gradual)** | — | Day 4 |
| **Phase 1 — Live observation** | 7 days minimum | Day 4-11 |
| **Phase 2 — Build runner promotion** | 1 day | Day 11-12 |
| **Phase 2 — Tests + soak** | 0.5 day | Day 12 |
| **Phase 2 — Live launch** | — | Day 13 |
| **Phase 3 — Validation period** | 14 days runtime | Day 13-27 |
| **Cleanup PR (remove deprecated)** | 0.5 day | Day 30+ |

**Total wall clock:** ~30 days (most of which is observation, not active work)
**Total active effort:** ~5 days

---

## 9. Risks & Mitigations Summary

| Risk | Severity | Mitigation |
|---|---|---|
| Logic conflicts in `layered_exit_system.py` (8 overlapping layers) | HIGH | Explicit priority ordering documented (Section 2.5.4); feature flag gates everything; PPP/trailing floor demoted to logging-only failsafes |
| Resistance detector returns junk levels on noisy memecoin charts | MEDIUM | Validator harness gates launch (≥80% recall); volume + strength filters in detector; ROI failsafe catches detector failures |
| State persistence (tp_zones) breaks on workflow restart | MEDIUM | Explicit to_dict/from_dict tests; recovery test in staging soak |
| Telegram messages malformed | LOW | Visual review during staging |
| Promotion fires too aggressively (false runners) | MEDIUM | 3-signal AND-rule is conservative; tunable post-launch; rollback if rate >20% |
| Signal volume drops too low after SCALP filter | MEDIUM | Dashboard counter; auto-loosen filter if <5/day for 3 consecutive days |
| Detector latency adds to AI decision time | LOW | ~100-300ms; absorbable; cache per-token at entry |

---

## 10. Open Items Requiring Expert Sign-Off Before Code Starts

**ALL items in Part 4 Sections 3.1-3.4 must be confirmed.** This blueprint assumes those locked tables are final.

In addition, this blueprint adds:

- ✅ Feature flag name: `USE_CHART_ANCHORED_TP` (env var)
- ✅ Validator gate thresholds: recall ≥80%, precision ≥60%
- ✅ Auto-rollback threshold: 20% ROI drop on 14-day rolling
- ✅ Phase ordering: Phase 1 (build + 7-day soak) → Phase 2 (runner promotion) → Phase 3 (14-day validation)
- ✅ 30-day cleanup deferral for deprecated code
- ✅ Marked-chart count for validation: ≥20 charts (operator + me to mark, ~30 min total)

If the expert agrees on all of the above, **implementation begins immediately on receipt of confirmation**.

---

## 11. Single-Sentence Summary for the Expert

> *"This blueprint replaces the fixed-ROI ladder with a chart-anchored exit system in 8 modified files + 3 new files (~1000 lines total), gated behind a feature flag, validated by a manual chart-marking harness before launch, with auto-rollback on >20% ROI degradation — total active effort 5 days, wall clock 30 days including soak periods."*

Awaiting your final go/no-go.
