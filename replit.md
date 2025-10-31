# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot focused on the memecoin market. Its primary goal is to achieve positive ROI with high upside potential while minimizing significant losses. The system uses AI learning, historical pattern analysis, and advanced filtering to provide reliable trading signals, aiming for sustainable performance and risk mitigation through data-driven optimization.

## Recent Changes
**Oct 31, 2025 - CRITICAL: Near-Entry Protection System (Premature Exit Fix)**
- Fixed critical issue: Bot exiting positions within 1-2 minutes at small losses (-5% to -10%)
- Root cause: AI correctly detected dumps but immediately exited fresh positions without allowing recovery time
- User feedback: "We hold for 1 minute and sell at -5%, what was even the point in buying?"
- Solution: Implemented INTELLIGENT NEAR-ENTRY PROTECTION with conditional hold boosting
  - **Conditional Logic**: Only applies protection if exhaustion_score < 0.85 (not a severe dump)
  - If AI sees severe dump signals (exhaustion ≥ 0.85) → NO protection, trust AI and exit
  - If AI sees moderate volatility (exhaustion < 0.85) → Apply protection:
    - Positions <15 min old with ROI >-15%: +0.6 hold score boost (strong hold bias)
    - Positions <15 min old with ROI >-25%: +0.3 hold score boost (moderate protection)
    - Boost decays linearly over 15 minutes to allow normal AI scoring
  - Emergency exits still enabled for catastrophic losses (>25%) or severe AI dump predictions
- Database migration completed: All 12 new exit_chart_patterns columns verified in production
- 5-Stage intelligent profit-taking system now active (was in bootstrap mode due to missing DB columns)
- Files affected: ai_exit_decision_engine.py (lines 755-775)
- Expected behavior: Fresh positions get protection from normal volatility, but AI can still exit on genuine dump signals
- Deployment: Code deployed to development, user needs to republish to Reserved VM production

**Oct 31, 2025 - CRITICAL: Negative ROI Take-Profit Bug Fix**
- Fixed critical regression: Bot was sending "TAKE PROFIT" signals at negative ROI (-5.8%, -6.4%, -2.9%)
- Root cause: `_execute_partial_exit()` always called `_send_take_profit_signal()` regardless of ROI
- Solution: Added ROI check - negative ROI exits now send SELL signals, not TAKE_PROFIT
- Fixed hardcoded "+" sign in ROI messages that caused "+-5.8%" display artifacts
- Negative ROI exits now correctly classified as SELL and stop monitoring immediately
- Files affected: token_monitoring_manager.py (lines 774-805), ai_exit_decision_engine.py (lines 1365-1367, 1400-1402)
- **Database Migration**: Added 12 new columns to exit_chart_patterns table for DecisionEvidence storage
- Columns: market_state, dump_severity, expected_dump_pct, recovery_potential, recovery_classification, historical learning metrics
- Migration SQL provided in PRODUCTION_MIGRATION_SQL.sql (run in production database before deployment)

**Oct 31, 2025 - 5-Stage Intelligent Profit-Taking System**
- Implemented architect-designed profit-taking blueprint for capturing gains at market peaks
- Stage 1: Historical Learning Analyzer - queries 1,600+ exits for recovery rates, drawdowns, missed upside
- Stage 2: Dump Depth Predictor - classifies dumps as MINOR (0-15%), MEDIUM (15-35%), SEVERE (>35%)
- Stage 3: Recovery Potential Scorer - predicts rebound likelihood using 10 technical factors
- Stage 4: Tiered Exit Allocation Curve - maps dump/recovery predictions to 15-85% exit ranges
- Stage 5: Decision Evidence Logging - full traceability for continuous learning
- Added EXIT_SCORE_MARGIN = 0.15 (exit must score significantly higher than hold)
- Exit percentages now determined by chart analysis + historical patterns, NOT fixed ROI thresholds
- New modules: exit_learning_analyzer.py, dump_depth_predictor.py, recovery_potential_scorer.py
- Files refactored: ai_exit_decision_engine.py (complete profit-taking overhaul)

## User Preferences
Preferred communication style: Simple, everyday language.
Target performance: Positive ROI with 100%+ upside potential, avoid losses over 50%.
Priority: Quality over quantity - sustainable gains over fixed percentage targets.
Focus: Minimize rugs and major losses through data-driven optimization.
- Positions MUST always send TP/SELL signals before stopping monitoring - No silent stops allowed
- Buy Signal System LOCKED - super_ai_engine.py, adaptive_conviction_system.py, buy_signal_ai_learning.py are working and should not be modified without explicit approval
- NO SAFETY FILTERS FOR ACTIVE POSITIONS - Once monitoring starts, decisions are ONLY Hold/Sell/TP based on AI + chart analysis. Safety filters are for pre-entry filtering only.

## System Architecture

### Core Pipeline
The system processes tokens through a multi-stage pipeline:
- **Optimized Discovery**: Filters based on market cap, liquidity, age, and volume.
- **Market Validation**: Detects bot manipulation.
- **Security Verification**: Uses GoPlus API for risk scoring and honeypot detection.
- **Social Verification**: Analyzes Twitter trends and influencer engagement.
- **Technical Chart Analysis (TA)**: Incorporates RSI, momentum, support/resistance, and entry timing.
- **Expanded Conviction Scoring**: A 0-20 point system factoring entry timing and social trending.
- **Probabilistic AI Pattern Similarity**: Primary AI for pattern analysis and win rate prediction.

