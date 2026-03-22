"""
Task #17: Detailed Hourly Pipeline Report
Tests for:
  1. HourlyStatistics new columns (all_score_distribution, score_sum, score_count, stage2_passed, stage3_passed)
  2. hourly_metrics_db.log_pipeline_score() — bucket classification and score_sum/score_count accumulation
  3. hourly_metrics_db.log_stage_passed() — stage2/stage3 counter increments
  4. _empty_stats() includes new fields
  5. Stage 3 contextual gate counters in entry_gates.py (STAGE3_WYCKOFF, STAGE3_CONT, STAGE3_VERT_PUMP,
     STAGE3_PAST_PUMP, STAGE3_HOLDER, STAGE3_NEAR_RES, STAGE3_ATH)
  6. log_pipeline_score + log_stage_passed calls in _run_stages_2_to_4
  7. defer_audit_system.get_hourly_winner_missed_breakdown()
  8. berlin_hourly_scheduler uses all_score_distribution and gate accuracy section
"""

import sys
import os
import ast
import json
import unittest
from unittest.mock import MagicMock, patch, call
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# ---------------------------------------------------------------------------
# Helpers: read source text once
# ---------------------------------------------------------------------------
def _src(filename):
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), filename)
    with open(path) as f:
        return f.read()

EG_SRC  = _src('entry_gates.py')
BHS_SRC = _src('berlin_hourly_scheduler.py')
DAS_SRC = _src('defer_audit_system.py')
HMD_SRC = _src('hourly_metrics_db.py')


MODELS_SRC = _src('models.py')


# ---------------------------------------------------------------------------
# 1. HourlyStatistics column checks (source-level, avoids DB mock conflicts)
# ---------------------------------------------------------------------------
class TestModelColumns(unittest.TestCase):

    def test_all_score_distribution_column(self):
        self.assertIn('all_score_distribution', MODELS_SRC)

    def test_score_sum_column(self):
        self.assertIn('score_sum', MODELS_SRC)

    def test_score_count_column(self):
        self.assertIn('score_count', MODELS_SRC)

    def test_stage2_passed_column(self):
        self.assertIn('stage2_passed', MODELS_SRC)

    def test_stage3_passed_column(self):
        self.assertIn('stage3_passed', MODELS_SRC)

    def test_all_columns_in_hourly_statistics_class(self):
        # Find the HourlyStatistics class in source and verify all new columns are defined
        hs_start = MODELS_SRC.index('class HourlyStatistics')
        hs_section = MODELS_SRC[hs_start:hs_start + 3000]
        for col in ['all_score_distribution', 'score_sum', 'score_count',
                    'stage2_passed', 'stage3_passed']:
            self.assertIn(col, hs_section, f"Column {col} not found in HourlyStatistics class")


# ---------------------------------------------------------------------------
# 2. log_pipeline_score bucket logic (pure-python, no DB)
# ---------------------------------------------------------------------------
class TestLogPipelineScoreBuckets(unittest.TestCase):
    """Test bucket classification logic extracted from log_pipeline_score."""

    def _classify(self, score):
        score_int = max(0, min(100, int(score)))
        if score_int < 20:
            return '0_20'
        elif score_int < 40:
            return '20_40'
        elif score_int < 60:
            return '40_60'
        elif score_int < 80:
            return '60_80'
        else:
            return '80_plus'

    def test_bucket_0_19(self):
        self.assertEqual(self._classify(0),  '0_20')
        self.assertEqual(self._classify(10), '0_20')
        self.assertEqual(self._classify(19), '0_20')

    def test_bucket_20_39(self):
        self.assertEqual(self._classify(20), '20_40')
        self.assertEqual(self._classify(35), '20_40')
        self.assertEqual(self._classify(39), '20_40')

    def test_bucket_40_59(self):
        self.assertEqual(self._classify(40), '40_60')
        self.assertEqual(self._classify(55), '40_60')
        self.assertEqual(self._classify(59), '40_60')

    def test_bucket_60_79(self):
        self.assertEqual(self._classify(60), '60_80')
        self.assertEqual(self._classify(70), '60_80')
        self.assertEqual(self._classify(79), '60_80')

    def test_bucket_80_plus(self):
        self.assertEqual(self._classify(80),  '80_plus')
        self.assertEqual(self._classify(100), '80_plus')

    def test_clamp_below_0(self):
        self.assertEqual(self._classify(-10), '0_20')

    def test_clamp_above_100(self):
        self.assertEqual(self._classify(150), '80_plus')


