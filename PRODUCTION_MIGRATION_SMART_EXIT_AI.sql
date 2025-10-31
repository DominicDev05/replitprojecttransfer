-- ========================================
-- PRODUCTION DATABASE MIGRATION
-- Smart Exit AI Learning System
-- Date: Oct 31, 2025
-- ========================================

-- PURPOSE: Enable comprehensive AI learning from exit decisions
-- IMPACT: Bot learns from every exit to improve timing and analysis
-- CRITICAL: This upgrade captures Smart Exit AI data (exit scores, HOLD boosts, post-exit outcomes)

-- Run this SQL in your PRODUCTION database (Reserved VM)
-- User: You must run this since only you have production database access

BEGIN;

-- ========================================
-- PART 1: Exit Score Component Breakdown
-- ========================================
-- Stores the weighted scoring formula breakdown for every exit decision
-- Formula: 0.35*trend + 0.30*structure + 0.15*momentum + 0.05*volatility + 0.15*ML

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS exit_score_trend FLOAT;
COMMENT ON COLUMN exit_chart_patterns.exit_score_trend IS 'Trend component score (0-1), weight=0.35';

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS exit_score_structure FLOAT;
COMMENT ON COLUMN exit_chart_patterns.exit_score_structure IS 'Support/resistance structure score (0-1), weight=0.30';

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS exit_score_momentum FLOAT;
COMMENT ON COLUMN exit_chart_patterns.exit_score_momentum IS 'Momentum strength score (0-1), weight=0.15';

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS exit_score_volatility FLOAT;
COMMENT ON COLUMN exit_chart_patterns.exit_score_volatility IS 'Memecoin volatility normalization score, weight=0.05';

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS exit_score_ml_risk FLOAT;
COMMENT ON COLUMN exit_chart_patterns.exit_score_ml_risk IS 'ML-predicted downside risk score, weight=0.15';

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS exit_score_final FLOAT;
COMMENT ON COLUMN exit_chart_patterns.exit_score_final IS 'Final weighted exit score (-1 to +1)';

-- ========================================
-- PART 2: Chart-Aware HOLD Boost Data
-- ========================================
-- Critical for PEENK scenario learning: tracks when bot should have held at support

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS is_at_support_in_uptrend BOOLEAN;
COMMENT ON COLUMN exit_chart_patterns.is_at_support_in_uptrend IS 'KEY FLAG: Price at support + uptrend detected (prevents premature exits)';

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS hold_boost_applied BOOLEAN DEFAULT FALSE;
COMMENT ON COLUMN exit_chart_patterns.hold_boost_applied IS 'Whether chart-aware HOLD boost was applied';

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS hold_boost_amount FLOAT;
COMMENT ON COLUMN exit_chart_patterns.hold_boost_amount IS 'HOLD score boost amount (+0.6 to +0.8)';

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS action_recommendation VARCHAR(50);
COMMENT ON COLUMN exit_chart_patterns.action_recommendation IS 'AI action: STRONG_HOLD, RIDE_VOLATILITY, CAUTION, SELL_ALL';

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS action_confidence FLOAT;
COMMENT ON COLUMN exit_chart_patterns.action_confidence IS 'Confidence in action recommendation (0-1)';

-- ========================================
-- PART 3: Enhanced Technical Context
-- ========================================
-- Detailed chart state for pattern learning

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS trend_structure VARCHAR(50);
COMMENT ON COLUMN exit_chart_patterns.trend_structure IS 'Trend classification: uptrend, downtrend, sideways, choppy';

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS price_at_support BOOLEAN;
COMMENT ON COLUMN exit_chart_patterns.price_at_support IS 'Price within ±5% of support level';

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS price_at_resistance BOOLEAN;
COMMENT ON COLUMN exit_chart_patterns.price_at_resistance IS 'Price within ±5% of resistance level';

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS momentum_strength FLOAT;
COMMENT ON COLUMN exit_chart_patterns.momentum_strength IS 'Buying/selling pressure strength (0-1)';

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS nearest_support_price FLOAT;
COMMENT ON COLUMN exit_chart_patterns.nearest_support_price IS 'Closest support level price';

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS nearest_resistance_price FLOAT;
COMMENT ON COLUMN exit_chart_patterns.nearest_resistance_price IS 'Closest resistance level price';

-- ========================================
-- PART 4: Post-Exit Outcome Tracking
-- ========================================
-- CRITICAL FOR LEARNING: Tracks what happened AFTER exit
-- Example: PEENK exited at -2.3%, but 1h later was +17% (premature exit!)

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS roi_1h_after_exit FLOAT;
COMMENT ON COLUMN exit_chart_patterns.roi_1h_after_exit IS 'Token ROI 1 hour after exit (identifies premature exits)';

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS roi_4h_after_exit FLOAT;
COMMENT ON COLUMN exit_chart_patterns.roi_4h_after_exit IS 'Token ROI 4 hours after exit';

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS roi_24h_after_exit FLOAT;
COMMENT ON COLUMN exit_chart_patterns.roi_24h_after_exit IS 'Token ROI 24 hours after exit';

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS price_1h_after_exit FLOAT;
COMMENT ON COLUMN exit_chart_patterns.price_1h_after_exit IS 'Token price 1h after exit (for ROI calculation)';

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS price_4h_after_exit FLOAT;
COMMENT ON COLUMN exit_chart_patterns.price_4h_after_exit IS 'Token price 4h after exit';

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS price_24h_after_exit FLOAT;
COMMENT ON COLUMN exit_chart_patterns.price_24h_after_exit IS 'Token price 24h after exit';

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS was_premature_exit BOOLEAN;
COMMENT ON COLUMN exit_chart_patterns.was_premature_exit IS 'TRUE if token pumped >20% after exit (learning signal)';

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS missed_upside_pct FLOAT;
COMMENT ON COLUMN exit_chart_patterns.missed_upside_pct IS 'How much upside we missed by exiting (PEENK = +19.3%)';

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS exit_quality_score FLOAT;
COMMENT ON COLUMN exit_chart_patterns.exit_quality_score IS 'Retrospective exit quality: 1.0=perfect timing, 0.0=terrible timing';

