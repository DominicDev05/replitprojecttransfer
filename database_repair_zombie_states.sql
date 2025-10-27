-- =================================================================
-- DATABASE REPAIR SCRIPT: Fix Zombie Monitoring States
-- =================================================================
-- Date: October 27, 2025
-- Purpose: Clean up zombie states created by monitoring startup bugs
-- Run BEFORE deploying the bug fixes to clean existing production data
-- Then run AFTER deployment to verify no new zombies are created
--
-- CRITICAL: Review results before executing UPDATE statements!
-- =================================================================

-- =================================================================
-- STEP 1: AUDIT - Find Zombie States
-- =================================================================

-- Find SignalHistory records marked as active but no corresponding monitoring session
-- These are "zombies" - database says monitoring is active, but no session exists
SELECT 
    sh.id,
    sh.token_address,
    sh.token_name,
    sh.signal_type,
    sh.monitoring_active,
    sh.monitoring_session_id,
    sh.signal_timestamp,
    dt.monitoring_started,
    dt.monitoring_session_id AS dt_session_id
FROM signal_history sh
LEFT JOIN discovered_tokens dt 
    ON sh.monitoring_session_id = dt.monitoring_session_id
WHERE sh.monitoring_active = TRUE
  AND (dt.monitoring_session_id IS NULL OR dt.monitoring_started = FALSE)
ORDER BY sh.signal_timestamp DESC;

-- Find discovered_tokens marked as monitored but missing session_id
-- These are orphaned records where monitoring=TRUE but no link to actual session
SELECT 
    id,
    token_address,
    token_name,
    signal_type,
    monitoring_started,
    monitoring_session_id,
    signal_sent_at,
    first_discovered_at
FROM discovered_tokens
WHERE monitoring_started = TRUE
  AND (monitoring_session_id IS NULL OR monitoring_session_id = '')
ORDER BY signal_sent_at DESC;

-- Find all active signals from last 7 days for comparison
SELECT 
    COUNT(*) as total_active_signals,
    COUNT(DISTINCT token_address) as unique_tokens,
    signal_type,
    monitoring_active
FROM signal_history
WHERE signal_timestamp >= NOW() - INTERVAL '7 days'
GROUP BY signal_type, monitoring_active
ORDER BY signal_type, monitoring_active;

-- =================================================================
-- STEP 2: BACKUP - Create Safety Backups
-- =================================================================

-- Create backup table of current signal_history state
CREATE TABLE IF NOT EXISTS signal_history_backup_20251027 AS
SELECT * FROM signal_history
WHERE signal_timestamp >= NOW() - INTERVAL '7 days';

-- Create backup table of current discovered_tokens state
CREATE TABLE IF NOT EXISTS discovered_tokens_backup_20251027 AS
SELECT * FROM discovered_tokens
WHERE signal_sent_at >= NOW() - INTERVAL '7 days';

-- Verify backups created
SELECT 
    'signal_history_backup_20251027' as table_name,
    COUNT(*) as row_count
FROM signal_history_backup_20251027
UNION ALL
SELECT 
    'discovered_tokens_backup_20251027' as table_name,
    COUNT(*) as row_count
FROM discovered_tokens_backup_20251027;

-- =================================================================
-- STEP 3: REPAIR - Fix Zombie States
-- =================================================================

-- Fix SignalHistory: Set monitoring_active=FALSE for zombies
-- (where monitoring_active=TRUE but no valid discovered_tokens link)
UPDATE signal_history
SET 
    monitoring_active = FALSE,
    updated_at = NOW()
WHERE monitoring_active = TRUE
  AND monitoring_session_id NOT IN (
    SELECT DISTINCT monitoring_session_id
    FROM discovered_tokens
    WHERE monitoring_started = TRUE
      AND monitoring_session_id IS NOT NULL
  );

-- Get count of updated rows
SELECT 
    COUNT(*) as rows_fixed,
    'signal_history zombies fixed' as description
