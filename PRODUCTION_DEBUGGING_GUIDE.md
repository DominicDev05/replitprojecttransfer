# Production Debugging Guide - Monitoring Startup Issue

## CRITICAL FINDING
The architect identified that **monitoring startup code is NOT executing at all** in production.

Line 873 should ALWAYS log `🔍 [MONITORING STARTUP] Attempting to start monitoring` after every Telegram signal is sent, but you see ZERO of these logs.

## Root Cause Analysis

**Possible Causes (in order of likelihood):**

### 1. Telegram Signals Are NOT Being Sent At All
**Symptom:** No `📤 Telegram signal sent` logs (line 859)

**Search production logs for:**
```
📤 Telegram signal sent
TELEGRAM SEND PATH PREPARING
signal_type=LEARNING
```

**If MISSING:** Bot is rejecting tokens before reaching Telegram send
- Check for rejection logs: `SIGNAL BLOCKED`, `DUPLICATE TOKEN BLOCKED`, `Super AI analysis failed`

---

### 2. Exception Between Lines 869-873
**Symptom:** See `📤 Telegram signal sent` but NOT `🔍 [MONITORING STARTUP]`

**Search production logs for:**
```
berlin_scheduler.log_signal_sent
📊 Hourly metrics updated
[MONITORING STARTUP]
```

**If you see "Hourly metrics updated" but NOT "[MONITORING STARTUP]":**
- There's a silent exception on line 868-869
- Check for: `berlin_scheduler`, `log_signal_sent` errors

---

### 3. Code Not Deployed (Version Mismatch)
**Symptom:** Production file differs from development file

**On your VM, run:**
```bash
grep -n "MONITORING STARTUP" start_bot.py
```

**Expected output:**
```
873:                                    logger.info(f"🔍 [MONITORING STARTUP] Attempting to start monitoring for {token_name} (signal_type={signal_type})")
876:                                        logger.error(f"❌ [MONITORING STARTUP] Token monitoring system NOT AVAILABLE
888:                                            logger.info(f"📊 [MONITORING STARTUP] Entry data: price=
```

**If MISSING:** Code isn't deployed yet - need to restart bot

---

## Step-by-Step Diagnostic Process

### Step 1: Check if ANY signals are being sent
```bash
# Search production logs for the last 48 hours
grep "Telegram signal sent" production.log
grep "LEARNING" production.log | grep "signal_type"
```

**Result A:** Found signals → Go to Step 2  
**Result B:** No signals → Go to Step 5

---

### Step 2: Check if monitoring startup code is reached
```bash
grep "MONITORING STARTUP" production.log
grep "Hourly metrics updated" production.log
```

**Result A:** Found "MONITORING STARTUP" → Monitoring IS starting (good!)  
**Result B:** Found "Hourly metrics" but NO "MONITORING STARTUP" → Exception on line 868-869  
**Result C:** Found neither → Telegram sends are failing silently

---

### Step 3: Verify code is deployed
```bash
# On your VM
cat start_bot.py | grep -A 5 "Telegram signal sent"
```

**Expected to see immediately after "Telegram signal sent":**
```python
# 🎯 START TOKEN MONITORING FOR EXIT SIGNALS
# 🔥 CRITICAL: Check if token_monitor_manager is initialized
logger.info(f"🔍 [MONITORING STARTUP] Attempting to start monitoring...")
```

**If you see OLD code (no MONITORING STARTUP):** Bot needs restart to load new code

---

### Step 4: Check for silent exceptions
```bash
# Search for errors around signal sending time
grep -B 5 -A 5 "Telegram signal sent" production.log | grep -i "error\|exception\|traceback"
```

---

### Step 5: Find why tokens are rejected
```bash
grep "SIGNAL BLOCKED" production.log
grep "DUPLICATE TOKEN BLOCKED" production.log
grep "Super AI" production.log | grep -i "reject\|error"
grep "discovery pipeline" production.log
```

---

## Database Queries to Run

### Query 1: Check if signals are recorded
```sql
SELECT 
    token_symbol,
    signal_type,
    monitoring_active,
    signal_timestamp,
    monitoring_session_id
FROM signal_history 
WHERE signal_timestamp > NOW() - INTERVAL '48 hours'
ORDER BY signal_timestamp DESC
LIMIT 20;
```

**Expected:** Recent LEARNING signals with `monitoring_active = True`  
**If monitoring_active = False:** Monitoring is failing to start

---

### Query 2: Check discovered tokens
```sql
SELECT 
    token_name,
    token_symbol,
    was_signaled,
    signal_type,
    monitoring_started,
    first_discovered_at
FROM discovered_tokens
WHERE first_discovered_at > NOW() - INTERVAL '48 hours'
ORDER BY first_discovered_at DESC
LIMIT 20;
```

**Expected:** Recent tokens with `was_signaled = True` and `monitoring_started = True`  
**If monitoring_started = False:** Monitoring startup is failing

