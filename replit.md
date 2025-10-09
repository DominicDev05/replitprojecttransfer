# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot designed to achieve consistent 30% gains while minimizing losses over 50%. It employs historical pattern analysis, conviction score optimization, and advanced duplicate prevention to deliver reliable trading signals. The system prioritizes sustainable performance, combining AI learning, enhanced filtering, and data-driven improvements.

## User Preferences
Preferred communication style: Simple, everyday language.
Target performance: Consistent 30% gains, avoid losses over 50%.
Priority: Quality over quantity - sustainable performance over high-risk chasing.
Focus: Minimize rugs and major losses through data-driven optimization.

**CRITICAL USER RULES:**
- **Positions MUST always send TP/SELL signals before stopping monitoring** - No silent stops allowed
- **Buy Signal System LOCKED** - super_ai_engine.py, adaptive_conviction_system.py, buy_signal_ai_learning.py are working and should not be modified without explicit approval
- **NO SAFETY FILTERS FOR ACTIVE POSITIONS** - Once monitoring starts, decisions are ONLY Hold/Sell/TP based on AI + chart analysis. Safety filters are for pre-entry filtering only.

## Recent Critical Fixes

### Critical Pattern Matching Fix (Oct 9, 2025 - Latest)
**Problem:** AI picking tokens about to crash (e.g., DBULL at 140k → crashed to 100k in 5min). Tier files used for pattern matching were STALE!

**Root Cause:** When 16 tokens were reclassified from normal/successful → failure, the main database was updated but the separate tier files (`failures.json`, `normal_outcomes.json`, `successful_outcomes.json`) the AI uses for pattern matching were NOT updated. AI was matching against OUTDATED successful patterns that should be failures!

**Complete Solution:**
1. **Regenerated Tier Files** (`regenerate_tier_files.py`):
   - Failures: 105 → 121 (+16 bad patterns now avoided) ✅
   - Normal: 20 → 11 (-9 removed)
   - Successful: 13 → 6 (-7 removed)
   - Backups created before changes

2. **Pattern Matching Now Correct**:
   - AI matches against only **6 truly successful patterns** (not 13 fake ones)
   - Avoids **16 bad patterns** that crashed >20% from peak
   - Has **121 failure patterns** to avoid (instead of 105)

**Result:** AI now uses CORRECT, UPDATED pattern matching. Won't pick tokens matching failure patterns disguised as successful ones.

### Intelligent 3-TP Exit System (Oct 9, 2025)
**Problem:** Need intelligent timing and sizing for 3 take-profit signals per token to maximize returns while securing profits.

**Complete Solution:**
1. **Position-Aware Percentage Sizing**:
   - **TP 1/3 (15-25%)**: Secure early profits, prevent total loss
   - **TP 2/3 (30-50%)**: Capture momentum on strong runs
   - **TP 3/3 (40-70%)**: Maximize peak capture, larger exit at tops
   - AI dynamically adjusts within ranges based on ROI, momentum, risk factors

2. **Moon Bag Advisory** (3rd TP only):
   - Detects high upside potential: momentum >0.7, social >70, trend >0.7, velocity >5
   - Suggests keeping remainder for "moonshot" if 2+ indicators strong
   - Included in AI reasoning: "💼 MOON BAG: Consider keeping remainder for potential moonshot"

3. **Clear Position Messaging**:
   - Headers show "TAKE PROFIT #1", "TAKE PROFIT #2", "TAKE PROFIT #3"
   - Monitoring status shows position: "Still monitoring (TP 1/3)"
   - Final TP warning: "⚠️ FINAL TAKE PROFIT (3/3) - NO MORE UPDATES FOR THIS TOKEN"

4. **Database Cleanup**:
   - Reclassified 16 tokens with >20% drawdown violations from NORMAL/SUCCESSFUL → FAILURE
   - New distribution: 121 failures (79.1%), 11 normal (7.2%), 6 successful (3.9%)
   - Ensures AI only learns from truly successful patterns

**Implementation**:
   - `ai_exit_decision_engine.py`: Position-aware context, percentage ranges, moon bag detection
   - `unified_sender.py`: TP position extraction and warning messages
   - `reclassify_drawdown_tokens.py`: Database cleanup with backup snapshots
   - `regenerate_tier_files.py`: Sync tier files with updated classifications

**Result:** AI now intelligently times and sizes 3 TPs to maximize profits, with clear user communication and clean learning data.

### 3-Tier Classification System with Golden Rules (Oct 8, 2025)
**Problem:** 66 duplicate token entries corrupting AI learning data, no distinction between mediocre and exceptional outcomes.

