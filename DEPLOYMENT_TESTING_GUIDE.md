# 🚀 Deployment Testing Guide - New Features Validation
**Date**: November 20, 2025  
**Purpose**: Verify all recent fixes and enhancements are working in production

---

## 📋 Overview

This guide provides specific log keywords and database queries to verify:
1. **Four Critical Fixes** (Nov 20 - Validated via automated tests)
2. **Three New Enhancements** (Nov 20 - Need production validation)

---

## 🔍 Part 1: Log Keywords to Search For

### Enhancement #1: ExhaustionDetector
**Log Keywords:**
```
"EXHAUSTION DETECTED (Enhancement #1"
"EXHAUSTION BOOST"
"Exhaustion Score:"
"Volume Divergence:"
"RSI Divergence:"
"RSI OVERBOUGHT"
```

**What to Look For:**
- Should see these logs when RSI > 70 (overbought conditions)
- `Exhaustion Score` should be between 0.2-1.0
- `BOOST APPLIED` should show +0.06 to +0.30 boost
- Currently only RSI overbought works (volume/RSI divergence needs historical data)

**Example Good Log:**
```
🔥💥 EXHAUSTION DETECTED (Enhancement #1 - Nov 20, 2025)
   📊 Exhaustion Score: 0.20
   🚨 Signals: RSI overbought: 74.2 (exhaustion likely)
   📈 Volume Divergence: False
   📉 RSI Divergence: False
   🎯 RSI Value: 74.2
   ✅ BOOST APPLIED: +0.060 (exhaustion_score × 0.3)
```

---

### Enhancement #2: DynamicExitThreshold
**Log Keywords:**
```
"EXIT THRESHOLD PASSED (Enhancement #2"
"EXIT THRESHOLD NOT MET (Enhancement #2"
"Dynamic Threshold:"
"vs 0.40 fixed"
"Threshold Reasoning:"
```

**What to Look For:**
- Threshold should vary from 0.05 (high ROI) to 0.40 (low ROI)
- High ROI positions (>90%) should show threshold ~0.05-0.10
- Low ROI positions (<10%) should show threshold ~0.35-0.40
- Should see ROI%, Time, and TP count in logs

**Example Good Log (High ROI - Easy Exit):**
```
✅ EXIT THRESHOLD PASSED (Enhancement #2 - Nov 20, 2025)
   🎯 PARTIAL Score: 0.650
   🛡️ HOLD Score: 0.500
   📊 Dynamic Threshold: 0.080 (vs 0.40 fixed)
   ✅ Gap: 0.150 (exceeds 0.080 threshold)
   📍 Threshold Reasoning: High ROI (92.3%) → aggressive TP
   🎲 ROI=92.3%, Time=45m, TPs=1
```

**Example Good Log (Low ROI - Conservative):**
```
🛡️ EXIT THRESHOLD NOT MET (Enhancement #2 - Nov 20, 2025) - HOLDING
   📉 Best Exit Score: 0.550
   🛡️ HOLD Score: 0.500
   ❌ Gap: 0.050 (need: 0.350)
   📊 Dynamic Threshold: 0.350 (vs 0.40 fixed)
   📍 Threshold Reasoning: Low ROI (8.5%) → conservative hold
   🎲 ROI=8.5%, Time=15m, TPs=0
```

---

### Enhancement #3: HoldTimeDecay
**Log Keywords:**
```
"HOLD BOOST CAPPED (GLOBAL)"
"ABSOLUTE CAP, no decay"
"CHART-AWARE HOLD BOOST"
"after decay"
"Time decay:"
```

**What to Look For:**
- ROI ≥50%: Should always show "ABSOLUTE CAP, no decay" with +0.15
- ROI <50%: Should show time decay reducing boost over time
- Fresh positions (<30m): 100% boost strength
- Mid-age positions (30-120m): Decaying from 100% to 30%
- Stale positions (>120m): 30% minimum boost strength

**Example Good Log (High ROI - No Decay):**
```
📊 HOLD BOOST CAPPED (GLOBAL): +0.15 (ROI=87.5% - ABSOLUTE CAP, no decay)
```

**Example Good Log (Fresh Position - Full Boost):**
```
📊 CHART-AWARE HOLD BOOST: +0.80 → +0.80 after decay (ROI=18.3%)
   Support: 0.000123, Trend: uptrend
   ⏰ Time decay: 100% (age=12m) - Fresh position, full protection
```

**Example Good Log (Aging Position - Decaying):**
```
📊 HOLD BOOST REDUCED: +0.40 → +0.22 after decay (ROI=35.8%, TPs=1)
   ⏰ Time decay: 55% (age=75m) - Position aging, reduced hold strength
```

---

