# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot designed to achieve consistent 30% gains while minimizing losses over 50%. It employs historical pattern analysis, conviction score optimization, and advanced duplicate prevention to deliver reliable trading signals. The system prioritizes sustainable performance, combining AI learning, enhanced filtering, and data-driven improvements. Its business vision is to provide reliable, high-yield trading opportunities in the volatile memecoin market, leveraging AI to mitigate risks and maximize returns for users.

## User Preferences
Preferred communication style: Simple, everyday language.
Target performance: Consistent 30% gains, avoid losses over 50%.
Priority: Quality over quantity - sustainable performance over high-risk chasing.
Focus: Minimize rugs and major losses through data-driven optimization.

**CRITICAL USER RULES:**
- **Positions MUST always send TP/SELL signals before stopping monitoring** - No silent stops allowed
- **Buy Signal System LOCKED** - super_ai_engine.py, adaptive_conviction_system.py, buy_signal_ai_learning.py are working and should not be modified without explicit approval
- **NO SAFETY FILTERS FOR ACTIVE POSITIONS** - Once monitoring starts, decisions are ONLY Hold/Sell/TP based on AI + chart analysis. Safety filters are for pre-entry filtering only.

## System Architecture

### Core Pipeline Architecture
The system uses a multi-stage progressive token reprocessing pipeline including:
- **Optimized Discovery Stage**: Filters tokens based on market cap ($100K-$400K, raised from $50K based on performance data), liquidity ($5K min), age (5min-24 hours), and volume ($3K+).
- **Market Validation**: Detects bot manipulation (max 50x volume/MC ratio).
- **Security Verification**: Utilizes GoPlus API for risk scoring (7/10 min), honeypot detection, and liquidity locks ($60K+).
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

### Data Storage & Tracking
- **JSON-based Storage**: Token memory system with 24-hour tracking for deduplication.
- **Bulletproof Tracking System**: Five independent tracking methods (Primary JSON, Backup JSON, Emergency Log, Memory Storage, Individual Files) with thread-safe operations.
- **PostgreSQL Durable Persistence**: Stores hourly statistics, Telegram audit logs, and exit signals for zero data loss.

### Security & Risk Management
- **Token Contract Analysis**: GoPlus API assigns security risk scores.
- **Red Flag Filtering**: Rejects known scam patterns.
- **Signal Security Monitor**: Validates signals against quality controls and conviction scoring.
- **Minimum Confidence Enforcement**: Blocks signals with <60% AI confidence.
- **Post-Pump Detection**: Hard blocks tokens showing 4+ overextension signals.
- **LP Lock Verification**: Enforces liquidity lock requirements.
- **ATH Tracking & Anti-Dump System**: Tracks all-time high and triggers phased exits (e.g., 85% exit for >25% dump in <30min) to protect profits.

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

## Recent Changes

### October 21, 2025 - CRITICAL: Multi-System Signal Delivery & Duplicate Prevention Overhaul
**EMERGENCY FIX: Systemic failures in signal delivery, database tracking, and session management**