**Complete Solution:**
1. **Deduplication** (`reclassify_three_tier_system.py`):
   - Removed 66 duplicate entries (same token address counted multiple times)
   - From 204 entries → 138 unique tokens
   - CANVAS had 25 duplicates, memories had 15 duplicates removed

2. **3-Tier Classification System**:
   - **FAILURES** (ROI < 0%): 105 tokens (76%) - Patterns to AVOID
   - **NORMAL** (ROI 0-50%): 20 tokens (14%) - Okay but not our goal
   - **SUCCESSFUL** (ROI 50%+): 13 tokens (9%) - Our TARGET patterns
   
3. **Golden Rules for Buy Signals** (NEW):
   - ✅ **Rule #1**: Token MUST match at least 1 SUCCESSFUL (50%+ ROI) historical pattern
   - ✅ **Rule #2**: Normal + Successful pattern matches MUST outweigh Failure matches (by quantity)
   - 🚫 **If rules fail**: LEARNING signal only (even with 65%+ confidence)

4. **Implementation**:
   - `buy_signal_ai_learning.py`: New `calculate_three_tier_pattern_matching()` function
   - `fixed_security_verification.py`: Updated `verify_signal_confidence()` to enforce golden rules
   - Pattern matching analyzes similarity across market cap, liquidity, social score, chart momentum, conviction

**Result:** AI now only generates BUY signals for tokens matching proven 50%+ ROI patterns, protecting against mediocre outcomes.

### AI Learning Data Corruption Fixed (Earlier)
**Problem:** Bot success rate crashed from 80% (Oct 4) to <10% (Oct 6-8) due to systematic AI learning data corruption.

**Root Cause:** "Sustainable ROI" logic incorrectly rejected 34 profitable tokens (30-95% ROI) based on security flags (liquidity lock, mintability) instead of actual ROI performance.

**Complete Solution:**
1. **Profitability Logic Fixed** (`buy_signal_ai_learning.py`):
   - Changed from security-based to ROI-based classification
   - Simple rule: ROI ≥30% = profitable (regardless of security flags)
   - Security flags now tracked separately, not used for profitability determination

2. **Data Reclassification** (`fix_corrupted_ai_data.py`):
   - Fixed `was_profitable` field for 34 misclassified tokens
   - Fixed `learning_roi` field to use actual ROI (not inverted negative values)
   - Result: 44 profitable outcomes (21.7%) with +81.9% avg learning ROI
   - Unprofitable: 159 outcomes (78.3%) with -35.3% avg learning ROI

3. **Pattern Matching Restored**:
   - AI now learns from ALL 44 profitable outcomes (was only learning from 1)
   - +4300% increase in available learning data
   - Conviction adjustments rebuilt with correct statistics

4. **Data Protection**:
   - Snapshots created: `ai_learning/snapshots/buy_outcomes_corrected_*.json`
   - Backup files preserved for audit trail

## System Architecture

### Core Pipeline Architecture
The system utilizes a multi-stage pipeline:
1.  **Progressive Token Reprocessing**: Multi-stage retry system (15min, 1hr, 3hr intervals).
2.  **Optimized Discovery Stage**: Enhanced filtering for early detection (market cap $50K-$400K, liquidity $5K min, age 5min-24 hours, volume $3K+).
3.  **Market Validation**: Bot manipulation detection (max 50x volume/MC ratio).
4.  **Security Verification**: Enhanced GoPlus API analysis (risk score 7/10 min, honeypot detection, liquidity locks $60K+, zero-tolerance failure blocking).
5.  **Social Verification with Trending Detection**: Twitter trending status, acceleration velocity, and influencer scores (10+ tweets, 5+ users, 300+ engagement).
6.  **Technical Chart Analysis (TA)**: RSI, momentum tracking, support/resistance, and entry timing logic with 4-signal overextension detection.
7.  **Expanded Conviction Scoring**: An enhanced 0-20 point system factoring entry timing and social trending.
8.  **Probabilistic AI Pattern Similarity (BuySignalAILearning)**: Primary AI system for pattern analysis, win rate prediction, and ROI focus.

### Backend Architecture
-   **Flask Web Application**: Dashboard and RESTful API endpoints.
-   **Event-Driven Processing**: Queue-based architecture with backpressure management.
-   **Multi-Source Integration**: Combines DexScreener, BirdEye, Helius, and Jupiter APIs with intelligent fallback chains.
-   **Self-Healing System**: Automatically detects and fixes API failures using circuit breaker patterns.
-   **Caching Layer**: Employs LRU eviction for memory management and API call reduction.
-   **Offline-Resistant Operation**: Leverages persistent storage, append-only logging, and background sync.
-   **Crash-Proof Auto-Restart**: Bot automatically restarts on crashes with exponential backoff (30s to 300s), max 50 retries per session, detailed crash logging to `/tmp/bot_crash.log`.

