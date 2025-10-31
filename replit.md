# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot focused on the memecoin market. Its primary goal is to achieve positive ROI with high upside potential while minimizing significant losses. The system uses AI learning, historical pattern analysis, and advanced filtering to provide reliable trading signals, aiming for sustainable performance and risk mitigation through data-driven optimization.

## Recent Changes
**Oct 31, 2025 - Exit Signal Classification Fix**
- Fixed critical bug where all exit signals were classified as "SELL" regardless of profitability
- Profitable exits (ROI > 0) now correctly classified as "TAKE_PROFIT"
- Loss exits (ROI ≤ 0) correctly classified as "SELL"
- This fix enables proper database persistence and AI learning from profitable exits
- Passive learning tracker can now properly start after TAKE_PROFIT signals
- Files affected: unified_sender.py, token_monitoring_manager.py
- Division by zero protection added to dexscreener_data_verifier.py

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
- **Multi-Source Integration**: Combines various APIs with intelligent fallback mechanisms.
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
- **Rug Pull Detection**: Real-time liquidity monitoring with 3-strike confirmation system.
- **Division-by-Zero Protection**: Guards against zero-value comparisons in data verification (Oct 31, 2025 fix).

### Signal Generation
- **V2 Conviction Scoring**: Additive system with measurable factors.
- **Dual Signal Types**: SNIPER (≥9 points) and EARLY_ENTRY (≥7 points).
- **Quality Over Quantity**: Strict thresholds for 1-3 high-quality signals daily.
- **ML Predictions**: Provides 3.5x - 8.0x multiplier predictions.
- **4-Tier Take-Profit System**: TP_1, TP_2, TP_3, TP_4 with monitoring stopping after 3 TPs or 1 SELL signal.

### Intelligent AI Exit System
- **Pattern Learning**: Learns from 1,600+ historical exit decisions.
- **Continuation vs Exhaustion Scoring**: Dynamic scoring based on market conditions, not hardcoded ROI thresholds.
- **Passive Learning Integration**: Loads post-exit outcomes to determine if past exits were too early/late, feeding into future decisions.
- **Adaptive Check Intervals**: Fast 15min checks for first 6 hours or active tokens, slower 30-60min for stabilized tokens.
- **Momentum Confirmation**: Avoids exiting during strong pumps (momentum >0.8, trend >0.7).
- **Reversal Detection**: Multi-timeframe reversal analysis across 5m/15m/1h windows.
- **Chart Analysis Integration**: Uses support/resistance, trend, and momentum.
- **ROI Velocity Tracking**: Monitors profit rate changes across multiple time windows.
- **Risk-Adjusted Position Sizing**: Dynamically adjusts exit percentages (15-85%) based on volatility, liquidity, ROI velocity, momentum, and resistance levels.
- **Passive Learning Tracker**: Tracks tokens after exit for up to 7 days with resilient delisting detection.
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