### Critical Fixes (Validated Nov 20)
**Log Keywords:**
```
"HOLD BOOST CAPPED (GLOBAL)"     # Fix #1
"Cache invalidation"              # Fix #2
"Structure penalty clamped"       # Fix #4
```

**Fix #1 - HOLD Boost Cap:**
- Should NEVER see boost >+0.15 when ROI ≥50%

**Fix #2 - Cache Invalidation:**
- Cache should invalidate on ≥3% price movement or 5s TTL
- Check for "reference_price" in cache keys

**Fix #4 - Structure Normalization:**
- Structure penalty should be clamped to -0.5 max
- Should see "Structure penalty clamped" logs during dumps

---

## 💾 Part 2: Database Queries to Run

### Query 1: Verify Exit Reasons Are Being Saved
**Purpose**: Confirm `ai_exit_reasoning` field is being populated (critical for AI learning)

```sql
-- Check recent exits have AI reasoning saved
SELECT 
    token_symbol,
    exit_type,
    exit_roi_pct,
    exit_timestamp,
    LEFT(ai_exit_reasoning, 100) as reasoning_preview,
    ai_exit_confidence
FROM exit_signals
WHERE exit_timestamp >= NOW() - INTERVAL '24 hours'
ORDER BY exit_timestamp DESC
LIMIT 20;
```

**What to Look For:**
- `ai_exit_reasoning` should NOT be NULL or empty
- Should contain detailed reasoning (e.g., "Pattern-based exit decision", "Dump detected")
- `ai_exit_confidence` should be between 0.0-1.0

---

### Query 2: Check Exit Pattern Data is Complete
**Purpose**: Verify new enhancement data is being captured

```sql
-- Check if exit chart patterns table has data
SELECT 
    token_symbol,
    roi_at_exit,
    exit_score_final,
    hold_boost_applied,
    action_recommendation,
    exit_timestamp
FROM exit_chart_patterns
WHERE exit_timestamp >= NOW() - INTERVAL '24 hours'
ORDER BY exit_timestamp DESC
LIMIT 10;
```

**What to Look For:**
- `exit_score_final` should be populated (from exit_score_composer)
- `hold_boost_applied` shows if HOLD boost was active
- `action_recommendation` shows AI decision (HOLD, PARTIAL_EXIT, FULL_EXIT)

---

### Query 3: Verify Post-Exit Tracking is Working
**Purpose**: Confirm passive learning is tracking outcomes after exit

```sql
-- Check if post-exit outcomes are being tracked
SELECT 
    token_symbol,
    exit_roi_pct,
    roi_1h_after_exit,
    roi_4h_after_exit,
    roi_24h_after_exit,
    missed_upside_pct,
    exit_quality_score,
    learning_outcome
FROM exit_chart_patterns
WHERE exit_timestamp >= NOW() - INTERVAL '48 hours'
  AND roi_1h_after_exit IS NOT NULL  -- Has been tracked
ORDER BY exit_timestamp DESC
LIMIT 20;
```

**What to Look For:**
- `roi_1h_after_exit`, `roi_4h_after_exit`, `roi_24h_after_exit` should be populated 1-24 hours after exit
- `missed_upside_pct` shows if we exited too early (positive = missed gains)
- `learning_outcome` should be: "sold_too_early", "sold_perfectly", "sold_at_good_time", "could_have_held_longer"

---

### Query 4: Count Enhancement Usage
**Purpose**: See how often each enhancement is triggered

```sql
-- Count enhancement activations (requires checking production logs)
-- This query checks exit_chart_patterns for enhancement indicators

-- Check exhaustion detection frequency
SELECT 
    COUNT(*) as total_exits,
    COUNT(CASE WHEN exit_score_final > 0.6 THEN 1 END) as high_exit_scores,
    AVG(exit_score_final) as avg_exit_score
FROM exit_chart_patterns
WHERE exit_timestamp >= NOW() - INTERVAL '24 hours';
```

---

### Query 5: Performance Analysis
**Purpose**: Compare performance of exits with different features

```sql
-- Compare exit quality by feature usage
SELECT 
    hold_boost_applied,
    COUNT(*) as exit_count,
    AVG(roi_at_exit) as avg_roi_at_exit,
    AVG(missed_upside_pct) as avg_missed_upside,
    AVG(exit_quality_score) as avg_quality_score
FROM exit_chart_patterns
WHERE exit_timestamp >= NOW() - INTERVAL '7 days'
  AND exit_quality_score IS NOT NULL
GROUP BY hold_boost_applied;
```

**What to Look For:**
- Compare performance of exits WITH vs WITHOUT HOLD boost
- Lower `avg_missed_upside` = better timing
- Higher `avg_quality_score` = better exits

---

## 🎯 Part 3: Key Success Metrics

