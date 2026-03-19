"""
Task #10: Breakout Quality Filter — Tests

Three quality checks applied ONLY to BREAKOUT entry_type:
  A. Candle body quality (body/range < 40% OR close in lower 40% → reject)
  B. Volume conviction (breakout volume < 1.5x 10-candle avg → reject)
  C. Immediate rejection guard (red-engulf followup → DEFER)

Plus:
  D. Non-BREAKOUT entry types are not affected
  E. Error/edge cases (insufficient data, degenerate candles)
"""
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ─────────────────────────────────────────────────────────────
# Helper
# ─────────────────────────────────────────────────────────────

def _bqf(candles, token_data=None, chart_data=None, entry_type='BREAKOUT'):
    """Invoke _check_breakout_quality() via a bare EntryGates instance."""
    from entry_gates import EntryGates
    eg = EntryGates.__new__(EntryGates)
    eg.config = {
        'enable_breakout_quality_filter': True,
        'bqf_body_ratio_min': 0.40,
        'bqf_close_pos_min': 0.40,
        'bqf_volume_conviction': 1.5,
        'bqf_vol_lookback': 10,
    }
    if token_data is None:
        token_data = {'name': 'TEST'}
    return eg._check_breakout_quality(candles, token_data, chart_data, entry_type)


def _candle(open_, high, low, close, volume=1000.0):
    return {'open': open_, 'high': high, 'low': low, 'close': close, 'volume': volume}


def _flat_candles(n=10, price=1.0, volume=1000.0):
    """Build n identical flat candles (safe baseline candles)."""
    return [_candle(price, price * 1.01, price * 0.99, price, volume)] * n


# ─────────────────────────────────────────────────────────────
# A. Candle body quality
# ─────────────────────────────────────────────────────────────

def test_wicky_candle_body_rejected():
    """Body is < 40% of range (long wick) → hard reject."""
    # Body = |1.05 - 1.01| = 0.04; range = 1.20 - 0.90 = 0.30; body_ratio = 0.04/0.30 = 0.133
    bo = _candle(open_=1.01, high=1.20, low=0.90, close=1.05, volume=5000.0)
    candles = _flat_candles(11) + [_candle(1.0, 1.0, 0.99, 1.0)] + [bo]
    passed, reason, defer = _bqf(candles)
    assert not passed and not defer, (
        f"Wicky candle (body_ratio~0.13) should be REJECTED. Got passed={passed}"
    )
    assert 'BQF_WICK_BREAKOUT' in reason or 'body_ratio' in reason


def test_strong_body_passes():
    """Body is ~70% of range → should PASS body check."""
    # Body = |1.00 - 1.14| = 0.14; range = 1.15 - 0.99 = 0.16; body_ratio = 0.14/0.16 = 0.875
    bo = _candle(open_=1.00, high=1.15, low=0.99, close=1.14, volume=5000.0)
    baseline = _flat_candles(11)
    candles = baseline + [_candle(1.0, 1.0, 0.99, 1.0)] + [bo]
    passed, reason, defer = _bqf(candles)
    # Should pass body and close checks (volume check may also fire — only body matters here)
    # If volume fails that's a separate check — this test just confirms body check passes
    assert 'BQF_WICK_BREAKOUT' not in reason, (
        f"Strong body should not trigger wick rejection. reason={reason}"
    )


def test_weak_close_rejected():
    """Close is in lower 40% of range → hard reject.

    Candle: open=1.10, high=1.12, low=0.90, close=0.97
    body_ratio = (1.10-0.97) / (1.12-0.90) = 0.13/0.22 = 0.59 → PASS body check
    close_pos  = (0.97-0.90) / (1.12-0.90) = 0.07/0.22 = 0.32 → FAIL close check
    """
    bo = _candle(open_=1.10, high=1.12, low=0.90, close=0.97, volume=5000.0)
    candles = _flat_candles(11) + [_candle(1.0, 1.01, 0.99, 1.0)] + [bo]
    passed, reason, defer = _bqf(candles)
    assert not passed and not defer, (
        f"Close in lower 32% should be REJECTED. Got passed={passed}"
    )
    assert 'BQF_WEAK_CLOSE' in reason or 'close_position' in reason