-- ========================================
-- PART 5: Context Data (for ML models)
-- ========================================

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS market_cap_at_exit FLOAT;
COMMENT ON COLUMN exit_chart_patterns.market_cap_at_exit IS 'Market cap at exit decision';

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS liquidity_at_exit FLOAT;
COMMENT ON COLUMN exit_chart_patterns.liquidity_at_exit IS 'Liquidity at exit decision';

ALTER TABLE exit_chart_patterns ADD COLUMN IF NOT EXISTS volume_24h_at_exit FLOAT;
COMMENT ON COLUMN exit_chart_patterns.volume_24h_at_exit IS '24h volume at exit decision';

-- ========================================
-- PART 6: Performance Indexes
-- ========================================
-- Fast queries for AI learning patterns

CREATE INDEX IF NOT EXISTS idx_exit_is_at_support_uptrend ON exit_chart_patterns(is_at_support_in_uptrend);
CREATE INDEX IF NOT EXISTS idx_exit_action_recommendation ON exit_chart_patterns(action_recommendation);
CREATE INDEX IF NOT EXISTS idx_exit_was_premature ON exit_chart_patterns(was_premature_exit);
CREATE INDEX IF NOT EXISTS idx_exit_quality_score ON exit_chart_patterns(exit_quality_score);
CREATE INDEX IF NOT EXISTS idx_exit_hold_boost_applied ON exit_chart_patterns(hold_boost_applied);
CREATE INDEX IF NOT EXISTS idx_exit_trend_structure ON exit_chart_patterns(trend_structure);

-- Composite index for pattern-based learning queries
CREATE INDEX IF NOT EXISTS idx_exit_learning_pattern ON exit_chart_patterns(
    is_at_support_in_uptrend, 
    trend_structure, 
    was_premature_exit
);

COMMIT;

-- ========================================
-- VERIFICATION QUERIES
-- ========================================

-- Run these to verify the migration succeeded:

-- 1. Check all new columns exist (should return 27 rows)
SELECT column_name, data_type, col_description('exit_chart_patterns'::regclass, ordinal_position) as description
FROM information_schema.columns 
WHERE table_name = 'exit_chart_patterns' 
AND column_name IN (
  -- Part 1: Exit Score Components
  'exit_score_trend',
  'exit_score_structure',
  'exit_score_momentum',
  'exit_score_volatility',
  'exit_score_ml_risk',
  'exit_score_final',
  -- Part 2: HOLD Boost Data
  'is_at_support_in_uptrend',
  'hold_boost_applied',
  'hold_boost_amount',
  'action_recommendation',
  'action_confidence',
  -- Part 3: Technical Context
  'trend_structure',
  'price_at_support',
  'price_at_resistance',
  'momentum_strength',
  'nearest_support_price',
  'nearest_resistance_price',
  -- Part 4: Post-Exit Outcomes
  'roi_1h_after_exit',
  'roi_4h_after_exit',
  'roi_24h_after_exit',
  'price_1h_after_exit',
  'price_4h_after_exit',
  'price_24h_after_exit',
  'was_premature_exit',
  'missed_upside_pct',
  'exit_quality_score',
  -- Part 5: Context Data
  'market_cap_at_exit',
  'liquidity_at_exit',
  'volume_24h_at_exit'
)
ORDER BY column_name;

-- Expected: 29 rows

-- 2. Check indexes were created (should return 7 rows)
SELECT indexname, indexdef
FROM pg_indexes 
WHERE tablename = 'exit_chart_patterns' 
AND indexname IN (
  'idx_exit_is_at_support_uptrend',
  'idx_exit_action_recommendation',
  'idx_exit_was_premature',
  'idx_exit_quality_score',
  'idx_exit_hold_boost_applied',
  'idx_exit_trend_structure',
  'idx_exit_learning_pattern'
)
ORDER BY indexname;

-- Expected: 7 rows

-- 3. Sample query: Find all premature exits at support in uptrend (PEENK scenarios)
SELECT 
    token_symbol,
    roi_at_exit,
    roi_1h_after_exit,
    missed_upside_pct,
    is_at_support_in_uptrend,
    hold_boost_applied,
    action_recommendation
FROM exit_chart_patterns
WHERE was_premature_exit = TRUE
  AND is_at_support_in_uptrend = TRUE
ORDER BY missed_upside_pct DESC
LIMIT 10;

-- This query identifies cases like PEENK where bot should have held!

-- ========================================
-- POST-MIGRATION: Next Steps
-- ========================================

-- After running this migration in PRODUCTION:
-- 1. Bot will start populating these columns on every exit
-- 2. AI will learn from exit patterns (support/resistance, trends)
-- 3. Post-exit tracking will identify premature exits
-- 4. ML models can train on exit_score components
-- 5. Bot improves over time with each exit!

-- Learning Examples:
-- - Query "When is_at_support_in_uptrend = TRUE, what % were premature exits?"
-- - "What exit_score_trend threshold prevents premature exits?"
-- - "Which action_recommendation (STRONG_HOLD, RIDE_VOLATILITY) has best outcomes?"
