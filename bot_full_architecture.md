# Solana Memecoin Discovery Bot — Full Architecture Documentation

> **Generated:** April 2, 2026
> **Purpose:** Complete technical reference for understanding, debugging, and optimizing every component of the autonomous Pump.fun trading signal bot.

---

## Table of Contents

1. [High-Level Overview](#1-high-level-overview)
2. [Full Pipeline Breakdown (Stage 0–4)](#2-full-pipeline-breakdown)
3. [AI System](#3-ai-system)
4. [Signal System](#4-signal-system)
5. [Token Lifecycle / State Management](#5-token-lifecycle--state-management)
6. [Data & Metrics](#6-data--metrics)
7. [Logging System](#7-logging-system)
8. [Known Issues / Edge Cases](#8-known-issues--edge-cases)
9. [Code Structure](#9-code-structure)
10. [Config / Parameters](#10-config--parameters)

---

## 1. High-Level Overview

### What the Bot Does

This is an autonomous cryptocurrency trading signal bot focused exclusively on **Pump.fun tokens** on the Solana blockchain. It discovers new tokens, filters them through a multi-stage pipeline, analyzes them with AI pattern matching, and sends BUY signals via Telegram. After entry, it monitors positions with a layered exit system that manages take-profit and stop-loss decisions.

### Main Goal

Find high-ROI memecoins early (within 1–24 hours of creation) with 100%+ upside potential while avoiding losses greater than 50%. The system targets ~10 signals per day with quality over quantity, prioritizing sustainable gains.

### General Pipeline Flow

```
Discovery → Volume Gate → Security Gate → Pipeline Entry
    ↓
Stage 1 (Lifecycle Classification) → Stage 2 (Pattern/Pressure) → Stage 3 (Safety Gates) → Stage 4 (Scoring/Entry)
    ↓
SuperAI Analysis → Conviction System → Signal Send → Position Monitoring → Layered Exit
```

### Deployment Model

- **Runtime:** Reserved VM web server, gunicorn `main:app` on port 5000
- **Bot Startup:** Only activates when `REPLIT_DEPLOYMENT` environment variable is set (daemon thread via `start_bot_with_lock()`)
- **Database:** PostgreSQL for persistent storage
- **Communication:** Telegram Bot API for signal delivery to admin channel `-1002792384211`

---

## 2. Full Pipeline Breakdown

### Stage 0 — Discovery

#### Data Source

**Primary API:** Solana Tracker API (`https://data.solanatracker.io/search`)

The bot uses a centralized `SolanaTrackerKeyManager` with automatic fallback to backup API keys on 403 errors.

#### Discovery Strategy Rotation

The discovery engine cycles through 6 strategies to ensure broad token coverage:

| # | Strategy | Description |
|---|----------|-------------|
| 1 | High Volume Page 1 | Top volume tokens, first page |
| 2 | High Volume Page 2 | Top volume tokens, second page |
| 3 | Newest Tokens Page 1 | Recently created tokens, first page |
| 4 | Newest Tokens Page 2 | Recently created tokens, second page |
| 5 | Market Cap Focused | Sorted by market cap within range |
| 6 | Liquidity Focused | Sorted by liquidity ratio |

#### Discovery Frequency

- Main loop runs continuously with a **3-minute sleep** between discovery cycles
- Every **30 minutes**, the `processed_tokens` cache is cleared to allow re-processing of previously seen tokens

#### Platform Lock

Strictly limited to **Pump.fun** tokens only (`dexId: "pumpfun"`). Valid identifiers: `pump`, `pumpswap`, `pump.fun`, `pumpfun`. DexScreener and Birdeye discovery fallbacks are explicitly disabled for security — Pump.fun's built-in liquidity lock is the foundation of the bot's rug protection.

#### Pre-Pipeline Filters (Server-Side)

These hard filters are applied in the API request itself:

| Filter | Threshold | Notes |
|--------|-----------|-------|
| Min Market Cap | $80,000 | Lowered from $100k to catch early stable growth |
| Max Market Cap | $400,000 | Upper bound to focus on early-stage tokens |
| Min Liquidity | $5,000 | Basic rug protection |
| Min 5m Volume | $3,000 | Activity floor |
| Min Age | 60 minutes | Avoids launch chaos |
| Max Age | 24 hours | Focus on early opportunities |

#### Volume/Liquidity Ratio Check (Normalization)

Dynamic thresholds vary by token age to catch artificial volume:

| Token Age | Max Volume/MC Ratio |
|-----------|---------------------|
| < 1 hour | 120x |
| 1–6 hours | 80x |
| 6–24 hours | 45x |

**Hard Block:** If Liquidity < 8% of MC AND Volume > 200x, the token is blocked.

#### Early Deduplication

Before consuming further API calls, the `discovery_deduplicator` blocks tokens that have already been signaled or are currently being monitored.

#### Rejection Cooldown

Tokens previously hard-blocked (e.g., for "Vertical Dumps" or "Dead Structure") are cached for **15–60 minutes** to skip redundant evaluations. The cooldown duration varies by rejection reason.

---

### Stage 1 — Initial Filtering (Bad Phase / Regime Filter)

**Purpose:** Block tokens in obviously bad lifecycle phases before spending compute on technical analysis.

**File:** `token_stage_classifier.py` (classification), `entry_gates.py` (Gate D — blow-off detection)

#### Lifecycle Stage Classification

The `classify_token_stage()` function categorizes each token into one of these phases using 5-minute candle data:

**Good Stages (pass to Stage 2):**
- `launch` — First minutes of trading
- `shakeout` — Healthy pullback/consolidation after initial pump
- `accumulation` — Sideways building with increasing volume
- `pre_breakout` — Compression before breakout
- `breakout` — Active price expansion
- `trend` — Sustained higher-highs and higher-lows
- `reclassified_bounce` — Bounce from key level
- `reclassified_pressure` — Building buying pressure

**Bad Stages (blocked at Stage 1):**
- `blow_off` / `blow-off` / `blowoff` — Parabolic spike exhaustion
- `distribution` — Post-pump selling phase
- `dump` — Active downtrend
- `dead` — No meaningful activity

#### Blow-Off Top Detection (Gate D)

**Conditions — ALL must be true simultaneously:**

| Condition | Threshold | Description |
|-----------|-----------|-------------|
| 3-Candle Gain | > 30% | Rapid price expansion in a 3-candle window within the last 6 candles |
| Lower High | Current high < 98% of spike peak | The top has been put in |
| Price Off Spike | Current close < 95% of spike peak | Price is pulling back from spike |
| Volume Intensity | 5m volume > 15% of total MC | Climactic volume event |
| Net Selling | Sell volume > Buy volume (or 2 of last 3 candles are red) | Distribution confirmed |

**Important Limitation:** Gate D does NOT check for higher lows or ascending structure. A token making a healthy staircase pattern can be flagged if any 3-candle window shows 30%+ gain. This is a known false-positive source.

#### Distribution Detection

A token is classified as `distribution` when:
- Prior pump exceeded a threshold (e.g., +100%)
- Current price is at 60–85% of ATH (selling from the top)
- Volume is declining (vol_slope negative, typically -40% or worse)

#### Dead Rebound Detection

Triggered by `LIVE_REGIME_DEAD_REBOUND`:
- Token had a significant pump (e.g., +173%)
- Currently at a low percentage of ATH (e.g., 48%)
- Significant time since peak (e.g., 56 minutes)
- Volume is stable but not expanding — "dead cat bounce" territory

#### Dump/Bleed-Out Detection

Conditions:
- Current price at a low ATH ratio (e.g., 55% of ATH)
- Multiple lower lows (e.g., 2+)
- Negative volume slope

---

### Stage 2 — Pattern / Pressure Detection

**Purpose:** Determine whether the token has visible technical structure (patterns, trendlines, support levels) that justify an entry.

**Files:** `bullish_pattern_detector.py`, `entry_gates.py` (Stage 2 section in `_run_stages_2_to_4`)

#### Pattern Detection (BullishPatternDetector)

The detector analyzes the most recent 20–40 candles to identify one of 8 specific bullish formations:

**Tier 1 (Weight 25 — Highest Reliability):**
- Ascending Triangle
- Bull Flag

**Tier 2 (Weight 15–20):**
- Staircase (HH+HL series)
- Flat Base
- Falling Wedge
- Liquidity Sweep Reversal

**Tier 3 (Weight 10–12):**
- Double Bottom
- Symmetrical Triangle

#### Detection Process

1. **Extraction:** Converts candle objects into parallel OHLCV lists
2. **Universal Pre-validation:** Every pattern must pass a "noise filter" — average wick/body ratio must be ≤ 1.5
3. **Swing Point Analysis:** Individual detectors use n-bar pivot analysis to find support/resistance touches
4. **Time Compression Factor (TCF):** Confidence is adjusted based on pattern span:
   - 20–40 candles: 1.0x multiplier (ideal)
   - ≤ 5 candles: 0.6x multiplier (heavy penalty)

#### Confidence Score (0–100)

Starting from a pattern-specific base (e.g., 65), confidence is adjusted by:

| Factor | Points | Condition |
|--------|--------|-----------|
| Volume Confirmation | +10 to +15 | Volume increasing with the move |
| Touch Points | +5 per extra touch | More touches of resistance/support |
| Breakout Status | +10 to +15 | Moving from 'confirmed' to 'breaking' |
| Time Compression | -10 to -25 | Pattern formed in very few candles |

**Minimum Confidence Floor:** Any pattern with `conf < 60` is automatically rejected.

#### Pressure Score (0–100)

Measures how close a token is to forming a pattern even if none is "confirmed" yet:

| Component | Max Points | Criteria |
|-----------|-----------|---------|
| Higher Lows | 25 pts | +10 per HL in last 4 swing points |
| Compression | 20 pts | Tight price range (< 5% = 20 pts) |
| Volume Trend | 20 pts | Accelerating volume |
| Wick Rejections | 20 pts | +5 per candle with significant lower wick (dip buying) |
| Failed Breakdowns | 15 pts | Price dips below low but immediately recovers |

#### Pass / Defer Thresholds

| Verdict | Condition | Action |
|---------|-----------|--------|
| **BUY** | Best pattern conf > 60 AND volume confirmed | Pass to Stage 3 |
| **EARLY_BUY** | Pressure ≥ 70 AND forming pattern conf ≥ 60 | Pass as aggressive entry |
| **WATCH** | Conf > 60 but no volume, OR (conf+pressure) > 60 | Sent to Watchlist (deferred) |
| **DEFER** | No pattern detected or low scores | Deferred (re-evaluated later) |

#### Momentum Override (NO_STRUCTURE bypass)

If a token has no structure but meets ALL of these:
- Volume ratio ≥ 1.8x average
- Pressure score ≥ 60
- Pattern state is 'forming' (not 'none')
- Pattern confidence ≥ 50%

Then it bypasses the NO_STRUCTURE block.

#### Score Contribution from Stage 2

| Scenario | Points (of 25 max) |
|----------|-------------------|
| Confirmed/breaking pattern conf > 60 | 25 pts (STRONG) |
| Pressure score ≥ 60 | 18 pts (EARLY) |
| Pressure ≥ 45 in accumulation stage | 12 pts (SPECULATIVE) |
| No bullish pattern | 0 pts (DEFER) |

---

### Stage 3 — Security / Structure Checks

**Purpose:** Block manipulated tokens, rug pulls, dead tokens, and falling knives. This is the safety layer.

**Files:** `entry_gates.py` (Gates 0.1, 11, 12, and safety flags), `pumpfun_security_gate.py`

#### Gate 0.1: LIFETIME_PND_DETECTED (Emergency Hard Block)

Scans the ENTIRE historical lifecycle of a token (up to 15 days / 366 hours) using 1-hour candles.

| Parameter | Threshold |
|-----------|-----------|
| Pump % | ≥ +180% (from rolling low to peak) |
| Dump % | ≥ -60% (from peak to subsequent low) |
| Min Age | Token must be > 30 minutes old |
| Action | **Hard Block** — no override |

**Known Issue:** This permanently blocks tokens that had a historical pump-dump cycle but have since built genuine recovery structure (e.g., ascending triangles). Tokens like Meep Bird (+632%/−68% historically) get blocked despite doubling in price with confirmed structure.

#### Gate 11: PND_VERTICAL_DUMPS

Identifies price manipulation via instantaneous sell-offs.

| Parameter | Threshold |
|-----------|-----------|
| Drop per window | > -30% within 10-minute sliding window |
| Count required | ≥ 2 occurrences |
| Lookback | 4 hours |
| Action | **Hard Block** |

**Known Issue:** Threshold of ≥2 dumps is very low for Pump.fun tokens, where even healthy tokens commonly have 2 sharp pullbacks in early hours.

#### PND_CYCLE (Recent P&D)

| Parameter | Threshold |
|-----------|-----------|
| Pump | ≥ +150% |
| Dump | ≥ -50% |
| Window | Within recent 4 hours |

#### PUMP_HISTORY_KILLER

| Parameter | Threshold |
|-----------|-----------|
| Historical Pump | ≥ +300% |
| Historical Dump | ≥ -70% |
| Current Price | < 50% of ATH |

#### DEAD_TOKEN Filter

Blocks stagnant tokens that haven't shown significant price action.

| Parameter | Threshold |
|-----------|-----------|
| Min Age to Activate | 90 minutes |
| Max Gain Required (Normal) | +20% from first range high |
| Max Gain Required (Relaxed / AI Starvation) | +10% |
| Volume Spike Revival Bypass | Recent volume ≥ 2x median of last 10 candles |

**Calculation:** `max_gain = ((max_price_ever - first_range_high) / first_range_high) * 100`

The `first_range_high` is derived from the first 15 candles. If a token had a big initial candle (common on Pump.fun), the first_range_high is set during that spike, making subsequent recovery look deceptively small.

**Known Issue:** Meep Bird was blocked at +28.6% gain (report showed "need ≥+30%") while actively trending up. The threshold is borderline for recovering tokens.

#### Gate 12: FALLING_KNIFE_DEFER

Prevents "catching a falling knife" — entering tokens in sustained downtrends.

| Parameter | Default | Notes |
|-----------|---------|-------|
| Lower-Low Threshold | 3 consecutive | Each defined as `current_low < previous_low * 0.99` |
| Fall % (Standard) | -5% in 5 candles | |
| Fall % (Accumulation/Shakeout) | -8% | More permissive for consolidation |
| Emergency Fast-Drop | -10% | Unconditional defer if 3+ lower-lows present |

**Exemptions:**
- **Shakeout Exemption:** If token shows 3+ genuine rising Higher-Lows (each ≥ 0.5% above previous), the falling knife block is bypassed
- **Borderline Penalty:** If `lower_low_count` exactly equals 3 or a higher-low exists, applies -12pt penalty instead of hard defer
- **Young Token Override:** Tokens < 2 hours old with 1h change < -15% and >20% below session high are unconditionally deferred

#### RESISTANCE_AUTHORITY

| Parameter | Threshold |
|-----------|-----------|
| Distance to validated-touch resistance | < 18% |
| Action | DEFER — wait for breakout + retest |

#### LOW_VOLUME

| Parameter | Threshold |
|-----------|-----------|
| Min 5m Volume | $5,000 |
| Min Volume/MC Ratio | 3.0% |
| Action | DEFER |

#### DESCENDING_RESISTANCE

Blocks tokens approaching a descending resistance line (lower highs forming a declining ceiling).

#### NO_STRUCTURE (Stage 2 Check)

A token is flagged if it has NONE of:
- Confirmed bullish pattern
- Valid horizontal support level
- Ascending trendline

This check runs in Stage 2 but has occasionally been logged under Stage 3 in reports (categorization issue).

---

### Stage 4 — Scoring & Entry Decision

**Purpose:** Calculate the final entry score, determine the signal tier, and route to the appropriate entry type.

**File:** `entry_gates.py` (final section of `_run_stages_2_to_4`)

#### Current Status: STAGE4_BYPASS = True

As of Task #38, all Stage 4 logic is bypassed. Tokens passing Stages 1–3 go directly to AI analysis. The bypass assigns:
- Tier from score: ≥75 → STRONG_BUY, ≥60 → BUY, else SPECULATIVE
- Entry type defaults to BREAKOUT

When bypass is disabled, the following logic applies:

#### Score Composition (0–100)

| Component | Max Points | Source |
|-----------|-----------|--------|
| Base Stage Score | 25 pts | Lifecycle stage quality (from Stage 1) |
| Pattern Score | 25 pts | Technical structure (from Stage 2) |
| Volume Score | 25 pts | Based on volume ratio |
| Pressure Contribution | 25 pts | Formula: `min(25, pressure_score * 0.28)` |
| Contextual Penalties | Negative | Dead token, near resistance, etc. |

**Volume Score Breakdown:**

| Volume Ratio | Points |
|-------------|--------|
| ≥ 2.0 | 25 |
| ≥ 1.5 | 18 |
| ≥ 1.0 | 10 |
| < 1.0 | 4 |

**Contextual Penalties:**

| Penalty | Points |
|---------|--------|
| Dead Token | -10 to -20 |
| Near Resistance | -8 |
| Wyckoff/Continuation Weakness | -4 to -5 |
| Pump Speed / Past Pump | -4 to -6 |

#### Signal Tiers

| Tier | Score Range | Requirements |
|------|-----------|-------------|
| STRONG_BUY | ≥ 75 | — |
| BUY | ≥ 60 | — |
| SPECULATIVE | 50–59 | Must be in accumulation stage, distance to resistance > 12% |
| DEFER | < 50 | Token re-queued for re-evaluation |

**Hard Signal Floor:** `_SIGNAL_BUY_FLOOR = 50` — nothing below this can produce a signal.

#### Entry Types

**SUPPORT (Highest Priority):**
- Price bouncing off a validated support level
- Includes "Young Token Downtrend Gate" that blocks support entries for tokens < 3h old in steep dump

**BREAKOUT:**
- Price crossing resistance with volume expansion (vol ≥ 1.5x)
- Or "Breakout Fallback" via diagonal break / expansion phase
- Includes Breakout Quality Filter (BQF) that rejects "wicky" candles or low-conviction volume

**TREND (Lowest Priority):**
- HH/HL structure confirmed
- Resistance not within 10%

**STAGE4_ENTRY_TIMING:** If no valid trigger is found, token is deferred for 30 seconds to wait for a better entry window.

#### Dual-Path Pipeline

Tokens are routed based on their behavior:
- **Momentum Path:** For tokens with aggressive volume and price action. Allows "Fast-Track" breakout.
- **Structure Path:** For tokens with confirmed patterns or trendlines. Requires higher structural confidence.
- **Both Path:** Meets criteria for both momentum and structure.

---

## 3. AI System

### SuperAI Engine

**File:** `super_ai_engine.py` (LOCKED — do not modify)

The SuperAI is the final consensus layer. It uses pattern matching against a historical database of past trades to determine if a token is likely to be profitable.

#### Input (token_data dictionary)

| Category | Fields |
|----------|--------|
| Market Data | market_cap, liquidity, 24h_volume, price_change_1h/6h/24h, dex_pair_count |
| Social Metrics | social_score (0-100), tweet_count, unique_users, social_boost |
| Technical Pipeline | entry_type, confirmed_pattern, pattern_confidence, pressure_score, signal_tier |
| Security | risk_score, security_verified, top_holder_pct, lp_lock_pct, cluster_detection_failed |
| Temporal | token_age_hours |

#### Confidence Calculation

Confidence starts at a neutral **50%** and is adjusted:

| Factor | Range | Description |
|--------|-------|-------------|
| Social Bonus | 0 to +15% | Bonus-only (no penalty for weak social) |
| Liquidity Safety | -12% to +15% | Based on liquidity/MC ratio |
| Historical Pattern Match | 0 to +25% | Requires ≥2 historical winners with ≥45% weighted win rate |
| Pattern Quality | 0 to +20% | From confirmed bullish patterns |
| Pressure Score | 0 to +12% | From buying pressure measurement |
| Signal Tier | 0 to +15% | From STRONG_BUY pipeline verdict |
| Security/Risk | 0 to -30% | Critical security risks |
| **Penalty Cap** | -40% max | Prevents over-penalization |

#### Output

```python
{
    "signal_type": "BUY" | "REJECT",
    "confidence": 0-100,          # Final confidence percentage
    "ai_reasoning": "...",         # Human-readable explanation
    "category": "SNIPER" | "HIGH_CONVICTION" | "EARLY_ENTRY",
    "conviction_details": {...}    # 5-factor breakdown
}
```

### Adaptive Conviction System

**File:** `adaptive_conviction_system.py` (LOCKED — do not modify)

Uses a **Weighted Confidence Model** to determine if a signal is strong enough to act upon:

| Weight | Factor | Description |
|--------|--------|-------------|
| 40% | Historical ROI | Performance of similar tokens in database |
| 18% | Security Score | Contract safety and holder concentration |
| 18% | S/R Score | Trend direction and lifecycle stage |
| 12% | Liquidity | Liquidity-to-MC ratio and LP locks |
| 12% | Social | Viral potential and engagement |

**ML Adjustment:** ±10% based on ML risk manager's 24h ROI prediction.

**Conviction Tiers:**

| Tier | Confidence |
|------|-----------|
| SNIPER | 80%+ |
| HIGH_CONVICTION | 70–79% |
| EARLY_ENTRY | 40–69% |

### AI Rejection Conditions

A token is REJECTED if:
1. **Confidence < 40%** — Primary threshold
2. **Conviction Failure** — Weighted conviction score < 9 (or < 7 for early entry)
3. **Cluster Unverified** — Helius API failed and wallet clusters weren't checked
4. **Low Liquidity** — Heavy penalty pushes below threshold
5. **Data Sparsity** — <5 similar historical matches with borderline metrics → routed to LEARNING

### Buy Signal AI Learning

**File:** `buy_signal_ai_learning.py` (LOCKED — do not modify)

This module creates a feedback loop: after signals are sent, the system tracks outcomes (ROI, max gain, max drawdown) and feeds them back to the SuperAI pattern database. This allows the system to learn which patterns and conditions lead to winning vs. losing trades.

---

## 4. Signal System

### Conditions Required to Send a Signal

For a BUY signal to be sent via Telegram, ALL of the following must be true:

1. Token passed Stages 1–3 (or bypassed Stage 4)
2. SuperAI returned `signal_type = "BUY"` with confidence ≥ 40%
3. Conviction system approved with score ≥ 9
4. Token not signaled in the last 24 hours (deduplication)
5. `_emergency_safety_verification` returns `safe=True`
6. AI Consensus: Entry and Exit AI agree (confidence gap ≤ 25 points)

### Hidden Filters After Stage 4 / AI

These act as final circuit breakers between AI approval and Telegram send:

| Filter | Condition | Action |
|--------|-----------|--------|
| Micro-Exhaustion Detector | Token at local price peak | Block or downgrade |
| Velocity Gate | Token < 25 min old AND pumped > +250% in last hour | Block BUY signal |
| Atomic Locking | Per-token locks | Prevent duplicate sends during volatility |

### Signal Message Format

Sent via `unified_sender.py` (`format_enhanced_signal_message`):

```
🚨 NEW MEMECOIN SIGNAL 🚨

💎 TokenName ($SYMBOL)
📋 ContractAddress

💰 MC: $XXXk | 🕙 X hours ago | 📈 Vol: $XXk | 💧 Liq: $XXk

🤖 AI: [Pattern] confirmed (XX% conf) — [Reasoning]
📊 Score: XX/100 (TIER) | Entry: [Type]

🔗 Buy on Raydium
```

### Why Some Tokens Are Scored But NOT Sent

Common reasons:
- Score below 50 (signal floor)
- AI confidence below 40%
- Conviction failure (weighted score too low)
- Deduplication — already signaled in last 24h
- Micro-exhaustion or velocity gate caught it
- Cluster security check failed (Helius API issue)

### Database Persistence

The signal and its chart patterns are recorded in PostgreSQL **before** the Telegram send to ensure durability for AI learning, even if the Telegram API fails.

---

## 5. Token Lifecycle / State Management

### Token States

Tokens move through these logical states:

```
Fresh → [Deferred | Rejected | Watching | Pipeline] → Signaled → Monitoring → Exited
```

| State | Description | Storage |
|-------|-------------|---------|
| **Fresh** | Newly discovered, first-time processing | In-memory |
| **Deferred** | Too early or soft-blocked, will be re-evaluated | `deferred_tokens` dict |
| **Watching** | On watchlist for long-term tracking | `WatchlistManager` |
| **Rejected** | Hard-blocked, with cooldown period | `_rejection_cooldown` dict |
| **Pipeline** | Currently being evaluated through Stages 1–4 | In-memory |
| **Signaled** | BUY signal sent, entering monitoring | `token_monitoring_manager` |
| **Monitoring** | Active position being tracked | `token_monitoring_manager` |
| **Exited** | Position closed (TP or SL hit) | Database record |

### Re-evaluation Logic

**Deferral Queue:**
- Tokens too new (<3 min) or in "bad phase" are added to `deferred_tokens` with a `defer_until` timestamp
- Typical defer durations: 60–180 seconds
- **Trendline Flip Re-entry:** If price breaks above projected resistance by 2% before timer expires, token gets immediate re-evaluation

**DEDE (Deferred Entry Decision Engine):**
- Once deferred tokens are ready, DEDE determines: expire permanently, keep waiting, or approve for full signal check

**Main Loop Timing:**
- 3-minute sleep between discovery cycles
- Session cache reset every 30 minutes (allows re-processing)

### Why Same Token Appears Multiple Times

Each appearance in the hourly report is an **evaluation event**, not a unique token. The same token can be:
1. Re-discovered in a new cycle (every 3 minutes)
2. Re-evaluated from the deferral queue
3. Triggered from the watchlist
4. Re-evaluated due to different market conditions each cycle

### Watchlist System

**File:** `watchlist_manager.py`

Capacity: Up to 150 tokens. Lightweight monitoring without the heavy AI/Security pipeline.

**Priority Tiers and Scan Intervals:**

| Tier | Scan Interval | Trigger |
|------|--------------|---------|
| HIGH | 60 seconds | Trigger score > 70 or 2+ trendline touches |
| MEDIUM | 180 seconds | Default |
| LOW | 600 seconds | Trigger score < 30 |

**Trigger Score Composition (0–100):**

| Factor | Points |
|--------|--------|
| Price Action (+10% since added) | +30 pts |
| Trendline Touches (2 touches) | +30 pts |
| Volume Surges (1.5x increase) | +20 pts |
| Recent Momentum (uptrend in last 3 checks) | +20 pts |

When trigger score exceeds 60, the token is "popped" from the watchlist and injected back into the main processing queue.

---

## 6. Data & Metrics

### Market Cap Calculation

**Primary Source:** Solana Tracker API provides `market_cap` directly.

**FDV Fallback:** When `market_cap` is missing or zero, the system uses `fdv` (fully diluted valuation) as a fallback. This was fixed in Task #38 — previously, tokens with missing market_cap showed as "$0" in reports.

**Static MC Issue:** Some tokens (particularly from certain API responses) return a static/cached market cap that doesn't update with price changes. This has been partially addressed but remains a known edge case.

### Volume Calculations

| Metric | Calculation |
|--------|------------|
| 5m Volume | Direct from API — total traded value in last 5 minutes |
| Volume Ratio | `5m_volume / average_5m_volume` (over recent candles) |
| Volume % of MC | `(5m_volume / market_cap) * 100` |
| Volume Slope | Linear regression of volume over recent candles (positive = increasing) |

### Holder Count Usage

**Current State:** The system tracks holder data via:
- **Top holder percentage** — Used in security gate and conviction scoring
- **Cluster detection** — Wallet cluster analysis via Helius API
- **Total holder count** — Available but NOT currently used for anomaly detection

**Known Gap:** No holder-to-market-cap ratio check exists. Tokens with 10,000 holders at $200k MC (extremely suspicious) pass through undetected.

### Liquidity Checks

| Check | Threshold |
|-------|-----------|
| Min Liquidity (Discovery) | $5,000 |
| Liquidity/MC Ratio | Used in conviction scoring (+15% bonus for excellent ratio) |
| LP Lock Verification | Via RugCheck API — locked liquidity verification |

---

## 7. Logging System

### Hourly Report Generation

**File:** `berlin_hourly_scheduler.py`

Reports are sent exactly at the top of every hour (Berlin timezone) via Telegram to the admin channel.

**Persistence:** All metrics stored in PostgreSQL via `HourlyMetricsDB`. Uses atomic snapshots with `SELECT FOR UPDATE` to lock, read, and reset counters.

**Deduplication:** Cross-process lock file (`/tmp/berlin_scheduler.lock`) and database-level check-and-set prevent duplicate reports.

### Report Sections Explained

| Section | What it Shows |
|---------|--------------|
| **FLOW OVERVIEW** | Funnel: Discovered → Volume → Security → Pipeline → AI → Signals |
| **STAGE DISTRIBUTION** | Count of tokens by lifecycle stage (accumulation, breakout, etc.) |
| **PATH SPLIT** | Momentum vs Structure path routing breakdown |
| **STAGE DEFER ANALYSIS** | Per-stage blocked counts with breakdown by reason |
| **SCORE DISTRIBUTION** | Histogram of entry scores (80+, 60-79, 40-59, etc.) |
| **ENTRY TYPE BREAKDOWN** | Support vs Breakout vs Trend entry counts |
| **GATE ACCURACY** | Count of FK, DT, VERT_PUMP, PAST_PUMP gate triggers |
| **WATCHLIST HEALTH** | Tracked count, priority distribution, re-check triggers |
| **TOP 3 CANDIDATES** | Best-scoring tokens that hour with score/stage/path |
| **PIPELINE BOTTLENECK** | Identifies which stage blocked the most tokens |
| **MONITORING** | Active positions, TP and Sell signal counts |
| **EVALUATED TOKENS** | Per-token timeline showing every evaluation event with reason |

### Pipeline Counter Definitions

| Counter | Incremented When |
|---------|-----------------|
| `discovered` | New token found by discovery engine |
| `vol_passed` | Token meets minimum volume/MC requirements |
| `sec_passed` | Token passes security/rug-check filters |
| `pipeline_in` | Token officially enters Stage 1 of technical pipeline |
| `ai_analyzed` | Token passes all 4 stages and is sent to SuperAI |
| `signals_sent` | Final AI score exceeds 50 AND Telegram alert dispatched |

### Defer Accuracy Calculation

**File:** `defer_audit_system.py`

The system tracks "missed winners" — tokens blocked by the pipeline that later pumped.

**Truth Layer:** When a token is deferred, an independent snapshot is recorded (trend, pattern, structure) that doesn't reuse the main pipeline logic.

**Outcome Tracking:** For 4 hours after deferral, the system simulates a trade using simplified Mode B strategy:

| Outcome | Condition |
|---------|-----------|
| WINNER_MISSED | Token hit max ROI ≥ +20% |
| CORRECT_BLOCK | Max ROI < +10% AND min ROI < -10% |
| UNCLEAR | Everything else |

**Accuracy Formula:** `Correct_Blocks / Total_Resolved_Deferrals`

Reported daily at 8 AM Berlin time. Current rates: 36–41% correct, 52–55% false positive, 7–9% unclear.

---

## 8. Known Issues / Edge Cases

### Issue 1: LIFETIME_PND Permanently Blocks Recovered Tokens

Any token that EVER had +180% pump followed by -60% dump is permanently blocked, regardless of current structure. Tokens that build genuine recovery patterns (ascending triangles, double bottoms) after a historical P&D cycle cannot re-enter the pipeline.

**Impact:** High. Meep Bird was blocked 15+ times despite forming a clear ascending triangle and eventually doubling in price.

### Issue 2: DEAD_TOKEN Threshold Borderline

The +20–30% gain threshold from first-range-high can misclassify active tokens. If the first 15 candles include a spike, the "first range high" is inflated, making subsequent recovery gains appear small.

### Issue 3: Blow-Off Detection Ignores Ascending Structure

Gate D doesn't check for higher lows. A token making a healthy staircase pattern with higher lows gets flagged if any 3-candle window shows 30%+ gain.

### Issue 4: Pattern Detector Returns conf=0 on Visible Patterns

The BullishPatternDetector's noise filter (wick/body ratio ≤ 1.5) and swing point requirements can miss patterns visible to human traders on Pump.fun tokens, which tend to have larger wicks due to volatility.

### Issue 5: No Holder Density Anomaly Detection

No check for suspicious holder-to-MC ratios. Tokens with 10,000 holders at $200k MC (likely sybil/wallet farming) pass through undetected. The Lobster rugged to $3k after passing the pipeline.

### Issue 6: PND_VERTICAL_DUMPS Threshold Too Low

The ≥2 vertical dumps threshold catches normal Pump.fun volatility. Even healthy tokens can have 2 sharp pullbacks (>30%) in their first few hours.

### Issue 7: AI Rejection Not Visible in Reports

When a token passes Stage 4 and is "sent to AI" but gets rejected by SuperAI, the rejection reason doesn't appear in the evaluated tokens timeline. Tokens appear to vanish into a black hole.

### Issue 8: Static Market Cap from Some API Responses

Certain tokens return cached/static market cap values that don't update with price changes. Partially mitigated by FDV fallback (Task #38).

### Issue 9: Score Clustering in 40–50 Range

With pattern detector often returning conf=0, the pattern contribution (worth up to 25 pts) is rarely awarded. This pushes most scores into the 40–50 range, below the 50-point signal floor.

---

## 9. Code Structure

### File Map

#### Core Pipeline

| File | Purpose |
|------|---------|
| `main.py` | WSGI entry point, `SimpleApp` class, bot startup via `start_bot_with_lock()` |
| `app.py` | Flask app factory, SQLAlchemy setup, database initialization |
| `start_bot.py` | Main bot loop: discovery → filtering → AI → signal send |
| `entry_gates.py` | 4-stage evaluation pipeline (Stages 1–4), all gate logic |
| `token_stage_classifier.py` | Stage 1: Lifecycle phase classification |
| `bullish_pattern_detector.py` | Stage 2: 8-pattern technical structure detection |
| `pumpfun_security_gate.py` | Stage 3: GoPlus/RugCheck/Helius security verification |
| `chart_analyzer.py` | Technical indicators: EMA, RSI, MACD, volume profile, S/R levels |

#### AI & Decision

| File | Purpose |
|------|---------|
| `super_ai_engine.py` | **LOCKED** — SuperAI pattern matching and confidence scoring |
| `adaptive_conviction_system.py` | **LOCKED** — 5-factor weighted conviction model |
| `buy_signal_ai_learning.py` | **LOCKED** — Feedback loop, outcome tracking for AI training |
| `deferred_entry_decision_engine.py` | DEDE: Re-evaluates deferred tokens |

#### Exit & Monitoring

| File | Purpose |
|------|---------|
| `token_monitoring_manager.py` | Position tracking, real-time monitoring, exit coordination |
| `layered_exit_system.py` | 4-layer exit logic: ROI Autopilot, Anticipatory, Contextual, Defensive |
| `ai_exit_decision_engine.py` | Exit AI, kill-switch, regime guard |

#### Signal & Communication

| File | Purpose |
|------|---------|
| `unified_sender.py` | Signal formatting, consensus check, Telegram dispatch |
| `berlin_hourly_scheduler.py` | Hourly report generation and timing |
| `defer_audit_system.py` | Truth layer, defer accuracy tracking, winner-missed detection |

#### Data & APIs

| File | Purpose |
|------|---------|
| `solana_tracker_filtered_discovery.py` | Token discovery via Solana Tracker API |
| `dexscreener_api.py` | DexScreener API integration |
| `birdeye_api.py` | BirdEye API fallback for OHLCV data |
| `solana_tracker_api.py` | Solana Tracker API for real-time metrics |
| `tweetscout_api.py` | Social media metrics |
| `dexpaprika_api.py` | OHLCV candle data source |
| `api_fallback_manager.py` | Self-healing API system with automatic failover |

#### Infrastructure

| File | Purpose |
|------|---------|
| `models.py` | SQLAlchemy database models |
| `hourly_metrics_db.py` | Thread-safe PostgreSQL counter storage |
| `simple_rejection_tracker.py` | Rejection logging and hourly report support |
| `watchlist_manager.py` | Lightweight watchlist monitoring (up to 150 tokens) |
| `watchlist_trigger.py` | Trigger score computation for watched tokens |
| `discovery_deduplicator.py` | Prevents processing already-signaled tokens |
| `logging_utils.py` | Structured logging and database persistence |
| `config.py` | Centralized configuration and API key management |

### Key Function Flow

```
start_bot.py: main_loop()
    ├── solana_tracker_filtered_discovery.discover()     # Stage 0
    ├── for each token:
    │   ├── entry_gates.evaluate()                       # Stages 1-4
    │   │   ├── token_stage_classifier.classify()        # Stage 1
    │   │   ├── bullish_pattern_detector.detect()        # Stage 2
    │   │   ├── pumpfun_security_gate.check()            # Stage 3
    │   │   └── _run_stages_2_to_4()                     # Stage 2-4 combined
    │   ├── super_ai_engine.analyze_token()              # AI Analysis
    │   ├── adaptive_conviction_system.score()           # Conviction
    │   └── unified_sender.send_signal()                 # Telegram
    ├── deferred_entry_decision_engine.process()         # DEDE
    ├── watchlist_manager.scan()                         # Watchlist
    └── token_monitoring_manager.monitor_all()           # Exit System
        └── layered_exit_system.evaluate()               # Exit Logic
```

---

## 10. Config / Parameters

### Discovery Parameters

| Parameter | Value | Location |
|-----------|-------|----------|
| Min Market Cap | $80,000 | `solana_tracker_filtered_discovery.py` |
| Max Market Cap | $400,000 | `solana_tracker_filtered_discovery.py` |
| Min Liquidity | $5,000 | `solana_tracker_filtered_discovery.py` |
| Min 5m Volume | $3,000 | `solana_tracker_filtered_discovery.py` |
| Min Token Age | 60 min | `solana_tracker_filtered_discovery.py` |
| Max Token Age | 24 hours | `solana_tracker_filtered_discovery.py` |
| Loop Sleep | 3 min | `start_bot.py` |
| Session Reset | 30 min | `start_bot.py` |

### Stage 1 Thresholds

| Parameter | Value | Location |
|-----------|-------|----------|
| Blow-off 3-candle gain | > 30% | `entry_gates.py` Gate D |
| Blow-off volume intensity | > 15% of MC | `entry_gates.py` Gate D |
| Blow-off lower high | < 98% of spike peak | `entry_gates.py` Gate D |
| Blow-off price off spike | < 95% of spike peak | `entry_gates.py` Gate D |

### Stage 2 Thresholds

| Parameter | Value | Location |
|-----------|-------|----------|
| Min candles for patterns | 20 | `bullish_pattern_detector.py` |
| Pattern confidence floor | 60 | `bullish_pattern_detector.py` |
| Noise filter (wick/body ratio) | ≤ 1.5 | `bullish_pattern_detector.py` |
| TCF ideal window | 20–40 candles | `bullish_pattern_detector.py` |
| TCF short penalty | 0.6x at ≤5 candles | `bullish_pattern_detector.py` |
| Pressure score for EARLY_BUY | ≥ 70 | `entry_gates.py` |
| Pressure score for SPECULATIVE | ≥ 45 | `entry_gates.py` |

### Stage 3 Thresholds

| Parameter | Value | Location |
|-----------|-------|----------|
| LIFETIME_PND pump threshold | +180% | `entry_gates.py` Gate 0.1 |
| LIFETIME_PND dump threshold | -60% | `entry_gates.py` Gate 0.1 |
| LIFETIME_PND min age | 30 min | `entry_gates.py` Gate 0.1 |
| PND_VERTICAL_DUMPS drop | > -30% per window | `entry_gates.py` Gate 11 |
| PND_VERTICAL_DUMPS count | ≥ 2 | `entry_gates.py` Gate 11 |
| PND_VERTICAL_DUMPS lookback | 4 hours | `entry_gates.py` Gate 11 |
| PND_CYCLE pump | ≥ +150% | `entry_gates.py` |
| PND_CYCLE dump | ≥ -50% | `entry_gates.py` |
| PUMP_HISTORY_KILLER pump | ≥ +300% | `entry_gates.py` |
| PUMP_HISTORY_KILLER dump | ≥ -70% | `entry_gates.py` |
| PUMP_HISTORY_KILLER ATH ratio | < 50% | `entry_gates.py` |
| DEAD_TOKEN age threshold | 90 min | `entry_gates.py` / GATE_CONFIG |
| DEAD_TOKEN pump threshold | 20% (normal) / 10% (relaxed) | `entry_gates.py` / GATE_CONFIG |
| DEAD_TOKEN volume spike revival | ≥ 2x median | `entry_gates.py` |
| FALLING_KNIFE lower-lows | 3 consecutive | `entry_gates.py` Gate 12 |
| FALLING_KNIFE fall % (standard) | -5% in 5 candles | `entry_gates.py` Gate 12 |
| FALLING_KNIFE fall % (accum/shakeout) | -8% | `entry_gates.py` Gate 12 |
| FALLING_KNIFE emergency | -10% | `entry_gates.py` Gate 12 |
| RESISTANCE_AUTHORITY distance | < 18% | `entry_gates.py` |
| LOW_VOLUME min 5m vol | $5,000 | `entry_gates.py` |
| LOW_VOLUME min vol/MC ratio | 3.0% | `entry_gates.py` |

### Stage 4 / Scoring

| Parameter | Value | Location |
|-----------|-------|----------|
| STAGE4_BYPASS | True | `entry_gates.py:59` |
| Signal floor | 50 | `entry_gates.py` |
| STRONG_BUY threshold | ≥ 75 | `entry_gates.py` |
| BUY threshold | ≥ 60 | `entry_gates.py` |
| SPECULATIVE range | 50–59 | `entry_gates.py` |

### AI System

| Parameter | Value | Location |
|-----------|-------|----------|
| Confidence start | 50% | `super_ai_engine.py` |
| Confidence min for BUY | 40% | `super_ai_engine.py` |
| Conviction min for BUY | 9 (or 7 for early entry) | `adaptive_conviction_system.py` |
| AI consensus gap max | 25 points | `unified_sender.py` |
| Penalty cap | -40% | `super_ai_engine.py` |
| Dedup window | 24 hours | `unified_sender.py` |

### Exit System

| Parameter | Value | Location |
|-----------|-------|----------|
| Universal +20% Floor TP | 30% position sell | `layered_exit_system.py` |
| Mode A Hard Stop | -15% | `layered_exit_system.py` |
| Mode B Soft Stop | -15% (15-min cooldown) | `layered_exit_system.py` |
| Mode B Hard Exit | -22% | `layered_exit_system.py` |
| Mode C Trailing Stop (after TP1) | Breakeven | `layered_exit_system.py` |
| Mode C Trailing Stop (after TP2) | 10% trailing from peak | `layered_exit_system.py` |
| Anticipatory Exit activation | ROI ≥ 30% | `layered_exit_system.py` |
| Contextual Exit activation | ROI ≥ 20% | `layered_exit_system.py` |
| FAILSAFE floor | -35% to -50% (mode-aware) | `layered_exit_system.py` |
| FAILSAFE disabled for first | 45 minutes | `layered_exit_system.py` |
| Trendline Memory duration | 30 minutes | `token_monitoring_manager.py` |

### Watchlist

| Parameter | Value | Location |
|-----------|-------|----------|
| Max capacity | 150 tokens | `watchlist_manager.py` |
| HIGH scan interval | 60 sec | `watchlist_manager.py` |
| MEDIUM scan interval | 180 sec | `watchlist_manager.py` |
| LOW scan interval | 600 sec | `watchlist_manager.py` |
| Trigger threshold for re-entry | 60 | `watchlist_trigger.py` |

### Rejection Cooldowns

| Reason | Cooldown Duration |
|--------|------------------|
| PND_VERTICAL_DUMPS | 60 min |
| DEAD_TOKEN / Dead Structure | 30–60 min |
| LIFETIME_PND | 60 min |
| General soft block | 15 min |

### Environment Variables

| Variable | Purpose |
|----------|---------|
| `REPLIT_DEPLOYMENT` | Must be set for bot to start (deployment-only) |
| `SESSION_SECRET` | Flask session secret key |
| `DATABASE_URL` | PostgreSQL connection string |
| `TELEGRAM_BOT_TOKEN` | Telegram Bot API token |
| `SOLANA_TRACKER_API_KEY` | Primary Solana Tracker API key |
| `HELIUS_API_KEY` | Helius RPC / holder analysis |
| `GOPLUS_API_KEY` | GoPlus security analysis |
| `TWEETSCOUT_API_KEY` | TweetScout social metrics |
| `BIRDEYE_API_KEY` | BirdEye OHLCV fallback |
| `DEXPAPRIKA_API_KEY` | DexPaprika candle data |

---

*End of documentation. This file should be updated whenever significant architectural changes are made to the system.*
