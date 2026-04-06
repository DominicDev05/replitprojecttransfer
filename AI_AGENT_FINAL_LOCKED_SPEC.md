# AI Agent — FINAL LOCKED SPECIFICATION

**Date:** April 6, 2026
**From:** System Architect
**To:** Dominic
**Subject:** Last 7 gaps closed — token state machine, WAIT integration, everything locked

---

Dominic, let me address each point with zero ambiguity.

---

# 1. WAIT SYSTEM — FULL INTEGRATION IN MAIN LOOP

### Where WAIT Tokens Are Stored

**Two places, always in sync:**

1. **In-memory dict** (`_wait_queue`) — for fast 30-second trigger checks (simple numeric comparisons, no DB queries)
2. **Database table** (`ai_wait_queue`) — for persistence across restarts

Every state change updates BOTH simultaneously. Memory is the fast path. DB is the durable path.

### Exactly Where in the Main Loop

```python
# start_bot.py main loop — EXACT placement

while True:
    # ════════════════════════════════════════════════
    # PHASE 1: CHECK WAIT QUEUE (runs FIRST, every cycle)
    # ════════════════════════════════════════════════
    
    if USE_AI_AGENT:
        triggered = wait_queue_manager.check_all_triggers(price_feed)
        # triggered = list of tokens where:
        #   - trigger condition met
        #   - last eval was >3 min ago
        #   - eval_count < 3
        
        reeval_count = 0
        for token in triggered:
            if reeval_count >= 3:  # Max 3 re-evals per loop cycle
                break
            
            fresh_data = await ai_data_collector.collect_token_data(
                token.address, token.data, partial=True  # Only refresh candles+volume
            )
            ai_result = await ai_decision_agent.evaluate_token(
                fresh_data, previous_eval=token.latest_eval
            )
            
            if ai_result['decision'] == 'BUY':
                # Same post-AI safety checks as new tokens
                await process_buy(token.address, ai_result, token.data)
                wait_queue_manager.resolve(token.address, 'CONVERTED_BUY')
            elif ai_result['decision'] == 'WAIT':
                wait_queue_manager.update(token.address, ai_result)
            else:  # SKIP
                wait_queue_manager.resolve(token.address, 'CONVERTED_SKIP')
            
            reeval_count += 1
        
        # Also run expiry/invalidation checks (no AI calls, just cleanup)
        wait_queue_manager.cleanup_expired()
    
    # ════════════════════════════════════════════════
    # PHASE 2: DISCOVER + PROCESS NEW TOKENS
    # ════════════════════════════════════════════════
    
    new_tokens = await discovery.discover_tokens()
    
    for token in new_tokens:
        # Basic filters + dedup (includes: is this token in WAIT queue already?)
        if not passes_basic_filters(token):
            continue
        
        # Security gate
        security = await security_gate.verify(token.address)
        if not security.passed:
            continue
        
        if USE_AI_AGENT:
            # AI path
            data_packet = await ai_data_collector.collect_token_data(token.address, token.data)
            ai_result = await ai_decision_agent.evaluate_token(data_packet)
            
            if ai_result['decision'] == 'BUY':
                await process_buy(token.address, ai_result, token.data)
            elif ai_result['decision'] == 'WAIT':
                wait_queue_manager.add_token(token.address, ai_result, token.data)
            # SKIP: logged, done
        else:
            # Old pipeline path (fallback)
            ...
    
    await asyncio.sleep(30)  # Next cycle
```

### Do WAIT Tokens Have Priority Over New Tokens?

**Yes. WAIT re-evaluations run FIRST in every cycle.**

Why: A WAIT token has already been qualified by AI as a good token with bad timing. When its trigger fires, the timing may now be right. This is a higher-probability trade than a brand-new unknown token. Processing it first ensures we don't miss the window.

### How Often Are Triggers Evaluated?

| Check | Frequency | What It Does |
|-------|-----------|-------------|
| Price-based triggers (breakout, pullback) | Every 30s (every loop cycle) | Compare current_price vs trigger.price |
| Volume-based triggers (expansion) | Every 60s (every other cycle) | Compare vol_5min vs avg × multiplier |
| Structure triggers (higher_high, consolidation_break) | Every 60s | Compare candle data vs trigger levels |
| Expiry check | Every 60s | Is now > max_wait_until? |
| Invalidation check | Every 30s | Is price < invalidation_price? |

All checks are numeric comparisons against data from the existing price feed. Zero API calls. Zero AI calls. Cost = zero.

---

# 2. TOKEN STATE MACHINE

Every token that enters the pipeline has an explicit state. No ambiguity about where a token is or what should happen next.

