"""
Task #14 — Trade Audit System
Tests for:
  1. TradeAuditLog model is importable and has the spec-exact columns
  2. log_trade_entry() writes a row (mocked DB) and handles None candles gracefully
  3. _compute_trade_verdict() assigns WIN / BREAKEVEN / LOSS correctly
  4. Root cause tags: TREND_CONFLICT, STAGE1_MISCLASSIFICATION, PATTERN_FALSE_POSITIVE,
     BELOW_RESISTANCE_ENTRY, SETUP_LOW_QUALITY, RANDOM_LOSS (multiple simultaneous)
  5. link_trade_outcomes() uses outcome_linked_at IS NULL and sets outcome_linked_at
  6. get_hourly_trade_snippet() returns a non-empty string with resolved records
  7. Truth Layer neutral defaults when candle_data is None
  8. Bot-expectation fields (signal_tier, entry_type, bot_lifecycle_stage, etc.) captured
"""

import sys
import os
import unittest
import unittest.mock as mock
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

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
    """
    Make a mock TradeAuditLog-like object using spec-exact field names.
    Defaults: a healthy WIN scenario with no root cause triggers.
    """
    rec = MagicMock()
    rec.real_exit_roi_pct       = kwargs.get('real_exit_roi_pct', 25.0)
    rec.real_max_roi_pct        = kwargs.get('real_max_roi_pct', 30.0)
    rec.truth_trend             = kwargs.get('truth_trend', 'UPTREND')
    rec.truth_trendline_context = kwargs.get('truth_trendline_context', 'ABOVE_SUPPORT')
    rec.truth_hl_score          = kwargs.get('truth_hl_score', 3)
    rec.truth_pattern           = kwargs.get('truth_pattern', 'HIGHER_LOW_ONLY')
    rec.setup_quality_score     = kwargs.get('setup_quality_score', 60)
    rec.bot_trend_direction     = kwargs.get('bot_trend_direction', 'BULLISH')
    rec.bot_lifecycle_stage     = kwargs.get('bot_lifecycle_stage', 'stage1')
    rec.confirmed_pattern       = kwargs.get('confirmed_pattern', None)
    rec.outcome_category        = None
    rec.root_causes_json        = None
    rec.outcome_linked_at       = None
    return rec


logger_instance = DeferAuditLogger()


# ══════════════════════════════════════════════════════════════════════════════
#  1. TradeAuditLog model columns — spec-exact
# ══════════════════════════════════════════════════════════════════════════════

