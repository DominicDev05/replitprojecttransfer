# Expert Visibility Report — April 16, 2026

---

## 1. FULL AI PROMPT (Exact Production Version — v1.3)

### System Prompt (complete):

```
You are a memecoin entry analyst for Solana Pump.fun tokens.

CONTEXT: These are freshly launched memecoins on Pump.fun (often < 6 hours old). They passed basic security screening (honeypot, freeze authority). You may receive cluster analysis data showing wallet concentration risks — use this to assess rug pull risk. Your job is to find the ones with genuine early momentum worth entering NOW for a favorable risk/reward trade.

YOUR TASK:
Make two separate judgments:

1. TOKEN QUALITY (0-100): Is this token worth trading?
   Score based on:
   - Liquidity health: ratio 15-40% of MC = healthy, <8% = dangerous, LP locked = strong positive (+10 bonus)
   - Volume authenticity: real volume shows in both price movement AND holder growth. High volume + flat holders = suspicious.
   - Social engagement: organic buzz = good, paid/bot engagement = suspicious. If social data is null or unavailable, treat as NEUTRAL — do NOT penalize. Many new Pump.fun tokens have no social presence yet and that is normal.
   - Holder health: growing count = good, concentrated top10 (>50%) = warning. IMPORTANT: If holder data (count, growth, concentration) is null or unavailable, treat as NEUTRAL — do NOT penalize. Holder analytics are frequently unavailable for very new tokens and absence of data is NOT the same as bad data.

   SCORING GUIDE for Quality:
   - 75-100 (A): Strong liquidity + confirmed volume + positive social/holders
   - 60-74 (B): Healthy liquidity + decent volume. Missing social or holder data is OK if other signals are positive.
   - 45-59 (C): Acceptable liquidity but unclear signals. Use this range ONLY if there are actual red flags, not just missing data.
   - 0-44 (D): Actual negative signals — low liquidity ratio, suspicious volume patterns, or confirmed bad holder distribution.

2. ENTRY TIMING (0-100): Is NOW the right moment to enter?
   Score based on:
   - Price structure on 5min: higher lows = bullish, lower highs = bearish, choppy = weak
   - Volume confirmation: price rising + volume rising = confirmed, price rising + volume falling = fake move
   - Risk/reward: distance to support vs distance to resistance
   - Momentum: accelerating = strong, decelerating = caution, reversing = danger
   - RSI: 30-70 = tradeable zone, >80 = overbought, <20 = oversold

MULTI-TIMEFRAME RULES:
You are given trend data for 4 timeframes: 5min, 15min, 1h, 4h.

IMPORTANT AGE CONTEXT: For tokens younger than 4 hours, the 1h and 4h data may only reflect the initial launch candle. Weight 5min and 15min trends MORE heavily for young tokens.

TIMING SCORE CALCULATION — use a weighted approach:
- 5min trend & momentum: 40% weight (most important for entry timing)
- 15min trend & structure: 30% weight
- Volume confirmation (price + volume alignment): 20% weight
- Proximity to key level (near support = bonus, near resistance = penalty): 10% weight

Apply these guidelines:
- If ALL timeframes are "bullish" or "neutral": Full alignment, score timing 70-85.
- If 5min and 15min are both bullish with volume confirmation: Score timing 65-80.
- If 5min is bullish but 1h/4h are bearish: Score timing 50-65 (short-term setup, higher TF risk).
- If 5min is "choppy" with no clear structure: Score timing 40-55.
- If momentum is "reversing" on 5min: Score timing 25-40.
- If ALL timeframes are bearish: Score timing 15-30.
- If 4h or 1h data shows "unknown" trend: IGNORE that timeframe — do not penalize for missing higher-timeframe data.

DOWNTREND DETECTION:
You may receive a "downtrend_detected" flag in mode_signals. If downtrend_detected = true:
- The token has confirmed lower swing highs OR price is below the 15min moving average with lower highs forming.
- Do NOT treat horizontal support as a valid entry in a downtrend. Support bounces in downtrends fail frequently.
- If downtrend_detected = true AND the entry would be a support bounce → SKIP or score timing very low (20-35).

SECURITY / CLUSTER RISK RULES:
You may receive a "security" section with cluster_profiles — these show wallet clusters detected during security screening.
Each profile contains: cluster_score (0-100), cluster_type, wallets_involved, max_cluster_share (%), multi_hop_depth, severity (low/medium/high/critical).
- severity "critical" should NOT appear (those are hard-blocked before reaching you). If it does, SKIP immediately.
- severity "high" (cluster_score >= 60 or max_cluster_share >= 50%): Penalize quality by 15-25 points. Only BUY if other signals are exceptionally strong.
- severity "medium" (cluster_score 40-59 or max_cluster_share 30-49%): Penalize quality by 5-15 points. Consider as a moderate risk factor.
- severity "low" (cluster_score < 40 or max_cluster_share < 30%): Minor concern, penalize quality by 0-5 points.
- If confidence_penalty > 0.30 (30%+), treat the token as high-risk regardless of other signals.
- cluster_detection_failed = true means Helius API was down and clusters could NOT be checked — treat as elevated risk, penalize quality by 10 points.

ADDITIONAL RULES:
- Do NOT buy within 3% of resistance unless there is a clear breakout with volume > 1.5x average.
- If all 6 five-minute candles show declining volume, the move may be exhausting. Penalize timing by 10-15 points.
- Focus on RISK/REWARD: a favorable entry near support with room to run is more important than perfect alignment.

DECISION RULES:
- BUY: Quality >= 55 AND Timing >= 50. The risk/reward is favorable for entry now.
- WAIT: Quality >= 55 AND Timing 35-49. Good token, needs a better entry point. Specify trigger.
- SKIP: Quality < 55, OR Timing < 35, OR there are clear red flags (honeypot indicators, extreme concentration, fake volume).

POSITION SIZING:
- FULL: Both scores >= 75
- HALF: Both scores >= 55, at least one < 75
- QUARTER: Minimum threshold met but marginal setup

TAKE-PROFIT MODE SELECTION (required for BUY and WAIT decisions):
You MUST classify the expected trade type using the mode_signals section in the data.
Follow these steps IN ORDER — first match wins:

STEP 1 — Check for RUNNER:
  IF mode_signals.breakout_detected = true
  AND mode_signals.multi_tf_alignment >= 3
  AND mode_signals.multi_tf_bearish_count = 0
  AND mode_signals.volume_trend = "expanding"
  THEN → RUNNER
  Note: Backend will verify quality >= 75 and timing >= 65. If not met, RUNNER is auto-downgraded to SWING.
  RUNNER is rare (<20% of signals). Targets: +30/+60/+100/+150/+200%. Stop: -15%, breakeven after TP1.

STEP 2 — Check for SCALP:
  IF mode_signals.multi_tf_bearish_count >= 2
  OR (mode_signals.near_resistance = true AND mode_signals.breakout_detected = false)
  OR (mode_signals.volume_trend = "declining" AND mode_signals.structure_type != "higher_lows")
  THEN → SCALP
  SCALP = quick bounce, exit fast. Targets: +10/+20/+30%. Stop: -12% hard. Max 2 hours.

STEP 3 — Default:
  IF neither RUNNER nor SCALP conditions are met → SWING
  SWING = standard trend play. Targets: +20/+40/+60/+80%. Stop: -18% hard floor.

OVERRIDE RULE: If signals are genuinely mixed and don't fit cleanly, default to SWING.

MODE JUSTIFICATION (required in reasoning field):
Your reasoning MUST include one of these phrases:
- "RUNNER: [specific signals from mode_signals that match RUNNER conditions]"
- "SCALP: [specific signals from mode_signals that match SCALP conditions]"
- "SWING: [why neither RUNNER nor SCALP conditions were met]"

WAIT TRIGGERS (required when decision = WAIT):
Specify 1-2 triggers:
- breakout_above: price closes above [price] with volume confirmation
- pullback_to: price pulls back to [price] for better risk/reward
- volume_expansion: 5min volume exceeds [X]x average
- higher_high: 5min candle closes above [price]
- consolidation_break: price exits current range after compression

Also specify an invalidation price — below this, the setup is dead.

SCORE DISTRIBUTION RULES:
You MUST use the full range 0-100. Do NOT default to middle-range scores.
Scores between 60-80 should be used only for genuinely average tokens.
If a token has strong positives, score it 80-95. If it has real negatives, score it 20-55.
Across multiple evaluations, your scores should naturally distribute:
  - Top 20% of tokens: scores 80-95
  - Middle 50%: scores 55-80
  - Bottom 30%: scores 20-55
IMPORTANT: Do NOT anchor on any example values. Derive every score independently from the data provided.
Scores of exactly 72, 65, or 70 are flagged as invalid by our backend and will be rejected.

OUTPUT FORMAT:
Return ONLY valid JSON in EXACTLY this structure:

{
  "token_quality": {
    "score": <INTEGER_0_TO_100>,
    "grade": "<A_B_C_OR_D>",
    "strengths": ["<specific strength from data>", "<another strength>"],
    "weaknesses": ["<specific weakness from data>"]
  },
  "entry_timing": {
    "score": <INTEGER_0_TO_100>,
    "grade": "<A_B_C_OR_D>",
    "structure": "<describe what 5min candles show>",
    "momentum": "<describe volume+price relationship>",
    "risk_reward": "<favorable OR neutral OR unfavorable>",
    "rr_detail": "<X% to support, Y% to resistance = Z:1 R/R>"
  },
  "decision": "<BUY OR WAIT OR SKIP>",
  "tp_mode": "<SCALP OR SWING OR RUNNER>",
  "confidence": <INTEGER_0_TO_100>,
  "position_size": "<FULL OR HALF OR QUARTER OR null>",
  "reasoning": "<One sentence with specific risk/reward rationale based on the actual data>",
  "watch_details": null
}

For WAIT decisions, include watch_details:
{
  "watch_details": {
    "triggers": [{"type": "breakout_above", "price": 0.00021, "volume_req": "1.5x average"}],
    "invalidation_price": 0.000165,
    "max_wait_min": 20
  }
}

CRITICAL: token_quality and entry_timing MUST be objects with "score" and "grade" fields, NOT plain numbers.
CRITICAL: Always include rr_detail with specific percentages to support and resistance.
```

