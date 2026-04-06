# AI Agent — 100% Build-Ready Specification

**Date:** April 6, 2026
**From:** System Architect
**To:** Dominic
**Subject:** Final spec — every question answered, ready to code

---

Dominic,

Here's the complete spec covering all 7 areas you asked about. Nothing left undefined.

---

## 1. DATABASE

### What we're using

**PostgreSQL** — already configured and running. Connected via SQLAlchemy through the `DATABASE_URL` environment variable. Hosted on Replit's managed PostgreSQL instance. Both of us can access it — the bot reads/writes during operation, and you can query it directly for debugging.

No changes to the database infrastructure. We ADD new tables alongside the existing ones. Nothing gets deleted or altered.

### New Tables (3 total)

#### Table 1: `ai_decisions`

Stores every AI evaluation — every BUY, WAIT, and SKIP with full context.

```sql
CREATE TABLE ai_decisions (
    id SERIAL PRIMARY KEY,
    token_address VARCHAR(64) NOT NULL,
    token_name VARCHAR(128),
    token_symbol VARCHAR(32),
    
    -- AI Decision
    decision VARCHAR(10) NOT NULL,            -- 'BUY', 'WAIT', 'SKIP'
    confidence INTEGER NOT NULL,              -- 0-100
    token_quality_score INTEGER,              -- 0-100
    token_quality_grade VARCHAR(1),           -- A/B/C/D
    entry_timing_score INTEGER,               -- 0-100
    entry_timing_grade VARCHAR(1),            -- A/B/C/D
    position_size VARCHAR(10),                -- 'FULL', 'HALF', 'QUARTER', null
    
    -- AI Reasoning (stored as JSON text)
    reasoning TEXT,
    quality_strengths TEXT,                   -- JSON array
    quality_weaknesses TEXT,                  -- JSON array
    timing_structure TEXT,
    timing_momentum TEXT,
    risk_reward VARCHAR(20),                  -- 'favorable', 'neutral', 'unfavorable'
    
    -- Token Data Snapshot (what AI saw)
    market_cap FLOAT,
    liquidity FLOAT,
    volume_24h FLOAT,
    volume_5m FLOAT,
    price_at_eval FLOAT,
    age_hours FLOAT,
    holder_count INTEGER,
    top10_concentration FLOAT,
    social_score INTEGER,
    rsi FLOAT,
    trend_direction VARCHAR(20),
    
    -- Context
    evaluation_type VARCHAR(15) NOT NULL,     -- 'INITIAL', 'RE_EVAL', 'TRIGGER'
    evaluation_number INTEGER DEFAULT 1,      -- 1, 2, or 3
    wait_token_id INTEGER,                    -- FK to ai_wait_queue if re-eval
    previous_decision_id INTEGER,             -- FK to previous ai_decisions row
    
    -- Timing
    created_at TIMESTAMP DEFAULT NOW(),
    data_collection_ms INTEGER,               -- how long data collection took
    ai_call_ms INTEGER,                       -- how long LLM API call took
    total_latency_ms INTEGER,                 -- end-to-end
    
    -- Model info
    model_used VARCHAR(50),                   -- 'claude-3-5-sonnet', 'claude-3-5-haiku'
    prompt_version VARCHAR(10),               -- 'v1.0', 'v1.1', etc.
    api_cost_usd FLOAT,                      -- cost of this specific call
    
    -- Outcome (filled in later)
    outcome_roi_1h FLOAT,
    outcome_roi_4h FLOAT,
    outcome_roi_24h FLOAT,
    outcome_category VARCHAR(20),             -- 'WIN', 'LOSS', 'BREAKEVEN', null
    outcome_updated_at TIMESTAMP
);
```

#### Table 2: `ai_wait_queue`

Active WAIT tokens with trigger definitions.

