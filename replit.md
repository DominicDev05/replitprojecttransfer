# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot designed to achieve positive ROI with 100%+ upside potential while minimizing losses over 50%. It employs historical pattern analysis, conviction score optimization, and advanced duplicate prevention to deliver reliable trading signals. The system prioritizes sustainable performance over fixed percentage targets, combining AI learning, enhanced filtering, and data-driven improvements. Its business vision is to provide reliable, high-yield trading opportunities in the volatile memecoin market, leveraging AI to mitigate risks and maximize returns for users.

## User Preferences
Preferred communication style: Simple, everyday language.
Target performance: Positive ROI with 100%+ upside potential, avoid losses over 50%.
Priority: Quality over quantity - sustainable gains over fixed percentage targets.
Focus: Minimize rugs and major losses through data-driven optimization.
- Positions MUST always send TP/SELL signals before stopping monitoring - No silent stops allowed
- Buy Signal System LOCKED - super_ai_engine.py, adaptive_conviction_system.py, buy_signal_ai_learning.py are working and should not be modified without explicit approval
- NO SAFETY FILTERS FOR ACTIVE POSITIONS - Once monitoring starts, decisions are ONLY Hold/Sell/TP based on AI + chart analysis. Safety filters are for pre-entry filtering only.

## System Architecture

### Core Pipeline Architecture
The system utilizes a multi-stage progressive token reprocessing pipeline including:
- **Optimized Discovery Stage**: Filters tokens based on market cap, liquidity, age, and volume.
- **Market Validation**: Detects bot manipulation.
- **Security Verification**: Uses GoPlus API for risk scoring, honeypot detection, and liquidity locks.
- **Social Verification**: Analyzes Twitter trending status, velocity, and influencer engagement.
- **Technical Chart Analysis (TA)**: Incorporates RSI, momentum, support/resistance, and entry timing with 4-signal overextension detection.
- **Expanded Conviction Scoring**: A 0-20 point system factoring entry timing and social trending.
- **Probabilistic AI Pattern Similarity**: Primary AI for pattern analysis, win rate prediction, and ROI focus.

### Backend Architecture
- **Flask Web Application**: Provides dashboard and RESTful API.
- **Event-Driven Processing**: Queue-based architecture with backpressure management.
- **Multi-Source Integration**: Combines DexScreener, BirdEye, Helius, and Jupiter APIs with intelligent fallback chains.
- **Self-Healing System**: Automatic API failure detection and circuit breaker patterns.
- **Caching Layer**: LRU eviction for memory management and API call reduction.
- **Offline-Resistant Operation**: Persistent storage, append-only logging, and background sync.
- **Crash-Proof Auto-Restart**: Automatic bot restarts with exponential backoff and detailed crash logging.
- **Production Logging System**: Database-backed for real-time visibility into complete signal lifecycle (entry + exit).
- **Critical Database Connection Handling**: Implements retry logic and session refreshing to prevent `psycopg2.InterfaceError: "connection already closed"` due to long-running deployments.

### Data Storage & Tracking
- **JSON-based Storage**: Token memory system with 24-hour tracking for deduplication.
- **Bulletproof Tracking System**: Five independent tracking methods with thread-safe operations.
- **PostgreSQL Durable Persistence**: Stores hourly statistics, Telegram audit logs, and exit signals for zero data loss.
- **Advanced Duplicate Prevention**: Atomic pre-send locking and three-layer deduplication with intelligent TTLs.
- **Automatic Schema Bootstrap**: Ensures all database tables are created on startup.

### Security & Risk Management
- **Token Contract Analysis**: GoPlus API assigns security risk scores.
- **Red Flag Filtering**: Rejects known scam patterns.
- **Signal Security Monitor**: Validates signals against quality controls and conviction scoring.
- **Minimum Confidence Enforcement**: Blocks signals with <60% AI confidence.
- **Post-Pump Detection**: Hard blocks tokens showing 4+ overextension signals.
- **LP Lock Verification**: Enforces liquidity lock requirements.
- **ATH Tracking & Anti-Dump System**: Tracks all-time high and triggers phased exits to protect profits.
- **Zombie Signal Prevention**: Ensures signals are only sent if they can be fully tracked in the database.

