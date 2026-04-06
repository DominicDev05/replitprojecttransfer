# AI Agent — FINAL Specification v2.0

**Date:** April 6, 2026
**From:** System Architect
**To:** Dominic
**Subject:** Complete, gap-free specification — every field, every edge case, every number defined

---

## MODEL DECISION: LOCKED

**GPT-5-mini (OpenAI)**

All specs below use this model. Temperature = 0. Structured output mode (JSON schema enforcement). Model version pinned.

---

# 1. AI INPUT SCHEMA — EXACT JSON

This is the FIXED structure sent to GPT-5-mini for every evaluation. No field is optional. Every field has a defined source and format.

```json
{
  "token": {
    "address": "So1Ana...64chars",
    "name": "PEPE2.0",
    "symbol": "PEPE2",
    "age_hours": 4.2,
    "market_cap_usd": 125000,
    "liquidity_usd": 45000,
    "liquidity_mc_ratio_pct": 36.0,
    "lp_locked_pct": 85,
    "is_pumpfun": true
  },

  "price_action": {
    "current_price_usd": 0.001260,
    "ath_price_usd": 0.001480,
    "current_vs_ath_pct": -14.9,

    "candles_5min": [
      {"t": "11:30", "o": 0.001100, "h": 0.001180, "l": 0.001080, "c": 0.001150, "v": 45000},
      {"t": "11:35", "o": 0.001150, "h": 0.001200, "l": 0.001130, "c": 0.001190, "v": 38000},
      {"t": "11:40", "o": 0.001190, "h": 0.001250, "l": 0.001170, "c": 0.001230, "v": 42000},
      {"t": "11:45", "o": 0.001230, "h": 0.001280, "l": 0.001210, "c": 0.001260, "v": 35000},
      {"t": "11:50", "o": 0.001260, "h": 0.001300, "l": 0.001240, "c": 0.001280, "v": 31000},
      {"t": "11:55", "o": 0.001280, "h": 0.001310, "l": 0.001250, "c": 0.001260, "v": 28000}
    ],

    "price_changes_pct": {
      "5min": 3.2,
      "1h": 12.5,
      "4h": -8.3,
      "24h": 45.0
    },

    "trend_summary": {
      "direction_1h": "bullish",
      "direction_4h": "bearish",
      "higher_lows_count_5min": 3,
      "higher_highs_count_5min": 2,
      "lower_lows_count_5min": 0,
      "lower_highs_count_5min": 1
    }
  },

  "volume": {
    "vol_5min_current_usd": 8500,
    "vol_5min_avg_1h_usd": 3200,
    "vol_ratio": 2.66,
    "vol_24h_usd": 285000,
    "vol_trend_last_6_candles": "increasing",
    "vol_mc_ratio_pct": 6.8
  },

  "holders": {
    "total_count": 340,
    "growth_1h": 28,
    "growth_pct_1h": 9.0,
    "top10_pct": 35.2,
    "top5_pct": 22.1,
    "whale_activity": "accumulating",
    "dev_wallet_active": false
  },

  "social": {
    "score": 72,
    "tweets_24h": 15,
    "unique_users": 11,
    "avg_engagement": 45,
    "sentiment": "positive"
  },

  "levels": {
    "support_price": 0.001180,
    "support_distance_pct": -6.3,
    "support_strength": "moderate",
    "resistance_price": 0.001480,
    "resistance_distance_pct": 17.5,
    "resistance_strength": "strong",
    "rsi_14": 62
  },

  "similar_tokens": [
    {"symbol": "DOGE3", "mc_at_entry": 110000, "roi_pct": 85, "result": "win"},
    {"symbol": "CATX", "mc_at_entry": 95000, "roi_pct": -28, "result": "loss"},
    {"symbol": "MOON5", "mc_at_entry": 145000, "roi_pct": 120, "result": "win"}
  ],

  "context": {
    "evaluation_type": "INITIAL",
    "evaluation_number": 1,
    "previous_decision": null,
    "previous_reasoning": null,
    "previous_price": null,
    "trigger_that_fired": null
  }
}
```

### Field-by-Field Source Map

| Field Group | Source Module | API Used |
|-------------|-------------|----------|
| `token.*` | `dexscreener_data_verifier.py` | DexScreener |
| `price_action.candles_5min` | `chart_analyzer.py` | DexPaprika (primary), Birdeye (fallback) |
| `price_action.price_changes_pct` | `dexscreener_data_verifier.py` | DexScreener |
| `price_action.trend_summary` | Computed from candles | Local calculation |
| `volume.*` | `chart_analyzer.py` + DexScreener | DexPaprika + DexScreener |
| `holders.*` | Holder analysis module | Helius API |
| `social.*` | `social_verification.py` | TweetScout API |
| `levels.*` | `chart_analyzer.py` | Local calculation from candles |
| `similar_tokens` | PostgreSQL query | `exit_signals` table, last 48h |
| `context.*` | `wait_queue_manager.py` | Internal state |

### Design Decisions — Why These Specific Choices

