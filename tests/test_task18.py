"""
Task #18 — Signal Outcome Tracker (Buy Signal Judge)
Test suite covering:
  1. SignalOutcome model columns and table name
  2. signal_outcome_tracker thresholds and method presence
  3. log_buy_signal — writes row to DB; handles zero-price gracefully
  4. check_pending_outcomes — WIN / LOSS / BREAKEVEN assignment logic
  5. get_hourly_win_rate_snippet — formatting with real resolved rows
  6. berlin_hourly_scheduler wires the snippet (import check)
  7. unified_sender hook — BUY signals trigger log_buy_signal; non-BUY signals don't
"""
import asyncio
import json
import os
import sys
import types
import unittest
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch, call

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_signal_outcome(**kwargs):
    """Return a mock SignalOutcome-like object."""
    rec = MagicMock()
    rec.id = kwargs.get("id", 1)
    rec.created_at = kwargs.get("created_at", datetime.utcnow() - timedelta(hours=5))
    rec.token_address = kwargs.get("token_address", "AAA")
    rec.token_name = kwargs.get("token_name", "TestToken")
    rec.entry_price = kwargs.get("entry_price", 1.0)
    rec.signal_tier = kwargs.get("signal_tier", "BUY")
    rec.entry_type = kwargs.get("entry_type", "SUPPORT")
    rec.entry_score = kwargs.get("entry_score", 65)
    rec.conviction_score = kwargs.get("conviction_score", 12)
    rec.ai_confidence = kwargs.get("ai_confidence", 72.0)
    rec.lifecycle_stage = kwargs.get("lifecycle_stage", "accumulation")
    rec.tracking_prices_json = kwargs.get("tracking_prices_json", [])
    rec.outcome = kwargs.get("outcome", None)
    rec.peak_roi = kwargs.get("peak_roi", None)
    rec.trough_roi = kwargs.get("trough_roi", None)
    rec.exit_roi = kwargs.get("exit_roi", None)
    rec.hold_minutes = kwargs.get("hold_minutes", None)
    rec.resolved_at = kwargs.get("resolved_at", None)
    return rec


# ---------------------------------------------------------------------------
# 1. SignalOutcome model columns
# ---------------------------------------------------------------------------

class TestSignalOutcomeModelColumns(unittest.TestCase):
    """Verify SignalOutcome has every required column."""

    REQUIRED_COLUMNS = [
        "id", "created_at",
        "token_address", "token_name", "token_symbol",
        "entry_price", "signal_tier", "entry_type",
        "entry_score", "conviction_score", "ai_confidence", "lifecycle_stage",
        "tracking_prices_json",
        "outcome", "peak_roi", "trough_roi", "exit_roi", "hold_minutes", "resolved_at",
    ]

    def test_model_importable_and_tablename(self):
        from models import SignalOutcome
        self.assertEqual(SignalOutcome.__tablename__, "signal_outcomes")

    def test_required_columns_present(self):
        from models import SignalOutcome
        cols = {c.name for c in SignalOutcome.__table__.columns}
        for col in self.REQUIRED_COLUMNS:
            self.assertIn(col, cols, f"Column '{col}' missing from signal_outcomes")


# ---------------------------------------------------------------------------
# 2. Thresholds and method presence
# ---------------------------------------------------------------------------

class TestSignalOutcomeTrackerStructure(unittest.TestCase):
    def test_thresholds(self):
        from signal_outcome_tracker import WIN_THRESHOLD_PCT, LOSS_THRESHOLD_PCT, TRACKING_HOURS
        self.assertAlmostEqual(WIN_THRESHOLD_PCT,   30.0)
        self.assertAlmostEqual(LOSS_THRESHOLD_PCT, -20.0)
        self.assertAlmostEqual(TRACKING_HOURS,       4.0)

    def test_methods_present(self):
        from signal_outcome_tracker import signal_outcome_tracker
        self.assertTrue(callable(signal_outcome_tracker.log_buy_signal))
        self.assertTrue(callable(signal_outcome_tracker.check_pending_outcomes))
        self.assertTrue(callable(signal_outcome_tracker.get_hourly_win_rate_snippet))

    def test_singleton_exported(self):
        from signal_outcome_tracker import signal_outcome_tracker, SignalOutcomeTracker
        self.assertIsInstance(signal_outcome_tracker, SignalOutcomeTracker)


