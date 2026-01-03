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
The system employs a multi-stage pipeline for token discovery, filtering, liquidity lock verification, social assessment, technical chart analysis (RSI, momentum, support/resistance, entry timing), expanded conviction scoring, probabilistic AI pattern similarity, and an AI consensus system with rejection learning. BUY signals require Confidence (≥65% AI), Conviction (≥60% weighted score), and Pattern (≥3 similar historical matches with ≥60% win rate). Conviction scoring uses a weighted 5-factor model: Historical ROI (40%), Security (18%), S/R Levels (18%), Liquidity (12%), Social (12%). An Intelligent AI Exit System employs a 5-stage profit-taking pipeline with Smart Exit AI, Chart-Aware HOLD Boosts, Near-Entry Protection, dynamic scoring, adaptive check intervals, and multi-timeframe analysis. Exit logic is support-aware, preventing premature exits on dumps if the price is above support. A 20-Minute Age and Velocity Gate prevents entries into tokens that are too new or experiencing rapid, unsustainable pumps.

**Smart Entry Gates**: A pre-SuperAI filtering system prevents bad entries by blocking tokens within 25% of 24h ATH, requiring minimum volume ($5K 5min volume OR 3% volume/MC ratio), and blocking tokens with descending resistance pressure or price near resistance with far support. A "Technical Structure Entry Gate" requires at least one of: support level, ascending trendline, or chart pattern. Entry gates also validate support quality (minimum 2 touches per level). When gates fail, SuperAI still runs for LEARNING data collection, but BUY signals are downgraded to LEARNING.

**RSI Overbought Entry Gate (Jan 1, 2026)**: CRITICAL filter to prevent entering at pump peaks. Blocks entry when RSI > 80 (extremely overbought = high dump risk). For memecoins, RSI 80 is used instead of the traditional 70 threshold due to higher volatility. This catches pump-and-dumps at their peak before the crash. **Jan 2, 2026 CRITICAL**: FAIL-CLOSED mode - now blocks entry when RSI data is unavailable (previously failed open, allowing bad entries like FISHFEES).

**Wyckoff-Lite Structure Gate (Dec 29, 2025, Fixed Jan 1, 2026)**: A pump-and-dump detection system (`structure_gate.py`) that uses Wyckoff accumulation principles adapted for memecoin volatility. Now properly wired into the entry pipeline via `chart_analyzer.py` passing candle_data. Key features:
- **Consolidation Ratio**: Measures sideways price action vs vertical movement (minimum 15% consolidation required) - NO SIDEWAYS = BLOCK
- **Pump Speed Detection**: Flags tokens with extreme pump speed (>100%/min = pure pump-dump) - VERTICAL SPIKE = BLOCK
- **Support Touch Counter**: Counts support level formations (support = multiple price bounces) - NO SUPPORT = BLOCK
- **Base Width Analysis**: Measures the accumulation phase width (minimum 3 candles) - NO BASE = BLOCK
- **Score-Based System**: 0-25 = BLOCK (pure pump-dump), 26-50 = LEARNING only, 51-75 = normal, 76-100 = priority
- **Key Question**: "Did this token build ANY base before pumping, or did it just spike vertically?"
- **Jan 1, 2026 Fix**: Now receives 120 real 1-minute OHLCV candles via chart_analyzer
- **Jan 2, 2026 CRITICAL**: FAIL-CLOSED mode - blocks entry when candle data unavailable (previously failed open)

**Continuation Probability Gate (Jan 3, 2026)**: A late-stage pump filter (`continuation_gate.py`) that blocks entries into tokens that have already pumped significantly with no reset structure. Unlike the Wyckoff gate which looks at accumulation patterns, this gate specifically asks: "After this pump, is there continuation potential?" Key features:
- **Volatility-Adjusted Pump Detection**: Detects pumps relative to normal volatility (2.5x normal = pump), avoiding over-triggering on naturally volatile tokens
- **Higher Low Check**: Price dipped after peak but held above prior swing low = bullish reset
- **Base Formation**: 4+ candles of consolidation (<20% range) = healthy pause
- **Volume Reset**: Volume compression (stable low volume) vs monotonic decay (distribution)
- **Reclaim Detection**: Price dropped below key level then recovered = buying pressure
- **Decision Logic**: No pump = ALLOW (early entry), Pump + reset = ALLOW, Pump + no reset = BLOCK
- **Fail-Closed**: Blocks when candle data unavailable or analysis errors

**AI Learning & Chart Analysis**: The ChartAnalyzer calculates support/resistance and Fibonacci levels. Structured chart analysis data (e.g., `lifecycle_stage`, `trend_direction`, `ai_confidence`) is stored for AI learning. The AI leverages 25 sub-factors across 5 categories. Entry metrics are stored in `SignalHistory`, and exit signals are linked for AI training. Diagonal trendline analysis detects descending resistance and ascending support, integrated into the danger index and stored for AI learning. Birdeye API provides real 1m OHLCV candles for accurate chart pattern detection and AI learning.

**Security & Risk Management**: A multi-layer security gate integrates various adapters for rug protection, red flag filtering, LP lock verification, and real-time rug pull detection. Key features include Pump.fun origin verification, DEX-aware liquidity lock checks, and a Holder Concentration Gate that blocks tokens with excessive supply concentration. DEX-aware cluster detection identifies potential insider accumulation. If Helius API fails and cluster detection cannot verify wallet clusters, BUY signals are now entirely BLOCKED (not just penalized).

