# AI Agent — Implementation Plan (FINAL)

**Date:** April 6, 2026
**From:** System Architect
**To:** Dominic
**Subject:** Complete implementation plan — end-to-end flow, migration, build order

---

# 1. FULL SYSTEM FLOW — END TO END

Every step, no gaps. From first event to final trade.

```
┌─────────────────────────────────────────────────────────────────────┐
│                        MAIN LOOP (every 30-60s)                     │
│                                                                     │
│  ┌──────────────┐                                                   │
│  │  DISCOVERY    │ Solana Tracker API → new tokens                  │
│  └──────┬───────┘                                                   │
│         ▼                                                           │
│  ┌──────────────┐                                                   │
│  │  DEDUP +     │ Already signaled? In cooldown? Already in WAIT?   │
│  │  BASIC FILTER│ MC < min? Liquidity < min? Age < min?             │
│  └──────┬───────┘                                                   │
│         ▼ (passes)                                                  │
│  ┌──────────────┐                                                   │
│  │  SECURITY    │ GoPlus + Helius + Holder checks                   │
│  │  GATE        │ Mint/freeze authority, LP lock, sybil detection   │
│  └──────┬───────┘                                                   │
│         ▼ (passes)                                                  │
│  ┌──────────────────────────────────────────────────────────┐       │
│  │  AI DATA COLLECTION (parallel)                    NEW    │       │
│  │                                                          │       │
│  │  ┌─────────┐ ┌──────────┐ ┌─────────┐ ┌──────────────┐  │       │
│  │  │ Candles  │ │ Holders  │ │ Social  │ │ S/R Levels   │  │       │
│  │  │ 5m/15m  │ │ Helius   │ │ Tweet   │ │ from candles │  │       │
│  │  │ /1h     │ │ API      │ │ Scout   │ │              │  │       │
│  │  └────┬────┘ └────┬─────┘ └────┬────┘ └──────┬───────┘  │       │
│  │       └───────────┴────────────┴──────────────┘          │       │
│  │                        ▼                                 │       │
│  │              Assembled Data Packet (JSON)                │       │
│  └──────────────────────────┬───────────────────────────────┘       │
│                             ▼                                       │
│  ┌──────────────────────────────────────────────────────────┐       │
│  │  AI DECISION AGENT                               NEW    │       │
│  │                                                          │       │
│  │  Data Packet → GPT-5-mini → Parsed JSON Response         │       │
│  │                                                          │       │
│  │  Output: BUY / WAIT / SKIP                               │       │
│  └──────┬───────────────┬───────────────┬───────────────────┘       │
│         │               │               │                           │
│    ┌────▼────┐    ┌─────▼─────┐   ┌─────▼─────┐                    │
│    │  BUY    │    │   WAIT    │   │   SKIP    │                     │
│    └────┬────┘    └─────┬─────┘   └─────┬─────┘                    │
│         │               │               │                           │
│         ▼               ▼               ▼                           │
│    Post-AI        Add to WAIT      Log + discard                    │
│    Safety         Queue                                             │
│    Checks                                                           │
│         │                                                           │
│         ▼                                                           │
│    Staleness OK?                                                    │
│    Portfolio not full?                                               │
│    Daily cap not hit?                                                │
│         │                                                           │
│         ▼ (yes)                                                     │
│    ┌──────────────┐                                                 │
│    │ SEND SIGNAL  │ via unified_sender → Telegram                   │
│    └──────┬───────┘                                                 │
│           ▼                                                         │
│    ┌──────────────┐                                                 │
│    │ START        │ TokenMonitoringManager picks up                  │
│    │ MONITORING   │ Exit system begins tracking                     │
│    └──────────────┘                                                 │
│                                                                     │
│  ────────────────────────────────────────────────────────────────    │
│                                                                     │
│  ALSO EVERY LOOP CYCLE:                                             │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────┐       │
│  │  WAIT QUEUE CHECK                                 NEW    │       │
│  │                                                          │       │
│  │  For each WAITING token:                                 │       │
│  │    1. Check invalidation (price below floor?)            │       │
│  │    2. Check expiry (>30 min?)                            │       │
│  │    3. Check triggers (breakout? pullback? volume?)       │       │
│  │    4. If trigger met + cooldown passed:                  │       │
│  │       → Re-collect fresh data (partial — candles only)   │       │
│  │       → Call AI again (re-evaluation)                    │       │
│  │       → Route result: BUY / WAIT(update) / SKIP(remove) │       │
│  └──────────────────────────────────────────────────────────┘       │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────┐       │
│  │  EXIT MONITORING (independent loop)           UNCHANGED  │       │
│  │                                                          │       │
│  │  For each active position:                               │       │
│  │    → Check price vs TP/SL levels                         │       │
│  │    → Check trailing stop                                 │       │
│  │    → Check AI exit engine                                │       │
│  │    → If exit triggered: send SELL signal via Telegram    │       │
│  └──────────────────────────────────────────────────────────┘       │
└─────────────────────────────────────────────────────────────────────┘
```

