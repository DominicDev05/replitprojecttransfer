# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot designed for Pump.fun tokens. Its core purpose is to generate positive ROI with high upside potential while rigorously minimizing losses. The system leverages AI learning, historical pattern analysis, and advanced filtering to provide reliable trading signals exclusively from Pump.fun, ensuring guaranteed liquidity locks and mitigating rug pull risks. By focusing on Pump.fun's fair-launch platform, the bot targets tokens with verified locked liquidity across all stages, from bonding curve to Raydium or Meteora graduation with burned LP tokens.

## User Preferences
Preferred communication style: Simple, everyday language.
Target performance: Positive ROI with 100%+ upside potential, avoid losses over 50%.
Priority: Quality over quantity - sustainable gains over fixed percentage targets.
Focus: Minimize rugs and major losses through data-driven optimization.
Signal Target: ~10 signals per day (adjusted November 16, 2025 from 1-3/day for increased volume).
Positions MUST always send TP/SELL signals before stopping monitoring - No silent stops allowed.
Buy Signal System LOCKED - super_ai_engine.py, adaptive_conviction_system.py, buy_signal_ai_learning.py are working and should not be modified without explicit approval.
NO SAFETY FILTERS FOR ACTIVE POSITIONS - Once monitoring starts, decisions are ONLY Hold/Sell/TP based on AI + chart analysis. Safety filters are for pre-entry filtering only.

## Recent Changes
**November 20, 2025 - CRITICAL EXIT FIXES (Post-Expert Review)**
- **Root Cause**: Three bugs prevented TPs from firing during 90-100% pumps, causing -7% to -13% losses instead
- **Fix #1 - HOLD Boost Gating**: Boosts now capped based on ROI (full 0.8 boost only if ROI <25%, capped to 0.2 if ROI >50%)
- **Fix #2 - Cache Invalidation**: Technical scores cache reduced from 60s to 5s, key includes price to invalidate on movement
- **Fix #3 - Weight Rebalancing**: ML risk weight increased from 0.15 to 0.25 (67% boost), momentum from 0.15 to 0.20
- **Impact**: HOLD score drops from 0.9 to 0.5 at high ROI, allowing exit gap to form and TPs to fire
- **Status**: Fixes applied, awaiting production validation
- **Files Modified**: ai_exit_decision_engine.py, technical_context_service.py, exit_score_composer.py

**November 20, 2025 - Context-Driven TP System (Cascade Prevention Fix)**
- **Root Cause**: ATH dump detector triggered all remaining TPs when price pulled back >25%, bypassing intended staggered exits (True Adam fired TP1/TP2/TP3 within minutes)
- **Solution**: Replaced hard-coded ROI/time thresholds with qualitative context-aware TP scheduler
- **ContextClassifier**: Aggregates chart signals (trend, structure, momentum, volume, multi-timeframe) to classify bullish/bearish/very_bearish contexts
- **TPScheduler**: Each TP requires NEW bearish signal or context shift
  * TP1: Chart turns bearish while in profit
  * TP2: MORE bearish than TP1 OR new high with reversal risk OR bullish recovery
  * TP3: Very bearish OR activity dropping OR stagnation
- **Context Snapshots**: Saves bearishness_at_tp1, price_at_tp1, highest_price_since_tp1/tp2 to persistent state for comparison across restarts
- **All TP Paths Gated**: Both AI partial exits AND fallback trailing stops now check TPScheduler before firing
- **Rug Override Preserved**: Severe cases (>45% dump in <5min, >30% liquidity drain) bypass context and cascade immediately
- **Expected Impact**: Stop cascade TPs during normal volatility, capture full pump cycles through staged exits, maintain memecoin-aware exit timing

**November 18, 2025 - Panic Selling Fix (Critical Production Fix)**
- **Root Cause Identified**: Exit system was triggering on normal memecoin volatility (-15% to -40% pullbacks), causing massive missed opportunities (SPACECAT -15.5% exit → +276% pump missed, 67 dude -5.8% exit → huge pump missed)
- **High Activity Detection**: New detection using `volume_profile` from context ('explosive', 'high', 'moderate' = >0.5x MC daily volume)
- **Structure Penalty Cap**: When liquidity ≥20% AND high volume detected, cap structure penalty at -0.4 to prevent panic sells during support breaks
- **High Activity Boost**: Add +0.25 exit score boost when high liquidity + high volume, overriding bearish signals during active pumps
- **ATH Dump Bypass**: Ignore pullbacks up to 40% when high activity detected (30-40% pullbacks = normal memecoin volatility)
- **Liquidity Drain Safeguard**: Exit if liquidity drops >30% from entry (though Pump.fun locked liquidity makes this rare)
- **Pump.fun Context**: All tokens have LOCKED liquidity, so drain check never blocks legitimate pumps but catches rare rugs that bypass locks
- **Expected Impact**: Stop panic selling during normal volatility, capture full pump cycles, maintain rug protection through liquidity monitoring

