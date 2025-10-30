# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot designed for the volatile memecoin market. Its primary purpose is to achieve positive ROI with high upside potential while minimizing significant losses. The system leverages AI learning, historical pattern analysis, and advanced filtering to deliver reliable trading signals. It focuses on sustainable performance and aims to provide high-yield trading opportunities by mitigating risks through data-driven optimization.

## User Preferences
Preferred communication style: Simple, everyday language.
Target performance: Positive ROI with 100%+ upside potential, avoid losses over 50%.
Priority: Quality over quantity - sustainable gains over fixed percentage targets.
Focus: Minimize rugs and major losses through data-driven optimization.
- Positions MUST always send TP/SELL signals before stopping monitoring - No silent stops allowed
- Buy Signal System LOCKED - super_ai_engine.py, adaptive_conviction_system.py, buy_signal_ai_learning.py are working and should not be modified without explicit approval
- NO SAFETY FILTERS FOR ACTIVE POSITIONS - Once monitoring starts, decisions are ONLY Hold/Sell/TP based on AI + chart analysis. Safety filters are for pre-entry filtering only.

## System Architecture

### Core Pipeline
The system processes tokens through a multi-stage pipeline:
- **Optimized Discovery**: Filters based on market cap, liquidity, age, and volume.
- **Market Validation**: Detects bot manipulation.
- **Security Verification**: Uses GoPlus API for risk scoring and honeypot detection.
- **Social Verification**: Analyzes Twitter trends and influencer engagement.
- **Technical Chart Analysis (TA)**: Incorporates RSI, momentum, support/resistance, and entry timing.
- **Expanded Conviction Scoring**: A 0-20 point system factoring entry timing and social trending.
- **Probabilistic AI Pattern Similarity**: Primary AI for pattern analysis and win rate prediction.

### Backend and Infrastructure
- **Flask Web Application**: Provides dashboard and RESTful API.
- **Event-Driven Processing**: Queue-based architecture with backpressure management.
- **Multi-Source Integration**: Combines various APIs (DexScreener, BirdEye, Helius, Jupiter) with intelligent fallback mechanisms.
- **Self-Healing System**: Automatic API failure detection, circuit breaker patterns, and crash-proof auto-restarts.
- **Caching Layer**: LRU eviction for memory management.
- **Offline-Resistant Operation**: Persistent storage, append-only logging, and background sync.
- **Production Logging**: Database-backed for real-time visibility.
- **Critical Database Connection Handling**: Implements retry logic and session refreshing for PostgreSQL.

### Data Storage & Tracking
- **JSON-based Storage**: Token memory system for deduplication.
- **Bulletproof Tracking System**: Five independent, thread-safe tracking methods.
- **PostgreSQL**: Durable persistence for hourly statistics, Telegram audit logs, and exit signals.
- **Advanced Duplicate Prevention**: Atomic pre-send locking and three-layer deduplication.
- **Automatic Schema Bootstrap**: Ensures database tables are created on startup.

### Security & Risk Management
- **Token Contract Analysis**: GoPlus API assigns security risk scores.
- **Red Flag Filtering**: Rejects known scam patterns.
- **Signal Security Monitor**: Validates signals against quality controls and conviction scoring.
- **Minimum Confidence Enforcement**: Blocks signals with less than 60% AI confidence.
- **Post-Pump Detection**: Blocks tokens showing 4+ overextension signals.
- **LP Lock Verification**: Enforces liquidity lock requirements.
- **ATH Tracking & Anti-Dump System**: Tracks all-time high and triggers phased exits.
- **Zombie Signal Prevention**: Ensures signals are only sent if fully trackable.

### Signal Generation
- **V2 Conviction Scoring**: Additive system with measurable factors.
- **Dual Signal Types**: SNIPER (≥9 points) and EARLY_ENTRY (≥7 points).
- **Quality Over Quantity**: Strict thresholds for 1-3 high-quality signals daily.
- **ML Predictions**: Provides 3.5x - 8.0x multiplier predictions.
- **4-Tier Take-Profit System**: TP_1, TP_2, TP_3, TP_4 with monitoring stopping after 3 TPs or 1 SELL signal.

### Intelligent AI Exit System
- **Pattern Learning**: Learns from 1,600+ historical exit decisions.
- **Passive Learning Integration**: Loads post-exit outcomes to determine if past exits were too early/late, adjusts future thresholds accordingly.
- **Strategic Exit Timing**: Base thresholds TP1=+30%, TP2=+60%, TP3=+100%, dynamically adjusted based on historical learning data and current momentum.
- **Momentum Confirmation**: Raises exit thresholds when strong momentum detected (score >0.7, trend strength >0.6) to avoid exiting into pumps.
- **Reversal Detection**: Identifies reversal points based on similar tokens.
- **Chart Analysis Integration**: Uses support/resistance, trend, and momentum.
- **ROI Velocity Tracking**: Monitors profit rate changes across multiple time windows.
- **Risk-Adjusted Position Sizing**: Dynamically adjusts exit percentages (15-85%) based on volatility, liquidity, ROI velocity, momentum, and resistance levels.
- **Multi-Timeframe Reversal Detection**: Analyzes price changes across 5m/15m/1h.
- **Passive Learning Tracker**: Tracks tokens after exit for up to 7 days with resilient delisting detection (5 consecutive API failures before giving up).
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

