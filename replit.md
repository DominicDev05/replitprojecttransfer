# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot for Pump.fun tokens, aiming for significant positive ROI and minimal losses. It uses AI learning, historical pattern analysis, and advanced filtering to identify reliable trading signals, focusing on tokens with verified locked liquidity to mitigate rug pull risks. The vision is to be a leading autonomous trading solution in the Pump.fun ecosystem, capitalizing on early-stage opportunities with strong risk management and sustained profitability.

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
The system utilizes a multi-stage pipeline for token discovery, optimized filtering, automatic liquidity lock verification, social assessment (bonus system), technical chart analysis (RSI, momentum, support/resistance, entry timing), expanded conviction scoring, probabilistic AI pattern similarity, and an AI consensus system. It also includes an AI rejection learning system for continuous improvement.

### Social Media Verification (Bonus System - Dec 5, 2025)
Social verification operates as a **BONUS system, not a gate**. Tokens without social data are NOT rejected - they proceed to AI analysis and are judged by chart patterns and historical similarity. When social data IS available, it provides confidence boosts: Strong (≥75 score) = +15%, Moderate (≥50) = +10%, Weak (≥25) = +5%, Minimal (<25) = +0% (no penalty). This change enables young Pump.fun tokens (which often lack social presence) to be evaluated by the AI based on technical and pattern analysis.

### DEX-Aware Security Gate (Dec 6, 2025 - CRITICAL FIX)
Security gate now has **DEX-AWARE liquidity lock verification**. Different rules for different DEXes:

**PUMP.FUN TOKENS (dexId = "pumpfun"):**
- Locked liquidity GUARANTEED by bonding curve
- UNKNOWN API responses allowed (LP is locked anyway)
- Holder concentration checks DISABLED (LP holds 50%+)
- Only freeze/cluster/honeypot checks block

**PUMPSWAP TOKENS (dexId = "pumpswap") - RUGCHECK INTEGRATION Dec 8, 2025:**
- ⚠️ PumpSwap is an AMM - LP CAN be removed/rugged after graduation!
- **NOT treated like Pump.fun** - LP lock NOT inherited from graduation
- Uses **RugCheck API** (free, no key required) for definitive LP verification:
  - **LOCKED** (lpLockedPct >= 95%) → PASS (no penalty)
  - **UNLOCKED** (danger risk detected OR lpLockedPct < 20%) → BLOCK (high rug risk)
  - **UNKNOWN** (no market data OR API error) → ALLOW with 10% confidence penalty
- Falls back to DexScreener if RugCheck fails (15% penalty for unknown)

**CRITICAL FIX Dec 8, 2025 - RugCheck Parsing:**
- Previous bug: Calculated LP burn from `reserveSupply` vs `currentSupply` (WRONG!)
- Fixed: Now reads `lpLockedPct` directly from RugCheck market data
- Added: Parses `risks` array for "Large Amount of LP Unlocked" danger warnings
- This ensures tokens with unlocked LP are correctly blocked regardless of age

**RAYDIUM TOKENS (dexId = "raydium"):**
- ⚠️ Pure Raydium tokens still require LP lock verification
- UNKNOWN GoPlus API responses = ALLOW if on-chain OR holder checks PASS
- Explicit LP lock proof still required (DexScreener indicators)

