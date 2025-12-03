-- ============================================================================
-- ONBOARDING MODE MIGRATION (Dec 3, 2025)
-- Adds training_excluded column to mark corrupted/incomplete data
-- Run this in your Production Database via the Database tab
-- ============================================================================

-- Add training_excluded column to entry_chart_patterns
ALTER TABLE entry_chart_patterns 
ADD COLUMN IF NOT EXISTS training_excluded BOOLEAN DEFAULT FALSE;

-- Add training_excluded column to token_performance  
ALTER TABLE token_performance 
ADD COLUMN IF NOT EXISTS training_excluded BOOLEAN DEFAULT FALSE;

-- ============================================================================
-- MARK OLD CORRUPTED DATA AS EXCLUDED FROM TRAINING
-- These rows have NULL AI learning fields and should not train the model
-- ============================================================================

-- Mark entry_chart_patterns with missing AI fields as training_excluded
UPDATE entry_chart_patterns 
SET training_excluded = TRUE 
WHERE ai_confidence IS NULL 
   OR conviction_score IS NULL 
   OR lifecycle_stage IS NULL;

-- Mark token_performance with missing AI fields as training_excluded
UPDATE token_performance 
SET training_excluded = TRUE 
WHERE signal_category IS NULL 
   OR signal_category = 'UNKNOWN'
   OR entry_confidence IS NULL;

-- ============================================================================
-- VERIFICATION QUERIES (run after migration)
-- ============================================================================

-- Check how many rows were marked as excluded
-- SELECT 
--     'entry_chart_patterns' as table_name,
--     SUM(CASE WHEN training_excluded = TRUE THEN 1 ELSE 0 END) as excluded,
--     SUM(CASE WHEN training_excluded = FALSE OR training_excluded IS NULL THEN 1 ELSE 0 END) as included,
--     COUNT(*) as total
-- FROM entry_chart_patterns
-- UNION ALL
-- SELECT 
--     'token_performance' as table_name,
--     SUM(CASE WHEN training_excluded = TRUE THEN 1 ELSE 0 END) as excluded,
--     SUM(CASE WHEN training_excluded = FALSE OR training_excluded IS NULL THEN 1 ELSE 0 END) as included,
--     COUNT(*) as total
-- FROM token_performance;
