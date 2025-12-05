-- Migration: Comprehensive Schema Sync for AI Learning
-- Date: December 5, 2025
-- Purpose: Add missing columns to token_performance and signal_history for full AI learning capability

-- ============================================
-- 1. TOKEN_PERFORMANCE TABLE - Exit Learning
-- ============================================

-- Add exit_timestamp for timeline context
ALTER TABLE token_performance 
ADD COLUMN IF NOT EXISTS exit_timestamp TIMESTAMP WITH TIME ZONE;

-- Add AI confidence fields for entry context
ALTER TABLE token_performance 
ADD COLUMN IF NOT EXISTS ai_confidence DOUBLE PRECISION;

ALTER TABLE token_performance 
ADD COLUMN IF NOT EXISTS entry_confidence DOUBLE PRECISION;

-- Add social metrics for correlation learning
ALTER TABLE token_performance 
ADD COLUMN IF NOT EXISTS entry_social_score DOUBLE PRECISION;

ALTER TABLE token_performance 
ADD COLUMN IF NOT EXISTS entry_tweet_count INTEGER;

ALTER TABLE token_performance 
ADD COLUMN IF NOT EXISTS entry_unique_users INTEGER;

-- ============================================
-- 2. SIGNAL_HISTORY TABLE - Entry Learning
-- ============================================

-- Add social metrics for entry signals
ALTER TABLE signal_history 
ADD COLUMN IF NOT EXISTS social_score DOUBLE PRECISION;

ALTER TABLE signal_history 
ADD COLUMN IF NOT EXISTS tweet_count INTEGER;

ALTER TABLE signal_history 
ADD COLUMN IF NOT EXISTS unique_users INTEGER;

-- ============================================
-- 3. EXIT_SIGNALS TABLE - Full Exit Context
-- ============================================

-- Ensure exit_signals has AI confidence (already exists, but verify)
ALTER TABLE exit_signals 
ADD COLUMN IF NOT EXISTS entry_ai_confidence DOUBLE PRECISION;

-- ============================================
-- 4. VERIFICATION QUERIES
-- ============================================

-- Run this to verify all columns exist after migration:

SELECT 'token_performance' as table_name, column_name, data_type 
FROM information_schema.columns 
WHERE table_name = 'token_performance' 
  AND column_name IN ('exit_timestamp', 'ai_confidence', 'entry_confidence', 'entry_social_score', 'entry_tweet_count', 'entry_unique_users')

UNION ALL

SELECT 'signal_history' as table_name, column_name, data_type 
FROM information_schema.columns 
WHERE table_name = 'signal_history' 
  AND column_name IN ('social_score', 'tweet_count', 'unique_users')

UNION ALL

SELECT 'exit_signals' as table_name, column_name, data_type 
FROM information_schema.columns 
WHERE table_name = 'exit_signals' 
  AND column_name IN ('entry_ai_confidence')

ORDER BY table_name, column_name;
