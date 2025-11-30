# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot focused on Pump.fun tokens. Its primary goal is to generate significant positive ROI while minimizing losses, leveraging AI learning, historical pattern analysis, and advanced filtering. The system provides reliable trading signals exclusively from Pump.fun, utilizing its guaranteed liquidity locks to mitigate rug pull risks and targets tokens with verified locked liquidity from bonding curve to Raydium/Meteora graduation. The business vision is to establish a leading autonomous trading solution for the Pump.fun ecosystem, capitalizing on early-stage token opportunities with a strong emphasis on risk management and sustained profitability.

## User Preferences
Preferred communication style: Simple, everyday language.
Target performance: Positive ROI with 100%+ upside potential, avoid losses over 50%.
Priority: Quality over quantity - sustainable gains over fixed percentage targets.
Focus: Minimize rugs and major losses through data-driven optimization.
Signal Target: ~10 signals per day.
Positions MUST always send TP/SELL signals before stopping monitoring - No silent stops allowed.
Buy Signal System LOCKED - super_ai_engine.py, adaptive_conviction_system.py, buy_signal_ai_learning.py are working and should not be modified without explicit approval.
NO SAFETY FILTERS FOR ACTIVE POSITIONS - Once monitoring starts, decisions are ONLY Hold/Sell/TP based on AI + chart analysis. Safety filters are for pre-entry filtering only.

## System Architecture

### Core Pipeline
The system processes Pump.fun tokens through a multi-stage pipeline: token discovery, optimized filtering, automatic liquidity lock verification, market and social verification, technical chart analysis (RSI, momentum, support/resistance, entry timing), expanded conviction scoring, probabilistic AI pattern similarity, and an AI consensus system. It also features an AI rejection learning system for continuous improvement.

### Backend and Infrastructure
The system uses a Flask web application and an event-driven processing architecture with queue-based management. It features a self-healing design with API failure detection, circuit breakers, and auto-restarts, a caching layer with LRU eviction, and offline-resistant operation via persistent storage and background synchronization. Database-backed production logging is implemented, with critical PostgreSQL connections including retry logic and session refreshing. Data storage employs JSON-based token memory, bulletproof tracking, and advanced three-layer deduplication.

### Security & Risk Management
A 3-layer PumpFunSecurityGate provides unified security, integrating GoPlusAdapter for API checks (mint/freeze authority, honeypots), OnChainAuthorityInspector for blockchain verification, and HolderConcentrationAnalyzer for decentralized token distribution. It includes comprehensive Pump.fun rug protection, red flag filtering, a signal security monitor, post-pump detection, LP lock verification, ATH tracking, an anti-dump system with phased exits and a hard drawdown guard, and real-time rug pull detection with a 3-strike confirmation.

### Signal Generation & Exit System
Signals are generated using a V2 Conviction Scoring system (SNIPER ≥9 points, EARLY_ENTRY ≥7 points), targeting ~10 signals daily. AI confidence tiers include BUY (≥65% confidence, ≥9 conviction), LEARNING (50-64% confidence), and Rejected (<50% confidence). ML predictions provide 3.5x - 8.0x multiplier predictions, supported by a 4-tier take-profit system. An Intelligent AI Exit System employs a 5-stage profit-taking pipeline with a Smart Exit AI and Chart-Aware HOLD Boosts to prevent premature exits. It includes Near-Entry Protection, dynamic Continuation vs Exhaustion Scoring, passive learning, adaptive check intervals, momentum confirmation, multi-timeframe reversal detection, and market correlation detection for sector-wide dumps.

The system incorporates an Adaptive Danger Index for exit decisions, which evaluates Velocity Danger, Support Danger, Reversal Danger, Liquidity Danger, Volume Danger, Social Danger, and Risk Danger. It also includes a Micro-Exhaustion Detector for entry timing, assessing Volume Exhaustion, Velocity Exhaustion, Price Extension, Momentum Divergence, and Peak Proximity to prevent buying at market peaks. Prospective Danger Signals are used for early warning of dumps.

