# AI Agent System — Complete Technical Design

**Date:** April 6, 2026
**From:** System Architect
**To:** Dominic
**Subject:** Full Specification: AI Decision Agent with WAIT/Re-Evaluation Loop

---

## PREFACE

Dominic,

This is the full spec you asked for — not a concept doc, but an actual system design with every detail needed to build it. I've challenged every piece of this as I wrote it, and I'll call out where I disagree with parts of your proposal or where I see problems.

Let's get into it.

---

## TABLE OF CONTENTS

1. [AI Agent — Responsibilities & Boundaries](#1-ai-agent)
2. [Input Data Specification](#2-input-data-specification)
3. [Output Format — Exact Schema](#3-output-format)
4. [WAIT System Design](#4-wait-system-design)
5. [Re-Evaluation Logic](#5-re-evaluation-logic)
6. [Rules vs AI — The Boundary](#6-rules-vs-ai)
7. [Failure Modes — Breaking This System](#7-failure-modes)
8. [Implementation Plan](#8-implementation-plan)
9. [System Prompt — Full Draft](#9-system-prompt)
10. [Data Flow Diagram](#10-data-flow-diagram)

---

## 1. AI AGENT

### What the AI is responsible for (and ONLY this):

The AI agent answers ONE question per token:

**"Given everything I can see about this token RIGHT NOW — is this a good trade to enter?"**

It makes two explicit sub-judgments:

| Judgment | What It Answers |
|----------|----------------|
| **Token Quality** | Is this token worth trading at all? (Holder behavior, liquidity health, social authenticity, security profile) |
| **Entry Timing** | Is NOW the right moment? (Price structure, momentum, volume confirmation, risk/reward from current price) |

### What the AI is NOT responsible for:

| NOT the AI's job | Who handles it |
|-----------------|---------------|
| Is this token a scam? | Security gate (rules) |
| Does it meet minimum MC/liquidity? | Basic filters (rules) |
| How much to allocate? | Position sizing rules |
| When to sell? | Exit system (separate) |
| Are we overexposed? | Portfolio rules |

### Why this is "real AI" and not hidden rules:

The current SuperAIEngine computes: `confidence = base + social_bonus + liquidity_adj + pattern_match - security_penalty` then checks `if confidence >= 40 AND conviction >= 9: BUY`. That's arithmetic on weighted scores — rules with extra steps.

The new system sends raw data to an LLM and asks it to REASON about whether this is a good trade. The LLM can weigh factors contextually — a declining volume trend means something different in a 2-hour-old token vs a 12-hour-old token. Rules can't do that without an exponentially growing if/else tree. An LLM can.

### Model Choice:

| Option | Speed | Cost/call | Reasoning Quality | Recommendation |
|--------|-------|-----------|------------------|---------------|
| GPT-4o | ~2s | ~$0.02 | Strong | Good default |
| GPT-4o-mini | ~1s | ~$0.003 | Moderate | Pre-screen option |
| Claude 3.5 Sonnet | ~2-3s | ~$0.02 | Excellent at structured analysis | Best for this use case |
| Claude 3.5 Haiku | ~1s | ~$0.003 | Good | Fast alternative |

**My pick:** Claude 3.5 Sonnet for primary evaluation, Haiku for WAIT re-evaluations (cheaper, faster, sufficient for "has the situation changed?" checks).

---

## 2. INPUT DATA SPECIFICATION

Every AI evaluation receives a structured JSON data packet. This is assembled from our EXISTING data infrastructure — no new APIs needed.

### 2.1 Token Identity & Basics

```json
{
  "token": {
    "address": "So1Ana...TokenAddr",
    "name": "PEPE2.0",
    "symbol": "PEPE2",
    "age_hours": 4.2,
    "market_cap_usd": 125000,
    "liquidity_usd": 45000,
    "liquidity_mc_ratio": 0.36,
    "lp_locked_pct": 85
  }
}
```

**Source:** Solana Tracker (discovery) + DexScreener (correction via `dexscreener_data_verifier.py`)

### 2.2 Price Action (Candle Data)

```json
{
  "price_action": {
    "current_price": 0.00126,
    "ath_price": 0.00148,
    "current_vs_ath_pct": -14.9,

    "candles_1min_last_30": [
      {"t": "12:00", "o": 0.00123, "h": 0.00128, "l": 0.00121, "c": 0.00126, "v": 15000},
      {"t": "12:01", "o": 0.00126, "h": 0.00130, "l": 0.00124, "c": 0.00129, "v": 18000}
    ],

    "candles_5min_last_12": [
      {"t": "11:00", "o": 0.00110, "h": 0.00118, "l": 0.00108, "c": 0.00115, "v": 45000}
    ],

    "price_change": {
      "5min": 3.2,
      "1h": 12.5,
      "4h": -8.3,
      "24h": 45.0
    }
  }
}
```

**Source:** ChartAnalyzer → DexPaprika (primary), Birdeye (fallback)

**Why both 1min and 5min:** 1-minute candles show micro-structure (entry precision). 5-minute candles show the macro trend (is this actually going up or just bouncing?). Sending only 1min risks the AI seeing noise; sending only 5min loses entry precision.

**Why 30 candles (not 60):** Token context costs. 60 candles = ~3000 tokens of prompt space. 30 candles provides 30 minutes of 1-minute data — enough to see structure, support/resistance, and momentum. If the AI needs more context, the price_change fields cover 1h/4h/24h.

### 2.3 Volume Profile

```json
{
  "volume": {
    "volume_5min_current": 8500,
    "volume_5min_avg_1h": 3200,
    "volume_ratio": 2.66,
    "volume_24h": 285000,
    "volume_trend_last_6_candles": "increasing",
    "buy_sell_ratio": 1.4
  }
}
```

**Source:** DexScreener (volume), ChartAnalyzer (trend calculation)

### 2.4 Holder Data

```json
{
  "holders": {
    "total_count": 340,
    "top10_concentration_pct": 35.2,
    "top5_concentration_pct": 22.1,
    "holder_growth_1h": 28,
    "whale_activity": "accumulating",
    "dev_wallet_status": "inactive"
  }
}
```

**Source:** Helius API (on-chain), holder analysis module

### 2.5 Social Data

```json
{
  "social": {
    "score": 72,
    "tweet_count_24h": 15,
    "unique_users": 11,
    "avg_engagement": 45,
    "sentiment": "positive",
    "has_influencer_mention": false
  }
}
```

**Source:** TweetScout API

### 2.6 Technical Context (Pre-Computed)

```json
{
  "technical": {
    "trend_direction": "bullish",
    "rsi_14": 62,
    "support_level": 0.00118,
    "resistance_level": 0.00148,
    "distance_to_support_pct": 6.8,
    "distance_to_resistance_pct": 17.5,
    "support_strength": "moderate",
    "resistance_strength": "strong"
  }
}
```

**Source:** ChartAnalyzer (we keep this calculation — it's data enrichment, not a decision)

### 2.7 Historical Context

```json
{
  "history": {
    "similar_tokens_48h": [
      {"name": "DOGE3", "mc_at_signal": 110000, "outcome_roi": 85, "result": "winner"},
      {"name": "CATX", "mc_at_signal": 95000, "outcome_roi": -28, "result": "loser"},
      {"name": "MOON5", "mc_at_signal": 145000, "outcome_roi": 120, "result": "winner"}
    ],
    "win_rate_similar_profile": 0.62,
    "avg_roi_similar_profile": 42
  }
}
```

**Source:** PostgreSQL database (existing `signal_performance` / `token_performance` tables)

### 2.8 WAIT Context (Only for re-evaluations)

```json
{
  "previous_evaluation": {
    "decision": "WAIT",
    "timestamp": "2026-04-06T12:15:00Z",
    "trigger_condition": "breakout_above_resistance",
    "trigger_price": 0.00148,
    "previous_confidence": 55,
    "previous_reasoning": "Strong holder accumulation but price approaching resistance at $0.00148 without volume confirmation. Need breakout or pullback to support.",
    "evaluation_number": 2,
    "price_at_previous_eval": 0.00142,
    "price_change_since": -2.1
  }
}
```

**Source:** WAIT queue (new component — see section 4)

---

## 3. OUTPUT FORMAT

### Exact JSON schema the AI must return:

```json
{
  "token_quality": {
    "score": 78,
    "grade": "B",
    "strengths": [
      "Growing holder base (+28 in 1h)",
      "Clean security profile, LP 85% locked",
      "Healthy liquidity ratio (36%)"
    ],
    "weaknesses": [
      "Social presence moderate, no influencer traction yet",
      "Top 10 holders own 35% (slightly concentrated)"
    ]
  },

  "entry_timing": {
    "score": 82,
    "grade": "A",
    "structure": "3 consecutive higher lows on 5min, price compressing below resistance",
    "momentum": "Volume increasing on each push higher, buy/sell ratio 1.4x bullish",
    "risk_reward": "favorable",
    "risk_reward_detail": "Support at $0.00118 (6.8% below), resistance at $0.00148 (17.5% above). Risk/reward ~2.5:1"
  },

  "decision": "BUY",
  "confidence": 80,
  "position_size": "HALF",

  "reasoning": "Token shows genuine accumulation with growing holders and increasing volume. Price structure is bullish with 3 higher lows compressing below resistance. Volume confirms direction. R/R is favorable at 2.5:1. Only concern is moderate social presence — using HALF size instead of FULL.",

  "watch_details": null
}
```

### When decision is WAIT:

```json
{
  "token_quality": {
    "score": 75,
    "grade": "B",
    "strengths": ["..."],
    "weaknesses": ["..."]
  },

  "entry_timing": {
    "score": 40,
    "grade": "C",
    "structure": "Approaching resistance at $0.00148 with declining momentum",
    "momentum": "Volume fading on last 3 candles despite price pushing higher",
    "risk_reward": "unfavorable",
    "risk_reward_detail": "Buying here puts stop at $0.00118 (-6.8%) with only $0.00148 (+4.8%) before major resistance. R/R ~0.7:1."
  },

  "decision": "WAIT",
  "confidence": 55,
  "position_size": null,

  "reasoning": "Good token but bad timing. Price approaching strong resistance with declining volume — classic failed breakout setup. Wait for either a clean breakout above $0.00148 with 2x volume or a pullback to $0.00118 support.",

  "watch_details": {
    "trigger_type": "PRICE_LEVEL",
    "trigger_conditions": [
      {
        "type": "breakout_above",
        "price": 0.00148,
        "volume_requirement": "2x_average",
        "description": "Clean breakout above resistance with volume confirmation"
      },
      {
        "type": "pullback_to",
        "price": 0.00120,
        "description": "Pullback to support zone for better R/R entry"
      }
    ],
    "max_wait_minutes": 30,
    "invalidation": {
      "type": "price_below",
      "price": 0.00108,
      "description": "Break below previous swing low invalidates setup"
    }
  }
}
```

### When decision is SKIP:

```json
{
  "token_quality": {
    "score": 35,
    "grade": "D",
    "strengths": ["LP locked at 90%"],
    "weaknesses": [
      "Declining holder count (-15 in 1h)",
      "Top 10 holders own 52%",
      "Volume is distribution (selling into bids)"
    ]
  },

  "entry_timing": {
    "score": 20,
    "grade": "D",
    "structure": "Consistent lower highs and lower lows",
    "momentum": "No buying pressure, volume declining",
    "risk_reward": "unfavorable"
  },

  "decision": "SKIP",
  "confidence": 88,
  "position_size": null,

  "reasoning": "Token is in distribution with declining holders, high concentration, and no momentum. Not worth monitoring.",

  "watch_details": null
}
```

---

## 4. WAIT SYSTEM DESIGN

### 4.1 Storage

WAIT tokens are stored in an in-memory dictionary with disk persistence:

```python
wait_queue = {
    "So1Ana...TokenAddr": {
        "token_data": { ... },
        "ai_evaluation": { ... },
        "trigger_conditions": [
            {
                "type": "breakout_above",
                "price": 0.00148,
                "volume_requirement": "2x_average",
                "met": False
            },
            {
                "type": "pullback_to",
                "price": 0.00120,
                "met": False
            }
        ],
        "invalidation": {
            "type": "price_below",
            "price": 0.00108,
            "met": False
        },
        "created_at": "2026-04-06T12:15:00Z",
        "max_wait_until": "2026-04-06T12:45:00Z",
        "evaluation_count": 1,
        "last_evaluation_at": "2026-04-06T12:15:00Z",
        "price_at_creation": 0.00142,
        "priority": "HIGH"
    }
}
```

### 4.2 Trigger Tracking

The system monitors WAIT tokens with a lightweight price/volume check every 30-60 seconds. This is NOT an AI call — it's a simple numeric comparison:

```python
def check_wait_triggers(token_address, current_price, current_volume_5min, avg_volume):
    entry = wait_queue[token_address]

    for condition in entry["trigger_conditions"]:
        if condition["type"] == "breakout_above":
            if current_price > condition["price"]:
                if condition.get("volume_requirement") == "2x_average":
                    if current_volume_5min > avg_volume * 2:
                        condition["met"] = True
                else:
                    condition["met"] = True

        elif condition["type"] == "pullback_to":
            if current_price <= condition["price"] * 1.02:
                condition["met"] = True

    invalidation = entry["invalidation"]
    if invalidation["type"] == "price_below":
        if current_price < invalidation["price"]:
            invalidation["met"] = True
            return "INVALIDATED"

    if any(c["met"] for c in entry["trigger_conditions"]):
        return "TRIGGER_MET"

    if datetime.now() > entry["max_wait_until"]:
        return "EXPIRED"

    return "WAITING"
```

### 4.3 Supported Trigger Types

| Trigger Type | Monitored By | Example |
|-------------|-------------|---------|
| `breakout_above` | Price check | Price > $0.00148 |
| `pullback_to` | Price check | Price <= $0.00120 |
| `volume_expansion` | Volume check | 5min volume > 2x average |
| `higher_high` | Candle close check | New 5min candle closes above previous high |
| `consolidation_break` | Price range check | Price exits 5min range after 3+ candles in range |

**Important: AI can specify ANY trigger in natural language, but the system only monitors these 5 mechanical types.** If AI returns a trigger we can't mechanically track (e.g., "wait for sentiment shift"), we default to time-based re-evaluation (every 5 minutes).

### 4.4 Preventing Infinite Loops / Spam

| Guard | Rule | Rationale |
|-------|------|-----------|
| Max evaluations per token | 3 (initial + 2 re-evals) | After 3 chances, it's BUY or SKIP — no more WAIT |
| Max wait time | 30 minutes | Memecoins move fast; a setup that takes 30min to develop is probably dead |
| Queue size limit | 15 tokens max | Prevents resource bloat. If full, new WAIT replaces lowest-priority existing WAIT |
| Cooldown between evals | Minimum 3 minutes | Prevents rapid-fire AI calls on volatile tokens |
| Invalidation auto-expire | If invalidation price is hit → immediately removed | Prevents watching tokens that have already broken down |

### 4.5 Priority Ranking

When queue is full and a new WAIT needs to enter:

```
Priority = token_quality_score × 0.6 + confidence × 0.4
```

Lowest priority gets evicted. This ensures we watch the most promising tokens.

---

## 5. RE-EVALUATION LOGIC

### 5.1 When exactly do we call AI again?

There are exactly THREE triggers for re-evaluation:

| Trigger | What Happens | AI Model Used |
|---------|-------------|---------------|
| **Trigger condition met** | A watched price/volume level is hit | Full model (Sonnet/4o) |
| **Invalidation approaching** | Price within 3% of invalidation level | Full model (final chance) |
| **Time-based check** | 5 minutes passed since last eval, no trigger met yet | Fast model (Haiku/4o-mini) |

### 5.2 Re-Evaluation Data Packet

On re-evaluation, the AI receives EVERYTHING from the original evaluation, PLUS:

```json
{
  "evaluation_context": "RE_EVALUATION",
  "evaluation_number": 2,
  "previous_evaluation": {
    "decision": "WAIT",
    "confidence": 55,
    "reasoning": "...",
    "trigger_condition": "breakout_above $0.00148",
    "price_at_eval": 0.00142
  },
  "what_changed": {
    "price_change_pct": 4.2,
    "volume_change": "increased 1.8x",
    "holder_change": "+12 new holders",
    "trigger_met": "breakout_above — price hit $0.00151",
    "time_elapsed_minutes": 8
  }
}
```

The `what_changed` section is critical — it tells the AI exactly what evolved since its last look. Without this, the AI would re-analyze from scratch and might give an inconsistent decision.

### 5.3 Throttling

| Rule | Limit |
|------|-------|
| Max AI calls per token per hour | 4 (1 initial + 3 re-evals max) |
| Max total AI calls per minute (all tokens) | 10 |
| Min time between evals for same token | 3 minutes |
| Concurrent WAIT queue evaluations | 2 at a time (prevent API flooding) |

### 5.4 Handling Conflicting Decisions

If the AI contradicts itself (WAIT on eval 1, then BUY on eval 2, then WAIT again on eval 3):

**Rule: Evaluation 3 is final.** After 3 evaluations, the system forces a binary:
- If eval 3 says BUY → execute
- If eval 3 says WAIT → convert to SKIP (you had 3 chances)
- If eval 3 says SKIP → SKIP

**No fourth chance.** This prevents indecision loops.

---

## 6. RULES VS AI — THE BOUNDARY

### What stays RULE-BASED (no AI involvement):

| Component | Why Rules |
|-----------|----------|
| **Mint/Freeze authority check** | Binary fact check — authority exists or it doesn't |
| **Honeypot detection** | Binary fact check via GoPlus API |
| **LP lock verification** | Binary fact check via RugCheck |
| **Holder concentration gate** | Top 10 > 60% = block. Simple threshold on a clear fraud signal |
| **Minimum MC/Liquidity** | MC < $20K or Liquidity < $5K = no trade possible regardless |
| **Age minimum** | < 15 minutes = too new, not enough data |
| **Deduplication** | Already in position or recently closed = skip. Mechanical check |
| **Portfolio limits** | Max 3-5 concurrent positions. Mechanical limit |
| **Position sizing** | Based on AI confidence: 90+ = FULL, 80-89 = HALF, 70-79 = QUARTER |
| **Stop-loss execution** | Hard drawdown limits the AI cannot override |
| **Exit TP ladder** | Mechanical TP execution at pre-set levels |
| **Re-entry cooldown** | Recently closed = blocked for X minutes |

### What is AI-DRIVEN:

| Decision | Why AI |
|----------|--------|
| **Is this a good token to trade?** | Requires contextual judgment across multiple factors |
| **Is NOW the right entry time?** | Requires understanding price structure, momentum quality |
| **How strong is the setup?** | Requires weighing conflicting signals (volume vs structure vs social) |
| **Should we wait for better entry?** | Requires anticipating price movement |
| **What would trigger a good entry?** | Requires understanding chart structure |

### The boundary is clear:

```
RULES: "Is this SAFE?"  →  Binary, factual, no judgment needed
AI:    "Is this SMART?"  →  Contextual, probabilistic, requires reasoning
```

### What about exit decisions?

For V1: exit stays rule-based (current layered system). The exit system works differently — it has real-time position monitoring, kill-switches, and TP ladders that are mechanical by design.

For V2 (future): we could add AI-powered exit decisions. But that's a separate project. **Solve entry first.**

---

## 7. FAILURE MODES — BREAKING THIS SYSTEM

I'm going to try to break every part of this design.

---

### Failure 1: The "Eloquent Wrong" Problem
**Severity: HIGH**

**What happens:** LLMs are trained to produce convincing reasoning. The AI might write "Strong accumulation pattern with increasing volume and healthy holder growth" when the chart is actually just noise with a few random green candles. The reasoning SOUNDS right, but the conclusion is wrong.

**Why this is dangerous:** With rule-based systems, a wrong decision is easy to debug — "structure_score was 52, threshold was 50, barely passed." With AI, a wrong decision comes with plausible-sounding reasoning that's harder to challenge.

**Mitigation:**
- **Outcome tracking per reasoning pattern.** If AI says "strong accumulation" and those trades win 30% of the time, we know that phrase is a false signal from this AI
- **Confidence calibration.** Track win rate per confidence bracket. If confidence 80+ wins only 40%, the AI is overconfident and we need to raise the threshold
- **Weekly audit.** Review 10 random AI decisions manually. Read reasoning, compare to chart. Does the reasoning match reality?

---

### Failure 2: The "Volume Interpretation" Gap
**Severity: HIGH**

**What happens:** We send the AI volume numbers, but volume in memecoins is ambiguous. High volume can mean:
- Real buying pressure (bullish)
- Distribution / insiders selling (bearish)
- Bot wash trading (meaningless)

The AI gets a number like "volume_5min: 45000" — it can't distinguish these three scenarios from a single number.

**Mitigation:**
- Include `buy_sell_ratio` in the data packet (if available from DEX data)
- Include `holder_growth_1h` as a proxy — if volume is high but holders are flat/declining, it's likely distribution
- Include `whale_activity` — if whales are selling during high volume, that's bearish
- Explicitly address this in the system prompt: "High volume alone is NOT bullish. Volume must be confirmed by holder growth and favorable buy/sell ratio."

---

### Failure 3: The "Training Data Mismatch"
**Severity: MEDIUM**

**What happens:** LLMs were trained primarily on traditional market TA content (stocks, forex, major crypto). Memecoin price action is fundamentally different:
- Tokens go from $0 to $1M MC in 30 minutes
- "Support levels" form and break in minutes, not days
- Traditional patterns (head & shoulders, cup & handle) are mostly noise on 1-minute charts
- Insider/dev manipulation is common and invisible on charts

The AI might apply stock market logic to memecoins and get it consistently wrong.

**Mitigation:**
- System prompt explicitly states: "This is a Pump.fun memecoin. Classical TA patterns are unreliable. Focus on: volume confirmation, holder behavior, momentum acceleration/deceleration, and liquidity health."
- Include memecoin-specific context in every evaluation (age in hours, Pump.fun origin, holder count)
- Track AI performance separately for different MC ranges — the AI might be good at $100K+ MC tokens but terrible at $20K tokens

---

### Failure 4: WAIT Queue Becomes a Graveyard
**Severity: MEDIUM**

**What happens:** AI is cautious (which is generally good) and says WAIT too often. Queue fills with 15 tokens. By the time triggers are met, the tokens have already pumped and we're buying late, or they've dumped and we wasted resources monitoring them.

**Numbers to watch:**
- If WAIT rate > 50% of all evaluations → AI is too cautious
- If WAIT → BUY conversion < 15% → the triggers are too strict
- If WAIT → eventual pump without trigger → triggers are wrong

**Mitigation:**
- Monitor WAIT→BUY conversion rate. Target: 20-30%
- Track "WAIT tokens that pumped without triggering" — if this happens often, our trigger types are insufficient
- If WAIT rate stays > 60% for a full day, adjust the system prompt to be more decisive
- Hard rule: after 3 evals, no more WAIT. Forces the AI to commit.

---

### Failure 5: Latency Kills Alpha
**Severity: MEDIUM**

**What happens:** Data collection (3-5s) + AI call (2-3s) + processing (0.5s) = 5-8 seconds total. In a parabolic pump, price moves 10-30% in that window. We discover a token, spend 7 seconds evaluating it, and by the time we signal BUY, the price is already 20% higher than what the AI analyzed.

**Mitigation:**
- **Parallel data collection:** Fetch candles, holder data, and social data simultaneously (not sequentially)
- **Price staleness check:** After AI returns BUY, compare current price to price in AI's data packet. If price moved > 10% during evaluation → re-evaluate or skip
- **Accept the tradeoff:** We're not competing with bots doing sub-second execution. Our edge is entry QUALITY, not speed. Missing the first 10% of a 200% pump is fine
- **Pre-fetch for WAIT tokens:** Their data is already partially cached, so re-evaluation is faster

---

### Failure 6: API Cost Spiral
**Severity: LOW**

**What happens:** Normal flow: 50-100 candidates/day × $0.02 = $1-2/day. But if discovery volume spikes (new meta, market pump), we might see 500+ candidates. Add WAIT re-evaluations (3x per token). Worst case: 500 × 3 × $0.02 = $30/day.

**Mitigation:**
- Basic filters (Layer 1) should catch 50-70% of garbage before AI ever sees it
- Rate limit: max 10 AI calls per minute
- Use cheaper model (Haiku/$0.003) for WAIT re-evaluations
- Daily cost cap: if spend > $10, switch to cheaper model for rest of day
- Realistic budget: $5-15/day covers all scenarios comfortably

---

### Failure 7: Context Window Saturation
**Severity: LOW-MEDIUM**

**What happens:** The full data packet (30 candles × 2 timeframes + holder data + social + history + previous evaluation) could exceed 3000 tokens. Add the system prompt (500 tokens) and output schema (300 tokens). Total: ~4000 tokens input + ~500 tokens output per call. At scale, this adds up and increases latency.

**Mitigation:**
- Compress candle data: instead of full OHLCV, send summarized format: `"12:00|O:123|H:128|L:121|C:126|V:15K"` — much more compact
- For WAIT re-evaluations, only send NEW candles + what changed (not full packet)
- Set max_tokens on output to 500 (prevents AI from writing essays)

---

### Summary: Risk Matrix

| Failure Mode | Likelihood | Impact | Mitigation Difficulty |
|:---:|:---:|:---:|:---:|
| Eloquent Wrong | HIGH | HIGH | MEDIUM (requires ongoing monitoring) |
| Volume Interpretation | HIGH | HIGH | LOW (data enrichment) |
| Training Data Mismatch | MEDIUM | HIGH | LOW (prompt engineering) |
| WAIT Graveyard | MEDIUM | MEDIUM | LOW (metrics + limits) |
| Latency | MEDIUM | MEDIUM | LOW (parallelization) |
| Cost Spiral | LOW | LOW | LOW (rate limits) |
| Context Saturation | LOW | MEDIUM | LOW (compression) |

---

## 8. IMPLEMENTATION PLAN

### Components to Build

| # | Component | Description | Effort | Dependencies |
|---|-----------|-------------|--------|-------------|
| 1 | `ai_decision_agent.py` | LLM API integration + prompt management + response parsing | 1-2 days | API key |
| 2 | `ai_data_collector.py` | Assembles structured JSON data packet from existing sources | 1 day | ChartAnalyzer, holder module, social module |
| 3 | `wait_queue_manager.py` | WAIT token storage, trigger monitoring, priority management | 1 day | Price feed access |
| 4 | `ai_decision_logger.py` | Logs every AI decision with full input/output for review | 0.5 day | Database |
| 5 | Integration into `start_bot.py` | Replace Stage 2-4 + SuperAI with new AI flow | 1 day | Components 1-4 |
| 6 | Shadow mode wrapper | Run AI in parallel with current system, compare decisions | 0.5 day | Component 5 |
| 7 | Monitoring dashboard | Track win rate, WAIT conversion, latency, cost | 1 day | Component 4 |

**Total estimated effort: 5-7 days for full implementation + shadow mode**

### Data Flow (Detail)

```
start_bot.py discovery loop
    │
    ├── Token discovered
    │
    ▼
Layer 1: Hard Safety (existing security gate + basic filters)
    │ PASS / REJECT
    │
    ▼ (if PASS)
ai_data_collector.py
    │
    ├── chart_analyzer.fetch_candles(address)         ──┐
    ├── holder_analysis.get_holder_data(address)       ──┤ PARALLEL
    ├── social_verification.get_social_data(address)   ──┤
    └── db.get_similar_token_outcomes(profile)          ──┘
    │
    ▼
Structured JSON data packet
    │
    ▼
ai_decision_agent.py
    │
    ├── Build prompt (system + data packet)
    ├── Call LLM API
    ├── Parse JSON response
    └── Validate response schema
    │
    ▼
Decision Router
    │
    ├── BUY → Layer 4 (post-AI safety) → Signal
    │
    ├── WAIT → wait_queue_manager.add(token, triggers)
    │          │
    │          ├── Monitor triggers every 30-60s
    │          ├── Trigger met → re-collect data → ai_decision_agent (re-eval)
    │          ├── Time expired → SKIP
    │          └── Invalidated → SKIP
    │
    └── SKIP → Log + done
```

### Integration Points with Current System

| Current Component | Action |
|------------------|--------|
| `pumpfun_security_gate.py` | KEEP — unchanged, runs before AI |
| `chart_analyzer.py` | KEEP — repurposed as data provider for `ai_data_collector` |
| `social_verification.py` | KEEP — repurposed as data provider |
| `entry_gates.py` | BYPASS — AI replaces Stages 1-4 decision authority |
| `super_ai_engine.py` | BYPASS — AI agent replaces this entirely |
| `adaptive_conviction_system.py` | BYPASS — AI judges conviction directly |
| `bullish_pattern_detector.py` | OPTIONAL — can feed detected patterns as extra context |
| `start_bot.py` main loop | MODIFY — route post-security tokens to AI instead of entry gates |
| `deferred_entry_decision_engine.py` | REPLACE — WAIT system replaces DEDE |
| `watchlist_manager.py` | REPLACE — WAIT queue replaces watchlist for short-term monitoring |
| Exit system (all) | KEEP — unchanged, independent |

### Migration Strategy

**Phase 1: Shadow Mode (Week 1)**
- Build components 1-4
- Run AI evaluation AFTER current pipeline (both run, only current system acts)
- Log AI decisions alongside pipeline decisions
- Compare: "AI would have bought X, pipeline skipped" and vice versa

**Phase 2: Validation (Week 2)**
- Analyze shadow mode data
- Calculate: what would AI win rate be vs current pipeline?
- Identify where AI is clearly better and where it's worse
- Tune prompt based on findings

**Phase 3: Gradual Cutover (Week 3)**
- Route ONLY low-confidence pipeline decisions to AI for second opinion
- If pipeline says BUY with score 50-60, also ask AI
- If they agree → buy. If AI says SKIP → skip. Track outcomes.

**Phase 4: Full AI Authority (Week 4+)**
- AI becomes primary decision maker
- Current pipeline becomes fallback (API outage mode)
- Monitor continuously

---

## 9. SYSTEM PROMPT — FULL DRAFT

```
You are a memecoin entry analyst specializing in Solana Pump.fun tokens.

YOUR TASK:
Evaluate whether a token is a good TRADE to ENTER right now.
You make TWO separate judgments:
1. TOKEN QUALITY — Is this token worth trading at all?
2. ENTRY TIMING — Is NOW the right moment to enter?

EVALUATION PRINCIPLES:
- You are analyzing Pump.fun memecoins. These are high-volatility tokens
  that are hours to days old. Classical stock market TA is unreliable here.
- Focus on what the data SHOWS, not what you hope it means.
- Volume MUST confirm price direction. Rising price with falling volume
  is distribution, not accumulation.
- A bounce in a downtrend is NOT a buy. The trend must actually change
  (higher lows + higher highs on 5min timeframe).
- Holder behavior matters more than price patterns. Growing holders +
  whale accumulation = genuine interest. Flat/declining holders during
  pump = insiders dumping.
- "Choppy" or "noisy" price action with no clear direction = SKIP.
  Don't force a trade when there is no clear setup.
- Speed matters. If momentum is real in memecoins, it shows clearly in
  both price AND volume within minutes. Weak, slow grinds are usually
  distribution.

SCORING:
- Token Quality (0-100): Based on holder health, liquidity, social
  authenticity, security profile, and market cap trajectory.
  A (80-100), B (60-79), C (40-59), D (0-39)
- Entry Timing (0-100): Based on price structure, momentum quality,
  volume confirmation, and risk/reward from current price.
  A (80-100), B (60-79), C (40-59), D (0-39)

DECISION RULES:
- BUY: Token quality >= B AND entry timing >= B.
  You are confident this is a good trade RIGHT NOW.
- WAIT: Token quality >= B BUT entry timing is C.
  Good token, but not the right moment. Specify what trigger would
  make it a good entry.
- SKIP: Token quality is C or D, OR entry timing is D with no
  realistic path to improvement.

POSITION SIZING:
- FULL: Confidence >= 85, both quality and timing are A
- HALF: Confidence 70-84, or one dimension is B
- QUARTER: Confidence 60-69, marginal setup

WAIT TRIGGERS (when decision is WAIT):
Specify exactly what would change your mind:
- A specific price level to break above (breakout)
- A specific price level to pull back to (better entry)
- Volume expansion needed (specify multiplier)
- Higher high confirmation needed
Also specify: what price level INVALIDATES the setup entirely.

OUTPUT FORMAT:
Return ONLY valid JSON matching the required schema.
Do not include any text outside the JSON object.
```

---

## 10. DATA FLOW DIAGRAM

```
┌─────────────────────────────────────────────────────────────────┐
│                    COMPLETE SYSTEM FLOW                         │
│                                                                 │
│  ┌──────────────┐                                               │
│  │  DexScreener  │──→ New tokens every 30-60s                   │
│  │  Discovery    │                                               │
│  └──────┬───────┘                                               │
│         │                                                        │
│         ▼                                                        │
│  ┌──────────────┐                                               │
│  │ LAYER 1:     │                                               │
│  │ Hard Safety  │──→ Scam? → REJECT (permanent)                 │
│  │ (Rules)      │──→ Too small? → REJECT                        │
│  │              │──→ Already active? → SKIP                     │
│  └──────┬───────┘                                               │
│         │ ~30-50% pass                                           │
│         ▼                                                        │
│  ┌──────────────┐     ┌───────────┐ ┌──────────┐ ┌──────────┐  │
│  │ LAYER 2:     │────→│ Candles   │ │ Holders  │ │ Social   │  │
│  │ Data Collect │←────│ (Chart)   │ │ (Helius) │ │ (Tweet)  │  │
│  │ (Parallel)   │     └───────────┘ └──────────┘ └──────────┘  │
│  └──────┬───────┘                                               │
│         │ Structured JSON packet                                 │
│         ▼                                                        │
│  ┌──────────────────────────────────────────────────────┐        │
│  │                   LAYER 3: AI AGENT                   │        │
│  │                                                       │        │
│  │  ┌─────────────────────────────────────────────────┐  │        │
│  │  │ System Prompt (locked, versioned)                │  │        │
│  │  │ + Token Data Packet                              │  │        │
│  │  │ + Historical Context (similar tokens from DB)    │  │        │
│  │  │ + Previous Evaluation (if re-eval)               │  │        │
│  │  └─────────────────────┬───────────────────────────┘  │        │
│  │                        │                               │        │
│  │                        ▼                               │        │
│  │              ┌─────────────────┐                       │        │
│  │              │    LLM API      │                       │        │
│  │              │ (Claude/GPT-4o) │                       │        │
│  │              └────────┬────────┘                       │        │
│  │                       │                                │        │
│  │              Structured JSON response                  │        │
│  └───────────────────────┬──────────────────────────────┘        │
│                          │                                        │
│              ┌───────────┼───────────┐                            │
│              │           │           │                            │
│              ▼           ▼           ▼                            │
│           ┌─────┐    ┌──────┐    ┌──────┐                        │
│           │ BUY │    │ WAIT │    │ SKIP │                        │
│           └──┬──┘    └──┬───┘    └──┬───┘                        │
│              │          │           │                             │
│              ▼          ▼           ▼                             │
│  ┌────────────────┐  ┌───────────────────────────┐  Log + Done   │
│  │ LAYER 4:       │  │ WAIT QUEUE                 │              │
│  │ Post-AI Safety │  │                            │              │
│  │                │  │ Monitor triggers (30-60s): │              │
│  │ • Portfolio    │  │ ├── Price levels           │              │
│  │ • Position sz  │  │ ├── Volume expansion       │              │
│  │ • Dedup        │  │ └── Higher high confirm    │              │
│  │ • Cooldown     │  │                            │              │
│  └───────┬────────┘  │ Trigger met?               │              │
│          │           │ ├── YES → Re-collect data   │              │
│          ▼           │ │        → AI re-eval       │              │
│  ┌────────────┐      │ │        → BUY/WAIT/SKIP   │              │
│  │ SIGNAL     │      │ ├── EXPIRED → SKIP          │              │
│  │ → Telegram │      │ └── INVALID → SKIP          │              │
│  └─────┬──────┘      └───────────────────────────┘              │
│        │                                                         │
│        ▼                                                         │
│  ┌──────────────────────────────────────┐                        │
│  │ LAYER 5: EXIT SYSTEM (Unchanged)     │                        │
│  │ Kill-switches │ TP Ladder │ Stops    │                        │
│  └──────────────────────┬───────────────┘                        │
│                         │                                        │
│                         ▼                                        │
│  ┌──────────────────────────────────────┐                        │
│  │ LAYER 6: LEARNING LOOP              │                        │
│  │                                      │                        │
│  │ Every trade logs:                    │                        │
│  │ • Full AI input packet               │                        │
│  │ • AI decision + reasoning            │                        │
│  │ • Actual ROI (1h, 4h, 24h)           │                        │
│  │ • Entry price vs final high          │                        │
│  │                                      │                        │
│  │ Feeds back to:                       │                        │
│  │ → Historical context in data packet  │                        │
│  │ → Prompt calibration (weekly)        │                        │
│  └──────────────────────────────────────┘                        │
└─────────────────────────────────────────────────────────────────┘
```

---

## WHERE I DISAGREE WITH PARTS OF YOUR PROPOSAL

Two things I want to push back on:

### 1. AI-defined trigger conditions need constraints

You suggested the AI should return trigger conditions like "Wait until market cap reaches X" or "Wait for higher high confirmation." I agree with the concept, but the AI cannot return arbitrary natural-language triggers that we can't mechanically monitor.

If the AI says "wait for social sentiment to shift" — how do we monitor that? We'd need another AI call just to check the trigger, which defeats the purpose.

**My constraint:** AI can specify triggers, but they must map to one of 5 mechanically checkable types (breakout_above, pullback_to, volume_expansion, higher_high, consolidation_break). Anything else defaults to time-based re-evaluation every 5 minutes. This keeps the WAIT system fast and cheap.

### 2. Three evaluations is the right max, not more

You might be tempted to allow 5+ re-evaluations. Don't. In memecoins, if a token needs 5 re-evaluations (15-25 minutes of watching), one of two things happened:
- The setup never materialized → should have been SKIP
- The setup already played out → we missed it

Three chances (initial + 2 re-evals) over max 30 minutes is the sweet spot. After that, the opportunity has either arrived or died.

---

## FINAL NOTE

This spec is buildable as-is. Every component maps to existing infrastructure (data sources, APIs, database, monitoring). The new code is ~4-5 files totaling roughly 1500-2000 lines — replacing ~10,000+ lines of conflicting decision logic.

The biggest risk isn't the AI being wrong. It's us not LEARNING from when the AI is wrong. That's why the logging and calibration loop (Layer 6) is as important as the AI itself.

Let me know if you want to proceed. I can start building.

Best,
System Architect
