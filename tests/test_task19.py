"""
Task #19 — Defer Diagnostic Telegram Alerts
Tests covering:
  1. _fk_sub_tags — all four FK sub-tags
  2. _dt_sub_tags — both DT sub-tags
  3. _compute_verdict appends FK/DT sub-tags into root_causes_json
  4. get_fk_sub_reason_breakdown — formatting and empty case
  5. get_lifecycle_stage_accuracy — correct/incorrect classification logic
  6. berlin_hourly_scheduler wires both new sections (source check)
"""
import os
import sys
import unittest
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_record(**kwargs):
    """Return a mock DeferAuditLog-like object."""
    r = MagicMock()
    r.id               = kwargs.get('id', 1)
    r.defer_type       = kwargs.get('defer_type', 'FK')
    r.defer_detail_json = kwargs.get('defer_detail_json', {})
    r.candles_json     = kwargs.get('candles_json', [])
    r.bot_lifecycle_stage = kwargs.get('bot_lifecycle_stage', 'breakout')
    r.truth_trend      = kwargs.get('truth_trend', 'NEUTRAL')
    r.truth_hl_score   = kwargs.get('truth_hl_score', 0)
    r.truth_pattern    = kwargs.get('truth_pattern', 'NO_PATTERN')
    r.truth_trendline_context = kwargs.get('truth_trendline_context', 'NEUTRAL')
    r.root_causes_json = kwargs.get('root_causes_json', [])
    r.simulated_max_roi = kwargs.get('simulated_max_roi', 0.0)
    r.simulated_exit_roi = kwargs.get('simulated_exit_roi', 0.0)
    r.verdict          = kwargs.get('verdict', None)
    r.token_name       = kwargs.get('token_name', 'TestToken')
    r.token_address    = kwargs.get('token_address', 'AAAA')
    r.price_at_defer   = kwargs.get('price_at_defer', 1.0)
    r.tracking_prices_json = kwargs.get('tracking_prices_json', [])
    r.verdict_detail   = kwargs.get('verdict_detail', '')
    return r


def _make_candles(closes, volumes=None):
    """Build minimal candle dicts from close + volume arrays."""
    candles = []
    for i, c in enumerate(closes):
        vol = volumes[i] if volumes else 1000.0
        candles.append({'close': c, 'low': c * 0.99, 'high': c * 1.01, 'volume': vol})
    return candles


# ---------------------------------------------------------------------------
# 1. _fk_sub_tags
# ---------------------------------------------------------------------------

class TestFkSubTags(unittest.TestCase):

    def setUp(self):
        from defer_audit_system import _fk_sub_tags
        self._tag = _fk_sub_tags

    def test_fk_not_a_knife_when_lower_low_count_le_2(self):
        rec = _make_record(defer_detail_json={'lower_low_count': 2})
        tags = self._tag(rec)
        self.assertIn('FK_NOT_A_KNIFE', tags)

    def test_fk_not_a_knife_absent_when_lower_low_count_ge_3(self):
        rec = _make_record(defer_detail_json={'lower_low_count': 4})
        tags = self._tag(rec)
        self.assertNotIn('FK_NOT_A_KNIFE', tags)

    def test_fk_shakeout_misread_when_has_higher_low_true(self):
        """Primary signal: has_higher_low=True in defer_detail_json means exemption was active."""
        rec = _make_record(defer_detail_json={'has_higher_low': True})
        tags = self._tag(rec)
        self.assertIn('FK_SHAKEOUT_MISREAD', tags)

    def test_fk_shakeout_misread_absent_when_has_higher_low_false(self):
        """has_higher_low=False in defer_detail_json means no exemption was active."""
        rec = _make_record(defer_detail_json={'has_higher_low': False})
        tags = self._tag(rec)
        self.assertNotIn('FK_SHAKEOUT_MISREAD', tags)

    def test_fk_shakeout_misread_fallback_for_accumulation_stage(self):
        """Fallback heuristic: accumulation stage when has_higher_low key is absent."""
        rec = _make_record(bot_lifecycle_stage='accumulation', defer_detail_json={})
        tags = self._tag(rec)
        self.assertIn('FK_SHAKEOUT_MISREAD', tags)

    def test_fk_shakeout_misread_fallback_for_shakeout_stage(self):
        """Fallback heuristic: shakeout stage when has_higher_low key is absent."""
        rec = _make_record(bot_lifecycle_stage='shakeout', defer_detail_json={})
        tags = self._tag(rec)
        self.assertIn('FK_SHAKEOUT_MISREAD', tags)

    def test_fk_shakeout_misread_absent_for_distribution(self):
        """distribution stage with no has_higher_low → no SHAKEOUT_MISREAD."""
        rec = _make_record(bot_lifecycle_stage='distribution', defer_detail_json={})
        tags = self._tag(rec)
        self.assertNotIn('FK_SHAKEOUT_MISREAD', tags)

    def test_fk_bullish_pattern_when_pattern_detected(self):
        rec = _make_record(truth_pattern='ASCENDING_TRIANGLE', defer_detail_json={})
        tags = self._tag(rec)
        self.assertIn('FK_BULLISH_PATTERN_PRESENT', tags)

    def test_fk_bullish_pattern_absent_when_no_pattern(self):
        rec = _make_record(truth_pattern='NO_PATTERN', defer_detail_json={})
        tags = self._tag(rec)
        self.assertNotIn('FK_BULLISH_PATTERN_PRESENT', tags)

    def test_fk_volume_accumulation_when_3_of_4_rising(self):
        # 5 candles, last 5 volumes rising 3/4 times
        candles = _make_candles([1, 2, 3, 4, 5], volumes=[100, 120, 140, 160, 180])
        rec = _make_record(candles_json=candles, defer_detail_json={})
        tags = self._tag(rec)
        self.assertIn('FK_VOLUME_ACCUMULATION', tags)

    def test_fk_volume_accumulation_absent_when_volume_flat(self):
        candles = _make_candles([1, 2, 3, 4, 5], volumes=[100, 90, 80, 70, 60])
        rec = _make_record(candles_json=candles, defer_detail_json={})
        tags = self._tag(rec)
        self.assertNotIn('FK_VOLUME_ACCUMULATION', tags)

    def test_returns_empty_list_for_bearish_record(self):
        """A record with no bullish signals → no sub-tags."""
        rec = _make_record(
            bot_lifecycle_stage='distribution',
            truth_pattern='NO_PATTERN',
            defer_detail_json={'lower_low_count': 5},
            candles_json=[],
        )
        tags = self._tag(rec)
        self.assertEqual(tags, [])


