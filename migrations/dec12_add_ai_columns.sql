-- ============================================================================
-- Production Database Migration: Dec 12, 2025
-- Add missing columns for full 25-factor AI learning in entry_chart_patterns
-- ============================================================================
-- RUN THIS ON PRODUCTION DATABASE BEFORE DEPLOYING NEW CODE
-- ============================================================================

-- Category 1: MARKET - Add missing columns
ALTER TABLE entry_chart_patterns ADD COLUMN IF NOT EXISTS entry_market_cap FLOAT;
ALTER TABLE entry_chart_patterns ADD COLUMN IF NOT EXISTS entry_liquidity FLOAT;
ALTER TABLE entry_chart_patterns ADD COLUMN IF NOT EXISTS entry_volume_5m FLOAT;

-- Category 5: SECURITY - Add missing columns
ALTER TABLE entry_chart_patterns ADD COLUMN IF NOT EXISTS holder_concentration FLOAT;
ALTER TABLE entry_chart_patterns ADD COLUMN IF NOT EXISTS lp_lock_pct FLOAT;
ALTER TABLE entry_chart_patterns ADD COLUMN IF NOT EXISTS wallet_cluster_risk VARCHAR(20);

-- Granular sub-classifications for better AI discrimination
ALTER TABLE entry_chart_patterns ADD COLUMN IF NOT EXISTS trend_sub VARCHAR(30);
ALTER TABLE entry_chart_patterns ADD COLUMN IF NOT EXISTS lifecycle_sub VARCHAR(30);

-- Verify columns exist (should return 8 columns if all added successfully)
SELECT column_name, data_type 
FROM information_schema.columns 
WHERE table_name = 'entry_chart_patterns' 
AND column_name IN (
    'entry_market_cap', 
    'entry_liquidity', 
    'entry_volume_5m',
    'holder_concentration', 
    'lp_lock_pct', 
    'wallet_cluster_risk',
    'trend_sub',
    'lifecycle_sub'
);

-- ============================================================================
-- VERIFICATION SQLs (run after a few new signals to verify data quality)
-- ============================================================================
-- 1. Check RSI variance (should NOT all be 50 anymore!)
-- SELECT token_symbol, rsi, rsi_signal, created_at 
-- FROM entry_chart_patterns 
-- WHERE created_at > NOW() - INTERVAL '4 hours'
-- ORDER BY created_at DESC LIMIT 20;

-- 2. Check entry_position distribution (should have 8 different values now)
-- SELECT entry_position, COUNT(*) as count 
-- FROM entry_chart_patterns 
-- WHERE created_at > NOW() - INTERVAL '4 hours'
-- GROUP BY entry_position;

-- 3. Check trend_sub distribution (should show explosive/strong/moderate/etc.)
-- SELECT trend_sub, COUNT(*) as count 
-- FROM entry_chart_patterns 
-- WHERE created_at > NOW() - INTERVAL '4 hours'
-- GROUP BY trend_sub;

-- 4. Check lifecycle_sub distribution
-- SELECT lifecycle_sub, COUNT(*) as count 
-- FROM entry_chart_patterns 
-- WHERE created_at > NOW() - INTERVAL '4 hours'
-- GROUP BY lifecycle_sub;

-- 5. Check market data is populating
-- SELECT token_symbol, entry_market_cap, entry_liquidity, entry_volume_5m
-- FROM entry_chart_patterns 
-- WHERE created_at > NOW() - INTERVAL '4 hours'
-- ORDER BY created_at DESC LIMIT 20;

-- 6. Check security data is populating
-- SELECT token_symbol, holder_concentration, lp_lock_pct, wallet_cluster_risk
-- FROM entry_chart_patterns 
-- WHERE created_at > NOW() - INTERVAL '4 hours'
-- ORDER BY created_at DESC LIMIT 20;

-- 7. Check fibonacci_retracement is populating
-- SELECT token_symbol, fibonacci_retracement, at_fibonacci_level
-- FROM entry_chart_patterns 
-- WHERE created_at > NOW() - INTERVAL '4 hours'
-- ORDER BY created_at DESC LIMIT 20;
