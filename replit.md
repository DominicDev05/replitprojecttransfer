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

### Recent Critical Fixes (Nov 25, 2025) - Panic Sell Prevention
**Root cause identified**: Billy token sold at -3.6% in 6 minutes, missed 10X (971%!)
**Fixes implemented**:
1. **Early Trade Protection Gate** (_score_partial_exit, _score_full_exit): Blocks exit scoring for trades with ROI < 12% AND time < 20 minutes. Forces HOLD during early trade volatility.
2. **Hold Score Clamp** (_score_hold_action): Minimum hold score of 0.50 for first 15 minutes when ROI > -10%. Prevents hold score decay from triggering panic sells.
3. **TP Messaging Fix** (_generate_partial_exit_reasoning): Uses "Cut loss" for negative ROI instead of "TP X/3" (Take Profit on a loss made no sense).
4. **SELL Threshold Raised** (token_monitoring_manager): Only converts to 100% SELL when ROI < -15% (was: any negative ROI).
5. **Significant Loss Override**: Allows full exit below -15% ROI even during early trade protection (to stop bleeding on real rugs).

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