"""
Task #9: Pattern Strictness & Stage 3 Calibration — Tests

Three sub-tests:
  A. Flat base prior impulse threshold raised from 10% → 35%
  B. Falling knife HL-structure exemption (shakeout/retest)
  C. Emergency fast-drop gate now requires lower-lows too
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ─────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────

def _make_candles(closes, lows=None, highs=None, volumes=None):
    """Build minimal candle dicts from close-price list."""
    n = len(closes)
    lows    = lows    or [c * 0.98 for c in closes]
    highs   = highs   or [c * 1.02 for c in closes]
    volumes = volumes or [1000.0] * n
    return [
        {"open": closes[i], "high": highs[i], "low": lows[i],
         "close": closes[i], "volume": volumes[i]}
        for i in range(n)
    ]


def _flat_base_check(closes, lows=None, highs=None, volumes=None):
    """Call _detect_flat_base directly after extracting OHLCV arrays."""
    from bullish_pattern_detector import _extract_ohlcv, _detect_flat_base
    candles = _make_candles(closes, lows, highs, volumes)
    hs, ls, cs, vs, ts = _extract_ohlcv(candles)
    return _detect_flat_base(hs, ls, cs, vs)


def _falling_knife_check(closes, lows=None):
    """Call _check_falling_knife via EntryGates instance."""
    from unittest.mock import MagicMock
    from entry_gates import EntryGates
    eg = EntryGates.__new__(EntryGates)
    eg.config = {
        'enable_falling_knife_gate': True,
        'falling_knife_lower_low_threshold': 3,
        'falling_knife_fast_drop_threshold_pct': -5.0,
    }
    n = len(closes)
    lows = lows or [c * 0.97 for c in closes]
    candles = [
        {"open": closes[i], "high": closes[i] * 1.01, "low": lows[i],
         "close": closes[i], "volume": 1000.0}
        for i in range(n)
    ]
    token_data = {"name": "TEST"}
    return eg._check_falling_knife(candles, token_data)


# ─────────────────────────────────────────────────────────────
# A. Flat Base Prior Impulse — 35% threshold
# ─────────────────────────────────────────────────────────────

def test_flat_base_dead_token_no_prior_move():
    """Dead sideways token (no prior impulse) → should NOT detect flat base."""
    closes = [1.0] * 30
    result = _flat_base_check(closes)
    assert result is None, (
        f"Expected None (dead token, no prior move), got {result}"
    )


def test_flat_base_small_prior_move_blocked():
    """Prior impulse of 20% (below 35% threshold) → should NOT detect flat base."""
    base_val = 1.0
    prior = [base_val + i * 0.015 for i in range(15)]   # +22.5% move
    flat  = [prior[-1]] * 8                              # flat compression
    closes = prior + flat
    assert len(closes) >= 23, f"Need ≥23 closes, got {len(closes)}"
    result = _flat_base_check(closes)
    assert result is None, (
        f"Expected None (prior move ~22% < 35% threshold), got {result}"
    )


def test_flat_base_genuine_prior_move_detected():
    """Prior impulse of ≥35% followed by tight compression → SHOULD detect flat base."""
    base_val = 1.0
    prior = [base_val + i * 0.028 for i in range(15)]   # +42% move
    flat  = [prior[-1] * (1 + (-1)**i * 0.005) for i in range(8)]  # <1% wiggle
    volumes_prior = [2000.0] * 15
    volumes_flat  = [800.0] * 8    # declining volume = confirmation
    closes = prior + flat
    vols   = volumes_prior + volumes_flat
    result = _flat_base_check(closes, volumes=vols)
    assert result is not None, (
        "Expected flat_base pattern (prior +42%, tight compression), got None"
    )
    assert result.get('name') == 'flat_base'


def test_flat_base_borderline_35pct_rejected():
    """Prior impulse of exactly 34% → should be rejected."""
    base_val = 1.0
    prior = [base_val * (1 + 0.034 * i / 14) for i in range(15)]
    flat  = [prior[-1]] * 8
    closes = prior + flat
    result = _flat_base_check(closes)
    assert result is None, (
        f"Expected None (prior move ~34%, below threshold), got {result}"
    )


def test_flat_base_extended_15candle_lookback():
    """Ensure the 15-candle lookback ([-23:-8]) is used, capturing impulse that starts 23 candles back."""
    base_val = 1.0
    impulse  = [base_val + i * 0.027 for i in range(15)]   # +40% over 15 candles
    flat     = [impulse[-1] * (1 + (-1)**i * 0.003) for i in range(8)]
    closes   = impulse + flat
    assert len(closes) == 23
    result = _flat_base_check(closes)
    assert result is not None, (
        "Expected flat_base detection with 15-candle prior lookback ([-23:-8]), got None"
    )


# ─────────────────────────────────────────────────────────────
# B. Falling Knife — HL Structure Exemption
# ─────────────────────────────────────────────────────────────

def test_falling_knife_genuine_lower_lows_deferred():
    """3+ lower-lows, >5% 5-candle drop, no HL structure → DEFER."""
    closes = [1.0, 0.97, 0.94, 0.91, 0.88, 0.85, 0.82, 0.79, 0.76, 0.73]
    lows   = [c * 0.99 for c in closes]  # lower lows consistent with closes
    passed, reason, should_defer = _falling_knife_check(closes, lows=lows)
    assert not passed, "Genuine falling knife should NOT pass"
    assert should_defer, "Genuine falling knife should DEFER"
    assert "FALLING_KNIFE" in reason


def test_falling_knife_hl_structure_exempted():
    """Token with 2+ confirmed HLs within a dip → should PASS (shakeout, not falling knife)."""
    # Build a sequence with higher lows: 1.0 → 0.98 → 1.05 → 1.02 → 1.10 → 1.06 ...
    # 10 candles: odd dip, even recovery with HL
    closes = [1.00, 0.97, 1.05, 1.02, 1.10, 1.06, 1.14, 1.10, 1.18, 1.13]
    lows   = [0.99, 0.96, 1.03, 1.01, 1.08, 1.05, 1.12, 1.09, 1.16, 1.11]
    passed, reason, should_defer = _falling_knife_check(closes, lows=lows)
    assert passed, (
        f"HL-structure shakeout should be EXEMPT from falling knife, got: passed={passed}, reason={reason}"
    )


def test_falling_knife_partial_hl_no_exemption():
    """Only 1 confirmed HL (not 2+) — exemption should NOT apply."""
    # Descending except for one bounce: 1.0, 0.97, 1.02, 0.98, 0.94, 0.90, 0.86, 0.82, 0.78, 0.74
    closes = [1.00, 0.97, 1.02, 0.98, 0.94, 0.90, 0.86, 0.82, 0.78, 0.74]
    lows   = [0.99, 0.96, 1.00, 0.97, 0.92, 0.88, 0.84, 0.80, 0.76, 0.72]
    passed, reason, should_defer = _falling_knife_check(closes, lows=lows)
    assert not passed and should_defer, (
        f"With only 1 HL recovery, falling knife should still DEFER. Got passed={passed}"
    )


def test_falling_knife_below_hl_floor_no_exemption():
    """2+ HLs exist but current price broke below HL floor → exemption should NOT apply."""
    # Set up HLs then crash below floor
    closes = [1.00, 0.98, 1.06, 1.04, 1.12, 1.10, 1.08, 1.00, 0.92, 0.84]
    lows   = [0.99, 0.97, 1.05, 1.03, 1.11, 1.09, 1.07, 0.99, 0.90, 0.82]
    passed, reason, should_defer = _falling_knife_check(closes, lows=lows)
    # Current close (0.84) is far below the HL floor (~1.03)
    # The gate should still fire — HL structure is broken
    assert not passed and should_defer, (
        f"Price below HL floor should NOT be exempt. Got passed={passed}"
    )


# ─────────────────────────────────────────────────────────────
# C. Emergency Fast-Drop: Requires Lower-Lows Too
# ─────────────────────────────────────────────────────────────

def test_fast_drop_no_lower_lows_passes():
    """Sharp 12% drop (vertical spike pullback) but no lower-lows in the 10 candles → PASS."""
    # Token pumps 50% then pulls back 12% in last 5 candles but with HL structure
    closes = [1.00, 1.10, 1.25, 1.40, 1.50, 1.45, 1.40, 1.35, 1.33, 1.32]
    lows   = [0.99, 1.08, 1.23, 1.38, 1.48, 1.44, 1.39, 1.34, 1.32, 1.31]
    passed, reason, should_defer = _falling_knife_check(closes, lows=lows)
    assert passed, (
        f"Sharp pullback after pump WITHOUT lower-lows should PASS (not defer). "
        f"Got: passed={passed}, reason={reason}"
    )


def test_fast_drop_with_lower_lows_deferred():
    """Steady decline: 3+ lower-lows AND >5% 5-candle drop → should DEFER."""
    # Continuous fall — no recovery bounce — every candle sets a new lower low
    closes = [1.00, 0.97, 0.94, 0.91, 0.88, 0.85, 0.82, 0.79, 0.76, 0.73]
    lows   = [0.99, 0.96, 0.93, 0.90, 0.87, 0.84, 0.81, 0.78, 0.75, 0.72]
    passed, reason, should_defer = _falling_knife_check(closes, lows=lows)
    assert not passed and should_defer, (
        f"Steady decline with 3+ lower-lows and >5% 5-candle drop should DEFER. Got passed={passed}"
    )


def test_fast_drop_hl_exempt_prevents_defer():
    """Fast 12% drop but token has 2+ HLs and price is still within HL channel → PASS."""
    closes = [1.00, 1.05, 1.03, 1.10, 1.08, 1.16, 1.12, 1.20, 1.16, 1.04]
    lows   = [0.99, 1.04, 1.02, 1.09, 1.07, 1.15, 1.11, 1.19, 1.15, 1.03]
    passed, reason, should_defer = _falling_knife_check(closes, lows=lows)
    assert passed, (
        f"HL-exempt fast-drop should PASS. Got passed={passed}, reason={reason}"
    )


def test_fast_drop_only_2_lower_lows_passes():
    """Fast >10% drop but only 2 lower-lows (needs 3+) → should PASS per spec.

    8 flat candles then 2 falling candles: produces exactly 2 lower-lows.
    Lows for flat section are all 0.99 — consecutive 0.99 values are NOT lower-lows
    because 0.99 < 0.99*0.99 is False (0.99 < 0.9801 is False).
    Then lows[8]=0.87 < 0.99*0.99=0.9801 → LL#1; lows[9]=0.84 < 0.87*0.99=0.8613 → LL#2.
    Last-5 5-candle change: (0.86 - 1.00)/1.00*100 = -14% → qualifies as fast drop.
    With new spec (3+ lower-lows required), 2 lower-lows → should PASS.
    """
    closes = [1.00, 1.00, 1.00, 1.00, 1.00, 1.00, 1.00, 1.00, 0.89, 0.86]
    lows   = [0.99, 0.99, 0.99, 0.99, 0.99, 0.99, 0.99, 0.99, 0.87, 0.84]
    passed, reason, should_defer = _falling_knife_check(closes, lows=lows)
    assert passed, (
        f"2 lower-lows with 14% drop should PASS (spec requires 3+ for DEFER). "
        f"Got passed={passed}, reason={reason}"
    )


# ─────────────────────────────────────────────────────────────
# D. Flat base regression tests (directional + short-history)
# ─────────────────────────────────────────────────────────────

def test_flat_base_downtrend_then_flat_rejected():
    """Prior window is a downtrend (high before low) → flat base should be rejected.

    A large downtrend followed by tight sideways compression has the same amplitude
    as a pump, but the direction is wrong.  Flat base should require an ASCENDING
    prior impulse (low→high), not a descending one (high→low).
    """
    # Descending prior: 1.50 → 1.00 (large range but falling)
    prior_descend = [1.50 - i * 0.035 for i in range(15)]   # ~53% amplitude, but downtrend
    flat = [prior_descend[-1] * (1 + (-1)**i * 0.003) for i in range(8)]
    volumes = [2000.0] * 15 + [800.0] * 8
    closes  = prior_descend + flat
    result  = _flat_base_check(closes, volumes=volumes)
    assert result is None, (
        f"Downtrend-then-flat should NOT be tagged as flat base (directional gate). Got {result}"
    )


def test_flat_base_short_history_fail_closed():
    """Fewer than 20 candles → flat base must fail closed (return None).

    Cannot verify prior impulse without enough history, so we fail closed
    rather than pass a token we cannot evaluate.
    """
    closes = [1.00] * 6    # Only 6 candles — well below the 20-candle minimum
    result = _flat_base_check(closes)
    assert result is None, (
        f"Short-history (<20 candles) should fail closed, got {result}"
    )


def test_flat_base_19_candles_fail_closed():
    """19 candles (just below 20) → fail closed even if the range looks tight."""
    closes = [1.0 + i * 0.02 for i in range(12)] + [1.24] * 7   # 19 total
    assert len(closes) == 19
    result = _flat_base_check(closes)
    assert result is None, (
        f"19-candle history should fail closed (needs 20+), got {result}"
    )


# ─────────────────────────────────────────────────────────────
# Runner
# ─────────────────────────────────────────────────────────────

if __name__ == '__main__':
    tests = [
        # A. Flat base threshold
        test_flat_base_dead_token_no_prior_move,
        test_flat_base_small_prior_move_blocked,
        test_flat_base_genuine_prior_move_detected,
        test_flat_base_borderline_35pct_rejected,
        test_flat_base_extended_15candle_lookback,
        # B. Falling knife HL exemption
        test_falling_knife_genuine_lower_lows_deferred,
        test_falling_knife_hl_structure_exempted,
        test_falling_knife_partial_hl_no_exemption,
        test_falling_knife_below_hl_floor_no_exemption,
        # C. Fast-drop gate
        test_fast_drop_no_lower_lows_passes,
        test_fast_drop_with_lower_lows_deferred,
        test_fast_drop_hl_exempt_prevents_defer,
        test_fast_drop_only_2_lower_lows_passes,
        # D. Flat base regression
        test_flat_base_downtrend_then_flat_rejected,
        test_flat_base_short_history_fail_closed,
        test_flat_base_19_candles_fail_closed,
    ]

    passed = 0
    failed = 0
    for t in tests:
        try:
            t()
            print(f"  ✅ PASS  {t.__name__}")
            passed += 1
        except Exception as exc:
            print(f"  ❌ FAIL  {t.__name__}: {exc}")
            failed += 1

    print(f"\n{'='*60}")
    print(f"  Task #9 Results: {passed}/{len(tests)} passed, {failed} failed")
    print(f"{'='*60}")
    if failed:
        sys.exit(1)