### States

```
┌───────────┐
│ DISCOVERED │  Token found by discovery module
└─────┬─────┘
      │ passes basic filters (MC, liquidity, age, dedup)
      ▼
┌───────────┐
│ FILTERED   │  Passed basic checks, ready for security
└─────┬─────┘
      │ passes security gate
      ▼
┌───────────┐
│ SECURED    │  Security-cleared, ready for AI
└─────┬─────┘
      │ AI evaluates
      ▼
┌──────────────┐
│ AI_EVALUATED  │  AI has made a decision
└──┬───┬───┬───┘
   │   │   │
   │   │   └─── decision = SKIP ──→ ┌──────────┐
   │   │                            │ REJECTED  │  Done. Logged.
   │   │                            └──────────┘
   │   │
   │   └─── decision = WAIT ──→ ┌───────────┐
   │                            │ WAITING    │  In WAIT queue
   │                            └─────┬─────┘
   │                                  │
   │                          trigger fires │
   │                                  ▼
   │                            ┌──────────────┐
   │                            │ RE_EVALUATING │  AI re-assessing
   │                            └──┬───┬───┬───┘
   │                               │   │   │
   │                               │   │   └─ SKIP ──→ REJECTED
   │                               │   └─ WAIT ──→ WAITING (update triggers)
   │                               └─ BUY ──→ ↓
   │
   └─── decision = BUY ──→ ┌───────────────┐
                           │ BUY_CONFIRMED  │  Post-AI safety passed
                           └───────┬───────┘
                                   │ signal sent
                                   ▼
                           ┌───────────────┐
                           │ MONITORING     │  Exit system tracking
                           └───────┬───────┘
                                   │ exit triggered (TP/SL/AI exit)
                                   ▼
                           ┌───────────────┐
                           │ CLOSED         │  Trade complete
                           └───────────────┘
```

### Additional Terminal States from WAITING

```
WAITING → EXPIRED         (30 min passed, no trigger fired)
WAITING → INVALIDATED     (price dropped below invalidation level)
WAITING → EVICTED         (higher-priority token needed the slot)
WAITING → MAX_EVALS_SKIP  (3 evaluations done, never BUY)
```

### State Tracking in Code

```python
# Not a separate table — state is derived from existing data:

def get_token_state(address):
    # Check if in active monitoring
    if token_monitor.is_active(address):
        return 'MONITORING'
    
    # Check if recently closed
    if address in recently_closed:
        return 'CLOSED'
    
    # Check WAIT queue
    wait_entry = wait_queue_manager.get(address)
    if wait_entry:
        if wait_entry.status == 'WAITING':
            return 'WAITING'
        else:
            return wait_entry.status  # EXPIRED, INVALIDATED, etc.
    
    # Check AI decisions
    latest = db.query(ai_decisions).filter(token_address=address).order_by(desc).first()
    if latest:
        if latest.decision == 'BUY':
            return 'BUY_CONFIRMED'
        elif latest.decision == 'SKIP':
            return 'REJECTED'
        elif latest.decision == 'WAIT':
            return 'WAITING'  # Should be in queue but isn't — inconsistency
    
    return 'DISCOVERED'  # In pipeline but not yet evaluated
```

### How State Machine Prevents Duplicates and Bugs

| Bug | How State Machine Prevents It |
|-----|-------------------------------|
| Token evaluated twice | Dedup check: if `get_token_state(address)` != DISCOVERED → skip |
| WAIT token re-discovered | `passes_basic_filters()` checks WAIT queue → already there → skip |
| BUY signal sent twice | `unified_sender` dedup + state check: must be BUY_CONFIRMED, not already MONITORING |
| Expired WAIT token re-entering | State is EXPIRED → dedup blocks it for remainder of session |
| Token bought, then WAIT trigger fires | State is MONITORING → WAIT check skips it |

---

# 3. AI DECISION → SIGNAL FLOW

### Is AI the Final Authority?

**AI is the decision authority. Post-AI safety checks are mechanical guards, not decision-makers.**

```
AI says BUY
     │
     ▼
┌─────────────────────────────────────────┐
│ POST-AI SAFETY CHECKS (mechanical)      │
│                                         │
│ 1. Staleness: price moved >15%? → ABORT │
│ 2. Portfolio: 5 positions full? → BLOCK │
│ 3. Daily cap: 10 signals + conf<85? → BLOCK │
│ 4. Dedup: already signaled 24h? → BLOCK │
│ 5. Cooldown: closed <30min ago? → BLOCK │
│                                         │
│ These are NOT overriding AI judgment.    │
│ They are resource/risk limits.           │
└─────────────┬───────────────────────────┘
              │ all pass
              ▼
        SEND SIGNAL
```

