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

### AI Decision Agent
The system primarily utilizes a GPT-4o-mini AI Decision Agent for entry decisions, featuring a sophisticated decision matrix for BUY/WAIT/SKIP signals, dynamic position sizing, and a TP Mode System (SCALP/SWING/RUNNER) assigned at entry. Anti-anchoring mechanisms and multi-timeframe rules enhance decision quality.

### Entry Systems
- **Continuation Entry System**: An optional third entry type for confirmed continuation patterns (Breakout Retest, HH/HL Pullback, Consolidation/Flag) with mandatory uptrend filtering and tiered risk controls.
- **Entry Validation System**: Hard rules that override AI BUY decisions to SKIP based on market conditions like downtrends, proximity to resistance, being extended from support, mid-range positioning, or unfavorable risk/reward ratios.
- **WAIT→BUY Upgrade System**: A backend override that converts AI WAIT decisions to BUY if specific quality and trend thresholds are met, with position sizing adjusted based on conviction.

### Mode-Aware Systems
- **System Mode Classifier**: Independently validates and can override the AI's suggested `tp_mode` (SCALP/SWING/RUNNER) based on market conditions, potentially upgrading to RUNNER or downgrading to SCALP.
- **Mode-Aware Exit Architecture**: Exit strategies (Peak Profit Protection, Hard Trailing Floor) use mode-specific thresholds, allowing wider tolerance for RUNNERs and tighter for SCALPs.

### Security and Risk Management
- **Security Cluster Redesign**: Replaced a complex 6-check system with a streamlined 2-check system based on real mint supply and excluding bonding-curve PDAs and AMM pools. This includes checks for holder concentration (top1<15%, top5<25%, top10<40%) and merged clusters with significant supply control.
- **Sybil Shape Detection**: Incorporates a sybil grid detection mechanism to identify suspicious wallet clusters.
- **Security Gate Calibration**: Adjustments to holder-density blocks (requiring high density AND low average hold size) and increased `max_top_holder_pct` threshold to accommodate pre-graduation Pump.fun bonding curve PDAs.
- **Legacy Pipeline (fallback)**: When the AI agent is not in use, a rule-based pipeline focuses on security (advanced cluster detection, holder density, Bubblemaps integration), momentum/lifecycle, structure/pattern evaluation, and entry timing.

### Core Components and Features
- **Ignition Engine**: Identifies tokens with high pump potential.
- **AI Learning & Chart Analysis**: Utilizes a ChartAnalyzer with multiple sub-factors and a BullishPatternDetector.
- **Regime Guard Authority Layer**: Provides top-level exit authority.
- **Three-Layer Exit Architecture**: Incorporates ROI Autopilot, Anticipatory Exit, Momentum Decay Exit, Contextual Exit, and a Hybrid Stop-Loss System with dynamic stops.
- **Trade Filter / Minimum Edge Check**: A post-AI BUY gate for blocking conflicting signals or marginal setups.
- **Watchlist System**: Continuously monitors tokens.
- **Conviction-Based Position Sizing**: Adjusts position size based on conviction.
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