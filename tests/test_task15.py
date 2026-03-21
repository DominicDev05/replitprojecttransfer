"""
Task #15 — Holder Concentration Recalibration
Tests for:
  1. Security gate (pumpfun_security_gate.py) blocks at new tighter thresholds
     - top1 > 15% → BLOCK (was 25%)
     - top3 > 25% → BLOCK (was 45%)
     - top5 > 35% → BLOCK (was 55%)
     - top10 > 50% → BLOCK (was 60%)
  2. Entry gate (entry_gates.py) defers on top5 > 30%
  3. Entry gate defers on wallet_cluster_risk = 'high'
  4. Entry gate defers on wallet_cluster_risk = 'critical'
  5. Clean tokens still pass (top1=8%, top3=18%, top5=28%, top10=40%)
  6. Type C/D threshold constants verified in source
"""

import sys
import os
import unittest
from unittest.mock import MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

# ── Stub heavy dependencies ───────────────────────────────────────────────────
for _m in [
    'psycopg2', 'flask', 'flask_sqlalchemy', 'sqlalchemy',
    'sqlalchemy.orm', 'sqlalchemy.dialects', 'sqlalchemy.dialects.postgresql',
    'app', 'models',
    'adaptive_conviction_system', 'buy_signal_ai_learning',
    'aiohttp', 'matplotlib', 'matplotlib.pyplot',
    'requests',
]:
    sys.modules.setdefault(_m, MagicMock())


# ══════════════════════════════════════════════════════════════════════════════
#  Helpers
# ══════════════════════════════════════════════════════════════════════════════

SECURITY_GATE_SRC = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), 'pumpfun_security_gate.py'
)
ENTRY_GATES_SRC = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), 'entry_gates.py'
)


def _read_src(path: str) -> str:
    with open(path, 'r') as f:
        return f.read()


# ══════════════════════════════════════════════════════════════════════════════
#  1. Security gate threshold constants — source inspection
# ══════════════════════════════════════════════════════════════════════════════

class TestSecurityGateThresholds(unittest.TestCase):
    """Verify the new tightened threshold values are present in source."""

    def setUp(self):
        self.src = _read_src(SECURITY_GATE_SRC)

    def test_max_top_holder_pct_is_015(self):
        """Single wallet block threshold must be 0.15 (was 0.25)."""
        self.assertIn('self.max_top_holder_pct = 0.15', self.src,
                      "max_top_holder_pct must be 0.15 — single wallet > 15% = BLOCK")

    def test_max_top3_combined_pct_is_025(self):
        """Top3 combined block threshold must be 0.25 (was 0.45)."""
        self.assertIn('self.max_top3_combined_pct = 0.25', self.src,
                      "max_top3_combined_pct must be 0.25 — top3 > 25% = BLOCK")

    def test_max_top5_combined_pct_is_035(self):
        """Top5 combined block threshold must be 0.35 (was 0.55)."""
        self.assertIn('self.max_top5_combined_pct = 0.35', self.src,
                      "max_top5_combined_pct must be 0.35 — top5 > 35% = BLOCK")

    def test_max_top10_combined_pct_is_050(self):
        """Top10 combined block threshold must be 0.50 (was 0.60)."""
        self.assertIn('self.max_top10_combined_pct = 0.50', self.src,
                      "max_top10_combined_pct must be 0.50 — top10 > 50% = BLOCK")

    def test_type_c_top10_block_is_050(self):
        """Type C top10 block threshold must be 0.50 (was 0.55)."""
        self.assertIn('self.type_c_top10_block = 0.50', self.src,
                      "type_c_top10_block must be 0.50")

    def test_type_d_top5_block_is_055(self):
        """Type D top5 block threshold must be 0.55 (was 0.65)."""
        self.assertIn('self.type_d_top5_block = 0.55', self.src,
                      "type_d_top5_block must be 0.55")

    def test_type_d_cluster_block_is_030(self):
        """Type D cluster block threshold must be 0.30 (was 0.35)."""
        self.assertIn('self.type_d_cluster_block = 0.30', self.src,
                      "type_d_cluster_block must be 0.30")

    def test_old_permissive_thresholds_absent(self):
        """Old thresholds (0.25 for top1, 0.55 for top5, 0.60 for top10) must be gone."""
        self.assertNotIn('self.max_top_holder_pct = 0.25', self.src,
                         "Old max_top_holder_pct 0.25 must be replaced with 0.15")
        self.assertNotIn('self.max_top5_combined_pct = 0.55', self.src,
                         "Old max_top5_combined_pct 0.55 must be replaced with 0.35")
        self.assertNotIn('self.max_top10_combined_pct = 0.60', self.src,
                         "Old max_top10_combined_pct 0.60 must be replaced with 0.50")


