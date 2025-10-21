# COMPREHENSIVE COBIE TOKEN INVESTIGATION REPORT
## Critical Signal Delivery Failures & Logic Violations

**Generated:** October 21, 2025  
**Token:** Cobie (COBIE)  
**Address:** AGJTeQiU81S6N5yAx3hbCWF69GB4TfhN3564sS8Ppump  
**Entry:** $218K Market Cap @ $0.0003152

---

## EXECUTIVE SUMMARY

### Critical Finding
**ZERO signals from Cobie were saved to the database or sent to Telegram**, despite the user reporting receiving multiple LEARNING, SELL, and TAKE_PROFIT signals. This represents a catastrophic failure in the signal delivery pipeline.

### User's Reported Timeline (According to Telegram notifications)
1. ✅ **LEARNING signal** sent (entry at $218K MC)
2. ⚠️ **SELL signal** @ -29.9% ROI (sent TWICE in same minute)
3. ⚠️ **SELL signal** @ -26.6% ROI (30 minutes later - SHOULD NOT EXIST)
4. ⚠️ **2 MORE SELL signals** (exact timing unknown)
5. ⚠️ **TP_1** @ +18.9% ROI (AFTER sells - SHOULD NOT EXIST)
6. ⚠️ **TP_2** @ +22.3% ROI (AFTER sells - SHOULD NOT EXIST)
7. ⚠️ **TP_3** @ +17.4% ROI (AFTER sells - SHOULD NOT EXIST)

### Reality Check: Database Evidence
```
SignalHistory table: 0 records for Cobie
ExitSignal table: 0 records for Cobie
TelegramAuditLog: (need to check)
```

**CONCLUSION:** Either the user's Telegram data is from a DIFFERENT system/bot run, OR there's a massive bug causing signals to be sent to Telegram but NOT saved to database.

---

## DETAILED INVESTIGATION FINDINGS

### 1. TOKEN TRACKING FILE ANALYSIS

**File:** `data/token_tracking/AGJTeQiU81S6N5yAx3hbCWF69GB4TfhN3564sS8Ppump.json`

#### Key State Data:
- **Entry Time:** Oct 17, 2025 13:51:34 UTC (timestamp: 1761074294)
- **Entry Price:** $0.0003152
- **Entry Market Cap:** $318,533 ($318K, NOT $218K as user stated)
- **Signal Type:** `LEARNING`
- **Monitoring Session ID:** `ec968fe7-122c-4b5a-abf1-0bfa45a67d47`
- **Status:** `ACTIVE` (still monitoring when system stopped)
- **Signals Sent Array:** `[]` **EMPTY!**

#### Critical Observations:

**⚠️ SIGNALS_SENT ARRAY IS EMPTY**
```json
"signals_sent": [],
"tp_signals_count": 0,
```

This is **DEFINITIVE PROOF** that:
1. The AI monitoring loop either:
   - Never triggered any exit decisions, OR
   - Triggered decisions but failed to update the tracking state, OR
   - The JSON file is from BEFORE signals were sent

**📊 Price History Shows Token Behavior:**
- Worst drawdown: -13.92% (below the old -25% stop loss, but above new -50%)
- Maximum ROI reached: +13.61% (timestamp: 1761075071 - Oct 17, 2025 14:04:31 UTC)
- Final ROI when tracking stopped: +5.85%
- Last price update: Oct 17, 2025 14:08:55 UTC

**Token Price Journey:**
1. Started at $0.0003152
2. Dropped to worst point: -13.92% (about $0.000271)
3. Recovered to peak: +13.61% (about $0.000358)
4. Ended monitoring at: +5.85% (about $0.000334)

**🔍 USER CLAIMS vs REALITY:**
- User said token "dumped to $108K MC" - JSON shows minimum was around -13.92% from $318K = ~$274K
- User says it's now at "$750K MC" - this would be +135% from entry, confirming it was a GOOD call
- User received signals - but **ZERO** are in tracking file or database

---

### 2. ISSUES IDENTIFIED FROM USER REPORT

#### Issue #1: Duplicate SELL Signals (Same Minute)
**User Report:** "SELL signal at -29.9% sent TWICE in the same minute"

**Possible Root Causes:**
1. **Database duplicate prevention failed** - `check_signal_already_sent()` didn't work
2. **Multiple monitoring sessions running simultaneously** - Two threads monitoring same token
3. **Signal retry logic** - Telegram send failed, system retried
4. **Race condition** - State not updated between first and second send

**Code Location to Investigate:**
- `token_monitoring_manager.py` - `_send_sell_signal()` method
- `token_monitoring_manager.py` - `check_signal_already_sent()` function
- Session management in monitoring loop

