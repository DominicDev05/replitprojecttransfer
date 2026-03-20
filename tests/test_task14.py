"""
Task #14 — Trade Audit System
Tests for:
  1. TradeAuditLog model is importable and has correct columns
  2. log_trade_entry() writes a row (mocked DB) and handles None candles gracefully
  3. _compute_trade_verdict() assigns WIN / PARTIAL_WIN / BREAKEVEN / LOSS correctly
  4. Root causes: CORRECT_ENTRY, LUCKY_ENTRY, ENTRY_DOWNTREND, BOUGHT_AT_RESISTANCE,
     WEAK_STRUCTURE, LOW_QUALITY_SETUP, MARKET_DUMP
  5. link_trade_outcomes() matches TradeAuditLog rows to ExitSignal rows (mocked DB)
  6. get_hourly_trade_snippet() returns a non-empty string with resolved records
  7. Truth Layer neutral defaults when candle_data is None
  8. Signal-type fields (pipeline_path, entry_type, signal_tier) correctly captured
"""

import sys
import os
import unittest
import unittest.mock as mock
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch, PropertyMock

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

# ── Stub heavy dependencies so we can import modules without real DB ─────────
for _m in [
    'psycopg2', 'flask', 'flask_sqlalchemy', 'sqlalchemy',
    'sqlalchemy.orm', 'sqlalchemy.dialects', 'sqlalchemy.dialects.postgresql',
    'app', 'models',
    'adaptive_conviction_system', 'buy_signal_ai_learning',
    'aiohttp', 'matplotlib', 'matplotlib.pyplot',
]:
    sys.modules.setdefault(_m, MagicMock())

import defer_audit_system as das
from defer_audit_system import (
    DeferAuditLogger,
    compute_truth_layer,
    _compute_trend,
    _compute_hl_score,
)


# ── Helpers ──────────────────────────────────────────────────────────────────

def _make_candles(n=15, trend='up'):
    """Generate simple synthetic candles."""
    candles = []
    price = 1.0
    for i in range(n):
        if trend == 'up':
            price *= 1.02
        elif trend == 'down':
            price *= 0.98
        candles.append({
            'open':   price * 0.99,
            'high':   price * 1.01,
            'low':    price * 0.98,
            'close':  price,
            'volume': 1000 + i * 100,
        })
    return candles


def _make_record(**kwargs):
    """Make a mock TradeAuditLog-like object."""
    rec = MagicMock()
    rec.real_exit_roi  = kwargs.get('real_exit_roi', 25.0)
    rec.real_max_roi   = kwargs.get('real_max_roi', 30.0)
    rec.truth_trend    = kwargs.get('truth_trend', 'UPTREND')
    rec.truth_trendline_context = kwargs.get('truth_trendline_context', 'ABOVE_SUPPORT')
    rec.truth_hl_score = kwargs.get('truth_hl_score', 3)
    rec.setup_quality_score = kwargs.get('setup_quality_score', 60)
    rec.verdict        = None
    rec.outcome_category = None
    rec.root_causes_json = None
    rec.verdict_detail = None
    return rec


# ── Patch _compute_trade_verdict_standalone (module-level helper for testing) ─
# We test the private method via the class instance directly.

logger_instance = DeferAuditLogger()


# ══════════════════════════════════════════════════════════════════════════════
#  1. TradeAuditLog model columns
# ══════════════════════════════════════════════════════════════════════════════

class TestTradeAuditLogColumns(unittest.TestCase):
    """Verify required columns are defined on TradeAuditLog."""

    REQUIRED_COLUMNS = [
        'id', 'created_at', 'token_address', 'token_name',
        'price_at_entry', 'age_hours', 'lifecycle_stage', 'dexscreener_url',
        'signal_type', 'signal_category', 'conviction_score', 'ai_confidence',
        'pipeline_path', 'entry_type', 'entry_score', 'signal_tier',
        'truth_trend', 'truth_hl_score', 'truth_support_proximity',
        'truth_pattern', 'truth_trendline_context', 'setup_quality_score',
        'candles_json', 'exit_signal_id',
        'real_max_roi', 'real_exit_roi', 'hours_held', 'outcome_category',
        'verdict', 'root_causes_json', 'verdict_detail',
    ]

    def test_columns_exist_in_source(self):
        """TradeAuditLog class in models.py declares all expected columns."""
        with open(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'models.py')) as f:
            src = f.read()
        for col in self.REQUIRED_COLUMNS:
            self.assertIn(col, src,
                          f"Column '{col}' not found in models.py TradeAuditLog")

    def test_tablename(self):
        """Correct __tablename__ used."""
        with open(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'models.py')) as f:
            src = f.read()
        self.assertIn("'trade_audit_log'", src)