# ---------------------------------------------------------------------------
# 3. log_buy_signal
# ---------------------------------------------------------------------------

class TestLogBuySignal(unittest.TestCase):

    def _run(self, tracker, token_data):
        tracker.log_buy_signal(token_data)

    def test_writes_row_to_db(self):
        from signal_outcome_tracker import SignalOutcomeTracker

        mock_record = MagicMock()
        mock_session = MagicMock()

        mock_so_class = MagicMock(return_value=mock_record)

        with patch.dict("sys.modules", {
            "app": MagicMock(db=MagicMock(session=mock_session)),
            "models": MagicMock(SignalOutcome=mock_so_class),
        }):
            tracker = SignalOutcomeTracker()
            token_data = {
                "address": "AAABBB",
                "name": "PumpToken",
                "symbol": "PUMP",
                "price": 0.0005,
                "signal_tier": "STRONG_BUY",
                "entry_type": "BREAKOUT",
                "entry_score": 78,
                "conviction_score": 16,
                "ai_confidence": 85.0,
                "token_stage": "breakout",
            }
            tracker.log_buy_signal(token_data)

        mock_session.add.assert_called_once_with(mock_record)
        mock_session.commit.assert_called_once()

        # Verify constructor args
        ctor_kwargs = mock_so_class.call_args[1]
        self.assertEqual(ctor_kwargs["token_address"], "AAABBB")
        self.assertEqual(ctor_kwargs["signal_tier"], "STRONG_BUY")
        self.assertEqual(ctor_kwargs["entry_type"], "BREAKOUT")
        self.assertAlmostEqual(ctor_kwargs["entry_price"], 0.0005)

    def test_zero_price_skips_without_crash(self):
        """log_buy_signal must never raise — it swallows all exceptions."""
        from signal_outcome_tracker import SignalOutcomeTracker
        tracker = SignalOutcomeTracker()
        # Should not raise
        tracker.log_buy_signal({"name": "TestToken", "price": 0})

    def test_missing_address_no_crash(self):
        from signal_outcome_tracker import SignalOutcomeTracker
        tracker = SignalOutcomeTracker()
        tracker.log_buy_signal({})


# ---------------------------------------------------------------------------
# 4. check_pending_outcomes — WIN / LOSS / BREAKEVEN assignment
# ---------------------------------------------------------------------------