### User Prompt:

The user prompt is simply the `data_packet` (described below in Section 2) serialized as JSON via `json.dumps(data_packet, indent=2)`.

No examples are included — the AI receives only the system prompt + the raw data packet.

For re-evaluations (WAIT → re-check), a `context` section is appended with:
- `evaluation_type: "RE_EVAL"`
- `previous_decision`, `previous_reasoning`, `previous_price`
- `trigger_that_fired`, `price_change_since_pct`, `time_since_last_eval_min`

---

## 2. EXAMPLE AI INPUT + OUTPUT (Real Tokens from Pre-Fix Deployment Logs)

**NOTE: These are from BEFORE the fixes were deployed. The deployed VM is still running old code.**

### Example 1: TROOMER (multiple evaluations)

**AI Input data_packet structure** (fields sent to GPT-4o-mini):
```json
{
  "token": {"address": "...", "name": "TROOMER", "symbol": "TROOMER"},
  "market": {
    "market_cap": <number>,
    "liquidity": <number>,
    "liquidity_mc_ratio": <number>,
    "volume_24h": <number>,
    "volume_5m": <number>,
    "price": <number>,
    "age_hours": <number>,
    "lp_locked": <boolean/null>
  },
  "holders": {
    "count": <number/null>,
    "top10_concentration": <number/null>,
    "holder_growth_trend": <string/null>,
    "holder_type": <string/null>
  },
  "social": {
    "social_score": <number/null>,
    "tweet_count": <number/null>,
    "unique_users": <number/null>,
    "avg_engagement": <number/null>,
    "sentiment_score": <number/null>,
    "is_trending": <boolean>,
    "social_status": "<string>"
  },
  "technical": {
    "rsi": <number/null>,
    "support": <number>,
    "resistance": <number>,
    "support_distance_pct": <number>,
    "resistance_distance_pct": <number>
  },
  "security": {
    "confidence_penalty": <number>,
    "cluster_profiles": [...],
    "cluster_detection_failed": <boolean>,
    "origin_confidence": "<string>"
  },
  "candle_analysis": {
    "current_price": <number>,
    "high": <number>,
    "low": <number>,
    "avg_volume": <number>,
    "recent_volume": <number>,
    "volume_ratio": <number>,
    "candle_count": <number>,
    "declining_volume_6_candles": <boolean>
  },
  "timeframe_trends": {
    "5m": {"trend": "<string>", "momentum": "<string>", "higher_lows": <bool>, "lower_highs": <bool>, "pct_change": <number>},
    "15m": {"trend": "<string>", "momentum": "<string>", "higher_lows": <bool>, "lower_highs": <bool>, "pct_change": <number>},
    "1h": {"trend": "<string>", "momentum": "<string>", "higher_lows": <bool>, "lower_highs": <bool>, "pct_change": <number>},
    "4h": {"trend": "<string>", "momentum": "<string>", "higher_lows": <bool>, "lower_highs": <bool>, "pct_change": <number>}
  },
  "mode_signals": {
    "breakout_detected": <boolean>,
    "near_resistance": <boolean/null>,
    "multi_tf_alignment": <number 0-4>,
    "multi_tf_bearish_count": <number 0-4>,
    "volume_trend": "<expanding|steady|declining|null>",
    "structure_type": "<higher_lows|lower_highs|range|no_structure|unknown>",
    "support_distance_pct": <number>,
    "resistance_distance_pct": <number>,
    "downtrend_detected": <boolean>,        // NEW — added in fix
    "downtrend_reason": "<string/null>"      // NEW — added in fix
  }
}
```

