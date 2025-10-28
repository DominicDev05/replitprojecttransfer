# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot designed to achieve positive ROI with 100%+ upside potential while minimizing losses over 50%. It employs historical pattern analysis, conviction score optimization, and advanced duplicate prevention to deliver reliable trading signals. The system prioritizes sustainable performance over fixed percentage targets, combining AI learning, enhanced filtering, and data-driven improvements. Its business vision is to provide reliable, high-yield trading opportunities in the volatile memecoin market, leveraging AI to mitigate risks and maximize returns for users.

## Recent Deployment Fixes & Enhancements (2025-10-28)

### Critical Bug Fix: Missing Database Persistence (2025-10-28)
- **🔥 CRITICAL BUG FIXED - No Signals Saved to Database**: Fixed `update_token_signal_sent()` failing for manually queued/LEARNING tokens not in `discovered_tokens` table, causing ALL entry signals (BUY/SNIPER/LEARNING) to be sent to Telegram but NEVER saved to PostgreSQL
- **Root Cause**: When tokens didn't go through normal discovery flow (manually queued, retry system, LEARNING signals), `update_token_signal_sent()` returned False → start_bot.py threw RuntimeError → `_record_signal_to_database()` never called → no signal_history record → exit signals failed (no entry to reference) → SELL signals caught in try-except and swallowed silently
- **Impact**: 100% data loss for AI learning - all signals lost, exit signals couldn't save (missing entry records), monitoring couldn't track positions properly, resource waste (token kept rescanning)
- **Fix**: Made `update_token_signal_sent()` UPSERT - creates `discovered_tokens` record if missing instead of failing, added production logger integration for all database operations
- **Result**: Entry signals now persist to signal_history table for ALL signal types, exit signals can save properly, AI learning enabled, resource waste eliminated (deduplication works), no more silent failures

### Exit Signal Data Completeness Fix (2025-10-28)
- **🔥 CRITICAL BUG FIXED - Incomplete Exit Signal Data**: Fixed format string error and missing `ai_exit_reasoning` field causing exit_signals records to save with NULL/empty data
- **Root Cause**: `_record_exit_to_database()` had logging that crashed when `max_roi` or `hours_held` was `None` (unsupported format string passed to NoneType.__format__), preventing complete database write. Additionally, `ai_exit_reasoning` parameter was never passed from `send_take_profit()` and `send_full_exit()` functions
- **Impact**: Exit signals saved to database but missing critical AI learning data - no ROI percentages, no exit reasoning, no outcome analysis. AI couldn't learn from exit decisions
- **Fix**: Added None-safe formatting in logging, added `ai_reasoning` parameter to `_record_exit_to_database()`, updated all call sites to pass the AI exit reasoning text
- **Result**: Exit signals now save complete data including ROI, max ROI, hours held, AI exit reasoning, and outcome category. AI can now learn from complete exit decision lifecycle

### Database Logging Enhancements (Latest - 2025-10-28)
- **Comprehensive Entry Signal Logging**: Entry signals now log token details, session ID, entry price, market cap, database connection used, and write success/failure with full tracebacks
- **Comprehensive Exit Signal Logging**: SELL signals now log entry/exit comparison, ROI tracking, outcome category, AI reasoning, record IDs, and verification status
- **Database Write Verification**: Every signal write (entry/exit) is verified by querying back the record to ensure persistence succeeded before continuing
- **Missing Entry Detection**: Exit signal failures now check if entry signal exists, list all historical signals for token, and diagnose root cause with detailed error context
- **Startup Database Verification**: Bot startup now tests database connection, logs connection details (masked), verifies all critical tables exist, and lists total tables
- **Production Logger Integration**: All database writes now call production_logger.database_write() for centralized logging and monitoring
- **Enhanced Error Diagnostics**: Full error tracebacks, error types, detailed context, and database connection visibility for all failures
- **Connection Visibility**: Logs explicitly show which database is connected (workspace vs deployment) for every critical operation

## Critical Bug Fixes (2025-10-28)
- **Fixed deployment crash loop:** Resolved port 5000 conflict by detecting deployment mode (REPL_DEPLOYMENT=1) and skipping Flask subprocess
- **Fixed heartbeat monitor false alarms:** Added 120-second startup grace period to prevent premature restart attempts during initialization
- **Fixed token monitoring initialization on fresh deployments:** Added defensive error handling for missing/corrupted tracking files, auto-creates directories, returns empty state instead of crashing
- **Fixed ProductionLogger error:** Removed invalid 'traceback' parameter from prod_log.error() calls
- **Enhanced error logging:** Added full exception tracebacks for monitoring initialization failures to aid debugging
- **Fixed missing 'Any' type import:** Added missing 'Any' to token_monitoring_manager.py imports - was causing NameError preventing monitoring system initialization
- **🔥 CRITICAL FIX - Duplicate TP #1 Bug:** Added missing `last_ai_decision_time` attribute to TrackingState to prevent AttributeError crashes in monitoring loop. Monitoring was crashing after first TP signal, losing state, causing duplicate "TP #1" instead of proper TP #1, TP #2, TP #3 sequence.
- **🔥 CRITICAL FIX - Empty Database:** Guarded `alpha_security_integration` import to prevent ImportError crashes. Module was missing, causing monitoring to crash before database writes, resulting in zero signals saved to PostgreSQL.
- **🔥 CRITICAL FIX - Missed Peak Exits:** Both above fixes enable AI exit engine to run continuously without crashes, allowing proper peak detection and exit signal generation at optimal ROI levels.
- **Workspace workflow note:** Workspace uses `gunicorn main:app` (status server only). Deployment uses `python start_bot.py` (full bot). This is intentional - deployment runs 24/7 bot, workspace can manually test with `python start_bot.py`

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
- **Production Logging System**: Database-backed for real-time visibility into complete signal lifecycle (entry + exit). Captures 100% of critical events including token discovery, database writes, Telegram sends, TP/SELL signals with ROI/AI reasoning/pattern analysis. Even database write failures preserve full AI learning data (max ROI, outcome, hours held, session ID). Fail-safe design prevents logging errors from crashing bot. Auto-cleanup maintains 7-day retention window.

### Data Storage & Tracking
- **JSON-based Storage**: Token memory system with 24-hour tracking for deduplication.
- **Bulletproof Tracking System**: Five independent tracking methods with thread-safe operations.
- **PostgreSQL Durable Persistence**: Stores hourly statistics, Telegram audit logs, and exit signals for zero data loss.
- **Advanced Duplicate Prevention**: Atomic pre-send locking prevents race conditions in exit signals. Three-layer deduplication (global/content/process) with intelligent TTLs: 30s for exit signals (SELL/TP), 24h for buy signals. Automatic unmark on send failures enables immediate retry.
- **Automatic Schema Bootstrap**: Ensures all database tables are created on startup, preventing `UndefinedTable` errors and ensuring data persistence.

### Security & Risk Management
- **Token Contract Analysis**: GoPlus API assigns security risk scores.
- **Red Flag Filtering**: Rejects known scam patterns.
- **Signal Security Monitor**: Validates signals against quality controls and conviction scoring.
- **Minimum Confidence Enforcement**: Blocks signals with <60% AI confidence.
- **Post-Pump Detection**: Hard blocks tokens showing 4+ overextension signals.
- **LP Lock Verification**: Enforces liquidity lock requirements.
- **ATH Tracking & Anti-Dump System**: Tracks all-time high and triggers phased exits to protect profits.
- **Zombie Signal Prevention**: Ensures signals are only sent if they can be fully tracked in the database, preventing inconsistencies.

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