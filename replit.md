# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot designed for Pump.fun tokens. Its primary goal is to achieve significant positive ROI and minimize losses by leveraging AI-driven analysis, historical pattern recognition, and advanced filtering. The system focuses on identifying reliable trading signals, particularly for tokens with verified locked liquidity to mitigate rug pull risks. It aims to be a leading autonomous trading solution in the Pump.fun ecosystem, capitalizing on early-stage opportunities with robust risk management and sustained profitability.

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

### GPT-4o-mini AI Decision Agent (Apr 2026 — INTEGRATED)
Replaces the rule-based entry pipeline (Stages 2-4 + SuperAI) with a single LLM-based agent.
Toggle: `USE_AI_AGENT` env var (true=new AI, false=old pipeline). AI handles entry only; exit system unchanged.
Integration complete in `start_bot.py` — AI pipeline inserted after security gate, before legacy entry gates.
Fallback mode: 3+ API errors in 10 min → routes ALL tokens through old pipeline. Auto-recovery every 5 min.

**Modules:**
-   `ai_prompt_templates.py` — System prompt v1.0, output schema, builder functions. ✅ BUILT
-   `ai_decision_agent.py` — OpenAI API caller, resilient parser, validation overrides, fallback mode. ✅ BUILT
-   `ai_data_collector.py` — Multi-timeframe candle fetch (5m/15m/1h/4h), trend classifier, S/R, RSI, social. ✅ BUILT
-   `ai_decision_logger.py` — Logs decisions to `ai_decisions` table, updates daily `ai_system_metrics`. ✅ BUILT
-   `ai_wait_queue_manager.py` — In-memory + DB queue (max 15), 5 trigger types, expiry/invalidation/eviction. ✅ BUILT
-   `start_bot.py` integration — AI pipeline wired with toggle, WAIT queue monitor, signal execution. ✅ INTEGRATED
-   `unified_sender.py` — AI signal format shows Quality/Timing scores + position size in Telegram signals. ✅ BUILT
-   `berlin_hourly_scheduler.py` — AI Agent metrics section in hourly report (evals, BUY/WAIT/SKIP, costs, latency). ✅ BUILT

**New DB Tables:**
-   `ai_decisions` — Every AI evaluation with scores, reasoning, latency, cost, outcomes.
-   `ai_wait_queue` — Persistent WAIT queue surviving restarts.
-   `ai_system_metrics` — Daily aggregates (eval counts, costs, win rates).

**Decision Matrix (v1.1):** Quality≥55 AND Timing≥50→BUY; Quality≥55 AND Timing 35-49→WAIT; else→SKIP.
**Post-AI Gates:** Min quality 55, min confidence 50.
**Position Sizing:** FULL (both≥75), HALF (both≥55, one<75), QUARTER (marginal).
**TP Mode System (v1.3, Apr 2026):** AI assigns SCALP/SWING/RUNNER per token at entry.
-   SCALP: +10/+20/+30% TP ladder, -12% hard stop (quick flips, weak structure)
-   SWING: +20/+40/+60/+80% TP ladder, -18% hard stop (default, balanced)
-   RUNNER: +30/+60/+100/+150/+200% TP ladder, -15% hard stop → breakeven after TP1 (strong momentum)
-   RUNNER guardrail: quality≥75 AND timing≥65 required, else downgraded to SWING
-   Exit percentages per TP level modulated by momentum score (strong momentum → take less)
-   TP mode stored in `TrackingState.ai_tp_mode`, displayed in Telegram buy signal
**Multi-TF Rules (v1.1):** Age-aware — young tokens (<4h) get relaxed 1h/4h caps; unknown TFs ignored; null holder/social data treated as neutral.
**Anti-Anchoring (v1.2, Apr 2026):** Prompt uses placeholders instead of numeric examples. Score distribution rules enforce full 0-100 range. Backend guard detects scores of exactly 72/65/70 (old example values) and applies ±3 jitter. Anti-anchoring instruction explicitly forbids default scores.
**Cost:** ~$0.0004/call, ~$27/month at 85 calls/day.

### Legacy Pipeline Architecture (will be bypassed when USE_AI_AGENT=true)
The pipeline separates three concerns: QUALITY, SAFETY, and TIMING.

