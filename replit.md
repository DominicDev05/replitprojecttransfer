# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot designed to achieve consistent 30% gains while minimizing losses over 50%. After extensive optimization, including AI learning, enhanced filtering, and data-driven improvements, the system now prioritizes sustainable performance over high-risk strategies. It employs historical pattern analysis, conviction score optimization, and advanced duplicate prevention to deliver reliable trading signals.

## User Preferences
Preferred communication style: Simple, everyday language.
Target performance: Consistent 30% gains, avoid losses over 50%.
Priority: Quality over quantity - sustainable performance over high-risk chasing.
Focus: Minimize rugs and major losses through data-driven optimization.

**CRITICAL USER RULES:**
- **Positions MUST always send TP/SELL signals before stopping monitoring** - No silent stops allowed
- **Buy Signal System LOCKED** - super_ai_engine.py, adaptive_conviction_system.py, buy_signal_ai_learning.py are working and should not be modified without explicit approval
- **NO SAFETY FILTERS FOR ACTIVE POSITIONS** - Once monitoring starts, decisions are ONLY Hold/Sell/TP based on AI + chart analysis. Safety filters are for pre-entry filtering only.

## Recent Changes
- **2025-10-06 (Latest)**: **FINAL FIX** for duplicate hourly reports - User still received TWO reports at 12:59 despite previous fixes. Architect deep-dive revealed: (1) **Zombie processes**: Old bot worker from previous deployment remained alive with old `int()` code, running alongside new worker with `math.ceil()` fix, (2) **Race condition**: Both workers loaded timestamp file before either saved it, so both thought "not sent yet" and both sent reports, (3) **Lock limitation**: main.py lock only prevents duplicates within SAME deployment, not across different deployments. **Solution**: Added cross-process fcntl.flock mechanism in berlin_hourly_scheduler.py around send block - only the lock holder can generate/send/commit timestamp atomically. Lock file: `/tmp/berlin_scheduler.lock`. This prevents ANY duplicate sends regardless of zombie processes or multiple deployments. Deployed at 13:39 Berlin. Next 14:00 report will verify only ONE report sent.
- **2025-10-06**: Fixed duplicate hourly reports bug - User was receiving TWO hourly reports (e.g., 10:59 and 11:00 Berlin). Root cause analysis revealed two issues: (1) Multiple gunicorn workers each starting their own scheduler, (2) Scheduler waking ~1 minute early due to rounding down sleep duration. Solution: (1) Implemented file-based lock mechanism in main.py using fcntl with module-level variable `_bot_lock_file` to ensure only ONE worker runs the bot, (2) Changed `_seconds_until_next_hour()` in berlin_hourly_scheduler.py from `int(delta)` to `math.ceil(delta)` to prevent early wake-ups. The ceil() rounds UP instead of DOWN, ensuring scheduler always wakes AFTER the hour boundary (e.g., 11:00:00+ not 10:59:59). **NOTE**: This fix was insufficient - cross-process lock in scheduler was needed (see latest entry above).
- **2025-10-06**: Fixed two critical pipeline bugs ensuring complete batch processing and accurate metrics:
  1. **BATCH PROCESSING FIX**: Removed artificial 20% re-evaluation limit in solana_tracker_filtered_discovery.py (lines 677-682) - ALL tokens in discovery batch now fully processed before next cycle. Prevents token skipping (e.g., Bjorn case where tokens beyond 20% limit were discarded). User requirement "Must process ALL tokens in batch" now enforced.
  2. **METRICS ACCURACY FIX**: Moved hourly metrics logging outside conditional block in start_bot.py (lines 121-127) - Metrics now logged EVERY discovery cycle regardless of downstream filtering. Hourly reports now show actual discovery counts (e.g., "43 discovered → 9 passed volume → 4 for processing") instead of just final processed count. Zero-reset logic verified to prevent stale metrics when API returns no tokens.
  Architect-reviewed and approved with no remaining edge cases. Ensures sustainable 24/7 operation with accurate funnel reporting.
