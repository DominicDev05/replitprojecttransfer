# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot focused on Pump.fun tokens. Its primary goal is to achieve significant positive ROI and minimize losses by leveraging AI, historical pattern analysis, and advanced filtering. The system prioritizes identifying reliable trading signals, especially for tokens with verified locked liquidity to mitigate rug pull risks. It aims to be a leading autonomous trading solution in the Pump.fun ecosystem, capitalizing on early-stage opportunities through robust risk management and sustained profitability.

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
The system utilizes a multi-stage pipeline for token discovery, filtering, liquidity lock verification, social assessment, technical chart analysis, expanded conviction scoring, probabilistic AI pattern similarity, and an AI consensus system with rejection learning.

**Unified Signal System**: All signals are classified as BUY or REJECT. BUY signals require high AI confidence, conviction, and passage through pattern and safety gates, and always use a LayeredExitSystem with failsafe protection. REJECT signals occur if thresholds are not met or any gate fails.

**Smart Entry Gates**: A pre-SuperAI filtering system prevents entries into tokens exhibiting high ATH, lacking minimum volume, or displaying unfavorable price action. This includes checks for RSI overbought conditions, Wyckoff-Lite accumulation/distribution, continuation probability, and distribution phase detection, blocking tokens without proper structure.

**Ignition Engine**: This system focuses on identifying tokens poised to pump, based on an "Ignition Score" (0-100). The score comprises Energy (volume, buyer pressure), Breakout (price action), Freshness (age, prior pumps), and Supply (holder distribution). Scores determine entry modes (MODE_C for high scores ≥70, MODE_B for scores ≥45). A "NEGATIVE OVERRIDE" blocks vertical pumps without a base.

**🔥 Signal Starvation Fix (Jan 20, 2026)**: Comprehensive expert-recommended fixes to increase signal volume from ~1-2/day to 10-15/day:
- **Expansion Trigger → WAITING State**: Tokens without expansion trigger now enter WAITING_FOR_EXPANSION state instead of being rejected. They are re-evaluated every 60 seconds for up to 10 minutes.
- **Ignition Score Threshold Lowered**: 55→45 for MODE_B acceptance. Low scores (<45) now apply SIZE_DOWN penalty (0.25x position) instead of hard rejection.
- **Dead Rebound Window Reduced**: 180min→120min to reduce overblocking of recovering tokens.
- **ATH Proximity Context-Based**: Only blocks if near ATH AND volume decreasing AND no expansion trigger. Tokens near ATH with healthy volume pass.
- **NO_DATA Fail-Open for New Tokens**: RSI/Wyckoff/Continuation gates pass with warning for tokens <60min old instead of hard blocking.
- **SIZE_DOWN Propagation**: Full end-to-end propagation of SIZE_DOWN mode from entry_gates through unified_sender with logging for validation. Expansion timeout also applies SIZE_DOWN penalty.

**Age Zone System**: Tokens are categorized into age zones (TOO_EARLY, EARLY_ZONE, CORE_ZONE, MATURE_ZONE, LATE_ZONE) with specific rules for each.
**Defer Queue System**: Extended to handle both TOO_EARLY tokens and WAITING_FOR_EXPANSION tokens. Re-evaluates deferred tokens periodically.
**Dead Token Filter**: Blocks old tokens that never achieved significant price appreciation.
**Pump History Killer**: Hard blocks tokens with past extreme pump-and-dump cycles.
**Lifetime P&D Gate (Gate 0.1)**: Added Jan 20, 2026 - Scans full token lifetime history (via DexPaprika 1h candles) to detect 180%+ pump followed by 60%+ dump patterns. Uses rolling scan algorithm: for each candle as potential peak, checks pump from rolling min to peak, then verifies a 60%+ drawdown occurred AFTER the peak. Blocks repeat P&D tokens that slipped through the 4-hour lookback window. Passes new tokens (<30min). **Updated Jan 21, 2026**: API errors now FAIL-CLOSED for tokens >30min old (with SIZE_DOWN penalty) - prevents FLOW-style bypasses where API failure caused false pass.

