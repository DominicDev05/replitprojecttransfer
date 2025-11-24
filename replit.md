# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot focused on Pump.fun tokens. Its primary goal is to generate significant positive ROI while minimizing losses, leveraging AI learning, historical pattern analysis, and advanced filtering. The system provides reliable trading signals exclusively from Pump.fun, utilizing its guaranteed liquidity locks to mitigate rug pull risks and targets tokens with verified locked liquidity from bonding curve to Raydium/Meteora graduation.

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
The system processes Pump.fun tokens through a multi-stage pipeline including token discovery, optimized filtering (market cap, liquidity, age, volume), automatic liquidity lock verification, market and social verification, technical chart analysis (RSI, momentum, support/resistance, entry timing), expanded conviction scoring (0-20 points), probabilistic AI pattern similarity, and an AI consensus system. It also features an AI rejection learning system for continuous improvement.

### Backend and Infrastructure
The system uses a Flask web application, an event-driven processing architecture with queue-based management, and a self-healing design with API failure detection, circuit breakers, and auto-restarts. It incorporates a caching layer with LRU eviction, offline-resistant operation via persistent storage and background synchronization, and database-backed production logging. Critical database connections to PostgreSQL include retry logic and session refreshing. Data storage includes JSON-based token memory, bulletproof tracking, and advanced three-layer deduplication.

### Security & Risk Management
A 3-layer PumpFunSecurityGate provides unified security, including GoPlusAdapter for API checks (mint/freeze authority, honeypots), OnChainAuthorityInspector for blockchain verification, and HolderConcentrationAnalyzer for decentralized token distribution. It provides comprehensive Pump.fun rug protection, red flag filtering, a signal security monitor, post-pump detection, LP lock verification, ATH tracking, an anti-dump system with phased exits and a hard drawdown guard, and real-time rug pull detection with a 3-strike confirmation.

### Signal Generation
Signals are generated using a V2 Conviction Scoring system, leading to SNIPER (≥9 points) and EARLY_ENTRY (≥7 points) signals, with a target of ~10 signals daily. AI confidence tiers include BUY (≥65% confidence, ≥9 conviction), LEARNING (50-64% confidence), and Rejected (<50% confidence). ML predictions provide 3.5x - 8.0x multiplier predictions, supported by a 4-tier take-profit system.

### Intelligent AI Exit System
A 5-stage profit-taking pipeline utilizes chart analysis and historical learning, featuring a Smart Exit AI with Chart-Aware HOLD Boosts to prevent premature exits. It includes a Near-Entry Protection System, dynamic Continuation vs Exhaustion Scoring, passive learning integration, adaptive check intervals, momentum confirmation, multi-timeframe reversal detection, and market correlation detection for sector-wide dumps.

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
- **Telegram Bot API**: Facilitates signal delivery.
- **Cloudflare Protection**: API reliability and bypass mechanisms.

### Infrastructure Dependencies
- **Python 3.8+**: Primary programming language and runtime.
- **Flask Framework**: Powers the web interface and API endpoints.
- **AsyncIO**: Asynchronous processing and queue management.
- **Requests Library**: Handles HTTP client operations.
- **PostgreSQL**: Database for persistent storage.

## Recent Critical Bug Fixes

### Dynamic Exit Threshold Fix (Nov 24, 2025)
**Problem**: bel token disaster - AI wanted to exit at -15.8% ROI (exit score 0.910) but threshold system blocked it → token dumped to -42% → went to ZERO.

**Root Cause**: Dynamic threshold system lacked negative ROI tiers, defaulting to learned base threshold (0.55) which was too conservative for losing positions. The system used backwards logic: "Low ROI = be conservative" which prevented exits when LOSING MONEY.

**Solution Implemented (dynamic_exit_threshold.py)**:
Added negative ROI tiers to make exits EASIER when losing money:
- 0 to -10% ROI: 0.30 threshold (easier exit to protect capital)
- -10% to -25% ROI: 0.20 threshold (much easier to stop bleeding)
- Below -25% ROI: 0.10 threshold (very easy for damage control)

**Expected Impact**:
- Negative ROI exits no longer blocked by conservative thresholds
- Capital preservation when AI detects exhaustion signals
- bel scenario (-15.8% ROI, 0.910 exit score): Now exits with 0.30 threshold instead of being blocked by 0.55

### Chart Pattern Analysis Fix (Nov 24, 2025)
**Problem**: exit_chart_patterns table empty (0 rows) - AI unable to learn from historical exit patterns.

**Root Cause**: ChartAnalyzer not called before AI exit decisions, leaving pattern_analysis NULL → exit pattern saving code skipped.

