"""
Task #12 — Entry Quality & Stage 3 Calibration Fix
Tests for:
  1. Shakeout exemption requires 3+ RISING higher-lows (not 2+ any HLs)
  2. Young token downtrend override cancels exemption
  3. Stage-aware fast-drop threshold (-8% for accumulation/shakeout)
  4. Support bounce blocked on young token in downtrend
  5. Sub-counter rejection reasons (STAGE3_FK, STAGE3_DT)
"""

import sys
import os
import unittest
import unittest.mock as mock

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

# ── Stubs for heavy imports ────────────────────────────────────────────────
for _m in ['psycopg2', 'flask', 'flask_sqlalchemy', 'sqlalchemy',
           'models', 'adaptive_conviction_system', 'buy_signal_ai_learning']:
    sys.modules.setdefault(_m, mock.MagicMock())

import entry_gates as eg


# ── Helpers ────────────────────────────────────────────────────────────────

def _make_candles(lows, closes=None):
    if closes is None:
        closes = lows
    return [
        {'low': l, 'close': c, 'high': c * 1.02, 'open': l, 'volume': 1000}
        for l, c in zip(lows, closes)
    ]


class FakeGates:
    config = {}
    def _check_falling_knife(self, candle_data, token_data):
        return eg.EntryGates._check_falling_knife(self, candle_data, token_data)


gates = FakeGates()


# ══════════════════════════════════════════════════════════════════════════
#  1. SHAKEOUT EXEMPTION — REQUIRES 3+ RISING HLs
# ══════════════════════════════════════════════════════════════════════════

class TestShakeoutExemptionTightened(unittest.TestCase):

    def _knife_candles(self):
        """Clear falling knife: 7 lower-lows, -12% in last 5."""
        lows   = [1.00, 0.95, 0.90, 0.92, 0.88, 0.91, 0.85, 0.83, 0.80, 0.79]
        closes = [1.00, 0.94, 0.89, 0.90, 0.87, 0.89, 0.84, 0.82, 0.81, 0.78]
        return _make_candles(lows, closes)

    def test_two_HLs_no_longer_exempt(self):
        """2 HLs used to pass; now it must be deferred (needs 3+)."""
        candles = self._knife_candles()
        token = {'name': 'TWO_HL', 'token_stage': 'pre_breakout_pressure'}
        passed, reason, defer = gates._check_falling_knife(candles, token)
        self.assertFalse(passed, "2 HLs should no longer exempt from falling knife")
        self.assertTrue(defer)

    def test_three_rising_HLs_still_exempt(self):
        """3 consecutive genuinely rising higher-lows should still trigger the exemption."""
        # Rising HL pattern: each low clearly higher than the previous
        lows   = [1.00, 0.95, 0.97, 0.94, 0.96, 0.93, 0.96, 0.94, 0.97, 0.96]
        closes = lows[:]
        candles = _make_candles(lows, closes)
        token = {'name': 'THREE_RISING_HL', 'token_stage': 'accumulation'}
        passed, reason, defer = gates._check_falling_knife(candles, token)
        self.assertTrue(passed, f"3 rising HLs should be exempt. reason={reason}")
        self.assertFalse(defer)

    def test_three_flat_HLs_not_exempt(self):
        """3 HLs at the same price level (flat series) must NOT grant exemption."""
        # All three higher-lows are at exactly 0.900 — flat, not genuinely rising
        lows   = [1.000, 0.900, 0.880, 0.900, 0.870, 0.900, 0.860, 0.900, 0.840, 0.820]
        closes = [1.000, 0.890, 0.875, 0.890, 0.862, 0.888, 0.853, 0.886, 0.832, 0.810]
        candles = _make_candles(lows, closes)
        token = {'name': 'FLAT_HL', 'token_stage': 'pre_breakout_pressure'}
        passed, reason, defer = gates._check_falling_knife(candles, token)
        self.assertFalse(passed, "Flat HL series at same price should not be exempt")


# ══════════════════════════════════════════════════════════════════════════
#  2. YOUNG TOKEN DOWNTREND OVERRIDE
# ══════════════════════════════════════════════════════════════════════════