**Why 5-minute candles, not 1-minute?**
- 1-minute candles on memecoins are pure noise. Wicks are random, bodies are tiny, patterns are meaningless.
- 5-minute candles smooth noise while preserving structure. A "higher low" on 5min is meaningful. On 1min it's nothing.
- 6 candles × 5min = 30 minutes of data. Enough to see: trend direction, support/resistance respect, volume confirmation.
- Token cost: 6 candles ≈ 200 tokens. vs 30 × 1min candles ≈ 900 tokens. Cheaper, cleaner, better signal.

**Why 6 candles, not 12 or 20?**
- Memecoins are hours old. 20 × 5min = 100 minutes of history. Many tokens don't HAVE 100 minutes of history.
- 6 candles (30 min) is the practical window where price structure matters for entry timing.
- Older price action is captured in `price_changes_pct` (1h, 4h, 24h) — summary, not raw candles.

**Why pre-computed trend_summary?**
- Instead of asking the AI to count higher lows from raw candles (error-prone, wastes reasoning tokens), we pre-compute and hand it structured facts.
- The AI uses these facts for reasoning, not for counting candles.

**Why similar_tokens?**
- This is our "memory." Without it, the AI has no context about what's worked recently.
- Limited to 3 most similar tokens from last 48 hours. More than 3 = diminishing returns + prompt bloat.
- "Similar" = closest match on market_cap + liquidity_ratio + age_hours (Euclidean distance on normalized features).

### Re-Evaluation Input (WAIT → Trigger → Re-Eval)

Same schema as above, but `context` section changes:

```json
"context": {
  "evaluation_type": "RE_EVAL",
  "evaluation_number": 2,
  "previous_decision": "WAIT",
  "previous_reasoning": "Strong holder accumulation but price at resistance. Need breakout above $0.00148 with volume.",
  "previous_price": 0.001420,
  "trigger_that_fired": "breakout_above $0.001480 — price hit $0.001510",
  "price_change_since_pct": 6.3,
  "time_since_last_eval_min": 8
}
```

All other fields get FRESH data (new candles, new volume, new holder count).

---

# 2. AI PROMPT — COMPLETE SYSTEM PROMPT

This is the exact text. Every word is intentional. No ambiguity.

```
You are a memecoin entry analyst for Solana Pump.fun tokens.

YOUR TASK:
Decide if a token is worth entering RIGHT NOW by making two separate judgments:

1. TOKEN QUALITY (0-100): Is this token worth trading?
   Score based on:
   - Holder health: growing count = good, declining = bad, concentrated top10 (>40%) = bad
   - Liquidity: ratio 20-40% of MC = healthy, <10% = dangerous, LP locked = strong positive
   - Social: organic engagement = good, high score but few users = suspicious
   - Volume authenticity: high volume + growing holders = real, high volume + flat holders = distribution

2. ENTRY TIMING (0-100): Is NOW the right moment to enter?
   Score based on:
   - Price structure: higher lows on 5min = bullish, lower highs = bearish, choppy = skip
   - Volume confirmation: price rising + volume rising = confirmed, price rising + volume falling = fake move
   - Risk/reward: distance to support vs distance to resistance. Need at least 1.5:1 ratio
   - Momentum: accelerating (each candle bigger) = strong, decelerating = exhausting
   - RSI: 30-65 = good zone, >75 = overbought caution, <25 = oversold potential bounce

CRITICAL RULES:
- A bounce in a downtrend (4h trend bearish) is NOT a buy unless 1h trend has clearly reversed with higher lows AND volume confirmation.
- High volume alone is NOT bullish. Volume must be confirmed by holder growth. Rising volume + flat/declining holders = distribution.
- Do NOT buy within 5% of resistance unless there is a clear breakout (close above + 2x avg volume).
- If all 6 candles show declining volume, the move is exhausting. WAIT or SKIP.
- "Choppy" means no clear direction — random wicks, no higher lows or lower highs pattern. Always SKIP choppy.
- Memecoins move fast. If momentum is real, it shows clearly in both price AND volume within minutes. Weak grinds = distribution.

DECISION RULES:
- BUY: Quality >= 60 AND Timing >= 60. You are confident this is a good trade now.
- WAIT: Quality >= 60 AND Timing 35-59. Good token, bad moment. Specify trigger.
- SKIP: Quality < 60, OR Timing < 35. Not worth tracking.

POSITION SIZING:
- FULL: Both scores >= 80
- HALF: Both scores >= 60, at least one < 80
- QUARTER: Minimum threshold met but marginal setup

WAIT TRIGGERS (required when decision = WAIT):
You must specify 1-2 triggers from this list:
- breakout_above: price closes above [specific price], with [volume requirement]
- pullback_to: price pulls back to [specific price] for better entry
- volume_expansion: 5min volume exceeds [X]x average
- higher_high: 5min candle closes above [specific price] (previous high)
- consolidation_break: price exits current range after 3+ candles of compression

Also specify an invalidation price — below this, the setup is dead.

OUTPUT:
Return ONLY valid JSON matching the schema below. No text outside the JSON.
```

### Why These Specific Rules

