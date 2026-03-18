"""
Token Lifecycle Stage Classifier — Mar 2026

Stage 1 of the 4-stage dual-path entry pipeline.
Classifies tokens into 9 lifecycle stages using 5-min candle data.

Good stages  → launch, shakeout, accumulation, pre_breakout_pressure,
               breakout, trend_continuation
Bad stages   → blow_off_top, distribution, dump_bleed_out

Bad stages may be reclassified via:
  Path A: Price bounce ≥ 8% from recent low + volume spike ≥ 1.5x → shakeout
          Tight range < 8% + declining volume → accumulation
  Path B: pressure_score ≥ 60 (from bullish_pattern_detector) + rising volume
          → pressure override → shakeout  (catches V-shaped reversals)

Stage score contributes 0-25 pts to the overall entry confidence score.
Pipeline path routes token to MOMENTUM or STRUCTURE processing path.

Returns:
  {
    'stage':                   str,
    'stage_score':             int (0-25),
    'confidence':              int (0-100),
    'pipeline_path':           'MOMENTUM' | 'STRUCTURE',
    'recommendation':          'PROCEED' | 'DEFER_3MIN',
    'defer_reason':            str,
    'reclassified':            bool,
    'reclassification_reason': str,
  }
"""

import logging
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

_BAD_STAGES = {'blow_off_top', 'distribution', 'dump_bleed_out'}

STAGE_SCORES = {
    'breakout':              25,
    'pre_breakout_pressure': 22,
    'shakeout':              20,
    'accumulation':          20,
    'trend_continuation':    15,
    'launch':                10,
    'reclassified_bounce':   12,
    'reclassified_pressure': 14,
}


def _extract_ohlcv(candles: List[Dict]) -> Tuple[list, list, list, list, list]:
    opens, highs, lows, closes, volumes = [], [], [], [], []
    for c in candles:
        opens.append(float(c.get('open', 0) or 0))
        highs.append(float(c.get('high', 0) or 0))
        lows.append(float(c.get('low', 0) or 0))
        closes.append(float(c.get('close', 0) or 0))
        volumes.append(float(c.get('volume', 0) or 0))
    return opens, highs, lows, closes, volumes


def _swing_points(highs: list, lows: list, lookback: int = 2
                  ) -> Tuple[List[Tuple[int, float]], List[Tuple[int, float]]]:
    """N-bar pivot swing highs and lows."""
    swing_highs, swing_lows = [], []
    n = len(highs)
    for i in range(lookback, n - lookback):
        if all(highs[i] >= highs[j]
               for j in range(i - lookback, i + lookback + 1) if j != i):
            swing_highs.append((i, highs[i]))
        if all(lows[i] <= lows[j]
               for j in range(i - lookback, i + lookback + 1) if j != i):
            swing_lows.append((i, lows[i]))
    return swing_highs, swing_lows


def _volume_slope(volumes: list, n: int = 3) -> float:
    """Compare recent-n avg vs prior-n avg. Positive = rising."""
    if len(volumes) < n * 2:
        return 0.0
    recent_avg = sum(volumes[-n:]) / n
    prior_avg = sum(volumes[-(n * 2):-n]) / n
    return (recent_avg - prior_avg) / prior_avg if prior_avg > 0 else 0.0


def _swing_structure_counts(swing_highs: list, swing_lows: list,
                             last_n: int = 3) -> Tuple[int, int, int, int]:
    """
    Count HH, HL, LH, LL in the last N swing points.
    Returns (hh, hl, lh, ll).
    """
    hh = hl = lh = ll = 0
    h_vals = [v for _, v in swing_highs[-last_n:]]
    l_vals = [v for _, v in swing_lows[-last_n:]]
    for i in range(1, len(h_vals)):
        if h_vals[i] > h_vals[i - 1]:
            hh += 1
        else:
            lh += 1
    for i in range(1, len(l_vals)):
        if l_vals[i] > l_vals[i - 1]:
            hl += 1
        else:
            ll += 1
    return hh, hl, lh, ll


