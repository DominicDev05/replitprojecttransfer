-- ============================================================
-- CRITICAL DATABASE MIGRATION: Add Missing Columns
-- ============================================================
-- This migration adds columns that the code expects but are
-- missing from the production PostgreSQL database.
-- 
-- CAUSE: TP signals failing silently due to column not found errors
-- IMPACT: After this migration, TP/SELL/AI Exit signals will work
-- ============================================================

-- ============================================================
-- 1. MonitoringSession Table Updates
-- ============================================================

-- Add monitoring start/stop timestamps
ALTER TABLE monitoring_sessions 
ADD COLUMN IF NOT EXISTS monitoring_started_at TIMESTAMP DEFAULT NOW();

ALTER TABLE monitoring_sessions 
ADD COLUMN IF NOT EXISTS monitoring_stopped_at TIMESTAMP;

-- Add TP4 target (for 4-tier TP system)
ALTER TABLE monitoring_sessions 
ADD COLUMN IF NOT EXISTS tp4_target FLOAT;

-- Add stop loss threshold tracking
ALTER TABLE monitoring_sessions 
ADD COLUMN IF NOT EXISTS stop_loss_threshold FLOAT DEFAULT -50.0;

-- Add highest ROI tracking
ALTER TABLE monitoring_sessions 
ADD COLUMN IF NOT EXISTS highest_roi_seen FLOAT DEFAULT 0.0;

-- Add last check timestamp for monitoring loop
ALTER TABLE monitoring_sessions 
ADD COLUMN IF NOT EXISTS last_check_at TIMESTAMP DEFAULT NOW();

-- Backfill monitoring_started_at from entry_timestamp for existing rows
UPDATE monitoring_sessions 
SET monitoring_started_at = entry_timestamp 
WHERE monitoring_started_at IS NULL;

-- Backfill monitoring_stopped_at from stopped_at for closed sessions
UPDATE monitoring_sessions 
SET monitoring_stopped_at = stopped_at 
WHERE monitoring_stopped_at IS NULL AND stopped_at IS NOT NULL;


-- ============================================================
-- 2. ExitSignal Table Updates  
-- ============================================================

-- The table uses 'exit_type' but code might query for 'signal_type'
-- Add alias column for backward compatibility
ALTER TABLE exit_signals 
ADD COLUMN IF NOT EXISTS signal_type VARCHAR(50);

-- Backfill signal_type from exit_type for existing rows
UPDATE exit_signals 
SET signal_type = exit_type 
WHERE signal_type IS NULL;


-- ============================================================
-- 3. ExitChartPatterns Table Updates
-- ============================================================

-- Add chart_pattern column (unified pattern field)
ALTER TABLE exit_chart_patterns 
ADD COLUMN IF NOT EXISTS chart_pattern VARCHAR(100);

-- Backfill chart_pattern from candlestick_pattern for existing rows
UPDATE exit_chart_patterns 
SET chart_pattern = candlestick_pattern 
WHERE chart_pattern IS NULL AND candlestick_pattern IS NOT NULL;

-- Backfill chart_pattern from chart_formation if still NULL
UPDATE exit_chart_patterns 
SET chart_pattern = chart_formation 
WHERE chart_pattern IS NULL AND chart_formation IS NOT NULL;

-- Default to 'unknown' if still NULL
UPDATE exit_chart_patterns 
SET chart_pattern = 'unknown' 
WHERE chart_pattern IS NULL;


-- ============================================================
-- 4. Create Indexes for Performance
-- ============================================================

-- Index for monitoring session queries
CREATE INDEX IF NOT EXISTS idx_monitoring_started 
ON monitoring_sessions(monitoring_started_at);

CREATE INDEX IF NOT EXISTS idx_monitoring_stopped 
ON monitoring_sessions(monitoring_stopped_at);

CREATE INDEX IF NOT EXISTS idx_last_check 
ON monitoring_sessions(last_check_at);

-- Index for exit signal queries
CREATE INDEX IF NOT EXISTS idx_exit_signal_type 
ON exit_signals(signal_type);

-- Index for exit chart pattern queries
CREATE INDEX IF NOT EXISTS idx_exit_chart_pattern 
ON exit_chart_patterns(chart_pattern);


-- ============================================================
-- 5. Verification Queries
-- ============================================================

-- Verify columns exist (should return 1 for each)
DO $$
BEGIN
    -- Check monitoring_sessions columns
    IF EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'monitoring_sessions' 
        AND column_name = 'monitoring_started_at'
    ) THEN
        RAISE NOTICE '✅ monitoring_sessions.monitoring_started_at exists';
    ELSE
        RAISE EXCEPTION '❌ monitoring_sessions.monitoring_started_at MISSING!';
    END IF;
    
    IF EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'monitoring_sessions' 
        AND column_name = 'tp4_target'
    ) THEN
        RAISE NOTICE '✅ monitoring_sessions.tp4_target exists';
    ELSE
        RAISE EXCEPTION '❌ monitoring_sessions.tp4_target MISSING!';
    END IF;
    
    -- Check exit_signals columns
    IF EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'exit_signals' 
        AND column_name = 'signal_type'
    ) THEN
        RAISE NOTICE '✅ exit_signals.signal_type exists';
    ELSE
        RAISE EXCEPTION '❌ exit_signals.signal_type MISSING!';
    END IF;
    
    -- Check exit_chart_patterns columns
    IF EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name = 'exit_chart_patterns' 
        AND column_name = 'chart_pattern'
    ) THEN
        RAISE NOTICE '✅ exit_chart_patterns.chart_pattern exists';
    ELSE
        RAISE EXCEPTION '❌ exit_chart_patterns.chart_pattern MISSING!';
    END IF;
    
    RAISE NOTICE '🎉 ALL COLUMNS ADDED SUCCESSFULLY!';
END $$;


-- ============================================================
-- MIGRATION COMPLETE
-- ============================================================
-- Next steps:
-- 1. Restart the application to use new columns
-- 2. Monitor deployment logs for TP_1, TP_2, HOLD score logs
-- 3. Verify next signal generates proper TP signals
-- ============================================================
