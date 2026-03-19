"""
Task #11 — SuperAI Pipeline Reposition & Data Enrichment
Tests for the new ENTRY PIPELINE DATA scoring section in SuperAIEngine.analyze_token().

Coverage:
  A. Pattern quality scoring (confirmed_pattern + pattern_confidence)
  B. Pressure score scoring
  C. Entry type quality scoring
  D. Signal tier scoring
  E. Stage 3 negative flags
  F. Ignition score scoring
  G. Fallback to legacy candlestick analysis when entry_type is absent
  H. Confidence factor traceability
  I. Locked components untouched by new section
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# ─────────────────────────────────────────────────────────────────────────────
# Minimal stubs so we can import and unit-test analyze_token() without a DB
# ─────────────────────────────────────────────────────────────────────────────

import types

# Stub adaptive_conviction_system before import
acs_mod = types.ModuleType('adaptive_conviction_system')
class _FakeACS:
    def enhanced_conviction_scoring(self, token_data):
        return (75.0, {'legacy_conviction': 11, 'factor_breakdown': {}})
acs_mod.AdaptiveConvictionSystem = _FakeACS
sys.modules['adaptive_conviction_system'] = acs_mod

# Stub buy_signal_ai_learning
bsal_mod = types.ModuleType('buy_signal_ai_learning')
sys.modules['buy_signal_ai_learning'] = bsal_mod

# Stub onboarding_mode so ONBOARDING_AVAILABLE = False
onb_mod = types.ModuleType('onboarding_mode')
onb_mod.is_onboarding_mode_active = lambda: False
onb_mod.get_active_thresholds = lambda: {'min_confidence': 40, 'min_conviction': 9}
sys.modules['onboarding_mode'] = onb_mod

# Stub logging_utils
lu_mod = types.ModuleType('logging_utils')
lu_mod.log_super_ai_decision = lambda **kw: None
sys.modules['logging_utils'] = lu_mod

# Now import the engine
from super_ai_engine import SuperAIEngine


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _make_engine():
    """Return a SuperAIEngine instance with no DB (historical data disabled)."""
    eng = SuperAIEngine.__new__(SuperAIEngine)
    eng.historical_data = []
    eng.db_session = None
    return eng


_BASE_TOKEN = {
    'name': 'TESTTOKEN',
    'address': '',
    'market_cap': 200_000,
    'liquidity': 40_000,        # liq/mc = 0.20 → no boost, no penalty
    'social_score': 50,
    'social_available': False,  # neutral, no boost
    'social_boost': 0,
    'age_hours': 3,             # 1-6h sweet spot → +5% age
    'volume_24h': 200_000,      # vol/mc = 1.0 → no manipulation penalty
    'volume_5min': 0,
    'tweet_count': 0,
    'unique_users': 0,
    'trending_acceleration': 1.0,
    'risk_score': 1,            # positive → no security penalty
    'trend_direction': 'neutral',
    'trend_score': 0,
    'current_price': 0.001,
    'dex_pair_count': None,
    'whale_activity_tier': None,
    'whale_buy_ratio': None,
    'top_holder_pct': None,
    'top5_combined_pct': None,
    'cluster_detection_failed': False,
}


def _analyze(extra: dict) -> dict:
    """Run analyze_token with base token data + overrides, return result."""
    eng = _make_engine()
    td = {**_BASE_TOKEN, **extra}
    return eng.analyze_token(td)


def _confidence(extra: dict) -> float:
    return _analyze(extra)['confidence']


def _factors(extra: dict) -> list:
    return _analyze(extra)['confidence_factors']


def _has_factor(factors: list, keyword: str) -> bool:
    return any(keyword.lower() in f.lower() for f in factors)


# ─────────────────────────────────────────────────────────────────────────────
# Baseline: no pipeline data → fallback path
# ─────────────────────────────────────────────────────────────────────────────

def test_no_pipeline_data_uses_fallback():
    """When entry_type is absent, result still returns without error (fallback path)."""
    result = _analyze({})
    assert 'confidence' in result, "analyze_token must return confidence"
    assert 'confidence_factors' in result, "must have confidence_factors"


# ─────────────────────────────────────────────────────────────────────────────
# A. Pattern quality
# ─────────────────────────────────────────────────────────────────────────────

def test_high_confidence_pattern_boost():
    """confirmed_pattern at ≥70% confidence → +20% applied (vs -8% for no pattern = +28 delta)."""
    base = _confidence({'entry_type': 'BREAKOUT', 'signal_tier': 'BUY', 'pressure_score': 50,
                        'confirmed_pattern': None, 'pattern_confidence': 0})
    result = _confidence({'entry_type': 'BREAKOUT', 'signal_tier': 'BUY', 'pressure_score': 50,
                          'confirmed_pattern': 'flat_base', 'pattern_confidence': 75})
    # Delta is 28 = +20 (high conf pattern) vs -8 (no pattern penalty)
    assert result - base == 28, (
        f"flat_base@75% vs no pattern: expected +28 delta (+20 vs -8). Got {result:.1f} vs {base:.1f}"
    )


def test_moderate_confidence_pattern_boost():
    """confirmed_pattern at 50-69% confidence → +12% applied (vs -8% for no pattern = +20 delta)."""
    base = _confidence({'entry_type': 'BREAKOUT', 'signal_tier': 'BUY', 'pressure_score': 50,
                        'confirmed_pattern': None, 'pattern_confidence': 0})
    result = _confidence({'entry_type': 'BREAKOUT', 'signal_tier': 'BUY', 'pressure_score': 50,
                          'confirmed_pattern': 'bull_flag', 'pattern_confidence': 60})
    # Delta is 20 = +12 (moderate conf pattern) vs -8 (no pattern penalty)
    assert result - base == 20, (
        f"bull_flag@60% vs no pattern: expected +20 delta (+12 vs -8). Got {result:.1f} vs {base:.1f}"
    )


def test_no_pattern_penalty():
    """No confirmed pattern → -8% penalty."""
    no_pattern = _confidence({'entry_type': 'BREAKOUT', 'signal_tier': 'BUY', 'pressure_score': 50,
                               'confirmed_pattern': None, 'pattern_confidence': 0})
    with_pattern = _confidence({'entry_type': 'BREAKOUT', 'signal_tier': 'BUY', 'pressure_score': 50,
                                 'confirmed_pattern': 'flat_base', 'pattern_confidence': 75})
    assert no_pattern == with_pattern - 20 - 8, (
        f"No pattern should be 28pts below high-confidence pattern. "
        f"Got diff={with_pattern - no_pattern:.1f}"
    )


def test_pattern_in_factors():
    """Pattern info appears in confidence_factors."""
    factors = _factors({'entry_type': 'SUPPORT', 'signal_tier': 'BUY',
                        'pressure_score': 55, 'confirmed_pattern': 'ascending_triangle',
                        'pattern_confidence': 72})
    assert _has_factor(factors, 'ascending_triangle'), \
        f"Pattern name should appear in factors. Got: {factors}"


# ─────────────────────────────────────────────────────────────────────────────
# B. Pressure score
# ─────────────────────────────────────────────────────────────────────────────

def test_high_pressure_boost():
    """pressure_score ≥ 70 → +12% applied."""
    low  = _confidence({'entry_type': 'TREND', 'signal_tier': 'BUY', 'pressure_score': 50,
                        'confirmed_pattern': 'flat_base', 'pattern_confidence': 75})
    high = _confidence({'entry_type': 'TREND', 'signal_tier': 'BUY', 'pressure_score': 75,
                        'confirmed_pattern': 'flat_base', 'pattern_confidence': 75})
    assert high == low + 6, (
        f"pressure 75 vs 50 should differ by +6% (12 vs 6). Got diff={high - low:.1f}"
    )


def test_low_pressure_penalty():
    """pressure_score < 30 → -10% applied."""
    mid  = _confidence({'entry_type': 'TREND', 'signal_tier': 'BUY', 'pressure_score': 50,
                        'confirmed_pattern': 'flat_base', 'pattern_confidence': 75})
    low  = _confidence({'entry_type': 'TREND', 'signal_tier': 'BUY', 'pressure_score': 20,
                        'confirmed_pattern': 'flat_base', 'pattern_confidence': 75})
    assert low == mid - 16, (
        f"pressure 20 vs 50 should differ by -16% (−10 vs +6). Got diff={mid - low:.1f}"
    )


def test_pressure_in_factors():
    """Pressure score appears in confidence_factors."""
    factors = _factors({'entry_type': 'BREAKOUT', 'signal_tier': 'BUY', 'pressure_score': 72,
                        'confirmed_pattern': 'bull_flag', 'pattern_confidence': 80})
    assert _has_factor(factors, 'pressure'), f"'pressure' should appear in factors. Got: {factors}"


# ─────────────────────────────────────────────────────────────────────────────
# C. Entry type quality
# ─────────────────────────────────────────────────────────────────────────────

def _entry_type_conf(et):
    return _confidence({'entry_type': et, 'signal_tier': 'BUY', 'pressure_score': 50,
                        'confirmed_pattern': 'flat_base', 'pattern_confidence': 75})


def test_breakout_entry_type_boost():
    """BREAKOUT → +8%."""
    assert _entry_type_conf('BREAKOUT') == _entry_type_conf('TREND') + 5, \
        "BREAKOUT should be +5% vs TREND"


def test_support_entry_type_boost():
    """SUPPORT → +5%."""
    assert _entry_type_conf('SUPPORT') == _entry_type_conf('TREND') + 2, \
        "SUPPORT should be +2% vs TREND"


def test_speculative_entry_type_penalty():
    """SPECULATIVE → -5%, which is 8% below BREAKOUT."""
    assert _entry_type_conf('SPECULATIVE') == _entry_type_conf('BREAKOUT') - 13, \
        "SPECULATIVE should be -13% vs BREAKOUT (+8 vs -5)"


def test_entry_type_in_factors():
    """Entry type appears in confidence_factors."""
    factors = _factors({'entry_type': 'BREAKOUT', 'signal_tier': 'BUY', 'pressure_score': 55,
                        'confirmed_pattern': 'flat_base', 'pattern_confidence': 75})
    assert _has_factor(factors, 'breakout'), f"'breakout' should appear in factors. Got: {factors}"


# ─────────────────────────────────────────────────────────────────────────────
# D. Signal tier
# ─────────────────────────────────────────────────────────────────────────────

def _tier_conf(tier):
    # Use TREND entry + pressure=35 (no boost/penalty) to keep baseline low enough
    # that STRONG_BUY (+15) doesn't clamp against the 100% ceiling
    return _confidence({'entry_type': 'TREND', 'signal_tier': tier, 'pressure_score': 35,
                        'confirmed_pattern': 'flat_base', 'pattern_confidence': 75})


def test_strong_buy_tier_boost():
    """STRONG_BUY → +15%, which is +7% more than BUY (+8%)."""
    assert _tier_conf('STRONG_BUY') == _tier_conf('BUY') + 7, \
        "STRONG_BUY should be +7% vs BUY (15 vs 8)"


def test_buy_tier_boost():
    """BUY tier → +8%, which is +6% more than SPECULATIVE (+2%)."""
    assert _tier_conf('BUY') == _tier_conf('SPECULATIVE') + 6, \
        "BUY should be +6% vs SPECULATIVE (8 vs 2)"


def test_speculative_tier_minimal_boost():
    """SPECULATIVE tier → +2% (still a boost, but minimal). Must use same inputs as _tier_conf()."""
    no_tier = _confidence({'entry_type': 'TREND', 'signal_tier': None, 'pressure_score': 35,
                           'confirmed_pattern': 'flat_base', 'pattern_confidence': 75})
    spec = _tier_conf('SPECULATIVE')
    assert spec == no_tier + 2, f"SPECULATIVE tier should add +2%. Got diff={spec - no_tier:.1f}"


def test_tier_in_factors():
    """Signal tier appears in confidence_factors."""
    factors = _factors({'entry_type': 'BREAKOUT', 'signal_tier': 'STRONG_BUY', 'pressure_score': 65,
                        'confirmed_pattern': 'flat_base', 'pattern_confidence': 75})
    assert _has_factor(factors, 'STRONG_BUY'), f"'STRONG_BUY' should appear in factors. Got: {factors}"


# ─────────────────────────────────────────────────────────────────────────────
# E. Stage 3 negative flags
# ─────────────────────────────────────────────────────────────────────────────

def _clean_conf():
    """Baseline: good entry with all Stage 3 flags off."""
    return _confidence({'entry_type': 'BREAKOUT', 'signal_tier': 'BUY', 'pressure_score': 55,
                        'confirmed_pattern': 'flat_base', 'pattern_confidence': 75,
                        's3_past_pump': False, 's3_wyckoff_weak': False, 's3_continuation_weak': False})


def test_past_pump_penalty():
    """s3_past_pump=True → -12% penalty."""
    with_pump = _confidence({'entry_type': 'BREAKOUT', 'signal_tier': 'BUY', 'pressure_score': 55,
                              'confirmed_pattern': 'flat_base', 'pattern_confidence': 75,
                              's3_past_pump': True, 's3_wyckoff_weak': False, 's3_continuation_weak': False})
    assert _clean_conf() - with_pump == 12, \
        f"s3_past_pump should apply -12%. Got diff={_clean_conf() - with_pump:.1f}"


def test_wyckoff_penalty():
    """s3_wyckoff_weak=True → -8% penalty."""
    with_wyck = _confidence({'entry_type': 'BREAKOUT', 'signal_tier': 'BUY', 'pressure_score': 55,
                              'confirmed_pattern': 'flat_base', 'pattern_confidence': 75,
                              's3_past_pump': False, 's3_wyckoff_weak': True, 's3_continuation_weak': False})
    assert _clean_conf() - with_wyck == 8, \
        f"s3_wyckoff_weak should apply -8%. Got diff={_clean_conf() - with_wyck:.1f}"


def test_continuation_weak_penalty():
    """s3_continuation_weak=True → -6% penalty."""
    with_cont = _confidence({'entry_type': 'BREAKOUT', 'signal_tier': 'BUY', 'pressure_score': 55,
                              'confirmed_pattern': 'flat_base', 'pattern_confidence': 75,
                              's3_past_pump': False, 's3_wyckoff_weak': False, 's3_continuation_weak': True})
    assert _clean_conf() - with_cont == 6, \
        f"s3_continuation_weak should apply -6%. Got diff={_clean_conf() - with_cont:.1f}"


def test_all_s3_flags_combine():
    """All three Stage 3 flags together → -26% cumulative penalty."""
    all_flags = _confidence({'entry_type': 'BREAKOUT', 'signal_tier': 'BUY', 'pressure_score': 55,
                              'confirmed_pattern': 'flat_base', 'pattern_confidence': 75,
                              's3_past_pump': True, 's3_wyckoff_weak': True, 's3_continuation_weak': True})
    assert _clean_conf() - all_flags == 26, \
        f"All S3 flags should combine to -26%. Got diff={_clean_conf() - all_flags:.1f}"


def test_past_pump_in_factors():
    """Past pump flag appears in confidence_factors."""
    factors = _factors({'entry_type': 'BREAKOUT', 'signal_tier': 'BUY', 'pressure_score': 55,
                        'confirmed_pattern': 'flat_base', 'pattern_confidence': 75,
                        's3_past_pump': True})
    assert _has_factor(factors, 'past pump'), f"'past pump' should appear in factors. Got: {factors}"


# ─────────────────────────────────────────────────────────────────────────────
# F. Ignition score
# ─────────────────────────────────────────────────────────────────────────────

def test_high_ignition_boost():
    """ignition_score ≥ 60 → +10%. Use low-baseline inputs to avoid clamping at 100."""
    # TREND + SPECULATIVE + pressure 35 → base ~80, plenty of room for +10
    no_ign  = _confidence({'entry_type': 'TREND', 'signal_tier': 'SPECULATIVE', 'pressure_score': 35,
                            'confirmed_pattern': 'flat_base', 'pattern_confidence': 75, 'ignition_score': 0})
    high_ign = _confidence({'entry_type': 'TREND', 'signal_tier': 'SPECULATIVE', 'pressure_score': 35,
                             'confirmed_pattern': 'flat_base', 'pattern_confidence': 75, 'ignition_score': 65})
    assert high_ign == no_ign + 10, \
        f"ignition_score=65 should add +10%. Got diff={high_ign - no_ign:.1f}"


def test_moderate_ignition_boost():
    """ignition_score 40-59 → +5%. Use low-baseline inputs to avoid clamping at 100."""
    no_ign  = _confidence({'entry_type': 'TREND', 'signal_tier': 'SPECULATIVE', 'pressure_score': 35,
                            'confirmed_pattern': 'flat_base', 'pattern_confidence': 75, 'ignition_score': 0})
    mod_ign = _confidence({'entry_type': 'TREND', 'signal_tier': 'SPECULATIVE', 'pressure_score': 35,
                            'confirmed_pattern': 'flat_base', 'pattern_confidence': 75, 'ignition_score': 45})
    assert mod_ign == no_ign + 5, \
        f"ignition_score=45 should add +5%. Got diff={mod_ign - no_ign:.1f}"


def test_ignition_in_factors():
    """Ignition score appears in confidence_factors."""
    factors = _factors({'entry_type': 'BREAKOUT', 'signal_tier': 'BUY', 'pressure_score': 55,
                        'confirmed_pattern': 'flat_base', 'pattern_confidence': 75, 'ignition_score': 70})
    assert _has_factor(factors, 'ignition'), f"'ignition' should appear in factors. Got: {factors}"


# ─────────────────────────────────────────────────────────────────────────────
# G. Fallback path
# ─────────────────────────────────────────────────────────────────────────────

def test_fallback_when_no_entry_type():
    """When entry_type is absent, fallback is used (no KeyError / crash)."""
    result = _analyze({'entry_type': None})
    assert isinstance(result.get('confidence'), float), "Should return float confidence even on fallback"


def test_fallback_does_not_use_pipeline_factors():
    """When entry_type is absent, pipeline-specific terms don't appear in factors."""
    factors = _factors({'entry_type': None})
    pipeline_terms = ['confirmed pattern', 'buying pressure', 'breakout entry', 'STRONG_BUY',
                      'pipeline verdict', 'past pump', 'ignition score']
    found = [t for t in pipeline_terms if _has_factor(factors, t)]
    assert not found, f"Fallback path should not produce pipeline factors, found: {found}"