```sql
CREATE TABLE ai_wait_queue (
    id SERIAL PRIMARY KEY,
    token_address VARCHAR(64) NOT NULL,
    token_name VARCHAR(128),
    token_symbol VARCHAR(32),
    
    -- State
    status VARCHAR(15) NOT NULL DEFAULT 'WAITING',  -- 'WAITING', 'TRIGGERED', 'EXPIRED', 'INVALIDATED', 'CONVERTED_BUY', 'CONVERTED_SKIP'
    priority_score FLOAT,                            -- quality * 0.6 + confidence * 0.4
    
    -- AI Evaluation Reference
    initial_decision_id INTEGER NOT NULL,             -- FK to ai_decisions
    latest_decision_id INTEGER,                       -- FK to most recent ai_decisions
    
    -- Trigger Conditions (JSON)
    trigger_conditions TEXT NOT NULL,                  -- JSON array of trigger objects
    invalidation_condition TEXT,                       -- JSON object
    
    -- Tracking
    evaluation_count INTEGER DEFAULT 1,               -- max 3
    price_at_creation FLOAT,
    current_price FLOAT,
    
    -- Timing
    created_at TIMESTAMP DEFAULT NOW(),
    max_wait_until TIMESTAMP NOT NULL,                -- created_at + 30 minutes
    last_checked_at TIMESTAMP,
    last_evaluation_at TIMESTAMP,
    resolved_at TIMESTAMP,                            -- when status changed from WAITING
    
    -- Resolution
    resolution_reason VARCHAR(50)                     -- 'trigger_met', 'expired', 'invalidated', 'evicted', 'max_evals'
);
```

#### Table 3: `ai_system_metrics`

Daily rollup of AI system performance.

```sql
CREATE TABLE ai_system_metrics (
    id SERIAL PRIMARY KEY,
    date DATE NOT NULL,
    
    -- Volume
    total_evaluations INTEGER DEFAULT 0,
    buy_count INTEGER DEFAULT 0,
    wait_count INTEGER DEFAULT 0,
    skip_count INTEGER DEFAULT 0,
    
    -- WAIT Performance
    wait_to_buy_conversions INTEGER DEFAULT 0,
    wait_expired INTEGER DEFAULT 0,
    wait_invalidated INTEGER DEFAULT 0,
    
    -- Outcome (updated as trades close)
    trades_completed INTEGER DEFAULT 0,
    wins INTEGER DEFAULT 0,
    losses INTEGER DEFAULT 0,
    avg_win_roi FLOAT,
    avg_loss_roi FLOAT,
    
    -- Calibration
    avg_confidence_winners FLOAT,
    avg_confidence_losers FLOAT,
    
    -- Cost
    total_api_cost_usd FLOAT DEFAULT 0,
    total_api_calls INTEGER DEFAULT 0,
    
    -- Latency
    avg_total_latency_ms INTEGER,
    max_total_latency_ms INTEGER,
    
    -- Prompt
    prompt_version VARCHAR(10),
    
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);
```

### How Reads/Writes Happen

| Operation | When | Who Writes |
|-----------|------|-----------|
| Insert `ai_decisions` | Every AI evaluation (initial + re-evals) | `ai_decision_agent.py` |
| Insert `ai_wait_queue` | When AI returns WAIT | `wait_queue_manager.py` |
| Update `ai_wait_queue` status | Trigger met / expired / invalidated | `wait_queue_manager.py` |
| Update `ai_decisions` outcome | When trade closes (1h/4h/24h later) | `ai_decision_logger.py` (background task) |
| Insert/Update `ai_system_metrics` | End of each day + incremental during day | `ai_decision_logger.py` |

### How to Debug via DB

