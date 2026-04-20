"""
Continuation Entry Detector

Implements the continuation_entry logic per continuation_entry_spec.md.
Self-contained module: takes candles + S/R data, returns detection result dict.

Patterns detected:
    A) Breakout Retest         - recent breakout, holding above broken level
    B) HH/HL Pullback          - confirmed uptrend, shallow pullback, vol contracting
    C) Consolidation / Flag    - tight consolidation after impulse, vol returning

Single public entry point:
    evaluate_continuation(candles_5m, candles_15m, candles_1h, sr_data, current_price) -> dict

Result dict keys:
    continuation_entry_valid   : bool
    continuation_pattern       : 'A' | 'B' | 'C' | None  (highest-priority match)
    continuation_strength      : 'STRONG' | 'MEDIUM' | 'WEAK' | None
    continuation_block_reason  : str | None  (INV.X or RISK.Y code if blocked)
    continuation_patterns_matched : list[str]  (all patterns that matched)
    uptrend_confirmed          : bool
    uptrend_source             : str | None
    volume_state               : 'expanding' | 'steady' | 'declining' | 'collapse' | None
    volume_ratio               : float | None
    extension_pct              : float | None
    rr_ratio                   : float | None
    pullback_depth_pct         : float | None  (Pattern B)
    range_position_pct         : float | None  (Pattern C)
    candles_since_breakout     : int | None    (Pattern A)
"""

import logging

logger = logging.getLogger(__name__)


# =============================================================================
# CONSTANTS (per continuation_entry_spec.md §2-§12)
# =============================================================================

# Pattern A — Breakout Retest
A_MAX_CANDLES_SINCE_BREAKOUT = 3
A_MAX_PCT_ABOVE_BROKEN_LEVEL = 5.0
A_MIN_PRE_BREAKOUT_RANGE_CANDLES = 4
A_CURRENT_GREEN_THRESHOLD = 0.99  # close >= open * 0.99

# Pattern B — HH/HL Pullback
B_MIN_HH = 2
B_HH_DELTA_PCT = 2.0
B_MIN_HL = 2
B_HL_DELTA_PCT = 1.0
B_PULLBACK_DEPTH_MIN_PCT = 5.0
B_PULLBACK_DEPTH_MAX_PCT = 15.0
B_MAX_PULLBACK_CANDLES = 8
B_PULLBACK_VOL_MULTIPLIER = 0.85

# Pattern C — Consolidation / Flag
C_IMPULSE_LOOKBACK = 20
C_IMPULSE_MIN_PCT = 25.0
C_IMPULSE_MAX_CANDLES = 8
C_CONSOL_MIN_CANDLES = 5
C_CONSOL_MAX_CANDLES = 12
C_RANGE_MAX_WIDTH_PCT = 15.0
C_UPPER_THIRD_THRESHOLD = 0.66
C_VOL_RETURN_MULTIPLIER = 1.20

# Uptrend
UPTREND_SWING_LOOKBACK = 25
UPTREND_EMA_PERIOD = 10
UPTREND_FRESH_FALLBACK_MIN_CHANGE = 10.0

# Volume states (§4.1, §12.3)
VOL_EXPANDING_MULT = 1.20
VOL_STEADY_LOW_MULT = 0.80
VOL_COLLAPSE_HARD_BLOCK = 0.50   # INV.7 hard block
VOL_COLLAPSE_SOFT_LIMIT = 0.65   # 0.50-0.65 force WEAK
VOL_FLOOR_USD_PER_5M = 5000.0    # §4.3

# Risk controls (§6, §12.4)
EXT_FULL_PASS_PCT = 25.0
EXT_FORCE_WEAK_PCT = 30.0
EXT_HARD_BLOCK_PCT = 30.0  # > 30 blocks
PARABOLIC_LOOKBACK = 3
PARABOLIC_HARD_BLOCK_PCT = 20.0  # §12.4 stricter
PARABOLIC_FORCE_WEAK_PCT = 12.0
RESISTANCE_TOO_CLOSE_PCT = 3.0
RR_FLOOR_STRONG = 1.3
RR_FLOOR_MEDIUM = 1.5
RR_FLOOR_WEAK = 1.8
STRUCTURE_SCORE_FLOOR = 50

