# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot focused exclusively on Pump.fun tokens. Its primary goal is to achieve positive ROI with high upside potential while minimizing significant losses. The system uses AI learning, historical pattern analysis, and advanced filtering to provide reliable trading signals from Pump.fun tokens only, ensuring guaranteed liquidity locks and eliminating rug pull risks. By focusing exclusively on Pump.fun's fair-launch, community-driven platform, the bot targets tokens with verified locked liquidity at all stages (bonding curve or graduated to Raydium with burned LP tokens).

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
- SECURITY SYSTEM REPLACEMENT (Nov 14, 2025): Replaced entire security verification system from fixed_security_verification.py to PumpFunSecurityGate with 3-layer checks: (1) GoPlusAdapter for API verification, (2) OnChainAuthorityInspector for blockchain confirmation, (3) HolderConcentrationAnalyzer for distribution analysis. Production logging added with event types 'pumpfun_security_gate_pass' and 'pumpfun_security_gate_block' for deployment verification.
- PUMP.FUN-ONLY DISCOVERY FIX (Nov 14, 2025): Fixed critical bug where Solana Tracker API was returning ALL tokens instead of pump.fun only. Changed API parameter from 'dex=pump' (ignored) to 'dexId=pumpfun' (correct). Added post-fetch validation using the 'market' field to identify pump.fun tokens across all graduation paths: "pumpfun-amm" for bonding curve tokens (<$69K MC), "pumpswap" for Raydium graduation, and "meteora-curve" for Meteora graduation (verified via launchpad data). This ensures 100% pump.fun-only discovery with guaranteed locked liquidity at all stages.
- SECURITY THRESHOLD OPTIMIZATION (Nov 14, 2025): 
  - Initial: 20% → 30% based on bonding curve token observations
  - Nov 14 Update: 30% → 40% (investigating if bonding curve contract counted as holder)
  - Top 5 combined: 55% → 65%
  - GoPlus UNKNOWN handling: Now uses graceful degradation - allows tokens if on-chain verification passes even when GoPlus returns UNKNOWN (common for new tokens)
- CRITICAL FLOW BUG FIX (Nov 14, 2025): Fixed signal deduplication running BEFORE security checks, causing tokens to be blocked before reaching security gate. Changes:
  - Moved signal_deduplicator check from line 336 (before security) to line 875 (after ALL validation: security/social/conviction)
  - Made is_duplicate() read-only (removed auto-recording) - only mark_signal_sent() records after successful sends
  - Implemented selective processed_tokens marking: success (line 906), conviction/social rejections (1146/1150), NO marking for Telegram failures (allows retries)
  - Result: All tokens now reach security verification, failed Telegram sends can retry, production logs will show pumpfun_security_gate_pass/block events
- CRITICAL GRACEFUL DEGRADATION BUG FIX (Nov 14, 2025): Fixed PumpFunSecurityGate skipping on-chain verification when GoPlus returns UNKNOWN. Issue: Line 691 only ran on-chain checks if GoPlus PASSED or fail_closed=False, causing all UNKNOWN GoPlus results to fail immediately without fallback verification. Fix: Changed condition from `if goplus_result.result == CheckResult.PASS or not self.fail_closed:` to `if goplus_result.result != CheckResult.BLOCK:` to always run on-chain + holder checks unless GoPlus explicitly blocked. Result: Graceful degradation now functional - tokens with UNKNOWN GoPlus but PASSED on-chain verification are approved.
- CRITICAL PIPELINE FLOW BUG FIX (Nov 14, 2025): Fixed discovery_deduplicator running AFTER AI analysis, causing duplicate tokens to skip security re-verification. Issue: discovery_deduplicator ran at line 717 (after social/AI), blocking duplicate tokens before they could be re-verified by security gate. Fix: Moved discovery_deduplicator from line 717 to line 567 (immediately after security verification). Result: ALL tokens now go through security verification (fresh or duplicate), duplicates are blocked AFTER security but BEFORE expensive social/AI processing, security logs now always appear before duplicate detection logs.

## System Architecture

### Core Pipeline
The system processes Pump.fun tokens exclusively through a multi-stage pipeline:
- **Pump.fun Discovery**: ONLY discovers tokens from pump.fun platform.
- **Optimized Filtering**: Market cap ($100K-$400K), liquidity (≥$5K), age (5min-24h), and volume (≥$3K 5m) filters.
- **Automatic Lock Verification**: All Pump.fun tokens pass lock checks automatically.
- **Market Validation**: Detecting bot manipulation.
- **Social Verification**: Analyzing Twitter trends.
- **Technical Chart Analysis (TA)**: Incorporating RSI, momentum, support/resistance, and entry timing.
- **Expanded Conviction Scoring**: A 0-20 point system factoring entry timing and social trending.
- **Probabilistic AI Pattern Similarity**: Primary AI for pattern analysis and win rate prediction.
- **AI Consensus System**: Ensures Entry AI and Exit AI agree before a buy signal is issued.

