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
PATTERN_WEIGHTS = {
    'ascending_triangle':       5,
    'bull_flag':                5,
    'staircase':                4,
    'flat_base':                4,
    'falling_wedge':            4,
    'liquidity_sweep_reversal': 4,
    'double_bottom':            3,
    'symmetrical_triangle':     3,
}

# Minimum candles needed for reliable detection
MIN_CANDLES = 8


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
    """Score 0–1 based on how quickly pattern formed (faster = better on Pump.fun)."""
    if n_candles_forming <= 5:
        return 1.0
    elif n_candles_forming <= 15:
        return 0.8
    elif n_candles_forming <= 30:
        return 0.5
    else:
        return 0.2


# ─────────────────────────────────────────────────────────────────────────────
# Individual pattern detectors
# ─────────────────────────────────────────────────────────────────────────────

def _detect_ascending_triangle(highs, lows, closes, volumes,
                                existing_chart_data: Dict = None) -> Optional[Dict]:
    """
    Flat resistance ceiling + higher lows building up.
    Buyers getting more aggressive → breakout usually explosive.
    """
    # First try to use existing chart_analyzer result
    if existing_chart_data:
        acc_zone = existing_chart_data.get('accumulation_zone', {}) or {}
        diag = existing_chart_data.get('diagonal_analysis', {}) or {}
        asc_sup = diag.get('ascending_support') or {}
        trend = acc_zone.get('trend_within_range', '')

        if trend in ('ascending_triangle', 'accumulation') or (asc_sup and acc_zone.get('is_accumulating')):
            confidence = int((acc_zone.get('confidence', 0.5) or 0.5) * 100)
            # Check for breakout: price vs top of range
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
                    'stage': stage, 'volume_confirmed': vol_up}

    # Fallback: manual detection
    if len(highs) < MIN_CANDLES:
        return None
    swing_highs, swing_lows = _swing_points(highs, lows)
    if len(swing_highs) < 2 or len(swing_lows) < 2:
        return None

    # Check flat resistance (top within 5%)
    top_vals = [v for _, v in swing_highs[-3:]]
    top_range = (max(top_vals) - min(top_vals)) / max(top_vals) if top_vals and max(top_vals) > 0 else 1
    if top_range > 0.05:
        return None  # Resistance not flat enough

    # Check higher lows
    low_vals = [v for _, v in swing_lows[-3:]]
    if len(low_vals) < 2 or low_vals[-1] <= low_vals[-2]:
        return None

    stage = 'confirmed' if len(swing_lows) >= 3 else 'forming'
    vol_up = _volume_trend(volumes) > 0
    confidence = 65 + (10 if vol_up else 0) + (10 if len(swing_lows) >= 3 else 0)
    return {'name': 'ascending_triangle', 'confidence': min(90, confidence),
            'stage': stage, 'volume_confirmed': vol_up}


