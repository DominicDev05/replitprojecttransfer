# COBIE TOKEN - CRITICAL ISSUES LIST FOR EXPERT ANALYSIS

## EXECUTIVE SUMMARY

**Token:** Cobie (COBIE)  
**Address:** `AGJTeQiU81S6N5yAx3hbCWF69GB4TfhN3564sS8Ppump`  
**Entry:** $218K-$318K Market Cap (conflicting data)  
**Status:** CRITICAL MULTI-SYSTEM FAILURE

**Database Status:**
- ❌ SignalHistory table: 0 records
- ❌ ExitSignal table: 0 records
- ✅ TelegramAuditLog: 5 hourly reports mentioning Cobie
- ❌ JSON tracking file: Empty `signals_sent` array

---

## ISSUES LIST (FROM USER REPORT)

### Issue #1: Duplicate SELL Signals in Same Minute
**User Report:** Received LEARNING signal, then IMMEDIATELY got SELL signal at -29.9% ROI **sent TWICE in the same minute**

**What This Means:**
- Signal duplicate prevention (`check_signal_already_sent()`) completely failed
- Either multiple monitoring threads OR database write failed before second check

**Questions:**
1. Why didn't `check_signal_already_sent()` block the duplicate?
2. Was the first SELL actually written to database before second attempt?
3. Are there multiple monitoring sessions running?

---

### Issue #2: Multiple SELL Signals at Different Times
**User Report:** 
1. SELL @ -29.9% (sent twice)
2. SELL @ -26.6% (30 minutes later)
3. Two MORE SELL signals (timing unknown)

**What This Means:**
- **CRITICAL LOGIC VIOLATION:** Once SELL is sent, monitoring MUST stop permanently
- `check_monitoring_should_stop()` is completely broken or bypassed
- Monitoring loop never actually stopped after first SELL

**Questions:**
1. Why didn't `check_monitoring_should_stop()` prevent subsequent SELLs?
2. Did the database actually record the first SELL signal?
3. Are we checking the right session_id?
4. Did the bot restart and lose context?

---

### Issue #3: Take Profit Signals AFTER SELL Signals
**User Report:** After multiple SELL signals, received:
- TP_1 @ +18.9% ROI
- TP_2 @ +22.3% ROI
- TP_3 @ +17.4% ROI

**What This Means:**
- **IMPOSSIBLE SCENARIO:** Cannot send TP signals after position is sold
- Either:
  - Multiple monitoring sessions with different entry points
  - Monitoring restarted from scratch (lost SELL history)
  - Database SELL records not visible to TP signal checks

**Questions:**
1. Did bot crash and restart monitoring from fresh state?
2. Are session IDs preventing cross-session signal detection?
3. Is there a bug in session-aware filtering?

---

### Issue #4: Impossible ROI Swing
**User Report:** SELL @ -29.9%, then TP_1 @ +18.9% shortly after

**What This Means:**
- Token cannot move +48% in minutes
- Either:
  - Different entry prices (multiple monitoring sessions)
  - Wrong price data source
  - User mixing up different tokens

**Questions:**
1. Are there multiple monitoring sessions with different entry prices?
2. Did price API source change mid-monitoring?
3. Is ROI calculated from price vs market cap inconsistently?

---

## ROOT CAUSE ANALYSIS

### Primary Hypothesis: Multiple Monitoring Sessions

**Evidence:**
1. Different ROI values for same signal type (suggests different entry prices)
2. Signals sent after SELL (suggests fresh monitoring session)
3. Empty database (suggests signals from different system run)

**How This Could Happen:**
```
1. Bot starts monitoring Cobie at Entry A ($218K)
2. Sends SELL signal
3. Bot crashes or restarts
4. Sees Cobie in tracking file with status="ACTIVE"
5. Starts NEW monitoring session at Entry B ($318K)
6. New session doesn't see old SELL (different session_id)
7. Sends duplicate signals
```

**Code Locations:**
- `token_monitoring_manager.py` - Session ID generation
- `check_monitoring_should_stop()` - Session-aware filtering
- Monitoring startup logic - Should check for prior exits

---

### Secondary Hypothesis: Database Write Failures

**Evidence:**
1. User received Telegram notifications
2. Zero database records
3. Empty `signals_sent` array in JSON

**How This Could Happen:**
```
1. Signal sending logic executes
2. Telegram send succeeds ✅
3. record_signal_sent() fails silently ❌
4. Tracking state update fails ❌
5. Next check doesn't see previous signal
6. Sends duplicate
```

**Code Locations:**
- `record_signal_sent()` - Database write function
- Exception handling around DB operations
- Transaction commit verification

---

### Tertiary Hypothesis: User Data From Different System

**Evidence:**
1. Entry MC mismatch ($218K vs $318K)
2. Impossible ROI swings
3. Zero database/JSON confirmation

**Possibility:**
- User ran multiple bot instances
- User tested with older version
- User confused two different tokens

---