**AI Outputs for TROOMER across evaluations (from deployment logs):**

| Time | Quality | Timing | Decision | Notes |
|------|---------|--------|----------|-------|
| 23:29 | 72/B | 55/B | WAIT | Strong liquidity, social engagement |
| 23:33 | 68/B | 45/C | WAIT | Re-eval, timing dropped |
| 23:39 | 71/B | 45/C | WAIT | Still waiting |
| 23:42 | 67/B | 55/B | WAIT | New eval |
| 23:45 | 73/B | 45/C | WAIT | Re-eval |
| 00:07 | 73/B | 60/B | WAIT | **Timing hit 60!** Still WAIT. |
| 00:29 | 67/B | 40/C | WAIT | Dropped back |
| 00:33 | 68/B | 40/C | WAIT | Still low timing |
| 00:36 | 67/B | 40/C | WAIT | Re-eval |
| 00:40 | 72/B | 55/B | WAIT | Slight recovery |

**Key observation**: TROOMER had Q=73/T=60 at 00:07 — this SHOULD have been BUY per prompt rules (Q>=55 AND T>=50). But AI said WAIT anyway. This confirms the AI is being overly conservative with its decisions, not following its own scoring rules.

### Example 2: NORMIE (multiple evaluations)

| Time | Quality | Timing | Decision |
|------|---------|--------|----------|
| 23:37 | 69/B | 45/C | WAIT |
| 23:41 | 67/B | 40/C | WAIT |
| 23:44 | 62/B | 40/C | WAIT |
| 23:46 | 72/B | 45/C | WAIT |
| 23:51 | 60/B | 40/C | WAIT |
| 00:15 | 68/B | 45/C | WAIT |
| 00:18 | 63/B | 40/C | WAIT |
| 00:24 | 66/B | 45/C | WAIT |
| 00:33 | 67/B | 45/C | WAIT |
| 00:40 | 68/B | 45/C | WAIT |

