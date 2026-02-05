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
The system employs a multi-stage pipeline for token discovery, filtering, and analysis, culminating in an AI consensus system with rejection learning. All signals are classified as BUY or REJECT, with BUY signals requiring high AI confidence, conviction, and passage through pattern and safety gates, always utilizing a LayeredExitSystem with failsafe protection.

**Smart Entry Gates**: A pre-SuperAI filtering system prevents entries into tokens exhibiting high ATH, lacking minimum volume, or displaying unfavorable price action. This includes checks for RSI, Wyckoff-Lite accumulation/distribution, continuation probability, and distribution phase detection.

**Ignition Engine**: Identifies tokens poised to pump based on an "Ignition Score" (0-100) comprising Energy, Breakout, Freshness, and Supply, determining entry modes.

**Signal Flow Optimization**: Includes states like `WAITING_FOR_EXPANSION` for re-evaluation, adjusted Ignition Score thresholds, and a reduced `Dead Rebound Window`. `SIZE_DOWN` penalties are applied for lower scores.

**Age Zone System & Defer Queue**: Tokens are categorized into age zones with specific rules and handled by a defer queue for `TOO_EARLY` and `WAITING_FOR_EXPANSION` tokens.

**DEDE (Deferred Entry Decision Engine)**: Ensures deferred tokens earn their entry through structure reclaim and quality signals via a 5-Signal Scoring System. It includes Hard Invalidators for immediate rejection and conservative position sizing for deferred entries.

**Dead Token Filter & Pump History Killer**: Blocks old tokens lacking significant price appreciation or with past extreme pump-and-dump cycles. A `Lifetime P&D Gate` scans for specific pump and dump patterns.

**Holder Analysis**: Classifies holder distribution to identify and block suspicious allocations.

**Contextual Distribution Detection**: Blocks entries during dump phases based on multiple bearish signals.

**AI Learning & Chart Analysis**: Utilizes a ChartAnalyzer for support/resistance and Fibonacci levels, incorporating 25 sub-factors for AI learning and diagonal trendline analysis with 60+ real 1-minute candles.

**Security & Risk Management**: Multi-layer security gate for rug protection, red flag filtering, LP lock verification, and real-time rug pull detection.

**Three-Layer Exit Architecture**: Comprises ROI Autopilot, Anticipatory Exit, and Contextual Exit, culminating in a Defensive Exit with a Hybrid Stop-Loss System.

**Hybrid Stop-Loss System**: A 3-mode context-aware system:
- **MODE A (HARD STOP)**: Fixed percentage stop for weak tokens.
- **MODE B (BEHAVIOR-BASED EXITS)**: Exits based on market behavior (e.g., `DipClassifierModule` states like `FAILURE`). Includes a stabilization window and raised stop levels.
- **MODE C (STRUCTURAL EXITS)**: For "runner" tokens, exits based on structural cues (e.g., safety skims, higher-low breaks, volume collapse).

**FAILSAFE Redesign**: Implements a mode-aware FAILSAFE with a cooldown and adjusted thresholds, including an absolute disaster stop.

**Kill-Switch Enhancements**: Includes a `KILL-SWITCH SELL Handler` and a `Support Break Kill-Switch Time Gate` with a severe break override for catastrophic collapses.

**Regime Alignment Fixes**: Adjustments to `DEAD_TOKEN` thresholds, `RSI_OVERBOUGHT` handling, and an AI Starvation Safety Valve.

**Post-Entry P&D Reclassification**: Initial monitoring includes a kill switch to exit or downgrade tokens in a second-cycle pump-and-dump.

**3.5-LAYER ANTI-FALLING-KNIFE ARCHITECTURE**: Prevents entries during sustained downtrends.
- **LAYER 1 - Entry Gates (QUALITY)**: Defers tokens showing consecutive lower-lows and lacking bullish structure.
- **LAYER 1.5 - Pre-AI Timing Gate**: Runs for all tokens before AI analysis, acting as a DEDE-Lite for obvious falling knives, with a "Bullish Override" for V-reversals.
- **LAYER 2 - DEDE (FULL TIMING ENGINE)**: Examines candles for consecutive lower-lows, requires momentum stabilization, and includes time-based forgiveness for young tokens.
- **LAYER 3 - Post-Entry Defense**: Incorporates a 5-Minute Entry Acceptance, Fast Support Invalidation, and a Hard Pain Cap.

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

## Recent Changes

### Feb 5, 2026 - Expert-Approved 9-Fix Exit System
Based on analysis of 27 tokens revealing 67% went +50%+ after exit (Goyim 0%→+2700%, LOLITA +30%→+180%, SATOSHI +50%→+336%).

**Root Cause Finding**: System is good at finding tokens but exits too early.

**1. Support Break Grace Period (FIX 1 & 5)**:
- Phase-dependent confirmation: 2 candles for EXPANSION, 3 candles for DISTRIBUTION
- Volume confirmation required: Only count high-volume (≥1.5x avg) breakdown candles
- Low-volume breaks treated as fake breakdowns → HOLD instead of EXIT

