-- ============================================================================
-- Database Migration: Add AI Learning Columns to Production Database
-- ============================================================================
-- Purpose: Add 8 missing columns to enable SuperAI database-first learning
-- Tables: token_performance, exit_signals, position_contexts, signal_history
-- Safety: All columns are NULLABLE, migration is non-destructive
-- Execution: Run this SQL on your production PostgreSQL database
-- ============================================================================

BEGIN;

-- ============================================================================
-- TABLE: token_performance (SuperAI primary learning source)
-- ============================================================================
-- Add AI learning features for pattern matching
DO $$ 
BEGIN
    -- Add entry_liquidity column
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name='token_performance' AND column_name='entry_liquidity'
    ) THEN
        ALTER TABLE token_performance ADD COLUMN entry_liquidity DOUBLE PRECISION;
        RAISE NOTICE 'Added column: token_performance.entry_liquidity';
    ELSE
        RAISE NOTICE 'Column already exists: token_performance.entry_liquidity';
    END IF;

    -- Add entry_social_score column
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name='token_performance' AND column_name='entry_social_score'
    ) THEN
        ALTER TABLE token_performance ADD COLUMN entry_social_score DOUBLE PRECISION;
        RAISE NOTICE 'Added column: token_performance.entry_social_score';
    ELSE
        RAISE NOTICE 'Column already exists: token_performance.entry_social_score';
    END IF;

    -- Add entry_tweet_count column
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name='token_performance' AND column_name='entry_tweet_count'
    ) THEN
        ALTER TABLE token_performance ADD COLUMN entry_tweet_count INTEGER;
        RAISE NOTICE 'Added column: token_performance.entry_tweet_count';
    ELSE
        RAISE NOTICE 'Column already exists: token_performance.entry_tweet_count';
    END IF;

    -- Add entry_unique_users column
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name='token_performance' AND column_name='entry_unique_users'
    ) THEN
        ALTER TABLE token_performance ADD COLUMN entry_unique_users INTEGER;
        RAISE NOTICE 'Added column: token_performance.entry_unique_users';
    ELSE
        RAISE NOTICE 'Column already exists: token_performance.entry_unique_users';
    END IF;

    -- Add entry_volume_24h column
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name='token_performance' AND column_name='entry_volume_24h'
    ) THEN
        ALTER TABLE token_performance ADD COLUMN entry_volume_24h DOUBLE PRECISION;
        RAISE NOTICE 'Added column: token_performance.entry_volume_24h';
    ELSE
        RAISE NOTICE 'Column already exists: token_performance.entry_volume_24h';
    END IF;

    -- Add entry_age_hours column
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name='token_performance' AND column_name='entry_age_hours'
    ) THEN
        ALTER TABLE token_performance ADD COLUMN entry_age_hours DOUBLE PRECISION;
        RAISE NOTICE 'Added column: token_performance.entry_age_hours';
    ELSE
        RAISE NOTICE 'Column already exists: token_performance.entry_age_hours';
    END IF;

    -- Add conviction_score column
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name='token_performance' AND column_name='conviction_score'
    ) THEN
        ALTER TABLE token_performance ADD COLUMN conviction_score INTEGER;
        RAISE NOTICE 'Added column: token_performance.conviction_score';
    ELSE
        RAISE NOTICE 'Column already exists: token_performance.conviction_score';
    END IF;

    -- Add signal_category column
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name='token_performance' AND column_name='signal_category'
    ) THEN
        ALTER TABLE token_performance ADD COLUMN signal_category VARCHAR(50);
        RAISE NOTICE 'Added column: token_performance.signal_category';
    ELSE
        RAISE NOTICE 'Column already exists: token_performance.signal_category';
    END IF;
END $$;

