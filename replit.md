# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot designed for Pump.fun tokens. Its core purpose is to generate positive ROI with high upside potential while rigorously minimizing losses. The system leverages AI learning, historical pattern analysis, and advanced filtering to provide reliable trading signals exclusively from Pump.fun, ensuring guaranteed liquidity locks and mitigating rug pull risks. By focusing on Pump.fun's fair-launch platform, the bot targets tokens with verified locked liquidity across all stages, from bonding curve to Raydium or Meteora graduation with burned LP tokens.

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
- CRITICAL CONFIDENCE CALCULATION BUG FIX (Nov 15, 2025): Fixed conviction-to-confidence formula inflating all scores by 25%. Issue: Formula divided conviction by 16.0 instead of 20.0, causing conviction 4 to map to 25% instead of 20%. Found in start_bot.py line 829 and reinforcement_learning_agent.py line 147. Fix: Changed both instances from /16.0 to /20.0 to match the 0-20 conviction scoring system. Result: Confidence scores now accurately reflect conviction levels (conviction 4 = 20%, conviction 10 = 50%, conviction 20 = 100%). Warning: Tokens now need conviction ≥12 to pass the 60% minimum threshold (previously ≥10), resulting in higher quality but potentially fewer signals.
- **SECURITY GATE REBALANCING (Nov 15, 2025):** After analyzing production data showing 96-100% security rejection rate (only 0-4 tokens/hour passing), rebalanced holder concentration thresholds based on Architect research showing 45-60% top holder is NORMAL for 2-6h old pump.fun tokens during bonding curve phase:
  - **Holder Concentration:** Top holder 40%→60%, Top 5 combined 65%→85% (only blocks EXTREME concentration indicative of dev dumps)
  - **Rationale:** Old thresholds designed for established tokens, not pump.fun bonding curve distribution. New thresholds allow viable early-stage tokens while still blocking obvious rug setups (>60% single wallet or >85% insider cartel). Expected security pass rate: 0-4/hour → 8-15/hour (30-50% of volume-cleared tokens).
- THRESHOLD ADJUSTMENTS (Nov 15, 2025): After analyzing 8-hour pipeline data showing 90% social rejection rate, adjusted thresholds:
  - **Social Verification (2-out-of-3 system):** Tweets 10→3, Users 5→2, Engagement 300→150, Fallback score 50→20 (balanced for pump.fun tokens while maintaining quality)
  - **AI Confidence Gate:** MIN_CONFIDENCE 60%→50% (allows conviction 10-11 tokens to pass, previously required ≥12)
  - **Rationale:** Architect analysis revealed social verification was blocking 90% of security-cleared tokens (old thresholds designed for established tokens, not 24h-old pump.fun launches), and AI conviction scores (8-11) were all below the 60% threshold post-confidence fix. New thresholds require 2 out of 3 metrics (tweets ≥3, users ≥2, engagement ≥150) OR social_score ≥60 OR fallback (score ≥20 OR 3 mentions + 2 users). These adjustments balance quality filtering with signal generation, targeting 2-5 high-quality signals per day.

## Database Query Reference

### Verifying Exit Signals
```sql
-- Check if SELL signal was saved to database
SELECT 
    token_name,
    token_symbol,
    exit_type,
    exit_roi_pct,
    ai_exit_reasoning,
    exit_timestamp,
    hours_held
FROM exit_signals 
WHERE token_address LIKE '<first 8 chars>%'
ORDER BY exit_timestamp DESC 
LIMIT 5;
```

### Verifying Token Performance
```sql
-- Check token performance data with all exits
SELECT 
    token_name,
    token_symbol,
    total_roi_pct,
    max_roi_pct,
    exit1_type,
    exit1_roi_pct,
    exit1_reason,
    total_time_held_hours
FROM token_performance 
WHERE token_address LIKE '<first 8 chars>%'
ORDER BY entry_timestamp DESC 
LIMIT 5;
```

### Buy Signal Learning
**Note:** Buy signal learning data is stored in JSON file `ai_learning/buy_outcomes.json`, not in the database. To verify learning:
- Check file contents directly
- Or use the AI learning CLI if available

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

