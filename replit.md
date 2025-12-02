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

### Signal Generation & Exit System
Signals are generated using a V2 Conviction Scoring system (SNIPER ≥9 points, EARLY_ENTRY ≥7 points), targeting ~10 signals daily. AI confidence tiers are BUY (≥65% confidence, ≥9 conviction), LEARNING (50-64% confidence), and Rejected (<50% confidence). ML predictions provide 3.5x - 8.0x multiplier predictions, supported by a 4-tier take-profit system. An Intelligent AI Exit System employs a 5-stage profit-taking pipeline with a Smart Exit AI and Chart-Aware HOLD Boosts, Near-Entry Protection, dynamic Continuation vs Exhaustion Scoring, passive learning, adaptive check intervals, momentum confirmation, multi-timeframe reversal detection, and market correlation detection. It incorporates an Adaptive Danger Index (evaluating Velocity, Support, Reversal, Liquidity, Volume, Social, and Risk Danger) and a Micro-Exhaustion Detector for precise entry timing.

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