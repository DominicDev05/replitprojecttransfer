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
The system employs a multi-stage pipeline encompassing token discovery, optimized filtering, automatic liquidity lock verification, social assessment, technical chart analysis (RSI, momentum, support/resistance, entry timing), expanded conviction scoring, probabilistic AI pattern similarity, and an AI consensus system with rejection learning.

### UI/UX
The system utilizes a Flask-based web interface for managing API endpoints.

### Security & Risk Management
A multi-layer security gate (`PumpFunSecurityGate`) integrates various adapters for comprehensive rug protection, red flag filtering, LP lock verification, and real-time rug pull detection. Key features include Pump.fun origin verification, DEX-aware liquidity lock checks (PUMP.FUN, PUMPSWAP, RAYDIUM), and a Holder Concentration Gate that blocks tokens with excessive supply concentration (e.g., Top 1 holder > 35%, Top 3 > 55%, Top 5 > 65% after LP exclusion). DEX-aware cluster detection identifies potential insider accumulation (45% threshold for Pump.fun/PumpSwap, 25% for Raydium). A 3-state security system (PASS, UNKNOWN with penalty, BLOCK) reduces false positives.

### Signal Generation & Exit System
Signals are generated using a V2 Conviction Scoring system (SNIPER ≥9 points, EARLY_ENTRY ≥7 points), targeting ~10 signals daily. BUY signals require all three gates to pass: Confidence (≥65% AI), Conviction (≥9 points), and Pattern (≥2 similar historical matches with ≥45% win rate). An Intelligent AI Exit System employs a 5-stage profit-taking pipeline with Smart Exit AI, Chart-Aware HOLD Boosts, Near-Entry Protection, dynamic scoring, adaptive check intervals, and multi-timeframe analysis. Exit logic is support-aware, preventing premature exits on dumps if the price is above support. A 20-Minute Age and Velocity Gate prevents entries into tokens that are too new or experiencing rapid, unsustainable pumps.

### AI Learning & Chart Analysis
The ChartAnalyzer calculates explicit support/resistance and Fibonacci levels. Structured chart analysis data (e.g., `lifecycle_stage`, `trend_direction`, `ai_confidence`) is stored for AI learning. The AI leverages 25 sub-factors across 5 categories (Market, Technical, Social, Lifecycle, Security), including `dex_pair_count`, `price_velocity`, and `whale_activity_tier`. Entry metrics are persistently stored in `SignalHistory`, and exit signals are linked for accurate AI training.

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

## Known Issues & Bug Fixes

### Cluster Detection Miss - NEWYEAR Scam (Dec 18, 2025)
**STATUS: FIXED**

**Problem**: Token $NEWYEAR passed cluster detection despite being a clear scam visible on Bubblemaps (cluster of 5 wallets held 19.7%, passed because < 45% threshold).

**Fix Applied**:
1. Increased max holders to trace from 8 to 20
2. Increased accounts analyzed from 15 to 25
3. **NEW RULE**: Block any cluster ≥18% immediately (insider accumulation pattern)

**Files Modified**: pumpfun_security_gate.py

**Log Keywords**: `INSIDER CLUSTER BLOCKED`

### Pattern Gate Too Strict - All LEARNING Signals (Dec 18, 2025)
**STATUS: FIXED**

**Problem**: After raising winner threshold to 30% ROI, ALL signals became LEARNING instead of BUY.

**Fix Applied**:
1. Reduced winner requirement from 3+ to 2+ profitable matches
2. Reduced win rate requirement from ≥50% to ≥45%

**Files Modified**: super_ai_engine.py, similarity_scorer.py

### Exit Learning Pipeline Fix (Dec 18, 2025)
**STATUS: FIXED**

**Problem**: Exit signals had NULL chart_pattern and trend_direction, breaking learning pipeline.

**Fix Applied**: Modified `_record_exit_to_database()` to extract chart pattern data from `pattern_analysis`.

**Files Modified**: unified_sender.py

**Log Keywords**: `CHART PATTERN EXTRACTED`

### Sold at Support - BEARCOIN Issue (Dec 18, 2025)
**STATUS: FIXED**

**Problem**: Bot sold bearcoin ($bearcoin) at -21.6% ROI right at support level in a bullish trend. Price immediately bounced after the sell. The issue was that being "at_support" was treated as DANGEROUS (added 0.3 to danger score) instead of protective.

**Root Cause**:
1. Support danger logic was backwards: at_support added 0.3 danger (more likely to sell)
2. Support level kept shifting down as price dropped, changing "at_support" to "near_support"  
3. No explicit block for FULL exits when price is at support in uptrend

**Fix Applied**:
1. Changed support_danger logic for bullish trends: at_support + bullish + low velocity = ZERO danger (was 0.3)
2. near_support + bullish + low velocity = zero danger (potential bounce zone)
3. Added explicit block in `_score_full_exit()`: No FULL exits when at/near support in bullish trend
4. Added safety bypass: Extreme velocity (<-150%/hr) or liquidity crisis (>50% drop) overrides protection
5. Added `support_bounce_protection` component for logging/learning

**Files Modified**: ai_exit_decision_engine.py

**Log Keywords**: `SUPPORT BOUNCE PROTECTION`, `SUPPORT BOUNCE BLOCK`, `SUPPORT PROTECTION BYPASSED`, `Near support in bullish trend`

**New Behavior**:
- At support + bullish trend → HOLD (wait for bounce or support break)
- Near support + bullish trend → HOLD (approaching bounce zone)
- UNLESS: Liquidity crisis or extreme velocity crash → protection bypassed, exit allowed
- Only explicit SUPPORT BREAK triggers normal exit in bullish trend