**November 16, 2025 - AI Learning System Complete Overhaul (Major Update)**
- **Multi-Timeframe Exit Analysis**: Exit AI now analyzes 5m, 1h, 4h timeframes instead of 60-120 second charts to prevent panic sells like KB token (-8%)
- **Database Peak ROI Tracking**: Passive learning tracker now updates `exit_signals.max_roi_pct` in real-time during 7-day tracking (fixes 41 token showing 41% instead of 100%)
- **Comprehensive Exit Decision Logging**: Full visibility into WHY AI decides to exit/hold with all metrics, timeframes, momentum, trends, and action scores
- **Missed Opportunity Alerts**: Logs prominent warnings when tokens pump >20% after exit with exact missed profit calculations for AI learning
- **Chart Pattern Context**: AI now learns which chart patterns (candlestick, RSI, momentum, trend) led to "sold too early" vs "sold perfectly" outcomes
- **Zero-Safe ROI Calculations**: Centralized helper prevents ZeroDivisionError crashes when exit_market_cap is zero
- **Expected Impact**: Stop early exits, capture full max ROI, enable pattern-based AI learning, complete learning loop closure

**November 16, 2025 - Conviction System Fix (5-Minute Fix)**
- **Conviction Import Fixed**: Updated `adaptive_conviction_system.py` to import from correct module (`IntelligentDecisionMaker`)
- **Quality Gate Restored**: BUY signals now require BOTH ≥65% AI confidence AND ≥9 conviction points
- **Console Bot Disabled**: Console workspace bot completely disabled - only deployment bot runs on reversed VM
- **Expected Impact**: Higher quality BUY signals (dual-gate validation), LEARNING signals continue populating database

**November 16, 2025 - Volume Threshold Relaxation (Architect-Approved)**
- **Volume Thresholds Dramatically Relaxed**: Leveraging Pump.fun's bonded liquidity protection
  * <1h tokens: 120x ratio (up from 45x) - catch viral winners like SAME Coin
  * 1-6h tokens: 80x ratio (up from 35x)
  * 6-24h tokens: 45x ratio (up from 25x)
- **Hard Blocks Reserved for Critical Manipulation**: Only block when BOTH >200x volume AND <8% liquidity
- **Volume Warnings Only**: High volume now logs warnings but allows tokens through (Pump.fun protected)
- **Rationale**: 95.5% volume rejection rate was missing top performers. Pump.fun's bonded curve eliminates traditional rug pull risk from volume spikes.

**November 16, 2025 - Signal Volume Optimization (Architect-Approved)**
- **AI Confidence Thresholds Relaxed**: BUY signals lowered from 75% to 65% confidence (maintaining ≥9 conviction requirement)
- **LEARNING Signals Enabled**: 50-64% confidence signals now sent for data collection and TokenPerformance database population
- **Social Verification Relaxed**: Fresh low-cap tokens (≤$250K, <12h) now require only 2 tweets, 2 users, 80 engagement (down from 3/2/120)
- **Target**: Increase from 1-3 signals/day to ~10 signals/day while maintaining ROI protection
- **Rationale**: Address 0 signals issue by relaxing thresholds while preserving ≥9 conviction quality gate

## System Architecture

### Core Pipeline
The system processes Pump.fun tokens through a multi-stage pipeline involving:
- **Pump.fun Discovery**: Exclusive discovery of Pump.fun tokens.
- **Optimized Filtering**: Filters tokens based on market cap ($100K-$400K), liquidity (≥$5K), age (5min-24h), and volume (≥$3K 5m).
- **Automatic Lock Verification**: All Pump.fun tokens automatically pass liquidity lock checks.
- **Market and Social Verification**: Detection of bot manipulation and analysis of Twitter trends.
- **Technical Chart Analysis (TA)**: Incorporates RSI, momentum, support/resistance, and entry timing.
- **Expanded Conviction Scoring**: A 0-20 point system factoring entry timing and social trending.
- **Probabilistic AI Pattern Similarity**: Primary AI for pattern analysis and win rate prediction.
- **AI Consensus System**: Ensures agreement between Entry AI and Exit AI before signal issuance.
- **AI Rejection Learning System**: Tracks rejected tokens for feedback and continuous improvement.

