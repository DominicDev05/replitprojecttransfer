"""
tests/test_task20.py — Task #20: DT/FK Gate + Momentum Override Fix

Tests cover:
  1. DT threshold raise: age 90→120, pump 20%→30%
  2. DT volume spike bypass: criteria met but spike → PENALTY, not DEFER
  3. Strong FK (lower_low_count ≥ 4, is_falling_fast) still hard-DEFERs
  4. Borderline FK (lower_low_count == 3 OR has_higher_low) → penalty only
  5. Global momentum bypass skips FK and DT gates
  6. Stage 3 DT thresholds updated (120 min, 30%)
  7. Stage 3 FK borderline penalty accumulates in ctx_penalty
"""

import sys
import os
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def _make_ignition_engine():
    from entry_gates import IgnitionEngine, GATE_CONFIG
    cfg = dict(GATE_CONFIG)
    ie = IgnitionEngine(cfg)
    ie._check_ai_starvation = lambda: False
    ie._get_relaxed_threshold = lambda key, normal, relaxed: normal
    return ie, cfg


def _make_entry_gates():
    from entry_gates import EntryGates, GATE_CONFIG
    cfg = dict(GATE_CONFIG)
    cfg['enable_ignition_engine'] = False
    return EntryGates(cfg), cfg


def _candles(n=20, base_vol=100, last_vol_multiplier=1.0):
    """Generate n candles. last_vol_multiplier controls the final candle's volume."""
    candles = []
    for i in range(n):
        vol = base_vol * (last_vol_multiplier if i == n - 1 else 1.0)
        candles.append({
            'open': 1.0,
            'high': 1.02,
            'low': 0.99,
            'close': 1.0 + i * 0.001,
            'volume': vol,
        })
    return candles


def _falling_candles(n=10, start_price=1.0, step=-0.02):
    """Generate n descending candles."""
    candles = []
    price = start_price
    for i in range(n):
        candles.append({
            'open': price,
            'high': price * 1.005,
            'low': price * 0.99,
            'close': price,
            'volume': 100,
        })
        price += step
    return candles


class TestGateConfigThresholds(unittest.TestCase):
    """GATE_CONFIG raises DT age and pump thresholds."""

    def test_dead_token_age_threshold_raised_to_120(self):
        from entry_gates import GATE_CONFIG
        self.assertEqual(GATE_CONFIG['dead_token_age_threshold_min'], 120)

    def test_dead_token_pump_threshold_raised_to_30(self):
        from entry_gates import GATE_CONFIG
        self.assertEqual(GATE_CONFIG['dead_token_pump_threshold_pct'], 30.0)