# WEAK tier elevated thresholds (§12.6 stricter)
WEAK_MIN_QUALITY = 72
WEAK_MIN_TIMING = 67


# =============================================================================
# CANDLE HELPERS
# =============================================================================

def _norm(candle):
    """Normalize a candle dict to consistent keys. Returns None on failure."""
    if not candle:
        return None
    try:
        return {
            'o': float(candle.get('open', candle.get('o', 0)) or 0),
            'h': float(candle.get('high', candle.get('h', 0)) or 0),
            'l': float(candle.get('low', candle.get('l', 0)) or 0),
            'c': float(candle.get('close', candle.get('c', 0)) or 0),
            'v': float(candle.get('volume', candle.get('v', 0)) or 0),
        }
    except (TypeError, ValueError):
        return None


def _normalize_candles(candles):
    if not candles:
        return []
    out = []
    for c in candles:
        n = _norm(c)
        if n and n['c'] > 0:
            out.append(n)
    return out


# =============================================================================
# SWING POINT DETECTION
# =============================================================================

def _find_swings(candles, window=2):
    """
    Identify swing highs and lows using a simple fractal:
    a candle's high (low) is a swing if it's strictly greater (lower) than
    the `window` candles on each side.

    Returns: (swing_highs, swing_lows) — each is list of (index, price) tuples.
    """
    highs, lows = [], []
    n = len(candles)
    for i in range(window, n - window):
        h = candles[i]['h']
        l = candles[i]['l']
        is_sh = all(h > candles[j]['h'] for j in range(i - window, i + window + 1) if j != i)
        is_sl = all(l < candles[j]['l'] for j in range(i - window, i + window + 1) if j != i)
        if is_sh:
            highs.append((i, h))
        if is_sl:
            lows.append((i, l))
    return highs, lows


def _count_hh_hl(swing_highs, swing_lows, hh_delta_pct=2.0, hl_delta_pct=1.0):
    """Count strictly higher highs and higher lows in chronological order."""
    hh_count = 0
    for i in range(1, len(swing_highs)):
        if swing_highs[i][1] >= swing_highs[i - 1][1] * (1.0 + hh_delta_pct / 100.0):
            hh_count += 1
    hl_count = 0
    for i in range(1, len(swing_lows)):
        if swing_lows[i][1] >= swing_lows[i - 1][1] * (1.0 + hl_delta_pct / 100.0):
            hl_count += 1
    return hh_count, hl_count


def _has_recent_lower_high(swing_highs, last_n_candles=5, total_candles=0):
    """Return True if a lower high formed within the last N candles (§3.2 / INV.1)."""
    if len(swing_highs) < 2:
        return False
    threshold_idx = total_candles - last_n_candles
    for i in range(len(swing_highs) - 1, 0, -1):
        idx, price = swing_highs[i]
        if idx < threshold_idx:
            break
        if price < swing_highs[i - 1][1]:
            return True
    return False


def _has_recent_lower_low(swing_lows, last_n_candles=15, total_candles=0):
    """Return True if a lower low formed within the last N candles (§3.2 / INV.2)."""
    if len(swing_lows) < 2:
        return False
    threshold_idx = total_candles - last_n_candles
    for i in range(len(swing_lows) - 1, 0, -1):
        idx, price = swing_lows[i]
        if idx < threshold_idx:
            break
        if price < swing_lows[i - 1][1]:
            return True
    return False


# =============================================================================
# TREND / VOLUME / EMA HELPERS
# =============================================================================

def _ema(values, period):
    if not values or len(values) < period:
        return None
    k = 2.0 / (period + 1.0)
    ema = sum(values[:period]) / period
    for v in values[period:]:
        ema = v * k + ema * (1 - k)
    return ema


def _three_consecutive_red_descending(candles, n=3):
    """§3.2 disqualifier: 3+ consecutive red candles with descending lows."""
    if len(candles) < n:
        return False
    last = candles[-n:]
    all_red = all(c['c'] < c['o'] for c in last)
    descending_lows = all(last[i]['l'] < last[i - 1]['l'] for i in range(1, n))
    return all_red and descending_lows


