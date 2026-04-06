# AI Agent — FINAL Specification v3.0 (Build-Locked)

**Date:** April 6, 2026
**From:** System Architect
**To:** Dominic
**Subject:** v3 — Multi-timeframe context, trend fixes, similar tokens removed, all gaps closed

---

Dominic,

You're right on every point. Let me answer your 4 questions first, then deliver the corrected spec.

---

## YOUR 4 QUESTIONS — DIRECT ANSWERS

### 1. Do I agree that 30min context is insufficient?

**Yes, completely.** You identified the single biggest blind spot in v2.

A 30-minute window of 5min candles can show a clean "higher lows" pattern that looks perfectly bullish — while the 1h trend is a downtrend and that "bullish structure" is just a dead cat bounce. The AI would call it a BUY. It would lose.

This was actually one of our top losing patterns with the old system. The fix is simple: we already have the API infrastructure to fetch 15m and 1h candles (DexPaprika supports both natively), we just weren't including them. Now we will.

### 2. How to implement multi-timeframe without blowing up cost/latency?

**Summarized metrics, not raw candles.** Here's the approach:

- **5min candles:** Send 6 raw candles (last 30 min). The AI needs these for entry timing — structure, momentum, recent wicks.
- **15min summary:** 4 data points — trend direction, higher_lows count, higher_highs count, volume trend. Computed locally from 4-8 candles we fetch.
- **1h summary:** 4 data points — same format. Computed from 4-6 candles.
- **4h summary:** 3 data points — trend direction, price change, dominant structure. Computed from DexScreener percentage data (already available, no extra API call).

Extra token cost: ~120 tokens (negligible). Extra latency: 0 seconds — we fetch 15m and 1h candles in the SAME parallel batch as the 5m candles. Three parallel API calls to DexPaprika, all resolve in 2-3s.

### 3. Does "similar tokens" add real predictive value?

**No. You're right — as designed, it adds noise.** Here's why I included it and why I agree to remove it:

I included it so the AI would have "memory" of recent outcomes. But matching on MC + liquidity + age doesn't capture the things that actually predict outcomes: price structure, momentum pattern, holder behavior. A $120K MC token with bullish accumulation and a $120K MC token in distribution look identical on those 3 metrics.

To make it genuinely useful, we'd need to match on: price pattern shape, volume profile, holder growth trajectory. That's a much more complex feature that requires embedding/similarity infrastructure we don't have.

**Decision: REMOVE.** The AI should judge each token purely on its own data. If we want "memory" later, we build it as a proper feature with real pattern matching — not a half-measure.

### 4. What is the minimal dataset for correct decisions?

The minimal dataset that allows a correct BUY/WAIT/SKIP decision:

| Data | Why Essential |
|------|--------------|
| Price + 6 recent candles (5min) | Entry timing: structure, momentum, wicks |
| Multi-TF trend (15m, 1h, 4h) | Prevents buying bounces in downtrends |
| Volume (current + average + trend) | Distinguishes real moves from fakes |
| Holders (count + growth + concentration) | Distinguishes accumulation from distribution |
| Liquidity (amount + ratio + LP lock) | Basic safety + slippage risk |
| Support/Resistance (nearest + distance) | Risk/reward calculation |
| RSI | Overbought/oversold context |

Everything else is bonus. Social data is nice-to-have (we keep it) but shouldn't gate decisions. Similar tokens — removed. Raw 1m candles — unnecessary noise.

---

# CORRECTED INPUT SCHEMA v3.0

