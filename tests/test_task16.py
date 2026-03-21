"""
Task #16 — Pipeline Overblocking: 3 Structural Fixes

Tests exercise EntryGates._run_stages_2_to_4 behavior directly.

Fix 1 — Dead token: tiered score penalty (max-gain severity, not hard DEFER)
  SEVERE   (max_gain  0– 4%) → -20 pts contextual penalty
  MODERATE (max_gain  5– 9%) → -15 pts contextual penalty
  MILD     (max_gain 10–19%) → -10 pts contextual penalty

Fix 2 — Stage 2 structure guard + momentum override
  No pattern + no support + no trendline → DEFER STAGE2_NO_STRUCTURE
  (unless vol>=1.8 AND pressure>=60 → MOMENTUM_OVERRIDE passes)
  (or breakout_confirmed → bypass guard)
  Applies to both MOMENTUM and STRUCTURE pipeline paths.

Fix 3 — Breakout resistance fallback
  resistance=0 + (diagonal_break OR expansion_phase) + (price>=2% OR range_expansion) → confirmed
  resistance=0 but no expansion signal → NOT confirmed
  resistance>0 but price below → NOT confirmed (fallback suppressed)
"""

import sys
import os
import unittest
from unittest.mock import MagicMock, patch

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


# ── Import EntryGates ─────────────────────────────────────────────────────────
from entry_gates import EntryGates


# ══════════════════════════════════════════════════════════════════════════════
#  Fixtures
# ══════════════════════════════════════════════════════════════════════════════

def _make_gates() -> EntryGates:
    """EntryGates instance with falling-knife check stubbed to pass (not interfere)."""
    eg = EntryGates()
    eg._check_falling_knife = MagicMock(return_value=(True, '', False))
    # _compute_structure_pattern_score returns 12 (SPECULATIVE) by default
    eg._compute_structure_pattern_score = MagicMock(return_value=12)
    eg._compute_signal_type = MagicMock(return_value='NONE')
    return eg


def _base_token(
    pipeline_path='STRUCTURE',
    pressure_score=50,
    age_min=30,
    confirmed_pattern=None,
    support_level=0.0,
    ascending_support=None,
    prior_pump_pct=50.0,
    dead_token_max_gain=None,
    vol_ratio=1.2,
    stage_score=15,
) -> dict:
    """Base passing token — override fields to trigger specific conditions."""
    td = {
        'address': 'TESTADDR',
        'name': 'TESTTOKEN',
        'pipeline_path': pipeline_path,
        'pressure_score': pressure_score,
        'age_minutes': age_min,
        'confirmed_pattern': confirmed_pattern,
        'support_level': support_level,
        'prior_pump_pct': prior_pump_pct,
        'stage_score': stage_score,
        'token_stage': 'accumulation',
        'pattern_stage': 'none',
        'pattern_confidence': 0,
        'volume_ratio': vol_ratio,
        'pipeline_signal_type': 'NONE',
    }
    if ascending_support:
        td['diagonal_analysis'] = {'ascending_support': ascending_support}
    if dead_token_max_gain is not None:
        td['dead_token_max_gain'] = dead_token_max_gain
    return td


def _base_chart(
    support_level=0.0,
    resistance_level=0.0,
    current_price=0.001,
    prior_pump_pct=50.0,
    ascending_support=None,
    diagonal_break=False,
    expansion_phase=False,
    range_expansion=False,
    price_change_5m=0.0,
    vol_ratio=1.2,
) -> dict:
    cd = {
        'current_price': current_price,
        'support_level': support_level,
        'resistance_level': resistance_level,
        'prior_pump_pct': prior_pump_pct,
        'volume_ratio': vol_ratio,
        'expansion_phase': expansion_phase,
        'range_expansion': range_expansion,
        'price_change_5m': price_change_5m,
        'diagonal_analysis': {},
    }
    if ascending_support:
        cd['diagonal_analysis']['ascending_support'] = ascending_support
    if diagonal_break:
        cd['diagonal_analysis']['breakout_type'] = 'bullish_diagonal_break'
    return cd


def _candles(n=10, vol=5000.0) -> list:
    return [{'open': 0.001, 'high': 0.0011, 'low': 0.0009, 'close': 0.001, 'volume': vol}
            for _ in range(n)]


