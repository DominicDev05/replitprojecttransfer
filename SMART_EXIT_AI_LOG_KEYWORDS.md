# 🔍 Smart Exit AI Log Monitoring Guide

## Keywords to Search After Token Exits

### 1. Exit Decision Logging
Search for these to see AI exit decisions in real-time:

```
SMART EXIT AI
ExitScoreComposer
exit_score_result
HOLD boost applied
is_at_support_in_uptrend
```

### 2. Database Save Confirmation
Verify data is being saved to database:

```
💾 SMART EXIT AI
save_exit_pattern_to_database
Saved exit pattern with Smart Exit AI
exit_chart_patterns
```

### 3. Exit Score Components
See the detailed scoring breakdown:

```
exit_score_trend
exit_score_structure  
exit_score_momentum
exit_score_volatility
exit_score_ml_risk
exit_score_final
```

### 4. HOLD Boost Detection (PEENK Fix)
Track when chart-aware protection activates:

```
Chart-Aware HOLD Boost
Support in uptrend detected
hold_boost_amount
STRONG_HOLD
RIDE_VOLATILITY
```

### 5. Action Recommendations
See what AI recommends:

```
action_recommendation
STRONG_HOLD
RIDE_VOLATILITY  
CAUTION
SELL_ALL
action_confidence
```

---

## Example Log Search Workflow

### After a Token Exits (TP or SELL):

**Step 1: Find the exit decision**
```bash
grep -i "AI Partial Exit\|AI Full Exit" /tmp/logs/*.log
```

**Step 2: Check if Smart Exit AI data was calculated**
```bash
grep -i "SMART EXIT AI\|exit_score_result" /tmp/logs/*.log
```

**Step 3: Verify database save**
```bash
grep -i "Saved exit pattern with Smart Exit AI" /tmp/logs/*.log
```

**Step 4: See exit score breakdown**
```bash
grep -i "exit_score_trend\|exit_score_structure" /tmp/logs/*.log
```

**Step 5: Check for HOLD boost activation**
```bash
grep -i "Chart-Aware HOLD Boost\|Support in uptrend detected" /tmp/logs/*.log
```

---

## Database Verification Queries

### Quick Check: Recent exits with AI data
```sql
SELECT 
    token_symbol,
    roi_at_exit,
    exit_score_final,
    is_at_support_in_uptrend,
    hold_boost_applied,
    action_recommendation,
    created_at
FROM exit_chart_patterns 
WHERE created_at > NOW() - INTERVAL '24 hours'
ORDER BY created_at DESC;
```

### Learning Analysis: Did HOLD boost work?
```sql
SELECT 
    token_symbol,
    roi_at_exit as exit_roi,
    roi_1h_after_exit,
    roi_4h_after_exit,
    was_premature_exit,
    missed_upside_pct,
    hold_boost_applied,
    action_recommendation
FROM exit_chart_patterns 
WHERE is_at_support_in_uptrend = TRUE
  AND created_at > NOW() - INTERVAL '7 days'
ORDER BY created_at DESC;
```

### Exit Score Analysis: What drives decisions?
```sql
SELECT 
    token_symbol,
    ROUND(exit_score_trend::numeric, 3) as trend,
    ROUND(exit_score_structure::numeric, 3) as structure,
    ROUND(exit_score_momentum::numeric, 3) as momentum,
    ROUND(exit_score_volatility::numeric, 3) as volatility,
    ROUND(exit_score_ml_risk::numeric, 3) as ml_risk,
    ROUND(exit_score_final::numeric, 3) as final_score,
    action_recommendation
FROM exit_chart_patterns 
WHERE created_at > NOW() - INTERVAL '7 days'
ORDER BY created_at DESC;
```

### Premature Exit Detection (PEENK-style cases)
```sql
SELECT 
    token_symbol,
    roi_at_exit,
    roi_1h_after_exit,
    missed_upside_pct,
    is_at_support_in_uptrend,
    hold_boost_applied,
    action_recommendation
FROM exit_chart_patterns 
WHERE was_premature_exit = TRUE
ORDER BY missed_upside_pct DESC
LIMIT 10;
```

---

## Expected Log Output Examples

### ✅ Good: Smart Exit AI Working
```
🧠 SMART EXIT AI: Calculating exit score for SYMBOL
📊 Exit Score Components: trend=0.65, structure=0.72, momentum=0.45, volatility=0.50, ml_risk=0.30
📈 Final Exit Score: 0.58
🎯 Action Recommendation: RIDE_VOLATILITY (confidence: 0.75)
💾 SMART EXIT AI: Saved exit pattern with 29 learning columns
```

### ✅ Good: HOLD Boost Activated
```
🛡️ Chart-Aware HOLD Boost: Support in uptrend detected
✨ is_at_support_in_uptrend = TRUE
➕ HOLD boost applied: +0.70
🎯 Action Recommendation: STRONG_HOLD
```

### ❌ Bad: Missing Smart Exit AI Data
```
AI Partial Exit: SYMBOL - Exiting 50%
# Missing: No "SMART EXIT AI" logs
# Missing: No "exit_score_result" in logs
# Missing: No "Saved exit pattern" confirmation
```

If you see the "Bad" pattern, the data flow is broken.

---

## Troubleshooting

### If Smart Exit AI data is NOT appearing in database:

1. **Check logs for errors:**
   ```bash
   grep -i "error.*exit_score\|error.*smart exit" /tmp/logs/*.log
   ```

2. **Verify code is deployed:**
   - Check you clicked "Republish" after migration
   - Restart the bot if needed

3. **Test database connection:**
   ```bash
   psql "${DATABASE_URL}" -c "SELECT COUNT(*) FROM exit_chart_patterns WHERE exit_score_trend IS NOT NULL;"
   ```

4. **Review recent exits:**
   ```bash
   bash verify_smart_exit_ai.sh
   ```

---

## Success Metrics

After 24 hours of running, you should see:

✅ **Database populated:** `exit_score_trend`, `exit_score_structure`, etc. have values (not NULL)
✅ **HOLD boosts tracked:** Some exits have `hold_boost_applied = TRUE`
✅ **Post-exit tracking:** `roi_1h_after_exit`, `roi_4h_after_exit` populated
✅ **Learning patterns:** `was_premature_exit` identifies mistakes
✅ **Continuous improvement:** Future exits show better timing based on learned patterns

The bot is learning! 🧠📈
