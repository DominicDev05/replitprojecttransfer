# Solana Memecoin Discovery System

## Overview

The Solana Memecoin Discovery System is a sophisticated cryptocurrency trading bot designed to autonomously discover, analyze, and generate trading signals for new memecoin tokens on the Solana blockchain. The system employs a hybrid multi-source architecture with advanced filtering mechanisms, security verification, social media analysis, and conviction-based signal generation. The platform operates continuously, processing hundreds of tokens through a rigorous 6-stage verification pipeline that maintains a 95%+ rejection rate to ensure only the highest-quality signals are generated.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Core Pipeline Architecture
The system implements a multi-stage token discovery and verification pipeline:

1. **Discovery Stage**: Finds tokens using DexScreener API with server-side filtering for market cap ($50K-$10M), liquidity ($50K-$300K), 24h volume ($500K+), and age (<48 hours)
2. **Market Validation**: Validates real trading activity and applies strict market criteria
3. **Security Verification**: Analyzes token contracts for risks using GoPlus API integration with fallback mechanisms
4. **Liquidity Lock Assessment**: Verifies liquidity security through lock percentages and burn rates
5. **Social Verification**: Evaluates social media presence via TweetScout API integration
6. **Decision Making**: Generates conviction scores (0-12 points) using weighted algorithms

### Backend Architecture
- **Flask Web Application**: Provides dashboard interface and RESTful API endpoints
- **Event-Driven Processing**: Uses queue-based architecture with backpressure management
- **Multi-Source Integration**: Combines DexScreener, BirdEye, Helius, and Jupiter APIs with intelligent fallback chains
- **Self-Healing System**: Automatically detects and fixes API failures with circuit breaker patterns
- **Caching Layer**: LRU eviction for memory management and API call reduction

### Data Storage
- **JSON-based Storage**: Token memory system with 24-hour tracking to prevent duplicates
- **Signal Tracking**: Comprehensive ROI tracking with multiple timeframes (10m, 30m, 1h, 24h)
- **Performance Analytics**: Success rates, conviction scores, and top/worst performer identification

### Security & Risk Management
- **Token Contract Analysis**: Security risk scoring (0-10 scale) using GoPlus API
- **Honeypot Detection**: Identifies contracts preventing token sales
- **Top Holder Analysis**: Evaluates token distribution and concentration
- **Red Flag Filtering**: Automatic rejection of tokens matching scam patterns

### Signal Generation System
- **V2 Conviction Scoring**: Additive scoring system with 7 measurable factors
- **Dual Signal Types**: SNIPER mode (≥11 points) and EARLY_ENTRY mode (≥9 points)
- **Quality Over Quantity**: Strict thresholds ensuring 1-3 high-quality signals daily
- **ML Predictions**: 3.5x - 8.0x multiplier predictions for signal confidence

## External Dependencies

### Primary APIs
- **DexScreener API**: Primary token discovery and price data source
- **TweetScout API**: Social media verification and engagement analysis
- **GoPlus API**: Token security analysis and risk assessment
- **Solana Tracker API**: Real-time token data and market validation

### Secondary APIs & Fallbacks
- **BirdEye API**: Token price data and metadata (fallback)
- **Jupiter API**: Token list and price information (fallback)
- **Helius API**: Solana RPC methods and on-chain data
- **SolScan API**: Token security verification (fallback)

### Communication & Monitoring
- **Telegram Bot API**: Signal delivery to @coincatcheraibot channel
- **Cloudflare Protection**: Bypass mechanisms for API reliability
- **Circuit Breakers**: Automatic failover and API health monitoring

### Infrastructure Dependencies
- **Python 3.8+**: Core runtime environment
- **Flask Framework**: Web interface and API endpoints
- **AsyncIO**: Asynchronous processing and queue management
- **Requests Library**: HTTP client with session pooling and retry logic