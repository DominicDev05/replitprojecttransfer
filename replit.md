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

**Smart Entry Gates**: A pre-SuperAI filtering system prevents entries into tokens exhibiting high ATH, lacking minimum volume, or displaying unfavorable price action. This includes checks for RSI, Wyckoff-Lite accumulation/distribution, continuation probability, and distribution phase detection.

**Ignition Engine**: Identifies tokens poised to pump based on an "Ignition Score" (0-100) comprising Energy, Breakout, Freshness, and Supply, determining entry modes.

**Age Zone System & Defer Queue**: Tokens are categorized into age zones with specific rules and handled by a defer queue for tokens deemed `TOO_EARLY` or `WAITING_FOR_EXPANSION`.

**DEDE (Deferred Entry Decision Engine)**: Ensures deferred tokens earn their entry through structure reclaim and quality signals via a 5-Signal Scoring System.

**Dead Token Filter & Pump History Killer**: Blocks old tokens lacking significant price appreciation or with past extreme pump-and-dump cycles.

**Holder Analysis**: Classifies holder distribution to identify and block suspicious allocations.

**Contextual Distribution Detection**: Blocks entries during dump phases based on multiple bearish signals.

**AI Learning & Chart Analysis**: Utilizes a ChartAnalyzer for support/resistance and Fibonacci levels, incorporating 25 sub-factors for AI learning and diagonal trendline analysis with 60+ real 1-minute candles.

**Security & Risk Management**: Multi-layer security gate for rug protection, red flag filtering, LP lock verification, and real-time rug pull detection.

**Regime Guard Authority Layer**: Top-level exit authority. During market expansion, exits are generally blocked unless specific conditions (trendline break, momentum collapse, volume contraction) are met. Includes a TP cooldown and enforces 100% sells for defensive exits. Safety overrides include loss-based and momentum collapse exits.

**Structure Priority System**: Dynamically weights trendline versus support signals based on the current market phase.

**Projected Structure Detector**: Detects and projects bearish trendlines to defer entries when price approaches projected resistance.

**Binary Exit System**: Defensive/danger exits are binary (HOLD or SELL 100%). Partial profit skimming is allowed for profit-taking (TP1 = 25% partial skim, subsequent TPs are full exits).

**Three-Layer Exit Architecture**: Comprises ROI Autopilot, Anticipatory Exit, and Contextual Exit, culminating in a Defensive Exit with a Hybrid Stop-Loss System, governed by Regime Guard.

**Hybrid Stop-Loss System**: A 3-mode context-aware system with Hard Stop, Behavior-Based Exits, and Structural Exits.

**FAILSAFE Redesign**: Implements a mode-aware FAILSAFE with cooldowns and adjusted thresholds, including an absolute disaster stop.

**Kill-Switch Enhancements**: Widened support break thresholds, trendline authority blocking, runner deferral, and enforced 100% sells.

**Performance Optimization Fixes**:
-   **Support/Resistance Validation**: ATR-adaptive thresholds for bounce/rejection confirmation.
-   **Resistance Proximity Penalty**: Graduated conviction penalty instead of hard blocks near resistance.
-   **Dominant Structure Scanner**: Identifies the most important structure levels across multiple timeframes.
-   **Softened Trendline Retest**: Allows retests with proximity and specific conditions.
-   **Structure-governed TP System**: TPs blocked during expansion with intact trendline unless specific conditions (e.g., ROI velocity collapse) are met. All TPs after TP1 are full exits.

**Entry Gate Architecture Overhaul (Mar 2026)**:
-   **Per-Gate Rejection Counters** (`entry_gates.py`, `berlin_hourly_scheduler.py`): Every hard block and defer path now increments a named counter. Hourly report shows `🔬 GATE BREAKDOWN` section showing top-6 rejection reasons — permanent observability into the funnel.
-   **Wyckoff + Continuation API Failure Pass-Through** (`entry_gates.py`): Changed from hard-block to pass-with-flag when candle API returns empty. Intermittent DexPaprika/BirdEye failures no longer permanently kill tokens.
-   **Linear Regression Slope for Macro Trend** (`entry_gates.py`): Replaced point-to-point comparison (`price_now < price_30c_ago`) with slope computed over 30 candles, normalized by ATR. Correctly classifies healthy pullbacks and sideways coils as neutral. Three tiers: norm_slope ≥ -0.15 skip filter, -0.4 to -0.15 penalty, ≤ -0.4 DEFER.
-   **Gate Penalty Accumulator / Weighted Scoring** (`entry_gates.py`): Replaced serial AND-chain with accumulated float penalty. UPPER_RANGE_NO_STRUCTURE = +1.0, TREND_DISAGREE moderate = +0.5. penalty ≥ 1.5 → DEFER; penalty ≥ 0.5 → SIZE_DOWN 0.75x + pass to AI. Eliminates filter-stacking collapse (36 → 0 AI analyzed).
-   **Penalty Decay for Deferred Rechecks** (`entry_gates.py`): When a DEDE token re-enters gates, the penalty multiplier decays as `0.7^(elapsed_min/20)` (min 0.3). Conditions from 20+ minutes ago apply less weight — allows tokens to "redeem" themselves as market conditions evolve.