```sql
-- What did AI decide today?
SELECT decision, COUNT(*), AVG(confidence) 
FROM ai_decisions 
WHERE created_at > CURRENT_DATE 
GROUP BY decision;

-- Show all BUY decisions with outcomes
SELECT token_name, confidence, token_quality_score, entry_timing_score, 
       reasoning, outcome_roi_1h, outcome_category
FROM ai_decisions 
WHERE decision = 'BUY' AND created_at > CURRENT_DATE - 7
ORDER BY created_at DESC;

-- WAIT queue conversion rate
SELECT status, COUNT(*) 
FROM ai_wait_queue 
WHERE created_at > CURRENT_DATE - 7
GROUP BY status;

-- Confidence calibration check
SELECT 
  CASE WHEN confidence >= 90 THEN '90+'
       WHEN confidence >= 80 THEN '80-89'
       WHEN confidence >= 70 THEN '70-79'
       ELSE '<70' END as bracket,
  COUNT(*),
  AVG(outcome_roi_4h),
  COUNT(CASE WHEN outcome_category = 'WIN' THEN 1 END)::float / NULLIF(COUNT(outcome_category), 0) as win_rate
FROM ai_decisions 
WHERE decision = 'BUY' AND outcome_category IS NOT NULL
GROUP BY 1 ORDER BY 1;

-- Cost tracking
SELECT date, total_api_calls, total_api_cost_usd 
FROM ai_system_metrics 
ORDER BY date DESC LIMIT 14;
```

---

## 2. FULL MODULE BREAKDOWN

### Module Map

```
┌─────────────────────────────────────────────────────────┐
│ EXISTING (Keep)                                          │
├─────────────────────────────────────────────────────────┤
│ start_bot.py              Main loop + orchestration      │
│ pumpfun_security_gate.py  Security verification          │
│ chart_analyzer.py         OHLCV data + S/R levels        │
│ social_verification.py    TweetScout social data         │
│ dexscreener_data_verifier Token data correction          │
│ unified_sender.py         Telegram signal delivery       │
│ layered_exit_system.py    Exit TP/SL management          │
│ ai_exit_decision_engine.py Exit kill-switches            │
│ models.py                 Database models                │
│ app.py                    Flask + DB config              │
└─────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────┐
│ NEW (Build)                                              │
├─────────────────────────────────────────────────────────┤
│ ai_data_collector.py      Data packet assembly           │
│ ai_decision_agent.py      LLM API + prompt + parsing     │
│ wait_queue_manager.py     WAIT storage + triggers        │
│ ai_decision_logger.py     Logging + outcome tracking     │
│ ai_prompt_templates.py    System prompt versioning       │
└─────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────┐
│ BYPASSED (Disabled, kept as fallback)                    │
├─────────────────────────────────────────────────────────┤
│ entry_gates.py            Stages 1-4 decision logic      │
│ super_ai_engine.py        Old weighted scoring           │
│ adaptive_conviction_system Old conviction thresholds     │
│ similarity_scorer.py      Old pattern matching           │
│ pattern_matching_engine.py Old success patterns          │
│ deferred_entry_decision_engine.py  Old DEDE system       │
│ watchlist_manager.py      Old watchlist                  │
└─────────────────────────────────────────────────────────┘
```

### Module Details

---

#### Module 1: `ai_data_collector.py` (NEW)

**What it does:** Assembles the structured JSON data packet that gets sent to the AI. Calls existing data sources in parallel.

**Inputs:**
- `token_address` (string)
- `token_data` (dict — basic info from discovery)

**Outputs:**
- Complete JSON data packet (see Section 2 of previous spec)

**Internal flow:**
```python
async def collect_token_data(token_address, token_data):
    # Run all data fetches in parallel
    candles, holders, social, history = await asyncio.gather(
        fetch_candle_data(token_address),      # ChartAnalyzer
        fetch_holder_data(token_address),       # Helius API
        fetch_social_data(token_data),          # TweetScout
        fetch_historical_context(token_data),   # PostgreSQL query
    )
    
    return build_data_packet(token_data, candles, holders, social, history)
```

**Key design:** Parallel fetching. This is the single biggest latency optimization — instead of sequential API calls (current: 15-30s), we run them simultaneously (target: 3-5s for data collection).

---

#### Module 2: `ai_decision_agent.py` (NEW)

**What it does:** Sends the data packet to the LLM, receives the structured response, validates it, and returns the decision.

**Inputs:**
- Data packet from `ai_data_collector`
- Previous evaluation (if re-eval)
- Prompt version

**Outputs:**
- Parsed decision object: `{decision, confidence, token_quality, entry_timing, reasoning, watch_details}`