FROM signal_history
WHERE monitoring_active = FALSE
  AND updated_at >= NOW() - INTERVAL '1 minute';

-- Fix discovered_tokens: Set monitoring_started=FALSE where session_id is NULL
-- (these signals were sent but monitoring never started)
UPDATE discovered_tokens
SET 
    monitoring_started = FALSE,
    updated_at = NOW()
WHERE monitoring_started = TRUE
  AND (monitoring_session_id IS NULL OR monitoring_session_id = '');

-- Get count of updated rows
SELECT 
    COUNT(*) as rows_fixed,
    'discovered_tokens orphans fixed' as description
FROM discovered_tokens
WHERE monitoring_started = FALSE
  AND updated_at >= NOW() - INTERVAL '1 minute';

-- =================================================================
-- STEP 4: VERIFICATION - Confirm Repairs
-- =================================================================

-- Verify NO zombies remain in signal_history
SELECT 
    COUNT(*) as remaining_zombies,
    'Should be 0' as expected
FROM signal_history sh
LEFT JOIN discovered_tokens dt 
    ON sh.monitoring_session_id = dt.monitoring_session_id
WHERE sh.monitoring_active = TRUE
  AND (dt.monitoring_session_id IS NULL OR dt.monitoring_started = FALSE);

-- Verify NO orphans remain in discovered_tokens
SELECT 
    COUNT(*) as remaining_orphans,
    'Should be 0' as expected
FROM discovered_tokens
WHERE monitoring_started = TRUE
  AND (monitoring_session_id IS NULL OR monitoring_session_id = '');

-- Summary of current state
SELECT 
    'AFTER REPAIR' as stage,
    COUNT(*) FILTER (WHERE monitoring_active = TRUE) as active_signals,
    COUNT(*) FILTER (WHERE monitoring_active = FALSE) as inactive_signals,
    COUNT(*) as total_signals
FROM signal_history
WHERE signal_timestamp >= NOW() - INTERVAL '7 days';

SELECT 
    'AFTER REPAIR' as stage,
    COUNT(*) FILTER (WHERE monitoring_started = TRUE) as monitored_tokens,
    COUNT(*) FILTER (WHERE monitoring_started = FALSE) as non_monitored_tokens,
    COUNT(*) as total_tokens
FROM discovered_tokens
WHERE signal_sent_at >= NOW() - INTERVAL '7 days';

-- =================================================================
-- STEP 5: OPTIONAL - Restore from Backup (if needed)
-- =================================================================

-- If something went wrong, restore from backup:
-- TRUNCATE signal_history;
-- INSERT INTO signal_history SELECT * FROM signal_history_backup_20251027;
-- 
-- TRUNCATE discovered_tokens;
-- INSERT INTO discovered_tokens SELECT * FROM discovered_tokens_backup_20251027;

-- =================================================================
-- END OF REPAIR SCRIPT
-- =================================================================

-- USAGE INSTRUCTIONS:
-- 1. Run STEP 1 (AUDIT) first to see current zombie state
-- 2. Run STEP 2 (BACKUP) to create safety backups
-- 3. Review audit results carefully
-- 4. Run STEP 3 (REPAIR) to fix zombies
-- 5. Run STEP 4 (VERIFICATION) to confirm repairs worked
-- 6. Keep backups for 30 days in case rollback needed

-- Post-deployment monitoring queries:
-- Run these daily for 7 days after deployment to ensure no new zombies:

-- Daily zombie check (should return 0 rows):
-- SELECT COUNT(*) FROM signal_history sh
-- LEFT JOIN discovered_tokens dt ON sh.monitoring_session_id = dt.monitoring_session_id
-- WHERE sh.monitoring_active = TRUE
--   AND sh.signal_timestamp >= NOW() - INTERVAL '1 day'
--   AND (dt.monitoring_session_id IS NULL OR dt.monitoring_started = FALSE);