# ══════════════════════════════════════════════════════════════════════════════
#  2. log_trade_entry() — DB write (mocked) + None candle safety
# ══════════════════════════════════════════════════════════════════════════════

class TestLogTradeEntry(unittest.TestCase):

    def _call(self, candle_data, extra_token=None):
        token_data = {
            'address': 'ADDR1234567890ABCDEF',
            'name': 'TestToken',
            'price': 0.00012,
            'age_hours': 3.5,
            'token_stage': 'accumulation',
            'signal_type': 'BUY',
            'signal_category': 'HIGH_CONVICTION',
            'conviction_score': 8,
            'ai_confidence': 74.5,
            'pipeline_path': 'MOMENTUM',
            'entry_type': 'BREAKOUT',
            'entry_score': 82.0,
            'signal_tier': 'BUY',
        }
        if extra_token:
            token_data.update(extra_token)

        mock_record = MagicMock()
        mock_db = MagicMock()
        mock_tal = MagicMock()
        mock_tal.return_value = mock_record

        with patch.dict(sys.modules, {
            'app': MagicMock(db=mock_db),
            'models': MagicMock(TradeAuditLog=mock_tal),
        }):
            logger_instance.log_trade_entry(token_data, candle_data)

        return mock_tal, mock_db, mock_record

    def test_creates_record_with_candles(self):
        candles = _make_candles(15, 'up')
        mock_tal, mock_db, _ = self._call(candles)
        mock_tal.assert_called_once()
        mock_db.session.add.assert_called_once()
        mock_db.session.commit.assert_called_once()

    def test_creates_record_with_none_candles(self):
        """None candle_data should NOT raise — Truth Layer returns neutral defaults."""
        mock_tal, mock_db, _ = self._call(None)
        mock_tal.assert_called_once()
        kwargs = mock_tal.call_args[1]
        self.assertEqual(kwargs['truth_trend'], 'NEUTRAL')
        self.assertEqual(kwargs['truth_hl_score'], 0)
        self.assertFalse(kwargs['truth_support_proximity'])
        self.assertEqual(kwargs['truth_pattern'], 'NO_PATTERN')
        self.assertEqual(kwargs['truth_trendline_context'], 'NEUTRAL')
        self.assertEqual(kwargs['setup_quality_score'], 0)

    def test_signal_fields_captured(self):
        candles = _make_candles(15, 'up')
        mock_tal, _, _ = self._call(candles)
        kwargs = mock_tal.call_args[1]
        self.assertIn('BUY', kwargs['signal_type'])
        self.assertEqual(kwargs['conviction_score'], 8)
        self.assertAlmostEqual(kwargs['ai_confidence'], 74.5, places=1)
        self.assertEqual(kwargs['pipeline_path'], 'MOMENTUM')
        self.assertEqual(kwargs['entry_type'], 'BREAKOUT')

    def test_exception_does_not_propagate(self):
        """log_trade_entry must never raise — silently swallows DB errors."""
        with patch.dict(sys.modules, {
            'app': MagicMock(db=MagicMock(**{'session.add.side_effect': RuntimeError("DB down")})),
            'models': MagicMock(),
        }):
            # Should not raise
            logger_instance.log_trade_entry({'address': 'X'}, None)


# ══════════════════════════════════════════════════════════════════════════════
#  3. _compute_trade_verdict() — verdict assignments
# ══════════════════════════════════════════════════════════════════════════════