**There is NO rule layer that second-guesses the AI's quality/timing judgment.** The AI says "this is a good token with good timing" → we trust it. The safety checks only enforce system-level constraints (can we afford another position? is the data still fresh?).

### Confidence/Strength Thresholds for BUY

| Check | Threshold | What Happens Below |
|-------|-----------|-------------------|
| AI decision | Must be "BUY" | WAIT or SKIP — no signal |
| Confidence | ≥ 60 | Signal blocked. Log: "CONFIDENCE_BELOW_60" |
| Quality score | ≥ 60 (grade B+) | Validation override to SKIP. Log: "QUALITY_BELOW_B" |
| Timing score | ≥ 60 (grade B+) | Validation override to SKIP. Log: "TIMING_BELOW_B" |

If AI returns `decision: "BUY"` but scores don't match (e.g., timing = 55), this is a prompt compliance failure. We override to SKIP and log it. If this happens on >5% of BUY decisions, the prompt needs adjustment.

### Position Sizing

| Condition | Size |
|-----------|------|
| Both quality AND timing ≥ 80 | FULL |
| Both ≥ 60, at least one < 80 | HALF |
| Marginal setup (scores near 60) | QUARTER |
| Price moved 8-15% during eval | Override to QUARTER |

---

# 4. OLD SYSTEM REMOVAL

### Clean Replacement. Not a Mix.

When `USE_AI_AGENT=true`:

| Old Component | Status | Called? |
|---------------|--------|--------|
| entry_gates.py (Stages 1-4) | **BYPASSED** | No |
| super_ai_engine.py | **BYPASSED** | No |
| adaptive_conviction_system.py | **BYPASSED** | No |
| similarity_scorer.py | **BYPASSED** | No |
| pattern_matching_engine.py | **BYPASSED** | No |
| deferred_entry_decision_engine.py | **BYPASSED** | No |
| watchlist_manager.py | **BYPASSED** | No |
| pre_ai_timing_gate | **BYPASSED** | No |
| micro_exhaustion_detector.py | **BYPASSED** | No |

**None of these are called. None of their logic is reused. None of their scoring contributes to any decision.**

### What IS Reused (As Data Sources Only)

| Component | What We Use | What We Don't Use |
|-----------|-------------|-------------------|
| chart_analyzer.py | `get_ohlcv()` for candle data, S/R calculation | Its scoring, trend classification, decision logic |
| social_verification.py | Raw social metrics (score, tweets, engagement) | Its pass/fail gating |
| holder analysis | Raw holder data (count, concentration, growth) | Its scoring or threshold logic |

These modules are called for their DATA. Their DECISIONS are ignored. The AI makes all entry decisions.

### Is Any Logic Reused?

**No entry decision logic is reused.** The only things carried over are:
- Raw data fetching functions (API calls to get candle/holder/social data)
- S/R level calculation (mathematical, not judgment-based)
- RSI calculation (mathematical formula)

These are data transformations, not decision logic.

### The Toggle

```python
USE_AI_AGENT = os.environ.get('USE_AI_AGENT', 'false').lower() == 'true'
```

- `true` → new AI system, old pipeline completely dormant
- `false` → old pipeline runs as current, AI system dormant
- Switch takes effect on next bot restart (<30 seconds)

---

# 5. REPORTING SYSTEM

### Hourly Report (Every XX:00 Berlin Time)

```
📊 Hourly AI Report (14:00)

Pipeline:
├── Discovered: 42
├── Passed Filters: 28
├── Passed Security: 18
└── AI Evaluated: 18

AI Decisions:
├── BUY: 2 (11%)
│   ├── Avg Quality: B (72)
│   ├── Avg Timing: B (68)
│   └── Avg Confidence: 74
├── WAIT: 4 (22%)
└── SKIP: 12 (67%)
    └── Top reasons: "1h bearish bounce" (4), "distribution" (3), "choppy" (3)

WAIT Queue Status:
├── Active: 6 tokens
├── Triggers fired this hour: 2
├── Re-evaluations: 2
├── Converted to BUY: 1
├── Expired: 1
└── Invalidated: 0

Positions: 3/5 active
Latency: avg 13.8s (data 3.2s + AI 2.1s + overhead 8.5s)
API: 18 calls, $0.18
```

### Daily Report (8:00 AM Berlin)