**Internal flow:**
```python
def evaluate_token(data_packet, previous_eval=None):
    prompt = build_prompt(data_packet, previous_eval)
    
    response = call_llm(
        model="claude-3-5-sonnet-20241022",
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt}],
        temperature=0,
        max_tokens=600
    )
    
    parsed = parse_and_validate(response)
    
    log_decision(data_packet, parsed)  # Always log, regardless of decision
    
    return parsed
```

**Error handling:**
- LLM returns invalid JSON → retry once with explicit "return valid JSON" instruction
- LLM API timeout (>10s) → return `{"decision": "SKIP", "reason": "API_TIMEOUT"}`
- LLM API down → activate fallback mode (simplified rule-based scoring from existing entry_gates, but with reduced thresholds)

---

#### Module 3: `wait_queue_manager.py` (NEW)

**What it does:** Manages the WAIT queue — stores tokens, monitors triggers, handles expiry and eviction.

**Inputs:**
- AI WAIT decisions (from `ai_decision_agent`)
- Real-time price/volume feed (from existing price checks in `start_bot.py` loop)

**Outputs:**
- Trigger notifications → sends token back to `ai_decision_agent` for re-evaluation
- Expiry/invalidation notifications → logs and removes from queue

**Internal flow:**
```python
class WaitQueueManager:
    MAX_QUEUE_SIZE = 15
    MAX_WAIT_MINUTES = 30
    MAX_EVALS = 3
    MIN_EVAL_SPACING_SECONDS = 180
    
    def add_token(self, token_address, ai_decision, token_data):
        # Check queue capacity, evict if needed
        # Store token with triggers from ai_decision.watch_details
        # Set max_wait_until = now + 30 minutes
    
    def check_all_triggers(self, price_feed):
        # Called every 30-60 seconds from main loop
        # For each WAITING token:
        #   1. Check invalidation → remove if hit
        #   2. Check trigger conditions → flag if met
        #   3. Check expiry → remove if past max_wait_until
        # Returns: list of tokens ready for re-evaluation
    
    def get_reeval_candidates(self):
        # Returns tokens where:
        #   trigger was met AND
        #   eval_count < 3 AND
        #   last_eval > 3 minutes ago
```

**Persistence:** Queue state is held in memory (dict) with periodic DB sync to `ai_wait_queue` table. On bot restart, queue is rebuilt from DB rows where `status = 'WAITING'`.

---

#### Module 4: `ai_decision_logger.py` (NEW)

**What it does:** Logs every decision to the database. Runs a background task to fill in trade outcomes after 1h/4h/24h.

**Inputs:**
- AI decision objects
- Trade outcome data (from exit system)

**Outputs:**
- Database records in `ai_decisions`, `ai_wait_queue`, `ai_system_metrics`

**Background outcome tracker:**
```python
async def update_outcomes():
    # Runs every 30 minutes
    # Finds ai_decisions with decision='BUY' and outcome_roi_1h IS NULL
    # For each: fetch current price, calculate ROI at 1h/4h/24h marks
    # Update outcome fields
    # Update daily ai_system_metrics
```

---

#### Module 5: `ai_prompt_templates.py` (NEW)

**What it does:** Stores and versions the system prompt. Provides prompt construction utilities.

**Contents:**
```python
PROMPT_VERSION = "v1.0"

SYSTEM_PROMPT = """You are a memecoin entry analyst..."""  # Full prompt from previous spec

def build_evaluation_prompt(data_packet, previous_eval=None):
    """Constructs the user message with token data."""
    
def build_reeval_prompt(data_packet, previous_eval, what_changed):
    """Constructs re-evaluation prompt with change context."""
```

**Version control:** Every prompt change gets a new version string. The version is stored with every `ai_decisions` row so we can track performance per prompt version.

---

#### Module 6: `start_bot.py` (MODIFIED)

**Changes to main loop:**