def test_close_at_high_passes_close_check():
    """Close very near the high → close_pos ~0.95 → passes close quality check."""
    # range = 0.10, close near top: close_pos = (1.095 - 1.00) / 0.10 = 0.95
    bo = _candle(open_=1.00, high=1.10, low=1.00, close=1.095, volume=5000.0)
    candles = _flat_candles(11) + [_candle(1.0, 1.0, 0.99, 1.0)] + [bo]
    passed, reason, defer = _bqf(candles)
    assert 'BQF_WEAK_CLOSE' not in reason, (
        f"Near-high close should pass close_pos check. reason={reason}"
    )


# ─────────────────────────────────────────────────────────────
# B. Volume conviction
# ─────────────────────────────────────────────────────────────

def test_low_volume_breakout_rejected():
    """Breakout candle volume < 1.5x average → hard reject."""
    avg_vol = 1000.0
    bo_vol  = 1100.0  # 1.1x average — below 1.5x threshold
    # Strong body + near-high close, but weak volume
    bo = _candle(open_=1.00, high=1.10, low=0.99, close=1.09, volume=bo_vol)
    baseline = [_candle(1.0, 1.01, 0.99, 1.0, avg_vol) for _ in range(12)]
    candles = baseline + [bo]
    passed, reason, defer = _bqf(candles)
    assert not passed and not defer, (
        f"Low-volume breakout (1.1x avg) should be REJECTED. Got passed={passed}"
    )
    assert 'BQF_LOW_VOLUME' in reason or 'vol' in reason.lower()


def test_high_volume_breakout_passes_volume():
    """Breakout candle volume = 2x average → passes volume check."""
    avg_vol = 1000.0
    bo_vol  = 2200.0  # 2.2x average — above 1.5x threshold
    bo = _candle(open_=1.00, high=1.10, low=0.99, close=1.09, volume=bo_vol)
    baseline = [_candle(1.0, 1.01, 0.99, 1.0, avg_vol) for _ in range(12)]
    candles = baseline + [bo]
    passed, reason, defer = _bqf(candles)
    assert 'BQF_LOW_VOLUME' not in reason, (
        f"2.2x average volume should pass volume conviction. reason={reason}"
    )


def test_exactly_15x_volume_passes():
    """Volume exactly at 1.5x average (borderline) — should PASS (≥ is required)."""
    avg_vol = 1000.0
    bo_vol  = 1500.0  # exactly 1.5x
    bo = _candle(open_=1.00, high=1.10, low=0.99, close=1.09, volume=bo_vol)
    baseline = [_candle(1.0, 1.01, 0.99, 1.0, avg_vol) for _ in range(12)]
    candles = baseline + [bo]
    passed, reason, defer = _bqf(candles)
    assert 'BQF_LOW_VOLUME' not in reason, (
        f"Exactly 1.5x avg volume should pass volume check. reason={reason}"
    )


# ─────────────────────────────────────────────────────────────
# C. Immediate rejection guard
# ─────────────────────────────────────────────────────────────

def _make_immediate_rejection_candles(resistance=1.05):
    """
    Build candle sequence for immediate rejection test:
    10 baseline candles (below resistance) +
    breakout candle [-2] (crossed resistance, strong body) +
    red-engulf candle [-1] (reverses the breakout).
    """
    baseline = [_candle(1.0, 1.02, 0.99, 1.0, 1000.0) for _ in range(10)]
    # Breakout candle: strong body, closes above resistance
    bo = _candle(open_=1.03, high=1.12, low=1.02, close=1.11, volume=3000.0)
    # Red engulf: opens AT breakout close, closes BELOW breakout open
    fu = _candle(open_=1.11, high=1.12, low=1.00, close=1.02, volume=2000.0)
    return baseline + [bo, fu]


def test_immediate_rejection_deferred():
    """Red-engulf candle immediately after breakout → DEFER."""
    res_level = 1.05
    candles = _make_immediate_rejection_candles(resistance=res_level)
    chart_data = {'resistance_level': res_level}
    passed, reason, defer = _bqf(candles, chart_data=chart_data)
    assert not passed and defer, (
        f"Immediate red-engulf after breakout should DEFER. Got passed={passed}, defer={defer}"
    )
    assert 'BQF_IMMEDIATE_REJECTION' in reason or 'rejection' in reason.lower()


