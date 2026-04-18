"""
Chart-Anchored Resistance/Support Detector
==========================================
Per expert_review_apr17_part7 + part8.

Single source of truth for chart structure detection used by the
chart-anchored TP system. Self-contained — no project imports.

Feature-flagged via USE_CHART_ANCHORED_TP env var. When flag is off,
this module is not invoked.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field, asdict
from typing import List, Optional, Dict, Any

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────
# CONFIGURATION CONSTANTS (Part 8 §8.1) — single source of truth
# ─────────────────────────────────────────────────────────────────

# Pivot detection
PIVOT_NEIGHBOR_COUNT = 2
MIN_PIVOT_STRENGTH_PCT = 1.5
MIN_VOLUME_RATIO = 0.7

# Zone grouping
ZONE_BAND_PCT = 0.02

# Strength scoring weights
WEIGHT_TOUCHES = 30
WEIGHT_VOLUME = 20
WEIGHT_REJECTION = 20
WEIGHT_RECENCY = 15
WEIGHT_15M_CONFIRM = 10
WEIGHT_PSYCH = 5

# Caps
TOUCHES_CAP = 5
VOLUME_RATIO_CAP = 2.0
REJECTION_PCT_CAP = 10.0
RECENCY_FULL_CANDLES = 100
RECENCY_DECAY_END_CANDLES = 200
RECENCY_FLOOR = 5

# Major classification
MAJOR_TOUCH_COUNT = 3
MAJOR_REJECTION_PCT = 5.0

# TP selection
TP1_MIN_DISTANCE_PCT = 5.0
TP1_MAX_DISTANCE_PCT = 100.0
TP2_MAX_DISTANCE_PCT = 200.0
TP1_MIN_STRENGTH = 35
TP2_MIN_STRENGTH = 60
TP_MERGE_THRESHOLD_PCT = 10.0
PARTIAL_TP1_FAILSAFE_THRESHOLD = 40

# Failsafe ROIs
TP_FAILSAFE_TP1_ROI = 35.0
TP_FAILSAFE_TP2_ROI = 70.0

# History
MIN_CANDLES_5M = 30

# Psychological levels (market cap proxy via price * supply not available here;
# we use raw price-level psychological numbers instead — round price levels)
PSYCH_PRICE_DIGITS = [1, 2, 5]  # 0.0001, 0.0002, 0.0005, 0.001, etc
PSYCH_LEVEL_TOLERANCE_PCT = 3.0


# ─────────────────────────────────────────────────────────────────
# DATA CLASSES
# ─────────────────────────────────────────────────────────────────

@dataclass
class ResistanceZone:
    level: float
    band_low: float
    band_high: float
    touches: float                       # float allows +0.5 for 15m confirm bonus
    avg_touch_volume: float
    max_rejection_pct: float
    age_candles: int
    coincides_with_ath: bool
    coincides_with_psych_level: bool
    confirmed_15m: bool
    strength_score: float
    is_major: bool
    source_pivot_indices: List[int] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class SupportZone:
    level: float
    band_low: float
    band_high: float
    touches: float
    avg_touch_volume: float
    max_rejection_pct: float
    age_candles: int
    coincides_with_atl: bool
    coincides_with_psych_level: bool
    confirmed_15m: bool
    strength_score: float
    is_major: bool
    source_pivot_indices: List[int] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class ChartZonesResult:
    resistance_zones: List[ResistanceZone] = field(default_factory=list)
    support_zones: List[SupportZone] = field(default_factory=list)
    detection_quality: str = "INSUFFICIENT"   # STRONG | PARTIAL | INSUFFICIENT
    fallback_reason: Optional[str] = None
    candles_used_5m: int = 0
    candles_used_15m: int = 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "resistance_zones": [z.to_dict() for z in self.resistance_zones],
            "support_zones": [z.to_dict() for z in self.support_zones],
            "detection_quality": self.detection_quality,
            "fallback_reason": self.fallback_reason,
            "candles_used_5m": self.candles_used_5m,
            "candles_used_15m": self.candles_used_15m,
        }


@dataclass
class TPSelection:
    tp1: Optional[ResistanceZone] = None
    tp2: Optional[ResistanceZone] = None
    use_failsafe: bool = False
    failsafe_reason: Optional[str] = None
    failsafe_tp1_roi: float = TP_FAILSAFE_TP1_ROI
    failsafe_tp2_roi: float = TP_FAILSAFE_TP2_ROI
    tp1_merged: bool = False              # True when TP2 was merged into TP1

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tp1": self.tp1.to_dict() if self.tp1 else None,
            "tp2": self.tp2.to_dict() if self.tp2 else None,
            "use_failsafe": self.use_failsafe,
            "failsafe_reason": self.failsafe_reason,
            "failsafe_tp1_roi": self.failsafe_tp1_roi,
            "failsafe_tp2_roi": self.failsafe_tp2_roi,
            "tp1_merged": self.tp1_merged,
        }


# ─────────────────────────────────────────────────────────────────
# HELPERS — candle field access (handles both {h, l, c, v} and {high, low, close, volume})
# ─────────────────────────────────────────────────────────────────

def _h(c: dict) -> float:
    return float(c.get("high", c.get("h", 0)) or 0)

def _l(c: dict) -> float:
    return float(c.get("low", c.get("l", 0)) or 0)

def _o(c: dict) -> float:
    return float(c.get("open", c.get("o", 0)) or 0)

def _c(c: dict) -> float:
    return float(c.get("close", c.get("c", 0)) or 0)

def _v(c: dict) -> float:
    return float(c.get("volume", c.get("v", 0)) or 0)


def _safe_mean(xs: List[float]) -> float:
    xs = [x for x in xs if x is not None]
    if not xs:
        return 0.0
    return sum(xs) / len(xs)


def _is_psych_level(price: float) -> bool:
    """
    Check if price coincides with a 'round' psychological level.
    For memecoin prices like 0.000123, we look for round mantissas:
    e.g. 0.0001, 0.0002, 0.0005, 0.001, 0.0015, 0.002, 0.005, etc.
    Tolerance: ±3%.
    """
    if price <= 0:
        return False
    # Get magnitude
    mag = 10 ** math.floor(math.log10(price))
    mantissa = price / mag
    # Round mantissas: 1, 1.5, 2, 2.5, 3, 5, 7.5
    round_mantissas = [1.0, 1.5, 2.0, 2.5, 3.0, 5.0, 7.5]
    for rm in round_mantissas:
        target = rm * mag
        if abs(price - target) / target * 100 <= PSYCH_LEVEL_TOLERANCE_PCT:
            return True
    return False


# ─────────────────────────────────────────────────────────────────
# PIVOT EXTRACTION
# ─────────────────────────────────────────────────────────────────

def _extract_pivot_highs(candles: List[dict], avg_vol: float) -> List[dict]:
    """
    Return list of {price, volume, wick_pct, age, idx} for valid pivot highs.
    A valid pivot:
      - Is a 5-point pivot (high > 4 neighbours)
      - Exceeds local 11-candle mean by MIN_PIVOT_STRENGTH_PCT
      - Has volume >= MIN_VOLUME_RATIO * avg_vol
    """
    pivots = []
    n = len(candles)
    nbr = PIVOT_NEIGHBOR_COUNT
    for i in range(nbr, n - nbr):
        h_i = _h(candles[i])
        if h_i <= 0:
            continue
        is_pivot = all(
            h_i > _h(candles[i + d])
            for d in range(-nbr, nbr + 1)
            if d != 0
        )
        if not is_pivot:
            continue
        # Local strength check
        local = [_h(candles[j]) for j in range(max(0, i - 5), min(n, i + 6)) if j != i]
        local_mean = _safe_mean(local)
        if local_mean > 0 and h_i < local_mean * (1 + MIN_PIVOT_STRENGTH_PCT / 100):
            continue
        # Volume filter
        v_i = _v(candles[i])
        if avg_vol > 0 and v_i < MIN_VOLUME_RATIO * avg_vol:
            continue
        # Wick %: how much of the high was wick (not body)
        body_top = max(_o(candles[i]), _c(candles[i]))
        wick_pct = ((h_i - body_top) / h_i * 100) if h_i > 0 else 0
        pivots.append({
            "price": h_i,
            "volume": v_i,
            "wick_pct": wick_pct,
            "age": n - 1 - i,
            "idx": i,
        })
    return pivots


def _extract_pivot_lows(candles: List[dict], avg_vol: float) -> List[dict]:
    """Mirror of _extract_pivot_highs for lows."""
    pivots = []
    n = len(candles)
    nbr = PIVOT_NEIGHBOR_COUNT
    for i in range(nbr, n - nbr):
        l_i = _l(candles[i])
        if l_i <= 0:
            continue
        is_pivot = all(
            l_i < _l(candles[i + d])
            for d in range(-nbr, nbr + 1)
            if d != 0
        )
        if not is_pivot:
            continue
        local = [_l(candles[j]) for j in range(max(0, i - 5), min(n, i + 6)) if j != i]
        local_mean = _safe_mean(local)
        if local_mean > 0 and l_i > local_mean * (1 - MIN_PIVOT_STRENGTH_PCT / 100):
            continue
        v_i = _v(candles[i])
        if avg_vol > 0 and v_i < MIN_VOLUME_RATIO * avg_vol:
            continue
        body_bot = min(_o(candles[i]), _c(candles[i]))
        wick_pct = ((body_bot - l_i) / body_bot * 100) if body_bot > 0 else 0
        pivots.append({
            "price": l_i,
            "volume": v_i,
            "wick_pct": wick_pct,
            "age": n - 1 - i,
            "idx": i,
        })
    return pivots


# ─────────────────────────────────────────────────────────────────
# ZONE GROUPING
# ─────────────────────────────────────────────────────────────────

def _group_pivots_into_zones(pivots: List[dict]) -> List[dict]:
    """
    Cluster pivots whose prices fall within ±ZONE_BAND_PCT of each other.
    Returns list of {level (running mean), members [pivots], touches, ...}.
    """
    if not pivots:
        return []
    sorted_pivots = sorted(pivots, key=lambda p: p["price"])
    zones = []
    for p in sorted_pivots:
        placed = False
        for z in zones:
            if abs(p["price"] - z["level"]) / z["level"] <= ZONE_BAND_PCT:
                z["members"].append(p)
                z["level"] = sum(m["price"] for m in z["members"]) / len(z["members"])
                placed = True
                break
        if not placed:
            zones.append({"level": p["price"], "members": [p]})
    # Compute aggregates
    for z in zones:
        members = z["members"]
        z["band_low"] = z["level"] * (1 - ZONE_BAND_PCT)
        z["band_high"] = z["level"] * (1 + ZONE_BAND_PCT)
        z["touches"] = float(len(members))
        z["avg_touch_volume"] = _safe_mean([m["volume"] for m in members])
        z["max_rejection_pct"] = max((m["wick_pct"] for m in members), default=0.0)
        z["age_candles"] = min((m["age"] for m in members), default=0)
        z["source_pivot_indices"] = [m["idx"] for m in members]
        z["confirmed_15m"] = False
    return zones


def _confirm_with_15m(zones: List[dict], candles_15m: List[dict], is_resistance: bool) -> None:
    """Add +0.5 touch bonus and set confirmed_15m=True if any 15m candle is in zone band."""
    if not candles_15m:
        return
    for z in zones:
        for c in candles_15m:
            test = _h(c) if is_resistance else _l(c)
            if z["band_low"] <= test <= z["band_high"]:
                z["touches"] += 0.5
                z["confirmed_15m"] = True
                break


# ─────────────────────────────────────────────────────────────────
# STRENGTH SCORING
# ─────────────────────────────────────────────────────────────────

def _score_zone(z: dict, chart_avg_vol: float) -> float:
    # touches (0–30)
    touches_capped = min(z["touches"], TOUCHES_CAP)
    s_touches = touches_capped * (WEIGHT_TOUCHES / TOUCHES_CAP)

    # volume (0–20)
    vol_ratio = (z["avg_touch_volume"] / chart_avg_vol) if chart_avg_vol > 0 else 0
    vol_capped = min(vol_ratio, VOLUME_RATIO_CAP)
    s_volume = vol_capped * (WEIGHT_VOLUME / VOLUME_RATIO_CAP)

    # rejection (0–20)
    rej_capped = min(z["max_rejection_pct"], REJECTION_PCT_CAP)
    s_rejection = rej_capped * (WEIGHT_REJECTION / REJECTION_PCT_CAP)

    # recency (0–15)
    age = z["age_candles"]
    if age <= RECENCY_FULL_CANDLES:
        s_recency = WEIGHT_RECENCY
    elif age <= RECENCY_DECAY_END_CANDLES:
        s_recency = WEIGHT_RECENCY - (age - RECENCY_FULL_CANDLES) * 0.10
    else:
        s_recency = RECENCY_FLOOR

    # 15m confirm (0–10)
    s_15m = WEIGHT_15M_CONFIRM if z["confirmed_15m"] else 0

    # psych (0–5)
    s_psych = WEIGHT_PSYCH if _is_psych_level(z["level"]) else 0

    return round(s_touches + s_volume + s_rejection + s_recency + s_15m + s_psych, 2)


# ─────────────────────────────────────────────────────────────────
# PUBLIC API: detect_zones
# ─────────────────────────────────────────────────────────────────

def detect_zones(
    candles_5m: List[dict],
    candles_15m: Optional[List[dict]],
    current_price: float,
) -> ChartZonesResult:
    """
    Detect resistance and support zones from candle data.
    Returns ChartZonesResult with full metadata.
    """
    candles_15m = candles_15m or []

    # Validation
    if not candles_5m or len(candles_5m) < MIN_CANDLES_5M:
        return ChartZonesResult(
            detection_quality="INSUFFICIENT",
            fallback_reason="SHORT_HISTORY",
            candles_used_5m=len(candles_5m or []),
            candles_used_15m=len(candles_15m),
        )

    if current_price <= 0:
        return ChartZonesResult(
            detection_quality="INSUFFICIENT",
            fallback_reason="INVALID_CURRENT_PRICE",
            candles_used_5m=len(candles_5m),
            candles_used_15m=len(candles_15m),
        )

    chart_avg_vol = _safe_mean([_v(c) for c in candles_5m])

    # Extract pivots
    pivot_highs = _extract_pivot_highs(candles_5m, chart_avg_vol)
    pivot_lows = _extract_pivot_lows(candles_5m, chart_avg_vol)

    # Group into zones
    res_zones_raw = _group_pivots_into_zones(pivot_highs)
    sup_zones_raw = _group_pivots_into_zones(pivot_lows)

    # 15m confirmation
    _confirm_with_15m(res_zones_raw, candles_15m, is_resistance=True)
    _confirm_with_15m(sup_zones_raw, candles_15m, is_resistance=False)

    # Compute ATH/ATL coincidence
    ath = max((_h(c) for c in candles_5m), default=0)
    atl = min((_l(c) for c in candles_5m if _l(c) > 0), default=0)

    # Convert to dataclasses
    resistance_zones = []
    for z in res_zones_raw:
        if z["level"] <= current_price:
            continue  # Below current = not resistance (use as support)
        is_major = (
            z["touches"] >= MAJOR_TOUCH_COUNT
            or z["max_rejection_pct"] >= MAJOR_REJECTION_PCT
            or (ath > 0 and abs(z["level"] - ath) / ath <= 0.02)
        )
        score = _score_zone(z, chart_avg_vol)
        resistance_zones.append(ResistanceZone(
            level=z["level"],
            band_low=z["band_low"],
            band_high=z["band_high"],
            touches=z["touches"],
            avg_touch_volume=z["avg_touch_volume"],
            max_rejection_pct=z["max_rejection_pct"],
            age_candles=z["age_candles"],
            coincides_with_ath=(ath > 0 and abs(z["level"] - ath) / ath <= 0.02),
            coincides_with_psych_level=_is_psych_level(z["level"]),
            confirmed_15m=z["confirmed_15m"],
            strength_score=score,
            is_major=is_major,
            source_pivot_indices=z["source_pivot_indices"],
        ))

    support_zones = []
    for z in sup_zones_raw:
        if z["level"] >= current_price:
            continue
        is_major = (
            z["touches"] >= MAJOR_TOUCH_COUNT
            or z["max_rejection_pct"] >= MAJOR_REJECTION_PCT
            or (atl > 0 and abs(z["level"] - atl) / atl <= 0.02)
        )
        score = _score_zone(z, chart_avg_vol)
        support_zones.append(SupportZone(
            level=z["level"],
            band_low=z["band_low"],
            band_high=z["band_high"],
            touches=z["touches"],
            avg_touch_volume=z["avg_touch_volume"],
            max_rejection_pct=z["max_rejection_pct"],
            age_candles=z["age_candles"],
            coincides_with_atl=(atl > 0 and abs(z["level"] - atl) / atl <= 0.02),
            coincides_with_psych_level=_is_psych_level(z["level"]),
            confirmed_15m=z["confirmed_15m"],
            strength_score=score,
            is_major=is_major,
            source_pivot_indices=z["source_pivot_indices"],
        ))

    # Sort
    resistance_zones.sort(key=lambda z: z.level)         # asc
    support_zones.sort(key=lambda z: z.level, reverse=True)  # desc

    # Quality classification (Part 8 §7.1)
    res_in_range = [
        z for z in resistance_zones
        if TP1_MIN_DISTANCE_PCT <= (z.level / current_price - 1) * 100 <= TP1_MAX_DISTANCE_PCT
        and z.strength_score >= TP1_MIN_STRENGTH
    ]

    if len(res_in_range) >= 1 and any(z.is_major for z in res_in_range) and len(support_zones) >= 1:
        quality = "STRONG"
        fallback_reason = None
    elif len(res_in_range) >= 1 and len(support_zones) >= 1:
        quality = "PARTIAL"
        fallback_reason = "NO_MAJOR_RESISTANCE"
    else:
        quality = "INSUFFICIENT"
        if not resistance_zones:
            fallback_reason = "NO_RESISTANCE_DETECTED"
        elif not res_in_range:
            fallback_reason = "NO_USABLE_RESISTANCE_IN_RANGE"
        elif not support_zones:
            fallback_reason = "NO_SUPPORT_DETECTED"
        else:
            fallback_reason = "INSUFFICIENT_STRUCTURE"

    return ChartZonesResult(
        resistance_zones=resistance_zones,
        support_zones=support_zones,
        detection_quality=quality,
        fallback_reason=fallback_reason,
        candles_used_5m=len(candles_5m),
        candles_used_15m=len(candles_15m),
    )


# ─────────────────────────────────────────────────────────────────
# PUBLIC API: select_tp_zones (Part 8 §1.1)
# ─────────────────────────────────────────────────────────────────

def select_tp_zones(zones_result: ChartZonesResult, entry_price: float) -> TPSelection:
    """
    From all detected resistance zones, pick TP1 and TP2 per Part 8 §1.1.
    """
    if entry_price <= 0:
        return TPSelection(
            use_failsafe=True,
            failsafe_reason="INVALID_ENTRY_PRICE",
        )

    if zones_result is None:
        return TPSelection(
            use_failsafe=True,
            failsafe_reason="NO_ZONES_RESULT",
        )

    if zones_result.detection_quality == "INSUFFICIENT":
        return TPSelection(
            use_failsafe=True,
            failsafe_reason=zones_result.fallback_reason or "NO_STRUCTURE",
        )

    zones = zones_result.resistance_zones

    # STEP 1: distance filter
    candidates = [
        z for z in zones
        if TP1_MIN_DISTANCE_PCT <= (z.level / entry_price - 1) * 100 <= TP1_MAX_DISTANCE_PCT
    ]
    if not candidates:
        # Check if all zones are below entry → likely breakout
        if all(z.level <= entry_price * (1 + TP1_MIN_DISTANCE_PCT / 100) for z in zones):
            return TPSelection(
                use_failsafe=True,
                failsafe_reason="ABOVE_ALL_RESISTANCE_LIKELY_BREAKOUT",
            )
        return TPSelection(
            use_failsafe=True,
            failsafe_reason="NO_RESISTANCE_IN_RANGE_5_TO_100",
        )

    # STEP 2: strength filter
    candidates = [z for z in candidates if z.strength_score >= TP1_MIN_STRENGTH]
    if not candidates:
        return TPSelection(
            use_failsafe=True,
            failsafe_reason="ALL_RESISTANCE_TOO_WEAK",
        )

    # STEP 3: TP1 = lowest qualifying
    tp1 = candidates[0]

    # STEP 4: TP2 = first major or strength≥60 within +200%
    tp2 = None
    for z in candidates[1:]:
        dist_pct = (z.level / entry_price - 1) * 100
        if dist_pct > TP2_MAX_DISTANCE_PCT:
            break
        if z.is_major or z.strength_score >= TP2_MIN_STRENGTH:
            tp2 = z
            break

    # STEP 5: merge if too close
    tp1_merged = False
    if tp2 is not None and (tp2.level - tp1.level) / tp1.level < (TP_MERGE_THRESHOLD_PCT / 100):
        tp2 = None
        tp1_merged = True

    # STEP 6: quality escalation
    use_failsafe = False
    failsafe_reason = None
    if zones_result.detection_quality == "PARTIAL" and tp1.strength_score < PARTIAL_TP1_FAILSAFE_THRESHOLD:
        use_failsafe = True
        failsafe_reason = "PARTIAL_QUALITY_TP1_TOO_WEAK"

    return TPSelection(
        tp1=tp1,
        tp2=tp2,
        use_failsafe=use_failsafe,
        failsafe_reason=failsafe_reason,
        tp1_merged=tp1_merged,
    )


# ─────────────────────────────────────────────────────────────────
# Convenience: serialize TPSelection to a flat dict suitable for
# attaching to AI BUY result and persisting in TokenMonitorState
# ─────────────────────────────────────────────────────────────────

def tp_selection_to_state_dict(sel: TPSelection) -> Dict[str, Any]:
    """Returns the flat dict shape used by TokenMonitorState.tp_zones."""
    return {
        "tp1_price": sel.tp1.level if sel.tp1 else None,
        "tp1_strength": sel.tp1.strength_score if sel.tp1 else None,
        "tp1_touches": sel.tp1.touches if sel.tp1 else None,
        "tp1_is_major": sel.tp1.is_major if sel.tp1 else None,
        "tp2_price": sel.tp2.level if sel.tp2 else None,
        "tp2_strength": sel.tp2.strength_score if sel.tp2 else None,
        "tp2_touches": sel.tp2.touches if sel.tp2 else None,
        "tp2_is_major": sel.tp2.is_major if sel.tp2 else None,
        "tp1_merged": sel.tp1_merged,
        "use_failsafe": sel.use_failsafe,
        "failsafe_reason": sel.failsafe_reason,
        "failsafe_tp1_roi": sel.failsafe_tp1_roi,
        "failsafe_tp2_roi": sel.failsafe_tp2_roi,
        "tp2_source": "structural" if sel.tp2 else None,
    }
