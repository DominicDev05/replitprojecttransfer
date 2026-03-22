"""
Task #19 — Defer Diagnostic Telegram Alerts
Test suite covering:
  1. _build_defer_alert — message structure and required sections
  2. _build_defer_alert — defer type labels (FK / DT / S4 / unknown)
  3. _build_defer_alert — DexScreener URL included
  4. _build_defer_alert — labeling prompt present
  5. _build_defer_alert — truth layer values surfaced
  6. _send_defer_alert — delegates to _send_text
  7. log_defer hooks into Task #19 alert path (source-level check)
  8. Alert fires as asyncio task when event loop is running
"""
import asyncio
import os
import sys
import unittest
from datetime import datetime
from unittest.mock import MagicMock, AsyncMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

TRUTH_SAMPLE = {
    'truth_trend':              'bullish',
    'truth_hl_score':           72,
    'truth_support_proximity':  'near',
    'truth_pattern':            'double_bottom',
    'truth_trendline_context':  'above',
    'setup_quality_score':      68,
}

TOKEN_DATA_SAMPLE = {
    'address':                  'ABC123TOKEN',
    'name':                     'PumpCoin',
    'price':                    0.00042,
    'age_minutes':              35,
    'token_stage':              'breakout',
    'confirmed_pattern':        'W_REVERSAL',
    'trend_direction':          'bullish',
    'conviction_score':         14,
    'entry_score':              70,
    'volume_24h':               180000,
    'market_cap':               950000,
    'falling_knife_analysis':   None,
}


def _make_logger():
    """Return a DeferAuditLogger instance with token patched out."""
    from defer_audit_system import DeferAuditLogger
    inst = DeferAuditLogger.__new__(DeferAuditLogger)
    inst._telegram_token = 'FAKE_TOKEN'
    inst._admin_channel  = '-1002792384211'
    return inst


# ---------------------------------------------------------------------------
# 1. Message structure
# ---------------------------------------------------------------------------

class TestBuildDeferAlertStructure(unittest.TestCase):

    def setUp(self):
        self.logger = _make_logger()
        self.msg = self.logger._build_defer_alert(
            token_name='PumpCoin',
            token_address='ABC123TOKENADDRESS',
            defer_type='FK',
            defer_reason='Price falling rapidly below support',
            price=0.00042,
            age_hours=0.58,
            lifecycle='breakout',
            truth=TRUTH_SAMPLE,
            dex_url='https://dexscreener.com/solana/ABC123',
            token_data=TOKEN_DATA_SAMPLE,
        )

    def test_returns_string(self):
        self.assertIsInstance(self.msg, str)

    def test_contains_token_name(self):
        self.assertIn('PumpCoin', self.msg)

    def test_contains_defer_details_section(self):
        self.assertIn('DEFER DETAILS', self.msg)
        self.assertIn('Price falling rapidly', self.msg)

    def test_contains_token_context_section(self):
        self.assertIn('TOKEN CONTEXT', self.msg)

    def test_contains_bot_analysis_section(self):
        self.assertIn('BOT ANALYSIS', self.msg)

    def test_contains_truth_layer_section(self):
        self.assertIn('TRUTH LAYER', self.msg)

    def test_labeling_prompt_present(self):
        self.assertIn('CORRECT', self.msg)
        self.assertIn('FALSE-POSITIVE', self.msg)
        self.assertIn('UNCLEAR', self.msg)


# ---------------------------------------------------------------------------
# 2. Defer type labels
# ---------------------------------------------------------------------------

class TestDeferTypeLabels(unittest.TestCase):

    def _build(self, defer_type):
        logger = _make_logger()
        return logger._build_defer_alert(
            token_name='T', token_address='A',
            defer_type=defer_type, defer_reason='reason',
            price=1.0, age_hours=1.0, lifecycle='stage',
            truth=TRUTH_SAMPLE, dex_url='https://x.com',
            token_data={},
        )

    def test_fk_label(self):
        self.assertIn('Falling-Knife', self._build('FK'))

    def test_dt_label(self):
        self.assertIn('Too-Early', self._build('DT'))

    def test_s4_label(self):
        self.assertIn('Stage-4', self._build('S4'))

    def test_unknown_type_still_shows(self):
        msg = self._build('CUSTOM')
        self.assertIn('CUSTOM', msg)