def _momentum_candles(n=10, base_vol=3000.0, spike_ratio=1.8) -> list:
    """Candles where the last one has a volume spike (simulating a breakout candle).
    MOMENTUM path computes vol_ratio = last_candle_vol / avg(prior_candles).
    Providing spike_ratio >= 1.5 makes the breakout fast-track eligible.
    """
    candles = [{'open': 0.001, 'high': 0.0011, 'low': 0.0009, 'close': 0.001,
                'volume': base_vol} for _ in range(n - 1)]
    candles.append({'open': 0.001, 'high': 0.0015, 'low': 0.0009, 'close': 0.0014,
                    'volume': base_vol * spike_ratio})
    return candles


def _run(eg, token_data, chart_data, candle_data=None, resume_from_stage=2):
    """Run _run_stages_2_to_4 with positional args matching the actual signature."""
    import entry_gates as eg_mod
    with patch.object(eg_mod, 'METRICS_DB_AVAILABLE', False), \
         patch.object(eg_mod, 'DEFER_AUDIT_AVAILABLE', False):
        return eg._run_stages_2_to_4(
            token_data=token_data,
            chart_data=chart_data,
            candle_data=candle_data or _candles(),
            token_name=token_data.get('name', 'TEST'),
            resume_from_stage=resume_from_stage,
        )


# ══════════════════════════════════════════════════════════════════════════════
#  1. Dead Token Tiered Penalty — max_gain severity tiers
# ══════════════════════════════════════════════════════════════════════════════