# ---------------------------------------------------------------------------
# 2. _dt_sub_tags
# ---------------------------------------------------------------------------

class TestDtSubTags(unittest.TestCase):

    def setUp(self):
        from defer_audit_system import _dt_sub_tags
        self._tag = _dt_sub_tags

    def test_dt_recovering_when_truth_trend_uptrend(self):
        rec = _make_record(truth_trend='UPTREND', truth_hl_score=0)
        tags = self._tag(rec)
        self.assertIn('DT_RECOVERING', tags)

    def test_dt_recovering_when_hl_score_positive(self):
        rec = _make_record(truth_trend='NEUTRAL', truth_hl_score=3)
        tags = self._tag(rec)
        self.assertIn('DT_RECOVERING', tags)

    def test_dt_recovering_absent_when_downtrend(self):
        rec = _make_record(truth_trend='DOWNTREND', truth_hl_score=-5)
        tags = self._tag(rec)
        self.assertNotIn('DT_RECOVERING', tags)

    def test_dt_volume_spike_when_max_vol_2x_median(self):
        # Volumes: 100, 100, 100, 100, 300 — max=300, median=100 → spike
        candles = _make_candles([1]*5, volumes=[100, 100, 100, 100, 300])
        rec = _make_record(candles_json=candles)
        tags = self._tag(rec)
        self.assertIn('DT_VOLUME_SPIKE', tags)

    def test_dt_volume_spike_absent_when_volumes_flat(self):
        candles = _make_candles([1]*5, volumes=[100, 100, 110, 90, 100])
        rec = _make_record(candles_json=candles)
        tags = self._tag(rec)
        self.assertNotIn('DT_VOLUME_SPIKE', tags)

    def test_returns_empty_for_dead_token(self):
        """A genuinely dead token (downtrend, flat volume) → no DT sub-tags."""
        candles = _make_candles([1]*5, volumes=[100]*5)
        rec = _make_record(
            truth_trend='DOWNTREND', truth_hl_score=-3,
            candles_json=candles,
        )
        tags = self._tag(rec)
        self.assertEqual(tags, [])


# ---------------------------------------------------------------------------
# 3. _compute_verdict integrates sub-tags into root_causes_json
# ---------------------------------------------------------------------------