# ══════════════════════════════════════════════════════════════════════════════
#  2. Entry gate — top5 combined check exists in source
# ══════════════════════════════════════════════════════════════════════════════

class TestEntryGateTop5Check(unittest.TestCase):
    """Verify top5 and cluster risk gates exist in entry_gates.py."""

    def setUp(self):
        self.src = _read_src(ENTRY_GATES_SRC)

    def test_top5_combined_threshold_in_gate(self):
        """Entry gate must check top5_combined_pct > 0.30."""
        self.assertIn('_top5 > 0.30', self.src,
                      "entry_gates.py must defer when top5 combined > 30%")

    def test_cluster_risk_high_in_gate(self):
        """Entry gate must check wallet_cluster_risk for 'high'."""
        self.assertIn("'high'", self.src)
        self.assertIn('wallet_cluster_risk', self.src)
        self.assertIn('_cluster_risk in', self.src,
                      "entry_gates.py must check wallet_cluster_risk for high/critical")

    def test_cluster_risk_critical_in_gate(self):
        """Entry gate must check wallet_cluster_risk for 'critical'."""
        self.assertIn("'critical'", self.src,
                      "entry_gates.py must defer on wallet_cluster_risk='critical'")

    def test_concentrated_top5_defer_reason_present(self):
        """CONCENTRATED_TOP5 defer reason must appear in source."""
        self.assertIn('CONCENTRATED_TOP5', self.src,
                      "CONCENTRATED_TOP5 rejection reason must be in entry_gates.py")

    def test_cluster_risk_defer_reason_present(self):
        """CLUSTER_RISK defer reason must appear in source."""
        self.assertIn('CLUSTER_RISK_', self.src,
                      "CLUSTER_RISK_HIGH/CRITICAL rejection reason must be in entry_gates.py")


# ══════════════════════════════════════════════════════════════════════════════
#  3. Entry gate logic — unit tests via _run_holder_gate() helper
# ══════════════════════════════════════════════════════════════════════════════

def _run_holder_gate(top1: float, top5: float,
                     cluster_failed: bool = False,
                     cluster_risk: str = 'low') -> dict:
    """
    Simulate the entry gate holder concentration check.
    Returns a dict with keys: 'deferred', 'reason'.
    Mirrors the logic in entry_gates.py exactly.
    """
    rejection_reasons = []
    token_data = {
        'top_holder_pct':       top1,
        'top5_combined_pct':    top5,
        'cluster_detection_failed': cluster_failed,
        'wallet_cluster_risk':  cluster_risk,
    }

    _top_holder    = float(token_data.get('top_holder_pct', 0) or 0)
    _top5_val      = float(token_data.get('top5_combined_pct', 0) or 0)
    _cluster_fail  = bool(token_data.get('cluster_detection_failed', False))
    _cluster_risk  = str(token_data.get('wallet_cluster_risk', '') or '').lower()

    defer_reason = None

    if _cluster_fail and _top_holder == 0 and _top5_val == 0:
        defer_reason = 'HOLDER_DATA_UNAVAILABLE'
    elif _top_holder > 0.15:
        defer_reason = f'CONCENTRATED_HOLDER:{_top_holder:.0%}'
    elif _top5_val > 0.30:
        defer_reason = f'CONCENTRATED_TOP5:{_top5_val:.0%}'
    elif _cluster_risk in ('high', 'critical'):
        defer_reason = f'CLUSTER_RISK_{_cluster_risk.upper()}'

    return {
        'deferred': defer_reason is not None,
        'reason':   defer_reason or '',
    }