```python
# CURRENT FLOW (lines ~1050-1300):
# token → security gate → chart analysis → entry_gates.evaluate() → super_ai → signal

# NEW FLOW:
# token → security gate → ai_data_collector.collect() → ai_decision_agent.evaluate() → signal

# In the main loop, AFTER security gate passes:

if USE_AI_AGENT:  # Environment variable toggle
    # New AI path
    data_packet = await ai_data_collector.collect_token_data(address, token_data)
    ai_result = ai_decision_agent.evaluate_token(data_packet)
    
    if ai_result['decision'] == 'BUY':
        # Post-AI safety checks (portfolio limit, dedup, staleness)
        # Send signal
    elif ai_result['decision'] == 'WAIT':
        wait_queue_manager.add_token(address, ai_result, token_data)
    else:  # SKIP
        pass  # Logged automatically
        
else:
    # Old path (fallback)
    # existing entry_gates + super_ai logic
    
# Also in the main loop, check WAIT queue:
reeval_tokens = wait_queue_manager.check_all_triggers(current_prices)
for token in reeval_tokens:
    fresh_data = await ai_data_collector.collect_token_data(token.address, token.data)
    ai_result = ai_decision_agent.evaluate_token(fresh_data, previous_eval=token.latest_eval)
    # Route result: BUY → signal, WAIT → update queue, SKIP → remove from queue
```

---

## 3. AI CALL + COST

### Provider

**Anthropic (Claude)** — primary choice.

| Use Case | Model | Cost per 1K input tokens | Cost per 1K output tokens | Avg tokens per call | Cost per call |
|----------|-------|-------------------------|--------------------------|--------------------:|-------------:|
| Initial evaluation | Claude 3.5 Sonnet | $0.003 | $0.015 | ~2500 in / 400 out | ~$0.014 |
| WAIT re-evaluation | Claude 3.5 Haiku | $0.001 | $0.005 | ~2000 in / 300 out | ~$0.0035 |

**Alternative:** OpenAI GPT-4o at similar pricing. Either works. Anthropic's structured output handling is slightly more reliable in my experience.

### Expected Cost Per Day

| Scenario | Initial Evals | Re-Evals | Total Calls | Daily Cost |
|----------|:---:|:---:|:---:|:---:|
| Quiet day (30 candidates) | 30 × $0.014 | 10 × $0.0035 | 40 | $0.46 |
| Normal day (70 candidates) | 70 × $0.014 | 25 × $0.0035 | 95 | $1.07 |
| Hot day (150 candidates) | 150 × $0.014 | 50 × $0.0035 | 200 | $2.28 |
| Extreme day (300 candidates) | 300 × $0.014 | 100 × $0.0035 | 400 | $4.55 |

**Monthly estimate: $30-90.** Negligible compared to trading capital.

### Calls Per Token

| Path | Calls |
|------|:---:|
| SKIP (no revisit) | 1 |
| BUY (immediate) | 1 |
| WAIT → trigger → BUY | 2 |
| WAIT → trigger → WAIT → trigger → BUY/SKIP | 3 |
| WAIT → expired (no trigger) | 1 |

**Average: ~1.3 calls per token** (most tokens are SKIP on first eval).

### Avoiding Unnecessary Calls

| Guard | Saves |
|-------|-------|
| Basic filters block ~50-70% of discovered tokens before AI | 50-70% of potential calls |
| Security gate blocks another ~10-20% | 10-20% more |
| WAIT re-eval spacing (3 min minimum) | Prevents rapid-fire on volatile tokens |
| WAIT queue limit (15 max) | Caps monitoring overhead |
| Daily call budget alarm (>$5 → log warning) | Alert on unusual volume |

**No batching.** Each token is evaluated individually because:
- Tokens arrive at different times (not in batches)
- Each evaluation needs fresh data
- LLM structured output is more reliable with single-token prompts

---

## 4. WAIT SYSTEM DETAILS (Exact Definitions)

### Trigger Storage Format

Stored as JSON text in `ai_wait_queue.trigger_conditions`:

```json
[
  {
    "type": "breakout_above",
    "price": 0.00148,
    "volume_requirement": "2x_average",
    "met": false,
    "met_at": null
  },
  {
    "type": "pullback_to",
    "price": 0.00120,
    "tolerance_pct": 2.0,
    "met": false,
    "met_at": null
  }
]
```