**2. Tiered Runner Mode (FIX 2)**:
- PROVEN_WINNER (+30% max ROI): No full exit while ROI > 0, partial TPs only
- CONFIRMED_RUNNER (+60% max ROI): Structural exits only, disable TP3, TP2 partial only
- MOON_CANDIDATE (+100% max ROI): Lock 15% moon bag forever
- Hierarchy: Runner Tier > Market Phase > Generic TP logic

**3. Moon Bag Logic (FIX 3)**:
- At +100% max ROI, 15% of position is locked forever
- Moon bag ignores ALL normal exit logic
- Only exits on catastrophic signals (rug, honeypot, liquidity collapse)

**4. Distance-to-Support Awareness (FIX 4)**:
- Formula: extra_tolerance = min(air_beneath_pct * 0.4, 12%)
- Max 12% extra tolerance (capped to prevent -45% tolerated pullbacks)
- Prevents panic exits when entry is far from support

**5. Phase-Aware TPs (FIX 6)**:
- EXPANSION phase: Widen TPs (40%, 70%, 100%) - let runners run
- DISTRIBUTION phase: Tighten TPs (15%, 30%, 50%) - get out faster
- COLLAPSE phase: No TPs, just SELL

**6. Runner Full Exit Exception (FIX 7)**:
- Proven winners CAN be fully exited IF:
  - Trendline is broken AND
  - No reclaim within 3 candles AND
  - Volume expanding on red candles
- Prevents riding winners into full round-trips

**7. Reclaim Strength Requirement (FIX 8)**:
- If pullback > 25% from peak, require proof of strength to continue holding
- Must see: Higher-low formation OR close above broken level
- If not met, exit is allowed despite runner tier

**8. Time-Based Runner Tier Decay (FIX 9)**:
- If no new higher-high in 45 minutes, downgrade tier by one level
- MOON_CANDIDATE → CONFIRMED_RUNNER → PROVEN_WINNER (floor)
- Prevents stale bags and opportunity cost lockup

**Expected Results**:
- Average win: +20-40% → +80-200%
- Missed runners: Very high → Low
- Expectancy: Weak → Strong

### Feb 3, 2026 - Market Phase-Aware Exit System (Expert-Approved)
Based on analysis of 12 tokens showing systematic premature exits during valid uptrends (BLM -8%→+170%, JEWJITSU -6%→+100%, Sad Bunny -12%→continued pump).

**1. Market Phase Classifier (market_phase_classifier.py)**:
- 4-state machine: ACCUMULATION → EXPANSION → DISTRIBUTION → COLLAPSE
- Asymmetric transitions: Fast to enter EXPANSION (1 candle with 2x volume), slow to exit (2 candles)
- Used to determine which exit rules apply in each phase

**2. Phase-Aware Exits in layered_exit_system.py**:
- EXPANSION phase: Support break exits BLOCKED (they're normal pullbacks)
- EXPANSION phase: Only trendline breaks trigger exits
- Prevents exiting runners during normal consolidation

**3. EXPANSION FATIGUE Partial De-Risk**:
- When higher-high fails twice AND volume declining during EXPANSION
- Triggers 25% partial exit (de-risk, not full exit)
- Only fires once per position and only when ROI > 20%

**4. Fast Expansion Bypass (entry_gates.py)**:
- Allows obvious runners to skip DEDE waiting queue
- Requires 2+ higher-lows (MANDATORY) PLUS 2-of-3:
  - Volume surge (2x average)
  - Resistance reclaim (price above recent high)
  - Rising MA (price above rising 10-candle MA)
- Prevents missing runners while still filtering garbage

### Feb 2, 2026 - Exit System Improvements (Expert-Approved)
Based on analysis of 10 tokens over 24 hours (PUMPLIFE, CLAW, Goyim, Pussycoin, FIRE, LOLITA, Epstein Inu, Juice, SOL2, Chucky, Epstein Trump).

**1. EXPANSION State Protection (fixes LOLITA bug)**:
- Structure break exit is BLOCKED if DipClassifier shows EXPANSION state
- Prevents exiting bullish tokens making higher-highs

**2. "Was Profitable" Protection (fixes LOLITA, Juice)**:
- Once a token reaches +30% ROI, it is marked as a "proven winner"
- Proven winners: NO full exit allowed while ROI > 0
- Only partial exits and trailing stops for proven winners

**3. Bearish Structure Entry Filter (fixes CLAW, Pussycoin, SOL2)**:
- Detects "under bearish trendline" pattern using proxy:
  - 3+ consecutive lower-highs
  - Price below declining 20-candle moving average (2%+ below, MA declining 3%+)
- DEFER entries (not block) when bearish structure detected
- Has bullish override for V-reversals

### Feb 1, 2026 - Behavior-Based Exit System
- DipClassifier module for behavior-based dip classification
- 15-minute stabilization window (only catastrophic exits allowed)
- Raised stops from -22% to -35%/-50% graduated system
- Structure break increased from 2 to 5 candles

### Jan 31, 2026 - Telegram Fix
- Message sanitization and fallback to plain text for API reliability