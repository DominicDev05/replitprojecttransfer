# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot designed for Pump.fun tokens. Its core mission is to achieve significant positive ROI and minimize losses by utilizing AI learning, historical pattern analysis, and advanced filtering mechanisms. The system focuses on identifying reliable trading signals, particularly for tokens with verified locked liquidity to mitigate rug pull risks. The ultimate goal is to become a leading autonomous trading solution within the Pump.fun ecosystem, leveraging early-stage opportunities through robust risk management and sustained profitability.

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
The system employs a multi-stage pipeline for token discovery, filtering, liquidity lock verification, social assessment, technical chart analysis, expanded conviction scoring, probabilistic AI pattern similarity, and an AI consensus system with rejection learning. 

**Unified Signal System (Jan 8, 2026)**: All signals are now BUY or REJECT - no more LEARNING signals. Requirements:
- **BUY signals**: ≥40% AI confidence + ≥60% conviction + passes pattern gate + passes all safety gates
- **REJECT**: Below thresholds or fails any gate → completely blocked (no data collection)
- **Benefit**: All BUY signals now use LayeredExitSystem with -15% failsafe protection (no more -60% emergency exits)

Conviction scoring uses a weighted 5-factor model: Historical ROI, Security, S/R Levels, Liquidity, and Social.

**Smart Entry Gates**: A pre-SuperAI filtering system prevents entries for tokens at high ATH, requires minimum volume, and blocks tokens with unfavorable price action or structure. This includes gates for RSI overbought conditions, Wyckoff-Lite accumulation/distribution detection, continuation probability, and distribution phase detection. Tokens lacking proper structure or identified as pure pump-and-dumps are now completely blocked.

**🔥 IGNITION ENGINE v1.0 (Jan 10, 2026)**: Expert-approved system that shifts focus from "Is this token safe?" to "Is this token about to pump?" Based on analysis of 14-hour trading performance showing most losses came from entering stagnant/post-pump tokens.

**Ignition Score (0-100)**:
- **Energy (0-40 pts)**: Volume spike (5m≥2×15m avg +15), Buyer pressure (buys≥1.8×sells +15), Trade velocity (trades≥2×baseline +10), Strong liquidity (>$50k +5)
- **Breakout (0-30 pts)**: Price >R_high+2% and held (+15), >+5% above range (+25), Retest+bounce+base (+30)
- **Freshness (0-20 pts)**: Start at 20, subtract: age>60min (-5), age>120min (-10), pumped≥3× (-10), <50% ATH (-10)
- **Supply (0-10 pts)**: Top10≤55% (+5), No cluster>25% (+5)
- **NEGATIVE OVERRIDE**: Vertical pump + no base → Score=0 (blocks fake ignition)

**Ignition Score Decision**:
- Score ≥70 → BUY with MODE_C (runner protection)
- Score 55-69 → BUY with MODE_B (standard)
- Score <55 → REJECT (HARD BLOCK)

**Age Zone System** (replaces hard 60-min minimum):
- **TOO_EARLY (<3min)**: DEFER - queue for recheck after aging (not hard block)
- **EARLY_ZONE (3-25min)**: Strict rules - block straight-line pumps without retest
- **CORE_ZONE (10-90min)**: Main hunting zone - standard Ignition Score applies
- **MATURE_ZONE (90-120min)**: Cautious - require good ignition score
- **LATE_ZONE (>120min)**: Breakout only - require breakout structure

**🔥 Defer Queue System (Jan 11, 2026)**: Fixed zero-signals issue caused by TOO_EARLY permanently blocking all tokens discovered <3min old. New system:
- TOO_EARLY tokens set `defer_recheck=True` instead of hard block
- `start_bot.py` checks defer flag FIRST after entry_gates, adds to defer queue
- Deferred tokens stored with timestamps, rechecked every cycle
- Age recalculated from `created_at` or defer time before re-evaluation
- `defer_recheck` flag cleared before re-eval to prevent infinite loops
- DecisionLogger/DB logging skipped for defers - not counted as rejections
- Tokens expire from queue after 10min if not processed

**Dead Token Filter (Jan 10, 2026)**: Block tokens >90min old that never exceeded +35% from first 15-min range. Would have blocked: MTS, GOATED, Vergo.