class TestComputeVerdictSubTagIntegration(unittest.TestCase):

    def _run_verdict(self, record):
        from defer_audit_system import DeferAuditLogger
        inst = DeferAuditLogger.__new__(DeferAuditLogger)
        inst._telegram_token = ''
        inst._admin_channel  = ''
        inst._compute_verdict(record)

    def test_fk_sub_tags_added_to_winner_missed(self):
        """FK WINNER_MISSED record with accumulation stage should include FK_SHAKEOUT_MISREAD."""
        prices = [1.0, 1.1, 1.2, 1.3, 1.5, 1.8]
        tracking = [{'ts': '2025-01-01T00:00:00', 'price': p} for p in prices]
        record = _make_record(
            defer_type='FK',
            price_at_defer=1.0,
            tracking_prices_json=tracking,
            bot_lifecycle_stage='accumulation',
            truth_pattern='NO_PATTERN',
            truth_trend='NEUTRAL',
            truth_trendline_context='NEUTRAL',
            defer_detail_json={'lower_low_count': 1},
        )
        self._run_verdict(record)
        self.assertEqual(record.verdict, 'WINNER_MISSED')
        causes = record.root_causes_json or []
        self.assertIn('FK_NOT_A_KNIFE', causes)
        self.assertIn('FK_SHAKEOUT_MISREAD', causes)

    def test_dt_sub_tags_added_to_winner_missed(self):
        """DT WINNER_MISSED with uptrend truth should include DT_RECOVERING."""
        prices = [1.0, 1.2, 1.4, 1.6, 1.8, 2.2]
        tracking = [{'ts': '2025-01-01T00:00:00', 'price': p} for p in prices]
        record = _make_record(
            defer_type='DT',
            price_at_defer=1.0,
            tracking_prices_json=tracking,
            bot_lifecycle_stage='dead',
            truth_trend='UPTREND',
            truth_hl_score=5,
            truth_pattern='NO_PATTERN',
            truth_trendline_context='NEUTRAL',
            defer_detail_json={},
        )
        self._run_verdict(record)
        self.assertEqual(record.verdict, 'WINNER_MISSED')
        causes = record.root_causes_json or []
        self.assertIn('DT_RECOVERING', causes)

    def test_correct_block_has_no_sub_tags(self):
        """CORRECT_BLOCK (price crashed) should not include FK/DT sub-tags."""
        prices = [1.0, 0.95, 0.90, 0.85, 0.80, 0.70]
        tracking = [{'ts': '2025-01-01T00:00:00', 'price': p} for p in prices]
        record = _make_record(
            defer_type='FK',
            price_at_defer=1.0,
            tracking_prices_json=tracking,
            truth_trend='DOWNTREND',
            bot_lifecycle_stage='distribution',
            truth_pattern='NO_PATTERN',
            truth_trendline_context='NEUTRAL',
            defer_detail_json={'lower_low_count': 5},
        )
        self._run_verdict(record)
        self.assertEqual(record.verdict, 'CORRECT_BLOCK')
        causes = record.root_causes_json or []
        fk_tags = [c for c in causes if c.startswith('FK_') or c.startswith('DT_')]
        self.assertEqual(fk_tags, [])


# ---------------------------------------------------------------------------
# 4. get_fk_sub_reason_breakdown
# ---------------------------------------------------------------------------

class TestGetFkSubReasonBreakdown(unittest.TestCase):

    def _inst(self):
        from defer_audit_system import DeferAuditLogger
        inst = DeferAuditLogger.__new__(DeferAuditLogger)
        inst._telegram_token = ''
        inst._admin_channel  = ''
        return inst

    def _run(self, records):
        return self._inst().get_fk_sub_reason_breakdown(_records=records)

    def test_empty_when_no_missed(self):
        result = self._run([])
        self.assertEqual(result, "")

    def test_fk_block_shown_correctly(self):
        r1 = _make_record(defer_type='FK', root_causes_json=['STAGE3_FK', 'FK_SHAKEOUT_MISREAD'])
        r2 = _make_record(defer_type='FK', root_causes_json=['STAGE3_FK', 'FK_SHAKEOUT_MISREAD', 'FK_NOT_A_KNIFE'])
        result = self._run([r1, r2])
        self.assertIn('FK wrong blocks', result)
        self.assertIn('2×', result)  # SHAKEOUT_MISREAD appears twice
        self.assertIn('SHAKEOUT_MISREAD', result)
        self.assertIn('NOT_A_KNIFE', result)

    def test_dt_block_shown_correctly(self):
        r = _make_record(defer_type='DT', root_causes_json=['STAGE3_DT', 'DT_RECOVERING'])
        result = self._run([r])
        self.assertIn('DT wrong blocks', result)
        self.assertIn('RECOVERING', result)

    def test_returns_string_on_error(self):
        inst = self._inst()
        result = inst.get_fk_sub_reason_breakdown(_records=None)
        self.assertIsInstance(result, str)


# ---------------------------------------------------------------------------
# 5. get_lifecycle_stage_accuracy
# ---------------------------------------------------------------------------