Invalidation stored as JSON text in `ai_wait_queue.invalidation_condition`:

```json
{
  "type": "price_below",
  "price": 0.00108,
  "met": false,
  "met_at": null
}
```

### Check Frequency

| Check Type | Frequency | Cost |
|-----------|-----------|------|
| Price-based triggers (breakout, pullback) | Every 30 seconds | Free (uses existing price feed) |
| Volume-based triggers | Every 60 seconds | Free (uses existing volume data) |
| Expiry check | Every 60 seconds | Free (timestamp comparison) |
| Invalidation check | Every 30 seconds | Free (price comparison) |

**These checks are simple numeric comparisons — no API calls, no AI calls.**

### Hard Limits

| Limit | Value | Enforcement |
|-------|-------|-------------|
| Max queue size | 15 tokens | New WAIT evicts lowest priority if full |
| Max wait time | 30 minutes | Auto-expire + set status = 'EXPIRED' |
| Max evaluations | 3 per token | Eval 3 forces BUY or SKIP (no more WAIT) |
| Min eval spacing | 3 minutes | Ignore trigger if <3 min since last eval |
| Max re-eval API calls/min | 3 | Queue additional re-evals for next cycle |

### Expiry Logic (Pseudocode)

```python
def check_expiry(wait_entry):
    now = datetime.utcnow()
    
    # Time expiry
    if now > wait_entry.max_wait_until:
        return resolve(wait_entry, 'EXPIRED')
    
    # Invalidation
    if wait_entry.invalidation_met:
        return resolve(wait_entry, 'INVALIDATED')
    
    # Max evals reached on last eval
    if wait_entry.evaluation_count >= 3 and wait_entry.latest_decision != 'BUY':
        return resolve(wait_entry, 'MAX_EVALS_SKIP')
    
    return 'STILL_WAITING'

def resolve(wait_entry, reason):
    wait_entry.status = reason
    wait_entry.resolved_at = datetime.utcnow()
    wait_entry.resolution_reason = reason
    db.commit()
    log(f"WAIT resolved: {wait_entry.token_symbol} → {reason}")
```

---

## 5. LATENCY / EXECUTION FLOW

### Current Pipeline Timing (Measured)

| Step | Current Duration | Reason |
|------|:---:|--------|
| Discovery | 2-5s | Solana Tracker API |
| Market validation | 1-2s | DexScreener API |
| Chart analysis | 2-4s | DexPaprika/Birdeye + computation |
| Security gate | 5-15s | GoPlus + Helius + RPC (SEQUENTIAL) |
| Social check | 2-5s | TweetScout API |
| SuperAI scoring | <1s | Local computation |
| **Total** | **15-30s** | **Dominated by sequential API calls** |

### New Pipeline Timing (Projected)

| Step | Duration | How |
|------|:---:|------|
| Discovery | 2-5s | Unchanged |
| Security gate | 5-10s | Unchanged (must complete before AI) |
| **Data collection (PARALLEL)** | **3-5s** | Candles + holders + social + history ALL AT ONCE |
| **AI evaluation** | **2-3s** | Single LLM API call |
| Post-AI safety checks | <0.5s | Local computation |
| **Total** | **12-20s** | **5-10s faster than current** |

### Why Parallel Data Collection Is Faster

Current system runs sequentially:
```
chart_analysis (3s) → security (10s) → social (3s) → SuperAI (0.5s) = 16.5s
```

New system after security gate:
```
                    ┌── candles (2s) ──┐
security (8s) ──→  ├── holders (2s) ──┤ → AI call (2.5s) → done
                    ├── social  (3s) ──┤
                    └── history (0.5s)─┘
                    
                    (parallel = 3s)
                    
Total: 8 + 3 + 2.5 = 13.5s
```

### Trigger → Re-Evaluation Timing

