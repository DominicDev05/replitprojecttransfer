-- ========================================
-- PRODUCTION DATABASE MIGRATION
-- Add 5-Stage Intelligent Profit-Taking Columns
-- Date: Oct 31, 2025
-- ========================================

-- Run this SQL in your PRODUCTION database to enable tiered prediction data storage

BEGIN;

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

-- Stage 5: Decision Reasoning (full traceability)
ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS decision_primary_factors TEXT;

-- Create indexes for fast querying
CREATE INDEX IF NOT EXISTS idx_exit_chart_dump_severity ON exit_chart_patterns(dump_severity);
CREATE INDEX IF NOT EXISTS idx_exit_chart_recovery ON exit_chart_patterns(recovery_potential);
CREATE INDEX IF NOT EXISTS idx_exit_chart_market_state ON exit_chart_patterns(market_state);

COMMIT;

-- ========================================
-- VERIFICATION QUERIES
-- ========================================

-- Run these to verify the migration succeeded:

-- 1. Check all new columns exist
SELECT column_name, data_type 
FROM information_schema.columns 
WHERE table_name = 'exit_chart_patterns' 
AND column_name IN (
  'market_state',
  'dump_severity',
  'expected_dump_pct',
  'dump_prediction_confidence',
  'recovery_potential',
  'recovery_classification',
  'historical_cohort_size',
  'historical_recovery_rate',
  'historical_avg_drawdown',
  'historical_missed_upside',
  'historical_match_confidence',
  'decision_primary_factors'
)
ORDER BY column_name;

-- Expected: 12 rows

-- 2. Check indexes were created
SELECT indexname 
FROM pg_indexes 
WHERE tablename = 'exit_chart_patterns' 
AND indexname IN (
  'idx_exit_chart_dump_severity',
  'idx_exit_chart_recovery',
  'idx_exit_chart_market_state'
);

-- Expected: 3 rows
