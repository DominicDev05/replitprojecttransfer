"""
BullishPatternDetector — Mar 2026

Detects 8 bullish chart patterns + computes a pressure score (0–100).
Used by entry_gates.py to require a confirmed bullish structure before entry.

Decision logic (called from entry_gates):
  confirmed pattern (confidence > 75 AND volume_confirmed)  → allow entry
  pressure_score >= 70 (pre-pattern pressure)               → allow early entry
  forming_pattern + pressure_score > 60                     → DEDE watchlist
  else                                                      → DEFER

Patterns (weighted):
  ⭐⭐⭐⭐⭐  Ascending Triangle, Bull Flag
  ⭐⭐⭐⭐    Staircase (HH+HL), Flat Base, Falling Wedge, Liquidity Sweep Reversal
  ⭐⭐⭐     Double Bottom, Symmetrical Triangle
"""

import logging
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

# Pattern weights (higher = more reliable on Pump.fun)
# Scale: 10-25 (upgraded from 3-5 — pattern now dominates pressure in scoring)
PATTERN_WEIGHTS = {
    'ascending_triangle':       25,
    'bull_flag':                25,
    'staircase':                20,
    'flat_base':                18,
    'falling_wedge':            15,
    'liquidity_sweep_reversal': 15,
    'double_bottom':            12,
    'symmetrical_triangle':     10,
}

# Minimum candles required for reliable structure detection (raised from 8)
MIN_CANDLES = 20
PREFERRED_CANDLES = 30


def _extract_ohlcv(candles: List[Dict]) -> Tuple[List, List, List, List, List]:
    """Extract parallel OHLCV lists from candle dicts."""
    opens, highs, lows, closes, volumes = [], [], [], [], []
    for c in candles:
        opens.append(float(c.get('open', 0) or 0))
        highs.append(float(c.get('high', 0) or 0))
        lows.append(float(c.get('low', 0) or 0))
        closes.append(float(c.get('close', 0) or 0))
        volumes.append(float(c.get('volume', 0) or 0))
    return opens, highs, lows, closes, volumes


def _swing_points(highs: List[float], lows: List[float], lookback: int = 3
                  ) -> Tuple[List[Tuple[int, float]], List[Tuple[int, float]]]:
    """Find swing highs and lows using a simple n-bar pivot."""
    swing_highs, swing_lows = [], []
    n = len(highs)
    for i in range(lookback, n - lookback):
        if all(highs[i] >= highs[j] for j in range(i - lookback, i + lookback + 1) if j != i):
            swing_highs.append((i, highs[i]))
        if all(lows[i] <= lows[j] for j in range(i - lookback, i + lookback + 1) if j != i):
            swing_lows.append((i, lows[i]))
    return swing_highs, swing_lows


def _volume_trend(volumes: List[float], lookback: int = 5) -> float:
    """Return slope of volume over last `lookback` candles. Positive = increasing."""
    if len(volumes) < lookback + 1:
        return 0.0
    recent = volumes[-lookback:]
    if recent[0] <= 0:
        return 0.0
    return (recent[-1] - recent[0]) / recent[0]


def _time_compression_factor(n_candles_forming: int) -> float:
    """Score 0–1 based on the pattern formation SPAN (end_idx - start_idx), NOT total dataset size.

    New curve (Task #33):
      ≤5  → 0.6   ultra-short — likely noise, penalised
      ≤10 → 0.75
      ≤20 → 0.9
      ≤40 → 1.0   ideal structure window — rewarded
      >40 → 0.85  long but still valid, slight penalty
    """
    if n_candles_forming <= 5:
        return 0.6
    elif n_candles_forming <= 10:
        return 0.75
    elif n_candles_forming <= 20:
        return 0.9
    elif n_candles_forming <= 40:
        return 1.0
    else:
        return 0.85


# ─────────────────────────────────────────────────────────────────────────────
# Universal pre-validation gate
# ─────────────────────────────────────────────────────────────────────────────

def _universal_validate(
    highs: List[float], lows: List[float], closes: List[float],
    volumes: List[float], chart_data: Optional[Dict], pattern_type: str
) -> Tuple[bool, str]:
    """
    Universal gate that runs BEFORE every individual pattern detector.

    Checks (in order):
      1. Data sufficiency  — >= MIN_CANDLES valid candles
      2. Noise filter      — avg wick/body ratio <= 1.5 (messy structure rejected)
      3. Trend context     — ascending_triangle / bull_flag blocked in confirmed downtrend
                             (uses PRICE trend_direction, NOT volume trend)
      4. Compression       — ascending_triangle / symmetrical_triangle must show
                             narrowing range (last-half < 60% of first-half)

    Returns (passed: bool, reason_if_failed: str).
    """
    n = len(closes)

    # 1. Data sufficiency
    if n < MIN_CANDLES:
        return False, f"insufficient data ({n} < {MIN_CANDLES} candles)"

    # 2. Noise filter: proxy wick/body ratio over recent candles
    # Body proxy = |close - midpoint| * 2  (no open price available)
    wick_ratios: List[float] = []
    for i in range(max(0, n - 15), n):
        candle_range = highs[i] - lows[i]
        if candle_range > 0:
            midpoint = (highs[i] + lows[i]) / 2.0
            body_proxy = abs(closes[i] - midpoint) * 2.0
            if body_proxy > 0:
                wick_ratios.append((candle_range - body_proxy) / body_proxy)
    if wick_ratios:
        avg_wick_ratio = sum(wick_ratios) / len(wick_ratios)
        _noise_threshold = 1.5
        if chart_data:
            _vol_5m = float(chart_data.get('volume_5m', 0) or chart_data.get('volume_5min', 0) or 0)
            _mc = float(chart_data.get('market_cap', 0) or chart_data.get('marketCap', 0) or 0)
            if _mc > 0 and _vol_5m > 0 and (_vol_5m / _mc * 100) > 3.0:
                _noise_threshold = 2.0
        if avg_wick_ratio > _noise_threshold:
            return False, f"noisy structure (avg wick/body {avg_wick_ratio:.1f} > {_noise_threshold})"

    # 3. Trend context — only enforce for bullish directional patterns
    if pattern_type in ('ascending_triangle', 'bull_flag'):
        trend_direction: Optional[str] = None
        breakout_confirmed: bool = False
        if chart_data:
            trend_direction = chart_data.get('trend_direction')
            breakout_confirmed = bool(
                chart_data.get('breakout_confirmed') or
                chart_data.get('breakout_detected')
            )
        if not trend_direction and n >= 10:
            # Infer price trend: compare first-half mean vs second-half mean
            mid = n // 2
            first_mean = sum(closes[:mid]) / mid
            second_mean = sum(closes[mid:]) / (n - mid)
            if first_mean > 0 and second_mean < first_mean * 0.92:
                trend_direction = 'down'
        if trend_direction == 'down' and not breakout_confirmed:
            return False, f"{pattern_type}: price trend is down — invalid context for bullish pattern"

    # 4. Compression check for converging patterns
    if pattern_type in ('ascending_triangle', 'symmetrical_triangle'):
        mid = n // 2
        if mid >= 3 and (n - mid) >= 3:
            first_range = max(closes[:mid]) - min(closes[:mid])
            last_range = max(closes[mid:]) - min(closes[mid:])
            if first_range > 0 and last_range >= first_range * 0.60:
                return False, (
                    f"{pattern_type}: not compressing enough "
                    f"(ratio {last_range/first_range:.2f} >= 0.60)"
                )

    return True, ""


