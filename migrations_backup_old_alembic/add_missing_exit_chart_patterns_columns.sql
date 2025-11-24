-- Migration: Add Missing Columns to exit_chart_patterns Table
-- Date: November 17, 2025
-- Purpose: Fix schema mismatch causing "column exit_chart_patterns.market_state does not exist" errors
--
-- SAFETY: All columns are added with NULL defaults, so existing data is preserved
-- RECOMMENDATION: Run this during low-traffic period

-- =============================================================================
-- PART 1: 5-Stage Intelligent Profit-Taking Data (Lines 772-791)
-- =============================================================================

-- Stage 1: Market State Classification
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS market_state VARCHAR(50);

-- Stage 2: Dump Depth Prediction
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS dump_severity VARCHAR(20);
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS expected_dump_pct FLOAT;
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS dump_prediction_confidence FLOAT;

-- Stage 3: Recovery Potential Scoring
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS recovery_potential FLOAT;
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS recovery_classification VARCHAR(20);

-- Stage 4: Historical Learning Data
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS historical_cohort_size INTEGER;
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS historical_recovery_rate FLOAT;
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS historical_avg_drawdown FLOAT;
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS historical_missed_upside FLOAT;
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS historical_match_confidence FLOAT;

-- Stage 5: Decision Reasoning
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS decision_primary_factors TEXT;

-- =============================================================================
-- PART 2: Exit Score Component Breakdown (Lines 795-800)
-- =============================================================================

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS exit_score_trend FLOAT;
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS exit_score_structure FLOAT;
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS exit_score_momentum FLOAT;
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS exit_score_volatility FLOAT;
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS exit_score_ml_risk FLOAT;
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS exit_score_final FLOAT;

-- =============================================================================
-- PART 3: Chart-Aware HOLD Boost Data (Lines 803-807)
-- =============================================================================

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS is_at_support_in_uptrend BOOLEAN;
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS hold_boost_applied BOOLEAN DEFAULT FALSE;
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS hold_boost_amount FLOAT;
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS action_recommendation VARCHAR(50);
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS action_confidence FLOAT;

-- =============================================================================
-- PART 4: Enhanced Technical Context (Lines 810-815)
-- =============================================================================

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS trend_structure VARCHAR(50);
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS price_at_support BOOLEAN;
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS price_at_resistance BOOLEAN;
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS momentum_strength FLOAT;
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS nearest_support_price FLOAT;
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS nearest_resistance_price FLOAT;

-- =============================================================================
-- PART 5: Post-Exit Outcome Tracking (Lines 818-826)
-- =============================================================================

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS roi_1h_after_exit FLOAT;
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS roi_4h_after_exit FLOAT;
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS roi_24h_after_exit FLOAT;
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS price_1h_after_exit FLOAT;
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS price_4h_after_exit FLOAT;
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS price_24h_after_exit FLOAT;
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS was_premature_exit BOOLEAN;
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS missed_upside_pct FLOAT;
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS exit_quality_score FLOAT;

-- =============================================================================
-- PART 6: Context Data for ML Models (Lines 829-831)
-- =============================================================================

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS market_cap_at_exit FLOAT;
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS liquidity_at_exit FLOAT;
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS volume_24h_at_exit FLOAT;

-- =============================================================================
-- PART 7: Create Indexes for Performance (Lines 842-849)
-- =============================================================================

CREATE INDEX IF NOT EXISTS idx_exit_chart_market_state ON exit_chart_patterns(market_state);
CREATE INDEX IF NOT EXISTS idx_exit_chart_dump_severity ON exit_chart_patterns(dump_severity);
CREATE INDEX IF NOT EXISTS idx_exit_chart_recovery ON exit_chart_patterns(recovery_potential);
CREATE INDEX IF NOT EXISTS idx_exit_is_at_support_uptrend ON exit_chart_patterns(is_at_support_in_uptrend);
CREATE INDEX IF NOT EXISTS idx_exit_action_recommendation ON exit_chart_patterns(action_recommendation);
CREATE INDEX IF NOT EXISTS idx_exit_was_premature ON exit_chart_patterns(was_premature_exit);
CREATE INDEX IF NOT EXISTS idx_exit_quality_score ON exit_chart_patterns(exit_quality_score);
CREATE INDEX IF NOT EXISTS idx_exit_hold_boost_applied ON exit_chart_patterns(hold_boost_applied);
CREATE INDEX IF NOT EXISTS idx_exit_trend_structure ON exit_chart_patterns(trend_structure);

-- =============================================================================
-- VERIFICATION QUERY
-- =============================================================================
-- Run this after migration to verify all columns exist:
-- 
-- SELECT column_name, data_type
-- FROM information_schema.columns
-- WHERE table_name = 'exit_chart_patterns'
-- ORDER BY ordinal_position;
--
-- Expected: Should show 50+ columns including market_state, dump_severity, etc.
