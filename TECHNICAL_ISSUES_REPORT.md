# Critical Technical Issues Report

## Date: October 10, 2025
## System: Solana Memecoin Discovery Bot

---

## ISSUE 1: Token Monitoring Stops Prematurely (0% ROI)

### OBSERVED BEHAVIOR:
```
2025-10-10 16:18:07,286 - token_monitoring_manager - INFO - 🛑 MONITORING STOP: 8YRB13zT... - SELL signal was sent
2025-10-10 16:18:07,342 - token_monitoring_manager - INFO - 🛑 DATABASE STOP: HOUSEWIFE - monitoring ended (SELL or 3 TPs sent)
2025-10-10 16:18:07,342 - exit_strategy_ai - INFO - 📊 Monitoring complete: HOUSEWIFE final ROI 0.0% (max 0.0%)
```

**Problem**: Monitoring stops immediately after starting with StopReason.MAX_TAKE_PROFITS, but ROI is 0.0% (no take-profit should have been hit)

### ROOT CAUSE ANALYSIS:

**File: `token_monitoring_manager.py`**

**Line 249-252**: Main monitoring loop checks database
```python
if check_monitoring_should_stop(self.state.address):
    logger.info(f"🛑 DATABASE STOP: {self.state.symbol} - monitoring ended (SELL or 3 TPs sent)")
    await self.stop_monitoring(StopReason.MAX_TAKE_PROFITS, notify=False)
    break
```

**Line 50-80**: `check_monitoring_should_stop()` function
```python
def check_monitoring_should_stop(token_address: str) -> bool:
    # Check if SELL signal was sent
    sell_signal = SignalHistory.query.filter_by(
        token_address=token_address,
        signal_type='SELL'
    ).first()
    if sell_signal:
        logger.info(f"🛑 MONITORING STOP: {token_address[:8]}... - SELL signal was sent")
        return True
    
    # Check if 3 TP signals were sent
    tp_count = SignalHistory.query.filter(
        SignalHistory.token_address == token_address,
        SignalHistory.signal_type.in_(['TP_1', 'TP_2', 'TP_3'])
    ).count()
    
    if tp_count >= 3:
        logger.info(f"🛑 MONITORING STOP: {token_address[:8]}... - 3 TP signals already sent")
        return True
    
    return False
```

### THE PROBLEM:

**Database Query Mismatch**: The function checks for SELL or 3 TPs in `SignalHistory` table, but:

1. **Phantom SELL Signal**: Log shows "SELL signal was sent" but ROI is 0%. This indicates:
   - Either a SELL record exists in database from a PREVIOUS monitoring session (stale data)
   - Or the SignalHistory table has incorrect/orphaned records

2. **Stop Reason Mismatch**: When database check returns True, it ALWAYS uses `StopReason.MAX_TAKE_PROFITS`, even if it was actually a SELL signal that triggered it (line 251)

3. **No State Cleanup**: When monitoring starts for token "HOUSEWIFE", it doesn't check if there are EXISTING SignalHistory records from previous sessions. It immediately queries and finds old SELL/TP records.

### POTENTIAL CAUSES:

**A. Database Not Cleaned Between Restarts**
- SignalHistory table retains old SELL/TP records
- When bot restarts and starts monitoring the SAME token again, it finds old records
- Monitoring immediately stops thinking signals were already sent

**B. Duplicate Signal Records**
- Multiple SELL or TP records for same token created by different processes
- Count check (`tp_count >= 3`) triggers even if TPs weren't actually hit

**C. Race Condition**
- Token gets added to monitoring
- Immediately checks database before monitoring loop even starts
- Finds stale records and stops

### WHERE THE BUG OCCURS:

**File**: `token_monitoring_manager.py`
- **Line 249**: Database check happens INSIDE monitoring loop (should happen at START)
- **Line 50-80**: `check_monitoring_should_stop()` doesn't verify record timestamps or session IDs
- **No cleanup**: When starting monitoring, doesn't clear old SignalHistory records for that token

**File**: `models.py` (SignalHistory table)
- Likely missing session_id or monitoring_session_id to differentiate restarts
- No automatic cleanup of old records

---

## ISSUE 2: Double Telegram Message Sending

