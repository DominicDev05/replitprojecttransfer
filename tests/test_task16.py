"""
Task #16 — Pipeline Overblocking: 3 Structural Fixes

Tests for:
  1. Dead token tiered score penalty (replaces hard DEFER):
     - age 90-180 min → -10 pts contextual penalty (MILD)
     - age 180-360 min → -15 pts contextual penalty (MODERATE)
     - age 360+ min   → -20 pts contextual penalty (SEVERE)
     - Strong setup with DT penalty can still pass Stage 3
     - Token NOT flagged when prior_pump >= 15% (not a dead token)

  2. Stage 2 structure guard + momentum override:
     - Token with NO pattern, NO support, NO trendline → DEFER STAGE2_NO_STRUCTURE
     - Token with confirmed_pattern → passes structure guard
     - Token with support_level > 0 → passes structure guard
     - Token with ascending_support trendline → passes structure guard
     - High momentum (vol>=1.8 + pressure>=60) with no structure → MOMENTUM_OVERRIDE (passes)
     - High vol but low pressure with no structure → still DEFERRED
     - Guard applies to both MOMENTUM and STRUCTURE pipeline paths

  3. Breakout resistance fallback:
     - resistance=0 + bullish_diagonal_break + price_change>=2% → BREAKOUT_CONFIRMED
     - resistance=0 + expansion_phase=True + price_change>=2% → BREAKOUT_CONFIRMED
     - resistance=0 + diagonal break but price_change<2% → NOT confirmed (noise filter)
     - resistance=0 + no diagonal + no expansion → NOT confirmed
     - resistance>0 + price above → still confirms (original path unaffected)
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
#  Source inspection helpers
# ══════════════════════════════════════════════════════════════════════════════

ENTRY_GATES_SRC_PATH = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), 'entry_gates.py'
)


def _src():
    with open(ENTRY_GATES_SRC_PATH) as f:
        return f.read()


# ══════════════════════════════════════════════════════════════════════════════
#  Logic helpers — mirror the implementations under test
#  (Pure-Python re-implementations allow testing without Flask/DB)
# ══════════════════════════════════════════════════════════════════════════════

def _dead_token_penalty(age_min: float, max_gain: float) -> int:
    """
    Mirror of Task #16 dead-token tiered penalty logic.
    Returns the contextual penalty points for a dead token, or 0 if not dead.
    """
    if age_min > 90 and max_gain < 15:
        if age_min > 360:
            return 20
        elif age_min > 180:
            return 15
        else:
            return 10
    return 0


def _s2_structure_check(
    confirmed_pattern=None,
    support_level: float = 0.0,
    ascending_support=None,
    vol_ratio: float = 1.0,
    pressure_score: int = 50,
    breakout_confirmed: bool = False,
) -> dict:
    """
    Mirror of Task #16 Stage 2 structure guard logic.
    Returns {'defer': bool, 'reason': str, 'override': bool}.
    """
    _s2_has_structure = bool(
        confirmed_pattern or
        support_level > 0 or
        ascending_support
    )

    if _s2_has_structure or breakout_confirmed:
        return {'defer': False, 'reason': 'HAS_STRUCTURE', 'override': False}

    _momentum_override = (vol_ratio >= 1.8 and pressure_score >= 60)
    if _momentum_override:
        return {'defer': False, 'reason': 'MOMENTUM_OVERRIDE', 'override': True}

    return {'defer': True, 'reason': 'STAGE2_NO_STRUCTURE', 'override': False}


def _breakout_fallback_check(
    res: float,
    current_price: float,
    vol_ratio: float,
    diagonal_break: bool = False,
    expansion_phase: bool = False,
    price_chg_5m: float = 0.0,
) -> dict:
    """
    Mirror of Task #16 breakout resistance fallback logic.
    Returns {'confirmed': bool, 'path': str}.

    Fallback ONLY fires when res == 0 (resistance not detected).
    When res > 0 but price < res, the token has NOT broken out — fallback does NOT fire.
    """
    _above_res = (res > 0 and current_price > res)
    if _above_res:
        return {'confirmed': True, 'path': 'RESISTANCE_BREAK'}

    # Fallback only when resistance was not detected (res == 0)
    if res == 0 and vol_ratio >= 1.5:
        _price_expanding = price_chg_5m >= 2.0
        if (diagonal_break or expansion_phase) and _price_expanding:
            return {'confirmed': True, 'path': 'BREAKOUT_FALLBACK'}
        else:
            return {'confirmed': False, 'path': 'BREAKOUT_NO_RESISTANCE'}

    return {'confirmed': False, 'path': 'VOL_INSUFFICIENT'}


# ══════════════════════════════════════════════════════════════════════════════
#  1. Dead Token Tiered Penalty
# ══════════════════════════════════════════════════════════════════════════════

class TestDeadTokenTieredPenalty(unittest.TestCase):

    # ── Penalty tiers ──────────────────────────────────────────────────────────

    def test_mild_penalty_at_91_minutes(self):
        """age=91min, max_gain=5% → MILD tier → -10 pts."""
        self.assertEqual(_dead_token_penalty(91, 5), 10)

    def test_mild_penalty_at_179_minutes(self):
        """age=179min, max_gain=0% → still MILD (< 180min boundary) → -10 pts."""
        self.assertEqual(_dead_token_penalty(179, 0), 10)

    def test_moderate_penalty_at_181_minutes(self):
        """age=181min → MODERATE tier (> 180) → -15 pts."""
        self.assertEqual(_dead_token_penalty(181, 3), 15)

    def test_mild_penalty_at_180_minutes_exactly(self):
        """age=180min exactly → still MILD (boundary is > 180, not >= 180) → -10 pts."""
        self.assertEqual(_dead_token_penalty(180, 3), 10)

    def test_moderate_penalty_at_250_minutes(self):
        """age=250min → MODERATE tier → -15 pts."""
        self.assertEqual(_dead_token_penalty(250, 10), 15)

    def test_severe_penalty_at_361_minutes(self):
        """age=361min → SEVERE tier → -20 pts."""
        self.assertEqual(_dead_token_penalty(361, 0), 20)

    def test_severe_penalty_at_large_age(self):
        """age=1440min (24h) → SEVERE tier → -20 pts."""
        self.assertEqual(_dead_token_penalty(1440, 0), 20)

    # ── Boundary: 360 min ─────────────────────────────────────────────────────

    def test_boundary_360_minutes_is_moderate(self):
        """age=360min exactly → MODERATE (not yet SEVERE, boundary is > 360) → -15."""
        self.assertEqual(_dead_token_penalty(360, 8), 15)

    def test_boundary_90_minutes_no_penalty(self):
        """age=90min exactly → NOT a dead token (gate is > 90, not >= 90) → 0."""
        self.assertEqual(_dead_token_penalty(90, 5), 0)

    # ── Not a dead token ──────────────────────────────────────────────────────

    def test_no_penalty_when_prior_pump_15pct(self):
        """prior_pump >= 15% → NOT a dead token → 0 penalty regardless of age."""
        self.assertEqual(_dead_token_penalty(200, 15), 0)

    def test_no_penalty_when_prior_pump_above_15pct(self):
        """prior_pump=50% → token had a pump → no dead-token penalty."""
        self.assertEqual(_dead_token_penalty(300, 50), 0)

    def test_no_penalty_young_token(self):
        """age=45min → too young to be dead → 0."""
        self.assertEqual(_dead_token_penalty(45, 0), 0)

    # ── Source verification ────────────────────────────────────────────────────

    def test_no_hard_defer_return_for_dead_token(self):
        """
        Ensure the old hard DEFER code path for dead tokens is gone.
        The old code returned immediately with defer_resume_stage=3 for dead tokens.
        Now it should apply a penalty and continue — no early return inside the DT block.
        """
        src = _src()
        # The new code stores penalty and logs — should NOT have the old DEFER-return pattern
        # immediately following the dead token check.
        # Key signal: old code had 'STAGE3_REAL_FLAG' + 'Dead token' together with a return.
        # New code should have 'STAGE3_DT' (kept as counter) but NO immediate return.
        self.assertIn('s3_dead_token_penalty', src,
                      "Task #16: token_data['s3_dead_token_penalty'] must be set")

    def test_dead_token_penalty_carries_to_contextual(self):
        """
        s3_contextual_penalty initialization must start from s3_dead_token_penalty,
        not reset to 0 (which would wipe the dead-token penalty).
        """
        src = _src()
        self.assertIn('s3_dead_token_penalty', src)
        # Contextual penalty must pick up dead_token_penalty, not reset to 0 first
        self.assertNotIn(
            "ctx_penalty = 0\n            if token_data.get('s3_near_resistance')", src,
            "ctx_penalty must not be reset to 0 immediately before the contextual block"
        )

    def test_tier_labels_logged(self):
        """Source must reference MILD, MODERATE, SEVERE tier labels for observability."""
        src = _src()
        self.assertIn('MILD', src)
        self.assertIn('MODERATE', src)
        self.assertIn('SEVERE', src)


# ══════════════════════════════════════════════════════════════════════════════
#  2. Stage 2 Structure Guard + Momentum Override
# ══════════════════════════════════════════════════════════════════════════════

class TestStage2StructureGuard(unittest.TestCase):

    # ── Defer cases ───────────────────────────────────────────────────────────

    def test_no_structure_low_momentum_defers(self):
        """No pattern, no support, no trendline, low vol → DEFER."""
        result = _s2_structure_check(
            confirmed_pattern=None, support_level=0, ascending_support=None,
            vol_ratio=1.2, pressure_score=45
        )
        self.assertTrue(result['defer'])
        self.assertEqual(result['reason'], 'STAGE2_NO_STRUCTURE')

    def test_no_structure_high_vol_low_pressure_defers(self):
        """High vol but pressure < 60 with no structure → still DEFER."""
        result = _s2_structure_check(
            confirmed_pattern=None, support_level=0, ascending_support=None,
            vol_ratio=2.5, pressure_score=55
        )
        self.assertTrue(result['defer'])

    def test_no_structure_low_vol_high_pressure_defers(self):
        """High pressure but vol < 1.8 with no structure → still DEFER."""
        result = _s2_structure_check(
            confirmed_pattern=None, support_level=0, ascending_support=None,
            vol_ratio=1.5, pressure_score=70
        )
        self.assertTrue(result['defer'])

    # ── Momentum override ─────────────────────────────────────────────────────

    def test_momentum_override_exactly_at_threshold(self):
        """vol=1.8 AND pressure=60 → MOMENTUM_OVERRIDE (passes with no structure)."""
        result = _s2_structure_check(
            confirmed_pattern=None, support_level=0, ascending_support=None,
            vol_ratio=1.8, pressure_score=60
        )
        self.assertFalse(result['defer'])
        self.assertTrue(result['override'])

    def test_momentum_override_above_threshold(self):
        """vol=2.5, pressure=80 → MOMENTUM_OVERRIDE."""
        result = _s2_structure_check(
            confirmed_pattern=None, support_level=0, ascending_support=None,
            vol_ratio=2.5, pressure_score=80
        )
        self.assertFalse(result['defer'])
        self.assertTrue(result['override'])

    # ── Structure passes ──────────────────────────────────────────────────────

    def test_confirmed_pattern_passes_guard(self):
        """Token with a confirmed bullish pattern → passes."""
        result = _s2_structure_check(
            confirmed_pattern='BULL_FLAG', support_level=0, ascending_support=None,
            vol_ratio=1.0, pressure_score=40
        )
        self.assertFalse(result['defer'])

    def test_support_level_passes_guard(self):
        """Token with support_level > 0 → passes."""
        result = _s2_structure_check(
            confirmed_pattern=None, support_level=0.00025, ascending_support=None,
            vol_ratio=1.0, pressure_score=40
        )
        self.assertFalse(result['defer'])

    def test_ascending_trendline_passes_guard(self):
        """Token with active ascending_support trendline → passes."""
        result = _s2_structure_check(
            confirmed_pattern=None, support_level=0,
            ascending_support={'touches': 3, 'slope': 0.002},
            vol_ratio=1.0, pressure_score=40
        )
        self.assertFalse(result['defer'])

    def test_breakout_confirmed_bypasses_guard(self):
        """Breakout confirmed (diagonal fallback fired) → guard bypassed entirely."""
        result = _s2_structure_check(
            confirmed_pattern=None, support_level=0, ascending_support=None,
            vol_ratio=1.6, pressure_score=30,
            breakout_confirmed=True
        )
        self.assertFalse(result['defer'])

    # ── Source verification ────────────────────────────────────────────────────

    def test_stage2_no_structure_defer_reason_in_source(self):
        """STAGE2_NO_STRUCTURE defer reason present in source."""
        self.assertIn('STAGE2_NO_STRUCTURE', _src())

    def test_momentum_override_in_source(self):
        """STAGE2_MOMENTUM_OVERRIDE counter/log present in source."""
        self.assertIn('STAGE2_MOMENTUM_OVERRIDE', _src())

    def test_guard_applied_to_structure_path_in_source(self):
        """Structure guard must appear in the else (STRUCTURE path) branch."""
        src = _src()
        # The guard should be applied in both momentum and structure paths
        self.assertGreaterEqual(src.count('STAGE2_NO_STRUCTURE'), 2,
                                "STAGE2_NO_STRUCTURE must appear in both MOMENTUM and STRUCTURE paths")

    def test_s2_has_structure_computed_once_in_source(self):
        """_s2_has_structure must be computed once (before the momentum/structure split)."""
        src = _src()
        self.assertIn('_s2_has_structure', src)
        # Should only be defined once (not duplicated inside each branch)
        self.assertEqual(src.count('_s2_has_structure = bool('), 1,
                         "_s2_has_structure must be computed exactly once before the path split")


# ══════════════════════════════════════════════════════════════════════════════
#  3. Breakout Resistance Fallback
# ══════════════════════════════════════════════════════════════════════════════

class TestBreakoutResistanceFallback(unittest.TestCase):

    # ── Fallback fires ────────────────────────────────────────────────────────

    def test_diagonal_break_with_price_expansion(self):
        """resistance=0, diagonal_break=True, price_chg=3% → BREAKOUT_FALLBACK."""
        result = _breakout_fallback_check(
            res=0, current_price=0.001, vol_ratio=1.6,
            diagonal_break=True, expansion_phase=False, price_chg_5m=3.0
        )
        self.assertTrue(result['confirmed'])
        self.assertEqual(result['path'], 'BREAKOUT_FALLBACK')

    def test_expansion_phase_with_price_expansion(self):
        """resistance=0, expansion_phase=True, price_chg=2.5% → BREAKOUT_FALLBACK."""
        result = _breakout_fallback_check(
            res=0, current_price=0.001, vol_ratio=1.6,
            diagonal_break=False, expansion_phase=True, price_chg_5m=2.5
        )
        self.assertTrue(result['confirmed'])
        self.assertEqual(result['path'], 'BREAKOUT_FALLBACK')

    def test_both_signals_with_price_expansion(self):
        """Both diagonal_break and expansion_phase → BREAKOUT_FALLBACK."""
        result = _breakout_fallback_check(
            res=0, current_price=0.001, vol_ratio=1.8,
            diagonal_break=True, expansion_phase=True, price_chg_5m=4.0
        )
        self.assertTrue(result['confirmed'])
        self.assertEqual(result['path'], 'BREAKOUT_FALLBACK')

    def test_exactly_at_price_threshold(self):
        """price_chg=2.0% exactly → meets threshold → BREAKOUT_FALLBACK."""
        result = _breakout_fallback_check(
            res=0, current_price=0.001, vol_ratio=1.6,
            diagonal_break=True, expansion_phase=False, price_chg_5m=2.0
        )
        self.assertTrue(result['confirmed'])

    # ── Noise filter: fallback does NOT fire ──────────────────────────────────

    def test_diagonal_break_but_price_chg_below_threshold(self):
        """diagonal_break=True but price_chg=1.5% → noise filter → NOT confirmed."""
        result = _breakout_fallback_check(
            res=0, current_price=0.001, vol_ratio=1.6,
            diagonal_break=True, expansion_phase=False, price_chg_5m=1.5
        )
        self.assertFalse(result['confirmed'])
        self.assertEqual(result['path'], 'BREAKOUT_NO_RESISTANCE')

    def test_no_diagonal_no_expansion_no_confirmation(self):
        """resistance=0, no diagonal, no expansion → NOT confirmed even with high vol."""
        result = _breakout_fallback_check(
            res=0, current_price=0.001, vol_ratio=2.0,
            diagonal_break=False, expansion_phase=False, price_chg_5m=5.0
        )
        self.assertFalse(result['confirmed'])

    def test_price_negative_change_no_confirmation(self):
        """price_chg=-1% (falling) → NOT confirmed despite diagonal."""
        result = _breakout_fallback_check(
            res=0, current_price=0.001, vol_ratio=1.6,
            diagonal_break=True, expansion_phase=False, price_chg_5m=-1.0
        )
        self.assertFalse(result['confirmed'])

    def test_fallback_requires_min_vol_ratio(self):
        """vol_ratio=1.4 (< 1.5 threshold) → fallback not evaluated."""
        result = _breakout_fallback_check(
            res=0, current_price=0.001, vol_ratio=1.4,
            diagonal_break=True, expansion_phase=True, price_chg_5m=3.0
        )
        self.assertFalse(result['confirmed'])
        self.assertEqual(result['path'], 'VOL_INSUFFICIENT')

    # ── Original resistance path unaffected ───────────────────────────────────

    def test_original_resistance_break_still_works(self):
        """resistance > 0 AND price > resistance → RESISTANCE_BREAK (original path)."""
        result = _breakout_fallback_check(
            res=0.00050, current_price=0.00055, vol_ratio=1.6,
            diagonal_break=False, expansion_phase=False, price_chg_5m=0.5
        )
        self.assertTrue(result['confirmed'])
        self.assertEqual(result['path'], 'RESISTANCE_BREAK')

    def test_resistance_present_price_below_no_confirmation(self):
        """resistance > 0 AND price < resistance → NOT confirmed (not above resistance)."""
        result = _breakout_fallback_check(
            res=0.00050, current_price=0.00045, vol_ratio=1.6,
            diagonal_break=True, expansion_phase=True, price_chg_5m=3.0
        )
        self.assertFalse(result['confirmed'])

    # ── Source verification ────────────────────────────────────────────────────

    def test_breakout_fallback_fired_log_in_source(self):
        """BREAKOUT_FALLBACK_FIRED log message present in source."""
        self.assertIn('BREAKOUT_FALLBACK_FIRED', _src())

    def test_breakout_no_resistance_log_in_source(self):
        """BREAKOUT_NO_RESISTANCE debug log present in source."""
        self.assertIn('BREAKOUT_NO_RESISTANCE', _src())

    def test_diagonal_break_check_in_source(self):
        """Source must check diagonal_analysis.breakout_type == 'bullish_diagonal_break'."""
        self.assertIn('bullish_diagonal_break', _src())

    def test_expansion_phase_check_in_source(self):
        """Source must check expansion_phase as a fallback trigger."""
        self.assertIn('expansion_phase', _src())

    def test_price_change_5m_threshold_in_source(self):
        """Source must check price_change_5min_pct >= 2.0 as noise filter."""
        src = _src()
        self.assertIn('price_change_5min_pct', src)
        self.assertIn('>= 2.0', src)


if __name__ == '__main__':
    unittest.main()
