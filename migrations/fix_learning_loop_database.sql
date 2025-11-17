-- ================================================================================
-- DATABASE MIGRATION: Fix Learning Loop - Add Missing Columns
-- Date: November 17, 2025
-- Purpose: Add missing passive learning columns to enable AI learning from mistakes
-- ================================================================================
--
-- CRITICAL ISSUE DIAGNOSIS:
-- - exit_signals table missing: peak_mc_after_exit, peak_roi_after_exit, missed_upside_pct
-- - exit_chart_patterns table missing: All 47 new columns added on Nov 15
-- - Result: Passive learning tracker crashes when trying to save data
-- - Impact: AI cannot learn from missed opportunities (e.g., MORA +100% pump)
--
-- ================================================================================

-- ============================================================
-- PART 1: Add Missing Columns to exit_signals Table
-- ============================================================

-- These columns enable passive learning to track what happened AFTER we exited
ALTER TABLE exit_signals
ADD COLUMN IF NOT EXISTS peak_mc_after_exit DOUBLE PRECISION;

ALTER TABLE exit_signals
ADD COLUMN IF NOT EXISTS peak_roi_after_exit DOUBLE PRECISION;

ALTER TABLE exit_signals
ADD COLUMN IF NOT EXISTS missed_upside_pct DOUBLE PRECISION;

-- Add comments for clarity
COMMENT ON COLUMN exit_signals.peak_mc_after_exit IS 'Highest market cap reached after exit (passive learning tracker)';
COMMENT ON COLUMN exit_signals.peak_roi_after_exit IS 'Highest ROI if we had held - enables "sold too early" detection';
COMMENT ON COLUMN exit_signals.missed_upside_pct IS 'How much profit we missed by exiting (peak_roi - exit_roi) - AI learning metric';

-- ============================================================
-- PART 2: Verify All exit_chart_patterns Columns Exist
-- ============================================================

-- 5-Stage Intelligent Profit-Taking Columns (from Nov 15, 2025 update)

-- Stage 1: Market State Classification
ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS market_state VARCHAR(50);

-- Stage 2: Dump Depth Prediction
ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS dump_severity VARCHAR(20);

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS expected_dump_pct DOUBLE PRECISION;

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS dump_prediction_confidence DOUBLE PRECISION;

-- Stage 3: Recovery Potential Scoring
ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS recovery_potential DOUBLE PRECISION;

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS recovery_classification VARCHAR(20);

-- Stage 4: Historical Learning Data
ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS historical_cohort_size INTEGER;

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS historical_recovery_rate DOUBLE PRECISION;

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS historical_avg_drawdown DOUBLE PRECISION;

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS historical_missed_upside DOUBLE PRECISION;

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS historical_match_confidence DOUBLE PRECISION;

-- Stage 5: Decision Reasoning
ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS decision_primary_factors TEXT;

-- Smart Exit AI Learning System Columns

-- PART 1: Exit Score Component Breakdown
ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS exit_score_trend DOUBLE PRECISION;

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS exit_score_structure DOUBLE PRECISION;

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS exit_score_momentum DOUBLE PRECISION;

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS exit_score_volatility DOUBLE PRECISION;

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS exit_score_ml_risk DOUBLE PRECISION;

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS exit_score_final DOUBLE PRECISION;

-- PART 2: Chart-Aware HOLD Boost Data
ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS is_at_support_in_uptrend BOOLEAN;

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS hold_boost_applied BOOLEAN DEFAULT FALSE;

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS hold_boost_amount DOUBLE PRECISION;

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS action_recommendation VARCHAR(50);

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS action_confidence DOUBLE PRECISION;

-- PART 3: Enhanced Technical Context
ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS trend_structure VARCHAR(50);

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS price_at_support BOOLEAN;

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS price_at_resistance BOOLEAN;

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS momentum_strength DOUBLE PRECISION;

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS nearest_support_price DOUBLE PRECISION;

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS nearest_resistance_price DOUBLE PRECISION;

-- PART 4: Post-Exit Outcome Tracking
ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS roi_1h_after_exit DOUBLE PRECISION;

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS roi_4h_after_exit DOUBLE PRECISION;

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS roi_24h_after_exit DOUBLE PRECISION;

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS price_1h_after_exit DOUBLE PRECISION;

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS price_4h_after_exit DOUBLE PRECISION;

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS price_24h_after_exit DOUBLE PRECISION;

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS was_premature_exit BOOLEAN;

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS missed_upside_pct DOUBLE PRECISION;

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS exit_quality_score DOUBLE PRECISION;

-- PART 5: Context Data for ML Models
ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS market_cap_at_exit DOUBLE PRECISION;

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS liquidity_at_exit DOUBLE PRECISION;

ALTER TABLE exit_chart_patterns
ADD COLUMN IF NOT EXISTS volume_24h_at_exit DOUBLE PRECISION;

-- ============================================================
-- PART 3: Create Indexes for Performance
-- ============================================================

-- Indexes for passive learning queries (if they don't exist)
CREATE INDEX IF NOT EXISTS idx_exit_signals_peak_roi ON exit_signals(peak_roi_after_exit);
CREATE INDEX IF NOT EXISTS idx_exit_signals_missed_upside ON exit_signals(missed_upside_pct);

-- Indexes for exit chart patterns learning queries
CREATE INDEX IF NOT EXISTS idx_exit_chart_dump_severity ON exit_chart_patterns(dump_severity);
CREATE INDEX IF NOT EXISTS idx_exit_chart_recovery ON exit_chart_patterns(recovery_potential);
CREATE INDEX IF NOT EXISTS idx_exit_chart_market_state ON exit_chart_patterns(market_state);
CREATE INDEX IF NOT EXISTS idx_exit_is_at_support_uptrend ON exit_chart_patterns(is_at_support_in_uptrend);
CREATE INDEX IF NOT EXISTS idx_exit_action_recommendation ON exit_chart_patterns(action_recommendation);
CREATE INDEX IF NOT EXISTS idx_exit_was_premature ON exit_chart_patterns(was_premature_exit);
CREATE INDEX IF NOT EXISTS idx_exit_quality_score ON exit_chart_patterns(exit_quality_score);
CREATE INDEX IF NOT EXISTS idx_exit_hold_boost_applied ON exit_chart_patterns(hold_boost_applied);
CREATE INDEX IF NOT EXISTS idx_exit_trend_structure ON exit_chart_patterns(trend_structure);

-- ============================================================
-- PART 4: Verification - Count Columns
-- ============================================================

-- Query to verify exit_signals has the new columns
SELECT 'exit_signals columns check:' as status;
SELECT column_name, data_type 
FROM information_schema.columns 
WHERE table_name = 'exit_signals' 
  AND column_name IN ('peak_mc_after_exit', 'peak_roi_after_exit', 'missed_upside_pct')
ORDER BY column_name;

-- Query to verify exit_chart_patterns has all columns
SELECT 'exit_chart_patterns columns check:' as status;
SELECT COUNT(*) as total_columns
FROM information_schema.columns 
WHERE table_name = 'exit_chart_patterns';

-- Expected: 64+ columns for exit_chart_patterns

SELECT 'Migration complete!' as status;
