# Solana Memecoin Discovery System

## Overview
The Solana Memecoin Discovery System is an autonomous cryptocurrency trading bot focused on Pump.fun tokens. Its main purpose is to achieve significant positive ROI and minimize losses through AI-driven analysis, historical pattern recognition, and advanced filtering. The system prioritizes identifying reliable trading signals, particularly for tokens with verified locked liquidity to mitigate rug pull risks. It aims to become a leading autonomous trading solution in the Pump.fun ecosystem by leveraging early-stage opportunities with robust risk management and sustained profitability.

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

### Core Pipeline and Features
The system utilizes a multi-stage pipeline for token discovery, filtering, and analysis, culminating in an AI consensus system with rejection learning. All signals are classified as BUY or REJECT, with BUY signals requiring high AI confidence, conviction, and passage through pattern and safety gates, always utilizing a LayeredExitSystem with failsafe protection.

Key features include:
-   **Smart Entry Gates**: Pre-SuperAI filtering based on ATH, volume, and price action.
-   **Ignition Engine**: Identifies tokens poised to pump using an "Ignition Score".
-   **Age Zone System & DEDE**: Categorizes tokens by age and defers entry decisions for `TOO_EARLY` or `WAITING_FOR_EXPANSION` tokens.
-   **Dead Token Filter & Pump History Killer**: Blocks unsuitable tokens based on past performance.
-   **Holder Analysis & Contextual Distribution Detection**: Identifies and blocks suspicious token allocations.
-   **AI Learning & Chart Analysis**: Utilizes ChartAnalyzer for technical indicators with 25 sub-factors for AI learning.
-   **Security & Risk Management**: Multi-layer security for rug protection, red flag filtering, LP lock verification, and real-time rug pull detection.
-   **Regime Guard Authority Layer**: Top-level exit authority, enforcing 100% sells for defensive exits.
-   **Structure Priority System**: Dynamically weights trendline versus support signals.
-   **Projected Structure Detector**: Detects and projects bearish trendlines to defer entries.
-   **Binary Exit System**: Defensive/danger exits are binary (HOLD or SELL 100%).
-   **Three-Layer Exit Architecture**: ROI Autopilot, Anticipatory Exit, Contextual Exit, culminating in a Defensive Exit with a Hybrid Stop-Loss System.
-   **Hybrid Stop-Loss System**: 3-mode context-aware system (Hard Stop, Behavior-Based Exits, Structural Exits).
-   **FAILSAFE Redesign**: Mode-aware FAILSAFE with cooldowns and adjusted thresholds.
-   **Kill-Switch Enhancements**: Expanded thresholds and enforced 100% sells.
-   **Performance Optimization**: ATR-adaptive S/R validation, graduated conviction penalty, dominant structure scanning, softened trendline retest logic, and structure-governed TP system.
-   **Watchlist System**: Continuous token monitoring for setups developing over time.
-   **Entry Quality & Gate Overhaul**: Includes fixes for trendline-aware range gates, per-gate rejection counters, and weighted penalty scoring.
-   **Analysis Improvements**: Support strength scoring, adaptive peak profit protection, bearish trendline deferral, and robust runner core completion with momentum collapse detection.
-   **Advanced Exit Logic**: Pullback-aware TPs, absolute runner protection, and post-entry P&D reclassification.
-   **Anti-Falling-Knife Architecture**: Prevents entries during sustained downtrends.
-   **Conviction-Based Position Sizing**: Position size scales with conviction and holder distribution.
-   **Dynamic TP Allocation (T001, Mar 2026)**: `_compute_momentum_score()` in LayeredExitSystem evaluates 5 factors (macro trend, volume, candle structure, TL status, price velocity) to produce a 0–100 score at each TP event. Score maps to exit %, letting the system take less when momentum is strong and more when it's fading.
-   **5-TP Ladder with tp_fires_count Guard (T002, Mar 2026)**: All three mode tables expanded to 5 TPs. TP1–4 use `ExitAction.TP_DYNAMIC`; TP5 always FULL_EXIT. The old `cumulative_tp_pct` guard replaced with `tp_fires_count` on TrackingState — each level fires at most once regardless of how much % was taken.
-   **1-Touch Trendline Memory (T004, Mar 2026)**: `_check_bullish_trendline_active` now activates TL memory on 1 confirmed touch + ≥2 higher lows in last 10 candles, with a tighter 4% margin (vs normal 6%). Fixes MISSILE-style premature "no TL" signals after the first bounce.
-   **Zero-Bullish-Signal Entry DEFER (T005, Mar 2026)**: In `_check_technical_setup`, when `bullish_context_score == 0` (no TL, no higher lows, no compression, no vol expansion) AND `range_pos > 0.45` with no confirmed TL, hard DEFER fires before entering. Targets TRUMPOIL/COW style mid-range entries with no directional reason.
-   **Re-entry Cooldown (T006, Mar 2026)**: Module-level `_recently_closed` dict in `token_monitoring_manager.py` records all 6 position close paths. `start_bot.py` scan loop checks this dict and skips any token closed in the last 30 minutes. Prevents FRED-style double-entry after an exit.
-   **Kill-Switch TL Fix (Mar 2026)**: Replaced the inline trendline check in `ai_exit_decision_engine.py` kill-switch block with a call to `_check_bullish_trendline_active(chart_data, state=tracking_state)` on the layered exit system. This means TL memory (`_confirmed_tl_level`), T004 1-touch logic, and the higher-low proxy are all respected — matching what the rest of the system uses. Tokens with intact trendlines are no longer wrongly killed.
-   **Profit-Taking Improvements (Mar 2026)**:
    - **F1 — Consolidation Detection**: Added Factor 6 to `_compute_momentum_score()` in `layered_exit_system.py`. When TL is active + price range over last 5 candles is tight (<8%) + volume is declining → accumulation pattern detected → +20 bonus score. Prevents misreading healthy consolidation as "fading momentum" and triggering a 40% exit.
    - **F2 — Score Map Tuning**: Reduced TP exit % across all score bands: ≥75→8%, ≥55→15%, ≥35→22%, ≥15→30%, <15→40% (was 10/18/28/40/60). Caps worst-case TP1 exit at 30-40% instead of 40-60%.
    - **F3 — ZOO-Guard**: In Layer 3 defensive exit path (`layered_exit_system.py`), when ascending TL breaks but the dominant horizontal support is still intact (price > dom_sup * 0.97) AND last candle is green (bounce confirmed) → block the FULL_EXIT and treat as a TL retest off horizontal support. Prevents selling during false TL breaks when the underlying structure holds.
    - **F4 — Descending Channel Gate**: New `_check_descending_channel()` DEFER gate in `entry_gates.py`. Checks last 8 candles for ≥5/7 declining highs AND ≥5/7 declining lows. If confirmed descending channel → DEFER entry until structural reversal. Exception: if price has already broken above the last swing high (breakout confirmed), gate passes. No `metrics_db.add_rejection_reason()` per user preference.
    - **Post-Pump Dump Gate (Mar 2026)**: New `_check_post_pump_dump()` DEFER gate in `entry_gates.py`. Root cause: PURE_PUMP gate was treating active dump phases as "healthy pullbacks" (h6 < -10 → `has_pullback=True`) allowing entries into post-pump crashes (LUFFY: 24h +563%, 6h -28.69%; brainrot: 24h +490%, 6h -28.48%). Gate fires when: 24h change > 200% AND (h1 < -3% OR h6 < -8%) AND peak_distance > 15% → DEFER. Fresh entries (low 24h change like Tahlequah, MECHA) are unaffected. No `metrics_db.add_rejection_reason()` per user preference.
    - **ATH Spike Top Guard (Mar 2026)**: Added to `_check_ath_proximity()` in `entry_gates.py`. Apple fix: h1 +110% vertical spike while within 10% of ATH — bot was entering at the absolute peak. Standard ATH gate missed it because spike volume looks "healthy." New condition: if h1 > 60% AND distance_from_ATH < 10% → DEFER regardless of volume. Complements the Post-Pump Dump gate (which requires 24h > 200%, Apple only had +91%).