class TestCheckDeadTokenVolumeSpike(unittest.TestCase):
    """IgnitionEngine.check_dead_token(): volume spike → PENALTY 3-tuple."""

    def setUp(self):
        self.ie, self.cfg = _make_ignition_engine()

    def _flat_candles_with_spike(self, n=20):
        """Candles with uniform low volume, then a 3× spike on the last candle.
        median of last 10 = 100; max of last 5 = 300 → 300 >= 200 → spike detected."""
        candles = []
        for i in range(n):
            vol = 300.0 if i == n - 1 else 100.0
            candles.append({
                'open': 0.001,
                'high': 0.0012,
                'low': 0.0009,
                'close': 0.001,
                'volume': vol,
            })
        return candles

    def _flat_candles_no_spike(self, n=20):
        candles = []
        for i in range(n):
            candles.append({
                'open': 0.001, 'high': 0.0012, 'low': 0.0009,
                'close': 0.001, 'volume': 100,
            })
        return candles

    def test_dt_below_threshold_no_spike_returns_defer(self):
        """Token never pumped AND no spike → DEFER (3-tuple mode='DEFER')."""
        candles = self._flat_candles_no_spike(25)
        token_data = {'name': 'FLAT'}
        result = self.ie.check_dead_token(130, candles, token_data)
        self.assertFalse(result[0])
        mode = result[2] if len(result) > 2 else 'DEFER'
        self.assertEqual(mode, 'DEFER')
        self.assertFalse(token_data.get('dt_volume_spike_bypass'))

    def test_dt_below_threshold_with_spike_returns_penalty(self):
        """Token never pumped BUT spike detected → PENALTY (3-tuple mode='PENALTY').

        Candle volumes: 19 candles at 100, last candle at 300.
        median(last 10) = 100; max(last 5) = 300 ≥ 200 → spike detected.
        """
        candles = self._flat_candles_with_spike(20)
        token_data = {'name': 'SPIKE'}
        result = self.ie.check_dead_token(130, candles, token_data)
        self.assertFalse(result[0])
        self.assertEqual(len(result), 3)
        self.assertEqual(result[2], 'PENALTY')
        self.assertTrue(token_data.get('dt_volume_spike_bypass'))

    def test_dt_passes_when_age_below_threshold(self):
        """Tokens younger than 120 min are not checked."""
        candles = self._flat_candles_no_spike(25)
        token_data = {'name': 'YOUNG'}
        result = self.ie.check_dead_token(100, candles, token_data)
        self.assertTrue(result[0])

    def test_dt_passes_when_max_gain_above_new_threshold(self):
        """Token pumped ≥30% → passes (old 20% threshold would have also passed)."""
        candles = []
        # first 15 candles: low price
        for _ in range(15):
            candles.append({'open': 1.0, 'high': 1.0, 'low': 0.98, 'close': 1.0, 'volume': 100})
        # remaining: high price (+40% from range high)
        for _ in range(10):
            candles.append({'open': 1.4, 'high': 1.4, 'low': 1.38, 'close': 1.4, 'volume': 100})
        token_data = {'name': 'PUMPED'}
        result = self.ie.check_dead_token(130, candles, token_data)
        self.assertTrue(result[0])

    def test_dt_blocks_token_between_20_and_30_pct(self):
        """Token pumped only 25% — passes old threshold but fails new 30% threshold."""
        candles = []
        for _ in range(15):
            candles.append({'open': 1.0, 'high': 1.0, 'low': 0.98, 'close': 1.0, 'volume': 100})
        for _ in range(10):
            candles.append({'open': 1.25, 'high': 1.25, 'low': 1.23, 'close': 1.25, 'volume': 100})
        token_data = {'name': 'WEAK_PUMP'}
        result = self.ie.check_dead_token(130, candles, token_data)
        self.assertFalse(result[0])
        mode = result[2] if len(result) > 2 else 'DEFER'
        self.assertIn(mode, ('DEFER', 'PENALTY'))


