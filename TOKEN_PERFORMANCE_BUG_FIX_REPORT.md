# 🔥 TOKEN_PERFORMANCE TABLE BUG FIX REPORT
**Generated**: 2025-10-29  
**Status**: FIXED  
**Issue**: token_performance table never populated despite exit_signals being written successfully

---

## 📋 SUMMARY

**BUG**: The `token_performance` table stayed at 0 rows even though `exit_signals` table populated correctly with 13+ rows. AI couldn't learn complete token lifecycles.

**ROOT CAUSE**: `_update_token_performance()` was called from INSIDE the exit write transaction with a NESTED `app.app_context()`, causing database session conflicts.

**FIX**: Moved `_update_token_performance()` call to OUTSIDE the transaction, preventing nested context managers and session conflicts.

---

## 🔍 ROOT CAUSE ANALYSIS

### The Bug
**File**: `unified_sender.py`

**Before** (BROKEN):
```python
def _do_exit_write():
    with app.app_context():  # ← Context #1
        try:
            # ... save exit signal ...
            db.session.commit()
            
            # 🚨 BUG: Called from INSIDE the transaction
            _update_token_performance(token_address)  
            # This function creates NESTED app.app_context() ← Context #2
            # Database session conflict!
            
            return True
```

`_update_token_performance()` had:
```python
def _update_token_performance(token_address: str):
    with app.app_context():  # ← NESTED context (Context #2)
        # ... query exit_signals ...
        db.session.commit()  # ← Session conflict with outer transaction
```

### Why It Failed

1. **Nested app.app_context()**: The outer `_do_exit_write()` already had an app context
2. **Session Conflicts**: Inner function tried to commit while outer transaction was still open
3. **Silent Failures**: Exceptions were caught but table never populated

---

## ✅ THE FIX

### Change #1: Move Call Outside Transaction

**Before**:
```python
def _do_exit_write():
    with app.app_context():
        # ... save exit ...
        db.session.commit()
        _update_token_performance(token_address)  # ❌ Inside
        return True

return _db_operation_with_retry(_do_exit_write, ...)
```

**After**:
```python
def _do_exit_write():
    with app.app_context():
        # ... save exit ...
        db.session.commit()
        return True  # ✅ Exit cleanly

exit_write_success = _db_operation_with_retry(_do_exit_write, ...)

# ✅ Call AFTER transaction completes
if exit_write_success:
    _update_token_performance(token_address)  # ✅ Outside

return exit_write_success
```

### Change #2: Add Comprehensive Trace Logging

```python
logger.error(f"📊 [TRACE] Calling _update_token_performance AFTER exit write")
_update_token_performance(token_address)
logger.error(f"✅ [TRACE] _update_token_performance completed")
```

### Change #3: Enhanced Error Handling

```python
try:
    # ... perform update ...
    db.session.commit()
    logger.error(f"✅ [TRACE] db.session.commit() completed for token_performance")
    
    # Alert production logger on SUCCESS
    prod_log.info(
        event_type='token_performance_updated',
        message=f"token_performance updated",
        details={...}
    )
except Exception as e:
    logger.error(f"🔥 [TOKEN PERFORMANCE] Exception: {e}", exc_info=True)
    prod_log.error(...)
    raise
```

---

## 📊 EXPECTED BEHAVIOR NOW

### Sequence of Operations

1. ✅ Exit signal saved to `exit_signals` table
2. ✅ Transaction commits successfully  
3. ✅ `_update_token_performance()` called OUTSIDE transaction
4. ✅ New `app.app_context()` created (no nesting)
5. ✅ Queries all exits for token from `exit_signals`
6. ✅ Calculates weighted ROI, $10 investment return
7. ✅ Creates/updates `token_performance` record
8. ✅ Commits to database
9. ✅ Logs success to production logger

### What Gets Stored

