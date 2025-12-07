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

**PUMP.FUN BONDING CURVE TOKENS (dexId in ['pump', 'pumpfun', 'pump.fun']):**
- Locked liquidity GUARANTEED by bonding curve mechanism
- UNKNOWN API responses allowed (LP is locked anyway)
- Holder concentration checks DISABLED (LP holds 50%+)
- Only freeze/cluster/honeypot checks block
- All valid bonding curve dex_id variants accepted: 'pump', 'pumpfun', 'pump.fun'

**PUMPSWAP TOKENS (dexId = "pumpswap"):**
- ⚠️ PumpSwap = tokens GRADUATED from bonding curve = LP CAN BE RUGGED!
- Once graduated, the bonding curve LP lock is GONE
- LP lock verification REQUIRED just like Raydium
- UNKNOWN GoPlus API responses = ALLOW if critical checks pass
- Must have explicit LP lock proof from DexScreener

**RAYDIUM TOKENS (dexId = "raydium"):**
- ⚠️ Pure Raydium tokens still require LP lock verification
- UNKNOWN GoPlus API responses = ALLOW if on-chain OR holder checks PASS
- Explicit LP lock proof still required (DexScreener indicators)

**Security Checks (all DEXes):**
- Freeze authority NOT revoked → BLOCK (honeypot risk)
- Wallet cluster detected (3+ wallets, >25% supply) → BLOCK (coordinated dump)
  - **EXCEPTION Dec 7, 2025**: Known Pump.fun router wallets are ALLOWLISTED (legitimate distribution)
  - **EXCEPTION Dec 7, 2025**: Fresh tokens (<6 hours old) skip cluster detection entirely (fresh graduations have legitimate clusters)
- Honeypot detected → BLOCK (can't sell)

**LP Lock Evidence (for PumpSwap/Raydium - Dec 7, 2025):**
- DexScreener labels: pumpFunLock, locked, lpLocked, burn
- DexScreener liquidityLocked field (bool, dict, or number)
- pair.liquidity.locked or pair.info.locked
- LP burned ≥95%

**INCIDENT Dec 6, 2025:** A Raydium/PumpSwap token with UNLOCKED liquidity passed through as a LEARNING signal. Root cause: security gate assumed ALL tokens were Pump.fun. Fixed by adding DEX detection and requiring LP lock proof for non-Pump.fun tokens.

**FIX Dec 7, 2025 (v2 - CORRECTED):** PumpSwap tokens were INCORRECTLY trusted as having locked LP. Reality: PumpSwap = GRADUATED from bonding curve = LP CAN BE RUGGED. Fixed by: (1) Adding `requires_lp_verification` flag for ALL non-Pump.fun bonding curve tokens, (2) PumpSwap now requires LP lock proof just like Raydium, (3) Only Pump.fun bonding curve tokens (dexId="pumpfun") are trusted without LP verification.

### Backend and Infrastructure
The system is built on a Flask web application with an event-driven, queue-based architecture. It features a self-healing design with API failure detection, circuit breakers, auto-restarts, and a caching layer. Offline operation is supported via persistent storage and background synchronization. PostgreSQL connections include retry logic and session refreshing, with database-backed production logging. Data storage uses JSON-based token memory, bulletproof tracking, and three-layer deduplication.

### Security & Risk Management
A 3-layer PumpFunSecurityGate integrates GoPlusAdapter, OnChainAuthorityInspector, and HolderConcentrationAnalyzer for unified security. Features include comprehensive Pump.fun rug protection, red flag filtering, a signal security monitor, post-pump detection, LP lock verification, ATH tracking, an anti-dump system with phased exits and a hard drawdown guard, and real-time rug pull detection. A Wallet Cluster Detection mechanism identifies "Bubblemaps-style" coordinated wallet attacks and blocks tokens if 3+ top 15 holders received tokens from the same source and hold >25% of supply (threshold lowered Dec 4, 2025).

### Signal Generation & Exit System
Signals are generated using a V2 Conviction Scoring system (SNIPER ≥9 points, EARLY_ENTRY ≥7 points), targeting ~10 signals daily. AI confidence tiers are BUY (≥65% confidence, ≥9 conviction), LEARNING (50-64% confidence), and Rejected (<50% confidence). ML predicts 3.5x - 8.0x multipliers, supported by a 4-tier take-profit system. An Intelligent AI Exit System employs a 5-stage profit-taking pipeline with a Smart Exit AI and Chart-Aware HOLD Boosts, Near-Entry Protection, dynamic Continuation vs Exhaustion Scoring, passive learning, adaptive check intervals, momentum confirmation, multi-timeframe reversal detection, and market correlation detection. It incorporates an Adaptive Danger Index and a Micro-Exhaustion Detector. An "Onboarding Mode" temporarily relaxes conviction/confidence thresholds (50% confidence, 5 conviction) to collect clean training data for the AI, without affecting security checks.

### Chart Analysis and AI Learning
The ChartAnalyzer calculates explicit support/resistance using swing lows/highs and Fibonacci levels. Structured chart analysis columns (`lifecycle_stage`, `trend_direction`, `trend_score`, `ai_confidence`, `conviction_score`, `peak_distance_pct`, `h1_change`, `entry_confidence`) are added to database tables (`discovered_tokens`, `signal_history`, `entry_chart_patterns`, `token_performance`) to facilitate AI learning and predictive peak detection.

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