# ---------------------------------------------------------------------------
# 3. DexScreener URL is included
# ---------------------------------------------------------------------------

class TestDeferAlertDexUrl(unittest.TestCase):
    def test_dex_url_in_message(self):
        logger = _make_logger()
        msg = logger._build_defer_alert(
            token_name='T', token_address='XYZADDR',
            defer_type='S4', defer_reason='AI low confidence',
            price=0.001, age_hours=2.0, lifecycle='accumulation',
            truth=TRUTH_SAMPLE,
            dex_url='https://dexscreener.com/solana/XYZADDR',
            token_data={},
        )
        self.assertIn('dexscreener.com', msg)
        self.assertIn('XYZADDR', msg)


# ---------------------------------------------------------------------------
# 4. Truth layer values surfaced in the message
# ---------------------------------------------------------------------------

class TestDeferAlertTruthLayer(unittest.TestCase):
    def test_truth_values_in_message(self):
        logger = _make_logger()
        msg = logger._build_defer_alert(
            token_name='T', token_address='A',
            defer_type='FK', defer_reason='',
            price=1.0, age_hours=1.0, lifecycle='stage',
            truth=TRUTH_SAMPLE, dex_url='', token_data={},
        )
        self.assertIn('bullish', msg)           # truth_trend
        self.assertIn('double_bottom', msg)     # truth_pattern
        self.assertIn('68', msg)                # setup_quality_score


# ---------------------------------------------------------------------------
# 5. _send_defer_alert delegates to _send_text
# ---------------------------------------------------------------------------

class TestSendDeferAlert(unittest.IsolatedAsyncioTestCase):

    async def test_delegates_to_send_text(self):
        logger = _make_logger()
        logger._send_text = AsyncMock(return_value=True)
        result = await logger._send_defer_alert("Hello admin")
        logger._send_text.assert_called_once_with("Hello admin")
        self.assertTrue(result)

    async def test_passes_full_message_text(self):
        logger = _make_logger()
        captured = []

        async def _capture(text):
            captured.append(text)
            return True

        logger._send_text = _capture
        msg = "DEFER ALERT — test"
        await logger._send_defer_alert(msg)
        self.assertEqual(captured[0], msg)


# ---------------------------------------------------------------------------
# 6. Alert fires as asyncio.create_task when loop is running (source check)
# ---------------------------------------------------------------------------

class TestDeferAlertAsyncFiring(unittest.TestCase):
    def test_loop_create_task_path_in_source(self):
        with open('defer_audit_system.py') as f:
            src = f.read()
        self.assertIn('loop.create_task(self._send_defer_alert', src)
        self.assertIn('loop.is_running()', src)


# ---------------------------------------------------------------------------
# 7. log_defer hooks into Task #19 (source-level check)
# ---------------------------------------------------------------------------

class TestLogDeferHookPresent(unittest.TestCase):
    def test_task19_hook_in_log_defer(self):
        with open('defer_audit_system.py') as f:
            src = f.read()
        self.assertIn('Task #19', src)
        self.assertIn('_build_defer_alert', src)
        self.assertIn('_send_defer_alert', src)

    def test_hook_is_non_fatal(self):
        """The Task #19 block must be wrapped in try/except."""
        with open('defer_audit_system.py') as f:
            src = f.read()
        # The alert block should catch its own exceptions
        self.assertIn('defer alert non-fatal', src)


# ---------------------------------------------------------------------------
# 8. Message length stays within Telegram 4096-char limit
# ---------------------------------------------------------------------------

class TestDeferAlertMessageLength(unittest.TestCase):
    def test_message_fits_telegram_limit(self):
        logger = _make_logger()
        msg = logger._build_defer_alert(
            token_name='A' * 200,
            token_address='B' * 64,
            defer_type='S4',
            defer_reason='C' * 2000,
            price=0.999,
            age_hours=3.99,
            lifecycle='accumulation_phase',
            truth=TRUTH_SAMPLE,
            dex_url='https://dexscreener.com/solana/' + 'D' * 64,
            token_data=TOKEN_DATA_SAMPLE,
        )
        # The _send_text method truncates at 4096; raw message should be
        # well under that ceiling given the 200-char reason cap.
        self.assertLessEqual(len(msg), 4096)


if __name__ == "__main__":
    unittest.main()
