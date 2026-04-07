# GPT-4o-mini AI Decision Agent — Expert Analysis & Consultation Request

**Date:** April 7, 2026  
**System:** Solana Pump.fun Memecoin Trading Signal Bot  
**AI Model:** GPT-4o-mini (via OpenAI API)  
**Observation Period:** 8 hours (20:00 – 03:00 Berlin time)  
**Status:** AI agent is live and evaluating tokens, but has produced 0 BUY signals  

---

## 1. EXECUTIVE SUMMARY

We replaced our legacy rule-based entry pipeline (4 sequential stages of pattern matching, structure scoring, entry timing gates, and a SuperAI consensus engine) with a single GPT-4o-mini LLM agent that makes BUY/WAIT/SKIP decisions based on multi-timeframe candle data, holder metrics, social signals, and technical indicators.

**The AI agent is working correctly from a technical standpoint** — it is receiving tokens, evaluating them, logging decisions to the database, and returning structured JSON. However, across 8 hours and ~51 evaluations, it has produced **zero BUY signals**. Every token is being classified as either SKIP (majority) or WAIT (which eventually expire or get re-evaluated to SKIP).

We need expert guidance on whether this is a **prompt calibration issue**, a **data quality issue**, or a **fundamental approach problem**.

---

## 2. PIPELINE ARCHITECTURE

### Token flow (end-to-end):
```
DexScreener Discovery (250-350/hour)
    → Volume Filter (~50-60% pass → 72-162/hour)
    → Security Gate (honeypot, freeze auth, wallet clusters, holder concentration)
        → ~1-8% pass → 1-17/hour
    → Market Validation (MC $25K-$5M)
    → Chart Analysis (death spiral check)
    → Social Verification (bonus, non-blocking)
    → [AI AGENT or Legacy Pipeline]
    → Signal to Telegram
    → Position Monitoring (exit system)
```

### What the AI Agent replaced:
- **Stage 1:** Lifecycle classification (accumulation, breakout, distribution, etc.)
- **Stage 2:** Structure scoring (0-100) with pattern confidence
- **Stage 3:** Entry timing (near resistance, weak breakout, bad R/R checks)
- **Stage 4:** Final scoring gate (score >= 50 → send signal)
- **SuperAI Engine:** Final consensus check combining all factors

### What the AI Agent does NOT replace:
- Security gate (still runs before AI)
- Market cap validation (still runs before AI)
- Chart analysis (still runs before AI, data passed to AI)
- Social verification (still runs, data passed to AI)
- Exit system / position monitoring (completely separate, unchanged)

---

## 3. HOURLY REPORT DATA (8-HOUR OBSERVATION)

| Hour (Berlin) | Discovered | After Volume | After Security | AI Evaluated | BUY | WAIT | SKIP | Avg Q | Avg T | Avg Conf |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| 20:00 | 355 | 148 | 4 | 3 | 0 | 1 | 2 | 55 | 42 | 53 |
| 21:00 | 310 | 136 | 13 | 11 | 0 | 4 | 7 | 56 | 41 | 53 |
| 22:00 | 274 | 125 | 11 | 4 | 0 | 2 | 2 | 60 | 39 | 55 |
| 23:00 | 304 | 130 | 5 | 3 | 0 | 1 | 2 | 57 | 37 | 53 |
| 00:00 | 346 | 162 | 17 | 16 | 0 | 0 | 16 | 55 | 31 | 49 |
| 01:00 | 240 | 109 | 11 | 10 | 0 | 3 | 7 | 55 | 40 | 52 |
| 02:00 | 201 | 72 | 0 | 0 | — | — | — | — | — | — |
| 03:00 | 232 | 45 | 1 | 1 | 0 | 0 | 1 | — | — | — |
| **TOTAL** | **2,262** | **927** | **62** | **48** | **0** | **11** | **37** | **~56** | **~38** | **~52** |