### Backend and Infrastructure
- **Flask Web Application**: Provides a dashboard and RESTful API.
- **Event-Driven Processing**: Queue-based architecture with backpressure management.
- **Single-Source Discovery**: ONLY Solana Tracker API with `dex: "pump"` parameter.
- **Self-Healing System**: Automatic API failure detection, circuit breaker patterns, and crash-proof auto-restarts.
- **Caching Layer**: LRU eviction for memory management.
- **Offline-Resistant Operation**: Persistent storage, append-only logging, and background sync.
- **Production Logging**: Database-backed for real-time visibility.
- **Critical Database Connection Handling**: Implements retry logic and session refreshing for PostgreSQL.

### Data Storage & Tracking
- **JSON-based Storage**: Token memory system for deduplication.
- **Bulletproof Tracking System**: Five independent, thread-safe tracking methods.
- **PostgreSQL**: Durable persistence for hourly statistics, Telegram audit logs, exit signals, and `position_contexts` table. Automatic schema bootstrap, including `MonitoringSession` table.
- **Advanced Duplicate Prevention**: Atomic pre-send locking and three-layer deduplication.
- **Smart Exit AI Database Learning**: Continuously learns from every exit to improve timing, capturing 29 new columns in `exit_chart_patterns` table for detailed analysis.

### Security & Risk Management
- **PumpFunSecurityGate (3-Layer Verification)**: New unified security system replacing old fixed_security_verification module. Implements fail-closed architecture with three independent layers:
  - **Layer 1 - GoPlusAdapter**: API-based checks for mint authority, freeze authority, and honeypot detection
  - **Layer 2 - OnChainAuthorityInspector**: Blockchain verification via Helius RPC for authority confirmation
  - **Layer 3 - HolderConcentrationAnalyzer**: Distribution analysis ensuring top holder <30% and top 5 combined <55% (threshold optimized for pump.fun bonding curve tokens)
- **Pump.fun Rug Protection**: Prevents the ONLY 4 remaining rug scenarios for Pump.fun tokens (Mint Authority Not Revoked, Freeze Authority Not Revoked, Honeypot Detection, Large Dev Wallet Allocation). All checks must pass for signal generation.
- **Red Flag Filtering**: Rejects known scam patterns.
- **Signal Security Monitor**: Validates signals against quality controls and conviction scoring, enforcing minimum AI confidence (60%).
- **Post-Pump Detection**: Blocks tokens showing 4+ overextension signals.
- **LP Lock Verification - PUMP.FUN ONLY STRATEGY**: Maximum security implementation ensuring 100% liquidity lock guarantee via Pump.fun's bonding curve or burned LP after graduation. All fallbacks are disabled.
- **ATH Tracking & Anti-Dump System**: Tracks all-time high and triggers phased exits, with a hard drawdown guard for forced exits >20% from ATH.
- **Rug Pull Detection**: Real-time liquidity monitoring with 3-strike confirmation system.
- **Duplicate Detection**: Address-only duplicate detection.

### Signal Generation
- **V2 Conviction Scoring**: Additive system with measurable factors.
- **Dual Signal Types**: SNIPER (≥9 points) and EARLY_ENTRY (≥7 points).
- **Quality Over Quantity**: Strict thresholds for 1-3 high-quality signals daily.
- **ML Predictions**: Provides 3.5x - 8.0x multiplier predictions.
- **4-Tier Take-Profit System**: TP_1, TP_2, TP_3, TP_4 with monitoring stopping after 3 TPs or 1 SELL signal.

### Intelligent AI Exit System
- **5-Stage Profit-Taking Pipeline**: Takes profits at market peaks using chart analysis and historical learning, incorporating: Historical Learning, Dump Depth Prediction, Recovery Potential Scoring, Tiered Exit Allocation Curve, and Decision Evidence Logging.
- **Smart Exit AI with Chart-Aware HOLD Boosts**: Incorporates a **TechnicalContextService**, **ExitScoreComposer**, and an **AI Exit Decision Engine** to prevent premature exits based on technical analysis with a chart-aware HOLD boost.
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