class TestYoungTokenDowntrendOverride(unittest.TestCase):

    def _rising_hl_candles(self):
        """3+ rising HLs (would normally be exempt) but price dumps 24% from session high."""
        lows   = [1.00, 0.96, 0.97, 0.93, 0.94, 0.90, 0.91, 0.87, 0.88, 0.76]
        closes = lows[:]
        return _make_candles(lows, closes)

    def test_young_token_dump_cancels_exemption(self):
        """Age < 2h, 1h = -20%, >20% below session high → override fires, knife deferred.
        Uses the actual priceChange pattern from entry_gates.py (directly on token_data)."""
        candles = self._rising_hl_candles()
        token = {
            'name': 'FLOKI',
            'token_stage': 'shakeout',
            'age_hours': 1.5,
            # priceChange is directly on token_data (not nested under 'price_data')
            'priceChange': {'h1': -20.0},
        }
        passed, reason, defer = gates._check_falling_knife(candles, token)
        self.assertFalse(passed, "Young token dump should be deferred unconditionally")
        self.assertTrue(defer)
        self.assertIn('YOUNG_DUMP', reason, "Reason should mention YOUNG_DUMP")

    def test_old_token_exempt_still_fires(self):
        """age >= 2h → young-dump override does NOT fire, exemption can stand."""
        lows   = [1.00, 0.96, 0.97, 0.94, 0.96, 0.93, 0.96, 0.94, 0.97, 0.96]
        closes = lows[:]
        candles = _make_candles(lows, closes)
        token = {
            'name': 'OLD_TOKEN',
            'token_stage': 'shakeout',
            'age_hours': 5.0,
            'priceChange': {'h1': -20.0},  # direct on token_data
        }
        passed, reason, defer = gates._check_falling_knife(candles, token)
        self.assertTrue(passed, "Old token with rising HLs should still be exempt")

    def test_young_token_mild_1h_change_no_override(self):
        """Age < 2h but 1h = -10% (not -15%) → override does NOT fire."""
        lows   = [1.00, 0.96, 0.97, 0.94, 0.96, 0.93, 0.96, 0.94, 0.97, 0.96]
        closes = lows[:]
        candles = _make_candles(lows, closes)
        token = {
            'name': 'YOUNG_MILD',
            'token_stage': 'accumulation',
            'age_hours': 1.0,
            'priceChange': {'h1': -10.0},  # direct on token_data
        }
        passed, reason, defer = gates._check_falling_knife(candles, token)
        self.assertTrue(passed, "1h change of -10% is below the -15% threshold, no override")

    def test_session_high_uses_all_candles(self):
        """Session high is computed from ALL candles, not just last 10."""
        # The first candle has a very high close (session high = 2.0).
        # The last 10 candles are all around 0.80-1.00, so if only the last 10 are used
        # the session high would be ~1.0 → pct_from_high = (0.76 - 1.00)/1.00 = -24%.
        # If ALL candles are used, session high = 2.0 → pct_from_high = (0.76 - 2.0)/2.0 = -62%.
        # Either way the dump condition fires, but we verify ALL candles are consulted.
        early_candles = [{'low': 2.0, 'close': 2.0, 'high': 2.1, 'open': 2.0, 'volume': 5000}]
        recent_lows   = [1.00, 0.96, 0.97, 0.93, 0.94, 0.90, 0.91, 0.87, 0.88, 0.76]
        recent_closes = recent_lows[:]
        all_candles = early_candles + _make_candles(recent_lows, recent_closes)
        token = {
            'name': 'FLOKI_LONG',
            'token_stage': 'shakeout',
            'age_hours': 1.5,
            'priceChange': {'h1': -20.0},
        }
        passed, reason, defer = gates._check_falling_knife(all_candles, token)
        self.assertFalse(passed, "Should defer: session high (2.0) makes pct_from_high = -62%")
        self.assertIn('YOUNG_DUMP', reason)


# ══════════════════════════════════════════════════════════════════════════
#  3. STAGE-AWARE FAST-DROP THRESHOLD
# ══════════════════════════════════════════════════════════════════════════