# ─────────────────────────────────────────────────────────────────────────────
# H. Factor traceability
# ─────────────────────────────────────────────────────────────────────────────

def test_all_new_factors_appear():
    """A complete pipeline signal produces all six new factor categories."""
    factors = _factors({
        'entry_type': 'BREAKOUT',
        'signal_tier': 'STRONG_BUY',
        'pressure_score': 75,
        'confirmed_pattern': 'flat_base',
        'pattern_confidence': 80,
        'ignition_score': 70,
        's3_past_pump': True,
        's3_wyckoff_weak': True,
        's3_continuation_weak': True,
    })
    assert _has_factor(factors, 'flat_base'), "Pattern name missing from factors"
    assert _has_factor(factors, 'pressure'), "Pressure missing from factors"
    assert _has_factor(factors, 'breakout entry'), "Entry type missing from factors"
    assert _has_factor(factors, 'STRONG_BUY'), "Tier missing from factors"
    assert _has_factor(factors, 'past pump'), "Past pump flag missing from factors"
    assert _has_factor(factors, 'ignition'), "Ignition missing from factors"


# ─────────────────────────────────────────────────────────────────────────────
# I. Locked components: unchanged by new section
# ─────────────────────────────────────────────────────────────────────────────

def test_social_bonus_still_applied():
    """Social bonus still applies independently of pipeline data. Low-baseline to avoid clamping."""
    # TREND + SPECULATIVE + no pattern (-8) + pressure 35 → baseline ~52, safe for +15 social
    no_social = _confidence({'entry_type': 'TREND', 'signal_tier': 'SPECULATIVE', 'pressure_score': 35,
                              'confirmed_pattern': None, 'pattern_confidence': 0,
                              'social_available': False, 'social_boost': 0})
    with_social = _confidence({'entry_type': 'TREND', 'signal_tier': 'SPECULATIVE', 'pressure_score': 35,
                                'confirmed_pattern': None, 'pattern_confidence': 0,
                                'social_available': True, 'social_boost': 15})
    assert with_social == no_social + 15, \
        f"Social bonus of 15 should still add +15%. Got diff={with_social - no_social:.1f}"


