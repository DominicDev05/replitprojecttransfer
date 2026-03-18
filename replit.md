# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot designed for Pump.fun tokens. Its primary goal is to achieve significant positive ROI and minimize losses by leveraging AI-driven analysis, historical pattern recognition, and advanced filtering. The system focuses on identifying reliable trading signals, particularly for tokens with verified locked liquidity to mitigate rug pull risks. It aims to be a leading autonomous trading solution in the Pump.fun ecosystem, capitalizing on early-stage opportunities with robust risk management and sustained profitability.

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

Key features include:
-   **Smart Entry Gates**: Pre-SuperAI filtering based on ATH, volume, and price action. Includes Anti-Falling-Knife Architecture and specific defer gates for holder data unavailability, absence of bullish patterns, and near-resistance conditions for low-conviction entries.
-   **Ignition Engine**: Identifies tokens poised to pump using an "Ignition Score."
-   **Age Zone System & DEDE**: Categorizes tokens by age and defers entry decisions for tokens deemed `TOO_EARLY` or `WAITING_FOR_EXPANSION`.
-   **Dead Token Filter & Pump History Killer**: Blocks unsuitable tokens based on past performance.
-   **Holder Analysis & Contextual Distribution Detection**: Identifies and blocks suspicious token allocations.
-   **AI Learning & Chart Analysis**: Utilizes ChartAnalyzer for technical indicators with 25 sub-factors for AI learning and a new `BullishPatternDetector` module for identifying various chart patterns and calculating a pressure score.
-   **Security & Risk Management**: Multi-layer security for rug protection, red flag filtering, LP lock verification, and real-time rug pull detection. This includes `ATH Spike Top Guard` and `Post-Pump Dump Gate` to prevent entries into volatile or declining assets.
-   **Regime Guard Authority Layer**: Top-level exit authority, enforcing 100% sells for defensive exits.
-   **Structure Priority System**: Dynamically weights trendline versus support signals.
-   **Projected Structure Detector**: Detects and projects bearish trendlines to defer entries.
-   **Three-Layer Exit Architecture**: Incorporates ROI Autopilot, Anticipatory Exit, Contextual Exit, and a Defensive Exit with a Hybrid Stop-Loss System. Features `Dynamic TP Allocation` based on momentum scores, a `5-TP Ladder with tp_fires_count Guard`, and `1-Touch Trendline Memory`.
-   **Hybrid Stop-Loss System**: 3-mode context-aware system (Hard Stop, Behavior-Based Exits, Structural Exits).
-   **FAILSAFE Redesign**: Mode-aware FAILSAFE with cooldowns and adjusted thresholds.
-   **Kill-Switch Enhancements**: Expanded thresholds and enforced 100% sells, with a refined trendline check.
-   **Performance Optimization**: ATR-adaptive S/R validation, graduated conviction penalty, dominant structure scanning, softened trendline retest logic, and structure-governed TP system.
-   **Watchlist System**: Continuous token monitoring for setups developing over time.
-   **Entry Quality & Gate Overhaul**: Includes fixes for trendline-aware range gates, per-gate rejection counters, and weighted penalty scoring. `Zero-Bullish-Signal Entry DEFER` prevents entries without directional reasons.
-   **Advanced Exit Logic**: Pullback-aware TPs, absolute runner protection, post-entry P&D reclassification, and profit-taking improvements including `Consolidation Detection` and `ZOO-Guard`.
-   **Conviction-Based Position Sizing**: Position size scales with conviction and holder distribution.
-   **Re-entry Cooldown**: Prevents re-entering recently closed tokens for a specified period.
-   **4-Stage Dual-Path Entry Pipeline**: A score-based confidence pipeline replacing a simple pass/fail model, categorizing entries as STRONG_BUY, BUY, or SPECULATIVE based on momentum, structure, patterns, and contextual penalties.

### UI/UX
A Flask-based web interface manages API endpoints and signal messaging, with extensive polish for clearer user communication.

### Backend and Infrastructure
The system uses Flask with an event-driven, queue-based architecture. It incorporates self-healing design, API failure detection, circuit breakers, auto-restarts, and caching. PostgreSQL is used for data storage.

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