### Chart Analysis and AI Learning
The ChartAnalyzer calculates explicit support/resistance levels using swing lows/highs and Fibonacci levels. Structured chart analysis columns (lifecycle_stage, trend_direction, trend_score, ai_confidence, conviction_score, peak_distance_pct, h1_change, entry_confidence) are added to database tables (`discovered_tokens`, `signal_history`, `entry_chart_patterns`, `token_performance`) for AI learning and to build predictive peak detection capabilities.

## External Dependencies

### Primary APIs
-   **DexScreener API**: Token discovery, real-time price data, liquidity lock verification.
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

### Infrastructure Dependencies
-   **Python 3.8+**: Primary programming language and runtime.
-   **Flask Framework**: Powers the web interface and API endpoints.
-   **AsyncIO**: Asynchronous processing and queue management.
-   **Requests Library**: Handles HTTP client operations.
-   **PostgreSQL**: Database for persistent storage, including `ai_exit_decisions` and `token_monitoring_events` tables for auditing and learning.

## Recent Critical Fixes

### Nov 30, 2025 (Fix #6 - DEPLOYED): Circular Import Deadlock in save_exit_pattern_to_database
**Issue**: SELL signals hang at `save_exit_pattern_to_database()` - logs show PATTERN-TRACE-1 but never PATTERN-TRACE-2.
**Root Cause**: CIRCULAR IMPORT DEADLOCK caused by:
1. `from models import ExitChartPatterns` called INSIDE the function at runtime
2. TWO DUPLICATE implementations: ai_exit_decision_engine.py AND super_ai_engine.py
3. token_monitoring_manager.py was calling super_ai.save_exit_pattern_to_database() while unified_sender.py called ai_exit_engine.save_exit_pattern_to_database()
**Evidence**: 
- PATTERN-TRACE-1 appears, but NO PATTERN-TRACE-2 (import hangs)
- Stack traces show BOTH `super_ai_engine.py line 839` AND `ai_exit_decision_engine.py line 3378`
- Emergency Failsafe SELLs (no pattern_analysis) work because they skip the import
**Fix**:
1. Pre-import `ExitChartPatterns` at module load time in ai_exit_decision_engine.py (lines 31-39)
2. Remove runtime import that caused deadlock
3. Consolidate token_monitoring_manager.py to use ai_exit_engine instead of super_ai (lines 1945-1972)
4. All pattern saves now go through ONE implementation
**Files Modified**: `ai_exit_decision_engine.py` (lines 31-39, 3263-3274), `token_monitoring_manager.py` (lines 1945-1972)
**Verification**: After next SELL signal, search for `[PATTERN-TRACE-1]` through `[PATTERN-TRACE-7]` - ALL should appear. Then: `SELECT exit_type, COUNT(*) FROM exit_signals GROUP BY exit_type;`

### Nov 29, 2025 (Fix #5): StatementError Not Being Caught by Retry Wrapper
**Issue**: SELL signals showed `send_full_exit CALLED` and `About to call _record_exit_to_database` in logs, but then threw SQLAlchemy f405 StatementError that was NOT caught or retried. TAKE_PROFIT worked but SELL failed silently.
**Root Cause**: The `_db_retry_with_engine_refresh` function only caught `InterfaceError, OperationalError, psycopg2.InterfaceError, InvalidRequestError`. It did NOT catch `StatementError` or `DBAPIError`, causing these exceptions to bypass retry logic entirely.
**Evidence**: Production logs showed `f405` error codes at exact timestamp when GALAXY SELL failed (05:56:19.24), with "The above exception was the direct cause of the following exception" message.
**Fix**: 
1. Added `StatementError` and `DBAPIError` to the exception tuple at line 72
2. Added logging of `.orig` attribute to capture underlying database error
3. Now ALL database errors will be retried and logged properly
**Files Modified**: `unified_sender.py` (lines 52, 72-81)
**Verification**: After next SELL signal, check logs for `[DATABASE RETRY]` messages and `UNDERLYING ERROR (.orig)` details. Then: `SELECT exit_type, COUNT(*) FROM exit_signals GROUP BY exit_type;` should show SELL entries.

