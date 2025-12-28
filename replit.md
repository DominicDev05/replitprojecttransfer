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
The system employs a multi-stage pipeline for token discovery, optimized filtering, automatic liquidity lock verification, social assessment, technical chart analysis (RSI, momentum, support/resistance, entry timing), expanded conviction scoring, probabilistic AI pattern similarity, and an AI consensus system with rejection learning. Signals are generated using a V2 Conviction Scoring system (SNIPER ≥9 points, EARLY_ENTRY ≥7 points), targeting ~10 signals daily. BUY signals require Confidence (≥65% AI), Conviction (≥60% weighted score), and Pattern (≥2 similar historical matches with ≥60% win rate - raised from 45% on Dec 26, 2025). Conviction scoring uses a weighted 5-factor model: Historical ROI (40%), Security (18%), S/R Levels (18%), Liquidity (12%), Social (12%). An Intelligent AI Exit System employs a 5-stage profit-taking pipeline with Smart Exit AI, Chart-Aware HOLD Boosts, Near-Entry Protection, dynamic scoring, adaptive check intervals, and multi-timeframe analysis. Exit logic is support-aware, preventing premature exits on dumps if the price is above support. A 20-Minute Age and Velocity Gate prevents entries into tokens that are too new or experiencing rapid, unsustainable pumps.

**Smart Entry Gates (Dec 26, 2025)**: Pre-SuperAI filtering system (`entry_gates.py`) to prevent bad entries. Gates run BEFORE SuperAI analysis:
1. **ATH Proximity Gate**: Blocks tokens within 25% of 24h ATH (already pumped)
2. **Volume Filter**: Requires $5K 5min volume OR 3% volume/MC ratio (ensures active trading)
3. **Technical Setup Gate**: Blocks tokens with descending resistance pressure (diagonal_pressure < -0.3) or price near resistance with far support

**Gate Behavior**: When gates fail, SuperAI still runs for LEARNING data collection, but BUY signals are downgraded to LEARNING. Key logs: `ENTRY GATE BLOCK`, `ENTRY GATE DOWNGRADE`. Win rate enforcement (≥60%) is handled by similarity_scorer.py, not entry_gates, since weighted win rate is calculated during pattern matching.

### UI/UX
The system utilizes a Flask-based web interface for managing API endpoints.

### Security & Risk Management
A multi-layer security gate (`PumpFunSecurityGate`) integrates various adapters for comprehensive rug protection, red flag filtering, LP lock verification, and real-time rug pull detection. Key features include Pump.fun origin verification, DEX-aware liquidity lock checks (PUMP.FUN, PUMPSWAP, RAYDIUM), and a Holder Concentration Gate that blocks tokens with excessive supply concentration (e.g., Top 1 holder > 35%, Top 3 > 55%, Top 5 > 65% after LP exclusion). DEX-aware cluster detection identifies potential insider accumulation (45% threshold for Pump.fun/PumpSwap, 25% for Raydium). A 3-state security system (PASS, UNKNOWN with penalty, BLOCK) reduces false positives.

### AI Learning & Chart Analysis
The ChartAnalyzer calculates explicit support/resistance and Fibonacci levels, including forward-looking resistance (Fibonacci Extensions, Psychological Levels, Percentage-based targets). Structured chart analysis data (e.g., `lifecycle_stage`, `trend_direction`, `ai_confidence`) is stored for AI learning. The AI leverages 25 sub-factors across 5 categories (Market, Technical, Social, Lifecycle, Security), including `dex_pair_count`, `price_velocity`, and `whale_activity_tier`. Entry metrics are persistently stored in `SignalHistory`, and exit signals are linked for accurate AI training. An ATH Guardrail and Loss Prevention Guardrail assist in earlier partial exits during significant dumps.

**Diagonal Trendline Analysis (Dec 26, 2025)**: Phase 1 implementation detects descending resistance and ascending support trendlines via pivot high/low extraction and linear regression. Breakout detection identifies bullish (resistance break) and bearish (support break) diagonal patterns. Diagonal pressure (-1 to +1) is integrated into the danger index (9% weight, rebalanced) and stored in ExitChartPatterns for AI learning. Key log: `DIAGONAL_RESISTANCE_DETECTED`. Data flow: chart_analyzer → token_data → TrackingState → ExitChartPatterns (diagonal_pressure, diagonal_breakout_type, descending_resistance_slope, ascending_support_slope).

**Diagonal Detection Fix (Dec 26, 2025)**: CRITICAL BUG FIXED - Diagonal detection was returning 0.00 pressure because it only had 4-5 data points (synthesized from DexScreener percentage changes). The algorithm needs ≥20 data points for pivot detection and linear regression. Fix: Added `get_1m_candle_history()` in chart_analyzer.py that fetches REAL 1m OHLCV candles from Birdeye API (primary) with interpolated DexScreener fallback. Now gets 120 candles instead of 4-5. Key logs: `📊 BIRDEYE OHLCV: Got X REAL 1m candles` or `📊 INTERPOLATED: Generated X pseudo-candles`. Requires BIRDEYE_API_KEY environment variable for best results.

**Birdeye Candles Expanded (Dec 26, 2025)**: Extended the 120 real candle data to benefit the entire AI system:
1. **TechnicalPatternAnalyzer** (`technical_pattern_analyzer.py`): Updated `_get_extended_price_history()` to use Birdeye OHLCV - enables accurate chart pattern detection (head & shoulders, triangles, double tops) with real data instead of 5-6 synthetic points.
2. **Entry AI Learning** (`models.py` + `super_ai_engine.py`): Added 8 new columns to EntryChartPatterns: `diagonal_pressure`, `descending_resistance`, `descending_resistance_slope`, `ascending_support`, `ascending_support_slope`, `diagonal_breakout_type`, `resistance_proximity`, `support_proximity`. Now saves diagonal trendline data for each BUY/LEARNING signal, enabling AI to learn which diagonal setups led to wins vs losses.
3. **Data Flow**: chart_analyzer → token_data → super_ai_engine → EntryChartPatterns → AI Learning.