class TestFallingKnifeBorderlinePenalty(unittest.TestCase):
    """_check_falling_knife(): borderline → penalty; strong → DEFER."""

    def setUp(self):
        self.eg, _ = _make_entry_gates()

    def _candles_with_lower_lows(self, n_lower_lows, drop_pct=-7.0):
        """Build exactly 12 candles with the last 10 producing n_lower_lows.

        Construction: 2 stable candles to start the window, then n_lower_lows
        price steps of -2% each (which exceeds the 1% tolerance so each step
        creates a lower-low), then flat for the rest.

        Each -2% step in price produces lows[i]/lows[i-1] ≈ 0.98 < 0.99 → lower-low.
        """
        prices = []
        p = 1.0
        # First 2 stable candles in window
        prices.extend([p, p])
        # n_lower_lows decrease steps
        for _ in range(n_lower_lows):
            p *= 0.98
            prices.append(p)
        # Fill to 10 candles flat
        while len(prices) < 10:
            prices.append(p)

        candles = [
            {'open': px, 'high': px * 1.01, 'low': px * 0.99, 'close': px, 'volume': 100}
            for px in prices
        ]

        # Adjust last 5 closes for desired 5-candle price change
        if len(candles) >= 5:
            c0 = candles[-5]['close']
            c1 = c0 * (1 + drop_pct / 100)
            step = (c1 - c0) / 4
            for j in range(5):
                candles[-(5 - j)]['close'] = c0 + step * j

        # Need at least 10 candles for the gate (uses candle_data[-10:])
        return candles

    def _candles_with_higher_low_at_end(self):
        """Build 10 candles: 8 falling, then 2 higher lows at positions 7 and 8.

        lower_low_count = 7 (positions 0→1 through 6→7 all lower-lows).
        has_higher_low = True (lows[8] = 0.82*0.99 > lows[7]*1.01 = 0.80*0.99*1.01).
        price_change_pct (last 5, positions 5-9): (0.82 - 0.88) / 0.88 = -6.8% → below -5%.
        """
        prices = [1.0, 0.98, 0.96, 0.94, 0.92, 0.88, 0.84, 0.80, 0.82, 0.82]
        candles = [
            {'open': px, 'high': px * 1.01, 'low': px * 0.99, 'close': px, 'volume': 100}
            for px in prices
        ]
        return candles

    def test_strong_fk_defers(self):
        """lower_low_count ≥ 4, no higher-low → DEFER."""
        candles = self._candles_with_lower_lows(5, drop_pct=-8.0)
        token_data = {'name': 'STRONG_FK', 'token_stage': 'distribution'}
        passed, reason, should_defer = self.eg._check_falling_knife(candles, token_data)
        self.assertFalse(passed)
        self.assertTrue(should_defer)
        self.assertFalse(token_data.get('fk_borderline_penalty'))

    def test_borderline_fk_exact_threshold_gives_penalty_not_defer(self):
        """lower_low_count == 3 (the threshold) → penalty -12, no DEFER."""
        candles = self._candles_with_lower_lows(3, drop_pct=-7.0)
        token_data = {'name': 'BORDERLINE_FK', 'token_stage': 'distribution'}
        passed, reason, should_defer = self.eg._check_falling_knife(candles, token_data)
        self.assertTrue(passed)
        self.assertFalse(should_defer)
        self.assertEqual(token_data.get('fk_borderline_penalty'), 12)

    def test_fk_with_higher_low_gives_penalty_not_defer(self):
        """lower_low_count ≥ 4 BUT has_higher_low=True at last positions → penalty path."""
        candles = self._candles_with_higher_low_at_end()
        token_data = {'name': 'FK_HL', 'token_stage': 'distribution'}
        passed, reason, should_defer = self.eg._check_falling_knife(candles, token_data)
        # has_higher_low detected → penalty, not defer
        self.assertTrue(passed)
        self.assertFalse(should_defer)
        self.assertEqual(token_data.get('fk_borderline_penalty'), 12)

    def test_no_falling_knife_passes_cleanly(self):
        """Rising candles: no FK detected, no penalty."""
        candles = _candles(n=12)
        token_data = {'name': 'RISING', 'token_stage': 'breakout'}
        passed, reason, should_defer = self.eg._check_falling_knife(candles, token_data)
        self.assertTrue(passed)
        self.assertFalse(should_defer)
        self.assertFalse(token_data.get('fk_borderline_penalty'))