**Version 26 Analysis Improvements (Mar 2026)**:
-   **Support Strength Scoring** (`chart_analyzer.py`, `layered_exit_system.py`): Replaces simple touch_count with a composite score: touch_count + rejection_size + volume_spike_on_touch + time_spacing + failed_break_attempts. ATR-adaptive threshold prevents high-volatility tokens from over-triggering. Only levels with sufficient strength can qualify as exit triggers. Fixes Pikachu/DOODENG early exits on single-touch minor levels.
-   **Adaptive Peak Profit Protection** (`layered_exit_system.py`): Regime-tier scaling replaces fixed 70% override. Strong trend (expansion + TL + HH/HL) allows 70% drawdown, trendline-only allows 50%, no trend tightens to 30%. Safety fuse (volume collapse + large bearish candle) overrides scaling for catastrophic failures. Fixes Dove TP3 firing during healthy retest.
-   **Bearish Trendline → DEFER** (`entry_gates.py`): Hard block removed. HIGH confidence bearish TL (3+ lower highs + below declining MA) → DEFER to DEDE (watches for breakout reversal). MODERATE bearish TL (emerging 2-point) → DEFER unless bullish impulse override. DOH Market pattern now deferrable and re-enterable at breakout.
-   **Trend Disagreement Filter** (`entry_gates.py`): Computes macro trend from 30c and 60c lookback. If local_trend=bullish AND macro_bearish_30: requires context_score ≥ 3 OR breakout_impulse_detected (volume spike ≥ 2x + resistance_broken). Fixes PEACEMAN-style local-bull/macro-bear false entries.
-   **TP Monitoring Until 100% Sold** (`token_tracking_state.py`, `token_monitoring_manager.py`): Replaced tp_signals_count ≥ 3 stop condition with total_sold_pct ≥ 100%. Bot continues monitoring after TP3 if position still has remaining capital. "FINAL TAKE PROFIT" only prints at full closure. Fixes ARMY stranded 50% position.
-   **Runner Core Completion** (`layered_exit_system.py`): CONFIRMED_RUNNER (ROI ≥ 60%) blocks MODE_B structure break exits unless dominant support ALSO fails simultaneously. MOON_CANDIDATE (ROI ≥ 100%) moon bag requires triple-confirmation to exit: dominant_support broken + trendline broken + momentum_collapse confirmed. Added Momentum Collapse Detector (volume falling 30%+ + range shrinking 3 consecutive + 2+ lower highs). Bearish TL DEFER decision: user decision, liquidity protected at gate level.
-   **Peak Profit Drawdown Protection**: Blocks drawdown exits during expansion with intact trendline until significant drawdown.
-   **MODE_B Structure Break**: Requires macro and time persistence for valid structure breaks.
-   **Entry Context Classifier**: Tags entries (SUPPORT/BREAKOUT/MOMENTUM) and adjusts support break thresholds accordingly.

**Analysis-Driven Improvement Package**:
-   **Bullish Context Score Gate**: Defers entries in the upper range without sufficient bullish context.
-   **ATR-Adaptive Trendline**: Dynamic trendline sensitivity and persistence.
-   **Compression State Detector**: Blocks MODE_B exits during detected compression states to prevent misreading as structure failure.
-   **Position Confidence Tier**: Adjusts MODE_B thresholds and trendline margins based on entry confidence.
-   **Hard Stop After SELL**: Ensures monitoring loop exits after a full position closure.
-   **4-Level TP Ladder**: Tiered profit-taking strategy with partial skims and full exits based on entry mode.

**Structure Break & Entry Hardening**:
-   **Strengthened MODE_B Structure Break**: Requires longer persistence and uses dominant support with a wider margin.
-   **Dominant Support**: Primary reference for support invalidation.
-   **Bearish TL Hard Block**: Tokens with descending trendlines are rejected, not deferred.
-   **Double Structure Failure**: Fast exit when both bullish trendline and dominant support break simultaneously.

**Retest State Detector**: Blocks exits and TPs during healthy pullbacks with declining volume and no lower-low close.

**Pullback-Aware TP Logic**: TPs only fire on green candles during expansion or distribution.

**Absolute Runner Protection**: Once a token is a confirmed runner, full exits are severely restricted.

**Distance-to-Support Exit Tolerance**: Adjusts expectations for pullbacks based on entry distance from support.

**Post-Entry P&D Reclassification**: Kill switch to exit or downgrade tokens in second-cycle pump-and-dumps.

**3.5-LAYER ANTI-FALLING-KNIFE ARCHITECTURE**: Prevents entries during sustained downtrends across multiple system layers.

**Conviction-Based Position Sizing**: Position size scales with conviction and holder distribution.

**Unified Decision Logging & Trade Outcome Aggregation**: Comprehensive logging for performance analysis.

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