### Enhancement #1: ExhaustionDetector
✅ **Working If:**
- Logs show "EXHAUSTION DETECTED" during RSI >70 conditions
- Boost values between +0.06 to +0.30
- No errors in logs

⚠️ **Limitation:**
- Volume/RSI divergence detection won't trigger until historical data tracking is added
- Currently only RSI overbought (>70) detection works

---

### Enhancement #2: DynamicExitThreshold
✅ **Working If:**
- High ROI positions (>90%) show threshold 0.05-0.15
- Low ROI positions (<10%) show threshold 0.35-0.40
- "vs 0.40 fixed" appears in logs showing comparison
- More exits happen at high ROI (easier threshold)

❌ **Red Flags:**
- All thresholds showing 0.40 (means not working)
- No "Enhancement #2" in logs

---

### Enhancement #3: HoldTimeDecay
✅ **Working If:**
- ROI ≥50% ALWAYS shows +0.15 with "ABSOLUTE CAP, no decay"
- ROI <50% shows decay over time (100% → 30%)
- Fresh positions (<30m) show 100% decay factor
- Stale positions (>120m) show 30% decay factor

❌ **Red Flags:**
- ROI ≥50% showing decay (should be absolute +0.15)
- All positions showing same boost (no time decay)

---

## 🔧 Troubleshooting

### No Logs Found?
1. Check bot is actually running in deployment
2. Verify positions are being monitored
3. Check logs are being written to production database

### Logs Show Errors?
1. Search for "Error" in logs around enhancement keywords
2. Check Python stack traces
3. Verify all imports are correct in deployed code

### Database Fields NULL?
1. Check `ai_exit_reasoning` is being set in ai_exit_decision_engine.py
2. Verify database schema has all new columns
3. Check database connection is stable

---

## 📊 Quick Health Check Script

Run these queries in sequence to verify system health:

```sql
-- 1. Check recent activity
SELECT COUNT(*) as positions_last_24h 
FROM exit_signals 
WHERE exit_timestamp >= NOW() - INTERVAL '24 hours';

-- 2. Check AI reasoning is populated
SELECT COUNT(*) as exits_with_reasoning
FROM exit_signals 
WHERE exit_timestamp >= NOW() - INTERVAL '24 hours'
  AND ai_exit_reasoning IS NOT NULL
  AND ai_exit_reasoning != '';

-- 3. Check post-exit tracking is working
SELECT COUNT(*) as tracked_outcomes
FROM exit_chart_patterns
WHERE exit_timestamp >= NOW() - INTERVAL '48 hours'
  AND roi_1h_after_exit IS NOT NULL;
```

**Expected Results:**
- `positions_last_24h` > 0 (bot is active)
- `exits_with_reasoning` = `positions_last_24h` (all exits have reasoning)
- `tracked_outcomes` > 0 (passive learning is tracking)

---

## 📝 Reporting Issues

If you find issues, report with:
1. **Log excerpt** showing the problem
2. **Database query results** showing missing/incorrect data
3. **Token address** and timestamp of problematic exit
4. **Expected vs actual behavior**

---

## ✅ Sign-Off Checklist

After deployment, verify:
- [ ] ExhaustionDetector logs appear when RSI >70
- [ ] DynamicExitThreshold shows varying thresholds (0.05-0.40)
- [ ] HoldTimeDecay shows "ABSOLUTE CAP" for ROI ≥50%
- [ ] All exit_signals have `ai_exit_reasoning` populated
- [ ] Exit chart patterns table is being populated
- [ ] Post-exit tracking is running (roi_1h_after_exit filled)
- [ ] No Python errors in logs
- [ ] Database queries return expected data

---

## 🎓 Learning from Production Data

After 1-2 days of production data:

```sql
-- Analyze exit quality by ROI range
SELECT 
    CASE 
        WHEN roi_at_exit < 10 THEN 'Under 10%'
        WHEN roi_at_exit < 50 THEN '10-50%'
        WHEN roi_at_exit < 90 THEN '50-90%'
        ELSE 'Over 90%'
    END as roi_range,
    COUNT(*) as exits,
    AVG(missed_upside_pct) as avg_missed_upside,
    AVG(exit_quality_score) as avg_quality,
    COUNT(CASE WHEN learning_outcome = 'sold_too_early' THEN 1 END) as too_early_count,
    COUNT(CASE WHEN learning_outcome = 'sold_perfectly' THEN 1 END) as perfect_count
FROM exit_chart_patterns
WHERE exit_timestamp >= NOW() - INTERVAL '48 hours'
  AND exit_quality_score IS NOT NULL
GROUP BY roi_range
ORDER BY roi_range;
```

This will show if high-ROI exits (enhancement #2 target) are improving!

---

**Last Updated**: November 20, 2025  
**Next Review**: After first 24 hours of production deployment