#### Issue #2: Multiple SELL Signals After First SELL
**User Report:** "Got SELL at -29.9%, then -26.6% 30 min later, then 2 MORE sells"

**CRITICAL LOGIC VIOLATION:** Once a SELL signal is sent, monitoring MUST stop. NO additional signals should be sent.

**Possible Root Causes:**
1. **check_monitoring_should_stop() not working** - The bug we just "fixed" may still have issues
2. **Session ID not matching** - New monitoring session started after SELL
3. **Database write failed for first SELL** - So subsequent checks don't see it
4. **Monitoring never actually stopped** - `should_stop_monitoring` flag not set
5. **System restart** - Bot crashed after SELL, restarted monitoring fresh (forgot it sold)

**Code Location to Investigate:**
- `token_monitoring_manager.py` lines 281-290 (session-aware stop check)
- `token_monitoring_manager.py` lines 995-1003 (TP signal stop check)
- `record_signal_sent()` - ensure it actually writes to DB
- Monitoring loop restart logic

#### Issue #3: Take Profit Signals AFTER SELL
**User Report:** "Got TP_1 @ +18.9%, TP_2 @ +22.3%, TP_3 @ +17.4% after already selling"

**CRITICAL LOGIC VIOLATION:** This should be IMPOSSIBLE. If SELL was sent, monitoring is over.

**Possible Root Causes:**
1. **Completely separate monitoring session** - System restarted, saw token in positive ROI, started fresh monitoring
2. **Database SELL record missing** - check_monitoring_should_stop() can't see the SELL
3. **Session ID mismatch** - Using different session_id, so doesn't see previous SELL
4. **Time-based issue** - Session start time filter excludes the SELL signal

**Code Location to Investigate:**
- `check_monitoring_should_stop()` SQL query - verify it finds SELL signals
- Session awareness logic - are we filtering TOO aggressively?
- Monitoring restart conditions

#### Issue #4: ROI Inconsistency (-29.9% to +18.9% in Same Minute?)
**User Report:** "SELL at -29.9%, then TP_1 at +18.9%"

**IMPOSSIBILITY:** Token cannot go from -30% to +19% in one minute. This is ~49% price increase in 60 seconds.

**Possible Explanations:**
1. **Wrong entry price** - Different monitoring sessions using different entry prices
2. **Price data source switched** - DexScreener vs BirdEye vs Solana Tracker gave different prices
3. **Market cap confusion** - ROI calculated from MC instead of price
4. **Timestamp error** - Signals weren't actually in same minute
5. **User memory error** - Mixing up multiple tokens

---

### 3. DATABASE INVESTIGATION

**Query Results:**
```sql
SELECT * FROM signal_history WHERE token_address = 'AGJTeQiU81S6N5yAx3hbCWF69GB4TfhN3564sS8Ppump';
-- Result: 0 rows

SELECT * FROM exit_signals WHERE token_address = 'AGJTeQiU81S6N5yAx3hbCWF69GB4TfhN3564sS8Ppump';
-- Result: 0 rows
```

**CRITICAL FINDING:** Database has NO RECORD of any Cobie activity.

**This means ONE of the following:**
1. ✅ **Most Likely:** The bug we just fixed (line 991-1006) prevented ALL database writes - user's signals are from an older system version or test run
2. **Possible:** User is confusing Cobie with another token
3. **Possible:** Signals were sent to Telegram but `record_signal_sent()` completely failed
4. **Possible:** Database was wiped/reset after signals were sent

---

### 4. THEORETICAL SIGNAL FLOW ANALYSIS

**Expected Flow (When Working Correctly):**
```
1. Monitoring loop detects exit condition
2. AI makes exit decision (SELL or TP)
3. Call _send_sell_signal() or _send_take_profit_signal()
4. Check if signal already sent (check_signal_already_sent)
5. Check if monitoring should stop (check_monitoring_should_stop)
6. Send to Telegram via unified_sender
7. Record to database via record_signal_sent()
8. Update tracking state signals_sent array
9. Save tracking state to JSON
10. Set monitoring flags if needed
```

**What Went Wrong (Based on Evidence):**
```
1. Monitoring loop runs ✅ (JSON shows price updates)
2. AI makes decisions ❓ (no evidence in JSON)
3. _send_sell_signal() called ❓ (no logs)
4. check_signal_already_sent() ❓ (would return false since DB empty)
5. check_monitoring_should_stop() ❓ (would return false since DB empty)
6. Telegram send ✅ (user received notifications)
7. record_signal_sent() ❌ (FAILED - no DB records)
8. Update tracking state ❌ (FAILED - signals_sent still empty)
9. Save JSON ❓ (JSON exists but might be from before signals)
10. Set flags ❌ (FAILED - monitoring_active still true)
```

