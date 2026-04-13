# TP MODE SYSTEM — FULL SPECIFICATION DOCUMENT

**Version:** 2.0  
**Date:** April 13, 2026  
**Status:** SPECIFICATION — NOT YET APPROVED FOR IMPLEMENTATION  
**Authors:** Development Team  
**Audience:** Expert Advisor for critical review  

**V2.0 Changes:** Added complete AI INPUT DATA SPECIFICATION (Section 2) per expert feedback. Defines exact fields, sources, transformations, derived features, normalization, and update timing.

---

## TABLE OF CONTENTS

1. [Problem Statement](#1-problem-statement)
2. [AI Input Data — Full Specification](#2-ai-input-data) ← **NEW IN V2.0**
   - 2.1 [Three-Layer Data Architecture](#21-data-architecture)
   - 2.2 [Layer 1: Raw API Data (Sources)](#22-raw-api-data)
   - 2.3 [Layer 2: Processed Features (Backend Computations)](#23-processed-features)
   - 2.4 [Layer 3: Final AI Input Object (Exact Schema)](#24-final-ai-input)
   - 2.5 [Feature Engineering Ownership](#25-feature-ownership)
   - 2.6 [Input Validation & Missing Data Handling](#26-input-validation)
   - 2.7 [Update Timing: Entry vs Monitoring](#27-update-timing)
   - 2.8 [Normalization Rules](#28-normalization)
   - 2.9 [Critical Self-Assessment of Current Input Layer](#29-input-self-assessment)
   - 2.10 [Proposed Input Improvements for TP Mode](#210-input-improvements)
3. [Current System — Exact State](#3-current-system)
4. [Proposed System — Full Specification](#4-proposed-system)
   - 4.1 [AI Output Schema (Strict)](#41-ai-output-schema)
   - 4.2 [Mode Definitions (Full Spec)](#42-mode-definitions)
   - 4.3 [Execution Engine Logic](#43-execution-engine)
   - 4.4 [State Machine / Lifecycle](#44-state-machine)
   - 4.5 [Risk Management](#45-risk-management)
   - 4.6 [Event System](#46-event-system)
   - 4.7 [Conflict Resolution (Priority Hierarchy)](#47-conflict-resolution)
5. [Failure Handling](#5-failure-handling)
6. [Data & Feedback System](#6-data-feedback)
7. [Self-Criticism — What Could Go Wrong](#7-self-criticism)
8. [Open Questions for Expert](#8-open-questions)

---

## 1. PROBLEM STATEMENT

### What Happens Now (The Failure Pattern)

The bot discovers a token, the AI says "BUY," monitoring starts, and the exit system runs a fixed TP ladder.

**The TP ladder (MODE_B, what 80%+ of tokens get):**
- TP1: +30% ROI → sell ~20% (dynamic)
- TP2: +55% ROI → sell ~15%
- TP3: +85% ROI → sell ~15%
- TP4: +130% ROI → sell ~15%
- TP5: +180% ROI → sell 100%
- Stop: -15% cooldown, -22% hard floor

**What actually happens with Pump.fun tokens:**
- 70-80% of tokens pump 10-25% and reverse. They NEVER reach TP1 at +30%.
- The bot holds through the reversal because no TP triggers.
- The token hits the stop-loss at -15% to -22%.
- Result: We had a winning position that became a loss.

**Evidence (12 trades):**

| Token | Peak ROI | Final ROI | TP1 at +30% Hit? | What should have happened |
|-------|----------|-----------|-------------------|--------------------------|
| Tortellini | +109% | +78% | YES (4/5 TPs) | Correct — runner, TP ladder worked |
| Kai Ken | +20% | +10.6% | NO | Should have sold 70%+ at +20% |
| HOPPY | +5% | -3.4% | NO | Should have had tighter stop |
| CLOD | 0% | -36.7% | NO | Should have stopped at -12% |
| MMIWG2S | +21% | -5.2% | NO | Should have sold 70%+ at +20% |
| Happy Horse | 0% | -31.9% | NO | Should have been blocked (cluster) |
| Low-Key | +31% | -23.7% | BARELY (+31% ≈ +30%) | Should have taken TP earlier |
| IRyS | +5% | -24.5% | NO | Should have had tighter stop |
| GEM ALARM | 0% | -40.5% | NO | Should have stopped at -5% (below support) |
| ADAMITY | +20% | -11% | NO | Should have sold 70%+ at +20% near resistance |
| EDWARD | +14% | -14.1% | NO | Should have had tighter stop |
| Baby Bull | +5% | -15.9% | NO | Valid loss, but -12% stop saves 4% |

**Win rate: 2/12 (17%).** 10 of 12 tokens never reached the first meaningful TP.

### Root Cause

The bot has no trade plan at entry. It treats a quick bounce off support the same as a genuine breakout. Professional traders define the trade type BEFORE entering:
- "This is a bounce play — I'm in for 15%, stop at -8%"
- "This is a trend trade — I'm in for 50%, stop at -15%"
- "This is a breakout — I'm letting it run, stop at breakeven after first target"

Our bot just says "BUY" and applies a one-size-fits-all TP ladder that's optimized for 100%+ runners. Since runners are rare (~15-20% of signals), the system bleeds money on the other 80%.

---

## 2. AI INPUT DATA — FULL SPECIFICATION {#2-ai-input-data}

This section defines the COMPLETE data pipeline that feeds the AI decision agent. It answers the question: "What EXACT information does the AI need to make correct mode selections, and where does each piece come from?"

### 2.1 Three-Layer Data Architecture {#21-data-architecture}

The AI input system has three layers. Each layer has a clear owner and responsibility:

```
┌─────────────────────────────────────────────────────────────────┐
│  LAYER 1: RAW API DATA                                         │
│  Owner: External APIs (DexScreener, DexPaprika, Helius, etc.)  │
│  Content: Price, volume, candles, holders, social mentions      │
│  Format: Various JSON responses, each API has its own schema   │
│  Timing: Fetched fresh for each evaluation (~2-5 sec)          │
└──────────────────────┬──────────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────────┐
│  LAYER 2: PROCESSED FEATURES                                   │
│  Owner: Backend (ai_data_collector.py, start_bot.py)           │
│  Content: Trend classification, S/R levels, RSI, ratios, flags │
│  Format: Structured Python dicts with consistent types         │
│  Rule: AI NEVER computes these — backend always provides them  │
└──────────────────────┬──────────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────────┐
│  LAYER 3: FINAL AI INPUT OBJECT (data_packet)                  │
│  Owner: ai_data_collector.collect_token_data()                 │
│  Content: Clean, normalized JSON object with all fields        │
│  Format: JSON (serialized via json.dumps for the prompt)       │
│  Guarantee: SAME structure, SAME types, for EVERY evaluation   │
└─────────────────────────────────────────────────────────────────┘
```

**Critical principle:** The AI receives Layer 3 only. It never touches Layer 1. All feature engineering happens in Layer 2.

---

### 2.2 Layer 1: Raw API Data (Sources) {#22-raw-api-data}

Every field in the AI input traces back to a specific API. Here is the complete source map:

#### 2.2.1 Price, Volume & Market Data

| Field | Primary Source | Fallback Source | Update Frequency |
|-------|---------------|-----------------|------------------|
| `price` | DexScreener API (`/tokens/{address}`) | DexPaprika 5m candle close | Per evaluation (live) |
| `market_cap` | DexScreener API | Computed: price × supply | Per evaluation |
| `liquidity` | DexScreener API (pool liquidity USD) | None | Per evaluation |
| `volume_24h` | DexScreener API | SolanaTracker API | Per evaluation |
| `volume_5m` | SolanaTracker filtered discovery | DexPaprika last 5m candle volume | At discovery time |
| `lp_locked` | RugCheck API + DexScreener LP info | GoPlus API | At security gate (pre-AI) |

#### 2.2.2 OHLCV Candle Data

| Timeframe | API | Parameters | Candle Count |
|-----------|-----|-----------|-------------|
| 5m candles | DexPaprika `get_ohlcv()` | interval=5m, limit=60 | Up to 60 (5 hours) |
| 15m candles | DexPaprika `get_ohlcv()` | interval=15m, limit=30 | Up to 30 (7.5 hours) |
| 1h candles | DexPaprika `get_ohlcv()` | interval=1h, limit=24 | Up to 24 (24 hours) |
| 4h candles | DexPaprika `get_ohlcv()` | interval=1h, limit=96 | Up to 96 1h candles (aggregated to ~4h view) |

**Note on 4h:** The system fetches 96 1h candles and applies trend classification to them. It does NOT fetch actual 4h candles — DexPaprika may not support this interval for Pump.fun tokens. The trend classifier treats them as 4h context.

**Each candle contains:** `open`, `high`, `low`, `close`, `volume` (OHLCV standard).

#### 2.2.3 Holder & Wallet Data

| Field | Source | How Fetched |
|-------|--------|-------------|
| `holder_count` | Helius RPC `getTokenLargestAccounts` | At security gate; injected into token_data |
| `top10_concentration` | Helius RPC (top 10 holders % of supply) | At security gate |
| `holder_growth_trend` | SolanaTracker discovery data | At discovery time |
| `holder_type` | SolanaTracker discovery data | At discovery time |

#### 2.2.4 Social Data

| Field | Source | How Fetched |
|-------|--------|-------------|
| `social_score` | TweetScout API via `SocialVerifier.assess_social()` | During AI data collection (parallel) |
| `tweet_count` | TweetScout API (mentions in 24h) | Same call |
| `unique_users` | TweetScout API | Same call |
| `avg_engagement` | TweetScout API (likes/retweets per mention) | Same call |
| `sentiment_score` | TweetScout API | Same call |
| `is_trending` | TweetScout API (above trending threshold) | Same call |

#### 2.2.5 Security Data

| Field | Source | How Populated |
|-------|--------|--------------|
| `confidence_penalty` | Security gate (accumulated from all checks) | Pre-AI. Sum of penalties from cluster, density, origin checks |
| `cluster_profiles` | `advanced_cluster_detector.py` via Helius RPC | Pre-AI. Each profile: `{cluster_score, cluster_type, wallets_involved, max_cluster_share, multi_hop_depth, severity}` |
| `cluster_detection_failed` | Helius API failure detection | Pre-AI. True if cluster check couldn't run |
| `origin_confidence` | Pump.fun origin verification | Pre-AI. "high" / "medium" / "low" |

---

### 2.3 Layer 2: Processed Features (Backend Computations) {#23-processed-features}

These are ALL the features the backend computes from raw data BEFORE passing to the AI. The AI receives the result — it never does the computation.

#### 2.3.1 Trend Classification (Per Timeframe)

**Function:** `_classify_trend(candles)` in `ai_data_collector.py`
**Input:** Raw OHLCV candles for one timeframe
**Output per timeframe:**

| Derived Field | Type | How Computed | Values |
|--------------|------|-------------|--------|
| `trend` | string | Compares avg price of first half vs second half of last 10 candles. >3% = bullish, <-3% = bearish, <1% with no structure = choppy, else neutral | `"bullish"`, `"bearish"`, `"neutral"`, `"choppy"`, `"unknown"` |
| `momentum` | string | Compares avg volume of first half vs second half. >1.3x = accelerating, <0.7x = decelerating, price falling + vol rising = reversing, else steady | `"accelerating"`, `"decelerating"`, `"reversing"`, `"steady"`, `"unknown"` |
| `higher_lows` | bool | Checks if last 4 candle lows are each ≥ 98% of previous low | `true` / `false` |
| `lower_highs` | bool | Checks if last 4 candle highs are each ≤ 102% of previous high | `true` / `false` |
| `pct_change` | float | `((second_half_avg - first_half_avg) / first_half_avg) × 100` | e.g., `+5.2`, `-3.1` |

**Edge case — no candles available:** If a timeframe returns null (young token, API failure), the entire timeframe object is `{"trend": "unknown", "momentum": "unknown", "higher_lows": false, "lower_highs": false}`.

#### 2.3.2 Candle Analysis (5m Only)

**Function:** `_analyze_candles(candles_5m)` in `ai_data_collector.py`
**Input:** 5m OHLCV candles (up to 60)
**Output:**

| Derived Field | Type | How Computed | Example |
|--------------|------|-------------|---------|
| `current_price` | float | Last candle close | `0.000234` |
| `high` | float | Max of all candle highs | `0.000298` |
| `low` | float | Min of all candle lows | `0.000189` |
| `avg_volume` | float | Mean of all candle volumes | `12450.5` |
| `recent_volume` | float | Last candle volume | `8930.0` |
| `volume_ratio` | float | `recent_volume / avg_volume` | `0.72` |
| `candle_count` | int | Number of candles available | `42` |
| `declining_volume_6_candles` | bool | Are the last 6 candle volumes strictly decreasing? | `true` / `false` |

#### 2.3.3 Support & Resistance Detection

**Function:** `_get_support_resistance(candles_5m)` in `ai_data_collector.py`
**Input:** 5m OHLCV candles
**Method:** Fractal pivot detection — a low that is lower than 2 candles before AND 2 after = support pivot. A high that is higher than 2 candles before AND 2 after = resistance pivot.
**Output:**

| Derived Field | Type | How Computed | Example |
|--------------|------|-------------|---------|
| `support` | float/null | Nearest pivot low below current price (or absolute min if no pivots) | `0.000198` |
| `resistance` | float/null | Nearest pivot high above current price (or absolute max if no pivots) | `0.000312` |
| `support_distance_pct` | float | `((current - support) / current) × 100` | `8.5` (8.5% above support) |
| `resistance_distance_pct` | float | `((resistance - current) / current) × 100` | `15.3` (15.3% below resistance) |

**Limitation:** Only uses 5m candles. Does not compute S/R from higher timeframes. For tokens with < 10 candles, returns `{support: null, resistance: null}`.

#### 2.3.4 RSI

**Function:** `_calculate_rsi_simple(closes, period=14)` in `ai_data_collector.py`
**Input:** 5m close prices
**Output:** Standard 14-period RSI (0-100) or `null` if < 15 candles available.

#### 2.3.5 Liquidity/MC Ratio

**Computed inline** in `collect_token_data()`:
```
liquidity_mc_ratio = (liquidity / market_cap) × 100
```
Expressed as percentage. Example: `15.3` means liquidity is 15.3% of market cap.

---

### 2.4 Layer 3: Final AI Input Object (Exact Schema) {#24-final-ai-input}

This is the EXACT JSON object the AI receives. Every field, every type, every possible value.

```json
{
    "token": {
        "address": "string (Solana mint address, 32-44 chars)",
        "name": "string (token name, e.g., 'Baby Bull')",
        "symbol": "string (token ticker, e.g., 'BBULL')"
    },
    "market": {
        "market_cap": "float (USD, e.g., 125000.0)",
        "liquidity": "float (USD, e.g., 18750.0)",
        "liquidity_mc_ratio": "float (percentage, e.g., 15.0)",
        "volume_24h": "float (USD, e.g., 45000.0) — may be 0 for young tokens",
        "volume_5m": "float (USD, e.g., 3200.0) — from discovery snapshot",
        "price": "float (e.g., 0.000234)",
        "age_hours": "float (e.g., 2.5) — hours since token creation",
        "lp_locked": "bool/null (true = LP is locked, null = unknown)"
    },
    "holders": {
        "count": "int/null (e.g., 342 or null if Helius failed)",
        "top10_concentration": "float/null (percentage, e.g., 45.2 meaning top 10 hold 45.2%)",
        "holder_growth_trend": "string/null (e.g., 'growing', 'declining', 'stable')",
        "holder_type": "string/null (e.g., 'organic', 'bot_heavy')"
    },
    "social": {
        "social_score": "float/null (0-100 composite score)",
        "tweet_count": "int/null (mentions in 24h)",
        "unique_users": "int/null (distinct accounts mentioning)",
        "avg_engagement": "float/null (avg likes+retweets per mention)",
        "sentiment_score": "float/null (positive/negative sentiment)",
        "is_trending": "bool/null (above trending threshold)",
        "social_status": "string ('trending', 'active', 'minimal', 'unavailable')"
    },
    "technical": {
        "rsi": "float/null (0-100, 14-period RSI from 5m candles, null if <15 candles)",
        "support": "float/null (nearest support price level)",
        "resistance": "float/null (nearest resistance price level)",
        "support_distance_pct": "float/null (% distance from current price to support)",
        "resistance_distance_pct": "float/null (% distance from current price to resistance)"
    },
    "security": {
        "confidence_penalty": "float (0.0 to 1.0, cumulative penalty from all security checks)",
        "cluster_profiles": "[list of cluster profile objects — see 2.2.5]",
        "cluster_detection_failed": "bool (true if cluster detection couldn't run)",
        "origin_confidence": "string ('high', 'medium', 'low')"
    },
    "candle_analysis": {
        "current_price": "float",
        "high": "float (session high from 5m candles)",
        "low": "float (session low from 5m candles)",
        "avg_volume": "float (mean 5m candle volume)",
        "recent_volume": "float (last 5m candle volume)",
        "volume_ratio": "float (recent_volume / avg_volume)",
        "candle_count": "int (number of 5m candles available)",
        "declining_volume_6_candles": "bool (last 6 volumes strictly decreasing)"
    },
    "timeframe_trends": {
        "5m": {
            "trend": "string (bullish|bearish|neutral|choppy|unknown)",
            "momentum": "string (accelerating|decelerating|reversing|steady|unknown)",
            "higher_lows": "bool",
            "lower_highs": "bool",
            "pct_change": "float (% change first half vs second half)"
        },
        "15m": { "...same structure..." },
        "1h": { "...same structure..." },
        "4h": { "...same structure..." }
    },
    "_collection_ms": "int (internal: data collection time in milliseconds)"
}
```

**For WAIT re-evaluations, an additional `context` section is added:**

```json
{
    "context": {
        "evaluation_type": "RE_EVAL",
        "evaluation_number": "int (2, 3, etc.)",
        "previous_decision": "string (WAIT)",
        "previous_reasoning": "string",
        "previous_price": "float",
        "trigger_that_fired": "string (what triggered re-eval)",
        "price_change_since_pct": "float (% price change since last eval)",
        "time_since_last_eval_min": "float (minutes since last eval)"
    }
}
```

---

### 2.5 Feature Engineering Ownership {#25-feature-ownership}

**Critical rule: The AI does NOT compute any features.** Everything is pre-computed by the backend. The AI INTERPRETS, it does not CALCULATE.

| Feature | Owner | Rationale |
|---------|-------|-----------|
| Trend direction (per TF) | Backend (`_classify_trend`) | Ensures consistent classification rules across all tokens |
| Momentum classification | Backend (`_classify_trend`) | Volume comparison needs exact thresholds (1.3x, 0.7x) |
| Higher lows / Lower highs | Backend (`_classify_trend`) | Needs 2% tolerance applied consistently |
| Support / Resistance levels | Backend (`_get_support_resistance`) | Fractal pivot math must be deterministic |
| RSI | Backend (`_calculate_rsi_simple`) | Standard formula, AI shouldn't reinvent this |
| Volume ratio | Backend (`_analyze_candles`) | Simple division but must be pre-computed |
| Declining volume flag | Backend (`_analyze_candles`) | Boolean flag prevents AI from miscounting |
| Liquidity/MC ratio | Backend (`collect_token_data`) | Simple computation but critical for consistency |
| Cluster risk severity | Backend (security gate) | Complex multi-hop analysis — definitely not for AI |
| Support/resistance distance % | Backend (`_get_support_resistance`) | Normalized % is more useful than raw prices |
| **TP mode decision** | **AI** | **This is the AI's job — classify the trade type** |
| **Quality/timing scoring** | **AI** | **This is the AI's job — assess the token** |
| **Risk/reward assessment** | **AI** | **This is the AI's job — evaluate entry quality** |

**What the AI DOES do:**
1. Interpret the trend data across timeframes to assess alignment
2. Weight security risks against positive signals
3. Evaluate risk/reward from support/resistance distances
4. Classify the trade setup type (SCALP/SWING/RUNNER)
5. Score quality and timing based on all input signals
6. Decide BUY/WAIT/SKIP

**What the AI does NOT do:**
1. Calculate moving averages, RSI, or any technical indicator
2. Identify support/resistance from raw candles
3. Classify trends from raw price data
4. Compute volume ratios or comparisons
5. Detect wallet clusters or analyze holder patterns

---

### 2.6 Input Validation & Missing Data Handling {#26-input-validation}

#### 2.6.1 What Happens When APIs Fail

| Data Source | Failure Mode | What AI Receives | AI Instruction |
|-------------|-------------|-----------------|----------------|
| DexPaprika 5m candles | API error or timeout | `candle_analysis: null`, `technical.rsi: null`, `technical.support: null` | "If candle data is null, you cannot assess structure. Score timing ≤ 40." |
| DexPaprika 15m candles | API error or no data (young token) | `timeframe_trends.15m: {trend: "unknown", ...}` | "If trend is unknown, ignore that timeframe. Do not penalize." |
| DexPaprika 1h/4h candles | API error or no data (young token) | `timeframe_trends.1h/4h: {trend: "unknown", ...}` | Same — ignore unknown TFs |
| Helius (holder data) | API error or rate limit | `holders: {count: null, top10_concentration: null, ...}` | "If holder data is null, treat as NEUTRAL. Do not penalize." |
| TweetScout (social) | API error or no mentions | `social: {social_score: null, ..., social_status: "unavailable"}` | "If social is unavailable, treat as NEUTRAL. Do not penalize." |
| Security gate (clusters) | Helius API failure | `security: {cluster_detection_failed: true, confidence_penalty: 0.10}` | "If cluster detection failed, treat as elevated risk. Penalize quality by 10 points." |
| DexScreener (market data) | API error | **Token is not evaluated** — discovery skips it | AI never sees tokens with no market data |
| SolanaTracker (discovery) | API error | **Token is not discovered** — never enters pipeline | AI never sees tokens with no discovery data |

#### 2.6.2 Data Freshness Guarantees

| Data Type | When Fetched | Staleness Risk |
|-----------|-------------|---------------|
| Market data (price, MC, liquidity) | From discovery snapshot (seconds old) | LOW — discovery is recent |
| OHLCV candles | Fetched fresh by `collect_token_data()` | LOW — fetched at eval time |
| Social data | Fetched fresh by `collect_token_data()` | LOW — fetched at eval time |
| Holder data | From security gate (minutes before AI) | MEDIUM — holder count may change |
| Security / cluster data | From security gate (minutes before AI) | MEDIUM — clusters are structural, unlikely to change fast |

**Post-BUY staleness check:** After AI returns BUY, `start_bot.py` fetches a FRESH price from DexScreener. If the price has moved > 15% since the data collection, the BUY is blocked. This catches cases where the token moved during AI processing time.

#### 2.6.3 Conflicting Data Sources

| Conflict | How Resolved |
|----------|-------------|
| DexScreener price ≠ DexPaprika candle close | DexScreener price takes priority (more recent). Candle close is from last completed candle. |
| SolanaTracker volume ≠ DexScreener volume | SolanaTracker's `vol_5min` from discovery is used for 5m volume. DexScreener's `volume_24h` is used for 24h volume. They measure different things. |
| Security gate says HIGH risk, but AI says BUY | Both are valid. Security penalty is already applied to confidence. AI sees the penalty and cluster_profiles. If AI still says BUY despite high penalty, the post-AI quality/confidence gates will catch it if scores are too low. |
| Holder count from Helius ≠ discovery count | Helius count (from security gate) is used because it's more recent and more accurate. Discovery count is not passed to AI. |

---

### 2.7 Update Timing: Entry vs Monitoring {#27-update-timing}

#### 2.7.1 Data Used at ENTRY (AI Evaluation)

The AI is called ONCE at entry time. It receives the full data_packet from `collect_token_data()`.

```
Timeline:
    T=0    Token discovered by SolanaTracker
    T=1-3s Security gate runs (cluster detection, holder checks, etc.)
    T=3-5s collect_token_data() fetches candles + social + builds data_packet
    T=5-7s AI evaluates data_packet → returns decision + tp_mode
    T=7-8s Post-AI gates check (quality floor, stale price, dedup)
    T=8-10s BUY signal sent → monitoring starts
```

Total time from discovery to monitoring: ~8-10 seconds.

#### 2.7.2 Data Used During MONITORING (Exit System)

After monitoring starts, the AI is NOT called again. The exit system uses:

| Data | Source | Frequency |
|------|--------|-----------|
| Current price | DexScreener API | Every tick (15-300 seconds adaptive) |
| Current market cap | DexScreener API | Every tick |
| Current liquidity | DexScreener API | Every tick |
| ATH price, ATH market cap | Computed from max price seen | Continuously updated |
| Support/resistance | ChartAnalyzer (different from AI data collector's S/R) | At monitoring start + periodically |
| Macro trend | ChartAnalyzer | Updated every ~15 minutes |
| RSI | ChartAnalyzer | Every tick |
| Volume data | DexScreener | Every tick |
| Cluster risk (ongoing) | Not re-checked during monitoring | Fixed at entry |

**Key distinction:** The exit system uses `ChartAnalyzer` (from `chart_analyzer.py`), which is a DIFFERENT analysis engine than `ai_data_collector.py`. They both compute S/R and trends, but using different methodologies:

| Feature | ai_data_collector (AI input) | ChartAnalyzer (exit system) |
|---------|-----------------------------|-----------------------------|
| S/R detection | Simple fractal pivots (2-bar) | 25 sub-factors, multi-layer analysis |
| Trend | Half-split pct_change comparison | Slope-based with regression |
| RSI | Simple 14-period | Integrated with volume |
| Complexity | Lightweight (~300 lines) | Heavy (~2000+ lines) |
| Purpose | Quick snapshot for AI entry decision | Continuous monitoring with full context |

#### 2.7.3 Data Used During WAIT Re-evaluation

When a WAIT token is re-evaluated (trigger fired), `collect_token_data()` is called AGAIN with fresh data. The AI receives:
- All the same fields as the initial evaluation (fresh market, candle, social, security data)
- PLUS the `context` section with previous decision details (see Section 2.4)
- Social data may be reused from previous eval if `partial=True` (optimization)

---

### 2.8 Normalization Rules {#28-normalization}

#### 2.8.1 Current Normalization

| Field | Format | Unit | Example |
|-------|--------|------|---------|
| `market_cap` | Raw float | USD | `125000.0` |
| `liquidity` | Raw float | USD | `18750.0` |
| `liquidity_mc_ratio` | **Percentage** | % | `15.0` (= 15%) |
| `price` | Raw float | USD per token | `0.000234` |
| `age_hours` | **Normalized** | Hours | `2.5` |
| `volume_24h` | Raw float | USD | `45000.0` |
| `volume_5m` | Raw float | USD | `3200.0` |
| `volume_ratio` | **Ratio** | Dimensionless | `0.72` (= 72% of average) |
| `support_distance_pct` | **Percentage** | % | `8.5` (= 8.5% above support) |
| `resistance_distance_pct` | **Percentage** | % | `15.3` (= 15.3% below resistance) |
| `rsi` | **Normalized** | 0-100 scale | `55.2` |
| `confidence_penalty` | **Fraction** | 0.0-1.0 | `0.15` (= 15% penalty) |
| `top10_concentration` | **Percentage** | % | `45.2` |
| `social_score` | **Normalized** | 0-100 scale | `62.0` |
| `pct_change` (per TF) | **Percentage** | % | `+5.2`, `-3.1` |

#### 2.8.2 Normalization Assessment

**Good (already normalized):**
- Distance-to-support/resistance as percentages (not raw prices)
- Volume ratio as dimensionless ratio
- RSI as 0-100 scale
- Age in hours (not seconds or unix timestamp)
- Liquidity/MC as percentage ratio

**Inconsistent:**
- `confidence_penalty` is a fraction (0.0-1.0) while most other percentages use 0-100 scale
- `market_cap`, `liquidity`, `volume_24h`, `volume_5m` are raw USD values with wildly different ranges (MC could be 50K or 5M)
- Social fields mix raw counts (`tweet_count: 42`) with normalized scores (`social_score: 62`)

**The AI handles this because:**
1. The system prompt explains what each range means (e.g., "liquidity_mc_ratio 15-40% = healthy")
2. GPT-4o-mini understands USD values contextually
3. Mixing raw + normalized is common in LLM prompts and doesn't cause issues at the model level

---

### 2.9 Critical Self-Assessment of Current Input Layer {#29-input-self-assessment}

**Honest evaluation of whether the current input data is sufficient for reliable TP mode selection:**

#### 2.9.1 What IS Available for Mode Selection (Strengths)

| Mode Criterion | Data Available? | Field(s) Used | Reliability |
|---------------|----------------|---------------|-------------|
| "Higher TFs bearish" → SCALP | YES | `timeframe_trends.1h.trend`, `timeframe_trends.4h.trend` | GOOD — directly provided as classified trend |
| "Near resistance" → SCALP | YES | `technical.resistance_distance_pct` | GOOD — percentage distance, easy to interpret |
| "Volume declining" → SCALP | YES | `candle_analysis.declining_volume_6_candles`, `candle_analysis.volume_ratio` | GOOD — boolean flag + ratio |
| "Higher lows on 5m" → SWING | YES | `timeframe_trends.5m.higher_lows` | GOOD — pre-computed boolean |
| "Volume moderate/steady" → SWING | YES | `candle_analysis.volume_ratio`, `timeframe_trends.5m.momentum` | GOOD — ratio + momentum classification |
| "3+ TFs bullish" → RUNNER | YES | `timeframe_trends.*.trend` | GOOD — 4 classified trends, AI counts bullish ones |
| "Volume expanding" → RUNNER | YES | `timeframe_trends.*.momentum` where value = "accelerating" | GOOD — pre-classified |
| "Holder growth positive" → RUNNER | PARTIAL | `holders.holder_growth_trend` | WEAK — often null, not real-time |
| "Strong social" → RUNNER | PARTIAL | `social.social_score`, `social.is_trending` | WEAK — often unavailable for new tokens |
| "Breakout above resistance" → RUNNER | PARTIAL | `technical.resistance_distance_pct` | WEAK — tells distance but not whether a breakout occurred |

#### 2.9.2 What IS NOT Available (Gaps)

| Missing Signal | Why It Matters for Mode Selection | Current State |
|---------------|----------------------------------|---------------|
| **`breakout_detected`** (bool) | RUNNER requires a confirmed breakout. Currently AI must INFER breakout from resistance_distance (if negative = above resistance). But this is ambiguous — token could have always been above that level. | NOT COMPUTED |
| **`near_support`** (bool) | SCALP often starts from a support bounce. AI has `support_distance_pct` but must decide what "near" means. If backend pre-computes `near_support: true` when distance < 5%, this removes ambiguity. | NOT COMPUTED (can be derived from support_distance_pct) |
| **`near_resistance`** (bool) | SCALP criterion: "near resistance with no breakout volume." Same issue — AI must decide what "near" means from raw distance %. | NOT COMPUTED (can be derived from resistance_distance_pct) |
| **`volume_trend_15m`** | Volume trend on the 15m timeframe specifically. Current `momentum` field on 15m covers this partially, but "accelerating" = 1.3x which might not capture "steady decline." | PARTIALLY COVERED by momentum field |
| **`time_since_last_pump`** | Tokens that recently pumped 100% and are now pulling back look different from tokens building up. This context is missing. | NOT COMPUTED |
| **`distance_from_ath_pct`** | How far is the token from its all-time high? A token at 50% of ATH is pulling back — likely SCALP. A token at ATH is breaking out — likely RUNNER. | NOT COMPUTED (ATH data not in data_packet) |
| **`price_range_pct`** (5m session) | Total range of the session (high - low) / current price × 100. Wide range = volatile = more likely SCALP. Narrow range + breakout = RUNNER. | NOT COMPUTED (high/low in candle_analysis but ratio not computed) |
| **`multi_tf_alignment_score`** | A single number (0-4) counting how many timeframes are bullish. Instead of making the AI count, give it the number. | NOT COMPUTED |

#### 2.9.3 Is the AI Getting Too Much or Too Little?

**Assessment: The AI gets a GOOD amount of raw context but INSUFFICIENT pre-processed signals for mode selection specifically.**

The current data is designed for the general BUY/WAIT/SKIP decision. It works well for that. But mode selection requires COMPARATIVE signals:
- "Is this token at a ceiling or a floor?" → needs `near_support`, `near_resistance`
- "Is this token breaking out or bouncing?" → needs `breakout_detected`
- "How many timeframes agree?" → needs `multi_tf_alignment_score`

Without these pre-processed flags, the AI must INFER them from raw data. This introduces inconsistency because:
1. GPT-4o-mini may apply different thresholds each time ("near" resistance might be <10% one eval and <20% the next)
2. The AI might miss nuances (support_distance_pct = 2.1% should obviously be "near_support = true" but the AI might not flag it)

---

### 2.10 Proposed Input Improvements for TP Mode {#210-input-improvements}

Based on the gap analysis in 2.9, here are the specific changes to the AI input layer:

#### 2.10.1 New Derived Features to Add

Add these fields to the `data_packet` under a new `"mode_signals"` section. These are computed by the backend, NOT by the AI.

```json
{
    "mode_signals": {
        "near_support": "bool — true if support_distance_pct < 5%",
        "near_resistance": "bool — true if resistance_distance_pct < 15%",
        "breakout_detected": "bool — true if current price > resistance AND volume_ratio > 1.5",
        "multi_tf_alignment": "int (0-4) — count of timeframes with trend = 'bullish' or 'neutral'",
        "multi_tf_bearish_count": "int (0-4) — count of timeframes with trend = 'bearish'",
        "volume_trend_strength": "string — 'expanding' (ratio > 1.3), 'steady' (0.7-1.3), 'declining' (< 0.7), 'dead' (< 0.3)",
        "distance_from_session_high_pct": "float — ((high - current) / high) × 100",
        "price_range_pct": "float — ((high - low) / current) × 100",
        "is_young_token": "bool — true if age_hours < 4",
        "structure_type": "string — 'higher_lows' (bullish), 'lower_highs' (bearish), 'range' (both), 'no_structure' (neither)"
    }
}
```

#### 2.10.2 Computation Logic for Each New Field

| Field | Computation | Source Data | Edge Case |
|-------|------------|-------------|-----------|
| `near_support` | `support_distance_pct is not None AND support_distance_pct < 5.0` | `technical.support_distance_pct` | If S/R detection failed (null), set to `null` |
| `near_resistance` | `resistance_distance_pct is not None AND resistance_distance_pct < 15.0` | `technical.resistance_distance_pct` | If S/R detection failed, set to `null` |
| `breakout_detected` | `resistance_distance_pct is not None AND resistance_distance_pct < 0 AND volume_ratio > 1.5` | `technical.resistance_distance_pct`, `candle_analysis.volume_ratio` | If either is null, set to `false` (conservative — don't claim breakout without evidence) |
| `multi_tf_alignment` | Count of TFs where trend is 'bullish' or 'neutral' (exclude 'unknown') | `timeframe_trends.*.trend` | Unknown TFs are excluded from count AND from the divisor |
| `multi_tf_bearish_count` | Count of TFs where trend is 'bearish' | `timeframe_trends.*.trend` | Unknown TFs excluded |
| `volume_trend_strength` | Based on `volume_ratio`: >1.3 = "expanding", 0.7-1.3 = "steady", 0.3-0.7 = "declining", <0.3 = "dead" | `candle_analysis.volume_ratio` | If candle_analysis is null, set to `null` |
| `distance_from_session_high_pct` | `((high - current_price) / high) × 100` | `candle_analysis.high`, `candle_analysis.current_price` | If candle_analysis is null, set to `null` |
| `price_range_pct` | `((high - low) / current_price) × 100` | `candle_analysis.high/low/current_price` | If candle_analysis is null, set to `null` |
| `is_young_token` | `age_hours < 4.0` | `market.age_hours` | Always available (from discovery) |
| `structure_type` | If 5m `higher_lows=true` AND NOT `lower_highs`: "higher_lows". If `lower_highs=true` AND NOT `higher_lows`: "lower_highs". If both: "range". If neither: "no_structure". | `timeframe_trends.5m.higher_lows/lower_highs` | If 5m trend is unknown, set to "unknown" |

#### 2.10.3 Updated System Prompt Section for Mode Selection

The TP mode selection section in the system prompt should reference these pre-computed signals explicitly:

```
TAKE-PROFIT MODE SELECTION (required for BUY and WAIT decisions):

Use the mode_signals section to classify the setup type:

SCALP — Use when:
- near_resistance = true AND breakout_detected = false
- multi_tf_bearish_count >= 2
- volume_trend_strength = "declining" or "dead"
- structure_type = "lower_highs" or "no_structure"
- distance_from_session_high_pct > 20% (token already pumped and retracing)

SWING — Use when:
- structure_type = "higher_lows"
- multi_tf_alignment >= 2 AND multi_tf_bearish_count <= 1
- volume_trend_strength = "steady" or "expanding"
- near_support = true OR support_distance_pct between 5-15%

RUNNER — Use when:
- breakout_detected = true
- multi_tf_alignment >= 3 AND multi_tf_bearish_count = 0
- volume_trend_strength = "expanding"
- NOT near_resistance (has room to run)
- social.is_trending = true OR social.social_score > 60

DEFAULT: If signals are mixed or unclear, default to SWING.
```

#### 2.10.4 Why This Improves Reliability

| Problem Before | Solution After |
|---------------|---------------|
| AI interprets "near resistance" differently each time | `near_resistance` is a boolean with fixed 15% threshold |
| AI might miss breakout pattern | `breakout_detected` is deterministic: above resistance + volume |
| AI must count bullish timeframes manually | `multi_tf_alignment` is a pre-counted integer |
| AI doesn't know if volume is "declining enough" | `volume_trend_strength` classifies into 4 clear categories |
| AI has no sense of token context (young vs old) | `is_young_token` is explicitly flagged |
| AI must infer structure from higher_lows + lower_highs | `structure_type` is pre-classified into 4 types |

#### 2.10.5 What We're NOT Adding (And Why)

| Rejected Feature | Why Not |
|-----------------|---------|
| `time_since_last_pump` | Requires tracking pump history, which we don't have in the data collector. Could add in Phase 2 using candle analysis to detect prior >50% moves. |
| `distance_from_ath_pct` | ATH is not tracked in the data collector (only in monitoring). Would need new data source or computation from max candle high. Low priority — `distance_from_session_high_pct` covers most of this. |
| `holder_velocity` (holders/hour growth rate) | Would require two snapshots of holder count at different times. Currently we only get one snapshot. Phase 2. |
| `order_flow_imbalance` | Would require order book data which is not available for Pump.fun tokens. Not feasible. |
| `whale_activity_flag` | Would need real-time large-transaction monitoring. Could be added via Helius websocket in Phase 2. |

---

## 3. CURRENT SYSTEM — EXACT STATE {#3-current-system}

### 3.1 AI Output Schema (Current)

_(Note: This section documents what EXISTS today. The proposed changes are in Section 4.)_

```json
{
    "token_quality": {
        "score": 0-100,          // REQUIRED
        "grade": "A|B|C|D",      // REQUIRED
        "strengths": ["..."],    // REQUIRED
        "weaknesses": ["..."]    // REQUIRED
    },
    "entry_timing": {
        "score": 0-100,          // REQUIRED
        "grade": "A|B|C|D",      // REQUIRED
        "structure": "string",   // REQUIRED
        "momentum": "string",    // REQUIRED
        "risk_reward": "favorable|neutral|unfavorable",  // REQUIRED
        "rr_detail": "string"    // OPTIONAL (but requested)
    },
    "decision": "BUY|WAIT|SKIP",   // REQUIRED — hard fail if missing
    "tp_mode": "SCALP|SWING|RUNNER|null",  // OPTIONAL — defaults to SWING
    "confidence": 0-100,            // OPTIONAL — calculated from scores if missing
    "position_size": "FULL|HALF|QUARTER|null",  // OPTIONAL — defaults to QUARTER
    "reasoning": "string",          // OPTIONAL — defaults to "No reasoning provided"
    "watch_details": null | {...}   // REQUIRED for WAIT, null for BUY/SKIP
}
```

### 3.2 AI Validation Layer (Current)

When the AI returns a response, the following validation occurs:

| Check | Condition | Action |
|-------|-----------|--------|
| JSON parse fail | Cannot parse response | Return None, retry once |
| Missing `decision` | Field absent | Return None (hard fail) |
| Invalid decision value | Not BUY/WAIT/SKIP | Return None (hard fail) |
| Missing `confidence` | Field absent | Calculate as avg(quality_score, timing_score) |
| Missing `reasoning` | Field absent | Default to "No reasoning provided" |
| Missing `tp_mode` | Field absent | Default to "SWING" |
| Invalid `tp_mode` | Not SCALP/SWING/RUNNER | Default to "SWING" |
| Missing `position_size` | Field absent for BUY | Default to "QUARTER" |
| Score anchoring (72/65/70) | Any score exactly matches old example | Apply ±3 random jitter |
| BUY + quality < 60 | AI says BUY but quality too low | Override to SKIP |
| BUY + timing < 60 | AI says BUY but timing too low | Override to SKIP |
| BUY + confidence < 60 | AI says BUY but confidence too low | Override to SKIP |
| RUNNER + quality < 75 | AI assigns RUNNER to weak token | Downgrade to SWING |
| RUNNER + timing < 65 | AI assigns RUNNER with bad timing | Downgrade to SWING |
| WAIT without triggers | AI says WAIT but no triggers | Hard fail (return None) |
| WAIT without invalidation_price | AI says WAIT but no exit condition | Hard fail (return None) |

### 3.3 Post-AI Gates in start_bot.py (Current)

After the AI returns BUY and passes validation, these gates still apply:

| Gate | Condition | Action |
|------|-----------|--------|
| Quality floor | quality_score < 55 | Demote to SKIP |
| Confidence floor | ai_confidence < 50% | Demote to SKIP |
| Stale price check | Price moved >15% since AI analysis | Block BUY |
| Deduplication | Same token signaled recently | Block BUY |

### 3.4 Position Sizing (Current)

| AI Scores | Position Size | Confidence Tier |
|-----------|--------------|-----------------|
| Quality ≥ 75 AND Timing ≥ 75 | FULL (1.0x) | HIGH |
| Quality ≥ 55 AND Timing ≥ 55 | HALF (0.5x) | MEDIUM |
| Otherwise | QUARTER (0.25x) | LOW |

### 3.5 Exit System Layers (Current Priority Order)

```
1. Rug Detection           → FULL EXIT (liquidity drop 95%+, zero liquidity)
2. Hard Pain Cap            → FULL EXIT (loss > 35% with no recovery)
3. Stop Mode Classification → Assigns MODE_A / MODE_B / MODE_C
4. Retest Immunity          → If in retest → BLOCK all exits and TPs
5. Regime Guard             → Can block exits during global expansion
6. Hybrid Stop-Loss         → MODE_A: -15% hard, MODE_B: -15% cooldown → -22% hard, MODE_C: structural only
7. Layer 0: ROI Autopilot   → TP ladder (mode-specific thresholds)
8. Layer 1: Anticipatory    → Sell into strength at ROI ≥80% with weakness signals
9. Momentum Decay Exit      → Volume -30% AND price stall after pump (≥10% peak)
10. Layer 2: Contextual     → Structure weakening (descending resistance, failed higher highs) at ROI ≥20%
11. Layer 3: Defensive      → Support break (price >5% below identified support)
12. Hold Authority          → Final check: should token be held despite signals?
```

### 3.6 Stop Mode Classification (Current — Reactive)

Determined AFTER entry based on what happens to the token:

**MODE_C (Runner) — triggered by:**
- ROI ≥ 40% (forced) OR
- Cumulative TP ≥ 25% taken (TP1 hit)

**MODE_A (Hard Stop) — triggered by:**
- ANY critical signal: continuation failed, distribution >60%, cluster risk DANGER/CRITICAL, base broken without reclaim
- OR 2+ weakness signals: cluster risk HIGH, volume ratio <0.5, RSI <30 falling, 2+ consecutive lower highs

**MODE_B (Soft Stop) — default:**
- No critical signals, <2 weakness signals

### 3.7 What's Working vs What's Not

**Working:**
- Exit timing (sells at right structural moments)
- Security gate (blocks most rugs)
- Anti-anchoring (scores now varied)
- Momentum decay exit (catches post-pump stalls)

**Not working:**
- TP ladder too high for 80% of tokens (TP1 at +30% misses 10-25% moves)
- Same stop-loss for all trade types (-15% to -22% regardless of setup quality)
- No trade plan at entry (bot doesn't know if this is a bounce, trend, or breakout)
- AI provides no setup classification the exit system can act on

---

## 4. PROPOSED SYSTEM — FULL SPECIFICATION {#4-proposed-system}

### 4.1 AI Output Schema (Strict) {#41-ai-output-schema}

#### 4.1.1 New Field: `tp_mode`

Added to the existing schema (no other fields change):

```json
{
    "tp_mode": {
        "type": ["string", "null"],
        "enum": ["SCALP", "SWING", "RUNNER", null],
        "description": "Required for BUY decisions. Optional for WAIT/SKIP."
    }
}
```

#### 4.1.2 Validation Rules for `tp_mode`

| Scenario | AI Returns | Bot Action | Result |
|----------|-----------|------------|--------|
| BUY + valid mode | `"tp_mode": "SCALP"` | Accept as-is | Mode = SCALP |
| BUY + null/missing | `"tp_mode": null` | Default to SWING | Mode = SWING |
| BUY + invalid string | `"tp_mode": "BOUNCE"` | Default to SWING | Mode = SWING |
| BUY + RUNNER but quality < 75 | `"tp_mode": "RUNNER"` | Downgrade | Mode = SWING |
| BUY + RUNNER but timing < 65 | `"tp_mode": "RUNNER"` | Downgrade | Mode = SWING |
| WAIT + any mode | `"tp_mode": "SCALP"` | Store for later | Used if WAIT converts to BUY |
| SKIP + any mode | `"tp_mode": "SCALP"` | Ignore | Not used |

**Key principle:** `tp_mode` NEVER causes a rejection or failure. If invalid or missing, it silently defaults to SWING. This field can only CONSTRAIN (via RUNNER guardrail), never BLOCK.

#### 4.1.3 AI → Bot → Exit System Mapping

This is the exact data flow — no ambiguity:

```
AI returns JSON
    ↓
ai_decision_agent.py: _parse_and_validate()
    - Extract tp_mode string
    - Validate against enum [SCALP, SWING, RUNNER]
    - Invalid/missing → default "SWING"
    - RUNNER + (quality < 75 OR timing < 65) → downgrade to "SWING"
    - Store in result dict: result['tp_mode'] = validated_mode
    ↓
start_bot.py: after BUY decision passes all gates
    - token_data['ai_tp_mode'] = ai_result.get('tp_mode', 'SWING')
    - Pass to start_monitoring_token(ai_tp_mode=token_data['ai_tp_mode'])
    ↓
token_monitoring_manager.py: start_monitoring_token()
    - state.ai_tp_mode = ai_tp_mode  (stored in TrackingState)
    - This value is IMMUTABLE for the entire monitoring session
    ↓
layered_exit_system.py: evaluate()
    - Read tp_mode from tracking_state.ai_tp_mode
    - Select appropriate TP ladder based on mode
    - Select appropriate stop thresholds based on mode
    - Mode is read-only — never modified during monitoring
```

#### 4.1.4 Full Schema With All Fields (For Reference)

```json
{
    "type": "object",
    "properties": {
        "token_quality": {
            "type": "object",
            "properties": {
                "score": {"type": "integer", "minimum": 0, "maximum": 100},
                "grade": {"type": "string", "enum": ["A", "B", "C", "D"]},
                "strengths": {"type": "array", "items": {"type": "string"}},
                "weaknesses": {"type": "array", "items": {"type": "string"}}
            },
            "required": ["score", "grade", "strengths", "weaknesses"]
        },
        "entry_timing": {
            "type": "object",
            "properties": {
                "score": {"type": "integer", "minimum": 0, "maximum": 100},
                "grade": {"type": "string", "enum": ["A", "B", "C", "D"]},
                "structure": {"type": "string"},
                "momentum": {"type": "string"},
                "risk_reward": {"type": "string", "enum": ["favorable", "neutral", "unfavorable"]},
                "rr_detail": {"type": "string"}
            },
            "required": ["score", "grade", "structure", "momentum", "risk_reward"]
        },
        "decision": {"type": "string", "enum": ["BUY", "WAIT", "SKIP"]},
        "tp_mode": {"type": ["string", "null"], "enum": ["SCALP", "SWING", "RUNNER", null]},
        "confidence": {"type": "integer", "minimum": 0, "maximum": 100},
        "position_size": {"type": ["string", "null"], "enum": ["FULL", "HALF", "QUARTER", null]},
        "reasoning": {"type": "string"},
        "watch_details": {"type": ["object", "null"]}
    },
    "required": ["token_quality", "entry_timing", "decision", "confidence", "reasoning"]
}
```

---

### 4.2 Mode Definitions (Full Spec) {#42-mode-definitions}

#### 4.2.1 SCALP MODE

**Definition:** A short-duration trade targeting 10-30% ROI where the token is expected to make a limited move and reverse.

**AI Selection Criteria (quantified):**
- Higher timeframes (1h, 4h) are bearish OR neutral with downward bias
- Token is within 15% of a resistance level (ceiling visible)
- Volume is declining or flat on 15m+ timeframes
- Social engagement score < 50
- Setup type: bounce off support, range reclaim, mean reversion

**Entry Conditions:**
- Standard AI BUY gates apply (quality ≥ 55, confidence ≥ 50)
- No additional restrictions for SCALP — any passing BUY can be SCALP

**TP Ladder:**

| Level | ROI Trigger | Action | Sell % of REMAINING position | Cumulative Sold |
|-------|------------|--------|------------------------------|-----------------|
| TP1 | +10% | TP_DYNAMIC | 30% of remaining (= 30% of total) | 30% |
| TP2 | +20% | TP_DYNAMIC | 57% of remaining (= 40% of total) | 70% |
| TP3 | +30% | TP_DYNAMIC | 67% of remaining (= 20% of total) | 90% |
| Moon bag | Trail -10% from peak | FULL_EXIT | 100% of remaining (= 10% of total) | 100% |

**Exit percentage modulation:**
- SCALP uses FIXED exit percentages at each TP level. No momentum modulation.
- Rationale: The entire point of SCALP is "take profit fast." If momentum is strong on a SCALP, that's good — sell the planned amount. Don't reduce.
- CHALLENGE TO THIS DECISION: Is this correct? Or should strong momentum cause the bot to sell less, effectively "upgrading" the SCALP behavior? See Question Q2 in Section 8.

**Stop Logic:**
- Hard stop at -12%. No cooldown, no behavior-based exit. Price hits -12% ROI → FULL EXIT immediately.
- Rationale: SCALP is a short, defined play. If it's down -12%, the thesis is broken. Waiting for -22% (current MODE_B) is a 10% additional loss for no reason.
- IMPORTANT: This -12% stop OVERRIDES the current stop mode classification. Even if the hybrid stop system would give MODE_B (cooldown at -15%), SCALP forces -12% hard stop.

**Time Logic:**
- Maximum monitoring duration: 2 hours.
- If no TP has triggered after 2 hours: evaluate current ROI.
  - If ROI > 0%: sell 100% at market (profitable but stalling).
  - If ROI between 0% and -5%: sell 100% (dead money, move on).
  - If ROI < -5%: stop-loss logic handles it.
- Rationale: SCALP is a quick play. If nothing happens in 2 hours, the thesis is dead.
- CHALLENGE: Is 2 hours correct? Pump.fun tokens can consolidate for 3-4 hours before moving. See Question Q3 in Section 8.

**Edge Cases:**

| Scenario | What Happens |
|----------|-------------|
| Token pumps +50% (SCALP was wrong) | TP1 at +10% sells 30%, TP2 at +20% sells 40%, TP3 at +30% sells 20%. Moon bag (10%) rides to +50% with -10% trail from peak. Total captured: ~+23% weighted avg. Not great vs SWING, but still profitable. |
| Token drops immediately after entry | -12% hard stop. Maximum loss: -12%. |
| Token stalls at +8% for 1 hour | Time-based exit at 2h if no TP hit. But +8% is below TP1 (+10%), so it would exit at +8% on the time rule. |
| Token hits +10%, sells 30%, then reverses | Remaining 70% hits -12% stop. Net result: 30% × +10% = +3%, 70% × -12% = -8.4%. Total: -5.4%. Better than current -15% to -22% full loss. |
| Support breaks 2% below entry | -12% stop catches it. If chart-based stops are added later (Phase 2), would exit at -2% instead. |

#### 4.2.2 SWING MODE

**Definition:** A medium-duration trade targeting 20-60% ROI where the token has healthy trend structure with room to move.

**AI Selection Criteria (quantified):**
- At least 5m AND 15m timeframes show bullish or neutral structure
- Volume is moderate and steady (not collapsing, not spiking vertically)
- Token has a higher-low structure visible on 5m or 15m chart
- Support/resistance range offers 30-60% upside
- Social engagement score 30-70 (moderate activity)

**Entry Conditions:**
- Standard AI BUY gates apply
- Default mode — any BUY where AI doesn't specify or specifies invalid mode gets SWING

**TP Ladder:**

| Level | ROI Trigger | Action | Sell % of REMAINING | Cumulative Sold |
|-------|------------|--------|---------------------|-----------------|
| TP1 | +20% | TP_DYNAMIC | 25% of remaining (= 25% of total) | 25% |
| TP2 | +40% | TP_DYNAMIC | 33% of remaining (= 25% of total) | 50% |
| TP3 | +60% | TP_DYNAMIC | 40% of remaining (= 20% of total) | 70% |
| TP4 | +80% | TP_DYNAMIC | 50% of remaining (= 15% of total) | 85% |
| Moon bag | Trail -12% from peak | FULL_EXIT | 100% of remaining (= 15% of total) | 100% |

**Exit percentage modulation:**
- SWING uses momentum-modulated exit percentages. If momentum score ≥ 75 (strong), reduce exit % by 30% (sell less, let it run). If momentum score < 35 (weak), increase exit % by 25% (sell more, protect profits).
- Example: TP1 base is 25%. Strong momentum → sell 17%. Weak momentum → sell 31%.
- Rationale: SWING tokens might turn into runners. Momentum modulation lets us adapt without requiring a mode change.

**Stop Logic:**
- MODE_B behavior: soft stop at -15% (enter 15-min cooldown), hard floor at -22%.
- OVERRIDE: If `tp_mode = SWING`, change the hard floor from -22% to -18%.
- Rationale: -18% gives enough room for memecoin volatility but is tighter than the current -22%.
- After TP1 taken: tighten max drawdown from peak to -15% (instead of -25%). This means if the token hit +20% (TP1), we will not let it go below +5%.

**Time Logic:**
- Maximum monitoring duration: 6 hours (standard — same as current system).
- No special time-based exits for SWING. The existing TP/stop/momentum decay system handles all exits.

**Edge Cases:**

| Scenario | What Happens |
|----------|-------------|
| Token pumps +100% (SWING was conservative) | TP1-4 capture most of the move. Moon bag (15%) rides to +100% with -12% trail. After TP4 at +80%, remaining 15% exits when price drops 12% from peak. Total captured: ~+50% weighted avg. |
| Token drops to -18% immediately | Hard floor exit at -18%. Maximum loss: -18%. |
| Token pumps +25%, takes TP1, then stalls | Momentum decay exit fires (volume -30%, price stall). Sells 50% of remaining 75% = 37.5%. Net: 25% sold at +20% + 37.5% sold at ~+15% (where stall detected) = still profitable. |
| MODE_C promotion happens | If token hits +40% ROI (or TP1 taken + strong momentum), stop_mode promotes to MODE_C. TP mode (SWING) is still used for TP thresholds, but stop-loss switches to structural (MODE_C behavior). See conflict resolution in Section 4.7. |

#### 4.2.3 RUNNER MODE

**Definition:** A high-conviction breakout trade targeting 60-200%+ ROI where multi-timeframe alignment and volume expansion suggest a major move.

**AI Selection Criteria (quantified):**
- 3+ timeframes bullish or neutral (no bearish higher TFs)
- Volume is expanding (current volume > 1.5x average on 15m or 1h)
- Holder growth is positive (more buyers than sellers in recent window)
- Social engagement score > 60
- Price structure shows breakout above prior resistance with volume confirmation

**Entry Conditions:**
- Standard AI BUY gates apply PLUS:
  - quality_score ≥ 75 (enforced by backend — AI can suggest RUNNER but backend demotes if score too low)
  - timing_score ≥ 65 (enforced by backend)
- If AI suggests RUNNER but scores don't meet thresholds → downgrade to SWING silently
- Expected frequency: < 20% of BUY signals. If > 20% in a 24h period, flag in hourly report.

**TP Ladder:**

| Level | ROI Trigger | Action | Sell % of REMAINING | Cumulative Sold |
|-------|------------|--------|---------------------|-----------------|
| TP1 | +30% | TP_DYNAMIC | 15% of remaining (= 15% of total) | 15% |
| TP2 | +60% | TP_DYNAMIC | 18% of remaining (= 15% of total) | 30% |
| TP3 | +100% | TP_DYNAMIC | 21% of remaining (= 15% of total) | 45% |
| TP4 | +150% | TP_DYNAMIC | 27% of remaining (= 15% of total) | 60% |
| TP5 | +200% | TP_DYNAMIC | 38% of remaining (= 15% of total) | 75% |
| Moon bag | Trail -10% from peak | FULL_EXIT | 100% of remaining (= 25% of total) | 100% |

**Exit percentage modulation:**
- RUNNER uses aggressive momentum modulation. If momentum score ≥ 75, exit % drops by 50% (sell HALF the planned amount). If momentum score < 35, use full base amount.
- Example: TP1 base is 15%. Strong momentum → sell 8%. This lets the position ride longer.
- Rationale: RUNNER is about capturing 100%+ moves. Over-selling on the way up defeats the purpose.

**Stop Logic (3 phases):**

| Phase | Condition | Stop Level |
|-------|-----------|-----------|
| Phase 1: Pre-TP1 | No TP taken yet | -15% hard stop |
| Phase 2: Post-TP1 | TP1 taken (sold 15%) | Breakeven (0% ROI) — never lose money after first profit |
| Phase 3: Post-TP2 | TP2 taken (sold 30%) | Trail -10% from peak ROI |

**Implementation detail for breakeven stop:** After TP1 fires, set `state.runner_breakeven_active = True`. In the hybrid stop check, if `tp_mode == RUNNER` AND `runner_breakeven_active == True` AND `current_roi <= 0%`, trigger FULL_EXIT with reason "RUNNER breakeven stop."

**Time Logic:**
- Maximum monitoring duration: 12 hours (extended — runners need time).
- No time-based exit for RUNNER unless all TPs are exhausted.
- If all 5 TPs have fired AND the moon bag trail hasn't triggered after 12 hours, exit remaining at market.

**Edge Cases:**

| Scenario | What Happens |
|----------|-------------|
| Token is actually a SCALP (AI misclassified) | -15% hard stop pre-TP1. Loss: -15%. This is 3% worse than SCALP's -12% stop. Acceptable risk for the upside of correctly identifying runners. |
| Token pumps +35%, takes TP1, then drops to 0% | TP1 sells 15% at +30%. Breakeven stop activates. Remaining 85% exits at 0%. Net: 15% × +30% = +4.5% profit. Still positive. |
| Token pumps +300% | TP1-5 fire progressively. Moon bag (25%) catches the parabolic move. Total captured: ~+110% weighted avg. This is the jackpot scenario. |
| MODE_C promotion | RUNNER tokens will naturally get promoted to MODE_C after TP1. MODE_C structural exits (higher-low breaks, volume collapse) become the stop mechanism. RUNNER TP thresholds continue to be used for profit-taking levels. No conflict. |

---

### 4.3 Execution Engine Logic {#43-execution-engine}

#### 4.3.1 Signal Processing Flow

```
[Token passes security gate]
    ↓
[AI evaluates token]
    ↓
[AI returns: decision, tp_mode, scores, reasoning]
    ↓
[VALIDATION LAYER]
    ├── Parse tp_mode → validate enum → default SWING if invalid
    ├── RUNNER guardrail: demote if quality < 75 OR timing < 65
    ├── Score validation: BUY requires quality ≥ 60, timing ≥ 60, confidence ≥ 60
    └── Result: validated {decision, tp_mode, scores, position_size}
    ↓
[POST-AI GATES]
    ├── Quality floor: quality < 55 → SKIP
    ├── Confidence floor: confidence < 50 → SKIP
    ├── Stale price: price moved >15% → BLOCK
    └── Deduplication: already signaled → BLOCK
    ↓
[BUY SIGNAL SENT TO TELEGRAM]
    - Display: tp_mode with emoji and target levels
    - Display: quality/timing scores, position size, reasoning
    ↓
[START MONITORING]
    - Create TrackingState with ai_tp_mode set (IMMUTABLE)
    - tp_mode is stored and never changed during the position's lifetime
    - Initialize monitoring session with session_id
    ↓
[MONITORING LOOP — every 15-300 seconds]
    - Fetch price, market cap, liquidity
    - Run exit system evaluate() with tracking_state
    - tp_mode read from tracking_state → selects TP ladder
    - Stop mode classified reactively (MODE_A/B/C) as before
    - EXIT or HOLD decision made
```

#### 4.3.2 How `tp_mode` Integrates Into Exit Evaluation

The exit system's `evaluate()` function currently selects TP thresholds based on `stop_mode`. With tp_mode, the selection logic changes:

```
CURRENT:
    if stop_mode == MODE_A → use mode_a_thresholds (+25/+40/+65/+90/+130)
    if stop_mode == MODE_B → use mode_b_thresholds (+30/+55/+85/+130/+180)
    if stop_mode == MODE_C → use structural exit (no fixed thresholds)

PROPOSED:
    if tracking_state.ai_tp_mode exists AND is valid:
        if stop_mode == MODE_C:
            # MODE_C still uses structural exit system for STOP behavior
            # BUT TP thresholds come from tp_mode (SCALP/SWING/RUNNER)
            # This is the ONLY overlap — see Section 4.7 for conflict resolution
            use tp_mode thresholds for TP levels
            use MODE_C structural exit for stop behavior
        else:
            use tp_mode thresholds for BOTH TP levels AND stop levels
    else:
        fall back to current stop_mode-based thresholds (backwards compatible)
```

#### 4.3.3 Position Sizing (Unchanged)

Position sizing remains driven by quality + timing scores, NOT by tp_mode:

| Scores | Size | Rationale |
|--------|------|-----------|
| Quality ≥ 75 AND Timing ≥ 75 | FULL | High conviction regardless of mode |
| Quality ≥ 55 AND Timing ≥ 55 | HALF | Moderate conviction |
| Otherwise | QUARTER | Low conviction |

SCALP tokens can be FULL size if scores are high. RUNNER tokens can be QUARTER size if scores are marginal (but RUNNER requires quality ≥ 75, so minimum size is typically HALF).

---

### 4.4 State Machine / Lifecycle {#44-state-machine}

#### 4.4.1 Position Lifecycle States

```
┌─────────┐     TP or stop      ┌──────────┐
│  ENTRY  │ ───triggers───────→ │  EXITED  │
│         │                     │          │
└────┬────┘                     └──────────┘
     │
     │ monitoring starts
     ▼
┌──────────────┐
│ EARLY PHASE  │ ← First 5 minutes. Limited exits allowed.
│              │   Only: rug detection, hard pain cap, -12% SCALP stop
│              │   Retest immunity may be active
└──────┬───────┘
       │
       │ 5 minutes elapsed OR TP1 hit OR stop hit
       ▼
┌──────────────┐
│ ACTIVE PHASE │ ← Main trading phase. All exits enabled.
│              │   Stop mode classification runs every tick.
│              │   TP ladder applies based on tp_mode.
│              │   Momentum decay exit active.
└──────┬───────┘
       │
       │ TP1 triggered (any mode)
       ▼
┌──────────────┐
│ PROFIT PHASE │ ← At least one TP taken.
│              │   SCALP: continue taking TPs aggressively
│              │   SWING: tighten trailing stop, continue TPs
│              │   RUNNER: move stop to breakeven, continue TPs
│              │   MODE_C promotion may activate
└──────┬───────┘
       │
       │ (ONLY for RUNNER/SWING with strong momentum)
       │ Multiple TPs taken + momentum still strong
       ▼
┌──────────────┐
│ RUNNER PHASE │ ← MODE_C structural exit system takes over stops.
│              │   TP thresholds still from tp_mode.
│              │   Moon bag trailing stop active.
│              │   Only structural breaks cause exit.
└──────┬───────┘
       │
       │ All triggers fire OR stop hit OR time limit
       ▼
┌──────────────┐
│    EXITED    │ ← Position fully closed.
│              │   Final ROI recorded.
│              │   tp_mode accuracy logged.
└──────────────┘
```

#### 4.4.2 State Transition Rules

| From | To | Trigger | Conditions |
|------|----|---------|------------|
| ENTRY | EARLY PHASE | Monitoring starts | Always |
| EARLY PHASE | ACTIVE PHASE | Time > 5min OR TP1 hit OR stop hit | Automatic |
| EARLY PHASE | EXITED | Rug detection, hard pain cap, SCALP -12% stop | Emergency only |
| ACTIVE PHASE | PROFIT PHASE | First TP fires | cumulative_tp > 0 |
| ACTIVE PHASE | EXITED | Stop-loss hit (mode-specific threshold) | ROI ≤ stop level |
| ACTIVE PHASE | EXITED | Time limit (SCALP: 2h, SWING: 6h, RUNNER: 12h) | No TP taken + time exceeded + ROI evaluation |
| PROFIT PHASE | RUNNER PHASE | MODE_C promotion + tp_mode is SWING or RUNNER | ROI ≥ 40% OR strong momentum after TP1 |
| PROFIT PHASE | EXITED | All TPs taken + trailing stop triggered | Moon bag exit |
| PROFIT PHASE | EXITED | Stop-loss hit (post-TP tightened) | ROI ≤ post-TP stop level |
| RUNNER PHASE | EXITED | Structural breakdown (higher-low breaks) | MODE_C exit criteria met |
| RUNNER PHASE | EXITED | Moon bag trailing stop triggered | Trail -10% from peak |
| ANY | EXITED | Rug detection | Liquidity drop >95% |
| ANY | EXITED | Hard pain cap | ROI < -35% with no recovery |

#### 4.4.3 State Tracking in TrackingState

New fields needed:

```python
# TP Mode (set at entry, IMMUTABLE)
ai_tp_mode: str = "SWING"           # SCALP, SWING, or RUNNER

# Lifecycle state (derived from conditions, not stored directly)
# Lifecycle is computed each tick based on:
#   - time since entry (EARLY vs ACTIVE)
#   - tp_fires_count > 0 (PROFIT)
#   - stop_mode == MODE_C AND tp_fires_count > 0 (RUNNER PHASE)

# RUNNER-specific
runner_breakeven_active: bool = False  # Set True after RUNNER TP1 fires
```

---

### 4.5 Risk Management {#45-risk-management}

#### 4.5.1 Maximum Loss Per Trade

| Mode | Pre-TP Max Loss | Post-TP1 Max Loss | Post-TP2 Max Loss |
|------|----------------|-------------------|-------------------|
| SCALP | -12% (hard stop) | -12% on remaining 70% (net: ~-5% total after +10% TP1 profit) | -12% on remaining 30% (net: positive after TP1+TP2 profits) |
| SWING | -18% (hard floor) | -15% drawdown from peak (floor at ~+5% after TP1 at +20%) | -15% drawdown from peak |
| RUNNER | -15% (hard stop) | 0% (breakeven stop) | Trail -10% from peak (minimum breakeven) |

**Worst case losses:**
- SCALP: -12% of position value
- SWING: -18% of position value
- RUNNER: -15% of position value (pre-TP1)

Compare to current system: -22% (MODE_B hard floor). All three modes are tighter.

#### 4.5.2 Position Sizing (unchanged)

Stays based on quality + timing scores. Not affected by tp_mode.

#### 4.5.3 Exposure Limits (unchanged)

Maximum 5 concurrent positions (existing limit). Not affected by tp_mode.

---

### 4.6 Event System {#46-event-system}

#### 4.6.1 Events and Their Actions

| Event | How Detected | Which Modes Affected | Action |
|-------|-------------|---------------------|--------|
| **TP_LEVEL_HIT** | current_roi ≥ tp_threshold AND tp not already fired | ALL | Sell configured % of remaining position. Update tp_fires_count. |
| **HARD_STOP_HIT** | current_roi ≤ mode stop threshold | ALL | FULL EXIT. Log stop reason. |
| **BREAKEVEN_STOP_HIT** | current_roi ≤ 0% AND runner_breakeven_active | RUNNER only | FULL EXIT. Log "runner breakeven." |
| **TRAILING_STOP_HIT** | current_roi < (peak_roi - trail_pct) AND all TPs exhausted | ALL (different trail %) | EXIT remaining (moon bag). |
| **SUPPORT_BREAK** | price > 5% below identified support | ALL | FULL EXIT (existing Layer 3). |
| **RUG_DETECTED** | liquidity drop > 95% OR zero liquidity | ALL | FULL EXIT immediately. |
| **HARD_PAIN_CAP** | ROI < -35% with no recovery signs | ALL | FULL EXIT immediately. |
| **MOMENTUM_DECAY** | volume -30% + price range <3% over 3 candles + peak ≥ 10% + drawdown ≥ 3% | ALL | Sell 50% of remaining. Fires once. |
| **TIME_LIMIT** | monitoring_duration > mode limit (SCALP: 2h, SWING: 6h, RUNNER: 12h) | ALL | Evaluate ROI → exit or continue (see mode specs). |
| **MODE_C_PROMOTION** | ROI ≥ 40% OR TP1 taken + strong momentum | SWING, RUNNER | Stop mode changes to MODE_C. TP thresholds unchanged. Structural exits take over stops. |
| **STRUCTURAL_BREAKDOWN** | 2+ consecutive HL breaks (MODE_C) | SWING, RUNNER (in RUNNER PHASE) | FULL EXIT. |
| **RETEST_DETECTED** | Declining volume + no lower-low + near support | ALL | BLOCK all exits until retest resolves (max 8 candles). |

#### 4.6.2 Event Priority (Conflict Resolution — See Also 4.7)

Events are evaluated in this exact order. First triggered event wins:

```
Priority 1: RUG_DETECTED               → FULL EXIT (non-negotiable)
Priority 2: HARD_PAIN_CAP              → FULL EXIT (non-negotiable)
Priority 3: HARD_STOP_HIT              → FULL EXIT (non-negotiable, mode-specific threshold)
Priority 4: BREAKEVEN_STOP_HIT         → FULL EXIT (RUNNER only, after TP1)
Priority 5: RETEST_DETECTED            → BLOCK all lower priorities
Priority 6: STRUCTURAL_BREAKDOWN       → FULL EXIT (MODE_C/RUNNER PHASE only)
Priority 7: TP_LEVEL_HIT               → PARTIAL EXIT (sell configured %)
Priority 8: MOMENTUM_DECAY             → PARTIAL EXIT (sell 50%)
Priority 9: TRAILING_STOP_HIT          → EXIT remaining (moon bag)
Priority 10: TIME_LIMIT                → CONDITIONAL EXIT (evaluate ROI)
```

---

### 4.7 Conflict Resolution (Priority Hierarchy) {#47-conflict-resolution}

#### 4.7.1 Core Rule: tp_mode Controls TP Targets, stop_mode Controls Stop Behavior

These are SEPARATE concerns:
- `tp_mode` (SCALP/SWING/RUNNER): Decides WHEN to take profit (at what ROI levels) and how much to sell
- `stop_mode` (MODE_A/MODE_B/MODE_C): Decides HOW to handle losses (hard stop vs cooldown vs structural)

They coexist. They do not replace each other.

#### 4.7.2 Specific Conflicts and Resolutions

**Conflict 1: TP signal triggers BUT momentum is strong**

| Mode | Resolution |
|------|-----------|
| SCALP | Take the TP at full base percentage. SCALP does not modulate for momentum. Rationale: the point of SCALP is to take profit fast. |
| SWING | Take the TP at reduced percentage (momentum modulation applies). If momentum score ≥ 75, sell 30% less than base. Rationale: SWING tokens might run further. |
| RUNNER | Take the TP at heavily reduced percentage (momentum modulation × 0.5). If momentum score ≥ 75, sell only 50% of base. Rationale: RUNNER is about letting winners run. |

**Conflict 2: tp_mode says SCALP (-12% stop) but stop_mode says MODE_B (-15% cooldown, -22% hard)**

Resolution: **tp_mode wins for the stop threshold.** The SCALP -12% hard stop overrides MODE_B's -15% cooldown. Rationale: tp_mode is the trade plan. The trade plan says "this is a quick play with tight stop." MODE_B's -15% cooldown is designed for tokens that might recover — but SCALP explicitly doesn't believe in recovery.

**Conflict 3: tp_mode says SCALP but stop_mode classifies as MODE_A (critical weakness)**

Resolution: **Use the TIGHTER of the two stops.** SCALP = -12%. MODE_A = -15%. SCALP is tighter, so SCALP wins. If a future mode had a stop looser than MODE_A, MODE_A would win (always use the tighter stop).

Rule: `effective_stop = max(tp_mode_stop, stop_mode_stop)` where max means "closest to zero" (least loss).

**Conflict 4: Token gets MODE_C promotion (runner behavior) but tp_mode is SCALP**

Resolution: **tp_mode thresholds still apply for TP levels.** MODE_C changes the STOP behavior (structural exits instead of fixed %), not the TP targets. A SCALP token that somehow hits +40% and gets MODE_C will:
- Continue using SCALP TP thresholds (+10/+20/+30 — already mostly fired by +40%)
- Use MODE_C structural exit for stop behavior (since the token is clearly running)
- Moon bag (10%) gets MODE_C protection

This is correct because: if a "SCALP" is up +40%, the AI misclassified it. MODE_C promotion is the system's self-correction.

**Conflict 5: RETEST_DETECTED while TP should fire**

Resolution: **RETEST blocks TP.** This is existing behavior and is correct. During a retest (declining volume, no lower-low), all TPs are paused. When the retest resolves (bounce or break), TPs resume.

**Conflict 6: MOMENTUM_DECAY fires while TP would also fire on same tick**

Resolution: **TP fires first (higher priority).** TP_LEVEL_HIT (Priority 7) is higher than MOMENTUM_DECAY (Priority 8). If ROI hits a TP threshold on the same tick that momentum decay triggers, the TP sells its configured % first. On the next tick, momentum decay can fire on the remaining position.

---

## 5. FAILURE HANDLING {#5-failure-handling}

### 5.1 AI Failure Modes

| Failure | Detection | Action | Fallback |
|---------|-----------|--------|----------|
| API timeout | OpenAI call takes > 30 seconds | Track error, retry once | If 3+ errors in 10 min → fallback mode (all tokens skip AI) |
| Invalid JSON | json.loads() fails | Retry once with explicit "return JSON only" prompt | If retry fails → SKIP decision |
| Missing `decision` field | Validation check | Return None (hard fail) | Token is SKIPPED (not retried) |
| Missing `tp_mode` field | Validation check | Default to SWING | No retry needed — silent default |
| Invalid `tp_mode` value | Not in SCALP/SWING/RUNNER enum | Default to SWING | No retry needed — silent default |
| RUNNER on weak token | Quality < 75 or timing < 65 | Downgrade to SWING | Logged as TP_MODE_OVERRIDE |
| AI fallback mode active | 3+ API errors in 10-min window | All tokens bypass AI entirely | Route through legacy pipeline (Stages 1-4) |
| Fallback recovery | 5 minutes after last error | Try API again with next token | If success → exit fallback mode |

**Key principle:** tp_mode failure NEVER blocks a trade. It always silently defaults to SWING. This is by design — SWING is the safest middle ground and is essentially the current system's behavior, so defaulting to it is risk-neutral.

### 5.2 Data Failure Modes

| Failure | Detection | Action | Fallback |
|---------|-----------|--------|----------|
| Price fetch fails | DexScreener API error | Retry after 30 seconds | If 3 consecutive failures → skip this monitoring tick |
| Chart analysis fails | ChartAnalyzer exception | Continue without chart data | TP/stop based on ROI only (chart-based features disabled) |
| Support level unknown | chart_result has no support_level | Support break detection disabled | Other exit layers still active |
| Liquidity data missing | API returns 0 or null | Rug detection uses price-only heuristic | 95% price drop in 1 tick → treat as rug |
| Holder data unavailable | Helius API failure | 15% confidence penalty + continue | AI agent receives null for holder data (treated as neutral) |

### 5.3 State Consistency Failures

| Failure | Detection | Action |
|---------|-----------|--------|
| tp_mode not set in TrackingState | `getattr(state, 'ai_tp_mode', None)` returns None | Use SWING thresholds (backwards compatible) |
| tp_fires_count inconsistent | More TP fires than threshold levels | Cap at max TP level for mode, ignore further TPs |
| runner_breakeven_active but not RUNNER | Flag set but mode is SCALP/SWING | Ignore flag (only checked when tp_mode == RUNNER) |
| State file corrupt on restart | JSON decode fails | Re-initialize state from database signal_history record |

### 5.4 Conflicting Signal Handling

| Conflict | Resolution |
|----------|-----------|
| Good structure + bad volume | AI should weight this in scoring. If AI still says BUY, let tp_mode handle exit strategy. SCALP for bad volume, SWING for good volume. |
| Bullish 5m + bearish 1h | Classic SCALP setup. AI prompt explicitly says "if higher TFs bearish → almost always SCALP." |
| Rising price + rising cluster risk | Security gate handles this before AI. If cluster passes security, AI sees the risk profile. If cluster risk increases AFTER entry, stop_mode handles it (MODE_A classification). |
| Post-TP profit erosion | After taking profit, drawdown rules tighten. SCALP: hard stop unchanged. SWING: max drawdown from peak tightens to -15%. RUNNER: breakeven stop activates. |

---

## 6. DATA & FEEDBACK SYSTEM {#6-data-feedback}

### 7.1 Per-Trade Logging (New Fields)

Add to `ai_decisions` table:

| Field | Type | Description |
|-------|------|-------------|
| `tp_mode` | String(10) | AI-selected mode: SCALP, SWING, RUNNER |
| `tp_mode_override` | String(10) | If mode was changed (e.g., RUNNER → SWING) |
| `tp_mode_override_reason` | String(100) | Why it was changed (e.g., "QUALITY_BELOW_75") |

Add to signal_history / monitoring records:

| Field | Type | Description |
|-------|------|-------------|
| `ai_tp_mode` | String(10) | Mode used for this position |
| `tp1_roi` | Float | ROI when TP1 fired (null if never hit) |
| `tp2_roi` | Float | ROI when TP2 fired |
| `tp3_roi` | Float | ROI when TP3 fired |
| `peak_roi` | Float | Maximum ROI during position |
| `final_roi` | Float | ROI at exit |
| `exit_reason` | String(50) | How position was closed |
| `monitoring_duration_min` | Float | How long position was monitored |

### 7.2 Daily Aggregate Metrics (New)

Add to `ai_system_metrics` table or new table:

| Metric | How Calculated | Purpose |
|--------|---------------|---------|
| `scalp_count` | Count of SCALP signals per day | Mode distribution |
| `swing_count` | Count of SWING signals per day | Mode distribution |
| `runner_count` | Count of RUNNER signals per day | Mode distribution |
| `scalp_win_rate` | SCALP signals with final_roi > 0 / total SCALP | Mode accuracy |
| `swing_win_rate` | Same for SWING | Mode accuracy |
| `runner_win_rate` | Same for RUNNER | Mode accuracy |
| `scalp_avg_roi` | Average final ROI for SCALP signals | Mode profitability |
| `swing_avg_roi` | Average final ROI for SWING signals | Mode profitability |
| `runner_avg_roi` | Average final ROI for RUNNER signals | Mode profitability |
| `missed_profit_avg` | Average of (peak_roi - captured_roi) | Are we selling too early? |
| `given_back_avg` | Average of (tp_roi_at_last_tp - final_roi) when final < last_tp | Are we holding too long after TPs? |

### 7.3 Hourly Report Additions

Add to the AI Agent section of the hourly report:

```
🎯 TP MODES (24h):
   SCALP: 6 signals | Win: 67% | Avg ROI: +8.2%
   SWING: 3 signals | Win: 33% | Avg ROI: +12.1%
   RUNNER: 1 signal  | Win: 100% | Avg ROI: +52.0%
   Mode overrides: 2 (RUNNER→SWING)

📊 PROFIT ANALYSIS:
   Avg missed profit: 12% (peak vs captured)
   Avg given-back: 8% (last TP vs final)
```

### 7.4 Calibration Triggers

| Condition | What It Means | Action |
|-----------|--------------|--------|
| Any mode > 70% of signals in 24h | AI is defaulting to one mode (anchoring) | Alert in hourly report. Review prompt. Possible anti-anchoring fix needed. |
| SCALP win rate < 40% over 20+ trades | SCALP stops too tight or TP too aggressive | Review -12% stop. Consider loosening to -15%. Review TP1 (+10%) — maybe +15%. |
| SWING win rate < 30% over 20+ trades | SWING not capturing enough | Review TP1 at +20% — is it too high? Consider +15%. |
| RUNNER win rate < 25% over 10+ trades | RUNNER assigned to wrong tokens | Raise RUNNER guardrail: quality ≥ 80, timing ≥ 70. |
| missed_profit_avg > 30% for SCALP | AI misclassifying runners as SCALP | Review SCALP criteria. Consider adding moon bag upgrade. |
| given_back_avg > 20% for SWING | TPs too far apart or stops too loose | Tighten SWING TP spacing or trailing stop. |

### 7.5 Evaluation Frequency

| What | Frequency | Who |
|------|-----------|-----|
| Hourly report (mode distribution) | Every hour | Automatic |
| Win rate per mode | After every 10 trades | Automatic (computed in report) |
| Threshold adjustment review | Weekly (manual) | Human expert |
| Mode criteria review | After 50 trades | Human expert with data |

---

## 7. SELF-CRITICISM — WHAT COULD GO WRONG {#7-self-criticism}

### 7.1 "Can the AI REALLY distinguish modes reliably?"

**Honest assessment: MUCH MORE LIKELY NOW — but not guaranteed.**

Evidence FOR:
- The anti-anchoring fix produces varied scores (67, 75, 60, 64 in latest batch). If scores can vary, modes can vary.
- The criteria are based on objective data the AI receives: timeframe directions, volume numbers, holder counts, social scores. These are numbers, not subjective feelings.
- **NEW (V2.0):** With the `mode_signals` section, the AI receives pre-computed boolean flags like `near_resistance`, `breakout_detected`, `multi_tf_alignment`. These are DETERMINISTIC — same data always produces same flags. The AI just needs to MAP flags to modes, which is much simpler than deriving patterns from raw data.

Evidence AGAINST:
- We JUST discovered the AI was copying example values for every token. Mode selection could suffer the same anchoring — it might default to SWING every time.
- GPT-4o-mini is a small, fast model. Even with pre-computed signals, it might still fail to combine them correctly.
- The reasoning text is still generic ("strong liquidity and social engagement") — suggesting shallow analysis.

**Risk mitigation:**
1. Monitor mode distribution hourly. Flag if any mode > 70% in 24h.
2. Default to SWING (safest) on any failure or ambiguity.
3. Backend guardrails prevent RUNNER misassignment (quality ≥ 75 required).
4. Even if AI anchors on SWING 60% of the time: SWING thresholds (+20/+40/+60/+80) are BETTER than current MODE_B (+30/+55/+85/+130). We still improve.

**Worst case impact:** AI always picks SWING. We essentially just replace the current TP ladder with a slightly better one. No harm done, small improvement. System can only improve from here, never get worse.

### 7.2 "Are we overfitting to 12 trades?"

**Honest assessment: YES, probably.**

12 trades is not enough to draw statistical conclusions. The next 12 might show:
- 5 genuine runners (invalidates aggressive SCALP focus)
- All tokens pumping 30-50% (SWING would be optimal, SCALP too aggressive)
- Market conditions change entirely

**Risk mitigation:**
1. The 3-mode system is flexible by design. It doesn't assume a distribution — the AI adapts to what it sees.
2. Calibration triggers (Section 6.4) will alert us if mode accuracy is poor.
3. We start with SWING as default (safest). SCALP and RUNNER are used only when the AI has clear evidence.

### 7.3 "Are the thresholds arbitrary?"

**Honest assessment: PARTIALLY.**

- SCALP TP1 at +10%: Based on observation that bounce plays give 10-25%. But +10% might be too early — maybe +15% is better.
- SCALP stop at -12%: Based on "tighter than current -22% but room for volatility." But why -12% and not -10% or -15%?
- SWING stop at -18%: Based on "tighter than -22% but wider than SCALP's -12%." But the exact number is somewhat arbitrary.
- RUNNER breakeven after TP1: This is a well-established trading principle and is NOT arbitrary.

**The honest truth:** All percentage-based thresholds are educated guesses until we have data. The STRUCTURE of the system (different modes with different TPs and stops) is sound. The SPECIFIC NUMBERS will need calibration after 30-50 trades.

**What would be better:** Chart-based thresholds (stop below support, TP at resistance) instead of fixed percentages. But this adds significant complexity and depends on chart analysis accuracy. Recommended for Phase 2 after basic TP modes are validated.

### 7.4 "What if the dynamic exit % modulation adds more harm than good?"

In the current code, when a TP level triggers, the exit percentage is modulated by momentum score. For SCALP, I initially proposed modulating, but Section 4.2.1 now specifies FIXED percentages for SCALP.

For SWING and RUNNER, modulation means:
- Strong momentum → sell less at each TP level
- This could lead to still holding 60%+ of the position when the token reverses

**Counter-argument:** The existing MODE_C promotion already handles this. If a SWING token has strong momentum, it gets MODE_C, which uses structural exits (higher-low breaks) instead of fixed stops. The remaining position is protected by structure, not by a percentage.

**Remaining risk:** What if momentum is "strong" but actually peaking? The momentum score would say "don't sell," but the token is about to reverse. This is the fundamental limitation of momentum-based systems — they're lagging indicators.

**Mitigation:** Momentum decay exit catches this specific pattern (volume dropping + price stalling = momentum dying).

### 7.5 "What about the SCALP time-limit exit?"

Section 4.2.1 proposes: exit SCALP positions after 2 hours if no TP hit.

**Challenge:** This could force exits at -3% when the token is about to move. Pump.fun tokens can consolidate for hours before breaking out.

**Counter-challenge:** If a SCALP token hasn't moved in 2 hours, the AI's thesis was wrong. Holding longer is not the SCALP philosophy — that's a SWING behavior. If we want to hold longer, the AI should have classified it as SWING.

**My position:** The time limit is correct for SCALP conceptually, but 2 hours might be too aggressive. Could be 3-4 hours instead. This needs expert input.

### 7.6 "What if we build this and the AI's mode selection provides zero alpha?"

This is the nuclear worst case: the AI's mode selection is random noise. SCALP/SWING/RUNNER are assigned with no correlation to actual token behavior.

**Impact:** Random assignment means:
- Some runners get SCALP (exit too early, miss profits)
- Some scalps get RUNNER (hold too long, take bigger losses)
- Net effect: roughly zero improvement, possibly slightly worse

**Why I think this WON'T happen:**
1. Even if the AI doesn't perfectly classify, it has SOME signal. Bearish 1h + weak volume = more likely SCALP. This isn't hard to detect from the data.
2. The RUNNER guardrail (quality ≥ 75) means low-quality tokens CAN'T get RUNNER. This alone provides useful filtering.
3. Default SWING is better than current MODE_B thresholds. Even random assignment of 30% SCALP + 30% RUNNER around a SWING base should be roughly neutral.

**But I could be wrong.** This is why the monitoring system (Section 6) is critical. After 30 trades, we will KNOW if modes add value.

---

## 8. OPEN QUESTIONS FOR EXPERT {#8-open-questions}

### Q1: Should SCALP Use Fixed or Modulated Exit Percentages?

**Current proposal:** SCALP uses FIXED exit percentages (no momentum modulation).
**Alternative:** SCALP uses light modulation (strong momentum → sell 15% less).
**My preference:** Fixed. SCALP means "take profit fast." If we start modulating, we're diluting the SCALP philosophy.
**Risk of fixed:** If a SCALP token turns into a runner, we sell too aggressively. But the 10% moon bag provides partial protection.

### Q2: Is the RUNNER Guardrail Strict Enough?

**Current:** RUNNER requires quality ≥ 75 AND timing ≥ 65.
**Alternative 1:** Raise to quality ≥ 80 AND timing ≥ 70 (stricter — fewer RUNNERS, but more accurate).
**Alternative 2:** Add volume requirement: 15m volume must be above average (cannot be RUNNER with declining volume).
**My preference:** Start with current guardrail. Tighten after data if RUNNER win rate < 25%.

### Q3: Is the SCALP Time Limit Correct?

**Current proposal:** 2 hours, then evaluate and exit.
**Alternative 1:** 3 hours (more room for consolidation).
**Alternative 2:** No time limit for SCALP — let stop-loss and other exits handle it.
**Alternative 3:** Time limit only applies if ROI < +5% (if it's moving, let it continue).
**My preference:** Alternative 3. If the token is up +7% but hasn't hit TP1 (+10%) yet after 2 hours, don't exit — it's moving in the right direction. Only time-exit if it's stalling near zero.

### Q4: Should We Start With 2 Modes or 3?

**Current proposal:** SCALP + SWING + RUNNER from day one.
**Alternative:** SCALP + SWING only. Add RUNNER after 50 trades of data.
**Argument for 3:** RUNNER is already partially handled by MODE_C promotion (existing system). Adding RUNNER mode just makes it predictive instead of reactive. Low additional risk.
**Argument for 2:** Simpler. Less for the AI to get wrong. SWING with MODE_C promotion already covers the runner case.
**My preference:** Start with 3. RUNNER guardrail is strict enough to prevent misassignment. If we start with 2, we lose the breakeven-after-TP1 feature (which is RUNNER-specific and very valuable).

### Q5: Should Stops Be Chart-Based (Below Support) or Fixed Percentage?

**Current proposal:** Fixed percentage (-12%, -18%, -15%).
**Alternative:** Stop at X% below nearest support level.
**Advantage of chart-based:** GEM ALARM's support was ~5% below entry. A chart-based stop would have exited at -5% instead of -40%.
**Disadvantage of chart-based:** Requires accurate support detection. If ChartAnalyzer misidentifies support, the stop is wrong.
**My preference:** Start with fixed percentages. Add chart-based stops in Phase 2 after validating that the ChartAnalyzer's support levels are reliable. Could implement as: `effective_stop = max(fixed_mode_stop, support_level - 5%)` — use whichever is tighter.

### Q6: How Should We Handle the Code Already Written?

**Context:** 7 files were changed prematurely (before this spec was written).
**Option A:** Keep the code and modify to match this spec.
**Option B:** Revert all changes and rebuild from this spec.
**My preference:** Option A — the basic plumbing (schema field, validation, state field, data flow) is correct. The specific thresholds and behaviors need adjustment based on this spec and expert feedback. A full revert would waste the correct structural work.

### Q7: Should the Moon Bag Have a Minimum Hold Time?

**Not currently specified.** After all TPs fire, the moon bag (10% SCALP, 15% SWING, 25% RUNNER) rides with a trailing stop.
**Question:** Should the moon bag be forced to hold for at least X minutes after the last TP, to avoid immediate trailing-stop-out on a normal pullback after the TP sell?
**My instinct:** Yes, 5-10 minutes minimum hold. But this adds complexity.

### Q8: What Happens to the Existing Universal +20% TP?

**Current system has a Universal +20% TP that sells 30% of any position at +20% regardless of mode.**
**Problem:** This conflicts with SCALP (which already has TP2 at +20%) and RUNNER (which doesn't want to sell 30% at +20%).
**Proposal:** Remove the Universal +20% TP when tp_mode is active. Each mode has its own first TP. The universal TP is only for legacy pipeline tokens (when USE_AI_AGENT is false).
**Risk:** Legacy tokens lose the +20% safety net. But legacy pipeline is rarely used now.

### Q9: Are the Proposed `mode_signals` Sufficient or Over-Engineered?

**Context:** Section 2.10 proposes adding 10 pre-computed boolean/string fields to help the AI select modes.
**Risk of too many:** The AI might get confused by redundant signals (e.g., `near_resistance` overlaps with `resistance_distance_pct` which is already in `technical`).
**Risk of too few:** Without pre-computed signals, the AI must derive patterns from raw data, which is inconsistent.
**Alternative 1:** Only add the 3 most impactful: `breakout_detected`, `multi_tf_alignment`, `structure_type`. Keep the rest as existing raw fields.
**Alternative 2:** Add all 10 and let the AI weight them. Remove or simplify if distribution monitoring shows the AI ignores them.
**My preference:** Start with all 10. They're cheap to compute (no new API calls), and removing unused ones later is trivial. Better to over-inform than under-inform the AI.

### Q10: Should We Add `distance_from_ath_pct` Despite the Data Source Challenge?

**Context:** Knowing how far a token is from its ATH is very useful for mode selection (50% off ATH = pullback/SCALP, at ATH = breakout/RUNNER). But ATH is not currently tracked in the data collector.
**Option A:** Compute ATH from `candle_analysis.high` (session high from available 5m candles). This is NOT true ATH — just the high of the available candle window (up to 5 hours). Good enough?
**Option B:** Add a dedicated ATH fetch (e.g., from DexScreener which sometimes reports ATH). Adds API dependency.
**Option C:** Skip it. `distance_from_session_high_pct` covers most of the use case.
**My preference:** Option A with renamed field `distance_from_session_high_pct` (already proposed). It's not ATH but it captures the useful signal of "how far from the recent high" which is what matters for fresh Pump.fun tokens.

---

*End of specification document. Every decision, threshold, edge case, failure mode, and input data field defined above needs expert review before implementation begins.*