### Step-by-Step Walkthrough

**Step 1: Token Discovered**
- Source: `SolanaTrackerFilteredDiscovery.discover_tokens()` runs every cycle
- Output: List of token addresses with basic data (MC, liquidity, volume, age)

**Step 2: Basic Filters + Dedup**
- Skip if: already signaled in last 24h, in active monitoring, in re-entry cooldown (30 min), already in WAIT queue, MC below minimum, liquidity below minimum
- Output: Candidate tokens that pass basic checks

**Step 3: Security Gate**
- `PumpFunSecurityGate.verify_token()` — unchanged from current system
- Checks: GoPlus security scan, on-chain mint/freeze authority, holder concentration, LP lock verification, Pump.fun origin
- Hard block = permanent reject for session
- Output: Security-cleared tokens

**Step 4: AI Data Collection** (NEW)
- `ai_data_collector.collect_token_data()` runs parallel fetches:
  - 5min candles (6 candles, DexPaprika)
  - 15min candles (8 candles, DexPaprika)
  - 1h candles (6 candles, DexPaprika)
  - Holder data (Helius API)
  - Social data (TweetScout API)
- Local computation: trend summaries per timeframe, S/R levels, RSI
- 4h data: from DexScreener price changes (already available)
- Output: Complete JSON data packet (as defined in v3 spec)
- Time: 3-5 seconds (parallel)

**Step 5: AI Evaluation** (NEW)
- `ai_decision_agent.evaluate_token(data_packet)` calls GPT-5-mini
- Input: Data packet + system prompt
- Output: Parsed JSON with decision (BUY/WAIT/SKIP), scores, reasoning
- Time: 1-3 seconds
- Every evaluation is logged to `ai_decisions` table

**Step 6a: If BUY**
- Post-AI safety checks:
  - Staleness: current price vs price at eval start. >15% change → abort. >8% → downsize to QUARTER.
  - Portfolio limit: max 5 concurrent positions. If full → SKIP (log "PORTFOLIO_FULL").
  - Daily signal cap: if 10 BUY signals sent today, raise threshold to confidence ≥ 85 for remainder.
- If all checks pass → send signal via `unified_sender.send_buy_signal()`
- Signal includes: AI confidence, quality grade, timing grade, position size, reasoning
- After signal sent → `TokenMonitoringManager` starts tracking the position
- Exit system handles all TP/SL/trailing stop logic — COMPLETELY UNCHANGED

**Step 6b: If WAIT**
- `wait_queue_manager.add_token()` stores the token with trigger conditions
- If queue full (15) → compare priority → evict lowest or reject new
- Token sits in queue, checked every 30-60 seconds (during main loop)
- When trigger fires + 3min cooldown passed:
  - Fresh data collection (partial: only candles + volume refresh, holders/social cached)
  - AI re-evaluation call
  - Result routes back to Step 6a/6b/6c
- Max 3 evaluations total, max 30 min in queue

**Step 6c: If SKIP**
- Log to `ai_decisions` table with full reasoning
- Token discarded from pipeline
- No further tracking

**Step 7: Exit/Sell** (UNCHANGED)
- `TokenMonitoringManager` runs its own independent loop
- Checks every active position against:
  - Fixed TP levels (TP1-TP4)
  - Trailing stop (moves up with price)
  - AI exit engine (pattern detection for distribution/exhaustion)
  - Emergency global exit (market regime)
- When exit triggers → sends SELL/TP signal via `unified_sender`
- Logs outcome to `exit_signals` table
- Position added to `_recently_closed` for re-entry cooldown

---

# 2. OLD SYSTEM — WHAT GETS REMOVED

### The Rule: No Mixed Systems

When `USE_AI_AGENT=true`, the old entry decision logic is **completely bypassed**. Not "running in background." Not "consulted for comparison." **Not called at all.**

### Component-by-Component Status

