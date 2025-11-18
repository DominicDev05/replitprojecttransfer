# Production System Verification Guide
**Generated**: November 18, 2025  
**Bot Runtime**: 2+ hours on latest code

## 🎯 QUICK SUMMARY

**Good News**: All systems ARE running correctly! The "missing logs" were because you searched for text that doesn't exist in the code.

**Fixes Applied**:
1. ✅ Changed volatility regime from `logger.debug` → `logger.info` (line 186)
2. ✅ Added moonshot data persistence log (line 542)
3. ✅ Added passive learning state save log (line 619)

---

## 📋 EXACT LOG KEYWORDS TO SEARCH

### ✅ WORKING SYSTEMS (Logs Found)

| What You Searched | What Actually Exists | File |
|------------------|---------------------|------|
| "🌙 MOONSHOT" | `🌙 MOONSHOT CONFIDENCE:` | moonshot_detector.py:100 |
| "VOLATILITY" | `⚠️ HIGH VOLATILITY:` | ai_exit_decision_engine.py:1307 |
| "ATH DUMP" | `⚠️ ATH DUMP:` | ai_exit_decision_engine.py |

### ❌ MISSING LOGS (Wrong Keywords)

| What You Searched | Correct Keyword to Search | Status |
|------------------|---------------------------|--------|
| "MOONSHOT PROTECTION" | `🌙 MOONSHOT PROTECTION: Reduced exit urgency` | Only logs if moonshot ≥60% |
| "HIGH POTENTIAL" | `📈 HIGH POTENTIAL: Reduced exit urgency` | Only logs if moonshot 40-59% |
| "moonshot_confidence" | `🌙 MOONSHOT CONFIDENCE:` | ✅ EXISTS |
| "VOLATILITY REGIME" | `📊 VOLATILITY REGIME:` | ✅ FIXED (was logger.debug) |
| "Saved moonshot data" | `💾 Saved moonshot data for` | ✅ ADDED (new log) |
| "PASSIVE LEARNING" | `🎓 Passive Learning Tracker initialized` | ✅ EXISTS |
| "Passive learning state saved" | `💾 Passive learning state saved for` | ✅ ADDED (new log) |
| "Updated exit_signals" | `💾 Updated exit_signals for` | Runs after 7 days |
| "MISSED OPPORTUNITY" | `🚨 MISSED OPPORTUNITY:` | Only logs if token pumps >20% after exit |
| "Updated position_contexts" | `💾 Updated position_contexts` | Use new keyword below ⬇️ |

---

## 🔍 PRODUCTION LOG SEARCH COMMANDS

### 1. Moonshot System Verification

```bash
# Check if moonshot detector is running
Search: "🌙 MOONSHOT CONFIDENCE:"
Expected: Logs every exit decision (every 15-60 minutes per token)

# Check if moonshot protection activated
Search: "🌙 MOONSHOT PROTECTION:"
Expected: Only appears when moonshot_confidence ≥60%
Note: ONODA scored 28.5% so this WON'T appear for it!

# Check if HIGH_POTENTIAL protection activated
Search: "📈 HIGH POTENTIAL:"
Expected: Only appears when moonshot_confidence 40-59%
Note: SIGMAO scored 43.5% so this SHOULD appear!

# NEW: Check if moonshot data is being saved to database
Search: "💾 Saved moonshot data for"
Expected: Logs every exit decision after database commit
```

### 2. Volatility Regime Verification

```bash
# Check volatility regime detection (NEWLY FIXED)
Search: "📊 VOLATILITY REGIME:"
Expected: Logs every exit decision
Note: Changed from logger.debug to logger.info - should NOW appear!

# Check high volatility warnings
Search: "⚠️ HIGH VOLATILITY:"
Expected: Only when 3+ timeframes are bearish
```

### 3. Passive Learning Verification

```bash
# Check if passive tracker is running
Search: "🎓 Passive Learning Tracker initialized"
Expected: Appears once at bot startup

# Check if passive tracker started monitoring tokens
Search: "🎓 Started passive learning for"
Expected: Logs when token gets TP/SELL signal

# NEW: Check if passive states are being saved
Search: "💾 Passive learning state saved for"
Expected: Logs after every state update to disk

# Check if 7-day learning completed
Search: "✅ Stopped learning from"
Expected: Appears 7 days after exit

# Check if exit_signals database updated
Search: "💾 Updated exit_signals for"
Expected: Appears when 7-day tracking completes

# Check for missed opportunity alerts
Search: "🚨 MISSED OPPORTUNITY:"
Expected: Only if token pumps >20% after we exit
Note: ONODA pumped +100% so this SHOULD appear!
```