**Security Checks (all DEXes):**
- Freeze authority NOT revoked → BLOCK (honeypot risk)
- Honeypot detected → BLOCK (can't sell)

**DEX-AWARE Cluster Detection (Dec 7, 2025 - CRITICAL FIX):**
- Pump.fun/PumpSwap: 45% cluster threshold (graduation naturally creates distribution clusters)
- Raydium: 25% cluster threshold (strict - no graduation protection)
- Known pump.fun distributor addresses are whitelisted (not flagged as clusters)
- This fixed the low security pass rate (~2%) caused by the Dec 4 25% threshold blocking normal pump.fun graduates

**INCIDENT Dec 6, 2025:** A Raydium/PumpSwap token with UNLOCKED liquidity passed through as a LEARNING signal. Root cause: security gate assumed ALL tokens were Pump.fun. Fixed by adding DEX detection and requiring LP lock proof for non-Pump.fun tokens.

### Backend and Infrastructure
The system is built on a Flask web application with an event-driven, queue-based architecture. It features a self-healing design with API failure detection, circuit breakers, auto-restarts, and a caching layer. Offline operation is supported via persistent storage and background synchronization. PostgreSQL connections include retry logic and session refreshing, with database-backed production logging. Data storage uses JSON-based token memory, bulletproof tracking, and three-layer deduplication.

### Security & Risk Management
A 3-layer PumpFunSecurityGate integrates GoPlusAdapter, OnChainAuthorityInspector, and HolderConcentrationAnalyzer for unified security. Features include comprehensive Pump.fun rug protection, red flag filtering, a signal security monitor, post-pump detection, LP lock verification, ATH tracking, an anti-dump system with phased exits and a hard drawdown guard, and real-time rug pull detection.

**3-State Security System (Dec 7, 2025 - EXPERT OPTIMIZATION):**
Security checks now return 3 states instead of 2:
- **PASS**: No issues detected (0% penalty)
- **UNKNOWN**: API timeout/error or inconclusive (10-20% confidence penalty instead of blocking)
- **BLOCK**: Critical issue detected (hard reject)

This reduces false positives from API failures while maintaining safety. UNKNOWN results apply confidence penalties:
- GoPlus API timeout: 10% penalty
- Holder data unavailable: 10% penalty
- Flagged cluster without sells: 15% penalty

**SELL-Aware Cluster Detection (Dec 7, 2025):**
Wallet clusters now only BLOCK if at least one clustered wallet has actually sold/transferred to DEX. If flagged wallets are just holding, the token receives a 15% confidence penalty instead of blocking. This recognizes that coordinated buying is only dangerous if followed by coordinated selling.

**Learning Signal Penalty Bypass (Dec 7, 2025):**
LEARNING signals (50-64% confidence) receive only 25% of security penalties to enable more data collection. This allows the AI to learn from borderline cases while still protecting BUY signals with full penalties.

**Security Snapshots for AI Learning (Dec 7, 2025):**
All successful security verifications now include a `security_snapshot` with raw check results for future AI training and pattern analysis.

### Signal Generation & Exit System
Signals are generated using a V2 Conviction Scoring system (SNIPER ≥9 points, EARLY_ENTRY ≥7 points), targeting ~10 signals daily. 

**Triple Gate BUY Requirements (Dec 8, 2025 - CRITICAL FIX):**
BUY signals now require ALL THREE gates to pass:
1. **Confidence Gate**: ≥65% AI confidence
2. **Conviction Gate**: ≥9 points conviction score
3. **Pattern Gate**: ≥5 similar historical matches AND ≥60% win rate

Previously, the Pattern Gate wasn't enforced in the final decision - a token could get BUY with high confidence/conviction but poor historical patterns. Now fixed: `learning_mode_from_patterns` check forces LEARNING when pattern gate fails.

AI confidence tiers are BUY (≥65% confidence, ≥9 conviction, pattern gate pass), LEARNING (50-64% confidence OR pattern gate fail), and Rejected (<50% confidence). ML predicts 3.5x - 8.0x multipliers, supported by a 4-tier take-profit system. An Intelligent AI Exit System employs a 5-stage profit-taking pipeline with a Smart Exit AI and Chart-Aware HOLD Boosts, Near-Entry Protection, dynamic Continuation vs Exhaustion Scoring, passive learning, adaptive check intervals, momentum confirmation, multi-timeframe reversal detection, and market correlation detection. It incorporates an Adaptive Danger Index and a Micro-Exhaustion Detector. An "Onboarding Mode" temporarily relaxes conviction/confidence thresholds (50% confidence, 5 conviction) to collect clean training data for the AI, without affecting security checks.

### Chart Analysis and AI Learning
The ChartAnalyzer calculates explicit support/resistance using swing lows/highs and Fibonacci levels. Structured chart analysis columns (`lifecycle_stage`, `trend_direction`, `trend_score`, `ai_confidence`, `conviction_score`, `peak_distance_pct`, `h1_change`, `entry_confidence`) are added to database tables (`discovered_tokens`, `signal_history`, `entry_chart_patterns`, `token_performance`) to facilitate AI learning and predictive peak detection.

**5-Category Similarity Breakdown with Sub-Factor Detail Matrix (Dec 8, 2025):**
SignalHistory and TokenPerformance tables now store detailed breakdown data for AI learning:
- `similarity_breakdown`: Per-category scores (market, technical, social, lifecycle, security) showing which factors contributed to pattern matches
- `conviction_breakdown`: Detailed conviction factor analysis (ML predictions, adaptive weights, base/enhanced scores)

**Sub-Factor Detail Matrix (Dec 8, 2025 - GRANULAR AI LEARNING):**
The similarity_breakdown now includes a `detail_matrix` with 21 individual sub-factors tracked across all 5 categories:
- **Market** (4): market_cap (-35% to +75%), liquidity_ratio (±15%), volume (3x), vol_mc_ratio (±50%)
- **Technical** (6): candlestick (exact pattern match), chart_formation (formation match), trend (direction), entry_position (at_support/at_resistance/mid_range), rsi_signal (overbought/oversold/neutral), fibonacci (±0.1)
- **Social** (4): social_score (±15 pts), tweets (±30%), users (±30%), influencer_presence (none/some/many brackets)
- **Lifecycle** (4): token_age (±6 hours), lifecycle_stage (birth/growth/maturity/peak/decline), peak_distance_pct (±15%), distance_from_support_pct (±20%)
- **Security** (3): holder_concentration (low/medium/high tiers), lp_lock_status (locked/unlocked), wallet_cluster_risk (risk level)

Each sub-factor tracks: `avg_score` (average across similar matches), `match_count` (how many matched), `match_rate` (% that matched). Additionally, `pattern_stats` tracks specific candlestick patterns and chart formations with their individual win rates across similar tokens. This enables AI to learn which exact indicators and patterns correlate with wins vs losses.

This enables post-outcome analysis to understand which specific categories predict successful trades. Data integrity is ensured via:
- Primary matching: Uses `monitoring_session_id` to link exits to correct entry signals
- Fallback: Time window matching only when exactly 1 entry signal exists (prevents multi-cycle contamination)
- Safe default: If no match found, breakdowns are left null rather than using potentially incorrect data

**Entry Metrics Persistence Fix (Dec 8, 2025 - DATA QUALITY):**
Fixed NULL values in TokenPerformance entry_* columns that were breaking AI learning:
- **Root Cause**: Entry metrics (liquidity, social_score, tweet_count, etc.) were captured at signal creation but not stored in SignalHistory. Exit code tried to read them from token_data which only had current values (or defaults).
- **Fix**: 
  1. Added 6 entry_* columns to SignalHistory model (entry_liquidity, entry_social_score, entry_tweet_count, entry_unique_users, entry_volume_24h, entry_age_hours)
  2. _record_signal_to_database now captures and stores these metrics at entry time
  3. _record_exit_to_database now fetches original entry metrics from SignalHistory instead of relying on token_data
- **Result**: Complete data chain: SignalHistory → ExitSignal → TokenPerformance with real entry values (not defaults)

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
-   **PostgreSQL**: Database for persistent storage.