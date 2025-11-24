#!/usr/bin/env python3
"""
Database Migration Runner
Runs migration using the bot's DATABASE_URL to ensure columns are added to production database.
"""

import os
import psycopg2
from datetime import datetime

# SQL Migration Script
MIGRATION_SQL = """
-- ============================================================
-- CRITICAL DATABASE MIGRATION: Add Missing Columns
-- ============================================================

-- 1. MonitoringSession Table Updates
ALTER TABLE monitoring_sessions 
ADD COLUMN IF NOT EXISTS monitoring_started_at TIMESTAMP DEFAULT NOW();

ALTER TABLE monitoring_sessions 
ADD COLUMN IF NOT EXISTS monitoring_stopped_at TIMESTAMP;

ALTER TABLE monitoring_sessions 
ADD COLUMN IF NOT EXISTS tp4_target FLOAT;

ALTER TABLE monitoring_sessions 
ADD COLUMN IF NOT EXISTS stop_loss_threshold FLOAT DEFAULT -50.0;

ALTER TABLE monitoring_sessions 
ADD COLUMN IF NOT EXISTS highest_roi_seen FLOAT DEFAULT 0.0;

ALTER TABLE monitoring_sessions 
ADD COLUMN IF NOT EXISTS last_check_at TIMESTAMP DEFAULT NOW();

-- Backfill monitoring_started_at from entry_timestamp
UPDATE monitoring_sessions 
SET monitoring_started_at = entry_timestamp 
WHERE monitoring_started_at IS NULL;

-- Backfill monitoring_stopped_at from stopped_at
UPDATE monitoring_sessions 
SET monitoring_stopped_at = stopped_at 
WHERE monitoring_stopped_at IS NULL AND stopped_at IS NOT NULL;

-- 2. ExitSignal Table Updates
ALTER TABLE exit_signals 
ADD COLUMN IF NOT EXISTS signal_type VARCHAR(50);

-- Backfill signal_type from exit_type
UPDATE exit_signals 
SET signal_type = exit_type 
WHERE signal_type IS NULL;

-- 3. ExitChartPatterns Table Updates
ALTER TABLE exit_chart_patterns 
ADD COLUMN IF NOT EXISTS chart_pattern VARCHAR(100);

-- Backfill chart_pattern from candlestick_pattern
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

-- 4. Create Indexes
CREATE INDEX IF NOT EXISTS idx_monitoring_started 
ON monitoring_sessions(monitoring_started_at);

CREATE INDEX IF NOT EXISTS idx_monitoring_stopped 
ON monitoring_sessions(monitoring_stopped_at);

CREATE INDEX IF NOT EXISTS idx_last_check 
ON monitoring_sessions(last_check_at);

CREATE INDEX IF NOT EXISTS idx_exit_signal_type 
ON exit_signals(signal_type);

CREATE INDEX IF NOT EXISTS idx_exit_chart_pattern 
ON exit_chart_patterns(chart_pattern);
"""

VERIFICATION_SQL = """
SELECT 
    COUNT(*) as columns_found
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
"""

def run_migration():
    """Run database migration using bot's DATABASE_URL"""
    
    # Get DATABASE_URL from environment
    database_url = os.environ.get('DATABASE_URL')
    
    if not database_url:
        print("❌ ERROR: DATABASE_URL environment variable not set!")
        print("Make sure the bot is configured with DATABASE_URL")
        return False
    
    print(f"🔗 Connecting to database...")
    print(f"   URL: {database_url[:30]}...{database_url[-20:]}")  # Hide middle of connection string
    
    try:
        # Connect to database
        conn = psycopg2.connect(database_url)
        conn.autocommit = False  # Use transaction
        cursor = conn.cursor()
        
        print(f"\n📊 Running migration...")
        print(f"   Timestamp: {datetime.utcnow()}")
        
        # Execute migration
        cursor.execute(MIGRATION_SQL)
        
        # Commit transaction
        conn.commit()
        print(f"✅ Migration executed successfully!")
        
        # Verify columns were added
        print(f"\n🔍 Verifying columns...")
        cursor.execute(VERIFICATION_SQL)
        result = cursor.fetchone()
        columns_found = result[0] if result else 0
        
        if columns_found == 8:
            print(f"🎉 SUCCESS! All 8 columns installed!")
            print(f"\n📋 Installed columns:")
            print(f"   - monitoring_sessions: 6 columns ✅")
            print(f"   - exit_signals: 1 column ✅")
            print(f"   - exit_chart_patterns: 1 column ✅")
            success = True
        else:
            print(f"⚠️ WARNING: Only {columns_found}/8 columns found!")
            print(f"   Migration may have partially failed")
            success = False
        
        # Close connection
        cursor.close()
        conn.close()
        
        return success
        
    except Exception as e:
        print(f"\n❌ Migration failed with error:")
        print(f"   {type(e).__name__}: {e}")
        
        try:
            conn.rollback()
            print(f"   Transaction rolled back")
        except:
            pass
        
        return False

if __name__ == "__main__":
    print("=" * 60)
    print("DATABASE MIGRATION RUNNER")
    print("Adding missing columns to production database")
    print("=" * 60)
    print()
    
    success = run_migration()
    
    print()
    print("=" * 60)
    if success:
        print("✅ MIGRATION COMPLETE!")
        print()
        print("Next steps:")
        print("1. Restart the bot application")
        print("2. Watch deployment logs for TP_1, TP_2, HOLD score")
        print("3. Next signal should trigger TP signals correctly!")
    else:
        print("❌ MIGRATION FAILED")
        print()
        print("Please check:")
        print("1. DATABASE_URL is set correctly")
        print("2. Database connection is working")
        print("3. User has ALTER TABLE permissions")
    print("=" * 60)