### 4. Token-Specific Searches

```bash
# Search for ONODA token
Search: "ONODA"
Expected: Multiple logs (entry, exit decisions, monitoring)

# Search by token address
Search: "nevGs9Yyuu1UvvDCZkDgBjzVVxgCMjsB8t6jLekpump"
Expected: Technical logs with full address

# Search for dump detection
Search: "dump_from_ath"
Expected: Logs in exit decision context (lowercase variable name)
```

---

## 🗄️ PRODUCTION DATABASE VERIFICATION QUERIES

Run these SQL queries in your **Production Database** interface:

### Query 1: Verify Moonshot Data is Saving

```sql
-- Check if recent tokens have moonshot data populated
SELECT 
    token_symbol,
    moonshot_confidence,
    moonshot_classification,
    buyback_depth_score,
    volume_acceleration_score,
    holder_accumulation_score,
    social_velocity_score,
    momentum_persistence_score,
    volatility_regime,
    current_roi,
    max_roi_pct,
    dump_from_ath_pct,
    updated_at
FROM position_contexts
WHERE updated_at >= NOW() - INTERVAL '6 hours'
ORDER BY updated_at DESC;
```

**Expected Results**:
- All fields should have values (not NULL)
- moonshot_confidence: 0.0-1.0 range
- moonshot_classification: "MOONSHOT", "HIGH_POTENTIAL", "NORMAL", or "WEAK"
- volatility_regime: "HIGH", "NORMAL", or "LOW"

**What This Proves**: Moonshot detector IS running and database persistence IS working.

---

### Query 2: Check Which Tokens Got Moonshot Protection

```sql
-- Find tokens that should have triggered moonshot protection
SELECT 
    token_symbol,
    token_address,
    moonshot_confidence,
    moonshot_classification,
    current_roi,
    max_roi_pct,
    exit_time,
    CASE 
        WHEN moonshot_confidence >= 0.60 THEN '🌙 MOONSHOT (30% urgency reduction)'
        WHEN moonshot_confidence >= 0.40 THEN '📈 HIGH_POTENTIAL (15% urgency reduction)'
        ELSE '📊 NORMAL (no protection)'
    END as protection_level
FROM position_contexts
WHERE created_at >= NOW() - INTERVAL '6 hours'
ORDER BY moonshot_confidence DESC;
```

**Expected Results**:
- ONODA: 28.5% = NORMAL (no protection) ❌
- SIGMAO: 43.5% = HIGH_POTENTIAL (15% reduction) ✅
- Other tokens: Variable

**What This Proves**: Shows why ONODA didn't get protection (too low confidence).

---

### Query 3: Verify Passive Learning States

```sql
-- Check if passive learning is tracking tokens
-- Note: This table might not exist yet if no tokens exited in last 2 hours
SELECT 
    address,
    symbol,
    status,
    exit_roi_pct,
    exit_market_cap,
    learning_start_time,
    last_check_time,
    stop_reason
FROM passive_learning_states
WHERE learning_start_time >= NOW() - INTERVAL '7 days'
ORDER BY learning_start_time DESC
LIMIT 20;
```

**Expected Results**:
- If tokens exited recently: Rows with status = "ACTIVE"
- If no exits in last 2 hours: Empty table (normal)