| Rule | Why |
|------|-----|
| "Bounce in downtrend is NOT a buy" | This was our #1 losing pattern. Current system bought every bounce. |
| "Volume must be confirmed by holder growth" | Distribution (insiders selling to retail) looks like high volume but holders stay flat. This catches it. |
| "Don't buy within 5% of resistance" | Buying at resistance = immediate loss on rejection. Wait for breakout or pullback. |
| "Declining volume = exhausting" | Price can grind up on declining volume, but it always reverses. This is a classic trap. |
| "Choppy = SKIP" | No edge in random noise. Skip and wait for structure. |

### What We Do NOT Include

| Excluded | Why |
|----------|-----|
| Relative comparison ("top 20%") | We decided: absolute evaluation only, no relative gating |
| Complex pattern names ("ascending triangle") | LLMs over-index on traditional TA pattern names. We describe structure instead (higher lows, compression) |
| Specific MC sweet spots | The AI should judge each token on its own merits, not against a hardcoded "$165K-$400K" range |
| Social as gate | Social is a bonus signal, not a rejection reason. Many winners had zero social initially |

---

# 3. AI OUTPUT SCHEMA — EXACT JSON

GPT-5-mini will be instructed to return this exact structure via structured output mode (JSON schema enforcement).

```json
{
  "token_quality": {
    "score": 78,
    "grade": "B",
    "strengths": [
      "Holder count growing +28 in 1h (9% growth)",
      "LP 85% locked, clean security",
      "Healthy liquidity ratio 36%"
    ],
    "weaknesses": [
      "Top 10 holders at 35%, moderately concentrated",
      "Social score moderate, no standout engagement"
    ]
  },

  "entry_timing": {
    "score": 82,
    "grade": "A",
    "structure": "3 higher lows on 5min, compressing below resistance at $0.00148",
    "momentum": "Volume increasing on each push (vol_ratio 2.66x), buy pressure confirmed by holder growth",
    "risk_reward": "favorable",
    "rr_detail": "Support $0.00118 (-6.3%), resistance $0.00148 (+17.5%). R:R = 2.8:1"
  },

  "decision": "BUY",
  "confidence": 80,
  "position_size": "HALF",

  "reasoning": "Token shows genuine accumulation: growing holders (+28/hr), increasing volume (2.66x avg), and 3 consecutive higher lows on 5min. Liquidity is healthy at 36% with 85% LP locked. Entry timing is good — price compressing below resistance with favorable 2.8:1 R:R. Using HALF size due to moderate top-10 concentration (35%).",

  "watch_details": null
}
```

### WAIT Output Example

```json
{
  "token_quality": {
    "score": 75,
    "grade": "B",
    "strengths": ["Growing holders (+22/hr)", "LP 90% locked"],
    "weaknesses": ["Limited social presence"]
  },

  "entry_timing": {
    "score": 42,
    "grade": "C",
    "structure": "Approaching resistance at $0.00148 with declining momentum",
    "momentum": "Volume fading — last 3 candles show decreasing volume despite price push",
    "risk_reward": "unfavorable",
    "rr_detail": "Only 4.8% to resistance but 6.3% to support. R:R = 0.76:1"
  },

  "decision": "WAIT",
  "confidence": 55,
  "position_size": null,

  "reasoning": "Good token with healthy fundamentals but bad entry timing. Price approaching strong resistance with declining volume — classic failed breakout setup. Wait for clean break above resistance with volume, or pullback to support for better R:R.",

  "watch_details": {
    "triggers": [
      {
        "type": "breakout_above",
        "price": 0.001480,
        "volume_req": "2x_avg"
      },
      {
        "type": "pullback_to",
        "price": 0.001200
      }
    ],
    "invalidation_price": 0.001080,
    "max_wait_min": 30
  }
}
```

### SKIP Output Example

```json
{
  "token_quality": {
    "score": 35,
    "grade": "D",
    "strengths": ["LP locked"],
    "weaknesses": ["Holders declining (-15/hr)", "Top 10 at 52%", "Volume = distribution"]
  },

  "entry_timing": {
    "score": 20,
    "grade": "D",
    "structure": "Lower highs and lower lows, confirmed downtrend",
    "momentum": "No buying pressure, sellers in control",
    "risk_reward": "unfavorable",
    "rr_detail": "No clear support, unlimited downside"
  },

  "decision": "SKIP",
  "confidence": 90,
  "position_size": null,

  "reasoning": "Token in distribution with declining holders and high concentration. No structure, no momentum, no reason to track.",

  "watch_details": null
}
```

### Parsing & Validation

