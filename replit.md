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

## System Architecture

### Core Pipeline
The system processes Pump.fun tokens exclusively through a multi-stage pipeline:
- **Pump.fun Discovery**: ONLY discovers tokens from pump.fun platform using `dex: "pump"` filter, ensuring 100% guaranteed locked liquidity.
- **Optimized Filtering**: Market cap ($100K-$400K), liquidity (≥$5K), age (5min-24h), and volume (≥$3K 5m) filters.
- **Automatic Lock Verification**: All Pump.fun tokens pass lock checks automatically (bonding curve locks or burned LP after graduation).
- **Market Validation**: Detecting bot manipulation using volume/holder analysis.
- **Social Verification**: Analyzing Twitter trends and influencer engagement.
- **Technical Chart Analysis (TA)**: Incorporating RSI, momentum, support/resistance, and entry timing.
- **Expanded Conviction Scoring**: A 0-20 point system factoring entry timing and social trending.
- **Probabilistic AI Pattern Similarity**: Primary AI for pattern analysis and win rate prediction.
- **AI Consensus System**: Ensures Entry AI and Exit AI agree before a buy signal is issued, preventing premature exits.

### Backend and Infrastructure
- **Flask Web Application**: Provides a dashboard and RESTful API.
- **Event-Driven Processing**: Queue-based architecture with backpressure management.
- **Single-Source Discovery**: ONLY Solana Tracker API with `dex: "pump"` parameter - all fallbacks disabled for maximum security.
- **Self-Healing System**: Automatic API failure detection, circuit breaker patterns, and crash-proof auto-restarts.
- **Caching Layer**: LRU eviction for memory management.
- **Offline-Resistant Operation**: Persistent storage, append-only logging, and background sync.
- **Production Logging**: Database-backed for real-time visibility.
- **Critical Database Connection Handling**: Implements retry logic and session refreshing for PostgreSQL.

### Data Storage & Tracking
- **JSON-based Storage**: Token memory system for deduplication.
- **Bulletproof Tracking System**: Five independent, thread-safe tracking methods.
- **PostgreSQL**: Durable persistence for hourly statistics, Telegram audit logs, exit signals, and `position_contexts` table. Automatic schema bootstrap ensures table creation on startup, including critical `MonitoringSession` table for exit AI.
- **Advanced Duplicate Prevention**: Atomic pre-send locking and three-layer deduplication.
- **Smart Exit AI Database Learning**: Continuously learns from every exit to improve timing, capturing 29 new columns in `exit_chart_patterns` table for detailed analysis and post-exit outcomes.