### Backend and Infrastructure
- **Flask Web Application**: Provides a dashboard and RESTful API.
- **Event-Driven Processing**: Queue-based architecture with backpressure management.
- **Single-Source Discovery**: Primarily uses Solana Tracker API.
- **Self-Healing System**: Features automatic API failure detection, circuit breaker patterns, and crash-proof auto-restarts.
- **Caching Layer**: Utilizes LRU eviction for memory management.
- **Offline-Resistant Operation**: Employs persistent storage, append-only logging, and background synchronization.
- **Production Logging**: Database-backed for real-time visibility.
- **Critical Database Connection Handling**: Implements retry logic and session refreshing for PostgreSQL.

### Data Storage & Tracking
- **JSON-based Storage**: Token memory system for deduplication.
- **Bulletproof Tracking System**: Five independent, thread-safe tracking methods.
- **PostgreSQL**: Used for durable persistence of hourly statistics, Telegram audit logs, exit signals, and `position_contexts` table, with automatic schema bootstrapping.
- **Advanced Duplicate Prevention**: Employs atomic pre-send locking and three-layer deduplication.
- **Smart Exit AI Database Learning**: Continuously learns from every exit to refine timing, capturing 29 new columns in `exit_chart_patterns`.

### Security & Risk Management
- **PumpFunSecurityGate (3-Layer Verification)**: A unified security system with a fail-closed architecture:
  - **Layer 1 - GoPlusAdapter**: API-based checks for mint authority, freeze authority, and honeypot detection.
  - **Layer 2 - OnChainAuthorityInspector**: Blockchain verification via Helius RPC for authority confirmation.
  - **Layer 3 - HolderConcentrationAnalyzer**: Distribution analysis ensuring top holder <60% and top 5 combined <85% (BALANCED for pump.fun bonding curve tokens where 45-60% early concentration is normal).
- **Pump.fun Rug Protection**: Addresses all known Pump.fun rug scenarios, requiring all checks to pass for signal generation.
- **Red Flag Filtering**: Rejects known scam patterns.
- **Signal Security Monitor**: Validates signals against quality controls and conviction scoring, enforcing minimum AI confidence (60%).
- **Post-Pump Detection**: Blocks tokens showing 4+ overextension signals.
- **LP Lock Verification - PUMP.FUN ONLY STRATEGY**: Ensures 100% liquidity lock guarantee via Pump.fun's bonding curve or burned LP after graduation.
- **ATH Tracking & Anti-Dump System**: Tracks all-time high and triggers phased exits, with a hard drawdown guard for forced exits >20% from ATH.
- **Rug Pull Detection**: Real-time liquidity monitoring with a 3-strike confirmation system.

### Signal Generation
- **V2 Conviction Scoring**: Additive system with measurable factors.
- **Dual Signal Types**: SNIPER (≥9 points) and EARLY_ENTRY (≥7 points).
- **Quality Over Quantity**: Strict thresholds aim for 1-3 high-quality signals daily.
- **ML Predictions**: Provides 3.5x - 8.0x multiplier predictions.
- **4-Tier Take-Profit System**: TP_1, TP_2, TP_3, TP_4 with monitoring stopping after 3 TPs or 1 SELL signal.

### Intelligent AI Exit System
- **5-Stage Profit-Taking Pipeline**: Takes profits at market peaks using chart analysis and historical learning, incorporating: Historical Learning, Dump Depth Prediction, Recovery Potential Scoring, Tiered Exit Allocation Curve, and Decision Evidence Logging.
- **Smart Exit AI with Chart-Aware HOLD Boosts**: Uses a **TechnicalContextService**, **ExitScoreComposer**, and an **AI Exit Decision Engine** to prevent premature exits with chart-aware HOLD boosts.
- **Near-Entry Protection System**: Conditionally applies a hold score boost to new positions (<15 min old) with moderate losses.
- **Intelligent Profit-Taking Bug Fix**: Correctly classifies negative ROI exits as "SELL" signals.
- **EXIT_SCORE_MARGIN = 0.40**: Exit action must score significantly higher than hold.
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