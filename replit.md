# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot focused on the memecoin market. Its primary goal is to achieve positive ROI with high upside potential while minimizing significant losses. The system uses AI learning, historical pattern analysis, and advanced filtering to provide reliable trading signals, aiming for sustainable performance and risk mitigation through data-driven optimization. The project envisions a future where traders can confidently navigate the volatile memecoin market, leveraging AI for superior decision-making and consistent profitability.

## CRITICAL FIX (Nov 13, 2025): Exit AI Database Tables Missing
- **ROOT CAUSE IDENTIFIED**: Production database was missing `monitoring_sessions` table entirely!
  - Code tried to write monitoring data → table didn't exist → failed silently
  - Result: Buy signals worked but NO exit AI could run (no monitoring data to work with)
  - Explains Pochita +37% → -4% slide (monitoring never actually started)
- **FIXES APPLIED**:
  1. Created `MonitoringSession` SQLAlchemy model with heartbeat tracking
  2. Added missing `created_at` column to `SignalHistory` table
  3. Ensured all models imported before `db.create_all()` runs
  4. Reduced hold boost from 0.6 → 0.2 (was too patient with drawdowns)
  5. Added hard drawdown guard: >20% from ATH = forced exit
  6. Wrapped `berlin_scheduler.log_signal_sent()` to prevent monitoring abortion
- **DEPLOYMENT NOTES**: On next restart, bot will auto-create missing tables via `db.create_all()`

## User Preferences
Preferred communication style: Simple, everyday language.
Target performance: Positive ROI with 100%+ upside potential, avoid losses over 50%.
Priority: Quality over quantity - sustainable gains over fixed percentage targets.
Focus: Minimize rugs and major losses through data-driven optimization.
- Positions MUST always send TP/SELL signals before stopping monitoring - No silent stops allowed
- Buy Signal System LOCKED - super_ai_engine.py, adaptive_conviction_system.py, buy_signal_ai_learning.py are working and should not be modified without explicit approval
- NO SAFETY FILTERS FOR ACTIVE POSITIONS - Once monitoring starts, decisions are ONLY Hold/Sell/TP based on AI + chart analysis. Safety filters are for pre-entry filtering only.
- MEMECOIN VOLATILITY AWARENESS: Exit logic redesigned to respect memecoin trading dynamics. -20% to -50% dips are normal volatility (not rugs). Bot now holds through dips using technical analysis (continuation vs exhaustion, support/resistance) instead of velocity-based panic exits.
- CONTINUATION SCORING FIX: Fixed dead zones in continuation scoring where neutral momentum/trend values (0.4-0.6) contributed 0.00 to continuation score, causing exhaustion to always win. Now neutral values contribute baseline +0.10 continuation since holding structure during dips is positive.
- PARTIAL EXIT PERCENTAGE FIX: Fixed AI calculating 100% exits for "partial" exit actions. Now enforces true partial exits: TP1 (25-50%), TP2 (30-60%), TP3 (40-85%) of current position to ensure progressive scale-outs instead of full exits disguised as partials.
- MEMECOIN VOLATILITY TOLERANCE: Complete overhaul based on research showing -20% to -50% dips are NORMAL memecoin volatility (30-50% intraday swings common). Bot now:
  - Holds through -5% to -50% dips with HOLD boosts (+0.30 to +0.50)
  - Only panics on REAL rugs: >60% dumps or liquidity removal
  - EXIT_SCORE_MARGIN increased from 0.25 to 0.40 for patience
  - ATH dump thresholds: <25% = normal, 25-40% = moderate, 40-60% = severe, >60% = rug
  - Fixed ALL panic override code paths (dump_depth_predictor, scoring, messaging)
  - Research: Memecoins are 50× more volatile than Bitcoin, winners pump after dips
- DATABASE CALCULATION FIX: Fixed token_performance table ROI calculations and ensured correct saving of percent_to_exit.
- TOKEN PERFORMANCE DATABASE BUG FIX: Fixed critical bug where tokens weren't being saved to token_performance table due to logging exceptions and an invalid retry wrapper.
- SELL SIGNAL PARTIAL EXIT BUG FIX: Fixed SELL signals incorrectly showing partial exit percentages; now forces 100% exits for SELL signals.
- CRITICAL: SELL SIGNALS NOT SAVING TO TOKEN_PERFORMANCE: Fixed validator logic flaw blocking all SELL signal database writes, ensuring complete exit data for AI learning.
- **EMERGENCY RUG PROTECTION FIX (Nov 10, 2025):** Added critical missing security checks to prevent rug pulls:
  - FREEZE_AUTHORITY hard block: Instantly rejects tokens where creator can freeze all transfers (instant rug capability)
  - LP LOCK DURATION verification: Graduated scoring based on lock expiry (30+ days = +5 points, 7-30 days = -3 points, <7 days = -5 points)
  - Prevents rugs like ANI, SIRIUS, NUKA that had freeze authority or short LP locks
