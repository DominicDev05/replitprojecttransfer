# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot focused on Pump.fun tokens. Its primary goal is to generate significant positive ROI while minimizing losses, leveraging AI learning, historical pattern analysis, and advanced filtering. The system provides reliable trading signals exclusively from Pump.fun, utilizing its guaranteed liquidity locks to mitigate rug pull risks and targets tokens with verified locked liquidity from bonding curve to Raydium/Meteora graduation. The business vision is to establish a leading autonomous trading solution for the Pump.fun ecosystem, capitalizing on early-stage token opportunities with a strong emphasis on risk management and sustained profitability.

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
The system processes Pump.fun tokens through a multi-stage pipeline: token discovery, optimized filtering (market cap, liquidity, age, volume), automatic liquidity lock verification, market and social verification, technical chart analysis (RSI, momentum, support/resistance, entry timing), expanded conviction scoring (0-20 points), probabilistic AI pattern similarity, and an AI consensus system. It also features an AI rejection learning system for continuous improvement.

### Backend and Infrastructure
The system uses a Flask web application and an event-driven processing architecture with queue-based management. It features a self-healing design with API failure detection, circuit breakers, and auto-restarts, a caching layer with LRU eviction, and offline-resistant operation via persistent storage and background synchronization. Database-backed production logging is implemented, with critical PostgreSQL connections including retry logic and session refreshing. Data storage employs JSON-based token memory, bulletproof tracking, and advanced three-layer deduplication.

### Security & Risk Management
A 3-layer PumpFunSecurityGate provides unified security, integrating GoPlusAdapter for API checks (mint/freeze authority, honeypots), OnChainAuthorityInspector for blockchain verification, and HolderConcentrationAnalyzer for decentralized token distribution. It includes comprehensive Pump.fun rug protection, red flag filtering, a signal security monitor, post-pump detection, LP lock verification, ATH tracking, an anti-dump system with phased exits and a hard drawdown guard, and real-time rug pull detection with a 3-strike confirmation.

### Signal Generation & Exit System
Signals are generated using a V2 Conviction Scoring system (SNIPER ≥9 points, EARLY_ENTRY ≥7 points), targeting ~10 signals daily. AI confidence tiers include BUY (≥65% confidence, ≥9 conviction), LEARNING (50-64% confidence), and Rejected (<50% confidence). ML predictions provide 3.5x - 8.0x multiplier predictions, supported by a 4-tier take-profit system. An Intelligent AI Exit System employs a 5-stage profit-taking pipeline with a Smart Exit AI and Chart-Aware HOLD Boosts to prevent premature exits. It includes Near-Entry Protection, dynamic Continuation vs Exhaustion Scoring, passive learning, adaptive check intervals, momentum confirmation, multi-timeframe reversal detection, and market correlation detection for sector-wide dumps.

### Recent Critical Fixes (Nov 25, 2025) - Adaptive Danger Index
**Root cause identified**: Billy token sold at -3.6% in 6 minutes, missed 10X (971%!)
**Problem with fixed gates**: User pointed out that fixed "12% ROI AND 20 min" gates are bad for volatile memecoins - need to judge exits by actual danger signals.

**Solution - Adaptive Danger Index** (`_calculate_danger_index()`):
Replaces fixed time/ROI gates with multi-signal evaluation:
- **Velocity Danger (25%)**: Recent price movement (NOT entry ROI!) - velocity in %/hour
- **Support Danger (20%)**: ATH dump severity + time since peak
- **Reversal Danger (20%)**: Multi-timeframe bearish confirmation
- **Liquidity Danger (15%)**: Liquidity drop from entry (Pump.fun has locked liquidity)
- **Volume Danger (10%)**: Low volume during decline = no buyers
- **Social Danger (5%)**: Social momentum drop
- **Risk Danger (5%)**: Overall reversal risk signals

