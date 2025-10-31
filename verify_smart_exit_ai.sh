#!/bin/bash
# ========================================
# Smart Exit AI Verification Script
# Run this after tokens have exited to verify the learning system
# ========================================

echo "========================================="
echo "🧠 SMART EXIT AI VERIFICATION"
echo "========================================="
echo ""

DB_URL="${DATABASE_URL}"

echo "1️⃣ Checking if Smart Exit AI columns exist..."
echo "----------------------------------------"
psql "$DB_URL" -c "SELECT column_name, data_type FROM information_schema.columns WHERE table_name = 'exit_chart_patterns' AND column_name IN ('exit_score_trend', 'exit_score_structure', 'is_at_support_in_uptrend', 'hold_boost_applied', 'was_premature_exit', 'missed_upside_pct') ORDER BY column_name;"
echo ""

echo "2️⃣ Recent exits with Smart Exit AI data..."
echo "----------------------------------------"
psql "$DB_URL" -c "
SELECT 
    token_symbol,
    roi_at_exit,
    exit_score_trend,
    exit_score_structure,
    exit_score_momentum,
    is_at_support_in_uptrend,
    hold_boost_applied,
    action_recommendation,
    created_at
FROM exit_chart_patterns 
WHERE created_at > NOW() - INTERVAL '7 days'
ORDER BY created_at DESC 
LIMIT 5;
"
echo ""

echo "3️⃣ Learning Pattern Analysis: HOLD Boost Effectiveness..."
echo "----------------------------------------"
psql "$DB_URL" -c "
SELECT 
    COUNT(*) as total_exits,
    COUNT(*) FILTER (WHERE hold_boost_applied = TRUE) as hold_boosts_applied,
    COUNT(*) FILTER (WHERE is_at_support_in_uptrend = TRUE) as at_support_in_uptrend,
    COUNT(*) FILTER (WHERE was_premature_exit = TRUE) as premature_exits,
    ROUND(AVG(missed_upside_pct), 2) as avg_missed_upside
FROM exit_chart_patterns 
WHERE created_at > NOW() - INTERVAL '7 days';
"
echo ""

echo "4️⃣ Post-Exit Outcome Tracking (Learning Data)..."
echo "----------------------------------------"
psql "$DB_URL" -c "
SELECT 
    token_symbol,
    ROUND(roi_at_exit::numeric, 2) as exit_roi,
    ROUND(roi_1h_after_exit::numeric, 2) as roi_1h_later,
    ROUND(roi_4h_after_exit::numeric, 2) as roi_4h_later,
    was_premature_exit,
    ROUND(missed_upside_pct::numeric, 2) as missed_upside,
    action_recommendation
FROM exit_chart_patterns 
WHERE created_at > NOW() - INTERVAL '7 days'
  AND roi_1h_after_exit IS NOT NULL
ORDER BY created_at DESC 
LIMIT 5;
"
echo ""

echo "5️⃣ Exit Score Components Analysis..."
echo "----------------------------------------"
psql "$DB_URL" -c "
SELECT 
    token_symbol,
    ROUND(exit_score_trend::numeric, 3) as trend_score,
    ROUND(exit_score_structure::numeric, 3) as structure_score,
    ROUND(exit_score_momentum::numeric, 3) as momentum_score,
    ROUND(exit_score_final::numeric, 3) as final_score,
    action_recommendation
FROM exit_chart_patterns 
WHERE created_at > NOW() - INTERVAL '7 days'
ORDER BY created_at DESC 
LIMIT 5;
"
echo ""

echo "6️⃣ PEENK-Style Cases (Exits at Support in Uptrend)..."
echo "----------------------------------------"
psql "$DB_URL" -c "
SELECT 
    token_symbol,
    ROUND(roi_at_exit::numeric, 2) as exit_roi,
    ROUND(roi_1h_after_exit::numeric, 2) as roi_1h_later,
    was_premature_exit,
    hold_boost_applied,
    action_recommendation,
    created_at
FROM exit_chart_patterns 
WHERE is_at_support_in_uptrend = TRUE
ORDER BY created_at DESC 
LIMIT 5;
"
echo ""

echo "========================================="
echo "✅ Verification Complete!"
echo "========================================="
echo ""
echo "💡 TIP: Run this script regularly to monitor AI learning progress"
echo "📊 Command: bash verify_smart_exit_ai.sh"
echo ""
