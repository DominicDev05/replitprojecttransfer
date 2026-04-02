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

### Core Pipeline Architecture (Apr 2026 Restructure)
The pipeline separates three concerns: QUALITY, SAFETY, and TIMING.

**Pipeline 0 — Security Layer** (pre-Stage-1):
-   Holder density analysis: expected holder ranges per MC, sybil/bot detection
-   Holder distribution check: top-10 concentration blocks (>60% block, >40% flag)
-   LIFETIME_PND with recovery clause (structure_score >= 60 allows past P&D tokens)
-   PND_VERTICAL_DUMPS: requires 3+ unrecovered dumps (was 2)
-   PND_CYCLE, PUMP_HISTORY_KILLER
-   Wallet cluster detection, mint/freeze authority checks
-   Pump.fun origin verification, LP lock verification

**Stage 1 — Momentum/Lifecycle**:
-   Token lifecycle classification (accumulation, breakout, distribution)
-   Live regime classifier (blocks distribution/dead rebound)
-   Blow-off detection with higher-lows and price-holds-70% exemptions

**Stage 2 — Structure/Pattern** (structure-score dominant):
-   Structure Score (0-100): higher_lows + trendline + resistance_touches + volume_trend + consolidation
-   Pass logic: structure_score >= 55 (independent pass) OR pattern_conf >= 45
-   Pattern scoring reweighted: 30/22/15/0 (was 25/18/12/0)
-   Structure Score catches early bullish setups BEFORE pattern confirmation

**Stage 3 — Entry Timing** (binary PASS/DEFER, no score influence):
-   Near resistance (<3%) → DEFER
-   Weak breakout (vol < 1.3x) → DEFER
-   Bad risk/reward (upside < 8% AND downside > 12%) → DEFER
-   PND recovery / blow-off flags → size_down (not score penalty)
-   No penalty system — clean binary gate

**Stage 4 — Final Decision** (re-enabled, STAGE4_BYPASS=False):
-   Simple rule: score >= 50 → SEND SIGNAL
-   Score tiers: STRONG_BUY (75+), BUY (60+), SPECULATIVE (50+)
-   Volume scoring: 30/22/12/5
-   Structure bonus: +15 (score>=60), +8 (score>=40)
-   Pressure contribution: 0.30x multiplier, cap 28
-   No penalty subtraction (Stage 3 is binary)

### Additional Features
-   **Ignition Engine**: Identifies tokens poised to pump using an "Ignition Score."
-   **AI Learning & Chart Analysis**: ChartAnalyzer with 25 sub-factors, BullishPatternDetector for chart patterns and pressure score.
-   **Regime Guard Authority Layer**: Top-level exit authority, enforcing 100% sells for defensive exits.
-   **Three-Layer Exit Architecture**: ROI Autopilot, Anticipatory Exit, Contextual Exit, Defensive Exit with Hybrid Stop-Loss.
-   **Hybrid Stop-Loss System**: 3-mode context-aware (Hard Stop, Behavior-Based, Structural Exits).
-   **Watchlist System**: Continuous token monitoring for setups developing over time.
-   **Conviction-Based Position Sizing**: Position size scales with conviction and holder distribution.
-   **Re-entry Cooldown**: Prevents re-entering recently closed tokens for a specified period.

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