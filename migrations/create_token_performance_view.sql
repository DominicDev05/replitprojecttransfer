-- ============================================
-- Token Performance View Migration
-- Creates a materialized view to replace token_performance table
-- Aggregates data from exit_signals (single source of truth)
-- ============================================

-- Step 1: Create the materialized view
CREATE MATERIALIZED VIEW IF NOT EXISTS token_performance_view AS
SELECT 
    token_address,
    token_name,
    token_symbol,
    
    -- Entry metrics (from first exit record)
    MIN(entry_timestamp) AS entry_timestamp,
    MIN(entry_price) AS entry_price,
    MIN(entry_market_cap) AS entry_market_cap,
    
    -- Exit metrics
    MAX(exit_timestamp) AS last_exit_timestamp,
    COUNT(*) AS total_exits,
    
    -- Performance metrics
    MAX(max_roi_pct) AS max_roi_pct,
    
    -- Calculate weighted average ROI
    -- Uses percent_to_exit to weight each exit's contribution
    CASE 
        WHEN SUM(COALESCE(percent_to_exit, 0)) > 0 THEN
            SUM(exit_roi_pct * COALESCE(percent_to_exit, 0) / 100.0) / 
            SUM(COALESCE(percent_to_exit, 0) / 100.0)
        ELSE
            AVG(exit_roi_pct)
    END AS total_roi_pct,
    
    -- Calculate total time held (entry to last exit)
    EXTRACT(EPOCH FROM (MAX(exit_timestamp) - MIN(entry_timestamp))) / 3600 AS total_time_held_hours,
    
    -- Investment calculator: $10 investment return
    -- Simulates following the bot's exit strategy
    (10.0 + SUM(
        10.0 * (COALESCE(percent_to_exit, 0) / 100.0) * (exit_roi_pct / 100.0)
    )) AS investment_10_return,
    
    -- Aggregate all exits as JSON array (ordered by timestamp)
    json_agg(
        json_build_object(
            'timestamp', exit_timestamp,
            'price', exit_price,
            'market_cap', exit_market_cap,
            'roi_pct', exit_roi_pct,
            'type', exit_type,
            'percent_sold', percent_to_exit,
            'hours_held', hours_held,
            'ai_reasoning', ai_exit_reasoning
        ) ORDER BY exit_timestamp ASC
    ) AS all_exits,
    
    -- First 3 exits for backward compatibility with old table
    MAX(CASE WHEN row_num = 1 THEN exit_timestamp END) AS exit1_timestamp,
    MAX(CASE WHEN row_num = 1 THEN exit_price END) AS exit1_price,
    MAX(CASE WHEN row_num = 1 THEN exit_market_cap END) AS exit1_market_cap,
    MAX(CASE WHEN row_num = 1 THEN exit_roi_pct END) AS exit1_roi_pct,
    MAX(CASE WHEN row_num = 1 THEN exit_type END) AS exit1_type,
    MAX(CASE WHEN row_num = 1 THEN percent_to_exit END) AS exit1_percent_sold,
    
    MAX(CASE WHEN row_num = 2 THEN exit_timestamp END) AS exit2_timestamp,
    MAX(CASE WHEN row_num = 2 THEN exit_price END) AS exit2_price,
    MAX(CASE WHEN row_num = 2 THEN exit_market_cap END) AS exit2_market_cap,
    MAX(CASE WHEN row_num = 2 THEN exit_roi_pct END) AS exit2_roi_pct,
    MAX(CASE WHEN row_num = 2 THEN exit_type END) AS exit2_type,
    MAX(CASE WHEN row_num = 2 THEN percent_to_exit END) AS exit2_percent_sold,
    
    MAX(CASE WHEN row_num = 3 THEN exit_timestamp END) AS exit3_timestamp,
    MAX(CASE WHEN row_num = 3 THEN exit_price END) AS exit3_price,
    MAX(CASE WHEN row_num = 3 THEN exit_market_cap END) AS exit3_market_cap,
    MAX(CASE WHEN row_num = 3 THEN exit_roi_pct END) AS exit3_roi_pct,
    MAX(CASE WHEN row_num = 3 THEN exit_type END) AS exit3_type,
    MAX(CASE WHEN row_num = 3 THEN percent_to_exit END) AS exit3_percent_sold,
    
    -- Outcome category
    CASE 
        WHEN AVG(exit_roi_pct) >= 60 THEN 'SUCCESSFUL'
        WHEN AVG(exit_roi_pct) >= 0 THEN 'LOW_PERFORMER'
        ELSE 'FAILURE'
    END AS outcome_category,
    
    -- Metadata
    NOW() AS last_updated

FROM (
    SELECT 
        *,
        ROW_NUMBER() OVER (PARTITION BY token_address ORDER BY exit_timestamp ASC) AS row_num
    FROM exit_signals
) ranked_exits

GROUP BY token_address, token_name, token_symbol;

-- Step 2: Create indexes for performance
CREATE UNIQUE INDEX IF NOT EXISTS idx_token_performance_view_address 
ON token_performance_view(token_address);

CREATE INDEX IF NOT EXISTS idx_token_performance_view_outcome 
ON token_performance_view(outcome_category);

CREATE INDEX IF NOT EXISTS idx_token_performance_view_roi 
ON token_performance_view(total_roi_pct);

CREATE INDEX IF NOT EXISTS idx_token_performance_view_timestamp 
ON token_performance_view(entry_timestamp);

-- Step 3: Refresh the materialized view
-- This populates it with current data from exit_signals
REFRESH MATERIALIZED VIEW token_performance_view;

-- Step 4: Grant permissions (if needed)
-- GRANT SELECT ON token_performance_view TO your_app_user;

-- ============================================
-- INSTRUCTIONS FOR MANUAL EXECUTION
-- ============================================
-- 
-- Run this on your production database:
-- 1. Copy the entire script above
-- 2. Execute in your PostgreSQL database pane
-- 3. The view will be created and populated automatically
-- 
-- To refresh the view after new exits are added:
-- REFRESH MATERIALIZED VIEW token_performance_view;
-- 
-- Note: For automatic refresh, we'll add a trigger or
-- background job later to refresh after each exit write.
-- ============================================