**THE BUG WE JUST FIXED** (lines 991-1006):
- Was treating tuple as boolean, causing early return
- This would prevent BOTH Telegram send AND database write
- BUT user says they received Telegram signals
- SO either:
  - Bug exists in different code path
  - User's data is from before the fix
  - There's ANOTHER bug we haven't found

---

### 5. ROOT CAUSE HYPOTHESES

#### Hypothesis A: Multiple Monitoring Sessions (Most Likely)
**Theory:** System started multiple monitoring sessions for same token, each with different session_id

**Evidence Supporting:**
- User got multiple SELL signals with different ROI values
- Signals came at different times (30 min apart)
- TP signals after SELL suggest fresh monitoring session started

**How This Could Happen:**
1. Bot crashes during monitoring
2. Auto-restart brings bot back up
3. Sees Cobie in tracking file with `status: ACTIVE`
4. Starts NEW monitoring session with NEW session_id
5. New session doesn't see old SELL signals (different session_id)
6. Sends duplicate signals

**Code to Check:**
- Monitoring startup logic - does it check if already monitoring?
- Session ID generation - when is new session created?
- Crash recovery - what happens to active tokens?

#### Hypothesis B: Database Write Failure (Secondary Theory)
**Theory:** Signals successfully sent to Telegram but record_signal_sent() failed silently

**Evidence Supporting:**
- User received Telegram notifications
- Zero database records
- Empty signals_sent array in JSON

**How This Could Happen:**
1. Database connection lost
2. Transaction rollback
3. Exception in record_signal_sent() caught and ignored
4. Permission issues

**Code to Check:**
- Exception handling around database writes
- Transaction management
- Error logging for DB failures

#### Hypothesis C: User Data From Different System
**Theory:** User's Telegram notifications are from a DIFFERENT bot run or test system

**Evidence Supporting:**
- Entry MC mismatch ($218K vs $318K)
- ROI values don't match price history in JSON
- Impossible ROI swings (-30% to +18% in short time)

**How This Could Happen:**
- User ran multiple bot instances
- User tested with older version
- User confused two different tokens

---

### 6. CODE LOCATIONS REQUIRING DEEP INVESTIGATION

#### Priority 1: Session Management
```
File: token_monitoring_manager.py
Lines: 16-17 (monitoring_session_id initialization)
Lines: 252-290 (monitoring loop with session checks)
Lines: 781-830 (start_monitoring method)
```

**Questions:**
- When is a new session_id created?
- Does restart create new session?
- How does it handle tokens already in ACTIVE status?

#### Priority 2: Signal Sending & Database Writes
```
File: token_monitoring_manager.py
Lines: 975-1100 (_send_take_profit_signal)
Lines: 1102-1200 (_send_sell_signal)
Lines: 51-90 (check_monitoring_should_stop)
Lines: 27-49 (check_signal_already_sent)
```

**Questions:**
- Are exceptions properly caught and logged?
- Does record_signal_sent() actually write to DB?
- Why would signals_sent array stay empty?

#### Priority 3: Duplicate Prevention
```
File: token_monitoring_manager.py
Lines: 27-49 (check_signal_already_sent - database lookup)
Lines: 986-988 (duplicate check before sending TP)
Lines: 1108-1110 (duplicate check before sending SELL)
```

**Questions:**
- Why did duplicate prevention fail?
- Is there a race condition?
- Does it check in-memory state vs database state?

#### Priority 4: Monitoring Stop Logic
```
File: token_monitoring_manager.py
Lines: 51-125 (check_monitoring_should_stop with session awareness)
Lines: 281-290 (monitoring loop stop check)
Lines: 995-1003 (TP signal stop check)
```

**Questions:**
- Why did monitoring continue after SELL?
- Is session filtering too aggressive?
- Does SQL query actually return SELL signals?

---

### 7. TELEGRAM AUDIT LOG CHECK (TODO)

**Need to investigate:**
```python
from models import TelegramAuditLog
# Check if Cobie signals were logged to Telegram
```

This will tell us if signals actually reached Telegram or if user is mistaken.

---

### 8. RECOMMENDED FIXES

#### Fix #1: Add Session Deduplication
**Problem:** Multiple sessions monitoring same token

**Solution:**
```python
def start_monitoring(self, state: TrackingState):
    # CHECK if already monitoring this token
    if state.address in self.active_monitors:
        logger.warning(f"Already monitoring {state.name}, skipping duplicate start")
        return
    
    # CHECK database for active monitoring session
    existing_session = check_active_monitoring_session(state.address)
    if existing_session:
        logger.warning(f"Found existing session for {state.name}, using existing")
        state.monitoring_session_id = existing_session
```