| Component | File | Action | Detail |
|-----------|------|--------|--------|
| Discovery | `solana_tracker_filtered_discovery.py` | **KEEP** | Unchanged. Feeds tokens into pipeline. |
| Basic filters | In `start_bot.py` | **KEEP** | MC/liquidity/age/dedup. Unchanged. |
| Security gate | `pumpfun_security_gate.py` | **KEEP** | Unchanged. Runs before AI. |
| Chart analyzer | `chart_analyzer.py` | **KEEP as data source** | We call its candle-fetching functions. Its scoring/decision functions are NOT called. |
| Social verification | `social_verification.py` | **KEEP as data source** | Provides social data to packet. No gating decisions. |
| Entry gates Stage 1 | `entry_gates.py` | **BYPASS** | Lifecycle classification — AI handles this from candle data. |
| Entry gates Stage 2 | `entry_gates.py` | **BYPASS** | Pattern/structure — AI handles this from candle data. |
| Entry gates Stage 3 | `entry_gates.py` | **BYPASS** | Entry timing — AI handles this. |
| Entry gates Stage 4 | `entry_gates.py` | **BYPASS** | Final decision — AI handles this. |
| SuperAI engine | `super_ai_engine.py` | **BYPASS** | AI agent replaces entirely. |
| Adaptive conviction | `adaptive_conviction_system.py` | **BYPASS** | AI judges conviction directly. |
| Similarity scorer | `similarity_scorer.py` | **BYPASS** | Removed from design (v3). |
| Pattern matching engine | `pattern_matching_engine.py` | **BYPASS** | AI evaluates patterns from raw data. |
| DEDE (deferred engine) | `deferred_entry_decision_engine.py` | **BYPASS** | WAIT queue replaces this entirely. |
| Watchlist manager | `watchlist_manager.py` | **BYPASS** | WAIT queue replaces short-term watchlist. |
| Pre-AI timing gate | Various | **BYPASS** | AI handles timing. |
| Micro exhaustion detector | `micro_exhaustion_detector.py` | **BYPASS** | AI detects exhaustion via multi-TF momentum. |
| Unified sender | `unified_sender.py` | **KEEP** | Signal delivery. Updated format, same mechanism. |
| Token monitoring manager | `token_monitoring_manager.py` | **KEEP** | Exit system. Completely unchanged. |
| Layered exit system | `layered_exit_system.py` | **KEEP** | TP/SL logic. Completely unchanged. |
| AI exit decision engine | `ai_exit_decision_engine.py` | **KEEP** | Exit AI. Completely unchanged. |
| Berlin hourly scheduler | `berlin_hourly_scheduler.py` | **UPDATE** | New report format (AI-based stats). |
| Defer audit system | `defer_audit_system.py` | **UPDATE** | Remove defer-specific analysis, add AI decision analysis. |

### How the Bypass Works in Code

```python
# In start_bot.py, after security gate passes:

if USE_AI_AGENT:
    # ═══════════════════════════════════════
    # NEW AI PATH — replaces everything below
    # ═══════════════════════════════════════
    
    data_packet = await ai_data_collector.collect_token_data(address, token_data)
    ai_result = await ai_decision_agent.evaluate_token(data_packet)
    
    if ai_result['decision'] == 'BUY':
        # Post-AI safety → send signal → start monitoring
        ...
    elif ai_result['decision'] == 'WAIT':
        wait_queue_manager.add_token(address, ai_result, token_data)
    # SKIP: logged automatically, nothing else to do

else:
    # ═══════════════════════════════════════
    # OLD PATH — current system, kept as fallback
    # ═══════════════════════════════════════
    
    chart_result = chart_analyzer.analyze_token_trend(address)
    entry_result = entry_gates.evaluate(token_data, chart_result)
    # ... existing Stage 1-4, SuperAI, etc.
```

The old code is not deleted. It's inside the `else` branch. One toggle switches between systems. If AI has problems, set `USE_AI_AGENT=false` and the entire old pipeline runs again, unchanged.

### What IS Deleted

**Nothing is deleted from the codebase.** Every old file stays. This is intentional:
- Zero risk of losing working code
- Instant rollback capability
- Can compare old vs new decisions during shadow mode

After 30+ days of stable AI operation, we can optionally clean up dead code. Not before.

---

# 3. SIGNAL LOGIC — EXACT RULES

### When Do We Send a BUY Signal?

A BUY signal is sent when ALL of these conditions are true:

```
1. AI returns decision = "BUY"
2. AI confidence >= 60
3. Token quality score >= 60 (grade B or better)
4. Entry timing score >= 60 (grade B or better)
5. Staleness check passes (price hasn't moved >15% during evaluation)
6. Portfolio not full (< 5 active positions)
7. Daily signal cap not exceeded (< 10 today, or confidence >= 85 if cap reached)
8. Token not already signaled in last 24h (dedup)
9. Token not in re-entry cooldown (30 min since last close)
```