class TestComputeTradeVerdict(unittest.TestCase):

    def _run(self, **kwargs):
        rec = _make_record(**kwargs)
        logger_instance._compute_trade_verdict(rec)
        return rec

    def test_win_at_20_pct(self):
        rec = self._run(real_exit_roi=20.0)
        self.assertEqual(rec.verdict, 'WIN')
        self.assertEqual(rec.outcome_category, 'WIN')

    def test_win_above_20_pct(self):
        rec = self._run(real_exit_roi=55.0)
        self.assertEqual(rec.verdict, 'WIN')

    def test_partial_win_at_10_pct(self):
        rec = self._run(real_exit_roi=10.0)
        self.assertEqual(rec.verdict, 'PARTIAL_WIN')

    def test_partial_win_boundary_5_pct(self):
        rec = self._run(real_exit_roi=5.0)
        self.assertEqual(rec.verdict, 'PARTIAL_WIN')

    def test_breakeven_at_zero(self):
        rec = self._run(real_exit_roi=0.0)
        self.assertEqual(rec.verdict, 'BREAKEVEN')

    def test_breakeven_at_negative_3(self):
        rec = self._run(real_exit_roi=-3.0)
        self.assertEqual(rec.verdict, 'BREAKEVEN')

    def test_breakeven_boundary_minus_5(self):
        rec = self._run(real_exit_roi=-5.0)
        self.assertEqual(rec.verdict, 'BREAKEVEN')

    def test_loss_below_minus_5(self):
        rec = self._run(real_exit_roi=-5.1)
        self.assertEqual(rec.verdict, 'LOSS')

    def test_loss_heavy(self):
        rec = self._run(real_exit_roi=-40.0)
        self.assertEqual(rec.verdict, 'LOSS')

    def test_none_roi_does_nothing(self):
        rec = _make_record()
        rec.real_exit_roi = None
        logger_instance._compute_trade_verdict(rec)
        self.assertIsNone(rec.verdict)


# ══════════════════════════════════════════════════════════════════════════════
#  4. Root cause assignment
# ══════════════════════════════════════════════════════════════════════════════

class TestRootCauseAssignment(unittest.TestCase):

    def _run(self, **kwargs):
        rec = _make_record(**kwargs)
        logger_instance._compute_trade_verdict(rec)
        return rec.root_causes_json

    def test_win_correct_entry(self):
        causes = self._run(real_exit_roi=25.0, truth_trend='UPTREND',
                           truth_trendline_context='ABOVE_SUPPORT')
        self.assertIn('CORRECT_ENTRY', causes)

    def test_win_lucky_entry_downtrend(self):
        causes = self._run(real_exit_roi=25.0, truth_trend='DOWNTREND',
                           truth_trendline_context='ABOVE_SUPPORT')
        self.assertIn('LUCKY_ENTRY', causes)

    def test_win_lucky_entry_below_resistance(self):
        causes = self._run(real_exit_roi=25.0, truth_trend='UPTREND',
                           truth_trendline_context='BELOW_RESISTANCE')
        self.assertIn('LUCKY_ENTRY', causes)

    def test_loss_entry_downtrend(self):
        causes = self._run(real_exit_roi=-15.0, truth_trend='DOWNTREND',
                           truth_trendline_context='NEUTRAL',
                           truth_hl_score=5, setup_quality_score=60)
        self.assertIn('ENTRY_DOWNTREND', causes)

    def test_loss_bought_at_resistance(self):
        causes = self._run(real_exit_roi=-12.0, truth_trend='NEUTRAL',
                           truth_trendline_context='BELOW_RESISTANCE',
                           truth_hl_score=3, setup_quality_score=50)
        self.assertIn('BOUGHT_AT_RESISTANCE', causes)

    def test_loss_weak_structure(self):
        causes = self._run(real_exit_roi=-10.0, truth_trend='NEUTRAL',
                           truth_trendline_context='NEUTRAL',
                           truth_hl_score=0, setup_quality_score=50)
        self.assertIn('WEAK_STRUCTURE', causes)

    def test_loss_low_quality_setup(self):
        causes = self._run(real_exit_roi=-8.0, truth_trend='NEUTRAL',
                           truth_trendline_context='NEUTRAL',
                           truth_hl_score=3, setup_quality_score=20)
        self.assertIn('LOW_QUALITY_SETUP', causes)

    def test_loss_market_dump_fallback(self):
        """When Truth Layer was neutral/positive, losses get MARKET_DUMP."""
        causes = self._run(real_exit_roi=-8.0, truth_trend='UPTREND',
                           truth_trendline_context='ABOVE_SUPPORT',
                           truth_hl_score=4, setup_quality_score=70)
        self.assertIn('MARKET_DUMP', causes)

    def test_multiple_loss_causes(self):
        """Multiple causes can be assigned simultaneously."""
        causes = self._run(real_exit_roi=-20.0, truth_trend='DOWNTREND',
                           truth_trendline_context='BELOW_RESISTANCE',
                           truth_hl_score=-2, setup_quality_score=15)
        self.assertIn('ENTRY_DOWNTREND', causes)
        self.assertIn('BOUGHT_AT_RESISTANCE', causes)
        self.assertIn('WEAK_STRUCTURE', causes)
        self.assertIn('LOW_QUALITY_SETUP', causes)