def _classify_volume_state(candles_5m):
    """
    Returns (state, ratio) per §4.1 / §12.3.
    state: 'collapse' | 'declining' | 'steady' | 'expanding' | None
    """
    if len(candles_5m) < 10:
        return None, None
    recent_3 = candles_5m[-3:]
    prior_7 = candles_5m[-10:-3]
    vol_recent = sum(c['v'] for c in recent_3) / 3.0
    vol_prior = sum(c['v'] for c in prior_7) / 7.0
    if vol_prior <= 0:
        return None, None
    ratio = vol_recent / vol_prior
    if ratio < VOL_COLLAPSE_HARD_BLOCK:
        return 'collapse', ratio
    if ratio < VOL_STEADY_LOW_MULT:
        return 'declining', ratio
    if ratio < VOL_EXPANDING_MULT:
        return 'steady', ratio
    return 'expanding', ratio


def _confirm_uptrend(candles_5m, swing_highs, swing_lows):
    """
    §3.1: Uptrend requires (Structural HH/HL) AND (MA alignment).
    Returns: (confirmed: bool, source: str or None)
    """
    if not candles_5m:
        return False, None

    # Structural condition (HH+HL OR last 3 swings monotonic ascending lows)
    hh_count, hl_count = _count_hh_hl(swing_highs, swing_lows, B_HH_DELTA_PCT, B_HL_DELTA_PCT)
    structural_ok = False
    if hh_count >= 2 and hl_count >= 2:
        structural_ok = True
    elif len(swing_lows) >= 3:
        last3 = [p for _, p in swing_lows[-3:]]
        if last3[0] < last3[1] < last3[2]:
            structural_ok = True

    # MA condition: current > 10-EMA on 5m closes
    closes = [c['c'] for c in candles_5m]
    ema = _ema(closes, UPTREND_EMA_PERIOD)
    ma_ok = ema is not None and closes[-1] > ema

    if structural_ok and ma_ok:
        return True, 'HH_HL+EMA'

    # §3.3 Fresh-trend fallback (insufficient swing history)
    if len(swing_highs) < 2 or len(swing_lows) < 2:
        if len(closes) >= 5:
            net_change = (closes[-1] - closes[-5]) / closes[-5] * 100.0
            if net_change >= UPTREND_FRESH_FALLBACK_MIN_CHANGE and ma_ok:
                return True, 'FRESH_FALLBACK'

    return False, None


# =============================================================================
# PATTERN DETECTORS
# =============================================================================

def _detect_pattern_a(candles_5m, sr_data):
    """
    Pattern A — Breakout Retest.
    Requires recent breakout (1-3 candles ago) + price holding above broken level
    + no close below + acceptable current candle.

    sr_data may carry: 'last_breakout_level', 'last_breakout_candle_index',
                       'last_breakout_volume', 'pre_breakout_range_candles'.
    Falls back to inferring from local 20-candle window if absent.
    """
    if len(candles_5m) < 6:
        return False, {}

    broken_level = sr_data.get('last_breakout_level') if sr_data else None
    bo_idx = sr_data.get('last_breakout_candle_index') if sr_data else None
    bo_vol = sr_data.get('last_breakout_volume') if sr_data else None
    pre_range = sr_data.get('pre_breakout_range_candles') if sr_data else None

    # Fallback inference: scan last 6 candles for a breakout-shaped candle
    if broken_level is None or bo_idx is None:
        lookback = candles_5m[-6:]
        for offset in range(len(lookback) - 1):  # exclude current candle
            cand = lookback[offset]
            prior_window = candles_5m[max(0, len(candles_5m) - 6 + offset - 8):
                                       len(candles_5m) - 6 + offset]
            if len(prior_window) < A_MIN_PRE_BREAKOUT_RANGE_CANDLES:
                continue
            prior_high = max(p['h'] for p in prior_window)
            prior_vol_avg = sum(p['v'] for p in prior_window) / len(prior_window)
            if cand['c'] > prior_high * 1.005 and cand['v'] > prior_vol_avg * 1.3:
                broken_level = prior_high
                bo_idx = len(candles_5m) - 6 + offset
                bo_vol = cand['v']
                pre_range = len(prior_window)
                break

    if broken_level is None or bo_idx is None:
        return False, {}

    candles_since_breakout = (len(candles_5m) - 1) - bo_idx
    if candles_since_breakout < 1 or candles_since_breakout > A_MAX_CANDLES_SINCE_BREAKOUT:
        return False, {'candles_since_breakout': candles_since_breakout, 'reason': 'A_STALE_OR_TOO_FRESH'}

    if pre_range is not None and pre_range < A_MIN_PRE_BREAKOUT_RANGE_CANDLES:
        return False, {'reason': 'A_PRE_BREAKOUT_RANGE_TOO_SHORT'}

    current = candles_5m[-1]
    pct_above = (current['c'] - broken_level) / broken_level * 100.0
    if pct_above < 0 or pct_above > A_MAX_PCT_ABOVE_BROKEN_LEVEL:
        return False, {'pct_above_broken_level': pct_above, 'reason': 'A_TOO_FAR_OR_BELOW'}

    # Any close below broken level since breakout invalidates (§2.1 A.3 / INV.8)
    for c in candles_5m[bo_idx + 1:]:
        if c['c'] < broken_level:
            return False, {'reason': 'A_CLOSED_BELOW_LEVEL'}

    # Current candle green/neutral (§2.1 A.4)
    if current['c'] < current['o'] * A_CURRENT_GREEN_THRESHOLD:
        return False, {'reason': 'A_CURRENT_CANDLE_RED'}

    # §7.1 fake-breakout: breakout volume below 10-candle average
    if bo_vol is not None and bo_idx >= 10:
        prior10_avg = sum(p['v'] for p in candles_5m[bo_idx - 10:bo_idx]) / 10.0
        if prior10_avg > 0 and bo_vol < prior10_avg:
            return False, {'reason': 'A_LOW_VOLUME_BREAKOUT'}

    # §7.8 wick-dominated current candle
    rng = current['h'] - current['l']
    if rng > 0 and abs(current['c'] - current['o']) / rng < 0.30:
        return False, {'reason': 'A_WICK_DOMINATED_CURRENT'}

    return True, {
        'candles_since_breakout': candles_since_breakout,
        'pct_above_broken_level': pct_above,
        'broken_level': broken_level,
    }


