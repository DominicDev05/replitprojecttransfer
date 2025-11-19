# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot designed for Pump.fun tokens. Its core purpose is to generate positive ROI with high upside potential while rigorously minimizing losses. The system leverages AI learning, historical pattern analysis, and advanced filtering to provide reliable trading signals exclusively from Pump.fun, ensuring guaranteed liquidity locks and mitigating rug pull risks. By focusing on Pump.fun's fair-launch platform, the bot targets tokens with verified locked liquidity across all stages, from bonding curve to Raydium or Meteora graduation with burned LP tokens. The project's ambition is to achieve sustainable gains, focusing on quality over quantity, and to become a leading solution for safe and profitable memecoin discovery on Solana.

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
The system processes Pump.fun tokens through a multi-stage pipeline involving Pump.fun Discovery, Optimized Filtering (market cap, liquidity, age, volume), Automatic Lock Verification, Market and Social Verification (bot manipulation, Twitter trends), Technical Chart Analysis (RSI, momentum, support/resistance, entry timing), Expanded Conviction Scoring (0-20 points), Probabilistic AI Pattern Similarity, AI Consensus System (Entry and Exit AI agreement), and an AI Rejection Learning System for continuous improvement.

### Backend and Infrastructure
The system uses a Flask web application for a dashboard and RESTful API. It features an event-driven, queue-based architecture with backpressure management. It is a self-healing system with automatic API failure detection, circuit breaker patterns, crash-proof auto-restarts, and a caching layer using LRU eviction. It ensures offline-resistant operation through persistent storage, append-only logging, and background synchronization. Production logging is database-backed, and critical database connections (PostgreSQL) include retry logic and session refreshing.

### Data Storage & Tracking
Data storage includes a JSON-based token memory system for deduplication and a bulletproof tracking system with five independent, thread-safe methods. PostgreSQL is used for durable persistence of hourly statistics, Telegram audit logs, exit signals, and position contexts. Advanced duplicate prevention uses atomic pre-send locking and three-layer deduplication. A Smart Exit AI continuously learns from every exit to refine timing.

### Security & Risk Management
A `PumpFunSecurityGate` provides 3-layer verification: GoPlusAdapter for API-based checks (mint/freeze authority, honeypot), OnChainAuthorityInspector for blockchain verification (Helius RPC), and HolderConcentrationAnalyzer for distribution analysis (top holder <40%, top 5 <65%). It includes Pump.fun rug protection, red flag filtering, and a Signal Security Monitor validating signals against quality controls and conviction scoring, enforcing minimum AI confidence. Post-Pump Detection blocks overextended tokens, and LP Lock Verification ensures 100% liquidity lock. ATH Tracking & Anti-Dump System tracks all-time highs and triggers phased exits, with a hard drawdown guard. Real-time liquidity monitoring with a 3-strike confirmation system provides rug pull detection.

### Signal Generation
Signals are generated using a V2 Conviction Scoring system, leading to SNIPER (≥9 points) and EARLY_ENTRY (≥7 points) dual signal types. The system targets approximately 10 signals daily. AI Confidence Tiers require ≥65% confidence for BUY signals (with ≥9 conviction) and 50-64% for LEARNING signals (data collection), rejecting those below 50%. Machine Learning provides 3.5x - 8.0x multiplier predictions. A 4-Tier Take-Profit System (TP_1, TP_2, TP_3, TP_4) is implemented.

### Intelligent AI Exit System
This system features a 5-Stage Profit-Taking Pipeline for market peaks, utilizing a Smart Exit AI with Chart-Aware HOLD Boosts to prevent premature exits during memecoin volatility. It includes a Near-Entry Protection System, dynamic Continuation vs Exhaustion Scoring, and Passive Learning Integration. Adaptive Check Intervals, Momentum Confirmation, Reversal Detection, and Market Correlation Detection further enhance exit decisions.

## External Dependencies

### Primary APIs
- **DexScreener API**: Token discovery, real-time price data, liquidity lock verification.
- **TweetScout API**: Social media verification and engagement analysis.
- **GoPlus API**: Token security analysis and risk assessment.
- **Solana Tracker API**: Real-time token data and market validation.

### Secondary APIs & Fallbacks
- **BirdEye API**: Fallback for token price data and metadata.
- **Jupiter API**: Fallback for token lists and price information.
- **Helius API**: Solana RPC methods and on-chain data.
- **SolScan API**: Fallback for token security verification.

### Communication & Monitoring
- **Telegram Bot API**: Signal delivery.
- **Cloudflare Protection**: API reliability and bypass mechanisms.

### Infrastructure Dependencies
- **Python 3.8+**: Programming language and runtime.
- **Flask Framework**: Web interface and API endpoints.
- **AsyncIO**: Asynchronous processing and queue management.
- **Requests Library**: HTTP client operations.
- **PostgreSQL**: Database for persistent storage.