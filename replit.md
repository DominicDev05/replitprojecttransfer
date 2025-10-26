# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot designed to achieve positive ROI with 100%+ upside potential while minimizing losses over 50%. It employs historical pattern analysis, conviction score optimization, and advanced duplicate prevention to deliver reliable trading signals. The system prioritizes sustainable performance over fixed percentage targets, combining AI learning, enhanced filtering, and data-driven improvements. Its business vision is to provide reliable, high-yield trading opportunities in the volatile memecoin market, leveraging AI to mitigate risks and maximize returns for users.

## Recent Changes (October 26, 2025)
**CRITICAL FIX: Database Persistence Integration**
- Added PostgreSQL database recording to all signal types (BUY, LEARNING, TP, SELL)
- Created `_record_signal_to_database()` and `_record_exit_to_database()` helper functions in unified_sender.py
- All signals now persist to SignalHistory and ExitSignal tables for durability and AI learning
- Verified with comprehensive integration tests (100% pass rate)
- Resolved issue where 56 signals were sent but 0 were recorded to database
- Database infrastructure tested and confirmed working perfectly

**SECURITY ENHANCEMENT: LP Lock Amount Verification**
- Added minimum LP lock amount check ($60,000 minimum) in graduated_security_scoring.py
- Prevents sophisticated rugs with tiny LP locks (e.g., $100) that pass boolean lock checks
- System now verifies actual locked USD amount from DexScreener data
- Locked but insufficient LP (< $60K) receives -3 risk score and is rejected
- Added null/None safety handling for liquidity values
- Closes critical security gap identified in user blueprint review

## User Preferences
Preferred communication style: Simple, everyday language.
Target performance: Positive ROI with 100%+ upside potential, avoid losses over 50%.
Priority: Quality over quantity - sustainable gains over fixed percentage targets.
Focus: Minimize rugs and major losses through data-driven optimization.

**CRITICAL USER RULES:**
- **Positions MUST always send TP/SELL signals before stopping monitoring** - No silent stops allowed
- **Buy Signal System LOCKED** - super_ai_engine.py, adaptive_conviction_system.py, buy_signal_ai_learning.py are working and should not be modified without explicit approval
- **NO SAFETY FILTERS FOR ACTIVE POSITIONS** - Once monitoring starts, decisions are ONLY Hold/Sell/TP based on AI + chart analysis. Safety filters are for pre-entry filtering only.

## System Architecture

### Core Pipeline Architecture
The system uses a multi-stage progressive token reprocessing pipeline including:
- **Optimized Discovery Stage**: Filters tokens based on market cap ($100K-$400K), liquidity ($5K min), age (5min-24 hours), and volume ($3K+).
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
- **Bulletproof Tracking System**: Five independent tracking methods with thread-safe operations.
- **PostgreSQL Durable Persistence**: Stores hourly statistics, Telegram audit logs, and exit signals for zero data loss.
- **Advanced Duplicate Prevention**: Atomic pre-send locking prevents race conditions in exit signals. Three-layer deduplication (global/content/process) with intelligent TTLs: 30s for exit signals (SELL/TP), 24h for buy signals. Automatic unmark on send failures enables immediate retry.

### Security & Risk Management
- **Token Contract Analysis**: GoPlus API assigns security risk scores.
- **Red Flag Filtering**: Rejects known scam patterns.
- **Signal Security Monitor**: Validates signals against quality controls and conviction scoring.
- **Minimum Confidence Enforcement**: Blocks signals with <60% AI confidence.
- **Post-Pump Detection**: Hard blocks tokens showing 4+ overextension signals.
- **LP Lock Verification**: Enforces liquidity lock requirements.
- **ATH Tracking & Anti-Dump System**: Tracks all-time high and triggers phased exits to protect profits.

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