### Nov 29, 2025 (Fix #4): Nested App Context Session Teardown 
**Issue**: Exit signals showed "Database save_exit_signal succeeded" but data still not in table. Fix #3's verification also failed.
**Root Cause**: NESTED `with app.app_context():` blocks inside `_do_exit_write` and `_do_update` functions. The retry wrapper's `db.engine.dispose()` on retry attempts was tearing down sessions BEFORE Neon could persist commits. When the inner context exited, `db.session.remove()` auto-rolled back uncommitted/pooled state.
**Evidence**: Post-commit verification in same session returned None because session was already torn down.
**Fix**: 
1. REMOVED nested `with app.app_context():` from `_do_exit_write()` and `_do_update()`
2. Changed retry wrapper to ONLY dispose engine on actual connection failures (not on retry)
3. Removed preemptive `db.session.remove()` and `db.engine.dispose()` from hot path
4. Added post-commit verification in SAME session (no new context)
**Files Modified**: `unified_sender.py` (lines 31-93, 324-611, 660-826)
**Verification**: After next exit signal, check logs for "[DATABASE VERIFY] ExitSignal ID confirmed in database!" message.

### Nov 29, 2025 (Fix #3): Neon Serverless Database Visibility Issue (superseded by Fix #4)
**Note**: This fix was superseded by Fix #4 which addressed the actual root cause (nested app contexts).

### Nov 29, 2025 (Fix #2): SELL Signal SQLAlchemy Rollback Fix
**Issue**: SELL signals showed "Database save_exit_signal succeeded" in production logs with record_ids, but records were NOT in exit_signals table. Production logs showed record_ids 25, 26, 27 for SELL signals, but table only had 14 TAKE_PROFIT rows.
**Root Cause**: DUPLICATE DATABASE WRITE in `_send_sell_signal`. Code was writing to exit_signals TWICE:
1. First: via `send_full_exit()` → `_record_exit_to_database()` (line 2127) - this committed successfully
2. Second: Direct ExitSignal insert (lines 2194-2369) - this caused SQLAlchemy scoped session collision
The second insert using the same Flask-SQLAlchemy scoped session triggered an ORM identity map collision, causing an implicit rollback that DELETED the first committed SELL record.
**Fix**: Removed the duplicate ExitSignal insert block from `_send_sell_signal`. Now exit_signals writes are handled EXCLUSIVELY by `send_full_exit` → `_record_exit_to_database` path.
**Files Modified**: `token_monitoring_manager.py` (removed lines 2188-2369, now lines 2191-2213)
**Verification**: After next SELL signal, run: `SELECT exit_type, COUNT(*) FROM exit_signals GROUP BY exit_type;` - should show both TAKE_PROFIT and SELL rows.

### Nov 29, 2025 (Fix #1): SELL Signal Token Data Fields Fix
**Issue**: SELL signals were being sent to Telegram but NOT recorded to `exit_signals` table or `token_performance` table. This prevented AI from learning from losses.
**Root Cause**: `_send_take_profit_signal` and `_send_sell_signal` in `token_monitoring_manager.py` were passing minimal `token_data` dict missing critical fields (`price`, `entry_price`, `entry_market_cap`, etc.) required by `_record_exit_to_database`.
**Fix**: Added complete `token_data` fields to both functions including: `price`, `entry_price`, `entry_market_cap`, `max_roi`, `entry_signal_type`, `conviction_score`, `ai_confidence`, `social_score`, `signal_category`.
**Files Modified**: `token_monitoring_manager.py` (lines 1834-1853, 2103-2122)