```
📊 Daily AI Report

Evaluations: 85
├── BUY: 6 (7.1%)
├── WAIT: 12 (14.1%)
└── SKIP: 67 (78.8%)

WAIT Performance:
├── Total entries: 12
├── → BUY: 3 (25%)
├── → Expired: 7 (58%)
├── → Invalidated: 2 (17%)
├── Avg wait time: 14.2 min
├── Avg re-evals: 1.8
└── WAIT→BUY win rate: 67% (2/3)

Trade Outcomes (closed today):
├── Closed: 4
├── Wins: 3 (75%)
├── Losses: 1 (25%)
├── Avg Win: +62%
├── Avg Loss: -18%
└── Net: +38%

Confidence Calibration:
├── 80+: 2 trades, 100% win, avg +78%
├── 70-79: 3 trades, 67% win, avg +32%
└── 60-69: 1 trade, 0% win, avg -18%

Top SKIP Reasons:
├── "Bearish 1h trend / bounce trap": 18 (27%)
├── "Distribution detected": 14 (21%)
├── "Choppy / no structure": 12 (18%)
├── "Low holder growth": 10 (15%)
└── "Overbought / exhausted": 8 (12%)

Cost: $0.85 (85 calls) | Prompt: v1.0
```

### Re-Evaluation History (Admin Command)

```
/ai_reeval_history

Recent Re-Evaluations:
─────────────────────
1. PEPE2 ($PEPE2)
   WAIT → RE_EVAL → BUY
   ├── Initial: Quality B(72), Timing C(48) → WAIT
   ├── Trigger: breakout_above $0.00148 hit at $0.00152
   ├── Re-eval: Quality B(72), Timing B(71) → BUY
   ├── Wait time: 12 min
   └── Outcome: +45% (WIN)

2. CATX ($CATX)
   WAIT → RE_EVAL → WAIT → EXPIRED
   ├── Initial: Quality B(65), Timing C(42) → WAIT
   ├── Trigger: volume_expansion 2x hit
   ├── Re-eval: Quality B(63), Timing C(52) → WAIT (still not ready)
   ├── No second trigger fired
   └── Expired after 30 min

3. MOON5 ($MOON5)
   WAIT → INVALIDATED
   ├── Initial: Quality B(70), Timing C(45) → WAIT
   ├── Invalidation price: $0.00108
   ├── Price dropped to $0.00095
   └── Auto-removed after 8 min
```

---

# 6. SELL SYSTEM

### Existing Sell Logic: COMPLETELY UNCHANGED

**Confirmed: AI only handles entry. The exit system stays exactly as-is.**

| Exit Component | Change | Detail |
|----------------|--------|--------|
| TokenMonitoringManager | **NONE** | Same monitoring loop, same price checks |
| LayeredExitSystem | **NONE** | Same TP1-TP4 levels, same trailing stops |
| AI Exit Decision Engine | **NONE** | Same heuristic exit scoring, same pattern detection |
| Regime Guard Authority | **NONE** | Same emergency global exit |
| Hybrid Stop-Loss | **NONE** | Same 3-mode stops (hard, behavior, structural) |
| TP signal format | **NONE** | Same Telegram format for take-profit signals |
| SELL signal format | **NONE** | Same Telegram format for sell signals |

### The Only Thing That Changes at the Entry→Exit Boundary

When a BUY signal is sent, `position_contexts` stores the entry reasoning. Currently it stores SuperAI scoring. Now it stores AI agent reasoning:

```python
# Before (old system):
position_context = {
    'entry_confidence': super_ai_result.confidence,
    'entry_reasoning': super_ai_result.reasoning,
    'conviction_score': adaptive_conviction.score,
}

# After (AI agent):
position_context = {
    'entry_confidence': ai_result['confidence'],
    'entry_reasoning': ai_result['reasoning'],
    'quality_score': ai_result['token_quality']['score'],
    'quality_grade': ai_result['token_quality']['grade'],
    'timing_score': ai_result['entry_timing']['score'],
    'timing_grade': ai_result['entry_timing']['grade'],
    'position_size': ai_result['position_size'],
    'prompt_version': PROMPT_VERSION,
}
```

Same table, same columns. The exit system reads `entry_confidence` and `entry_reasoning` — it doesn't care where they came from.

**Does AI influence exit decisions?**

**No.** Entry AI and exit AI are fully decoupled. The entry AI (GPT-5-mini) runs once at entry (or up to 3 times for WAIT). After the signal is sent, the entry AI is never consulted again for that position. All exit decisions are handled by the existing exit system.

---

# 7. FAILURE HANDLING

### Every Failure Scenario with Exact Behavior

#### 1. OpenAI API Returns Error (500/502/503)