**Critical Entry Gate Fixes**: Enhanced gates to block tokens with recent rapid pumps or historical pump-and-dump patterns, and tightened speed thresholds. Gates operate in a "fail-closed" mode for missing data, especially for older tokens.

**Holder Analysis**: Updated thresholds for classifying holder distribution types (Natural, Early Team, Coordinated, Rug) to identify and block suspicious allocations. LP addresses are excluded, and API failures result in hard blocks.

**Contextual Distribution Detection**: Blocks entries during dump phases, requiring multiple bearish signals to avoid false positives.
**Pump Speed and Base Formation**: Blocks tokens with excessively fast pumps or lacking proper base formation.

**AI Learning & Chart Analysis**: Utilizes a ChartAnalyzer for support/resistance and Fibonacci levels, storing structured data for AI learning with 25 sub-factors. Diagonal trendline analysis is used for trend detection.

**Security & Risk Management**: A multi-layer security gate provides rug protection, red flag filtering, LP lock verification, and real-time rug pull detection, including Pump.fun origin and DEX-aware checks.

**Three-Layer Exit Architecture**:
- **Layer 0 - ROI Autopilot**: Automated profit-taking at defined ROI thresholds (e.g., +30%, +50%, +75%, +120%, +180%).
- **Layer 1 - Anticipatory Exit**: Activated at lower ROI thresholds with relaxed signal requirements for early profit-taking.
- **Layer 2 - Contextual Exit**: Triggers profit-taking based on market conditions, e.g., resistance hit with declining volume.
- **Layer 3 - Defensive Exit**: Employs a Hybrid Stop-Loss System.

**Hybrid Stop-Loss System**: A 3-mode context-aware system:
- **MODE A (HARD STOP)**: -15% hard stop for objectively weak tokens (e.g., failed continuation, high cluster risk, dying volume).
- **MODE B (SOFT STOP with COOLDOWN)**: For healthy but volatile tokens, a cooldown period at -15% before an exit at -22%, allowing for recovery. Enhanced with volatility-aware exits including support reclaim detection, single volatility reset, and requiring two consecutive higher-low breaks.
- **MODE C (STRUCTURAL EXITS)**: For "runner" tokens (high ignition or ROI), exits are based on structural cues rather than arbitrary percentages, including safety skims, higher-low breaks, volume collapse, and drawdown protection from local highs, with specific rules for expansion (C1) and distribution risk (C2) phases. No fixed percentage stops apply here.

**🔧 FAILSAFE Redesign (Jan 21, 2026)**: Critical fix for premature exit problem causing missed 80-100%+ gains.
- **Problem**: Old -15% FAILSAFE fired immediately (5-23min hold times) before MODE logic could evaluate, causing 100% of exits via FAILSAFE instead of intelligent MODE_A/B/C decisions.
- **Solution**: Mode-aware FAILSAFE with 45-min cooldown
  - **45-min cooldown**: No FAILSAFE can fire before 45 minutes - memecoins need breathing room for volatility
  - **MODE-before-FAILSAFE guard**: `mode_evaluated_this_tick` flag ensures LayeredExitSystem always gets first right of refusal
  - **Mode-aware thresholds (post-cooldown)**: MODE_A: -25%, MODE_B: -35%, MODE_C: -45%
  - **Absolute disaster stop**: -65% always fires regardless of mode (rugs/exploits protection)
- **Expected results**: Average hold time increases from ~15min to 45-120min, FAILSAFE exits drop from 100% to <10%, MODE logic finally appears in logs
- **Logging improvements**: FAILSAFE_SKIPPED (in cooldown), FAILSAFE_MONITORING (watching), FAILSAFE_TRIGGERED (disaster), plus max_drawdown_from_entry and max_drawdown_from_peak in all exit logs