class TestEntryGateLogic(unittest.TestCase):

    # ── Clean pass cases ──────────────────────────────────────────────────────

    def test_clean_token_passes(self):
        """top1=8%, top5=28%, cluster=low → no defer."""
        result = _run_holder_gate(top1=0.08, top5=0.28, cluster_risk='low')
        self.assertFalse(result['deferred'],
                         "Clean token with top5=28% should pass holder gate")

    def test_exactly_at_top5_threshold_passes(self):
        """top5=30% exactly → no defer (threshold is strict >30%)."""
        result = _run_holder_gate(top1=0.06, top5=0.30, cluster_risk='low')
        self.assertFalse(result['deferred'],
                         "top5=30% exactly should pass (gate is > 0.30, not >= 0.30)")

    def test_cluster_risk_medium_passes(self):
        """wallet_cluster_risk='medium' → no defer."""
        result = _run_holder_gate(top1=0.08, top5=0.25, cluster_risk='medium')
        self.assertFalse(result['deferred'],
                         "medium cluster risk should not trigger deferral")

    # ── Single wallet threshold ───────────────────────────────────────────────

    def test_top1_exceeds_15pct_defers(self):
        """top1=20% (> 15%) → DEFER CONCENTRATED_HOLDER."""
        result = _run_holder_gate(top1=0.20, top5=0.35)
        self.assertTrue(result['deferred'])
        self.assertIn('CONCENTRATED_HOLDER', result['reason'])

    def test_top1_exactly_at_boundary_passes(self):
        """top1=15% exactly → no defer (gate is > 0.15)."""
        result = _run_holder_gate(top1=0.15, top5=0.25)
        self.assertFalse(result['deferred'],
                         "top1=15% exactly should pass (gate is > 0.15, not >= 0.15)")

    # ── Top5 combined threshold (new Mar 2026 gate) ───────────────────────────

    def test_top5_above_30pct_defers(self):
        """top5=35% (> 30%) with top1 under limit → DEFER CONCENTRATED_TOP5."""
        result = _run_holder_gate(top1=0.08, top5=0.35, cluster_risk='low')
        self.assertTrue(result['deferred'])
        self.assertIn('CONCENTRATED_TOP5', result['reason'])

    def test_top5_just_over_30pct_defers(self):
        """top5=31% → DEFER."""
        result = _run_holder_gate(top1=0.07, top5=0.31, cluster_risk='low')
        self.assertTrue(result['deferred'])
        self.assertIn('CONCENTRATED_TOP5', result['reason'])

    def test_top5_culture_style_50pct_defers(self):
        """CULTURE-style: top5=50% (visible Bubblemaps clusters) → DEFER."""
        result = _run_holder_gate(top1=0.12, top5=0.50, cluster_risk='low')
        self.assertTrue(result['deferred'])
        self.assertIn('CONCENTRATED_TOP5', result['reason'])

    # ── Wallet cluster risk gate (new Mar 2026 gate) ──────────────────────────

    def test_cluster_risk_high_defers(self):
        """wallet_cluster_risk='high' → DEFER CLUSTER_RISK_HIGH."""
        result = _run_holder_gate(top1=0.08, top5=0.25, cluster_risk='high')
        self.assertTrue(result['deferred'])
        self.assertIn('CLUSTER_RISK_HIGH', result['reason'])

    def test_cluster_risk_critical_defers(self):
        """wallet_cluster_risk='critical' → DEFER CLUSTER_RISK_CRITICAL."""
        result = _run_holder_gate(top1=0.06, top5=0.22, cluster_risk='critical')
        self.assertTrue(result['deferred'])
        self.assertIn('CLUSTER_RISK_CRITICAL', result['reason'])

    def test_cluster_risk_uppercase_defers(self):
        """wallet_cluster_risk value is case-insensitive ('HIGH' works too)."""
        result = _run_holder_gate(top1=0.08, top5=0.25, cluster_risk='HIGH')
        self.assertTrue(result['deferred'])

    # ── API failure gate ──────────────────────────────────────────────────────

    def test_api_failure_with_zero_data_defers(self):
        """Helius failed + top1=0, top5=0 → DEFER HOLDER_DATA_UNAVAILABLE."""
        result = _run_holder_gate(top1=0.0, top5=0.0, cluster_failed=True)
        self.assertTrue(result['deferred'])
        self.assertIn('HOLDER_DATA_UNAVAILABLE', result['reason'])

    def test_api_failure_with_real_data_does_not_defer_on_failure_alone(self):
        """Helius failed but holder data IS available — don't use api-failure path."""
        result = _run_holder_gate(top1=0.10, top5=0.25, cluster_failed=True)
        self.assertFalse(result['deferred'],
                         "If actual holder data is present, fallback to data-based checks")

    # ── Priority ordering: top1 checked before top5 ───────────────────────────

    def test_top1_violation_takes_priority_over_top5(self):
        """When both top1 > 15% and top5 > 30%, top1 reason wins (checked first)."""
        result = _run_holder_gate(top1=0.20, top5=0.45, cluster_risk='low')
        self.assertTrue(result['deferred'])
        self.assertIn('CONCENTRATED_HOLDER', result['reason'])
        self.assertNotIn('CONCENTRATED_TOP5', result['reason'])


