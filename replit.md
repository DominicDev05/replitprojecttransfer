# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot designed to discover, analyze, and generate trading signals for new memecoin tokens on the Solana blockchain. It employs a hybrid multi-source architecture with advanced filtering, security verification, social media analysis, and conviction-based signal generation. The system processes hundreds of tokens through a rigorous 6-stage verification pipeline, maintaining a high rejection rate to ensure quality signals. Its purpose is to discover high-potential tokens early, operating 24/7 to capitalize on rapid growth opportunities.

## User Preferences
Preferred communication style: Simple, everyday language.

## System Architecture

### Core Pipeline Architecture
The system utilizes a multi-stage token discovery and verification pipeline:
1.  **Discovery Stage**: Identifies tokens using DexScreener API with server-side filtering (market cap $50K-$10M, liquidity $50K-$300K, 24h volume $500K+, age <48 hours). It employs a multi-strategy discovery system (high volume, newest tokens, small market caps, deep search) and increased depth (150 tokens per cycle).
2.  **Market Validation**: Validates real trading activity and applies strict market criteria.
3.  **Security Verification**: Analyzes token contracts for risks using GoPlus API with fallback mechanisms. Includes honeypot detection and top holder analysis.
4.  **Liquidity Lock Assessment**: Verifies liquidity security via lock percentages and burn rates.
5.  **Social Verification**: Evaluates social media presence via TweetScout API.
6.  **Decision Making**: Generates conviction scores (0-12 points) using weighted algorithms.
7.  **AI Final Analysis Stage**: Applies technical chart analysis, historical pattern matching, and AI decision-making (7.0+ acceptance threshold) before signal delivery.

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