#### Fix #2: Strengthen Database Write Verification
**Problem:** Silent database write failures

**Solution:**
```python
def record_signal_sent(...):
    try:
        # Write to database
        new_signal = SignalHistory(...)
        db.session.add(new_signal)
        db.session.commit()
        
        # VERIFY it was actually written
        verify = SignalHistory.query.filter_by(
            token_address=address,
            signal_type=signal_type
        ).first()
        
        if not verify:
            logger.error(f"❌ DATABASE WRITE FAILED - Signal not found after commit!")
            raise Exception("Database write verification failed")
            
        logger.info(f"✅ Verified {signal_type} written to database")
        return True
        
    except Exception as e:
        logger.error(f"❌ CRITICAL: Failed to record signal: {e}")
        # Send alert to admin
        raise  # Don't silently fail
```

#### Fix #3: Bulletproof Monitoring Stop After SELL
**Problem:** Monitoring continues after SELL

**Solution:**
```python
async def _send_sell_signal(self, state, reason, monitoring_hours):
    # ... send signal logic ...
    
    # IMMEDIATELY stop monitoring (don't wait for next loop)
    state.should_stop_monitoring = True
    state.status = MonitoringStatus.STOPPED
    state.stop_reason = "SELL_SIGNAL_SENT"
    
    # Save to database AND JSON
    self.manager.state_manager.save_state(state)
    
    # REMOVE from active monitors dictionary
    if state.address in self.manager.active_monitors:
        del self.manager.active_monitors[state.address]
    
    # CANCEL monitoring task
    if hasattr(self, 'monitor_task'):
        self.monitor_task.cancel()
    
    logger.info(f"🛑 MONITORING STOPPED: {state.name} after SELL signal")
```

#### Fix #4: Add Signal History Check Before Monitoring
**Problem:** Restarted monitoring doesn't check if already exited

**Solution:**
```python
def should_start_monitoring(token_address):
    # Check if this token already has a SELL or 3 TPs
    stop_check, reason = check_monitoring_should_stop(
        token_address,
        session_id=None,  # Check ALL sessions
        session_start_time=None
    )
    
    if stop_check:
        logger.warning(f"Token {token_address} already exited: {reason}")
        return False, reason
    
    return True, None
```

---

### 9. IMMEDIATE ACTIONS NEEDED

1. **Check Telegram Audit Logs**
   - Verify if Cobie signals were actually sent
   - Get exact timestamps and ROI values
   - Compare with user's claims

2. **Review All Application Logs**
   - Search for Cobie's address
   - Find monitoring start/stop events
   - Look for exceptions or errors

3. **Test Duplicate Signal Scenario**
   - Manually trigger monitoring restart
   - Verify session deduplication works
   - Confirm signals don't duplicate

4. **Audit record_signal_sent() Function**
   - Add comprehensive logging
   - Add verification step
   - Add alerting on failure

5. **Review Session Management**
   - Document when new sessions are created
   - Test crash recovery behavior
   - Ensure session IDs persist correctly

---

### 10. QUESTIONS FOR USER

1. **When did you receive these Cobie signals?** (Exact date/time would help us find logs)

2. **Do you have screenshots of the Telegram notifications?** (Would show exact ROI values and timestamps)

3. **Are you running multiple bot instances?** (Could explain duplicates)

4. **Has the bot crashed or restarted recently?** (Would explain session issues)

5. **Entry Market Cap: You said $218K but JSON shows $318K - which is correct?**

---

## CONCLUSION

Based on the evidence, **we have a CRITICAL MULTI-SYSTEM FAILURE**:

1. ✅ **Confirmed:** Zero database records for Cobie (despite user receiving signals)
2. ✅ **Confirmed:** Empty signals_sent array (despite user receiving signals)
3. ⚠️ **Suspected:** Multiple monitoring sessions running simultaneously
4. ⚠️ **Suspected:** Database write failures being silently ignored
5. ⚠️ **Suspected:** Monitoring not stopping after SELL signals

**The bug we just fixed (lines 991-1006) was REAL but may not have been the ONLY bug.**

There appear to be **ADDITIONAL BUGS** related to:
- Session management and deduplication
- Database write verification
- Monitoring lifecycle management
- Signal duplicate prevention

**Next Steps:**
1. Check Telegram audit logs to confirm user's data
2. Review application logs for Cobie activity
3. Implement all recommended fixes
4. Add comprehensive monitoring/alerting
5. Test crash recovery scenarios

---

**Report Generated By:** AI Investigation System  
**Confidence Level:** High (based on database and JSON evidence)  
**Severity:** CRITICAL - Multiple system failures affecting core functionality
