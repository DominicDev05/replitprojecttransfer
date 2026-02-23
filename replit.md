# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot designed for Pump.fun tokens. Its core purpose is to achieve significant positive ROI and minimize losses by utilizing AI, historical pattern analysis, and advanced filtering. The system focuses on identifying reliable trading signals, particularly for tokens with verified locked liquidity to mitigate rug pull risks. It aims to become a leading autonomous trading solution in the Pump.fun ecosystem, leveraging early-stage opportunities through robust risk management and sustained profitability.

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

**Smart Entry Gates**: A pre-SuperAI filtering system prevents entries into tokens exhibiting high ATH, lacking minimum volume, or displaying unfavorable price action. This includes checks for RSI, Wyckoff-Lite accumulation/distribution, continuation probability, and distribution phase detection.

**Ignition Engine**: Identifies tokens poised to pump based on an "Ignition Score" (0-100) comprising Energy, Breakout, Freshness, and Supply, determining entry modes.

**Signal Flow Optimization**: Includes states like `WAITING_FOR_EXPANSION` for re-evaluation, adjusted Ignition Score thresholds, and a reduced `Dead Rebound Window`.

**Age Zone System & Defer Queue**: Tokens are categorized into age zones with specific rules and handled by a defer queue for `TOO_EARLY` and `WAITING_FOR_EXPANSION` tokens.

**DEDE (Deferred Entry Decision Engine)**: Ensures deferred tokens earn their entry through structure reclaim and quality signals via a 5-Signal Scoring System. It includes Hard Invalidators for immediate rejection and conservative position sizing for deferred entries.

**Dead Token Filter & Pump History Killer**: Blocks old tokens lacking significant price appreciation or with past extreme pump-and-dump cycles. A `Lifetime P&D Gate` scans for specific pump and dump patterns.

**Holder Analysis**: Classifies holder distribution to identify and block suspicious allocations.

**Contextual Distribution Detection**: Blocks entries during dump phases based on multiple bearish signals.

**AI Learning & Chart Analysis**: Utilizes a ChartAnalyzer for support/resistance and Fibonacci levels, incorporating 25 sub-factors for AI learning and diagonal trendline analysis with 60+ real 1-minute candles.

**Security & Risk Management**: Multi-layer security gate for rug protection, red flag filtering, LP lock verification, and real-time rug pull detection.

**Regime Guard Authority Layer (Feb 19, 2026)**: Top-level exit authority (`regime_guard.py`). During EXPANSION, ALL exits blocked unless 3 conditions met: trendline break + momentum collapse + volume contraction. Only rug detection and -50% disaster floor bypass. Includes TP cooldown (blocks TPs for 5min after firing during expansion). SELL = 100% always (no more partial exits). **Safety Overrides (Feb 20, 2026)**: (1) Loss Override at -35% ROI with negative momentum bypasses ALL blockers. (2) Momentum Collapse Detector identifies slow-bleed tops (sideways price + falling volume + shrinking volatility) and allows exits even during expansion. Prevents exit paralysis from stacked blockers.

**Structure Priority System (Feb 19, 2026)**: Dynamic weighting of trendline vs support signals based on market phase (`structure_priority.py`). During EXPANSION: trendline weight HIGH, support weight LOW. During DISTRIBUTION: support weight increases.

**Projected Structure Detector (Feb 19, 2026)**: 2-point bearish trendline projection for entry gates (`projected_structure_detector.py`). Detects forming descending trendlines with 2 swing highs and projects where 3rd touch would be. DEFERs entries when price approaching projected resistance from below.

**Binary Exit System (Feb 19, 2026, updated Feb 20)**: SELL/danger exits are binary: HOLD or SELL 100%. No partial exits for defensive/structural exits. When regime guard approves exit, full position close. **Partial Profit Skim (Feb 20, 2026)**: TP1 = 25% partial skim (first profit target). TP2+ = FULL_EXIT (100%). This distinction: SELL = always 100%, but profit-taking can be partial to stabilize equity curve.

**Three-Layer Exit Architecture**: Comprises ROI Autopilot, Anticipatory Exit, and Contextual Exit, culminating in a Defensive Exit with a Hybrid Stop-Loss System, governed by Regime Guard.

**Hybrid Stop-Loss System**: A 3-mode context-aware system with Hard Stop, Behavior-Based Exits, and Structural Exits.

**FAILSAFE Redesign**: Implements a mode-aware FAILSAFE with a cooldown and adjusted thresholds, including an absolute disaster stop.

**Kill-Switch Enhancements**: Support break threshold widened from 5% to 12% (Feb 19, 2026). Includes trendline authority (trendline intact = block kill-switch) and runner deferral (runners defer to regime guard). SELL = 100% when kill-switch fires (no more partial bucket exits).