---

## Quick Diagnostic Commands

### One-liner to check everything:
```bash
echo "=== SIGNALS SENT ===" && \
grep "Telegram signal sent" production.log | tail -5 && \
echo -e "\n=== MONITORING STARTUP ===" && \
grep "MONITORING STARTUP" production.log | tail -10 && \
echo -e "\n=== MONITORING SYSTEM INIT ===" && \
grep "Token monitoring system initialized" production.log | tail -3
```

---

## What Each Result Means

### Result Pattern 1: HEALTHY SYSTEM
```
=== SIGNALS SENT ===
📤 Telegram signal sent for TokenName

=== MONITORING STARTUP ===
🔍 [MONITORING STARTUP] Attempting to start monitoring for TokenName (signal_type=LEARNING)
📊 [MONITORING STARTUP] Entry data: price=$0.00001, MC=$50000
📚 [MONITORING STARTUP] Using CONSERVATIVE TP targets for LEARNING: [1.3, 1.5, 2.0]
⚡ [MONITORING STARTUP] Calling token_monitor_manager.start_monitoring_token()
✅ [MONITORING STARTUP] SUCCESS! AI monitoring ACTIVE

=== MONITORING SYSTEM INIT ===
✅ Token monitoring system initialized successfully
```

**Action:** System is working! Nothing to fix.

---

### Result Pattern 2: NO SIGNALS BEING SENT
```
=== SIGNALS SENT ===
(empty)

=== MONITORING STARTUP ===
(empty)

=== MONITORING SYSTEM INIT ===
✅ Token monitoring system initialized successfully
```

**Diagnosis:** Tokens are being rejected before Telegram send  
**Action:** Check rejection logs to see why (security filters, duplicate detection, AI rejection)

---

### Result Pattern 3: SIGNALS SENT BUT NO MONITORING STARTUP
```
=== SIGNALS SENT ===
📤 Telegram signal sent for TokenName

=== MONITORING STARTUP ===
(empty)

=== MONITORING SYSTEM INIT ===
✅ Token monitoring system initialized successfully
```

**Diagnosis:** Code between line 859 and 873 is crashing silently OR code not deployed  
**Action:** 
1. Check if line 873 exists in production file: `grep -n "MONITORING STARTUP" start_bot.py`
2. If missing, restart bot to load new code
3. If present, check for exception on line 868-869 (berlin_scheduler)

---

### Result Pattern 4: MONITORING STARTUP FAILING
```
=== SIGNALS SENT ===
📤 Telegram signal sent for TokenName

=== MONITORING STARTUP ===
🔍 [MONITORING STARTUP] Attempting to start monitoring for TokenName
❌ [MONITORING STARTUP] FAILED to start monitoring

=== MONITORING SYSTEM INIT ===
✅ Token monitoring system initialized successfully
```

**Diagnosis:** `token_monitor_manager.start_monitoring_token()` is returning False  
**Action:** Check token_monitoring_manager logs for why (database errors, duplicate session, etc.)

---

## Action Items Based on Your Findings

### If you find: "No [MONITORING STARTUP] logs at all"
**Report back:**
1. Result of: `grep "Telegram signal sent" production.log | tail -5`
2. Result of: `grep -n "MONITORING STARTUP" start_bot.py`
3. When was the last bot restart?

### If you find: "Monitoring startup is failing"
**Report back:**
1. Full error logs around the failure
2. Result of: `grep "monitoring_started" production.log`
3. Database query results from above

### If you find: "No signals being sent at all"
**Report back:**
1. Result of: `grep "SIGNAL BLOCKED" production.log | tail -10`
2. Result of: `grep "DUPLICATE" production.log | tail -10`
3. Result of: `grep "Super AI" production.log | grep -i reject | tail -5`

---

## Expected Behavior (Fixed System)

When the next LEARNING signal is sent, you should see this exact sequence:

```
1. >>> TELEGRAM SEND PATH PREPARING: token=ABC123...
2. 📤 Telegram signal sent for TokenName
3. 📊 Hourly metrics updated: LEARNING signal counted
4. 🔍 [MONITORING STARTUP] Attempting to start monitoring for TokenName (signal_type=LEARNING)
5. 📊 [MONITORING STARTUP] Entry data: price=$X, MC=$Y, symbol=SYM
6. 📚 [MONITORING STARTUP] Using CONSERVATIVE TP targets for LEARNING: [1.3, 1.5, 2.0]
7. ⚡ [MONITORING STARTUP] Calling token_monitor_manager.start_monitoring_token()
8. ✅ [MONITORING STARTUP] SUCCESS! AI monitoring ACTIVE for TokenName
9. 🤖 [MONITORING STARTUP] Exit AI will track: ATH, dump detection, intelligent TPs
```

**If you see steps 1-3 but NOT 4-9:** Code bug or not deployed  
**If you DON'T see step 2:** Signals aren't being sent (rejection/filtering issue)