def _make_result(stage: str, stage_score: int, confidence: int,
                 pipeline_path: str, recommendation: str, reason: str = '',
                 reclassified: bool = False,
                 reclassification_reason: str = '') -> Dict[str, Any]:
    return {
        'stage':                   stage,
        'stage_score':             stage_score,
        'confidence':              confidence,
        'pipeline_path':           pipeline_path,
        'recommendation':          recommendation,
        'defer_reason':            reason if recommendation == 'DEFER_3MIN' else '',
        'reclassified':            reclassified,
        'reclassification_reason': reclassification_reason,
    }


def _try_reclassify(
    bad_stage:  str,
    closes:     list,
    highs:      list,
    lows:       list,
    volumes:    list,
    token_data: Dict,
    chart_data: Optional[Dict] = None,
    ath_ratio:  float = 1.0,
) -> Optional[Dict[str, Any]]:
    """
    Attempt reclassification of a bad stage.

    Path A — price/bounce: bounce ≥ 8% + vol spike ≥ 1.5x → shakeout
                           tight range < 8% + declining vol   → accumulation
    Path B — pressure override: pressure_score ≥ 60 + rising vol → shakeout

    Returns a PROCEED result if reclassification succeeds, else None.

    Guard: if ath_ratio > 0.88 the token is still at/near ATH — no meaningful
    post-ATH pullback has occurred yet, so Path A bounce check is skipped.
    """
    if len(closes) < 5:
        return None

    vol_slope = _volume_slope(volumes, n=3)

    # ── Path A: Price / Bounce Reclassification ──
    # Skip bounce check if token is still very close to ATH (no real pullback yet)
    if ath_ratio > 0.88:
        bounce_pct = 0.0
    else:
        recent_low = min(closes[-5:])
        current    = closes[-1]
        bounce_pct = (current - recent_low) / recent_low * 100 if recent_low > 0 else 0

    avg_vol        = sum(volumes) / len(volumes) if volumes else 1.0
    max_recent_vol = max(volumes[-3:]) if len(volumes) >= 3 else 0.0
    vol_spike      = max_recent_vol / avg_vol if avg_vol > 0 else 1.0

    if bounce_pct >= 8.0 and vol_spike >= 1.5:
        reason = (
            f'RECLASSIFIED: {bad_stage} → shakeout '
            f'(bounce +{bounce_pct:.1f}%, vol spike {vol_spike:.1f}x)'
        )
        logger.info(f'   🔄 STAGE1 {reason}')
        return _make_result(
            'shakeout', STAGE_SCORES['reclassified_bounce'], 55,
            'STRUCTURE', 'PROCEED',
            reclassified=True, reclassification_reason=reason,
        )

    # Tight compression forming → accumulation
    recent_6  = closes[-6:]
    rc_max    = max(recent_6) if recent_6 else 0
    range_pct = ((rc_max - min(recent_6)) / rc_max * 100
                 if rc_max > 0 else 100)
    if range_pct < 8.0 and vol_slope < -0.05:
        reason = (
            f'RECLASSIFIED: {bad_stage} → accumulation '
            f'(range {range_pct:.1f}%, vol declining {vol_slope*100:.0f}%)'
        )
        logger.info(f'   🔄 STAGE1 {reason}')
        return _make_result(
            'accumulation', STAGE_SCORES['reclassified_bounce'], 50,
            'STRUCTURE', 'PROCEED',
            reclassified=True, reclassification_reason=reason,
        )

    # ── Path B: Pressure Override (V-shape reversal) ──
    pressure_score = int(token_data.get('pressure_score', 0) or 0)
    if pressure_score == 0:
        try:
            from bullish_pattern_detector import _compute_pressure_score
            pressure_score, _ = _compute_pressure_score(
                highs, lows, closes, volumes, chart_data or {}
            )
        except Exception:
            pressure_score = 0

    vol_rising = vol_slope > 0.05

    if pressure_score >= 60 and vol_rising:
        reason = (
            f'PRESSURE OVERRIDE: {bad_stage} → shakeout '
            f'(pressure={pressure_score}, vol +{vol_slope*100:.0f}%)'
        )
        logger.info(f'   🔄 STAGE1 {reason}')
        return _make_result(
            'shakeout', STAGE_SCORES['reclassified_pressure'], 60,
            'STRUCTURE', 'PROCEED',
            reclassified=True, reclassification_reason=reason,
        )

    return None