**Pump History Killer (Jan 10, 2026)**: Enhanced P&D detection - HARD BLOCK if token did ≥300% pump then ≥70% dump and currently <50% of ATH. Would have blocked: IRAN, SAVE, BlackPepe.

**Critical Entry Gate Fixes (Jan 9, 2026)**: Expert analysis of 8 trades (7 losses, 1 perfect win) identified 5 critical failures. Implemented fixes:
- **Past Pump Gate**: Block if +60% in 30min, +100% in 60min, or any 5m candle >35% (would have blocked KAMIYO, BLACKFISH)
- **P&D History Gate**: Block if token did +150% pump then -50% dump, or has 2+ vertical dumps >-30%. Uses 4-hour lookback window (would have blocked GREENLAND, FREN, NiggaWhale)
- **Pump Speed Gate**: Tightened thresholds from +80%/20min to +60%/20min, and +120%/40min to +100%/40min
- **Smart FAIL-CLOSED**: Gates BLOCK on missing data for old tokens (>60min) but PASS for new tokens (<60min) where data gaps are expected. Prevents both false blocks on new launches AND entries without proper analysis.

**Holder Analysis (Jan 9, 2026 - TIGHTENED)**: Expert analysis of MEMEMIND cluster revealed thresholds were too permissive. Updated:
- **TYPE_A (Natural)**: Largest ≤10%, Top10 ≤50%, No cluster >10% (was 20%) → PASS
- **TYPE_B (Early Team)**: Largest ≤20% (was 25%), Top10 ≤50% (was 55%) → CONDITIONAL with risk flag
- **TYPE_C (Coordinated)**: Cluster ≥20% (was 30%) OR Top10 ≥55% (was 60%) OR 3+ linked ≥20% (was 25%) → HARD BLOCK
- **TYPE_D (Rug)**: Cluster ≥35% (was 40%) OR Top5 ≥65% (was 70%) OR deployer-linked ≥15% (was 20%) → AUTO BLOCK
LP addresses are excluded before classification. Helius API failures trigger HARD_BLOCK (fail-closed mode).

**Contextual Distribution Detection (Jan 7, 2026)**: Blocks dump-phase entries but requires 2+ signals to avoid false positives: (1) Lower high pattern ≥60%, (2) Distance from peak ≥10%, (3) Price below resistance, (4) Negative trend slope, (5) Bearish volume imbalance. Protects early entries while blocking clear dumps.

**Pump Speed and Base Formation**: Tokens exhibiting excessively fast pumps or lacking a proper base formation are immediately blocked to prevent buying into late-stage pumps.

**AI Learning & Chart Analysis**: The system uses a ChartAnalyzer for support/resistance and Fibonacci levels. Structured chart analysis data is stored for AI learning, which leverages 25 sub-factors. Diagonal trendline analysis detects resistance and support.

**Security & Risk Management**: A multi-layer security gate integrates various adapters for rug protection, red flag filtering, LP lock verification, and real-time rug pull detection, including Pump.fun origin verification and DEX-aware liquidity lock checks. Critical fixes ensure accurate LP verification and prevent duplicate token blocking. RSI calculation now uses accurate 1-minute candle data.

**Three-Layer Exit Architecture (Jan 9, 2026 - ENHANCED)**: Expert analysis of 8 trades revealed exit timing issues (boobs hit +50% 3x, never took profit). Major updates:
- **Layer 0 - ROI Autopilot**: 🆕 Lower TP thresholds: +30%→TP15, +50%→TP25, +75%→TP15 more, +120%→TP25, +180%→full exit. 🔥 FIX: TP2 skipping bug fixed - now correctly takes TPs in sequence.
- **Layer 1 - Anticipatory Exit**: 🆕 Lowered activation from 60% to 30% ROI, relaxed signal requirements (2 signals at 60-120% instead of 3)
- **Layer 2 - Contextual Exit**: 🆕 Distribution TP Rule: If resistance hit 2x + volume declining → force TP50% (saves profits before dump)
- **Layer 3 - Defensive Exit**: 🔥 NOW USES HYBRID STOP-LOSS SYSTEM (see below)