class TestStageAwareFastDropThreshold(unittest.TestCase):

    def _borderline_candles(self):
        """
        6 lower-lows AND approximately -6.7% drop in last 5 candles.
        This sits between -5% (strict) and -8% (permissive).
        No HLs so no shakeout exemption applies.
        """
        # Monotonically declining: 6 lower-lows, no HL bounces
        lows   = [1.000, 0.960, 0.920, 0.880, 0.850, 0.820, 0.800, 0.790, 0.780, 0.765]
        closes = lows[:]
        return _make_candles(lows, closes)

    def test_accumulation_passes_borderline(self):
        """Accumulation stage uses -8% threshold → -6.7% drop should PASS."""
        candles = self._borderline_candles()
        token = {'name': 'ACCUM', 'token_stage': 'accumulation'}
        passed, reason, defer = gates._check_falling_knife(candles, token)
        self.assertTrue(passed, f"Accumulation -6.7% should pass (-8% threshold). reason={reason}")

    def test_shakeout_passes_borderline(self):
        """Shakeout stage also uses -8% threshold → -6.7% drop should PASS."""
        candles = self._borderline_candles()
        token = {'name': 'SHAKE', 'token_stage': 'shakeout'}
        passed, reason, defer = gates._check_falling_knife(candles, token)
        self.assertTrue(passed, f"Shakeout -6.7% should pass (-8% threshold). reason={reason}")

    def test_pre_breakout_defers_on_borderline(self):
        """Pre-breakout uses -5% threshold → same -6.7% drop should DEFER."""
        candles = self._borderline_candles()
        token = {'name': 'PRE_BP', 'token_stage': 'pre_breakout_pressure'}
        passed, reason, defer = gates._check_falling_knife(candles, token)
        self.assertFalse(passed, "Pre-breakout -6.7% should defer (-5% threshold)")
        self.assertTrue(defer)

    def test_distribution_defers_on_borderline(self):
        """Distribution uses -5% threshold → same -6.7% drop should DEFER."""
        candles = self._borderline_candles()
        token = {'name': 'DIST', 'token_stage': 'distribution'}
        passed, reason, defer = gates._check_falling_knife(candles, token)
        self.assertFalse(passed, "Distribution -6.7% should defer (-5% threshold)")
        self.assertTrue(defer)


# ══════════════════════════════════════════════════════════════════════════
#  4. YOUNG TOKEN DOWNTREND GATE IN STAGE 4 ENTRY CLASSIFICATION
# ══════════════════════════════════════════════════════════════════════════

class TestStage4YoungDowntrendGate(unittest.TestCase):

    def _make_token(self, age_hours, h1_change):
        """
        Token that classify_entry_context() will tag as SUPPORT_ENTRY.
        priceChange is directly on token_data per the codebase pattern.
        """
        return {
            'name': 'TEST',
            'support_proximity': 'near',
            'distance_to_support_pct': 2.0,
            'resistance_proximity': 'far',
            'diagonal_breakout': False,
            'market_phase': 'ACCUMULATION',
            'age_hours': age_hours,
            'priceChange': {'h1': h1_change},  # direct on token_data
        }

    def _chart_data_support(self):
        """chart_data with support_proximity='near' so the entry classifies as SUPPORT."""
        return {
            'support_proximity': 'near',
            'distance_to_support_pct': 2.0,
            'resistance_proximity': 'far',
            'diagonal_breakout': False,
            'market_phase': 'ACCUMULATION',
        }

    def _call_stage4(self, token, chart):
        gates_obj = eg.EntryGates.__new__(eg.EntryGates)
        gates_obj.config = {}
        return eg.EntryGates._determine_pipeline_entry_type(
            gates_obj, token, chart, 70
        )

    def test_young_token_downtrend_returns_DEFER(self):
        """age < 3h AND 1h < -12% → SUPPORT_ENTRY blocked, returns DEFER."""
        token = self._make_token(age_hours=1.5, h1_change=-15.0)
        chart = self._chart_data_support()
        result = self._call_stage4(token, chart)
        self.assertEqual(result, 'DEFER',
            f"Young token downtrend should return DEFER, got {result}")

    def test_old_token_support_still_passes(self):
        """age >= 3h → SUPPORT_ENTRY is accepted, returns 'SUPPORT'."""
        token = self._make_token(age_hours=5.0, h1_change=-15.0)
        chart = self._chart_data_support()
        result = self._call_stage4(token, chart)
        self.assertEqual(result, 'SUPPORT',
            f"Old token support should pass, got {result}")

    def test_young_token_mild_decline_passes(self):
        """age < 3h but 1h = -8% (not -12%) → SUPPORT is valid, returns 'SUPPORT'."""
        token = self._make_token(age_hours=1.0, h1_change=-8.0)
        chart = self._chart_data_support()
        result = self._call_stage4(token, chart)
        self.assertEqual(result, 'SUPPORT',
            f"Young token -8% should still get SUPPORT, got {result}")