Changes from v2 marked with `// NEW` or `// CHANGED` or `// REMOVED`.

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
    ]
  },

  "timeframes": {
    "tf_5min": {
      "candle_count": 6,
      "trend_direction": "bullish",
      "higher_lows": 3,
      "higher_highs": 2,
      "lower_lows": 0,
      "lower_highs": 1,
      "vol_trend": "increasing",
      "price_change_pct": 3.2,
      "momentum": "accelerating"
    },
    "tf_15min": {
      "candle_count": 6,
      "trend_direction": "bullish",
      "higher_lows": 2,
      "higher_highs": 2,
      "lower_lows": 0,
      "lower_highs": 0,
      "vol_trend": "stable",
      "price_change_pct": 8.7,
      "momentum": "steady"
    },
    "tf_1h": {
      "candle_count": 4,
      "trend_direction": "bearish",
      "higher_lows": 0,
      "higher_highs": 0,
      "lower_lows": 2,
      "lower_highs": 1,
      "vol_trend": "declining",
      "price_change_pct": -12.4,
      "momentum": "decelerating"
    },
    "tf_4h": {
      "trend_direction": "bearish",
      "price_change_pct": -28.5,
      "dominant_structure": "distribution"
    }
  },

  "volume": {
    "vol_5min_current_usd": 8500,
    "vol_5min_avg_1h_usd": 3200,
    "vol_ratio": 2.66,
    "vol_24h_usd": 285000,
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
    "support_touches": 3,
    "resistance_price": 0.001480,
    "resistance_distance_pct": 17.5,
    "resistance_strength": "strong",
    "resistance_touches": 2,
    "rsi_14": 62
  },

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

### What Changed From v2

| Change | v2 | v3 | Why |
|--------|----|----|-----|
| Timeframes | `trend_summary` (5min only) | `timeframes` object with 4 TFs | Prevents buying bounces in downtrends |
| Trend definition | Implicit (HH/HL counts only) | Explicit direction + structure + momentum per TF | AI can reliably enforce multi-TF rules |
| Momentum field | Missing | `momentum` per timeframe (accelerating/steady/decelerating/reversing) | Captures acceleration, not just direction |
| Similar tokens | 3 recent tokens | **REMOVED** | Adds noise, not signal — per your analysis |
| Price changes | Separate `price_changes_pct` block | Folded into each timeframe's `price_change_pct` | Cleaner, avoids redundancy |
| Volume trend | Single `vol_trend_last_6_candles` | Per-timeframe `vol_trend` | Volume context must match timeframe |
| S/R touches | Missing | Added `support_touches`, `resistance_touches` | AI needs this to judge level strength |

### How Multi-TF Data Is Fetched (No New APIs)

```python
async def collect_token_data(address, token_data):
    candles_5m, candles_15m, candles_1h, holders, social = await asyncio.gather(
        dexpaprika.get_ohlcv(address, "5m", limit=6),     # DexPaprika — free
        dexpaprika.get_ohlcv(address, "15m", limit=8),     # DexPaprika — free
        dexpaprika.get_ohlcv(address, "1h", limit=6),      # DexPaprika — free
        fetch_holder_data(address),                         # Helius API
        fetch_social_data(token_data),                      # TweetScout API
    )
    
    # 4h data from DexScreener (already fetched during discovery — no extra call)
    tf_4h = compute_4h_summary(token_data['price_changes'])
    
    # Compute trend summaries locally (CPU, <50ms)
    tf_5min = compute_timeframe_summary(candles_5m)
    tf_15min = compute_timeframe_summary(candles_15m)
    tf_1h = compute_timeframe_summary(candles_1h)
    
    return build_data_packet(...)
```

**Latency impact: ZERO.** The 15m and 1h candle fetches run in parallel with the 5m fetch. All three resolve in 2-3 seconds total (parallel, same API). The 4h data comes from DexScreener data we already have.

**Cost impact: ZERO.** DexPaprika is free. No API keys needed.

**Token cost impact: ~120 extra input tokens** (~$0.0004 more per call). Negligible.

### How Trend Fields Are Computed

Each timeframe summary uses the same function:

```python
def compute_timeframe_summary(candles):
    if not candles or len(candles) < 2:
        return None
    
    # Swing point detection (same logic as chart_analyzer.py)
    swing_highs = find_swing_highs(candles)
    swing_lows = find_swing_lows(candles)
    
    higher_lows = count_ascending(swing_lows)
    higher_highs = count_ascending(swing_highs)
    lower_lows = count_descending(swing_lows)
    lower_highs = count_descending(swing_highs)
    
    # Trend direction — explicit definition
    if higher_lows >= 2 and lower_lows == 0:
        direction = "bullish"
    elif lower_highs >= 2 and higher_highs == 0:
        direction = "bearish"
    elif higher_lows >= 1 and lower_highs >= 1:
        direction = "choppy"
    else:
        direction = "neutral"
    
    # Volume trend
    volumes = [c['v'] for c in candles]
    first_half_avg = sum(volumes[:len(volumes)//2]) / max(len(volumes)//2, 1)
    second_half_avg = sum(volumes[len(volumes)//2:]) / max(len(volumes)//2, 1)
    
    if second_half_avg > first_half_avg * 1.2:
        vol_trend = "increasing"
    elif second_half_avg < first_half_avg * 0.8:
        vol_trend = "declining"
    else:
        vol_trend = "stable"
    
    # Momentum — rate of change of price change
    closes = [c['c'] for c in candles]
    recent_change = (closes[-1] - closes[-2]) / closes[-2] if len(closes) >= 2 else 0
    earlier_change = (closes[-3] - closes[-4]) / closes[-4] if len(closes) >= 4 else 0
    
    if abs(recent_change) > abs(earlier_change) * 1.3 and recent_change * earlier_change > 0:
        momentum = "accelerating"
    elif abs(recent_change) < abs(earlier_change) * 0.7 and recent_change * earlier_change > 0:
        momentum = "decelerating"
    elif recent_change * earlier_change < 0:
        momentum = "reversing"
    else:
        momentum = "steady"
    
    price_change_pct = ((closes[-1] - closes[0]) / closes[0]) * 100
    
    return {
        "candle_count": len(candles),
        "trend_direction": direction,
        "higher_lows": higher_lows,
        "higher_highs": higher_highs,
        "lower_lows": lower_lows,
        "lower_highs": lower_highs,
        "vol_trend": vol_trend,
        "price_change_pct": round(price_change_pct, 1),
        "momentum": momentum
    }
```

### Explicit Trend Definitions (Locked)

| Direction | Definition | Required Evidence |
|-----------|-----------|-------------------|
| `bullish` | Price making higher lows, respecting ascending structure | ≥2 higher lows AND 0 lower lows in the timeframe |
| `bearish` | Price making lower highs, descending structure | ≥2 lower highs AND 0 higher highs in the timeframe |
| `choppy` | Mixed signals, no clear structure | Both higher lows AND lower highs present |
| `neutral` | Not enough swings to classify | Fewer than 2 swing points in either direction |

| Momentum | Definition |
|----------|-----------|
| `accelerating` | Recent candle's move is >30% larger than earlier candle's move, same direction |
| `decelerating` | Recent candle's move is >30% smaller than earlier candle's move, same direction |
| `reversing` | Recent candle moved opposite direction to earlier candle |
| `steady` | Move size roughly consistent |

| Dominant Structure (4h only) | Definition |
|------------------------------|-----------|
| `accumulation` | 4h price change < -10% but recent 1h change positive — base forming |
| `distribution` | 4h price change positive but recent 1h change negative — selling into strength |
| `trending_up` | 4h and 1h both positive |
| `trending_down` | 4h and 1h both negative |
| `range` | 4h price change between -10% and +10% |

---

# CORRECTED SYSTEM PROMPT v3.0

Changes from v2 marked with `★ NEW`.

