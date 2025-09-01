# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot optimized for consistent 30% gains while minimizing losses over 50%. After comprehensive performance analysis showing 14.3% success rate with excessive rugs and losses, the system has been completely optimized with AI learning, enhanced filtering, and data-driven improvements. The bot now targets sustainable performance over high-risk chasing, employing historical pattern analysis, conviction score optimization, and advanced duplicate prevention to deliver reliable trading signals.

## User Preferences
Preferred communication style: Simple, everyday language.
Target performance: Consistent 30% gains, avoid losses over 50%.
Priority: Quality over quantity - sustainable performance over high-risk chasing.
Focus: Minimize rugs and major losses through data-driven optimization.

## System Architecture

### Core Pipeline Architecture (Optimized for Consistency)
The system utilizes an enhanced multi-stage pipeline optimized for consistent 30% gains:
1.  **Optimized Discovery Stage**: Enhanced filtering (market cap $150K-$400K, liquidity $60K-$300K, age 2-24 hours, volume $300K+) based on historical winner analysis. Winners averaged $300K MC and 12.6 hour age vs losers at $186K MC and 1.4 hours.
2.  **Market Validation**: Validates real trading activity with bot manipulation detection (max 3x volume/MC ratio).
3.  **Security Verification**: Enhanced GoPlus API analysis with higher safety thresholds for consistent performance.
4.  **Liquidity Lock Assessment**: Increased minimum thresholds to $60K+ based on rug prevention analysis.
5.  **Social Verification**: Balanced scoring (70-90 range) avoiding perfect scores that often indicate manipulation.
6.  **Conviction Score Optimization**: Banned scores 12-13 (0% historical win rate), focus on score 11 (37.5% win rate, +16.3% avg ROI).
7.  **Enhanced AI Learning Stage**: Active pattern matching with historical data, rejection tracking, and continuous learning from 28 historical signals for improved decision-making.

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