**Danger Thresholds**:
- < 0.3 = LOW → Block exit (Billy scenario - normal dip)
- 0.3-0.5 = MODERATE → Allow exit with caution
- 0.5-0.7 = HIGH → Allow exit
- ≥ 0.7 = CRITICAL → Force exit (crash detected)

**Force Exit Overrides**: Extreme velocity (>25%/5min crash) triggers immediate exit regardless of weighted score.

**Other Fixes**:
- TP Messaging: "Cut loss" for negative ROI instead of misleading "TP X/3"
- SELL Threshold: Only converts to 100% SELL when ROI < -15%
- Hold Score Clamp: Minimum 0.50 for first 15 min when ROI > -10%

### TPScheduler Philosophy Change (Nov 26, 2025)
**Root cause identified**: DeepSwap missed 100% gain because TPScheduler blocked TP on bullish chart, Voxense/Pepe held through support breaks.

**Problem**: TPScheduler was BLOCKING AI Exit Engine decisions by requiring additional chart signals (bearish, increased bearishness, etc.) before allowing TPs.

**Solution - Trust AI Decisions**:
TPScheduler now operates with a fundamentally different philosophy:
- **Before**: TPScheduler checked chart conditions → blocked AI if chart wasn't bearish enough
- **After**: TPScheduler validates prerequisites only → ALWAYS approves AI decisions

**How it works now**:
1. AI Exit Engine (with Danger Index) makes the exit decision
2. TPScheduler only checks prerequisites: in_profit (for TP1), correct TP stage
3. If prerequisites pass, TP ALWAYS fires - TPScheduler does NOT second-guess AI
4. Context (support breaks, bearishness, ROI) tracked for LEARNING, not blocking

**Files changed**:
- `tp_scheduler.py`: `should_fire_tp1`, `should_fire_tp2`, `should_fire_tp3` now always return True after prerequisites
- Reason strings updated to reflect "AI approved" rather than "chart bearish"
- Support break detection helper used for logging/learning only

### Support/Resistance Enhancement (Nov 26, 2025)
**Problem**: AI was "blind" to key chart levels - couldn't see explicit support/resistance.

**Solution - Explicit S/R Calculation**:
ChartAnalyzer now calculates explicit support/resistance levels using:
- **Swing Lows/Highs**: Local minima/maxima in price history
- **Fibonacci Levels**: 38.2%, 50%, 61.8% retracement levels
- **Proximity Analysis**: at_support, near_support, far_from_support
- **Strength Classification**: strong (3+ touches), moderate (2 touches), weak (1 touch)

**Data Flow**:
1. `chart_analyzer.py` → `calculate_support_resistance()` → outputs S/R fields
2. `token_monitoring_manager.py` → merges S/R to token_data top level
3. `ai_exit_decision_engine.py` → context includes all S/R fields
4. `_calculate_danger_index()` → SIGNAL 2 now uses explicit support break detection

**Danger Index Enhanced**:
- If `current_price < support_level` → support break detected
- Danger scores: strong support break = 0.8, moderate = 0.6, weak = 0.4
- Falls back to ATH dump analysis if no S/R data available

**New Log Keywords**: 
- `📊 S/R Analysis:` - ChartAnalyzer calculating levels
- `⚠️ SUPPORT BREAK DETECTED:` - Price broke below support
- `📊 Support/Resistance:` - Danger Index using S/R data

### Chart Analysis Audit Columns (Nov 27, 2025)
**Root cause identified**: Bad trades (SHIB -28%, York -42%, Bratziez -50%) entered at peaks with "bullish trend, growth stage" but chart safety filter only blocks tokens that ALREADY crashed, not tokens about to crash.