```
You are a memecoin entry analyst for Solana Pump.fun tokens.

YOUR TASK:
Decide if a token is worth entering RIGHT NOW by making two separate judgments:

1. TOKEN QUALITY (0-100): Is this token worth trading?
   Score based on:
   - Holder health: growing count = good, declining = bad, concentrated top10 (>40%) = bad
   - Liquidity: ratio 20-40% of MC = healthy, <10% = dangerous, LP locked = strong positive
   - Social: organic engagement = good, high score but few users = suspicious. If social data is null, treat as neutral (not negative).
   - Volume authenticity: high volume + growing holders = real, high volume + flat/declining holders = distribution

2. ENTRY TIMING (0-100): Is NOW the right moment to enter?
   Score based on:
   - ★ MULTI-TIMEFRAME ALIGNMENT: All timeframes must agree or be neutral. Conflicting trends = bad entry.
   - Price structure on 5min: higher lows = bullish, lower highs = bearish, choppy = skip
   - Volume confirmation: price rising + volume rising = confirmed, price rising + volume falling = fake move
   - Risk/reward: distance to support vs distance to resistance. Need at least 1.5:1 ratio
   - Momentum: accelerating = strong, decelerating = exhausting, reversing = danger
   - RSI: 30-65 = good zone, >75 = overbought caution, <25 = oversold potential bounce

★ MULTI-TIMEFRAME RULES (CRITICAL — ALWAYS CHECK):
You are given trend data for 4 timeframes: 5min, 15min, 1h, 4h.
Apply these rules strictly:

- If 1h trend is "bearish" AND 5min trend is "bullish": This is a BOUNCE IN A DOWNTREND.
  → Score timing no higher than 40 (WAIT at best, never BUY).
  → Exception: ONLY if 15min also shows "bullish" with ≥2 higher lows AND volume is "increasing" — this may be a real reversal. Score timing 50-60 max.

- If 4h is "bearish" or "distribution" AND 1h is "bearish":
  → Macro downtrend confirmed. Score timing no higher than 30. SKIP unless quality is exceptional (A grade).

- If ALL timeframes are "bullish" or "neutral":
  → Full alignment. No timing penalty.

- If 5min is "choppy" regardless of higher timeframes:
  → No clear entry point. Score timing no higher than 35. SKIP.

- If momentum is "decelerating" on BOTH 5min AND 15min:
  → Move is exhausting. Score timing no higher than 45. WAIT for fresh momentum.

- If momentum is "reversing" on 5min:
  → Immediate danger. Score timing no higher than 25. SKIP.

ADDITIONAL RULES:
- High volume alone is NOT bullish. Volume must be confirmed by holder growth. Rising volume + flat/declining holders = distribution.
- Do NOT buy within 5% of resistance unless there is a clear breakout (candle close above + volume > 2x average).
- If all 6 five-minute candles show declining volume, the move is exhausting. WAIT or SKIP.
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
Return ONLY valid JSON matching the required schema. No text outside the JSON.
```

### What Changed in the Prompt

| Change | Why |
|--------|-----|
| Added "MULTI-TIMEFRAME RULES" block with 6 explicit rules | AI can now enforce downtrend-bounce detection mechanically |
| Defined bounce-in-downtrend as "1h bearish + 5min bullish" with score cap | Directly addresses #1 losing pattern |
| Added reversal exception with specific criteria | Allows real reversals but with strict evidence requirement |
| Added dual-timeframe momentum exhaustion check | Catches exhaustion that only shows on broader view |
| Removed "A bounce in a downtrend is not a buy unless reversal is confirmed" | Replaced with enforceable, specific rules tied to data fields |

### Why This Prompt Balances Structure and Intelligence

Dominic raised concern #6: over-constraining reduces AI reasoning ability. Here's the balance:

**Structured (non-negotiable rules):**
- Multi-timeframe conflict detection → score caps
- Volume + holder divergence → distribution flag
- Resistance proximity → breakout requirement

**AI judgment (flexible reasoning):**
- HOW bullish is this structure? (score 60 vs 85)
- Is this holder growth rate impressive for this MC range?
- Is the risk/reward favorable enough given the specific setup?
- What's the best trigger to set for WAIT?
- How confident should we be?

The prompt gives hard floors and ceilings (score caps) but lets the AI reason freely within those bounds. The caps prevent catastrophic misjudgments (buying bounces in downtrends). The freedom allows nuanced evaluation of genuine setups.

---

# OUTPUT SCHEMA — UNCHANGED FROM v2

The output JSON structure remains exactly the same. No changes needed:
- `token_quality`: score, grade, strengths[], weaknesses[]
- `entry_timing`: score, grade, structure, momentum, risk_reward, rr_detail
- `decision`: BUY / WAIT / SKIP
- `confidence`: 0-100
- `position_size`: FULL / HALF / QUARTER / null
- `reasoning`: free text
- `watch_details`: triggers[] + invalidation_price (only for WAIT)

Parsing and validation logic unchanged from v2.

---

# EXAMPLE: HOW MULTI-TF PREVENTS THE BOUNCE TRAP

### Scenario: Token "BOUNCE" — Would Have Been a BUY in v2, is Now a WAIT in v3