**Root Causes Identified (Cobie Token Investigation):**
- Duplicate SELL signals sent in same minute (database duplicate prevention failed)
- TP signals sent AFTER SELL signals (monitoring didn't stop immediately)
- Multiple monitoring sessions for same token (no session deduplication)
- Database writes failing silently (no verification, no error alerting)
- Session-aware filtering too strict (missed exits from prior sessions)

**Critical Fixes Applied:**

1. **3-Layer Logging System** (Comprehensive Signal Audit Trail)
   - Created `utils/signal_logger.py` with file-based logging (`logs/signals.log`)
   - Every Telegram send logged to: Console + File + Database (independent failure isolation)
   - Added detailed logging for all database operations and Telegram API calls
   - Files Modified: `utils/signal_logger.py` (new), `unified_sender.py`

2. **Atomic Database Writes with Verification** (Fail-Closed)
   - `record_signal_sent()` now has 3-retry logic with exponential backoff
   - Post-write verification confirms database commit succeeded
   - Raises exception on failure (no silent fails)
   - Logs to file even if database fails (3-layer guarantee)
   - Files Modified: `token_monitoring_manager.py`

3. **Session + Historical Duplicate Prevention** (Cross-Session Safety)
   - `check_signal_already_sent()` now checks BOTH current session AND all historical sessions
   - Fail-closed behavior: blocks signal on database errors to prevent duplicates
   - Updated all calls to pass session_id parameter for precision
   - Files Modified: `token_monitoring_manager.py`

4. **Database-Level Duplicate Prevention** (Last Line of Defense)
   - Added UNIQUE constraint on SignalHistory: (token_address, monitoring_session_id, signal_type)
   - Prevents duplicate signals even if application logic fails
   - Migration applied via db.create_all()
   - Files Modified: `models.py`

5. **Historical Exit Detection** (Cross-Session Monitoring Protection)
   - `check_monitoring_should_stop()` now checks ALL historical sessions first
   - Prevents monitoring restart bugs where new sessions lose context
   - Safety net catches exits from prior sessions before checking current session
   - Files Modified: `token_monitoring_manager.py`

6. **Session Deduplication Before Monitoring Start** (Prevent Multiple Sessions)
   - `start_monitoring_token()` now checks for historical exits before starting
   - Blocks new monitoring session if token was already exited in ANY prior session
   - Prevents the exact scenario that caused Cobie's duplicate signals
   - Files Modified: `token_monitoring_manager.py`

7. **Immediate Monitoring Termination After SELL** (No Wait for Next Loop)
   - `_send_sell_signal()` now immediately:
     - Sets state.should_stop_monitoring = True
     - Removes from active_monitors dict
     - Cancels monitoring task
     - Saves state to disk
   - No more waiting for next loop iteration (prevents duplicate signals)
   - Files Modified: `token_monitoring_manager.py`

**Impact:**
- **Prevents Duplicate Signals**: Database + application-level duplicate prevention with fail-closed behavior
- **Zero Data Loss**: 3-layer logging ensures all signals are tracked even if database fails
- **Cross-Session Safety**: Historical exit detection prevents monitoring restart bugs
- **Immediate Stops**: SELL signals now stop monitoring instantly (no lag time for duplicates)
- **Full Audit Trail**: Every Telegram send logged to file for forensic analysis

**Files Modified:**
- `utils/signal_logger.py` (NEW) - 3-layer logging infrastructure
- `token_monitoring_manager.py` - All critical logic fixes
- `models.py` - Unique constraint added
- `unified_sender.py` - Telegram logging integration

**Testing Required:**
- Verify database unique constraint blocks duplicate inserts
- Verify logs/signals.log captures all Telegram sends
- Verify monitoring stops immediately after SELL
- Verify historical exit detection prevents restart bugs

### October 21, 2025 - Critical Signal Delivery Fix & Performance Optimization
**CRITICAL FIX: TP signals were never reaching Telegram despite AI making correct decisions**
- **Root Cause**: `check_monitoring_should_stop()` call at line 991 in token_monitoring_manager.py was missing session parameters and treating tuple return as boolean, causing early return before Telegram sending AND database writes
- **User Impact**: Analysis of 62 manually-tracked tokens showed AI made correct exit decisions (visible in signals_sent array) but 0 signals reached Telegram
- **Fix Applied**: Updated function call to properly unpack tuple `(should_stop, stop_reason)` and pass session_id/session_start_time for session-aware checks
- **Performance Improvements Based on 62-Token User Analysis**:
  - Raised minimum MC from $50K to $100K (tokens <$100K have ~60% failure rate)
  - Changed stop loss from -25% to -50% to survive memecoin volatility (many tokens dump 25-50% before 5-16x pumps)
  - Added post-pump detection filter (blocks tokens >6h old with <10% volume/MC ratio)
- **Files Updated**:
  - `token_monitoring_manager.py`: Fixed session-aware monitoring stop check (line 991-1006)
  - `solana_tracker_filtered_discovery.py`: Raised min MC to 100k, added post-pump detection
  - `flexible_token_filter.py`: Raised min MC to 100k in strict filter
  - `token_tracking_state.py`: Changed hard_stop_pct from 25% to 50%
  - `buy_signal_ai_learning.py`: Changed worst_drawdown threshold from -25% to -50%

### October 11, 2025 - Critical TP_4 Signal Fix
**Fixed critical bug in TP signal counting:**
- **Problem**: System only checked TP_1, TP_2, TP_3 in filters, missing TP_4. This caused positions with 3 TPs (e.g., TP_2, TP_3, TP_4) to NOT be marked as completed.
- **Files Updated**: 
  - `token_monitoring_manager.py`: Fixed 4 filter locations to include TP_4
  - `models.py`: Updated signal_type comment to include TP_4
  - `analyze_bot_performance.py`: Enhanced to recognize positions completed via 3 TPs (not just SELL signals)
- **Database Corrections**: Backfilled monitoring_active flags for BSA and HOUSEWIFE tokens
- **Verification**: Performance analysis now correctly shows 2 completed positions in last 48 hours (50% win rate, -5.69% avg ROI)