### Key observations:
- **Security gate pass rate:** 62/927 = 6.7% — this is by design (aggressive rug-pull filtering)
- **AI evaluation rate:** 48/62 = 77% of security-passed tokens reached AI (some filtered by market validation/chart analysis between security and AI)
- **AI BUY rate:** 0/48 = 0% — **this is the problem**
- **AI WAIT rate:** 11/48 = 23% — AI sees potential but never confirms timing
- **AI SKIP rate:** 37/48 = 77%
- **Average quality score:** ~56/100 (C grade, needs 60+ for BUY)
- **Average timing score:** ~38/100 (D grade, needs 60+ for BUY)
- **Average confidence:** ~52/100 (needs 60+ to pass our threshold gate)

---

## 4. ALL OBSERVED AI DECISIONS (from hourly reports)

These are the actual AI reasoning snippets from the 8 hours of reports:

### SKIP decisions (representative sample):
| Token | Q | T | Reasoning (truncated) |
|:---|:---:|:---:|:---|
| STNKS | 55 | 35 | "potential but has conflicting trends and insufficient holder data" |
| STNKS | 55 | 25 | "potential but lacks sufficient holder data and has conflicting trends" |
| STNKS | 55 | 40 | "some potential but lacks critical holder data" |
| FNJ | 55 | 25 | "weak entry timing due to a bearish trend and reversing momentum" |
| FNJ | 55 | 35 | "potential but lacks sufficient holder data and has conflicting trends" |
| FNJ | 55 | 25 | "bearish trends and insufficient holder data" |
| MOON | 45 | 30 | "weak quality indicators and unfavorable timing" |
| MOON | 45 | 50 | "while there is bullish momentum, the lack of holder data and..." |
| Boo | 55 | 35 | "potential but lacks clear holder data and has conflicting trends" |
| Boo | 55 | 35 | "weak holder data and a bearish trend on the 5min" |
| CAT | 55 | 25 | "potential but current bearish trends and lack of holder data" |
| VDOR | 55 | 45 | "bullish trends, the decelerating momentum makes it risky" |
| Time | 55 | 25 | "bearish trends and lacks holder data" |

### WAIT decisions:
| Token | Q | T | Reasoning (truncated) |
|:---|:---:|:---:|:---|
| Boo | 65 | 50 | "good quality but the timing is uncertain" |
| Boo | 65 | 35 | "potential with good quality but the current timing is not favorable" |
| MOON | 65 | 60 | "good quality but the timing is not fully aligned" |
| MOON | 65 | 55 | "good quality but the timing is not optimal" |
| MOON | 65 | 50 | "good quality but the timing is uncertain" |
| FNJ | 65 | 45 | "potential with strong social engagement" |
| 003 | 65 | 50 | "good quality but the timing is uncertain" |
| BUY | 65 | 50 | "good quality but the timing is uncertain" |
| BUY | 55 | 50 | "potential with a strong social score and favorable trends" |

### RE-EVAL decisions (WAIT tokens re-evaluated):
| Token | Q | T | Outcome | Reasoning |
|:---|:---:|:---:|:---|:---|
| MOON [RE] | 50 | 45 | SKIP | "lacks sufficient holder and social data" |
| MOON [RE] | 50 | 55 | WAIT | "has potential but lacks sufficient holder and social data" |
| FNJ [RE] | 50 | 40 | SKIP | "lacks sufficient holder data and social engagement" |
| BUY [RE] | 50 | 40 | SKIP | "lacks critical holder data and clear momentum confirmation" |

---

## 5. PATTERN ANALYSIS — WHY EVERYTHING IS SKIP

### Pattern 1: Quality scores cluster at 55 (C grade)
- 77% of evaluations scored Q=50-55
- Only 23% reached Q=65 (B grade, minimum for BUY consideration)
- No token ever scored Q≥70
- **Root cause:** The AI heavily penalizes "lack of holder data." On Pump.fun, many tokens are very new (< 2 hours old) and may not have rich holder analytics available yet. Holder count/growth/concentration data is frequently `null` in the data packet.