def classify_token_stage(
    candle_data: Optional[List[Dict]],
    token_data:  Dict[str, Any],
    chart_data:  Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Classify a token's lifecycle stage from 5-min candle data.

    Parameters
    ----------
    candle_data : list of OHLCV dicts (keys: open, high, low, close, volume)
    token_data  : token metadata dict (used for age, fallback data)
    chart_data  : optional chart analysis output from chart_analyzer

    Returns dict with stage, stage_score, confidence, pipeline_path,
    recommendation, defer_reason, reclassified, reclassification_reason.
    """
    token_name = token_data.get('name') or token_data.get('symbol') or 'Unknown'

    # Insufficient data → treat as Launch (safe default, allow through)
    if not candle_data or len(candle_data) < 8:
        logger.debug(f'   STAGE1 [{token_name}]: insufficient candles — assuming launch')
        return _make_result('launch', STAGE_SCORES['launch'], 30,
                            'STRUCTURE', 'PROCEED')

    try:
        _, highs_raw, lows_raw, closes_raw, volumes_raw = _extract_ohlcv(candle_data)

        # Filter zero-price candles
        valid = [
            (h, l, c, v)
            for h, l, c, v in zip(highs_raw, lows_raw, closes_raw, volumes_raw)
            if c > 0
        ]
        if len(valid) < 8:
            return _make_result('launch', STAGE_SCORES['launch'], 30,
                                'STRUCTURE', 'PROCEED')

        highs, lows, closes, volumes = map(list, zip(*valid))

        current_price = closes[-1]
        all_time_high = max(highs)
        non_zero      = [p for p in closes if p > 0]
        min_price     = min(non_zero) if non_zero else current_price

        if all_time_high <= 0 or current_price <= 0:
            return _make_result('launch', STAGE_SCORES['launch'], 30,
                                'STRUCTURE', 'PROCEED')

        ath_ratio       = current_price / all_time_high
        ath_index       = highs.index(all_time_high)
        candles_since_ath = len(highs) - 1 - ath_index
        prior_pump_pct  = (all_time_high - min_price) / min_price * 100 if min_price > 0 else 0

        vol_slope = _volume_slope(volumes, n=3)

        swing_highs, swing_lows = _swing_points(highs, lows, lookback=2)
        hh, hl, lh, ll = _swing_structure_counts(swing_highs, swing_lows, last_n=3)

        recent_8  = closes[-8:]
        rc8_max   = max(recent_8) if recent_8 else 1
        range_pct = ((rc8_max - min(recent_8)) / rc8_max * 100
                     if rc8_max > 0 else 100)

        # Token age (minutes)
        token_age_min = (
            token_data.get('age_minutes')
            or token_data.get('token_age_minutes')
            or (token_data.get('age_hours', 0) * 60)
            or 999
        )
        try:
            token_age_min = float(token_age_min)
        except (TypeError, ValueError):
            token_age_min = 999.0

        logger.info(
            f'   🔢 STAGE1 [{token_name}]: '
            f'age={token_age_min:.0f}m | ath_ratio={ath_ratio:.2f} | '
            f'prior_pump={prior_pump_pct:.0f}% | since_ath={candles_since_ath} | '
            f'range={range_pct:.1f}% | vol_slope={vol_slope:.2f} | '
            f'HH={hh} HL={hl} LH={lh} LL={ll}'
        )

        # ── 1. LAUNCH: Very new token ──────────────────────────────────────────
        if token_age_min < 15 or len(candle_data) < 12:
            logger.info(f'   ✅ STAGE1 [{token_name}]: launch (age={token_age_min:.0f}m)')
            return _make_result('launch', STAGE_SCORES['launch'], 60,
                                'STRUCTURE', 'PROCEED',
                                'Token in launch phase — establishing first range')

        # ── 2. BLOW-OFF TOP: Vertical spike near ATH + vol exhausting ─────────
        if len(highs) >= 3:
            last3_high = max(highs[-3:])
            last3_low  = min(lows[-3:])
            last3_move = ((last3_high - last3_low) / last3_low * 100
                          if last3_low > 0 else 0)
        else:
            last3_move = 0

        if last3_move > 40 and ath_ratio > 0.90 and candles_since_ath <= 4:
            rc = _try_reclassify(
                'blow_off_top', closes, highs, lows, volumes, token_data, chart_data,
                ath_ratio=ath_ratio
            )
            if rc:
                logger.info(f'   ✅ STAGE1 [{token_name}]: {rc["reclassification_reason"]}')
                return rc
            reason = (
                f'Blow-off top: last-3-candle move +{last3_move:.0f}%, '
                f'within {(1-ath_ratio)*100:.0f}% of ATH, vol_slope={vol_slope:.2f}'
            )
            logger.warning(f'   ⏳ STAGE1 [{token_name}]: DEFER — {reason}')
            return _make_result('blow_off_top', 0, 75, 'DEFER', 'DEFER_3MIN', reason)

        # ── 3. BREAKOUT: Price clearing resistance on volume ───────────────────
        resistance_level = 0.0
        if len(highs) >= 12:
            resistance_level = max(highs[-12:-2])

        diag_breakout  = bool((chart_data or {}).get('diagonal_breakout', False))
        market_phase   = str((chart_data or {}).get('market_phase', ''))
        chart_res      = float((chart_data or {}).get('resistance_level', 0) or 0)
        if chart_res > resistance_level:
            resistance_level = chart_res

        avg_vol  = sum(volumes) / len(volumes) if volumes else 1.0
        last_vol = volumes[-1] if volumes else 0.0
        vol_breakout = last_vol > avg_vol * 1.3

        price_cleared = (
            (resistance_level > 0 and current_price > resistance_level * 1.015)
            or diag_breakout
            or market_phase == 'EXPANSION'
        )

        if price_cleared and vol_breakout:
            logger.info(f'   ✅ STAGE1 [{token_name}]: breakout → MOMENTUM path '
                        f'(res={resistance_level:.6f}, vol {last_vol/avg_vol:.1f}x avg)')
            return _make_result(
                'breakout', STAGE_SCORES['breakout'], 80, 'MOMENTUM', 'PROCEED',
                f'Breakout confirmed: price cleared resistance, vol {last_vol/avg_vol:.1f}x avg'
            )

        # ── 4. DUMP / BLEED-OUT: Systematic decline ───────────────────────────
        if ath_ratio < 0.55 and ll >= 2 and vol_slope <= 0:
            rc = _try_reclassify(
                'dump_bleed_out', closes, highs, lows, volumes, token_data, chart_data,
                ath_ratio=ath_ratio
            )
            if rc:
                logger.info(f'   ✅ STAGE1 [{token_name}]: {rc["reclassification_reason"]}')
                return rc
            reason = (
                f'Dump/bleed-out: at {ath_ratio*100:.0f}% of ATH, '
                f'{ll} lower lows, vol_slope={vol_slope:.2f}'
            )
            logger.warning(f'   ⏳ STAGE1 [{token_name}]: DEFER — {reason}')
            return _make_result('dump_bleed_out', 0, 70, 'DEFER', 'DEFER_3MIN', reason)

        # ── 5. DISTRIBUTION: Post-pump stalling ───────────────────────────────
        is_distributing = (
            prior_pump_pct >= 100
            and 0.55 <= ath_ratio < 0.85
            and vol_slope < -0.05
            and (lh >= 1 or (range_pct < 18 and vol_slope < -0.10))
        )
        if is_distributing:
            rc = _try_reclassify(
                'distribution', closes, highs, lows, volumes, token_data, chart_data,
                ath_ratio=ath_ratio
            )
            if rc:
                logger.info(f'   ✅ STAGE1 [{token_name}]: {rc["reclassification_reason"]}')
                return rc
            reason = (
                f'Distribution: prior_pump={prior_pump_pct:.0f}%, '
                f'at {ath_ratio*100:.0f}% of ATH, vol declining {vol_slope*100:.0f}%'
            )
            logger.warning(f'   ⏳ STAGE1 [{token_name}]: DEFER — {reason}')
            return _make_result('distribution', 0, 65, 'DEFER', 'DEFER_3MIN', reason)

        # ── 6. PRE-BREAKOUT PRESSURE: Compression + rising vol + higher lows ──
        if range_pct < 12 and vol_slope > 0.10 and hl >= 1:
            # pre_breakout_pressure is eligible for BOTH paths: a momentum breakout
            # above the compression zone (MOMENTUM) or a structure re-test entry (STRUCTURE).
            # Task #5 pipeline router will select the active path based on candle action at entry.
            logger.info(f'   ✅ STAGE1 [{token_name}]: pre_breakout_pressure → BOTH paths eligible '
                        f'(range={range_pct:.1f}%, vol_slope={vol_slope:.2f}, HL={hl})')
            return _make_result(
                'pre_breakout_pressure', STAGE_SCORES['pre_breakout_pressure'], 75,
                'BOTH', 'PROCEED',
                f'Pre-breakout pressure: range {range_pct:.1f}%, '
                f'vol rising +{vol_slope*100:.0f}%, {hl} higher lows — '
                f'eligible for momentum breakout or structure re-test entry'
            )

        # ── 7. SHAKEOUT: Pullback from prior move + higher lows forming ───────
        pullback_from_ath = (1.0 - ath_ratio) * 100
        is_shakeout = (
            prior_pump_pct >= 30
            and pullback_from_ath >= 10
            and ath_ratio >= 0.55
            and hl >= 1
        )
        if is_shakeout:
            logger.info(f'   ✅ STAGE1 [{token_name}]: shakeout '
                        f'(pullback={pullback_from_ath:.0f}%, HL={hl})')
            return _make_result(
                'shakeout', STAGE_SCORES['shakeout'], 70, 'STRUCTURE', 'PROCEED',
                f'Shakeout: {pullback_from_ath:.0f}% below ATH, {hl} higher lows forming'
            )

        # ── 8. ACCUMULATION: Tight range, declining or flat volume ─────────────
        if range_pct < 15:
            logger.info(f'   ✅ STAGE1 [{token_name}]: accumulation (range={range_pct:.1f}%)')
            return _make_result(
                'accumulation', STAGE_SCORES['accumulation'], 65, 'STRUCTURE', 'PROCEED',
                f'Accumulation: tight range {range_pct:.1f}%, vol_slope={vol_slope:.2f}'
            )

        # ── 9. TREND / CONTINUATION: HH+HL staircase ──────────────────────────
        if hh >= 2 and hl >= 2:
            logger.info(f'   ✅ STAGE1 [{token_name}]: trend_continuation '
                        f'(HH={hh}, HL={hl})')
            return _make_result(
                'trend_continuation', STAGE_SCORES['trend_continuation'], 70,
                'STRUCTURE', 'PROCEED',
                f'Trend continuation: {hh} HH + {hl} HL staircase'
            )

        # ── DEFAULT: Ambiguous — proceed as accumulation with reduced confidence ─
        logger.info(
            f'   ⚠️ STAGE1 [{token_name}]: ambiguous structure '
            f'(range={range_pct:.1f}%, HH={hh}, HL={hl}) — accumulation assumed'
        )
        return _make_result(
            'accumulation', 10, 40, 'STRUCTURE', 'PROCEED',
            'Ambiguous structure — proceeding as accumulation with reduced confidence'
        )

    except Exception as exc:
        logger.warning(f'   ⚠️ STAGE1 [{token_name}]: classifier error — {exc} — proceeding')
        return _make_result('launch', 8, 20, 'STRUCTURE', 'PROCEED',
                            f'Stage classifier error: {exc}')
