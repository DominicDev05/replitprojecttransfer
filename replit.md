# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot for Pump.fun tokens. Its primary purpose is to achieve significant positive ROI and minimize losses by leveraging AI learning, historical pattern analysis, and advanced filtering. The system focuses on identifying reliable trading signals, particularly for tokens with verified locked liquidity to mitigate rug pull risks. The overarching vision is to establish itself as a leading autonomous trading solution within the Pump.fun ecosystem, capitalizing on early-stage opportunities through robust risk management and sustained profitability.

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
The system employs a multi-stage pipeline for token discovery, filtering, liquidity lock verification, social assessment, technical chart analysis, expanded conviction scoring, probabilistic AI pattern similarity, and an AI consensus system with rejection learning. BUY signals require Confidence (≥65% AI), Conviction (≥60% weighted score), and Pattern (≥3 similar historical matches with ≥60% win rate). Conviction scoring uses a weighted 5-factor model: Historical ROI (40%), Security (18%), S/R Levels (18%), Liquidity (12%), Social (12%).

**Smart Entry Gates**: A pre-SuperAI filtering system blocks entries for tokens within 25% of 24h ATH, requires minimum volume ($5K 5min volume OR 3% volume/MC ratio), and blocks tokens with descending resistance or price near resistance with far support. A "Technical Structure Entry Gate" requires a support level, ascending trendline, or chart pattern, validating support quality (minimum 2 touches per level). When gates fail, SuperAI still runs for LEARNING data collection, but BUY signals are downgraded to LEARNING.

**Structure Gate HARD Block (Jan 4, 2026 Fix)**: Critical fix after niggerfish incident where NO_STRUCTURE token passed as LEARNING, got monitored, and crashed -90%. Structure Gate now operates as HARD block - tokens with NO_STRUCTURE or PURE_PUMP detection are completely blocked (no LEARNING signals sent). This prevents pump-and-dump tokens from wasting monitoring resources.
- **RSI Overbought Entry Gate**: Blocks entry when RSI > 80 to prevent buying at pump peaks. Operates in FAIL-CLOSED mode, blocking entry when RSI data is unavailable.
- **Wyckoff-Lite Structure Gate**: Detects pump-and-dump schemes using adapted Wyckoff accumulation principles. Features include consolidation ratio, pump speed detection, support touch counter, and base width analysis. Operates in FAIL-CLOSED mode, blocking entry when candle data is unavailable.
- **Continuation Probability Gate**: A late-stage pump filter that blocks entries into tokens that have already pumped significantly without a proper reset structure. It checks for volatility-adjusted pump detection, higher low checks, base formation, volume reset, and reclaim detection. Operates in FAIL-CLOSED mode.
- **Distribution Phase Entry Block**: Detects lower highs + lower lows after a pump peak, indicating a distribution phase, and blocks entry.
- **Holder Concentration Gate (Jan 7, 2026 Tightened)**: Re-enabled with LP-aware thresholds: 25% single wallet (was 35%), 45% top 3 wallets, 55% top 5 wallets, 55% top 10 wallets. LP addresses are excluded from concentration calculations. Operates in FAIL-CLOSED mode.
- **Pump Speed HARD BLOCK (Jan 7, 2026)**: Blocks tokens that pumped too fast: +80% in <20 minutes OR +120% in <40 minutes triggers immediate BLOCK. Prevents buying into late-stage pumps.
- **Base Formation HARD Requirement (Jan 7, 2026)**: Tokens without a proper base formation (has_base=False from Wyckoff gate) are HARD BLOCKED regardless of other scores. Integrated with structure_gate.py.

**AI Learning & Chart Analysis**: The ChartAnalyzer calculates support/resistance and Fibonacci levels. Structured chart analysis data (e.g., `lifecycle_stage`, `trend_direction`, `ai_confidence`) is stored for AI learning. The AI leverages 25 sub-factors across 5 categories. Diagonal trendline analysis detects descending resistance and ascending support.

