-- ============================================================================
-- Simplified Database Migration for Replit SQL Console
-- ============================================================================
-- Purpose: Add AI learning columns (compatible with Replit interface)
-- ============================================================================

-- TABLE: token_performance
ALTER TABLE token_performance ADD COLUMN IF NOT EXISTS entry_liquidity DOUBLE PRECISION;
ALTER TABLE token_performance ADD COLUMN IF NOT EXISTS entry_social_score DOUBLE PRECISION;
ALTER TABLE token_performance ADD COLUMN IF NOT EXISTS entry_tweet_count INTEGER;
ALTER TABLE token_performance ADD COLUMN IF NOT EXISTS entry_unique_users INTEGER;
ALTER TABLE token_performance ADD COLUMN IF NOT EXISTS entry_volume_24h DOUBLE PRECISION;
ALTER TABLE token_performance ADD COLUMN IF NOT EXISTS entry_age_hours DOUBLE PRECISION;
ALTER TABLE token_performance ADD COLUMN IF NOT EXISTS conviction_score INTEGER;
ALTER TABLE token_performance ADD COLUMN IF NOT EXISTS signal_category VARCHAR(50);

-- TABLE: exit_signals
ALTER TABLE exit_signals ADD COLUMN IF NOT EXISTS entry_liquidity DOUBLE PRECISION;
ALTER TABLE exit_signals ADD COLUMN IF NOT EXISTS entry_social_score DOUBLE PRECISION;
ALTER TABLE exit_signals ADD COLUMN IF NOT EXISTS entry_tweet_count INTEGER;
ALTER TABLE exit_signals ADD COLUMN IF NOT EXISTS entry_unique_users INTEGER;
ALTER TABLE exit_signals ADD COLUMN IF NOT EXISTS entry_volume_24h DOUBLE PRECISION;
ALTER TABLE exit_signals ADD COLUMN IF NOT EXISTS entry_age_hours DOUBLE PRECISION;

-- TABLE: position_contexts
ALTER TABLE position_contexts ADD COLUMN IF NOT EXISTS entry_liquidity DOUBLE PRECISION;

-- TABLE: signal_history
ALTER TABLE signal_history ADD COLUMN IF NOT EXISTS entry_liquidity DOUBLE PRECISION;

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_token_performance_ai_features 
ON token_performance(signal_category, conviction_score, entry_social_score);

CREATE INDEX IF NOT EXISTS idx_exit_signals_ai_features 
ON exit_signals(entry_social_score, entry_liquidity, entry_age_hours);

-- Verification query
SELECT 
    table_name,
    column_name,
    data_type
FROM information_schema.columns
WHERE table_name IN ('token_performance', 'exit_signals', 'position_contexts', 'signal_history')
    AND column_name IN (
        'entry_liquidity', 'entry_social_score', 'entry_tweet_count', 
        'entry_unique_users', 'entry_volume_24h', 'entry_age_hours',
        'conviction_score', 'signal_category'
    )
ORDER BY table_name, column_name;