def test_no_rejection_candle_passes():
    """Breakout candle with no followup rejection → PASS all three checks."""
    avg_vol = 1000.0
    baseline = [_candle(1.0, 1.01, 0.99, 1.0, avg_vol) for _ in range(11)]
    # Strong genuine breakout as the last candle, no followup
    bo = _candle(open_=1.00, high=1.10, low=0.99, close=1.09, volume=2500.0)
    candles = baseline + [bo]
    passed, reason, defer = _bqf(candles)
    assert passed, (
        f"Strong body, good volume, no rejection → should PASS. reason={reason}"
    )


def test_green_followup_passes():
    """Breakout + green followup (holds above breakout open) → PASS (no rejection)."""
    res_level = 1.05
    baseline = [_candle(1.0, 1.01, 0.99, 1.0, 1000.0) for _ in range(10)]
    bo = _candle(open_=1.03, high=1.12, low=1.02, close=1.11, volume=3000.0)
    # Green followup: doesn't red-engulf
    fu = _candle(open_=1.10, high=1.15, low=1.09, close=1.14, volume=2000.0)
    candles = baseline + [bo, fu]
    chart_data = {'resistance_level': res_level}
    passed, reason, defer = _bqf(candles, chart_data=chart_data)
    # If body/volume checks pass, this should pass overall
    assert not (not passed and defer), (
        f"Green followup should not trigger rejection defer. reason={reason}"
    )
    assert 'BQF_IMMEDIATE_REJECTION' not in reason


# ─────────────────────────────────────────────────────────────
# D. Non-BREAKOUT / exempt entry types are not affected
# ─────────────────────────────────────────────────────────────

def test_support_entry_not_filtered():
    """SUPPORT entry_type → filter is skipped entirely."""
    # Even a wicky candle should pass for SUPPORT entries
    bo = _candle(open_=1.01, high=1.20, low=0.90, close=1.05, volume=500.0)
    candles = _flat_candles(11) + [bo]
    passed, reason, defer = _bqf(candles, entry_type='SUPPORT')
    assert passed and reason == '', (
        f"SUPPORT entries should bypass BQF. Got passed={passed}, reason={reason}"
    )


def test_trend_entry_not_filtered():
    """TREND entry_type → filter is skipped."""
    bo = _candle(open_=1.01, high=1.20, low=0.90, close=1.05, volume=500.0)
    candles = _flat_candles(11) + [bo]
    passed, reason, defer = _bqf(candles, entry_type='TREND')
    assert passed and reason == '', (
        f"TREND entries should bypass BQF. Got passed={passed}, reason={reason}"
    )


def test_ignition_momentum_fast_track_exempt():
    """Ignition/momentum fast-track (_s2_force_entry_type='BREAKOUT') → BQF exempt.

    Even a wicky low-volume breakout on the ignition path should bypass BQF,
    because the Stage 2 momentum fast-track already validates vol>=1.5x and
    price>resistance before setting force_entry_type='BREAKOUT'.
    """
    # Wicky low-volume candle that would normally be rejected
    bo = _candle(open_=1.01, high=1.20, low=0.90, close=1.05, volume=200.0)
    candles = _flat_candles(11) + [bo]
    token_data = {'name': 'TEST', '_s2_force_entry_type': 'BREAKOUT'}
    passed, reason, defer = _bqf(candles, token_data=token_data, entry_type='BREAKOUT')
    assert passed and reason == '', (
        f"Ignition fast-track should be BQF-exempt. Got passed={passed}, reason={reason}"
    )


def test_flat_base_entry_exempt():
    """Flat-base breakout (confirmed_pattern='flat_base') → BQF exempt.

    Flat-base breakouts have their own quality criteria (tight compression + prior impulse).
    Candle bodies during flat-base compression are naturally small, which would
    incorrectly trigger the body_ratio check for classic breakouts.
    """
    # Wicky low-volume candle that would normally be rejected
    bo = _candle(open_=1.01, high=1.20, low=0.90, close=1.05, volume=200.0)
    candles = _flat_candles(11) + [bo]
    token_data = {'name': 'TEST', 'confirmed_pattern': 'flat_base'}
    passed, reason, defer = _bqf(candles, token_data=token_data, entry_type='BREAKOUT')
    assert passed and reason == '', (
        f"Flat-base breakout should be BQF-exempt. Got passed={passed}, reason={reason}"
    )


