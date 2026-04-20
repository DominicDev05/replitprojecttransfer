# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot designed for Pump.fun tokens. Its primary goal is to achieve significant positive ROI and minimize losses through AI-driven analysis, historical pattern recognition, and advanced filtering. The system focuses on identifying reliable trading signals, particularly for tokens with verified locked liquidity to mitigate rug pull risks. It aims to be a leading autonomous trading solution in the Pump.fun ecosystem, capitalizing on early-stage opportunities with robust risk management and sustained profitability.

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

### GPT-4o-mini AI Decision Agent
The system primarily utilizes a GPT-4o-mini AI Decision Agent for entry decisions, replacing a rule-based entry pipeline. This agent integrates with various modules for data collection, decision logging, and queue management. It includes a sophisticated decision matrix for BUY/WAIT/SKIP signals, dynamic position sizing, and a TP Mode System (SCALP/SWING/RUNNER) assigned at entry. Anti-anchoring mechanisms (blocking scores 65/68/70/72/75) and multi-timeframe rules enhance decision quality.

### Continuation Entry System (Apr 2026, OFF by default)
A third entry type implemented in `continuation_entry_detector.py`, gated by env var `USE_CONTINUATION_ENTRY` (default false). When enabled, exempts BUY decisions from EXTENDED_FROM_SUPPORT, MID_RANGE_NO_EDGE, and BAD_RR_RATIO blocks if a confirmed continuation pattern is matched.
- **Three patterns**: A) Breakout Retest, B) HH/HL Pullback, C) Consolidation/Flag
- **Mandatory uptrend filter**: HH/HL structure AND 10-EMA alignment (with fresh-trend fallback)
- **Three tiers**: STRONG / MEDIUM / WEAK with tier-aware R/R floors (1.3 / 1.5 / 1.8) and position-size caps (FULL / HALF / QUARTER)
- **Stricter risk controls**: parabolic block at >20% in ≤3 candles, volume-collapse hard block at <0.50 ratio, WEAK tier requires Q≥72/T≥67
- **Entry priority**: breakout > near_support > continuation (when multiple flags True)
- **Threshold change**: EXTENDED_FROM_SUPPORT loosened 15%→25% to match continuation logic
- Full spec: `continuation_entry_spec.md`

### Entry Validation System (Apr 2026)
Hard rules that override AI BUY decisions to SKIP:
- **Downtrend + support bounce** (lower swing highs OR below 15m MA with lower highs) → SKIP
- **Near resistance without breakout** (within 3% of resistance) → SKIP
- **Extended from support (>15%)** without breakout → SKIP
- **Mid-range** (>8% from both support and resistance, no breakout) → SKIP
- **Bad R/R ratio** (<1.5:1 upside/downside) → SKIP
Only two entry types allowed: near support (in uptrend/neutral) OR clean breakout.
Backend validation thresholds aligned with prompt: Q>=55, T>=50, Conf>=50.

### WAIT→BUY Upgrade System (Apr 2026)
Backend deterministic override when AI says WAIT but scores qualify:
- **Trigger**: Q>=60 AND T>=50 AND no downtrend detected → convert WAIT to BUY
- Position sizing auto-assigned: FULL (both>=75), HALF (both>=55), QUARTER (marginal)
- Entry validation gates still apply after conversion (downtrend, resistance, R/R checks)
- Prompt v1.4 reinforces BUY bias: "MUST choose BUY when thresholds met"

### System Mode Classifier (Apr 2026)
After AI suggests tp_mode, the system independently validates and can override:
- **RUNNER upgrade**: AI says SWING but breakout + expanding vol + 3TF alignment + 0 bearish → system upgrades to RUNNER (quality gate lowered to 70 when breakout+volume combo present)
- **SCALP downgrade**: near resistance + weak momentum + no structure → system forces SCALP
- **SCALP downgrade**: 3+ bearish TFs + declining volume → system forces SCALP
- Adds `mode_confidence` field (high/medium/low) based on signal alignment

### Mode-Aware Exit Architecture (Apr 2026)
Peak Profit Protection and Hard Trailing Floor use mode-specific thresholds:
- **RUNNER**: wide tolerance (60/55/65% drawdown from peak allowed — expected to swing)
- **SCALP**: tight tolerance (25/35/40% — lock profits fast)
- **SWING**: standard tolerance (30/40/50%)
Universal +20% TP is SKIPPED for mode-enabled tokens — mode TP ladder controls execution.

