# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot optimized for consistent 30% gains while minimizing losses over 50%. After comprehensive performance analysis showing 14.3% success rate with excessive rugs and losses, the system has been completely optimized with AI learning, enhanced filtering, and data-driven improvements. The bot now targets sustainable performance over high-risk chasing, employing historical pattern analysis, conviction score optimization, and advanced duplicate prevention to deliver reliable trading signals.

## Recent Changes (October 2, 2025)

**EXIT SIGNAL SYSTEM - AI-DRIVEN TAKE-PROFIT & POSITION MONITORING:**
- ✅ **Full Exit Signal System Operational**: AI now constantly monitors ALL positions and automatically decides when to take profits or exit
- ✅ **PostgreSQL Exit Signal Database**: Created `exit_signals` table storing every exit decision with complete AI context for learning
- ✅ **Historical Exit Data Captured**: Support/resistance levels, chart patterns, AI reasoning, ROI metrics, and outcome categories (WIN/LOSS/BREAKEVEN)
- ✅ **Token Monitoring Connected**: All signaled tokens (both BUY and LEARNING) automatically tracked for exit opportunities
- ✅ **AI Learning Integration**: Exit Strategy AI (255 outcomes) analyzes historical patterns to improve future exit timing
- ✅ **Dual Exit Types**: TAKE_PROFIT signals (partial exits with continued monitoring) + SELL signals (full exits after monitoring period)
- ✅ **Database Schema**: Tracks entry/exit prices, market caps, conviction scores, AI confidence, hours held, max ROI, and complete decision reasoning
- 🎯 **Goal**: Build comprehensive exit decision database for AI to learn optimal profit-taking strategies and minimize losses

**HOURLY REPORT BUG FIX - CRITICAL DATABASE SCHEMA & DUPLICATE PREVENTION:**
- ✅ **ROOT CAUSE IDENTIFIED**: Missing `last_report_slot` database column caused old report system to persist
- ✅ **Database Schema Fixed**: Added `last_report_slot` column to `HourlyStatistics` table for hour-based deduplication
- ✅ **Hour-Slot Logic**: Reports now trigger at top of each hour (e.g., 18:00) instead of random times (17:31)
- ✅ **Report Period Display**: Shows "Period: 15:00-16:00" instead of confusing current time
- ✅ **Clean Funnel Format**: Removed old "CONVERSION RATES" format, using positive-only funnel display
- ✅ **Database Migration**: Successfully migrated existing data without data loss
- ✅ **Proper Locking**: Implemented try/finally locking mechanism to prevent race conditions
- ✅ **Exception-Safe Recovery**: Lock ALWAYS releases even on exceptions, preventing permanent deadlock
- 🔍 **Architect Reviewed**: Schema fix resolves deployment issue where cached bytecode ran old code

**PostgreSQL Database Persistence for Hourly Statistics:**
- ✅ Migrated hourly statistics from /tmp JSON files to PostgreSQL database for true persistence
- ✅ Created `HourlyStatistics` database table with all counters, timestamps, and JSON-serialized data
- ✅ **Survives republishing**: Statistics now persist across bot restarts AND Replit republishing (unlike /tmp files)
- ✅ **Zero data loss**: All statistics survive system updates, crashes, and deployments
- ✅ Database-backed persistence with immediate commits after every update
- ✅ Fixed integration with solana_tracker_filtered_discovery.py for proper statistics tracking
- ✅ Verified end-to-end: Statistics load correctly on startup and persist indefinitely
- 🔍 **Architect reviewed**: Implementation confirmed solid with no data corruption risks

**Previous Updates (October 1, 2025):**

**Automated Hourly Statistics Reporter:**
- ✅ Created `hourly_statistics_reporter.py` - fully automated pipeline performance tracking and Telegram reporting
- ✅ Comprehensive funnel tracking: Discovery → Volume → Security → Social → AI → Telegram delivery
- ✅ Positive-only funnel display showing passing tokens at each stage (no "blocked/failed" language per user preference)
- ✅ Automatic hourly reports sent to Telegram channel -1002949350483
- ✅ Full pipeline instrumentation: All stages tracked with both pass/fail metrics for complete visibility
- ✅ Signal breakdown showing BUY vs LEARNING signal distribution