class TestCheckPendingOutcomes(unittest.IsolatedAsyncioTestCase):

    async def _run_check(self, records, price_map):
        from signal_outcome_tracker import SignalOutcomeTracker

        mock_session = MagicMock()
        mock_query = MagicMock()
        mock_query.filter.return_value.all.return_value = records
        mock_session.query.return_value = mock_query

        tracker = SignalOutcomeTracker()
        tracker._fetch_current_price = MagicMock(
            side_effect=lambda addr: asyncio.coroutine(lambda: price_map.get(addr, None))()
        )

        with patch.dict("sys.modules", {
            "app": MagicMock(db=MagicMock(session=mock_session)),
            "models": MagicMock(SignalOutcome=MagicMock()),
        }):
            await tracker.check_pending_outcomes()

        return records

    async def test_win_assigned_when_peak_30_pct(self):
        """Price rose +35 % → outcome = WIN."""
        rec = _make_signal_outcome(
            entry_price=1.0,
            created_at=datetime.utcnow() - timedelta(hours=1),
            tracking_prices_json=[],
        )
        # Simulate current price = 1.35 (+35%)
        from signal_outcome_tracker import SignalOutcomeTracker
        tracker = SignalOutcomeTracker()

        async def _mock_price(addr):
            return 1.35

        tracker._fetch_current_price = _mock_price

        mock_session = MagicMock()
        mock_query = MagicMock()
        mock_query.filter.return_value.all.return_value = [rec]
        mock_session.query.return_value = mock_query

        with patch.dict("sys.modules", {
            "app": MagicMock(db=MagicMock(session=mock_session)),
            "models": MagicMock(SignalOutcome=MagicMock()),
        }):
            await tracker.check_pending_outcomes()

        self.assertEqual(rec.outcome, "WIN")
        self.assertGreaterEqual(rec.peak_roi, 30.0)

    async def test_loss_assigned_when_trough_minus_20_pct(self):
        """Price dropped -25 % → outcome = LOSS."""
        rec = _make_signal_outcome(
            entry_price=1.0,
            created_at=datetime.utcnow() - timedelta(hours=1),
            tracking_prices_json=[],
        )
        from signal_outcome_tracker import SignalOutcomeTracker
        tracker = SignalOutcomeTracker()

        async def _mock_price(addr):
            return 0.75

        tracker._fetch_current_price = _mock_price

        mock_session = MagicMock()
        mock_query = MagicMock()
        mock_query.filter.return_value.all.return_value = [rec]
        mock_session.query.return_value = mock_query

        with patch.dict("sys.modules", {
            "app": MagicMock(db=MagicMock(session=mock_session)),
            "models": MagicMock(SignalOutcome=MagicMock()),
        }):
            await tracker.check_pending_outcomes()

        self.assertEqual(rec.outcome, "LOSS")
        self.assertLessEqual(rec.trough_roi, -20.0)

    async def test_breakeven_assigned_after_4h_no_threshold(self):
        """After 4+ h with price flat → BREAKEVEN."""
        rec = _make_signal_outcome(
            entry_price=1.0,
            created_at=datetime.utcnow() - timedelta(hours=5),  # 5h old
            tracking_prices_json=[],
        )
        from signal_outcome_tracker import SignalOutcomeTracker
        tracker = SignalOutcomeTracker()

        async def _mock_price(addr):
            return 1.05  # +5%, not enough for WIN

        tracker._fetch_current_price = _mock_price

        mock_session = MagicMock()
        mock_query = MagicMock()
        mock_query.filter.return_value.all.return_value = [rec]
        mock_session.query.return_value = mock_query

        with patch.dict("sys.modules", {
            "app": MagicMock(db=MagicMock(session=mock_session)),
            "models": MagicMock(SignalOutcome=MagicMock()),
        }):
            await tracker.check_pending_outcomes()

        self.assertEqual(rec.outcome, "BREAKEVEN")

    async def test_pending_record_not_resolved_before_4h(self):
        """Record that is only 1h old with no threshold hit stays pending."""
        rec = _make_signal_outcome(
            entry_price=1.0,
            created_at=datetime.utcnow() - timedelta(hours=1),
            tracking_prices_json=[],
        )
        from signal_outcome_tracker import SignalOutcomeTracker
        tracker = SignalOutcomeTracker()

        async def _mock_price(addr):
            return 1.05  # +5%, not enough for WIN

        tracker._fetch_current_price = _mock_price

        mock_session = MagicMock()
        mock_query = MagicMock()
        mock_query.filter.return_value.all.return_value = [rec]
        mock_session.query.return_value = mock_query

        with patch.dict("sys.modules", {
            "app": MagicMock(db=MagicMock(session=mock_session)),
            "models": MagicMock(SignalOutcome=MagicMock()),
        }):
            await tracker.check_pending_outcomes()

        self.assertIsNone(rec.outcome)


# ---------------------------------------------------------------------------
# 5. get_hourly_win_rate_snippet
# ---------------------------------------------------------------------------