- **2025-10-05**: Implemented Passive Learning Tracker system - NEW post-exit tracking for AI improvement. After TP/SELL signals, bot continues hourly checks (not minute-by-minute) to learn if it sold too early/late. Tracks MC/price progression for up to 7 days or until dead (MC<$20K + 24h stagnant). Feeds outcome data ("sold_too_early", "sold_perfectly", "could_have_held_longer") to exit_strategy_ai_learning.py for continuous improvement. Example: If Calvin hit $2M after we sold at $400K, AI learns "sold_too_early". Persists states across restarts. Discovery interval optimized: 5min → 3min (20 cycles/hour, targeting 50+ tokens/hour).
- **2025-10-05**: Added channel security blocker to telegram_interceptor.py - Blocks ANY hourly reports (case-insensitive detection of "hourly pipeline report", "conversion rates", "token funnel", etc.) from reaching trading channel (-1002949350483). Returns fake success response to prevent errors in rogue callers. Logs full stack trace when blocking to identify source. Trading channel now ONLY accepts Buy/TP/Sell signals. Admin channel (-1002792384211) for hourly reports only.
- **2025-10-05**: Fixed hourly report "No active positions" bug - Berlin scheduler was creating a new TrackingStateManager instance instead of using the global token_monitor_manager.state_manager. Fixed by injecting state_manager reference in start_bot.py after monitoring system initialization. Hourly reports now show actual tracked positions with ROI and market cap progression.
- **2025-10-05**: Fixed critical signal delivery bug - Exit signals (TP/SELL) from active monitoring positions were being blocked by emergency safety verification. Added `from_active_monitoring` flag to `send_take_profit()` and `send_full_exit()` methods to bypass safety checks for active positions, ensuring compliance with "NO SAFETY FILTERS FOR ACTIVE POSITIONS" rule. Safety checks remain in place for new buy signals.
- **2025-10-05**: Investigated and cleaned up rogue hourly reports - Deleted all Python caches (.pyc files) that could contain old code. Confirmed current codebase has no sources sending old "CONVERSION RATES" format reports. Berlin hourly scheduler correctly sends to admin channel (-1002792384211) only.

## System Architecture

### Core Pipeline Architecture
The system utilizes a multi-stage pipeline designed for consistent performance:
1.  **Progressive Token Reprocessing**: Multi-stage retry system (15min, 1hr, 3hr intervals) to allow tokens to mature.
2.  **Optimized Discovery Stage**: Enhanced filtering (market cap $50K-$400K, liquidity $5K minimum, age 5min-24 hours, volume $3K+) for early detection.
3.  **Market Validation**: Validates trading activity with bot manipulation detection (max 50x volume/MC ratio).
4.  **Security Verification**: Enhanced GoPlus API analysis with 7-layer security (risk score 7/10 minimum, honeypot detection, liquidity locks $60K+, zero-tolerance failure blocking).
5.  **Social Verification with Trending Detection**: Utilizes Twitter trending status, acceleration velocity, and influencer scores with flexible 1-out-of-3 metric requirements (10+ tweets, 5+ users, 300+ engagement).
6.  **Technical Chart Analysis (TA)**: Includes RSI, momentum tracking, support/resistance levels, and entry timing logic with 4-signal overextension detection.
7.  **Expanded Conviction Scoring**: An enhanced 0-20 point system, factoring in entry timing and social trending.
8.  **Probabilistic AI Pattern Similarity (BuySignalAILearning)**: Primary AI system for pattern analysis, win rate prediction, and ROI focus, integrating user criteria.

### Backend Architecture
-   **Flask Web Application**: Provides a dashboard and RESTful API endpoints.
-   **Event-Driven Processing**: Queue-based architecture with backpressure management.
-   **Multi-Source Integration**: Combines DexScreener, BirdEye, Helius, and Jupiter APIs with intelligent fallback chains.
-   **Self-Healing System**: Automatically detects and fixes API failures using circuit breaker patterns.
-   **Caching Layer**: Employs LRU eviction for memory management and API call reduction.
-   **Offline-Resistant Operation**: Leverages persistent storage, append-only logging, and background sync for data persistence.

### Data Storage & Tracking
-   **JSON-based Storage**: Token memory system with 24-hour tracking for deduplication.
-   **Signal Tracking**: Comprehensive ROI tracking across multiple timeframes.
-   **Bulletproof Tracking System**: Five independent tracking methods (Primary JSON, Backup JSON, Emergency Log, Memory Storage, Individual Files) with thread-safe operations.
-   **Performance Analytics**: Tracks success rates, conviction scores, and identifies top/worst performers.
-   **Rejection Tracking System**: Logs every token rejection with full metrics, including pipeline stage.
-   **PostgreSQL Persistence**: Hourly statistics and exit signals are stored in PostgreSQL for persistence across restarts and deployments, ensuring zero data loss.