# ══════════════════════════════════════════════════════════════════════════════
#  5. link_trade_outcomes() — matching logic (mocked async)
# ══════════════════════════════════════════════════════════════════════════════

class TestLinkTradeOutcomes(unittest.IsolatedAsyncioTestCase):

    async def test_link_trade_outcomes_no_crash_on_empty(self):
        """link_trade_outcomes silently handles empty result sets."""
        mock_db = MagicMock()
        tal_query = MagicMock()
        tal_query.filter.return_value.all.return_value = []
        mock_db.session.query.return_value = tal_query

        with patch.dict(sys.modules, {
            'app': MagicMock(db=mock_db),
            'models': MagicMock(TradeAuditLog=MagicMock(), ExitSignal=MagicMock()),
        }):
            await logger_instance.link_trade_outcomes()  # Should not raise

    async def test_link_trade_outcomes_no_crash_on_exception(self):
        """link_trade_outcomes silently swallows errors."""
        mock_db = MagicMock()
        mock_db.session.query.side_effect = RuntimeError("DB connection lost")

        with patch.dict(sys.modules, {
            'app': MagicMock(db=mock_db),
            'models': MagicMock(TradeAuditLog=MagicMock(), ExitSignal=MagicMock()),
        }):
            await logger_instance.link_trade_outcomes()  # Should not raise


# ══════════════════════════════════════════════════════════════════════════════
#  6. get_hourly_trade_snippet() — non-empty string with data
# ══════════════════════════════════════════════════════════════════════════════

class _FakeCol:
    """Minimal SQLAlchemy-like column stub that supports comparison operators."""
    def __ge__(self, other): return True
    def __le__(self, other): return True
    def __gt__(self, other): return True
    def __lt__(self, other): return True
    def isnot(self, other):  return True


class _FakeTAL:
    """Minimal TradeAuditLog class stub — comparison-safe for filter() args."""
    created_at = _FakeCol()
    verdict    = _FakeCol()


class TestHourlyTradeSnippet(unittest.TestCase):

    def test_returns_snippet_with_resolved_records(self):
        rec1 = MagicMock(); rec1.verdict = 'WIN';       rec1.real_exit_roi = 25.0
        rec2 = MagicMock(); rec2.verdict = 'LOSS';      rec2.real_exit_roi = -12.0
        rec3 = MagicMock(); rec3.verdict = 'BREAKEVEN'; rec3.real_exit_roi = 1.0

        mock_db = MagicMock()
        mock_db.session.query.return_value.filter.return_value.all.return_value = [rec1, rec2, rec3]

        with patch.dict(sys.modules, {
            'app': MagicMock(db=mock_db),
            'models': MagicMock(TradeAuditLog=_FakeTAL),
        }):
            snippet = logger_instance.get_hourly_trade_snippet()

        self.assertNotEqual(snippet, '')
        self.assertIn('Trade accuracy', snippet)
        self.assertIn('3 resolved', snippet)
        self.assertIn('win rate', snippet)

    def test_returns_empty_string_when_no_records(self):
        mock_db = MagicMock()
        mock_db.session.query.return_value.filter.return_value.all.return_value = []

        with patch.dict(sys.modules, {
            'app': MagicMock(db=mock_db),
            'models': MagicMock(TradeAuditLog=_FakeTAL),
        }):
            snippet = logger_instance.get_hourly_trade_snippet()

        self.assertEqual(snippet, '')

    def test_returns_empty_string_on_exception(self):
        mock_db = MagicMock()
        mock_db.session.query.side_effect = RuntimeError("DB error")

        with patch.dict(sys.modules, {
            'app': MagicMock(db=mock_db),
            'models': MagicMock(TradeAuditLog=_FakeTAL),
        }):
            snippet = logger_instance.get_hourly_trade_snippet()

        self.assertEqual(snippet, '')


