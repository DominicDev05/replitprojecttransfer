# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot designed for Pump.fun tokens. Its primary goal is to achieve significant positive ROI while minimizing losses through AI learning, historical pattern analysis, and advanced filtering. The system focuses on reliable trading signals from Pump.fun, utilizing guaranteed liquidity locks to mitigate rug pull risks and targeting tokens with verified locked liquidity. The business vision is to become a leading autonomous trading solution in the Pump.fun ecosystem, capitalizing on early-stage token opportunities with a strong emphasis on risk management and sustained profitability.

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
The system employs a multi-stage processing pipeline including token discovery, optimized filtering, automatic liquidity lock verification, market and social verification, technical chart analysis (RSI, momentum, support/resistance, entry timing), expanded conviction scoring, probabilistic AI pattern similarity, and an AI consensus system. It also features an AI rejection learning system for continuous improvement.

### Backend and Infrastructure
Built on a Flask web application with an event-driven, queue-based architecture. It features a self-healing design with API failure detection, circuit breakers, auto-restarts, and a caching layer with LRU eviction. Offline operation is supported via persistent storage and background synchronization. Critical PostgreSQL connections include retry logic and session refreshing, with database-backed production logging. Data storage utilizes JSON-based token memory, bulletproof tracking, and advanced three-layer deduplication.

### Security & Risk Management
A 3-layer PumpFunSecurityGate integrates GoPlusAdapter, OnChainAuthorityInspector, and HolderConcentrationAnalyzer for unified security. Features include comprehensive Pump.fun rug protection, red flag filtering, a signal security monitor, post-pump detection, LP lock verification, ATH tracking, an anti-dump system with phased exits and a hard drawdown guard, and real-time rug pull detection with a 3-strike confirmation.

🆕 **Wallet Cluster Detection** (Dec 2025): Detects "Bubblemaps-style" coordinated wallet attacks where one entity controls multiple wallets. Traces top 10 holder funding sources - if 3+ wallets received tokens from the same source AND hold >50% of supply, the token is BLOCKED. Logs: "🚨 WALLET CLUSTER DETECTED"

### Signal Generation & Exit System
Signals are generated using a V2 Conviction Scoring system (SNIPER ≥9 points, EARLY_ENTRY ≥7 points), targeting ~10 signals daily. AI confidence tiers are BUY (≥65% confidence, ≥9 conviction), LEARNING (50-64% confidence), and Rejected (<50% confidence). ML predictions provide 3.5x - 8.0x multiplier predictions, supported by a 4-tier take-profit system. An Intelligent AI Exit System employs a 5-stage profit-taking pipeline with a Smart Exit AI and Chart-Aware HOLD Boosts, Near-Entry Protection, dynamic Continuation vs Exhaustion Scoring, passive learning, adaptive check intervals, momentum confirmation, multi-timeframe reversal detection, and market correlation detection. It incorporates an Adaptive Danger Index (evaluating Velocity, Support, Reversal, Liquidity, Volume, Social, and Risk Danger) and a Micro-Exhaustion Detector for precise entry timing.

🆕 **Onboarding Mode** (Dec 3, 2025): Temporarily relaxes conviction/confidence thresholds to collect clean training data. Does NOT affect security checks. Thresholds: Normal (65% confidence, 9 conviction) → Onboarding (50% confidence, 5 conviction). Target: 40 clean signals + 10 exits with ROI labels. Config: `ONBOARDING_MODE_ENABLED` in config.py. Old corrupted data marked with `training_excluded=TRUE` so AI ignores it.

### Chart Analysis and AI Learning
The ChartAnalyzer calculates explicit support/resistance using swing lows/highs and Fibonacci levels. Structured chart analysis columns (`lifecycle_stage`, `trend_direction`, `trend_score`, `ai_confidence`, `conviction_score`, `peak_distance_pct`, `h1_change`, `entry_confidence`) are added to database tables (`discovered_tokens`, `signal_history`, `entry_chart_patterns`, `token_performance`) to facilitate AI learning and predictive peak detection.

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
-   **PostgreSQL**: Database for persistent storage, including `ai_exit_decisions` and `token_monitoring_events` tables.