```
→ Wait 5 seconds
→ Retry once
→ If retry fails:
    - Token is SKIPPED (safe default — never buy on uncertainty)
    - Log: "API_ERROR: {status} on attempt 2"
→ If 3+ errors in 10 minutes:
    - Activate FALLBACK_MODE
    - Route ALL tokens through old pipeline (entry_gates + super_ai)
    - Send Telegram alert to admin: "⚠️ AI Agent fallback — API errors"
    - Auto-retry AI every 5 minutes
    - When API recovers: resume AI mode, send admin alert: "✅ AI Agent restored"
```

#### 2. API Timeout (Response takes >15 seconds)

```
→ Cancel request after 15 seconds
→ Token is SKIPPED
→ Log: "API_TIMEOUT: {elapsed_ms}ms"
→ Same 3-in-10-minutes escalation to FALLBACK_MODE
```

#### 3. Invalid JSON Response

```
→ Log raw response text for debugging
→ Retry with appended instruction: "Your response was not valid JSON. Return ONLY the JSON object."
→ If retry also invalid:
    - Token is SKIPPED
    - Log: "PARSE_FAILURE: {error_type} — raw: {first_200_chars}"
→ If parse failure rate > 10% in 1 hour:
    - Log warning: "HIGH_PARSE_FAILURE_RATE — possible prompt issue"
    - Continue operating (don't fall back — individual failures are safe)
```

#### 4. AI Returns Decision But Scores Don't Match

```
Example: decision="BUY" but timing_score=55

→ Override to SKIP
→ Log: "VALIDATION_OVERRIDE: AI said BUY but timing_score=55 < 60"
→ Track override frequency — if >5% of BUY decisions, prompt needs fixing
```

#### 5. Data Collection Fails (Candle/Holder/Social API Down)

```
Candle data unavailable (DexPaprika + Birdeye both fail):
→ Token is SKIPPED — cannot evaluate without price data
→ Log: "DATA_UNAVAILABLE: candles"

Holder data unavailable (Helius down):
→ Set holder fields to null in packet
→ AI prompt handles this: "If holder data is null, score holder health as neutral"
→ Proceed with evaluation (partial data)

Social data unavailable (TweetScout down):
→ Set social fields to null in packet
→ AI prompt handles this: "If social data is null, treat social as neutral"
→ Proceed with evaluation (partial data)
```

#### 6. Bot Crashes / Restarts

```
On startup:
  1. Rebuild WAIT queue from ai_wait_queue WHERE status='WAITING'
  2. Expire any tokens past max_wait_until
  3. Resume normal operation
  4. Log: "RESTART: rebuilt {n} WAIT tokens, expired {m}"
  
No data is lost. Everything is in PostgreSQL.
```

#### 7. Cost Spike (Runaway Calls)

```
Guards (in order of activation):
  1. Max 3 AI calls per token (hard code limit)
  2. Max 3 re-evaluations per loop cycle
  3. Max 10 AI calls per minute (global rate limit)
  4. Daily cost tracking: warning at $3, alert at $5
  5. Emergency: set USE_AI_AGENT=false via environment variable
```

### Summary: System NEVER Crashes

| Failure | Token | System | Data |
|---------|-------|--------|------|
| API error | Skipped | Continues | Logged |
| Timeout | Skipped | Continues | Logged |
| Bad JSON | Skipped | Continues | Logged |
| Bad scores | Override to SKIP | Continues | Logged |
| No candle data | Skipped | Continues | Logged |
| No holder data | Evaluated with nulls | Continues | Logged |
| No social data | Evaluated with nulls | Continues | Logged |
| Bot restart | N/A | Rebuilds from DB | None lost |
| Cost spike | Rate limited | Continues or fallback | Logged |

**In every case:** The system continues running. The token is safely handled (SKIP = do nothing). The failure is logged for debugging. No crash, no stall, no hang.

---

# EVERYTHING IS NOW DEFINED

| Area | Status |
|------|--------|
| 1. WAIT integration in main loop | Exact code placement, priority order, check frequency |
| 2. Token state machine | 10 explicit states, transitions, duplicate prevention |
| 3. AI → Signal flow | AI is authority, 5 mechanical safety checks, thresholds locked |
| 4. Old system removal | Clean bypass, nothing reused for decisions, instant rollback |
| 5. Reporting | Hourly + daily formats with AI stats, WAIT metrics, calibration |
| 6. Sell system | 100% unchanged, only entry context format updated |
| 7. Failure handling | 7 scenarios, all with exact behavior, system never crashes |

**There are no remaining gaps.**

Provide the OpenAI API key → we build.

Best,
System Architect