### Pattern 2: Timing scores are consistently low (25-50, D grade)
- Average timing score: ~38
- Timing needs ≥60 for BUY
- Most common timing reasons: "bearish trend on 5min," "conflicting trends," "decelerating momentum"
- **Root cause:** The multi-timeframe rules in the prompt are very strict. If 1h is bearish and 5m is bullish, timing is capped at 40. If 5m and 15m momentum are both decelerating, timing capped at 45. These caps frequently trigger on volatile memecoins.

### Pattern 3: RE-EVAL quality drops from 65 → 50
- When a WAIT token is re-evaluated, its quality score consistently drops
- This means re-evaluations are biased toward SKIP
- **Possible cause:** The re-eval data packet may have less context, or the model sees repeated evaluation as a negative signal

### Pattern 4: "Holder data" is the dominant weakness
- Nearly every SKIP and WAIT decision mentions "lacks holder data" or "insufficient holder data"
- This suggests the holder fields in the data packet are frequently null/empty
- The prompt says "If social data is null, treat as neutral" but has no equivalent instruction for holder data

---

## 6. THE PROMPT (FULL TEXT)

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
   - MULTI-TIMEFRAME ALIGNMENT: All timeframes must agree or be neutral. Conflicting trends = bad entry.
   - Price structure on 5min: higher lows = bullish, lower highs = bearish, choppy = skip
   - Volume confirmation: price rising + volume rising = confirmed, price rising + volume falling = fake move
   - Risk/reward: distance to support vs distance to resistance. Need at least 1.5:1 ratio
   - Momentum: accelerating = strong, decelerating = exhausting, reversing = danger
   - RSI: 30-65 = good zone, >75 = overbought caution, <25 = oversold potential bounce

MULTI-TIMEFRAME RULES (CRITICAL — ALWAYS CHECK):
You are given trend data for 4 timeframes: 5min, 15min, 1h, 4h.
Apply these rules strictly:

- If 1h trend is "bearish" AND 5min trend is "bullish": This is a BOUNCE IN A DOWNTREND.
  Score timing no higher than 40 (WAIT at best, never BUY).
  Exception: ONLY if 15min also shows "bullish" with >=2 higher lows AND volume is "increasing" — this may be a real reversal. Score timing 50-60 max.

- If 4h is "bearish" or "distribution" AND 1h is "bearish":
  Macro downtrend confirmed. Score timing no higher than 30. SKIP unless quality is exceptional (A grade).

- If ALL timeframes are "bullish" or "neutral":
  Full alignment. No timing penalty.

- If 5min is "choppy" regardless of higher timeframes:
  No clear entry point. Score timing no higher than 35. SKIP.

- If momentum is "decelerating" on BOTH 5min AND 15min:
  Move is exhausting. Score timing no higher than 45. WAIT for fresh momentum.