**Solution Implemented (token_monitoring_manager.py)**:
Added async ChartAnalyzer calls before `ai_exit_engine.make_exit_decision()` to fetch both chart_result (indicators/trends) and price_history (raw candlesticks) for pattern analysis.

**Expected Impact**:
- exit_chart_patterns table now populates on every exit
- AI can learn from historical patterns to improve future decisions

### roi_pct KeyError Fix (Nov 24, 2025)
**Problem**: AI crashed with "Error in decision making: 'roi_pct'" during exit decisions.

**Root Cause**: dynamic_exit_threshold.calculate_threshold() returned dict without roi_pct field that AI logging expected.

**Solution Implemented (dynamic_exit_threshold.py)**:
Added roi_pct, time_in_position_minutes, tp_count to threshold_result dict on both success and fallback paths.

**Expected Impact**:
- AI exit decisions no longer crash
- Complete threshold logging for debugging

### AI Confidence Override Fix (Nov 24, 2025) - **CRITICAL bel Disaster Fix**
**Problem**: bel token disaster - AI wanted to exit with 0.94 confidence (94%!) but 0.55 threshold blocked it → token dumped from +200% ROI to -42% ROI.

**Root Cause**: Dynamic threshold system used ADDITIVE logic `exit_score > (hold_score + threshold)`, creating impossible math when `hold_score + threshold > 1.0`. System prioritized "conservative threshold" over high AI confidence, blocking exits even when AI was 94% certain.

**Evidence from Logs**:
- 16:07:31 - Exit Score: 0.940, Hold Score: 0.484, Gap: 0.456, Required: 0.550 → ❌ BLOCKED
- 16:34:26 - Exit Score: 0.910, Gap: 0.425, Required: 0.550 → ❌ BLOCKED (at -42% ROI!)
- Throughout entire dump: AI screaming "SELL!" but threshold system saying "Not good enough"

**Solution Implemented (dynamic_exit_threshold.py + ai_exit_decision_engine.py)**:
Added **High AI Confidence Override** to threshold calculation:
- If exit_score ≥ 0.85 (85%+ confidence) → threshold = 0.10 (trust very confident AI)
- If exit_score ≥ 0.75 (75%+ confidence) → threshold = 0.20 (trust confident AI)
- Otherwise → use normal ROI-based thresholds

AI exit engine now passes best_exit_score to threshold calculator, enabling confidence-based override.

**Expected Impact**:
- When AI is very confident (≥85%), it can exit regardless of conservative ROI-based thresholds
- bel scenario: 0.94 exit score would trigger 0.10 threshold, allowing exit at +80% instead of holding to -42%
- Prevents threshold math from blocking high-confidence AI signals
- Maintains threshold for low-confidence decisions (prevents noise trading)

### Database Schema Fix - Missing AI Telemetry Tables (Nov 24, 2025)
**Problem**: Critical AI decision tracking tables missing from production database, leaving us blind during incident investigations like bel disaster.

**Root Cause**: 
- Alembic migrations disabled (alembic_version table empty)
- app.py uses db.create_all() which only creates tables present at initial deployment
- Schema synchronizer only patches columns, doesn't add new tables
- AIExitDecisions and TokenMonitoringEvents were never added to models.py

**Tables Missing:**
1. ❌ `ai_exit_decisions` - AI's decision audit trail (what AI thought during exits)
2. ❌ `token_monitoring_events` - Monitoring timeline events (was bot asleep?)

**Solution Implemented (models.py)**:
Added two new SQLAlchemy models:

**AIExitDecisions Table:**
- Stores every AI exit decision for debugging and learning
- Fields: action_type, reasoning, confidence, exit_score, hold_score, threshold_met
- AI confidence override flag
- Full position context (ROI, drawdown, time in trade, TPs)
- Technical context (trend, momentum, velocity)
- Market context (price, market cap, liquidity)
- Indexed for fast queries by token, time, action type, ROI

**TokenMonitoringEvents Table:**
- Stores monitoring timeline (heartbeat, price_check, roi_update, ai_analysis)
- Links to monitoring_session_id
- Flexible JSONB event_data for event-specific details
- Enables timeline reconstruction and "was bot asleep?" debugging
- Indexed for fast queries by token, session, event type, timestamp

**Deployment:**
- Code changes added to models.py (lines 1033-1130)
- Tables will auto-create on next deployment restart via db.create_all()
- Architect approved schema as production-ready

**Expected Impact**:
- Can query AI's historical decisions via SQL (no more blind JSON file searches)
- Can reconstruct monitoring timelines for any position
- Can debug incidents like bel: "Did AI want to exit? What blocked it?"
- AI can learn from historical patterns stored in database
- Full audit trail for compliance and performance analysis