**9-Fix Performance Optimization (Feb 20, 2026)**: Based on comprehensive 9-token analysis identifying 8 critical bugs:
- FIX 1: Support/Resistance bounce/rejection validation with ATR-adaptive thresholds (`chart_analyzer.py`). Swing lows require confirmed bounce, swing highs require confirmed rejection. Threshold scales with token volatility.
- FIX 2: Graduated resistance proximity confidence penalty (`entry_gates.py`). Replaces hard block with conviction penalty scaled by distance and validation status. Only hard blocks at <2% from validated resistance.
- FIX 3: Dominant Structure Scanner (`chart_analyzer.py`). Multi-timeframe scan finds THE most important structure level via cluster analysis with dominance scoring (touches + reaction magnitude + volume).
- FIX 4: Softened trendline retest detection (`layered_exit_system.py`). Trendline touches only need proximity + not crashed (volume/no-lower-low bonuses, not requirements).
- FIX 5+6: Structure-governed TP system (`layered_exit_system.py`). TPs blocked during EXPANSION with intact trendline (up to 150% ROI). Momentum acceleration defers TPs when ROI velocity >5%/3candles. All TPs now FULL_EXIT (binary). Velocity Collapse Override: if upward speed suddenly dies (earlier >3%/3candles → recent <0.5%), TPs allowed even in expansion.
- FIX 7: Peak profit drawdown blocked during EXPANSION (`layered_exit_system.py`). With bullish trendline intact, drawdown exits blocked unless >70% drawdown (safety override).
- FIX 8: MODE_B structure break requires macro + time persistence (`layered_exit_system.py`). Breaks must persist 3+ evaluations AND dominant macro support must also be broken.
- Entry Context Classifier (`entry_gates.py`): Tags entries as SUPPORT_ENTRY/BREAKOUT_ENTRY/MOMENTUM_ENTRY. Adjusts support break threshold (5%/8%/12%) based on entry type.

**Feb 23, 2026 - Structure Break & Entry Hardening (4 Fixes)**:
Based on analysis of 10+ trades showing 25% win rate with "SUPPORT INVALIDATED" as #1 exit reason in 7/8 losing trades:
- FIX 1 (Strengthened): MODE_B structure break now blocks when bullish trendline intact, requires 5+ MINUTES persistence (not 3 evaluations), and uses DOMINANT support with 5% margin instead of any minor support level.
- FIX 2 (Dominant Support): Support invalidation upgraded to use Dominant Structure Scanner as primary reference (`token_monitoring_manager.py`). Dominant support stored at monitoring start and updated during chart refreshes. Minor support breaks become awareness-only logging.
- FIX 3 (Bearish TL Hard Block): Bearish trendline changed from DEFER to HARD BLOCK in `entry_gates.py`. Tokens with descending trendline (2+ swing highs) are REJECTED entirely, never deferred. Bullish override can only override falling knives, NOT macro bearish trendlines. Prevents -23% avg losses on bearish entries (BabyPunch, Pika, AlienTroll pattern).
- FIX 4 (Double Structure Failure): New fast exit when BOTH bullish trendline AND dominant support break simultaneously (`token_monitoring_manager.py`). With bearish trendline above: 1min timer to exit. Without: 2min timer. Bypasses stabilization window for catastrophic structural collapse.

**Retest State Detector**: Identifies when price is pulling back toward trendline/support with declining volume and no lower-low close. During RETEST state: all exits and TPs are blocked. Prevents selling at local lows during healthy pullbacks.

**Pullback-Aware TP Logic**: TPs are blocked during red candles when bullish trendline is intact. TPs only fire on green candles during expansion continuation or distribution signs. Prevents profit-taking at the worst moments.

**Absolute Runner Protection**: Once a token reaches CONFIRMED_RUNNER (+60% max ROI), full exits are impossible unless ROI drops below -20% (catastrophic). Only partial/structural exits allowed. Moon Bag truly untouchable.

**Distance-to-Support Exit Tolerance**: When entry is 40%+ above support/trendline, the system expects larger pullbacks and logs awareness. Combined with trendline authority and retest state, prevents panic exits on high entries.

**Regime Alignment Fixes**: Adjustments to `DEAD_TOKEN` thresholds, `RSI_OVERBOUGHT` handling, and an AI Starvation Safety Valve.

**Post-Entry P&D Reclassification**: Initial monitoring includes a kill switch to exit or downgrade tokens in a second-cycle pump-and-dump.

**3.5-LAYER ANTI-FALLING-KNIFE ARCHITECTURE**: Prevents entries during sustained downtrends across multiple layers (Entry Gates, Pre-AI Timing Gate, DEDE, Post-Entry Defense).

**Conviction-Based Position Sizing**: Position size scales with conviction level and holder distribution type.

**Unified Decision Logging & Trade Outcome Aggregation**: Logs all system decisions and enhances exit logging for performance analysis.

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