## CRITICAL CODE SECTIONS TO INVESTIGATE

### 1. Session Management (HIGHEST PRIORITY)

**File:** `token_monitoring_manager.py`

**Key Lines:**
```python
# Line 16-17: Session ID initialization
self.state.monitoring_session_id = str(uuid.uuid4())

# Lines 252-290: Monitoring loop with session checks
should_stop, stop_reason = check_monitoring_should_stop(
    self.state.address,
    session_id=self.state.monitoring_session_id,
    session_start_time=session_start_dt
)

# Lines 781-830: start_monitoring method
```

**Questions to Answer:**
1. When is a new session_id created?
2. Does restart generate new session or reuse old one?
3. What happens when bot restarts with ACTIVE tokens?

---

### 2. Signal Duplicate Prevention

**File:** `token_monitoring_manager.py`

**Function:** `check_signal_already_sent()` (lines 27-49)

**Current Implementation:**
```python
def check_signal_already_sent(address: str, signal_type: str) -> bool:
    try:
        from models import app, db, SignalHistory
        
        with app.app_context():
            # Query for this exact signal type
            existing = SignalHistory.query.filter_by(
                token_address=address,
                signal_type=signal_type
            ).first()
            
            if existing:
                return True  # Block duplicate
            return False  # Allow signal
    except Exception as e:
        return False  # Fail-open
```

**Problems:**
1. ❌ No session awareness - checks ALL sessions
2. ❌ Silent exception handling - fails open on errors
3. ❌ No verification that database write succeeded
4. ❌ Race condition possible between check and write

---

### 3. Monitoring Stop Logic

**File:** `token_monitoring_manager.py`

**Function:** `check_monitoring_should_stop()` (lines 51-125)

**Current Implementation:**
```python
def check_monitoring_should_stop(
    token_address: str, 
    session_id: str = None, 
    session_start_time: datetime = None
) -> tuple:
    # Returns (should_stop, reason)
    
    # Query database for SELL or 3 TPs
    # FILTERS by session_id and session_start_time
```

**Problems:**
1. ⚠️ Session filtering may be TOO STRICT
2. ⚠️ If session_id doesn't match, won't see prior SELL
3. ⚠️ If database write failed, won't find any signals
4. ⚠️ Doesn't check JSON tracking file as fallback

---

### 4. Database Write Function

**File:** `token_monitoring_manager.py`

**Function:** `record_signal_sent()` (need to find this)

**What It Should Do:**
1. Write to SignalHistory table
2. **VERIFY** write succeeded
3. Raise exception if failed
4. **NOT** fail silently

**What It Probably Does:**
1. Write to database
2. Catch exception
3. Log error
4. Return (silent failure)

---

## RECOMMENDED FIXES

### Fix #1: Session Deduplication Check
```python
def start_monitoring(self, state: TrackingState):
    # BEFORE starting monitoring, check if already exited
    has_exited, reason = check_if_token_exited_ever(state.address)
    if has_exited:
        logger.warning(f"Token {state.name} already exited: {reason}")
        state.status = MonitoringStatus.STOPPED
        state.should_stop_monitoring = True
        return
    
    # Check if already actively monitoring
    if state.address in self.active_monitors:
        logger.warning(f"Already monitoring {state.name}, skipping duplicate")
        return
```

### Fix #2: Bulletproof Database Write Verification
```python
def record_signal_sent(...):
    try:
        # Write to database
        new_signal = SignalHistory(...)
        db.session.add(new_signal)
        db.session.commit()
        
        # VERIFY write succeeded
        verify = SignalHistory.query.filter_by(
            token_address=address,
            signal_type=signal_type,
            monitoring_session_id=session_id
        ).first()
        
        if not verify:
            raise Exception("Database write FAILED - record not found after commit")
        
        logger.info(f"✅ VERIFIED: {signal_type} written to database")
        return True
        
    except Exception as e:
        logger.error(f"❌ CRITICAL DB FAILURE: {e}")
        # Send alert to admin
        raise  # DO NOT fail silently
```

### Fix #3: Immediate Monitoring Stop After SELL
```python
async def _send_sell_signal(self, state, reason):
    # Send signal to Telegram
    await signal_bus.send_full_exit(...)
    
    # Record to database
    record_signal_sent(...)
    
    # IMMEDIATELY stop ALL monitoring
    state.should_stop_monitoring = True
    state.status = MonitoringStatus.STOPPED
    state.stop_reason = "SELL_SIGNAL_SENT"
    
    # Remove from active monitors
    if state.address in self.manager.active_monitors:
        del self.manager.active_monitors[state.address]
    
    # Cancel monitoring task
    if hasattr(self, 'monitor_task'):
        self.monitor_task.cancel()
    
    # Save state
    self.manager.state_manager.save_state(state)
    
    logger.info(f"🛑 MONITORING TERMINATED: {state.name}")
```

