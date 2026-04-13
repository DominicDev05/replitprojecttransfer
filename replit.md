# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot designed for Pump.fun tokens. Its primary goal is to achieve significant positive ROI and minimize losses through AI-driven analysis, historical pattern recognition, and advanced filtering. The system focuses on identifying reliable trading signals, particularly for tokens with verified locked liquidity to mitigate rug pull risks. It aims to be a leading autonomous trading solution in the Pump.fun ecosystem, capitalizing on early-stage opportunities with robust risk management and sustained profitability.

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

### GPT-4o-mini AI Decision Agent
The system primarily utilizes a GPT-4o-mini AI Decision Agent for entry decisions, replacing a rule-based entry pipeline. This agent integrates with various modules for data collection, decision logging, and queue management. It includes a sophisticated decision matrix for BUY/WAIT/SKIP signals, dynamic position sizing, and a TP Mode System (SCALP/SWING/RUNNER) assigned at entry. Anti-anchoring mechanisms and multi-timeframe rules enhance decision quality.

### Legacy Pipeline Architecture (bypassed when `USE_AI_AGENT=true`)
The legacy pipeline, active when the AI agent is not in use, focuses on QUALITY, SAFETY, and TIMING.
- **Security Layer**: Features advanced cluster detection, Pump.fun origin checks, multi-layer holder density analysis, holder concentration checks, and Bubblemaps cluster integration. It also includes comprehensive wallet cluster detection, coordinated buy detection, and mint/freeze authority checks.
- **Momentum/Lifecycle**: Classifies token lifecycle and blocks distribution/dead rebound stages.
- **Structure/Pattern**: Evaluates token structure (e.g., higher lows, trendlines) using a Structure Score.
- **Entry Timing**: Filters out entries with unfavorable risk/reward ratios or weak breakouts.
- **Final Decision**: Based on a cumulative score threshold.

### Additional Features
- **Ignition Engine**: Identifies tokens with high pump potential.
- **AI Learning & Chart Analysis**: Utilizes a ChartAnalyzer with multiple sub-factors and a BullishPatternDetector.
- **Regime Guard Authority Layer**: Provides top-level exit authority.
- **Three-Layer Exit Architecture**: Incorporates ROI Autopilot, Anticipatory Exit, Momentum Decay Exit, Contextual Exit, and a Hybrid Stop-Loss System. Specific exits include Stagnation Exit, Breakout Failure Exit, Progressive Time Pressure, and dynamic stops for RUNNER mode.
- **Trade Filter / Minimum Edge Check**: A post-AI BUY gate that blocks conflicting signals or marginal setups.
- **Watchlist System**: Continuously monitors tokens for developing setups.
- **Conviction-Based Position Sizing**: Adjusts position size based on conviction and holder distribution.
- **Re-entry Cooldown**: Prevents immediate re-entry into recently closed tokens.

### UI/UX
A Flask-based web interface provides API endpoints and handles signal messaging.

### Backend and Infrastructure
The system uses Flask with an event-driven, queue-based architecture, featuring self-healing design, API failure detection, circuit breakers, auto-restarts, and caching. PostgreSQL is used for persistent data storage.

## External Dependencies

### Primary APIs
-   **OpenAI API**: GPT-4o-mini for AI entry decisions.
-   **DexScreener API**: Token discovery, real-time price, liquidity lock verification.
-   **TweetScout API**: Social media verification.
-   **GoPlus API**: Token security analysis.
-   **Solana Tracker API**: Real-time token data.
-   **RugCheck API**: LP verification.
-   **DexPaprika API**: OHLCV candle data.

### Secondary APIs & Fallbacks
-   **BirdEye API**: Fallback for OHLCV data.
-   **Jupiter API**: Fallback for token lists and price.
-   **Helius API**: Solana RPC methods and on-chain data.
-   **SolScan API**: Fallback for token security verification.

### Communication & Monitoring
-   **Telegram Bot API**: Signal delivery.
-   **Cloudflare Protection**: API reliability.

### Infrastructure Dependencies
-   **Python 3.8+**: Programming language.
-   **Flask Framework**: Web interface and API endpoints.
-   **AsyncIO**: Asynchronous processing.
-   **Requests Library**: HTTP client operations.
-   **PostgreSQL**: Persistent data storage.
-   **OpenAI Python SDK**: For GPT-4o-mini integration.