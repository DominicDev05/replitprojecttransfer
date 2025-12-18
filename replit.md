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

### Core Pipeline
The system employs a multi-stage pipeline encompassing token discovery, optimized filtering, automatic liquidity lock verification, a social assessment bonus system, technical chart analysis (RSI, momentum, support/resistance, entry timing), expanded conviction scoring, probabilistic AI pattern similarity, and an AI consensus system. It also integrates an AI rejection learning system for continuous improvement.

### Social Media Verification
Social media verification acts as a bonus system, not a strict gate. Tokens lacking social data are still evaluated by AI based on chart patterns and historical similarity. Available social data provides confidence boosts: Strong (≥75 score) = +15%, Moderate (≥50) = +10%, Weak (≥25) = +5%, Minimal (<25) = +0%.

### DEX-Aware Security Gate
The security gate features a 4-layer verification system:

**Layer 0: Pump.fun Origin Verification (Dec 12, 2025)**
- **CRITICAL**: ALL tokens must have originated on Pump.fun bonding curve
- Queries `frontend-api.pump.fun/coins/{address}` to verify token exists in Pump.fun database
- Blocks tokens that were created directly on Raydium (like TAYLOR rug)
- Only tokens that went through Pump.fun's bonding curve are allowed
- Graduated tokens (now on PumpSwap/Raydium) are allowed if they passed through Pump.fun first

**DEX-specific liquidity lock verification:**
-   **PUMP.FUN TOKENS**: Liquidity is guaranteed locked by the bonding curve. Holder concentration checks use LP exclusion (skip top 2 holders).
-   **PUMPSWAP TOKENS**: Utilizes RugCheck API for LP verification. Requires `lpLockedPct >= 95%` to pass. Unlocked or unknown states incur penalties or blocks.
-   **RAYDIUM TOKENS**: Must have Pump.fun origin AND explicit LP lock proof. Blocks Raydium-native tokens entirely.
All DEXes apply security checks for freeze authority revocation and honeypot detection.

### Holder Concentration Gate (Dec 12, 2025 - RIPALON Fix)
**CRITICAL**: Blocks tokens where too few wallets control too much supply, preventing insider dump rugs.
- **LP Exclusion**: Top 2 holders (Pump.fun) or top 1 holder (Raydium) excluded as LP/bonding curve
- **Thresholds (after LP exclusion)**:
  - Top 1 REAL holder > 35% → BLOCK
  - Top 3 REAL holders > 55% → BLOCK
  - Top 5 REAL holders > 65% → BLOCK
- **Log Keywords**: `HOLDER CONCENTRATION BLOCKED`, `CONCENTRATION PASSED`

### DEX-Aware Cluster Detection
-   Pump.fun/PumpSwap: 45% cluster threshold.
-   Raydium: 25% cluster threshold.
Known pump.fun distributor addresses are whitelisted. Wallet clusters block only if a clustered wallet has sold or transferred to DEX; otherwise, a confidence penalty is applied.

### Backend and Infrastructure
Built on Flask with an event-driven, queue-based architecture, featuring a self-healing design with API failure detection, circuit breakers, auto-restarts, and caching. Supports offline operation via persistent storage. PostgreSQL connections include retry logic and database-backed logging. Data storage uses JSON-based token memory, tracking, and three-layer deduplication.

### Security & Risk Management
A 3-layer `PumpFunSecurityGate` integrates `GoPlusAdapter`, `OnChainAuthorityInspector`, and `HolderConcentrationAnalyzer`. It includes comprehensive rug protection, red flag filtering, a signal security monitor, post-pump detection, LP lock verification, ATH tracking, an anti-dump system with phased exits, a hard drawdown guard, and real-time rug pull detection. A 3-state security system (PASS, UNKNOWN with penalty, BLOCK) reduces false positives from API failures. `LEARNING` signals receive reduced security penalties for data collection. Security snapshots are stored for AI training.

### Signal Generation & Exit System
Signals are generated using a V2 Conviction Scoring system (SNIPER ≥9 points, EARLY\_ENTRY ≥7 points), targeting ~10 signals daily. BUY signals require all three gates to pass:
1.  **Confidence Gate**: ≥65% AI confidence.
2.  **Conviction Gate**: ≥9 points conviction score.
3.  **Pattern Gate**: ≥5 similar historical matches AND ≥60% win rate.
AI confidence tiers are BUY, LEARNING, and Rejected. An Intelligent AI Exit System employs a 5-stage profit-taking pipeline with a Smart Exit AI and Chart-Aware HOLD Boosts, Near-Entry Protection, dynamic scoring, adaptive check intervals, and multi-timeframe analysis.

**Support-Aware Exit Logic (Dec 12, 2025 - PEPELVIN Fix)**
- Exit decisions now respect support/resistance levels before triggering
- **ABOVE SUPPORT**: Don't exit on -25% ATH dump if price is still above support → Wait for support test
- **AT SUPPORT**: High alert, small exit penalty, watching for break
- **SUPPORT BROKEN**: Add exit penalty, exit recommended
- This prevents premature exits before support tests and allows bounce opportunities
- Log keywords: `ABOVE SUPPORT`, `AT SUPPORT`, `SUPPORT BROKEN`

**20-Minute Age + Velocity Gate (Dec 13, 2025 - Pump Top Fix)**
- Problem: Bot was buying at the TOP of pump and dumps (LIGHTSOFF, Headache, Barbie67)
- Solution: Two-layer protection against pump tops:
  - **Minimum Age Filter**: Tokens must be ≥20 minutes old before entry (was 5 minutes)
  - **Velocity Gate**: Block BUY when h1_change > +250% AND age < 25 minutes