- **DUPLICATE DETECTION FIX (Nov 10, 2025):** Changed from name-based to address-only duplicate detection. Fixes bug where tokens with same name but different addresses were incorrectly blocked (e.g., "High Calorie Human" HCH). Includes automatic migration to clean legacy data.
- **SECURITY VERIFICATION SILENT FAILURE FIX (Nov 11, 2025):** Fixed critical production bug where security checks crashed silently:
  - **Root Cause**: graduated_security_scoring crashed on malformed GoPlus data (None values), logged at DEBUG only, returned fallback -3 score allowing risky tokens through
  - **Fix**: Added GoPlus data normalization with safe_int_str/safe_float helpers, comprehensive try/except error handling, complete return dictionaries for all code paths
  - **Result**: Security scoring now runs reliably, INFO-level logs visible in production, tokens properly scored based on LP lock/freeze_authority/honeypot checks
  - **Verification**: Search logs for `[GRADUATED SCORING]`, `[LP LOCK]`, `[SCORE BREAKDOWN]` markers to confirm fix is active
- **LIQUIDITY LOCK SECURITY ENHANCEMENT (Nov 11-12, 2025):** Improved LP lock detection with smart confirmed-unlock blocking:
  - **Lock Detection**: Tracks `has_any_locked_liquidity` from GoPlus lock tags AND DexScreener confirmations
  - **Graduated Scoring**: 
    - Locked LP ≥$60K for 30+ days: +5 points (safe)
    - Locked LP but short duration (7-30 days): -3 points
    - Locked LP but < $60K: -3 points (still safer than unlocked)
    - 1-5 LP holders (uncertain lock status): -2 points (medium risk, ALLOWED)
    - GoPlus "0" string: -2 points (treated as missing data, not actual 0 holders)
  - **HARD BLOCKS (Instant Rejection)**:
    - Freeze authority present: Creator can freeze all transfers (instant rug capability)
    - CONFIRMED unlocked liquidity: lp_holder_count > 5 only (multiple holders = not locked)
  - **CRITICAL FIX (Nov 12)**: GoPlus returns STRING "0" for missing/unavailable data in BOTH lp_holder_count AND lp_total_supply
    - **Phase 1**: Fixed lp_holder_count "0" → treated as uncertain (-2) instead of confirmed unlocked (-999)
    - **Phase 2**: Fixed lp_total_supply "0" → no penalty instead of "no liquidity" (-2)
    - **Root Cause**: Three stacked -2 penalties (-6 total) made even renounced tokens fail the -3 threshold
    - **Before Fix**: Uncertain lock (-2) + Low holders (-2) + "No liquidity" (-2) + Renounced (+2) = **-4** (fails -3 threshold)
    - **After Fix**: Uncertain lock (-2) + Low holders (-2) + Renounced (+2) = **-2** (passes -3 threshold)
    - **Production Impact**: Fixed 100% rejection bottleneck where 0 of 79 tokens passed security
  - **Result**: Prevents confirmed rugs while allowing tokens with uncertain/missing lock data to pass based on other factors

## System Architecture

### Core Pipeline
The system processes tokens through a multi-stage pipeline:
- **Optimized Discovery**: Filtering based on market cap, liquidity, age, and volume.
- **Market Validation & Security Verification**: Detecting bot manipulation and using GoPlus API for risk scoring.
- **Social Verification**: Analyzing Twitter trends and influencer engagement.
- **Technical Chart Analysis (TA)**: Incorporating RSI, momentum, support/resistance, and entry timing.
- **Expanded Conviction Scoring**: A 0-20 point system factoring entry timing and social trending.
- **Probabilistic AI Pattern Similarity**: Primary AI for pattern analysis and win rate prediction.
- **AI Consensus System**: Ensures Entry AI and Exit AI agree before a buy signal is issued, preventing premature exits. Tracks consensus decisions in a `position_contexts` table.

### Backend and Infrastructure
- **Flask Web Application**: Provides a dashboard and RESTful API.
- **Event-Driven Processing**: Queue-based architecture with backpressure management.
- **Multi-Source Integration**: Combines various APIs with intelligent fallback mechanisms.
- **Self-Healing System**: Automatic API failure detection, circuit breaker patterns, and crash-proof auto-restarts.
- **Caching Layer**: LRU eviction for memory management.
- **Offline-Resistant Operation**: Persistent storage, append-only logging, and background sync.
- **Production Logging**: Database-backed for real-time visibility.
- **Critical Database Connection Handling**: Implements retry logic and session refreshing for PostgreSQL.