## Recent Critical Fixes

### Dec 4, 2025 (Fix #15): Duplicate entry_chart_patterns (same token saved twice)
**Issue**: Each signal created 2 entry_chart_patterns rows (e.g., ids 7-8, 9-10, 11-12)
**Root Cause**: `_record_signal_to_database` called twice: once with `monitoring_active=False`, once with `True`
**Fix**: super_ai_engine.py: Added deduplication check - if a record for same token_address exists within last 2 minutes, skip the save
**Verification**: After next signal, check `entry_chart_patterns` has only ONE row per token

### Dec 4, 2025 (Fix #14): token_performance missing ai_confidence and entry_confidence
**Issue**: `token_performance` table had NULL for `ai_confidence` and `entry_confidence` - exit learning lacked entry context
**Root Cause**: `_update_token_performance` query didn't SELECT `entry_ai_confidence` from `exit_signals`, and didn't populate these fields in TokenPerformance
**Fix**: unified_sender.py: Added `entry_ai_confidence` to SQL query, extract it, and add to both new record creation and existing record update
**Verification**: After next exit, check `token_performance` has `ai_confidence` populated

### Dec 4, 2025 (Fix #13): momentum_score always NULL in entry_chart_patterns
**Issue**: 0/5 rows had `momentum_score` - AI couldn't learn momentum patterns
**Root Cause**: chart_analyzer.py calculated `short_momentum` but stored it in nested `indicators` dict, not top-level `analysis_result`
**Fix**: chart_analyzer.py: Added `momentum_score`, `price_momentum`, `price_slope` to top-level `analysis_result` dict (lines 725-745)
**Verification**: After next signal, check `entry_chart_patterns.momentum_score` is NOT NULL

### Dec 3, 2025 (Fix #12): numpy float64 causes "schema 'np' does not exist" PostgreSQL error
**Issue**: Production logs showed `❌ Failed to save entry pattern to database: (psycopg2.errors.InvalidSchemaName) schema "np" does not exist`
**Root Cause**: numpy float64 values (like `np.float64(0.5)`) were passed directly to PostgreSQL. When psycopg2 tried to serialize them, it created strings like `np.float64(...)` which PostgreSQL interpreted as schema references.
**Fix**: super_ai_engine.py `save_entry_pattern_to_database()`: Added `to_native()` helper function that converts numpy scalars/arrays to native Python types using `.item()` method. Applied to ALL numeric fields in EntryChartPatterns object.
**Verification**: After next signal, search logs for `✅ Saved entry pattern to database` and verify `entry_chart_patterns` has new rows

### Dec 3, 2025 (Fix #11): super_ai_result_for_db NEVER SET - Chart Patterns Not Saved
**Issue**: Production database verification showed entry_chart_patterns table had NO ROWS for HUH token, and token_performance had ai_confidence=NULL, entry_confidence=NULL
**Root Cause**: The second `_record_signal_to_database` call at line 1318 (with `monitoring_active=True`) tried to get `super_ai_result` from `token_data.get('super_ai_result_for_db')`, but this key was **NEVER WRITTEN** to token_data anywhere in the codebase!
**Fix**: start_bot.py lines 898-902: Added `token_data['super_ai_result_for_db'] = super_ai_result` inside the BUY/LEARNING block, right after AI learning fields are set
**Verification**: After next signal, search logs for `💾 [FIX] Stored super_ai_result_for_db` and `🔍 [CHART PATTERN DEBUG]`