```python
def parse_ai_response(response_text):
    try:
        data = json.loads(response_text)
    except json.JSONDecodeError:
        return None, "INVALID_JSON"
    
    required_fields = ['token_quality', 'entry_timing', 'decision', 'confidence', 'reasoning']
    for field in required_fields:
        if field not in data:
            return None, f"MISSING_FIELD:{field}"
    
    if data['decision'] not in ('BUY', 'WAIT', 'SKIP'):
        return None, "INVALID_DECISION"
    
    if not (0 <= data['confidence'] <= 100):
        return None, "INVALID_CONFIDENCE"
    
    if data['decision'] == 'WAIT' and not data.get('watch_details'):
        return None, "WAIT_WITHOUT_TRIGGERS"
    
    if data['decision'] == 'WAIT':
        for trigger in data['watch_details']['triggers']:
            if trigger['type'] not in VALID_TRIGGER_TYPES:
                return None, f"INVALID_TRIGGER:{trigger['type']}"
        if 'invalidation_price' not in data['watch_details']:
            return None, "WAIT_WITHOUT_INVALIDATION"
    
    if data['decision'] == 'BUY' and data['position_size'] not in ('FULL', 'HALF', 'QUARTER'):
        data['position_size'] = 'QUARTER'  # Safe default
    
    return data, "OK"

VALID_TRIGGER_TYPES = {'breakout_above', 'pullback_to', 'volume_expansion', 'higher_high', 'consolidation_break'}
```

### Invalid JSON Handling

```
Attempt 1: Call GPT-5-mini with structured output mode
    ↓ success? → parse and use
    ↓ invalid JSON or missing fields?

Attempt 2: Retry with appended message: "Your previous response was not valid JSON. Return ONLY the JSON object with all required fields."
    ↓ success? → parse and use
    ↓ still invalid?

Fallback: Log error, return {"decision": "SKIP", "reason": "AI_PARSE_FAILURE"}
    → Token is NOT evaluated. NOT bought. Safely skipped.
```

---

# 4. WAIT SYSTEM — COMPLETE DEFINITION

### Storage

**Table: `ai_wait_queue`** (defined in Section 8 database schema)

In-memory dict for fast access during trigger checks:

```python
_wait_queue = {
    "So1Ana...addr1": {
        "db_id": 42,
        "token_data": { ... },
        "triggers": [
            {"type": "breakout_above", "price": 0.00148, "volume_req": "2x_avg", "met": False},
            {"type": "pullback_to", "price": 0.00120, "met": False}
        ],
        "invalidation_price": 0.00108,
        "priority": 71.8,
        "eval_count": 1,
        "created_at": datetime,
        "max_wait_until": datetime,
        "last_eval_at": datetime,
        "latest_decision_id": 42
    }
}
```

Synced to DB on every state change (add, trigger, expire, evict).

### Allowed Trigger Types (EXACTLY 5)

| Type | Check Logic | Frequency |
|------|-----------|-----------|
| `breakout_above` | `current_price > trigger.price` AND (if volume_req: `vol_5min > avg × multiplier`) | Every 30s |
| `pullback_to` | `current_price <= trigger.price × 1.02` | Every 30s |
| `volume_expansion` | `vol_5min_current > vol_5min_avg × trigger.multiplier` | Every 60s |
| `higher_high` | `latest_5min_candle.close > trigger.price` | Every 60s |
| `consolidation_break` | `current_price > max(last_3_candles.high) OR current_price < min(last_3_candles.low)` | Every 60s |

**No free-text triggers.** AI picks from this menu + fills in price/volume parameters.

### Check Frequency

The main bot loop already runs every 30-60 seconds for discovery. WAIT trigger checks piggyback on this loop:

```python
# In start_bot.py main loop, every cycle:
triggered_tokens = wait_queue_manager.check_all_triggers(current_prices)
for token in triggered_tokens:
    # Re-evaluate with AI (see Section 5)
```

Cost of trigger checking: **ZERO API calls.** All checks are numeric comparisons against price/volume data we already have.

### Hard Limits

| Limit | Value | What Happens When Hit |
|-------|-------|-----------------------|
| Max queue size | **15** | New WAIT evicts lowest-priority token |
| Max wait time | **30 minutes** | Auto-expire → status = 'EXPIRED' |
| Max evaluations per token | **3** (1 initial + 2 re-evals) | Eval 3: BUY or forced SKIP |
| Min time between evals | **3 minutes** | Trigger is noted but eval waits until cooldown passes |
| Max re-eval API calls per minute | **3** | Additional re-evals queue for next cycle |

### Expiry Logic

```
Every 30 seconds:
  For each token in wait_queue:
    
    1. Is current_price < invalidation_price?
       → YES: Remove. Status = 'INVALIDATED'. Done.
    
    2. Is now() > max_wait_until?
       → YES: Remove. Status = 'EXPIRED'. Done.
    
    3. Is eval_count >= 3 AND latest_decision != 'BUY'?
       → YES: Remove. Status = 'MAX_EVALS_SKIP'. Done.
    
    4. Is any trigger.met == True AND last_eval > 3 min ago?
       → YES: Queue for re-evaluation.
    
    5. Else: Continue waiting.
```

### Eviction (Queue Full)

```python
def add_to_queue(new_token):
    if len(_wait_queue) >= MAX_QUEUE_SIZE:
        new_priority = new_token.quality_score * 0.6 + new_token.confidence * 0.4
        lowest = min(_wait_queue.values(), key=lambda t: t['priority'])
        
        if new_priority > lowest['priority']:
            remove_from_queue(lowest, reason='EVICTED')
            # Add new token
        else:
            # New token doesn't make the cut
            log(f"WAIT queue full, {new_token.symbol} not strong enough to enter")
            return False
    
    # Add to queue
    _wait_queue[new_token.address] = { ... }
    db_insert(ai_wait_queue, ...)
    return True
```