**🔧 Critical Fixes (Jan 22, 2026)**:
- **KILL-SWITCH SELL Handler**: Added missing `action_type='sell'` handler in monitoring loop. Previously, SUPPORT BREAK KILL-SWITCH decisions were silently ignored because only 'hold', 'partial', 'full', 'trail_adjust' were handled. Now 'sell' triggers `_send_sell_signal()` and stops monitoring.
- **Defer Queue Bypass Fix**: Tokens already in the WAITING_FOR_EXPANSION queue are now skipped during fresh discovery processing. This prevents tokens from being re-discovered and having their `first_discovered` timestamp reset (which caused "waited 0.0min" loops).
- **Enhanced Defer Queue Logging**: Added `DEFER_QUEUE_SKIP`, `DEFER_QUEUED`, `DEFER_UPDATED` log patterns for debugging queue behavior.
- **Early Deduplication (Jan 22, 2026)**: Tokens are now checked for duplicates BEFORE entering the pipeline (volume/security/social gates). Previously, dedup happened AFTER security, causing same token to be counted multiple times in funnel metrics. Now tokens that were already signaled/monitored are blocked immediately with `EARLY_DEDUP` log.
- **Real Candle Trend Detection (Jan 22, 2026)**: Chart analyzer now fetches 60+ real 1-minute candles from DexPaprika for trend detection (via new `calculate_trend_indicators_from_candles()` method). Previously used only 4-5 synthetic data points from DexScreener percentage changes, causing inaccurate trend detection. Falls back to old method if candles unavailable.

**🔥 Regime Alignment Fixes (Jan 22, 2026)** - Expert-recommended changes to restore signal flow in cold markets:
- **DEAD_TOKEN Threshold Lowered**: 35% → 20% (and 10% in starvation mode). Early winners often show only 20-25% before real ignition. Tokens with +20% lifetime gain now pass.
- **RSI_OVERBOUGHT → SOFT PASS**: RSI > 80 no longer hard-blocks. Instead applies SIZE_DOWN 0.5x (RSI 80-90) or 0.25x (RSI > 90). Memecoins naturally spike RSI during ignition.
- **EXPANSION_TRIGGER → SIZE_DOWN**: Tokens without expansion trigger now proceed to AI with SIZE_DOWN 0.25x instead of waiting forever in defer queue. Expansion is a timing signal, not a truth signal.
- **AI Starvation Safety Valve**: Auto-detects when social_passed ≥ 50/hour but ai_analyzed < 5/hour. Automatically relaxes DEAD_TOKEN threshold to 10% to prevent AI blindness.

**Post-Entry P&D Reclassification**: A kill switch in the initial monitoring phase to identify and exit or downgrade tokens that appear valid but are in a second-cycle pump-and-dump.

**Conviction-Based Position Sizing**: Position size scales with the conviction level and holder distribution type, with higher conviction and healthier distribution leading to larger allocations. MODE_C tokens receive a minimum allocation floor.

**Unified Decision Logging**: All system decisions (PASS, BLOCK, TP, SL, FORCE) are logged with specific stages (DISCOVERY, SECURITY, CLUSTER, ENTRY_GATE, MONITORING, EXIT) and reasons for debugging.

**Trade Outcome Aggregation (Jan 17, 2026)**: Enhanced exit logging for performance analysis:
- **stop_mode**: MODE_A_HARD, MODE_B_SOFT, MODE_C_TRAILING
- **structure_type**: TYPE_A (natural), TYPE_B (early team)
- **ignition_score/bucket**: Raw score (0-100) and bucket ("55-69 standard", "70+ runner")
- **exit_reason_detail**: Detailed reason string from LayeredExitSystem
- Enables grouping trades by mode/bucket/structure for pattern analysis

### UI/UX
A Flask-based web interface manages API endpoints.

### Backend and Infrastructure
The system uses Flask with an event-driven, queue-based architecture, incorporating self-healing design, API failure detection, circuit breakers, auto-restarts, and caching. PostgreSQL is used for data storage, including database-backed logging and JSON-based token memory.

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