**Fresh Telegram Sender v3.0 & New Channel:**
- ✅ Created `fresh_telegram_sender.py` - completely rebuilt from scratch to replace all legacy formatting bugs
- ✅ Fixed persistent formatting issues: Clean hours ("2 hours ago" not "1.185..."), correct multipliers (5.5x/11.5x), AI Confidence display
- ✅ Version stamp `[✅ FRESH v3.0 ACTIVE]` included in all signals for verification
- ✅ New Telegram channel (ID: -1002949350483) linked exclusively to fresh sender
- ✅ Updated Telegram Network Guard to authorize fresh sender
- ✅ Old channel abandoned - all future signals go to new channel with correct formatting

**Lowered Filtering Criteria (User Requested):**
- ✅ **Volume/MC Ratio**: Increased from 12x to **50x** to allow more tokens with momentum to pass
- ✅ **Social Verification**: Changed from "2 out of 3" to **"1 out of 3"** metrics required
- ✅ **Tweet Threshold**: Lowered from 15 to **10 tweets**
- ✅ **User Threshold**: Lowered from 8 to **5 unique users**
- 🎯 **Goal**: Allow 3-5x more tokens to reach the AI stage for better signal frequency

**Super AI Engine Integration:**
- ✅ Created unified `super_ai_engine.py` combining conviction scoring, AI confidence analysis, and pattern matching
- ✅ Implemented dual-signal architecture: BUY signals (≥60% AI confidence) vs LEARNING signals (30-59% confidence)
- ✅ BUY signals include AI bullish reasoning explaining why the token is a strong opportunity
- ✅ LEARNING signals tagged "📚 APPROVED FOR DATA LEARNING" to build historical pattern database
- ✅ Streamlined pipeline: start_bot.py → super_ai.analyze_token() → fresh_telegram_sender

**Previous Updates (September 30, 2025):**
- ✅ Eliminated all legacy bypass pathways that could send signals without AI confidence checks
- ✅ Deleted unused systems: bot_listener.py, telegram_client_sender.py, simplified_telegram_bot.py, enhanced_telegram_sender.py
- ✅ Enhanced logging clarity: Separate indicators for first-time tokens (🆕 FIRST-TIME) vs retry candidates (🔄 RETRY)
- ✅ Comprehensive deduplication: Tracks tokens by both name AND contract address to prevent duplicate processing
- ✅ Permanent blocking of volume manipulation: Tokens rejected for volume manipulation are permanently blocked and never retried

## User Preferences
Preferred communication style: Simple, everyday language.
Target performance: Consistent 30% gains, avoid losses over 50%.
Priority: Quality over quantity - sustainable performance over high-risk chasing.
Focus: Minimize rugs and major losses through data-driven optimization.

## System Architecture

### Core Pipeline Architecture (Expert-Level Optimization)
The system utilizes an advanced multi-stage pipeline with 7 expert enhancements for consistent 30% gains:

1.  **Progressive Token Reprocessing**: Multi-stage retry system (15min, 1hr, 3hr intervals) allows tokens to mature and meet criteria over time, preventing premature rejection of promising opportunities.

2.  **Optimized Discovery Stage**: Enhanced filtering (market cap $50K-$400K, liquidity $5K minimum, age 5min-24 hours, volume $3K+) optimized for early detection.

3.  **Market Validation**: Validates real trading activity with bot manipulation detection (max 50x volume/MC ratio - increased to allow more momentum tokens through to AI).

4.  **Security Verification**: Enhanced GoPlus API analysis with bulletproof 7-layer security (risk score 7/10 minimum, honeypot detection, liquidity locks $60K+, zero-tolerance failure blocking).

5.  **Social Verification with Trending Detection** (Lowered Thresholds): 
   - Twitter trending status (trending vs normal)
   - Acceleration velocity tracking (2x-5x+ acceleration)
   - Influencer score (0-100) based on verified users & high-follower accounts
   - **Flexible 1-out-of-3 system**: Only 1 of (10+ tweets, 5+ users, 300+ engagement) required
   - Balanced scoring avoiding manipulation indicators

6.  **Technical Chart Analysis (TA)**:
   - RSI calculation (14-period) for overbought/oversold detection
   - Momentum tracking (bullish/bearish/neutral)
   - Support/resistance levels
   - Entry timing logic with 4-signal overextension detection (RSI>70, recent pump, at peak, high volatility)

7.  **Expanded Conviction Scoring (0-20 points)**:
   - Factor 10: Entry Timing Analysis (-3 to +2 points) prevents buying post-pump tokens
   - Factor 11: Social Trending & Acceleration (+0 to +3 points) captures viral momentum
   - Enhanced from 16-point to 20-point scale