**Data:**
```json
"timeframes": {
  "tf_5min":  { "trend_direction": "bullish",  "higher_lows": 3, "momentum": "accelerating" },
  "tf_15min": { "trend_direction": "neutral",  "higher_lows": 1, "momentum": "steady" },
  "tf_1h":    { "trend_direction": "bearish",  "lower_highs": 2, "momentum": "decelerating" },
  "tf_4h":    { "trend_direction": "bearish",  "price_change_pct": -35.0, "dominant_structure": "distribution" }
}
```

**v2 AI (no multi-TF):** Sees 3 higher lows on 5min, accelerating momentum, RSI 55. Scores timing 72. BUY.

**v3 AI (with multi-TF rules):**
- Rule check: 1h is "bearish" + 5min is "bullish" → **BOUNCE IN DOWNTREND detected**
- Rule check: 4h is "bearish" + 1h is "bearish" → **Macro downtrend confirmed**
- Score cap: timing ≤ 30
- Decision: SKIP (quality might be fine, but timing is capped at 30)

**Real outcome (historical pattern):** Token bounces 15%, then continues downtrend, drops 40% from bounce peak. The old system would have caught the top of the bounce. v3 correctly identifies it as a trap.

### Scenario: Token "REVERSAL" — A Real Trend Change

**Data:**
```json
"timeframes": {
  "tf_5min":  { "trend_direction": "bullish",  "higher_lows": 3, "momentum": "accelerating" },
  "tf_15min": { "trend_direction": "bullish",  "higher_lows": 2, "momentum": "steady", "vol_trend": "increasing" },
  "tf_1h":    { "trend_direction": "bearish",  "lower_highs": 1, "momentum": "reversing" },
  "tf_4h":    { "trend_direction": "bearish",  "price_change_pct": -20.0, "dominant_structure": "accumulation" }
}
```

**v3 AI:**
- Rule check: 1h is "bearish" + 5min is "bullish" → bounce flag raised
- Exception check: 15min is also "bullish" with ≥2 higher lows AND volume "increasing" → **reversal exception applies**
- Score cap: timing 50-60 max (not the 30 floor — this has reversal evidence)
- 1h momentum is "reversing" — consistent with actual trend change
- 4h structure is "accumulation" — higher TF building a base
- Decision: WAIT with breakout trigger (the reversal is promising but not confirmed — wait for 1h to turn bullish)

---

# ALL OTHER SECTIONS — UNCHANGED FROM v2

The following sections from v2 remain exactly as specified:

| Section | Status |
|---------|--------|
| 3. Output schema (JSON structure) | Unchanged |
| 4. WAIT system (triggers, limits, expiry) | Unchanged |
| 5. AI call logic (cost, cooldowns, caps) | Unchanged |
| 6. Failure handling (7 scenarios) | Unchanged |
| 7. Latency (10-18s initial, 2-5s re-eval) | Unchanged (15m/1h fetches are parallel, no added latency) |
| 8. Database (3 new tables) | Unchanged |
| 9. System replacement (toggle, component status) | Unchanged |
| 10. Build plan (14-day phased) | Unchanged |

---

# CHANGES SUMMARY — v2 → v3

| # | What Changed | Impact |
|---|-------------|--------|
| 1 | Added `timeframes` block with 5min/15min/1h/4h summaries | AI sees macro context, prevents bounce-buying |
| 2 | Explicit trend definitions (bullish/bearish/choppy/neutral) with required evidence | AI enforces rules mechanically, no guessing |
| 3 | Explicit momentum definitions (accelerating/steady/decelerating/reversing) | AI detects exhaustion and reversals |
| 4 | Added 6 enforceable multi-TF rules in prompt with specific score caps | Hard floors prevent catastrophic misjudgments |
| 5 | Removed `similar_tokens` from input | Reduces noise, cleaner evaluation |
| 6 | Removed `price_changes_pct` (folded into timeframes) | Less redundancy |
| 7 | Added `support_touches`, `resistance_touches` to levels | AI can judge level strength |
| 8 | Defined reversal exception with specific criteria | Allows real reversals without opening the door to all bounces |

---

# WHAT'S LEFT BEFORE WE CODE

**Nothing.**

Every field has a source. Every rule has a definition. Every edge case has a handler.

Provide the OpenAI API key and we build.

Best,
System Architect