### Data Storage & Tracking
- **JSON-based Storage**: Token memory system for deduplication.
- **Bulletproof Tracking System**: Five independent, thread-safe tracking methods.
- **PostgreSQL**: Durable persistence for hourly statistics, Telegram audit logs, exit signals, and `position_contexts` table.
- **Advanced Duplicate Prevention**: Atomic pre-send locking and three-layer deduplication.
- **Automatic Schema Bootstrap**: Ensures database tables are created on startup.
- **Smart Exit AI Database Learning**: Continuously learns from every exit to improve timing, capturing 29 new columns in `exit_chart_patterns` table for detailed analysis and post-exit outcomes.

### Security & Risk Management
- **Token Contract Analysis**: GoPlus API assigns security risk scores.
- **Red Flag Filtering**: Rejects known scam patterns.
- **Signal Security Monitor**: Validates signals against quality controls and conviction scoring, enforcing minimum AI confidence (60%).
- **Post-Pump Detection**: Blocks tokens showing 4+ overextension signals.
- **LP Lock Verification**: Enforces liquidity lock requirements.
- **ATH Tracking & Anti-Dump System**: Tracks all-time high and triggers phased exits.
- **Rug Pull Detection**: Real-time liquidity monitoring with 3-strike confirmation system.

### Signal Generation
- **V2 Conviction Scoring**: Additive system with measurable factors.
- **Dual Signal Types**: SNIPER (≥9 points) and EARLY_ENTRY (≥7 points).
- **Quality Over Quantity**: Strict thresholds for 1-3 high-quality signals daily.
- **ML Predictions**: Provides 3.5x - 8.0x multiplier predictions.
- **4-Tier Take-Profit System**: TP_1, TP_2, TP_3, TP_4 with monitoring stopping after 3 TPs or 1 SELL signal.

### Intelligent AI Exit System
- **5-Stage Profit-Taking Pipeline**: Takes profits at market peaks using chart analysis and historical learning, incorporating: Historical Learning, Dump Depth Prediction, Recovery Potential Scoring, Tiered Exit Allocation Curve, and Decision Evidence Logging.
- **Smart Exit AI with Chart-Aware HOLD Boosts**: Incorporates a **TechnicalContextService**, **ExitScoreComposer**, and an **AI Exit Decision Engine** to prevent premature exits based on technical analysis (support/resistance, trend, momentum) with a chart-aware HOLD boost when at support in an uptrend.
- **Near-Entry Protection System**: Conditionally applies a hold score boost to new positions (<15 min old) with moderate losses.
- **Intelligent Profit-Taking Bug Fix**: Correctly classifies negative ROI exits as "SELL" signals.
- **EXIT_SCORE_MARGIN = 0.15**: Exit action must score significantly higher than hold.
- **Continuation vs Exhaustion Scoring**: Dynamic scoring based on market conditions.
- **Passive Learning Integration**: Loads post-exit outcomes to refine future decisions.
- **Adaptive Check Intervals**: Fast checks for active tokens, slower for stabilized ones.
- **Momentum Confirmation**: Avoids exiting during strong pumps.
- **Reversal Detection**: Multi-timeframe reversal analysis.
- **Market Correlation Detection**: Detects sector-wide dumps to boost exit urgency.

## External Dependencies

### Primary APIs
- **DexScreener API**: Token discovery and real-time price data.
- **TweetScout API**: Social media verification and engagement analysis.
- **GoPlus API**: Token security analysis and risk assessment.
- **Solana Tracker API**: Real-time token data and market validation.

### Secondary APIs & Fallbacks
- **BirdEye API**: Fallback for token price data and metadata.
- **Jupiter API**: Fallback for token lists and price information.
- **Helius API**: Solana RPC methods and on-chain data.
- **SolScan API**: Fallback for token security verification.

### Communication & Monitoring
- **Telegram Bot API**: Facilitates signal delivery.
- **Cloudflare Protection**: API reliability and bypass mechanisms.

### Infrastructure Dependencies
- **Python 3.8+**: Primary programming language and runtime.
- **Flask Framework**: Powers the web interface and API endpoints.
- **AsyncIO**: Asynchronous processing and queue management.
- **Requests Library**: Handles HTTP client operations.
- **PostgreSQL**: Database for persistent storage.