### Backend and Infrastructure
- **Flask Web Application**: Provides dashboard and RESTful API.
- **Event-Driven Processing**: Queue-based architecture with backpressure management.
- **Multi-Source Integration**: Combines various APIs with intelligent fallback mechanisms.
- **Self-Healing System**: Automatic API failure detection, circuit breaker patterns, and crash-proof auto-restarts.
- **Caching Layer**: LRU eviction for memory management.
- **Offline-Resistant Operation**: Persistent storage, append-only logging, and background sync.
- **Production Logging**: Database-backed for real-time visibility.
- **Critical Database Connection Handling**: Implements retry logic and session refreshing for PostgreSQL.

### Data Storage & Tracking
- **JSON-based Storage**: Token memory system for deduplication.
- **Bulletproof Tracking System**: Five independent, thread-safe tracking methods.
- **PostgreSQL**: Durable persistence for hourly statistics, Telegram audit logs, and exit signals.
- **Advanced Duplicate Prevention**: Atomic pre-send locking and three-layer deduplication.
- **Automatic Schema Bootstrap**: Ensures database tables are created on startup.

### Security & Risk Management
- **Token Contract Analysis**: GoPlus API assigns security risk scores.
- **Red Flag Filtering**: Rejects known scam patterns.
- **Signal Security Monitor**: Validates signals against quality controls and conviction scoring.
- **Minimum Confidence Enforcement**: Blocks signals with less than 60% AI confidence.
- **Post-Pump Detection**: Blocks tokens showing 4+ overextension signals.
- **LP Lock Verification**: Enforces liquidity lock requirements.
- **ATH Tracking & Anti-Dump System**: Tracks all-time high and triggers phased exits.
- **Zombie Signal Prevention**: Ensures signals are only sent if fully trackable.
- **Rug Pull Detection**: Real-time liquidity monitoring with 3-strike confirmation system.
- **Division-by-Zero Protection**: Guards against zero-value comparisons in data verification (Oct 31, 2025 fix).

### Signal Generation
- **V2 Conviction Scoring**: Additive system with measurable factors.
- **Dual Signal Types**: SNIPER (≥9 points) and EARLY_ENTRY (≥7 points).
- **Quality Over Quantity**: Strict thresholds for 1-3 high-quality signals daily.
- **ML Predictions**: Provides 3.5x - 8.0x multiplier predictions.
- **4-Tier Take-Profit System**: TP_1, TP_2, TP_3, TP_4 with monitoring stopping after 3 TPs or 1 SELL signal.

### Intelligent AI Exit System
- **5-Stage Profit-Taking Pipeline**: Takes profits at market peaks using chart analysis + historical learning
  - **Stage 1: Historical Learning** - Queries 1,600+ past exits to find similar patterns
    - Returns recovery rates, average drawdowns, missed upside statistics
    - Learns from exit_outcome_tracker, passive_learning_tracker, and ExitChartPatterns DB
    - Identifies if past similar exits were too early/late
  - **Stage 2: Dump Depth Prediction** - Classifies expected dump severity
    - Analyzes 7 factors: MTF reversal, ROI velocity, ATH dump, liquidity, sector correlation, reversal risk, historical patterns
    - Returns MINOR (0-15%), MEDIUM (15-35%), or SEVERE (>35%) dump classification
    - Confidence-weighted prediction with factor breakdown
  - **Stage 3: Recovery Potential Scoring** - Predicts rebound likelihood
    - Uses 10 factors: support proximity, momentum, trend, velocity, liquidity, volume, historical recovery rate, timeframe analysis, time in trade, market correlation
    - Returns 0-1 score for recovery probability
    - HIGH (>0.7), MODERATE (0.5-0.7), LOW (0.3-0.5), VERY_LOW (<0.3)
  - **Stage 4: Tiered Exit Allocation Curve** - Maps predictions to exit %
    - High recovery + minor dump → 15-25% exit (keep most position)
    - Balanced signals → 40-60% exit (take some profit)
    - Severe dump + low recovery → 85% exit (protect capital)
    - NO fixed ROI thresholds - decisions based on market conditions
  - **Stage 5: Decision Evidence Logging** - Full traceability for learning
    - Logs market state, dump predictions, recovery scores, historical cohort matches
    - Enables passive learning to improve exit timing over time
- **EXIT_SCORE_MARGIN = 0.15**: Exit action must score 0.15+ higher than hold (ensures bearish dominance before exiting)
- **NO Minimum Holding Time**: Allows emergency exits when tokens dump anytime
- **Continuation vs Exhaustion Scoring**: Dynamic scoring based on market conditions, not hardcoded ROI thresholds.
- **Passive Learning Integration**: Loads post-exit outcomes to determine if past exits were too early/late, feeding into future decisions.
- **Adaptive Check Intervals**: Fast 15min checks for first 6 hours or active tokens, slower 30-60min for stabilized tokens.
- **Momentum Confirmation**: Avoids exiting during strong pumps (momentum >0.8, trend >0.7).
- **Reversal Detection**: Multi-timeframe reversal analysis across 5m/15m/1h windows.
- **Chart Analysis Integration**: Uses support/resistance, trend, and momentum.
- **ROI Velocity Tracking**: Monitors profit rate changes across multiple time windows.
- **Risk-Adjusted Position Sizing**: Dynamically adjusts exit percentages (15-85%) based on dump predictions and recovery potential.
- **Passive Learning Tracker**: Tracks tokens after exit for up to 7 days with resilient delisting detection.
- **Market Correlation Detection**: Detects sector-wide dumps to boost exit urgency.

## External Dependencies

### Primary APIs
- **DexScreener API**: Token discovery and real-time price data.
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