| Step | Duration |
|------|:---:|
| Trigger detected (price check) | 0s (happens during routine 30s check) |
| Fresh data collection (partial — only price/volume/candles refresh) | 1-2s |
| AI re-evaluation (Haiku model) | 1-2s |
| Post-AI safety | <0.5s |
| **Total re-eval** | **2-4s** |

Re-evaluations are faster because:
- Holder and social data are cached from initial eval (don't change in 5-30 minutes)
- Only price/volume/candle data needs refreshing
- Haiku model is faster than Sonnet

### Staleness Guard

After AI returns BUY, we check:
```python
price_now = get_current_price(address)
price_at_eval = data_packet['price_action']['current_price']
slippage = (price_now - price_at_eval) / price_at_eval

if slippage > 0.15:  # Price moved >15% during evaluation
    log("STALENESS_ABORT: price moved {slippage}% during eval")
    return SKIP  # Don't chase
```

---

## 6. FULL REPLACEMENT PLAN

### What Gets Disabled

This is a clean replacement, not an add-on. Controlled by a single environment variable:

```python
USE_AI_AGENT = os.environ.get('USE_AI_AGENT', 'false').lower() == 'true'
```

| When `USE_AI_AGENT=true` | Status |
|--------------------------|--------|
| entry_gates.py Stages 1-4 | **BYPASSED** — not called |
| super_ai_engine.py | **BYPASSED** — not called |
| adaptive_conviction_system.py | **BYPASSED** — not called |
| similarity_scorer.py | **BYPASSED** — not called |
| pattern_matching_engine.py | **BYPASSED** — not called |
| Pre-AI Timing Gate | **BYPASSED** — not called |
| deferred_entry_decision_engine.py | **REPLACED** by wait_queue_manager |
| watchlist_manager.py | **REPLACED** by wait_queue_manager |
| micro_exhaustion_detector.py | **KEPT** as post-AI safety (optional) |

| When `USE_AI_AGENT=false` (fallback) | Status |
|--------------------------------------|--------|
| Everything runs as current system | Unchanged |

**The old code is not deleted.** It stays in the codebase as fallback. The toggle lets us switch instantly if the AI system has problems.

### Reporting Updates

| Report | Change |
|--------|--------|
| Telegram signals | Signal format updated: includes AI confidence, quality grade, timing grade, reasoning |
| Daily summary | Includes: AI evaluations count, BUY/WAIT/SKIP breakdown, win rate, API cost |
| Admin dashboard | New section: AI Decision Log with filtering by decision type, confidence bracket |

### Signal Format (Telegram)

```
🟢 AI BUY SIGNAL

Token: PEPE2 ($PEPE2)
Address: So1Ana...

💰 Market Cap: $125,000
💧 Liquidity: $45,000
📊 Volume 24h: $285,000

🧠 AI Analysis:
Quality: B (78/100)
Timing: A (82/100)
Confidence: 80%
Size: HALF

📝 Reasoning:
"Token shows genuine accumulation with growing holders
and increasing volume. Price compressing below resistance
with 3 higher lows. R/R favorable at 2.5:1."

⚠️ Risks:
- Moderate social presence
- Top 10 holders at 35%
```

---

## 7. FINAL BUILD PLAN

### Step-by-Step with Dependencies

```
Week 1: Core Build
═══════════════════

Day 1: Foundation
─────────────────
□ Set up Anthropic API key (environment variable)
□ Build ai_prompt_templates.py (system prompt + prompt builders)
□ Build ai_decision_agent.py (LLM call + response parsing)
□ Unit test: send sample data packet → get valid JSON response
Dependencies: API key only

Day 2: Data Layer
─────────────────
□ Build ai_data_collector.py (parallel data fetching)
□ Wire into existing ChartAnalyzer, social, holder modules
□ Build historical context query (similar tokens from DB)
□ Unit test: given token address → complete data packet in <5s
Dependencies: Day 1 (needs agent to validate packet format)

Day 3: Database + Logging
─────────────────────────
□ Add 3 new tables to models.py (ai_decisions, ai_wait_queue, ai_system_metrics)
□ Build ai_decision_logger.py (write decisions, update outcomes)
□ Build outcome tracker background task
□ Unit test: log decision → read from DB → verify all fields
Dependencies: None (independent)

Day 4: WAIT Queue
─────────────────
□ Build wait_queue_manager.py (add, check triggers, expire, evict)
□ Implement 5 trigger types with numeric checks
□ Implement priority scoring and eviction logic
□ Unit test: add 20 tokens → verify only 15 kept → verify eviction priority
Dependencies: Day 3 (needs DB tables)

Day 5: Integration
──────────────────
□ Modify start_bot.py main loop (add USE_AI_AGENT toggle)
□ Wire: discovery → security → ai_data_collector → ai_decision_agent → signal
□ Wire: WAIT queue check into main loop cycle
□ Wire: re-evaluation flow (trigger → fresh data → AI → decision)
□ Update Telegram signal format
Dependencies: Days 1-4

Day 6-7: Shadow Mode
─────────────────────
□ Build shadow mode wrapper (run AI alongside current pipeline)
□ Log both decisions for every token
□ Build comparison report: AI vs pipeline agreement/disagreement
□ Deploy with USE_AI_AGENT=false (shadow only)
Dependencies: Day 5


Week 2: Validation
══════════════════

Day 8-10: Shadow Data Collection
─────────────────────────────────
□ Bot runs in production with both systems
□ Collect 3-5 days of parallel decisions
□ Manual review of 20+ AI decisions
Dependencies: Shadow mode running

Day 11-12: Analysis + Tuning
─────────────────────────────
□ Compare: AI BUY vs Pipeline BUY (agreement rate)
□ Compare: AI SKIP vs Pipeline BUY (where AI would've saved us)
□ Compare: AI BUY vs Pipeline SKIP (where AI sees opportunities pipeline missed)
□ Tune prompt based on findings
□ Version prompt to v1.1 if changed
Dependencies: Shadow data


Week 3: Cutover
═══════════════

Day 13: Gradual Enable
───────────────────────
□ Set USE_AI_AGENT=true
□ Monitor first 24 hours closely
□ Track: latency, cost, decisions, signal quality
Dependencies: Validation complete

Day 14-15: Full Operation
─────────────────────────
□ AI is primary decision maker
□ Old pipeline is dormant fallback
□ Monitor win rate, WAIT conversions, cost
□ Adjust confidence threshold if needed (70 → 75 or 65)
Dependencies: Day 13 stable
```

### Testing Each Part

| Component | Test Method |
|-----------|-----------|
| `ai_prompt_templates.py` | Manual: read prompt, verify clarity and completeness |
| `ai_decision_agent.py` | Send 5 sample data packets → verify valid JSON responses + reasonable decisions |
| `ai_data_collector.py` | Give 3 live token addresses → verify complete packets in <5s |
| `wait_queue_manager.py` | Simulate: add 20 tokens, fire triggers, check eviction, verify limits |
| `ai_decision_logger.py` | Write 10 decisions → query DB → verify all fields populated |
| Shadow mode | Run 24h → compare AI vs pipeline on 50+ tokens |
| Full system | Track first 20 AI BUY signals → compare win rate to last 20 pipeline signals |

### Rollback Plan

If something goes wrong at any point:

```
Set USE_AI_AGENT=false → bot instantly reverts to current pipeline
```

Zero downtime. Zero data loss. The toggle makes this completely safe.

---

## WHAT'S LEFT BEFORE WE CODE

**Nothing.** This spec covers:

- Database: schema defined, queries written ✓
- Modules: 5 new files, each with clear I/O ✓
- AI calls: provider, model, cost, throttling ✓
- WAIT system: storage, triggers, limits, expiry ✓
- Latency: measured current, projected new, staleness guard ✓
- Replacement: toggle-based, clean cutover, reporting updated ✓
- Build plan: day-by-day, dependencies mapped, tests defined ✓

The one thing you need to provide before Day 1:

**An Anthropic API key** (or OpenAI — your preference). I'll set it up as an environment variable using the secrets manager.

Ready to start building when you give the go.

Best,
System Architect
