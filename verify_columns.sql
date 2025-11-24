-- ============================================================
-- COLUMN VERIFICATION SCRIPT
-- ============================================================
-- Run this to verify all required columns exist in production
-- ============================================================

-- Check all required columns exist
SELECT 
    table_name,
    column_name,
    data_type,
    is_nullable,
    column_default,
    '✅ EXISTS' as status
FROM information_schema.columns
WHERE table_schema = 'public'
AND (
    -- MonitoringSession columns
    (table_name = 'monitoring_sessions' AND column_name IN (
        'monitoring_started_at',
        'monitoring_stopped_at',
        'tp4_target',
        'stop_loss_threshold',
        'highest_roi_seen',
        'last_check_at'
    ))
    OR
    -- ExitSignal columns
    (table_name = 'exit_signals' AND column_name = 'signal_type')
    OR
    -- ExitChartPatterns columns
    (table_name = 'exit_chart_patterns' AND column_name = 'chart_pattern')
)
ORDER BY table_name, column_name;

-- Summary count (should be 8 total)
SELECT 
    COUNT(*) as columns_found,
    CASE 
        WHEN COUNT(*) = 8 THEN '🎉 ALL COLUMNS INSTALLED!'
        ELSE '⚠️ MISSING COLUMNS - Run migration!'
    END as result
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

-- Detailed breakdown by table
SELECT 
    'monitoring_sessions' as table_name,
    COUNT(*) as columns_found,
    6 as columns_expected,
    CASE WHEN COUNT(*) = 6 THEN '✅' ELSE '❌' END as status
FROM information_schema.columns
WHERE table_schema = 'public'
AND table_name = 'monitoring_sessions'
AND column_name IN (
    'monitoring_started_at', 'monitoring_stopped_at', 'tp4_target',
    'stop_loss_threshold', 'highest_roi_seen', 'last_check_at'
)
UNION ALL
SELECT 
    'exit_signals' as table_name,
    COUNT(*) as columns_found,
    1 as columns_expected,
    CASE WHEN COUNT(*) = 1 THEN '✅' ELSE '❌' END as status
FROM information_schema.columns
WHERE table_schema = 'public'
AND table_name = 'exit_signals'
AND column_name = 'signal_type'
UNION ALL
SELECT 
    'exit_chart_patterns' as table_name,
    COUNT(*) as columns_found,
    1 as columns_expected,
    CASE WHEN COUNT(*) = 1 THEN '✅' ELSE '❌' END as status
FROM information_schema.columns
WHERE table_schema = 'public'
AND table_name = 'exit_chart_patterns'
AND column_name = 'chart_pattern';