class TestMomentumBypassInCheckGates(unittest.TestCase):
    """evaluate() momentum bypass skips Gate 12 (FK) and Gate 13 (DT)."""

    def _make_momentum_token(self, price_chg_5m=5.0, vol_spike=3.0, age_min=150, max_gain=10.0):
        """Token that would trigger DT gate but has strong momentum.
        Uses 21 candles so the 20-candle prior baseline is always fully populated."""
        n = 21
        base_vol = 100
        candles = []
        for i in range(n):
            vol = base_vol * vol_spike if i == n - 1 else base_vol
            candles.append({'open': 1.0, 'high': 1.01, 'low': 0.99, 'close': 1.0, 'volume': vol})
        return {
            'name': 'MOMENTUM_TOKEN',
            'token_age_minutes': age_min,
            'age_hours': age_min / 60,
            'price_change_5min_pct': price_chg_5m,
            'candle_data': candles,
            'dead_token_max_gain': max_gain,
        }, candles

    def test_momentum_bypass_fires_on_high_vol_and_price(self):
        """momentum_bypass_fired=True is set when vol_ratio ≥ 2.0 AND price_5m ≥ 3%."""
        from entry_gates import EntryGates, GATE_CONFIG
        cfg = dict(GATE_CONFIG)
        cfg['enable_ignition_engine'] = False
        cfg['enable_rsi_gate'] = False
        cfg['enable_wyckoff_gate'] = False
        cfg['enable_continuation_gate'] = False
        cfg['enable_pump_speed_gate'] = False
        cfg['enable_past_pump_gate'] = False
        cfg['enable_pnd_history_gate'] = False
        cfg['enable_falling_knife_gate'] = True
        cfg['enable_dead_token_filter'] = True
        cfg['enable_live_regime_classifier'] = False
        cfg['enable_expansion_trigger'] = False
        cfg['enable_structure_state_machine'] = False
        cfg['enable_lifetime_pnd_gate'] = False
        cfg['enable_breakout_quality_filter'] = False
        eg = EntryGates(cfg)

        token_data, candles = self._make_momentum_token(price_chg_5m=5.0, vol_spike=3.0, age_min=150, max_gain=10.0)
        chart_data = {}
        eg.evaluate(token_data, chart_data)
        self.assertTrue(token_data.get('momentum_bypass_fired'))

    def test_momentum_bypass_skips_dt_defer(self):
        """When momentum bypass fires, DT gate should NOT produce a defer."""
        from entry_gates import EntryGates, GATE_CONFIG
        cfg = dict(GATE_CONFIG)
        cfg['enable_ignition_engine'] = False
        cfg['enable_rsi_gate'] = False
        cfg['enable_wyckoff_gate'] = False
        cfg['enable_continuation_gate'] = False
        cfg['enable_pump_speed_gate'] = False
        cfg['enable_past_pump_gate'] = False
        cfg['enable_pnd_history_gate'] = False
        cfg['enable_falling_knife_gate'] = True
        cfg['enable_dead_token_filter'] = True
        cfg['enable_live_regime_classifier'] = False
        cfg['enable_expansion_trigger'] = False
        cfg['enable_structure_state_machine'] = False
        cfg['enable_lifetime_pnd_gate'] = False
        cfg['enable_breakout_quality_filter'] = False
        eg = EntryGates(cfg)

        token_data, candles = self._make_momentum_token(price_chg_5m=5.0, vol_spike=3.0, age_min=150, max_gain=10.0)
        chart_data = {}
        eg.evaluate(token_data, chart_data)
        # With momentum bypass: defer_recheck should NOT be set by DT/FK
        # (it may be set by other gates, but the token should not have DEAD_TOKEN state)
        self.assertNotEqual(token_data.get('token_state'), 'DEAD_TOKEN')
        self.assertNotEqual(token_data.get('token_state'), 'FALLING_KNIFE')

    def test_no_bypass_below_vol_threshold(self):
        """vol_ratio < 2.0 → bypass does NOT fire."""
        from entry_gates import EntryGates, GATE_CONFIG
        cfg = dict(GATE_CONFIG)
        cfg['enable_ignition_engine'] = False
        cfg['enable_rsi_gate'] = False
        cfg['enable_wyckoff_gate'] = False
        cfg['enable_continuation_gate'] = False
        cfg['enable_pump_speed_gate'] = False
        cfg['enable_past_pump_gate'] = False
        cfg['enable_pnd_history_gate'] = False
        cfg['enable_falling_knife_gate'] = False
        cfg['enable_dead_token_filter'] = True
        cfg['enable_live_regime_classifier'] = False
        cfg['enable_expansion_trigger'] = False
        cfg['enable_structure_state_machine'] = False
        cfg['enable_lifetime_pnd_gate'] = False
        cfg['enable_breakout_quality_filter'] = False
        eg = EntryGates(cfg)

        token_data, candles = self._make_momentum_token(price_chg_5m=5.0, vol_spike=1.2, age_min=150, max_gain=10.0)
        chart_data = {}
        eg.evaluate(token_data, chart_data)
        self.assertFalse(token_data.get('momentum_bypass_fired', False))

    def test_no_bypass_below_price_change_threshold(self):
        """price_change_5m < 3% → bypass does NOT fire even if vol high."""
        from entry_gates import EntryGates, GATE_CONFIG
        cfg = dict(GATE_CONFIG)
        cfg['enable_ignition_engine'] = False
        cfg['enable_rsi_gate'] = False
        cfg['enable_wyckoff_gate'] = False
        cfg['enable_continuation_gate'] = False
        cfg['enable_pump_speed_gate'] = False
        cfg['enable_past_pump_gate'] = False
        cfg['enable_pnd_history_gate'] = False
        cfg['enable_falling_knife_gate'] = False
        cfg['enable_dead_token_filter'] = True
        cfg['enable_live_regime_classifier'] = False
        cfg['enable_expansion_trigger'] = False
        cfg['enable_structure_state_machine'] = False
        cfg['enable_lifetime_pnd_gate'] = False
        cfg['enable_breakout_quality_filter'] = False
        eg = EntryGates(cfg)

        token_data, candles = self._make_momentum_token(price_chg_5m=1.5, vol_spike=3.0, age_min=150, max_gain=10.0)
        chart_data = {}
        eg.evaluate(token_data, chart_data)
        self.assertFalse(token_data.get('momentum_bypass_fired', False))

    def test_momentum_bypass_non_sticky_across_cycles(self):
        """bypass=True on cycle 1, bypass=False on cycle 2 → flag is False after cycle 2."""
        from entry_gates import EntryGates, GATE_CONFIG
        cfg = dict(GATE_CONFIG)
        cfg['enable_ignition_engine'] = False
        cfg['enable_rsi_gate'] = False
        cfg['enable_wyckoff_gate'] = False
        cfg['enable_continuation_gate'] = False
        cfg['enable_pump_speed_gate'] = False
        cfg['enable_past_pump_gate'] = False
        cfg['enable_pnd_history_gate'] = False
        cfg['enable_falling_knife_gate'] = False
        cfg['enable_dead_token_filter'] = True
        cfg['enable_live_regime_classifier'] = False
        cfg['enable_expansion_trigger'] = False
        cfg['enable_structure_state_machine'] = False
        cfg['enable_lifetime_pnd_gate'] = False
        cfg['enable_breakout_quality_filter'] = False
        eg = EntryGates(cfg)

        # Cycle 1: high vol + price → bypass fires
        token_data, candles = self._make_momentum_token(price_chg_5m=5.0, vol_spike=3.0, age_min=150, max_gain=10.0)
        chart_data = {}
        eg.evaluate(token_data, chart_data)
        self.assertTrue(token_data.get('momentum_bypass_fired'))

        # Cycle 2: same token_data dict, now low vol (bypass should NOT persist)
        flat_candles = [{'open': 1.0, 'high': 1.01, 'low': 0.99, 'close': 1.0, 'volume': 100} for _ in range(21)]
        token_data['candle_data'] = flat_candles
        token_data['price_change_5min_pct'] = 0.5  # low price change
        eg.evaluate(token_data, chart_data)
        # Flag must be False — not sticky from cycle 1
        self.assertFalse(token_data.get('momentum_bypass_fired', False))