**Security & Risk Management**: A multi-layer security gate integrates various adapters for rug protection, red flag filtering, LP lock verification, and real-time rug pull detection. This includes Pump.fun origin verification, DEX-aware liquidity lock checks, and a Holder Concentration Gate. If Helius API fails and cluster detection cannot verify wallet clusters, BUY signals are BLOCKED. Critical regression fixes ensure that tokens launched directly on PumpSwap without Pump.fun bonding curve confirmation are blocked, dangerous `indicators.get('rsi', 50)` defaults are removed, and all entry gates enforce hard blocks on ALL signals, not just BUY. Jan 3 fix: Pump.fun API 5xx errors (Cloudflare blocks) are now treated as soft failures - PumpSwap tokens are allowed with medium confidence when the API is unavailable.

**RugCheck LP Verification Fix (Jan 3 v2)**: CRITICAL fix for false LP burned detection. The old logic wrongly assumed `lpCurrentSupply=0` means LP is burned, but PumpSwap tokens show 0 supply even with billions of unlocked LP. Fix: (1) Removed broken "burned" detection - now only uses `lpBurnedPct` field from RugCheck API, (2) PRIORITIZE risks array "Large Amount of LP Unlocked: danger" as authoritative indicator - if RugCheck says LP is unlocked, BLOCK IT regardless of percentages. This prevents tokens with 0% locked LP from passing security.

**Duplicate Token Blocking Fix (Jan 3)**: Fixed bug where tokens were blocked after passing security, even if never signaled or monitored. The system now only blocks tokens where `was_signaled=True` OR `monitoring_started=True`, allowing retries for tokens that failed later in the pipeline.

**RSI Calculation (Jan 3 Fix)**: RSI is now calculated from real 1-minute candle data (59 candles from DexPaprika) instead of synthetic DexScreener data (4-5 points). This ensures entry gates receive accurate RSI values for overbought detection.

**THREE-LAYER EXIT ARCHITECTURE (Jan 7, 2026)**: Expert-approved professional memecoin exit system that trades like a distribution trader. Philosophy: "Selling is normal once extended. Holding must be earned." Replaces the legacy confluence-only approach with a strict priority system.

**Layer 0 - ROI Autopilot**: Hard guarantees (non-negotiable). +75%→TP15, +120%→TP25 (cum 40%), +180%→TP35 (cum 75%), +250%→TP25 (exit unless new ATH). These ALWAYS execute.

**Layer 1 - Anticipatory Exit**: Sells INTO strength at ROI ≥60%. ROI-scaled signal requirements: 60-120% needs 3 signals, 120-200% needs 2 signals, 200%+ needs 1 signal. Signals: velocity_decay, rsi_flattening, parabolic_structure, near_session_high, first_lower_high, failed_continuation. NO HOLD override allowed.

**Layer 2 - Contextual Exit**: Structure weakening detection at ROI ≥30%. Triggers: descending_resistance, resistance_rejection, failed_higher_high, repeated_support_tests. Needs 2+ signals for TP25-50.

**Layer 3 - Defensive Exit**: Three-tier stop-loss (Jan 7, 2026 TIGHTENED - user requirement max 15% loss): -15% if ROI<50% (base tier), -10% if ROI>=50% (had profits), -8% if ROI>=100% (had huge profits). Support break detection. This layer should almost NEVER be the first exit.

**HOLD Authority Rules (Jan 7, 2026)**: HOLD must EARN the right to override exits. HOLD is BLOCKED when: ROI≥80% (no authority), ROI 60-80% without Continuation Proof (new high in 2 candles OR volume expanding OR breakout pattern), drawdown from peak >10%, momentum decelerating, lower high detected.

**LEARNED HOLD BOOST Disabled (Jan 7, 2026)**: The legacy +0.488 learned hold boost that blocked all exits is now disabled at ROI≥60%. All HOLD boosts (learned, chart-aware, activity, stable grower) are disabled at ROI≥80%.