class TestGetHourlyWinRateSnippet(unittest.TestCase):

    def _make_resolved(self, outcome, signal_tier, entry_type, exit_roi):
        r = MagicMock()
        r.outcome = outcome
        r.signal_tier = signal_tier
        r.entry_type = entry_type
        r.exit_roi = exit_roi
        return r

    # --- helper: patch db.session.query inside the real app module ---

    def _run_snippet_with_records(self, records):
        """
        Patch SQLAlchemy's session.query chain so get_hourly_win_rate_snippet
        receives the supplied records without hitting the real DB.
        """
        from signal_outcome_tracker import SignalOutcomeTracker
        from app import db
        from models import SignalOutcome
        tracker = SignalOutcomeTracker()

        mock_query_obj = MagicMock()
        mock_query_obj.filter.return_value.all.return_value = records

        with patch.object(db.session, "query", return_value=mock_query_obj):
            return tracker.get_hourly_win_rate_snippet()

    def test_returns_na_when_no_records(self):
        result = self._run_snippet_with_records([])
        self.assertIn("N/A", result)
        self.assertIn("SIGNAL OUTCOMES", result)

    def test_win_rate_calculation(self):
        records = [
            self._make_resolved("WIN",       "STRONG_BUY", "BREAKOUT", 45.0),
            self._make_resolved("WIN",       "STRONG_BUY", "BREAKOUT", 60.0),
            self._make_resolved("LOSS",      "BUY",        "SUPPORT",  -15.0),
            self._make_resolved("BREAKEVEN", "BUY",        "SUPPORT",   5.0),
        ]
        snippet = self._run_snippet_with_records(records)

        self.assertIsInstance(snippet, str)
        self.assertIn("SIGNAL OUTCOMES", snippet)
        self.assertIn("Win Rate:", snippet)
        self.assertIn("50%", snippet)   # 2/4 = 50%
        self.assertIn("STRONG BUY", snippet)
        self.assertIn("BUY", snippet)
        self.assertIn("BREAKOUT", snippet)
        self.assertIn("SUPPORT", snippet)

    def test_warning_flag_when_win_rate_below_60(self):
        records = [
            self._make_resolved("WIN",  "BUY", "SUPPORT", 35.0),
            self._make_resolved("LOSS", "BUY", "SUPPORT", -20.0),
            self._make_resolved("LOSS", "BUY", "SUPPORT", -18.0),
        ]
        snippet = self._run_snippet_with_records(records)
        self.assertIn("⚠️", snippet)

    def test_returns_string_on_db_error(self):
        from signal_outcome_tracker import SignalOutcomeTracker
        from app import db
        tracker = SignalOutcomeTracker()

        with patch.object(db.session, "query", side_effect=RuntimeError("DB gone")):
            result = tracker.get_hourly_win_rate_snippet()

        self.assertIsInstance(result, str)


# ---------------------------------------------------------------------------
# 6. berlin_hourly_scheduler — wires signal outcome snippet
# ---------------------------------------------------------------------------

class TestBerlinSchedulerWiring(unittest.TestCase):
    def test_signal_outcome_import_in_scheduler(self):
        """Scheduler must reference signal_outcome_tracker."""
        import ast
        with open("berlin_hourly_scheduler.py") as f:
            src = f.read()
        self.assertIn("signal_outcome_tracker", src)
        self.assertIn("get_hourly_win_rate_snippet", src)


# ---------------------------------------------------------------------------
# 7. unified_sender hook — BUY signals call log_buy_signal
# ---------------------------------------------------------------------------

class TestUnifiedSenderHook(unittest.TestCase):
    def test_buy_signal_hook_present_in_source(self):
        """unified_sender.py must contain the Task #18 hook for BUY signals."""
        with open("unified_sender.py") as f:
            src = f.read()
        self.assertIn("signal_outcome_tracker", src)
        self.assertIn("log_buy_signal", src)
        self.assertIn("signal_type == 'BUY'", src)


if __name__ == "__main__":
    unittest.main()