### Dec 3, 2025: Production Bug Fixes (SSL + NoneType Crashes)
**Fixes Applied**:
1. **ai_exit_decision_engine.py**: Fixed NoneType format string crash - all numeric fields now use `(value or 0)` pattern
2. **exit_score_composer.py**: Fixed `abs(None)` crash in volatility scoring - guards with `or 0`
3. **ai_rejection_logger.py**: Added SSL connection retry with `_db_retry_wrapper()` and exponential backoff
4. **hourly_metrics_db.py**: Refactored ALL database methods to use `_execute_with_retry()` - ensures hourly reports survive SSL disconnections

### Dec 2, 2025 (Fix #10): entry_chart_patterns STILL NULL - Wrong Code Location + Missing DB Columns
**Issue**: Fix #9 was in wrong location - AI learning fields were added AFTER database save instead of BEFORE
**Root Cause (THREE ISSUES)**:
1. Fields were added to token_data at line 1013 (AFTER `_record_signal_to_database` at line 908)
2. Database table `entry_chart_patterns` was missing columns: ai_confidence, conviction_score, entry_confidence, momentum_score, volatility, volume_profile, signal_category
3. `save_entry_pattern_to_database` wasn't mapping signal_category or token_name
**Fix**:
1. start_bot.py: Moved field additions to lines 855-893 (BEFORE database save at line 908)
2. models.py: Added 7 new columns to EntryChartPatterns model
3. super_ai_engine.py: Added signal_category and token_name to EntryChartPatterns ORM mapping
**Database Migration**: `ALTER TABLE entry_chart_patterns ADD COLUMN IF NOT EXISTS ai_confidence FLOAT, ADD COLUMN IF NOT EXISTS conviction_score INTEGER...`
**Verification**: After next signal, run: `SELECT id, token_name, primary_pattern, ai_confidence, conviction_score, lifecycle_stage, signal_category FROM entry_chart_patterns ORDER BY created_at DESC LIMIT 5;`

### Dec 2, 2025 (Fix #9): entry_chart_patterns ALL NULL - Missing token_data Fields
**Issue**: SQL verification showed entry_chart_patterns still had ALL NULL for id 2-6 even after Fix #8
**Root Cause**: `save_entry_pattern_to_database()` extracts AI learning fields from `token_data`, but those fields were NEVER added to token_data in start_bot.py before passing to unified_sender
**Fix**: start_bot.py lines 1013-1026: Add all AI learning fields to token_data before send_buy_signal (SUPERSEDED BY FIX #10)
**Note**: This fix was in the wrong location and didn't work. See Fix #10 above.

### Dec 2, 2025 (Fix #8): AI Learning Data Quality - primary_pattern and signal_category NULL
**Issue**: Two major data quality issues blocking AI learning:
1. `entry_chart_patterns.primary_pattern` always NULL (164 rows)
2. `token_performance.signal_category` mostly "UNKNOWN" (74/88 rows)
**Root Cause (TWO ISSUES)**:
1. `save_entry_pattern_to_database()` in super_ai_engine.py was NOT saving to `primary_pattern` column or other AI learning fields
2. signal_category data flow was broken: Super AI sets it → start_bot.py stores it → BUT TrackingState didn't have the field, build_enriched_token_data didn't include it, and start_monitoring_token didn't accept it as parameter
**Fix**:
1. super_ai_engine.py: Add primary_pattern generation from candlestick + trend + formation, add 10 missing AI learning fields (ai_confidence, conviction_score, entry_confidence, momentum_score, volatility, lifecycle_stage, peak_distance_pct, h1_change, volume_profile)
2. token_tracking_state.py: Add signal_category field to TrackingState dataclass
3. token_monitoring_manager.py: Add signal_category to build_enriched_token_data() and start_monitoring_token() parameter/usage
4. start_bot.py: Pass signal_category to start_monitoring_token()
**Files Modified**: `super_ai_engine.py`, `token_tracking_state.py`, `token_monitoring_manager.py`, `start_bot.py`
**Verification**: After next signal, run: `SELECT id, primary_pattern, ai_confidence FROM entry_chart_patterns ORDER BY id DESC LIMIT 5;` and `SELECT signal_category, COUNT(*) FROM token_performance GROUP BY signal_category;`