def test_security_risk_still_applied():
    """Security risk penalty still applies independently."""
    safe = _confidence({'entry_type': 'BREAKOUT', 'signal_tier': 'BUY', 'pressure_score': 55,
                        'confirmed_pattern': 'flat_base', 'pattern_confidence': 75, 'risk_score': 1})
    risky = _confidence({'entry_type': 'BREAKOUT', 'signal_tier': 'BUY', 'pressure_score': 55,
                         'confirmed_pattern': 'flat_base', 'pattern_confidence': 75, 'risk_score': -3})
    assert safe > risky, "risk_score=-3 should reduce confidence vs risk_score=1"
    assert safe - risky == 20, f"risk_score=-3 should penalise -20%. Got diff={safe - risky:.1f}"


# ─────────────────────────────────────────────────────────────────────────────
# Runner
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    tests = [
        # A. Pattern quality
        test_high_confidence_pattern_boost,
        test_moderate_confidence_pattern_boost,
        test_no_pattern_penalty,
        test_pattern_in_factors,
        # B. Pressure score
        test_high_pressure_boost,
        test_low_pressure_penalty,
        test_pressure_in_factors,
        # C. Entry type
        test_breakout_entry_type_boost,
        test_support_entry_type_boost,
        test_speculative_entry_type_penalty,
        test_entry_type_in_factors,
        # D. Signal tier
        test_strong_buy_tier_boost,
        test_buy_tier_boost,
        test_speculative_tier_minimal_boost,
        test_tier_in_factors,
        # E. Stage 3 flags
        test_past_pump_penalty,
        test_wyckoff_penalty,
        test_continuation_weak_penalty,
        test_all_s3_flags_combine,
        test_past_pump_in_factors,
        # F. Ignition
        test_high_ignition_boost,
        test_moderate_ignition_boost,
        test_ignition_in_factors,
        # G. Fallback
        test_fallback_when_no_entry_type,
        test_fallback_does_not_use_pipeline_factors,
        # H. Traceability
        test_all_new_factors_appear,
        # I. Locked components
        test_social_bonus_still_applied,
        test_security_risk_still_applied,
        # Also: no-pipeline-data smoke test
        test_no_pipeline_data_uses_fallback,
    ]

    passed_count = 0
    failed_count = 0
    for t in tests:
        try:
            t()
            print(f"  ✅ PASS  {t.__name__}")
            passed_count += 1
        except Exception as exc:
            print(f"  ❌ FAIL  {t.__name__}: {exc}")
            failed_count += 1

    print(f"\n{'='*60}")
    print(f"  Task #11 Results: {passed_count}/{len(tests)} passed, {failed_count} failed")
    print(f"{'='*60}")
    if failed_count:
        sys.exit(1)