**🔥 HYBRID STOP-LOSS SYSTEM (Jan 9, 2026)**: Expert analysis showed -15% failsafe was too aggressive - caused us to miss TATA (+800%), PEPE (+200%), Hacker (+100%) by panic selling temporary dips, but correctly saved us from Shrimp/WhiteShiba dumps. New 3-mode context-aware system:

- **MODE A (HARD STOP)**: For objectively WEAK tokens → -15% hard stop (unchanged)
  - Triggers when: continuation_failed, distribution_detected, cluster_risk HIGH/DANGER, volume dying (<50%), base broken no reclaim, RSI oversold + falling, 2+ consecutive lower highs
  - Would have saved: Shrimp, Plankton, WhiteShiba

- **MODE B (SOFT STOP with COOLDOWN)**: For HEALTHY but volatile tokens → cooldown at -15%, exit at -22%
  - At -15% ROI → enter 15-minute "cooldown mode" instead of panic selling
  - During cooldown: monitor for recovery above -10% (clears cooldown) or hard stop at -22%
  - After 15min: if still below -15%, then exit; if improved, continue monitoring
  - Would have saved: TATA (+800%), PEPE (+200%), Hacker (+100%), testicle (+100%), boob (+80%)

- **MODE C (STRUCTURAL EXITS - Jan 17, 2026)**: For runner tokens (ignition ≥70 OR ROI ≥40%)
  - 🔥 Expert-approved: Fixed percentage TPs were killing winners (ClaudeChain exited at 180% but did 900%+)
  - Now uses STRUCTURE-BASED exits, not arbitrary percentages
  - **Safety Skim**: At +40% ROI → sell 10-15% for risk-off (protection only)
  - **HL Break Exit**: 2 consecutive 5m closes below previous Higher Low → FULL EXIT
  - **Volume Collapse Exit**: Volume <40% of avg + no HH in C2 phase → TP50
  - **C1 Drawdown Exit**: -35% from local high AFTER >100% run → FULL EXIT (C1 phase)
  - **C2 Drawdown Exit**: -25% from local high AFTER >100% run → FULL EXIT (C2 phase - tighter due to distribution risk)
  - **Disaster Stop**: -45% ROI absolute floor (non-negotiable)
  - **Phase Transitions**: C1 (expansion) → C2 (distribution risk) when no HH for 15min OR max extension snapback (>300% ROI + 55% retrace in <10min)
  - **NO -15%/-17%/-22% stops for MODE_C** - only structure dictates exits

**Conviction-Based Position Sizing (Jan 17, 2026)**: Position size scales with conviction level:
- Score ≥75 + TYPE_A (accumulation) = 5-7% portfolio (FULL SIZE)
- Score 75-84 + TYPE_B = 4-6% portfolio
- Score 65-74 + TYPE_A = 3-5% portfolio
- Score 65-74 + TYPE_B = 2-4% portfolio (CAPPED)
- Score 55-64 = 1-3% portfolio (cautious)
- MODE_C always gets minimum 4-6% floor (runner protection)

HOLD overrides are strictly controlled, requiring strong bullish momentum and specific conditions, with boosts disabled at higher ROIs. Support Telemetry Initialization ensures accurate support break detection. TP spacing rules prevent clustered sells, and all layer decisions are logged.

**Unified Decision Logging (Jan 7, 2026)**: All decisions logged via `decision_logger.py` with format: `[TOKEN | STAGE | DECISION] REASON`
- **Stages**: DISCOVERY, SECURITY, CLUSTER, ENTRY_GATE, MONITORING, EXIT
- **Decisions**: ✅ PASS, ❌ BLOCK, 🎯 TP, 🛑 SL, ⚡ FORCE (no more 📚 LEARNING as of Jan 8, 2026)
- **Purpose**: 10-second queryability for debugging any token decision
- **Coverage**: entry_gates.py, layered_exit_system.py, pumpfun_security_gate.py

### UI/UX
A Flask-based web interface manages API endpoints.

### Backend and Infrastructure
The system is built on Flask with an event-driven, queue-based architecture, featuring self-healing design, API failure detection, circuit breakers, auto-restarts, and caching. PostgreSQL is used for data storage, including database-backed logging and JSON-based token memory. Critical fixes address Numpy serialization issues and ensure consistent saving of token exit data to the database. The minimum token age for discovery has been increased, and a fix prevents PumpSwap liquidity rug bypasses when the RugCheck API fails.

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