8.  **Probabilistic AI Pattern Similarity (BuySignalAILearning)**:
   - Primary AI system with 92 buy outcomes (Sept 20 data) consolidated from disconnected systems
   - Pattern similarity analysis using 5-feature scoring for historical comparison
   - Win rate prediction based on similar tokens (rejects <40% win rate patterns)
   - Sustainable ROI focus with user criteria education integration

### Backend Architecture
-   **Flask Web Application**: Provides a dashboard interface and RESTful API endpoints.
-   **Event-Driven Processing**: Utilizes a queue-based architecture with backpressure management.
-   **Multi-Source Integration**: Combines DexScreener, BirdEye, Helius, and Jupiter APIs with intelligent fallback chains.
-   **Self-Healing System**: Automatically detects and fixes API failures using circuit breaker patterns.
-   **Caching Layer**: Employs LRU eviction for memory management and API call reduction.
-   **Offline-Resistant Operation**: Leverages persistent `/tmp` storage, append-only logging, and background sync daemons to ensure data persistence during user offline periods.

### Data Storage & Tracking
-   **JSON-based Storage**: Token memory system with 24-hour tracking to prevent duplicates.
-   **Signal Tracking**: Comprehensive ROI tracking across multiple timeframes (10m, 30m, 1h, 24h).
-   **Bulletproof Tracking System**: Employs five independent tracking methods (Primary JSON, Backup JSON, Emergency Log, Memory Storage, Individual Files) with thread-safe operations and atomic file writes, requiring at least 3/5 methods to succeed. Includes a memory-based recovery system.
-   **Performance Analytics**: Tracks success rates, conviction scores, and identifies top/worst performers.
-   **Rejection Tracking System**: Logs every token rejection with full metrics, including pipeline stage (HARD_FILTER, BOT_VOLUME, CHART_FILTER, MARKET_VALIDATION, SECURITY, SOCIAL, CONVICTION) and success tracking.

### Security & Risk Management
-   **Token Contract Analysis**: Assigns security risk scores (0-10 scale) via GoPlus API.
-   **Red Flag Filtering**: Automatically rejects tokens matching scam patterns.
-   **Signal Security Monitor**: Validates all signals against quality controls and conviction scoring before sending, preventing bypass pathways.
-   **Minimum Confidence Enforcement**: Two-layer protection blocks all signals with <60% AI confidence (pipeline rejection + emergency safety gate) to prevent low-quality and rug pull signals from reaching users. All buy signals require minimum 60% AI confidence regardless of category.
-   **Post-Pump Detection**: Hard blocks tokens showing 4+ overextension signals (RSI>70, recent pump >50%, at peak, high volatility) with immediate rejection to prevent buying AFTER pumps instead of BEFORE.
-   **LP Lock Verification**: Enforces liquidity lock requirements by checking LP holder count. Rejects tokens with >5 LP holders (not locked) or 0 LP holders (removable) to prevent rug pulls like ANI where liquidity is removed after signal.

### Signal Generation
-   **V2 Conviction Scoring**: An additive system with measurable factors.
-   **Dual Signal Types**: SNIPER mode (≥9 points) and EARLY_ENTRY mode (≥7 points) for dynamic thresholding.
-   **Quality Over Quantity**: Strict thresholds aim for 1-3 high-quality signals daily.
-   **ML Predictions**: Provides 3.5x - 8.0x multiplier predictions for signal confidence.

## External Dependencies

### Primary APIs
-   **DexScreener API**: Core for token discovery and real-time price data.
-   **TweetScout API**: Used for social media verification and engagement analysis.
-   **GoPlus API**: Essential for token security analysis and risk assessment.
-   **Solana Tracker API**: Provides real-time token data and market validation.

### Secondary APIs & Fallbacks
-   **BirdEye API**: Serves as a fallback for token price data and metadata.
-   **Jupiter API**: Provides token lists and price information as a fallback.
-   **Helius API**: Used for Solana RPC methods and on-chain data.
-   **SolScan API**: Utilized for token security verification as a fallback.

### Communication & Monitoring
-   **Telegram Bot API**: Facilitates signal delivery to the @coincatcheraibot channel.
-   **Cloudflare Protection**: Used for API reliability and bypass mechanisms.
-   **Circuit Breakers**: Implemented for automatic failover and API health monitoring.

### Infrastructure Dependencies
-   **Python 3.8+**: The primary programming language and runtime environment.
-   **Flask Framework**: Powers the web interface and API endpoints.
-   **AsyncIO**: Enables asynchronous processing and queue management.
-   **Requests Library**: Handles HTTP client operations with session pooling and retry logic.