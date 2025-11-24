-- ============================================================
-- PRODUCTION DATABASE MIGRATION - Step by Step
-- ============================================================
-- Run each section ONE AT A TIME in Production Database GUI
-- Verify each step completes successfully before moving to next
-- ============================================================

-- ============================================================
-- STEP 1: Add monitoring_started_at column
-- ============================================================
ALTER TABLE monitoring_sessions 
ADD COLUMN IF NOT EXISTS monitoring_started_at TIMESTAMP DEFAULT NOW();

-- Verify Step 1 (should return 1 row):
SELECT column_name, data_type 
FROM information_schema.columns 
WHERE table_name = 'monitoring_sessions' 
AND column_name = 'monitoring_started_at';

-- ============================================================
-- STEP 2: Add monitoring_stopped_at column
-- ============================================================
ALTER TABLE monitoring_sessions 
ADD COLUMN IF NOT EXISTS monitoring_stopped_at TIMESTAMP;

-- Verify Step 2 (should return 1 row):
SELECT column_name, data_type 
FROM information_schema.columns 
WHERE table_name = 'monitoring_sessions' 
AND column_name = 'monitoring_stopped_at';

-- ============================================================
-- STEP 3: Add tp4_target column
-- ============================================================
ALTER TABLE monitoring_sessions 
ADD COLUMN IF NOT EXISTS tp4_target FLOAT;

-- Verify Step 3 (should return 1 row):
SELECT column_name, data_type 
FROM information_schema.columns 
WHERE table_name = 'monitoring_sessions' 
AND column_name = 'tp4_target';

-- ============================================================
-- STEP 4: Add stop_loss_threshold column
-- ============================================================
ALTER TABLE monitoring_sessions 
ADD COLUMN IF NOT EXISTS stop_loss_threshold FLOAT DEFAULT -50.0;

-- Verify Step 4 (should return 1 row):
SELECT column_name, data_type 
FROM information_schema.columns 
WHERE table_name = 'monitoring_sessions' 
AND column_name = 'stop_loss_threshold';

-- ============================================================
-- STEP 5: Add highest_roi_seen column
-- ============================================================
ALTER TABLE monitoring_sessions 
ADD COLUMN IF NOT EXISTS highest_roi_seen FLOAT DEFAULT 0.0;

-- Verify Step 5 (should return 1 row):
SELECT column_name, data_type 
FROM information_schema.columns 
WHERE table_name = 'monitoring_sessions' 
AND column_name = 'highest_roi_seen';

-- ============================================================
-- STEP 6: Add last_check_at column
-- ============================================================
ALTER TABLE monitoring_sessions 
ADD COLUMN IF NOT EXISTS last_check_at TIMESTAMP DEFAULT NOW();

-- Verify Step 6 (should return 1 row):
SELECT column_name, data_type 
FROM information_schema.columns 
WHERE table_name = 'monitoring_sessions' 
AND column_name = 'last_check_at';

-- ============================================================
-- STEP 7: Add signal_type to exit_signals
-- ============================================================
ALTER TABLE exit_signals 
ADD COLUMN IF NOT EXISTS signal_type VARCHAR(50);

-- Verify Step 7 (should return 1 row):
SELECT column_name, data_type 
FROM information_schema.columns 
WHERE table_name = 'exit_signals' 
AND column_name = 'signal_type';

-- ============================================================
-- STEP 8: Add chart_pattern to exit_chart_patterns
-- ============================================================
ALTER TABLE exit_chart_patterns 
ADD COLUMN IF NOT EXISTS chart_pattern VARCHAR(100);

-- Verify Step 8 (should return 1 row):
SELECT column_name, data_type 
FROM information_schema.columns 
WHERE table_name = 'exit_chart_patterns' 
AND column_name = 'chart_pattern';

-- ============================================================
-- FINAL VERIFICATION - Should show 8 columns
-- ============================================================
SELECT 
    table_name,
    column_name,
    data_type,
    '✅' as status
FROM information_schema.columns
WHERE table_schema = 'public'
AND (
    (table_name = 'monitoring_sessions' AND column_name IN (
        'monitoring_started_at', 'monitoring_stopped_at', 'tp4_target',
        'stop_loss_threshold', 'highest_roi_seen', 'last_check_at'
    ))
    OR (table_name = 'exit_signals' AND column_name = 'signal_type')
    OR (table_name = 'exit_chart_patterns' AND column_name = 'chart_pattern')
)
ORDER BY table_name, column_name;

-- Should return: columns_found = 8
SELECT COUNT(*) as columns_found
FROM information_schema.columns
WHERE table_schema = 'public'
AND (
    (table_name = 'monitoring_sessions' AND column_name IN (
        'monitoring_started_at', 'monitoring_stopped_at', 'tp4_target',
        'stop_loss_threshold', 'highest_roi_seen', 'last_check_at'
    ))
    OR (table_name = 'exit_signals' AND column_name = 'signal_type')
    OR (table_name = 'exit_chart_patterns' AND column_name = 'chart_pattern')
);
