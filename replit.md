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

**AI Learning & Chart Analysis**: The ChartAnalyzer calculates support/resistance and Fibonacci levels. Structured chart analysis data (e.g., `lifecycle_stage`, `trend_direction`, `ai_confidence`) is stored for AI learning. The AI leverages 25 sub-factors across 5 categories. Diagonal trendline analysis detects descending resistance and ascending support.

**Security & Risk Management**: A multi-layer security gate integrates various adapters for rug protection, red flag filtering, LP lock verification, and real-time rug pull detection. This includes Pump.fun origin verification, DEX-aware liquidity lock checks, and a Holder Concentration Gate. If Helius API fails and cluster detection cannot verify wallet clusters, BUY signals are BLOCKED. Critical regression fixes ensure that tokens launched directly on PumpSwap without Pump.fun bonding curve confirmation are blocked, dangerous `indicators.get('rsi', 50)` defaults are removed, and all entry gates enforce hard blocks on ALL signals, not just BUY. Jan 3 fix: Pump.fun API 5xx errors (Cloudflare blocks) are now treated as soft failures - PumpSwap tokens are allowed with medium confidence when the API is unavailable.

**RugCheck LP Verification Fix (Jan 3 v2)**: CRITICAL fix for false LP burned detection. The old logic wrongly assumed `lpCurrentSupply=0` means LP is burned, but PumpSwap tokens show 0 supply even with billions of unlocked LP. Fix: (1) Removed broken "burned" detection - now only uses `lpBurnedPct` field from RugCheck API, (2) PRIORITIZE risks array "Large Amount of LP Unlocked: danger" as authoritative indicator - if RugCheck says LP is unlocked, BLOCK IT regardless of percentages. This prevents tokens with 0% locked LP from passing security.

**Duplicate Token Blocking Fix (Jan 3)**: Fixed bug where tokens were blocked after passing security, even if never signaled or monitored. The system now only blocks tokens where `was_signaled=True` OR `monitoring_started=True`, allowing retries for tokens that failed later in the pipeline.

**RSI Calculation (Jan 3 Fix)**: RSI is now calculated from real 1-minute candle data (59 candles from DexPaprika) instead of synthetic DexScreener data (4-5 points). This ensures entry gates receive accurate RSI values for overbought detection.

**Intelligent AI Exit System**: The `ai_exit_decision_engine` integrates advanced technical analysis for confluence-based profit-taking. It detects RSI bearish divergence, declining volume on rallies, accumulation zones, pattern completions, and Wyckoff Upthrusts.
- **Confluence Exit Scorer**: A proactive exit system that replaces reactive ATH DUMP exits with technical-level exits, utilizing Fibonacci Extension Targets. It scores 7 signals (Fib proximity, RSI divergence, volume exhaustion, resistance zone, trendline break, bearish pattern, time pressure). Features a TP Cooldown Logic, ROI-scaled HOLD override, time-based exit pressure, peak profit protection, and a hard trailing floor (unconditional safety net after +100% ROI).
- **Exhaustion Exit System (Jan 4, 2026)**: Anticipatory exit layer that sells INTO strength, not AFTER weakness. Runs BEFORE confluence scoring and BYPASSES HOLD override. Scores 4 signals: velocity decay (1hr vs 5min momentum), RSI flattening (RSI high but decelerating), parabolic momentum loss (relative slope reduction >40%), and ATH proximity with exhaustion. ROI-scaled thresholds: 150%+ needs 30pts, 100%+ needs 40pts, 80%+ needs 50pts. Single-fire per token (exhaustion_tp_fired flag). Maximum action is TP50 (never full exit from exhaustion alone). Expert diagnosis fix: MPGA held through +154% peak and only sold at +51%, losing 67% of gains.
- **Proactive Peak Protection (Jan 4, 2026)**: Damage control layer that runs after exhaustion check. Triggers TPs when drawdown from peak exceeds tiered thresholds: 200%+ peak = 20% drawdown trigger, 150%+ peak = 25%, 100%+ peak = 30%. Also bypasses HOLD override. Protects remaining gains when exhaustion layer didn't fire.
- **Real-Time Support Break Kill-Switch (Jan 4, 2026)**: Critical fix for $meme bug where bot held through 74K→44K crash. Chart data was cached for 5 minutes, so support break was never detected. Fix: Compares LIVE price directly against tracking_state.last_known_support_level, bypassing all cached data. If price is >5% below tracked support AND was previously above support → forces immediate 100% SELL, bypassing all HOLD overrides and AI scoring. 3-5% breach logs warnings for observability.
- **Support Kill-Switch Initialization Fix (Jan 4, 2026)**: Fixed bug where kill-switch never fired because `support_was_above` was never set to True. Now initializes `support_was_above=True` on first monitoring cycle when entry price is above detected support level, ensuring the kill-switch can properly detect when price crosses BELOW support.
- **TP Cooldown Prevention**: Implements a 3-minute cooldown between TPs to prevent clustering.
- **Hard Resistance TP Override**: Forces TP1 (25%) when price is within 5% of resistance and ROI > 30%.
- **Real-Time Support Break Detection**: Tracks and detects when the price crosses below the last known support level.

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