### Enhanced S/R System with Forward-Looking Resistance (Dec 19, 2025)
**STATUS: IMPLEMENTED**

**Problem**: System only detected historical swing high resistance (above current price), but for pumping tokens at new ATH, all prices are above history - no resistance detected. Result: "far_from_resistance" even at 100%+ gains.

**Solution Implemented**:
1. **Forward-Looking Resistance Types**:
   - Fibonacci Extensions (127.2%, 161.8%, 200%, 261.8%) from recent swing low→high
   - Psychological Levels (round numbers: 0.0001, 0.001, 0.01)
   - Percentage-based targets (entry price × 1.5x, 2x, 3x)

2. **Multi-Factor S/R Scoring**:
   - `calculate_sr_level_score()`: Score = touches × volume_factor × freshness × trend_alignment × type_confidence
   - 🔧 FIX (Dec 21, 2025): Lowered thresholds for memecoins - Strong (≥3), Moderate (1.5-3), Weak (<1.5) (was 5/2.5)
   - Database storage in `sr_levels` table for learning - NOW ACTIVE (was missing save call)

3. **Resistance-Based Exit Decision Matrix**:
   - `evaluate_resistance_exit_decision()`: Professional trading logic
   - At resistance + weak momentum + 2+ rejections → PARTIAL_TP (boost +0.4)
   - At resistance + explosive volume + rising momentum → HOLD_BREAKOUT (boost -0.3)
   - Near resistance + first test → WAIT for confirmation
   - Approaching strong resistance + not bullish → CAUTION (+0.15)

4. **Proximity Detection Improvements**:
   - at_resistance: Within 3% of level
   - near_resistance: Within 10% of level
   - approaching_resistance: Within 25% of level
   - All resistance levels sorted and returned for multi-level analysis

**Files Modified**: chart_analyzer.py, ai_exit_decision_engine.py

**Log Keywords**: `RESISTANCE EVAL`, `RESISTANCE TP TRIGGER`, `RESISTANCE TP BOOST`, `BREAKOUT HOLD`, `RESISTANCE WAIT`, `RESISTANCE MONITOR`, `RESISTANCE CAUTION`, `RESISTANCE APPROACH`, `Fib extension`, `Psychological level`

### S/R Logging & Database Fix (Dec 21, 2025)
**STATUS: FIXED**

**Problems**:
1. RESISTANCE EVAL log was at DEBUG level (not showing in production)
2. save_sr_level_to_db() was never called - sr_levels table always empty
3. Resistance score thresholds (5/2.5) were too high for memecoins (typical scores 1-3)

**Fixes Applied**:
1. Changed RESISTANCE EVAL from DEBUG to INFO level
2. Added save_sr_level_to_db() calls in token_monitoring_manager.py after chart analysis
3. Lowered thresholds: strong ≥3.0 (was 5), moderate ≥1.5 (was 2.5)
4. Added RESISTANCE MONITOR logging for near_resistance cases

**Files Modified**: ai_exit_decision_engine.py, token_monitoring_manager.py

**Database Tables**:
- `sr_levels`: Stores S/R levels with multi-factor scores for learning
- `sr_flip_events`: (Future) Records when support becomes resistance and vice versa
- `exit_sr_feedback`: (Future) Links exits to S/R levels for performance tracking

### Resistance Proximity & ATH Guardrail Fix (Dec 22, 2025)
**STATUS: FIXED**

**Problems Identified**:
1. Resistance proximity was ALWAYS "far_from_resistance" (100% of logs)
2. Root cause: Psychological levels started at 1.1x (10% above), guaranteeing >10% distance
3. When token pumps to ATH, no historical swing highs above → only forward projections
4. Bot waited for 40%+ ATH dumps before acting → -25% to -37% losses

**Fixes Applied**:
1. Added closer psychological levels (1.02x, 1.05x, 1.08x) so "at_resistance" and "near_resistance" can trigger
2. Added ATH GUARDRAIL: When dump_from_ath >20% AND resistance unknown AND ROI >5% → +0.35 partial exit boost
3. Added LOSS PREVENTION GUARDRAIL: When dump_from_ath >15% AND resistance unknown AND ROI <0% → +0.30 partial exit boost

**Files Modified**: chart_analyzer.py, ai_exit_decision_engine.py

**Log Keywords**: `ATH GUARDRAIL`, `LOSS PREVENTION GUARDRAIL`

**Expected Behavior**:
- Resistance proximity should now show "at_resistance" or "near_resistance" for pumping tokens
- Earlier partial exits at 15-20% ATH dumps instead of waiting for 40%+
- Maximum losses should reduce from -35% to hopefully -15% to -20%

### API Key Fallback System (Dec 24, 2025)
**STATUS: IMPLEMENTED**

**Problem**: Bot stopped discovering tokens when Solana Tracker API credits ran out (403 error).

**Solution**: Centralized API key manager with automatic fallback:
- **Primary key**: `SOLANA_TRACKER_API_KEY` (environment secret)
- **Backup key**: `SOLANA_TRACKER_API_KEY_BACKUP` (environment secret)

**How it works**:
1. Bot uses primary key for all requests
2. On 403 "insufficient credits" error, automatically switches to backup key
3. Retries the failed request immediately with backup key
4. Logs the switch for monitoring

**Files Created/Modified**:
- `solana_tracker_key_manager.py` (NEW) - Singleton key manager
- `solana_tracker_filtered_discovery.py` - Updated to use key manager
- `solana_tracker_client.py` - Updated to use key manager

**Log Keywords**: `API KEY FALLBACK`, `Retrying with backup API key`, `Backup key successful`, `All API keys exhausted`

**Behavior**:
- When primary exhausted + backup available → Automatic switch, no downtime
- When both exhausted → Error logged, bot waits for more credits