If ANY condition fails, the signal is NOT sent. The reason is logged.

### Minimum Confidence

**60.** This is the floor. Below 60, even if the AI says BUY, we don't send.

Why 60 and not 70 or 80:
- The AI's quality and timing scores already enforce high bars (both must be ≥60)
- Confidence is the AI's self-assessment of certainty on top of those scores
- Setting it too high (80+) would filter out legitimate B-grade setups that are still profitable
- We can raise this to 70 or 75 after analyzing the first 50 trades if needed

### Borderline Cases

| Scenario | Action |
|----------|--------|
| AI says BUY, confidence = 58 | **Block.** Below 60 threshold. Log: "CONFIDENCE_BELOW_THRESHOLD" |
| AI says BUY, quality = 62, timing = 58 | **Block.** Timing below 60. The AI shouldn't have said BUY (validation override). Log: "TIMING_BELOW_THRESHOLD". If this happens frequently, it's a prompt issue. |
| AI says BUY, confidence = 65, but price moved 12% during eval | **Downsize** to QUARTER. Send signal with note. |
| AI says BUY, but portfolio has 5 active positions | **Block.** Log: "PORTFOLIO_FULL". Token is NOT added to WAIT (it was ready, we just can't take it). |
| AI says BUY, 10 signals already sent today, confidence = 72 | **Block.** Cap reached, need confidence ≥ 85. Log: "DAILY_CAP_REACHED". |
| AI says BUY, 10 signals already sent today, confidence = 88 | **Send.** Above elevated threshold. |

### Position Sizing (From AI Output)

| AI Says | What We Send |
|---------|-------------|
| `FULL` (both scores ≥ 80) | Full position size |
| `HALF` (both ≥ 60, at least one < 80) | Half position size |
| `QUARTER` (marginal setup) | Quarter position size |
| Price moved 8-15% during eval | Override to `QUARTER` regardless |

---

# 4. WAIT SYSTEM — FULL LIFECYCLE

### Phase 1: Token Enters WAIT

```
Trigger: AI returns decision = "WAIT"
Requirements:
  - Quality score >= 60 (otherwise it would be SKIP)
  - Timing score 35-59
  - AI provides watch_details with triggers + invalidation_price

Actions:
  1. Calculate priority = quality_score * 0.6 + confidence * 0.4
  2. Check queue capacity:
     - If < 15 tokens: add directly
     - If = 15 tokens: compare priority vs lowest in queue
       - New higher → evict lowest, add new
       - New lower → reject new, log "WAIT_QUEUE_FULL"
  3. Store in memory dict (_wait_queue)
  4. Insert row in ai_wait_queue table (status = 'WAITING')
  5. Set max_wait_until = now + 30 minutes
  6. Log: "WAIT_ADDED: {symbol} priority={priority} triggers={types}"
```

### Phase 2: Monitoring (Every Loop Cycle)

```
For each token in _wait_queue where status = 'WAITING':

  Step A: Check invalidation
    if current_price < invalidation_price:
      → Remove from queue
      → Update DB: status = 'INVALIDATED', resolution_reason = 'price_below_invalidation'
      → Log: "WAIT_INVALIDATED: {symbol} price {price} < invalidation {inv_price}"
      → DONE for this token

  Step B: Check expiry
    if now() > max_wait_until:
      → Remove from queue
      → Update DB: status = 'EXPIRED', resolution_reason = 'time_expired'
      → Log: "WAIT_EXPIRED: {symbol} after 30 minutes"
      → DONE for this token

  Step C: Check max evals
    if evaluation_count >= 3:
      → Remove from queue
      → Update DB: status = 'CONVERTED_SKIP', resolution_reason = 'max_evals_reached'
      → Log: "WAIT_MAX_EVALS: {symbol} after 3 evaluations"
      → DONE for this token

  Step D: Check triggers
    for each trigger in token.triggers:
      if trigger.type == 'breakout_above':
        trigger.met = current_price > trigger.price
        (if volume_req: also check vol_5min > avg * multiplier)
      elif trigger.type == 'pullback_to':
        trigger.met = current_price <= trigger.price * 1.02
      elif trigger.type == 'volume_expansion':
        trigger.met = vol_5min > vol_avg * trigger.multiplier
      elif trigger.type == 'higher_high':
        trigger.met = latest_5min_close > trigger.price
      elif trigger.type == 'consolidation_break':
        trigger.met = price > max(last_3_highs) or price < min(last_3_lows)

  Step E: Trigger met? → Re-evaluate
    if any trigger.met AND (now - last_evaluation_at) > 3 minutes:
      → Queue for re-evaluation (max 3 re-evals per loop cycle globally)
```

### Phase 3: Re-Evaluation

```
When token is queued for re-evaluation:

  1. Collect fresh data (PARTIAL — fast path):
     - Fresh candles (5m/15m/1h) — always refresh
     - Holders — use cached value from initial eval (doesn't change in minutes)
     - Social — use cached value from initial eval
     - S/R levels — recompute from fresh candles
     
  2. Build data packet with updated context:
     context.evaluation_type = "RE_EVAL"
     context.evaluation_number = 2 (or 3)
     context.previous_decision = "WAIT"
     context.previous_reasoning = "..."
     context.trigger_that_fired = "breakout_above $0.00148 — price hit $0.00152"
     context.price_change_since_pct = 6.3
     context.time_since_last_eval_min = 8
     
  3. Call AI (GPT-5-mini)
  
  4. Route result:
     BUY → Post-AI safety checks → send signal → remove from WAIT queue
           Update DB: status = 'CONVERTED_BUY'
     
     WAIT → Update triggers with new values from AI response
            Update DB: update trigger_conditions, latest_decision_id
            Increment evaluation_count
            Reset last_evaluation_at = now()
            
     SKIP → Remove from queue
            Update DB: status = 'CONVERTED_SKIP', resolution_reason = 'ai_rejected_on_reeval'
```

### Phase 4: Resolution

Every WAIT token eventually resolves to one of these:

| Resolution | How | DB Status |
|------------|-----|-----------|
| Bought | AI said BUY on re-eval | `CONVERTED_BUY` |
| Expired | 30 minutes passed, no trigger fired | `EXPIRED` |
| Invalidated | Price dropped below invalidation level | `INVALIDATED` |
| Max evals | 3 evaluations done, never BUY | `CONVERTED_SKIP` |
| Evicted | Higher-priority token needed the slot | `EVICTED` |
| AI rejected | Re-eval returned SKIP | `CONVERTED_SKIP` |

### Bot Restart Recovery

```python
# On startup:
def rebuild_wait_queue_from_db():
    active = db.query(ai_wait_queue).filter(status='WAITING').all()
    
    for entry in active:
        if datetime.utcnow() > entry.max_wait_until:
            entry.status = 'EXPIRED'
            entry.resolution_reason = 'expired_during_restart'
            db.commit()
        else:
            _wait_queue[entry.token_address] = {
                'db_id': entry.id,
                'triggers': json.loads(entry.trigger_conditions),
                'invalidation_price': json.loads(entry.invalidation_condition)['price'],
                'priority': entry.priority_score,
                'eval_count': entry.evaluation_count,
                'created_at': entry.created_at,
                'max_wait_until': entry.max_wait_until,
                'last_eval_at': entry.last_evaluation_at,
                'latest_decision_id': entry.latest_decision_id
            }
    
    log(f"WAIT queue rebuilt: {len(_wait_queue)} active tokens, {expired_count} expired during downtime")
```

---

# 5. SELL SYSTEM INTEGRATION

### Clear Answer: Exit System is COMPLETELY UNCHANGED

The AI agent handles ENTRY decisions only. Once a token is bought, the existing exit system takes over with zero modifications.

| Exit Component | Status | Why |
|----------------|--------|-----|
| `token_monitoring_manager.py` | **UNCHANGED** | Monitors active positions, checks prices |
| `layered_exit_system.py` | **UNCHANGED** | TP1-TP4 levels, trailing stops |
| `ai_exit_decision_engine.py` | **UNCHANGED** | Detects distribution/exhaustion for exit |
| `regime_guard_authority.py` | **UNCHANGED** | Emergency global exit |
| `hybrid_stop_loss.py` | **UNCHANGED** | Hard stop, behavior-based, structural |
| `unified_sender.send_take_profit()` | **UNCHANGED** | Sends TP signals |
| `unified_sender.send_full_exit()` | **UNCHANGED** | Sends SELL signals |

### How Entry Connects to Exit

```
AI says BUY
  → unified_sender.send_buy_signal(token_data, ai_result)
  → signal logged to signal_history table
  → token_monitoring_manager.start_monitoring(token_data)
  → exit system begins tracking
  → (from here, everything is identical to current system)
```

The only change at the entry→exit handoff:

```python
# Current: position_context stores SuperAI reasoning
# New: position_context stores AI agent reasoning

position_context = {
    'entry_confidence': ai_result['confidence'],
    'entry_reasoning': ai_result['reasoning'],
    'quality_score': ai_result['token_quality']['score'],
    'quality_grade': ai_result['token_quality']['grade'],
    'timing_score': ai_result['entry_timing']['score'],
    'timing_grade': ai_result['entry_timing']['grade'],
    'position_size': ai_result['position_size'],
    'prompt_version': PROMPT_VERSION
}
```

This gets stored in `position_contexts` table — same table, same columns, just different data source.

### Does AI Influence Exit?

**No.** Entry AI and exit AI are fully independent:

- Entry AI (GPT-5-mini): Decides whether to enter. Runs once (or up to 3 times for WAIT tokens). Done after signal.
- Exit AI (`ai_exit_decision_engine.py`): Monitors position health. Runs continuously. Uses its own heuristic scoring. Not changed.

This separation is intentional. The exit system works well. There's no reason to touch it.

---

# 6. REPORTING SYSTEM

### Current Reports → New Reports

#### Hourly Report (Berlin Scheduler — Every XX:00)

**Current format:**
```
Flow: Discovered → Validation → Security → Pipeline → AI → Signals
Stage Distribution: Launch/Shakeout/Accumulation...
Stage Defer Analysis: Where tokens were blocked (Stage 1-4 reasons)
Overfilter Alert: AI-to-Signal conversion rate
Winner Missed Breakdown: High-potential tokens blocked
```

**New format:**
```
📊 Hourly AI Report (14:00 Berlin)

Pipeline:
├── Discovered: 42 tokens
├── Passed Filters: 28 (67%)
├── Passed Security: 18 (64%)
└── AI Evaluated: 18

AI Decisions:
├── BUY: 2 (11%)
├── WAIT: 4 (22%)
├── SKIP: 12 (67%)
└── Avg Confidence (BUY): 74

WAIT Queue:
├── Active: 6 tokens
├── Triggered this hour: 2
├── Converted to BUY: 1
├── Expired: 1
└── Invalidated: 0

Active Positions: 3/5
API Cost this hour: $0.18 (18 calls)
Avg Latency: 13.8s
```

#### Daily Report (8:00 AM Berlin)

**Current format:**
```
Defer Accuracy: CORRECT_BLOCK / WINNER_MISSED / UNCLEAR
Trade Audit: Win Rate, Break-even, Loss Rate
Root causes for losses
Candlestick charts for missed winners
```

**New format:**
```
📊 Daily AI Report

Today's Performance:
├── Total Evaluations: 85
├── BUY Signals: 6 (7.1%)
├── WAIT Entries: 12
├── SKIP: 67

WAIT System:
├── Total WAIT tokens: 12
├── Converted to BUY: 3 (25.0%)
├── Expired: 7 (58.3%)
├── Invalidated: 2 (16.7%)
├── Avg wait time: 14.2 min
└── Avg evals per WAIT: 1.8

Trade Outcomes (closed today):
├── Trades Closed: 4
├── Wins: 3 (75%)
├── Losses: 1 (25%)
├── Avg Win ROI: +62%
├── Avg Loss ROI: -18%
└── Net ROI: +38%

Confidence Calibration:
├── 80+ confidence: 2 trades, 100% win rate, avg +78% ROI
├── 70-79: 3 trades, 67% win rate, avg +32% ROI
└── 60-69: 1 trade, 0% win rate, avg -18% ROI

Quality Analysis:
├── Grade A entries: 1 trade, 100% win rate
├── Grade B entries: 5 trades, 60% win rate
└── Common SKIP reasons: "bearish 1h trend" (28%), "distribution" (22%), "choppy" (18%)

Cost:
├── API calls today: 85
├── Total cost: $0.85
├── Cost per signal: $0.14
└── Prompt version: v1.0
```

#### What Gets Removed from Reports

| Old Report Element | Status |
|--------------------|--------|
| Stage 1-4 defer breakdown | **REMOVED** — no more stages |
| Stage distribution (Launch/Shakeout/etc) | **REMOVED** — AI doesn't classify lifecycle by stage name |
| Path split (Momentum vs Structure) | **REMOVED** — AI doesn't use paths |
| Overfilter alert | **REPLACED** by AI decision ratio monitoring |
| Winner Missed with candlestick charts | **REPLACED** by SKIP outcome tracking (similar concept, AI-based) |
| Trade audit (setup quality score) | **REPLACED** by confidence calibration |

### Admin Debug Queries (On-Demand)

The admin can request specific debug info via Telegram commands or direct DB queries:

```
/ai_status     → Current WAIT queue, active positions, today's stats
/ai_last10     → Last 10 AI decisions with reasoning
/ai_wait       → All active WAIT tokens with triggers
/ai_cost       → Cost summary (today, this week, this month)
/ai_calibrate  → Confidence vs win rate breakdown
```

---

# 7. BUILD PLAN — STEP BY STEP

### Module Build Order (With Dependencies)

```
MODULE 1: ai_prompt_templates.py
├── Dependencies: NONE
├── Contains: System prompt text, PROMPT_VERSION, build_evaluation_prompt(), build_reeval_prompt()
├── Test: Manual review — read prompt, verify all multi-TF rules present
└── Time: 2 hours

MODULE 2: ai_decision_agent.py  
├── Dependencies: Module 1 (needs prompt)
├── Contains: evaluate_token(), call_llm(), parse_and_validate(), fallback_mode logic
├── Test: Send 5 hardcoded data packets → verify valid JSON responses
└── Time: 4 hours

MODULE 3: ai_data_collector.py
├── Dependencies: Module 2 (needs to know packet format)
├── Contains: collect_token_data(), compute_timeframe_summary(), parallel fetch logic
├── Test: Run on 10 live token addresses → all produce complete packets in <5s
└── Time: 4 hours

MODULE 4: Database tables (models.py additions)
├── Dependencies: NONE
├── Contains: ai_decisions, ai_wait_queue, ai_system_metrics table definitions
├── Test: Tables created, insert test row, query it back
└── Time: 1 hour

MODULE 5: ai_decision_logger.py
├── Dependencies: Module 4 (needs tables)
├── Contains: log_decision(), update_outcome(), generate_daily_metrics()
├── Test: Log 10 decisions → query DB → verify all fields
└── Time: 3 hours

MODULE 6: wait_queue_manager.py
├── Dependencies: Module 4 (needs tables), Module 2 (needs agent for re-eval)
├── Contains: WaitQueueManager class — add, check_triggers, expire, evict, rebuild_from_db
├── Test: Add 20 tokens → verify limit 15 → fire triggers → verify re-eval flow
└── Time: 5 hours

MODULE 7: start_bot.py integration
├── Dependencies: ALL above (Modules 1-6)
├── Contains: USE_AI_AGENT toggle, AI path wiring, WAIT queue check in main loop
├── Test: End-to-end with live tokens — AI evaluates, signals send, WAIT tracks
└── Time: 4 hours

MODULE 8: Reporting updates
├── Dependencies: Module 5 (needs logger for stats), Module 7 (needs integration running)
├── Contains: Updated hourly report, updated daily report, admin commands
├── Test: Generate report with test data → verify format
└── Time: 3 hours

MODULE 9: Signal format update
├── Dependencies: Module 7 (needs AI results flowing)
├── Contains: Updated Telegram message format with AI scores + reasoning
├── Test: Send test signal → verify format in Telegram
└── Time: 2 hours
```

### Build Schedule

```
DAY 1: Foundation
─────────────────
Morning:
  ✓ Set up OpenAI API key in environment secrets
  ✓ Build Module 1 (ai_prompt_templates.py)
  ✓ Build Module 4 (database tables)

Afternoon:
  ✓ Build Module 2 (ai_decision_agent.py)
  ✓ Test: hardcoded data → API → valid JSON

End of Day 1: Can call GPT-5-mini and get structured decisions. DB tables exist.

DAY 2: Data + Logging
─────────────────────
Morning:
  ✓ Build Module 3 (ai_data_collector.py)
  ✓ Test: live tokens → complete data packets

Afternoon:
  ✓ Build Module 5 (ai_decision_logger.py)
  ✓ Test: full pipeline test — live token → data → AI → log to DB

End of Day 2: Complete pipeline from token to logged decision. Not integrated yet.

DAY 3: WAIT Queue
─────────────────
Full day:
  ✓ Build Module 6 (wait_queue_manager.py)
  ✓ Test: queue management, trigger detection, expiry, eviction, re-eval flow

End of Day 3: WAIT system complete and tested standalone.

DAY 4: Integration
──────────────────
Morning:
  ✓ Build Module 7 (start_bot.py integration)
  ✓ Wire AI path with USE_AI_AGENT toggle
  ✓ Wire WAIT queue checks into main loop

Afternoon:
  ✓ Build Module 9 (signal format)
  ✓ Test: deploy with USE_AI_AGENT=false (shadow mode)
  ✓ Verify: AI runs alongside old pipeline, both decisions logged

End of Day 4: Bot deployed in shadow mode. AI evaluating, logging, but not sending signals.

DAY 5: Reports + Polish
────────────────────────
Morning:
  ✓ Build Module 8 (reporting updates)
  ✓ Test: hourly and daily reports generate correctly

Afternoon:
  ✓ Add fallback mode (API failure → old pipeline)
  ✓ Add outcome tracker (background task: update ROI after 1h/4h/24h)
  ✓ Add admin commands (/ai_status, /ai_last10, etc.)

End of Day 5: Complete system built. Running in shadow mode.

DAYS 6-8: Shadow Validation
────────────────────────────
  ✓ Bot runs in production with shadow AI
  ✓ Collect 3 days of parallel decisions
  ✓ Review 30+ AI decisions manually
  ✓ Compare AI BUY vs Pipeline BUY (agreement)
  ✓ Compare AI SKIP vs Pipeline BUY (where AI saves us)
  ✓ Tune prompt if needed → version to v1.1

DAYS 9-10: Cutover
───────────────────
  Day 9:
    ✓ Analyze shadow data
    ✓ Finalize prompt adjustments
    ✓ Set USE_AI_AGENT=true
    ✓ Monitor first 24 hours closely

  Day 10:
    ✓ Full AI operation
    ✓ Monitor: win rate, WAIT conversions, latency, cost
    ✓ Adjust confidence threshold if needed
```

### Testing Plan

| Test | When | Method | Pass Criteria |
|------|------|--------|--------------|
| API connectivity | Day 1 | Call GPT-5-mini with sample prompt | Valid JSON response in <3s |
| Prompt output quality | Day 1 | 5 diverse tokens (bullish, bearish, choppy, bouncing, breakout) | Correct BUY/WAIT/SKIP for each |
| Data packet completeness | Day 2 | 10 live tokens through collector | All fields populated, no nulls except social |
| Multi-TF trend accuracy | Day 2 | Compare computed trends vs manual chart reading | Agreement on 8/10 tokens |
| DB logging | Day 2 | 10 decisions logged | All fields present in ai_decisions table |
| WAIT queue limits | Day 3 | Add 20 tokens programmatically | Queue stays at 15, correct evictions |
| Trigger detection | Day 3 | Simulate price crossing trigger levels | Re-evaluation fires correctly |
| Expiry | Day 3 | Set max_wait to 1 min, wait | Token expires automatically |
| Invalidation | Day 3 | Simulate price drop below level | Token removed immediately |
| Cooldown enforcement | Day 3 | Fire trigger twice in 1 min | Second trigger ignored until 3 min |
| End-to-end pipeline | Day 4 | Live tokens through full new path | AI decisions logged, signals formatted correctly |
| Shadow mode | Day 4 | Both systems run | Both log decisions, no interference |
| API failure | Day 5 | Block API temporarily | Fallback activates, admin alerted |
| Staleness guard | Day 4 | Introduce delay after AI call | >15% move → abort, >8% → downsize |
| Report generation | Day 5 | Generate with test data | Correct format, correct numbers |
| Bot restart recovery | Day 5 | Restart bot with active WAIT queue | Queue rebuilt from DB correctly |

### Rollback Plan

At every stage:

```
If anything goes wrong:
  1. Set USE_AI_AGENT=false
  2. Bot restarts with old pipeline
  3. Zero data loss (WAIT queue can be abandoned)
  4. All logged AI decisions remain in DB for analysis
  5. Total rollback time: <30 seconds
```

---

# SUMMARY

| Question | Answer |
|----------|--------|
| Full system flow defined? | Yes — 7 steps, every branch, every edge case |
| Old system removal clear? | Yes — bypass via toggle, nothing deleted, instant rollback |
| Signal logic exact? | Yes — 9 conditions, all must be true, borderline cases defined |
| WAIT lifecycle complete? | Yes — 4 phases, 6 resolution types, DB recovery on restart |
| Sell system integration? | Yes — completely unchanged, only entry→exit handoff updated |
| Reporting updated? | Yes — hourly + daily formats defined, old elements mapped to new |
| Build plan step-by-step? | Yes — 9 modules, 10-day timeline, dependency graph, test matrix |

**This is the complete implementation plan. No gaps remain.**

Ready to build on your signal.

Best,
System Architect
