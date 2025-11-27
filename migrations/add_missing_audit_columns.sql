-- Migration: Add missing audit columns for AI learning
-- Date: November 27, 2025
-- Purpose: Add chart analysis and dual-gate scoring columns for complete audit trail
-- SAFE: All ALTER TABLE ADD COLUMN statements - no data loss

-- ============================================================================
-- TABLE: discovered_tokens
-- Add chart analysis at entry for AI learning
-- ============================================================================
ALTER TABLE discovered_tokens ADD COLUMN IF NOT EXISTS lifecycle_stage VARCHAR(50);
ALTER TABLE discovered_tokens ADD COLUMN IF NOT EXISTS trend_direction VARCHAR(50);
ALTER TABLE discovered_tokens ADD COLUMN IF NOT EXISTS trend_score INTEGER;
ALTER TABLE discovered_tokens ADD COLUMN IF NOT EXISTS ai_confidence FLOAT;
ALTER TABLE discovered_tokens ADD COLUMN IF NOT EXISTS conviction_score INTEGER;

-- Add indexes for analysis queries
CREATE INDEX IF NOT EXISTS idx_dt_lifecycle_stage ON discovered_tokens(lifecycle_stage);
CREATE INDEX IF NOT EXISTS idx_dt_trend_direction ON discovered_tokens(trend_direction);

-- ============================================================================
-- TABLE: signal_history
-- Add dual-gate scoring at signal for AI learning
-- ============================================================================
ALTER TABLE signal_history ADD COLUMN IF NOT EXISTS conviction_score INTEGER;
ALTER TABLE signal_history ADD COLUMN IF NOT EXISTS ai_confidence FLOAT;
ALTER TABLE signal_history ADD COLUMN IF NOT EXISTS lifecycle_stage VARCHAR(50);
ALTER TABLE signal_history ADD COLUMN IF NOT EXISTS trend_direction VARCHAR(50);

-- Add index for conviction analysis
CREATE INDEX IF NOT EXISTS idx_sh_conviction ON signal_history(conviction_score);

-- ============================================================================
-- TABLE: entry_chart_patterns
-- Add chart scoring metrics for pattern analysis
-- ============================================================================
ALTER TABLE entry_chart_patterns ADD COLUMN IF NOT EXISTS trend_score INTEGER;
ALTER TABLE entry_chart_patterns ADD COLUMN IF NOT EXISTS lifecycle_stage VARCHAR(50);
ALTER TABLE entry_chart_patterns ADD COLUMN IF NOT EXISTS peak_distance_pct FLOAT;
ALTER TABLE entry_chart_patterns ADD COLUMN IF NOT EXISTS h1_change FLOAT;
ALTER TABLE entry_chart_patterns ADD COLUMN IF NOT EXISTS h24_change FLOAT;

-- Add indexes for pattern analysis
CREATE INDEX IF NOT EXISTS idx_ecp_lifecycle ON entry_chart_patterns(lifecycle_stage);
CREATE INDEX IF NOT EXISTS idx_ecp_trend_score ON entry_chart_patterns(trend_score);

-- ============================================================================
-- TABLE: token_performance
-- Add dual-gate audit trail for learning from outcomes
-- ============================================================================
ALTER TABLE token_performance ADD COLUMN IF NOT EXISTS signal_type VARCHAR(50);
ALTER TABLE token_performance ADD COLUMN IF NOT EXISTS entry_confidence FLOAT;
ALTER TABLE token_performance ADD COLUMN IF NOT EXISTS lifecycle_stage_at_entry VARCHAR(50);
ALTER TABLE token_performance ADD COLUMN IF NOT EXISTS trend_direction_at_entry VARCHAR(50);
ALTER TABLE token_performance ADD COLUMN IF NOT EXISTS trend_score_at_entry INTEGER;

-- Add indexes for signal type analysis
CREATE INDEX IF NOT EXISTS idx_tp_signal_type ON token_performance(signal_type);
CREATE INDEX IF NOT EXISTS idx_tp_entry_confidence ON token_performance(entry_confidence);

-- ============================================================================
-- VERIFICATION: Check columns were added
-- ============================================================================
-- Run these SELECT queries to verify:
-- SELECT column_name FROM information_schema.columns WHERE table_name = 'discovered_tokens';
-- SELECT column_name FROM information_schema.columns WHERE table_name = 'signal_history';
-- SELECT column_name FROM information_schema.columns WHERE table_name = 'entry_chart_patterns';
-- SELECT column_name FROM information_schema.columns WHERE table_name = 'token_performance';

-- ============================================================================
-- NOTES FOR USER:
-- 1. Run this SQL script on the PRODUCTION database
-- 2. All statements use IF NOT EXISTS - safe to run multiple times
-- 3. These are ADD COLUMN only - no data loss
-- 4. After running, restart the bot to populate new columns
-- ============================================================================