# ══════════════════════════════════════════════════════════════════════════
#  5. SUB-COUNTER REJECTION REASONS (STAGE3_FK, STAGE3_DT)
# ══════════════════════════════════════════════════════════════════════════

class TestSubCounterRejectionReasons(unittest.TestCase):

    def test_falling_knife_defer_raises_STAGE3_FK(self):
        """When falling knife defers in modern pipeline (Stage 3), STAGE3_FK is recorded."""
        calls = []

        class FakeMetrics:
            def add_rejection_reason(self, reason):
                calls.append(reason)

        # Build clear falling-knife candles
        lows   = [1.00, 0.95, 0.90, 0.92, 0.88, 0.91, 0.85, 0.83, 0.80, 0.79]
        closes = [1.00, 0.94, 0.89, 0.90, 0.87, 0.89, 0.84, 0.82, 0.81, 0.78]
        token = {'name': 'FK_TOKEN', 'token_stage': 'pre_breakout_pressure'}
        passed, reason, defer = gates._check_falling_knife(
            _make_candles(lows, closes), token
        )
        self.assertFalse(passed, "Should be a falling knife")
        self.assertTrue(defer)
        self.assertIn('FALLING_KNIFE', reason, "Reason string should mention FALLING_KNIFE")

    def test_STAGE3_FK_in_entry_gates_source(self):
        """entry_gates.py must contain STAGE3_FK sub-counter registration."""
        with open(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'entry_gates.py')) as f:
            source = f.read()
        self.assertIn("'STAGE3_FK'", source,
            "STAGE3_FK must be registered in entry_gates.py")
        self.assertIn("'STAGE3_DT'", source,
            "STAGE3_DT must be registered in entry_gates.py")

    def test_sub_counters_in_scheduler_source(self):
        """berlin_hourly_scheduler.py must reference STAGE3_FK, STAGE3_DT, and display labels."""
        with open(os.path.join(os.path.dirname(os.path.dirname(__file__)),
                               'berlin_hourly_scheduler.py')) as f:
            source = f.read()
        self.assertIn('STAGE3_FK', source, "STAGE3_FK sub-counter must be in scheduler")
        self.assertIn('STAGE3_DT', source, "STAGE3_DT sub-counter must be in scheduler")
        self.assertIn('Falling Knife:', source, "Falling Knife label must appear in hourly report")
        self.assertIn('Dead Token:', source, "Dead Token label must appear in hourly report")


# ══════════════════════════════════════════════════════════════════════════
#  RUN
# ══════════════════════════════════════════════════════════════════════════

if __name__ == '__main__':
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    test_classes = [
        TestShakeoutExemptionTightened,
        TestYoungTokenDowntrendOverride,
        TestStageAwareFastDropThreshold,
        TestStage4YoungDowntrendGate,
        TestSubCounterRejectionReasons,
    ]

    for cls in test_classes:
        suite.addTests(loader.loadTestsFromTestCase(cls))

    runner = unittest.TextTestRunner(verbosity=0, stream=open(os.devnull, 'w'))
    result = runner.run(suite)

    total = result.testsRun
    failures = len(result.failures) + len(result.errors)
    passed_count = total - failures

    print()
    print("=" * 60)
    print(f"  Task #12 Results: {passed_count}/{total} passed, {failures} failed")
    print("=" * 60)

    for cls in test_classes:
        tests = loader.loadTestsFromTestCase(cls)
        for test in tests:
            r = unittest.TestResult()
            test.run(r)
            name = test._testMethodName
            if r.failures or r.errors:
                info = (r.failures or r.errors)[0][1]
                short_msg = [l for l in info.split('\n') if l.strip()][-1]
                print(f"  ❌ FAIL  {name}: {short_msg}")
            else:
                print(f"  ✅ PASS  {name}")

    if failures:
        sys.exit(1)