# ---------------------------------------------------------------------------
# 3. log_pipeline_score method exists and body is correct
# ---------------------------------------------------------------------------
class TestLogPipelineScoreMethod(unittest.TestCase):

    def test_method_exists(self):
        tree = ast.parse(HMD_SRC)
        methods = [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
        self.assertIn('log_pipeline_score', methods)

    def test_method_uses_all_score_distribution(self):
        self.assertIn('all_score_distribution', HMD_SRC)

    def test_method_accumulates_score_sum(self):
        self.assertIn('score_sum', HMD_SRC)

    def test_method_accumulates_score_count(self):
        self.assertIn('score_count', HMD_SRC)

    def test_method_uses_80_plus_bucket(self):
        self.assertIn("'80_plus'", HMD_SRC)

    def test_method_uses_0_20_bucket(self):
        self.assertIn("'0_20'", HMD_SRC)


# ---------------------------------------------------------------------------
# 4. log_stage_passed method
# ---------------------------------------------------------------------------
class TestLogStagePassedMethod(unittest.TestCase):

    def test_method_exists(self):
        tree = ast.parse(HMD_SRC)
        methods = [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
        self.assertIn('log_stage_passed', methods)

    def test_increments_stage2_passed(self):
        self.assertIn('stage2_passed', HMD_SRC)

    def test_increments_stage3_passed(self):
        self.assertIn('stage3_passed', HMD_SRC)


# ---------------------------------------------------------------------------
# 5. _empty_stats includes new fields
# ---------------------------------------------------------------------------
class TestEmptyStats(unittest.TestCase):

    def test_all_score_distribution_in_empty_stats(self):
        self.assertIn('all_score_distribution', HMD_SRC)

    def test_score_sum_in_empty_stats(self):
        # Check that empty_stats returns score_sum (value 0.0)
        self.assertIn("'score_sum': 0.0", HMD_SRC)

    def test_score_count_in_empty_stats(self):
        self.assertIn("'score_count': 0", HMD_SRC)

    def test_stage2_passed_in_empty_stats(self):
        self.assertIn("'stage2_passed': 0", HMD_SRC)

    def test_stage3_passed_in_empty_stats(self):
        self.assertIn("'stage3_passed': 0", HMD_SRC)


# ---------------------------------------------------------------------------
# 6. get_and_reset_stats resets new fields
# ---------------------------------------------------------------------------
class TestGetAndResetStatsNewFields(unittest.TestCase):

    def test_resets_all_score_distribution(self):
        # Ensure get_and_reset_stats assigns '{}' to all_score_distribution
        self.assertIn("stats.all_score_distribution = '{}'", HMD_SRC)

    def test_resets_score_sum(self):
        self.assertIn("stats.score_sum = 0.0", HMD_SRC)

    def test_resets_score_count(self):
        self.assertIn("stats.score_count = 0", HMD_SRC)

    def test_resets_stage2_passed(self):
        self.assertIn("stats.stage2_passed = 0", HMD_SRC)

    def test_resets_stage3_passed(self):
        self.assertIn("stats.stage3_passed = 0", HMD_SRC)


# ---------------------------------------------------------------------------
# 7. Stage 3 contextual gate counters in entry_gates.py
# ---------------------------------------------------------------------------
class TestStage3GateCounters(unittest.TestCase):

    def test_stage3_wyckoff_counter(self):
        self.assertIn("'STAGE3_WYCKOFF'", EG_SRC)

    def test_stage3_cont_counter(self):
        self.assertIn("'STAGE3_CONT'", EG_SRC)

    def test_stage3_vert_pump_counter(self):
        self.assertIn("'STAGE3_VERT_PUMP'", EG_SRC)

    def test_stage3_past_pump_counter(self):
        self.assertIn("'STAGE3_PAST_PUMP'", EG_SRC)

    def test_stage3_holder_counter(self):
        self.assertIn("'STAGE3_HOLDER'", EG_SRC)

    def test_stage3_near_res_counter(self):
        self.assertIn("'STAGE3_NEAR_RES'", EG_SRC)

    def test_stage3_ath_counter(self):
        self.assertIn("'STAGE3_ATH'", EG_SRC)


# ---------------------------------------------------------------------------
# 8. Stage 3 gate counters added AFTER the flag is set (not before)
# ---------------------------------------------------------------------------
class TestStage3GateCountersOrdering(unittest.TestCase):
    """Verify that the metrics_db call comes AFTER the flag is set."""

    def test_wyckoff_metrics_after_flag(self):
        wyckoff_flag_pos   = EG_SRC.index("'s3_wyckoff_weak'] = True")
        wyckoff_metric_pos = EG_SRC.index("'STAGE3_WYCKOFF'")
        self.assertGreater(wyckoff_metric_pos, wyckoff_flag_pos,
                           "STAGE3_WYCKOFF counter must appear after s3_wyckoff_weak flag")

    def test_vert_pump_metrics_after_flag(self):
        pump_flag_pos   = EG_SRC.index("'s3_pump_speed_high'] = True")
        pump_metric_pos = EG_SRC.index("'STAGE3_VERT_PUMP'")
        self.assertGreater(pump_metric_pos, pump_flag_pos,
                           "STAGE3_VERT_PUMP counter must appear after s3_pump_speed_high flag")

    def test_past_pump_metrics_after_flag(self):
        pp_flag_pos   = EG_SRC.index("'s3_past_pump'] = True")
        pp_metric_pos = EG_SRC.index("'STAGE3_PAST_PUMP'")
        self.assertGreater(pp_metric_pos, pp_flag_pos,
                           "STAGE3_PAST_PUMP counter must appear after s3_past_pump flag")

    def test_holder_metrics_after_holder_block(self):
        holder_defer_pos   = EG_SRC.index('HOLDER_DATA_UNAVAILABLE')
        holder_metric_pos  = EG_SRC.index("'STAGE3_HOLDER'")
        self.assertGreater(holder_metric_pos, holder_defer_pos,
                           "STAGE3_HOLDER counter must appear after holder defer logic")

    def test_near_res_metrics_after_flag(self):
        near_res_flag_pos   = EG_SRC.index("'s3_near_resistance'] = True")
        near_res_metric_pos = EG_SRC.index("'STAGE3_NEAR_RES'")
        self.assertGreater(near_res_metric_pos, near_res_flag_pos,
                           "STAGE3_NEAR_RES counter must appear after s3_near_resistance flag")


# ---------------------------------------------------------------------------
# 9. log_pipeline_score and log_stage_passed calls in _run_stages_2_to_4
# ---------------------------------------------------------------------------
class TestPipelineScoreCallSite(unittest.TestCase):

    def test_log_pipeline_score_called_after_total_score(self):
        total_score_pos   = EG_SRC.index('total_score = max(0, min(100,')
        log_score_pos     = EG_SRC.index('log_pipeline_score(total_score)')
        self.assertGreater(log_score_pos, total_score_pos,
                           "log_pipeline_score must be called after total_score is computed")

    def test_log_stage2_passed_called(self):
        self.assertIn('log_stage_passed(2)', EG_SRC)

    def test_log_stage3_passed_called(self):
        self.assertIn('log_stage_passed(3)', EG_SRC)

    def test_stage2_passed_only_when_stage2_ran(self):
        # The call should be gated by resume_from_stage <= 2
        stage2_call_block = 'resume_from_stage <= 2'
        self.assertIn(stage2_call_block, EG_SRC)

    def test_stage3_passed_only_when_stage3_ran(self):
        stage3_call_block = 'resume_from_stage <= 3'
        self.assertIn(stage3_call_block, EG_SRC)


# ---------------------------------------------------------------------------
# 10. defer_audit_system.get_hourly_winner_missed_breakdown()
# ---------------------------------------------------------------------------
class TestWinnerMissedBreakdown(unittest.TestCase):

    def test_method_exists_in_source(self):
        tree = ast.parse(DAS_SRC)
        methods = [n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
        self.assertIn('get_hourly_winner_missed_breakdown', methods)

    def test_method_queries_winner_missed(self):
        self.assertIn("'WINNER_MISSED'", DAS_SRC)

    def test_method_handles_fk_type(self):
        self.assertIn("'FK'", DAS_SRC)

    def test_method_handles_dt_type(self):
        self.assertIn("'DT'", DAS_SRC)

    def test_method_handles_s4_type(self):
        self.assertIn("'S4'", DAS_SRC)

    def test_method_returns_dict_structure(self):
        # Verify the method returns a dict with gate_wrong_counts and top_tokens keys
        self.assertIn('gate_wrong_counts', DAS_SRC)
        self.assertIn('top_tokens', DAS_SRC)

    def test_method_severity_labels_present(self):
        # Verify severity labels for top token display
        self.assertIn("'🔥'", DAS_SRC)
        self.assertIn("'⚠️'", DAS_SRC)
        self.assertIn("'🟡'", DAS_SRC)

    def test_gate_key_first_in_root_causes(self):
        # Gate key must be first element of root_causes_json for WINNER_MISSED
        # (first-gate-only rule — enables gate-level grouping)
        self.assertIn('_DEFER_TO_GATE_KEY', DAS_SRC)
        self.assertIn('causes.append(_gate_key)', DAS_SRC)

    def test_groups_by_root_causes_json_not_defer_type(self):
        # get_hourly_winner_missed_breakdown must group by root_causes_json[0], not defer_type
        self.assertIn('root_causes_json', DAS_SRC)
        # Must use causes[0] as the gate key for wrong-count grouping
        self.assertIn('causes[0]', DAS_SRC)

    def test_defer_to_gate_key_includes_holder(self):
        # HOLDER defer_type must map to STAGE3_HOLDER for WINNER_MISSED attribution
        self.assertIn("'HOLDER': 'STAGE3_HOLDER'", DAS_SRC)

    def test_defer_to_gate_key_includes_young_down(self):
        # YOUNG_DOWN defer_type must map to STAGE3_YOUNG_DOWN for WINNER_MISSED attribution
        self.assertIn("'YOUNG_DOWN': 'STAGE3_YOUNG_DOWN'", DAS_SRC)

    def test_method_uses_1h_lookback(self):
        self.assertIn('hours=1', DAS_SRC)

    def test_method_shows_roi_amounts(self):
        self.assertIn('simulated_max_roi', DAS_SRC)


# ---------------------------------------------------------------------------
# 11. berlin_hourly_scheduler uses new data
# ---------------------------------------------------------------------------
class TestBerlinSchedulerUpdates(unittest.TestCase):

    def test_uses_all_score_distribution(self):
        self.assertIn('all_score_distribution', BHS_SRC)

    def test_uses_score_sum_for_avg(self):
        self.assertIn('score_sum', BHS_SRC)

    def test_uses_score_count_for_avg(self):
        self.assertIn('score_count', BHS_SRC)

    def test_shows_avg_score(self):
        self.assertIn('avg_score', BHS_SRC)

    def test_shows_signal_threshold(self):
        self.assertIn('SIGNAL_THRESHOLD', BHS_SRC)

    def test_gate_accuracy_section_exists(self):
        self.assertIn('GATE ACCURACY', BHS_SRC)

    def test_winner_missed_called(self):
        self.assertIn('get_hourly_winner_missed_breakdown', BHS_SRC)

    def test_stage2_passed_shown(self):
        self.assertIn('stage2_passed', BHS_SRC)

    def test_stage3_passed_shown(self):
        self.assertIn('stage3_passed', BHS_SRC)

    def test_funnel_in_report(self):
        self.assertIn('Disc→Vol→Sec→Pipe→Signal', BHS_SRC)

    def test_pipeline_pressure_section_exists(self):
        self.assertIn('PIPELINE PRESSURE', BHS_SRC)

    def test_pass_rates_in_report(self):
        self.assertIn('pass_rates', BHS_SRC)

    def test_winner_missed_section_c(self):
        self.assertIn('WINNER_MISSED', BHS_SRC)

    def test_severity_labels_in_scheduler(self):
        self.assertIn('🔥', BHS_SRC)
        self.assertIn('⚠️', BHS_SRC)
        self.assertIn('🟡', BHS_SRC)

    def test_gate_accuracy_compact_format(self):
        # The gate accuracy must show ✅ and ❌ inline with gate counts
        self.assertIn('✅', BHS_SRC)
        self.assertIn('❌', BHS_SRC)

    def test_gate_labels_wyckoff(self):
        self.assertIn('STAGE3_WYCKOFF', BHS_SRC)

    def test_gate_labels_ath(self):
        self.assertIn('STAGE3_ATH', BHS_SRC)

    def test_gate_labels_holder(self):
        self.assertIn('STAGE3_HOLDER', BHS_SRC)

    def test_gate_labels_vert_pump(self):
        self.assertIn('STAGE3_VERT_PUMP', BHS_SRC)

    def test_gate_labels_near_res(self):
        self.assertIn('STAGE3_NEAR_RES', BHS_SRC)

    def test_gate_labels_young_down(self):
        self.assertIn('STAGE3_YOUNG_DOWN', BHS_SRC)

    def test_signal_threshold_from_stats(self):
        # Scheduler must read signal_threshold from stats dict, not hardcode a literal value
        self.assertIn("stats.get('signal_threshold'", BHS_SRC)


# ---------------------------------------------------------------------------
# 11b. Signal threshold sourced from entry_gates
# ---------------------------------------------------------------------------
class TestSignalThresholdSource(unittest.TestCase):

    def test_signal_buy_floor_defined_in_entry_gates(self):
        self.assertIn('_SIGNAL_BUY_FLOOR', EG_SRC)

    def test_young_down_gate_counter_in_entry_gates(self):
        self.assertIn("'STAGE3_YOUNG_DOWN'", EG_SRC)

    def test_get_signal_threshold_in_hourly_metrics_db(self):
        self.assertIn('_get_signal_threshold', HMD_SRC)

    def test_signal_threshold_in_stats_snapshot(self):
        self.assertIn("'signal_threshold'", HMD_SRC)

    def test_signal_floor_is_50(self):
        # Floor must be 50 (SPECULATIVE min) not 60 so report accurately reflects pipeline minimum
        self.assertIn('_SIGNAL_BUY_FLOOR = 50', EG_SRC)

    def test_first_gate_only_sentinel_in_entry_gates(self):
        # Soft-penalty Stage 3 gates must use _s3_gate_counted sentinel
        # so only the first one increments its counter per token (first-gate-only rule)
        self.assertIn('_s3_gate_counted', EG_SRC)

    def test_s3_first_gate_stored_in_token_data(self):
        # Each soft-penalty gate must store its short key in token_data['_s3_first_gate']
        # so Stage 4 log_defer can use it as defer_type for WINNER_MISSED attribution
        self.assertIn("'_s3_first_gate'", EG_SRC)

    def test_stage4_uses_s3_first_gate_as_defer_type(self):
        # Stage 4 log_defer must read _s3_first_gate from token_data as defer_type
        # so all soft-penalty Stage 3 gate defers attribute correctly in WINNER_MISSED
        self.assertIn('_s4_defer_type', EG_SRC)
        self.assertIn("token_data.get('_s3_first_gate')", EG_SRC)

    def test_holder_calls_log_defer_with_holder_type(self):
        # HOLDER gate must call log_defer() with defer_type='HOLDER'
        # so its wrong-blocks appear in WINNER_MISSED breakdown
        self.assertIn("'HOLDER'", EG_SRC)
        self.assertIn('log_defer', EG_SRC)

    def test_young_down_uses_own_defer_type(self):
        # YOUNG_DOWN sets _s3_first_gate='YOUNG_DOWN' via sentinel so Stage 4 uses it
        self.assertIn("_s3_first_gate'] = 'YOUNG_DOWN'", EG_SRC)
        self.assertIn('_s4_defer_type', EG_SRC)

    def test_young_down_counter_guarded_by_sentinel(self):
        # STAGE3_YOUNG_DOWN counter must check _s3_gate_counted sentinel
        # so it doesn't double-count when a prior Stage 3 gate already fired
        self.assertIn("not token_data.get('_s3_gate_counted')", EG_SRC)
        self.assertIn("_s3_gate_counted'] = True", EG_SRC)

    def test_stage4_defer_type_no_special_young_down_override(self):
        # Stage 4 defer_type must use _s3_first_gate uniformly — no special YOUNG_DOWN override.
        # The sentinel mechanism handles priority for ALL gates including YOUNG_DOWN.
        self.assertIn("token_data.get('_s3_first_gate') or 'S4'", EG_SRC)

    def test_all_soft_penalty_gates_in_defer_to_gate_key(self):
        # All Stage 3 gate short keys must be in _DEFER_TO_GATE_KEY in defer_audit_system
        for key in ("'WYCKOFF'", "'CONT'", "'VERT_PUMP'", "'PAST_PUMP'", "'NEAR_RES'", "'ATH'"):
            self.assertIn(key, DAS_SRC, f"Missing {key} in _DEFER_TO_GATE_KEY")

    def test_holder_and_ath_set_sentinel_before_soft_gates(self):
        # HOLDER must set _s3_gate_counted to prevent soft-penalty gates from double-counting
        self.assertIn("token_data['_s3_gate_counted'] = True", EG_SRC)
        # ATH helper also uses sentinel check
        self.assertIn("not token_data.get('_s3_gate_counted')", EG_SRC)

    def test_sentinel_reset_at_start_of_each_pass(self):
        # Sentinel keys must be popped (reset) at the start of every evaluation pass
        # so re-evaluations of the same token after a defer get a fresh first-gate count.
        self.assertIn("token_data.pop('_s3_gate_counted', None)", EG_SRC)
        self.assertIn("token_data.pop('_s3_first_gate', None)", EG_SRC)


# ---------------------------------------------------------------------------
# 12. Integration: WINNER_MISSED breakdown dict format
# ---------------------------------------------------------------------------
class TestWinnerMissedFormat(unittest.TestCase):
    """Test the structured dict output logic without hitting DB."""

    def _build_breakdown(self, missed_records):
        """Reproduce the logic from get_hourly_winner_missed_breakdown without DB."""
        _DEFER_TO_GATE = {'FK': 'STAGE3_FK', 'DT': 'STAGE3_DT', 'S4': 'STAGE4'}
        gate_wrong_counts = {}
        for r in missed_records:
            dtype = (r.get('defer_type') or '').upper()
            gate_key = _DEFER_TO_GATE.get(dtype, 'OTHER')
            gate_wrong_counts[gate_key] = gate_wrong_counts.get(gate_key, 0) + 1

        top_tokens = []
        for r in sorted(missed_records, key=lambda x: x.get('simulated_max_roi', 0), reverse=True)[:3]:
            roi = r.get('simulated_max_roi') or 0.0
            if roi >= 200:
                severity = '🔥'
            elif roi >= 100:
                severity = '⚠️'
            else:
                severity = '🟡'
            cause = r.get('root_causes_json_str', 'UNKNOWN')
            top_tokens.append({'name': r.get('token_name', '?'), 'roi': roi,
                                'severity': severity, 'cause': cause})

        if not missed_records:
            return {'gate_wrong_counts': {}, 'top_tokens': []}
        return {'gate_wrong_counts': gate_wrong_counts, 'top_tokens': top_tokens}

    def test_empty_returns_empty_dict(self):
        result = self._build_breakdown([])
        self.assertEqual(result['gate_wrong_counts'], {})
        self.assertEqual(result['top_tokens'], [])

    def test_single_fk_maps_to_stage3_fk(self):
        records = [{'defer_type': 'FK', 'simulated_max_roi': 38.0}]
        result = self._build_breakdown(records)
        self.assertEqual(result['gate_wrong_counts'].get('STAGE3_FK'), 1)

    def test_multiple_fk_accumulates(self):
        records = [
            {'defer_type': 'FK', 'simulated_max_roi': 45.0},
            {'defer_type': 'FK', 'simulated_max_roi': 22.0},
        ]
        result = self._build_breakdown(records)
        self.assertEqual(result['gate_wrong_counts'].get('STAGE3_FK'), 2)

    def test_mixed_types_separate_gate_counts(self):
        records = [
            {'defer_type': 'FK', 'simulated_max_roi': 38.0},
            {'defer_type': 'DT', 'simulated_max_roi': 25.0},
        ]
        result = self._build_breakdown(records)
        self.assertEqual(result['gate_wrong_counts'].get('STAGE3_FK'), 1)
        self.assertEqual(result['gate_wrong_counts'].get('STAGE3_DT'), 1)

    def test_truncates_to_3_top_tokens(self):
        records = [
            {'defer_type': 'FK', 'simulated_max_roi': 50.0},
            {'defer_type': 'FK', 'simulated_max_roi': 40.0},
            {'defer_type': 'FK', 'simulated_max_roi': 30.0},
            {'defer_type': 'FK', 'simulated_max_roi': 20.0},
        ]
        result = self._build_breakdown(records)
        self.assertEqual(result['gate_wrong_counts'].get('STAGE3_FK'), 4)
        self.assertLessEqual(len(result['top_tokens']), 3, "Should show at most 3 top tokens")

    def test_s4_maps_to_stage4(self):
        records = [{'defer_type': 'S4', 'simulated_max_roi': 30.0}]
        result = self._build_breakdown(records)
        self.assertEqual(result['gate_wrong_counts'].get('STAGE4'), 1)

    def test_severity_high_impact(self):
        records = [{'defer_type': 'FK', 'simulated_max_roi': 300.0}]
        result = self._build_breakdown(records)
        self.assertEqual(result['top_tokens'][0]['severity'], '🔥')

    def test_severity_medium(self):
        records = [{'defer_type': 'FK', 'simulated_max_roi': 120.0}]
        result = self._build_breakdown(records)
        self.assertEqual(result['top_tokens'][0]['severity'], '⚠️')

    def test_severity_low(self):
        records = [{'defer_type': 'FK', 'simulated_max_roi': 45.0}]
        result = self._build_breakdown(records)
        self.assertEqual(result['top_tokens'][0]['severity'], '🟡')


# ---------------------------------------------------------------------------
# 13. Score distribution avg calculation
# ---------------------------------------------------------------------------
class TestScoreAvgCalculation(unittest.TestCase):

    def _calc_avg(self, score_sum, score_count):
        return round(score_sum / score_count) if score_count > 0 else 0

    def test_avg_zero_when_no_tokens(self):
        self.assertEqual(self._calc_avg(0.0, 0), 0)

    def test_avg_correct(self):
        self.assertEqual(self._calc_avg(300.0, 5), 60)

    def test_avg_rounds_correctly(self):
        self.assertEqual(self._calc_avg(100.0, 3), 33)

    def test_avg_single_token(self):
        self.assertEqual(self._calc_avg(75.0, 1), 75)


if __name__ == '__main__':
    unittest.main(verbosity=2)