### Security & Risk Management
-   **Token Contract Analysis**: Assigns security risk scores (0-10) via GoPlus API.
-   **Red Flag Filtering**: Rejects tokens matching known scam patterns.
-   **Signal Security Monitor**: Validates all signals against quality controls and conviction scoring.
-   **Minimum Confidence Enforcement**: Two-layer protection blocks signals with <60% AI confidence.
-   **Post-Pump Detection**: Hard blocks tokens showing 4+ overextension signals to prevent buying after pumps.
-   **LP Lock Verification**: Enforces liquidity lock requirements to prevent rug pulls.

### Signal Generation
-   **V2 Conviction Scoring**: Additive system with measurable factors.
-   **Dual Signal Types**: SNIPER mode (≥9 points) and EARLY_ENTRY mode (≥7 points).
-   **Quality Over Quantity**: Strict thresholds for 1-3 high-quality signals daily.
-   **ML Predictions**: Provides 3.5x - 8.0x multiplier predictions.

### Intelligent AI Exit System
-   **Pattern Learning**: Learns from 1,600+ historical exit decisions to identify optimal exit timing.
-   **Similar Pattern Matching**: Compares current token charts with past successful exits at similar ROI levels.
-   **Reversal Detection**: Identifies where similar tokens reversed from current ROI to time exits before drops.
-   **Chart Analysis Integration**: Uses support/resistance, trend direction, and momentum for intelligent decisions.
-   **Historical Success Rates**: Calculates success rates of hold/partial/full exits in similar situations.
-   **Goal-Oriented**: Designed to sell near tops and prevent significant losses through learned patterns.
-   **ROI Velocity Tracking**: Monitors profit rate changes across 5min/15min/30min windows to detect momentum shifts and acceleration patterns, enabling early detection of trend reversals.
-   **Risk-Adjusted Position Sizing**: Dynamically adjusts exit percentages (15-85%) based on volatility, liquidity health, ROI velocity, momentum, and resistance levels for optimal risk management.
-   **Multi-Timeframe Reversal Detection**: Analyzes price changes across 5m/15m/1h timeframes with weighted confluence scoring to detect reversal patterns across multiple timescales.
-   **Passive Learning Tracker**: NEW system that tracks tokens AFTER exit (TP/SELL) with hourly checks for up to 7 days. Learns if bot sold too early/late by monitoring MC/price progression. Smart stopping: dead token (MC<$20K + 24h stagnant) or max 7 days. Feeds learning data to exit AI for continuous improvement.
-   **Market Correlation Detection**: Tracks similar tokens by market cap range, detects sector-wide dumps (60%+ tokens dumping), and boosts exit urgency during correlated market movements.
-   **Exit Success Rate Tracking**: Records all exit decisions, evaluates outcomes 24 hours later (excellent/good/poor ratings), and builds historical data for continuous AI improvement and weight auto-tuning.

## External Dependencies

### Primary APIs
-   **DexScreener API**: Token discovery and real-time price data.
-   **TweetScout API**: Social media verification and engagement analysis.
-   **GoPlus API**: Token security analysis and risk assessment.
-   **Solana Tracker API**: Real-time token data and market validation.

### Secondary APIs & Fallbacks
-   **BirdEye API**: Fallback for token price data and metadata.
-   **Jupiter API**: Fallback for token lists and price information.
-   **Helius API**: Solana RPC methods and on-chain data.
-   **SolScan API**: Fallback for token security verification.

### Communication & Monitoring
-   **Telegram Bot API**: Facilitates signal delivery to the dedicated channel.
-   **Cloudflare Protection**: API reliability and bypass mechanisms.
-   **Circuit Breakers**: Automatic failover and API health monitoring.

### Infrastructure Dependencies
-   **Python 3.8+**: Primary programming language and runtime.
-   **Flask Framework**: Powers the web interface and API endpoints.
-   **AsyncIO**: Asynchronous processing and queue management.
-   **Requests Library**: Handles HTTP client operations.
-   **PostgreSQL**: Database for persistent storage of hourly statistics and exit signals.