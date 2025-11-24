-- ========================================================================
-- BATCH 3: Fix exit_strategy_ai_learning table
-- ========================================================================
-- RUN THIS THIRD (after Batch 2 succeeds)
-- Expected result: "Command executed" message

-- Create table if it doesn't exist
CREATE TABLE IF NOT EXISTS exit_strategy_ai_learning (
    id SERIAL PRIMARY KEY,
    pattern_hash VARCHAR(64) UNIQUE NOT NULL,
    pattern_description TEXT NOT NULL,
    chart_pattern VARCHAR(50),
    trend_direction VARCHAR(20),
    rsi_range VARCHAR(20),
    momentum_state VARCHAR(20),
    volatility_regime VARCHAR(20),
    moonshot_classification VARCHAR(20),
    win_rate FLOAT,
    avg_roi FLOAT,
    avg_missed_roi FLOAT,
    max_roi_achieved FLOAT,
    worst_roi FLOAT,
    sample_size INTEGER DEFAULT 1,
    confidence_score FLOAT,
    avg_exit_quality_score FLOAT,
    sold_too_early_count INTEGER DEFAULT 0,
    sold_at_peak_count INTEGER DEFAULT 0,
    first_observed TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Add missing columns (safe if they already exist)
ALTER TABLE exit_strategy_ai_learning ADD COLUMN IF NOT EXISTS pattern_id VARCHAR(100);
ALTER TABLE exit_strategy_ai_learning ADD COLUMN IF NOT EXISTS pattern_version INTEGER DEFAULT 1;
ALTER TABLE exit_strategy_ai_learning ADD COLUMN IF NOT EXISTS metadata JSONB;
ALTER TABLE exit_strategy_ai_learning ADD COLUMN IF NOT EXISTS learned_from_exit_id INTEGER;
ALTER TABLE exit_strategy_ai_learning ADD COLUMN IF NOT EXISTS success_rate FLOAT;
ALTER TABLE exit_strategy_ai_learning ADD COLUMN IF NOT EXISTS avg_roi_achieved FLOAT;
ALTER TABLE exit_strategy_ai_learning ADD COLUMN IF NOT EXISTS avg_roi_missed FLOAT;
ALTER TABLE exit_strategy_ai_learning ADD COLUMN IF NOT EXISTS created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP;

-- Create indexes
CREATE INDEX IF NOT EXISTS idx_pattern_id ON exit_strategy_ai_learning(pattern_id);
CREATE INDEX IF NOT EXISTS idx_pattern_hash ON exit_strategy_ai_learning(pattern_hash);
CREATE INDEX IF NOT EXISTS idx_pattern_moonshot ON exit_strategy_ai_learning(moonshot_classification);
CREATE INDEX IF NOT EXISTS idx_pattern_volatility ON exit_strategy_ai_learning(volatility_regime);