def _detect_pattern_b(candles_5m, swing_highs, swing_lows):
    """
    Pattern B — HH/HL Pullback.
    Requires confirmed HH/HL structure, currently in shallow pullback from
    most recent peak, with volume contracting on the pullback.
    """
    if len(candles_5m) < 12:
        return False, {}

    hh_count, hl_count = _count_hh_hl(swing_highs, swing_lows, B_HH_DELTA_PCT, B_HL_DELTA_PCT)
    if hh_count < B_MIN_HH or hl_count < B_MIN_HL:
        return False, {'reason': 'B_INSUFFICIENT_HH_HL'}

    if not swing_highs or not swing_lows:
        return False, {}

    last_sh_idx, last_sh_price = swing_highs[-1]
    last_sl_idx, last_sl_price = swing_lows[-1]
    if last_sh_idx <= last_sl_idx:
        return False, {'reason': 'B_LAST_SWING_NOT_HIGH'}

    current_price = candles_5m[-1]['c']
    pullback_depth = (last_sh_price - current_price) / last_sh_price * 100.0
    if pullback_depth < B_PULLBACK_DEPTH_MIN_PCT or pullback_depth > B_PULLBACK_DEPTH_MAX_PCT:
        return False, {'pullback_depth_pct': pullback_depth, 'reason': 'B_PULLBACK_OUT_OF_RANGE'}

    pullback_candles = (len(candles_5m) - 1) - last_sh_idx
    if pullback_candles > B_MAX_PULLBACK_CANDLES:
        return False, {'pullback_candles': pullback_candles, 'reason': 'B_PULLBACK_STALE'}
    if pullback_candles < 1:
        return False, {'reason': 'B_NO_PULLBACK_YET'}

    # Volume: pullback avg < impulse avg * 0.85
    impulse = candles_5m[last_sl_idx:last_sh_idx + 1]
    pullback = candles_5m[last_sh_idx + 1:]
    if not impulse or not pullback:
        return False, {'reason': 'B_INSUFFICIENT_CANDLES'}
    impulse_vol = sum(c['v'] for c in impulse) / len(impulse)
    pullback_vol = sum(c['v'] for c in pullback) / len(pullback)
    if impulse_vol <= 0:
        return False, {'reason': 'B_NO_IMPULSE_VOL'}
    if pullback_vol >= impulse_vol * B_PULLBACK_VOL_MULTIPLIER:
        return False, {'reason': 'B_PULLBACK_VOL_TOO_HIGH'}

    return True, {
        'pullback_depth_pct': pullback_depth,
        'pullback_candles': pullback_candles,
        'hh_count': hh_count,
        'hl_count': hl_count,
        'impulse_vol_avg': impulse_vol,
        'pullback_vol_avg': pullback_vol,
        'pattern_low': last_sl_price,
    }