- If momentum is "reversing" on 5min:
  Immediate danger. Score timing no higher than 25. SKIP.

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
```

---

## 7. EXAMPLE DATA PACKET SENT TO THE AI

This is the structure of data the AI receives for every evaluation:

```json
{
  "token": {
    "address": "ABcD...1234",
    "name": "Token Name",
    "symbol": "TKN"
  },
  "market": {
    "market_cap": 150000,
    "liquidity": 30000,
    "liquidity_mc_ratio": 20.0,
    "volume_24h": 85000,
    "volume_5m": 2500,
    "price": 0.00015,
    "age_hours": 4.5,
    "lp_locked": true
  },
  "holders": {
    "count": null,
    "top10_concentration": null,
    "holder_growth_trend": null,
    "holder_type": null
  },
  "social": {
    "social_score": null,
    "tweet_count": null,
    "unique_users": null,
    "avg_engagement": null,
    "sentiment_score": null,
    "is_trending": null,
    "social_status": "unavailable"
  },
  "technical": {
    "rsi": 58.3,
    "support": 0.000135,
    "resistance": 0.000180,
    "support_distance_pct": 10.0,
    "resistance_distance_pct": 20.0
  },
  "candle_analysis": {
    "current_price": 0.00015,
    "high": 0.00019,
    "low": 0.00012,
    "avg_volume": 1500,
    "recent_volume": 2500,
    "volume_ratio": 1.67,
    "candle_count": 60,
    "declining_volume_6_candles": false
  },
  "timeframe_trends": {
    "5m": {"trend": "bullish", "momentum": "accelerating", "higher_lows": true, "lower_highs": false, "pct_change": 5.2},
    "15m": {"trend": "neutral", "momentum": "steady", "higher_lows": false, "lower_highs": false, "pct_change": 1.1},
    "1h": {"trend": "bearish", "momentum": "decelerating", "higher_lows": false, "lower_highs": true, "pct_change": -4.3},
    "4h": {"trend": "unknown", "momentum": "unknown", "higher_lows": false, "lower_highs": false, "pct_change": 0}
  }
}
```

**NOTE:** The `holders` and `social` sections are frequently null/empty as shown above. This is typical for newly launched Pump.fun tokens. The TweetScout API has been returning 404 errors consistently, making social data unavailable for most evaluations.

---

## 8. ADDITIONAL THRESHOLD GATES (POST-AI)

Even if the AI returns BUY, these additional gates must pass:

1. **Minimum quality threshold:** Quality score must be ≥ 65 (AI's own threshold is ≥60 for BUY)
2. **Minimum confidence threshold:** Confidence must be ≥ 60
3. **Price freshness check:** Fresh price fetched from DexScreener; if >15% drift from evaluation price, BUY is blocked
4. **Signal deduplication:** Same token can't trigger multiple signals within cooldown period
5. **WAIT queue depth:** Maximum 3 re-evaluations per WAIT token before forced SKIP

---

## 9. TREND CLASSIFIER LOGIC

The trend classifier that generates the `timeframe_trends` data:

```
- "bullish": if average price of recent 2nd-half candles is >3% above 1st-half average
- "bearish": if average price of recent 2nd-half candles is >3% below 1st-half average
- "choppy": if change <1% AND no higher lows AND no lower highs
- "neutral": everything else (1-3% change range)
- "unknown": if fewer than 5 candles available