class TestDeadTokenTieredPenalty(unittest.TestCase):
    """
    Dead tokens must receive a contextual score penalty based on max_gain severity,
    NOT a hard DEFER. A strong setup can still pass despite the penalty.
    """

    def _run_dt(self, age_min, max_gain, stage_score=80):
        """Run with a dead-token scenario and return result + token_data."""
        eg = _make_gates()
        eg._compute_structure_pattern_score.return_value = 25  # STRONG pattern
        eg._compute_signal_type.return_value = 'STRONG'
        td = _base_token(
            age_min=age_min,
            prior_pump_pct=max_gain,
            dead_token_max_gain=max_gain,
            confirmed_pattern='BULL_FLAG',
            pressure_score=65,
            stage_score=stage_score,
            pipeline_path='STRUCTURE',
            vol_ratio=1.5,
        )
        cd = _base_chart(
            prior_pump_pct=max_gain,
            support_level=0.001,
            vol_ratio=1.5,
        )
        result = _run(eg, td, cd)
        return result, td

    # ── Penalty tiers ──────────────────────────────────────────────────────────

    def test_severe_penalty_max_gain_0pct(self):
        """max_gain=0% → SEVERE (-20 pts) stored in s3_dead_token_penalty."""
        result, td = self._run_dt(age_min=120, max_gain=0)
        self.assertEqual(td.get('s3_dead_token_penalty'), 20,
                         "max_gain=0% should set s3_dead_token_penalty=20 (SEVERE)")

    def test_severe_penalty_max_gain_4pct(self):
        """max_gain=4% (< 5) → SEVERE (-20 pts)."""
        result, td = self._run_dt(age_min=150, max_gain=4)
        self.assertEqual(td.get('s3_dead_token_penalty'), 20)

    def test_moderate_penalty_max_gain_5pct(self):
        """max_gain=5% → MODERATE (-15 pts)."""
        result, td = self._run_dt(age_min=150, max_gain=5)
        self.assertEqual(td.get('s3_dead_token_penalty'), 15,
                         "max_gain=5% should set s3_dead_token_penalty=15 (MODERATE)")

    def test_moderate_penalty_max_gain_9pct(self):
        """max_gain=9% (< 10) → MODERATE (-15 pts)."""
        result, td = self._run_dt(age_min=200, max_gain=9)
        self.assertEqual(td.get('s3_dead_token_penalty'), 15)

    def test_mild_penalty_max_gain_10pct(self):
        """max_gain=10% → MILD (-10 pts)."""
        result, td = self._run_dt(age_min=120, max_gain=10)
        self.assertEqual(td.get('s3_dead_token_penalty'), 10,
                         "max_gain=10% should set s3_dead_token_penalty=10 (MILD)")

    def test_mild_penalty_max_gain_14pct(self):
        """max_gain=14% (< 20) → MILD (-10 pts)."""
        result, td = self._run_dt(age_min=200, max_gain=14)
        self.assertEqual(td.get('s3_dead_token_penalty'), 10)

    def test_mild_penalty_max_gain_17pct(self):
        """max_gain=17% (10 ≤ gain < 20) → MILD (-10 pts)."""
        result, td = self._run_dt(age_min=200, max_gain=17)
        self.assertEqual(td.get('s3_dead_token_penalty'), 10,
                         "max_gain=17% is in the 10–19% MILD tier, must apply -10pt penalty")

    def test_mild_penalty_max_gain_15pct(self):
        """max_gain=15% (10 ≤ gain < 20) → MILD (-10 pts); NOT the old boundary at 15%."""
        result, td = self._run_dt(age_min=150, max_gain=15)
        self.assertEqual(td.get('s3_dead_token_penalty'), 10,
                         "max_gain=15% should now be in MILD tier (< 20), not penalty-free")

    # ── Gate boundary ─────────────────────────────────────────────────────────

    def test_no_penalty_age_below_90min(self):
        """age=80min → dead-token condition skipped → penalty cleared to 0."""
        result, td = self._run_dt(age_min=80, max_gain=0)
        self.assertEqual(td.get('s3_dead_token_penalty'), 0,
                         "age < 90min: dead-token branch not taken; else clears penalty to 0")

    def test_no_penalty_max_gain_20pct_exactly(self):
        """max_gain=20% exactly → NOT a dead token (threshold is < 20) → penalty cleared to 0."""
        result, td = self._run_dt(age_min=150, max_gain=20)
        self.assertEqual(td.get('s3_dead_token_penalty'), 0,
                         "max_gain >= 20% is above all tiers; penalty must be cleared to 0")

    def test_no_penalty_max_gain_50pct(self):
        """max_gain=50% → had a pump → penalty cleared to 0."""
        result, td = self._run_dt(age_min=300, max_gain=50)
        self.assertEqual(td.get('s3_dead_token_penalty'), 0,
                         "max_gain=50% is above all tiers; penalty must be cleared to 0")

    def test_severe_tier_when_max_gain_is_zero_with_nonzero_prior_pump(self):
        """dead_token_max_gain=0 must produce SEVERE (-20pts) even when prior_pump_pct=50.
        Explicit 0 must NOT be overridden by Python `or` falling back to prior_pump_pct.
        """
        eg = _make_gates()
        eg._compute_structure_pattern_score.return_value = 25
        eg._compute_signal_type.return_value = 'STRONG'
        td = _base_token(
            age_min=120,
            prior_pump_pct=50,        # conflicting non-zero prior_pump_pct
            dead_token_max_gain=0,    # explicitly set to 0 → SEVERE
            confirmed_pattern='BULL_FLAG',
            pressure_score=65,
            stage_score=80,
            pipeline_path='STRUCTURE',
            vol_ratio=1.5,
        )
        cd = _base_chart(prior_pump_pct=50, support_level=0.001, vol_ratio=1.5)
        _run(eg, td, cd)
        self.assertEqual(td.get('s3_dead_token_penalty'), 20,
                         "dead_token_max_gain=0 must yield SEVERE (-20pts); "
                         "prior_pump_pct=50 must NOT override the explicit zero")

    def test_penalty_reset_clears_stale_value(self):
        """s3_dead_token_penalty set from a previous pass must be cleared when condition no longer met."""
        eg = _make_gates()
        eg._compute_structure_pattern_score.return_value = 25
        eg._compute_signal_type.return_value = 'STRONG'
        td = _base_token(
            age_min=120, prior_pump_pct=0, dead_token_max_gain=0,
            confirmed_pattern='BULL_FLAG', pressure_score=65,
            stage_score=80, pipeline_path='STRUCTURE', vol_ratio=1.5,
        )
        cd = _base_chart(prior_pump_pct=0, support_level=0.001, vol_ratio=1.5)
        # First pass: age=120, max_gain=0 → SEVERE, penalty=20
        _run(eg, td, cd)
        self.assertEqual(td.get('s3_dead_token_penalty'), 20, "First pass: SEVERE penalty must be set")

        # Simulate recovery: max_gain now 25% (above all tiers) and age still 120
        td['dead_token_max_gain'] = 25
        td['prior_pump_pct'] = 25
        _run(eg, td, cd)
        self.assertEqual(td.get('s3_dead_token_penalty'), 0,
                         "Second pass with max_gain=25%: stale penalty must be reset to 0")

    # ── Does NOT hard-DEFER (strong setup still passes) ───────────────────────

    def test_dead_token_does_not_hard_defer(self):
        """Dead token with high stage_score should NOT be hard-deferred — just penalized."""
        result, td = self._run_dt(age_min=120, max_gain=0, stage_score=80)
        # Token should not be hard-deferred due to dead-token status
        if not result['passed']:
            # Acceptable if blocked by another gate (e.g. pressure floor)
            # but must NOT be DEFER with DT as the explicit reason in isolation
            self.assertNotIn(
                'Dead token',
                result.get('defer_reason', ''),
                "Dead token should not produce a hard DEFER with 'Dead token' reason"
            )

    # ── Penalty carries into final score ──────────────────────────────────────

    def test_penalty_accumulates_with_other_contextual_penalties(self):
        """Dead token penalty + s3_near_resistance → both reflected in s3_contextual_penalty."""
        eg = _make_gates()
        eg._compute_structure_pattern_score.return_value = 25
        eg._compute_signal_type.return_value = 'STRONG'
        td = _base_token(
            age_min=120, prior_pump_pct=0, dead_token_max_gain=0,
            confirmed_pattern='BULL_FLAG', pressure_score=65,
            stage_score=80, pipeline_path='STRUCTURE', vol_ratio=1.5,
        )
        td['s3_near_resistance'] = True  # +8 contextual
        cd = _base_chart(prior_pump_pct=0, support_level=0.001, vol_ratio=1.5)
        _run(eg, td, cd)
        # -20 DT + 8 near_resistance = 28 total contextual penalty
        self.assertEqual(td.get('s3_contextual_penalty'), 28,
                         "s3_contextual_penalty must sum dead_token(-20) + near_resistance(+8) = 28")

    # ── Source checks ──────────────────────────────────────────────────────────

    def test_max_gain_thresholds_in_source(self):
        """Source must check max_gain < 5, < 10, < 20 for tier assignment."""
        with open(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'entry_gates.py')) as f:
            src = f.read()
        self.assertIn('< 5', src)
        self.assertIn('< 10', src)
        self.assertIn('< 20', src)
        self.assertIn('s3_dead_token_penalty', src)

    def test_tier_labels_in_source(self):
        """SEVERE, MODERATE, MILD tier labels must appear in source."""
        with open(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'entry_gates.py')) as f:
            src = f.read()
        self.assertIn('SEVERE', src)
        self.assertIn('MODERATE', src)
        self.assertIn('MILD', src)


