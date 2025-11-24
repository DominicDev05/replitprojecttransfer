# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot focused on Pump.fun tokens. Its primary goal is to generate significant positive ROI while minimizing losses. The system uses AI learning, historical pattern analysis, and advanced filtering to provide reliable trading signals exclusively from Pump.fun, leveraging its guaranteed liquidity locks to mitigate rug pull risks. It targets tokens with verified locked liquidity from bonding curve to Raydium/Meteora graduation.

## User Preferences
Preferred communication style: Simple, everyday language.
Target performance: Positive ROI with 100%+ upside potential, avoid losses over 50%.
Priority: Quality over quantity - sustainable gains over fixed percentage targets.
Focus: Minimize rugs and major losses through data-driven optimization.
Signal Target: ~10 signals per day.
Positions MUST always send TP/SELL signals before stopping monitoring - No silent stops allowed.
Buy Signal System LOCKED - super_ai_engine.py, adaptive_conviction_system.py, buy_signal_ai_learning.py are working and should not be modified without explicit approval.
NO SAFETY FILTERS FOR ACTIVE POSITIONS - Once monitoring starts, decisions are ONLY Hold/Sell/TP based on AI + chart analysis. Safety filters are for pre-entry filtering only.

## Recent Changes

### Schema Synchronizer Implementation (Nov 24, 2025)
**Philosophy**: "Add new columns automatically, never delete existing data"

**Problem**: Alembic/Flask-Migrate auto-migration system was generating destructive DROP COLUMN operations during deployment.
- Deployment detected stale Alembic metadata → generated DROP COLUMN for "unknown" columns
- Even with manually created migrations, deployment still showed DROP COLUMN warnings
- Required creating Alembic migrations for every schema change (tedious and error-prone)

**Root Cause**:
1. Replit's deployment system automatically runs Flask-Migrate migrations
2. Alembic metadata from Nov 14 was stale and didn't include new columns
3. Alembic interpreted new columns as "extra" → generated destructive DROP operations
4. SQLAlchemy's `db.create_all()` alone doesn't add columns to existing tables

**Solution Implemented (Architect-Approved)**:
1. **Removed Flask-Migrate**: Uninstalled flask-migrate package and removed from app.py
2. **Created Schema Synchronizer (schema_synchronizer.py)**:
   - Detects missing columns (present in models.py but not in database)
   - Adds them using `ALTER TABLE ... ADD COLUMN IF NOT EXISTS`
   - NEVER drops or modifies existing columns
   - Runs automatically on every deployment after `db.create_all()`
3. **No More Manual Migrations**: Just add columns to models.py and deploy!

**Expected Impact**:
- New columns automatically added on deployment (no manual migrations)
- Existing columns NEVER deleted (no DROP COLUMN operations)
- Clean deployment logs showing "✅ Schema synchronized: X column(s) added"
- Simplified workflow: modify models.py → deploy → columns appear automatically

**Technical Details**:
- Schema Synchronizer uses PostgreSQL's `DO $$ ... END $$` blocks with IF NOT EXISTS checks
- Compares SQLAlchemy metadata vs actual database schema using `inspect(engine)`
- Generates column definitions using SQLAlchemy's CreateColumn compiler
- Runs inside startup transaction for atomic schema updates

### Data Collection System Overhaul (Nov 21, 2025)
**Philosophy**: "We can't improve AI without data - prioritize LEARNING signals to build pattern database"

**Problem**: Catch-22 situation where tokens with insufficient historical data were being rejected, preventing data collection.
- LOL token case study: Blocked by overextension filter (correct) but duplicate cache prevented re-evaluation after metrics improved dramatically (Vol/MC 0.1x → 7.4x)
- SuperAI crashes resulted in REJECT signals instead of collecting outcome data

**Root Causes**:
1. Insufficient pattern data (<5 matches) caused confidence penalties → rejection
2. 24-hour duplicate cache blocked retry-authorized tokens
3. SuperAI crashes returned REJECT instead of LEARNING
4. Missing verdict logging made debugging difficult

**Solutions Implemented**:
1. **Insufficient Data Bypass (super_ai_engine.py)**:
   - Tokens with <5 pattern matches now automatically become LEARNING signals
   - Bypasses confidence penalties while maintaining all security checks
   - Returns immediately to prevent later logic from overwriting LEARNING state
   - Category: "INSUFFICIENT_DATA_COLLECTION"

2. **Retry System Integration (unified_sender.py)**:
   - Duplicate check now respects retry system authorization
   - Reads retry memory without mutating state (prevents double-counting attempts)
   - Allows re-evaluation after cooldowns (15min, 1hr, 3hr) when metrics improve
   - Retry candidates bypass 24-hour duplicate cache

3. **SuperAI Crash → LEARNING (super_ai_engine.py)**:
   - Analysis crashes now return LEARNING (not REJECT)
   - Confidence set to 50% (neutral) with category "ANALYSIS_CRASH"
   - Collects outcome data to improve system reliability
   - Enhanced error logging with full token context and stack traces

4. **Enhanced Diagnostic Logging**:
   - SuperAI crashes log token name, address, market cap, error type, and full traceback
   - Retry bypass logs show when duplicate cache is bypassed for retry candidates
   - Insufficient data bypass logs show pattern count and raw confidence

**Expected Impact**: 
- LEARNING signals sent even with sparse data (builds pattern database)
- Tokens can be re-evaluated after metrics improve (captures late bloomers)
- Crashes don't block data collection (system learns from failures)
- Better debugging with comprehensive logging

