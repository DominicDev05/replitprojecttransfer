-- ========================================================================
-- VERIFICATION QUERIES
-- ========================================================================
-- Run these AFTER all 3 batches complete successfully
-- Each query should return rows showing the new columns/tables

-- ========================================================================
-- QUERY 1: Verify exit_signals has new columns
-- ========================================================================
-- Expected: 5 rows showing the new passive learning columns

SELECT column_name, data_type, is_nullable
FROM information_schema.columns 
WHERE table_name = 'exit_signals' 
  AND column_name IN ('roi_7d_later', 'missed_roi_pct', 'exit_quality_score', 'ai_learned_at', 'learning_outcome')
ORDER BY column_name;

-- ========================================================================
-- QUERY 2: Verify passive_learning_states table exists
-- ========================================================================
-- Expected: ~30 rows showing all columns in the table

SELECT column_name, data_type, is_nullable
FROM information_schema.columns 
WHERE table_name = 'passive_learning_states'
ORDER BY ordinal_position;

-- ========================================================================
-- QUERY 3: Verify exit_strategy_ai_learning has all columns
-- ========================================================================
-- Expected: 7+ rows showing the new columns

SELECT column_name, data_type
FROM information_schema.columns 
WHERE table_name = 'exit_strategy_ai_learning'
  AND column_name IN ('pattern_id', 'pattern_version', 'metadata', 'sample_size', 'success_rate', 'avg_roi_achieved', 'avg_roi_missed')
ORDER BY column_name;

-- ========================================================================
-- QUERY 4: Count rows in each table (optional)
-- ========================================================================

SELECT 'exit_signals' as table_name, COUNT(*) as row_count FROM exit_signals
UNION ALL
SELECT 'passive_learning_states', COUNT(*) FROM passive_learning_states
UNION ALL
SELECT 'exit_strategy_ai_learning', COUNT(*) FROM exit_strategy_ai_learning;