# ══════════════════════════════════════════════════════════════════════════════
#  2. Stage 2 Structure Guard + Momentum Override
# ══════════════════════════════════════════════════════════════════════════════

class TestStage2StructureGuard(unittest.TestCase):
    """
    Stage 2 must defer tokens with no structural evidence unless:
      - breakout confirmed (momentum fast-track), OR
      - vol >= 1.8 AND pressure >= 60 (momentum override)
    Guard applies to both MOMENTUM and STRUCTURE pipeline paths.
    """

    def _run_path(self, path, confirmed_pattern=None, support_level=0.0,
                  ascending_support=None, vol_ratio=1.2, pressure_score=50,
                  breakout_res=0.0, current_price=0.001, price_chg=0.0,
                  diagonal_break=False, expansion_phase=False):
        eg = _make_gates()
        eg._compute_structure_pattern_score.return_value = 18
        eg._compute_signal_type.return_value = 'EARLY'
        td = _base_token(
            pipeline_path=path,
            confirmed_pattern=confirmed_pattern,
            support_level=support_level,
            ascending_support=ascending_support,
            pressure_score=pressure_score,
            vol_ratio=vol_ratio,
            age_min=30,
            prior_pump_pct=50,
        )
        td['price_change_5min_pct'] = price_chg
        cd = _base_chart(
            support_level=support_level,
            resistance_level=breakout_res,
            current_price=current_price,
            ascending_support=ascending_support,
            diagonal_break=diagonal_break,
            expansion_phase=expansion_phase,
            vol_ratio=vol_ratio,
        )
        # MOMENTUM path computes vol_ratio from candles (last vs avg prior);
        # provide spike candles so the intended vol_ratio is reflected.
        if path == 'MOMENTUM':
            candles = _momentum_candles(spike_ratio=max(vol_ratio, 1.2))
        else:
            candles = _candles()
        result = _run(eg, td, cd, candle_data=candles)
        return result

    # ── STRUCTURE path defers ──────────────────────────────────────────────────

    def test_structure_path_no_struct_defers(self):
        """STRUCTURE: no pattern + no support + no trendline → DEFER STAGE2_NO_STRUCTURE."""
        r = self._run_path('STRUCTURE', confirmed_pattern=None, support_level=0,
                           vol_ratio=1.2, pressure_score=50)
        self.assertFalse(r['passed'])
        self.assertIn('STAGE2_NO_STRUCTURE', r.get('defer_reason', ''))

    def test_structure_path_high_vol_low_pressure_defers(self):
        """STRUCTURE: vol=2.5 but pressure=55 (< 60) → still DEFER."""
        r = self._run_path('STRUCTURE', vol_ratio=2.5, pressure_score=55)
        self.assertFalse(r['passed'])
        self.assertIn('STAGE2_NO_STRUCTURE', r.get('defer_reason', ''))

    def test_structure_path_low_vol_high_pressure_defers(self):
        """STRUCTURE: pressure=70 but vol=1.5 (< 1.8) → still DEFER."""
        r = self._run_path('STRUCTURE', vol_ratio=1.5, pressure_score=70)
        self.assertFalse(r['passed'])
        self.assertIn('STAGE2_NO_STRUCTURE', r.get('defer_reason', ''))

    # ── STRUCTURE path passes with structure ──────────────────────────────────

    def test_structure_path_confirmed_pattern_passes(self):
        """STRUCTURE: confirmed_pattern → passes structure guard."""
        r = self._run_path('STRUCTURE', confirmed_pattern='BULL_FLAG', pressure_score=50)
        self.assertNotIn('STAGE2_NO_STRUCTURE', r.get('defer_reason', ''))

    def test_structure_path_support_level_passes(self):
        """STRUCTURE: support_level > 0 → passes structure guard."""
        r = self._run_path('STRUCTURE', support_level=0.00025, pressure_score=50)
        self.assertNotIn('STAGE2_NO_STRUCTURE', r.get('defer_reason', ''))

    def test_structure_path_ascending_trendline_passes(self):
        """STRUCTURE: ascending_support trendline → passes structure guard."""
        r = self._run_path('STRUCTURE', ascending_support={'touches': 3}, pressure_score=50)
        self.assertNotIn('STAGE2_NO_STRUCTURE', r.get('defer_reason', ''))

    def test_structure_guard_ascending_support_in_token_data_only(self):
        """ascending_support in token_data only (chart_data.diagonal_analysis is empty) must pass guard.
        _diag_s2 must fall back to token_data.diagonal_analysis when chart diagonal data is absent.
        """
        eg = _make_gates()
        eg._compute_structure_pattern_score.return_value = 18
        eg._compute_signal_type.return_value = 'EARLY'
        td = _base_token(
            pipeline_path='STRUCTURE',
            confirmed_pattern=None,
            support_level=0.0,           # no support_level
            ascending_support={'touches': 3},  # trendline ONLY in token_data
            pressure_score=50,
            vol_ratio=1.2,
            age_min=30,
            prior_pump_pct=50,
        )
        # chart_data has an empty diagonal_analysis dict (typical when ChartAnalyzer
        # didn't detect a trendline but token_data already has one from Stage 1).
        cd = _base_chart(
            support_level=0.0,
            resistance_level=0.0,
            # no ascending_support in chart → empty diagonal_analysis {}
        )
        r = _run(eg, td, cd)
        self.assertNotIn(
            'STAGE2_NO_STRUCTURE', r.get('defer_reason', ''),
            "Ascending trendline in token_data must pass structure guard even when "
            "chart_data.diagonal_analysis is empty (fallback must be used)"
        )

    def test_structure_guard_token_ascending_support_not_missed_when_chart_has_unrelated_diag(self):
        """chart_data.diagonal_analysis has unrelated keys (non-empty) but no ascending_support;
        token_data has ascending_support → guard must still detect structure (no false defer).
        Fixes the mixed-diagonal source precedence edge case.
        """
        eg = _make_gates()
        eg._compute_structure_pattern_score.return_value = 18
        eg._compute_signal_type.return_value = 'EARLY'
        td = _base_token(
            pipeline_path='STRUCTURE',
            confirmed_pattern=None,
            support_level=0.0,
            ascending_support={'touches': 3},  # ascending_support ONLY in token_data
            pressure_score=50,
            vol_ratio=1.2,
            age_min=30,
            prior_pump_pct=50,
        )
        # chart_data has a NON-EMPTY diagonal_analysis (so the simple empty-fallback
        # doesn't trigger) but it contains only unrelated keys, not ascending_support.
        cd = _base_chart(support_level=0.0, resistance_level=0.0)
        cd['diagonal_analysis'] = {'bearish_trendline': {'slope': -0.002}}  # unrelated key
        r = _run(eg, td, cd)
        self.assertNotIn(
            'STAGE2_NO_STRUCTURE', r.get('defer_reason', ''),
            "token_data.ascending_support must be recognized even when "
            "chart_data.diagonal_analysis is non-empty but lacks ascending_support"
        )

    # ── Momentum override (STRUCTURE path) ────────────────────────────────────

    def test_structure_momentum_override_passes(self):
        """STRUCTURE: no structure but vol=1.8 AND pressure=60 → MOMENTUM_OVERRIDE passes."""
        r = self._run_path('STRUCTURE', vol_ratio=1.8, pressure_score=60)
        self.assertNotIn('STAGE2_NO_STRUCTURE', r.get('defer_reason', ''))

    def test_structure_momentum_override_strong_passes(self):
        """STRUCTURE: vol=2.5, pressure=80 → MOMENTUM_OVERRIDE passes."""
        r = self._run_path('STRUCTURE', vol_ratio=2.5, pressure_score=80)
        self.assertNotIn('STAGE2_NO_STRUCTURE', r.get('defer_reason', ''))

    # ── MOMENTUM path defers ──────────────────────────────────────────────────

    def test_momentum_path_no_struct_no_breakout_defers(self):
        """MOMENTUM: no structure, vol=1.3 (no breakout), pressure=50 → DEFER."""
        r = self._run_path('MOMENTUM', vol_ratio=1.3, pressure_score=50,
                           breakout_res=0, current_price=0.001)
        self.assertFalse(r['passed'])
        self.assertIn('STAGE2_NO_STRUCTURE', r.get('defer_reason', ''))

    def test_momentum_path_with_breakout_bypasses_guard(self):
        """MOMENTUM: vol=1.6, price > resistance → breakout confirmed → guard bypassed."""
        r = self._run_path('MOMENTUM', vol_ratio=1.6, pressure_score=45,
                           breakout_res=0.00050, current_price=0.00060)
        self.assertNotIn('STAGE2_NO_STRUCTURE', r.get('defer_reason', ''))

    def test_momentum_path_fallback_breakout_bypasses_guard(self):
        """MOMENTUM: res=0, diagonal_break=True, price_chg=3% → fallback fires → guard bypassed."""
        r = self._run_path('MOMENTUM', vol_ratio=1.6, pressure_score=45,
                           breakout_res=0, current_price=0.001,
                           diagonal_break=True, price_chg=3.0)
        self.assertNotIn('STAGE2_NO_STRUCTURE', r.get('defer_reason', ''))

    def test_momentum_path_momentum_override_passes(self):
        """MOMENTUM: vol=1.8, pressure=60, no structure, no breakout → MOMENTUM_OVERRIDE."""
        r = self._run_path('MOMENTUM', vol_ratio=1.8, pressure_score=60,
                           breakout_res=0, current_price=0.001)
        self.assertNotIn('STAGE2_NO_STRUCTURE', r.get('defer_reason', ''))

    # ── Source checks ──────────────────────────────────────────────────────────

    def test_stage2_no_structure_in_source_twice(self):
        """STAGE2_NO_STRUCTURE must appear in both MOMENTUM and STRUCTURE branches."""
        with open(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'entry_gates.py')) as f:
            src = f.read()
        self.assertGreaterEqual(src.count('STAGE2_NO_STRUCTURE'), 2)

    def test_s2_has_structure_defined_once_before_split(self):
        """_s2_has_structure computed exactly once before the momentum/structure split."""
        with open(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'entry_gates.py')) as f:
            src = f.read()
        self.assertEqual(src.count('_s2_has_structure = bool('), 1)