-- ============================================================================
-- TABLE: exit_signals (Exit AI learning source)
-- ============================================================================
DO $$ 
BEGIN
    -- Add entry_liquidity column
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name='exit_signals' AND column_name='entry_liquidity'
    ) THEN
        ALTER TABLE exit_signals ADD COLUMN entry_liquidity DOUBLE PRECISION;
        RAISE NOTICE 'Added column: exit_signals.entry_liquidity';
    ELSE
        RAISE NOTICE 'Column already exists: exit_signals.entry_liquidity';
    END IF;

    -- Add entry_social_score column
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name='exit_signals' AND column_name='entry_social_score'
    ) THEN
        ALTER TABLE exit_signals ADD COLUMN entry_social_score DOUBLE PRECISION;
        RAISE NOTICE 'Added column: exit_signals.entry_social_score';
    ELSE
        RAISE NOTICE 'Column already exists: exit_signals.entry_social_score';
    END IF;

    -- Add entry_tweet_count column
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name='exit_signals' AND column_name='entry_tweet_count'
    ) THEN
        ALTER TABLE exit_signals ADD COLUMN entry_tweet_count INTEGER;
        RAISE NOTICE 'Added column: exit_signals.entry_tweet_count';
    ELSE
        RAISE NOTICE 'Column already exists: exit_signals.entry_tweet_count';
    END IF;

    -- Add entry_unique_users column
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name='exit_signals' AND column_name='entry_unique_users'
    ) THEN
        ALTER TABLE exit_signals ADD COLUMN entry_unique_users INTEGER;
        RAISE NOTICE 'Added column: exit_signals.entry_unique_users';
    ELSE
        RAISE NOTICE 'Column already exists: exit_signals.entry_unique_users';
    END IF;

    -- Add entry_volume_24h column
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name='exit_signals' AND column_name='entry_volume_24h'
    ) THEN
        ALTER TABLE exit_signals ADD COLUMN entry_volume_24h DOUBLE PRECISION;
        RAISE NOTICE 'Added column: exit_signals.entry_volume_24h';
    ELSE
        RAISE NOTICE 'Column already exists: exit_signals.entry_volume_24h';
    END IF;

    -- Add entry_age_hours column
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name='exit_signals' AND column_name='entry_age_hours'
    ) THEN
        ALTER TABLE exit_signals ADD COLUMN entry_age_hours DOUBLE PRECISION;
        RAISE NOTICE 'Added column: exit_signals.entry_age_hours';
    ELSE
        RAISE NOTICE 'Column already exists: exit_signals.entry_age_hours';
    END IF;
END $$;

-- ============================================================================
-- TABLE: position_contexts (Token monitoring metadata)
-- ============================================================================
DO $$ 
BEGIN
    -- Add entry_liquidity column
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name='position_contexts' AND column_name='entry_liquidity'
    ) THEN
        ALTER TABLE position_contexts ADD COLUMN entry_liquidity DOUBLE PRECISION;
        RAISE NOTICE 'Added column: position_contexts.entry_liquidity';
    ELSE
        RAISE NOTICE 'Column already exists: position_contexts.entry_liquidity';
    END IF;
END $$;

-- ============================================================================
-- TABLE: signal_history (Signal generation metadata)
-- ============================================================================
DO $$ 
BEGIN
    -- Add entry_liquidity column
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns 
        WHERE table_name='signal_history' AND column_name='entry_liquidity'
    ) THEN
        ALTER TABLE signal_history ADD COLUMN entry_liquidity DOUBLE PRECISION;
        RAISE NOTICE 'Added column: signal_history.entry_liquidity';
    ELSE
        RAISE NOTICE 'Column already exists: signal_history.entry_liquidity';
    END IF;
END $$;

-- ============================================================================
-- Create indexes for performance optimization
-- ============================================================================
DO $$ 
BEGIN
    -- Index on token_performance for AI pattern matching queries
    IF NOT EXISTS (
        SELECT 1 FROM pg_indexes 
        WHERE tablename = 'token_performance' 
        AND indexname = 'idx_token_performance_ai_features'
    ) THEN
        CREATE INDEX idx_token_performance_ai_features 
        ON token_performance(signal_category, conviction_score, entry_social_score);
        RAISE NOTICE 'Created index: idx_token_performance_ai_features';
    ELSE
        RAISE NOTICE 'Index already exists: idx_token_performance_ai_features';
    END IF;

    -- Index on exit_signals for exit AI learning queries
    IF NOT EXISTS (
        SELECT 1 FROM pg_indexes 
        WHERE tablename = 'exit_signals' 
        AND indexname = 'idx_exit_signals_ai_features'
    ) THEN
        CREATE INDEX idx_exit_signals_ai_features 
        ON exit_signals(entry_social_score, entry_liquidity, entry_age_hours);
        RAISE NOTICE 'Created index: idx_exit_signals_ai_features';
    ELSE
        RAISE NOTICE 'Index already exists: idx_exit_signals_ai_features';
    END IF;
END $$;

COMMIT;

-- ============================================================================
-- VERIFICATION QUERY: Check all columns were added successfully
-- ============================================================================
SELECT 
    table_name,
    column_name,
    data_type,
    is_nullable
FROM information_schema.columns
WHERE table_name IN ('token_performance', 'exit_signals', 'position_contexts', 'signal_history')
    AND column_name IN (
        'entry_liquidity', 'entry_social_score', 'entry_tweet_count', 
        'entry_unique_users', 'entry_volume_24h', 'entry_age_hours',
        'conviction_score', 'signal_category'
    )
ORDER BY table_name, column_name;

-- ============================================================================
-- END OF MIGRATION
-- ============================================================================