def _detect_bull_flag(highs, lows, closes, volumes,
                      existing_chart_data: Dict = None) -> Optional[Dict]:
    """
    Strong flagpole pump + tight channel consolidation = pause before continuation.
    """
    # Use existing chart_analyzer continuation pattern if available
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
                    'stage': stage, 'volume_confirmed': vol_up}

    # Fallback manual detection
    if len(closes) < 15:
        return None

    # Find flagpole: big move in first third
    third = max(3, len(closes) // 3)
    flagpole_low = min(closes[:third])
    flagpole_high = max(closes[:third])
    if flagpole_low <= 0:
        return None
    flagpole_pct = (flagpole_high - flagpole_low) / flagpole_low * 100
    if flagpole_pct < 20:
        return None  # Weak flagpole

    # Consolidation: last 2/3 candles should be tighter range
    consol = closes[third:]
    if not consol:
        return None
    consol_range = (max(consol) - min(consol)) / max(consol) * 100
    if consol_range > flagpole_pct * 0.6:
        return None  # Not tight enough to be a flag

    # Flag: consolidation slanting slightly down or sideways
    flag_slope = (consol[-1] - consol[0]) / (consol[0] or 1) * 100
    if flag_slope > 10:
        return None  # Consolidation going up too much — not a flag

    stage = 'breaking' if closes[-1] > max(consol[:-1]) * 1.01 else 'forming'
    vol_up = _volume_trend(volumes) > 0
    confidence = 70 + (10 if vol_up else 0) + (5 if stage == 'breaking' else 0)
    return {'name': 'bull_flag', 'confidence': min(90, confidence),
            'stage': stage, 'volume_confirmed': vol_up}


def _detect_staircase(highs, lows, closes, volumes) -> Optional[Dict]:
    """
    Consistent sequence of higher highs AND higher lows — healthy uptrend structure.
    Not just higher lows; requires both HH and HL confirmed.
    """
    if len(closes) < MIN_CANDLES:
        return None
    swing_highs, swing_lows = _swing_points(highs, lows)
    if len(swing_highs) < 2 or len(swing_lows) < 2:
        return None

    # Check last 3 swing highs and lows are all rising
    hh_vals = [v for _, v in swing_highs[-3:]]
    hl_vals = [v for _, v in swing_lows[-3:]]
    hh_ok = all(hh_vals[i] < hh_vals[i + 1] for i in range(len(hh_vals) - 1))
    hl_ok = all(hl_vals[i] < hl_vals[i + 1] for i in range(len(hl_vals) - 1))

    if not (hh_ok and hl_ok):
        return None

    vol_up = _volume_trend(volumes) > 0
    n_steps = min(len(hh_vals), len(hl_vals))
    confidence = 60 + (n_steps * 8) + (10 if vol_up else 0)
    stage = 'confirmed' if n_steps >= 3 else 'forming'
    return {'name': 'staircase', 'confidence': min(90, confidence),
            'stage': stage, 'volume_confirmed': vol_up}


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
    return {'name': 'flat_base', 'confidence': min(90, confidence),
            'stage': stage, 'volume_confirmed': True}  # Vol confirmation different here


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

    h_vals = [v for _, v in swing_highs[-3:]]
    l_vals = [v for _, v in swing_lows[-3:]]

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
    return {'name': 'falling_wedge', 'confidence': min(90, confidence),
            'stage': stage, 'volume_confirmed': vol_up}


def _detect_double_bottom(highs, lows, closes, volumes) -> Optional[Dict]:
    """
    Price hits same support level twice, second bounce stronger.
    Strong support confirmed.
    """
    if len(closes) < 12:
        return None
    swing_highs, swing_lows = _swing_points(highs, lows, lookback=2)
    if len(swing_lows) < 2:
        return None

    # Find two lows within 5% of each other
    recent_lows = swing_lows[-4:]  # Check last 4 swing lows for a double bottom
    found = False
    bottom1_val, bottom2_val = 0.0, 0.0
    for i in range(len(recent_lows) - 1):
        idx1, v1 = recent_lows[i]
        idx2, v2 = recent_lows[i + 1]
        if v1 <= 0 or v2 <= 0:
            continue
        # Two lows within 5% of each other
        if abs(v1 - v2) / v1 <= 0.05 and idx2 - idx1 >= 3:
            # There must be a swing high between them (the "valley")
            mid_highs = [v for idx, v in swing_highs if idx1 < idx < idx2]
            if mid_highs and max(mid_highs) > v1 * 1.03:
                found = True
                bottom1_val, bottom2_val = v1, v2
                break

    if not found:
        return None

    # Second bottom should ideally be slightly higher (stronger support)
    second_stronger = bottom2_val >= bottom1_val * 0.98  # within 2% or higher
    # Current price should be bouncing from the second bottom
    current = closes[-1]
    bounce_pct = (current - bottom2_val) / bottom2_val * 100 if bottom2_val > 0 else 0
    if bounce_pct < 2:
        return None  # No bounce yet

    vol_up = _volume_trend(volumes) > 0
    stage = 'breaking' if bounce_pct > 10 else ('confirmed' if second_stronger else 'forming')
    confidence = 60 + (10 if second_stronger else 0) + (10 if vol_up else 0) + min(10, int(bounce_pct))
    return {'name': 'double_bottom', 'confidence': min(90, confidence),
            'stage': stage, 'volume_confirmed': vol_up}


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

    h_vals = [v for _, v in swing_highs[-3:]]
    l_vals = [v for _, v in swing_lows[-3:]]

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
    return {'name': 'symmetrical_triangle', 'confidence': min(85, confidence),
            'stage': stage, 'volume_confirmed': vol_up}


def _detect_liquidity_sweep_reversal(highs, lows, closes, volumes) -> Optional[Dict]:
    """
    Wick below support + immediate recovery + volume spike = smart money buying the dip.
    This is where bots typically fail — it looks like a breakdown but it's a reversal.
    """
    if len(closes) < 5:
        return None

    # Look at recent candles for a wick-sweep pattern
    for i in range(max(1, len(closes) - 5), len(closes)):
        c = closes[i]
        o = lows[i - 1] if i > 0 else c   # prior candle low as rough support
        l_now = lows[i]
        h_now = highs[i]

        if c <= 0 or o <= 0:
            continue

        # Wick below prior low then recovered: low is significantly below open AND close is near high
        candle_range = h_now - l_now
        if candle_range <= 0:
            continue

        # Lower wick must be at least 40% of total candle range
        lower_wick = min(closes[i], (opens := c)) - l_now  # rough
        # More precisely: wick = min(open, close) - low
        candle_open = highs[i - 1] if i > 0 else c  # fallback
        lower_wick_pct = (min(c, candle_open) - l_now) / candle_range
        if lower_wick_pct < 0.40:
            continue

        # Recovery: close significantly above the wick low
        recovery_pct = (c - l_now) / l_now * 100
        if recovery_pct < 3:
            continue

        # Volume spike at this candle
        if i > 0 and volumes[i] > volumes[i - 1] * 1.3:
            vol_up = True
        else:
            vol_up = _volume_trend(volumes) > 0

        # Check close is in top 50% of candle (bullish reversal body)
        if c < (l_now + candle_range * 0.5):
            continue

        stage = 'confirmed' if recovery_pct > 8 else 'forming'
        confidence = 65 + (15 if recovery_pct > 10 else 5) + (10 if vol_up else 0)
        return {'name': 'liquidity_sweep_reversal', 'confidence': min(90, confidence),
                'stage': stage, 'volume_confirmed': vol_up}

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
          'pattern_weight': int,             # 1-5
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
        detectors = [
            lambda: _detect_ascending_triangle(highs, lows, closes, volumes, chart_data),
            lambda: _detect_bull_flag(highs, lows, closes, volumes, chart_data),
            lambda: _detect_staircase(highs, lows, closes, volumes),
            lambda: _detect_flat_base(highs, lows, closes, volumes),
            lambda: _detect_falling_wedge(highs, lows, closes, volumes),
            lambda: _detect_liquidity_sweep_reversal(highs, lows, closes, volumes),
            lambda: _detect_double_bottom(highs, lows, closes, volumes),
            lambda: _detect_symmetrical_triangle(highs, lows, closes, volumes),
        ]

        detected = []
        for detector in detectors:
            try:
                p = detector()
                if p:
                    # Apply time compression factor
                    tcf = _time_compression_factor(len(candle_data))
                    p['confidence'] = int(p['confidence'] * tcf)
                    # Validate (fake pattern filter + trap detection)
                    valid_pattern, invalid_reason = _validate_pattern(p, highs, lows, closes, volumes)
                    if valid_pattern:
                        p['weight'] = PATTERN_WEIGHTS.get(p['name'], 3)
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
            # Tier 1b: Confirmed pattern but volume not confirmed or confidence 60-75 → BUY with note
            result['best_pattern'] = best['name']
            result['pattern_stage'] = best['stage']
            result['pattern_confidence'] = best['confidence']
            result['pattern_weight'] = best['weight']
            result['volume_confirmed'] = best['volume_confirmed']
            result['entry_decision'] = 'BUY'

        elif pressure_score >= 70:
            # Tier 2: High pressure score without confirmed pattern → EARLY BUY
            result['entry_decision'] = 'EARLY_BUY'
            if best_forming:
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

        # ── Build actionable defer reason ──
        result['defer_reason'] = _build_defer_message(result, pressure_breakdown, forming)

        token_name = token_data.get('name', token_data.get('symbol', 'Unknown'))
        logger.info(
            f"   🔍 [PatternDetector] {token_name}: decision={result['entry_decision']}, "
            f"best={result['best_pattern']}, stage={result['pattern_stage']}, "
            f"conf={result['pattern_confidence']}, pressure={pressure_score}"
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