# ══════════════════════════════════════════════════════════════════════════════
#  3. Breakout Resistance Fallback
# ══════════════════════════════════════════════════════════════════════════════

class TestBreakoutResistanceFallback(unittest.TestCase):
    """
    When resistance=0, the MOMENTUM fast-track can still fire via fallback:
    (diagonal_break OR expansion_phase) AND (price_chg>=2% OR range_expansion).
    When resistance>0 but price<resistance, fallback is suppressed.
    """

    def _run_momentum(self, diagonal_break=False, expansion_phase=False,
                      price_chg_5m=0.0, range_expansion=False,
                      resistance=0.0, current_price=0.001, vol_ratio=1.6,
                      confirmed_pattern=None, support_level=0.0,
                      stage_score=25):
        """
        MOMENTUM path helper.
        Uses _momentum_candles(spike_ratio=vol_ratio) so the MOMENTUM vol calculation
        (last candle vs prior avg) produces the desired vol_ratio from candle data.
        """
        eg = _make_gates()
        eg._compute_structure_pattern_score.return_value = 18
        eg._compute_signal_type.return_value = 'EARLY'
        td = _base_token(
            pipeline_path='MOMENTUM',
            confirmed_pattern=confirmed_pattern,
            support_level=support_level,
            pressure_score=50,
            vol_ratio=vol_ratio,
            age_min=30,
            prior_pump_pct=50,
            stage_score=stage_score,
        )
        td['price_change_5min_pct'] = price_chg_5m
        if range_expansion:
            td['range_expansion'] = True
        cd = _base_chart(
            support_level=support_level,
            resistance_level=resistance,
            current_price=current_price,
            vol_ratio=vol_ratio,
            diagonal_break=diagonal_break,
            expansion_phase=expansion_phase,
            range_expansion=range_expansion,
            price_change_5m=price_chg_5m,
        )
        # Use spike candles so MOMENTUM vol computation gives vol_ratio>=1.5
        candles = _momentum_candles(spike_ratio=max(vol_ratio, 1.6))
        return _run(eg, td, cd, candle_data=candles)

    # ── Fallback fires → entry_type='BREAKOUT' ───────────────────────────────

    def test_diagonal_break_plus_price_chg(self):
        """res=0, diagonal_break=True, price_chg=3% → BREAKOUT fast-track fires → entry_type=BREAKOUT."""
        r = self._run_momentum(diagonal_break=True, price_chg_5m=3.0,
                               resistance=0, vol_ratio=1.6, stage_score=35)
        self.assertEqual(r.get('entry_type'), 'BREAKOUT',
                         f"Breakout fallback (diagonal+price) must set entry_type=BREAKOUT; result={r}")

    def test_expansion_phase_plus_price_chg(self):
        """res=0, expansion_phase=True, price_chg=2.5% → fallback fires → entry_type=BREAKOUT."""
        r = self._run_momentum(expansion_phase=True, price_chg_5m=2.5,
                               resistance=0, vol_ratio=1.6, stage_score=35)
        self.assertEqual(r.get('entry_type'), 'BREAKOUT',
                         f"Breakout fallback (expansion+price) must set entry_type=BREAKOUT; result={r}")

    def test_diagonal_break_plus_range_expansion(self):
        """res=0, diagonal_break=True, range_expansion=True, price_chg=0% → fallback fires → BREAKOUT."""
        r = self._run_momentum(diagonal_break=True, range_expansion=True,
                               price_chg_5m=0.0, resistance=0, vol_ratio=1.6, stage_score=35)
        self.assertEqual(r.get('entry_type'), 'BREAKOUT',
                         "Diagonal break + range_expansion (no price change) must fire breakout fallback")

    def test_expansion_phase_plus_range_expansion_no_price_chg(self):
        """res=0, expansion_phase=True, range_expansion=True → fallback fires without price change."""
        r = self._run_momentum(expansion_phase=True, range_expansion=True,
                               price_chg_5m=0.5, resistance=0, vol_ratio=1.6, stage_score=35)
        self.assertEqual(r.get('entry_type'), 'BREAKOUT',
                         "expansion_phase + range_expansion must fire fallback even with low price_chg")

    def test_exactly_at_2pct_price_threshold(self):
        """price_chg=2.0% exactly meets the threshold → fallback fires → BREAKOUT."""
        r = self._run_momentum(diagonal_break=True, price_chg_5m=2.0,
                               resistance=0, vol_ratio=1.6, stage_score=35)
        self.assertEqual(r.get('entry_type'), 'BREAKOUT',
                         "price_change_5m=2.0% exactly must meet the >= 2.0 threshold")

    # ── Noise filter: fallback suppressed ─────────────────────────────────────

    def test_diagonal_break_but_low_price_chg_no_range_exp(self):
        """diagonal_break=True but price_chg=1.5% and no range_expansion → fallback suppressed."""
        r = self._run_momentum(diagonal_break=True, price_chg_5m=1.5,
                               range_expansion=False, resistance=0, vol_ratio=1.6)
        self.assertNotEqual(r.get('entry_type'), 'BREAKOUT',
                            "price_chg < 2% AND no range_expansion must suppress diagonal breakout fallback")

    def test_no_diagonal_no_expansion_not_confirmed(self):
        """res=0, neither diagonal nor expansion signal → fallback does not fire."""
        r = self._run_momentum(diagonal_break=False, expansion_phase=False,
                               price_chg_5m=5.0, resistance=0, vol_ratio=1.8)
        self.assertNotEqual(r.get('entry_type'), 'BREAKOUT',
                            "Without diagonal or expansion, breakout fast-track must not fire via fallback")

    def test_resistance_present_price_below_fallback_suppressed(self):
        """res>0 but last-candle close < res → fallback suppressed (not broken out).
        Note: MOMENTUM path reads _current from last candle close (not chart_data current_price).
        _momentum_candles(spike_ratio=1.6) sets last close=0.0014; resistance=0.0020 keeps it below.
        """
        r = self._run_momentum(diagonal_break=True, price_chg_5m=3.0,
                               resistance=0.0020, current_price=0.0008,
                               vol_ratio=1.6)
        self.assertNotEqual(r.get('entry_type'), 'BREAKOUT',
                            "Resistance detected but last-candle close below it: "
                            "breakout fallback must be suppressed")

    def test_resistance_above_price_normal_breakout(self):
        """res>0, price>res → standard resistance-break path fires (original logic intact)."""
        r = self._run_momentum(resistance=0.0010, current_price=0.0012,
                               diagonal_break=False, price_chg_5m=0.0,
                               vol_ratio=1.6, stage_score=35)
        self.assertEqual(r.get('entry_type'), 'BREAKOUT',
                         "Standard resistance-break path must still fire when price > resistance")

    # ── Source checks ──────────────────────────────────────────────────────────

    def test_range_expansion_in_source(self):
        """range_expansion must be checked as alternate expansion confirmation."""
        with open(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'entry_gates.py')) as f:
            src = f.read()
        self.assertIn('range_expansion', src)

    def test_expansion_confirmed_or_condition_in_source(self):
        """Source must use OR logic for expansion confirmation (price OR range_expansion)."""
        with open(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'entry_gates.py')) as f:
            src = f.read()
        self.assertIn('_expansion_confirmed', src,
                      "_expansion_confirmed variable must be used in breakout fallback")

    def test_breakout_fallback_fired_log_in_source(self):
        """BREAKOUT_FALLBACK_FIRED observability log must be present."""
        with open(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'entry_gates.py')) as f:
            src = f.read()
        self.assertIn('BREAKOUT_FALLBACK_FIRED', src)

    def test_breakout_no_resistance_log_in_source(self):
        """BREAKOUT_NO_RESISTANCE debug log must be present."""
        with open(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'entry_gates.py')) as f:
            src = f.read()
        self.assertIn('BREAKOUT_NO_RESISTANCE', src)

    def test_res_zero_guard_in_source(self):
        """Fallback must guard against res == 0 (not applied when resistance is detected)."""
        with open(os.path.join(os.path.dirname(os.path.dirname(__file__)), 'entry_gates.py')) as f:
            src = f.read()
        self.assertIn('_res == 0', src)


if __name__ == '__main__':
    unittest.main()