# ─────────────────────────────────────────────────────────────────────────────
# Individual pattern detectors
# ─────────────────────────────────────────────────────────────────────────────

def _detect_ascending_triangle(highs, lows, closes, volumes,
                                existing_chart_data: Dict = None) -> Optional[Dict]:
    """
    Flat resistance ceiling + higher lows building up.
    Buyers getting more aggressive → breakout usually explosive.

    Requirements (upgraded):
      - Universal pre-validation must pass (noise, trend, compression)
      - >= 3 resistance touches within 3% band
      - >= 3 consecutive higher lows (4 swing lows needed)
      - Pattern span >= 12 candles (first to last resistance touch)
      - candles_since_last_touch <= 10 (pattern must be fresh)
      - Confidence derived from structure, NOT a fixed 65 base
    """
    # Universal pre-validation (must pass before anything else)
    _ok, _reason = _universal_validate(highs, lows, closes, volumes,
                                        existing_chart_data, 'ascending_triangle')
    if not _ok:
        logger.debug(f"   [PatternDetector] ascending_triangle: pre-validate failed — {_reason}")
        return None

    # ── Chart-data path (from ChartAnalyzer) ──────────────────────────────
    if existing_chart_data:
        acc_zone = existing_chart_data.get('accumulation_zone', {}) or {}
        diag = existing_chart_data.get('diagonal_analysis', {}) or {}
        asc_sup = diag.get('ascending_support') or {}
        trend = acc_zone.get('trend_within_range', '')

        if trend in ('ascending_triangle', 'accumulation') or (asc_sup and acc_zone.get('is_accumulating')):
            confidence = int((acc_zone.get('confidence', 0.5) or 0.5) * 100)
            resistance_level = existing_chart_data.get('resistance_level', 0)
            current_price = closes[-1] if closes else 0
            stage = 'forming'
            if resistance_level > 0 and current_price > resistance_level * 1.01:
                stage = 'breaking'
                confidence = min(95, confidence + 15)
            elif confidence >= 60:
                stage = 'confirmed'
            vol_up = _volume_trend(volumes) > 0
            return {'name': 'ascending_triangle', 'confidence': confidence,
                    'stage': stage, 'volume_confirmed': vol_up,
                    'start_idx': 0, 'end_idx': len(closes) - 1}

    # ── Manual fallback detection (upgraded) ──────────────────────────────
    swing_highs, swing_lows = _swing_points(highs, lows)

    # Need enough swing points to form a real triangle
    if len(swing_highs) < 3 or len(swing_lows) < 4:
        return None

    # Find resistance level: dominant high from last 6 swing highs
    top_pairs = swing_highs[-6:]
    resistance = max(v for _, v in top_pairs)
    if resistance <= 0:
        return None

    touches = [(idx, v) for idx, v in top_pairs
               if abs(v - resistance) / resistance <= 0.03]
    _min_touches = 3
    if len(swing_lows) >= 3:
        _sl_vals = [v for _, v in swing_lows[-3:]]
        _hl_confirm = all(_sl_vals[i] < _sl_vals[i+1] for i in range(len(_sl_vals)-1))
        if _hl_confirm:
            _min_touches = 2
    if len(touches) < _min_touches:
        return None

    # Pattern span: distance from first to last touch must be >= 12 candles
    first_touch_idx = touches[0][0]
    last_touch_idx = touches[-1][0]
    if (last_touch_idx - first_touch_idx) < 12:
        return None

    # Pattern expiry: last touch must be recent (not stale)
    candles_since_last_touch = len(highs) - 1 - last_touch_idx
    if candles_since_last_touch > 10:
        return None

    # Higher lows: need >= 3 consecutive higher lows (requires 4 swing lows)
    low_pairs = swing_lows[-5:]
    lv = [v for _, v in low_pairs]
    hl_count = sum(1 for i in range(1, len(lv)) if lv[i] > lv[i - 1])
    if hl_count < 3:
        return None

    # Confidence from structure quality (no fixed base — earned from structure)
    touch_pts = min(24, len(touches) * 8)    # 3×8=24 cap
    hl_pts    = min(21, hl_count * 7)         # 3×7=21 cap
    comp_pts  = 15                             # compression already validated above
    vol_up    = _volume_trend(volumes) > 0
    vol_pts   = 10 if vol_up else 0
    confidence = touch_pts + hl_pts + comp_pts + vol_pts  # max 70

    # Stage
    stage = 'confirmed' if (hl_count >= 3 and len(touches) >= 3) else 'forming'
    if closes and closes[-1] > resistance * 1.01:
        stage = 'breaking'
        confidence = min(95, confidence + 10)

    return {'name': 'ascending_triangle', 'confidence': min(95, confidence),
            'stage': stage, 'volume_confirmed': vol_up,
            'start_idx': first_touch_idx, 'end_idx': last_touch_idx}