class TestGetLifecycleStageAccuracy(unittest.TestCase):

    def _inst(self):
        from defer_audit_system import DeferAuditLogger
        inst = DeferAuditLogger.__new__(DeferAuditLogger)
        inst._telegram_token = ''
        inst._admin_channel  = ''
        return inst

    def _run(self, records):
        return self._inst().get_lifecycle_stage_accuracy(_records=records)

    def _make_stage_record(self, stage, max_roi, truth_trend='NEUTRAL'):
        r = MagicMock()
        r.bot_lifecycle_stage = stage
        r.simulated_max_roi   = max_roi
        r.truth_trend         = truth_trend
        r.verdict             = 'WINNER_MISSED' if max_roi >= 20 else 'CORRECT_BLOCK'
        return r

    def test_na_when_fewer_than_5_records(self):
        records = [self._make_stage_record('accumulation', 15.0, 'UPTREND') for _ in range(4)]
        result = self._run(records)
        self.assertIn('N/A', result)

    def test_accumulation_correct_when_uptrend(self):
        """Accumulation stage: correct when UPTREND (even if roi < threshold)."""
        records = [
            self._make_stage_record('accumulation', 5.0,  'UPTREND'),    # correct (uptrend)
            self._make_stage_record('accumulation', 12.0, 'UPTREND'),    # correct (uptrend + roi)
            self._make_stage_record('accumulation', 8.0,  'DOWNTREND'),  # wrong (downtrend + roi<10)
            self._make_stage_record('accumulation', 15.0, 'NEUTRAL'),    # correct (roi >= 10)
            self._make_stage_record('accumulation', 3.0,  'DOWNTREND'),  # wrong
        ]
        result = self._run(records)
        self.assertIn('Accumulation', result)
        self.assertIn('60%', result)  # 3/5 correct

    def test_distribution_correct_when_downtrend_or_flat(self):
        """Distribution: correct when DOWNTREND OR roi < 10."""
        records = [
            self._make_stage_record('distribution', 5.0,  'NEUTRAL'),    # correct (roi < 10)
            self._make_stage_record('distribution', 3.0,  'DOWNTREND'),  # correct (downtrend + roi<10)
            self._make_stage_record('distribution', 25.0, 'UPTREND'),    # wrong (uptrend + roi>=10)
            self._make_stage_record('distribution', 1.0,  'NEUTRAL'),    # correct (roi < 10)
            self._make_stage_record('distribution', -5.0, 'DOWNTREND'),  # correct (downtrend + roi<10)
        ]
        result = self._run(records)
        self.assertIn('Distribution', result)
        self.assertIn('80%', result)  # 4/5 correct

    def test_warning_flag_when_below_50_pct(self):
        """Breakout stage needs BOTH uptrend AND roi >= 20 — so wrong unless both met."""
        records = [
            self._make_stage_record('breakout', 15.0, 'UPTREND'),    # wrong: roi < 20
            self._make_stage_record('breakout', 5.0,  'DOWNTREND'),  # wrong: downtrend + roi<20
            self._make_stage_record('breakout', 8.0,  'NEUTRAL'),    # wrong: neutral + roi<20
            self._make_stage_record('breakout', 10.0, 'DOWNTREND'),  # wrong
            self._make_stage_record('breakout', 25.0, 'UPTREND'),    # correct: uptrend + roi>=20
        ]
        result = self._run(records)
        self.assertIn('⚠️', result)  # 1/5 = 20% < 50

    def test_unknown_stage_excluded(self):
        """Unknown stages should not appear in the output."""
        records = [self._make_stage_record('unknown_xyz', 20.0, 'UPTREND') for _ in range(10)]
        result = self._run(records)
        self.assertIn('N/A', result)

    def test_returns_string_on_error(self):
        inst = self._inst()
        result = inst.get_lifecycle_stage_accuracy(_records=None)
        self.assertIsInstance(result, str)


# ---------------------------------------------------------------------------
# 6. berlin_hourly_scheduler wiring (source-level checks)
# ---------------------------------------------------------------------------

class TestBerlinSchedulerWiringTask19(unittest.TestCase):

    def setUp(self):
        with open('berlin_hourly_scheduler.py') as f:
            self.src = f.read()

    def test_fk_sub_reason_breakdown_wired(self):
        self.assertIn('get_fk_sub_reason_breakdown', self.src)

    def test_lifecycle_stage_accuracy_wired(self):
        self.assertIn('get_lifecycle_stage_accuracy', self.src)

    def test_task19_label_present(self):
        self.assertIn('Task #19', self.src)


if __name__ == '__main__':
    unittest.main()