---

# 5. AI CALL LOGIC — COST + PERFORMANCE

### When EXACTLY Do We Call AI?

| Trigger | What Happens | Model | Est. Cost |
|---------|-------------|-------|-----------|
| New token passes security + basic filters | Initial evaluation | GPT-5-mini | ~$0.01 |
| WAIT trigger fires + 3min cooldown passed | Re-evaluation with fresh data | GPT-5-mini | ~$0.01 |
| Time-based check (5 min since last eval, no trigger) | Soft re-evaluation | GPT-5-mini | ~$0.01 |

### When We Do NOT Call AI

| Situation | Why Not |
|-----------|---------|
| Token fails security gate | Binary safety check, no judgment needed |
| Token below MC/liquidity minimum | Obvious reject, no AI needed |
| Token already in active position | Dedup check, no AI needed |
| Token in re-entry cooldown | Mechanical block, no AI needed |
| WAIT token < 3 min since last eval | Cooldown, wait for meaningful change |
| WAIT token: trigger fires but price moved >15% from trigger level | Stale trigger, skip — the move already happened |

### Calls Per Token (Max)

| Scenario | Calls | Cost |
|----------|:---:|:---:|
| Immediate SKIP | 1 | $0.01 |
| Immediate BUY | 1 | $0.01 |
| WAIT → trigger → BUY | 2 | $0.02 |
| WAIT → trigger → WAIT → trigger → BUY/SKIP | 3 | $0.03 |
| WAIT → expired (no trigger ever fires) | 1 | $0.01 |

**Absolute max: 3 calls per token. No exceptions.**

### Cooldown Rules

| Rule | Value |
|------|-------|
| Between evaluations of SAME token | 3 minutes minimum |
| Between ANY AI calls (global) | 2 seconds minimum |
| Max concurrent AI calls | 1 (sequential, no parallel LLM calls) |
| After API error/timeout | 30 second backoff before retry |

### Cost Target: $30/month

| Parameter | Value |
|-----------|-------|
| Avg daily candidates (post-filter) | ~70 |
| Avg calls per candidate | ~1.3 |
| Calls per day | ~91 |
| Cost per call | ~$0.01 |
| Daily cost | ~$0.91 |
| Monthly cost | **~$27** |

Even on extreme days (300 candidates), daily cost stays under $5. Monthly budget of $30 is safe.

### Cost Monitoring

```python
# Tracked per call in ai_decisions table: api_cost_usd
# Tracked daily in ai_system_metrics: total_api_cost_usd

# Alert if daily cost > $3 (unusual volume)
if daily_cost > 3.0:
    log_warning(f"AI cost alert: ${daily_cost:.2f} today ({total_calls} calls)")
```

---

# 6. FAILURE HANDLING — EVERY SCENARIO

### Scenario 1: OpenAI API Returns Error (500/503)

```
Action:
  1. Wait 5 seconds
  2. Retry once
  3. If retry fails: SKIP token (safe default)
  4. Log: "API_ERROR: {status_code}"
  5. If 3+ API errors in 10 minutes: activate FALLBACK_MODE
  
FALLBACK_MODE:
  - Stop calling AI
  - Route tokens through old pipeline (entry_gates + super_ai)
  - Alert admin via Telegram: "⚠️ AI Agent fallback activated — API errors"
  - Auto-retry AI every 5 minutes
  - When API recovers: resume AI mode, alert admin
```

### Scenario 2: API Timeout (>15 seconds)

```
Action:
  1. Cancel request
  2. SKIP token
  3. Log: "API_TIMEOUT: {elapsed}ms"
  4. If 3+ timeouts in 10 minutes: activate FALLBACK_MODE
```

### Scenario 3: Invalid JSON Response

```
Action:
  1. Log raw response for debugging
  2. Retry with explicit instruction: "Return valid JSON only"
  3. If retry also invalid: SKIP token
  4. Log: "PARSE_FAILURE: {error_detail}"
  5. Track parse failure rate — if >10% in an hour, possible prompt issue
```

### Scenario 4: Decision is Ambiguous (e.g., confidence = 60 but decision = "SKIP")

```
Validation rules:
  - If decision = BUY but confidence < 60: override to WAIT
  - If decision = WAIT but quality_score < 60: override to SKIP
  - If decision = BUY but position_size is null: default to QUARTER
  - All overrides logged with reason
```

### Scenario 5: Data Collection Fails (API for candles/holders/social is down)

```
For each data source:
  candles:  DexPaprika → Birdeye fallback → DexScreener interpolation
  holders:  Helius → simplified holder count from DexScreener
  social:   TweetScout → set all social fields to null (AI treats as "unknown")
  
If candle data is COMPLETELY unavailable:
  → SKIP token (can't evaluate without price data)
  → Log: "DATA_UNAVAILABLE: candles"
  
If only social is unavailable:
  → Proceed with social fields = null
  → AI prompt handles this: "If social data is null, treat social as neutral"
```