def test_classic_breakout_still_filtered():
    """Classic BREAKOUT (no force, no flat_base) → BQF applies normally."""
    # Wicky low-volume breakout on a classic BREAKOUT entry (no exemption flags)
    bo = _candle(open_=1.01, high=1.20, low=0.90, close=1.05, volume=200.0)
    candles = _flat_candles(11) + [bo]
    token_data = {'name': 'TEST'}  # No _s2_force_entry_type, no confirmed_pattern
    passed, reason, defer = _bqf(candles, token_data=token_data, entry_type='BREAKOUT')
    assert not passed, (
        f"Classic BREAKOUT with wicky candle should be REJECTED by BQF. Got passed={passed}"
    )


# ─────────────────────────────────────────────────────────────
# E. Edge cases
# ─────────────────────────────────────────────────────────────

def test_insufficient_candles_passes():
    """Fewer than 2 candles → fail-open (cannot check, pass through)."""
    candles = [_candle(1.0, 1.1, 0.9, 1.05)]
    passed, reason, defer = _bqf(candles)
    assert passed, f"1 candle → should fail-open and PASS. Got passed={passed}"


def test_filter_disabled_passes():
    """enable_breakout_quality_filter=False → always pass."""
    from entry_gates import EntryGates
    eg = EntryGates.__new__(EntryGates)
    eg.config = {
        'enable_breakout_quality_filter': False,
        'bqf_body_ratio_min': 0.40,
        'bqf_close_pos_min': 0.40,
        'bqf_volume_conviction': 1.5,
        'bqf_vol_lookback': 10,
    }
    # Terrible candle — but filter is disabled
    bo = _candle(open_=1.00, high=1.50, low=0.50, close=1.01, volume=10.0)
    candles = _flat_candles(11) + [bo]
    td = {'name': 'TEST'}
    passed, reason, defer = eg._check_breakout_quality(candles, td, None, 'BREAKOUT')
    assert passed, f"Disabled filter should always pass. Got passed={passed}"


def test_genuine_breakout_passes_all_checks():
    """Genuine high-quality breakout passes all three quality checks."""
    avg_vol = 1000.0
    # 10 baseline + 1 transition + 1 strong breakout (no followup so no rejection check)
    baseline = [_candle(1.0, 1.01, 0.99, 1.0, avg_vol) for _ in range(11)]
    # body=0.12, range=0.12+0.01=0.13, body_ratio=12/13=0.92, close_pos=(1.12-0.99)/0.13=1.0
    bo = _candle(open_=1.00, high=1.13, low=0.99, close=1.12, volume=2500.0)
    candles = baseline + [bo]
    passed, reason, defer = _bqf(candles)
    assert passed, (
        f"Genuine quality breakout should PASS all checks. Got: passed={passed}, reason={reason}"
    )


# ─────────────────────────────────────────────────────────────
# Runner
# ─────────────────────────────────────────────────────────────

if __name__ == '__main__':
    tests = [
        # A. Body quality
        test_wicky_candle_body_rejected,
        test_strong_body_passes,
        test_weak_close_rejected,
        test_close_at_high_passes_close_check,
        # B. Volume conviction
        test_low_volume_breakout_rejected,
        test_high_volume_breakout_passes_volume,
        test_exactly_15x_volume_passes,
        # C. Immediate rejection guard
        test_immediate_rejection_deferred,
        test_no_rejection_candle_passes,
        test_green_followup_passes,
        # D. Non-BREAKOUT / exempt types
        test_support_entry_not_filtered,
        test_trend_entry_not_filtered,
        test_ignition_momentum_fast_track_exempt,
        test_flat_base_entry_exempt,
        test_classic_breakout_still_filtered,
        # E. Edge cases
        test_insufficient_candles_passes,
        test_filter_disabled_passes,
        test_genuine_breakout_passes_all_checks,
    ]

    passed_count = 0
    failed_count = 0
    for t in tests:
        try:
            t()
            print(f"  ✅ PASS  {t.__name__}")
            passed_count += 1
        except Exception as exc:
            print(f"  ❌ FAIL  {t.__name__}: {exc}")
            failed_count += 1

    print(f"\n{'='*60}")
    print(f"  Task #10 Results: {passed_count}/{len(tests)} passed, {failed_count} failed")
    print(f"{'='*60}")
    if failed_count:
        sys.exit(1)