### Security & Risk Management
- **Token Contract Analysis**: GoPlus API assigns security risk scores, including robust handling for malformed data and ensuring reliable scoring based on LP lock/freeze_authority/honeypot checks.
- **Pump.fun Rug Protection (Nov 14, 2025)**: Enhanced security system that prevents the ONLY 4 remaining rug scenarios for Pump.fun tokens:
  1. **Mint Authority Not Revoked**: Blocks ANY non-null mint authority (dev can't mint infinite tokens)
  2. **Freeze Authority Not Revoked**: Blocks ANY non-null freeze authority (dev can't freeze wallets/honeypot)
  3. **Honeypot Detection**: Blocks tokens flagged as honeypots or cannot-sell tokens
  4. **Large Dev Wallet Allocation**: Blocks if top holder >25% or top 5 holders >60% of total supply
  - **Implementation**: Dual-layer async checks (GoPlus API + Helius RPC) running in parallel (~5-6s)
  - **Fail-Closed Security**: API errors/timeouts = token BLOCKED
  - **Holder Concentration**: Uses ACTUAL total supply from mint account (not just largest accounts)
  - **Automatic Detection**: Identifies Pump.fun tokens via dex_id or address suffix
  - **Production Logging**: All checks logged to production_logger for telemetry
- **Red Flag Filtering**: Rejects known scam patterns.
- **Signal Security Monitor**: Validates signals against quality controls and conviction scoring, enforcing minimum AI confidence (60%).
- **Post-Pump Detection**: Blocks tokens showing 4+ overextension signals.
- **LP Lock Verification - PUMP.FUN ONLY STRATEGY**: Maximum security implementation:
  - **100% Lock Guarantee**: Only Pump.fun tokens are discovered, ensuring automatic liquidity locks
  - **Stage 1 (< $69k MC)**: Bonding curve locks (mandatory Pump.fun mechanism)
  - **Stage 2 (≥ $69k MC)**: LP tokens burned after Raydium graduation (permanent lock)
  - **Discovery Method**: ONLY Solana Tracker API with `dex: "pump"` parameter
  - **ALL FALLBACKS DISABLED**: DexScreener, Helius, BirdEye fallbacks disabled to eliminate theoretical attack vectors
  - **Security Trade-off**: If Solana Tracker is down, bot waits instead of using fallbacks (security > uptime)
  - **Lock Detection**:
    - Active Pump.fun: `dex_id` = "pump"/"pumpswap" → Auto-approved
    - Graduated Pump.fun: Address ends with "pump" + `dex_id` = "raydium" → Auto-approved (LP burned)
  - **Zero Rug Risk**: Pump.fun's bonding curve design eliminates liquidity rug pulls
  - **Zero Attack Vectors**: No fallbacks = no vanity address spoofing or metadata-based vulnerabilities
- **ATH Tracking & Anti-Dump System**: Tracks all-time high and triggers phased exits, with a hard drawdown guard for forced exits >20% from ATH.
- **Rug Pull Detection**: Real-time liquidity monitoring with 3-strike confirmation system.
- **Duplicate Detection**: Address-only duplicate detection to prevent blocking tokens with same name but different addresses.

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

## Production Verification Guide

### How to Verify Pump.fun-Only Discovery in Production

Since the bot runs on a separate VM, you can verify the pump.fun-only configuration through deployment logs and database queries:

**1. Log Keywords to Check:**
- Search deployment logs for `"dex":"pump"` - should appear in Solana Tracker API requests
- Search for `✅ Pump.fun token detected` - indicates proper detection
- Search for `⚠️ NON-PUMP.FUN TOKEN detected` - should NEVER appear if filters work correctly
- Search for token addresses - verify they don't show "meteora", "raydium" (unless graduated from pump.fun)

**2. Database Queries to Run:**
```sql
-- Check discovered tokens table for non-pump.fun tokens
SELECT token_address, token_name, discovery_count 
FROM discovered_tokens 
ORDER BY first_discovered_at DESC 
LIMIT 20;

-- Check production logs for security rejections
SELECT operation, details 
FROM production_logs 
WHERE operation LIKE '%security%' 
ORDER BY timestamp DESC 
LIMIT 50;
```

**3. What Fixed in This Session:**
- ✅ All LSP errors in start_bot.py fixed (logger initialization, pool.size handling)
- ✅ Multi-layer pump.fun verification with cross-validation:
  - Metadata flag (_is_pumpfun_token) from discovery
  - DexScreener dex_id verification (pump, pumpswap, pump.fun)
  - Address pattern check for graduated tokens (Raydium)
- ✅ Security: Metadata not trusted blindly - requires dex_id confirmation
- ✅ Metadata mismatch detection: logs WARNING if flag doesn't match DexScreener data
- ✅ Discovery filter bypass detection: all non-pump.fun tokens log WARNING
- ✅ Confirmed pump.fun tokens log at DEBUG (reduce spam for normal operations)

**4. Expected Behavior:**
- ALL discovered tokens should have `_is_pumpfun_token=True` metadata flag
- Security should SKIP liquidity lock checks for pump.fun tokens (auto-pass)
- Any token showing "meteora" or non-pump DEX indicates a CRITICAL discovery filter bypass

## Recent Changes

**November 14, 2025**:
- Fixed critical LSP errors in start_bot.py (null checks, type hints, import scoping)
- Enhanced pump.fun verification with multi-layer cross-validation (metadata + dex_id)
- Added metadata mismatch detection to prevent discovery filter bypasses
- Restored WARNING severity for all non-pump.fun tokens (security hardening)
- Confirmed pump.fun tokens log at DEBUG to reduce spam