-   **Signal Messaging Update (Mar 2026)**: TP counter fixed from `1/3` to `1/5` to match the 5-TP ladder. Final TP threshold updated from `>=3` to `>=5`. TP reason strings are now cleaned via `_clean_tp_reason()` which strips internal log prefixes (`AI Partial Exit (X%):`, `🎯 LAYERED EXIT: [MODE_X] AUTOPILOT`) before displaying to users. BUY signal format stripped of fake hardcoded sections (5.5x/11.5x targets, Strategy: High Growth, Time Horizon: 2-7 days, hardcoded Signal Analysis bullets) — now shows only real data.
-   **BullishPatternDetector (Mar 2026)**: New module `bullish_pattern_detector.py` with 8 pattern detectors (ascending triangle, bull flag, staircase, flat base, falling wedge, liquidity sweep reversal, double bottom, symmetrical triangle). Computes a 0–100 pressure score from 5 factors (higher lows, compression, volume trend, wick rejections, failed breakdowns). Uses time compression factor (faster pattern = more reliable on Pump.fun), fake pattern filter, and trap detection. Returns 4-tier entry decision: BUY/EARLY_BUY/WATCH/DEFER with actionable defer messages. Leverages existing `chart_analyzer` outputs where available for higher accuracy.
-   **Three New Entry DEFER Gates (Mar 2026)**:
    - **Holder API-Failure Gate**: In `entry_gates.py`, before ATH gate. If `cluster_detection_failed=True` AND `top_holder_pct=0` AND `top5_combined_pct=0` → DEFER "HOLDER_DATA_UNAVAILABLE". Catches Helius API failures that caused `top_holder_pct=0` to silently pass the security gate's 25% threshold check. Also defers if `top_holder_pct > 15%` (more conservative than the security gate's 25% threshold). No `metrics_db` call.
    - **Bullish Pattern Required Gate**: In `entry_gates.py`, after descending channel gate. Calls `detect_bullish_pattern()`. Confirmed pattern or pressure≥70 → pass. Forming pattern + decent pressure → DEFER to DEDE PATTERN_WATCH state. No pattern at all → DEFER with actionable message naming what patterns to watch for. No `metrics_db` call.
    - **MODE_B + Near-Resistance Gate**: In `entry_gates.py`, after ignition engine. If ignition score <65 (MODE_B territory) AND validated resistance within 15% AND no confirmed pattern breaking out → DEFER "MODE_B_AT_RESISTANCE". Prevents low-conviction entries buying straight into resistance ceilings. No `metrics_db` call.
-   **Signal Format Polish (Mar 2026)**:
    - **TP Cleaning Regex Expanded**: `_clean_tp_reason()` in `unified_sender.py` now strips no-bracket MODE prefixes (`MODE_C SAFETY SKIM:`, `MODE_B AUTOPILOT:`), trailing `→ TP1/2` artifacts, and `(structure dictates rest)` parentheticals. ROI reformatting fixed double-`+` bug by using `abs(float(roi_raw))`.
    - **DEDE Format Fixed**: `{passed}/{required} passed` → `{passed}/4 signals confirmed` in QUALITY SIGNALS block.
    - **Pattern in BUY Signals**: `_clean_buy_reasoning()` now reads `confirmed_pattern`, `pattern_stage`, `pattern_confidence` from `token_data` and prepends the pattern name to BUY signal reasoning (e.g. "Ascending Triangle breaking out (82% conf) — strong ignition (74/100), ascending trendline confirmed.").

### UI/UX
A Flask-based web interface manages API endpoints.

### Backend and Infrastructure
The system uses Flask with an event-driven, queue-based architecture, incorporating self-healing design, API failure detection, circuit breakers, auto-restarts, and caching. PostgreSQL is used for data storage.

## External Dependencies

### Primary APIs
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