### Security Cluster Redesign (Apr 20, 2026)
Replaced the 6-overlapping-cluster-checks system with a simple 2-check system based on REAL mint supply:
- **Real-supply denominator (S1)**: Added `_call_helius_token_supply` calling `getTokenSupply` RPC. The `total_supply` field returned by `_call_helius_with_rate_limit` is now the **actual mint supply**, not the broken `sum(top20 amounts)`. If RPC fails → `total_supply=0` → existing fail-safe defer fires. Eliminates the 1.4–3x percentage inflation bug for graduated tokens.
- **Per-token bonding-curve PDA exclusion (S2)**: `lp_address_resolver._build_lp_owner_set` now derives the Pump.fun bonding-curve PDA via `find_program_address([b"bonding-curve", mint], 6EF8rr…)` and adds it to the per-token LP owner set. This stops misclassifying the curve as a "whale top-1" on pre-graduation tokens. Requires `solders` (installed).
- **Post-graduation AMM pool exclusion (S2 follow-up)**: `lp_address_resolver.resolve_lp_atas` now does a second-hop check via `_resolve_owners_program_batch`. PumpSwap/Raydium pools are per-token PDAs whose wallet addresses are not in any static set, but the wallet's program-owner IS a known AMM program. After the 1st-hop owner match, unmatched owners are batch-fetched and matched against `AMM_PROGRAMS_FOR_2ND_HOP` (PumpSwap, PumpSwap legacy, Raydium AMM v4/CPMM/CLMM, Pump bonding curve program). Critically excludes System Program `1111…` from the 2nd-hop set — that's the program-owner of every regular wallet. Real-data validation: 360noscope420blazeit (graduated to PumpSwap) went from false top1=60.8% → correct top1=6.5% after 2nd-hop excluded the pool PDA owned by `pAMMBay…`.
- **Check A — Concentration**: top1<15%, top5<25%, top10<40% of real supply. No top3 hard rule, no age-relaxation, no penalty path. Pass or block.
- **Check B — Cluster**: any merged cluster with ≥3 wallets controlling >40% of real supply → BLOCK with reason `cluster_majority_concentration`. The composite ADV_CLUSTER risk score, sell-aware branches (`large_cluster_with_sells`, `medium_cluster_with_sells`), and penalty ladder are gone.
- **Unwired (S5)**: `_detect_sybil_grid` and `_detect_shared_funder_clusters` (both call sites) are no longer in the call chain — function definitions retained for archival reference. `_detect_fresh_wallet_cluster` and `_check_bubblemaps_clusters` demoted to penalty-only (any BLOCK they would issue is logged and downgraded).
- **Unchanged**: density / LAYER 0 airdrop heuristics, mint/freeze/liquidity-lock checks, coordinated-buy detection, popular-funder guard in `advanced_cluster_detector.merge_clusters`, deterministic source ordering, `token_rejections` DB instrumentation, Apr 18 calibration text below.
- **Backtest harness**: `tools/cluster_audit_backtest.py` replays Check A live against a list of audit token mints with a deployment gate that requires KICAU + HOLD to pass. (Audit mints in the script are placeholders — supply real ones to run a meaningful backtest.)

### Security Gate Calibration (Apr 18, 2026)
After deterministic LP detection (`lp_address_resolver`) was deployed, the holder concentration check correctly stopped silently absorbing the top holder as "probable LP". This exposed two over-blocking patterns:
- **LAYER 1 holder-density blocks** (`density_extreme_sub100k/250k/500k`) now require BOTH high density AND `avg_hold_size < $50`. Density alone over-blocked retail-distributed memecoins; pairing with avg-hold preserves uncpope-style rug detection (density=384 AND $20 avg) while letting legitimate $30-50/wallet retail launches pass.
- **`max_top_holder_pct` raised 25% → 30%**. Pre-graduation Pump.fun bonding curve PDAs are not deterministically excluded by the LP resolver (only AMM owners are), so legit pre-grad tokens routinely show top1=25-32% from the curve itself. Cluster gates + top3/top5/top10 thresholds (unchanged) still catch concentration risk.
- LAYER 0 airdrop_signature (holders>1000 AND avg<$30), all cluster gates, ADV_CLUSTER, partial-pass refusal, and Bubblemaps hub-spoke detection are unchanged — they continue to catch uncpope, CHILLASTER, and equivalent rug patterns.

### Legacy Pipeline Architecture (bypassed when `USE_AI_AGENT=true`)
The legacy pipeline, active when the AI agent is not in use, focuses on QUALITY, SAFETY, and TIMING.
- **Security Layer**: Features advanced cluster detection, Pump.fun origin checks, multi-layer holder density analysis, holder concentration checks, and Bubblemaps cluster integration (with hub-spoke dense graph detection: 10+ connected wallets AND >30% supply → HARD BLOCK). Also includes comprehensive wallet cluster detection, coordinated buy detection, and mint/freeze authority checks.
- **Momentum/Lifecycle**: Classifies token lifecycle and blocks distribution/dead rebound stages.
- **Structure/Pattern**: Evaluates token structure (e.g., higher lows, trendlines) using a Structure Score.
- **Entry Timing**: Filters out entries with unfavorable risk/reward ratios or weak breakouts.
- **Final Decision**: Based on a cumulative score threshold.

### Additional Features
- **Ignition Engine**: Identifies tokens with high pump potential.
- **AI Learning & Chart Analysis**: Utilizes a ChartAnalyzer with multiple sub-factors and a BullishPatternDetector.
- **Regime Guard Authority Layer**: Provides top-level exit authority.
- **Three-Layer Exit Architecture**: Incorporates ROI Autopilot, Anticipatory Exit, Momentum Decay Exit, Contextual Exit, and a Hybrid Stop-Loss System. Specific exits include Stagnation Exit, Breakout Failure Exit, Progressive Time Pressure, and dynamic stops for RUNNER mode.
- **Trade Filter / Minimum Edge Check**: A post-AI BUY gate that blocks conflicting signals or marginal setups.
- **Watchlist System**: Continuously monitors tokens for developing setups.
- **Conviction-Based Position Sizing**: Adjusts position size based on conviction and holder distribution.
- **Re-entry Cooldown**: Prevents immediate re-entry into recently closed tokens.

### UI/UX
A Flask-based web interface provides API endpoints and handles signal messaging.

### Backend and Infrastructure
The system uses Flask with an event-driven, queue-based architecture, featuring self-healing design, API failure detection, circuit breakers, auto-restarts, and caching. PostgreSQL is used for persistent data storage.

## External Dependencies

### Primary APIs
-   **OpenAI API**: GPT-4o-mini for AI entry decisions.
-   **DexScreener API**: Token discovery, real-time price, liquidity lock verification.
-   **TweetScout API**: Social media verification.
-   **GoPlus API**: Token security analysis.
-   **Solana Tracker API**: Real-time token data.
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
-   **OpenAI Python SDK**: For GPT-4o-mini integration.