## Recent Changes

### October 31, 2025 - Strategic Exit Timing & AI Learning Integration

**1. Passive Learning Delisting Detection Fix (Completed)**
- **Issue**: Tokens were being marked as delisted after just 1 failed API check, preventing 7-day post-exit tracking
- **Impact**: `data/passive_learning/` directory was always empty - no learning data was being collected
- **Fix**: Now allows 5 consecutive API failures before marking token as delisted
- **Benefit**: Resilient tracking of low-volume tokens that occasionally have missing data
- **Files**: passive_learning_tracker.py (PassiveLearningState class, _check_token method)

**2. AI Exit Decision Learning Integration (Completed)**
- **Issue**: AI collected passive learning data but never used it for exit decisions
- **Impact**: Bot exited at hardcoded 15% ROI, missing 100%+ pumps (KOMI example)
- **Fix**: AI now loads post-exit learning outcomes and uses them to adjust exit thresholds
- **Implementation**: 
  - New `_load_passive_learning_data()` method reads all `data/passive_learning/*.json` files
  - New `_get_strategic_exit_threshold()` method analyzes past early exits
  - If pattern of early exits detected, raises threshold by 1.5x
  - If strong momentum detected, raises threshold by 1.2x
- **Files**: ai_exit_decision_engine.py

**3. Strategic Exit Thresholds (Completed)**
- **Old Behavior**: Considered exits at just +15% ROI (too early!)
- **New Behavior**: Strategic thresholds based on TP position and learning:
  - **TP1**: Base +30% (raised from 15%), adjusted up to +45% if strong momentum
  - **TP2**: Base +60%, adjusted up to +72% if strong momentum
  - **TP3**: Base +100%, adjusted up to +120% if strong momentum
- **Momentum Confirmation**: Won't exit into pumps (momentum >0.7 + trend >0.6)
- **Learning Adjustments**: If 2+ early exits detected with 50%+ missed upside, raises threshold above historical early exit level
- **Result**: Bot will now wait for actual peaks instead of exiting at first profit

### October 30, 2025 - Database Optimization & Validation Layer

**3. Comprehensive Database Validation Layer (Deployed)**
- **Purpose**: Prevent database corruption from impossible values (market cap inflation, extreme ROI spikes, invalid MC/liquidity ratios)
- **Implementation**: Multi-tier validation system at all database write points
  - Hard fails: >500% price spikes, impossible MC/liquidity ratios (>100x for mature tokens)
  - Soft warnings: Anomalies that may indicate issues but aren't corruption
  - Placeholder support: Allows UPSERT paths for manual/learning tokens
- **Coverage**: Exit signals, token performance updates, discovery pipeline
- **Thresholds**: Progressive MC/liquidity ratios (30x/<48h, 50x/<7d, 100x/>7d), price sanity checks, ROI bounds
- **Files**: validators/metrics.py, unified_sender.py, utils/discovery_deduplicator.py
- **Status**: ✅ Architect-approved, deployed to development, ready for production

**4. Production Database Cleanup (Completed)**
- **QCAT Rug Pull**: Fixed ROI from +15.5% to -100%, outcome LOSS (correctly reflects rug pull)
- **LYNX Market Cap**: Verified within acceptable range (~$143K)
- **Method**: Direct SQL updates via production database pane
- **Status**: ✅ Corrupted data cleaned, validation layer prevents future corruption

**5. Token Performance View Migration (Pending User Execution)**
- **Purpose**: Replace denormalized `token_performance` table with materialized view
- **Benefits**: Single source of truth (exit_signals), eliminates corruption risk, handles unlimited exits
- **Features**: Weighted ROI calculation, JSON array of all exits, backward compatibility
- **File**: migrations/create_token_performance_view.sql
- **Status**: ⏳ SQL migration created, awaiting user execution on production database

### October 30, 2025 - Critical Bug Fixes

**1. Market Cap Reading Error (Fixed)**
- **Issue**: Bot was reading DexScreener's `fdv` (Fully Diluted Valuation) instead of `marketCap`, causing 100-1600x inflated values
- **Example**: LYNX showed $375M when actual market cap was $235K
- **Impact**: Completely broke ROI calculations and AI exit decisions
- **Fix**: Updated 3 locations to prioritize `marketCap` over `fdv` with proper fallback handling
- **Files**: dexscreener_data_verifier.py (2 functions), enhanced_token_formatter.py

**2. Rug Detection Failure (Fixed)**
- **Issue**: Bot detected `Liquidity=$0` but failed to send exit signals due to conditional state update
- **Example**: QCAT rugpull with liquidity removal went undetected
- **Root Cause**: Code only updated `current_liquidity` when `liquidity > 0`, so rug detection always read stale (positive) values
- **Impact**: No SELL signals sent during actual rug pulls, complete failure of rug protection
- **Fix**: Implemented smart liquidity validation that differentiates valid zeros (real rugs) from invalid/missing API data
- **Protection**: Only counts confirmed zeros from valid API responses toward rug confirmation (3 consecutive), prevents false positives from API failures
- **Files**: token_monitoring_manager.py (_update_token_data function)