**Solution - Audit Trail for AI Learning**:
Added structured chart analysis columns to 4 database tables for AI learning:
- `discovered_tokens`: lifecycle_stage, trend_direction, trend_score, ai_confidence, conviction_score
- `signal_history`: conviction_score, ai_confidence, lifecycle_stage, trend_direction
- `entry_chart_patterns`: trend_score, lifecycle_stage, peak_distance_pct, h1_change
- `token_performance`: signal_type, entry_confidence, lifecycle_stage_at_entry, trend_direction_at_entry

**Migration Required**:
SQL migration script created at `migrations/add_missing_audit_columns.sql`. User must run on production database to add the 20 missing columns.

**Code Changes**:
- `models.py`: Added new columns to ORM models
- `utils/discovery_deduplicator.py`: Updated mark_token_discovered() and update_token_signal_sent() to accept and save chart analysis data
- `unified_sender.py`: Updated _record_signal_to_database() to populate chart analysis columns
- `start_bot.py`: Updated update_token_signal_sent() calls to pass chart analysis data

**Purpose**:
These columns capture the exact chart state at entry time, enabling future AI analysis of "what did the chart look like when we entered tokens that later crashed?" - critical for building predictive peak detection.

### Overextended Filter Removal (Nov 27, 2025)
**Root cause identified**: NYAN Cat token was blocked by "overextended" filter at $352K, went to $1M (3x gain missed!). The filter blocked it 5+ times with "Token overextended - likely post-pump blow-off top".

**Problem**: The "overextended" detection was designed to prevent entry at vertical parabolic tops, but memecoins are SUPPOSED to be volatile. What looks like a "blow-off top" often keeps pumping.

**Solution - Remove overextended blocking**:
The `should_block_signal()` function in `chart_analyzer.py` no longer blocks tokens that appear "overextended". This includes:
- Removed: `entry_signal == 'AVOID_OVEREXTENDED'` check
- Removed: `overextended_signals >= 4` threshold blocking

**What still blocks**:
- Death spiral (trend_direction == 'death_spiral')
- Extreme crashes (80%+ from peak)
- Massive 1h drops (>40% in 1 hour)
- Extremely bearish trend (score <= -4)
- Death lifecycle stage

**User insight**: "The overextended filter blocks more winners than losers - memecoins are volatile by nature!"

### TP/SELL Logic Fix (Nov 27, 2025)
**Problem**: TP2/TP3 signals were firing for tokens with NEGATIVE ROI (-3%, -9%). You can't "take profit" on a loss!

**Solution - Profitability check at source**:
1. `ai_exit_decision_engine.py`: When ROI < 0, partial exit is NOT offered as an option. AI only sees HOLD or FULL SELL.
2. `tp_scheduler.py`: TP2/TP3 now require `current_roi_pct > 0` (matching TP1 behavior)

**Result**: When in the red, AI only chooses between HOLD (wait for recovery) or SELL (stop loss). No more "Take Profit" signals on losing positions.

## External Dependencies

### Primary APIs
-   **DexScreener API**: Token discovery, real-time price data, liquidity lock verification.
-   **TweetScout API**: Social media verification and engagement analysis.
-   **GoPlus API**: Token security analysis and risk assessment.
-   **Solana Tracker API**: Real-time token data and market validation.

### Secondary APIs & Fallbacks
-   **BirdEye API**: Fallback for token price data and metadata.
-   **Jupiter API**: Fallback for token lists and price information.
-   **Helius API**: Solana RPC methods and on-chain data.
-   **SolScan API**: Fallback for token security verification.

### Communication & Monitoring
-   **Telegram Bot API**: Facilitates signal delivery.
-   **Cloudflare Protection**: API reliability and bypass mechanisms.

### Infrastructure Dependencies
-   **Python 3.8+**: Primary programming language and runtime.
-   **Flask Framework**: Powers the web interface and API endpoints.
-   **AsyncIO**: Asynchronous processing and queue management.
-   **Requests Library**: Handles HTTP client operations.
-   **PostgreSQL**: Database for persistent storage, including `ai_exit_decisions` and `token_monitoring_events` tables for auditing and learning.