**Database Schema Notes**:
- `telegram_audit_log` uses `sent_at` column (not `timestamp`)
- `position_contexts` table tracks Entry/Exit AI consensus records
- Production queries must use correct column names for reliable tracking

### LEARNING Signal Fix (Nov 21, 2025 - Earlier)
**Problem**: LEARNING signals (50-64% confidence) were being generated by Entry AI but not sent to Telegram.
**Root Cause**: Two blockers in unified_sender.py:
1. AI Consensus check required Exit AI approval even for data-collection signals
2. 50% confidence minimum was too tight, rejecting borderline 50-55% tokens

**Solution Implemented**:
1. **Bypass Consensus for LEARNING**: Data collection signals skip the Entry/Exit AI consensus check
2. **Lowered Confidence Minimum**: LEARNING threshold reduced from 50% to 45%
3. **Enhanced Logging**: Added "📚 [LEARNING BYPASS]" logs to track LEARNING signal flow

**Expected Impact**: LEARNING signals now flow through to Telegram for data collection and pattern database building.

## System Architecture

### Core Pipeline
The system processes Pump.fun tokens through a multi-stage pipeline including:
- **Pump.fun Discovery**: Exclusive token discovery.
- **Optimized Filtering**: Filters based on market cap, liquidity, age, and volume.
- **Automatic Lock Verification**: Leverages Pump.fun's inherent liquidity lock.
- **Market and Social Verification**: Detects bot manipulation and analyzes Twitter trends.
- **Technical Chart Analysis (TA)**: Incorporates RSI, momentum, support/resistance, and entry timing.
- **Expanded Conviction Scoring**: A 0-20 point system factoring entry timing and social trending.
- **Probabilistic AI Pattern Similarity**: Primary AI for pattern analysis and win rate prediction.
- **AI Consensus System**: Ensures agreement between Entry AI and Exit AI before signal issuance.
- **AI Rejection Learning System**: Tracks rejected tokens for continuous improvement.

### Backend and Infrastructure
- **Flask Web Application**: Provides a dashboard and RESTful API.
- **Event-Driven Processing**: Queue-based architecture with backpressure management.
- **Self-Healing System**: Features automatic API failure detection, circuit breakers, and auto-restarts.
- **Caching Layer**: Utilizes LRU eviction.
- **Offline-Resistant Operation**: Employs persistent storage, append-only logging, and background synchronization.
- **Production Logging**: Database-backed for real-time visibility.
- **Critical Database Connection Handling**: Implements retry logic and session refreshing for PostgreSQL.

### Data Storage & Tracking
- **JSON-based Storage**: Token memory system for deduplication.
- **Bulletproof Tracking System**: Five independent, thread-safe tracking methods.
- **PostgreSQL**: Used for durable persistence of hourly statistics, Telegram audit logs, exit signals, and position contexts.
- **Advanced Duplicate Prevention**: Employs atomic pre-send locking and three-layer deduplication.
- **Smart Exit AI Database Learning**: Continuously refines exit timing from every exit.

### Security & Risk Management
- **PumpFunSecurityGate (3-Layer Verification)**: A unified security system:
  - **Layer 1 - GoPlusAdapter**: API-based checks for mint/freeze authority and honeypots.
  - **Layer 2 - OnChainAuthorityInspector**: Blockchain verification via Helius RPC.
  - **Layer 3 - HolderConcentrationAnalyzer**: Ensures top holder <40% and top 5 combined <65%.
- **Pump.fun Rug Protection**: Addresses all known Pump.fun rug scenarios.
- **Red Flag Filtering**: Rejects known scam patterns.
- **Signal Security Monitor**: Validates signals against quality controls and conviction scoring, enforcing minimum AI confidence.
- **Post-Pump Detection**: Blocks tokens showing 4+ overextension signals.
- **LP Lock Verification**: Ensures 100% liquidity lock guarantee.
- **ATH Tracking & Anti-Dump System**: Tracks all-time high and triggers phased exits, with a hard drawdown guard.
- **Rug Pull Detection**: Real-time liquidity monitoring with a 3-strike confirmation system.

### Signal Generation
- **V2 Conviction Scoring**: Additive system with measurable factors.
- **Dual Signal Types**: SNIPER (≥9 points) and EARLY_ENTRY (≥7 points).
- **Signal Volume Target**: ~10 signals daily.
- **AI Confidence Tiers**: BUY (≥65% confidence, ≥9 conviction), LEARNING (50-64% confidence), Rejected (<50% confidence).
- **ML Predictions**: Provides 3.5x - 8.0x multiplier predictions.
- **4-Tier Take-Profit System**: TP_1, TP_2, TP_3, TP_4 with monitoring stopping after 3 TPs or 1 SELL signal.

### Intelligent AI Exit System
- **5-Stage Profit-Taking Pipeline**: Takes profits at market peaks using chart analysis and historical learning.
- **Smart Exit AI with Chart-Aware HOLD Boosts**: Prevents premature exits by respecting memecoin volatility.
- **Near-Entry Protection System**: Conditionally applies a hold score boost to new positions (<15 min old) with moderate losses.
- **Continuation vs Exhaustion Scoring**: Dynamic scoring based on market conditions.
- **Passive Learning Integration**: Loads post-exit outcomes to refine future decisions.
- **Adaptive Check Intervals**: Fast checks for active tokens, slower for stabilized ones.
- **Momentum Confirmation**: Avoids exiting during strong pumps.
- **Reversal Detection**: Multi-timeframe reversal analysis.
- **Market Correlation Detection**: Detects sector-wide dumps to boost exit urgency.

## External Dependencies

### Primary APIs
- **DexScreener API**: Token discovery, real-time price data, and liquidity lock verification.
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