### Backend and Infrastructure
- **Flask Web Application**: Provides a dashboard and RESTful API.
- **Event-Driven Processing**: Queue-based architecture with backpressure management.
- **Self-Healing System**: Features automatic API failure detection, circuit breaker patterns, and crash-proof auto-restarts.
- **Caching Layer**: Utilizes LRU eviction for memory management.
- **Offline-Resistant Operation**: Employs persistent storage, append-only logging, and background synchronization.
- **Production Logging**: Database-backed for real-time visibility.
- **Critical Database Connection Handling**: Implements retry logic and session refreshing for PostgreSQL.

### Data Storage & Tracking
- **JSON-based Storage**: Token memory system for deduplication.
- **Bulletproof Tracking System**: Five independent, thread-safe tracking methods.
- **PostgreSQL**: Used for durable persistence of hourly statistics, Telegram audit logs, exit signals, and `position_contexts` table.
- **Advanced Duplicate Prevention**: Employs atomic pre-send locking and three-layer deduplication.
- **Smart Exit AI Database Learning**: Continuously learns from every exit to refine timing.

### Security & Risk Management
- **PumpFunSecurityGate (3-Layer Verification)**: A unified security system with a fail-closed architecture:
  - **Layer 1 - GoPlusAdapter**: API-based checks for mint authority, freeze authority, and honeypot detection.
  - **Layer 2 - OnChainAuthorityInspector**: Blockchain verification via Helius RPC for authority confirmation.
  - **Layer 3 - HolderConcentrationAnalyzer**: Distribution analysis ensuring top holder <40% and top 5 combined <65%.
- **Pump.fun Rug Protection**: Addresses all known Pump.fun rug scenarios.
- **Red Flag Filtering**: Rejects known scam patterns.
- **Signal Security Monitor**: Validates signals against quality controls and conviction scoring, enforcing minimum AI confidence (65% for BUY, 50% for LEARNING).
- **Post-Pump Detection**: Blocks tokens showing 4+ overextension signals.
- **LP Lock Verification**: Ensures 100% liquidity lock guarantee via Pump.fun's bonding curve or burned LP after graduation.
- **ATH Tracking & Anti-Dump System**: Tracks all-time high and triggers phased exits, with a hard drawdown guard for forced exits >20% from ATH.
- **Rug Pull Detection**: Real-time liquidity monitoring with a 3-strike confirmation system.

### Signal Generation
- **V2 Conviction Scoring**: Additive system with measurable factors.
- **Dual Signal Types**: SNIPER (≥9 points) and EARLY_ENTRY (≥7 points).
- **Signal Volume Target**: ~10 signals daily (balanced thresholds as of Nov 16, 2025).
- **AI Confidence Tiers**:
  * BUY signals: ≥65% confidence (with ≥9 conviction for quality)
  * LEARNING signals: 50-64% confidence (data collection for AI improvement)
  * Rejected: <50% confidence
- **ML Predictions**: Provides 3.5x - 8.0x multiplier predictions.
- **4-Tier Take-Profit System**: TP_1, TP_2, TP_3, TP_4 with monitoring stopping after 3 TPs or 1 SELL signal.

### Intelligent AI Exit System
- **5-Stage Profit-Taking Pipeline**: Takes profits at market peaks using chart analysis and historical learning.
- **Smart Exit AI with Chart-Aware HOLD Boosts**: Prevents premature exits with chart-aware HOLD boosts, respecting memecoin volatility.
- **Near-Entry Protection System**: Conditionally applies a hold score boost to new positions (<15 min old) with moderate losses.
- **Continuation vs Exhaustion Scoring**: Dynamic scoring based on market conditions.
- **Passive Learning Integration**: Loads post-exit outcomes to refine future decisions.
- **Adaptive Check Intervals**: Fast checks for active tokens, slower for stabilized ones.
- **Momentum Confirmation**: Avoids exiting during strong pumps.
- **Reversal Detection**: Multi-timeframe reversal analysis.
- **Market Correlation Detection**: Detects sector-wide dumps to boost exit urgency.

## External Dependencies

### Primary APIs
- **DexScreener API**: Token discovery, real-time price data, and liquidity lock verification.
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