### OBSERVED BEHAVIOR:
```
>>> TELEGRAM SEND PATH TRIGGERED: [start_bot.py] [main] token=8YRB13zT9SFvHSTR... decision=LEARNING
>>> SEND DATA: signal_type=LEARNING, conviction_score=5, final_confidence=58.0

>>> TELEGRAM SEND PATH TRIGGERED: [unified_sender.py] [send_buy_signal] token=8YRB13zT9SFvHSTR... decision=BUY_REQUEST
>>> SIGNAL DATA: signal_type=LEARNING, conviction_score=5

2025-10-10 16:18:07,107 - bulletproof_dedup - INFO - 🚫 GLOBAL DUPLICATE BLOCKED: Housewife Olympics sent 7.2h ago
```

**Problem**: Two separate "TELEGRAM SEND PATH TRIGGERED" messages appear, suggesting duplicate signal processing

### ROOT CAUSE ANALYSIS:

**The Flow:**

1. **Start Bot Main Loop** (`start_bot.py` line 645):
   ```python
   # Line 638: First trigger point
   print(f"\n>>> TELEGRAM SEND PATH TRIGGERED: [start_bot.py] [main] token={token_address[:16]}... decision={signal_type}")
   
   # Line 645: Calls unified sender
   telegram_success = await signal_bus.send_buy_signal(
       token_data=token_data,
       signal_type=signal_type,
       conviction_score=conviction_score,
       ai_reasoning=ai_reasoning
   )
   ```

2. **Unified Sender** (`unified_sender.py` line 386-400):
   ```python
   async def send_buy_signal(self, token_data: Dict, signal_type: str, conviction_score: int, ai_reasoning: Optional[str] = None) -> bool:
       # Line 392: Second trigger point
       print(f"\n>>> TELEGRAM SEND PATH TRIGGERED: [unified_sender.py] [send_buy_signal] token={token_address[:16]}... decision=BUY_REQUEST")
       
       # Line 399: Duplicate check
       if self._is_duplicate(token_data, "buy"):
           return True  # Already handled
   ```

3. **Bulletproof Deduplicator** (`bulletproof_signal_deduplicator.py` line 157):
   ```python
   # Inside _is_duplicate() check
   if address_key in global_signals:
       timestamp = global_signals[address_key].get('timestamp', 0)
       if current_time - timestamp < self.ttl:
           hours_ago = (current_time - timestamp) / 3600
           logger.info(f"🚫 GLOBAL DUPLICATE BLOCKED: {name} sent {hours_ago:.1f}h ago")
           return True
   ```

### THE PROBLEM:

**Not Actually Double Sending** - The duplicate detection WORKS (blocks at line 399), but the issue is:

1. **Two Debug Paths Execute Before Check**: 
   - `start_bot.py` line 638 prints debug info
   - Then calls `signal_bus.send_buy_signal()`
   - `unified_sender.py` line 392 prints debug info AGAIN
   - THEN checks for duplicate at line 399
   - Result: TWO "TELEGRAM SEND PATH TRIGGERED" messages appear before duplicate check

2. **Misleading Logs**: Makes it LOOK like message is being sent twice, but actually:
   - First path: start_bot preparing to send
   - Second path: unified_sender receiving the request
   - Third step: Duplicate check blocks it
   - **Telegram message is NOT actually sent twice** (blocked by bulletproof_dedup)

### WHY THIS IS CONFUSING:

**Debug Logging Happens BEFORE Duplicate Check**:
- Both start_bot.py and unified_sender.py log "TELEGRAM SEND PATH TRIGGERED"
- These logs appear BEFORE the duplicate check runs
- Makes it seem like code is trying to send twice
- But the duplicate blocker catches it before actual Telegram API call

**The Real Issue**: The debug trace logs are in the WRONG place - they should only log AFTER duplicate check passes

### WHERE TO FIX:

**File**: `unified_sender.py`
- **Line 392-395**: Move these debug prints to AFTER line 400 (after duplicate check)
- Currently logs before checking duplicate, should log only if not duplicate

**File**: `start_bot.py`  
- **Line 638-642**: These debug prints are fine (main entry point)
- But could add note that it's "preparing to send" not "sending"