def _detect_pattern_c(candles_5m):
    """
    Pattern C — Consolidation / Flag.
    Requires: recent impulse (≥25% in ≤8 candles), tight consolidation (5-12
    candles, ≤15% wide), price in upper third, volume returning on last 2 candles.
    """
    if len(candles_5m) < (C_IMPULSE_MAX_CANDLES + C_CONSOL_MIN_CANDLES + 1):
        return False, {}

    n = len(candles_5m)
    # Find impulse: scan windows of 1..C_IMPULSE_MAX_CANDLES ending before consolidation
    for consol_len in range(C_CONSOL_MAX_CANDLES, C_CONSOL_MIN_CANDLES - 1, -1):
        consol_start = n - consol_len
        if consol_start < C_IMPULSE_MAX_CANDLES:
            continue
        consol = candles_5m[consol_start:]
        consol_high = max(c['h'] for c in consol)
        consol_low = min(c['l'] for c in consol)
        if consol_low <= 0:
            continue
        range_width_pct = (consol_high - consol_low) / consol_low * 100.0
        if range_width_pct > C_RANGE_MAX_WIDTH_PCT:
            continue

        # Check for impulse before consolidation
        for impulse_len in range(2, C_IMPULSE_MAX_CANDLES + 1):
            impulse_start = consol_start - impulse_len
            if impulse_start < 0:
                continue
            impulse_candles = candles_5m[impulse_start:consol_start]
            impulse_low = min(c['l'] for c in impulse_candles)
            impulse_high = max(c['h'] for c in impulse_candles)
            if impulse_low <= 0:
                continue
            impulse_pct = (impulse_high - impulse_low) / impulse_low * 100.0
            if impulse_pct < C_IMPULSE_MIN_PCT:
                continue

            # C.4: current price in upper third of range
            current = candles_5m[-1]['c']
            if consol_high <= consol_low:
                continue
            position = (current - consol_low) / (consol_high - consol_low)
            if position < C_UPPER_THIRD_THRESHOLD:
                continue

            # C.5: volume declining during consolidation, expanding last 2
            consol_vol_avg = sum(c['v'] for c in consol[:-2]) / max(1, len(consol) - 2) if len(consol) > 2 else 0
            recent2_vol_avg = sum(c['v'] for c in consol[-2:]) / 2.0
            if consol_vol_avg <= 0 or recent2_vol_avg < consol_vol_avg * C_VOL_RETURN_MULTIPLIER:
                continue

            # C.6: range high not yet decisively broken
            if current > consol_high:
                continue

            return True, {
                'range_position_pct': position * 100.0,
                'range_width_pct': range_width_pct,
                'consol_candles': consol_len,
                'impulse_pct': impulse_pct,
                'pattern_low': consol_low,
                'pattern_high': consol_high,
            }

    return False, {}


# =============================================================================
# RISK CONTROLS / TIER CLASSIFICATION
# =============================================================================

