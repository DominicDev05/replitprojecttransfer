# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot designed for Pump.fun tokens. Its primary goal is to achieve significant positive ROI and minimize losses through AI-driven analysis, historical pattern recognition, and advanced filtering. The system focuses on identifying reliable trading signals, particularly for tokens with verified locked liquidity to mitigate rug pull risks. It aims to become a leading autonomous trading solution in the Pump.fun ecosystem by leveraging early-stage opportunities with robust risk management and sustained profitability.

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

### Core Pipeline and Features
The system employs a multi-stage pipeline for token discovery, filtering, and analysis, culminating in an AI consensus system with rejection learning. All signals are classified as BUY or REJECT, with BUY signals requiring high AI confidence, conviction, and passage through pattern and safety gates, always utilizing a LayeredExitSystem with failsafe protection.

**Key Features:**
-   **Smart Entry Gates**: Pre-SuperAI filtering based on ATH, volume, and price action (RSI, Wyckoff-Lite, continuation probability).
-   **Ignition Engine**: Identifies tokens poised to pump using an "Ignition Score" (Energy, Breakout, Freshness, Supply).
-   **Age Zone System & DEDE**: Categorizes tokens by age and defers entry decisions for `TOO_EARLY` or `WAITING_FOR_EXPANSION` tokens, requiring a 5-Signal Scoring System for re-evaluation.
-   **Dead Token Filter & Pump History Killer**: Blocks unsuitable tokens based on past performance.
-   **Holder Analysis & Contextual Distribution Detection**: Identifies and blocks suspicious token allocations and entries during dump phases.
-   **AI Learning & Chart Analysis**: Utilizes ChartAnalyzer for technical indicators (support/resistance, Fibonacci, diagonal trendlines) with 25 sub-factors for AI learning.
-   **Security & Risk Management**: Multi-layer security for rug protection, red flag filtering, LP lock verification, and real-time rug pull detection.
-   **Regime Guard Authority Layer**: Top-level exit authority, enforcing 100% sells for defensive exits and includes TP cooldowns.
-   **Structure Priority System**: Dynamically weights trendline versus support signals.
-   **Projected Structure Detector**: Detects and projects bearish trendlines to defer entries.
-   **Binary Exit System**: Defensive/danger exits are binary (HOLD or SELL 100%); partial profit skimming (TP1) is allowed.
-   **Three-Layer Exit Architecture**: ROI Autopilot, Anticipatory Exit, Contextual Exit, culminating in a Defensive Exit with a Hybrid Stop-Loss System.
-   **Hybrid Stop-Loss System**: 3-mode context-aware system (Hard Stop, Behavior-Based Exits, Structural Exits).
-   **FAILSAFE Redesign**: Mode-aware FAILSAFE with cooldowns and adjusted thresholds.
-   **Kill-Switch Enhancements**: Expanded thresholds and enforced 100% sells.
-   **Performance Optimization**: ATR-adaptive S/R validation, graduated conviction penalty near resistance, dominant structure scanning, softened trendline retest logic, and structure-governed TP system.
-   **Watchlist System**: Continuous token monitoring for setups developing over time, with a two-stage analysis (lightweight scan then full analysis).
-   **Entry Quality & Gate Overhaul**: Fixes for trendline-aware range gates, per-gate rejection counters, Wyckoff/Continuation API failure pass-through, linear regression for macro trend, weighted penalty scoring, and penalty decay for deferred rechecks.
-   **Analysis Improvements**: Support strength scoring, adaptive peak profit protection, bearish trendline deferral, trend disagreement filter, continuous TP monitoring until 100% sold, and robust runner core completion with momentum collapse detection.
-   **Advanced Exit Logic**: Pullback-aware TPs, absolute runner protection, distance-to-support exit tolerance, and post-entry P&D reclassification.
-   **Anti-Falling-Knife Architecture**: Prevents entries during sustained downtrends.
-   **Conviction-Based Position Sizing**: Position size scales with conviction and holder distribution.

### UI/UX
A Flask-based web interface manages API endpoints.

### Backend and Infrastructure
The system uses Flask with an event-driven, queue-based architecture, incorporating self-healing design, API failure detection, circuit breakers, auto-restarts, and caching. PostgreSQL is used for data storage.

## External Dependencies

### Primary APIs
-   **DexScreener API**: Token discovery, real-time price, liquidity lock verification.
-   **TweetScout API**: Social media verification and engagement.
-   **GoPlus API**: Token security analysis.
-   **Solana Tracker API**: Real-time token data and market validation.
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