**Correct Flow Should Be**:
1. start_bot.py: "Preparing to send signal..."
2. unified_sender.py: Check duplicate FIRST
3. If not duplicate: "Sending Telegram message..."
4. If duplicate: "Blocked - already sent"

---

## RECOMMENDED FIXES:

### Fix 1: Token Monitoring Premature Stop

**Option A - Add Session ID (Best Solution)**:
```python
# In models.py - Add to SignalHistory table
monitoring_session_id = db.Column(db.String(64))  # UUID for each monitoring session
session_start_time = db.Column(db.DateTime)

# In token_monitoring_manager.py - When starting monitoring
def start_monitoring_token(...):
    session_id = str(uuid.uuid4())
    # Only check signals from THIS session
    
# In check_monitoring_should_stop()
def check_monitoring_should_stop(token_address: str, session_id: str) -> bool:
    # Check ONLY signals from current session
    sell_signal = SignalHistory.query.filter_by(
        token_address=token_address,
        signal_type='SELL',
        monitoring_session_id=session_id  # <-- Add this
    ).first()
```

**Option B - Clear Old Records (Simpler)**:
```python
# When starting monitoring, delete old records for this token
def start_monitoring_token(...):
    # Clean slate - remove old monitoring records
    SignalHistory.query.filter_by(token_address=address).delete()
    db.session.commit()
```

**Option C - Add Timestamp Check**:
```python
# Only check records from last hour
def check_monitoring_should_stop(token_address: str) -> bool:
    one_hour_ago = datetime.utcnow() - timedelta(hours=1)
    sell_signal = SignalHistory.query.filter(
        SignalHistory.token_address == token_address,
        SignalHistory.signal_type == 'SELL',
        SignalHistory.signal_timestamp > one_hour_ago  # <-- Add this
    ).first()
```

### Fix 2: Double Message Logging

**Move Debug Logs After Duplicate Check**:
```python
# In unified_sender.py - Line 392-395
async def send_buy_signal(self, token_data: Dict, signal_type: str, conviction_score: int, ai_reasoning: Optional[str] = None) -> bool:
    token_address = token_data.get('address', '')
    token_name = token_data.get('name', 'Unknown')
    
    # Check for duplicate FIRST
    if self._is_duplicate(token_data, "buy"):
        logger.info(f"⏭️ Duplicate blocked: {token_name} already sent")
        return True
    
    # THEN log that we're sending (MOVE debug prints here)
    print(f"\n>>> TELEGRAM SEND PATH TRIGGERED: [unified_sender.py] [send_buy_signal] token={token_address[:16]}... decision=BUY_REQUEST")
    print(f">>> SIGNAL DATA: signal_type={signal_type}, conviction_score={conviction_score}")
    logger.info(f">>> TELEGRAM SEND PATH: [send_buy_signal] signal_type={signal_type}, token={token_name}")
```

---

## CRITICAL QUESTIONS FOR EXPERT:

1. **SignalHistory Table Schema**: Does it have a `monitoring_session_id` or similar field to differentiate between monitoring sessions?

2. **Database Cleanup**: When bot restarts, should SignalHistory records be cleared? Or should they persist for analytics?

3. **Stop Reason Logic**: Why does `check_monitoring_should_stop()` always use `StopReason.MAX_TAKE_PROFITS` even when it was a SELL signal that triggered the stop?

4. **Duplicate Check Timing**: Should duplicate check happen at the START of send_buy_signal() or should debug logging only happen AFTER passing duplicate check?

5. **Race Condition**: Is there a scenario where monitoring starts → immediately checks database → finds old records → stops before even getting price data?

---

## FILES INVOLVED:

**Issue 1 (Monitor Stops)**:
- `token_monitoring_manager.py` (lines 50-80, 245-252)
- `models.py` (SignalHistory table definition)
- `token_tracking_state.py` (StopReason enum)

**Issue 2 (Double Messages)**:
- `start_bot.py` (lines 638-650)
- `unified_sender.py` (lines 386-450)
- `bulletproof_signal_deduplicator.py` (lines 147-158)

---

## CURRENT WORKAROUNDS:

None - Both issues actively affecting production:
1. Monitoring stops immediately (loses potential profits)
2. Debug logs show confusing double-send attempts (misleading for debugging)