def _check_disqualifiers(candles_5m, candles_15m, candles_1h, swing_highs, swing_lows, vol_state):
    """
    Run hard invalidators §3.2 / §6.6 / INV.1-6 and INV.7 collapse.
    Returns (block: bool, reason: str or None)
    """
    n5 = len(candles_5m)
    if _has_recent_lower_high(swing_highs, last_n_candles=5, total_candles=n5):
        return True, 'INV.1_LOWER_HIGH_5_CANDLES'
    if _has_recent_lower_low(swing_lows, last_n_candles=15, total_candles=n5):
        return True, 'INV.2_LOWER_LOW_15_CANDLES'
    if _three_consecutive_red_descending(candles_5m):
        return True, 'INV.3_THREE_RED_DESCENDING'
    if swing_lows:
        last_hl_price = swing_lows[-1][1]
        if candles_5m[-1]['c'] < last_hl_price:
            return True, 'INV.4_BELOW_LAST_HL'

    # 15m bearish check (§6.6 / INV.5)
    if candles_15m and len(candles_15m) >= 5:
        recent = candles_15m[-5:]
        red_count = sum(1 for c in recent if c['c'] < c['o'])
        descending = all(recent[i]['l'] <= recent[i - 1]['l'] for i in range(1, len(recent)))
        if red_count >= 4 and descending:
            return True, 'INV.5_15M_DOWNTREND'

    # 1h bearish wick (§6.6 / INV.6)
    if candles_1h and len(candles_1h) >= 1:
        c = candles_1h[-1]
        rng = c['h'] - c['l']
        body = abs(c['c'] - c['o'])
        lower_wick = min(c['o'], c['c']) - c['l']
        if c['c'] < c['o'] and rng > 0 and lower_wick > body and body / rng > 0.0:
            return True, 'INV.6_1H_BEARISH_WICK'

    # INV.7 volume collapse hard block
    if vol_state == 'collapse':
        return True, 'INV.7_VOLUME_COLLAPSE'

    return False, None


def _classify_strength(pattern, pattern_data, vol_state, vol_ratio,
                       extension_pct, parabolic_state, vol_soft_collapse):
    """
    §12.2 tier classification + §12.4/§12.5 soft downgrades.
    Returns: 'STRONG' | 'MEDIUM' | 'WEAK'
    """
    # Forced WEAK conditions (soft invalidators)
    forced_weak = False
    if vol_soft_collapse:
        forced_weak = True
    if parabolic_state == 'WEAK':
        forced_weak = True
    if extension_pct is not None and EXT_FULL_PASS_PCT < extension_pct <= EXT_FORCE_WEAK_PCT:
        forced_weak = True

    # Base tier from pattern
    if pattern == 'A':
        base = 'STRONG'
    elif pattern == 'B':
        hh = pattern_data.get('hh_count', 0)
        hl = pattern_data.get('hl_count', 0)
        depth = pattern_data.get('pullback_depth_pct', 99)
        last_candle_strong = pattern_data.get('last_candle_strong', False)
        vol_ok_strong = (vol_state == 'expanding')
        if (hh >= 3 and hl >= 3 and 5 <= depth <= 10
                and last_candle_strong and vol_ok_strong):
            base = 'STRONG'
        elif depth > 12:
            base = 'WEAK'
        else:
            base = 'MEDIUM'
    elif pattern == 'C':
        if vol_state == 'expanding' and vol_ratio is not None and vol_ratio >= 1.4:
            base = 'MEDIUM'
        else:
            base = 'WEAK'
    else:
        base = 'WEAK'

    if forced_weak:
        return 'WEAK'
    return base


def _last_candle_strong(candle):
    """Helper: green candle with body >= 50% of range."""
    if not candle:
        return False
    rng = candle['h'] - candle['l']
    body = candle['c'] - candle['o']
    if rng <= 0:
        return False
    return body > 0 and body / rng >= 0.5


def _classify_parabolic(candles_5m):
    """
    §12.4 stricter parabolic clause:
        > 20% in ≤3 candles → 'BLOCK'
        12-20% → 'WEAK'
        else None
    """
    if len(candles_5m) < PARABOLIC_LOOKBACK + 1:
        return None
    window = candles_5m[-(PARABOLIC_LOOKBACK + 1):]
    start_low = min(c['l'] for c in window[:-1])
    end_high = window[-1]['h']
    if start_low <= 0:
        return None
    move_pct = (end_high - start_low) / start_low * 100.0
    if move_pct > PARABOLIC_HARD_BLOCK_PCT:
        return 'BLOCK'
    if move_pct >= PARABOLIC_FORCE_WEAK_PCT:
        return 'WEAK'
    return None


def _compute_extension_pct(pattern, pattern_data, current_price, swing_lows):
    """§12.4: pattern-specific extension reference."""
    base = None
    if pattern == 'A':
        base = pattern_data.get('broken_level')
    elif pattern == 'B':
        base = pattern_data.get('pattern_low')
        if base is None and swing_lows:
            base = swing_lows[-1][1]
    elif pattern == 'C':
        base = pattern_data.get('pattern_low')
    if base is None or base <= 0:
        return None
    return (current_price - base) / base * 100.0


