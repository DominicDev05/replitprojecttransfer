-- ========================================================================
-- COMPLETE LEARNING LOOP DATABASE FIX
-- ========================================================================
-- Purpose: Fix all missing columns and tables to enable AI learning loop
-- Created: 2025-11-18
-- Issue: Migrations were never run on production database
--
-- This script combines:
-- 1. add_passive_learning_columns.sql
-- 2. create passive_learning_states table (NEW)
-- 3. Fix exit_strategy_ai_learning table schema
-- ========================================================================

BEGIN;

-- ========================================================================
-- PART 1: Add passive learning columns to exit_signals
-- ========================================================================
-- These columns enable 7-day post-exit tracking for AI learning

ALTER TABLE exit_signals ADD COLUMN IF NOT EXISTS roi_7d_later FLOAT;
ALTER TABLE exit_signals ADD COLUMN IF NOT EXISTS missed_roi_pct FLOAT;
ALTER TABLE exit_signals ADD COLUMN IF NOT EXISTS exit_quality_score FLOAT;
ALTER TABLE exit_signals ADD COLUMN IF NOT EXISTS ai_learned_at TIMESTAMP;
ALTER TABLE exit_signals ADD COLUMN IF NOT EXISTS learning_outcome VARCHAR(50);

-- Create indexes for passive tracker queries
CREATE INDEX IF NOT EXISTS idx_ai_learned ON exit_signals(ai_learned_at);
CREATE INDEX IF NOT EXISTS idx_exit_quality ON exit_signals(exit_quality_score);
CREATE INDEX IF NOT EXISTS idx_learning_outcome ON exit_signals(learning_outcome);

-- Add comments explaining columns
COMMENT ON COLUMN exit_signals.roi_7d_later IS 'Total ROI if we had held for 7 days after exit';
COMMENT ON COLUMN exit_signals.missed_roi_pct IS 'Missed profit: roi_7d_later - exit_roi_pct (positive = sold too early, negative = sold at right time)';
COMMENT ON COLUMN exit_signals.exit_quality_score IS '0-100 quality score: 100 = perfect exit, 30 = sold too early';
COMMENT ON COLUMN exit_signals.ai_learned_at IS 'Timestamp when passive tracker completed 7-day follow-up';
COMMENT ON COLUMN exit_signals.learning_outcome IS 'sold_too_early, sold_perfectly, sold_at_good_time, could_have_held_longer';

-- ========================================================================
-- PART 2: Create passive_learning_states table
-- ========================================================================
-- This table tracks tokens during the 7-day post-exit learning period

