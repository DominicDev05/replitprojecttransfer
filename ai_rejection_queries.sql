-- ================================================
-- AI REJECTION LEARNING SYSTEM - SQL HELPER QUERIES
-- ================================================
-- Use these queries in your PRODUCTION database to review and mark AI mistakes
-- The bot is running on REVERSED VM, so only YOU can access the production database

-- ================================================
-- 1. VIEW RECENT AI REJECTIONS (Last 24 hours)
-- ================================================
SELECT 
    token_name,
    token_symbol,
    token_address,
    rejection_category,
    ai_confidence,
    ai_conviction,
    market_cap,
    social_score,
    LEFT(rejection_reason, 150) as reason_preview,
    rejection_timestamp
FROM ai_rejections 
WHERE rejection_timestamp > now() - interval '24 hours'
ORDER BY rejection_timestamp DESC 
LIMIT 50;

-- ================================================
-- 2. CHECK IF AI REJECTED A SPECIFIC TOKEN (by partial address)
-- ================================================
-- Replace 'ABC' with first 3-8 characters of the token address
SELECT 
    token_name,
    token_symbol,
    token_address,
    rejection_category,
    ai_confidence,
    ai_conviction,
    market_cap,
    social_score,
    rejection_reason,
    rejection_timestamp,
    marked_as_mistake,
    user_feedback
FROM ai_rejections 
WHERE token_address LIKE 'ABC%'  -- Replace ABC with token address prefix
ORDER BY rejection_timestamp DESC;

-- ================================================
-- 3. MARK A TOKEN AS "AI MADE A MISTAKE" (Manual Review)
-- ================================================
-- Use this after you verify the token pumped 100%+ on DexScreener/Pump.fun
-- Replace values in the UPDATE statement:
UPDATE ai_rejections 
SET 
    marked_as_mistake = TRUE,
    user_feedback = 'Pumped 500% in 4 hours - AI should have caught this pattern',
    actual_performance_24h = 500.0,  -- Replace with actual ROI %
    feedback_timestamp = now()
WHERE token_address = 'FULL_TOKEN_ADDRESS_HERE';  -- Replace with full token address

-- ================================================
-- 4. VIEW ALL TOKENS MARKED AS MISTAKES (Learning Data)
-- ================================================
SELECT 
    token_name,
    token_symbol,
    token_address,
    rejection_category,
    ai_confidence,
    ai_conviction,
    market_cap,
    social_score,
    actual_performance_24h as roi_pct,
    user_feedback,
    LEFT(rejection_reason, 200) as why_ai_rejected,
    rejection_timestamp,
    feedback_timestamp
FROM ai_rejections 
WHERE marked_as_mistake = TRUE
ORDER BY feedback_timestamp DESC;

-- ================================================
-- 5. AI REJECTION STATISTICS (Breakdown by Category)
-- ================================================
SELECT 
    rejection_category,
    COUNT(*) as total_rejections,
    AVG(ai_confidence) as avg_confidence,
    AVG(ai_conviction) as avg_conviction,
    COUNT(CASE WHEN marked_as_mistake THEN 1 END) as mistakes_found,
    ROUND(
        COUNT(CASE WHEN marked_as_mistake THEN 1 END)::numeric / COUNT(*)::numeric * 100, 
        2
    ) as mistake_rate_pct
FROM ai_rejections 
WHERE rejection_timestamp > now() - interval '7 days'
GROUP BY rejection_category
ORDER BY total_rejections DESC;

-- ================================================
-- 6. FIND TOKENS REJECTED WITH SIMILAR PATTERNS TO A PUMPER
-- ================================================
-- Use this to find other tokens the AI rejected with similar characteristics
-- Replace the market cap and social score ranges with the pumper's metrics
SELECT 
    token_name,
    token_symbol,
    token_address,
    ai_confidence,
    ai_conviction,
    market_cap,
    social_score,
    LEFT(rejection_reason, 150) as reason,
    rejection_timestamp
FROM ai_rejections 
WHERE 
    market_cap BETWEEN 100000 AND 300000  -- Replace with pumper's MC ±50%
    AND social_score BETWEEN 30 AND 60     -- Replace with pumper's score ±15
    AND rejection_timestamp > now() - interval '7 days'
    AND marked_as_mistake = FALSE
ORDER BY ai_confidence DESC
LIMIT 20;

-- ================================================
-- 7. EXPORT MISTAKES FOR AI RETRAINING (CSV Format)
-- ================================================
-- This query formats the data for potential AI retraining
SELECT 
    token_address,
    rejection_category,
    ai_confidence,
    ai_conviction,
    market_cap,
    liquidity,
    social_score,
    twitter_mentions,
    twitter_users,
    actual_performance_24h,
    rejection_reason
FROM ai_rejections 
WHERE marked_as_mistake = TRUE
  AND added_to_training = FALSE
ORDER BY feedback_timestamp DESC;

-- ================================================
-- 8. MARK MISTAKES AS ADDED TO TRAINING (After Retraining)
-- ================================================
-- Run this after you've exported mistakes and used them to update AI thresholds
UPDATE ai_rejections 
SET added_to_training = TRUE
WHERE marked_as_mistake = TRUE
  AND added_to_training = FALSE;

-- ================================================
-- 9. DAILY AI REJECTION SUMMARY
-- ================================================
SELECT 
    DATE(rejection_timestamp) as rejection_date,
    rejection_category,
    COUNT(*) as total_rejections,
    AVG(ai_confidence) as avg_confidence,
    MIN(ai_confidence) as min_confidence,
    MAX(ai_confidence) as max_confidence
FROM ai_rejections 
WHERE rejection_timestamp > now() - interval '7 days'
GROUP BY DATE(rejection_timestamp), rejection_category
ORDER BY rejection_date DESC, total_rejections DESC;

-- ================================================
-- 10. FIND TOP PERFORMERS THAT WERE REJECTED (By Social Score)
-- ================================================
-- This helps identify if AI is being too strict on social requirements
SELECT 
    token_name,
    token_symbol,
    token_address,
    social_score,
    twitter_mentions,
    twitter_users,
    ai_confidence,
    market_cap,
    rejection_reason
FROM ai_rejections 
WHERE social_score < 40  -- Low social tokens
  AND rejection_timestamp > now() - interval '24 hours'
  AND rejection_category != 'LOW_CONFIDENCE'
ORDER BY market_cap DESC
LIMIT 30;
