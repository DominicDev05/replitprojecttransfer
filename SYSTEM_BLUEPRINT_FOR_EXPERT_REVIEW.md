# Solana Memecoin Discovery System - Expert Review Blueprint

**Document Version:** 1.0  
**Last Updated:** December 7, 2025  
**Purpose:** Complete technical overview for expert review

---

## Table of Contents

1. [System Overview](#1-system-overview)
2. [Complete Token Flow Pipeline](#2-complete-token-flow-pipeline)
3. [Security Architecture (3-Layer Defense)](#3-security-architecture-3-layer-defense)
4. [AI Decision System](#4-ai-decision-system)
5. [Monitoring & Exit System](#5-monitoring--exit-system)
6. [Key Files & Responsibilities](#6-key-files--responsibilities)
7. [External API Dependencies](#7-external-api-dependencies)
8. [Database Schema](#8-database-schema)
9. [Signal Types & Thresholds](#9-signal-types--thresholds)
10. [Risk Management](#10-risk-management)

---

## 1. System Overview

### 1.1 Purpose
An autonomous cryptocurrency trading signal bot for Pump.fun tokens on Solana, designed to:
- Generate profitable BUY signals with positive ROI
- Minimize losses through rug pull prevention
- Learn from historical patterns to improve over time

### 1.2 Goals
- **Target:** Positive ROI with 100%+ upside potential
- **Risk Control:** Avoid losses over 50%
- **Signal Volume:** ~10 signals per day
- **Quality Focus:** Quality over quantity - sustainable gains

### 1.3 Core Principles
1. **DEX-Aware Security:** Different rules for different DEX platforms
2. **AI-Driven Decisions:** Pattern matching against historical data
3. **Fail-Closed Security:** API failures = token BLOCKED
4. **Dual Signal System:** BUY (high confidence) + LEARNING (data collection)

---

## 2. Complete Token Flow Pipeline

### Stage-by-Stage Token Processing

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           TOKEN DISCOVERY PIPELINE                          │
└─────────────────────────────────────────────────────────────────────────────┘

STAGE 1: DISCOVERY
    │
    │  Source: DexScreener API (solana_tracker_filtered_discovery.py)
    │  - Scans for new Solana tokens
    │  - Initial market cap filter ($10K - $5M typical)
    │  - Deduplication against token memory (JSON-based)
    │
    ▼
STAGE 2: MARKET VALIDATION
    │
    │  Module: simple_market_validator.py
    │  - Market cap range check
    │  - Liquidity ratio validation (liquidity/mcap > threshold)
    │  - Volume sanity check
    │
    ▼
STAGE 3: SECURITY GATE ⚠️ CRITICAL
    │
    │  Module: pumpfun_security_gate.py (3-Layer Defense)
    │  
    │  Layer 1: GoPlus API Check
    │    - Mint authority revoked? (MUST be null)
    │    - Freeze authority revoked? (MUST be null)
    │    - Honeypot detection
    │    - Top holder concentration
    │  
    │  Layer 2: On-Chain Authority Check
    │    - Direct Helius RPC verification
    │    - Token program authority verification
    │    - Upgrade authority check
    │  
    │  Layer 3: Holder Concentration Analysis
    │    - Wallet cluster detection (Bubblemaps-style)
    │    - DEX-aware thresholds:
    │      * Pump.fun/PumpSwap: 45% cluster threshold
    │      * Raydium: 25% cluster threshold (stricter)
    │    - Pump.fun distributor whitelist
    │  
    │  RESULT: PASS / BLOCK / UNKNOWN
    │  - BLOCK = Token rejected permanently
    │  - UNKNOWN = DEX-aware fallback logic applied
    │
    ▼
STAGE 4: DEX-AWARE LP LOCK VERIFICATION
    │
    │  Module: pumpfun_security_gate.py (lines 1179-1232)
    │  
    │  Rules by DEX:
    │  ┌─────────────────────────────────────────────────────────┐
    │  │ PUMP.FUN (dexId = "pumpfun")                           │
    │  │ - LP lock GUARANTEED by bonding curve                   │
    │  │ - UNKNOWN API responses = ALLOW                         │
    │  │ - Skip LP lock verification (built into platform)       │
    │  ├─────────────────────────────────────────────────────────┤
    │  │ PUMPSWAP (dexId = "pumpswap")                          │
    │  │ - Pump.fun's own AMM for graduated tokens               │
    │  │ - LP lock inherited from graduation                     │
    │  │ - UNKNOWN API responses = ALLOW                         │
    │  │ - Skip LP lock verification                             │
    │  ├─────────────────────────────────────────────────────────┤
    │  │ RAYDIUM (dexId = "raydium")                            │
    │  │ - REQUIRES explicit LP lock verification                │
    │  │ - Check DexScreener indicators:                         │
    │  │   * is_liquidity_locked flag                            │
    │  │   * pair.liquidity.locked                               │
    │  │   * pair.info.locked                                    │
    │  │   * lpBurnedPercent >= 95%                              │
    │  │ - BLOCK if no LP lock proof found                       │
    │  └─────────────────────────────────────────────────────────┘
    │
    ▼
STAGE 5: SOCIAL VERIFICATION (BONUS SYSTEM)
    │
    │  Module: social_verification.py
    │  
    │  ⚠️ IMPORTANT: Social is a BONUS, not a gate!
    │  - Tokens WITHOUT social data are NOT rejected
    │  - They proceed to AI analysis
    │  
    │  When social data IS available:
    │  - Strong (≥75 score): +15% confidence boost
    │  - Moderate (≥50 score): +10% confidence boost
    │  - Weak (≥25 score): +5% confidence boost
    │  - Minimal (<25 score): +0% (no penalty)
    │  
    │  Data Sources:
    │  - TweetScout API for Twitter engagement
    │  - Tweet count, unique users, engagement rate
    │
    ▼
STAGE 6: CHART ANALYSIS
    │
    │  Module: chart_analyzer.py
    │  
    │  Technical Analysis:
    │  - RSI (Relative Strength Index)
    │  - Momentum calculation
    │  - Trend direction and strength
    │  - Support/Resistance levels (swing lows/highs + Fibonacci)
    │  - Entry timing confidence
    │  
    │  Candlestick Patterns:
    │  - Module: candlestick_pattern_detector.py
    │  - Bullish/bearish pattern detection
    │  - Pattern strength scoring
    │  
    │  Lifecycle Stage Detection:
    │  - EARLY_PUMP: Just started pumping
    │  - MID_PUMP: Established uptrend
    │  - PEAK: Near or at peak
    │  - DECLINING: Downtrend
    │
    ▼
STAGE 7: SUPER AI ENGINE 🧠
    │
    │  Module: super_ai_engine.py (LOCKED - DO NOT MODIFY)
    │  
    │  AI Analysis Steps:
    │  
    │  A) Load Historical Data
    │     - Primary: token_performance database table
    │     - Secondary: signal_history table
    │     - Fallback: JSON learning data files
    │  
    │  B) Similarity Matching (similarity_scorer.py)
    │     5-Category Weighted Scoring:
    │     ┌────────────────────────────────────────────┐
    │     │ Category      │ Weight │ Metrics          │
    │     ├────────────────────────────────────────────┤
    │     │ Market        │  25%   │ MC, liq ratio    │
    │     │ Technical     │  30%   │ RSI, trend, S/R  │
    │     │ Social        │  20%   │ Tweets, users    │
    │     │ Lifecycle     │  15%   │ Age, stage       │
    │     │ Security      │  10%   │ Holder conc.     │
    │     └────────────────────────────────────────────┘
    │     
    │     Match Requirements:
    │     - Total score ≥ 50
    │     - At least 3 category matches
    │     - MUST have technical + market match
    │  
    │  C) Confidence Calculation
    │     - Base confidence from historical pattern match
    │     - Adjustments for chart signals
    │     - Social bonus applied
    │     - Penalty caps to prevent over-penalization (-40% max)
    │  
    │  D) Conviction Scoring
    │     Points awarded for:
    │     - Strong chart patterns
    │     - High social engagement
    │     - Good liquidity ratio
    │     - Favorable lifecycle stage
    │     - Low holder concentration
    │
    ▼
STAGE 8: SIGNAL GENERATION
    │
    │  Module: unified_sender.py (SINGLE SOURCE OF TRUTH)
    │  
    │  Decision Matrix:
    │  ┌─────────────────────────────────────────────────────────┐
    │  │ Signal Type  │ Confidence │ Conviction │ Action        │
    │  ├─────────────────────────────────────────────────────────┤
    │  │ BUY          │ ≥65%       │ ≥9 points  │ Send signal,  │
    │  │              │            │            │ start monitor │
    │  ├─────────────────────────────────────────────────────────┤
    │  │ LEARNING     │ 50-64%     │ Any        │ Send signal,  │
    │  │              │            │            │ collect data  │
    │  ├─────────────────────────────────────────────────────────┤
    │  │ REJECTED     │ <50%       │ Any        │ Log rejection │
    │  │              │            │            │ for learning  │
    │  └─────────────────────────────────────────────────────────┘
    │  
    │  Deduplication:
    │  - 3-layer deduplication prevents duplicate signals
    │  - Database-backed tracking survives restarts
    │  - Telegram message sent via python-telegram-bot
    │
    ▼
STAGE 9: MONITORING & EXIT
    │
    │  Module: token_monitoring_manager.py
    │  
    │  Continuous Monitoring:
    │  - Price tracking via DexScreener API
    │  - ROI calculation in real-time
    │  - Chart analysis updates
    │  
    │  Exit Decision AI:
    │  - Module: exit_strategy_ai_learning.py
    │  - AI-driven HOLD/SELL/TP decisions
    │  - Market correlation detection
    │  - Danger index calculation
    │  - Micro-exhaustion detection
    │  
    │  Take-Profit System:
    │  - 4-tier TP levels
    │  - Phased exits
    │  - Hard drawdown guard
    │
    ▼
SIGNAL COMPLETE
```

---

## 3. Security Architecture (3-Layer Defense)

### 3.1 Layer 1: GoPlus API (GoPlusAdapter)

**File:** `pumpfun_security_gate.py` (lines 49-230)

**Checks:**
| Check | Requirement | Action on Fail |
|-------|-------------|----------------|
| Mint Authority | Must be null (revoked) | BLOCK |
| Freeze Authority | Must be null (revoked) | BLOCK |
| Honeypot | Must be '0' | BLOCK |
| Top Holder | <30% of supply | BLOCK |

**Caching:** 10-minute cache for performance

### 3.2 Layer 2: On-Chain Authority (OnChainAuthorityInspector)

**File:** `pumpfun_security_gate.py` (lines 232-420)

**Checks:**
- Direct Helius RPC verification
- Token program authority validation
- Upgrade authority check

### 3.3 Layer 3: Holder Concentration (HolderConcentrationAnalyzer)

**File:** `pumpfun_security_gate.py` (lines 422-900)

**Wallet Cluster Detection (Bubblemaps-style):**

```python
# DEX-AWARE THRESHOLDS (Dec 7, 2025 Fix)
cluster_max_allowed_pct_pumpfun = 0.45  # 45% for Pump.fun/PumpSwap
cluster_max_allowed_pct_raydium = 0.25  # 25% for Raydium (strict)
cluster_min_wallets = 3                  # Minimum wallets to form cluster
```

**Detection Logic:**
1. Get top 15 holders from Helius API
2. Trace funding source for each holder wallet
3. Group wallets by common funding source
4. If 3+ wallets from same source hold >threshold% = BLOCK

**Whitelist for Pump.fun Distributors:**
```python
pumpfun_whitelisted_sources = {
    '5Q544fKrFoe6tsEbD7S8EmxGTJYAKtTVhAW5Q5pge4j1',  # Pump.fun program
    # Additional known graduation addresses...
}
```

### 3.4 DEX-Aware Decision Logic

**File:** `pumpfun_security_gate.py` (lines 1130-1250)

```
┌────────────────────────────────────────────────────────────────────┐
│                    DEX-AWARE SECURITY RULES                        │
├────────────────────────────────────────────────────────────────────┤
│ DEX          │ LP Lock Req │ Cluster Thresh │ UNKNOWN Handling    │
├────────────────────────────────────────────────────────────────────┤
│ Pump.fun     │ NO (bonding)│ 45%           │ ALLOW               │
│ PumpSwap     │ NO (grad'd) │ 45%           │ ALLOW               │
│ Raydium      │ YES (verify)│ 25% (strict)  │ ALLOW if checks pass│
└────────────────────────────────────────────────────────────────────┘
```

---

## 4. AI Decision System

### 4.1 Super AI Engine

**File:** `super_ai_engine.py` (LOCKED - DO NOT MODIFY)

**Historical Data Sources (in priority order):**
1. `token_performance` table (primary - has ROI outcomes)
2. `signal_history` table (secondary - entry characteristics)
3. JSON learning files (fallback)

**Confidence Calculation:**
```
Base Confidence = Pattern Match Quality (0-100%)
+ Social Bonus (0-15%)
- Penalties (max -40%)
= Final Confidence
```

### 4.2 Similarity Scorer

**File:** `similarity_scorer.py`

**5-Category Matching:**

| Category | Weight | Metrics Compared | Match Threshold |
|----------|--------|------------------|-----------------|
| Market | 25% | Market cap, liquidity ratio, volume | 50% of weight |
| Technical | 30% | RSI, trend score, candlestick patterns | 50% of weight |
| Social | 20% | Social score, tweets, unique users | 50% of weight |
| Lifecycle | 15% | Age, lifecycle stage, peak distance | 50% of weight |
| Security | 10% | Holder concentration, LP lock status | 50% of weight |

**Match Requirements:**
- Total score ≥ 50
- At least 3 categories matched
- MUST include technical AND market match

### 4.3 Conviction Scoring

**V2 Conviction System:**
- SNIPER signal: ≥9 points (highest quality)
- EARLY_ENTRY: ≥7 points

**Points awarded for:**
- Strong bullish chart patterns (+2)
- High social engagement (+2)
- Optimal liquidity ratio (+1)
- Early lifecycle stage (+1)
- Low holder concentration (+1)
- Volume spike detected (+1)

---

## 5. Monitoring & Exit System

### 5.1 Token Monitoring Manager

**File:** `token_monitoring_manager.py`

**Responsibilities:**
- Track all active positions
- Schedule price checks
- Coordinate exit decisions
- Prevent signal duplication

**Monitoring Intervals:**
- Initial: Every 2-5 minutes
- After 1 hour: Every 10-15 minutes
- After 4 hours: Every 30 minutes

### 5.2 Exit Strategy AI

**File:** `exit_strategy_ai_learning.py`

**Exit Decision Factors:**
1. ROI vs entry price
2. Trend reversal detection
3. Volume decline analysis
4. Market correlation (BTC/SOL impact)
5. Danger index score
6. Micro-exhaustion signals

### 5.3 Take-Profit System

**4-Tier TP Levels:**
| Level | Target | Action |
|-------|--------|--------|
| TP1 | +30-50% | Sell 25% |
| TP2 | +75-100% | Sell 25% |
| TP3 | +150-200% | Sell 25% |
| TP4 | +300%+ | Sell remaining |

**Hard Guards:**
- Drawdown guard: Sell if drops >50% from peak
- Time guard: Force exit after 24 hours

---

## 6. Key Files & Responsibilities

| File | Purpose | Critical Functions |
|------|---------|-------------------|
| `start_bot.py` | Main orchestrator | `main()`, discovery loop |
| `pumpfun_security_gate.py` | 3-layer security | `PumpFunSecurityGate.verify()` |
| `super_ai_engine.py` | AI confidence/conviction | `SuperAIEngine.analyze()` |
| `similarity_scorer.py` | Pattern matching | `SimilarityScorer.calculate_similarity()` |
| `unified_sender.py` | Signal dispatch | `signal_bus.send()` |
| `token_monitoring_manager.py` | Position tracking | `TokenMonitoringManager.start_monitoring()` |
| `chart_analyzer.py` | Technical analysis | `analyze_token_trend()` |
| `social_verification.py` | Social scoring | `SocialVerifier.verify()` |
| `exit_strategy_ai_learning.py` | Exit decisions | `exit_strategy_ai.should_exit()` |
| `models.py` | Database models | All SQLAlchemy models |

---

## 7. External API Dependencies

### 7.1 Primary APIs

| API | Purpose | Rate Limit | Fallback |
|-----|---------|-----------|----------|
| **DexScreener** | Token discovery, price data, LP lock | High | BirdEye |
| **GoPlus** | Security analysis | Medium | On-chain check |
| **Helius** | Solana RPC, holder data | High | SolScan |
| **TweetScout** | Social verification | Low | Skip (bonus only) |
| **Telegram Bot** | Signal delivery | High | N/A |

### 7.2 Secondary/Fallback APIs

| API | Purpose |
|-----|---------|
| BirdEye | Price data fallback |
| Jupiter | Token list, price info |
| SolScan | Security verification fallback |

### 7.3 Infrastructure

| Service | Purpose |
|---------|---------|
| PostgreSQL (Neon) | Persistent data storage |
| Flask | Web dashboard |
| Gunicorn | WSGI server |
| AsyncIO | Async task management |

---

## 8. Database Schema

### 8.1 Core Tables

**signal_history** - All generated signals
```sql
- id (PK)
- token_address
- token_name, token_symbol
- signal_type (BUY, LEARNING, REJECTED)
- confidence_score
- conviction_score
- market_cap_at_signal
- price_at_signal
- social_score
- monitoring_session_id
- monitoring_active
- created_at
```

**token_performance** - ROI tracking
```sql
- id (PK)
- token_address
- token_name, token_symbol
- entry_price, entry_market_cap
- entry_confidence, conviction_score
- exit1_price, exit1_roi_pct
- exit2_price, exit2_roi_pct
- exit3_price, exit3_roi_pct
- total_roi_pct
- max_roi_pct
- outcome_category (WINNER, LOSER, etc.)
- total_time_held_hours
```

**token_rejection** - Rejection learning
```sql
- id (PK)
- token_address
- rejection_reason
- security_flags
- blocked_by_layer (goplus, on_chain, holders)
- created_at
```

**exit_signals** - Exit signal history
```sql
- id (PK)
- token_address
- signal_type (TP1, TP2, SELL, STOP)
- roi_at_exit
- reason
- created_at
```

**monitoring_sessions** - Active position tracking
```sql
- session_id (PK)
- token_address
- start_time
- status (ACTIVE, COMPLETED, STOPPED)
- stop_reason
```

---

## 9. Signal Types & Thresholds

### 9.1 Entry Signal Thresholds

| Signal Type | Confidence | Conviction | Action |
|-------------|------------|------------|--------|
| **BUY** | ≥65% | ≥9 | Active monitoring, notify user |
| **LEARNING** | 50-64% | Any | Passive data collection |
| **REJECTED** | <50% | Any | Log for pattern learning |

### 9.2 Exit Signal Types

| Signal | Trigger | Action |
|--------|---------|--------|
| **TP1-TP4** | Target ROI hit | Partial exit |
| **SELL** | Reversal detected | Full exit |
| **STOP** | Drawdown guard | Emergency exit |

### 9.3 Onboarding Mode (Optional)

During data collection phase:
- Confidence threshold: 50% (relaxed from 65%)
- Conviction threshold: 5 (relaxed from 9)
- Security checks: UNCHANGED (always strict)

---

## 10. Risk Management

### 10.1 Pre-Entry Protections

1. **3-Layer Security Gate** - Blocks rugs before entry
2. **DEX-Aware LP Verification** - Ensures liquidity safety
3. **Wallet Cluster Detection** - Catches coordinated dumps
4. **Historical Pattern Matching** - Avoids known bad patterns

### 10.2 Post-Entry Protections

1. **AI Exit Decisions** - No safety filters for active positions
2. **Hard Drawdown Guard** - -50% triggers emergency exit
3. **Time Decay** - Force exit after 24 hours
4. **Market Correlation** - Detects BTC/SOL crash impact

### 10.3 Critical Rules

⚠️ **LOCKED COMPONENTS:**
- `super_ai_engine.py` - DO NOT MODIFY
- `adaptive_conviction_system.py` - DO NOT MODIFY
- `buy_signal_ai_learning.py` - DO NOT MODIFY

⚠️ **MANDATORY RULES:**
- Positions MUST always send TP/SELL before stopping monitoring
- No silent stops allowed
- Safety filters are PRE-ENTRY only

---

## Appendix A: Recent Critical Fixes

### Dec 7, 2025 - DEX-Aware Cluster Detection
**Problem:** 25% cluster threshold blocked 40/41 tokens (98% rejection rate)
**Root Cause:** Pump.fun graduation naturally creates distribution clusters
**Fix:** Differentiated thresholds - 45% for Pump.fun/PumpSwap, 25% for Raydium
**Files Changed:** `pumpfun_security_gate.py`

### Dec 6, 2025 - Raydium LP Lock Bug
**Problem:** Raydium token with UNLOCKED LP passed as LEARNING signal
**Root Cause:** Security gate assumed ALL tokens were Pump.fun
**Fix:** Added DEX detection, require LP lock proof for Raydium
**Files Changed:** `pumpfun_security_gate.py`

### Dec 5, 2025 - Social Verification as Bonus
**Problem:** Young Pump.fun tokens rejected for lacking social presence
**Root Cause:** Social verification was a gate instead of bonus
**Fix:** Made social a bonus system (+0-15% confidence), never a blocker
**Files Changed:** `social_verification.py`

---

## Appendix B: Debugging Commands

**Check security gate decisions:**
```python
# In logs, look for:
# ✅ PUMP.FUN PASS - Token allowed through
# 🚨 WALLET CLUSTER DETECTED - Blocked by cluster detection
# 🚫 SECURITY BLOCK - Blocked by security gate
```

**Check AI decisions:**
```python
# In logs, look for:
# 🧠 Super AI confidence: X%
# 📊 Conviction score: X points
# 🎯 Signal type: BUY/LEARNING/REJECTED
```

**Check monitoring status:**
```python
# Query database:
SELECT * FROM signal_history 
WHERE monitoring_active = true 
ORDER BY created_at DESC;
```

---

**END OF DOCUMENT**

*This blueprint provides complete technical documentation for expert review of the Solana Memecoin Discovery System.*