**Strong Bullish Momentum Fix (Jan 7, 2026)**: The "Strong bullish momentum - holding" override that fired during dumps is now validated: requires drawdown<10% from peak, no lower highs detected, and ROI<80%. Invalid momentum is blocked with logging.

**Support Telemetry Initialization (Jan 7, 2026)**: Critical fix for Layer 3 support break detection. When monitoring starts, ChartAnalyzer is called to initialize `last_known_support_level` and `support_was_above` in TrackingState. Previously these fields were always empty (None), causing support break detection to never trigger. Layers 1-3 now use tracking_state data instead of empty context defaults.

**TP Spacing Rule**: Blocks new TP for 2 candles minimum (4 minutes) after any TP to prevent clustering.

**Structured Logging**: All layer decisions use format `[TOKEN | MONITORING | LAYER | RESULT]` with signals and reasons.

**Legacy Systems Preserved**: Confluence Exit Scorer, Exhaustion Exit System, Proactive Peak Protection, Real-Time Support Break Kill-Switch, Hard Trailing Floor still run as fallbacks after the layered system.

### UI/UX
The system utilizes a Flask-based web interface for managing API endpoints.

### Backend and Infrastructure
The system is built on Flask with an event-driven, queue-based architecture, featuring self-healing design with API failure detection, circuit breakers, auto-restarts, and caching. It supports offline operation via persistent storage. PostgreSQL is used for data storage, including database-backed logging and JSON-based token memory with three-layer deduplication. A critical bug fix ensures that token exit data is consistently saved to the performance table.

**Numpy Serialization Fix (Jan 4, 2026)**: Critical fix for "schema 'np' does not exist" PostgreSQL errors. numpy.float64 values were being serialized as literal 'np.float64(...)' strings. Added sanitize_for_db() and sanitize_dict_for_db()/sanitize_list_for_db() helper functions with recursive list/tuple/dict handling to convert all numpy types to native Python types before database insertion. Applied to both ExitSignal (unified_sender.py) and ExitChartPatterns (ai_exit_decision_engine.py) inserts.

**Exit Signal Database Write Fix (Jan 6, 2026)**: CRITICAL fix for exit_signals and token_performance tables not updating since Nov 16, 2025. Root cause: The Nov 29 "fix" that removed nested `app.app_context()` from `_record_exit_to_database()` broke all database writes because callers (TokenMonitoringManager async tasks) don't have an active Flask context. Solution: Created `_run_exit_write_with_context()` wrapper that opens Flask app context PER RETRY ATTEMPT (not around retry loop). This pattern handles engine disposal during retries and matches `_run_update_with_context` pattern. All exit signals and token performance data are now properly persisted to the database.

**Token Age Filter Update (Jan 6, 2026)**: Increased minimum token age from 30 minutes to 1 hour (min_age_minutes: 60) in solana_tracker_filtered_discovery.py to give tokens more time to stabilize before discovery.

**PumpSwap Liquidity Rug Bypass Fix (Jan 6, 2026)**: Fixed security vulnerability where native PumpSwap tokens (not graduated from Pump.fun) could bypass liquidity verification when RugCheck API returned 5xx errors. Solution: Added 'pump' address suffix verification as fallback - tokens ending in 'pump' are allowed (proves Pump.fun origin), tokens without suffix are BLOCKED when API fails. This prevents liquidity rugs like BnCnTzpu from passing security.

## External Dependencies

### Primary APIs
-   **DexScreener API**: Token discovery, real-time price, liquidity lock verification.
-   **TweetScout API**: Social media verification and engagement.
-   **GoPlus API**: Token security analysis.
-   **Solana Tracker API**: Real-time token data and market validation.
-   **RugCheck API**: LP verification (specific to PumpSwap).
-   **DexPaprika API**: PRIMARY for OHLCV candle data.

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