**Intelligent AI Exit System**: The `ai_exit_decision_engine` integrates advanced technical analysis for confluence-based profit-taking. It detects RSI bearish divergence, declining volume on rallies, accumulation zones, pattern completions (double tops, H&S, descending triangles, rising wedges), and Wyckoff Upthrusts. Exit logic uses these signals to generate hold boosts or penalties, preventing premature exits at support zones (`TechnicalExitGuard`).

**Confluence Exit Scorer (Dec 29, 2025, Major Fix Jan 3, 2026)**: A proactive exit system (`confluence_exit_scorer.py`) replaces reactive ATH DUMP exits with technical-level exits. Key features:
- **Fibonacci Extension Targets**: TP at 1.618/2.618/3.618 Fib extension levels instead of waiting for ATH dumps
- **Multi-Signal Confluence**: Now scores 7 signals (110 pts max): Fib proximity (15pts), RSI divergence (20pts), volume exhaustion (15pts), resistance zone (15pts), trendline break (20pts), bearish pattern (15pts), **time pressure (10pts - NEW)**
- **TP Cooldown Logic**: Prevents consecutive TPs until price makes NEW high above last TP level
- **HOLD Override**: Bullish continuation patterns subtract points, BUT now **ROI-scaled** (Jan 3, 2026 fix): -30pts at low ROI, only -5pts at 200%+ ROI to allow profit-taking
- **Memecoin Adjustments**: RSI threshold 80 (not 70), wider Fib tolerance (±8%)
- **Time-Based Exit Pressure (Jan 3, 2026)**: Memecoins are time-sensitive - adds +5-10 pts exit pressure for positions >30min in profit
- **Peak Profit Protection (Jan 3, 2026)**: Forces TP when giving back significant gains (30%+ loss from 200%+ peak = immediate TP)
- **Hard Trailing Floor (Jan 3, 2026)**: UNCONDITIONAL safety net - after +100% ROI, never allows more than 40% giveback. Forces full exit if breached.
- **Structured TP Logging (Jan 3, 2026)**: Every exit decision logs ROI, MaxROI, Score, Signals, HoldPenalty, FinalAction, Trigger for debugging

**Database Persistence Fix (Jan 3, 2026)**: Fixed critical bug where ~45% of tokens with completed exits were NOT being saved to token_performance table. Root causes:
- **Duplicate Write Path**: token_monitoring_manager._send_take_profit_signal was duplicating the ExitSignal write already done by unified_sender, causing Flask app context errors
- **Fix Applied**: Removed duplicate ORM insert block in token_monitoring_manager; unified_sender._record_exit_to_database is now the single authoritative write path
- **Context Wrapper**: Added _run_update_with_context() wrapper to ensure _update_token_performance always runs inside a Flask app context, fixing "Working outside of application context" errors

**Distribution Phase Entry Block (Jan 3, 2026)**: Added `_detect_distribution_phase()` to Continuation Gate to catch tokens entering during dump phase. Key fixes:
- Detects lower highs + lower lows after pump peak = distribution phase = BLOCK
- Only analyzes POST-pump candles for reset signals (fixes bug where pre-pump consolidation was counted)
- Increased min_reset_signals from 1 to 2 for stronger confirmation
- Expected impact: Blocks HEYGROK, TWI, GROKROT, DOT type entries during dump phase

**TP Cooldown Prevention (Jan 3, 2026)**: Added 3-minute cooldown between TPs to prevent clustering. Key changes:
- Uses `last_tp_time` field to track when last TP fired
- If cooldown not elapsed (180s), skips TP and waits for next cycle
- Expected impact: Prevents TRAX, Marlee pattern where all 3 TPs fired at same bad price

**Hard Resistance TP Override (Jan 3, 2026)**: Added `_check_hard_resistance_tp()` to force TP at major resistance levels. Key features:
- Forces TP1 (25%) when price within 5% of resistance AND ROI > 30%
- Returns early before normal confluence scoring
- Tracks `consumed_resistance_levels` to prevent re-firing at same level
- Expected impact: Forces profit-taking at whitepaper, TRAX resistance zones

**Real-Time Support Break Detection (Jan 3, 2026)**: Added tracking for support level breaks. Key changes:
- Tracks `last_known_support_level` to lock support when price is above it
- Detects CROSSING below locked support (not just current ChartAnalyzer support)
- Sets `support_break_detected` flag to prevent re-triggering
- Expected impact: Catches Kurumi, whitepaper support breaks immediately

### UI/UX
The system utilizes a Flask-based web interface for managing API endpoints.

### Backend and Infrastructure
The system is built on Flask with an event-driven, queue-based architecture, featuring self-healing design with API failure detection, circuit breakers, auto-restarts, and caching. It supports offline operation via persistent storage. PostgreSQL is used for data storage, including database-backed logging and JSON-based token memory with three-layer deduplication.

## External Dependencies

### Primary APIs
-   **DexScreener API**: Token discovery, real-time price, liquidity lock verification.
-   **TweetScout API**: Social media verification and engagement.
-   **GoPlus API**: Token security analysis.
-   **Solana Tracker API**: Real-time token data and market validation.
-   **RugCheck API**: LP verification (specific to PumpSwap).

### Secondary APIs & Fallbacks
-   **DexPaprika API** (Jan 2, 2026): PRIMARY for OHLCV candle data - 100% FREE, no API key required!
-   **BirdEye API**: Fallback for OHLCV data (paid, used only if DexPaprika fails).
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