class TestTradeAuditLogColumns(unittest.TestCase):
    """Verify required columns are defined on TradeAuditLog in models.py."""

    REQUIRED_COLUMNS = [
        'id', 'created_at', 'token_address', 'token_name',
        'entry_price', 'age_hours', 'dexscreener_url',
        'signal_tier', 'entry_type',
        'confirmed_pattern', 'pattern_confidence',
        'bot_lifecycle_stage', 'bot_trend_direction',
        'entry_score', 'pressure_score',
        'truth_trend', 'truth_hl_score', 'truth_support_proximity',
        'truth_pattern', 'truth_trendline_context', 'setup_quality_score',
        'candles_json',
        'real_exit_roi_pct', 'real_max_roi_pct',
        'outcome_category', 'root_causes_json', 'outcome_linked_at',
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
            'address':           'ADDR1234567890ABCDEF',
            'name':              'TestToken',
            'price':             0.00012,
            'age_hours':         3.5,
            'token_stage':       'stage1',
            'trend_direction':   'BULLISH',
            'confirmed_pattern': 'BULL_FLAG',
            'pattern_confidence': 72.0,
            'pressure_score':    55.0,
            'entry_type':        'BREAKOUT',
            'entry_score':       82.0,
            'signal_tier':       'BUY',
        }
        if extra_token:
            token_data.update(extra_token)

        mock_record = MagicMock()
        mock_db     = MagicMock()
        mock_tal    = MagicMock()
        mock_tal.return_value = mock_record

        with patch.dict(sys.modules, {
            'app':    MagicMock(db=mock_db),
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
        """Bot-expectation fields are stored correctly."""
        candles = _make_candles(15, 'up')
        mock_tal, _, _ = self._call(candles)
        kwargs = mock_tal.call_args[1]
        self.assertEqual(kwargs['signal_tier'], 'BUY')
        self.assertEqual(kwargs['entry_type'], 'BREAKOUT')
        self.assertAlmostEqual(kwargs['entry_score'], 82.0, places=1)
        self.assertEqual(kwargs['bot_lifecycle_stage'], 'stage1')
        self.assertEqual(kwargs['bot_trend_direction'], 'BULLISH')
        self.assertEqual(kwargs['confirmed_pattern'], 'BULL_FLAG')
        self.assertAlmostEqual(kwargs['pattern_confidence'], 72.0, places=1)
        self.assertAlmostEqual(kwargs['pressure_score'], 55.0, places=1)

    def test_exception_does_not_propagate(self):
        """log_trade_entry must never raise — silently swallows DB errors."""
        with patch.dict(sys.modules, {
            'app':    MagicMock(db=MagicMock(**{'session.add.side_effect': RuntimeError("DB down")})),
            'models': MagicMock(),
        }):
            logger_instance.log_trade_entry({'address': 'X'}, None)


# ══════════════════════════════════════════════════════════════════════════════
#  3. _compute_trade_verdict() — outcome_category assignments
#     WIN ≥ +5%, BREAKEVEN -5% to +5%, LOSS < -5%
# ══════════════════════════════════════════════════════════════════════════════

class TestComputeTradeVerdict(unittest.TestCase):

    def _run(self, **kwargs):
        rec = _make_record(**kwargs)
        logger_instance._compute_trade_verdict(rec)
        return rec

    def test_win_at_5_pct(self):
        rec = self._run(real_exit_roi_pct=5.0)
        self.assertEqual(rec.outcome_category, 'WIN')

    def test_win_above_20_pct(self):
        rec = self._run(real_exit_roi_pct=55.0)
        self.assertEqual(rec.outcome_category, 'WIN')

    def test_breakeven_at_zero(self):
        rec = self._run(real_exit_roi_pct=0.0)
        self.assertEqual(rec.outcome_category, 'BREAKEVEN')

    def test_breakeven_at_negative_3(self):
        rec = self._run(real_exit_roi_pct=-3.0)
        self.assertEqual(rec.outcome_category, 'BREAKEVEN')

    def test_breakeven_boundary_minus_5(self):
        rec = self._run(real_exit_roi_pct=-5.0)
        self.assertEqual(rec.outcome_category, 'BREAKEVEN')

    def test_loss_below_minus_5(self):
        rec = self._run(real_exit_roi_pct=-5.1)
        self.assertEqual(rec.outcome_category, 'LOSS')

    def test_loss_heavy(self):
        rec = self._run(real_exit_roi_pct=-40.0)
        self.assertEqual(rec.outcome_category, 'LOSS')

    def test_none_roi_does_nothing(self):
        rec = _make_record()
        rec.real_exit_roi_pct = None
        logger_instance._compute_trade_verdict(rec)
        self.assertIsNone(rec.outcome_category)

    def test_win_does_not_set_root_causes(self):
        """WIN outcome_category should not populate root_causes_json."""
        rec = self._run(real_exit_roi_pct=30.0)
        self.assertIsNone(rec.root_causes_json)

    def test_breakeven_does_not_set_root_causes(self):
        """BREAKEVEN outcome_category should not populate root_causes_json."""
        rec = self._run(real_exit_roi_pct=-2.0)
        self.assertIsNone(rec.root_causes_json)


# ══════════════════════════════════════════════════════════════════════════════
#  4. Root cause assignment — spec-required tags for LOSS rows
# ══════════════════════════════════════════════════════════════════════════════

class TestRootCauseAssignment(unittest.TestCase):
    """Tests for _tag_root_causes() — requires outcome_category = 'LOSS' on the record."""

    def _run_tags(self, **kwargs):
        """Create a LOSS record and run _tag_root_causes() directly."""
        rec = _make_record(**kwargs)
        rec.outcome_category = 'LOSS'
        logger_instance._tag_root_causes(rec)
        return rec.root_causes_json

    def test_trend_conflict_requires_explicit_bullish(self):
        """Bot explicitly BULLISH + Truth DOWNTREND → TREND_CONFLICT."""
        causes = self._run_tags(
            truth_trend='DOWNTREND',
            bot_trend_direction='BULLISH',
            truth_trendline_context='NEUTRAL',
            truth_hl_score=2,
            setup_quality_score=60,
        )
        self.assertIn('TREND_CONFLICT', causes)

    def test_trend_conflict_with_uptrend_bot_value(self):
        """Bot 'UPTREND' + Truth DOWNTREND → TREND_CONFLICT."""
        causes = self._run_tags(
            truth_trend='DOWNTREND',
            bot_trend_direction='UPTREND',
            truth_trendline_context='NEUTRAL',
            truth_hl_score=2,
            setup_quality_score=60,
        )
        self.assertIn('TREND_CONFLICT', causes)

    def test_no_trend_conflict_when_bot_bearish(self):
        """No TREND_CONFLICT when bot direction was bearish — no contradiction."""
        causes = self._run_tags(
            truth_trend='DOWNTREND',
            bot_trend_direction='BEARISH',
            truth_trendline_context='NEUTRAL',
            truth_hl_score=2,
            setup_quality_score=60,
        )
        self.assertNotIn('TREND_CONFLICT', causes)

    def test_no_trend_conflict_when_bot_neutral(self):
        """No TREND_CONFLICT when bot direction was neutral — not explicitly bullish."""
        causes = self._run_tags(
            truth_trend='DOWNTREND',
            bot_trend_direction='NEUTRAL',
            truth_trendline_context='NEUTRAL',
            truth_hl_score=2,
            setup_quality_score=60,
        )
        self.assertNotIn('TREND_CONFLICT', causes)

    def test_stage1_misclassification_tagged(self):
        """stage1 lifecycle + negative truth_hl_score → STAGE1_MISCLASSIFICATION."""
        causes = self._run_tags(
            bot_lifecycle_stage='stage1',
            truth_hl_score=-3,
            truth_trend='NEUTRAL',
            truth_trendline_context='NEUTRAL',
            setup_quality_score=60,
            bot_trend_direction='NEUTRAL',
        )
        self.assertIn('STAGE1_MISCLASSIFICATION', causes)

    def test_pattern_false_positive_tagged(self):
        """Bot confirmed pattern + Truth NO_PATTERN → PATTERN_FALSE_POSITIVE."""
        causes = self._run_tags(
            confirmed_pattern='BULL_FLAG',
            truth_pattern='NO_PATTERN',
            truth_trend='NEUTRAL',
            truth_trendline_context='NEUTRAL',
            truth_hl_score=2,
            setup_quality_score=60,
            bot_trend_direction='NEUTRAL',
        )
        self.assertIn('PATTERN_FALSE_POSITIVE', causes)

    def test_below_resistance_entry_tagged(self):
        """truth_trendline_context BELOW_RESISTANCE → BELOW_RESISTANCE_ENTRY."""
        causes = self._run_tags(
            truth_trend='NEUTRAL',
            truth_trendline_context='BELOW_RESISTANCE',
            truth_hl_score=3,
            setup_quality_score=50,
            bot_trend_direction='NEUTRAL',
        )
        self.assertIn('BELOW_RESISTANCE_ENTRY', causes)

    def test_setup_low_quality_tagged(self):
        """setup_quality_score < 40 → SETUP_LOW_QUALITY."""
        causes = self._run_tags(
            truth_trend='NEUTRAL',
            truth_trendline_context='NEUTRAL',
            truth_hl_score=3,
            setup_quality_score=20,
            bot_trend_direction='NEUTRAL',
        )
        self.assertIn('SETUP_LOW_QUALITY', causes)

    def test_random_loss_when_all_checks_fine(self):
        """No other triggers + LOSS → RANDOM_LOSS (genuine market noise)."""
        causes = self._run_tags(
            truth_trend='UPTREND',
            bot_trend_direction='NEUTRAL',
            truth_trendline_context='ABOVE_SUPPORT',
            truth_hl_score=4,
            truth_pattern='HIGHER_LOW_ONLY',
            confirmed_pattern=None,
            setup_quality_score=70,
            bot_lifecycle_stage='unknown',
        )
        self.assertIn('RANDOM_LOSS', causes)

    def test_multiple_causes_simultaneously(self):
        """Multiple cause tags can apply at the same time."""
        causes = self._run_tags(
            truth_trend='DOWNTREND',
            bot_trend_direction='BULLISH',
            truth_trendline_context='BELOW_RESISTANCE',
            truth_hl_score=-2,
            bot_lifecycle_stage='stage1',
            confirmed_pattern='ASCENDING_TRIANGLE',
            truth_pattern='NO_PATTERN',
            setup_quality_score=15,
        )
        self.assertIn('TREND_CONFLICT', causes)
        self.assertIn('STAGE1_MISCLASSIFICATION', causes)
        self.assertIn('PATTERN_FALSE_POSITIVE', causes)
        self.assertIn('BELOW_RESISTANCE_ENTRY', causes)
        self.assertIn('SETUP_LOW_QUALITY', causes)
        self.assertNotIn('RANDOM_LOSS', causes)


# ══════════════════════════════════════════════════════════════════════════════
#  5. link_trade_outcomes() — uses outcome_linked_at IS NULL; sets outcome_linked_at
# ══════════════════════════════════════════════════════════════════════════════

class TestLinkTradeOutcomes(unittest.IsolatedAsyncioTestCase):

    async def test_link_trade_outcomes_no_crash_on_empty(self):
        """link_trade_outcomes silently handles empty result sets."""
        mock_db  = MagicMock()
        mock_tal = MagicMock()
        mock_tal.outcome_linked_at.is_.return_value = True
        mock_tal.token_address.isnot.return_value    = True
        mock_db.session.query.return_value.filter.return_value.all.return_value = []

        with patch.dict(sys.modules, {
            'app':    MagicMock(db=mock_db),
            'models': MagicMock(TradeAuditLog=mock_tal, ExitSignal=MagicMock()),
        }):
            await logger_instance.link_trade_outcomes()

    async def test_link_trade_outcomes_no_crash_on_exception(self):
        """link_trade_outcomes silently swallows DB errors."""
        mock_db = MagicMock()
        mock_db.session.query.side_effect = RuntimeError("DB connection lost")

        with patch.dict(sys.modules, {
            'app':    MagicMock(db=mock_db),
            'models': MagicMock(TradeAuditLog=MagicMock(), ExitSignal=MagicMock()),
        }):
            await logger_instance.link_trade_outcomes()

    def test_outcome_linked_at_field_exists_in_source(self):
        """outcome_linked_at used in link_trade_outcomes for filtering and stamping."""
        with open(os.path.join(os.path.dirname(os.path.dirname(__file__)),
                               'defer_audit_system.py')) as f:
            src = f.read()
        self.assertIn('outcome_linked_at', src)
        self.assertIn('outcome_linked_at.is_(None)', src)


# ══════════════════════════════════════════════════════════════════════════════
#  6. get_hourly_trade_snippet() — non-empty string with resolved records
# ══════════════════════════════════════════════════════════════════════════════

class _FakeCol:
    """Minimal SQLAlchemy-like column stub that supports comparison operators."""
    def __ge__(self, other): return True
    def __le__(self, other): return True
    def __gt__(self, other): return True
    def __lt__(self, other): return True
    def isnot(self, other):  return True
    def is_(self, other):    return True


class _FakeTAL:
    """Minimal TradeAuditLog class stub — comparison-safe for filter() args."""
    created_at        = _FakeCol()
    outcome_linked_at = _FakeCol()
    outcome_category  = _FakeCol()


class TestHourlyTradeSnippet(unittest.TestCase):

    def test_returns_snippet_with_resolved_records(self):
        rec1 = MagicMock(); rec1.outcome_category = 'WIN';       rec1.real_exit_roi_pct = 25.0
        rec2 = MagicMock(); rec2.outcome_category = 'LOSS';      rec2.real_exit_roi_pct = -12.0
        rec3 = MagicMock(); rec3.outcome_category = 'BREAKEVEN'; rec3.real_exit_roi_pct = 1.0

        mock_db = MagicMock()
        mock_db.session.query.return_value.filter.return_value.all.return_value = [rec1, rec2, rec3]

        with patch.dict(sys.modules, {
            'app':    MagicMock(db=mock_db),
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
            'app':    MagicMock(db=mock_db),
            'models': MagicMock(TradeAuditLog=_FakeTAL),
        }):
            snippet = logger_instance.get_hourly_trade_snippet()

        self.assertEqual(snippet, '')

    def test_returns_empty_string_on_exception(self):
        mock_db = MagicMock()
        mock_db.session.query.side_effect = RuntimeError("DB error")

        with patch.dict(sys.modules, {
            'app':    MagicMock(db=mock_db),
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
#  8. Bot-expectation fields captured from token_data
# ══════════════════════════════════════════════════════════════════════════════

class TestSignalFieldCapture(unittest.TestCase):

    def _call_with(self, token_data):
        mock_tal = MagicMock()
        mock_db  = MagicMock()
        with patch.dict(sys.modules, {
            'app':    MagicMock(db=mock_db),
            'models': MagicMock(TradeAuditLog=mock_tal),
        }):
            logger_instance.log_trade_entry(token_data, None)
        return mock_tal.call_args[1]

    def test_entry_type_captured(self):
        kwargs = self._call_with({'address': 'A', 'name': 'T', 'entry_type': 'SUPPORT'})
        self.assertEqual(kwargs['entry_type'], 'SUPPORT')

    def test_signal_tier_captured(self):
        kwargs = self._call_with({'address': 'A', 'name': 'T', 'signal_tier': 'STRONG_BUY'})
        self.assertEqual(kwargs['signal_tier'], 'STRONG_BUY')

    def test_bot_lifecycle_stage_captured(self):
        kwargs = self._call_with({'address': 'A', 'name': 'T', 'token_stage': 'stage2'})
        self.assertEqual(kwargs['bot_lifecycle_stage'], 'stage2')

    def test_bot_trend_direction_captured(self):
        kwargs = self._call_with({'address': 'A', 'name': 'T', 'trend_direction': 'BEARISH'})
        self.assertEqual(kwargs['bot_trend_direction'], 'BEARISH')

    def test_confirmed_pattern_captured(self):
        kwargs = self._call_with({
            'address': 'A', 'name': 'T',
            'confirmed_pattern': 'ASCENDING_TRIANGLE',
        })
        self.assertEqual(kwargs['confirmed_pattern'], 'ASCENDING_TRIANGLE')

    def test_pressure_score_captured(self):
        kwargs = self._call_with({
            'address': 'A', 'name': 'T',
            'pressure_score': 77.5,
        })
        self.assertAlmostEqual(kwargs['pressure_score'], 77.5, places=1)


# ══════════════════════════════════════════════════════════════════════════════
#  9. BUY hook regression: decision == 'BUY' gates log_trade_entry correctly
# ══════════════════════════════════════════════════════════════════════════════

class TestBuyHookDecisionGuard(unittest.TestCase):
    """
    Regression test: the start_bot.py hook must use `decision == 'BUY'` not
    `signal_type == 'BUY'`.  In the BUY path signal_type is set to the
    signal_category (SNIPER / HIGH_CONVICTION / EARLY_ENTRY), so checking
    `signal_type == 'BUY'` would silently skip all real trades.
    """

    def test_start_bot_uses_decision_not_signal_type(self):
        """
        Source inspection: the BUY hook condition must reference `decision`
        (or `signal_type_decision`) rather than `signal_type` for the gate.
        """
        import inspect
        src_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'start_bot.py')
        with open(src_path, 'r') as f:
            src = f.read()

        # Find the trade audit logging block
        self.assertIn('TASK #14', src,
                      "Trade audit block marker not found in start_bot.py")
        self.assertIn('log_trade_entry', src,
                      "log_trade_entry not called in start_bot.py")

        # The guard must NOT rely on signal_type == 'BUY' (signal_type = signal_category)
        import re
        # Find lines in the TASK #14 block that contain the guard condition
        block_match = re.search(
            r'TASK #14.*?log_trade_entry', src, re.DOTALL
        )
        self.assertIsNotNone(block_match,
                             "TASK #14 block with log_trade_entry not found")
        block = block_match.group(0)
        self.assertNotIn("signal_type == 'BUY'", block,
                         "Hook uses signal_type == 'BUY' which is always False "
                         "(signal_type is set to the signal_category, not 'BUY')")
        # Must instead use decision == 'BUY'
        self.assertIn("decision == 'BUY'", block,
                      "Hook must use decision == 'BUY' to correctly gate logging")

    def test_signal_type_set_to_category_in_buy_path(self):
        """
        Source inspection: confirms signal_type is assigned signal_category in BUY branch.
        This is the root cause of the regression — log hook must use decision, not signal_type.
        """
        src_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'start_bot.py')
        with open(src_path, 'r') as f:
            src = f.read()
        # signal_type = signal_category must be present in the BUY branch
        self.assertIn('signal_type = signal_category', src,
                      "signal_type is not set to signal_category — validate BUY path logic")


if __name__ == '__main__':
    unittest.main()