**Cohort Fingerprint (Dec 26, 2025)**: Added `resistance_proximity` (separate from support_proximity) and `diagonal_pressure_state` (bullish/neutral/bearish) to cohort hash via `classify_resistance_proximity()` and `classify_diagonal_pressure()` in exit_cohort_aggregator.py for improved historical pattern matching.

**Known Issue (Dec 26, 2025)**: exit_cohort_penalties table remains empty because exit_learning_checkpoints has no rows. Root cause: Only 1 exit_signal exists in development database (from Nov 16, 2025). Production deployment may have more data. Cohort penalty aggregation will work once exit_signals are being generated.

**TechnicalExitGuard (Dec 27, 2025)**: Pattern-aware exit protection system (`technical_exit_guard.py`) that prevents premature exits by checking technical analysis BEFORE allowing TP/SELL signals.

Core Philosophy: "Nobody exits just because it dumped X% - they check the CHART first."

Key Features:
1. **Support Zone Protection**: At/near support = DEFAULT BLOCK exit unless bearish evidence exists (H&S, double top, descending triangle, support break, bearish trendline)
2. **Consecutive TP Prevention**: Blocks stacking TPs at same support zone (min 5 min spacing required) - prevents situations like PIMP where TP2+TP3 fired 1 min apart at support then token 3x'd
3. **Pattern-Aware Decisions**: Uses TechnicalPatternAnalyzer to detect triangles, H&S, double tops/bottoms and classify as bullish/bearish/consolidating
4. **Historical Learning**: Queries ExitSignal.post_exit_performance to see if similar exits were premature (>20% pump after exit = bad exit)

Integration: Called from ai_exit_decision_engine._select_best_action() BEFORE finalizing partial/full exits. If TechnicalExitGuard blocks, action is overridden to HOLD.

Key Logs: `🛡️ TECHNICAL GUARD OVERRIDE`, `🛡️ TECHNICAL GUARD [BLOCK/ALLOW]`

**Technical Structure Entry Gate (Dec 27, 2025)**: Added Gate 5 to entry_gates.py requiring visible technical structure before allowing entries:
- Tokens need at least ONE of: support level, ascending trendline, or chart pattern
- Blocks pure pump-and-dump entries with no structure (examples: Mochi, Bean, Candy, SAFU)
- Key log: `NO_STRUCTURE: No support/trendline/pattern detected (pump-and-dump risk)`

**Smart Confluence-Based Profit Taking (Dec 28, 2025)**: Advanced technical analysis integration in `ai_exit_decision_engine._score_hold_action()` that uses confluence of signals rather than arbitrary percentage targets.

Key Exit Signals:
1. **RSI Bearish Divergence**: Price makes higher highs but RSI makes lower highs = momentum fading. Strong (-0.40), Moderate (-0.25), Weak (-0.10) hold penalties.
2. **Volume Declining on Rallies**: Price rising but volume decreasing = distribution/weak trend. -0.30 hold penalty when detected.
3. **Accumulation Zone Detection**: Range-bound price action with higher lows = hold for breakout. Up to +0.35 hold boost, extra +0.15 when breakout imminent.
4. **Pattern Completion**: Double tops, head & shoulders, descending triangles, rising wedges detected via TechnicalPatternAnalyzer. Adds to confluence count.
5. **Wyckoff Upthrust Detection**: False breakout above resistance (ATH ROI >50% followed by >10% dump) = distribution top signal.

Confluence-Based Exit Logic at Resistance:
- At resistance (<5% away) with 3+ bearish signals = STRONG exit pressure (-0.50 hold penalty)
- At resistance with 2 bearish signals = MODERATE exit pressure (-0.30)
- At resistance with 1 bearish signal = WEAK exit pressure (-0.15)
- At resistance with NO bearish confluence = HOLD for potential breakout

Key Logs: `📈 ACCUMULATION ZONE HOLD BOOST`, `⚠️ STRONG BEARISH RSI DIVERGENCE`, `⚠️ DISTRIBUTION WARNING`, `🎯 STRONG EXIT CONFLUENCE AT RESISTANCE`, `⚠️ BEARISH PATTERN`

New Methods Added:
- `chart_analyzer.detect_accumulation_zone()` - Detects range-bound consolidation with higher lows
- `chart_analyzer.detect_rsi_divergence()` - Detects bearish/bullish RSI divergence
- `chart_analyzer.analyze_volume_trend()` - Detects distribution warnings vs healthy rallies
- `technical_pattern_analyzer._detect_wedge_pattern()` - Detects rising wedge (bearish) and falling wedge (bullish)

### Backend and Infrastructure
The system is built on Flask with an event-driven, queue-based architecture, featuring self-healing design with API failure detection, circuit breakers, auto-restarts, and caching. It supports offline operation via persistent storage. PostgreSQL is used for data storage, including database-backed logging and JSON-based token memory with three-layer deduplication.

## External Dependencies

### Primary APIs
-   **DexScreener API**: Token discovery, real-time price, liquidity lock verification.
-   **TweetScout API**: Social media verification and engagement.
-   **GoPlus API**: Token security analysis.
-   **Solana Tracker API**: Real-time token data and market validation.
-   **RugCheck API**: (Specific to PumpSwap) LP verification.

### Secondary APIs & Fallbacks
-   **BirdEye API**: Fallback for token price and metadata.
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