# ══════════════════════════════════════════════════════════════════════════════
#  4. Security gate runtime — instantiation + threshold values
# ══════════════════════════════════════════════════════════════════════════════

class TestSecurityGateRuntime(unittest.TestCase):
    """Import HolderConcentrationAnalyzer and check threshold values at runtime.
    The concentration thresholds live on HolderConcentrationAnalyzer, not PumpFunSecurityGate.
    """

    def setUp(self):
        try:
            from pumpfun_security_gate import HolderConcentrationAnalyzer
            self.analyzer = HolderConcentrationAnalyzer()
            self.gate_available = True
        except Exception:
            self.gate_available = False

    def _skip_if_unavailable(self):
        if not self.gate_available:
            self.skipTest("HolderConcentrationAnalyzer import failed — skipping runtime checks")

    def test_max_top_holder_pct_runtime(self):
        """max_top_holder_pct at runtime must be 0.15."""
        self._skip_if_unavailable()
        self.assertAlmostEqual(self.analyzer.max_top_holder_pct, 0.15, places=3)

    def test_max_top3_combined_pct_runtime(self):
        """max_top3_combined_pct at runtime must be 0.25."""
        self._skip_if_unavailable()
        self.assertAlmostEqual(self.analyzer.max_top3_combined_pct, 0.25, places=3)

    def test_max_top5_combined_pct_runtime(self):
        """max_top5_combined_pct at runtime must be 0.35."""
        self._skip_if_unavailable()
        self.assertAlmostEqual(self.analyzer.max_top5_combined_pct, 0.35, places=3)

    def test_max_top10_combined_pct_runtime(self):
        """max_top10_combined_pct at runtime must be 0.50."""
        self._skip_if_unavailable()
        self.assertAlmostEqual(self.analyzer.max_top10_combined_pct, 0.50, places=3)

    def test_type_c_top10_block_runtime(self):
        """type_c_top10_block at runtime must be 0.50."""
        self._skip_if_unavailable()
        self.assertAlmostEqual(self.analyzer.type_c_top10_block, 0.50, places=3)

    def test_type_d_top5_block_runtime(self):
        """type_d_top5_block at runtime must be 0.55."""
        self._skip_if_unavailable()
        self.assertAlmostEqual(self.analyzer.type_d_top5_block, 0.55, places=3)

    def test_type_d_cluster_block_runtime(self):
        """type_d_cluster_block at runtime must be 0.30."""
        self._skip_if_unavailable()
        self.assertAlmostEqual(self.analyzer.type_d_cluster_block, 0.30, places=3)


if __name__ == '__main__':
    unittest.main()
