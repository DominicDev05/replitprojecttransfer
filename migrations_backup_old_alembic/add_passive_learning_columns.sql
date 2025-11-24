-- Migration: Add passive learning columns to exit_signals
-- Created: 2025-11-17
-- Purpose: Enable 7-day tracking of post-exit performance for AI learning

BEGIN;

-- Add passive learning tracker columns
ALTER TABLE exit_signals ADD COLUMN IF NOT EXISTS roi_7d_later FLOAT;
ALTER TABLE exit_signals ADD COLUMN IF NOT EXISTS missed_roi_pct FLOAT;
ALTER TABLE exit_signals ADD COLUMN IF NOT EXISTS exit_quality_score FLOAT;
ALTER TABLE exit_signals ADD COLUMN IF NOT EXISTS ai_learned_at TIMESTAMP;

-- Create index for passive tracker queries
CREATE INDEX IF NOT EXISTS idx_ai_learned ON exit_signals(ai_learned_at);
CREATE INDEX IF NOT EXISTS idx_exit_quality ON exit_signals(exit_quality_score);

-- Add comment explaining missed_roi_pct calculation
COMMENT ON COLUMN exit_signals.missed_roi_pct IS 'Missed profit: roi_7d_later - exit_roi_pct (negative value = sold too early)';
COMMENT ON COLUMN exit_signals.exit_quality_score IS '0-100 quality score: was this a good exit decision?';
COMMENT ON COLUMN exit_signals.ai_learned_at IS 'Timestamp when passive tracker completed 7-day follow-up';

COMMIT;

-- Verification query (commented out - uncomment to verify)
-- SELECT column_name, data_type FROM information_schema.columns 
-- WHERE table_name = 'exit_signals' 
-- AND column_name IN ('roi_7d_later', 'missed_roi_pct', 'exit_quality_score', 'ai_learned_at')
-- ORDER BY column_name;