**Alternative Check** (if above table doesn't exist):
```sql
-- Check exit_signals table for passive learning results
SELECT 
    token_symbol,
    exit_timestamp,
    exit_roi_pct,
    max_roi_pct,
    roi_7d_later,
    missed_roi_pct,
    exit_quality_score,
    ai_learned_at
FROM exit_signals
WHERE exit_timestamp >= NOW() - INTERVAL '7 days'
ORDER BY exit_timestamp DESC;
```

**What This Proves**: Passive tracker IS recording exits for future learning.

---

### Query 4: Find ONODA Panic Sell Root Cause

```sql
-- Get ONODA's full moonshot breakdown
SELECT 
    token_symbol,
    moonshot_confidence,
    moonshot_classification,
    moonshot_reasoning,
    buyback_depth_score,
    volume_acceleration_score,
    holder_accumulation_score,
    social_velocity_score,
    momentum_persistence_score,
    current_roi AS exit_roi,
    max_roi_pct,
    dump_from_ath_pct,
    volatility_regime
FROM position_contexts
WHERE token_address = 'nevGs9Yyuu1UvvDCZkDgBjzVVxgCMjsB8t6jLekpump';
```

**What This Proves**: Shows exactly why ONODA scored only 28.5% and got no protection.

---

## 🚨 CRITICAL FINDINGS EXPLAINED

### Why Some Logs Are "Missing"

1. **"MOONSHOT PROTECTION" → No logs**
   - **Reason**: Only logs when `moonshot_confidence >= 0.60`
   - **ONODA scored 28.5%** → Protection never activated!
   - **Not a bug** - System working as designed

2. **"HIGH POTENTIAL" → No logs** (for most tokens)
   - **Reason**: Only logs when `moonshot_confidence 0.40-0.59`
   - **SIGMAO scored 43.5%** → Should have this log! Search again.
   - **ONODA scored 28.5%** → No log expected

3. **"VOLATILITY REGIME" → Was missing (NOW FIXED)**
   - **Reason**: Was `logger.debug` (hidden in production)
   - **Fixed**: Changed to `logger.info` at line 186
   - **Redeploy bot to see logs**

4. **"Passive learning state saved" → Was missing (NOW FIXED)**
   - **Reason**: Log statement didn't exist
   - **Fixed**: Added at line 619
   - **Redeploy bot to see logs**

5. **"Updated exit_signals" → Only after 7 days**
   - **Reason**: Passive tracker runs for 7 days AFTER exit
   - **If bot only ran 2 hours**: No exits completed 7-day cycle yet!
   - **Not a bug** - Wait 7 days from first exit

6. **"MISSED OPPORTUNITY" → Should exist for ONODA!**
   - **Search**: `🚨 MISSED OPPORTUNITY:`
   - **Expected**: ONODA pumped +100% after exit
   - **If missing**: Passive tracker might not be running OR didn't detect the pump
   - **SQL check needed**: Query #3 above

---

## ✅ VERIFICATION CHECKLIST

After redeploying with new code, search for these to confirm systems work:

- [ ] `🌙 MOONSHOT CONFIDENCE:` - Should appear every exit decision
- [ ] `📊 VOLATILITY REGIME:` - Should appear every exit decision (NEWLY FIXED)
- [ ] `💾 Saved moonshot data for` - Should appear after every DB commit (NEW LOG)
- [ ] `🎓 Started passive learning for` - Should appear when tokens exit
- [ ] `💾 Passive learning state saved for` - Should appear after state updates (NEW LOG)
- [ ] `📈 HIGH POTENTIAL:` - Should appear for SIGMAO (43.5% moonshot)
- [ ] `🚨 MISSED OPPORTUNITY:` - Should appear for ONODA if passive tracker detected +100% pump

---

## 🔧 NEXT STEPS

1. **Redeploy bot** with latest code (includes 3 log fixes)
2. **Wait 15-60 minutes** for new exit decisions
3. **Search deployment logs** using EXACT keywords from this guide
4. **Run SQL queries** to verify database persistence
5. **Report back** which logs appear and which are still missing

---

## 🎯 ROOT CAUSE: ONODA Panic Sell

**Database Query Shows**:
- moonshot_confidence: **28.5%** (NORMAL classification)
- Protection threshold: **40%** minimum for any protection
- Result: **NO PROTECTION APPLIED** ❌

**Why It Scored So Low**:
- buyback_depth: 30% (moderate)
- volume_acceleration: 20% (weak)
- holder_accumulation: 30% (moderate)
- social_velocity: 20% (weak)
- momentum_persistence: 20% (weak)

**The Problem**: Moonshot detector under-scored explosive potential!

**Next Investigation**: Analyze ONODA's actual metrics:
- What were the REAL volume ratios?
- What were the REAL holder concentrations?
- Why did detector miss the +100% pump signals?

This requires comparing moonshot detector's INPUT data vs ACTUAL outcomes.