- Velocity gate also blocks BUY when age is UNKNOWN and h1_change > 250% (safety precaution)
- LEARNING signals get warnings but continue for data collection
- **Files**: `solana_tracker_filtered_discovery.py` (min_age_minutes=20), `start_bot.py` (velocity gate)
- **Log Keywords**: `VELOCITY GATE BLOCKED`, `VELOCITY_GATE_BUY_BLOCKED`, `VELOCITY_GATE_AGE_UNKNOWN`

### Chart Analysis and AI Learning
The ChartAnalyzer calculates explicit support/resistance and Fibonacci levels. Structured chart analysis columns (`lifecycle_stage`, `trend_direction`, `trend_score`, `ai_confidence`, `conviction_score`, `peak_distance_pct`, `h1_change`, `entry_confidence`) are added to database tables (`discovered_tokens`, `signal_history`, `entry_chart_patterns`, `token_performance`) for AI learning. Detailed `similarity_breakdown` (per-category scores) and `conviction_breakdown` are stored.

**25 AI Learning Sub-Factors (Updated Dec 9, 2025):**
- **Market (5)**: market_cap, liquidity_ratio, volume, vol_mc_ratio, dex_pair_count
- **Technical (7)**: candlestick, chart_formation, trend, entry_position, rsi_signal, fibonacci, price_velocity
- **Social (4)**: social_score, tweets, users, influencer_presence
- **Lifecycle (5)**: token_age, lifecycle_stage, peak_distance_pct, distance_from_support_pct, distance_from_resistance_pct
- **Security (4)**: holder_concentration, lp_lock_status, wallet_cluster_risk, whale_activity_tier

**New Sub-Factors (Dec 9, 2025):**
- **dex_pair_count**: Number of DEX trading pairs from DexScreener (more pairs = better liquidity routes)
- **price_velocity**: Rate of price change per hour (price_velocity_h1, price_velocity_h6) for momentum analysis
- **whale_activity_tier**: Large holder behavior pattern (accumulation/neutral/distribution) derived from holder concentration

A `detail_matrix` tracks these 25 sub-factors across 5 categories for granular AI learning, including `pattern_stats` for candlestick and chart formations. Entry metrics are persistently stored in `SignalHistory` to ensure accurate AI training data. Exit signals are correctly linked to entry signals via `monitoring_session_id`.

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

## Known Issues & Bug Fixes

### AI Confidence Reverse Correlation (Dec 17, 2025 - CRITICAL)
**STATUS: FIXED**

Performance data showed REVERSE correlation between AI confidence and outcomes:
| Confidence Tier | Trades | Win Rate | Avg ROI |
|-----------------|--------|----------|---------|
| High (80%+)     | 10     | 30.0%    | -1.0%   |
| Medium (65-79%) | 4      | 50.0%    | -4.2%   |
| Low (<65%)      | 32     | 53.1%    | +0.6%   |

**Root Causes Fixed:**
1. **Loose Winner Classification (FIXED)**: Raised threshold from 10% to 30% ROI. Now only meaningful profits are classified as "winners" for pattern matching. 10-29% ROI is now "marginal profit" and excluded from winner pool.
2. **Penalty Cap Backfire (FIXED)**: Still enforces -40% cap internally, but removed the visible "+X% (penalty cap applied)" factor that made risky tokens appear to have positive factors. Cap is logged internally only.
3. **Winner-Biased Boost (FIXED)**: Added win rate filter - now requires ≥50% win rate for full +25% boost. Poor win rate (<50%) only gets +8% reduced boost.

**Files Modified**: super_ai_engine.py, buy_signal_ai_learning.py

### Exit Signal ID Propagation Fix (Dec 17, 2025)
**STATUS: FIXED**
- `send_full_exit()` now returns tuple `(success, exit_signal_id)` instead of just `bool`
- `token_monitoring_manager.py` now captures and stores exit_signal_id on state for passive learning
- Enables checkpoint recording to link to exit signals properly

### Passive Learning Schema Update (Dec 17, 2025)
**STATUS: FIXED - REQUIRES DB MIGRATION**
- Added `completed_checkpoints` (JSONB) column to PassiveLearningState model
- Added `exit_signal_id` column to PassiveLearningState model
- User needs to add these columns to production database

### Exit Learning Pipeline Broken - Chart Pattern NULL (Dec 18, 2025)
**STATUS: FIXED**

**Problem**: Exit learning pipeline was completely broken:
- `exit_signals.chart_pattern` and `exit_signals.trend_direction` columns were NULL
- Data existed in `exit_chart_patterns` table but wasn't linked to `exit_signals`
- `exit_strategy_ai_learning` table only had 2 rows with "None" pattern descriptions
- `exit_learning_checkpoints` = 0 rows, `exit_cohort_penalties` = 0 rows

**Root Cause**: `_record_exit_to_database()` in `unified_sender.py` was creating `ExitSignal` records without populating `chart_pattern`, `trend_direction`, `support_level`, `resistance_level` fields from `pattern_analysis`.

**Fix Applied**:
1. Modified `_record_exit_to_database()` to extract chart pattern data from `pattern_analysis` dict
2. Now populates: `chart_pattern`, `trend_direction`, `support_level`, `resistance_level` on ExitSignal
3. Created `backfill_exit_chart_data.py` script to fix historical records

**Files Modified**: unified_sender.py, backfill_exit_chart_data.py (new)

**To Backfill Historical Data**: Run `python backfill_exit_chart_data.py` on production to copy chart data from `exit_chart_patterns` to `exit_signals` for existing records.

**Log Keywords**: `CHART PATTERN EXTRACTED`