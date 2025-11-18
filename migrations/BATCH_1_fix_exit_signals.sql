-- ========================================================================
-- BATCH 1: Add passive learning columns to exit_signals
-- ========================================================================
-- RUN THIS FIRST
-- Expected result: "Command executed" message

-- Add new columns
ALTER TABLE exit_signals ADD COLUMN IF NOT EXISTS roi_7d_later FLOAT;
ALTER TABLE exit_signals ADD COLUMN IF NOT EXISTS missed_roi_pct FLOAT;
ALTER TABLE exit_signals ADD COLUMN IF NOT EXISTS exit_quality_score FLOAT;
ALTER TABLE exit_signals ADD COLUMN IF NOT EXISTS ai_learned_at TIMESTAMP;
ALTER TABLE exit_signals ADD COLUMN IF NOT EXISTS learning_outcome VARCHAR(50);

-- Create indexes
CREATE INDEX IF NOT EXISTS idx_ai_learned ON exit_signals(ai_learned_at);
CREATE INDEX IF NOT EXISTS idx_exit_quality ON exit_signals(exit_quality_score);
CREATE INDEX IF NOT EXISTS idx_learning_outcome ON exit_signals(learning_outcome);