### Signal Generation
- **V2 Conviction Scoring**: Additive system with measurable factors.
- **Dual Signal Types**: SNIPER mode (≥9 points) and EARLY_ENTRY mode (≥7 points).
- **Quality Over Quantity**: Strict thresholds for 1-3 high-quality signals daily.
- **ML Predictions**: Provides 3.5x - 8.0x multiplier predictions.
- **4-Tier Take-Profit System**: TP_1, TP_2, TP_3, TP_4 with max 3 signals per token. Monitoring stops after 3 TPs OR 1 SELL signal.

### Intelligent AI Exit System
- **Pattern Learning**: Learns from 1,600+ historical exit decisions, comparing current charts to past successful exits.
- **Reversal Detection**: Identifies reversal points based on similar tokens.
- **Chart Analysis Integration**: Uses support/resistance, trend, and momentum.
- **ROI Velocity Tracking**: Monitors profit rate changes across multiple time windows.
- **Risk-Adjusted Position Sizing**: Dynamically adjusts exit percentages (15-85%) based on volatility, liquidity, ROI velocity, momentum, and resistance levels.
- **Multi-Timeframe Reversal Detection**: Analyzes price changes across 5m/15m/1h timeframes.
- **Passive Learning Tracker**: Tracks tokens after exit for up to 7 days for continuous AI improvement.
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
## Recent Critical Fixes

### 🔥 HISTORICAL SIMILARITY BUG FIX (2025-10-29)
- **Root Cause**: Column index mismatch in `historical_memory.py` - code didn't account for `id` column in `token_profiles` table, causing it to try converting timestamp strings to floats.
- **Impact**: ALL similarity calculations failed with errors, preventing historical pattern matching. Fallback heuristics never triggered because errors occurred before fallback logic could run.
- **Evidence**: Logs showed "Error calculating similarity score: could not convert string to float: '2025-10-10T15:56:08.698596'" and "Only found 0 similar tokens (need 5)".
- **Fix Implemented**:
  - Corrected column indices in `_calculate_similarity_score()` to account for auto-increment `id` column
  - Changed `historical_token[4]` → `historical_token[5]` for market_cap
  - Changed `historical_token[5]` → `historical_token[6]` for age_hours
  - Changed `historical_token[6]` → `historical_token[7]` for social_score
  - Changed `historical_token[10]` → `historical_token[11]` for chart_pattern
  - Changed `historical_token[12]` → `historical_token[13]` for trend_direction
  - Added detailed comments documenting column structure
- **Result**: Historical pattern matching now works correctly. When sufficient similar tokens exist, AI uses pattern data. When insufficient data exists, fallback heuristics system activates automatically.
- **Fallback System**: When <5 similar historical tokens found, `_calculate_fallback_score()` provides confidence based on market cap, social score, liquidity, and chart patterns.
- **Files Changed**: `historical_memory.py` (lines 244-262)
- **Status**: ✅ Bot running successfully with fix deployed



### 🚨 SELL SIGNAL TELEGRAM SEND BUG (2025-10-29)
- **Root Cause**: AI exit decision engine correctly decided to send SELL signals, logged outcomes to AI learning database, but never sent Telegram notifications to users due to premature state modification and improper operation ordering.
- **Impact**: Users never received SELL signals despite AI making correct exit decisions. Token down >50% without user notification.
- **Evidence**: Log showed "📊 Sell signal outcome recorded: BDH due to major_drawdown at -23.7% ROI" but no Telegram send.
- **Bugs Identified**:
  1. **Premature State Modification**: `signals_sent.append("SELL")` called BEFORE Telegram send
  2. **Wrong Operation Order**: AI learning executed before Telegram send (critical path blocked by non-critical operations)
  3. **Duplicate Append**: "SELL" appended twice to signals_sent (line 946 and 1505)
  4. **Silent Failures**: Exceptions in AI learning could prevent Telegram send