CREATE TABLE IF NOT EXISTS passive_learning_states (
    id SERIAL PRIMARY KEY,
    
    -- Token identification
    address VARCHAR(64) UNIQUE NOT NULL,
    symbol VARCHAR(50) NOT NULL,
    name VARCHAR(200),
    
    -- Exit information (when we stopped monitoring)
    exit_time TIMESTAMP NOT NULL,
    exit_price FLOAT NOT NULL,
    exit_market_cap FLOAT NOT NULL,
    exit_roi_pct FLOAT NOT NULL,
    exit_reason VARCHAR(50),
    
    -- Entry information (for reference)
    entry_price FLOAT,
    entry_market_cap FLOAT,
    entry_time TIMESTAMP,
    
    -- Learning tracking
    learning_start_time TIMESTAMP NOT NULL,
    last_check_time TIMESTAMP,
    check_count INTEGER DEFAULT 0,
    
    -- Current state (updated during 7-day tracking)
    current_price FLOAT DEFAULT 0.0,
    current_market_cap FLOAT DEFAULT 0.0,
    current_roi_vs_exit FLOAT DEFAULT 0.0,
    peak_price_after_exit FLOAT DEFAULT 0.0,
    peak_mc_after_exit FLOAT DEFAULT 0.0,
    max_roi_after_exit FLOAT DEFAULT 0.0,
    
    -- Movement tracking for "dead" detection
    last_significant_movement_time TIMESTAMP,
    hours_stagnant FLOAT DEFAULT 0.0,
    
    -- API failure tracking
    consecutive_api_failures INTEGER DEFAULT 0,
    max_consecutive_failures INTEGER DEFAULT 35,
    
    -- Status
    status VARCHAR(20) DEFAULT 'ACTIVE',  -- ACTIVE, COMPLETED, DEAD_TOKEN, API_FAILED
    stop_reason VARCHAR(200),
    
    -- AI learning outcome
    learning_outcome VARCHAR(50),  -- sold_too_early, sold_perfectly, etc.
    
    -- Moonshot tracking
    moonshot_confidence_at_exit FLOAT DEFAULT 0.0,
    moonshot_classification_at_exit VARCHAR(20) DEFAULT 'UNKNOWN',
    moonshot_signals_at_exit JSONB,
    missed_moonshot BOOLEAN DEFAULT FALSE,
    
    -- Timestamps
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes for querying learning states
CREATE INDEX IF NOT EXISTS idx_pls_address ON passive_learning_states(address);
CREATE INDEX IF NOT EXISTS idx_pls_status ON passive_learning_states(status);
CREATE INDEX IF NOT EXISTS idx_pls_learning_start ON passive_learning_states(learning_start_time);
CREATE INDEX IF NOT EXISTS idx_pls_last_check ON passive_learning_states(last_check_time);
CREATE INDEX IF NOT EXISTS idx_pls_outcome ON passive_learning_states(learning_outcome);

-- Add table comment
COMMENT ON TABLE passive_learning_states IS 'Tracks tokens for 7 days after exit to learn if we sold too early or perfectly';

-- ========================================================================
-- PART 3: Fix exit_strategy_ai_learning table schema
-- ========================================================================
-- Add missing columns that code expects but don't exist

-- Check if table exists first
DO $$
BEGIN
    IF EXISTS (SELECT FROM pg_tables WHERE tablename = 'exit_strategy_ai_learning') THEN
        -- Add missing columns if table exists
        ALTER TABLE exit_strategy_ai_learning ADD COLUMN IF NOT EXISTS pattern_id VARCHAR(100);
        ALTER TABLE exit_strategy_ai_learning ADD COLUMN IF NOT EXISTS pattern_version INTEGER DEFAULT 1;
        ALTER TABLE exit_strategy_ai_learning ADD COLUMN IF NOT EXISTS metadata JSONB;
        ALTER TABLE exit_strategy_ai_learning ADD COLUMN IF NOT EXISTS learned_from_exit_id INTEGER;
        ALTER TABLE exit_strategy_ai_learning ADD COLUMN IF NOT EXISTS sample_size INTEGER DEFAULT 1;
        ALTER TABLE exit_strategy_ai_learning ADD COLUMN IF NOT EXISTS success_rate FLOAT;
        ALTER TABLE exit_strategy_ai_learning ADD COLUMN IF NOT EXISTS avg_roi_achieved FLOAT;
        ALTER TABLE exit_strategy_ai_learning ADD COLUMN IF NOT EXISTS avg_roi_missed FLOAT;
        ALTER TABLE exit_strategy_ai_learning ADD COLUMN IF NOT EXISTS created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;
        
        -- Create index for pattern_id
        CREATE INDEX IF NOT EXISTS idx_pattern_id ON exit_strategy_ai_learning(pattern_id);
    ELSE
        -- Create table if it doesn't exist
        CREATE TABLE exit_strategy_ai_learning (
            id SERIAL PRIMARY KEY,
            
            -- Pattern identification
            pattern_id VARCHAR(100) UNIQUE NOT NULL,
            pattern_hash VARCHAR(64) UNIQUE NOT NULL,
            pattern_description TEXT NOT NULL,
            pattern_version INTEGER DEFAULT 1,
            
            -- Pattern features
            chart_pattern VARCHAR(50),
            trend_direction VARCHAR(20),
            rsi_range VARCHAR(20),
            momentum_state VARCHAR(20),
            volatility_regime VARCHAR(20),
            moonshot_classification VARCHAR(20),
            
            -- Performance metrics
            win_rate FLOAT,
            success_rate FLOAT,
            avg_roi FLOAT,
            avg_roi_achieved FLOAT,
            avg_roi_missed FLOAT,
            avg_missed_roi FLOAT,
            max_roi_achieved FLOAT,
            worst_roi FLOAT,
            
            -- Learning statistics
            sample_size INTEGER DEFAULT 1,
            confidence_score FLOAT,
            
            -- Exit quality analysis
            avg_exit_quality_score FLOAT,
            sold_too_early_count INTEGER DEFAULT 0,
            sold_at_peak_count INTEGER DEFAULT 0,
            
            -- Metadata
            metadata JSONB,
            learned_from_exit_id INTEGER,
            
            -- Timestamps
            first_observed TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        
        -- Create indexes
        CREATE INDEX IF NOT EXISTS idx_pattern_id ON exit_strategy_ai_learning(pattern_id);
        CREATE INDEX IF NOT EXISTS idx_pattern_hash ON exit_strategy_ai_learning(pattern_hash);
        CREATE INDEX IF NOT EXISTS idx_pattern_moonshot ON exit_strategy_ai_learning(moonshot_classification);
        CREATE INDEX IF NOT EXISTS idx_pattern_volatility ON exit_strategy_ai_learning(volatility_regime);
        CREATE INDEX IF NOT EXISTS idx_pattern_trend ON exit_strategy_ai_learning(trend_direction);
        CREATE INDEX IF NOT EXISTS idx_pattern_win_rate ON exit_strategy_ai_learning(win_rate);
        CREATE INDEX IF NOT EXISTS idx_pattern_confidence ON exit_strategy_ai_learning(confidence_score);
        CREATE INDEX IF NOT EXISTS idx_last_updated ON exit_strategy_ai_learning(last_updated);
    END IF;
END $$;

COMMIT;

-- ========================================================================
-- VERIFICATION QUERIES
-- ========================================================================
-- Run these after migration to confirm everything worked

-- Check exit_signals new columns
SELECT column_name, data_type, is_nullable
FROM information_schema.columns 
WHERE table_name = 'exit_signals' 
  AND column_name IN ('roi_7d_later', 'missed_roi_pct', 'exit_quality_score', 'ai_learned_at', 'learning_outcome')
ORDER BY column_name;

-- Check passive_learning_states table exists
SELECT column_name, data_type 
FROM information_schema.columns 
WHERE table_name = 'passive_learning_states'
ORDER BY ordinal_position;

-- Check exit_strategy_ai_learning has all columns
SELECT column_name, data_type
FROM information_schema.columns 
WHERE table_name = 'exit_strategy_ai_learning'
  AND column_name IN ('pattern_id', 'pattern_version', 'metadata', 'sample_size', 'success_rate', 'avg_roi_achieved', 'avg_roi_missed')
ORDER BY column_name;

-- ========================================================================
-- SUCCESS MESSAGE
-- ========================================================================
-- If all verification queries return rows, the migration succeeded!
-- The AI learning loop should now be functional.