**Pipeline 0 — Security Layer** (pre-Stage-1, still active in both modes):
-   Cluster detection v4 (Apr 2026): hybrid block/penalty system with medium-cluster sell-check
    - HARD BLOCK for extreme cases: single cluster ≥70%, OR 8+ wallets + selling, OR mega-cluster (3+ sources ≥70% combined + selling)
    - HARD BLOCK for medium clusters: cluster ≥40% with 2+ wallets actively selling (Apr 2026 addition — catches Kai Ken / Happy Horse style rugs)
    - PENALTY for everything else: scaled 5-45% based on cluster size, concentration %, and advanced risk score
    - Structured cluster profiles passed to AI agent: cluster_score, cluster_type, wallets_involved, max_cluster_share, multi_hop_depth, severity
    - AI prompt updated with SECURITY/CLUSTER RISK RULES for interpreting cluster data
-   Pump.fun origin check v2 (Apr 2026): API 530 graceful handling
    - When Pump.fun API returns 530 and token is on pumpswap (verified by DexScreener), allow with 15% confidence penalty
    - Previous behavior: hard-block if token address didn't end in 'pump' — incorrect assumption
-   Holder density v2 (Apr 2026): two-layer rug protection
    - Layer 1: Tiered density limits — MC<$100K: block >8/1K, MC<$250K: >6/1K, MC<$500K: >5/1K
    - Layer 1: Count limits — block at 2x expected max per MC tier (graduated tokens get 1.5x relaxation)
    - Drawdown-aware: uses peak_distance_pct from chart analysis to estimate ATH MC
    - If ATH MC ≥2x current MC → pullback mode: density limits relaxed up to 3x, expected_max uses ATH tier
    - Layer 2: Distribution quality — avg hold size <$30 = dust pattern, flat top10 + high count = fake dist
    - Layer 2: Dust check uses ATH-adjusted avg hold size for pullback tokens
    - Layer 2: Cumulative penalty ≥50% = hard block
    - Holder count fetched via Helius `getTokenLargestAccounts` RPC (Apr 2026 fix v2, uses cluster cache first)
    - Fetched count injected into token_data so AI agent also receives real holder data
    - Missing holder data (Helius failure) gets 15% confidence penalty
    - verify_token() wrapped with OSError safety net — I/O errors return pass-through with 25% confidence penalty instead of crashing
    - production_logger.py fully fail-safe — print() in except handlers wrapped with own try/except
-   Holder concentration check: age-aware thresholds (Apr 2026)
    - Standard: top1 >25%, top3 >45%, top5 >55%, top10 >60% → BLOCK
    - Young tokens (<2h): relaxed to top1 >35%, top3 >60%, top5 >70%, top10 >75%
    - Marginal violations on young tokens → confidence penalty (10-25%) instead of block
-   Bubblemaps cluster check v2 (Apr 2026): graduated response
    - top3 clusters ≥50% → hard BLOCK (extreme)
    - top3 clusters 25-49% → confidence penalty (15-35%, scaled)
    - 4+ clusters ≥60% combined → hard BLOCK
    - 4+ clusters 35-59% → confidence penalty (15-30%)
-   Holder density v2 (Apr 2026): deep pullback awareness
    - Drawdown relaxation cap raised 3x → 6x for retraced tokens
    - Deep pullback (>90% off ATH): Layer 1 density blocks skipped entirely
    - Cluster/sybil detection still active for deep pullbacks
-   Confidence penalty stacking v2 (Apr 2026): infra vs security separation
    - Infrastructure penalties (API failures, rate limits) capped at 25% total
    - Security penalties (real findings — clusters, sybil, density) uncapped
    - Prevents cascading rejections when data layer is degraded
-   LIFETIME_PND with recovery clause (structure_score >= 60 allows past P&D tokens)
-   PND_VERTICAL_DUMPS: requires 3+ unrecovered dumps (was 2)
-   PND_CYCLE, PUMP_HISTORY_KILLER
-   Wallet cluster detection v2.0 (Apr 2026): `advanced_cluster_detector.py`
    - Multi-hop funding trace (2-3 hops via Helius `getSignaturesForAddress` + `getTransaction`)
    - Union-Find disjoint set merges clusters sharing common hop-2/hop-3 ancestors
    - Graph structure analysis: hub-spoke detection, Gini coefficient, CV, high centrality nodes
    - Timing analysis: burst funding (<60s between txns), rapid distribution patterns
    - Dynamic thresholds: age/holder/MC-aware block thresholds (young+small=stricter)
    - Composite risk scoring (0-100) replaces binary sell/no-sell — blocks on structural+timing evidence even without sells
    - Block threshold: min 60 (was 45), range 60-85 based on age/holder/MC factors
    - Removed hardcoded `pct>=30% AND score>=45` override that made threshold meaningless (was a tautology)
    - Sub-threshold risks apply confidence penalty instead of hard block
    - Integrated into `_detect_wallet_clusters`: runs after hop-1, merged clusters replace source_clusters
    - 40s timeout + full error isolation — falls back to basic analysis on failure
