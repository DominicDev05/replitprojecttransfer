-- Migration: Create exit_strategy_ai_learning table
-- Created: 2025-11-17
-- Purpose: Store learned patterns from exits for Smart Exit AI

BEGIN;

-- Create table for AI exit pattern learning
CREATE TABLE IF NOT EXISTS exit_strategy_ai_learning (
    id SERIAL PRIMARY KEY,
    
    -- Pattern identification
    pattern_hash VARCHAR(64) UNIQUE NOT NULL,
    pattern_description TEXT NOT NULL,
    
    -- Pattern features (what makes this pattern unique)
    chart_pattern VARCHAR(50),
    trend_direction VARCHAR(20),
    rsi_range VARCHAR(20),
    momentum_state VARCHAR(20),
    volatility_regime VARCHAR(20),
    moonshot_classification VARCHAR(20),
    
    -- Performance metrics
    win_rate FLOAT,
    avg_roi FLOAT,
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
    
    -- Timestamps
    first_observed TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Create indexes for pattern matching queries
CREATE INDEX IF NOT EXISTS idx_pattern_hash ON exit_strategy_ai_learning(pattern_hash);
CREATE INDEX IF NOT EXISTS idx_pattern_moonshot ON exit_strategy_ai_learning(moonshot_classification);
CREATE INDEX IF NOT EXISTS idx_pattern_volatility ON exit_strategy_ai_learning(volatility_regime);
CREATE INDEX IF NOT EXISTS idx_pattern_trend ON exit_strategy_ai_learning(trend_direction);
CREATE INDEX IF NOT EXISTS idx_pattern_win_rate ON exit_strategy_ai_learning(win_rate);
CREATE INDEX IF NOT EXISTS idx_pattern_confidence ON exit_strategy_ai_learning(confidence_score);
CREATE INDEX IF NOT EXISTS idx_last_updated ON exit_strategy_ai_learning(last_updated);

-- Add table comment
COMMENT ON TABLE exit_strategy_ai_learning IS 'AI Exit Strategy Learning: Stores historical patterns from exits to improve future timing decisions';

COMMIT;

-- Verification query (commented out - uncomment to verify)
-- SELECT table_name, column_name, data_type 
-- FROM information_schema.columns 
-- WHERE table_name = 'exit_strategy_ai_learning' 
-- ORDER BY ordinal_position;
