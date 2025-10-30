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
- **Continuation vs Exhaustion Scoring**: NO hardcoded ROI thresholds - dynamic scoring based on market conditions (can hold through 120%+ if bullish OR exit at 15% if reversal detected).
- **Passive Learning Integration**: Loads post-exit outcomes to determine if past exits were too early/late, feeds into future decisions.
- **Adaptive Check Intervals**: Fast 15min checks for first 6 hours or active tokens, slower 30-60min for stabilized tokens.
- **Momentum Confirmation**: Won't exit during strong pumps (momentum >0.8, trend >0.7) - lets winners run.
- **Reversal Detection**: Multi-timeframe reversal analysis across 5m/15m/1h windows.
- **Chart Analysis Integration**: Uses support/resistance, trend, and momentum.
- **ROI Velocity Tracking**: Monitors profit rate changes across multiple time windows for acceleration/deceleration detection.
- **Risk-Adjusted Position Sizing**: Dynamically adjusts exit percentages (15-85%) based on volatility, liquidity, ROI velocity, momentum, and resistance levels.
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

### October 31, 2025 - Dynamic Exit System & AI Learning Integration (V2)

**1. Continuation vs Exhaustion Scoring Framework (Completed)**
- **Issue**: Hardcoded ROI thresholds (30%, 60%, 100%) prevented catching 40x moves - would sell at 120% when token goes to 4000%!
- **Solution**: Replaced ALL hardcoded thresholds with dynamic condition-based scoring
- **Implementation**: 
  - **Continuation Score** (0-1): Momentum strength, trend velocity, ROI acceleration, volume increase, liquidity health
  - **Exhaustion Score** (0-1): Reversal signals, multi-timeframe reversal, drawdown from peak, resistance proximity
  - **Decision Logic**: HOLD when continuation dominates, PARTIAL when scores converge, FULL EXIT when exhaustion dominates
- **Result**: AI can now hold through +120% ROI if momentum is strong, OR exit at +15% ROI if strong reversal signals detected
- **Logging**: Every decision logs "📊 AI Scores - Continuation: X.XX, Exhaustion: Y.YY" for full transparency
- **Files**: ai_exit_decision_engine.py (_calculate_continuation_exhaustion_scores, _score_hold_action, _score_partial_exit, _score_full_exit)

**2. Adaptive Passive Learning Intervals (Completed)**
- **Issue**: Fixed hourly checks might miss early pumps/dumps after exit
- **Solution**: Dynamic check intervals based on time since exit and recent activity
- **Intervals**:
  - **Fast (15 min)**: First 6 hours after exit OR recent significant movement (catch early action)
  - **Medium (30 min)**: Moderate activity (balance between catching moves and API costs)
  - **Slow (60 min)**: Stabilized tokens (reduce API load)
- **Logging**: "📊 Checking X (interval: 15min)" shows active interval per token
- **Files**: passive_learning_tracker.py (_get_adaptive_check_interval, check_learning_tokens)

**3. Resilient Delisting Detection (Completed)**
- **Issue**: Tokens marked delisted after 1 failed API check → no learning data collected
- **Solution**: Requires 5 consecutive API failures before marking delisted
- **Final State Preservation**: Last known market cap, price, and peak values saved before delisting
- **Logging**: "⚠️ No data for X (failure 1/5)" shows progress toward delisting threshold
- **Files**: passive_learning_tracker.py (PassiveLearningState class, _check_token method)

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

### October 31, 2025 - Critical Telegram Send Bug Fix

**1. Python Scoping Bug Blocking All Sell Signals (CRITICAL - Fixed)**
- **Issue**: Duplicate `from datetime import datetime` import at line 1763 shadowed the global datetime import
- **Impact**: ALL sell signals failed to send to Telegram (1CLICK, QCAT, nut, LYNX, etc.)
- **Error**: `cannot access local variable 'datetime' where it is not associated with a value`
- **Root Cause**: Line 1631 uses `datetime.fromtimestamp()` but line 1763 imports `datetime` locally, creating Python scoping error
- **Result**: Function crashed before Telegram send, AI learning succeeded but users never notified
- **Fix**: Removed duplicate local `from datetime import datetime` statements (lines 1527, 1763)
- **Status**: ✅ DEPLOYED - Sell signals will now properly reach Telegram
- **Files**: token_monitoring_manager.py (_send_sell_signal, _send_take_profit_signal)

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