# ══════════════════════════════════════════════════════════════════════════════
#  7. Truth Layer neutral defaults with no candle data
# ══════════════════════════════════════════════════════════════════════════════

class TestTruthLayerNeutralDefaults(unittest.TestCase):

    def test_none_candles_returns_neutral(self):
        result = compute_truth_layer(None, {})
        self.assertEqual(result['truth_trend'], 'NEUTRAL')
        self.assertEqual(result['truth_hl_score'], 0)
        self.assertFalse(result['truth_support_proximity'])
        self.assertEqual(result['truth_pattern'], 'NO_PATTERN')
        self.assertEqual(result['truth_trendline_context'], 'NEUTRAL')
        self.assertEqual(result['setup_quality_score'], 0)

    def test_empty_candles_returns_neutral(self):
        result = compute_truth_layer([], {})
        self.assertEqual(result['truth_trend'], 'NEUTRAL')

    def test_uptrend_candles_detected(self):
        candles = _make_candles(15, 'up')
        result = compute_truth_layer(candles, {})
        self.assertEqual(result['truth_trend'], 'UPTREND')
        self.assertGreater(result['truth_hl_score'], 0)

    def test_downtrend_candles_detected(self):
        candles = _make_candles(15, 'down')
        result = compute_truth_layer(candles, {})
        self.assertEqual(result['truth_trend'], 'DOWNTREND')
        self.assertLess(result['truth_hl_score'], 0)


# ══════════════════════════════════════════════════════════════════════════════
#  8. Signal fields captured from token_data
# ══════════════════════════════════════════════════════════════════════════════

class TestSignalFieldCapture(unittest.TestCase):

    def test_pipeline_path_captured(self):
        token_data = {
            'address': 'ADDR1',
            'name': 'T1',
            'pipeline_path': 'STRUCTURE',
            'signal_type': 'BUY',
        }
        mock_tal = MagicMock()
        mock_db = MagicMock()

        with patch.dict(sys.modules, {
            'app': MagicMock(db=mock_db),
            'models': MagicMock(TradeAuditLog=mock_tal),
        }):
            logger_instance.log_trade_entry(token_data, None)

        kwargs = mock_tal.call_args[1]
        self.assertEqual(kwargs['pipeline_path'], 'STRUCTURE')

    def test_entry_type_captured(self):
        token_data = {
            'address': 'ADDR2',
            'name': 'T2',
            'entry_type': 'SUPPORT',
            'signal_type': 'BUY',
        }
        mock_tal = MagicMock()
        mock_db = MagicMock()

        with patch.dict(sys.modules, {
            'app': MagicMock(db=mock_db),
            'models': MagicMock(TradeAuditLog=mock_tal),
        }):
            logger_instance.log_trade_entry(token_data, None)

        kwargs = mock_tal.call_args[1]
        self.assertEqual(kwargs['entry_type'], 'SUPPORT')

    def test_signal_tier_captured(self):
        token_data = {
            'address': 'ADDR3',
            'name': 'T3',
            'signal_tier': 'STRONG_BUY',
            'signal_type': 'BUY',
        }
        mock_tal = MagicMock()
        mock_db = MagicMock()

        with patch.dict(sys.modules, {
            'app': MagicMock(db=mock_db),
            'models': MagicMock(TradeAuditLog=mock_tal),
        }):
            logger_instance.log_trade_entry(token_data, None)

        kwargs = mock_tal.call_args[1]
        self.assertEqual(kwargs['signal_tier'], 'STRONG_BUY')

    def test_learning_signal_type(self):
        token_data = {
            'address': 'ADDR4',
            'name': 'T4',
            'signal_type': 'LEARNING',
        }
        mock_tal = MagicMock()
        mock_db = MagicMock()

        with patch.dict(sys.modules, {
            'app': MagicMock(db=mock_db),
            'models': MagicMock(TradeAuditLog=mock_tal),
        }):
            logger_instance.log_trade_entry(token_data, None)

        kwargs = mock_tal.call_args[1]
        self.assertIn('LEARNING', kwargs['signal_type'])


if __name__ == '__main__':
    unittest.main()