### Data Storage & Tracking
-   **JSON-based Storage**: Token memory system with 24-hour tracking for deduplication.
-   **Signal Tracking**: Comprehensive ROI tracking across multiple timeframes.
-   **Bulletproof Tracking System**: Five independent tracking methods (Primary JSON, Backup JSON, Emergency Log, Memory Storage, Individual Files) with thread-safe operations.
-   **Performance Analytics**: Tracks success rates, conviction scores, and identifies top/worst performers.
-   **Rejection Tracking System**: Logs every token rejection with full metrics, including pipeline stage.
-   **PostgreSQL Durable Persistence**: Stores hourly statistics, Telegram audit logs, and exit signals, ensuring zero data loss across restarts.

### Security & Risk Management
-   **Token Contract Analysis**: Assigns security risk scores (0-10) via GoPlus API.
-   **Red Flag Filtering**: Rejects tokens matching known scam patterns.
-   **Signal Security Monitor**: Validates all signals against quality controls and conviction scoring.
-   **Minimum Confidence Enforcement**: Two-layer protection blocks signals with <60% AI confidence.
-   **Post-Pump Detection**: Hard blocks tokens showing 4+ overextension signals.
-   **LP Lock Verification**: Enforces liquidity lock requirements.

### Signal Generation
-   **V2 Conviction Scoring**: Additive system with measurable factors.
-   **Dual Signal Types**: SNIPER mode (≥9 points) and EARLY_ENTRY mode (≥7 points).
-   **Quality Over Quantity**: Strict thresholds for 1-3 high-quality signals daily.
-   **ML Predictions**: Provides 3.5x - 8.0x multiplier predictions.

### Intelligent AI Exit System
-   **Pattern Learning**: Learns from 1,600+ historical exit decisions.
-   **Similar Pattern Matching**: Compares current token charts with past successful exits.
-   **Reversal Detection**: Identifies where similar tokens reversed to time exits before drops.
-   **Chart Analysis Integration**: Uses support/resistance, trend direction, and momentum.
-   **Historical Success Rates**: Calculates success rates of hold/partial/full exits in similar situations.
-   **Goal-Oriented**: Designed to sell near tops and prevent significant losses.
-   **ROI Velocity Tracking**: Monitors profit rate changes across 5min/15min/30min windows.
-   **Risk-Adjusted Position Sizing**: Dynamically adjusts exit percentages (15-85%) based on volatility, liquidity, ROI velocity, momentum, and resistance levels.
-   **Multi-Timeframe Reversal Detection**: Analyzes price changes across 5m/15m/1h timeframes with weighted confluence scoring.
-   **Passive Learning Tracker**: Tracks tokens after exit for up to 7 days to learn if sold too early/late, feeding data to exit AI.
-   **Market Correlation Detection**: Detects sector-wide dumps and boosts exit urgency.
-   **Exit Success Rate Tracking**: Records exit decisions, evaluates outcomes, and builds historical data for AI improvement.
-   **ATH Tracking & Anti-Dump System** (Oct 9, 2025): Tracks all-time high price/market cap/timestamp during monitoring. Detects rapid dumps from ATH with severity thresholds: (1) Critical dumps >25% in <30min trigger 85% immediate exit, (2) Major dumps >20% in <30min trigger 70% exit, (3) Significant dumps >15% in <10min trigger 55% exit. Moderate dumps >10% from ATH boost base exit percentage to protect profits.

## External Dependencies

### Primary APIs
-   **DexScreener API**: Token discovery and real-time price data.
-   **TweetScout API**: Social media verification and engagement analysis.
-   **GoPlus API**: Token security analysis and risk assessment.
-   **Solana Tracker API**: Real-time token data and market validation.

### Secondary APIs & Fallbacks
-   **BirdEye API**: Fallback for token price data and metadata.
-   **Jupiter API**: Fallback for token lists and price information.
-   **Helius API**: Solana RPC methods and on-chain data.
-   **SolScan API**: Fallback for token security verification.

### Communication & Monitoring
-   **Telegram Bot API**: Facilitates signal delivery.
-   **Cloudflare Protection**: API reliability and bypass mechanisms.
-   **Circuit Breakers**: Automatic failover and API health monitoring.

### Infrastructure Dependencies
-   **Python 3.8+**: Primary programming language and runtime.
-   **Flask Framework**: Powers the web interface and API endpoints.
-   **AsyncIO**: Asynchronous processing and queue management.
-   **Requests Library**: Handles HTTP client operations.
-   **PostgreSQL**: Database for persistent storage.