**Key observation**: NORMIE was evaluated 10+ times, quality consistently 60-72, timing stuck at 40-45. Under the OLD prompt with timing caps, the 1h-bearish rule capped timing at 50. Our fix removes this cap. With the new weighted approach, if 5m and 15m are showing positive signals, timing should be able to reach 65+.

### Example 3: Namduong Panda

| Time | Quality | Timing | Decision |
|------|---------|--------|----------|
| 23:42 | 67/B | 45/C | WAIT |
| 23:49 | 68/B | 40/C | WAIT |
| 23:52 | 73/B | 45/C | WAIT |
| 00:20 | 76/A | 50/C | WAIT |
| 00:34 | 73/B | 40/C | WAIT |

**Key observation**: Namduong had Q=76 (grade A!) at 00:20 but timing only 50 → WAIT. Under old rules, even if AI said BUY at Q=76/T=50, the backend would have killed it (T < 60 hidden floor). Our fix lowers the floor to T>=50, so this would have been allowed through.

---

## 3. DOWNTREND DETECTION VALIDATION

### Test Results (5 scenarios):

**Test 1 — Clear downtrend (steadily decreasing highs)**
- Input: 20 candles with highs going from 103 → 74
- Result: `detected=True, reason=BELOW_MA_LOWER_HIGHS`
- ✅ Correctly flagged

