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

**Smart Entry Gates**: A pre-SuperAI filtering system prevents entries into tokens exhibiting high ATH, lacking minimum volume, or displaying unfavorable price action. This includes checks for RSI, Wyckoff-Lite accumulation/distribution, continuation probability, and distribution phase detection.

**Ignition Engine**: Identifies tokens poised to pump based on an "Ignition Score" (0-100) comprising Energy, Breakout, Freshness, and Supply. Scores determine entry modes (MODE_C for high scores ≥70, MODE_B for scores ≥45). A "NEGATIVE OVERRIDE" blocks vertical pumps without a base.

**Signal Flow Optimization**:
- Tokens without an expansion trigger now enter a `WAITING_FOR_EXPANSION` state and are re-evaluated.
- Ignition Score thresholds are adjusted (55→45 for MODE_B). Lower scores apply a `SIZE_DOWN` penalty.
- `Dead Rebound Window` reduced to 120 minutes.
- ATH proximity blocks only if volume is decreasing and no expansion trigger.
- `NO_DATA` for new tokens (<60min) results in a pass with warning for RSI/Wyckoff/Continuation gates.
- `SIZE_DOWN` propagation is implemented end-to-end.

**Age Zone System**: Tokens are categorized into age zones (TOO_EARLY, EARLY_ZONE, CORE_ZONE, MATURE_ZONE, LATE_ZONE) with specific rules.
**Defer Queue System**: Handles `TOO_EARLY` and `WAITING_FOR_EXPANSION` tokens, re-evaluating them periodically.

**DEDE (Deferred Entry Decision Engine)**: Jan 26, 2026 - Ensures deferred tokens EARN their entry through structure reclaim and quality signals. Key components:
- **5-Signal Scoring System** (Fixed 3/5 required, structure reclaim mandatory):
  - Signal 1 (MANDATORY): Structure Reclaim - requires 2 candle closes above resistance, not just wick touch
  - Signal 2: Volume Expansion - 50%+ volume increase from snapshot baseline
  - Signal 3: Compression→Expansion - price range expansion after compression period
  - Signal 4: Strength vs Low - current price 15%+ above post-dump low
  - Signal 5: Time Patience - minimum 3 minutes wait before re-evaluation
- **Hard Invalidators** (checked BEFORE scoring - any one kills the entry):
  - Liquidity dropped >40% from snapshot
  - Holder count dropped >15% from snapshot
  - Market cap crashed >50% from snapshot
  - Max 10 defer attempts exceeded
- **Position Sizing**: DEFER_BUY signals use 60% position size (conservative)
- **Stop Mode**: MODE_B_SOFT for deferred entries (not MODE_C - recovery plays need softer stops)
- **Telegram GREEN LIGHTS**: BUY signals display which quality signals passed/failed for transparency
- **Fail-Closed Design**: Missing snapshots or DEDE evaluation errors re-queue for retry (tokens must earn entry)

**Dead Token Filter**: Blocks old tokens that never achieved significant price appreciation.
**Pump History Killer**: Hard blocks tokens with past extreme pump-and-dump cycles.
**Lifetime P&D Gate**: Scans full token lifetime history (via DexPaprika 1h candles) for 180%+ pump followed by 60%+ dump patterns. API errors for tokens >30min old result in FAIL-CLOSED with a `SIZE_DOWN` penalty.

**Holder Analysis**: Classifies holder distribution types (Natural, Early Team, Coordinated, Rug) to identify and block suspicious allocations, excluding LP addresses.

**Contextual Distribution Detection**: Blocks entries during dump phases, requiring multiple bearish signals.
**Pump Speed and Base Formation**: Blocks tokens with excessively fast pumps or lacking proper base formation.

**AI Learning & Chart Analysis**: Utilizes a ChartAnalyzer for support/resistance and Fibonacci levels, storing structured data for AI learning with 25 sub-factors. Diagonal trendline analysis is used for trend detection, now incorporating 60+ real 1-minute candles from DexPaprika.

**Security & Risk Management**: Multi-layer security gate for rug protection, red flag filtering, LP lock verification, and real-time rug pull detection.

**Three-Layer Exit Architecture**:
- **Layer 0 - ROI Autopilot**: Automated profit-taking at defined ROI thresholds.
- **Layer 1 - Anticipatory Exit**: Activated at lower ROI thresholds with relaxed signal requirements.
- **Layer 2 - Contextual Exit**: Triggers profit-taking based on market conditions.
- **Layer 3 - Defensive Exit**: Employs a Hybrid Stop-Loss System.

**Hybrid Stop-Loss System**: A 3-mode context-aware system:
- **MODE A (HARD STOP)**: -15% hard stop for weak tokens.
- **MODE B (SOFT STOP with COOLDOWN)**: For healthy but volatile tokens, a cooldown period at -15% before an exit at -22%, with volatility-aware enhancements.
- **MODE C (STRUCTURAL EXITS)**: For "runner" tokens, exits based on structural cues (safety skims, higher-low breaks, volume collapse, drawdown protection from local highs) instead of fixed percentages.

**FAILSAFE Redesign**: Implements a mode-aware FAILSAFE with a 45-minute cooldown. Mode-aware thresholds are -25% for MODE_A, -35% for MODE_B, and -45% for MODE_C post-cooldown. An absolute disaster stop of -65% always fires.

**Kill-Switch Enhancements**:
- **KILL-SWITCH SELL Handler**: Added `action_type='sell'` handler to the monitoring loop for `SUPPORT BREAK KILL-SWITCH` decisions.
- **Support Break Kill-Switch Time Gate (Jan 23, 2026)**: Requires a 10-minute minimum hold time before the kill-switch can fire, allowing for meaningful support level calculation. Solves PENGUJAK mystery exit (-25.4% after 1.5 min due to unreliable initial support). **Severe Break Override**: 30%+ below support bypasses the time gate for catastrophic collapses (likely rug/exploit).