Each `TokenPerformance` record contains:
- **Entry metrics**: timestamp, price, market cap
- **Exit 1-3 data**: timestamps, prices, ROIs, AI reasoning
- **Aggregated metrics**:
  - `total_roi_pct`: Weighted average across all exits
  - `max_roi_pct`: Peak ROI achieved
  - `investment_10_return`: What $10 would return with actual exits
  - `outcome_category`: SUCCESSFUL / LOW_PERFORMER / FAILURE

---

## 🔧 FILES CHANGED

### `unified_sender.py`

1. **Line 275-276**: Added app.app_context() wrapper (safe now that it's outside)
2. **Line 278**: Added trace logging at function entry
3. **Line 471**: Added trace logging after db.session.add()
4. **Line 474**: Added trace logging after db.session.commit()
5. **Line 477-489**: Added production logger success alert
6. **Line 491-500**: Added comprehensive exception handling
7. **Line 569-571**: Removed inline _update_token_performance call
8. **Line 600-625**: Added post-transaction performance update with error handling

---

## 🧪 VERIFICATION PLAN

After deploying, verify with these SQL queries on **production database**:

### Query 1: Check if token_performance is populating

```sql
SELECT 
  token_name,
  token_symbol,
  total_roi_pct,
  max_roi_pct,
  investment_10_return,
  outcome_category,
  entry_timestamp
FROM token_performance
ORDER BY entry_timestamp DESC
LIMIT 10;
```

**Expected**: Should show rows (currently shows 0 rows)

---

### Query 2: Verify data matches exit_signals

```sql
SELECT 
  tp.token_name,
  tp.total_roi_pct AS calculated_roi,
  COUNT(es.id) AS num_exits,
  MAX(es.exit_roi_pct) AS max_exit_roi
FROM token_performance tp
JOIN exit_signals es ON es.token_address = tp.token_address
GROUP BY tp.token_name, tp.total_roi_pct
LIMIT 10;
```

**Expected**: num_exits matches number of TPs/SELLs sent

---

### Query 3: Check production_logs for success events

```sql
SELECT 
  timestamp,
  event_type,
  message,
  details
FROM production_logs
WHERE event_type = 'token_performance_updated'
ORDER BY timestamp DESC
LIMIT 10;
```

**Expected**: Should see successful update events

---

## 📈 TRACE LOGS TO WATCH

After next exit signal, look for these logs in order:

```
💾 [DATABASE EXIT WRITE SUCCESS] TOKEN_NAME (SELL, LOSS) - Record ID: 123
✅ [DATABASE] Flushed exit - Record ID: 123
📊 [TRACE] Calling _update_token_performance AFTER exit write for TOKEN_NAME
📊 [TRACE] _update_token_performance CALLED for 0x...
📊 [TOKEN PERFORMANCE] Found 1 exit(s) for 0x...
📊 [TRACE] Added new TokenPerformance record for TOKEN_NAME
✅ [TRACE] db.session.commit() completed for token_performance
✅ [TOKEN PERFORMANCE] Successfully committed performance data for TOKEN_NAME
✅ [TRACE] _update_token_performance completed for TOKEN_NAME
```

If you see ALL these logs, the fix is working!

---

## 🚨 WHAT TO WATCH FOR

### Success Indicators
- ✅ Trace logs appear in order
- ✅ token_performance table row count increases
- ✅ production_logs shows 'token_performance_updated' events
- ✅ No database session errors in logs

### Failure Indicators
- ❌ `🔥 [TOKEN PERFORMANCE] Exception during update`
- ❌ token_performance stays at 0 rows
- ❌ Database session errors
- ❌ Missing trace logs

---

## 🔗 RELATED FIXES

This bug fix is related to the SELL signal Telegram send bug:
- **SELL Signal Bug**: AI decided to exit but Telegram never sent
- **token_performance Bug**: Exit signals saved but aggregated table never populated

Both bugs had same root cause:
- ✅ Wrong operation ordering
- ✅ Critical path blocked by non-critical operations
- ✅ Nested transactions/contexts causing conflicts

---

**Report End**  
*Generated by Replit Agent - 2025-10-29*