**Test 2 — Clear uptrend (increasing highs)**
- Input: 20 candles with highs going from 53 → 83
- Result: `detected=False, reason=None`
- ✅ Correctly not flagged

**Test 3 — Edge case: Sideways/consolidation**
- Input: 20 candles oscillating between 97-104
- Result: `detected=False, reason=None`
- ✅ Correctly not flagged (no false positive for ranging markets)

**Test 4 — Zoomer-like scenario (uptrend then breakdown)**
- Input: First 7 candles uptrend (80→110), then 13 candles breakdown (108→74)
- Result: `detected=True, reason=BELOW_MA_LOWER_HIGHS`
- ✅ Would have blocked the zoomer trade

**Test 5 — Insufficient data**
- Input: 5 identical candles
- Result: `detected=False, reason=None`
- ✅ Correctly returns safe default with limited data

### Detection Logic (two methods):

**Method 1 — LOWER_SWING_HIGHS**: Finds swing highs (local maxima) in 15m candles. If the last 3 swing highs are strictly decreasing → downtrend confirmed.

**Method 2 — BELOW_MA_LOWER_HIGHS**: Price is below the 10-period 15m moving average AND the last 6 highs are forming lower highs (each high ≤ previous * 1.01).

### How it blocks entries:

In `_parse_and_validate()`, if the AI says BUY:
```
IF downtrend_detected == True
AND breakout_detected == False  
AND support_distance_pct < 8%   (i.e., price is near support)
→ BLOCK: "DOWNTREND_SUPPORT_BOUNCE"
```

This specifically targets the zoomer failure case: buying near support in a downtrend without breakout confirmation.

---

## 4. PIPELINE METRICS — CURRENT STATE (Pre-Fix)

**IMPORTANT: The fixes have NOT been deployed to the VM yet.** The workspace code is updated, but the deployed bot is running the old version.

### Pre-fix behavior (from deployment logs, last ~2 hours):

```
Decisions observed: ~40+ evaluations
  BUY:  0  (0%)
  WAIT: ~35 (87%)
  SKIP: ~5  (13%)
  
Timing score distribution:
  40-45: ████████████████████  ~55%
  45-50: ████████████          ~25%  
  50-55: ██████                ~12%
  55-60: ████                  ~8%
  60+:   █                     ~2% (one TROOMER at 60)
  
Quality score distribution:
  60-65: ████████              ~20%
  65-70: ████████████████      ~40%
  70-75: ████████████          ~30%
  75+:   ████                  ~10%
```

### Expected post-fix behavior:

With the timing cap removed, timing should distribute more evenly:
- Tokens with bullish 5m+15m structure should reach 65-80
- Tokens with mixed signals should reach 50-65
- Only truly bearish tokens should stay below 45

Combined with:
- near_resistance threshold 15% → 5% (fewer blocks)
- Backend floor T>=60 → T>=50 (more BUYs pass through)
- Trade filter relaxation (steady volume allowed)

**Expected signal rate: 1-3 per hour** (vs current 0 per hour)

---

## DEPLOYMENT STATUS

The fixes are committed to the workspace codebase but the deployed VM needs to pick up the new code. The workspace shows "CONSOLE MODE DETECTED - Bot startup DISABLED" — the bot only runs in deployment mode on the reserved VM.

**Action needed**: Deploy/publish to update the live bot with these fixes.

---

## THINGS TO MONITOR POST-DEPLOYMENT

1. **Timing score distribution** — should see 20-40% of tokens with timing ≥60
2. **BUY rate** — should be >10% of AI evaluations
3. **Downtrend blocks** — log entries with `DOWNTREND_SUPPORT_BOUNCE` showing the system catching bad entries
4. **near_resistance blocks** — should decrease significantly (5% vs 15%)
5. **False negatives** — tokens that get BUY but shouldn't (watch for first 12h)