class TestStage3ThresholdUpdates(unittest.TestCase):
    """_run_stages_2_to_4(): DT penalty thresholds updated to age>120, gain<30."""

    def _run_stage3(self, age_min, max_gain, vol_spike_bypass=False):
        from entry_gates import EntryGates, GATE_CONFIG
        cfg = dict(GATE_CONFIG)
        eg = EntryGates(cfg)
        token_data = {
            'name': 'TEST',
            'token_age_minutes': age_min,
            'dead_token_max_gain': max_gain,
            'dt_volume_spike_bypass': vol_spike_bypass,
            'token_stage': 'accumulation',
            'pipeline_path': 'STRUCTURE',
            'stage_score': 15,
        }
        if vol_spike_bypass:
            token_data['s3_dead_token_penalty'] = 15
        with patch.object(eg, '_check_falling_knife', return_value=(True, '', False)):
            result = eg._run_stages_2_to_4(token_data, None, _candles(20), 'TEST', resume_from_stage=3)
        return token_data

    def test_no_penalty_at_old_threshold_age90_gain20(self):
        """Token age=95 min, max_gain=22% — old threshold would fire, new should NOT."""
        td = self._run_stage3(95, 22)
        self.assertEqual(td.get('s3_dead_token_penalty', 0), 0)

    def test_penalty_fires_at_new_threshold_age130_gain25(self):
        """Token age=130 min, max_gain=25% — new threshold fires (MILD tier -10pts)."""
        td = self._run_stage3(130, 25)
        self.assertEqual(td.get('s3_dead_token_penalty', 0), 10)

    def test_severe_penalty_age130_gain3(self):
        """SEVERE tier: age=130, max_gain=3% → -20pts."""
        td = self._run_stage3(130, 3)
        self.assertEqual(td.get('s3_dead_token_penalty', 0), 20)

    def test_moderate_penalty_age130_gain10(self):
        """MODERATE tier: age=130, max_gain=10% → -15pts."""
        td = self._run_stage3(130, 10)
        self.assertEqual(td.get('s3_dead_token_penalty', 0), 15)

    def test_vol_spike_bypass_keeps_preset_penalty(self):
        """Volume spike bypass: s3_dead_token_penalty=15 pre-set, must not be overwritten."""
        td = self._run_stage3(130, 10, vol_spike_bypass=True)
        self.assertEqual(td.get('s3_dead_token_penalty', 0), 15)