def _detect_bull_flag(highs, lows, closes, volumes,
                      existing_chart_data: Dict = None) -> Optional[Dict]:
    """
    Strong flagpole pump + tight channel consolidation = pause before continuation.

    Requirements (upgraded):
      - Universal pre-validation must pass (noise, trend context)
      - Flagpole >= 20%
      - Consolidation span: 5–25 candles (raised minimum from 3 to 5)
      - Consolidation range <= 50% of flagpole (tightened from 60%)
      - Volume contraction during flag phase (not just overall vol trend)
      - Confidence derived from structure, NOT a fixed 70 base
    """
    # Universal pre-validation (must pass before anything else)
    _ok, _reason = _universal_validate(highs, lows, closes, volumes,
                                        existing_chart_data, 'bull_flag')
    if not _ok:
        logger.debug(f"   [PatternDetector] bull_flag: pre-validate failed — {_reason}")
        return None

    # ── Chart-data path (from ChartAnalyzer) ──────────────────────────────
    if existing_chart_data:
        cont = existing_chart_data.get('continuation_pattern', {}) or {}
        if cont.get('pattern_type') in ('flag', 'pennant') and cont.get('is_bullish'):
            flagpole_change = ((cont.get('flagpole_height', 0) or 0) /
                               (closes[0] if closes else 1) * 100)
            if flagpole_change < 20:
                return None  # Fake flag — weak flagpole
            confidence = int((cont.get('pattern_confidence', 0.6) or 0.6) * 100)
            stage = 'breaking' if cont.get('breakout_detected') else 'confirmed'
            vol_up = _volume_trend(volumes) > 0
            return {'name': 'bull_flag', 'confidence': confidence,
                    'stage': stage, 'volume_confirmed': vol_up,
                    'start_idx': 0, 'end_idx': len(closes) - 1}

    # ── Manual fallback detection (upgraded) ──────────────────────────────
    # MIN_CANDLES already checked by universal_validate
    n = len(closes)

    # Find flagpole: big move in first third
    third = max(3, n // 3)
    flagpole_low = min(closes[:third])
    flagpole_high = max(closes[:third])
    if flagpole_low <= 0:
        return None
    flagpole_pct = (flagpole_high - flagpole_low) / flagpole_low * 100
    if flagpole_pct < 20:
        return None  # Weak flagpole

    # Consolidation window: remaining candles after flagpole
    consol = closes[third:]
    consol_vols = volumes[third:] if len(volumes) > third else []
    if not consol:
        return None

    # Minimum consolidation span: 5 candles (raised from 3 — avoids noise)
    if len(consol) < 5:
        return None

    # Maximum consolidation span: 25 candles
    if len(consol) > 25:
        consol = consol[-25:]
        consol_vols = consol_vols[-25:] if consol_vols else []

    # Consolidation range must be <= 50% of flagpole (tightened from 60%)
    consol_high = max(consol)
    consol_range = (consol_high - min(consol)) / consol_high * 100 if consol_high > 0 else 100
    if consol_range > flagpole_pct * 0.50:
        return None  # Not tight enough to be a flag

    # Flag: consolidation must slope slightly down or sideways (not rallying)
    flag_slope = (consol[-1] - consol[0]) / (consol[0] or 1) * 100
    if flag_slope > 10:
        return None  # Consolidation going up too much — not a flag

    # Volume contraction during flag (separate from overall vol trend)
    vol_contracting = False
    if len(consol_vols) >= 4:
        mid_v = len(consol_vols) // 2
        early_flag_vol = sum(consol_vols[:mid_v]) / max(1, mid_v)
        late_flag_vol  = sum(consol_vols[mid_v:]) / max(1, len(consol_vols) - mid_v)
        vol_contracting = late_flag_vol < early_flag_vol * 0.90

    # Overall volume trend (for volume_confirmed field)
    vol_up = _volume_trend(volumes) > 0

    stage = 'breaking' if (consol_high > 0 and closes[-1] > consol_high * 1.01) else 'forming'

    # Confidence derived from structure quality (no fixed 70 base)
    flagpole_pts  = min(20, int(flagpole_pct * 0.4))    # stronger pole = higher pts, cap 20
    tightness_pts = max(0, int((0.50 - consol_range / flagpole_pct) * 80)) if flagpole_pct > 0 else 0
    tightness_pts = min(20, tightness_pts)
    vol_pts       = 15 if vol_contracting else 0
    break_pts     = 10 if stage == 'breaking' else 0
    confidence    = flagpole_pts + tightness_pts + vol_pts + break_pts  # max ~65 base

    return {'name': 'bull_flag', 'confidence': min(90, confidence),
            'stage': stage, 'volume_confirmed': vol_up,
            'start_idx': 0, 'end_idx': len(closes) - 1}


def _detect_staircase(highs, lows, closes, volumes) -> Optional[Dict]:
    """
    Consistent sequence of higher highs AND higher lows — healthy uptrend structure.

    Requirements (Task #33 upgrade):
      - MIN_CANDLES (already checked upstream)
      - ALL of the last 5 swing highs must be rising AND all of last 5 swing lows must be rising
      - Minimum 3 confirmed steps (n_steps < 3 → None)
      - Anti-chop filter: pattern range must be > 8% to confirm a real move
      - Confidence earned from structure: n_steps × 12 + vol_pts (no fixed base)
    """
    if len(closes) < MIN_CANDLES:
        return None
    swing_highs, swing_lows = _swing_points(highs, lows)
    if len(swing_highs) < 2 or len(swing_lows) < 2:
        return None

    # Take up to 5 most recent swing pairs for count and span
    hh_pairs = swing_highs[-5:]
    hl_pairs = swing_lows[-5:]
    hh_indices = [idx for idx, _ in hh_pairs]
    hl_indices = [idx for idx, _ in hl_pairs]
    hh_vals = [v for _, v in hh_pairs]
    hl_vals = [v for _, v in hl_pairs]

    # All swing highs must be rising AND all swing lows must be rising
    hh_ok = all(hh_vals[i] < hh_vals[i + 1] for i in range(len(hh_vals) - 1))
    hl_ok = all(hl_vals[i] < hl_vals[i + 1] for i in range(len(hl_vals) - 1))
    if not (hh_ok and hl_ok):
        return None

    # n_steps = number of confirmed HH+HL pairs
    n_steps = min(len(hh_vals), len(hl_vals))
    if n_steps < 3:
        return None

    # Anti-chop filter: overall range of the pattern window must be > 8%
    start_idx = min(min(hh_indices), min(hl_indices))
    end_idx   = max(max(hh_indices), max(hl_indices))
    pattern_highs = highs[start_idx:end_idx + 1]
    pattern_lows  = lows[start_idx:end_idx + 1]
    if pattern_lows and min(pattern_lows) > 0:
        range_pct = (max(pattern_highs) - min(pattern_lows)) / min(pattern_lows)
        if range_pct < 0.08:
            return None  # Micro-chop — not a real staircase

    vol_up = _volume_trend(volumes) > 0
    vol_pts = 10 if vol_up else 0
    # Confidence fully earned from step count (no fixed base — Task #33)
    confidence = (n_steps * 12) + vol_pts
    stage = 'confirmed' if n_steps >= 3 else 'forming'
    return {'name': 'staircase', 'confidence': min(90, confidence),
            'stage': stage, 'volume_confirmed': vol_up,
            'start_idx': start_idx, 'end_idx': end_idx}


def _detect_flat_base(highs, lows, closes, volumes) -> Optional[Dict]:
    """
    Near-zero volatility tight range after a move — usually precedes violent breakout.
    Candle bodies very small, price barely moving.
    """
    if len(closes) < 6:
        return None

    # Look at last 8 candles for tightness
    recent = closes[-8:]
    if not recent or max(recent) <= 0:
        return None
    range_pct = (max(recent) - min(recent)) / max(recent) * 100

    # Need range < 8% to qualify as flat base
    if range_pct > 8:
        return None

    # Volume should be declining (accumulation, not distribution)
    vol_trend = _volume_trend(volumes, lookback=5)
    vol_declining = vol_trend < 0

    # 🔥 Mar 2026 (Task #9 rev2): PRIOR IMPULSE REQUIREMENT — 35% directional threshold.
    #
    # Rules:
    #  1. Fail-closed: if the prior window is too short to evaluate, return None.
    #     (We cannot confirm a prior impulse without sufficient history.)
    #  2. Directional check: the impulse must be ASCENDING (min appears before max
    #     in the prior window).  A downtrend of equal amplitude is NOT a valid prior
    #     impulse — it means the token is compressing out of a decline, not a pump.
    #  3. Magnitude check: high-to-low range ≥ 35% (raised from the original 10%).
    #
    # Lookback: 15 candles ([-23:-8]) preferred; 12 candles ([-20:-8]) accepted.
    # If neither window is available → fail closed.
    if len(closes) >= 23:
        prior = closes[-23:-8]
    elif len(closes) >= 20:
        prior = closes[-20:-8]
    else:
        # Insufficient history — cannot verify prior impulse → fail closed
        return None

    prior_min_idx = prior.index(min(prior))
    prior_max_idx = prior.index(max(prior))
    prior_move = (max(prior) - min(prior)) / (min(prior) or 1) * 100

    # Directional gate: minimum must precede maximum (bullish impulse, not a dump)
    if prior_min_idx >= prior_max_idx:
        return None  # Downtrend compression — not a valid flat base setup

    # Magnitude gate: impulse must be ≥ 35%
    if prior_move < 35:
        return None  # Prior move too small — dead sideways token, not a flat base

    confidence = 65 + (10 if vol_declining else 0) + (10 if range_pct < 4 else 0)
    # Stage: if volume is declining and range is very tight, breakout likely
    stage = 'confirmed' if (vol_declining and range_pct < 5) else 'forming'
    _start = max(0, len(closes) - 23)
    return {'name': 'flat_base', 'confidence': min(90, confidence),
            'stage': stage, 'volume_confirmed': True,
            'start_idx': _start, 'end_idx': len(closes) - 1}


def _detect_falling_wedge(highs, lows, closes, volumes) -> Optional[Dict]:
    """
    Lower highs + lower lows but range NARROWING — selling pressure dying.
    Break upward = strong reversal signal.
    """
    if len(closes) < MIN_CANDLES:
        return None
    swing_highs, swing_lows = _swing_points(highs, lows)
    if len(swing_highs) < 2 or len(swing_lows) < 2:
        return None

    h_pairs = swing_highs[-3:]
    l_pairs = swing_lows[-3:]
    h_indices = [idx for idx, _ in h_pairs]
    l_indices = [idx for idx, _ in l_pairs]
    h_vals = [v for _, v in h_pairs]
    l_vals = [v for _, v in l_pairs]

    # Both highs and lows must be declining
    h_declining = all(h_vals[i] > h_vals[i + 1] for i in range(len(h_vals) - 1))
    l_declining = all(l_vals[i] > l_vals[i + 1] for i in range(len(l_vals) - 1))
    if not (h_declining and l_declining):
        return None

    # Range must be narrowing (key distinction from descending channel)
    if len(h_vals) >= 2 and len(l_vals) >= 2:
        early_range = h_vals[0] - l_vals[0] if l_vals[0] > 0 else 0
        late_range = h_vals[-1] - l_vals[-1] if l_vals[-1] > 0 else 0
        if early_range <= 0 or late_range >= early_range * 0.85:
            return None  # Not meaningfully narrowing

    # Check for upward break (current price above last swing high)
    current = closes[-1]
    last_swing_high = h_vals[-1] if h_vals else 0
    stage = 'breaking' if (last_swing_high > 0 and current > last_swing_high) else 'forming'
    vol_up = _volume_trend(volumes) > 0
    confidence = 65 + (15 if stage == 'breaking' else 0) + (10 if vol_up else 0)
    _si = min((min(h_indices) if h_indices else 0), (min(l_indices) if l_indices else 0))
    _ei = max((max(h_indices) if h_indices else len(closes)-1), (max(l_indices) if l_indices else len(closes)-1))
    return {'name': 'falling_wedge', 'confidence': min(90, confidence),
            'stage': stage, 'volume_confirmed': vol_up,
            'start_idx': _si, 'end_idx': _ei}


def _detect_double_bottom(highs, lows, closes, volumes) -> Optional[Dict]:
    """
    Price hits same support level twice, second bounce stronger.
    Strong support confirmed.

    Requirements (Task #33 upgrade):
      - Universal pre-validation must pass (noise + trend context)
      - Minimum 20 candles (raised from 12)
      - Two lows within 3% of each other (tightened from 5%)
      - Neckline (peak between bottoms) must be ≥ 5% above first bottom
      - Current price must show ≥ 2% bounce from second bottom
    """
    if len(closes) < 20:  # raised from 12
        return None

    # Apply universal validation (noise + trend check)
    _ok, _reason = _universal_validate(highs, lows, closes, volumes, None, 'double_bottom')
    if not _ok:
        logger.debug(f"   [PatternDetector] double_bottom: pre-validate failed — {_reason}")
        return None

    swing_highs, swing_lows = _swing_points(highs, lows, lookback=2)
    if len(swing_lows) < 2:
        return None

    # Find two lows within 3% of each other (tightened from 5%)
    recent_lows = swing_lows[-4:]
    found = False
    bottom1_val, bottom2_val = 0.0, 0.0
    found_idx1, found_idx2 = 0, len(closes) - 1
    for i in range(len(recent_lows) - 1):
        idx1, v1 = recent_lows[i]
        idx2, v2 = recent_lows[i + 1]
        if v1 <= 0 or v2 <= 0:
            continue
        # Two lows within 3% of each other (tightened — Task #33)
        if abs(v1 - v2) / v1 <= 0.03 and idx2 - idx1 >= 5:
            # Neckline: swing high between the two bottoms must be ≥ 5% above first bottom
            mid_highs = [v for idx, v in swing_highs if idx1 < idx < idx2]
            if mid_highs and (max(mid_highs) - v1) / v1 >= 0.05:
                found = True
                bottom1_val, bottom2_val = v1, v2
                found_idx1, found_idx2 = idx1, idx2
                break

    if not found:
        return None

    # Second bottom should ideally be slightly higher (stronger support)
    second_stronger = bottom2_val >= bottom1_val * 0.98
    current = closes[-1]
    bounce_pct = (current - bottom2_val) / bottom2_val * 100 if bottom2_val > 0 else 0
    if bounce_pct < 2:
        return None  # No bounce yet

    vol_up = _volume_trend(volumes) > 0
    stage = 'breaking' if bounce_pct > 10 else ('confirmed' if second_stronger else 'forming')
    confidence = 60 + (10 if second_stronger else 0) + (10 if vol_up else 0) + min(10, int(bounce_pct))
    return {'name': 'double_bottom', 'confidence': min(90, confidence),
            'stage': stage, 'volume_confirmed': vol_up,
            'start_idx': found_idx1, 'end_idx': found_idx2}


def _detect_symmetrical_triangle(highs, lows, closes, volumes) -> Optional[Dict]:
    """
    Lower highs + higher lows converging toward a point.
    With bullish prior context, likely breaks up.
    """
    if len(closes) < MIN_CANDLES:
        return None
    swing_highs, swing_lows = _swing_points(highs, lows)
    if len(swing_highs) < 2 or len(swing_lows) < 2:
        return None

    h_pairs = swing_highs[-3:]
    l_pairs = swing_lows[-3:]
    h_indices = [idx for idx, _ in h_pairs]
    l_indices = [idx for idx, _ in l_pairs]
    h_vals = [v for _, v in h_pairs]
    l_vals = [v for _, v in l_pairs]

    # Lower highs AND higher lows
    h_declining = all(h_vals[i] > h_vals[i + 1] for i in range(len(h_vals) - 1))
    l_rising = all(l_vals[i] < l_vals[i + 1] for i in range(len(l_vals) - 1))
    if not (h_declining and l_rising):
        return None

    # Must be actually converging (not a broadening pattern)
    if len(h_vals) >= 2 and len(l_vals) >= 2:
        early_width = h_vals[0] - l_vals[0] if l_vals[0] > 0 else 0
        late_width = h_vals[-1] - l_vals[-1] if l_vals[-1] > 0 else 0
        if early_width <= 0 or late_width >= early_width:
            return None

    vol_up = _volume_trend(volumes) > 0
    stage = 'confirmed' if len(h_vals) >= 3 and len(l_vals) >= 3 else 'forming'
    confidence = 55 + (10 if vol_up else 0) + (10 if stage == 'confirmed' else 0)
    _si = min((min(h_indices) if h_indices else 0), (min(l_indices) if l_indices else 0))
    _ei = max((max(h_indices) if h_indices else len(closes)-1), (max(l_indices) if l_indices else len(closes)-1))
    return {'name': 'symmetrical_triangle', 'confidence': min(85, confidence),
            'stage': stage, 'volume_confirmed': vol_up,
            'start_idx': _si, 'end_idx': _ei}


def _detect_liquidity_sweep_reversal(opens, highs, lows, closes, volumes) -> Optional[Dict]:
    """
    Wick below support + immediate recovery + volume spike = smart money buying the dip.
    This is where bots typically fail — it looks like a breakdown but it's a reversal.

    Requirements (Task #33 upgrade):
      - Universal pre-validation must pass
      - Minimum 10 candles (raised from 5)
      - Lower wick = min(open, close) - low  [wick bug fixed — walrus operator removed]
      - Lower wick must be ≥ 40% of total candle range
      - Close must be in top 50% of candle range (strong reclaim required)
      - Recovery ≥ 3% from sweep low
    """
    if len(closes) < 10:  # raised from 5
        return None

    # Apply universal validation (noise filter + trend context)
    _ok, _reason = _universal_validate(highs, lows, closes, volumes, None, 'liquidity_sweep_reversal')
    if not _ok:
        logger.debug(f"   [PatternDetector] liquidity_sweep_reversal: pre-validate failed — {_reason}")
        return None

    # Look at recent candles for a wick-sweep pattern
    for i in range(max(1, len(closes) - 5), len(closes)):
        c = closes[i]
        l_now = lows[i]
        h_now = highs[i]
        o = opens[i] if opens and i < len(opens) else c  # use actual open (Task #33 wick fix)

        if c <= 0 or o <= 0:
            continue

        candle_range = h_now - l_now
        if candle_range <= 0:
            continue

        # Lower wick: min(open, close) - low  [bug fixed — was using walrus operator (opens := c)]
        lower_wick_pct = (min(o, c) - l_now) / candle_range
        if lower_wick_pct < 0.40:
            continue

        # Recovery: close significantly above the wick low
        recovery_pct = (c - l_now) / l_now * 100 if l_now > 0 else 0
        if recovery_pct < 3:
            continue

        # Close must be in top 50% of candle (strong reclaim — Task #33)
        if c < (l_now + candle_range * 0.5):
            continue

        # Volume spike at this candle
        if i > 0 and volumes[i] > volumes[i - 1] * 1.3:
            vol_up = True
        else:
            vol_up = _volume_trend(volumes) > 0

        stage = 'confirmed' if recovery_pct > 8 else 'forming'
        confidence = 65 + (15 if recovery_pct > 10 else 5) + (10 if vol_up else 0)
        return {'name': 'liquidity_sweep_reversal', 'confidence': min(90, confidence),
                'stage': stage, 'volume_confirmed': vol_up,
                'start_idx': max(0, i - 3), 'end_idx': i}

    return None


# ─────────────────────────────────────────────────────────────────────────────
# Pressure Score
# ─────────────────────────────────────────────────────────────────────────────

def _compute_pressure_score(highs: List[float], lows: List[float],
                             closes: List[float], volumes: List[float],
                             existing_chart_data: Dict = None) -> Tuple[int, Dict]:
    """
    Compute 0–100 pressure score from 5 components.
    High pressure = pattern about to form, early entry allowed.
    """
    breakdown = {}
    total = 0

    # 1. Higher lows count (0–25 pts)
    swing_highs, swing_lows = _swing_points(highs, lows, lookback=2)
    hl_count = 0
    lv = [v for _, v in swing_lows[-4:]]
    for i in range(1, len(lv)):
        if lv[i] > lv[i - 1]:
            hl_count += 1
    hl_pts = min(25, hl_count * 10)
    breakdown['higher_lows'] = hl_pts
    total += hl_pts

    # 2. Range tightening / compression (0–20 pts)
    if existing_chart_data:
        acc = existing_chart_data.get('accumulation_zone', {}) or {}
        range_pct = acc.get('range_width_pct', 100)
    else:
        recent = closes[-10:] if len(closes) >= 10 else closes
        range_pct = (max(recent) - min(recent)) / max(recent) * 100 if recent and max(recent) > 0 else 100
    if range_pct < 5:
        comp_pts = 20
    elif range_pct < 10:
        comp_pts = 15
    elif range_pct < 20:
        comp_pts = 8
    else:
        comp_pts = 0
    breakdown['compression'] = comp_pts
    total += comp_pts

    # 3. Volume trend increasing (0–20 pts)
    vol_trend = _volume_trend(volumes, lookback=6)
    if vol_trend > 0.5:
        vol_pts = 20
    elif vol_trend > 0.2:
        vol_pts = 14
    elif vol_trend > 0:
        vol_pts = 8
    else:
        vol_pts = 0
    breakdown['volume_trend'] = vol_pts
    total += vol_pts

    # 4. Wick rejections at support (0–20 pts)
    # Count candles with significant lower wicks (buying dips)
    wick_rejections = 0
    for i in range(max(0, len(closes) - 10), len(closes)):
        c = closes[i]
        l = lows[i]
        h = highs[i]
        candle_range = h - l
        if candle_range > 0:
            lower_wick = min(c, highs[i - 1] if i > 0 else c) - l
            if lower_wick / candle_range > 0.35:
                wick_rejections += 1
    wick_pts = min(20, wick_rejections * 5)
    breakdown['wick_rejections'] = wick_pts
    total += wick_pts

    # 5. Failed breakdowns (0–15 pts)
    # Price dipped below a recent low then recovered above it
    failed_breaks = 0
    recent_closes = closes[-12:] if len(closes) >= 12 else closes
    for i in range(2, len(recent_closes)):
        prior_low = min(recent_closes[max(0, i - 5):i])
        if recent_closes[i] < prior_low * 0.98 and recent_closes[min(i + 1, len(recent_closes) - 1)] > prior_low:
            failed_breaks += 1
    fb_pts = min(15, failed_breaks * 8)
    breakdown['failed_breakdowns'] = fb_pts
    total += fb_pts

    return min(100, total), breakdown


# ─────────────────────────────────────────────────────────────────────────────
# Fake pattern filter
# ─────────────────────────────────────────────────────────────────────────────

def _validate_pattern(pattern: Dict, highs: List, lows: List,
                       closes: List, volumes: List) -> Tuple[bool, str]:
    """
    Validate a detected pattern against volume and structural quality.
    Returns (valid, reason_if_invalid).
    """
    name = pattern.get('name', '')
    vol_trend = _volume_trend(volumes)

    # Universal: No pattern is valid if volume is declining AND pattern is not a flat base
    if name != 'flat_base' and vol_trend < -0.3:
        return False, f"{name}: volume declining too fast — fake pattern"

    # Bull flag: flagpole must be substantial
    if name == 'bull_flag':
        if len(closes) >= 15:
            third = len(closes) // 3
            flagpole_start = min(closes[:third])
            flagpole_top = max(closes[:third])
            if flagpole_start > 0:
                flagpole_pct = (flagpole_top - flagpole_start) / flagpole_start * 100
                if flagpole_pct < 20:
                    return False, "bull_flag: flagpole too weak (<20%)"

    # Ascending triangle: lower highs must not be declining too steeply (would be falling wedge instead)
    if name == 'ascending_triangle':
        swing_highs, _ = _swing_points(highs, lows)
        if len(swing_highs) >= 2:
            h_vals = [v for _, v in swing_highs[-3:]]
            if len(h_vals) >= 2 and h_vals[0] > 0:
                decline_pct = (h_vals[0] - h_vals[-1]) / h_vals[0] * 100
                if decline_pct > 15:
                    return False, "ascending_triangle: resistance declining too steeply — not a triangle"

    # Trap detection: breakout immediately wicked back
    if pattern.get('stage') == 'breaking' and len(closes) >= 3:
        last_close = closes[-1]
        last_high = highs[-1]
        last_low = lows[-1]
        candle_range = last_high - last_low
        # If the breakout candle has a big upper wick (>50% of range), price rejected
        if candle_range > 0:
            upper_wick = last_high - last_close
            if upper_wick / candle_range > 0.5:
                pattern['stage'] = 'confirmed'  # Downgrade from breaking to confirmed
                pattern['confidence'] = max(40, pattern.get('confidence', 60) - 15)

    return True, ""


# ─────────────────────────────────────────────────────────────────────────────
# Public wrapper — use this instead of the private _compute_pressure_score symbol
def compute_pressure_score(
    highs: List[float],
    lows: List[float],
    closes: List[float],
    volumes: List[float],
    existing_chart_data: Dict = None,
) -> Tuple[int, Dict]:
    """
    Public API for the pressure scoring engine.
    Returns (score: int 0-100, breakdown: dict).
    Delegates to internal implementation; prefer this over importing
    the private ``_compute_pressure_score`` directly.
    """
    return _compute_pressure_score(highs, lows, closes, volumes, existing_chart_data)


# Main entry point
# ─────────────────────────────────────────────────────────────────────────────

def detect_bullish_pattern(
    candle_data: Optional[List[Dict]],
    token_data: Dict[str, Any],
    chart_data: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Main function called from entry_gates.py.

    Returns:
        {
          'best_pattern': str or None,       # name of highest-confidence valid pattern
          'pattern_stage': str,              # 'forming' | 'confirmed' | 'breaking'
          'pattern_confidence': int,         # 0-100
          'pattern_weight': int,             # 10-25 (upgraded scale)
          'quality_tier': str,              # 'A+' | 'A' | 'B' | 'NONE'
          'volume_confirmed': bool,
          'pressure_score': int,             # 0-100
          'pressure_breakdown': dict,
          'forming_patterns': list[str],     # patterns in 'forming' stage
          'all_patterns': list[dict],        # all detected patterns (for logging)
          'defer_reason': str,               # actionable message if deferred
          'entry_decision': str,             # 'BUY' | 'EARLY_BUY' | 'WATCH' | 'DEFER'
        }
    """
    result = {
        'best_pattern': None,
        'pattern_stage': 'none',
        'pattern_confidence': 0,
        'pattern_weight': 0,
        'quality_tier': 'NONE',
        'volume_confirmed': False,
        'pressure_score': 0,
        'pressure_breakdown': {},
        'forming_patterns': [],
        'all_patterns': [],
        'defer_reason': '',
        'entry_decision': 'DEFER',
    }

    if not candle_data or len(candle_data) < MIN_CANDLES:
        result['defer_reason'] = "Insufficient candle data for pattern analysis"
        return result

    try:
        opens, highs, lows, closes, volumes = _extract_ohlcv(candle_data)

        # Remove zero-price candles
        valid = [(o, h, l, c, v) for o, h, l, c, v in zip(opens, highs, lows, closes, volumes) if c > 0]
        if len(valid) < MIN_CANDLES:
            result['defer_reason'] = "Insufficient valid price data"
            return result

        opens, highs, lows, closes, volumes = zip(*valid)
        opens, highs, lows, closes, volumes = list(opens), list(highs), list(lows), list(closes), list(volumes)

        # Compute pressure score
        pressure_score, pressure_breakdown = _compute_pressure_score(
            highs, lows, closes, volumes, chart_data)
        result['pressure_score'] = pressure_score
        result['pressure_breakdown'] = pressure_breakdown

        # Run all 8 pattern detectors
        # NOTE: _detect_liquidity_sweep_reversal now takes `opens` as first arg (Task #33 wick fix)
        detectors = [
            lambda: _detect_ascending_triangle(highs, lows, closes, volumes, chart_data),
            lambda: _detect_bull_flag(highs, lows, closes, volumes, chart_data),
            lambda: _detect_staircase(highs, lows, closes, volumes),
            lambda: _detect_flat_base(highs, lows, closes, volumes),
            lambda: _detect_falling_wedge(highs, lows, closes, volumes),
            lambda: _detect_liquidity_sweep_reversal(opens, highs, lows, closes, volumes),
            lambda: _detect_double_bottom(highs, lows, closes, volumes),
            lambda: _detect_symmetrical_triangle(highs, lows, closes, volumes),
        ]

        detected = []
        for detector in detectors:
            try:
                p = detector()
                if p:
                    # Task #33: patterns MUST define start_idx and end_idx.
                    # If absent, reject outright — no fallback span is allowed.
                    if 'start_idx' not in p or 'end_idx' not in p:
                        logger.debug(
                            f"   [PatternDetector] {p.get('name','?')}: "
                            "missing start_idx/end_idx — rejected (no fallback span)"
                        )
                        continue

                    # Apply time compression factor using PATTERN SPAN (not total dataset length)
                    pattern_span = max(1, p['end_idx'] - p['start_idx'])
                    raw_conf = p['confidence']
                    tcf = _time_compression_factor(pattern_span)
                    p['confidence'] = int(raw_conf * tcf)

                    # Span + TCF audit log
                    logger.debug(
                        f"   [PatternDetector] {p.get('name','?')}: "
                        f"PATTERN_SPAN={pattern_span} candles | TCF={tcf:.2f} | "
                        f"conf: {raw_conf} → {p['confidence']}"
                    )

                    # Hard confidence threshold: reject weak patterns before they leak into pipeline
                    if p['confidence'] < 60:
                        logger.debug(
                            f"   [PatternDetector] {p.get('name','?')}: "
                            f"confidence {p['confidence']} < 60 threshold — rejected"
                        )
                        continue
                    # Validate (fake pattern filter + trap detection)
                    valid_pattern, invalid_reason = _validate_pattern(p, highs, lows, closes, volumes)
                    if valid_pattern:
                        p['weight'] = PATTERN_WEIGHTS.get(p['name'], 10)
                        detected.append(p)
                    else:
                        logger.debug(f"   [PatternDetector] Invalidated: {invalid_reason}")
            except Exception as e:
                logger.debug(f"   [PatternDetector] Detector error: {e}")

        result['all_patterns'] = detected

        # Separate forming from confirmed/breaking
        forming = [p for p in detected if p['stage'] == 'forming']
        ready = [p for p in detected if p['stage'] in ('confirmed', 'breaking')]

        result['forming_patterns'] = [p['name'] for p in forming]

        # Best ready pattern = highest confidence × weight
        best = None
        if ready:
            ready.sort(key=lambda p: p['confidence'] * p['weight'], reverse=True)
            best = ready[0]

        # Best forming pattern (for watchlist / defer messages)
        best_forming = None
        if forming:
            forming.sort(key=lambda p: p['confidence'] * p['weight'], reverse=True)
            best_forming = forming[0]

        # ── Entry Decision Logic ──
        if best and best['confidence'] > 75 and best['volume_confirmed']:
            # Tier 1: Confirmed pattern + volume → BUY
            result['best_pattern'] = best['name']
            result['pattern_stage'] = best['stage']
            result['pattern_confidence'] = best['confidence']
            result['pattern_weight'] = best['weight']
            result['volume_confirmed'] = best['volume_confirmed']
            result['entry_decision'] = 'BUY'

        elif best and best['confidence'] > 60:
            # Tier 1b: Confirmed pattern, confidence 60-75
            # Task #33: volume_confirmed is now required for BUY; no volume → WATCH
            result['best_pattern'] = best['name']
            result['pattern_stage'] = best['stage']
            result['pattern_confidence'] = best['confidence']
            result['pattern_weight'] = best['weight']
            result['volume_confirmed'] = best['volume_confirmed']
            if best.get('volume_confirmed', False):
                result['entry_decision'] = 'BUY'
            else:
                # Structurally valid pattern but volume not confirmed — recheck eligible, not a buy
                result['entry_decision'] = 'WATCH'

        elif (pressure_score >= 70
              and best_forming
              and best_forming['confidence'] >= 60):
            # Tier 2: EARLY_BUY — requires a real forming pattern (conf >= 60)
            # Pressure alone is NOT enough to trigger EARLY_BUY
            result['entry_decision'] = 'EARLY_BUY'
            result['best_pattern'] = best_forming['name']
            result['pattern_stage'] = 'forming'
            result['pattern_confidence'] = best_forming['confidence']
            result['pattern_weight'] = best_forming['weight']

        elif best_forming and (best_forming['confidence'] + pressure_score) > 60:
            # Tier 3: Forming pattern + decent pressure → DEDE watchlist
            result['entry_decision'] = 'WATCH'
            result['best_pattern'] = best_forming['name']
            result['pattern_stage'] = 'forming'
            result['pattern_confidence'] = best_forming['confidence']
            result['pattern_weight'] = best_forming['weight']

        else:
            # Tier 4: No pattern → DEFER
            result['entry_decision'] = 'DEFER'

        # ── Pattern quality tier (A+ / A / B based on confidence) ──
        _conf = result['pattern_confidence']
        if _conf >= 80:
            result['quality_tier'] = 'A+'
        elif _conf >= 70:
            result['quality_tier'] = 'A'
        elif _conf >= 60:
            result['quality_tier'] = 'B'
        else:
            result['quality_tier'] = 'NONE'

        # ── Build actionable defer reason ──
        result['defer_reason'] = _build_defer_message(result, pressure_breakdown, forming)

        token_name = token_data.get('name', token_data.get('symbol', 'Unknown'))
        logger.info(
            f"   🔍 [PatternDetector] {token_name}: decision={result['entry_decision']}, "
            f"best={result['best_pattern']}, stage={result['pattern_stage']}, "
            f"conf={result['pattern_confidence']}, quality={result['quality_tier']}, "
            f"pressure={pressure_score}"
        )

    except Exception as e:
        logger.error(f"[PatternDetector] Fatal error: {e}", exc_info=True)
        result['defer_reason'] = "Pattern analysis error — deferring as precaution"
        result['entry_decision'] = 'DEFER'

    return result


def _build_defer_message(result: Dict, pressure_breakdown: Dict, forming: List[Dict]) -> str:
    """Build an actionable, human-readable DEFER message."""
    decision = result['entry_decision']

    if decision == 'BUY':
        name = result['best_pattern'].replace('_', ' ').title()
        stage = result['pattern_stage']
        conf = result['pattern_confidence']
        vol_txt = "volume confirmed" if result['volume_confirmed'] else "volume watching"
        return f"{name} {stage} — {conf}% confidence, {vol_txt}"

    if decision == 'EARLY_BUY':
        score = result['pressure_score']
        hl = pressure_breakdown.get('higher_lows', 0)
        comp = pressure_breakdown.get('compression', 0)
        vol = pressure_breakdown.get('volume_trend', 0)
        parts = []
        if hl > 0:
            parts.append("higher lows building")
        if comp > 0:
            parts.append("compression detected")
        if vol > 0:
            parts.append("volume increasing")
        desc = ", ".join(parts) if parts else "pressure building"
        watching = ""
        if result.get('best_pattern'):
            watching = f" — watching for {result['best_pattern'].replace('_', ' ')}"
        return f"Pre-pattern pressure ({score}/100): {desc}{watching}"

    if decision == 'WATCH':
        name = result.get('best_pattern', '').replace('_', ' ').title()
        conf = result.get('pattern_confidence', 0)
        return f"Forming {name} — {conf}% confidence, needs breakout + volume to confirm"

    # DEFER — build based on what's closest to forming
    if forming:
        forming_names = [p['name'].replace('_', ' ') for p in sorted(forming, key=lambda x: -x['confidence'])[:2]]
        return f"No confirmed pattern — watching for {' or '.join(forming_names)}"

    # Nothing forming
    score = result['pressure_score']
    hl = pressure_breakdown.get('higher_lows', 0)
    comp = pressure_breakdown.get('compression', 0)
    hints = []
    if hl == 0:
        hints.append("needs higher lows to form")
    if comp == 0:
        hints.append("no compression yet")
    hint_txt = " — " + ", ".join(hints) if hints else ""
    return f"No bullish pattern detected (pressure {score}/100){hint_txt}. Watching for ascending triangle, bull flag, or flat base"