- **Fix Implemented**:
  - Removed premature `signals_sent.append("SELL")` calls (lines 903, 946)
  - Reordered operations: **Telegram send FIRST** (critical path), AI learning SECOND (non-critical)
  - Added comprehensive trace logging with logger.error for high visibility
  - Made AI learning failures non-blocking with exc_info=True
  - signals_sent only updated AFTER successful Telegram send (inside _send_sell_signal)
- **Result**: SELL signals now send to Telegram immediately when AI decides to exit. AI learning failures no longer block critical user notifications.
- **Files Changed**: `token_monitoring_manager.py` (major_drawdown, bearish_trend triggers)
- **Documentation**: Full investigation report in `SELL_SIGNAL_BUG_INVESTIGATION_REPORT.md`

### 🔥 TOKEN_PERFORMANCE TABLE POPULATION FIX (2025-10-29)
- **Root Cause #1** (Initial): Syntax error in `_update_token_performance` function - broken try/except pairing caused by orphaned except block.
- **Root Cause #2** (Critical): `_update_token_performance()` called from INSIDE exit write transaction with NESTED `app.app_context()`, causing database session conflicts. Function ran but commits failed silently.
- **Impact**: exit_signals table populated correctly (13+ rows) but token_performance stayed at 0 rows, preventing AI from learning complete token lifecycles.
- **Fix Implemented**:
  - Fixed syntax error by removing orphaned except block  
  - **CRITICAL FIX**: Moved `_update_token_performance()` call to OUTSIDE the exit write transaction
  - Prevents nested app.app_context() and database session conflicts
  - Added comprehensive trace logging with logger.error for high visibility
  - Added production_logs success/failure events for monitoring
  - Enhanced error handling with exc_info=True for full stack traces
  - **Indentation Fix**: Corrected try/except block indentation after adding app.app_context() wrapper (all code properly indented inside try block)
- **Result**: token_performance table now populates automatically after each exit signal. Complete lifecycle data (entry + all exits + aggregated metrics) persists for AI learning.
- **Files Changed**: `unified_sender.py` (lines 264-500, 569-625)
- **Documentation**: Full investigation report in `TOKEN_PERFORMANCE_BUG_FIX_REPORT.md`
- **Status**: ✅ Bot running successfully with fix deployed

### 📊 HOURLY REPORT COUNTER ACCURACY FIX (2025-10-30)
- **Root Cause**: buy_signals and learning_signals counters incremented at AI analysis (line 648 start_bot.py), BEFORE duplicate check and confidence check. This counted AI approvals as "signals sent" even when they were correctly blocked.
- **Impact**: Hourly reports showed misleading numbers like "BUY Signals: 12, Signals Sent: 0" - making it appear signals were broken when actually all 12 were correctly blocked as duplicates.
- **Evidence**: Logs between 01:00-02:00 UTC showed 12 tokens blocked as duplicates (Soracle, Orb, CORTEX, clank, PayNet, X4A) but counters already incremented.
- **Fix Implemented**:
  - Modified `log_ai_analyzed()` in `berlin_hourly_scheduler.py` to ONLY track ai_analyzed counter (removed buy_signals/learning_signals increment)
  - Modified `log_signal_sent()` to accept signal_type parameter and increment buy_signals/learning_signals AFTER successful Telegram send
  - Updated `start_bot.py` to call `log_signal_sent(signal_type)` after Telegram success (line 870)
  - Updated `unified_sender.py` to increment buy_signals/learning_signals after successful Telegram send (lines 1078-1081)
- **Result**: Hourly reports now show accurate numbers - counters only increment for signals that actually reach users.
- **Files Changed**: `berlin_hourly_scheduler.py` (lines 344-360), `start_bot.py` (line 870), `unified_sender.py` (lines 1070-1086)
- **Status**: ✅ Fix deployed, awaiting production testing after republish