### Fix #4: Cross-Session Signal Detection
```python
def check_monitoring_should_stop(token_address, session_id=None, session_start_time=None):
    """
    Check if monitoring should stop.
    IMPORTANT: Check BOTH current session AND all prior sessions
    """
    
    # Check current session (fast path)
    if session_id:
        current_session_stop = check_session_signals(token_address, session_id)
        if current_session_stop:
            return True, "CURRENT_SESSION_EXIT"
    
    # Check ALL historical sessions (safety net)
    any_prior_sell = SignalHistory.query.filter_by(
        token_address=token_address,
        signal_type='SELL'
    ).first()
    
    if any_prior_sell:
        return True, "PRIOR_SESSION_SELL"
    
    # Check for 3 TPs across all sessions
    total_tps = SignalHistory.query.filter(
        SignalHistory.token_address == token_address,
        SignalHistory.signal_type.in_(['TP_1', 'TP_2', 'TP_3', 'TP_4'])
    ).count()
    
    if total_tps >= 3:
        return True, "PRIOR_SESSION_3TPS"
    
    return False, None
```

---

## DATA FOR EXPERT TO ANALYZE

### 1. Token Tracking File
**Location:** `data/token_tracking/AGJTeQiU81S6N5yAx3hbCWF69GB4TfhN3564sS8Ppump.json`

**Key Facts:**
- Entry MC: $318,533 (conflicts with user's $218K)
- Entry Price: $0.0003152
- Signals Sent: `[]` (EMPTY!)
- Status: `ACTIVE` (still monitoring when stopped)
- Session ID: `ec968fe7-122c-4b5a-abf1-0bfa45a67d47`
- Worst Drawdown: -13.92%
- Max ROI: +13.61%

### 2. Database Records
**SignalHistory:** 0 records  
**ExitSignal:** 0 records  
**TelegramAuditLog:** 5 hourly reports showing Cobie being monitored

### 3. Log Evidence
```
2025-10-21 17:04:36 - Cobie discovered at $218,012 MC
2025-10-21 17:04:37 - "signal already sent recently" (skipped)
```

**Interpretation:** 
- Bot found Cobie at $218K
- Skipped because "signal already sent"
- But database shows ZERO signals
- This suggests signal was sent BEFORE our database/tracking started

### 4. User's Timeline
1. LEARNING signal ✅
2. SELL @ -29.9% (sent twice)
3. SELL @ -26.6% (30 min later)
4. 2 more SELL signals
5. TP_1 @ +18.9%
6. TP_2 @ +22.3%
7. TP_3 @ +17.4%

**Total: 1 LEARNING + 4 SELL + 3 TP = 8 signals**

---

## QUESTIONS FOR USER (TO ASK)

1. **When exactly did you receive these signals?** (Date/time stamps from Telegram)

2. **Do you have screenshots?** (Would show exact ROI and timestamps)

3. **Entry price question:** You said $218K MC but JSON shows $318K - which is correct? Are these different entries?

4. **Bot restarts:** Has the bot crashed or restarted recently?

5. **Multiple instances:** Are you running more than one bot?

6. **Current price:** You said Cobie is now at $750K MC - can you confirm?

---

## CRITICAL NEXT STEPS

### For Expert to Investigate:

1. **Review session management code** - How are session_ids created/managed?

2. **Trace signal sending flow** - From AI decision → Telegram → Database → JSON

3. **Test crash recovery** - What happens when bot restarts mid-monitoring?

4. **Audit exception handling** - Where are we silently catching failures?

5. **Verify database writes** - Are commits actually succeeding?

6. **Check for race conditions** - Multiple threads accessing same token?

### Immediate Actions:

1. ✅ Add database write verification
2. ✅ Fix check_monitoring_should_stop() to check ALL sessions
3. ✅ Add session deduplication on monitoring start
4. ✅ Immediate stop after SELL (no waiting for next loop)
5. ✅ Add alerting for database write failures
6. ✅ Add cross-session signal detection

---

## SEVERITY ASSESSMENT

**CRITICAL - PRODUCTION BLOCKING**

**Impact:**
- Users receiving duplicate signals (confusion, lost money)
- Positions not properly closed (continued monitoring after exit)
- Zero database audit trail (can't verify what happened)
- AI learning system has no data (database empty)

**User Impact:**
- Lost money following duplicate SELL signals
- Confusion about position status
- Missed opportunity (token went to $750K, bot sold at -30%)

**System Impact:**
- Complete breakdown of signal delivery guarantees
- No data persistence (defeats purpose of database)
- Monitoring lifecycle broken
- Safety checks ineffective

---

## FILES TO EXAMINE

1. `token_monitoring_manager.py` - Core monitoring logic
2. `unified_sender.py` - Telegram signal sending
3. `models.py` - Database schema
4. `token_tracking_state.py` - State management
5. Application logs from Oct 17-21, 2025
6. Database migration history

---

**Report Generated:** October 21, 2025  
**Prepared For:** Expert Analysis  
**Priority:** CRITICAL  
**Recommended Action:** Full code audit + immediate fixes