class TestStage3FKBorderlinePenalty(unittest.TestCase):
    """Stage 3 ctx_penalty includes fk_borderline_penalty when set."""

    def test_fk_borderline_penalty_accumulates_in_ctx_penalty(self):
        from entry_gates import EntryGates, GATE_CONFIG
        cfg = dict(GATE_CONFIG)
        eg = EntryGates(cfg)
        token_data = {
            'name': 'FK_BORDER',
            'token_age_minutes': 30,
            'token_stage': 'accumulation',
            'pipeline_path': 'STRUCTURE',
            'stage_score': 15,
            'fk_borderline_penalty': 12,
        }
        with patch.object(eg, '_check_falling_knife', return_value=(True, '', False)):
            eg._run_stages_2_to_4(token_data, None, _candles(20), 'FK_BORDER', resume_from_stage=3)
        ctx = token_data.get('s3_contextual_penalty', 0)
        self.assertGreaterEqual(ctx, 12)

    def test_no_fk_penalty_when_not_set(self):
        from entry_gates import EntryGates, GATE_CONFIG
        cfg = dict(GATE_CONFIG)
        eg = EntryGates(cfg)
        token_data = {
            'name': 'CLEAN',
            'token_age_minutes': 30,
            'token_stage': 'accumulation',
            'pipeline_path': 'STRUCTURE',
            'stage_score': 15,
        }
        with patch.object(eg, '_check_falling_knife', return_value=(True, '', False)):
            eg._run_stages_2_to_4(token_data, None, _candles(20), 'CLEAN', resume_from_stage=3)
        ctx = token_data.get('s3_contextual_penalty', 0)
        self.assertEqual(ctx, 0)


if __name__ == '__main__':
    import unittest
    unittest.main(verbosity=2)