def _compute_rr_ratio(pattern, pattern_data, current_price, sr_data):
    """§12.5: pattern-specific R/R using pattern stop reference and 1% buffer."""
    res_dist_pct = sr_data.get('resistance_distance_pct') if sr_data else None
    if res_dist_pct is None or res_dist_pct <= 0:
        return None
    stop_ref = None
    if pattern == 'A':
        stop_ref = pattern_data.get('broken_level')
    elif pattern == 'B':
        stop_ref = pattern_data.get('pattern_low')
    elif pattern == 'C':
        stop_ref = pattern_data.get('pattern_low')
    if stop_ref is None or stop_ref <= 0 or current_price <= 0:
        return None
    stop_price = stop_ref * 0.99
    sup_dist_pct = (current_price - stop_price) / current_price * 100.0
    if sup_dist_pct <= 0:
        return None
    return res_dist_pct / sup_dist_pct


def _rr_floor_for_tier(tier):
    if tier == 'STRONG':
        return RR_FLOOR_STRONG
    if tier == 'MEDIUM':
        return RR_FLOOR_MEDIUM
    return RR_FLOOR_WEAK


# =============================================================================
# PUBLIC ENTRY POINT
# =============================================================================

def evaluate_continuation(candles_5m, candles_15m, candles_1h, sr_data, current_price):
    """
    Main entry point. Returns the result dict described in module docstring.
    All exceptions are caught and converted to a False result with diagnostic.
    """
    result = {
        'continuation_entry_valid': False,
        'continuation_pattern': None,
        'continuation_strength': None,
        'continuation_block_reason': None,
        'continuation_patterns_matched': [],
        'uptrend_confirmed': False,
        'uptrend_source': None,
        'volume_state': None,
        'volume_ratio': None,
        'extension_pct': None,
        'rr_ratio': None,
        'pullback_depth_pct': None,
        'range_position_pct': None,
        'candles_since_breakout': None,
    }

    try:
        c5 = _normalize_candles(candles_5m)
        c15 = _normalize_candles(candles_15m)
        c1h = _normalize_candles(candles_1h)
        sr_data = sr_data or {}

        if len(c5) < 12:
            result['continuation_block_reason'] = 'INSUFFICIENT_5M_CANDLES'
            return result

        if current_price is None or current_price <= 0:
            current_price = c5[-1]['c']

        # INV.15: volume floor
        recent_3_vol = sum(c['v'] for c in c5[-3:]) / 3.0
        if recent_3_vol < VOL_FLOOR_USD_PER_5M:
            result['continuation_block_reason'] = 'INV.15_VOLUME_FLOOR'
            return result

        # Volume state (§4.1 / §12.3)
        vol_state, vol_ratio = _classify_volume_state(c5)
        result['volume_state'] = vol_state
        result['volume_ratio'] = vol_ratio

        # Swings + uptrend
        swing_highs, swing_lows = _find_swings(c5, window=2)
        uptrend, src = _confirm_uptrend(c5, swing_highs, swing_lows)
        result['uptrend_confirmed'] = uptrend
        result['uptrend_source'] = src
        if not uptrend:
            result['continuation_block_reason'] = 'NO_UPTREND_CONFIRMED'
            return result

        # Hard disqualifiers
        block, reason = _check_disqualifiers(c5, c15, c1h, swing_highs, swing_lows, vol_state)
        if block:
            result['continuation_block_reason'] = reason
            return result

        # Pattern detection (priority order: A > B > C for stop reference)
        a_match, a_data = _detect_pattern_a(c5, sr_data)
        b_match, b_data = _detect_pattern_b(c5, swing_highs, swing_lows)
        c_match, c_data = _detect_pattern_c(c5)

        matched = []
        if a_match:
            matched.append('A')
        if b_match:
            matched.append('B')
        if c_match:
            matched.append('C')
        result['continuation_patterns_matched'] = matched

        if not matched:
            result['continuation_block_reason'] = 'NO_PATTERN_MATCHED'
            return result

        # Choose pattern by §12.1 priority A > B > C (stop precision)
        if a_match:
            pattern, pdata = 'A', a_data
            result['candles_since_breakout'] = a_data.get('candles_since_breakout')
        elif b_match:
            pattern, pdata = 'B', b_data
            result['pullback_depth_pct'] = b_data.get('pullback_depth_pct')
            pdata['last_candle_strong'] = _last_candle_strong(c5[-1])
        else:
            pattern, pdata = 'C', c_data
            result['range_position_pct'] = c_data.get('range_position_pct')
        result['continuation_pattern'] = pattern

        # Extension cap (§12.4)
        extension_pct = _compute_extension_pct(pattern, pdata, current_price, swing_lows)
        result['extension_pct'] = extension_pct
        if extension_pct is not None and extension_pct > EXT_HARD_BLOCK_PCT:
            result['continuation_block_reason'] = 'RISK.EXTENSION_OVER_30PCT'
            return result

        # Parabolic clause (§12.4 stricter)
        para_state = _classify_parabolic(c5)
        if para_state == 'BLOCK':
            result['continuation_block_reason'] = 'RISK.PARABOLIC_OVER_20_IN_3_CANDLES'
            return result

        # Resistance proximity (§6.2)
        res_dist = sr_data.get('resistance_distance_pct') if sr_data else None
        if res_dist is not None and 0 < res_dist < RESISTANCE_TOO_CLOSE_PCT and pattern != 'A':
            result['continuation_block_reason'] = 'RISK.RESISTANCE_TOO_CLOSE'
            return result

        # Per-pattern volume rule (§4.2)
        if pattern == 'A' and vol_state not in ('expanding', 'steady'):
            result['continuation_block_reason'] = 'PATTERN_A_VOL_NOT_ACCEPTABLE'
            return result

        # 1h MC stagnation (§6.5) — only patterns B and C
        if pattern in ('B', 'C') and c1h and len(c1h) >= 2:
            recent_1h = c1h[-1]
            prior_1h = c1h[-2]
            if prior_1h['c'] > 0:
                pct_1h = (recent_1h['c'] - prior_1h['c']) / prior_1h['c'] * 100.0
                if pct_1h < 5.0:
                    result['continuation_block_reason'] = 'RISK.MC_STAGNATION_1H'
                    return result

        # Volume soft-collapse (§12.3 0.50-0.65 → forces WEAK)
        vol_soft_collapse = (vol_ratio is not None
                             and VOL_COLLAPSE_HARD_BLOCK <= vol_ratio < VOL_COLLAPSE_SOFT_LIMIT)

        # Tier classification
        tier = _classify_strength(pattern, pdata, vol_state, vol_ratio,
                                  extension_pct, para_state, vol_soft_collapse)
        result['continuation_strength'] = tier

        # R/R floor (tier-aware)
        rr = _compute_rr_ratio(pattern, pdata, current_price, sr_data)
        result['rr_ratio'] = rr
        if rr is None:
            result['continuation_block_reason'] = 'RR_UNCOMPUTABLE'
            return result
        floor = _rr_floor_for_tier(tier)
        if rr < floor:
            result['continuation_block_reason'] = f'RISK.RR_BELOW_FLOOR_{tier}_{rr:.2f}<{floor}'
            return result

        # All gates passed
        result['continuation_entry_valid'] = True
        return result

    except Exception as e:
        logger.warning(f"continuation_entry evaluation failed: {e}", exc_info=True)
        result['continuation_block_reason'] = f'EXCEPTION:{type(e).__name__}'
        return result
    finally:
        try:
            logger.info(
                f"CE_EVAL: valid={result['continuation_entry_valid']} "
                f"pattern={result['continuation_pattern']} "
                f"tier={result['continuation_strength']} "
                f"block={result['continuation_block_reason']} "
                f"uptrend={result['uptrend_confirmed']}/{result['uptrend_source']} "
                f"vol_state={result['volume_state']} vol_ratio={result['volume_ratio']} "
                f"ext_pct={result['extension_pct']} rr={result['rr_ratio']} "
                f"patterns_matched={result['continuation_patterns_matched']}"
            )
        except Exception:
            pass


def passes_weak_tier_score_threshold(quality, timing):
    """§12.6 elevated thresholds for WEAK tier (Q≥72, T≥67)."""
    try:
        return float(quality) >= WEAK_MIN_QUALITY and float(timing) >= WEAK_MIN_TIMING
    except (TypeError, ValueError):
        return False