**Regime Alignment Fixes**:
- `DEAD_TOKEN` threshold lowered (35% → 20%, 10% in starvation mode).
- `RSI_OVERBOUGHT` no longer hard-blocks; applies `SIZE_DOWN` penalty instead.
- Tokens without expansion trigger proceed to AI with `SIZE_DOWN` 0.25x.
- AI Starvation Safety Valve: Auto-detects low AI analysis rates and relaxes `DEAD_TOKEN` threshold.

**Post-Entry P&D Reclassification**: Kill switch in initial monitoring to exit or downgrade tokens that appear valid but are in a second-cycle pump-and-dump.

**3.5-LAYER ANTI-FALLING-KNIFE ARCHITECTURE (Jan 28-30, 2026)**:
Prevents entries during sustained downtrends (lower-lows) which caused 50% of entries to experience -40% to -60% drawdowns. Tokens must show bullish structure (higher-lows, reclaims, positive slope) before entry is allowed.

**LAYER 1 - Entry Gates (QUALITY)** (`entry_gates.py`):
- **Falling Knife Detection Gate**: DEFERs (not hard blocks) tokens showing 3+ consecutive lower-lows with >5% drop in 5 candles
- Tokens deferred with status `WAITING_FOR_EXPANSION` for DEDE evaluation
- Falling knife criteria: 3+ lower-lows (1% tolerance) AND >5% drop AND no higher-low forming
- Historical impulse check: Token must have shown buying interest (volume > 1.5x average) at some point
- **Note**: Entry Gates are snapshot-based (run once at discovery)

**LAYER 1.5 - Pre-AI Timing Gate (NEW Jan 30, 2026, CALIBRATED Jan 31, 2026)** (`entry_gates.py` + `start_bot.py`):
- **Critical Fix**: RAM, Penguin, GCSI bypassed DEDE because Entry Gates only run at discovery
- This gate runs for ALL tokens RIGHT BEFORE AI analysis (not just deferred ones)
- **DEDE-Lite** (stateless, thin timing filter) - RELAXED to only catch OBVIOUS falling knives:
  - Check 1: 3+ CONSECUTIVE lower-lows (was 2+ any) - "messy chop" is normal
  - Check 2: Significant drop >8-10% (was 3-5%) - only obvious crashes
  - Check 3: No higher-low formed (no bullish structure)
  - Check 4: Volume DECREASING (NEW) - must also have declining buying pressure
  - Check 5: Bullish Override (close above resistance + volume expanding)
  - If ALL FOUR conditions met → DEFER to DEDE queue (never blocks)
- **Bullish Override**: Even in downtrend, allow PASS if:
  - Close above resistance (close > max of recent highs by 1%+)
  - AND volume expanding (current volume > 1.5x average)
  - This catches legitimate V-reversals and post-rug recoveries with real demand
- **Guarantees**: Tokens like RAM, Penguin cannot bypass DEDE timing rules
- **Fail-DEFER**: On errors or missing data → DEFER (not pass). "Never buy weakness by accident."

**LAYER 2 - DEDE (FULL TIMING ENGINE, RELAXED Jan 31, 2026)** (`deferred_entry_decision_engine.py`):
- **`_check_still_falling()`**: Examines last 5-10 candles for CONSECUTIVE lower-lows
  - Now allows "messy strength": lower-lows OK if followed by higher-low OR reclaim
  - This allows: liquidity sweeps, fake breakdowns, fast reclaims
  - Only blocks 3+ CONSECUTIVE lower-lows with no recovery signs
- **`_check_momentum_stabilization()`**: Requires positive price slope OR higher-low formation
- **Falling knife detection**: If price dropping fast (>8% in 5 candles) → KEEP_WAITING (raised from 5%)
- **Time-Based Forgiveness (NEW Jan 31, 2026)**:
  - If token is young (<90 min) AND volume expanding → reduce required signals by 1
  - Example: 3/5 requirement becomes 2/5 for young tokens with volume
  - This allows early volatile memecoins that don't have "perfect structure"
- Hard Invalidators: Liquidity -40%, holders -15%, market cap -50%, 10+ defer attempts → REJECT

**LAYER 3 - Post-Entry Defense** (`token_monitoring_manager.py`):
- **5-Minute Entry Acceptance**: Good entries get accepted fast, bad entries stall or fade
  - If no higher-low OR price acceptance within 5-10 min → quick exit at -8%
  - Acceptance criteria: Price above entry, ROI > -5%, or 10%+ bounce from low
- **Fast Support Invalidation**: If support breaks and no reclaim in 3 minutes → SELL immediately
  - Timer starts when price drops below 98% of support
  - Reclaim clears the timer if price recovers above 99% of support
- **Hard Pain Cap (-35%)**: Absolute maximum loss without higher-low formation
  - If ROI <= -35% AND no recovery signs (10%+ bounce from low) → EXIT immediately
  - If higher-low forming → allow one more cycle

**Expected Outcomes**:
- Win rate: 35-50%
- Losses controlled to -5% to -25% (vs previous -40% to -60%)
- Wins: +60% to +300%
- Zero falling knife entries that experience immediate -40%+ drawdowns

**Conviction-Based Position Sizing**: Position size scales with conviction level and holder distribution type.

**Unified Decision Logging**: All system decisions (PASS, BLOCK, TP, SL, FORCE) are logged with specific stages and reasons.
**Trade Outcome Aggregation**: Enhanced exit logging for performance analysis, including `stop_mode`, `structure_type`, `ignition_score/bucket`, and `exit_reason_detail`.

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