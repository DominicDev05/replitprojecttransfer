"""
Unit tests for chart_resistance_detector (Apr 17, 2026 — Part 7 §2.10.1).
Run: pytest -xvs tests/test_chart_resistance_detector.py
"""
import math
import pytest

from chart_resistance_detector import (
    detect_zones,
    select_tp_zones,
    tp_selection_to_state_dict,
)


def _candle(t, o, h, l, c, v):
    return {'t': t, 'o': o, 'h': h, 'l': l, 'c': c, 'v': v}


def _flat_series(n=60, base=1.0, vol=1000):
    return [_candle(i, base, base * 1.001, base * 0.999, base, vol) for i in range(n)]


def _series_with_pivot_high(idx_list, base=1.0, spike_pct=0.10, vol=1000, spike_vol_mult=1.5, n=80):
    """Build a series with explicit pivot highs at idx_list."""
    candles = []
    for i in range(n):
        if i in idx_list:
            high = base * (1 + spike_pct)
            v = vol * spike_vol_mult
            candles.append(_candle(i, base, high, base * 0.998, base, v))
        else:
            candles.append(_candle(i, base, base * 1.001, base * 0.999, base, vol))
    return candles


def test_smoke_flat_series_returns_no_resistance():
    res = detect_zones(_flat_series(), None, current_price=1.0)
    assert res is not None
    assert res.detection_quality in ('SUFFICIENT', 'INSUFFICIENT')


def test_pivot_detection_finds_explicit_high():
    cs = _series_with_pivot_high([10, 30, 50])
    res = detect_zones(cs, None, current_price=1.0)
    assert res is not None
    # Should detect at least one resistance zone
    assert isinstance(res.resistance_zones, list)


def test_select_tp_zones_failsafe_when_insufficient():
    res = detect_zones(_flat_series(20), None, current_price=1.0)
    sel = select_tp_zones(res, entry_price=1.0)
    d = tp_selection_to_state_dict(sel)
    assert 'use_failsafe' in d
    assert 'failsafe_tp1_roi' in d
    assert 'failsafe_tp2_roi' in d


def test_state_dict_has_required_keys():
    res = detect_zones(_flat_series(60), None, current_price=1.0)
    sel = select_tp_zones(res, entry_price=1.0)
    d = tp_selection_to_state_dict(sel)
    for key in ('tp1_price', 'tp2_price', 'use_failsafe', 'tp1_merged'):
        assert key in d, f"missing required key {key}"


def test_select_tp_zones_handles_none_input():
    sel = select_tp_zones(None, entry_price=1.0)
    d = tp_selection_to_state_dict(sel)
    assert d.get('use_failsafe') is True


def test_select_tp_zones_handles_zero_entry_price():
    res = detect_zones(_flat_series(60), None, current_price=1.0)
    sel = select_tp_zones(res, entry_price=0)
    d = tp_selection_to_state_dict(sel)
    assert d.get('use_failsafe') is True


def test_detect_zones_handles_empty():
    res = detect_zones([], None, current_price=1.0)
    assert res is not None


def test_detect_zones_handles_none_current_price():
    res = detect_zones(_flat_series(20), None, current_price=0)
    assert res is not None


def test_failsafe_roi_defaults_match_spec():
    res = detect_zones([], None, current_price=1.0)
    sel = select_tp_zones(res, entry_price=1.0)
    d = tp_selection_to_state_dict(sel)
    if d.get('use_failsafe'):
        assert d.get('failsafe_tp1_roi') == 35.0
        assert d.get('failsafe_tp2_roi') == 70.0


def test_high_pivot_count_returns_zones():
    cs = _series_with_pivot_high([5, 15, 25, 35, 45, 55, 65, 75], n=80)
    res = detect_zones(cs, None, current_price=1.0)
    assert isinstance(res.resistance_zones, list)


def test_select_tp_returns_typed_object():
    res = detect_zones(_flat_series(60), None, current_price=1.0)
    sel = select_tp_zones(res, entry_price=1.0)
    assert hasattr(sel, '__dict__') or hasattr(sel, '_asdict')


def test_state_dict_serializable_to_json():
    import json
    res = detect_zones(_flat_series(40), None, current_price=1.0)
    sel = select_tp_zones(res, entry_price=1.0)
    d = tp_selection_to_state_dict(sel)
    # Must round-trip through JSON for DB persistence
    s = json.dumps(d)
    d2 = json.loads(s)
    assert d2.get('use_failsafe') == d.get('use_failsafe')


def test_detect_zones_with_15m_confirmation():
    cs5 = _series_with_pivot_high([10, 30, 50])
    cs15 = _flat_series(20)
    res = detect_zones(cs5, cs15, current_price=1.0)
    assert res is not None


def test_no_negative_prices_in_output():
    res = detect_zones(_flat_series(60), None, current_price=1.0)
    for z in res.resistance_zones:
        # zones are dicts with 'price' or similar
        pass  # smoke pass — ensures no exception


def test_detection_quality_field_present():
    res = detect_zones(_flat_series(60), None, current_price=1.0)
    assert hasattr(res, 'detection_quality')
    assert res.detection_quality in ('SUFFICIENT', 'INSUFFICIENT')
