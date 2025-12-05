-- Migration: Add social metrics to entry_chart_patterns table
-- Date: December 5, 2025
-- Purpose: Enable AI learning to correlate social metrics with token performance

-- ============================================
-- 1. ENTRY_CHART_PATTERNS TABLE
-- ============================================

-- Add social_score column (TweetScout score at entry)
ALTER TABLE entry_chart_patterns 
ADD COLUMN IF NOT EXISTS social_score FLOAT;

-- Add tweet_count column
ALTER TABLE entry_chart_patterns 
ADD COLUMN IF NOT EXISTS tweet_count INTEGER;

-- Add unique_users column
ALTER TABLE entry_chart_patterns 
ADD COLUMN IF NOT EXISTS unique_users INTEGER;

-- ============================================
-- 2. VERIFY ALL SOCIAL COLUMNS EXIST
-- ============================================

-- Verify entry_chart_patterns columns
SELECT 'entry_chart_patterns' as table_name, column_name, data_type 
FROM information_schema.columns 
WHERE table_name = 'entry_chart_patterns' 
  AND column_name IN ('social_score', 'tweet_count', 'unique_users')

UNION ALL

-- Verify token_performance columns (should already exist)
SELECT 'token_performance' as table_name, column_name, data_type 
FROM information_schema.columns 
WHERE table_name = 'token_performance' 
  AND column_name IN ('entry_social_score', 'entry_tweet_count', 'entry_unique_users')

UNION ALL

-- Verify exit_signals columns (should already exist)
SELECT 'exit_signals' as table_name, column_name, data_type 
FROM information_schema.columns 
WHERE table_name = 'exit_signals' 
  AND column_name IN ('entry_social_score', 'entry_tweet_count', 'entry_unique_users')

ORDER BY table_name, column_name;