Momentum:
- "accelerating": if 2nd-half volume > 1st-half volume * 1.3
- "decelerating": if 2nd-half volume < 1st-half volume * 0.7
- "reversing": if price declining >2% AND volume increasing
- "steady": everything else
- "unknown": if first-half volume is 0
```

**Important:** For the 4h timeframe, we actually fetch 96 1h candles (not true 4h candles) and run the trend classifier on those. This means the 4h trend is really "the trend over the last 96 hours based on 1h candles."

---

## 10. KNOWN ISSUES & DATA GAPS

1. **Holder data is frequently null:** On Pump.fun, holder analytics (count, growth, concentration) are often unavailable for new tokens. The security gate does check holder concentration (top10 >60% = block), but the detailed holder metrics passed to the AI are often null.

2. **Social data is broken:** TweetScout API returning 404 errors consistently. Social scores are null for nearly all evaluations. The prompt says "treat null social as neutral" but has no equivalent guidance for null holder data.

3. **4h candle data is synthetic:** We fetch 96x 1h candles and classify them as "4h trend." This may not accurately represent the true 4-hour price structure.

4. **Re-evaluation quality drops:** When WAIT tokens are re-evaluated, quality scores consistently drop (65→50), leading to SKIP. The partial data packet used for re-eval may be missing social data from the original evaluation.

5. **Token re-evaluation of same tokens:** Many hours show the same 2-3 tokens being evaluated 5-10+ times (e.g., STNKS evaluated 8 times in one hour, FNJ 6 times). This consumes API budget without adding new information.

6. **The report still shows legacy Stage 1-4 format:** Even though Stages 2-4 are bypassed in AI mode, the hourly report still shows "Stage 1: 0 blocked → 0 passed to Stage 2" etc. The "Entered Pipeline" counter reads 0 because it was only incremented inside the now-bypassed legacy entry_gates code. This is a reporting bug, not a pipeline bug.

---

## 11. QUESTIONS FOR THE EXPERT

1. **Is the prompt too conservative for the Pump.fun memecoin context?** Traditional crypto trading rules (multi-timeframe alignment, R/R ratios, volume confirmation) may be too strict for extremely young, volatile tokens where rapid moves are the norm, not the exception.

2. **Should we add a "treat null holder data as neutral" instruction** similar to what we have for social data? Currently null holders get penalized heavily, but for tokens < 2 hours old on Pump.fun, this data simply doesn't exist yet.

3. **Are the multi-timeframe timing caps too aggressive?** The rules cap timing at 40 for "bearish 1h + bullish 5m" — but for memecoins that are only 2-4 hours old, the 1h trend may reflect the initial launch dump which is normal behavior, not a real downtrend. Should we adjust these caps or add age-based exceptions?

4. **Should we use a different model?** GPT-4o-mini at ~$0.0004/call is cost-effective, but it may be too conservative in its reasoning. Would GPT-4o (10x cost but more nuanced) produce meaningfully different scoring?

5. **Is the dual-score approach (Quality + Timing both needing ≥60) fundamentally too restrictive?** With average quality at 56 and average timing at 38, requiring BOTH above 60 means a token needs to be significantly above average on both dimensions simultaneously. Would a weighted composite score be more appropriate?

6. **Should we recalibrate the scoring ranges?** The AI consistently scores quality at 45-65 and timing at 25-50. If the actual distribution of "good" Pump.fun tokens peaks at Q=55, T=40, then our thresholds are set above what the market typically produces. Should we adjust to Q≥55 AND T≥50 for BUY?

7. **Is the WAIT→SKIP pattern a fixable issue?** Every WAIT token eventually becomes SKIP. This suggests the WAIT mechanism isn't working as intended. Should we change the re-eval approach — e.g., only re-evaluate on actual trigger conditions rather than on timer?

8. **Should we reduce the data packet to focus the AI?** The data packet includes a lot of null fields (holder data, social data). Would it be better to omit null fields entirely so the AI focuses on what IS available (price action, volume, technical indicators, liquidity)?

---

## 12. PERFORMANCE COMPARISON WITH LEGACY PIPELINE

For context, the legacy pipeline (which ran before the AI agent) was generating roughly:
- **5-15 signals per day** (target: ~10)
- **Win rate:** ~60-70% on 4h outcomes
- **Signal types:** Mix of SNIPER, HIGH_CONVICTION, EARLY_ENTRY
- **Avg score at signal:** ~65-75 on the legacy 0-100 scale

The legacy pipeline's approach was fundamentally different — it used pattern matching (higher lows, breakout detection, structure scoring) with hard pass/fail gates at each stage. A token that passed all 4 stages got a signal regardless of nuance. The AI agent's approach gives more nuanced analysis but is currently producing nothing.

---

## 13. COST ANALYSIS

| Metric | Value |
|:---|:---|
| Cost per evaluation | ~$0.0004-$0.0005 |
| Evaluations per hour | 3-17 (avg ~8) |
| Cost per hour | ~$0.003-$0.009 |
| Projected daily cost | ~$0.07-$0.22 |
| Projected monthly cost | ~$2-$7 |

Cost is negligible. The concern is purely about signal quality and quantity.

---

## 14. RECOMMENDED AREAS FOR FEEDBACK

Please review and advise on:

1. **Prompt engineering:** Specific changes to the system prompt to better calibrate for Pump.fun memecoins
2. **Threshold adjustments:** What the BUY thresholds (Q≥60, T≥60) should be changed to, if anything
3. **Data packet optimization:** Which fields to remove, add, or restructure
4. **Multi-timeframe rules:** Whether to relax, modify, or remove specific timing caps
5. **Null data handling:** How to instruct the AI to handle missing holder/social data
6. **Model selection:** Whether GPT-4o-mini is the right model or if we should test alternatives
7. **Architecture concerns:** Whether the single-call LLM approach is fundamentally sound or if a different architecture (e.g., chain-of-thought, multi-agent, or hybrid rule+LLM) would work better