-   Coordinated buy detection: threshold 35 txs/10s (was 20), accounts for organic Pump.fun sniping
-   Mint/freeze authority checks
-   Pump.fun origin verification, LP lock verification

**Chart Trend Pre-Filter — REMOVED (Apr 2026):**
-   Previously blocked tokens with `death_spiral` direction or `trend_score <= -4` before security gate
-   Also ran `should_block_signal()` blocking peak_distance >80%, h1_change <-40%, lifecycle 'death'
-   Removed because: over-blocking legit pullback tokens (bearish + 50% retrace = score -4 = killed)
-   Downstream coverage: AI agent does independent 4-TF trend analysis; legacy Stage 1 has lifecycle blocking
-   Chart analysis still runs and data is passed to AI agent / legacy pipeline as context

**Stage 1 — Momentum/Lifecycle**:
-   Token lifecycle classification (accumulation, breakout, distribution)
-   Live regime classifier (blocks distribution/dead rebound)
-   Blow-off detection with higher-lows and price-holds-70% exemptions

**Stage 2 — Structure/Pattern** (structure-score dominant):
-   Structure Score (0-100): higher_lows + trendline + resistance_touches + volume_trend + consolidation
-   Pass logic: structure_score >= 55 (independent pass) OR pattern_conf >= 45

**Stage 3 — Entry Timing** (binary PASS/DEFER):
-   Near resistance (<3%) → DEFER
-   Weak breakout (vol < 1.3x) → DEFER
-   Bad risk/reward (upside < 8% AND downside > 12%) → DEFER

**Stage 4 — Final Decision**:
-   Simple rule: score >= 50 → SEND SIGNAL

### Additional Features
-   **Ignition Engine**: Identifies tokens poised to pump using an "Ignition Score."
-   **AI Learning & Chart Analysis**: ChartAnalyzer with 25 sub-factors, BullishPatternDetector for chart patterns and pressure score.
-   **Regime Guard Authority Layer**: Top-level exit authority, enforcing 100% sells for defensive exits.
-   **Three-Layer Exit Architecture**: ROI Autopilot, Anticipatory Exit, Momentum Decay Exit, Contextual Exit, Defensive Exit with Hybrid Stop-Loss.
-   **Momentum Decay Exit** (Apr 2026): Fires between Anticipatory and Contextual layers. Detects post-pump stalling (volume -30%+ AND price <3% range over 3 candles) and forces 50% exit before support breaks. Only fires once per token. Requires peak ROI ≥10% and drawdown ≥3% from peak.
-   **Hybrid Stop-Loss System**: 3-mode context-aware (Hard Stop, Behavior-Based, Structural Exits).
-   **Watchlist System**: Continuous token monitoring for setups developing over time.
-   **Conviction-Based Position Sizing**: Position size scales with conviction and holder distribution.
-   **Re-entry Cooldown**: Prevents re-entering recently closed tokens for a specified period.

### UI/UX
A Flask-based web interface manages API endpoints and signal messaging, with extensive polish for clearer user communication.

### Backend and Infrastructure
The system uses Flask with an event-driven, queue-based architecture. It incorporates self-healing design, API failure detection, circuit breakers, auto-restarts, and caching. PostgreSQL is used for data storage.

## External Dependencies

### Primary APIs
-   **OpenAI API** (GPT-4o-mini): AI entry decision agent. Key: OPENAI_API_KEY.
-   **DexScreener API**: Token discovery, real-time price, liquidity lock verification.
-   **TweetScout API**: Social media verification and engagement.
-   **GoPlus API**: Token security analysis.
-   **Solana Tracker API**: Real-time token data and market validation.
-   **RugCheck API**: LP verification.
-   **DexPaprika API**: OHLCV candle data.

### Secondary APIs & Fallbacks
-   **BirdEye API**: Fallback for OHLCV data.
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
-   **OpenAI Python SDK**: openai>=2.30.0 for GPT-4o-mini integration.