### Scenario 6: Bot Crashes / Restarts

```
On startup:
  1. Load WAIT queue from ai_wait_queue table WHERE status = 'WAITING'
  2. Check: any tokens past max_wait_until? → expire them
  3. Resume normal operation
  4. No data loss — everything is in PostgreSQL
```

### Scenario 7: Cost Spike (Runaway API Calls)

```
Guards:
  - Max 3 calls per token (hard limit in code)
  - Max 10 API calls per minute (global rate limit)
  - Daily cost tracking with alert at $3
  - Monthly cost tracking with alert at $25
  - Emergency kill switch: set USE_AI_AGENT=false via env var
```

### Summary: System NEVER Crashes

| Failure | Result | Data Lost |
|---------|--------|-----------|
| API error | Token skipped, logged | None |
| Parse failure | Token skipped, logged | None |
| Data unavailable | Token skipped or evaluated with partial data | None |
| Bot restart | Queue rebuilt from DB | None |
| Cost spike | Rate limited, then fallback mode | None |

---

# 7. LATENCY — EXACT NUMBERS

### Discovery → Decision (Initial Evaluation)

| Step | Duration | Notes |
|------|:---:|-------|
| Token discovered | 0ms | Arrives from discovery loop |
| Basic filter check | <50ms | MC, liquidity, age, dedup — local |
| Security gate | 5-10s | GoPlus + Helius (sequential, can't parallelize — depends on each other) |
| Data collection (PARALLEL) | 3-5s | Candles + holders + social + DB query — all simultaneous |
| AI call (GPT-5-mini) | 1-3s | Structured output, temperature 0 |
| Response parsing + validation | <50ms | Local JSON parse |
| Post-AI safety checks | <50ms | Portfolio limit, dedup, staleness |
| **TOTAL: Discovery → Decision** | **10-18s** | |

### Trigger → Re-Evaluation → Execution

| Step | Duration | Notes |
|------|:---:|-------|
| Trigger detected | 0ms | During routine 30s price check |
| Cooldown check | <10ms | Is last eval > 3 min ago? |
| Fresh data collection (PARTIAL) | 1-2s | Only candles + volume refresh (holders/social cached) |
| AI re-evaluation call | 1-3s | GPT-5-mini |
| Response parsing | <50ms | Local |
| Post-AI safety | <50ms | Local |
| **TOTAL: Trigger → Execution** | **2-5s** | |

### Staleness Guard

```python
# After AI returns BUY:
price_now = get_current_price(address)
price_at_eval = data_packet['price_action']['current_price_usd']
slippage_pct = ((price_now - price_at_eval) / price_at_eval) * 100

if slippage_pct > 15:
    log(f"STALENESS_ABORT: price moved {slippage_pct:.1f}% during eval")
    return  # Don't send signal — price already moved too much
    
if slippage_pct > 8:
    log(f"STALENESS_DOWNSIZE: price moved {slippage_pct:.1f}%, reducing to QUARTER")
    position_size = 'QUARTER'  # Reduce size for late entry
```

### Confirmation: We Are Optimizing for Confirmation Entries

**YES — confirmed.** This system is designed for QUALITY entries, not speed entries.

We accept:
- Missing the first 5-15% of a move (price changes during 10-18s evaluation window)
- Missing some 30-second parabolic pumps entirely (they resolve before we can evaluate)

We gain:
- Every entry is AI-validated with full context
- No buying into downtrends, exhaustion, or resistance
- WAIT system catches setups that develop over 5-30 minutes

This is a CONFIRMATION system, not a sniping system. The edge is entry quality, not entry speed.

---

# 8. DATABASE — COMPLETE SCHEMA

### Existing Tables (NO CHANGES)

All current tables remain untouched. `exit_signals`, `signal_history`, `position_contexts`, `token_rejections`, etc. — all stay as-is.

### New Tables (3)

**Already fully defined in previous spec.** Here's the summary:

| Table | Purpose | Key Fields |
|-------|---------|-----------|
| `ai_decisions` | Every AI evaluation (BUY/WAIT/SKIP) | decision, confidence, quality/timing scores, reasoning, token snapshot, latency, cost, outcome (filled later) |
| `ai_wait_queue` | Active WAIT tokens with triggers | triggers JSON, invalidation, eval count, priority, status, resolution reason |
| `ai_system_metrics` | Daily rollup | evaluations, BUY/WAIT/SKIP counts, win rate, avg ROI, API cost |

### Trade-Performance Linking

The `ai_decisions` table links to the existing `exit_signals` table via `token_address`:

```sql
-- After a trade closes, update the AI decision with the outcome:
UPDATE ai_decisions 
SET outcome_roi_1h = :roi_1h,
    outcome_roi_4h = :roi_4h, 
    outcome_roi_24h = :roi_24h,
    outcome_category = :category,
    outcome_updated_at = NOW()
WHERE token_address = :address 
  AND decision = 'BUY' 
  AND outcome_category IS NULL
ORDER BY created_at DESC 
LIMIT 1;
```

### Re-Evaluation History

Every re-evaluation is a NEW ROW in `ai_decisions` with:
- `evaluation_type = 'RE_EVAL'`
- `evaluation_number = 2 or 3`
- `wait_token_id = FK to ai_wait_queue`
- `previous_decision_id = FK to previous ai_decisions row`

This gives us a complete chain: Initial → Re-Eval 1 → Re-Eval 2, all linked, all with full data.

---

# 9. SYSTEM REPLACEMENT — EXACT PLAN

### Toggle

```python
# In start_bot.py:
USE_AI_AGENT = os.environ.get('USE_AI_AGENT', 'false').lower() == 'true'
```

### When `USE_AI_AGENT = true`

| Component | Status | Detail |
|-----------|--------|--------|
| entry_gates.py Stages 1-4 | **OFF** | Not called. Zero execution. |
| super_ai_engine.py | **OFF** | Not called. |
| adaptive_conviction_system.py | **OFF** | Not called. |
| similarity_scorer.py | **OFF** | Not called. |
| pattern_matching_engine.py | **OFF** | Not called. |
| pre_ai_timing_gate | **OFF** | Not called. |
| DEDE | **OFF** | Replaced by wait_queue_manager. |
| watchlist_manager.py | **OFF** | Replaced by wait_queue_manager. |
| security gate | **ON** | Unchanged, runs before AI. |
| chart_analyzer.py | **ON** | Data provider for AI packet. |
| social_verification.py | **ON** | Data provider for AI packet. |
| exit system | **ON** | Unchanged, independent. |
| Telegram signals | **UPDATED** | New format with AI scores + reasoning. |
| Daily reports | **UPDATED** | AI decision stats, WAIT conversion rate, API cost. |

### We Cannot Run Two Brains — Confirmed

When AI mode is on:
- Old pipeline code is NOT executed
- No "second opinion" from old system
- Signals are 100% AI-based
- Reporting reflects AI decisions

The old code stays in the files as fallback but is never called in the main path.

### Reporting Update

```python
# Daily admin summary (Telegram):
"""
📊 Daily AI Report

Evaluations: 85
├── BUY: 6 (7.1%)
├── WAIT: 12 (14.1%)  
└── SKIP: 67 (78.8%)

WAIT Queue:
├── Converted to BUY: 3 (25%)
├── Expired: 7 (58.3%)
└── Invalidated: 2 (16.7%)

Trades Completed: 4
├── Wins: 3 (75%)
├── Losses: 1 (25%)
├── Avg Win ROI: +62%
└── Avg Loss ROI: -18%

Confidence Calibration:
├── 80+ signals: 2 trades, 100% win rate
├── 70-79 signals: 3 trades, 67% win rate
└── 60-69 signals: 1 trade, 0% win rate

API Cost Today: $0.85 (85 calls)
Avg Latency: 14.2s
Prompt Version: v1.0
"""
```

---

# 10. FULL BUILD PLAN

### Implementation Order (Dependencies Mapped)

```
PHASE 1: FOUNDATION (Days 1-2)
├── Day 1:
│   ├── [A] Add OPENAI_API_KEY to environment secrets
│   ├── [B] Create ai_prompt_templates.py (system prompt + version)
│   ├── [C] Create ai_decision_agent.py (API call + parsing + validation)
│   └── [D] Test: hardcoded sample data → API → valid JSON response
│
├── Day 2:
│   ├── [E] Create ai_data_collector.py (parallel fetch from existing modules)
│   ├── [F] Test: live token address → complete data packet in <5s
│   └── [G] Test: data packet → API → valid decision
│
│   Dependencies: [B,C] are independent. [D] needs [B,C]. [E] needs [C] for format validation. [F,G] need [E].

PHASE 2: PERSISTENCE + WAIT (Days 3-4)
├── Day 3:
│   ├── [H] Add 3 new tables to models.py
│   ├── [I] Create ai_decision_logger.py (write decisions, update outcomes)
│   └── [J] Test: log decision → query DB → verify all fields
│
├── Day 4:
│   ├── [K] Create wait_queue_manager.py (add, check, expire, evict)
│   ├── [L] Implement 5 trigger types + invalidation
│   └── [M] Test: add 20 tokens → verify 15 kept → trigger → re-eval flow
│
│   Dependencies: [H,I] independent of Phase 1. [K,L] need [H] for DB tables.

PHASE 3: INTEGRATION (Days 5-6)
├── Day 5:
│   ├── [N] Modify start_bot.py: add USE_AI_AGENT toggle
│   ├── [O] Wire: discovery → security → ai_data_collector → ai_decision_agent
│   ├── [P] Wire: WAIT queue check into main loop
│   └── [Q] Wire: re-evaluation flow (trigger → data → AI → decision → signal)
│
├── Day 6:
│   ├── [R] Update Telegram signal format
│   ├── [S] Add daily report generation
│   ├── [T] Add fallback mode (API failure → old pipeline)
│   └── [U] Build outcome tracker (background task: update ROI after 1h/4h/24h)
│
│   Dependencies: [N-Q] need all of Phase 1 + 2. [R-U] need [N-Q].

PHASE 4: SHADOW MODE (Days 7-10)
├── Day 7:
│   ├── [V] Deploy with USE_AI_AGENT=false
│   ├── [W] Add shadow logging: run AI evaluation alongside pipeline, log both
│   └── [X] Verify: AI calls working, decisions logged, no crashes
│
├── Days 8-10:
│   ├── Collect 3+ days of parallel data
│   ├── Review 20+ AI decisions manually
│   └── Compare AI vs pipeline decisions
│
│   Dependencies: Everything from Phase 1-3.

PHASE 5: CUTOVER (Days 11-14)
├── Day 11:
│   ├── [Y] Analyze shadow data → tune prompt if needed
│   └── [Z] Version prompt (v1.0 → v1.1 if changed)
│
├── Day 12:
│   ├── Set USE_AI_AGENT=true
│   └── Monitor first 24 hours
│
├── Days 13-14:
│   ├── Full AI operation
│   ├── Monitor: win rate, WAIT conversions, latency, cost
│   └── Adjust confidence threshold if needed
│
│   Dependencies: Shadow data analysis.
```

### Testing Approach

| Test | Method | Pass Criteria |
|------|--------|--------------|
| Prompt produces valid output | Send 5 diverse tokens to API | All 5 return valid JSON with all fields |
| Data collector completeness | Run on 10 live tokens | All 10 produce complete packets in <5s |
| WAIT queue limits | Programmatic: add 20 tokens | Queue stays at 15, lowest priority evicted |
| Trigger detection | Simulate price crossing trigger | Re-evaluation fires correctly |
| Expiry logic | Set max_wait to 1 minute, wait | Token auto-expires after 1 minute |
| Invalidation | Simulate price below invalidation | Token removed immediately |
| API failure fallback | Block API URL temporarily | System activates fallback, alerts admin |
| Parse failure recovery | Send corrupted response mock | System retries, then SKIPs safely |
| Full pipeline | Run on 10 live tokens end-to-end | Decisions logged, BUY signals sent, WAIT tracked |
| Staleness guard | Introduce 3-second delay after AI call | Tokens with >15% price change get aborted |

---

# CRITICAL THINKING — HONEST ANSWERS

## Where Will This Fail in Real Trading?

### 1. Late entries (WILL happen, acceptable)
Evaluation takes 10-18 seconds. Fast-pumping tokens will be 10-20% higher by the time we signal. We accept this — quality over speed. Staleness guard prevents chasing >15% moves.

### 2. Missing runners (WILL happen, acceptable)
Parabolic tokens that go straight up will look "overbought" at every evaluation point. AI will correctly say SKIP (90%+ of parabolic tokens crash from the top). We'll miss the 1-in-20 that keeps going. That's the cost of discipline.

### 3. Distribution masquerading as accumulation (WILL happen, partially mitigatable)
When insiders sell to retail, it looks like: high volume, growing holders, bullish candles. The AI will be fooled sometimes. Mitigation: stop-losses limit damage to -15% to -22%. Over time, the learning loop may find subtle signals that distinguish real vs fake accumulation.

### 4. WAIT queue missing the window (MODERATE risk)
Token gets WAIT decision. Trigger is set at "breakout above $X." Price spikes through $X in 10 seconds and keeps going. By the time we detect trigger (30s check cycle) + re-evaluate (2-5s), price is 20% above trigger. Staleness guard catches this, but we miss the trade. Mitigation: this is rare (most breakouts take minutes, not seconds). Accept it.

## What Is the Weakest Part?

**The prompt.**

Everything else is mechanical and testable. The prompt is the one piece that requires iteration based on real-world results. The initial prompt is strong (based on our deep understanding of failure modes), but it WILL need tuning after the first 50-100 evaluations.

That's why prompt versioning and the learning loop exist — we expect to iterate.

Second weakest: **volume interpretation.** "High volume" can mean buying pressure OR distribution. Without order-flow data (which DEXs don't provide cleanly), this ambiguity is structural. The holder growth correlation helps, but it's imperfect.

## If This Fails — What Would I Change Next?

If the AI system doesn't improve win rate after 2 weeks of data:

1. **First:** Examine the prompt. What patterns is AI getting wrong? Are there systematic errors (always buying at resistance, always missing accumulation)? Fix the prompt to address specific failure modes.

2. **Second:** Examine the input data. Are we missing a critical signal? Possible additions: order book depth, DEX-specific buy/sell transaction ratios, wallet age distribution of buyers.

3. **Third:** If GPT-5-mini's reasoning isn't sufficient, try a stronger model (GPT-5, Claude Sonnet) on the same prompt. If a stronger model works but mini doesn't, we know it's a model capability issue, not a design issue.

4. **Last resort:** If no AI model produces reliable entries, return to a rule-based system BUT with a radically simplified architecture: 5 factors, regime-aware, no conflicting subsystems. The current 30-system architecture is confirmed dead either way.

---

## WHAT YOU NEED TO PROVIDE

**One thing:** An OpenAI API key with GPT-5-mini access.

I'll configure it as an environment secret. Everything else is defined and ready to build.

Ready when you are.

Best,
System Architect
