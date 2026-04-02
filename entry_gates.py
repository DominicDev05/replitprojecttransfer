"""
Entry Gates - Pre-SuperAI filtering for smart entries

Dec 26, 2025 - Created to prevent bad buy signals

These gates are applied BEFORE SuperAI analysis to filter out tokens that:
1. Have already pumped (near 24h ATH)
2. Have insufficient volume (low activity)
3. Have poor historical win rates
4. Are in bearish technical setups (descending resistance)

🔥 Jan 8, 2026 UNIFIED SIGNAL SYSTEM: All signals are now BUY or REJECT
No more LEARNING signals - everything is either BUY (passes all gates) or REJECT (blocked)

Hard blocks (REJECT signal):
- RSI_DATA_UNAVAILABLE, RSI_OVERBOUGHT
- WYCKOFF_BLOCK, WYCKOFF_ERROR
- CONTINUATION_NO_DATA, CONTINUATION_BLOCK, CONTINUATION_ERROR
- NO_STRUCTURE, PURE_PUMP, ATH proximity, low volume
- ALL gate failures now result in REJECT (no soft blocks)
"""

import logging
from typing import Dict, Any, Tuple, List, Optional

logger = logging.getLogger("entry_gates")

try:
    from logging_utils import log_entry_summary, log_rejection_to_db
    LOGGING_UTILS_AVAILABLE = True
    logger.info("✅ [ENTRY_GATES] log_rejection_to_db imported successfully")
except ImportError as e:
    LOGGING_UTILS_AVAILABLE = False
    log_rejection_to_db = None
    logger.warning(f"⚠️ [ENTRY_GATES] Failed to import log_rejection_to_db: {e}")

# 🔧 Jan 22, 2026: AI Starvation Safety Valve - auto-relax thresholds when AI is starving
try:
    from hourly_metrics_db import metrics_db
    METRICS_DB_AVAILABLE = True
except ImportError:
    METRICS_DB_AVAILABLE = False
    metrics_db = None
    logger.warning("⚠️ hourly_metrics_db not available - AI starvation detection disabled")

try:
    from structure_gate import structure_gate, StructureQuality
    STRUCTURE_GATE_AVAILABLE = True
except ImportError:
    STRUCTURE_GATE_AVAILABLE = False

try:
    from defer_audit_system import defer_audit_logger
    DEFER_AUDIT_AVAILABLE = True
except ImportError:
    DEFER_AUDIT_AVAILABLE = False
    defer_audit_logger = None

STAGE4_BYPASS = False

# Module-level dedup: prevents the same (CA, UTC-hour) from being logged twice
# even when the pipeline re-discovers a token with a brand-new token_data dict.
# Key format: "{contract_address}:{YYYYMMDDHH}"
_outcome_logged_global: dict = {}


def clear_outcome_log_for_token(token_address: str) -> None:
    """Remove a token's dedup entry so it can be re-logged after a defer/re-evaluation.

    Called by start_bot.py when pulling a token from the defer queue for re-evaluation.
    Without this, a Stage-3-blocked token that is deferred and comes back in the same
    UTC hour is silently skipped by Layer-2 of _log_eval_outcome, so Stage-4 blocks
    never appear in the evaluated-tokens timeline.
    """
    from datetime import datetime as _dt
    _current_hour = _dt.utcnow().strftime('%Y%m%d%H')
    _key = f"{token_address}:{_current_hour}"
    _outcome_logged_global.pop(_key, None)


def _log_eval_outcome(token_data: dict, outcome_type: str,
                      stage_blocked: str, reason: str = '') -> None:
    """
    Task #21: Log the FIRST non-buy pipeline outcome for a token this evaluation hour.

    Two-layer deduplication:
    1. Per-dict check (token_data['_outcome_logged_hour']) — fast path for watchlist tokens
       that keep the same dict across evaluations.
    2. Module-level dict keyed by (CA, UTC-hour) — catches fresh pipeline discoveries
       that create a new token_data dict each scan cycle (e.g. "pump can" logged 13 times).

    outcome_type: HOLDER / FK / DT / S4 / NO_PATTERN / HARD_BLOCK / LOW_SCORE
    """
    from datetime import datetime as _dt
    _current_hour = _dt.utcnow().strftime('%Y%m%d%H')

    # Layer 1: fast in-dict check
    if token_data.get('_outcome_logged_hour') == _current_hour:
        return

    # Layer 2: module-level CA+hour check (guards against fresh dicts)
    _ca = (token_data.get('address') or
           token_data.get('token_address') or
           token_data.get('contract_address') or '')
    if _ca:
        _global_key = f"{_ca}:{_current_hour}"
        if _global_key in _outcome_logged_global:
            # Sync the dict so layer-1 catches subsequent calls without a dict lookup
            token_data['_outcome_logged_hour'] = _current_hour
            return
    if DEFER_AUDIT_AVAILABLE and defer_audit_logger:
        try:
            defer_audit_logger.log_pipeline_outcome(
                token_data, outcome_type, stage_blocked, reason
            )
            if _ca:
                _outcome_logged_global[_global_key] = True
            token_data['_outcome_logged_hour'] = _current_hour
            token_data['_outcome_logged'] = True  # keep for backwards compat
        except Exception:
            pass

try:
    from continuation_gate import continuation_gate, ContinuationDecision
    CONTINUATION_GATE_AVAILABLE = True
except ImportError:
    CONTINUATION_GATE_AVAILABLE = False
    logger.warning("⚠️ continuation_gate not available - Late-stage pump filtering disabled")

try:
    import requests
    from datetime import datetime, timedelta
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False
    logger.warning("⚠️ requests not available - Lifetime P&D check disabled")

import json as _json_mod

# Signal score floor: minimum total_score to pass Stage 4 and produce a signal
# STRONG_BUY >= 75, BUY >= 60, SPECULATIVE >= 50; floor = 50 (any signal tier)
_SIGNAL_BUY_FLOOR = 50  # absolute minimum score for any signal (SPECULATIVE tier threshold)

_TOP_CANDIDATES_FILE = '/tmp/pipeline_top_candidates.json'

def _update_top_candidates(entry: dict):
    """
    Maintain /tmp/pipeline_top_candidates.json for the hourly report.
    Keeps the top 10 tokens by score seen this hour.
    entry keys: token_name, symbol, score, token_stage, pipeline_path, status, defer_reason
    """
    try:
        try:
            with open(_TOP_CANDIDATES_FILE, 'r') as _f:
                candidates = _json_mod.load(_f)
            if not isinstance(candidates, list):
                candidates = []
        except Exception:
            candidates = []

        # Upsert by token_name: replace existing entry for same token
        candidates = [c for c in candidates if c.get('token_name') != entry.get('token_name')]
        candidates.append(entry)
        # Keep top 10 by score
        candidates = sorted(candidates, key=lambda x: x.get('score', 0), reverse=True)[:10]

        with open(_TOP_CANDIDATES_FILE, 'w') as _f:
            _json_mod.dump(candidates, _f)
    except Exception:
        pass

# Gate Configuration
GATE_CONFIG = {
    # ATH Proximity Gate: Block if price is within X% of 24h ATH
    'ath_proximity_threshold_pct': 25.0,  # Don't enter if within 25% of ATH
    
    # Minimum Volume Gate
    'min_volume_5min_usd': 5000,  # Minimum $5K 5min volume
    'min_volume_mc_ratio_pct': 3.0,  # OR at least 3% of MC traded in 5min
    
    # Win Rate Gate
    'min_weighted_win_rate_pct': 60.0,  # Minimum 60% weighted win rate
    
    # Diagonal Resistance Gate
    # 🔥 Jan 19, 2026: Relaxed from -0.30 to -0.70 (memecoins look bearish before ignition)
    'max_diagonal_pressure': -0.70,  # Block if diagonal pressure below this (bearish)
    'block_descending_resistance': True,  # Block when descending resistance detected
    
    # Technical Structure Gate (Dec 27, 2025)
    # Require visible technical structure (support OR trendline) before allowing entry
    # Tokens with no structure look like pump-and-dumps: went up for no reason, will crash for no reason
    'require_technical_structure': True,  # Require at least support OR trendline
    # 🔥 Dec 29, 2025: Strengthened support validation (was 1 touch = too weak)
    'min_support_touches': 2,  # Minimum number of support level touches (2 = tested)
    'require_sharp_bounce': True,  # Prefer sharp bounces over slow hovers
    'detect_pure_pumps': True,  # Flag tokens with no pullback as high risk
    
    # 🔥 Wyckoff-Lite Structure Gate (Dec 29, 2025) - NEW
    # Deep analysis of price structure to detect pure pump-and-dumps
    # Uses consolidation ratio, pump speed, support touches, base width
    'enable_wyckoff_gate': True,  # Enable Wyckoff-lite structure analysis
    'wyckoff_block_threshold': 25,  # Score 0-25 = block (pure pump-dump)
    'wyckoff_learning_only_threshold': 50,  # Score 26-50 = learning only, no BUY
    
    # 🆕 RSI Overbought Gate (Jan 1, 2026) - CRITICAL for pump-dump detection
    # Block entry when RSI > 80 (extremely overbought = high dump risk)
    # For memecoins, RSI > 80 is the threshold (not 70) due to volatility
    'enable_rsi_gate': True,  # Enable RSI overbought check
    'rsi_overbought_threshold': 80,  # Block if RSI > 80
    
    # 🆕 Continuation Probability Gate (Jan 3, 2026)
    # Block late-stage pump entries with no reset structure
    # Only activates after detecting a significant recent pump
    'enable_continuation_gate': True,  # Enable late-stage pump filtering
    
    # 🆕 Pump Speed Gate (Jan 7, 2026) - HARD BLOCK
    # Block tokens that pumped too fast recently (likely pump & dump in progress)
    # User requirement: No entries after vertical pumps with no consolidation
    'enable_pump_speed_gate': True,  # Enable pump speed detection
    'pump_speed_20min_threshold_pct': 60.0,  # 🔥 Jan 9, 2026: Tightened from 80% to 60% (expert recommendation)
    'pump_speed_40min_threshold_pct': 100.0,  # 🔥 Jan 9, 2026: Tightened from 120% to 100%
    
    # 🆕 Past Pump Gate (Jan 9, 2026) - HARD BLOCK - Expert recommendation
    # Block tokens that had a large pump in the past 30-60 minutes
    # KAMIYO, BLACKFISH, GREENLAND, FREN, NIGGAWHALE would have been blocked
    'enable_past_pump_gate': True,
    'past_pump_30min_threshold_pct': 60.0,  # Block if +60% in last 30min
    'past_pump_60min_threshold_pct': 100.0,  # Block if +100% in last 60min (was 120%)
    'past_pump_5min_candle_threshold_pct': 35.0,  # Block if any 5m candle >35%
    
    # 🆕 P&D History Gate (Jan 9, 2026) - HARD BLOCK - Expert recommendation  
    # Block tokens that have already done a pump-and-dump cycle
    # GREENLAND, FREN, NIGGAWHALE had previous P&D patterns
    'enable_pnd_history_gate': True,
    'pnd_pump_threshold_pct': 150.0,  # Detect pump of +150%
    'pnd_dump_threshold_pct': -50.0,  # followed by dump of -50%
    'pnd_cycle_time_hours': 3.0,  # within 3 hours
    'pnd_vertical_dump_threshold_pct': -30.0,  # or 2+ vertical dumps >-30%
    'pnd_vertical_dump_count': 3,  # Task #40: Raised from 2 to 3 (normal Pump.fun volatility caught too often)
    
    # 🔥 FALLING KNIFE GATE (Jan 28, 2026) - Expert analysis
    # Prevents buying into sustained downtrends (lower-lows)
    # Defers tokens until bullish structure forms (higher-lows, reclaims)
    # Spec: 3+ lower-lows (1% tolerance) AND >5% drop in 5 candles
    'enable_falling_knife_gate': True,
    'falling_knife_lower_low_threshold': 3,  # 3+ lower-lows = falling knife
    'falling_knife_fast_drop_threshold_pct': -5.0,  # >5% drop in 5 candles = falling knife (spec)

    # 🔥 BREAKOUT QUALITY FILTER (Mar 2026, Task #10) - Expert-identified Missing Piece #3
    # Prevents fake breakouts, liquidity grabs, and weak pushes from triggering BREAKOUT entries.
    # Applies ONLY to BREAKOUT entry_type at the moment of issuing the entry signal.
    'enable_breakout_quality_filter': True,
    'bqf_body_ratio_min': 0.40,       # Candle body must be ≥40% of total range (fake breakouts have tiny bodies)
    'bqf_close_pos_min': 0.40,        # Close must be in upper 60% of candle range (wick-only close = grab)
    'bqf_volume_conviction': 1.5,     # Breakout candle volume must be ≥1.5x 10-candle average
    'bqf_vol_lookback': 10,            # Candles to compute average volume for conviction check

    # 🔥 IGNITION ENGINE v1.0 (Jan 10, 2026) - Expert-approved system
    # Detects tokens about to pump, not just safe tokens
    # 🔧 Jan 20, 2026 FIX: Lowered threshold from 55 to 45 (expert recommendation)
    # Score 0-100: ≥70 = MODE_C, 45-69 = MODE_B, <45 = SIZE_DOWN (not reject)
    'enable_ignition_engine': True,
    'ignition_score_threshold_mode_c': 70,  # Score ≥70 → BUY with MODE_C (runner)
    'ignition_score_threshold_mode_b': 45,  # 🔥 FIX: 55→45 - Score 45-69 → BUY with MODE_B (standard)
    'ignition_score_threshold_reject': 45,  # 🔥 FIX: 55→45 - Score <45 → SIZE_DOWN (not hard reject)
    
    # Age Zone Configuration (replaces hard 60-min minimum)
    'age_zone_too_early_min': 3,  # <3 min = too early
    'age_zone_early_max_min': 25,  # 3-25 min = early zone (strict rules)
    'age_zone_core_max_min': 90,  # 10-90 min = core zone (main hunting)
    'age_zone_late_min': 120,  # >120 min = late zone (breakout only)
    
    # 🔥 FAST EXPANSION BYPASS (Feb 3, 2026) - Expert-approved system
    # Allows obvious runners to skip DEDE waiting queue
    # Requires 2+ higher-lows (MANDATORY) PLUS any 2-of-3:
    # - Volume expansion (2x average)
    # - Resistance reclaim (price above recent high)
    # - Rising MA (price above rising 10-candle MA)
    'enable_fast_expansion_bypass': True,
    'fast_expansion_min_higher_lows': 2,  # MANDATORY: 2+ higher-lows
    'fast_expansion_volume_surge': 2.0,   # Volume > 2x average
    'fast_expansion_resistance_reclaim_pct': 1.0,  # Close above recent resistance by 1%
    'fast_expansion_ma_slope_threshold': 3.0,  # MA rising 3%+
    
    # Dead Token Filter (Jan 10, 2026)
    # 🔧 Jan 22, 2026: Lowered from 35% to 20% - expert recommendation
    # 🔧 Mar 2026 Task #20: Raised age 90→120, pump 20%→30% (53% wrong-block rate on 24h audit)
    # Early winners often show only 20-25% before real ignition; now only truly stagnant tokens earn defer
    'enable_dead_token_filter': True,
    'dead_token_age_threshold_min': 120,  # Check tokens >120 min old (was 90)
    'dead_token_pump_threshold_pct': 15.0,  # Task #40: Lowered from 30% to 15% (28% gains were being blocked)
    
    # Pump History Killer - Enhanced P&D detection
    'pump_history_killer_pump_pct': 300.0,  # ≥300% pump
    'pump_history_killer_dump_pct': -70.0,  # followed by ≥70% dump
    'pump_history_killer_ath_ratio': 0.5,  # and currently <50% of ATH
    
    # 🔥 STRUCTURE STATE MACHINE (Jan 17, 2026) - Expert-approved system
    # Classifies tokens by market structure phase to block post-P&D trash
    # Runs BEFORE Ignition Engine to prevent entering distribution/drift phases
    'enable_structure_state_machine': True,
    'structure_type_a_max_prior_pump_pct': 100.0,  # TYPE A: Max prior pump for accumulation
    'structure_type_b_max_prior_pump_pct': 150.0,  # TYPE B: Max prior pump for reclaim
    'structure_type_b_min_pullback_pct': 25.0,     # TYPE B: Min pullback for healthy reset
    'structure_type_c_min_pump_pct': 150.0,        # TYPE C: Min pump to qualify as distribution
    'structure_type_c_time_since_peak_min': 30.0,  # TYPE C: Min time since peak (recency window)
    'structure_type_c_ath_ratio': 0.60,            # TYPE C: Current price <60% of ATH
    'structure_type_d_min_age_minutes': 60.0,      # TYPE D: Min age for dead range check
    'structure_type_d_volume_ratio_threshold': 0.3,  # TYPE D: Volume <30% of avg = dead
    
    # 🔥 LIVE REGIME CLASSIFIER (Jan 19, 2026) - Expert-approved system
    # Blocks DISTRIBUTION/DEAD_REBOUND tokens BEFORE all other gates
    # This is the FIRST gate that runs - catches active dumps like ATTENTION, TROUVE, VANISH
    # 🔧 Jan 20, 2026 FIX: Reduced dead_rebound window from 180 to 120min (expert recommendation)
    'enable_live_regime_classifier': True,
    'live_regime_pump_threshold_pct': 150.0,       # Prior pump ≥150% = potential distribution
    'live_regime_ath_ratio_threshold': 0.60,       # Current price <60% of ATH = dumped
    'live_regime_distribution_max_min': 45,        # <45 min since peak = immediate distribution
    'live_regime_dead_rebound_max_min': 120,       # 🔥 FIX: 180→120 min = dead rebound window (was overblocking)
    
    # 🔥 EXPANSION TRIGGER ENGINE (Jan 19, 2026) - Expert-approved system  
    # 🔧 Jan 20, 2026 FIX: Changed from BLOCK to WAITING state (expert recommendation)
    # Entry ONLY occurs when expansion is confirmed (compression → breakout)
    # NOW: Tokens without expansion go to WAITING_FOR_EXPANSION state, not REJECT
    'enable_expansion_trigger': True,
    'expansion_trigger_blocks': False,             # 🔥 NEW: False = WAITING state, True = hard block
    'expansion_volume_slope_threshold': 0.10,      # Volume slope >10% = accelerating
    'expansion_time_reset_min': 45,                # Min time since last expansion
    'expansion_breakout_candles_required': 2,      # Need 2 consecutive closes above range
    
    # 🔥 LIFETIME P&D GATE (Jan 20, 2026) - CRITICAL EMERGENCY FIX
    # Blocks tokens that have EVER had a 180%+ pump followed by 60%+ dump in their lifetime
    # This catches repeat P&D tokens like ragebait, ai67x, TRUMP, SR that slip through
    # recent-only P&D checks. Uses 1h candles to scan up to 15 days of history.
    'enable_lifetime_pnd_gate': True,
    'lifetime_pnd_pump_threshold_pct': 180.0,      # Pump ≥180% = major pump
    'lifetime_pnd_dump_threshold_pct': -60.0,      # Dump ≤-60% from peak = confirmed dump
    'lifetime_pnd_min_age_minutes': 30,            # Only check tokens >30 min old (need history)
}


class EntryGates:
    """
    Smart entry filtering system
    
    Applies technical and quality gates BEFORE SuperAI analysis
    to prevent entering tokens that are likely to fail.
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or GATE_CONFIG
        self._starvation_relaxed = False  # Track if we're in relaxed mode
        self._last_starvation_check = 0
        logger.info("🚪 Entry Gates initialized with smart entry filtering")
    
    def _check_ai_starvation(self) -> bool:
        """
        🔧 Jan 22, 2026: AI Starvation Safety Valve (Expert recommendation)
        
        When social_passed >= 50/hour BUT ai_analyzed < 5/hour,
        the AI is being starved and thresholds need relaxing.
        
        Returns True if starvation detected and thresholds should be relaxed.
        """
        import time
        current_time = time.time()
        
        # Check at most once per minute to avoid spamming
        if current_time - self._last_starvation_check < 60:
            return self._starvation_relaxed
        self._last_starvation_check = current_time
        
        if not METRICS_DB_AVAILABLE or metrics_db is None:
            return False
        
        try:
            stats = metrics_db.get_current_stats()
            if not stats:
                return False
            
            social_passed = stats.get('social_passed', 0)
            ai_analyzed = stats.get('ai_analyzed', 0)
            
            # Starvation condition: Many tokens pass social but few reach AI
            if social_passed >= 50 and ai_analyzed < 5:
                if not self._starvation_relaxed:
                    logger.warning(f"🚨 AI STARVATION DETECTED: {social_passed} passed social but only {ai_analyzed} reached AI - RELAXING thresholds")
                    self._starvation_relaxed = True
                return True
            else:
                if self._starvation_relaxed:
                    logger.info(f"✅ AI starvation resolved: {ai_analyzed} tokens now reaching AI")
                    self._starvation_relaxed = False
                return False
                
        except Exception as e:
            logger.error(f"❌ Error checking AI starvation: {e}")
            return False
    
    def _get_relaxed_threshold(self, key: str, normal_value: float, relaxed_value: float) -> float:
        """Get threshold value - relaxed if in starvation mode"""
        if self._check_ai_starvation():
            return relaxed_value
        return normal_value
    
    def evaluate(self, token_data: Dict[str, Any], 
                 chart_data: Dict[str, Any] = None,
                 pattern_match_data: Dict[str, Any] = None) -> Tuple[bool, List[str], bool]:
        """
        Evaluate all entry gates for a token
        
        Args:
            token_data: Token information including price, volume, market cap
            chart_data: Chart analysis results (support/resistance, trendlines)
            pattern_match_data: Historical pattern matching results (win rates)
            
        Returns:
            Tuple of (passed: bool, rejection_reasons: List[str], is_hard_block: bool)
            - passed=False means at least one gate failed
            - rejection_reasons explains why
            - is_hard_block=True means NO signal should be sent (not even LEARNING)
            
        🔥 Jan 3, 2026: Added is_hard_block to enforce gates on ALL signals
        Hard block gates: RSI, Wyckoff, Continuation (safety-critical)
        Soft block gates: ATH, Volume, Technical structure (can still collect LEARNING data)
        """
        rejection_reasons = []
        hard_block_reasons = []  # 🔥 NEW: Track which rejections are hard blocks
        gate_penalty = 0.0  # Mar 2026: Weighted float accumulator — final DEFER/PASS decided at end

        # Penalty decay for deferred rechecks (expert recommendation Mar 2026)
        # Bearish conditions from 20+ minutes ago are less relevant — allow token to "redeem" itself
        # Formula: multiplier = 0.7^(elapsed_min / 20) clamped at minimum 0.3
        import time as _time
        if token_data.get('is_deferred_recheck') and token_data.get('_defer_discovered_at'):
            _elapsed_min = (_time.time() - token_data['_defer_discovered_at']) / 60.0
            penalty_multiplier = max(0.3, 0.7 ** (_elapsed_min / 20.0))
            if penalty_multiplier < 0.9:
                logger.info(f"   ⏱️ Deferred recheck: penalty_multiplier={penalty_multiplier:.2f} ({_elapsed_min:.1f}min elapsed)")
        else:
            penalty_multiplier = 1.0

        token_name = token_data.get('name', 'Unknown')

        # =========================================================================
        # PIPELINE RESUME FAST-PATH (Mar 2026)
        # When a deferred token re-enters at Stage 2/3/4, it has already passed all
        # legacy safety gates on the first evaluation. Re-running those gates would
        # undo the DEFER semantics and impose hard blocks that don't belong here.
        # Fast-path: skip directly to _run_stages_2_to_4() and return immediately.
        # Stage 1 lifecycle re-classification is still run (it's lightweight and
        # necessary to update token_stage/pipeline_path after the deferral window).
        # =========================================================================
        _pipeline_resume_stage = int(token_data.get('defer_resume_stage', 0) or 0)
        if _pipeline_resume_stage >= 2:
            logger.info(
                f"🔄 PIPELINE RESUME FAST-PATH [{token_name}]: "
                f"resuming from Stage {_pipeline_resume_stage} — skipping legacy gates"
            )
            # Re-run Stage 1 classifier to refresh token_stage/pipeline_path
            _stage_candle_data_fp = (
                token_data.get('candle_data') or
                (chart_data.get('candle_data') if chart_data else None)
            )
            try:
                from token_stage_classifier import classify_token_stage
                _stage_result_fp = classify_token_stage(_stage_candle_data_fp, token_data, chart_data)
                token_data['token_stage']   = _stage_result_fp['stage']
                token_data['stage_score']   = _stage_result_fp['stage_score']
                token_data['pipeline_path'] = _stage_result_fp['pipeline_path']
            except Exception:
                pass  # Keep existing token_stage/pipeline_path if classifier fails

            # Re-populate pattern data (needed for Stage 2)
            try:
                from bullish_pattern_detector import detect_bullish_pattern
                _fp_candles = token_data.get('candle_data')
                _fp_result = detect_bullish_pattern(_fp_candles, token_data, chart_data)
                token_data['confirmed_pattern']   = _fp_result.get('best_pattern')
                token_data['pattern_stage']       = _fp_result.get('pattern_stage', 'none')
                token_data['pattern_confidence']  = _fp_result.get('pattern_confidence', 0)
                token_data['pressure_score']      = _fp_result.get('pressure_score', 0)
                token_data['_raw_pattern_decision'] = _fp_result.get('entry_decision', 'DEFER')
            except Exception:
                pass  # Keep existing pattern data if detector fails

            # Clear previous pipeline outputs.
            # Stage 2 fields are ALWAYS cleared on every re-entry regardless of
            # resume_stage — stale _s2_pattern_score / pipeline_signal_type across
            # defer loops was the root cause of COMIC/JOE reaching Stage 4 with
            # stale pattern data.  Stage 2 now runs on every pass.
            _always_clear = (
                'entry_score', 'signal_tier', 'entry_type',
                's3_contextual_penalty', 'defer_recheck', 'defer_reason',
                '_s2_pattern_score', 'pipeline_signal_type',
                '_s2_skip_stage4', '_s2_force_entry_type',
            )
            for _k in _always_clear:
                token_data.pop(_k, None)

            # Run the pipeline from the resume stage
            try:
                _fp_pipeline = self._run_stages_2_to_4(
                    token_data, chart_data,
                    token_data.get('candle_data'),
                    token_name,
                    resume_from_stage=_pipeline_resume_stage,
                )
                if _fp_pipeline['passed']:
                    token_data['entry_score']  = _fp_pipeline['entry_score']
                    token_data['signal_tier']  = _fp_pipeline['signal_tier']
                    token_data['entry_type']   = _fp_pipeline['entry_type']
                    try:
                        metrics_db.log_pipeline_pass(
                            signal_tier=_fp_pipeline['signal_tier'],
                            entry_type=_fp_pipeline['entry_type'],
                            score=_fp_pipeline['entry_score'],
                        )
                        _update_top_candidates({
                            'token_name': token_data.get('token_name', token_name),
                            'symbol': token_data.get('symbol', token_data.get('token_name', token_name)),
                            'score': _fp_pipeline['entry_score'],
                            'token_stage': token_data.get('token_stage', 'unknown'),
                            'pipeline_path': token_data.get('pipeline_path', 'STRUCTURE'),
                            'status': 'Signal',
                            'defer_reason': '',
                            'score_factors': token_data.get('score_factors', {}),
                        })
                    except Exception:
                        pass
                    return True, [], False
                else:
                    _fp_reason = _fp_pipeline['defer_reason']
                    token_data['defer_recheck']       = True
                    token_data['defer_reason']        = _fp_reason
                    token_data['defer_resume_stage']  = _fp_pipeline.get('defer_resume_stage', 2)
                    try:
                        _fp_score = _fp_pipeline.get('entry_score', 0) or 0
                        if _fp_score >= 55:
                            _update_top_candidates({
                                'token_name': token_data.get('token_name', token_name),
                                'symbol': token_data.get('symbol', token_data.get('token_name', token_name)),
                                'score': _fp_score,
                                'token_stage': token_data.get('token_stage', 'unknown'),
                                'pipeline_path': token_data.get('pipeline_path', 'STRUCTURE'),
                                'status': 'Deferred',
                                'defer_reason': _fp_reason[:80],
                                'score_factors': token_data.get('score_factors', {}),
                            })
                    except Exception:
                        pass
                    return False, [_fp_reason], False
            except Exception as _fp_err:
                import traceback as _tb2
                logger.warning(
                    f"   ⚠️ Pipeline resume error for {token_name}: {_fp_err}\n{_tb2.format_exc()}"
                )
                _fp_err_reason = f"STAGE_PIPELINE_ERROR: Resume error — {_fp_err}"
                token_data['defer_recheck']      = True
                token_data['defer_reason']       = _fp_err_reason
                token_data['defer_resume_stage'] = 2
                return False, [_fp_err_reason], False
        # ─── END PIPELINE RESUME FAST-PATH ───────────────────────────────────────

        logger.info(f"🚪 Evaluating entry gates for {token_name}...")

        # =========================================================================
        # Task #7 (Mar 2026): TREND CONTEXT & STRUCTURE GATES — TRUE PRE-STAGE-1
        # Runs BEFORE Stage 1 (classify_token_stage) so bad market contexts are
        # rejected before any further pipeline compute is wasted.
        # =========================================================================
        _early_candles = (
            token_data.get('candle_data') or
            (chart_data.get('candle_data') if chart_data else None)
        )
        if not token_data.get('defer_recheck'):
            _tcg_pre = self._check_trend_context_gates(_early_candles, token_data, chart_data)
            for _tcg_p, _tcg_r, _tcg_d in _tcg_pre:
                if not _tcg_p and _tcg_d:
                    rejection_reasons.append(_tcg_r)
                    token_data['defer_recheck'] = True
                    token_data['defer_reason']  = _tcg_r
                    token_data['token_state']   = 'TREND_CONTEXT_BLOCK'
                    logger.warning(f"   ⛔ DEFER (Trend Context): {token_name} — {_tcg_r[:120]}")
                    break

        # =========================================================================
        # 🔥 STAGE 1: TOKEN LIFECYCLE CLASSIFIER (Mar 2026) — RUNS BEFORE ALL GATES
        # Classifies lifecycle phase, sets pipeline_path (MOMENTUM/STRUCTURE),
        # contributes stage_score (0-25) to the overall confidence score.
        # Bad stages (Blow-Off Top, Distribution, Dump) defer 3 min unless
        # reclassification fires (price bounce or pressure override).
        # =========================================================================
        _stage_candle_data = (
            token_data.get('candle_data')
            or (chart_data.get('candle_data') if chart_data else None)
        )
        try:
            from token_stage_classifier import classify_token_stage
            _stage_result = classify_token_stage(_stage_candle_data, token_data, chart_data)
            token_data['token_stage']      = _stage_result['stage']
            token_data['stage_score']      = _stage_result['stage_score']
            token_data['stage_confidence'] = _stage_result['confidence']
            token_data['pipeline_path']    = _stage_result['pipeline_path']
            if _stage_result.get('reclassified'):
                token_data['stage_reclassified']        = True
                token_data['stage_reclassification_reason'] = _stage_result['reclassification_reason']

            # Track pipeline entry: stage distribution + path split
            if METRICS_DB_AVAILABLE and metrics_db:
                try:
                    metrics_db.log_pipeline_entry(
                        token_data.get('token_stage', 'unknown'),
                        token_data.get('pipeline_path', 'STRUCTURE')
                    )
                except Exception:
                    pass

            logger.info(
                f"   🔢 STAGE1 [{token_name}]: stage={_stage_result['stage']} | "
                f"score={_stage_result['stage_score']}/25 | "
                f"path={_stage_result['pipeline_path']} | "
                f"conf={_stage_result['confidence']} | "
                f"rec={_stage_result['recommendation']}"
            )

            if _stage_result['recommendation'] == 'DEFER_3MIN':
                _s1_reason = f"STAGE1_BAD_PHASE: {_stage_result['defer_reason']}"
                rejection_reasons.append(_s1_reason)
                token_data['stage1_bad_phase']   = True
                token_data['stage1_defer_reason'] = _stage_result['defer_reason']
                logger.warning(f"   ⏳ STAGE1 DEFER [{token_name}]: {_stage_result['defer_reason']}")
                if METRICS_DB_AVAILABLE and metrics_db:
                    try:
                        metrics_db.add_rejection_reason('STAGE1_BAD_PHASE')
                    except Exception:
                        pass
                # Log to PipelineOutcomeLog so this token appears in "📋 EVALUATED TOKENS"
                # under "Stage 1 (Bad Phase)". Without this call the early return exits
                # before the generic _log_eval_outcome calls at the bottom of evaluate_entry().
                _log_eval_outcome(token_data, 'STAGE1_BAD_PHASE', 'STAGE1_BAD_PHASE',
                                  _s1_reason[:500])
                return False, rejection_reasons, False

            # 🔥 Stage score gate_penalty credit: good lifecycle stages reduce gate_penalty.
            # Max reduction = 0.5 pts (stage_score=25 → -0.5, score=10 → -0.2).
            # This is the Stage 1 contribution to the overall confidence/penalty system.
            # Full 0-100 entry scoring is built in the next task (Task #5).
            _s1_score = int(_stage_result.get('stage_score', 0) or 0)
            if _s1_score > 0:
                _s1_penalty_credit = round(_s1_score / 25.0 * 0.5, 3)
                gate_penalty -= _s1_penalty_credit
                token_data['stage_score_penalty_credit'] = _s1_penalty_credit
                logger.debug(
                    f"   💡 STAGE1 penalty credit [{token_name}]: "
                    f"stage_score={_s1_score} → gate_penalty -{_s1_penalty_credit:.3f}"
                )

        except ImportError:
            logger.debug("token_stage_classifier not available — skipping Stage 1")
        except Exception as _stage_exc:
            logger.warning(
                f"   ⚠️ STAGE1 error [{token_name}]: {_stage_exc} — proceeding without stage classification"
            )

        # =========================================================================
        # 🔥 GATE 0: LIVE REGIME CLASSIFIER (Jan 19, 2026) - RUNS FIRST
        # Blocks DISTRIBUTION/DEAD_REBOUND before any other analysis
        # This catches active dumps like ATTENTION, TROUVE, VANISH
        # =========================================================================
        candle_data = token_data.get('candle_data') or (chart_data.get('candle_data') if chart_data else None)

        # 🔥 Mar 2026: Skip live_regime hard-block if Stage 1 already reclassified this token
        # (reclassification means we already confirmed a reversal signal — re-blocking on the same
        # candle state would directly contradict Stage 1's decision).
        _stage1_reclassified = token_data.get('stage_reclassified', False)

        if _stage1_reclassified:
            token_data['live_regime'] = token_data.get('token_stage', 'RECLASSIFIED').upper()
            logger.info(
                f"   ✅ Live Regime [{token_name}]: SKIPPED — Stage 1 reclassification active "
                f"({token_data.get('stage_reclassification_reason', '')})"
            )
        else:
            regime, regime_passed, regime_reason = self._classify_live_regime(candle_data, token_data, chart_data)
            token_data['live_regime'] = regime

            if not regime_passed:
                rejection_reasons.append(regime_reason)
                hard_block_reasons.append(regime_reason)
                logger.warning(f"   🛑 HARD BLOCK (Live Regime): {token_name} - {regime} - No signal will be sent")
                if METRICS_DB_AVAILABLE and metrics_db:
                    try:
                        metrics_db.add_rejection_reason('LIVE_REGIME')
                        metrics_db.add_rejection_reason('STAGE1_BAD_PHASE')
                    except Exception:
                        pass
                # Log as Stage 1 in evaluated tokens — LIVE_REGIME is a Stage 1 block
                # (current price regime is bad). Setting _outcome_logged_hour here means
                # the generic hard-block catch-all at the end of gate evaluation won't
                # overwrite this with a Stage 3 label.
                _log_eval_outcome(token_data, 'STAGE1_BAD_PHASE', 'STAGE1_LIVE_REGIME',
                                  (regime_reason or '')[:500])
            else:
                logger.info(f"   ✅ Live Regime [{token_name}]: {regime}")
        
        # =========================================================================
        # 🔥 GATE 0.1: LIFETIME P&D GATE (Jan 20, 2026) - CRITICAL EMERGENCY FIX
        # Blocks tokens that have EVER had a 180%+ pump followed by 60%+ dump
        # This catches repeat P&D tokens like ragebait, ai67x, TRUMP, SR
        # =========================================================================
        token_address = token_data.get('address') or token_data.get('token_address') or token_data.get('contract_address')
        lifetime_pnd_passed, lifetime_pnd_reason, lifetime_pnd_data = self._check_lifetime_pnd(token_address, token_data)
        token_data['lifetime_pnd_data'] = lifetime_pnd_data
        
        if not lifetime_pnd_passed:
            rejection_reasons.append(lifetime_pnd_reason)
            hard_block_reasons.append(lifetime_pnd_reason)
            logger.warning(f"   🛑 HARD BLOCK (Lifetime P&D): {token_name} - {lifetime_pnd_reason} - No signal will be sent")
            if METRICS_DB_AVAILABLE and metrics_db:
                try:
                    metrics_db.add_rejection_reason('PND_HISTORY')
                except Exception:
                    pass
        else:
            logger.info(f"   ✅ Lifetime P&D Check [{token_name}]: PASS")
        
        # =========================================================================
        # 🔥 GATE 0.5: EXPANSION TRIGGER ENGINE (Jan 19, 2026)
        # 🔧 Jan 20, 2026 FIX: Changed from BLOCK to WAITING state (expert recommendation)
        # Tokens without expansion go to WAITING_FOR_EXPANSION, not rejected forever
        # =========================================================================
        expansion_triggered, expansion_reason, expansion_context = self._check_expansion_trigger(candle_data, token_data, chart_data)
        token_data['expansion_triggered'] = expansion_triggered
        token_data['expansion_context'] = expansion_context
        
        if not expansion_triggered:
            # 🔧 Jan 22, 2026: Allow tokens WITHOUT expansion to proceed with SIZE_DOWN (expert recommendation)
            # Expansion is a TIMING signal, not a TRUTH signal
            # Tokens stuck in WAITING forever = AI never sees them = system is blind
            # NEW: Apply SIZE_DOWN 0.25x and let AI decide
            logger.warning(f"   ⚠️ No Expansion [{token_name}]: {expansion_reason} - ALLOWING with SIZE_DOWN 0.25x")
            token_data['no_expansion_size_down'] = 0.25
            # Apply cumulative SIZE_DOWN
            current_size = token_data.get('size_adjustment', 1.0)
            token_data['size_adjustment'] = min(current_size, 0.25)
            token_data['size_down_reasons'] = token_data.get('size_down_reasons', []) + ['NO_EXPANSION_TRIGGER']
            # Clear any waiting state - token proceeds to AI
            token_data['token_state'] = None
            token_data['waiting_reason'] = None
        
        # Reset per-evaluation sentinel for Stage 3 first-gate-only counting.
        # Must be cleared at the start of every pass so re-evaluations of the same
        # token (after a defer) get a fresh gate counter for this pass.
        token_data.pop('_s3_gate_counted', None)
        token_data.pop('_s3_first_gate', None)

        # =========================================================================
        # Mar 2026: HOLDER CONCENTRATION / API-FAILURE GATE
        # Four-layer rug protection that catches what the security gate misses:
        #   1. If Helius cluster check failed AND holder data is 0 → API failure → DEFER
        #      (a 0 value silently passes the security gate's threshold check)
        #   2. If top single wallet > 15% → DEFER (insider/dev dump risk)
        #   3. If top5 combined > 30% → DEFER (coordinated cluster rug risk)
        #      (catches multi-wallet coordinated groups each individually under single-wallet limit)
        #   4. If wallet_cluster_risk is 'high' or 'critical' → DEFER (Helius cluster detection)
        # =========================================================================
        try:
            _top_holder = float(token_data.get('top_holder_pct', 0) or 0)
            _top5 = float(token_data.get('top5_combined_pct', 0) or 0)
            _cluster_failed = bool(token_data.get('cluster_detection_failed', False))
            _cluster_risk = str(token_data.get('wallet_cluster_risk', '') or '').lower()
            _holder_triggered = False

            if _cluster_failed and _top_holder == 0 and _top5 == 0:
                # Helius unavailable — security gate already applied 35% confidence penalty.
                # Do NOT defer here; concentration checks below still protect against confirmed rugs.
                logger.warning(f"   ⚠️ Holder data unavailable ({token_name}): Helius rate-limited — security gate penalty applied, continuing evaluation")
            elif _top_holder >= 0.25:
                _holder_defer_reason = (
                    f"CONCENTRATED_HOLDER: single wallet holds {_top_holder:.0%} of supply "
                    f"(threshold 25%) — elevated rug risk from insider dump"
                )
                rejection_reasons.append(_holder_defer_reason)
                token_data['defer_recheck'] = True
                token_data['defer_reason'] = _holder_defer_reason
                logger.warning(f"   ⏳ DEFER (Concentrated Holder): {token_name} — top wallet {_top_holder:.0%} >= 25%")
                _holder_triggered = True
            elif _top5 > 0.45:
                # 🔥 Task #29 (Mar 2026): Threshold raised 30%→45% — early memecoins are concentrated
                # by nature; 30% was blocking runners. 45% still catches coordinated rugs while
                # allowing legitimate early-distribution tokens through.
                _holder_defer_reason = (
                    f"CONCENTRATED_TOP5: top 5 wallets hold {_top5:.0%} of supply combined "
                    f"(threshold 45%) — coordinated cluster rug risk"
                )
                rejection_reasons.append(_holder_defer_reason)
                token_data['defer_recheck'] = True
                token_data['defer_reason'] = _holder_defer_reason
                logger.warning(f"   ⏳ DEFER (Top5 Concentration): {token_name} — top5={_top5:.0%} > 45%")
                _holder_triggered = True
            elif _cluster_risk in ('high', 'critical'):
                # 🔥 Mar 2026: Helius wallet cluster detection flagged coordinated wallets
                _holder_defer_reason = (
                    f"CLUSTER_RISK_{_cluster_risk.upper()}: Helius wallet cluster detection flagged "
                    f"coordinated wallets ({_cluster_risk} risk) — elevated rug risk from coordinated dump"
                )
                rejection_reasons.append(_holder_defer_reason)
                token_data['defer_recheck'] = True
                token_data['defer_reason'] = _holder_defer_reason
                logger.warning(f"   ⏳ DEFER (Cluster Risk {_cluster_risk.upper()}): {token_name} — wallet_cluster_risk={_cluster_risk}")
                _holder_triggered = True
            else:
                logger.info(f"   ✅ Holder Gate [{token_name}]: top1={_top_holder:.0%}, top5={_top5:.0%}, cluster_risk={_cluster_risk or 'n/a'} — within limits")

            if _holder_triggered:
                # First-gate-only: set sentinel so subsequent soft-penalty gates skip their counter
                token_data['_s3_gate_counted'] = True
                token_data['_s3_first_gate'] = 'HOLDER'
                if METRICS_DB_AVAILABLE and metrics_db:
                    try:
                        metrics_db.add_rejection_reason('STAGE3_HOLDER')
                    except Exception:
                        pass
                # Log defer audit record so WINNER_MISSED tracking can attribute to STAGE3_HOLDER
                if DEFER_AUDIT_AVAILABLE and defer_audit_logger:
                    try:
                        # Store any pre-HOLDER soft rejections so the defer alert shows all concerns
                        if rejection_reasons:
                            token_data['_pre_defer_soft_reasons'] = [
                                r for r in rejection_reasons if r != _holder_defer_reason
                            ]
                        defer_audit_logger.log_defer(
                            token_data, candle_data, _holder_defer_reason, 'HOLDER', chart_data
                        )
                    except Exception:
                        pass
                _log_eval_outcome(token_data, 'HOLDER', 'STAGE3_HOLDER', (_holder_defer_reason or '')[:500])
        except Exception as _hg_err:
            logger.debug(f"   Holder gate error for {token_name}: {_hg_err}")

        # Gate 1: ATH Proximity Check (SOFT - can still learn from near-ATH tokens)
        ath_result = self._check_ath_proximity(token_data, chart_data)
        if not ath_result[0]:
            rejection_reasons.append(ath_result[1])
            # SOFT block - learning allowed
        
        # Gate 2: Minimum Volume Check (SOFT - low volume doesn't mean rug)
        volume_result = self._check_minimum_volume(token_data)
        if not volume_result[0]:
            rejection_reasons.append(volume_result[1])
            # SOFT block - learning allowed
        
        # Gate 3: Win Rate Check - DISABLED (handled by similarity_scorer.py instead)
        # The weighted win rate is calculated inside SuperAI/similarity_scorer, so we
        # enforce the 60% minimum there rather than duplicating the calculation here
        # win_rate_result = self._check_win_rate(pattern_match_data)
        # if not win_rate_result[0]:
        #     rejection_reasons.append(win_rate_result[1])
        
        # Gate 4: Technical Setup Check (SOFT - diagonal resistance is a warning)
        technical_result = self._check_technical_setup(token_data, chart_data)
        if not technical_result[0]:
            rejection_reasons.append(technical_result[1])
            # SOFT block - learning allowed
        
        # Gate 5: Technical Structure Required (🔥 HARD BLOCK - no structure = pump-and-dump risk)
        # Jan 4, 2026 FIX: Changed from SOFT to HARD block after niggerfish incident
        # Token with NO_STRUCTURE passed as LEARNING, got monitored, and crashed -90%
        structure_result = self._check_technical_structure(token_data, chart_data)
        if not structure_result[0]:
            # 🔥 Guard against None reason (architect review fix)
            structure_reason = structure_result[1] or ''
            if structure_reason:
                rejection_reasons.append(structure_reason)
            # 🔥 HARD block - Structure gate failure blocks ALL signals (NO_STRUCTURE or PURE_PUMP)
            if 'NO_STRUCTURE' in structure_reason or 'PURE_PUMP' in structure_reason:
                hard_block_reasons.append(structure_reason)
                logger.warning(f"   🛑 HARD BLOCK (Structure): {token_name} - No signal will be sent")
                if METRICS_DB_AVAILABLE and metrics_db:
                    try:
                        metrics_db.add_rejection_reason('STRUCTURE')
                    except Exception:
                        pass
        
        # Gate 6: Wyckoff-Lite Structure Gate
        # 🔥 Mar 2026 (Stage 3 contextual): WYCKOFF_BLOCK is now a -4pt confidence penalty.
        # WYCKOFF_ERROR (no candle data) remains a hard block.
        candle_data = token_data.get('candle_data') or (chart_data.get('candle_data') if chart_data else None)
        wyckoff_result = self._check_wyckoff_structure(candle_data, token_data)
        if not wyckoff_result[0]:
            _wyckoff_reason = wyckoff_result[1]
            if 'WYCKOFF_ERROR' in _wyckoff_reason:
                # Hard block: no candle data at all
                rejection_reasons.append(_wyckoff_reason)
                hard_block_reasons.append(_wyckoff_reason)
                logger.warning(f"   🛑 HARD BLOCK (Wyckoff/Error): {token_name}")
                if METRICS_DB_AVAILABLE and metrics_db:
                    try:
                        metrics_db.add_rejection_reason('WYCKOFF')
                    except Exception:
                        pass
            elif 'WYCKOFF_BLOCK' in _wyckoff_reason:
                # Stage 3 CONTEXTUAL: -4pt penalty, not a hard block
                token_data['s3_wyckoff_weak'] = True
                token_data['s3_wyckoff_reason'] = _wyckoff_reason
                logger.info(f"   ⚠️ Stage3 CONTEXTUAL (Wyckoff weak): {token_name} — -4pt penalty")
                if METRICS_DB_AVAILABLE and metrics_db and not token_data.get('_s3_gate_counted'):
                    token_data['_s3_gate_counted'] = True
                    token_data['_s3_first_gate'] = 'WYCKOFF'
                    try:
                        metrics_db.add_rejection_reason('STAGE3_WYCKOFF')
                    except Exception:
                        pass
            elif 'WYCKOFF_NO_DATA' in _wyckoff_reason:
                if METRICS_DB_AVAILABLE and metrics_db:
                    try:
                        metrics_db.add_rejection_reason('WYCKOFF_NO_DATA')
                    except Exception:
                        pass
        
        # Gate 7: RSI Overbought Gate (🔧 Jan 22, 2026: Now SOFT PASS with SIZE_DOWN)
        # RSI > 80 no longer blocks - applies SIZE_DOWN 0.5x instead
        # RSI > 90 applies SIZE_DOWN 0.25x
        rsi_result = self._check_rsi_overbought(chart_data, token_data)
        if not rsi_result[0]:
            # This branch no longer triggers since RSI gate always passes now
            rejection_reasons.append(rsi_result[1])
            logger.warning(f"   ⚠️ RSI Warning (no block): {token_name} - {rsi_result[1]}")
        
        # Gate 8: Continuation Probability Gate
        # 🔥 Mar 2026 (Stage 3 contextual): Failure is now a -5pt confidence penalty,
        # not a hard block. Tokens that passed Stage 2 with a confirmed pattern are not
        # permanently blocked by this gate — it adjusts scoring and entry routing.
        # CONTINUATION_NO_DATA (missing candle data) remains a hard block.
        continuation_result = self._check_continuation_probability(candle_data, token_data)
        if not continuation_result[0]:
            _cont_reason = continuation_result[1]
            if 'CONTINUATION_NO_DATA' in _cont_reason:
                # True hard block: can't evaluate without candle data
                rejection_reasons.append(_cont_reason)
                hard_block_reasons.append(_cont_reason)
                logger.warning(f"   🛑 HARD BLOCK (Continuation/NoData): {token_name}")
                if METRICS_DB_AVAILABLE and metrics_db:
                    try:
                        metrics_db.add_rejection_reason('CONTINUATION_NO_DATA')
                    except Exception:
                        pass
            else:
                # Stage 3 CONTEXTUAL: -5 pts penalty, no hard block
                token_data['s3_continuation_weak'] = True
                token_data['s3_continuation_reason'] = _cont_reason
                logger.info(f"   ⚠️ Stage3 CONTEXTUAL (Continuation weak): {token_name} — -5pt penalty")
                if METRICS_DB_AVAILABLE and metrics_db and not token_data.get('_s3_gate_counted'):
                    token_data['_s3_gate_counted'] = True
                    token_data['_s3_first_gate'] = 'CONT'
                    try:
                        metrics_db.add_rejection_reason('STAGE3_CONT')
                    except Exception:
                        pass

        # Gate 9: Pump Speed Gate
        # 🔥 Mar 2026 (Stage 3 contextual): Vertical pump = -6pt penalty, not hard block.
        # Momentum path breakouts with confirmed vol ratios are unaffected by this penalty.
        pump_speed_result = self._check_pump_speed(candle_data, token_data, chart_data)
        if not pump_speed_result[0]:
            token_data['s3_pump_speed_high'] = True
            token_data['s3_pump_speed_reason'] = pump_speed_result[1]
            logger.info(f"   ⚠️ Stage3 CONTEXTUAL (Pump speed): {token_name} — -6pt penalty")
            if METRICS_DB_AVAILABLE and metrics_db and not token_data.get('_s3_gate_counted'):
                token_data['_s3_gate_counted'] = True
                token_data['_s3_first_gate'] = 'VERT_PUMP'
                try:
                    metrics_db.add_rejection_reason('STAGE3_VERT_PUMP')
                except Exception:
                    pass

        # Gate 10: Past Pump Gate
        # 🔥 Mar 2026 (Stage 3 contextual): Past pump = -4pt penalty, not hard block.
        # The post-pump dump gate (below) catches active dump phases separately.
        past_pump_result = self._check_past_pump(candle_data, token_data, chart_data)
        if not past_pump_result[0]:
            token_data['s3_past_pump'] = True
            token_data['s3_past_pump_reason'] = past_pump_result[1]
            logger.info(f"   ⚠️ Stage3 CONTEXTUAL (Past pump): {token_name} — -4pt penalty")
            if METRICS_DB_AVAILABLE and metrics_db and not token_data.get('_s3_gate_counted'):
                token_data['_s3_gate_counted'] = True
                token_data['_s3_first_gate'] = 'PAST_PUMP'
                try:
                    metrics_db.add_rejection_reason('STAGE3_PAST_PUMP')
                except Exception:
                    pass
        
        # Gate 11: P&D History Gate (🔥 HARD BLOCK - Jan 9, 2026) - Expert recommendation
        # GREENLAND, FREN, NIGGAWHALE had previous pump-and-dump patterns
        pnd_history_result = self._check_pnd_history(candle_data, token_data, chart_data)
        if not pnd_history_result[0]:
            rejection_reasons.append(pnd_history_result[1])
            hard_block_reasons.append(pnd_history_result[1])
            logger.warning(f"   🛑 HARD BLOCK (P&D History): {token_name} - No signal will be sent")
            if METRICS_DB_AVAILABLE and metrics_db:
                try:
                    metrics_db.add_rejection_reason('PND_HISTORY')
                except Exception:
                    pass
        
        # =========================================================================
        # 🔥 Task #20: GLOBAL MOMENTUM BYPASS
        # If vol_ratio ≥ 2.0 AND 5m price change ≥ 3%, skip FK and DT Stage 3 gates.
        # Explosive momentum is a revival / ignition signal; DT/FK context gates are
        # wrong in these conditions and cause the most missed-winner cases.
        # Other hard-block gates (rug, security, P&D) remain unaffected.
        # =========================================================================
        _momentum_bypass = False
        try:
            _mb_vols = [float(c.get('volume', 0) or 0) for c in (candle_data or []) if c]
            _mb_price_chg_5m = float(
                token_data.get('price_change_5min_pct', 0) or
                (chart_data.get('price_change_5m', 0) if chart_data else 0) or 0
            )
            # Require at least 20 prior candles + 1 current for a full 20-candle baseline.
            # per spec: vol_ratio = last_candle_vol / 20-candle-avg ≥ 2.0.
            if len(_mb_vols) >= 21:
                _mb_last_vol = _mb_vols[-1]
                _mb_prior_vols = _mb_vols[-21:-1]  # exactly 20 prior candles
                _mb_avg_vol = sum(_mb_prior_vols) / len(_mb_prior_vols) if _mb_prior_vols else 0
                _mb_vol_ratio = _mb_last_vol / _mb_avg_vol if _mb_avg_vol > 0 else 0
                if _mb_vol_ratio >= 2.0 and _mb_price_chg_5m >= 3.0:
                    _momentum_bypass = True
                    logger.info(
                        f"   ⚡ MOMENTUM_BYPASS [{token_name}]: vol_ratio={_mb_vol_ratio:.1f}x "
                        f"price_5m={_mb_price_chg_5m:.1f}% — skipping FK/DT Stage 3 gates"
                    )
            # Always write the flag so stale True values from prior cycles are cleared.
            token_data['momentum_bypass_fired'] = _momentum_bypass
        except Exception:
            pass

        # =========================================================================
        # 🔥 GATE 12: FALLING KNIFE DETECTION (Jan 28, 2026) - Expert analysis
        # Detects tokens in sustained lower-low downtrend and DEFERs them
        # We keep buying into crashes (-20% to -60% before recovery)
        # This gate ensures we buy STRENGTH (higher-lows) not WEAKNESS (lower-lows)
        # =========================================================================
        if _momentum_bypass:
            falling_knife_passed = True
            falling_knife_reason = ""
            falling_knife_should_defer = False
        else:
            falling_knife_result = self._check_falling_knife(candle_data, token_data)
            falling_knife_passed, falling_knife_reason, falling_knife_should_defer = falling_knife_result
        
        if not falling_knife_passed:
            rejection_reasons.append(falling_knife_reason)
            if falling_knife_should_defer:
                # DEFER (not hard block) - Stage3 REAL flag semantics (60s, resume Stage 3)
                token_data['defer_recheck'] = True
                token_data['defer_reason'] = falling_knife_reason
                token_data['token_state'] = 'FALLING_KNIFE'
                token_data['defer_resume_stage'] = 3
                logger.info(f"   🔪 DEFER (Falling Knife / STAGE3_REAL_FLAG): {token_name} - {falling_knife_reason}")
                if METRICS_DB_AVAILABLE and metrics_db:
                    try:
                        metrics_db.add_rejection_reason('STAGE3_REAL_FLAG')
                        metrics_db.add_rejection_reason('STAGE3_FK')
                    except Exception:
                        pass
                if DEFER_AUDIT_AVAILABLE and defer_audit_logger:
                    try:
                        defer_audit_logger.log_defer(token_data, candle_data, falling_knife_reason, 'FK', chart_data)
                    except Exception:
                        pass
                _log_eval_outcome(token_data, 'FK', 'STAGE3_FK', (falling_knife_reason or '')[:500])
            else:
                # Shouldn't happen but handle hard block case
                hard_block_reasons.append(falling_knife_reason)
                logger.warning(f"   🛑 HARD BLOCK (Falling Knife): {token_name} - No signal will be sent")
                if METRICS_DB_AVAILABLE and metrics_db:
                    try:
                        metrics_db.add_rejection_reason('FALLING_KNIFE')
                    except Exception:
                        pass
        
        # =========================================================================
        # Mar 2026 (LUFFY/brainrot fix): POST-PUMP DUMP GATE
        # Catches tokens that already had their big 24h pump and are now actively
        # declining. The PURE_PUMP gate was mis-classifying the dump phase as a
        # "healthy pullback" (h6 < -10 → has_pullback=True) and passing entries.
        # NO metrics_db call per user preference (new gates are DEFER only).
        # =========================================================================
        ppd_result = self._check_post_pump_dump(token_data, chart_data)
        ppd_passed, ppd_reason, ppd_defer = ppd_result
        if not ppd_passed and ppd_defer:
            rejection_reasons.append(ppd_reason)
            token_data['defer_recheck'] = True
            token_data['defer_reason'] = ppd_reason
            token_data['token_state'] = 'POST_PUMP_DUMP'
            logger.warning(f"   ⏳ DEFER (Post-Pump Dump): {token_name} - {ppd_reason}")

        # =========================================================================
        # Mar 2026 (LOBSTER fix): DESCENDING CHANNEL GATE
        # Detects tokens in confirmed descending channels (lower highs + lower lows).
        # Entering in a channel means fighting the dominant trend. DEFER until reversal.
        # NO metrics_db call per user preference (new gates are DEFER only).
        # =========================================================================
        desc_channel_result = self._check_descending_channel(candle_data, token_data)
        desc_channel_passed, desc_channel_reason, desc_channel_defer = desc_channel_result
        if not desc_channel_passed and desc_channel_defer:
            rejection_reasons.append(desc_channel_reason)
            token_data['defer_recheck'] = True
            token_data['defer_reason'] = desc_channel_reason
            token_data['token_state'] = 'DESCENDING_CHANNEL'
            logger.warning(f"   📉 DEFER (Descending Channel): {token_name} - {desc_channel_reason}")

        # =========================================================================
        # Mar 2026: BULLISH PATTERN DATA POPULATION (pre-Stage 2)
        # Run detect_bullish_pattern() here ONLY to populate token_data fields used by
        # Stage 2. ALL entry/defer decisions are made inside Stage 2 (_run_stages_2_to_4).
        # This block MUST NOT append to rejection_reasons or set defer_recheck — that
        # would bypass Stage 2 and make the old flat-gate behavior dominant again.
        # =========================================================================
        try:
            from bullish_pattern_detector import detect_bullish_pattern
            _pattern_candles = candle_data or token_data.get('candle_data')
            _pattern_result = detect_bullish_pattern(_pattern_candles, token_data, chart_data)

            # Populate token_data for Stage 2 consumption — NO gate decisions here
            token_data['confirmed_pattern'] = _pattern_result.get('best_pattern')
            token_data['pattern_stage'] = _pattern_result.get('pattern_stage', 'none')
            token_data['pattern_confidence'] = _pattern_result.get('pattern_confidence', 0)
            token_data['pressure_score'] = _pattern_result.get('pressure_score', 0)
            token_data['pattern_defer_reason'] = _pattern_result.get('defer_reason', '')
            token_data['_raw_pattern_decision'] = _pattern_result.get('entry_decision', 'DEFER')

            _pat_decision = _pattern_result.get('entry_decision', 'DEFER')
            _best = _pattern_result.get('best_pattern', 'none')
            _conf = _pattern_result.get('pattern_confidence', 0)
            _pressure = _pattern_result.get('pressure_score', 0)
            logger.info(
                f"   📊 Pattern data [{token_name}]: decision={_pat_decision} "
                f"pattern={_best} conf={_conf}% pressure={_pressure} → Stage 2 will decide"
            )

        except ImportError:
            logger.warning(f"   ⚠️ BullishPatternDetector not available — Stage 2 uses token_data fallbacks")
        except Exception as _pg_err:
            logger.error(f"   ⚠️ Pattern data population error for {token_name}: {_pg_err}")

        # =========================================================================
        # Feb 19, 2026: PROJECTED BEARISH TRENDLINE GATE
        # Detects 2-point descending trendlines and projects where 3rd touch would be
        # If price is approaching projected resistance from below → DEFER
        # =========================================================================
        try:
            from projected_structure_detector import get_projected_structure_detector
            psd = get_projected_structure_detector()
            current_price = token_data.get('current_price', token_data.get('price', 0))
            if candle_data and current_price > 0:
                psd_result = psd.evaluate(candle_data, current_price, token_name)
                if psd_result.should_defer:
                    defer_reason = f"PROJECTED_BEARISH_TL: Price {psd_result.distance_to_resistance_pct:.1f}% from projected resistance (slope {psd_result.slope_per_candle:.2f}%/candle, conf={psd_result.confidence:.0%})"
                    rejection_reasons.append(defer_reason)
                    token_data['defer_recheck'] = True
                    token_data['defer_reason'] = defer_reason
                    token_data['projected_bearish_tl'] = True
                    logger.warning(f"   📐 DEFER (Projected Bearish TL): {token_name} - {defer_reason}")
                    if METRICS_DB_AVAILABLE and metrics_db:
                        try:
                            metrics_db.add_rejection_reason('DEFER_PROJ_TL')
                        except Exception:
                            pass
        except Exception as e:
            logger.debug(f"Projected structure detector unavailable: {e}")
        
        # =========================================================================
        # 🔥 STRUCTURE STATE MACHINE (Jan 17, 2026) - Expert-approved system
        # Classifies tokens by market structure phase BEFORE Ignition Engine
        # Blocks: TYPE_C (distribution/drift), TYPE_D (dead range)
        # Passes: TYPE_A (accumulation/breakout), TYPE_B (conditional - with risk flag)
        # =========================================================================
        structure_result = self._classify_structure_type(candle_data, token_data, chart_data)
        structure_type, structure_passed, structure_reason = structure_result
        
        if not structure_passed:
            rejection_reasons.append(structure_reason)
            hard_block_reasons.append(structure_reason)
            logger.warning(f"   🛑 HARD BLOCK (Structure State): {token_name} - {structure_type} - No signal will be sent")
            if METRICS_DB_AVAILABLE and metrics_db:
                try:
                    metrics_db.add_rejection_reason('STRUCTURE_TYPE')
                except Exception:
                    pass
        else:
            logger.info(f"   ✅ Structure State Machine [{token_name}]: {structure_type}")
        
        # =========================================================================
        # 🔥 IGNITION ENGINE v1.0 (Jan 10, 2026) - Expert-approved system
        # =========================================================================
        if self.config.get('enable_ignition_engine', True):
            token_age_minutes = token_data.get('token_age_minutes', 0) or 0
            market_cap = token_data.get('market_cap', 0) or 0
            
            # Gate 12: Age Zone Check
            # 🔥 FIX (Jan 11, 2026): TOO_EARLY is now DEFER, not BLOCK
            # Tokens discovered <3min are queued for recheck, not permanently blocked
            age_zone, zone_rule = ignition_engine.get_age_zone(token_age_minutes, market_cap)
            token_data['age_zone'] = age_zone
            token_data['age_zone_rule'] = zone_rule
            
            if zone_rule == "BLOCK" and age_zone == "TOO_EARLY":
                # 🔥 DEFER instead of BLOCK - token will be re-evaluated later
                reason = f"AGE_ZONE_DEFER: Token too new ({token_age_minutes:.1f}min) - will recheck after 3min"
                token_data['defer_recheck'] = True
                token_data['defer_reason'] = reason
                # Add to soft rejection but NOT to hard_block (allows requeue)
                rejection_reasons.append(reason)
                logger.info(f"   ⏳ DEFER (Age Zone): {token_name} - {reason}")
            elif zone_rule == "BLOCK":
                # Other BLOCK reasons (if any) remain hard blocks
                reason = f"AGE_ZONE_BLOCK: Token blocked ({token_age_minutes:.0f}min) - {age_zone}"
                rejection_reasons.append(reason)
                hard_block_reasons.append(reason)
                logger.warning(f"   🛑 HARD BLOCK (Age Zone): {token_name} - {reason}")
            
            # Gate 13: Dead Token Filter (for old tokens)
            # 🔥 Mar 2026: Converted from hard block to Stage 3 REAL flag DEFER (60s).
            # Task #5 — DEAD_TOKEN is a Stage 3 REAL flag: 1-min defer, resume_stage=3.
            # Only LIFETIME_PND-style irrecoverables remain permanent hard blocks.
            # 🔧 Task #20: Volume spike bypass → penalty path instead of defer.
            #              Momentum bypass (Gate 12/13 block above) skips this gate entirely.
            if not _momentum_bypass:
                dead_token_result = ignition_engine.check_dead_token(token_age_minutes, candle_data, token_data)
                if not dead_token_result[0]:
                    _dt_result_mode = dead_token_result[2] if len(dead_token_result) > 2 else 'DEFER'
                    if _dt_result_mode == 'PENALTY':
                        # Volume spike detected: apply pre-set penalty, don't defer
                        token_data['s3_dead_token_penalty'] = 15
                        logger.info(
                            f"   ⚡ DT_VOL_SPIKE_BYPASS [{token_name}]: dead criteria met but revival spike "
                            f"→ pre-set penalty -15pts, no defer"
                        )
                        if METRICS_DB_AVAILABLE and metrics_db:
                            try:
                                metrics_db.add_rejection_reason('STAGE3_DT')
                            except Exception:
                                pass
                    else:
                        # Standard DEFER path
                        _dt_reason = f"STAGE3_REAL_FLAG: Dead token — {dead_token_result[1]}"
                        rejection_reasons.append(_dt_reason)
                        token_data['defer_recheck'] = True
                        token_data['defer_reason'] = _dt_reason
                        token_data['defer_resume_stage'] = 3
                        token_data['token_state'] = 'DEAD_TOKEN'
                        logger.info(f"   ⏳ DEFER Stage3/REAL (Dead Token): {token_name} - 60s recheck")
                        if METRICS_DB_AVAILABLE and metrics_db:
                            try:
                                metrics_db.add_rejection_reason('STAGE3_REAL_FLAG')
                                metrics_db.add_rejection_reason('STAGE3_DT')
                            except Exception:
                                pass
                        if DEFER_AUDIT_AVAILABLE and defer_audit_logger:
                            try:
                                defer_audit_logger.log_defer(token_data, candle_data, _dt_reason, 'DT', chart_data)
                            except Exception:
                                pass
                        _log_eval_outcome(token_data, 'DT', 'STAGE3_DT', (_dt_reason or '')[:500])
            
            # Gate 14: Straight Line Pump Check (for EARLY/CORE zones)
            if age_zone in ["EARLY_ZONE", "CORE_ZONE"]:
                straight_line_result = ignition_engine.check_straight_line_pump(candle_data, token_data)
                if not straight_line_result[0]:
                    rejection_reasons.append(straight_line_result[1])
                    hard_block_reasons.append(straight_line_result[1])
                    logger.warning(f"   🛑 HARD BLOCK (Straight Line): {token_name} - {straight_line_result[1]}")
                    if METRICS_DB_AVAILABLE and metrics_db:
                        try:
                            metrics_db.add_rejection_reason('STRAIGHT_LINE')
                        except Exception:
                            pass
            
            # Gate 15: Compute Ignition Score (if no hard blocks so far)
            if len(hard_block_reasons) == 0:
                holder_data = token_data.get('holder_analysis', {})
                ignition_score, ignition_breakdown = ignition_engine.compute_ignition_score(
                    token_data, chart_data, candle_data, holder_data
                )
                
                # Store in token_data for downstream use
                token_data['ignition_score'] = ignition_score
                token_data['ignition_breakdown'] = ignition_breakdown
                
                # Determine entry mode
                entry_mode = ignition_engine.get_entry_mode(ignition_score)
                token_data['ignition_entry_mode'] = entry_mode
                
                if entry_mode == 'REJECT':
                    # 🔧 Jan 20, 2026 FIX: Low ignition score = SIZE_DOWN, not hard block
                    # Expert recommendation: Use score for sizing/ranking, not life-or-death decisions
                    reason = f"IGNITION_SCORE_LOW: Score {ignition_score}/100 (need ≥45 for standard, applying SIZE_DOWN)"
                    token_data['ignition_size_penalty'] = True
                    token_data['ignition_entry_mode'] = 'SIZE_DOWN'  # Override REJECT to SIZE_DOWN
                    logger.warning(f"   ⚠️ SIZE_DOWN (Ignition): {token_name} - {reason} - Entry allowed with reduced size")
                    # 🔥 NO rejection, just size penalty - token can still enter with smaller position
                else:
                    logger.info(f"   ✅ Ignition Engine [{token_name}]: Score={ignition_score} → {entry_mode}")

        # =========================================================================
        # Mar 2026: MODE_B + NEAR-RESISTANCE DEFER GATE
        # Low-conviction entries (MODE_B, ignition 55-69) near resistance are the
        # biggest source of losing trades. The resistance penalty only reduces
        # conviction, it doesn't block. This gate adds an explicit DEFER when:
        #   ignition < 65 (MODE_B territory) AND resistance is within 15%
        # A confirmed bullish pattern can override this — pattern trumps resistance.
        # NO metrics_db call per user preference.
        # =========================================================================
        try:
            _ign_score = float(token_data.get('ignition_score', 100) or 100)
            _ign_mode = token_data.get('ignition_entry_mode', 'MODE_C')
            _has_confirmed_pattern = bool(token_data.get('confirmed_pattern'))
            _pat_stage = token_data.get('pattern_stage', 'none')
            _pattern_is_breaking = _pat_stage == 'breaking'

            # Stage 3 CONTEXTUAL: near_resistance → -8pt penalty (Mar 2026, Task #5)
            # No longer a hard DEFER — reduced to contextual penalty so tokens with confirmed
            # patterns can still enter with reduced score. Flags s3_near_resistance for scoring.
            # NO metrics_db call (prohibited for Stage 3 contextual penalties).
            _dist_to_res_mb = float(
                token_data.get('distance_to_resistance', 100)
                or (chart_data.get('distance_to_resistance', 100) if chart_data else 100)
                or 100
            )
            _res_validated_mb = bool(
                token_data.get('resistance_validated', False)
                or (chart_data.get('resistance_validated', False) if chart_data else False)
            )
            if _ign_score < 65 and not _has_confirmed_pattern and not _pattern_is_breaking:
                if 0 < _dist_to_res_mb < 15 and _res_validated_mb:
                    token_data['s3_near_resistance'] = True
                    token_data['s3_near_resistance_reason'] = (
                        f"MODE_B_AT_RESISTANCE: ignition {_ign_score:.0f}/100, "
                        f"resistance {_dist_to_res_mb:.1f}% away — -8pt contextual penalty"
                    )
                    logger.info(
                        f"   ⚠️ Stage3 CONTEXTUAL (Near resistance): {token_name} — "
                        f"ignition={_ign_score:.0f}, dist_to_resistance={_dist_to_res_mb:.1f}% — -8pt penalty"
                    )
                    if METRICS_DB_AVAILABLE and metrics_db and not token_data.get('_s3_gate_counted'):
                        token_data['_s3_gate_counted'] = True
                        token_data['_s3_first_gate'] = 'NEAR_RES'
                        try:
                            metrics_db.add_rejection_reason('STAGE3_NEAR_RES')
                        except Exception:
                            pass
        except Exception as _mb_err:
            logger.debug(f"   MODE_B resistance gate error for {token_name}: {_mb_err}")

        # =========================================================================
        # STAGES 2-4: DUAL-PATH ENTRY PIPELINE (Mar 2026)
        # Runs only when there are no hard blocks.
        # If it fires a DEFER, it appends to rejection_reasons so that
        # the standard `passed = len(rejection_reasons) == 0` below
        # stays correct.
        #
        # Task #42: Stages 2-4 now run whenever hard_block_reasons is empty,
        # regardless of soft rejection_reasons. Only hard blocks (NO_STRUCTURE,
        # PURE_PUMP) prevent the pipeline from running. If Stage 4 passes
        # (stage4_passed=True), all pre-pipeline soft rejections are cleared
        # since Stage 4 is the FINAL authority for BUY/REJECT.
        # =========================================================================
        _has_only_dead_token_rejections = (
            len(rejection_reasons) > 0 and
            all('DEAD_TOKEN' in r or 'Dead token' in r or 'STAGE3_REAL_FLAG' in r for r in rejection_reasons)
        )
        _has_pre_pipeline_soft_rejections = len(rejection_reasons) > 0 and len(hard_block_reasons) == 0
        if len(hard_block_reasons) == 0:
            try:
                _resume_stage = int(token_data.get('defer_resume_stage', 2) or 2)
                _pipeline = self._run_stages_2_to_4(
                    token_data, chart_data, candle_data, token_name,
                    resume_from_stage=_resume_stage,
                )
                if _has_only_dead_token_rejections:
                    _dt_struct_score = int(token_data.get('structure_score', 0) or 0)
                    _dt_pat_conf = int(token_data.get('pattern_confidence', 0) or 0)
                    if _dt_struct_score >= 50 or _dt_pat_conf >= 45:
                        _cleared_reasons = list(rejection_reasons)
                        rejection_reasons[:] = [
                            r for r in rejection_reasons
                            if 'DEAD_TOKEN' not in r and 'Dead token' not in r and 'STAGE3_REAL_FLAG' not in r
                        ]
                        token_data.pop('token_state', None)
                        token_data.pop('defer_recheck', None)
                        token_data.pop('defer_reason', None)
                        logger.info(
                            f"   🔄 DEAD_TOKEN_OVERRIDE [{token_name}]: Stage 2 passed "
                            f"(structure={_dt_struct_score} pattern_conf={_dt_pat_conf}) — "
                            f"clearing DEAD_TOKEN rejection (was: {_cleared_reasons[0][:80]})"
                        )
                if _has_pre_pipeline_soft_rejections and token_data.get('stage4_passed', False):
                    _cleared_soft = list(rejection_reasons)
                    _pre_pipeline_count = len(_cleared_soft)
                    rejection_reasons[:] = [
                        r for r in rejection_reasons
                        if r not in _cleared_soft
                    ]
                    token_data.pop('defer_recheck', None)
                    token_data.pop('defer_reason', None)
                    logger.info(
                        f"   🔄 STAGE4_SOFT_OVERRIDE [{token_name}]: stage4_passed=True — "
                        f"clearing {_pre_pipeline_count} pre-pipeline soft rejection(s): "
                        f"{_cleared_soft[0][:80] if _cleared_soft else 'none'}"
                    )
                if not _pipeline['passed']:
                    _pipe_defer = _pipeline['defer_reason']
                    rejection_reasons.append(_pipe_defer)
                    token_data['defer_recheck'] = True
                    token_data['defer_reason'] = _pipe_defer
                    token_data['defer_resume_stage'] = _pipeline.get('defer_resume_stage', 2)
                    logger.warning(
                        f"   ⏳ PIPELINE DEFER [{token_name}]: "
                        f"{_pipe_defer[:120]}"
                    )
                    # Track high-scored deferred tokens as top candidates
                    _defer_score = int(_pipeline.get('entry_score', 0) or 0)
                    if _defer_score >= 55:
                        try:
                            _cand_defer = {
                                'token_name': token_name,
                                'symbol': token_data.get('symbol', token_name),
                                'score': _defer_score,
                                'token_stage': token_data.get('token_stage', 'unknown'),
                                'pipeline_path': token_data.get('pipeline_path', 'STRUCTURE'),
                                'status': 'Deferred',
                                'defer_reason': _pipe_defer[:80],
                                'score_factors': token_data.get('score_factors', {}),
                            }
                            _update_top_candidates(_cand_defer)
                        except Exception:
                            pass
                else:
                    token_data['entry_score']  = _pipeline['entry_score']
                    token_data['signal_tier']  = _pipeline['signal_tier']
                    token_data['entry_type']   = _pipeline['entry_type']
                    # Track pipeline pass: tier, entry type, score
                    if METRICS_DB_AVAILABLE and metrics_db:
                        try:
                            metrics_db.log_pipeline_pass(
                                _pipeline['signal_tier'],
                                _pipeline['entry_type'],
                                _pipeline['entry_score']
                            )
                        except Exception:
                            pass
                    # Update top candidates file (passed tokens always qualify)
                    try:
                        _cand_entry = {
                            'token_name': token_name,
                            'symbol': token_data.get('symbol', token_name),
                            'score': _pipeline['entry_score'],
                            'token_stage': token_data.get('token_stage', 'unknown'),
                            'pipeline_path': token_data.get('pipeline_path', 'STRUCTURE'),
                            'status': 'Signal',
                            'defer_reason': '',
                            'score_factors': token_data.get('score_factors', {}),
                        }
                        _update_top_candidates(_cand_entry)
                    except Exception:
                        pass
            except Exception as _pipe_err:
                # Fail-safe: pipeline error → DEFER (never default to BUY)
                import traceback as _tb
                logger.warning(
                    f"   ⚠️ Pipeline Stage 2-4 error for {token_name}: {_pipe_err} — "
                    f"failing safe with STAGE_PIPELINE_ERROR DEFER\n{_tb.format_exc()}"
                )
                _err_reason = f"STAGE_PIPELINE_ERROR: Internal pipeline error — {_pipe_err}"
                rejection_reasons.append(_err_reason)
                token_data['defer_recheck'] = True
                token_data['defer_reason'] = _err_reason
                token_data['defer_resume_stage'] = 2

        # Determine final result
        passed = len(rejection_reasons) == 0
        is_hard_block = len(hard_block_reasons) > 0  # 🔥 NEW: True if any hard block
        
        # Store hard block info in token_data for downstream use
        token_data['entry_gate_hard_block'] = is_hard_block
        token_data['entry_gate_hard_block_reasons'] = hard_block_reasons
        
        # =========================================================================
        # 🆕 T004 (Feb 26, 2026): POSITION CONFIDENCE TIER COMPUTATION
        # Computed at gate evaluation time. Stored in token_data and later transferred
        # to MonitoringState. Controls exit sensitivity (HL break threshold, TL margin).
        # =========================================================================
        if passed:
            try:
                bcs = token_data.get('bullish_context_score', None)
                if bcs is None:
                    # Compute if not already done (entry came through a different path)
                    bcs, _ = self._compute_bullish_context_score(token_data, chart_data)
                    token_data['bullish_context_score'] = bcs
                
                # T002 (Mar 2026): Check for real ascending trendline, not just any BCS >= 1
                # bcs >= 1 is wrong: volume expansion or higher-lows alone gives BCS=1 with no TL
                _diag_tl = {}
                if chart_data:
                    _diag_tl = (chart_data.get('diagonal_analysis', {}) or {}).get('ascending_support', {}) or {}
                if not _diag_tl:
                    _diag_tl = (token_data.get('diagonal_analysis', {}) or {}).get('ascending_support', {}) or {}
                has_bullish_tl = bool(_diag_tl) and ((_diag_tl.get('touches', 0) if isinstance(_diag_tl, dict) else 0) >= 2)
                near_support = (
                    token_data.get('support_proximity', '') in ['near', 'at_support'] or
                    (chart_data.get('support_proximity', '') in ['near', 'at_support'] if chart_data else False)
                )
                no_resistance_nearby = (
                    token_data.get('resistance_proximity', 'unknown') not in ['near', 'at_resistance'] and
                    (chart_data.get('resistance_proximity', 'unknown') not in ['near', 'at_resistance'] if chart_data else True)
                )
                bearish_diag_present = bool(token_data.get('bearish_diagonal_score', 0))
                range_pos = token_data.get('range_position', None)
                
                # Base confidence from context score
                if bcs >= 3 and near_support and no_resistance_nearby:
                    confidence = 'HIGH'
                elif bcs >= 2 or near_support:
                    confidence = 'MEDIUM'
                else:
                    confidence = 'LOW'
                
                # Override UP: bullish trendline + near support → at least MEDIUM
                if has_bullish_tl and near_support and confidence == 'LOW':
                    confidence = 'MEDIUM'
                
                # Override DOWN: no trendline AND upper range (range_pos > 0.55)
                if not has_bullish_tl and range_pos is not None and range_pos > 0.55:
                    confidence = 'LOW'
                
                # Override DOWN: bearish diagonal present → LOW
                if bearish_diag_present:
                    confidence = 'LOW'
                
                token_data['position_confidence'] = confidence
                logger.info(f"   🎯 [CONFIDENCE] {token_name}: {confidence} "
                            f"(bcs={bcs}/4, near_support={near_support}, no_resistance={no_resistance_nearby})")
            except Exception as e:
                token_data['position_confidence'] = 'MEDIUM'
                logger.debug(f"   Confidence tier error for {token_name}: {e}")
        
        # =========================================================================
        # 🔥 MANDATORY ENTRY LOGGING (Jan 19, 2026) - Expert requirement
        # Always log key phase indicators for post-trade analysis
        # =========================================================================
        try:
            # Extract key indicators for mandatory logging
            # 🔥 Priority: token_data (live regime outputs) > expansion_context > chart_data
            live_regime = token_data.get('live_regime', 'UNKNOWN')
            expansion_triggered = token_data.get('expansion_triggered', False)
            expansion_ctx = token_data.get('expansion_context', {})
            
            # Get prior pump and ATH ratio - prefer token_data/expansion_ctx, fallback to chart_data
            prior_pump_pct = expansion_ctx.get('prior_pump_pct', 0)
            if prior_pump_pct == 0 and chart_data:
                prior_pump_pct = chart_data.get('prior_pump_pct', 0)
            
            ath_ratio = expansion_ctx.get('ath_ratio', 0)
            if ath_ratio == 0 and chart_data:
                ath_ratio = chart_data.get('ath_ratio', 1.0)
            if ath_ratio == 0:
                ath_ratio = 1.0  # Default
                
            time_since_peak_min = expansion_ctx.get('time_since_peak_min', 0)
            
            # Get BEARISH_DIAGONAL from technical result or chart_data
            bearish_diag = token_data.get('bearish_diagonal_score', 0)
            if bearish_diag == 0 and chart_data:
                bearish_diag = chart_data.get('bearish_diagonal_score', 0)
            
            # Get volume metrics from expansion context
            volume_slope = expansion_ctx.get('volume_slope', 0)
            breakout_candles = expansion_ctx.get('breakout_candles', 0)
            
            logger.info(
                f"📊 [{token_name}] ENTRY TELEMETRY: "
                f"REGIME={live_regime} | EXPANSION={expansion_triggered} | "
                f"PRIOR_PUMP={prior_pump_pct:.0f}% | ATH_RATIO={ath_ratio:.2f} | "
                f"TIME_SINCE_PEAK={time_since_peak_min:.0f}min | "
                f"BEARISH_DIAG={bearish_diag:.2f} | "
                f"VOL_SLOPE={volume_slope:.2f} | BREAKOUT_CANDLES={breakout_candles}"
            )
        except Exception as e:
            logger.debug(f"   Failed to log entry telemetry: {e}")
        
        # 🔥 UNIFIED LOGGING: Single summary log line for easy debugging
        # Format: [TOKEN | ENTRY | SUMMARY | RESULT]
        all_gates = ['ATH', 'VOLUME', 'TECHNICAL', 'STRUCTURE', 'WYCKOFF', 'RSI', 'CONTINUATION', 'PUMP_SPEED']
        passed_gates = [g for g in all_gates if not any(g in r.upper() for r in rejection_reasons)]
        failed_gates = [r.split(':')[0] for r in rejection_reasons if r not in hard_block_reasons]
        
        # 🔥 UNIFIED DECISION LOGGING (Jan 7, 2026)
        # Use DecisionLogger for consistent, queryable output
        # 🔥 Jan 11, 2026: Skip logging for DEFER cases - they're not rejections, just waiting
        is_defer = token_data.get('defer_recheck', False)
        
        try:
            from decision_logger import DecisionLogger
            if is_defer:
                # 🔥 Jan 11, 2026: Skip DecisionLogger entirely for defer cases
                # They're not passes or blocks - they'll be rechecked later
                # Just log to standard logger, not to DecisionLogger which affects metrics
                logger.info(f"[{token_name} | ENTRY | AGE_ZONE | ⏳ DEFER] Token too new ({token_data.get('token_age_minutes', 0):.1f}min), queued for recheck")
            elif passed:
                DecisionLogger.entry_gate_pass(
                    token_id=token_name,
                    gate_name="SUMMARY",
                    reason=f"All gates passed ({len(passed_gates)} gates)",
                    details={'gates': ', '.join(passed_gates[:4])}
                )
            elif is_hard_block:
                DecisionLogger.entry_gate_block(
                    token_id=token_name,
                    gate_name="SUMMARY",
                    reason='; '.join(hard_block_reasons)[:100],
                    details={'hard_blocks': len(hard_block_reasons)}
                )
            else:
                # 🔥 Jan 8, 2026: Soft fails are now REJECT (no more LEARNING signals)
                DecisionLogger.entry_gate_block(
                    token_id=token_name,
                    gate_name="SUMMARY",
                    reason='; '.join(rejection_reasons)[:100],
                    details={'soft_blocks': len(rejection_reasons)}
                )
        except ImportError:
            pass
        
        # Also log via original methods for backwards compatibility
        # 🔥 Jan 11, 2026: Skip detailed logging for DEFER cases
        if LOGGING_UTILS_AVAILABLE and not is_defer:
            log_entry_summary(
                token_ticker=token_name,
                result="PASS" if passed else "BLOCK",
                passed_gates=passed_gates,
                failed_gates=failed_gates,
                hard_blocks=[r.split(':')[0] for r in hard_block_reasons],
                details={
                    'market_cap': token_data.get('market_cap', 0),
                    'volume_5min': token_data.get('volume_5min', 0),
                    'rsi': chart_data.get('indicators', {}).get('rsi', 0) if chart_data else 0
                }
            )
        elif is_defer:
            # Defer already logged above in DecisionLogger block - skip duplicate
            pass
        else:
            # Fallback to original logging
            if passed:
                logger.info(f"[{token_name} | ENTRY | SUMMARY | ✅ PASS]")
                logger.info(f"   ✅ Passed: {', '.join(passed_gates)}")
            elif is_hard_block:
                logger.warning(f"[{token_name} | ENTRY | SUMMARY | ❌ BLOCK]")
                logger.warning(f"   🛑 Hard blocks: {', '.join(hard_block_reasons)}")
            else:
                # 🔥 Jan 8, 2026: All failures are now BLOCK (no more LEARNING)
                logger.warning(f"[{token_name} | ENTRY | SUMMARY | ❌ BLOCK]")
                logger.warning(f"   🛑 Soft blocks: {', '.join(rejection_reasons)}")
        
        # 🔥 Log ALL entry gate rejections to database for analysis
        # (Both hard blocks AND soft failures that prevent entry)
        # 🔥 Jan 11, 2026: Skip DB logging for DEFER cases - they'll be rechecked
        if not passed and log_rejection_to_db and not is_defer:
            token_address = token_data.get('address', token_data.get('token_address', ''))
            market_cap = token_data.get('market_cap', 0)
            
            if is_hard_block:
                combined_reason = '[HARD BLOCK] ' + '; '.join(hard_block_reasons)
            else:
                combined_reason = '[SOFT FAIL] ' + '; '.join(rejection_reasons)
            
            try:
                # Map the actual block type to a rejection_stage value that the
                # stage-defer-detail builder recognises (STAGE1_BAD_PHASE,
                # STAGE2_NO_PATTERN, PIPELINE_STAGE3, etc.).  Without this mapping,
                # LIVE_REGIME and other Stage 1/2 hard blocks all fell under the
                # generic 'ENTRY_GATES' label and were invisible in the defer detail.
                _first_hb = (hard_block_reasons[0] if hard_block_reasons else '').upper()
                _first_rj = (rejection_reasons[0] if rejection_reasons else '').upper()
                _any_reason = _first_hb or _first_rj
                if ('LIVE_REGIME' in _any_reason or 'BAD_PHASE' in _any_reason
                        or 'STAGE1' in _any_reason or 'BLOW_OFF' in _any_reason
                        or 'DISTRIBUTION' in _any_reason):
                    _rej_stage = 'STAGE1_BAD_PHASE'
                elif ('NO_PATTERN' in _any_reason or 'NO_BULLISH' in _any_reason
                        or 'STAGE2' in _any_reason or 'LOW_PRESSURE' in _any_reason):
                    _rej_stage = 'STAGE2_NO_PATTERN'
                else:
                    _rej_stage = 'PIPELINE_STAGE3'

                logger.info(f"📝 [REJECTION] Attempting to log: {token_name} | {combined_reason[:60]}...")
                result = log_rejection_to_db(
                    token_address=token_address,
                    token_ticker=token_name,
                    rejection_stage=_rej_stage,
                    rejection_reason=combined_reason,
                    market_cap=market_cap
                )
                if result:
                    logger.info(f"✅ [REJECTION] Saved to DB: {token_name}")
                else:
                    logger.warning(f"⚠️ [REJECTION] log_rejection_to_db returned False for {token_name}")
            except Exception as e:
                logger.error(f"❌ [REJECTION] Exception: {token_name} - {e}")

        # Task #21: Log hard block outcomes to pipeline_outcome_log.
        # Ensure stage_blocked always starts with a STAGE prefix so it is correctly
        # bucketed in the evaluated-tokens report and counted by the s3_passed fallback
        # query (stage_blocked LIKE 'STAGE3%').  STAGE1/STAGE2/STAGE4 prefixes are kept
        # as-is; anything else is treated as a Stage 3 security/structure block.
        if is_hard_block and hard_block_reasons:
            _hb_raw = hard_block_reasons[0].split(':')[0][:36]
            _hb_upper = _hb_raw.upper()
            if _hb_upper.startswith(('STAGE1', 'STAGE2', 'STAGE4')):
                _hb_stage = _hb_raw
            elif 'NO_STRUCTURE' in _hb_upper or 'PURE_PUMP' in _hb_upper:
                _hb_stage = ('STAGE2_' + _hb_raw)[:40]
            else:
                _hb_stage = ('STAGE3_' + _hb_raw)[:40]
            _hb_reason = '; '.join(hard_block_reasons)[:500]
            _log_eval_outcome(token_data, 'HARD_BLOCK', _hb_stage, _hb_reason)

        # Task #21: Catch-all — log any non-buy outcome that was not yet recorded
        # (soft rejects and defers not hooked above). Preserves hourly dedup.
        # Uses STAGE3_REJECT so these appear in Stage 3 of evaluated tokens and
        # are counted by the s3_passed fallback (STAGE3% query).
        from datetime import datetime as _dt2
        _cur_h = _dt2.utcnow().strftime('%Y%m%d%H')
        if not passed and token_data.get('_outcome_logged_hour') != _cur_h:
            _fallback_stage = 'STAGE3_REJECT'
            _fallback_reason = (
                '; '.join(rejection_reasons) or
                '; '.join(hard_block_reasons) or
                'rejected by entry gates'
            )[:500]
            # Determine outcome type from context: is_defer → LOW_SCORE, hard block → HARD_BLOCK
            _fb_outcome = 'HARD_BLOCK' if is_hard_block else 'LOW_SCORE'
            _log_eval_outcome(token_data, _fb_outcome, _fallback_stage, _fallback_reason)
        
        return passed, rejection_reasons, is_hard_block
    
    def _check_ath_proximity(self, token_data: Dict[str, Any], 
                              chart_data: Dict[str, Any] = None) -> Tuple[bool, str]:
        """
        Gate 1: ATH Proximity Check
        
        🔧 Jan 20, 2026 FIX: Changed from simple threshold to context-based
        Expert recommendation: ATH proximity is not bearish by itself - memecoins often pump FROM ATH
        
        Now only blocks if ALL conditions met:
        - Near ATH (within threshold) AND
        - Volume decreasing (distribution signal) AND
        - No expansion trigger present
        
        Don't enter if price is within X% of 24h ATH (already pumped)
        """
        threshold = self.config['ath_proximity_threshold_pct']
        
        # Try to get ATH data from chart_data or token_data
        current_price = token_data.get('current_price', 0)
        
        # Get 24h high from various sources
        ath_24h = (
            chart_data.get('ath_24h', 0) if chart_data else 0 or
            token_data.get('price_24h_high', 0) or
            token_data.get('ath_price', 0) or
            token_data.get('high_24h', 0)
        )
        
        # Also check peak_distance_pct if available (already calculated)
        peak_distance = chart_data.get('peak_distance_pct', 100) if chart_data else 100
        
        if current_price <= 0:
            logger.debug(f"   ATH Gate: No price data, SKIPPING")
            return True, ""  # Skip if no price data
        
        if ath_24h > 0:
            # Calculate how far from ATH
            distance_from_ath_pct = ((ath_24h - current_price) / ath_24h) * 100

            # T003 (Mar 2026): Age-aware post-pump ATH guard
            # MESSI root cause: 19h old token, 1000%+ prior pump, within 10% of ATH, volume still healthy
            # (coordinated dump ongoing) — current ATH gate passes it because vol is healthy.
            # An old token near its all-time high after a big pump has no upside left regardless of volume.
            # Young tokens (<4h) may legitimately be near ATH during initial discovery — do NOT block those.
            _token_age_min = float(token_data.get('token_age_minutes', 0) or 0)
            _prior_pump_pct = float(
                token_data.get('live_regime_prior_pump', 0)
                or token_data.get('prior_pump_pct', 0)
                or (chart_data.get('prior_pump_pct', 0) if chart_data else 0)
                or 0
            )
            if (_token_age_min > 240            # older than 4 hours
                    and _prior_pump_pct > 100   # already had a significant pump in its lifecycle
                    and distance_from_ath_pct < 15  # within 15% of all-time high
            ):
                reason = (
                    f"ATH_POST_PUMP: Token {_token_age_min:.0f}min old, "
                    f"prior pump {_prior_pump_pct:.0f}%, within {distance_from_ath_pct:.1f}% of ATH — "
                    f"no upside left, hard defer"
                )
                logger.warning(f"   🚫 DEFER: {reason}: {token_name}")
                if metrics_db:
                    metrics_db.add_rejection_reason('DEFER_ATH_POST_PUMP')
                return False, reason

            # Mar 2026 (Apple fix): EXTREME SPIKE AT ATH GUARD
            # Apple case: h1 +110%, h6 +23.76%, h24 +91% — token was actively spiking vertically
            # and the bot entered AT the ATH peak. Volume was still high (spike volume), so the
            # standard ATH gate passed it. But h1 > 60% + within 10% of ATH = we're buying the
            # absolute top of a vertical pump. This ALWAYS reverses.
            # The POST_PUMP_DUMP gate doesn't catch this because 24h < 200%.
            _price_data = token_data if token_data.get('priceChange') else (chart_data or {})
            _h1_spike = float((_price_data.get('priceChange') or {}).get('h1', 0) or 0)
            if _h1_spike > 60 and distance_from_ath_pct < 10:
                reason = (
                    f"ATH_SPIKE_TOP: h1 +{_h1_spike:.0f}% vertical spike with price "
                    f"only {distance_from_ath_pct:.1f}% below ATH — buying the top, will reverse"
                )
                logger.warning(f"   ⏳ DEFER (ATH Spike Top): {token_name} — {reason}")
                if metrics_db and not token_data.get('_s3_gate_counted'):
                    token_data['_s3_gate_counted'] = True
                    token_data['_s3_first_gate'] = 'ATH'
                    try:
                        metrics_db.add_rejection_reason('STAGE3_ATH')
                    except Exception:
                        pass
                return False, reason

            if distance_from_ath_pct < threshold:
                # 🔧 Jan 20, 2026 FIX: Context-based blocking - need multiple signals
                # Check if volume is decreasing (distribution) and no expansion trigger
                expansion_triggered = token_data.get('expansion_triggered', True)  # Default to True (allow)
                
                # Check volume trend from expansion context or chart data
                expansion_ctx = token_data.get('expansion_context', {})
                vol_slope = expansion_ctx.get('vol_slope', 0.1)  # Default to slightly positive
                volume_decreasing = vol_slope < 0
                
                # Only block if BOTH near ATH AND volume decreasing AND no expansion
                if volume_decreasing and not expansion_triggered:
                    reason = f"ATH_PROXIMITY: {distance_from_ath_pct:.1f}% below ATH + volume decreasing + no expansion"
                    logger.warning(f"   🚫 {reason}")
                    return False, reason
                else:
                    # 🔥 FIX: Near ATH but with good volume or expansion = ALLOW
                    logger.info(f"   ✅ ATH Gate: Near ATH ({distance_from_ath_pct:.1f}%) but volume/expansion healthy - ALLOWING")
                    token_data['near_ath_allowed'] = True
                    return True, ""
            else:
                logger.info(f"   ✅ ATH Gate: {distance_from_ath_pct:.1f}% below ATH (threshold: {threshold:.0f}%)")
                return True, ""
        
        # Fallback: Use peak_distance_pct if available
        if peak_distance < threshold:
            # 🔧 Jan 20, 2026: Same context-based logic for peak distance
            expansion_triggered = token_data.get('expansion_triggered', True)
            expansion_ctx = token_data.get('expansion_context', {})
            vol_slope = expansion_ctx.get('vol_slope', 0.1)
            volume_decreasing = vol_slope < 0
            
            if volume_decreasing and not expansion_triggered:
                reason = f"ATH_PROXIMITY: Peak distance {peak_distance:.1f}% + volume decreasing + no expansion"
                logger.warning(f"   🚫 {reason}")
                return False, reason
            else:
                logger.info(f"   ✅ ATH Gate: Near peak ({peak_distance:.1f}%) but volume/expansion healthy - ALLOWING")
                token_data['near_ath_allowed'] = True
                return True, ""
        
        logger.debug(f"   ATH Gate: No ATH data, PASSING (be lenient)")
        return True, ""  # No ATH data - be lenient
    
    def _check_minimum_volume(self, token_data: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Gate 2: Minimum Volume Check
        
        Require either:
        - $5K+ in 5-minute volume, OR
        - 3%+ of market cap traded in 5 minutes
        """
        min_volume = self.config['min_volume_5min_usd']
        min_ratio = self.config['min_volume_mc_ratio_pct']
        
        volume_5min = token_data.get('volume_5min', 0) or token_data.get('vol_5min', 0) or 0
        market_cap = token_data.get('market_cap', 0) or 0
        
        # Check absolute volume
        if volume_5min >= min_volume:
            logger.info(f"   ✅ Volume Gate: ${volume_5min:,.0f} (≥${min_volume:,.0f})")
            return True, ""
        
        # Check volume/MC ratio
        if market_cap > 0:
            volume_ratio = (volume_5min / market_cap) * 100
            if volume_ratio >= min_ratio:
                logger.info(f"   ✅ Volume Gate: {volume_ratio:.1f}% of MC (≥{min_ratio:.1f}%)")
                return True, ""
            
            reason = f"LOW_VOLUME: ${volume_5min:,.0f} 5min vol ({volume_ratio:.1f}% of MC) - need ${min_volume:,.0f} or {min_ratio:.1f}%"
            logger.warning(f"   🚫 {reason}")
            return False, reason
        
        # Volume too low and can't check ratio
        if volume_5min < min_volume:
            reason = f"LOW_VOLUME: ${volume_5min:,.0f} 5min vol (need ${min_volume:,.0f})"
            logger.warning(f"   🚫 {reason}")
            return False, reason
        
        return True, ""
    
    def _check_win_rate(self, pattern_match_data: Dict[str, Any] = None) -> Tuple[bool, str]:
        """
        Gate 3: Win Rate Check
        
        Require 60%+ weighted win rate from historical pattern matching
        """
        min_win_rate = self.config['min_weighted_win_rate_pct']
        
        if not pattern_match_data:
            logger.debug(f"   Win Rate Gate: No pattern data, PASSING")
            return True, ""  # No pattern data - let SuperAI decide
        
        # Get weighted win rate
        weighted_win_rate = (
            pattern_match_data.get('weighted_win_rate', 0) or
            pattern_match_data.get('win_rate', 0) or
            pattern_match_data.get('weighted_wr', 0) or 0
        )
        
        # Convert to percentage if needed
        if weighted_win_rate <= 1.0:
            weighted_win_rate *= 100
        
        if weighted_win_rate < min_win_rate:
            reason = f"LOW_WIN_RATE: {weighted_win_rate:.0f}% weighted WR (need ≥{min_win_rate:.0f}%)"
            logger.warning(f"   🚫 {reason}")
            return False, reason
        
        logger.info(f"   ✅ Win Rate Gate: {weighted_win_rate:.0f}% (≥{min_win_rate:.0f}%)")
        return True, ""
    
    def _check_technical_setup(self, token_data: Dict[str, Any],
                                chart_data: Dict[str, Any] = None) -> Tuple[bool, str]:
        """
        Gate 4: Technical Setup Check
        
        Block entries with bearish technical setups:
        - Descending resistance pressing down
        - Strong bearish diagonal pressure
        - Price at/near resistance (not support)
        """
        token_name = token_data.get('name', 'Unknown')
        gate_penalty = 0.0   # Accumulated penalty score; >= 1.5 → defer at end of function
        gate_bonus   = 0.0   # Accumulated bonus score from quality signals

        # Penalty decay for deferred rechecks
        import time as _tgs_time
        if token_data.get('is_deferred_recheck') and token_data.get('_defer_discovered_at'):
            _elapsed_min = (_tgs_time.time() - token_data['_defer_discovered_at']) / 60.0
            penalty_multiplier = max(0.3, 0.7 ** (_elapsed_min / 20.0))
        else:
            penalty_multiplier = 1.0

        # Check diagonal pressure (from our new trendline detection)
        diagonal_pressure = (
            (chart_data.get('diagonal_pressure', 0) if chart_data else 0) or
            token_data.get('diagonal_pressure', 0) or 0
        )
        
        max_pressure = self.config['max_diagonal_pressure']
        
        if diagonal_pressure < max_pressure:
            reason = f"BEARISH_DIAGONAL: Diagonal pressure {diagonal_pressure:.2f} (threshold: {max_pressure:.2f})"
            logger.warning(f"   🚫 {reason}")
            return False, reason
        
        # Check for descending resistance detection
        if self.config['block_descending_resistance']:
            descending_resistance = (
                (chart_data.get('descending_resistance') if chart_data else None) or
                token_data.get('descending_resistance')
            )
            
            if descending_resistance:
                # T002 (Mar 2026): Widened from 10% → 20%. A token only 15% below a descending ceiling
                # still has very limited upside before hitting a structural wall.
                distance_to_resistance = descending_resistance.get('distance_pct', 100)
                if distance_to_resistance <= 20:  # Within 20% of descending resistance
                    reason = f"DESCENDING_RESISTANCE: {distance_to_resistance:.1f}% to descending resistance line"
                    logger.warning(f"   🚫 {reason}")
                    return False, reason

        # T002 Part B (Mar 2026): CONVERGING CHANNEL GUARD — Hate fix
        # When BOTH descending resistance AND ascending support are detected (a converging channel),
        # compute the token's position within the channel and defer if it is in the top 30%.
        # Entering in the top 30% of a channel = entering near the ceiling, worst possible R/R.
        # Expert-adjusted threshold: 70% (more aggressive than original 50% — top 30% of channel only).
        try:
            _diag_for_ch = (chart_data.get('diagonal_analysis', {}) or {}) if chart_data else {}
            _ch_asc_sup  = _diag_for_ch.get('ascending_support')  or {}
            _ch_desc_res = _diag_for_ch.get('descending_resistance') or {}
            if _ch_asc_sup and _ch_desc_res:
                _exp_sup_ch = float(_ch_asc_sup.get('expected_level') or 0)
                _exp_res_ch = float(_ch_desc_res.get('expected_level') or 0)
                _cur_p_ch   = float(token_data.get('current_price', 0) or 0)
                if _exp_sup_ch > 0 and _exp_res_ch > _exp_sup_ch and _cur_p_ch > 0:
                    _ch_height = _exp_res_ch - _exp_sup_ch
                    if _ch_height > _exp_sup_ch * 0.05:  # Channel must be ≥5% wide to be meaningful
                        _pos_in_channel = (_cur_p_ch - _exp_sup_ch) / _ch_height
                        if _pos_in_channel > 0.70:
                            reason = (
                                f"CHANNEL_TOP_DEFER: {_pos_in_channel*100:.0f}% of converging channel "
                                f"(res={_exp_res_ch:.8f}, sup={_exp_sup_ch:.8f}) "
                                f"— wait for pullback toward ascending support"
                            )
                            logger.warning(f"   ⏳ DEFER: {reason}: {token_name}")
                            return False, reason
                        elif _pos_in_channel > 0.40:
                            logger.info(f"   ⚠️ CHANNEL_NEUTRAL: {token_name}: {_pos_in_channel*100:.0f}% of channel — mid-channel, proceed with caution")
                        else:
                            logger.info(f"   ✅ CHANNEL_BOTTOM: {token_name}: {_pos_in_channel*100:.0f}% of channel — near ascending support, ideal entry zone")
        except Exception as _ech:
            logger.debug(f"Channel guard error for {token_name}: {_ech}")

        # Check support/resistance proximity
        resistance_proximity = (
            (chart_data.get('resistance_proximity', 'unknown') if chart_data else 'unknown') or
            token_data.get('resistance_proximity', 'unknown')
        )
        support_proximity = (
            (chart_data.get('support_proximity', 'unknown') if chart_data else 'unknown') or
            token_data.get('support_proximity', 'unknown')
        )
        
        # 🆕 FIX 2 (Feb 20, 2026): Graduated resistance proximity confidence penalty
        # Expert guidance: Don't hard block - apply confidence penalty scaled by distance
        # Only hard block if resistance is VALIDATED (confirmed rejection) AND very close
        resistance_validated = (
            (chart_data.get('resistance_validated', False) if chart_data else False) or
            token_data.get('resistance_validated', False)
        )
        distance_to_resistance = (
            (chart_data.get('distance_to_resistance_pct', 100) if chart_data else 100) or
            token_data.get('distance_to_resistance_pct', 100)
        )

        # T003 (Mar 2026): Resistance Authority Gate
        # Expert: multi-touch resistance = validated rejection zone. Don't enter below a confirmed wall.
        # Gay/Irrawaddy root cause: resistance at 12%, chart returned non-'near' label → gate skipped.
        resistance_touch_count = (
            (chart_data.get('resistance_touch_count', 0) if chart_data else 0) or
            token_data.get('resistance_touch_count', 0)
        )
        is_multi_touch_resistance = resistance_touch_count >= 2 or resistance_validated

        # Architect: dynamic threshold based on ATR — memecoins vary wildly
        # macro_trend_atr_pct is set later in this gate; use stored value from prior evaluations
        # Task #42: Relaxed from max(8, ATR*300) to max(5, ATR*200) with cap 12 (was 20).
        # Previous threshold over-blocked: 8-20% range caught too many tokens that could
        # have been valid entries. Now only defers within 5-12% of multi-touch resistance.
        _atr_pct = token_data.get('macro_trend_atr_pct', 0) or 0.06
        _resist_authority_threshold = min(12.0, max(5.0, _atr_pct * 200))

        # T003 (Mar 2026): Hard defer — within 3% of ANY resistance regardless of touch history
        # At this distance price will immediately test the level — dangerous regardless of prior touches.
        # Exception: allow CONFIRMED breakout entries (volume ≥ 1.5x + ascending support active +
        #            liquidity ≥ $50k + price has ALREADY closed above resistance level)
        # T002 tighten (Mar 2026): Require current_price > resistance_price*1.005 to confirm the break
        # Zebra root cause: ascending triangle approaching resistance with elevated vol passed exception
        # even though price had not crossed resistance yet — now requires confirmed close above.
        if 0 < distance_to_resistance < 3:
            _vol_ratio = (chart_data.get('volume_ratio', 1.0) if chart_data else 1.0) or 1.0
            _btl_active = bool(
                (chart_data.get('diagonal_analysis', {}) or {}).get('ascending_support')
                if chart_data else False
            )
            _liquidity = float(token_data.get('liquidity', 0) or 0)
            _resistance_price = float(
                (chart_data.get('resistance_price', 0) or chart_data.get('resistance_level', 0))
                if chart_data else 0
            ) or float(token_data.get('resistance_price', 0) or 0)
            _current_price = float(token_data.get('current_price', 0) or 0)
            _has_confirmed_break = (_resistance_price <= 0) or (_current_price > _resistance_price * 1.005)

            # T003 (Mar 2026): WICK-TOP BREAKOUT GUARD — MOLTG fix
            # If price has already spiked > 5% above resistance BUT the candle OPENED below resistance,
            # the move is a wick sweep, not a genuine sustained breakout. In both the low-volume case
            # (classic stop hunt / liquidity grab) and the high-volume case (pump that gapped back down),
            # the breakout exception should not fire. Setting _has_confirmed_break = False invalidates
            # the exception — but the token still continues through all remaining gates and can still pass
            # if it has other qualifying structure (ascending trendline, strong support, etc.).
            if _has_confirmed_break and _resistance_price > 0 and _current_price > _resistance_price * 1.05:
                _candle_t3 = token_data.get('candle_data') or []
                if _candle_t3:
                    _t3_last    = _candle_t3[-1]
                    _t3_open    = float(_t3_last.get('open', 0) or 0)
                    _t3_vol     = float(_t3_last.get('volume', 0) or 0)
                    _t3_avg_vol = sum(float(c.get('volume', 0) or 0) for c in _candle_t3[-20:]) / max(1, min(len(_candle_t3), 20))
                    _t3_vol_r   = _t3_vol / _t3_avg_vol if _t3_avg_vol > 0 else 1.0
                    if _t3_open > 0 and _t3_open < _resistance_price * 1.002:
                        # Candle opened below resistance but price is already > 5% above → wick spike
                        _has_confirmed_break = False
                        if _t3_vol_r >= 1.5:
                            logger.warning(
                                f"   ⏳ DEFER: BREAKOUT_WICK_HIGH_VOL_DEFER: {token_name}: candle opened "
                                f"at {_t3_open:.8f} (below resistance {_resistance_price:.8f}), "
                                f"vol={_t3_vol_r:.1f}x — wick spike with high volume, re-check next candle"
                            )
                        else:
                            logger.warning(
                                f"   ⏳ DEFER: BREAKOUT_WICK_LOW_VOL_DEFER: {token_name}: candle opened "
                                f"at {_t3_open:.8f} (below resistance {_resistance_price:.8f}), "
                                f"vol={_t3_vol_r:.1f}x — likely liquidity sweep, re-check next candle"
                            )

            _is_breakout = _vol_ratio >= 1.5 and _btl_active and _liquidity >= 50000 and _has_confirmed_break
            if _is_breakout:
                logger.info(
                    f"   ✅ RESISTANCE_PROXIMITY BREAKOUT: {token_name}: {distance_to_resistance:.1f}% to resistance "
                    f"— confirmed break (price={_current_price:.8f} > resist={_resistance_price:.8f}*1.005), "
                    f"vol={_vol_ratio:.1f}x + BTL active + liq=${_liquidity:,.0f} — PASS"
                )
            else:
                defer_reason = (
                    f"RESISTANCE_PROXIMITY: {distance_to_resistance:.1f}% to resistance "
                    f"(< 3% hard buffer, vol={_vol_ratio:.1f}x, btl={_btl_active}, "
                    f"liq=${_liquidity:,.0f}, confirmed_break={_has_confirmed_break}) — too close, wait for breakout"
                )
                logger.warning(f"   🚫 DEFER: {defer_reason}: {token_name}")
                if metrics_db:
                    metrics_db.add_rejection_reason('DEFER_NEAR_RESISTANCE')
                return False, defer_reason

        # T002 soft penalty zone: 3-6% from resistance — not a hard block but penalise proximity
        # Expert + architect: hard block <3%, soft penalty 3-6%, free above 6%
        elif 3 <= distance_to_resistance < 6:
            token_data['gate_penalty'] = token_data.get('gate_penalty', 0) + 0.75
            logger.info(
                f"   ⚠️ RESISTANCE_SOFT_ZONE: {token_name}: {distance_to_resistance:.1f}% to resistance "
                f"(3-6% zone) — penalty +0.75 (total={token_data['gate_penalty']:.2f})"
            )

        if is_multi_touch_resistance and 0 < distance_to_resistance < _resist_authority_threshold:
            defer_reason = (
                f"RESISTANCE_AUTHORITY: {distance_to_resistance:.1f}% to "
                f"{resistance_touch_count or 'validated'}-touch resistance "
                f"(threshold={_resist_authority_threshold:.0f}%) — wait for breakout+retest"
            )
            logger.warning(f"   🚫 DEFER: {defer_reason}: {token_name}")
            return False, defer_reason

        # Extended distance-based penalty for unlabeled resistance in the 10-20% zone
        # Fires regardless of chart label — catches cases where label is 'moderate'/'above'/etc.
        if 0 < distance_to_resistance < 20 and resistance_proximity not in ['near', 'at_resistance']:
            if distance_to_resistance < 8:
                _dist_pen = 2.0 * penalty_multiplier
            elif distance_to_resistance < 15:
                _dist_pen = 1.0 * penalty_multiplier
            else:
                _dist_pen = 0.5 * penalty_multiplier
            gate_penalty += _dist_pen
            logger.warning(f"   ⚠️ DISTANCE-RESISTANCE PENALTY +{_dist_pen:.1f} ({distance_to_resistance:.1f}% to resistance, label='{resistance_proximity}'): {token_name}")

        if resistance_proximity in ['near', 'at_resistance']:
            if 'conviction_penalty' not in token_data:
                token_data['conviction_penalty'] = 0
            
            if resistance_validated:
                if distance_to_resistance < 2:
                    penalty = 5
                elif distance_to_resistance < 5:
                    penalty = 3
                else:
                    penalty = 1
            else:
                penalty = 1
            
            token_data['conviction_penalty'] = token_data.get('conviction_penalty', 0) + penalty
            logger.warning(f"   ⚠️ Resistance penalty: -{penalty} conviction (dist={distance_to_resistance:.1f}%, validated={resistance_validated})")
            
            if resistance_validated and distance_to_resistance < 2 and support_proximity in ['far', 'unknown']:
                reason = f"BAD_SETUP: At validated resistance ({distance_to_resistance:.1f}%), far from support"
                logger.warning(f"   🚫 {reason}")
                return False, reason
        
        # Good: Near support (bullish bounce potential)
        if support_proximity in ['near', 'at_support']:
            logger.info(f"   ✅ Technical Gate: Near support (good entry)")
        else:
            logger.info(f"   ✅ Technical Gate: Acceptable setup")

        # =========================================================================
        # T008 (Mar 2026): DISTANCE FROM SUPPORT — DEFER if already overextended
        # Buying a token 60% above its support level means the stop (at support) has
        # to be set 60% away — unacceptably wide risk/reward. Defer until the token
        # pulls back closer to support. Exception: ascending trendline breakout entries
        # are naturally extended above the prior base and are expected to be.
        # =========================================================================
        try:
            _sup_lvl_t8 = float(
                (chart_data.get('support_level', 0) or chart_data.get('support_price', 0))
                if chart_data else 0
            ) or float(token_data.get('support_level', 0) or token_data.get('support_price', 0) or 0)
            _cur_p_t8   = float(token_data.get('current_price', 0) or 0)

            # Exception: skip if ascending trendline breakout is confirmed
            _asc_sup_active_t8 = bool(
                (chart_data.get('diagonal_analysis', {}) or {}).get('ascending_support')
                if chart_data else False
            )
            _breakout_active_t8 = bool(
                ((chart_data.get('diagonal_analysis', {}) or {}).get('breakout_type') == 'bullish_diagonal_break')
                if chart_data else False
            )

            if _sup_lvl_t8 > 0 and _cur_p_t8 > _sup_lvl_t8 and not (_asc_sup_active_t8 and _breakout_active_t8):
                _dist_from_sup = (_cur_p_t8 - _sup_lvl_t8) / _sup_lvl_t8
                if _dist_from_sup > 0.35:
                    reason = (
                        f"OVEREXTENDED_DEFER: {_dist_from_sup*100:.0f}% above support ({_sup_lvl_t8:.8f}) "
                        f"— risk/reward poor at this distance, re-check on pullback toward support"
                    )
                    logger.warning(f"   ⏳ DEFER: {reason}: {token_name}")
                    return False, reason
                else:
                    logger.info(f"   ✅ Distance from support: {_dist_from_sup*100:.0f}% — acceptable R/R")
        except Exception as _e_t8:
            logger.debug(f"Distance-from-support gate error for {token_name}: {_e_t8}")

        # =========================================================================
        # T005 (Mar 2026): REVERSAL CONFIRMATION GATE
        # Prevents entering when price is still declining INTO support (catching a falling knife).
        # Three conditions must ALL be true to defer:
        #   1. Support touched: candle low reached within 3% of support level
        #   2. Declining: last 3 consecutive closes each dropped > 0.3%
        #   3. No bullish candle: last candle is NOT a bullish candle
        # Only if all three are true is the entry deferred. Any one condition alone is insufficient.
        # =========================================================================
        try:
            _sup_lvl_t5 = float(
                (chart_data.get('support_level', 0) or chart_data.get('support_price', 0))
                if chart_data else 0
            ) or float(token_data.get('support_level', 0) or token_data.get('support_price', 0) or 0)
            _cdl_t5 = token_data.get('candle_data') or []

            if _sup_lvl_t5 > 0 and _cdl_t5 and len(_cdl_t5) >= 4:
                _t5_last      = _cdl_t5[-1]
                _t5_last_low  = float(_t5_last.get('low', _t5_last.get('close', 0)) or 0)
                _support_touch = _t5_last_low > 0 and _t5_last_low <= _sup_lvl_t5 * 1.03

                _t5_closes = [float(c.get('close', 0) or 0) for c in _cdl_t5[-4:] if c.get('close', 0)]
                _declining = (
                    len(_t5_closes) >= 3
                    and all(_t5_closes[i] < _t5_closes[i-1] * 0.997 for i in range(1, len(_t5_closes)))
                )

                _t5_open  = float(_t5_last.get('open', 0) or 0)
                _t5_close = float(_t5_last.get('close', 0) or 0)
                _t5_high  = float(_t5_last.get('high', _t5_close) or _t5_close)
                _t5_low_c = float(_t5_last.get('low', _t5_close) or _t5_close)
                _t5_range = (_t5_high - _t5_low_c) if _t5_high > _t5_low_c else 0.0001
                _bullish_candle = (
                    _t5_close > _t5_open
                    and (_t5_close - _t5_low_c) / _t5_range > 0.5
                )

                if _support_touch and _declining and not _bullish_candle:
                    reason = (
                        f"SUPPORT_APPROACH_DEFER: support touched ({_sup_lvl_t5:.8f}), "
                        f"{len(_t5_closes)} declining closes, no bounce candle — wait for reversal"
                    )
                    logger.warning(f"   ⏳ DEFER: {reason}: {token_name}")
                    return False, reason
                elif _support_touch and _bullish_candle:
                    logger.info(f"   ✅ SUPPORT_BOUNCE_CONFIRMED: {token_name} — support touch + bullish candle")
        except Exception as _e_t5:
            logger.debug(f"Reversal confirmation gate error for {token_name}: {_e_t5}")

        # =========================================================================
        # T009 (Mar 2026): VOLUME COMPRESSION SIGNAL
        # Volume tightening before a move is a quality signal for breakout entries.
        # vol_last5 / vol_last20 < 0.85 → VOL_COMPRESSION bonus +0.5 (tighter setup)
        # vol_last5 / vol_last20 > 1.50 → VOL_NO_COMPRESSION (noted only, no penalty)
        # =========================================================================
        try:
            _cdl_t9 = token_data.get('candle_data') or []
            if len(_cdl_t9) >= 20:
                _vols_t9       = [float(c.get('volume', 0) or 0) for c in _cdl_t9]
                _vol_last5_t9  = sum(_vols_t9[-5:])  / 5
                _vol_last20_t9 = sum(_vols_t9[-20:]) / 20
                if _vol_last20_t9 > 0:
                    _compression_ratio = _vol_last5_t9 / _vol_last20_t9
                    if _compression_ratio < 0.85:
                        logger.info(
                            f"   ✅ VOL_COMPRESSION: {token_name}: {_compression_ratio:.2f}x "
                            f"— volume tightening, higher-quality setup"
                        )
                        gate_bonus += 0.5
                    elif _compression_ratio > 1.5:
                        logger.info(
                            f"   ⚠️ VOL_NO_COMPRESSION: {token_name}: {_compression_ratio:.2f}x "
                            f"— volume expanding without prior compression (noted only)"
                        )
        except Exception as _e_t9:
            logger.debug(f"Volume compression gate error for {token_name}: {_e_t9}")

        # =========================================================================
        # T006 (Mar 2026): BULLISH CANDLESTICK PATTERN RECOGNITION
        # Hammer/pin bar at support → bonus +0.7. Bullish engulfing → bonus +0.4.
        # Bonuses only — no defers. Called via ChartAnalyzer to keep detection logic centralised.
        # =========================================================================
        try:
            from chart_analyzer import ChartAnalyzer as _CA_T6
            _cdl_t6  = token_data.get('candle_data') or []
            _sup_t6  = float(
                (chart_data.get('support_level', 0) or chart_data.get('support_price', 0))
                if chart_data else 0
            ) or float(token_data.get('support_level', 0) or 0)
            _res_t6  = float(
                (chart_data.get('resistance_level', 0) or chart_data.get('resistance_price', 0))
                if chart_data else 0
            ) or float(token_data.get('resistance_level', 0) or 0)
            if _cdl_t6 and len(_cdl_t6) >= 2:
                _ca_t6 = _CA_T6()
                _cs_result = _ca_t6.detect_candlestick_patterns(_cdl_t6, support_level=_sup_t6, resistance_level=_res_t6)
                if _cs_result.get('patterns'):
                    _cs_bonus = _cs_result.get('gate_bonus', 0.0)
                    gate_bonus += _cs_bonus
                    logger.info(
                        f"   ✅ CANDLESTICK PATTERNS: {token_name}: {_cs_result['patterns']} "
                        f"→ gate_bonus +{_cs_bonus:.1f}"
                    )
        except Exception as _e_t6:
            logger.debug(f"Candlestick pattern gate error for {token_name}: {_e_t6}")

        # =========================================================================
        # 🆕 T001 (Feb 26, 2026): BULLISH CONTEXT SCORE + UPPER-RANGE DEFER GATE
        # Prevents entries in the upper range when there's no directional signal pushing price up.
        # Clawbook/Phoneclaw/World Monitor/CLIFF: all entered upper range with zero bullish context.
        # Rule: If price is in upper 45% of range AND context score < 2 → DEFER
        # =========================================================================
        try:
            bullish_context_score, bcs_reason = self._compute_bullish_context_score(token_data, chart_data)
            token_data['bullish_context_score'] = bullish_context_score
            
            # Compute range position (0=at support, 1=at resistance)
            current_price = token_data.get('current_price', 0) or token_data.get('price', 0)
            support_price = 0
            resistance_price = 0
            if chart_data:
                support_price = chart_data.get('support_price', 0) or chart_data.get('support_level', 0)
                resistance_price = chart_data.get('resistance_price', 0) or chart_data.get('resistance_level', 0)
            
            if not support_price:
                support_price = token_data.get('support_price', 0)
            if not resistance_price:
                resistance_price = token_data.get('resistance_price', 0)
            
            range_position = None
            if current_price > 0 and support_price > 0 and resistance_price > 0:
                price_range = resistance_price - support_price
                if price_range > support_price * 0.10:  # Range must be at least 10% wide
                    range_position = (current_price - support_price) / price_range
                    range_position = max(0.0, min(1.0, range_position))
            
            logger.info(f"   🎯 [CONTEXT GATE] {token_name}: score={bullish_context_score}/4, "
                        f"range_pos={f'{range_position:.2f}' if range_position is not None else 'N/A'} | {bcs_reason}")

            # =========================================================================
            # T001 (Mar 2026): TRENDLINE-AWARE RANGE GATE
            # Without a confirmed bullish trendline (ascending_support ≥2 touches), the bot
            # must only enter near the range floor. Mid-range entries without a directional
            # reason = Ditto problem (-20% loss, no trendline, entered at range_pos ≈ 0.50).
            # With confirmed TL: existing UPPER_RANGE block below applies (no extra restriction).
            # =========================================================================
            has_confirmed_tl = 'BullishTL' in bcs_reason

            # T002 (Mar 2026): TL PROXIMITY CHECK
            # Even when TL is confirmed, if price is far above the projected TL level,
            # the TL doesn't provide immediate floor support. (42 case: TL at 65k, entry at 80k = 23% above)
            # >30% above: treat as no TL for range gate. 15-30% above: penalty +0.5.
            if has_confirmed_tl and current_price > 0:
                _diag_for_prox = {}
                if chart_data:
                    _diag_for_prox = (chart_data.get('diagonal_analysis', {}) or {}).get('ascending_support', {}) or {}
                if not _diag_for_prox:
                    _diag_for_prox = (token_data.get('diagonal_analysis', {}) or {}).get('ascending_support', {}) or {}
                _tl_cur_val = 0.0
                if isinstance(_diag_for_prox, dict):
                    _tl_cur_val = float(_diag_for_prox.get('current_value') or _diag_for_prox.get('expected_level') or 0)
                if _tl_cur_val > 0:
                    _tl_dist_pct = (current_price - _tl_cur_val) / _tl_cur_val * 100
                    if _tl_dist_pct > 30:
                        has_confirmed_tl = False
                        logger.warning(f"   ⚠️ TL PROXIMITY: {token_name} — TL is {_tl_dist_pct:.1f}% below price (>30%), treating as no-TL for range gate")
                    elif _tl_dist_pct > 15:
                        _tl_prox_pen = 0.5 * penalty_multiplier
                        gate_penalty += _tl_prox_pen
                        logger.warning(f"   ⚠️ PENALTY +{_tl_prox_pen:.2f} (TL far: {_tl_dist_pct:.1f}% below price): {token_name}")

            # T005 (Mar 2026): ZERO-BULLISH-SIGNAL DEFER
            # When the bullish_context_score is exactly 0 (no trendline, no higher lows,
            # no compression, no volume expansion) AND price is above the range midpoint,
            # this is a TRUMPOIL/COW style entry — no reason to expect upward movement.
            # Fire a hard DEFER before the range gate to catch the 0.45-0.50 dead zone.
            if (not has_confirmed_tl and bullish_context_score == 0
                    and range_position is not None and range_position > 0.45):
                defer_reason = (f"ZERO_BULLISH_SIGNAL_DEFER: range_pos={range_position:.2f} (>0.45) "
                               f"with bcs=0 — no TL, no higher lows, no compression, no vol expansion. "
                               f"Nothing pushing price up from this level | {bcs_reason}")
                token_data['defer_recheck'] = True
                token_data['defer_reason'] = defer_reason
                logger.warning(f"   ⏳ DEFER (Zero Bullish Signal): {token_name} — range={range_position:.2f}, {bcs_reason}")
                return False, defer_reason

            if not has_confirmed_tl and range_position is not None:
                if range_position > 0.50:
                    defer_reason = (f"NO_TL_MIDDLE_RANGE: range_pos={range_position:.2f} (>0.50) "
                                   f"with no confirmed bullish trendline — must be ≤0.50 or have ascending TL | {bcs_reason}")
                    token_data['defer_recheck'] = True
                    token_data['defer_reason'] = defer_reason
                    token_data['no_tl_range_defer'] = True
                    if METRICS_DB_AVAILABLE and metrics_db:
                        try:
                            metrics_db.add_rejection_reason('DEFER_NO_TL_RANGE')
                        except Exception:
                            pass
                    logger.warning(f"   ⏳ DEFER (No TL / Mid Range): {token_name} - {defer_reason}")
                    return False, defer_reason
                elif range_position > 0.35:
                    _no_tl_pen = 0.75 * penalty_multiplier
                    gate_penalty += _no_tl_pen
                    token_data['no_tl_range_penalty'] = True
                    if METRICS_DB_AVAILABLE and metrics_db:
                        try:
                            metrics_db.add_rejection_reason('DEFER_NO_TL_RANGE')
                        except Exception:
                            pass
                    logger.warning(f"   ⚠️ PENALTY +{_no_tl_pen:.2f} (No TL / Caution Range {range_position:.2f}): {token_name}")

            if range_position is not None and range_position > 0.55 and bullish_context_score < 2:
                # T002 (Mar 2026): Changed from early-return DEFER to accumulated penalty
                # Old behavior: immediately stopped evaluation — all other gates skipped
                # New behavior: mark penalty, continue evaluating remaining gates, decide at end
                gate_penalty += 1.0 * penalty_multiplier
                token_data['upper_range_penalty'] = True
                token_data['upper_range_penalty_reason'] = (
                    f"UPPER_RANGE: range_pos={range_position:.2f}, context={bullish_context_score}/4"
                )
                if METRICS_DB_AVAILABLE and metrics_db:
                    try:
                        metrics_db.add_rejection_reason('DEFER_CONTEXT_GATE')
                    except Exception:
                        pass
                logger.warning(f"   ⚠️ PENALTY +{1.0*penalty_multiplier:.2f} (Upper Range): {token_name} — range={range_position:.2f}, context={bullish_context_score}/4 — continuing evaluation")
        except Exception as e:
            logger.debug(f"   Context gate error for {token_name}: {e}")

        # =========================================================================
        # T004 (Mar 2026): TREND DISAGREEMENT FILTER
        # PEACEMAN pattern: local bullish structure embedded in macro bearish context.
        # Detects disagreement between local trend and macro trend using LINEAR REGRESSION SLOPE.
        # T001 (Mar 2026): Replaced point-to-point comparison with slope over 30 candles.
        # Point-to-point fires on ANY consolidation after a pump (even 0.001% pullback = "bearish").
        # Slope measures the actual direction of the trend window — correctly handles sideways coils.
        # Three tiers:
        #   slope_pct >= -0.0005  → flat/positive = healthy pullback → SKIP filter entirely
        #   -0.002 < slope < -0.0005 → moderate decline → PENALTY +1 (continues evaluation)
        #   slope <= -0.002        → strong downtrend → DEFER unless impulse override
        # =========================================================================
        try:
            candles_for_macro = []
            if chart_data:
                candles_for_macro = chart_data.get('candles', [])
            if not candles_for_macro:
                candles_for_macro = token_data.get('candles', [])

            if candles_for_macro and len(candles_for_macro) >= 30:
                closes = [c.get('close', 0) for c in candles_for_macro if c.get('close', 0) > 0]
                if len(closes) >= 30:
                    current_bcs = token_data.get('bullish_context_score', 0)
                    local_trend_bullish = current_bcs >= 1

                    # T001: Compute linear regression slope over last 30 candles
                    c30 = closes[-30:]
                    n = len(c30)
                    x_mean = (n - 1) / 2.0
                    y_mean = sum(c30) / n
                    num = sum((i - x_mean) * (c30[i] - y_mean) for i in range(n))
                    den = sum((i - x_mean) ** 2 for i in range(n))
                    slope_per_candle = (num / den) if den != 0 else 0
                    slope_pct = slope_per_candle / y_mean if y_mean != 0 else 0

                    # T001 (Mar 2026): ATR normalization — expert recommendation
                    # slope / ATR_pct makes the threshold adapt to each token's volatility regime.
                    # A -0.003 slope in a 10%-ATR token = noise. Same slope in a 0.5%-ATR token = real trend.
                    try:
                        raw14 = candles_for_macro[-14:] if len(candles_for_macro) >= 14 else candles_for_macro
                        tr_values = []
                        for _i in range(1, len(raw14)):
                            _h = float(raw14[_i].get('high', 0) or 0)
                            _l = float(raw14[_i].get('low', 0) or 0)
                            _pc = float(raw14[_i-1].get('close', 0) or 0)
                            if _h and _l and _pc:
                                tr_values.append(max(_h - _l, abs(_h - _pc), abs(_l - _pc)))
                        atr = sum(tr_values) / len(tr_values) if tr_values else 0
                        atr_pct = atr / y_mean if y_mean > 0 and atr > 0 else 0
                        normalized_slope = slope_pct / atr_pct if atr_pct > 0 else slope_pct * 500
                    except Exception:
                        atr_pct = 0
                        normalized_slope = slope_pct * 500  # fallback scaling

                    token_data['macro_trend_slope_pct'] = slope_pct
                    token_data['macro_trend_normalized_slope'] = normalized_slope
                    token_data['macro_trend_atr_pct'] = atr_pct

                    # Thresholds use normalized_slope — adapts automatically to token volatility
                    # >= -0.15: slope < 15% of ATR = healthy consolidation → skip filter entirely
                    # -0.4 to -0.15: slope 15-40% of ATR = mild decline → penalty
                    # <= -0.4: slope > 40% of ATR = real directional sell-off → DEFER
                    if local_trend_bullish and normalized_slope < -0.15:
                        # Token has some local bullish signal but macro slope is meaningfully declining

                        # Check for breakout impulse override first (unchanged from before)
                        impulse_detected = False
                        if chart_data:
                            vol_spike = chart_data.get('volume_spike_ratio', 0)
                            vol_expansion = chart_data.get('volume_expanding', False)
                            resistance_broken = chart_data.get('resistance_broken', False)
                            if (vol_spike >= 2.0 or vol_expansion) and resistance_broken:
                                impulse_detected = True
                                logger.info(f"   🚀 [TREND DISAGREE] {token_name}: norm_slope={normalized_slope:.3f} but BREAKOUT IMPULSE detected "
                                           f"(vol_spike={vol_spike:.1f}x, resistance_broken={resistance_broken}) — PASS")

                        if not impulse_detected:
                            if normalized_slope > -0.4:
                                # MODERATE decline (15-40% of ATR) — penalty only, continue evaluating
                                _pen = 0.5 * penalty_multiplier
                                gate_penalty += _pen
                                token_data['trend_disagree_penalty'] = True
                                token_data['trend_disagree_slope'] = slope_pct
                                token_data['trend_disagree_norm'] = normalized_slope
                                if METRICS_DB_AVAILABLE and metrics_db:
                                    try:
                                        metrics_db.add_rejection_reason('DEFER_TREND_DISAGREE')
                                    except Exception:
                                        pass
                                logger.warning(f"   ⚠️ PENALTY +{_pen:.2f} (Trend Disagree moderate): {token_name} — norm_slope={normalized_slope:.3f} (ATR_pct={atr_pct:.4f}), context={current_bcs}/4 — continuing evaluation")
                            else:
                                # STRONG decline (norm_slope <= -0.4, >40% of ATR) — genuine downtrend
                                if current_bcs >= 3:
                                    logger.info(f"   ✅ [TREND DISAGREE] {token_name}: Strong norm_slope={normalized_slope:.3f} but context_score={current_bcs}/4 ≥ 3 — PASS")
                                else:
                                    defer_reason = (
                                        f"TREND_DISAGREEMENT: strong macro downtrend norm_slope={normalized_slope:.3f} "
                                        f"(raw={slope_pct:.5f}, ATR_pct={atr_pct:.4f}), context_score={current_bcs}/4 (need ≥3 or impulse)"
                                    )
                                    logger.warning(f"   ⏳ DEFER (Trend Disagree strong): {token_name} - {defer_reason}")
                                    token_data['defer_recheck'] = True
                                    token_data['defer_reason'] = defer_reason
                                    token_data['trend_disagree_slope'] = slope_pct
                                    token_data['trend_disagree_norm'] = normalized_slope
                                    if METRICS_DB_AVAILABLE and metrics_db:
                                        try:
                                            metrics_db.add_rejection_reason('DEFER_TREND_DISAGREE')
                                        except Exception:
                                            pass
                                    return False, defer_reason
                    else:
                        if local_trend_bullish:
                            logger.info(f"   ✅ [TREND DISAGREE] {token_name}: norm_slope={normalized_slope:.3f} (≥ -0.15) — consolidation, filter skipped")
        except Exception as e:
            logger.debug(f"   Trend disagreement filter error for {token_name}: {e}")

        # =========================================================================
        # FINAL ACCUMULATED GATE PENALTY CHECK (Mar 2026)
        # Weighted floats: upper_range=1.0, trend_disagree=0.5 (×penalty_multiplier for decay)
        # penalty >= 1.5 → DEFER (both conditions fired, or one severe)
        # penalty >= 0.5 → SIZE_DOWN 0.75x (one soft condition, pass to AI)
        # Hard blocks are unaffected — this only applies to soft penalty gates.
        # =========================================================================
        if gate_penalty >= 1.5:
            upper_range = token_data.get('upper_range_penalty', False)
            trend_disagree = token_data.get('trend_disagree_penalty', False)
            defer_reason = (
                f"GATE_PENALTY_THRESHOLD: accumulated_penalty={gate_penalty:.2f} "
                f"(upper_range={upper_range}, trend_disagree={trend_disagree}, multiplier={penalty_multiplier:.2f})"
            )
            token_data['defer_recheck'] = True
            token_data['defer_reason'] = defer_reason
            if METRICS_DB_AVAILABLE and metrics_db:
                try:
                    metrics_db.add_rejection_reason('DEFER_GATE_PENALTY')
                except Exception:
                    pass
            logger.warning(f"   ⏳ DEFER (Gate Penalty ≥1.5): {token_name} - {defer_reason}")
            return False, defer_reason
        elif gate_penalty >= 0.5:
            current_size = token_data.get('size_adjustment', 1.0)
            token_data['size_adjustment'] = min(current_size, 0.75)
            token_data['size_down_reasons'] = token_data.get('size_down_reasons', []) + ['GATE_PENALTY']
            logger.info(f"   ⚠️ Gate penalty 1/2 — passing to AI with SIZE_DOWN 0.75x ({token_name})")

        return True, ""
    
    def _compute_bullish_context_score(self, token_data: Dict[str, Any],
                                        chart_data: Dict[str, Any] = None) -> Tuple[int, str]:
        """
        T001 (Feb 26, 2026): Compute a 0-4 bullish context score.
        Measures how many directional signals are pushing price up right now.
        
        Score sources (1 point each):
          1. Bullish trendline (ascending_support with ≥2 touches)
          2. Higher-low sequence (≥2 HLs in last 8 candles)
          3. Range compression detected (price coiling = energy building)
          4. Volume expansion (current volume > 20-period avg × 1.3)
        
        Returns: (score: int, reason: str)
        """
        score = 0
        details = []
        
        # --- Factor 1: Bullish trendline ---
        diag = None
        if chart_data:
            diag = chart_data.get('diagonal_analysis', {})
        if not diag:
            diag = token_data.get('diagonal_analysis', {})
        
        if isinstance(diag, dict) and diag.get('ascending_support'):
            tl = diag['ascending_support']
            touches = tl.get('touches', 0) if isinstance(tl, dict) else 0
            if touches >= 2:
                score += 1
                details.append(f"BullishTL({touches})")
            else:
                details.append("NoTL")
        else:
            details.append("NoTL")
        
        # --- Factor 2: Higher-low sequence ---
        has_higher_low = (
            token_data.get('has_higher_low', False) or
            token_data.get('structure_has_higher_low', False)
        )
        candles = None
        if chart_data:
            candles = chart_data.get('candles', [])
        if not candles:
            candles = token_data.get('candle_data', []) or []
        
        # Check directly from candles if not flagged
        if not has_higher_low and isinstance(candles, list) and len(candles) >= 4:
            lows = [c.get('low', 0) for c in candles[-8:] if isinstance(c, dict) and c.get('low', 0) > 0]
            hl_count = sum(1 for i in range(1, len(lows)) if lows[i] > lows[i-1] * 0.998)
            has_higher_low = hl_count >= 2
        
        if has_higher_low:
            score += 1
            details.append("HLSeq")
        else:
            details.append("NoHL")
        
        # --- Factor 3: Range compression ---
        range_compression = (
            token_data.get('range_compression', False) or
            (chart_data.get('range_compression', False) if chart_data else False)
        )
        if not range_compression and isinstance(candles, list) and len(candles) >= 10:
            recent_ranges = []
            older_ranges = []
            for c in candles[-5:]:
                if isinstance(c, dict):
                    h, lo = c.get('high', 0), c.get('low', 0)
                    if h > 0 and lo > 0:
                        recent_ranges.append(h - lo)
            for c in candles[-10:-5]:
                if isinstance(c, dict):
                    h, lo = c.get('high', 0), c.get('low', 0)
                    if h > 0 and lo > 0:
                        older_ranges.append(h - lo)
            if recent_ranges and older_ranges:
                avg_r = sum(recent_ranges) / len(recent_ranges)
                avg_o = sum(older_ranges) / len(older_ranges)
                range_compression = avg_o > 0 and (avg_r / avg_o) < 0.70
        
        if range_compression:
            score += 1
            details.append("Compression")
        else:
            details.append("NoCompression")
        
        # --- Factor 4: Volume expansion ---
        volume_expanded = False
        if isinstance(candles, list) and len(candles) >= 10:
            volumes = [c.get('volume', 0) for c in candles if isinstance(c, dict) and c.get('volume', 0) > 0]
            if len(volumes) >= 5:
                avg_vol = sum(volumes[:-1]) / len(volumes[:-1]) if len(volumes) > 1 else volumes[0]
                current_vol = volumes[-1]
                volume_expanded = avg_vol > 0 and current_vol > avg_vol * 1.3
        if not volume_expanded:
            recent_vol = token_data.get('volume_5min', 0) or token_data.get('recent_volume', 0)
            avg_vol = token_data.get('volume_15min_avg', 0) or token_data.get('avg_volume', 0)
            if recent_vol > 0 and avg_vol > 0:
                volume_expanded = recent_vol > avg_vol * 1.3
        
        if volume_expanded:
            score += 1
            details.append("VolExpansion")
        else:
            details.append("NoVolExpansion")
        
        reason = " | ".join(details)
        return score, reason
    
    def _check_technical_structure(self, token_data: Dict[str, Any],
                                    chart_data: Dict[str, Any] = None) -> Tuple[bool, str]:
        """
        Gate 5: Technical Structure Required (Dec 27, 2025)
        ENHANCED Dec 29, 2025: Comprehensive support validation
        
        Tokens need at least ONE of:
        - Visible support level with 2+ touches (price has bounced there at least twice)
        - Visible ascending trendline (uptrend structure)
        - Visible horizontal consolidation pattern
        
        Additional checks:
        - Pure vertical pump detection (no pullback = dangerous)
        - Support quality validation (2+ touches minimum)
        
        Tokens with NO structure = pure pump, no reason to hold, will crash randomly.
        Examples of structureless tokens: Mochi, Bean, Candy, SAFU, EXARION
        """
        if not self.config.get('require_technical_structure', True):
            return True, ""
        
        has_support = False
        has_trendline = False
        has_pattern = False
        support_quality = "none"  # none, weak (1 touch), strong (2+ touches)
        
        # 🔥 Dec 29, 2025: Enhanced support level validation
        min_touches = self.config.get('min_support_touches', 2)
        
        # Extract support data from chart or token data
        support_levels = (
            (chart_data.get('support_levels') if chart_data else None) or
            token_data.get('support_levels') or []
        )
        support_proximity = (
            (chart_data.get('support_proximity', 'unknown') if chart_data else 'unknown') or
            token_data.get('support_proximity', 'unknown')
        )
        
        # 🔥 Dec 29, 2025: Fix support touches calculation
        # support_touches comes directly from chart_analyzer (counts price bounces at primary support)
        # support_levels is a list of support zones - each zone may have its own touch metadata
        support_touches = (
            (chart_data.get('support_touches', 0) if chart_data else 0) or
            token_data.get('support_touches', 0)
        )
        
        # Calculate actual touches:
        # 1. If support_touches is directly available, use it (from chart_analyzer)
        # 2. Else if support_levels has touch metadata, use MAX (require at least one level with 2+ touches)
        # 3. Else conservatively count 1 touch (not accurate but safe)
        # 🔥 Dec 29, 2025 FIX: Use MAX not SUM - we need at least ONE level tested 2+ times
        actual_touches = support_touches
        if not actual_touches and support_levels:
            # Check if support_levels contains touch metadata
            if isinstance(support_levels, list) and len(support_levels) > 0:
                if isinstance(support_levels[0], dict) and 'touches' in support_levels[0]:
                    # Each level has touch count - use MAX (not sum)
                    # Rationale: We need at least ONE support level that was tested multiple times
                    # Two levels with 1 touch each doesn't mean 2 touches - it means 2 untested levels
                    actual_touches = max(level.get('touches', 0) for level in support_levels)
                    logger.info(f"   📊 Support: Best level has {actual_touches} touches (from {len(support_levels)} levels)")
                else:
                    # No touch metadata - count 1 touch (conservative)
                    actual_touches = 1
                    logger.warning(f"   ⚠️ Support: No touch metadata, treating as 1-touch (unverified)")
        
        # Validate support quality
        if actual_touches >= min_touches:
            has_support = True
            support_quality = "strong"
            logger.info(f"   📊 Support: {actual_touches} touches detected (minimum: {min_touches})")
        elif actual_touches == 1:
            # Only 1 touch - weak support but might accept with other structure
            support_quality = "weak"
            logger.info(f"   ⚠️ Support: Only 1 touch (weak, need {min_touches}+)")
        elif support_proximity in ['near', 'at_support']:
            # Proximity indicates support exists but we don't know touch count
            # Accept cautiously
            support_quality = "weak"
            logger.info(f"   ⚠️ Support: Near support level (proximity-based, touch count unknown)")
        
        # Check for ascending trendline
        ascending_support = (
            (chart_data.get('ascending_support') if chart_data else None) or
            token_data.get('ascending_support') or False
        )
        diagonal_pressure = (
            (chart_data.get('diagonal_pressure', 0) if chart_data else 0) or
            token_data.get('diagonal_pressure', 0)
        )
        
        # Ascending trendline = bullish structure
        if ascending_support or diagonal_pressure > 0.3:
            has_trendline = True
            logger.info(f"   📈 Ascending trendline detected (pressure: {diagonal_pressure:.2f})")
        
        # Check for chart patterns (triangle, channel, consolidation)
        patterns = (
            (chart_data.get('patterns') if chart_data else None) or
            token_data.get('chart_patterns') or []
        )
        pattern_detected = (
            (chart_data.get('pattern_detected') if chart_data else None) or
            token_data.get('pattern_detected')
        )
        
        if patterns or pattern_detected:
            has_pattern = True
            logger.info(f"   📐 Chart pattern detected: {pattern_detected or patterns}")
        
        # 🔥 Dec 29, 2025: Detect pure vertical pump (no pullback)
        if self.config.get('detect_pure_pumps', True):
            price_data = chart_data or token_data
            
            # Check if token has any pullback/consolidation
            has_pullback = False
            
            # Look for negative price changes (pullbacks) in recent history
            m5_change = abs(float(price_data.get('priceChange', {}).get('m5', 0) or 0))
            h1_change = float(price_data.get('priceChange', {}).get('h1', 0) or 0)
            h6_change = float(price_data.get('priceChange', {}).get('h6', 0) or 0)
            h24_change = float(price_data.get('priceChange', {}).get('h24', 0) or 0)
            
            # ATH drop check - if price has pulled back from ATH, that's structure
            ath_roi = float(token_data.get('ath_roi', 0) or price_data.get('ath_roi', 0) or 0)
            current_roi = float(token_data.get('current_roi', 0) or price_data.get('current_roi', 0) or 0)
            
            if ath_roi > 0 and current_roi < ath_roi * 0.8:
                has_pullback = True  # Price has pulled back from ATH
            elif h1_change < -5 or h6_change < -10:
                has_pullback = True  # Has had a healthy pullback
            
            # Pure vertical pump = all timeframes positive, no pullback
            if h1_change > 30 and h6_change > 50 and not has_pullback:
                if not has_support and not has_trendline and not has_pattern:
                    reason = "PURE_PUMP: Vertical rise with no pullback or structure (extreme crash risk)"
                    logger.warning(f"   🚫 {reason}")
                    logger.warning(f"      1h: +{h1_change:.0f}%, 6h: +{h6_change:.0f}%, no pullback")
                    return False, reason
        
        # Decision logic:
        # Strong structure (2+ touch support or trendline or pattern) = PASS
        # Weak structure only (1 touch support) = PASS with warning
        # No structure = BLOCK
        
        if has_support or has_trendline or has_pattern:
            structure_type = []
            if has_support:
                structure_type.append(f"support({support_quality})")
            if has_trendline:
                structure_type.append("trendline")
            if has_pattern:
                structure_type.append("pattern")
            
            logger.info(f"   ✅ Structure Gate: Has {', '.join(structure_type)}")
            return True, ""
        
        # Weak support only (1 touch) - allow but warn
        if support_quality == "weak":
            logger.warning(f"   ⚠️ Structure Gate: WEAK structure only (1 touch support)")
            logger.warning(f"      Allowing entry but support is untested - higher risk")
            return True, ""
        
        # No structure detected - this looks like a pure pump
        reason = "NO_STRUCTURE: No support/trendline/pattern detected (pump-and-dump risk)"
        logger.warning(f"   🚫 {reason}")
        return False, reason
    
    def _check_wyckoff_structure(self, candle_data: Optional[List[Dict[str, Any]]],
                                  token_data: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Gate 6: Wyckoff-Lite Structure Gate (Dec 29, 2025)
        
        Deep candle-level analysis to detect pure pump-and-dump patterns.
        Uses the structure_gate module for detailed analysis of:
        - Consolidation ratio (sideways time vs total)
        - Pump speed (% gain per minute)
        - Support touches (price testing levels)
        - Base width (candles of consolidation)
        
        Score Interpretation:
        - 0-25: Pure pump-dump → BLOCK
        - 26-50: Weak structure → LEARNING only
        - 51-75: Moderate structure → Normal processing
        - 76-100: Strong structure → Priority signal
        """
        if not self.config.get('enable_wyckoff_gate', True):
            return True, ""
        
        if not STRUCTURE_GATE_AVAILABLE:
            logger.debug("   ⚠️ Wyckoff gate: structure_gate module not available")
            return True, ""  # Skip if not available
        
        # 🆕 Jan 2, 2026: FAIL-CLOSED - Block when candle data unavailable
        # 🔧 Jan 20, 2026 FIX: For new tokens (<60min), PASS with warning instead of blocking
        # Expert recommendation: Fail-closed was harsh for new tokens that naturally lack data
        if not candle_data or len(candle_data) < 5:
            token_name = token_data.get('name', 'Unknown')
            token_age_minutes = token_data.get('token_age_minutes', 0) or 0
            if token_age_minutes < 60:
                # 🔥 FIX: New tokens get a pass - they naturally lack sufficient candle data
                logger.info(f"   ⚠️ Wyckoff Gate [{token_name}]: Insufficient candle data but token is new ({token_age_minutes:.0f}min) - ALLOWING")
                token_data['wyckoff_blocked_no_data'] = False
                token_data['wyckoff_no_data_passed'] = True
                token_data['wyckoff_score'] = None
                token_data['wyckoff_quality'] = None
                return True, ""  # PASS with warning for new tokens
            else:
                # T003 (Mar 2026): Changed from hard-block to pass-through
                # Old behavior: permanent hard block on candle API failure (kills tokens on API glitches)
                # New behavior: pass through with missing-data flag — let AI evaluate with what it has
                reason = "WYCKOFF_NO_DATA: candle API unavailable, passing through with flag"
                logger.warning(f"   ⚠️ Wyckoff Gate [{token_name}]: candle API empty (age={token_age_minutes:.0f}min) — PASS WITH FLAG (not blocking on API failure)")
                token_data['wyckoff_no_data'] = True
                token_data['wyckoff_blocked_no_data'] = False
                token_data['wyckoff_score'] = None
                token_data['wyckoff_quality'] = None
                if METRICS_DB_AVAILABLE and metrics_db:
                    try:
                        metrics_db.add_rejection_reason('WYCKOFF_NO_DATA')
                    except Exception:
                        pass
                return True, ""
        
        token_name = token_data.get('name', 'Unknown')
        
        try:
            # Run structure analysis
            result = structure_gate.analyze_structure(candle_data)
            
            block_threshold = self.config.get('wyckoff_block_threshold', 25)
            learning_threshold = self.config.get('wyckoff_learning_only_threshold', 50)
            
            # 🆕 Jan 1, 2026: ALWAYS store structure data in token_data for AI learning
            # This must happen BEFORE any return statements
            token_data['wyckoff_score'] = result.score
            token_data['wyckoff_quality'] = result.quality.value
            token_data['wyckoff_consolidation_ratio'] = result.consolidation_ratio
            token_data['wyckoff_pump_speed'] = result.pump_speed_pct_per_min
            token_data['wyckoff_base_candles'] = result.base_width_candles
            token_data['wyckoff_support_touches'] = result.support_touches
            token_data['wyckoff_has_base'] = result.has_base
            
            # Log the analysis
            logger.info(f"   🏗️ Wyckoff Gate [{token_name}]: Score={result.score:.0f}/100, "
                       f"Quality={result.quality.value}, Consolidation={result.consolidation_ratio:.0%}, "
                       f"PumpSpeed={result.pump_speed_pct_per_min:.0f}%/min, Base={result.base_width_candles} candles")
            
            # Decision based on score
            if result.is_blocked or result.score < block_threshold:
                reason = f"WYCKOFF_BLOCK: {result.block_reason or result.reasoning}"
                logger.warning(f"   🚫 {reason}")
                token_data['wyckoff_blocked'] = True
                return False, reason
            
            if result.score < learning_threshold:
                # Don't block, but warn - this will be downgraded to LEARNING
                logger.warning(f"   ⚠️ Wyckoff Gate: Weak structure (score={result.score:.0f}) - LEARNING only recommended")
                # Store the flag in token_data for downstream use
                token_data['wyckoff_learning_only'] = True
                token_data['wyckoff_blocked'] = False
                return True, ""  # Pass but flagged
            
            # Good structure
            logger.info(f"   ✅ Wyckoff Gate: {result.quality.value} (score={result.score:.0f})")
            token_data['wyckoff_blocked'] = False
            return True, ""
            
        except Exception as e:
            # 🔥 PHASE 3B FIX (Jan 3, 2026): FAIL-CLOSED on Wyckoff gate errors
            logger.error(f"   ❌ Wyckoff gate error: {e}")
            logger.warning(f"   🚫 FAIL-CLOSED: Blocking entry due to Wyckoff gate error")
            token_data['wyckoff_blocked'] = True
            token_data['wyckoff_error'] = str(e)
            return False, f"WYCKOFF_ERROR: Gate failed - blocking for safety: {e}"
    
    def _check_rsi_overbought(self, chart_data: Optional[Dict[str, Any]],
                               token_data: Dict[str, Any]) -> Tuple[bool, str]:
        """
        Gate 7: RSI Overbought Gate (Jan 1, 2026) - CRITICAL
        
        Block entry when RSI > 80 (extremely overbought).
        For memecoins, RSI > 80 is the threshold (not 70) due to volatility.
        
        RSI > 80 = Token is EXTREMELY overbought and likely to dump
        This catches pump-and-dumps at their peak before the crash.
        
        FAIL-SAFE: If RSI data is unavailable, we PASS (don't block) but log warning.
        
        Returns:
            Tuple of (passed: bool, rejection_reason: str)
        """
        if not self.config.get('enable_rsi_gate', True):
            return True, ""
        
        token_name = token_data.get('name', 'Unknown')
        threshold = self.config.get('rsi_overbought_threshold', 80)
        
        # Get RSI from chart_data or token_data (multiple sources for reliability)
        rsi = None
        if chart_data:
            rsi = chart_data.get('rsi')
            if rsi is None and chart_data.get('indicators'):
                rsi = chart_data.get('indicators', {}).get('rsi')
        
        # Fallback to token_data if chart_data doesn't have it
        if rsi is None:
            rsi = token_data.get('rsi') or token_data.get('entry_rsi')
        
        # 🔥 PHASE 3A FIX (Jan 3, 2026): Treat RSI=50.0 as suspicious default value
        # Expert diagnosis: chart_analyzer was returning 50.0 when data unavailable
        # This masked the fail-closed behavior. Now we treat exact 50.0 as "no real data"
        if rsi == 50.0:
            logger.warning(f"   ⚠️ RSI Gate [{token_name}]: RSI=50.0 exactly - likely default value, treating as unavailable")
            rsi = None
        
        # 🆕 Jan 2, 2026: FAIL-CLOSED - Block when RSI data unavailable
        # 🔧 Jan 20, 2026 FIX: For new tokens (<60min), PASS with warning instead of blocking
        # Expert recommendation: Fail-closed was harsh for new tokens that naturally lack data
        if rsi is None:
            token_age_minutes = token_data.get('token_age_minutes', 0) or 0
            if token_age_minutes < 60:
                # 🔥 FIX: New tokens get a pass - they naturally lack sufficient data
                logger.info(f"   ⚠️ RSI Gate [{token_name}]: No RSI data but token is new ({token_age_minutes:.0f}min) - ALLOWING")
                token_data['entry_rsi'] = None
                token_data['entry_rsi_overbought'] = False
                token_data['rsi_gate_no_data_passed'] = True
                return True, ""  # PASS with warning for new tokens
            else:
                # Old tokens with no RSI data = suspicious, block
                reason = "RSI_DATA_UNAVAILABLE: Cannot assess overbought risk without RSI data - BLOCKED for safety"
                logger.warning(f"   🚫 RSI Gate [{token_name}]: {reason}")
                token_data['entry_rsi'] = None
                token_data['entry_rsi_overbought'] = None
                token_data['rsi_gate_blocked_no_data'] = True
                return False, reason
        
        # Store RSI in token_data for AI learning
        token_data['entry_rsi'] = rsi
        
        # 🔧 Jan 22, 2026: RSI_OVERBOUGHT now SOFT PASS with SIZE_DOWN (expert recommendation)
        # RSI > 80 is NORMAL during memecoin ignition - blocking kills momentum entries
        # Instead: Allow entry but with reduced position size
        if rsi > 90:
            # EXTREME overbought - pass with SIZE_DOWN 0.25x
            logger.warning(f"   ⚠️ RSI Gate [{token_name}]: RSI={rsi:.1f} > 90 (extreme overbought) - ALLOWING with SIZE_DOWN 0.25x")
            token_data['entry_rsi_overbought'] = True
            token_data['rsi_size_down'] = 0.25
            # Apply cumulative SIZE_DOWN
            current_size = token_data.get('size_adjustment', 1.0)
            token_data['size_adjustment'] = min(current_size, 0.25)
            token_data['size_down_reasons'] = token_data.get('size_down_reasons', []) + ['RSI_EXTREME_90']
            return True, ""  # PASS with penalty
        elif rsi > threshold:
            # Overbought - pass with SIZE_DOWN 0.5x
            logger.warning(f"   ⚠️ RSI Gate [{token_name}]: RSI={rsi:.1f} > {threshold} (overbought) - ALLOWING with SIZE_DOWN 0.5x")
            token_data['entry_rsi_overbought'] = True
            token_data['rsi_size_down'] = 0.5
            # Apply cumulative SIZE_DOWN
            current_size = token_data.get('size_adjustment', 1.0)
            token_data['size_adjustment'] = min(current_size, 0.5)
            token_data['size_down_reasons'] = token_data.get('size_down_reasons', []) + ['RSI_OVERBOUGHT_80']
            return True, ""  # PASS with penalty
        elif rsi > 70:
            # WARNING but pass - overbought but not extreme
            logger.warning(f"   ⚠️ RSI Gate [{token_name}]: RSI={rsi:.1f} (overbought warning, threshold={threshold})")
            token_data['entry_rsi_overbought'] = False
            return True, ""
        else:
            # HEALTHY RSI
            logger.info(f"   ✅ RSI Gate [{token_name}]: RSI={rsi:.1f} (healthy)")
            token_data['entry_rsi_overbought'] = False
            return True, ""
    
    def _check_continuation_probability(
        self,
        candle_data: Optional[List[Dict[str, Any]]],
        token_data: Dict[str, Any]
    ) -> Tuple[bool, str]:
        """
        Gate 8: Continuation Probability Gate (Jan 3, 2026) - NEW
        
        Block late-stage pump entries with no reset structure.
        Only activates after detecting a significant recent pump.
        
        Logic:
        - No pump detected → ALLOW (early entry)
        - Pump + reset structure → ALLOW (continuation potential)
        - Pump + no reset → BLOCK (late-stage, high risk)
        
        Reset signals: higher_low, base, volume_reset, reclaim
        
        Returns:
            Tuple of (passed: bool, rejection_reason: str)
        """
        if not self.config.get('enable_continuation_gate', True):
            return True, ""
        
        if not CONTINUATION_GATE_AVAILABLE:
            logger.debug("   Continuation Gate: Module not available, SKIPPING")
            return True, ""
        
        token_name = token_data.get('name', 'Unknown')
        
        # Check if we have candle data
        # 🔧 Jan 20, 2026 FIX: For new tokens (<60min), PASS with warning instead of blocking
        # Expert recommendation: Fail-closed was harsh for new tokens that naturally lack data
        if not candle_data or len(candle_data) < 10:
            token_age_minutes = token_data.get('token_age_minutes', 0) or 0
            if token_age_minutes < 60:
                # 🔥 FIX: New tokens get a pass - they naturally lack sufficient candle data
                logger.info(f"   ⚠️ Continuation Gate [{token_name}]: Insufficient candle data but token is new ({token_age_minutes:.0f}min) - ALLOWING")
                token_data['continuation_gate_no_data_passed'] = True
                return True, ""  # PASS with warning for new tokens
            else:
                # T003 (Mar 2026): Changed from hard-block to pass-through
                # Old behavior: permanent hard block on candle API failure (kills tokens on API glitches)
                # New behavior: pass through with missing-data flag — let AI evaluate with what it has
                logger.warning(f"   ⚠️ Continuation Gate [{token_name}]: candle API empty (age={token_age_minutes:.0f}min) — PASS WITH FLAG (not blocking on API failure)")
                token_data['continuation_no_data'] = True
                token_data['continuation_gate_blocked_no_data'] = False
                token_data['continuation_gate_no_data_passed'] = True
                if METRICS_DB_AVAILABLE and metrics_db:
                    try:
                        metrics_db.add_rejection_reason('CONTINUATION_NO_DATA')
                    except Exception:
                        pass
                return True, ""
        
        try:
            # Run continuation analysis
            current_price = token_data.get('current_price', 0)
            result = continuation_gate.evaluate(candle_data, current_price)
            
            # Store result in token_data for AI learning
            token_data['continuation_result'] = {
                'decision': result.decision.value,
                'is_blocked': result.is_blocked,
                'pump_detected': result.pump_detected,
                'pump_size_pct': result.pump_size_pct,
                'volatility_multiple': result.volatility_multiple,
                'has_higher_low': result.has_higher_low,
                'has_base': result.has_base,
                'has_volume_reset': result.has_volume_reset,
                'has_reclaim': result.has_reclaim,
                'reset_signals_count': result.reset_signals_count,
            }
            
            if result.is_blocked:
                logger.warning(f"   🚫 Continuation Gate [{token_name}]: {result.block_reason}")
                return False, result.block_reason
            
            # Log success with details
            if result.pump_detected:
                logger.info(f"   ✅ Continuation Gate [{token_name}]: Pump +{result.pump_size_pct:.1f}% with reset signals ({result.reset_signals_count})")
            else:
                logger.info(f"   ✅ Continuation Gate [{token_name}]: No significant pump detected (early entry)")
            
            return True, ""
            
        except Exception as e:
            # FAIL-CLOSED on errors
            logger.error(f"   ❌ Continuation gate error: {e}")
            reason = f"CONTINUATION_ERROR: Gate failed - blocking for safety: {e}"
            logger.warning(f"   🚫 Continuation Gate [{token_name}]: {reason}")
            token_data['continuation_gate_error'] = str(e)
            return False, reason
    
    def _check_pump_speed(
        self,
        candle_data: Optional[List[Dict[str, Any]]],
        token_data: Dict[str, Any],
        chart_data: Optional[Dict[str, Any]] = None
    ) -> Tuple[bool, str]:
        """
        Gate 9: Pump Speed Gate (Jan 7, 2026) - HARD BLOCK
        
        Block tokens that have pumped too fast recently (vertical pump = dump imminent).
        This catches pump-and-dump schemes by detecting unsustainable price increases.
        
        Thresholds:
        - +80% in <20 min → BLOCK (too fast, likely to dump)
        - +120% in <40 min → BLOCK (unsustainable pump)
        
        If either threshold is exceeded, we BLOCK - no exceptions.
        
        🔥 Jan 9, 2026: Changed to FAIL-CLOSED per expert recommendation
        If candle data is unavailable, BLOCK for safety.
        
        Returns:
            Tuple of (passed: bool, rejection_reason: str)
        """
        if not self.config.get('enable_pump_speed_gate', True):
            return True, ""
        
        token_name = token_data.get('name', 'Unknown')
        threshold_20min = self.config.get('pump_speed_20min_threshold_pct', 60.0)  # 🔥 Updated default
        threshold_40min = self.config.get('pump_speed_40min_threshold_pct', 100.0)  # 🔥 Updated default
        
        # 🔥 Jan 9, 2026: FAIL-CLOSED - No candle data = cannot assess pump speed = BLOCK
        if not candle_data or len(candle_data) < 5:
            reason = "PUMP_SPEED_NO_DATA: Cannot assess pump speed - BLOCKED for safety"
            logger.warning(f"   🚫 Pump Speed Gate [{token_name}]: {reason}")
            return False, reason
        
        try:
            # Calculate price changes over different windows
            # Candles are typically 1-minute, so we need 20 and 40 candles
            current_price = token_data.get('current_price', 0)
            
            # Get prices from candle history
            # We look backwards in time: candle_data[-1] is most recent
            if current_price <= 0:
                # Try to get from most recent candle
                current_price = float(candle_data[-1].get('close', 0))
            
            # 🔥 Jan 9, 2026: FAIL-CLOSED - No price data = cannot assess pump = BLOCK
            if current_price <= 0:
                reason = "PUMP_SPEED_NO_PRICE: Cannot assess pump without price data - BLOCKED for safety"
                logger.warning(f"   🚫 Pump Speed Gate [{token_name}]: {reason}")
                return False, reason
            
            # Calculate 20-minute pump (look back 20 candles)
            pump_20min_pct = 0.0
            if len(candle_data) >= 20:
                price_20min_ago = float(candle_data[-20].get('close', 0) or candle_data[-20].get('open', 0))
                if price_20min_ago > 0:
                    pump_20min_pct = ((current_price - price_20min_ago) / price_20min_ago) * 100
            
            # Calculate 40-minute pump (look back 40 candles)
            pump_40min_pct = 0.0
            if len(candle_data) >= 40:
                price_40min_ago = float(candle_data[-40].get('close', 0) or candle_data[-40].get('open', 0))
                if price_40min_ago > 0:
                    pump_40min_pct = ((current_price - price_40min_ago) / price_40min_ago) * 100
            
            # Also check Wyckoff pump speed if available (more accurate)
            wyckoff_pump_speed = token_data.get('wyckoff_pump_speed', 0)
            
            # Store data for AI learning
            token_data['pump_speed_20min_pct'] = pump_20min_pct
            token_data['pump_speed_40min_pct'] = pump_40min_pct
            
            # Log the analysis
            logger.info(f"   🚀 Pump Speed Gate [{token_name}]: 20min={pump_20min_pct:+.1f}%, 40min={pump_40min_pct:+.1f}%")
            
            # Check 20-minute threshold (stricter)
            if pump_20min_pct >= threshold_20min:
                reason = f"PUMP_SPEED_20MIN: +{pump_20min_pct:.1f}% in 20min (threshold: +{threshold_20min:.0f}%) - vertical pump detected"
                logger.warning(f"   🚫 [PUMP_SPEED_GATE | BLOCK] {token_name}: {reason}")
                token_data['pump_speed_blocked'] = True
                token_data['pump_speed_block_reason'] = '20min_threshold'
                return False, reason
            
            # Check 40-minute threshold
            if pump_40min_pct >= threshold_40min:
                reason = f"PUMP_SPEED_40MIN: +{pump_40min_pct:.1f}% in 40min (threshold: +{threshold_40min:.0f}%) - unsustainable pump"
                logger.warning(f"   🚫 [PUMP_SPEED_GATE | BLOCK] {token_name}: {reason}")
                token_data['pump_speed_blocked'] = True
                token_data['pump_speed_block_reason'] = '40min_threshold'
                return False, reason
            
            # PASSED - pump speed within acceptable range
            logger.info(f"   ✅ [PUMP_SPEED_GATE | PASS] {token_name}: Pump speed acceptable")
            token_data['pump_speed_blocked'] = False
            return True, ""
            
        except Exception as e:
            # 🔥 Jan 9, 2026: Changed to FAIL-CLOSED per expert recommendation
            logger.error(f"   ❌ Pump Speed gate error: {e}")
            logger.warning(f"   🚫 Pump Speed Gate [{token_name}]: Error - BLOCKING for safety (fail-closed)")
            return False, f"PUMP_SPEED_ERROR: Gate failed - blocking for safety: {e}"
    
    def _check_past_pump(
        self,
        candle_data: Optional[List[Dict[str, Any]]],
        token_data: Dict[str, Any],
        chart_data: Optional[Dict[str, Any]] = None
    ) -> Tuple[bool, str]:
        """
        Gate 10: Past Pump Gate (Jan 9, 2026) - HARD BLOCK
        
        Expert recommendation: Block tokens that have already pumped significantly.
        "Entry > Exit" - Bad entries cannot be fixed by good exits.
        
        KAMIYO had +120% before entry, BLACKFISH entered during pump.
        These entries are destined to fail.
        
        Thresholds (expert-approved):
        - +60% in last 30 min → BLOCK (recent large pump)
        - +100% in last 60 min → BLOCK (major pump)
        - Any single 5m candle >+35% → BLOCK (parabolic spike)
        
        FAIL-CLOSED: If candle data unavailable, BLOCK for safety.
        
        Returns:
            Tuple of (passed: bool, rejection_reason: str)
        """
        if not self.config.get('enable_past_pump_gate', True):
            return True, ""
        
        token_name = token_data.get('name', 'Unknown')
        threshold_30min = self.config.get('past_pump_30min_threshold_pct', 60.0)
        threshold_60min = self.config.get('past_pump_60min_threshold_pct', 100.0)
        threshold_5m_candle = self.config.get('past_pump_5min_candle_threshold_pct', 35.0)
        
        # 🔥 SMART FAIL-CLOSED (Jan 9, 2026 v2): New tokens may have <10 candles - that's OK for fresh entries
        # Only BLOCK if token is >60 min old AND still has insufficient data (API failure)
        # Architect feedback: 30 min was too aggressive, discovery often happens at 30-45 min
        token_age_minutes = token_data.get('token_age_minutes', 0) or 0
        if not candle_data or len(candle_data) < 10:
            # If token is new (<60 min), allow entry - can't have past pump if recently launched
            # Discovery typically happens 30-60 min after launch, data may still be populating
            if token_age_minutes < 60:
                logger.info(f"   ✅ Past Pump Gate [{token_name}]: New token ({token_age_minutes:.0f}min old), insufficient data is expected - PASS")
                return True, ""
            # If token is old but no data, block (likely API failure)
            reason = "PAST_PUMP_NO_DATA: Token is {:.0f}min old but no candle history - BLOCKED for safety".format(token_age_minutes)
            logger.warning(f"   🚫 Past Pump Gate [{token_name}]: {reason}")
            return False, reason
        
        try:
            current_price = token_data.get('current_price', 0)
            if current_price <= 0:
                current_price = float(candle_data[-1].get('close', 0))
            
            if current_price <= 0:
                return False, "PAST_PUMP_NO_PRICE: Cannot calculate pump without current price"
            
            # Check 30-minute pump (look back 30 candles for 1m candles, or 6 for 5m)
            pump_30min_pct = 0.0
            if len(candle_data) >= 30:
                price_30min_ago = float(candle_data[-30].get('close', 0) or candle_data[-30].get('open', 0))
                if price_30min_ago > 0:
                    pump_30min_pct = ((current_price - price_30min_ago) / price_30min_ago) * 100
            
            # Check 60-minute pump  
            pump_60min_pct = 0.0
            if len(candle_data) >= 60:
                price_60min_ago = float(candle_data[-60].get('close', 0) or candle_data[-60].get('open', 0))
                if price_60min_ago > 0:
                    pump_60min_pct = ((current_price - price_60min_ago) / price_60min_ago) * 100
            
            # Check for parabolic 5m candles (any single candle >35%)
            max_candle_pct = 0.0
            for candle in candle_data[-30:]:  # Check last 30 candles
                open_price = float(candle.get('open', 0))
                close_price = float(candle.get('close', 0))
                if open_price > 0:
                    candle_change = ((close_price - open_price) / open_price) * 100
                    max_candle_pct = max(max_candle_pct, candle_change)
            
            # Store data for AI learning
            token_data['past_pump_30min_pct'] = pump_30min_pct
            token_data['past_pump_60min_pct'] = pump_60min_pct
            token_data['past_pump_max_candle_pct'] = max_candle_pct
            
            logger.info(f"   📈 Past Pump Gate [{token_name}]: 30min={pump_30min_pct:+.1f}%, 60min={pump_60min_pct:+.1f}%, max_candle={max_candle_pct:+.1f}%")
            
            # Check parabolic candle threshold
            if max_candle_pct >= threshold_5m_candle:
                reason = f"PAST_PUMP_PARABOLIC: Single candle +{max_candle_pct:.1f}% (threshold: +{threshold_5m_candle:.0f}%) - parabolic spike detected"
                logger.warning(f"   🚫 [PAST_PUMP_GATE | BLOCK] {token_name}: {reason}")
                token_data['past_pump_blocked'] = True
                token_data['past_pump_block_reason'] = 'parabolic_candle'
                return False, reason
            
            # T005 (Mar 2026): Absolute hard blocks — structure cannot override these extremes
            # No legitimate organic pump goes 200% in 30 minutes
            if pump_30min_pct >= 200.0:
                reason = f"PAST_PUMP_EXTREME: +{pump_30min_pct:.1f}% in 30min — extreme spike, hard block regardless of structure"
                logger.warning(f"   🚫 [PAST_PUMP_GATE | HARD BLOCK] {token_name}: {reason}")
                token_data['past_pump_blocked'] = True
                token_data['past_pump_block_reason'] = 'extreme_30min'
                return False, reason

            if pump_60min_pct >= 350.0:
                reason = f"PAST_PUMP_EXTREME: +{pump_60min_pct:.1f}% in 60min — extreme spike, hard block regardless of structure"
                logger.warning(f"   🚫 [PAST_PUMP_GATE | HARD BLOCK] {token_name}: {reason}")
                token_data['past_pump_blocked'] = True
                token_data['past_pump_block_reason'] = 'extreme_60min'
                return False, reason

            # T005 (Mar 2026): Moderate pump zone (60-200% in 30min or 100-350% in 60min)
            # Check for structured pump vs spike — wcd/shitcoin/XMoney were structured pumps,
            # they have higher lows + expanding volume and go on to 500-60,000% in 24h.
            # Spikes are single vertical candles with dying volume — those remain hard blocks.
            if pump_30min_pct >= threshold_30min or pump_60min_pct >= threshold_60min:
                trend_rising = False
                vol_expanding = False
                no_spike_candle = True
                slope_norm = 0.0

                if candle_data and len(candle_data) >= 10:
                    # Guard: only run structure check if we have sufficient candles
                    # Linear regression slope on last 10 closes — robust vs noisy memecoin 1-min data
                    closes_10 = [float(c.get('close', 0)) for c in candle_data[-10:] if float(c.get('close', 0)) > 0]
                    if len(closes_10) >= 5:
                        n = len(closes_10)
                        xs = list(range(n))
                        mean_x = sum(xs) / n
                        mean_y = sum(closes_10) / n
                        if mean_y > 0:
                            numerator = sum((xs[i] - mean_x) * (closes_10[i] - mean_y) for i in range(n))
                            denominator = sum((xs[i] - mean_x) ** 2 for i in range(n))
                            raw_slope = numerator / denominator if denominator != 0 else 0
                            slope_norm = raw_slope / mean_y
                            trend_rising = slope_norm > 0.0005  # meaningful momentum threshold (expert: not just > 0)

                    # Volume MA: 5-candle vs 10-candle with 1.1x buffer (real expansion, not noise equality)
                    vols_10 = [float(c.get('volume', 0)) for c in candle_data[-10:]]
                    if len(vols_10) >= 10:
                        vol_5ma = sum(vols_10[-5:]) / 5
                        vol_10ma = sum(vols_10) / 10
                        vol_expanding = vol_5ma > vol_10ma * 1.1

                    # Spike detection: check BOTH body AND wick (wick manipulation: open → spike up → close near open)
                    for c in candle_data[-10:]:
                        op = float(c.get('open', 0))
                        hi = float(c.get('high', 0))
                        cl = float(c.get('close', 0))
                        if op > 0:
                            body_pct = ((cl - op) / op) * 100
                            wick_pct = ((hi - op) / op) * 100
                            if body_pct > 40 or wick_pct > 40:
                                no_spike_candle = False
                                break

                is_structured = trend_rising and vol_expanding and no_spike_candle
                pump_label = f"30min=+{pump_30min_pct:.0f}%" if pump_30min_pct >= threshold_30min else f"60min=+{pump_60min_pct:.0f}%"

                if is_structured:
                    logger.info(
                        f"   ⚡ [PAST_PUMP_GATE | STRUCTURED OVERRIDE] {token_name}: {pump_label} pump "
                        f"BUT structure confirmed (slope_norm={slope_norm:.5f}>0.0005, "
                        f"vol_exp={vol_expanding}, no_spike={no_spike_candle}) — PASS with conviction -2"
                    )
                    token_data['past_pump_blocked'] = False
                    token_data['past_pump_structured'] = True
                    token_data['conviction_penalty'] = token_data.get('conviction_penalty', 0) + 2
                    return True, ""
                else:
                    reason = (
                        f"PAST_PUMP_UNSTRUCTURED: {pump_label} pump with no structure "
                        f"(slope_norm={slope_norm:.5f}, vol_exp={vol_expanding}, no_spike={no_spike_candle}) — spike"
                    )
                    logger.warning(f"   🚫 [PAST_PUMP_GATE | BLOCK] {token_name}: {reason}")
                    token_data['past_pump_blocked'] = True
                    token_data['past_pump_block_reason'] = 'unstructured_pump'
                    return False, reason
            
            # PASSED
            logger.info(f"   ✅ [PAST_PUMP_GATE | PASS] {token_name}: No excessive pump detected")
            token_data['past_pump_blocked'] = False
            return True, ""
            
        except Exception as e:
            logger.error(f"   ❌ Past Pump gate error: {e}")
            return False, f"PAST_PUMP_ERROR: Gate failed - blocking for safety: {e}"
    
    def _check_pnd_history(
        self,
        candle_data: Optional[List[Dict[str, Any]]],
        token_data: Dict[str, Any],
        chart_data: Optional[Dict[str, Any]] = None
    ) -> Tuple[bool, str]:
        """
        Gate 11: P&D History Gate (Jan 9, 2026) - HARD BLOCK
        
        Expert recommendation: Block tokens that have already done a pump-and-dump cycle.
        These tokens rarely pump twice - they're "dead" after the first cycle.
        
        GREENLAND, FREN, NIGGAWHALE all had previous P&D patterns before entry.
        
        Detection:
        1. Detect pump of +150% followed by dump of -50% within 3 hours = P&D cycle
        2. OR 2+ vertical dumps of >-30% in price history = manipulated token
        
        FAIL-CLOSED: If candle data unavailable, BLOCK for safety.
        
        Returns:
            Tuple of (passed: bool, rejection_reason: str)
        """
        if not self.config.get('enable_pnd_history_gate', True):
            return True, ""
        
        token_name = token_data.get('name', 'Unknown')
        pump_threshold = self.config.get('pnd_pump_threshold_pct', 150.0)
        dump_threshold = self.config.get('pnd_dump_threshold_pct', -50.0)
        vertical_dump_threshold = self.config.get('pnd_vertical_dump_threshold_pct', -30.0)
        vertical_dump_count_required = self.config.get('pnd_vertical_dump_count', 3)
        # 🔥 Jan 9, 2026: Only look at P&D cycles within recent window (default 4 hours = 240 candles for 1m data)
        pnd_lookback_candles = self.config.get('pnd_lookback_candles', 240)
        
        # 🔥 SMART FAIL-CLOSED (Jan 9, 2026 v3): Allow new tokens unconditionally
        # P&D cycle requires time for pump AND dump - tokens <90 min can't have completed a P&D cycle
        token_age_minutes = token_data.get('token_age_minutes', 0) or 0
        
        # NEW: Short-circuit PASS for ALL tokens <90 min - P&D detection not applicable
        if token_age_minutes < 90:
            logger.info(f"   ✅ P&D History Gate [{token_name}]: New token ({token_age_minutes:.0f}min old), no P&D cycle possible yet - PASS")
            return True, ""
        
        # For older tokens, require candle data
        if not candle_data or len(candle_data) < 30:
            # Token is old but no data, block (likely API failure)
            reason = "PND_HISTORY_NO_DATA: Token is {:.0f}min old but no candle history - BLOCKED for safety".format(token_age_minutes)
            logger.warning(f"   🚫 P&D History Gate [{token_name}]: {reason}")
            return False, reason
        
        try:
            # Strategy 1: Look for pump-dump cycle
            # 🔥 Jan 9, 2026: Only analyze RECENT history, not ancient cycles
            # This prevents blocking tokens that had a P&D 6 hours ago but are now stable
            recent_candle_data = candle_data[-pnd_lookback_candles:] if len(candle_data) > pnd_lookback_candles else candle_data
            
            # Find the high and low points in price history
            prices = [float(c.get('close', 0) or c.get('open', 0)) for c in recent_candle_data]
            
            # Skip if no valid prices
            if not prices or all(p <= 0 for p in prices):
                return False, "PND_HISTORY_NO_PRICES: Cannot analyze P&D without valid price data"
            
            # Find ATH and ATL positions
            valid_prices = [(i, p) for i, p in enumerate(prices) if p > 0]
            if len(valid_prices) < 10:
                return False, "PND_HISTORY_INSUFFICIENT_DATA: Not enough price points"
            
            min_price_idx, min_price = min(valid_prices, key=lambda x: x[1])
            max_price_idx, max_price = max(valid_prices, key=lambda x: x[1])
            current_price = prices[-1]
            
            # Calculate pump from low to high
            pump_pct = ((max_price - min_price) / min_price * 100) if min_price > 0 else 0
            
            # Calculate dump from high to current
            dump_pct = ((current_price - max_price) / max_price * 100) if max_price > 0 else 0
            
            # Calculate ATH ratio for Pump History Killer
            ath_price = max_price
            ath_ratio = current_price / ath_price if ath_price > 0 else 1.0
            
            # =========================================================================
            # 🔥 PUMP HISTORY KILLER (Jan 10, 2026) - Enhanced P&D detection
            # Block if: ≥300% pump + ≥70% dump + currently <50% of ATH
            # These tokens are DEAD - they already had their moment
            # =========================================================================
            killer_pump_threshold = self.config.get('pump_history_killer_pump_pct', 300.0)
            killer_dump_threshold = self.config.get('pump_history_killer_dump_pct', -70.0)
            killer_ath_ratio = self.config.get('pump_history_killer_ath_ratio', 0.5)
            
            if pump_pct >= killer_pump_threshold and dump_pct <= killer_dump_threshold and ath_ratio < killer_ath_ratio:
                reason = f"PUMP_HISTORY_KILLER: Token did +{pump_pct:.0f}% then {dump_pct:.0f}% dump, now at {ath_ratio:.0%} of ATH - DEAD token"
                logger.warning(f"   🔥 [PUMP_HISTORY_KILLER | BLOCK] {token_name}: {reason}")
                token_data['pnd_blocked'] = True
                token_data['pnd_block_reason'] = 'pump_history_killer'
                token_data['pnd_ath_ratio'] = ath_ratio
                return False, reason
            
            # Detect standard P&D cycle: large pump followed by large dump, and high came before now
            had_pnd_cycle = False
            if pump_pct >= pump_threshold and dump_pct <= dump_threshold and max_price_idx < len(prices) - 5:
                had_pnd_cycle = True
            
            vertical_dump_count = 0.0
            window_size = 10
            _total_candles = len(prices)
            _two_hours_candles = 120
            for i in range(window_size, _total_candles):
                window_high = max(prices[i-window_size:i])
                window_low = prices[i]
                if window_high > 0:
                    drop_pct = ((window_low - window_high) / window_high) * 100
                    if drop_pct <= vertical_dump_threshold:
                        _recovery_found = False
                        _recovery_window = min(i + 3, _total_candles)
                        if _recovery_window > i:
                            _post_dump_prices = prices[i:_recovery_window]
                            if _post_dump_prices and max(_post_dump_prices) > window_low * 1.15:
                                _recovery_found = True
                        if not _recovery_found:
                            _candles_ago = _total_candles - 1 - i
                            if _candles_ago > _two_hours_candles:
                                vertical_dump_count += 0.5
                            else:
                                vertical_dump_count += 1.0
            
            # Store data for AI learning
            token_data['pnd_pump_pct'] = pump_pct
            token_data['pnd_dump_pct'] = dump_pct
            token_data['pnd_vertical_dumps'] = vertical_dump_count
            token_data['pnd_had_cycle'] = had_pnd_cycle
            
            logger.info(f"   🔄 P&D History Gate [{token_name}]: pump={pump_pct:+.1f}%, dump={dump_pct:+.1f}%, vertical_dumps={vertical_dump_count}")
            
            # Check for P&D cycle
            if had_pnd_cycle:
                reason = f"PND_CYCLE_DETECTED: Token did +{pump_pct:.0f}% pump then {dump_pct:.0f}% dump - dead P&D token"
                logger.warning(f"   🚫 [PND_HISTORY_GATE | BLOCK] {token_name}: {reason}")
                token_data['pnd_blocked'] = True
                token_data['pnd_block_reason'] = 'cycle_detected'
                return False, reason
            
            # Check for multiple vertical dumps
            if vertical_dump_count >= vertical_dump_count_required:
                reason = f"PND_VERTICAL_DUMPS: {vertical_dump_count} vertical dumps detected (threshold: {vertical_dump_count_required}) - manipulated token"
                logger.warning(f"   🚫 [PND_HISTORY_GATE | BLOCK] {token_name}: {reason}")
                token_data['pnd_blocked'] = True
                token_data['pnd_block_reason'] = 'vertical_dumps'
                return False, reason
            
            # PASSED
            logger.info(f"   ✅ [PND_HISTORY_GATE | PASS] {token_name}: No P&D pattern detected")
            token_data['pnd_blocked'] = False
            return True, ""
            
        except Exception as e:
            logger.error(f"   ❌ P&D History gate error: {e}")
            return False, f"PND_HISTORY_ERROR: Gate failed - blocking for safety: {e}"
    
    def _check_falling_knife(
        self,
        candle_data: Optional[List[Dict[str, Any]]],
        token_data: Dict[str, Any]
    ) -> Tuple[bool, str, bool]:
        """
        🔥 GATE 12: FALLING KNIFE DETECTION (Jan 28, 2026)
        
        Detects tokens in a sustained lower-low pattern and DEFERs them
        (not hard blocks) until bullish structure forms.
        
        Expert insight: We keep buying into falling knives, entering during
        -20% to -60% crashes before any recovery. This gate ensures we buy
        into STRENGTH (higher-lows, reclaims) not WEAKNESS (lower-lows).
        
        Logic:
        - Check if last 5-10 candles show consecutive lower-lows
        - Check if price is actively falling (negative slope)
        - If falling knife detected → DEFER (not block)
        
        Returns: (passed, reason, should_defer)
        - passed=True: Not a falling knife, proceed
        - passed=False, should_defer=True: Falling knife, DEFER for later
        - passed=False, should_defer=False: Hard block (shouldn't happen here)
        """
        token_name = token_data.get('name', 'Unknown')

        # Reset per-cycle flag so stale borderline penalty never carries into later evaluations
        token_data['fk_borderline_penalty'] = 0

        if not self.config.get('enable_falling_knife_gate', True):
            return True, "", False
        
        if not candle_data or len(candle_data) < 10:
            logger.debug(f"   ⚠️ Falling Knife Gate [{token_name}]: Insufficient candle data, PASS")
            return True, "", False
        
        try:
            # Get the last 10 candles for analysis
            recent_candles = candle_data[-10:]
            
            # Extract lows and closes
            lows = [float(c.get('low', 0) or c.get('close', 0)) for c in recent_candles if c]
            closes = [float(c.get('close', 0)) for c in recent_candles if c]
            
            if len(lows) < 5 or len(closes) < 5:
                return True, "", False
            
            # Check for consecutive lower-lows
            # A lower-low occurs when current low < previous low
            lower_low_count = 0
            for i in range(1, len(lows)):
                if lows[i] > 0 and lows[i-1] > 0 and lows[i] < lows[i-1] * 0.99:  # 1% tolerance
                    lower_low_count += 1
            
            # Check if price is actively falling (last 5 candles)
            last_5_closes = closes[-5:]
            if len(last_5_closes) >= 5:
                price_change_pct = ((last_5_closes[-1] - last_5_closes[0]) / last_5_closes[0]) * 100 if last_5_closes[0] > 0 else 0
            else:
                price_change_pct = 0
            
            # Calculate slope (negative = falling)
            is_falling_fast = price_change_pct < -5  # Falling more than 5% in last 5 candles
            
            # Check if we have a higher-low forming (bullish sign)
            has_higher_low = False
            for i in range(len(lows) - 3, len(lows) - 1):
                if i > 0 and lows[i] > lows[i-1] * 1.01:  # Higher low with 1% tolerance
                    has_higher_low = True
                    break
            
            # Store analysis data for logging
            token_data['falling_knife_analysis'] = {
                'lower_low_count': lower_low_count,
                'price_change_5min_pct': price_change_pct,
                'is_falling_fast': is_falling_fast,
                'has_higher_low': has_higher_low
            }
            
            # 🆕 Task #12: YOUNG TOKEN DOWNTREND — unconditional Stage 3 REAL-FLAG defer.
            # This check runs BEFORE the shakeout exemption and before lower-low counting.
            # If a token is < 2 hours old AND showing a clear dump (>15% 1h decline AND
            # >20% below session high), it is treated as a falling knife unconditionally,
            # bypassing ALL exemption logic. This directly prevents Floki-style (-35.6%)
            # misclassified support-bounce entries where minor dead-cat bounces created
            # apparent HL structure within a clear sustained downtrend from launch ATH.
            _age_hours_fk = float(token_data.get('age_hours', 24) or 24)
            # Use the same priceChange lookup pattern as the rest of entry_gates.py:
            # priceChange lives directly on token_data (or chart_data), not in a nested 'price_data' key.
            _pdata_src_fk = token_data if token_data.get('priceChange') else token_data
            _h1_change_fk = float(
                (_pdata_src_fk.get('priceChange', {}) or {}).get('h1', 0) or 0
            )
            # Session high from ALL available candles (not just the last 10 used for pattern analysis)
            _all_closes_fk = [float(c.get('close', 0)) for c in candle_data if c] if candle_data else []
            _session_high_fk = max(_all_closes_fk) if _all_closes_fk else 0
            _current_close_fk = closes[-1] if closes else 0
            _pct_from_high_fk = (
                (_current_close_fk - _session_high_fk) / _session_high_fk * 100
            ) if _session_high_fk > 0 else 0

            if _age_hours_fk < 2 and _h1_change_fk < -15 and _pct_from_high_fk < -20:
                reason = (
                    f"FALLING_KNIFE_YOUNG_DUMP: age={_age_hours_fk:.1f}h, "
                    f"1h={_h1_change_fk:.0f}%, {_pct_from_high_fk:.0f}% from session high "
                    f"— young token in sustained dump, shakeout exemption bypassed"
                )
                logger.warning(
                    f"   🚨 [FALLING_KNIFE_GATE | YOUNG_DUMP_UNCONDITIONAL] {token_name}: "
                    f"age={_age_hours_fk:.1f}h, 1h={_h1_change_fk:.0f}%, "
                    f"from_session_high={_pct_from_high_fk:.0f}% → DEFER (unconditional)"
                )
                token_data['falling_knife_detected'] = True
                return False, reason, True  # DEFER — unconditional, no exemption check

            # 🆕 Task #12: TIGHTENED SHAKEOUT EXEMPTION — rising HL series required.
            # Task #9 used 2+ any higher-lows anywhere in 10 candles. That was too
            # permissive: a falling-knife token with minor dead-cat bounces (2 upward wicks)
            # would pass. New requirements:
            #   1. 3+ higher-lows (up from 2)
            #   2. Each successive HL must be higher than the previous (genuinely rising)
            #   3. Current price above the HL floor within 3% tolerance
            hl_count = 0
            hl_prices = []
            for i in range(1, len(lows)):
                if lows[i] > 0 and lows[i-1] > 0 and lows[i] > lows[i-1] * 1.01:
                    hl_count += 1
                    hl_prices.append(lows[i])

            in_shakeout_retest = False
            if hl_count >= 3 and hl_prices:
                # Verify HL series is genuinely rising (monotonically increasing)
                is_rising_hl_series = all(
                    hl_prices[j] >= hl_prices[j-1] * 1.005  # each HL at least 0.5% above previous
                    for j in range(1, len(hl_prices))
                )
                if is_rising_hl_series:
                    hl_floor = min(hl_prices)
                    current_close = closes[-1] if closes else 0
                    if current_close > 0 and current_close >= hl_floor * 0.97:
                        in_shakeout_retest = True
                        logger.info(
                            f"   📐 [FALLING_KNIFE_GATE] {token_name}: Rising HL structure "
                            f"({hl_count} HLs, floor={hl_floor:.6f}), close={current_close:.6f} "
                            f"→ SHAKEOUT/RETEST exemption (genuine rising HL series)"
                        )
                else:
                    logger.info(
                        f"   ⚠️ [FALLING_KNIFE_GATE] {token_name}: {hl_count} HLs found but NOT "
                        f"rising series (random bounces in downtrend) → exemption denied"
                    )

            # 🆕 Task #12: STAGE-AWARE FAST-DROP THRESHOLD.
            # Tokens in Accumulation or Shakeout lifecycle stages naturally pull back during
            # consolidation. Using -5% for these stages causes excessive false positives.
            # Apply a more permissive -8% threshold only for these specific stages.
            # All other stages (Pre-Breakout, Breakout, Distribution) keep the strict -5%.
            _token_stage_fk = str(token_data.get('token_stage', '') or '').lower()
            if _token_stage_fk in ('accumulation', 'shakeout'):
                fast_drop_threshold = -8.0  # More permissive for healthy consolidation dips
            else:
                fast_drop_threshold = self.config.get('falling_knife_fast_drop_threshold_pct', -5.0)
            falling_knife_threshold = self.config.get('falling_knife_lower_low_threshold', 3)

            # SPEC: DEFER if 3+ lower-lows AND drop exceeds stage-aware threshold
            # (HL rising series = shakeout exemption, unless young-token override fires)
            # 🔧 Task #20: Distinguish STRONG FK (lower_low_count ≥ 4 AND is_falling_fast)
            # from BORDERLINE FK (lower_low_count == threshold OR has_higher_low) and
            # apply only a -12pt penalty for borderline cases rather than a full DEFER.
            if lower_low_count >= falling_knife_threshold and price_change_pct < fast_drop_threshold:
                if in_shakeout_retest:
                    logger.info(
                        f"   ✅ [FALLING_KNIFE_GATE | HL_EXEMPT] {token_name}: "
                        f"{lower_low_count} lower-lows / {price_change_pct:.1f}% drop BUT "
                        f"{hl_count} rising HLs → shakeout retest, not a falling knife"
                    )
                elif lower_low_count == falling_knife_threshold or has_higher_low:
                    # BORDERLINE: not yet a confirmed strong downtrend — penalty only
                    token_data['fk_borderline_penalty'] = 12
                    token_data['falling_knife_detected'] = False
                    logger.info(
                        f"   ⚠️ [FALLING_KNIFE_GATE | BORDERLINE_PENALTY] {token_name}: "
                        f"lower_lows={lower_low_count} (min={falling_knife_threshold}), "
                        f"has_higher_low={has_higher_low} → -12pt penalty (no defer)"
                    )
                else:
                    # STRONG: lower_low_count ≥ 4 AND is_falling_fast — full DEFER
                    reason = (
                        f"FALLING_KNIFE_DEFER: {lower_low_count} lower-lows, "
                        f"falling {price_change_pct:.1f}% (stage={_token_stage_fk or 'unknown'}, "
                        f"threshold={fast_drop_threshold}%, HLs={hl_count}) - "
                        f"waiting for bullish structure"
                    )
                    logger.warning(f"   🔪 [FALLING_KNIFE_GATE | DEFER] {token_name}: {reason}")
                    token_data['falling_knife_detected'] = True
                    return False, reason, True  # DEFER (not hard block)

            # Emergency fast-drop check — REQUIRES 3+ lower-lows (Task #9 rev2).
            # HL rising-series exemption also applies here.
            # 🔧 Task #20: Borderline (lower_low_count == threshold OR has_higher_low) → penalty
            if price_change_pct < -10 and lower_low_count >= falling_knife_threshold and not in_shakeout_retest:
                if lower_low_count == falling_knife_threshold or has_higher_low:
                    token_data['fk_borderline_penalty'] = 12
                    token_data['falling_knife_detected'] = False
                    logger.info(
                        f"   ⚠️ [FALLING_KNIFE_GATE | FAST_DROP_BORDERLINE] {token_name}: "
                        f"lower_lows={lower_low_count}, drop={price_change_pct:.1f}%, "
                        f"has_higher_low={has_higher_low} → -12pt penalty (no defer)"
                    )
                else:
                    reason = (
                        f"FALLING_KNIFE_FAST_DROP: Price falling {price_change_pct:.1f}% "
                        f"with {lower_low_count} lower-lows — waiting for stabilization"
                    )
                    logger.warning(f"   🔪 [FALLING_KNIFE_GATE | DEFER] {token_name}: {reason}")
                    token_data['falling_knife_detected'] = True
                    return False, reason, True  # DEFER (not hard block)
            
            # PASSED - no falling knife detected
            logger.info(f"   ✅ [FALLING_KNIFE_GATE | PASS] {token_name}: Lower-lows={lower_low_count}, change={price_change_pct:+.1f}%, HL={has_higher_low}")
            token_data['falling_knife_detected'] = False
            return True, "", False
            
        except Exception as e:
            logger.error(f"   ❌ Falling Knife gate error: {e}")
            return True, "", False  # Fail-open (don't block on error)
    
    def _check_post_pump_dump(
        self,
        token_data: Dict[str, Any],
        chart_data: Optional[Dict[str, Any]] = None
    ) -> Tuple[bool, str, bool]:
        """
        Mar 2026 (LUFFY/brainrot fix): POST-PUMP DUMP DETECTION — DEFER gate.

        Root cause: The PURE_PUMP gate was treating the dump phase after a big pump
        as a "healthy pullback" (because h6 < -10 sets has_pullback=True) and passing
        entries into the ongoing dump. e.g. LUFFY (24h +563%, 6h -28.69%) entered;
        brainrot (24h +490%, 6h -28.48%) entered.

        A post-pump dump is NOT a healthy pullback. The primary move is over.
        The bot must wait for a new base to form before re-entering.

        Conditions (ALL must be met to DEFER):
          1. 24h change > 200%   — a major pump already happened in this lifecycle
          2. h1 < -3% OR h6 < -8% — price is currently declining from that peak
          3. peak_distance > 15%  — confirmed: the peak has passed, dump is underway

        Returns: (passed, reason, should_defer)
          passed=True  → not a post-pump dump, proceed normally
          passed=False → post-pump dump detected, DEFER
        """
        token_name = token_data.get('name', 'Unknown')

        try:
            price_data = token_data if token_data.get('priceChange') else (chart_data or token_data)

            h1_change  = float(price_data.get('priceChange', {}).get('h1',  0) or 0)
            h6_change  = float(price_data.get('priceChange', {}).get('h6',  0) or 0)
            h24_change = float(price_data.get('priceChange', {}).get('h24', 0) or 0)

            # 1. Must have had a significant prior pump (24h > 200%)
            if h24_change <= 200:
                return True, "", False

            # 2. Must currently be declining (not still pumping)
            is_declining = h1_change < -3 or h6_change < -8
            if not is_declining:
                return True, "", False

            # 3. Price must be meaningfully below the recent peak (confirms dump, not minor dip)
            peak_distance = float(
                (chart_data.get('peak_distance_pct', 0) if chart_data else 0)
                or token_data.get('peak_distance_pct', 0)
                or 0
            )
            if peak_distance < 15:
                return True, "", False

            # All conditions met — post-pump dump confirmed
            short_term = f"1h: {h1_change:+.1f}%" if h1_change < -3 else f"6h: {h6_change:+.1f}%"
            reason = (
                f"POST_PUMP_DUMP: Token ran +{h24_change:.0f}% in 24h, "
                f"now dumping ({short_term}), {peak_distance:.0f}% below recent peak — "
                f"pump phase over, wait for new base to form"
            )
            return False, reason, True

        except Exception as e:
            logger.error(f"   ❌ Post-pump dump gate error for {token_name}: {e}")
            return True, "", False

    def _check_descending_channel(
        self,
        candle_data: Optional[List[Dict[str, Any]]],
        token_data: Dict[str, Any]
    ) -> Tuple[bool, str, bool]:
        """
        Mar 2026 (LOBSTER fix): DESCENDING CHANNEL DETECTION — DEFER gate.

        Detects tokens in a confirmed descending channel (lower highs + lower lows across
        the last 8 candles). A bearish channel at entry means we're fighting the trend.
        These should be deferred until a structural reversal is confirmed.

        This is distinct from _check_falling_knife (which only checks lower lows + speed).
        This gate requires BOTH lower highs AND lower lows to confirm a channel.

        Returns: (passed, reason, should_defer)
          passed=True  → not in a descending channel, proceed
          passed=False → descending channel detected, DEFER
        """
        token_name = token_data.get('name', 'Unknown')

        if not candle_data or len(candle_data) < 8:
            return True, "", False

        try:
            recent = candle_data[-8:]
            highs = [float(c.get('high', 0) or c.get('close', 0)) for c in recent if c]
            lows = [float(c.get('low', 0) or c.get('close', 0)) for c in recent if c]

            if len(highs) < 8 or len(lows) < 8:
                return True, "", False

            # Count declining highs: how many consecutive pairs have h[i] < h[i-1] * 0.99
            declining_highs = sum(
                1 for i in range(1, len(highs))
                if highs[i] > 0 and highs[i-1] > 0 and highs[i] < highs[i-1] * 0.99
            )
            # Count declining lows: how many consecutive pairs have l[i] < l[i-1] * 0.99
            declining_lows = sum(
                1 for i in range(1, len(lows))
                if lows[i] > 0 and lows[i-1] > 0 and lows[i] < lows[i-1] * 0.99
            )

            # Require ≥5 of 7 pairs showing decline on BOTH highs and lows
            is_descending_channel = declining_highs >= 5 and declining_lows >= 5

            if not is_descending_channel:
                return True, "", False

            # Exception: if current price has already broken ABOVE the last swing high,
            # this is a breakout — do NOT defer
            current_price = float(token_data.get('current_price', 0) or token_data.get('price', 0) or 0)
            last_high = highs[-1]
            prev_high = highs[-2] if len(highs) >= 2 else last_high
            if current_price > 0 and current_price > prev_high * 1.02:
                logger.info(
                    f"   ✅ [DESCENDING_CHANNEL | BREAKOUT] {token_name}: price {current_price:.6f} > "
                    f"prev_high {prev_high:.6f} — breakout confirmed, skip channel defer"
                )
                return True, "", False

            reason = (
                f"DESCENDING_CHANNEL_DEFER: {declining_highs}/7 declining highs + "
                f"{declining_lows}/7 declining lows — lower highs & lower lows confirmed. "
                f"Wait for structural reversal before entry."
            )
            logger.warning(f"   📉 [DESCENDING_CHANNEL | DEFER] {token_name}: {reason}")
            token_data['descending_channel_detected'] = True
            return False, reason, True  # DEFER (not hard block)

        except Exception as e:
            logger.debug(f"Descending channel gate error [{token_name}]: {e}")
            return True, "", False  # Fail-open

    def _check_trend_context_gates(
        self,
        candle_data: Optional[List[Dict[str, Any]]],
        token_data: Dict[str, Any],
        chart_data: Optional[Dict[str, Any]] = None
    ) -> List[Tuple[bool, str, bool]]:
        """
        Task #7 (Mar 2026): Comprehensive Trend Context & Structure Gates.

        5 pre-pipeline gates to block entries in wrong market context:
          A. Global HH/HL Trend Score    — weighted net-bearish score < -2 → DEFER
          B. Broken Bullish Structure    — prior uptrend broken, no reclaim in 5-10 candles → DEFER
          C. ATH-Distance Dump/Bleed     — >40% below window ATH, >20 candles ago, no HH → DEFER
          D. Blow-Off Top Enhanced       — 3-candle spike >30% + sell volume >15% MC + lower high → DEFER
          E. Range/Chop Zone Detection   — 3+ equal highs within 3%, 3+ equal lows within 3% → DEFER

        Root-cause failures addressed:
          - Dislike  (-3.8%): bleeding from $300K ATH, dominant bearish TL → Gate A / C
          - Afroman  (-5.1%): fake flat-base on declining structure → Gate A / B
          - Giga Maxxing (-6.9%): choppy multi-equal-high resistance range → Gate E
          - GrokTrader (-50.5%): entered at top of a volume spike → Gate D

        Returns: List of (passed, reason, should_defer) — first failure only.
        All gates fail-open on exception.
        """
        token_name  = token_data.get('name', 'Unknown')
        token_stage = str(
            token_data.get('token_stage') or
            token_data.get('stage') or
            token_data.get('lifecycle_stage') or ''
        ).lower()

        if not candle_data or len(candle_data) < 8:
            return []

        def _extract(src):
            """Extract (highs, lows, closes, volumes, n) from a candle list, filtered."""
            h  = [float(c.get('high',   0) or c.get('close', 0) or 0) for c in src if c]
            l  = [float(c.get('low',    0) or c.get('close', 0) or 0) for c in src if c]
            cl = [float(c.get('close',  0) or 0) for c in src if c]
            v  = [float(c.get('volume', 0) or 0) for c in src if c]
            h  = [x for x in h  if x > 0]
            l  = [x for x in l  if x > 0]
            cl = [x for x in cl if x > 0]
            v  = [x for x in v  if x >= 0]
            nn = min(len(h), len(l), len(cl))
            return h[:nn], l[:nn], cl[:nn], (v[:nn] if len(v) >= nn else v), nn

        try:
            # ── Primary 20-candle window (Gates A, D, E) ─────────────────────
            highs, lows, closes, volumes, n = _extract(candle_data[-20:])
            if n < 8:
                return []

            # ── Weighted HH/HL/LH/LL trend score (1% tolerance, spec formula) ──
            hh_count = sum(1 for i in range(1, n) if highs[i]  > highs[i-1] * 1.01)
            hl_count = sum(1 for i in range(1, n) if lows[i]   > lows[i-1]  * 1.01)
            lh_count = sum(1 for i in range(1, n) if highs[i]  < highs[i-1] * 0.99)
            ll_count = sum(1 for i in range(1, n) if lows[i]   < lows[i-1]  * 0.99)
            # Spec: trend_score = (HH*2 + HL*2) - (LH*2 + LL*2)
            trend_score = (hh_count + hl_count) * 2 - (lh_count + ll_count) * 2

            # ================================================================
            # GATE A: Global HH/HL Weighted Trend Score
            # Spec threshold: trend_score < -2 → DEFER
            # Exempt: shakeout / accumulation / pre_breakout_pressure stages
            #   (these legitimately show LL during base-building and must not block)
            # ================================================================
            _EXEMPT_STAGES = {'shakeout', 'accumulation', 'pre_breakout_pressure'}
            _stage_exempt  = any(s in token_stage for s in _EXEMPT_STAGES)

            if n >= 12 and not _stage_exempt:
                if trend_score < -2:
                    reason = (
                        f"BEARISH_TREND_STRUCTURE: weighted trend_score={trend_score} over "
                        f"last {n} candles (HH={hh_count}, HL={hl_count} vs "
                        f"LH={lh_count}, LL={ll_count}) — net-bearish structure. "
                        f"Await HH+HL reversal before entry."
                    )
                    logger.warning(f"   📉 [TREND_SCORE | DEFER] {token_name}: {reason}")
                    token_data['trend_score_detected'] = True
                    token_data['trend_score_value']    = trend_score
                    return [(False, reason, True)]

            # ================================================================
            # GATE B: Broken Bullish Structure — No-Reclaim Window (30 candles)
            # Spec: bullish TL over ~first 18 candles (2+ HH confirmed), then
            # trendline breaks (close stays >12% below peak for 3+ candles),
            # no reclaim in next 5-10 candles → DEFER.
            # Uses a 30-candle window so the early/post-break split is adequate
            # (spec: ~30 candles on a 5-min chart = last ~2.5h of context).
            # ================================================================
            b_highs, b_lows, b_closes, _, nb = _extract(candle_data[-30:])
            if nb >= 20:
                b_split       = nb * 3 // 5          # first ~60% = early bullish structure
                b_early_highs = b_highs[:b_split]
                b_early_lows  = b_lows[:b_split]
                b_recent_cl   = b_closes[b_split:]   # last ~40% = post-break observation

                b_early_hh = sum(
                    1 for i in range(1, len(b_early_highs))
                    if b_early_highs[i] > b_early_highs[i-1] * 1.01
                )
                b_early_hl = sum(
                    1 for i in range(1, len(b_early_lows))
                    if b_early_lows[i] > b_early_lows[i-1] * 1.01
                )
                b_early_peak = max(b_early_highs) if b_early_highs else 0

                if (b_early_hh >= 2 or b_early_hl >= 2) and b_early_peak > 0:
                    break_level = b_early_peak * 0.88  # 12% below peak = broken trendline

                    # Find the first candle in the post-break window below break_level
                    break_idx = None
                    for i, c in enumerate(b_recent_cl):
                        if c < break_level:
                            break_idx = i
                            break

                    if break_idx is not None:
                        # Count consecutive candles below break_level (≥3 confirms break)
                        below_streak = 0
                        for c in b_recent_cl[break_idx:]:
                            if c < break_level:
                                below_streak += 1
                            else:
                                break

                        if below_streak >= 3:
                            # 5-10 candle reclaim window: did price recover above break_level?
                            post_break = b_recent_cl[break_idx: break_idx + 10]
                            reclaimed  = any(c >= break_level for c in post_break[1:])

                            if not reclaimed:
                                pct_below = (
                                    (b_early_peak - b_recent_cl[-1]) / b_early_peak * 100
                                    if b_recent_cl else 0
                                )
                                reason = (
                                    f"BROKEN_BULLISH_STRUCTURE: bullish TL peaked at "
                                    f"{b_early_peak:.8f}, closed below break-level "
                                    f"{break_level:.8f} for {below_streak} consecutive "
                                    f"candles with no reclaim in {len(post_break)}-candle "
                                    f"window ({pct_below:.0f}% below peak) — uptrend broken."
                                )
                                logger.warning(
                                    f"   🏚️ [BROKEN_STRUCTURE | DEFER] {token_name}: {reason}"
                                )
                                token_data['broken_structure_detected'] = True
                                return [(False, reason, True)]

            # ================================================================
            # GATE C: ATH-Distance Dump/Bleed Block (50-candle window)
            # Spec: >40% below window ATH AND ATH occurred >20 candles ago AND
            # no Higher High formed post-ATH → DEFER.
            # Uses a 50-candle window so candles_since_ath > 20 triggers naturally
            # from candle data alone without relying solely on chart_data override.
            # ================================================================
            c_highs, _, c_closes, _, nc = _extract(candle_data[-50:])
            if nc >= 10:
                c_ath       = max(c_highs)
                c_ath_idx   = c_highs.index(c_ath)
                c_since_ath = nc - 1 - c_ath_idx
                c_cur       = c_closes[-1] if c_closes else 0
                c_dist      = (
                    (c_ath - c_cur) / c_ath * 100
                    if c_ath > 0 and c_cur > 0 else 0
                )

                # chart_data peak_distance augments if larger
                chart_peak_dist = float(
                    (chart_data.get('peak_distance_pct', 0) if chart_data else 0)
                    or token_data.get('peak_distance_pct', 0)
                    or 0
                )
                if chart_peak_dist > c_dist:
                    c_dist      = chart_peak_dist
                    c_since_ath = max(c_since_ath, 21)  # confirm >20

                # "no HH": none of the post-ATH candles reached within 5% of the ATH
                post_ath   = c_highs[c_ath_idx + 1:] if c_ath_idx < nc - 1 else []
                has_hh_ath = any(h >= c_ath * 0.95 for h in post_ath)

                if c_dist > 40 and c_since_ath > 20 and not has_hh_ath:
                    reason = (
                        f"ATH_DISTANCE_DUMP: token is {c_dist:.0f}% below its "
                        f"{c_since_ath}-candle-ago peak ({c_ath:.8f}), no recovery HH "
                        f"formed — bleed-out confirmed. Await new base + HH."
                    )
                    logger.warning(f"   🩸 [ATH_DUMP_BLEED | DEFER] {token_name}: {reason}")
                    token_data['ath_distance_dump_detected'] = True
                    return [(False, reason, True)]

            # ================================================================
            # GATE D: Blow-Off Top — 3-Candle Spike + Sell Dominance + Lower High
            # Spec: max 3-candle gain >30% AND sell-side volume >15% MC AND
            # net selling confirmed AND immediate lower high AND price off spike.
            # Net-selling: explicit sell_volume > buy_volume; or red-candle proxy.
            # ================================================================
            market_cap = float(token_data.get('market_cap', 0) or 0)
            if n >= 6 and market_cap > 0:
                # Sliding 3-candle gain over last 6 candles
                gain_3c, spike_peak_3c = 0.0, 0.0
                for _si in range(max(0, n - 6), n - 2):
                    if closes[_si] > 0:
                        _wp = max(highs[_si + 1: _si + 4]) if _si + 4 <= n else max(highs[_si + 1:])
                        _g  = (_wp - closes[_si]) / closes[_si] * 100
                        if _g > gain_3c:
                            gain_3c, spike_peak_3c = _g, _wp

                lower_high = highs[-1] < spike_peak_3c * 0.98 and spike_peak_3c > 0

                vol_5m = float(token_data.get('volume_5m', 0) or 0)
                if vol_5m == 0 and volumes:
                    vol_5m = volumes[-1]
                vol_pct_of_mc = (vol_5m / market_cap * 100) if market_cap > 0 else 0

                cur_d = closes[-1] if closes else 0
                price_off_spike = cur_d > 0 and spike_peak_3c > 0 and cur_d < spike_peak_3c * 0.95

                # Net-selling: explicit sell > buy volume, or red-candle proxy
                buy_vol  = float(token_data.get('buy_volume',  0) or 0)
                sell_vol = float(token_data.get('sell_volume', 0) or 0)
                if buy_vol > 0 or sell_vol > 0:
                    net_selling = sell_vol > buy_vol
                else:
                    net_selling = (
                        sum(1 for h, c in zip(highs[-3:], closes[-3:]) if c < h * 0.97) >= 2
                    )

                _has_higher_lows = False
                _hl_count_10 = 0
                if len(lows) >= 4:
                    _check_lows = lows[-min(10, len(lows)):]
                    _hl_count_10 = sum(1 for j in range(1, len(_check_lows)) if _check_lows[j] > _check_lows[j-1] * 1.005)
                    _has_higher_lows = _hl_count_10 >= 3

                _price_holds_spike = cur_d > 0 and spike_peak_3c > 0 and cur_d >= spike_peak_3c * 0.70

                if (gain_3c > 30 and lower_high and vol_pct_of_mc > 15
                        and price_off_spike and net_selling
                        and not _has_higher_lows and not _price_holds_spike):
                    net_label = 'explicit' if (buy_vol + sell_vol > 0) else 'proxy'
                    reason = (
                        f"BLOW_OFF_TOP: max 3-candle spike +{gain_3c:.0f}% "
                        f"(peak {spike_peak_3c:.8f}), vol={vol_pct_of_mc:.0f}% of MC "
                        f"(sell exhaustion), lower high at {highs[-1]:.8f}, "
                        f"net_selling={net_label}, "
                        f"price {((cur_d/spike_peak_3c)-1)*100:.0f}% off spike — "
                        f"blow-off distribution in progress."
                    )
                    logger.warning(f"   💥 [BLOW_OFF_TOP | DEFER] {token_name}: {reason}")
                    token_data['blow_off_top_enhanced_detected'] = True
                    return [(False, reason, True)]
                elif (gain_3c > 30 and lower_high and vol_pct_of_mc > 15
                        and price_off_spike and net_selling):
                    if _has_higher_lows:
                        reason = (
                            f"BLOW_OFF_HL_DEFER: spike +{gain_3c:.0f}% but "
                            f"{_hl_count_10} higher lows in last 10 candles — "
                            f"3-min defer with -10pt penalty instead of block"
                        )
                        logger.info(
                            f"   ⚠️ [BLOW_OFF_HL_DEFER] {token_name}: {reason}"
                        )
                        token_data['blow_off_hl_penalty'] = 10
                        return [(False, reason, True)]
                    else:
                        _exempt = 'price_holds_70pct'
                        logger.info(
                            f"   ✅ [BLOW_OFF_EXEMPT] {token_name}: spike +{gain_3c:.0f}% but {_exempt} detected — not a blow-off"
                        )

            # ================================================================
            # GATE E: Range / Chop Zone Detection (3% equality clusters, 15 candles)
            # Spec: 3+ highs within 3% of resistance AND 3+ lows within 3% of
            # support AND no HH/HL progression (trend_score ∈ [-2, 2]) → DEFER.
            # ================================================================
            if n >= 12:
                chop_w  = min(15, n)
                ch      = highs[-chop_w:]
                cl_     = lows[-chop_w:]
                h_ref   = max(ch)
                l_ref   = min(cl_)
                eq_h    = sum(1 for h in ch  if h >= h_ref * 0.97)
                eq_l    = sum(1 for l in cl_ if l <= l_ref * 1.03)
                is_chop = eq_h >= 3 and eq_l >= 3 and -2 <= trend_score <= 2
                bk_out  = (closes[-1] if closes else 0) > h_ref * 1.015

                if is_chop and not bk_out:
                    reason = (
                        f"RANGE_CHOP_ZONE: {eq_h} highs within 3% of {h_ref:.8f}, "
                        f"{eq_l} lows within 3% of {l_ref:.8f}, "
                        f"trend_score={trend_score} — horizontal chop. "
                        f"Await confirmed breakout above {h_ref:.8f}."
                    )
                    logger.warning(f"   ↔️ [RANGE_CHOP | DEFER] {token_name}: {reason}")
                    token_data['range_chop_detected'] = True
                    return [(False, reason, True)]

        except Exception as e:
            logger.debug(f"   Trend context gates error [{token_name}]: {e}")

        return []  # All gates passed

    def _check_lifetime_pnd(
        self,
        token_address: Optional[str],
        token_data: Dict[str, Any]
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """
        🔥 GATE 0.1: LIFETIME P&D GATE (Jan 20, 2026) - CRITICAL EMERGENCY FIX
        
        Checks the ENTIRE token lifetime for any 180%+ pump followed by 60%+ dump.
        This catches repeat pump-and-dump tokens that slip through recent-only checks.
        
        Problem: ragebait, ai67x, TRUMP, SR all had P&D cycles in their history
        that happened BEFORE the 4-hour lookback window of the regular P&D gate.
        
        Solution: Use 1h candles from DexPaprika (366 candles = ~15 days) to scan
        full token history for the P&D pattern. Uses sync requests to avoid async issues.
        
        Returns: (passed, reason, data_dict)
        """
        result_data = {
            'checked': False,
            'lifetime_pump_pct': 0.0,
            'lifetime_dump_pct': 0.0,
            'had_lifetime_pnd': False,
            'peak_time': None,
            'error': None
        }
        
        if not self.config.get('enable_lifetime_pnd_gate', True):
            return True, "", result_data
        
        token_name = token_data.get('name', 'Unknown')
        token_age_minutes = token_data.get('token_age_minutes', 0) or 0
        min_age = self.config.get('lifetime_pnd_min_age_minutes', 30)
        
        if token_age_minutes < min_age:
            logger.info(f"   ✅ Lifetime P&D Gate [{token_name}]: Token too new ({token_age_minutes:.0f}min < {min_age}min), PASS")
            return True, "", result_data
        
        if not token_address:
            reason = "LIFETIME_PND_NO_ADDRESS: No token address provided - BLOCKED for safety"
            logger.warning(f"   🚫 Lifetime P&D Gate [{token_name}]: {reason}")
            result_data['error'] = 'no_address'
            return False, reason, result_data
        
        if not REQUESTS_AVAILABLE:
            logger.warning(f"   ⚠️ Lifetime P&D Gate [{token_name}]: requests module unavailable, skipping (PASS)")
            return True, "", result_data
        
        try:
            pool_url = f"https://api.dexpaprika.com/networks/solana/tokens/{token_address}/pools"
            pool_resp = requests.get(pool_url, params={"limit": 5, "orderBy": "volume_usd"}, timeout=15)
            
            if pool_resp.status_code != 200:
                # 🔧 Jan 21, 2026: FAIL-CLOSED for older tokens with API errors
                # FLOW slipped through because API failed - can't verify = can't trust
                if token_age_minutes > min_age:
                    logger.warning(f"   🛑 Lifetime P&D Gate [{token_name}]: API pool error (status {pool_resp.status_code}) for established token ({token_age_minutes:.0f}min) - BLOCKING with SIZE_DOWN")
                    result_data['error'] = f'api_pool_error_{pool_resp.status_code}'
                    result_data['api_data_missing'] = True
                    token_data['ignition_size_penalty'] = True  # Reduce position size
                    return False, f"LIFETIME_PND_API_FAIL_CLOSED: Pool API error for token >30min - blocking for safety", result_data
                else:
                    logger.debug(f"   ⚠️ Lifetime P&D Gate [{token_name}]: No pool found (new token), PASS")
                    return True, "", result_data
            
            pools_data = pool_resp.json()
            pools = pools_data.get('pools', []) if isinstance(pools_data, dict) else pools_data
            if not pools or len(pools) == 0:
                logger.debug(f"   ⚠️ Lifetime P&D Gate [{token_name}]: Empty pools, skipping (PASS)")
                return True, "", result_data
            
            pool_address = pools[0].get('id') or pools[0].get('address')
            if not pool_address:
                return True, "", result_data
            
            start_time = datetime.utcnow() - timedelta(hours=366)
            end_time = datetime.utcnow()
            
            ohlcv_url = f"https://api.dexpaprika.com/networks/solana/pools/{pool_address}/ohlcv"
            ohlcv_resp = requests.get(ohlcv_url, params={
                "start": int(start_time.timestamp()),
                "end": int(end_time.timestamp()),
                "interval": "1h",
                "limit": 366
            }, timeout=20)
            
            if ohlcv_resp.status_code != 200:
                # 🔧 Jan 21, 2026: FAIL-CLOSED for older tokens with API errors
                if token_age_minutes > min_age:
                    logger.warning(f"   🛑 Lifetime P&D Gate [{token_name}]: OHLCV API error (status {ohlcv_resp.status_code}) for established token ({token_age_minutes:.0f}min) - BLOCKING with SIZE_DOWN")
                    result_data['error'] = f'api_ohlcv_error_{ohlcv_resp.status_code}'
                    result_data['api_data_missing'] = True
                    token_data['ignition_size_penalty'] = True
                    return False, f"LIFETIME_PND_API_FAIL_CLOSED: OHLCV API error for token >30min - blocking for safety", result_data
                else:
                    logger.debug(f"   ⚠️ Lifetime P&D Gate [{token_name}]: OHLCV fetch failed (new token), PASS")
                    return True, "", result_data
            
            raw_candles = ohlcv_resp.json()
            if not raw_candles or not isinstance(raw_candles, list) or len(raw_candles) < 5:
                logger.info(f"   ✅ Lifetime P&D Gate [{token_name}]: Insufficient hourly data ({len(raw_candles) if raw_candles else 0} candles), PASS")
                return True, "", result_data
            
            result_data['checked'] = True
            result_data['candle_count'] = len(raw_candles)
            
            prices = []
            highs = []
            timestamps = []
            for c in raw_candles:
                try:
                    close_val = float(c.get('close', 0) or 0)
                    high_val = float(c.get('high', 0) or 0)
                    ts = c.get('time_open') or c.get('timestamp') or ''
                    if close_val > 0:
                        prices.append(close_val)
                        highs.append(high_val if high_val > 0 else close_val)
                        timestamps.append(str(ts))
                except (ValueError, TypeError):
                    continue
            
            if not prices or len(prices) < 5:
                return True, "", result_data
            
            pump_threshold = self.config.get('lifetime_pnd_pump_threshold_pct', 180.0)
            dump_threshold_pct = abs(self.config.get('lifetime_pnd_dump_threshold_pct', -60.0))
            
            found_pnd = False
            best_pump_pct = 0.0
            best_dump_pct = 0.0
            peak_time = None
            peak_idx = 0
            
            for i in range(len(prices)):
                rolling_min = min(prices[:i+1]) if i > 0 else prices[0]
                current_high = highs[i]
                
                if rolling_min <= 0:
                    continue
                    
                pump_pct = ((current_high - rolling_min) / rolling_min) * 100
                
                if pump_pct >= pump_threshold:
                    if i < len(prices) - 3:
                        post_peak_prices = prices[i+1:]
                        if post_peak_prices:
                            lowest_after_peak = min(post_peak_prices)
                            dump_pct = ((lowest_after_peak - current_high) / current_high) * 100
                            
                            if dump_pct <= -dump_threshold_pct:
                                if pump_pct > best_pump_pct:
                                    best_pump_pct = pump_pct
                                    best_dump_pct = dump_pct
                                    peak_idx = i
                                    peak_time = timestamps[i] if i < len(timestamps) else None
                                    found_pnd = True
            
            result_data['lifetime_pump_pct'] = best_pump_pct
            result_data['lifetime_dump_pct'] = best_dump_pct
            result_data['peak_idx'] = peak_idx
            result_data['peak_time'] = peak_time
            result_data['candles_since_peak'] = len(prices) - peak_idx - 1 if peak_idx > 0 else 0
            result_data['had_lifetime_pnd'] = found_pnd
            
            logger.info(f"   🔍 [LIFETIME_PND_CHECK] {token_name}: pump_pct={best_pump_pct:+.0f}%, dump_pct={best_dump_pct:+.0f}%, peak_time={peak_time}, pattern_found={found_pnd}")
            
            if found_pnd:
                _lpnd_structure = int(token_data.get('structure_score', 0) or token_data.get('pressure_score', 0) or 0)
                _lpnd_pattern_conf = int(token_data.get('pattern_confidence', 0) or 0)
                _lpnd_has_support = bool(token_data.get('support_level') or token_data.get('support_proximity'))
                _lpnd_has_asc_tl = bool(token_data.get('ascending_trendline') or token_data.get('ascending_support'))
                _lpnd_bullish = (
                    _lpnd_pattern_conf >= 60
                    or _lpnd_structure >= 60
                    or (_lpnd_has_support and _lpnd_has_asc_tl)
                )
                if _lpnd_bullish:
                    logger.info(
                        f"   ⚠️ [LIFETIME_PND_GATE | RECOVERY_PENALTY] {token_name}: "
                        f"Past P&D (+{best_pump_pct:.0f}%/{best_dump_pct:.0f}%) but bullish structure detected "
                        f"(pattern_conf={_lpnd_pattern_conf}, structure={_lpnd_structure}, "
                        f"support={_lpnd_has_support}, asc_tl={_lpnd_has_asc_tl}) — downgrading to -15pt penalty"
                    )
                    result_data['recovery_allowed'] = True
                    result_data['pnd_recovery_override'] = True
                    token_data['pnd_recovery_override'] = True
                    token_data['s3_lifetime_pnd_penalty'] = 15
                    return True, "", result_data
                reason = f"LIFETIME_PND_DETECTED: Token had +{best_pump_pct:.0f}% pump then {best_dump_pct:.0f}% dump at idx {peak_idx}, structure={_lpnd_structure} < 60, pattern_conf={_lpnd_pattern_conf} - BLOCKED (repeat P&D)"
                logger.warning(f"   🔥 [LIFETIME_PND_GATE | BLOCK] {token_name}: {reason}")
                return False, reason, result_data
            
            logger.info(f"   ✅ [LIFETIME_PND_GATE | PASS] {token_name}: No P&D pattern found (thresholds: +{pump_threshold:.0f}%/{dump_threshold_pct:.0f}%)")
            return True, "", result_data
            
        except requests.exceptions.Timeout:
            logger.warning(f"   ⚠️ Lifetime P&D Gate [{token_name}]: API timeout, skipping (PASS)")
            result_data['error'] = 'timeout'
            return True, "", result_data
        except Exception as e:
            logger.error(f"   ❌ Lifetime P&D Gate error for {token_name}: {e}")
            result_data['error'] = str(e)
            return True, "", result_data
    
    def _classify_live_regime(
        self,
        candle_data: Optional[List[Dict[str, Any]]],
        token_data: Dict[str, Any],
        chart_data: Optional[Dict[str, Any]] = None
    ) -> Tuple[str, bool, str]:
        """
        🔥 LIVE REGIME CLASSIFIER (Jan 19, 2026) - Expert-approved system
        
        Classifies tokens by CURRENT market regime (not historical P&D).
        Runs FIRST before all other gates to catch active dumps.
        
        This fixes the ATTENTION/TROUVE/VANISH problem - tokens that were
        in active distribution when the bot entered, but had no historical
        P&D cycle to detect.
        
        Regimes:
        - PRE_IGNITION: Token coiling before pump (no major pump yet) → ALLOW
        - IGNITION: Token actively breaking out → ALLOW
        - DISTRIBUTION: Active dump in progress (<45 min since peak) → HARD BLOCK
        - DEAD_REBOUND: Failed bounce trap (45-180 min since peak) → HARD BLOCK
        
        Returns: (regime, passed, reason)
        """
        if not self.config.get('enable_live_regime_classifier', True):
            return "PRE_IGNITION", True, ""
        
        token_name = token_data.get('name', 'Unknown')
        
        if not candle_data or len(candle_data) < 10:
            logger.debug(f"   ⚠️ Live Regime [{token_name}]: Insufficient data, allowing")
            token_data['live_regime'] = 'PRE_IGNITION'
            return "PRE_IGNITION", True, ""
        
        try:
            prices = [float(c.get('close', 0) or c.get('high', 0)) for c in candle_data if c]
            highs = [float(c.get('high', 0)) for c in candle_data if c]
            
            if not prices or len(prices) < 10:
                token_data['live_regime'] = 'PRE_IGNITION'
                return "PRE_IGNITION", True, ""
            
            current_price = prices[-1] if prices else 0
            first_range_prices = prices[:min(6, len(prices))]
            first_range_high = max(first_range_prices) if first_range_prices else current_price
            min_price = min(p for p in prices if p > 0) if any(p > 0 for p in prices) else 1
            max_price = max(highs) if highs else max(prices)
            ath_index = highs.index(max_price) if max_price in highs else (len(highs) - 1)
            
            if min_price <= 0:
                min_price = 0.0000001
            if max_price <= 0 or current_price <= 0:
                token_data['live_regime'] = 'PRE_IGNITION'
                return "PRE_IGNITION", True, ""
            
            prior_pump_pct = ((max_price - min_price) / min_price) * 100
            ath_ratio = current_price / max_price if max_price > 0 else 1.0
            candles_since_peak = len(candle_data) - 1 - ath_index
            time_since_peak_min = max(0, candles_since_peak)
            
            volume_trend = 'stable'
            if chart_data:
                volume_trend = chart_data.get('volume_trend', 'stable') or 'stable'
            else:
                volumes = [float(c.get('volume', 0) or 0) for c in candle_data if c]
                if len(volumes) >= 6:
                    recent_vol = sum(volumes[-3:]) / 3 if len(volumes) >= 3 else sum(volumes) / len(volumes)
                    earlier_vol = sum(volumes[-6:-3]) / 3 if len(volumes) >= 6 else recent_vol
                    if recent_vol > earlier_vol * 1.2:
                        volume_trend = 'increasing'
                    elif recent_vol < earlier_vol * 0.7:
                        volume_trend = 'decreasing'
            
            token_data['live_regime_prior_pump'] = prior_pump_pct
            token_data['live_regime_ath_ratio'] = ath_ratio
            token_data['live_regime_time_since_peak'] = time_since_peak_min
            token_data['live_regime_volume_trend'] = volume_trend
            
            pump_threshold = self.config.get('live_regime_pump_threshold_pct', 150.0)
            ath_threshold = self.config.get('live_regime_ath_ratio_threshold', 0.60)
            distribution_max = self.config.get('live_regime_distribution_max_min', 45)
            dead_rebound_max = self.config.get('live_regime_dead_rebound_max_min', 180)
            
            logger.info(
                f"   🔍 LIVE_REGIME [{token_name}]: prior_pump={prior_pump_pct:.0f}% | "
                f"ath_ratio={ath_ratio:.2f} | time_since_peak={time_since_peak_min:.0f}min | "
                f"volume_trend={volume_trend}"
            )
            
            if prior_pump_pct >= pump_threshold and ath_ratio < ath_threshold:
                if time_since_peak_min < distribution_max:
                    reason = (
                        f"LIVE_REGIME_DISTRIBUTION: Immediate post-pump dump - "
                        f"pumped +{prior_pump_pct:.0f}%, now at {ath_ratio*100:.0f}% of ATH, "
                        f"only {time_since_peak_min:.0f}min since peak"
                    )
                    logger.warning(f"   🚫 {reason}")
                    token_data['live_regime'] = 'DISTRIBUTION'
                    return "DISTRIBUTION", False, reason
                
                elif time_since_peak_min < dead_rebound_max and volume_trend != 'increasing':
                    reason = (
                        f"LIVE_REGIME_DEAD_REBOUND: Late dead bounce trap - "
                        f"pumped +{prior_pump_pct:.0f}%, now at {ath_ratio*100:.0f}% of ATH, "
                        f"{time_since_peak_min:.0f}min since peak, volume {volume_trend}"
                    )
                    logger.warning(f"   🚫 {reason}")
                    token_data['live_regime'] = 'DEAD_REBOUND'
                    return "DEAD_REBOUND", False, reason
            
            if prior_pump_pct < 120:
                logger.info(f"   ✅ Live Regime [{token_name}]: PRE_IGNITION - No major pump yet (+{prior_pump_pct:.0f}%)")
                token_data['live_regime'] = 'PRE_IGNITION'
                return "PRE_IGNITION", True, ""
            
            if time_since_peak_min >= dead_rebound_max or ath_ratio >= 0.70:
                logger.info(f"   ✅ Live Regime [{token_name}]: IGNITION - Old pump reset or near ATH")
                token_data['live_regime'] = 'IGNITION'
                return "IGNITION", True, ""
            
            logger.info(f"   ✅ Live Regime [{token_name}]: PRE_IGNITION (default)")
            token_data['live_regime'] = 'PRE_IGNITION'
            return "PRE_IGNITION", True, ""
            
        except Exception as e:
            logger.error(f"   ❌ Live Regime classifier error: {e}")
            token_data['live_regime'] = 'PRE_IGNITION'
            return "PRE_IGNITION", True, ""
    
    def _check_expansion_trigger(
        self,
        candle_data: Optional[List[Dict[str, Any]]],
        token_data: Dict[str, Any],
        chart_data: Optional[Dict[str, Any]] = None
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """
        🔥 EXPANSION TRIGGER ENGINE (Jan 19, 2026) - Expert-approved system
        
        Detects the transition from compression to expansion.
        Entry ONLY occurs when EXPANSION_TRIGGER = True.
        
        Conditions (ALL required with 2-candle confirmation):
        1. Range compression (volatility shrinking)
        2. Range break CONFIRMED (2 consecutive closes above first range high)
        3. Volume acceleration (slope increasing, not just high)
        4. Time reset (no major expansion in last 45-60 min)
        
        Returns: (triggered, reason, context)
        """
        context = {
            'range_compression': False,
            'breakout_confirmed': False,
            'volume_accelerating': False,
            'vol_slope': 0.0,
            'time_reset': True,
            'first_range_high': 0.0,
            'expansion_triggered': False
        }
        
        if not self.config.get('enable_expansion_trigger', True):
            token_data['expansion_triggered'] = True
            context['expansion_triggered'] = True
            return True, "EXPANSION_TRIGGER disabled", context
        
        token_name = token_data.get('name', 'Unknown')
        
        if not candle_data or len(candle_data) < 12:
            logger.debug(f"   ⚠️ Expansion Trigger [{token_name}]: Insufficient data, allowing")
            token_data['expansion_triggered'] = True
            context['expansion_triggered'] = True
            return True, "Insufficient data for expansion check", context
        
        try:
            first_range_candles = candle_data[:min(6, len(candle_data))]
            first_range_high = max(float(c.get('high', 0)) for c in first_range_candles)
            context['first_range_high'] = first_range_high
            
            recent_ranges = []
            for c in candle_data[-6:]:
                high = float(c.get('high', 0))
                low = float(c.get('low', 0))
                if high > 0 and low > 0:
                    recent_ranges.append(high - low)
            
            older_ranges = []
            for c in candle_data[-12:-6]:
                high = float(c.get('high', 0))
                low = float(c.get('low', 0))
                if high > 0 and low > 0:
                    older_ranges.append(high - low)
            
            range_compression = False
            if recent_ranges and older_ranges:
                avg_recent = sum(recent_ranges) / len(recent_ranges)
                avg_older = sum(older_ranges) / len(older_ranges)
                if avg_older > 0 and avg_recent < avg_older * 0.70:
                    range_compression = True
            context['range_compression'] = range_compression
            
            breakout_candles_required = self.config.get('expansion_breakout_candles_required', 2)
            breakout_confirmed = False
            if len(candle_data) >= breakout_candles_required:
                closes_above_range = 0
                for i in range(-breakout_candles_required, 0):
                    if float(candle_data[i].get('close', 0)) > first_range_high:
                        closes_above_range += 1
                breakout_confirmed = closes_above_range >= breakout_candles_required
            context['breakout_confirmed'] = breakout_confirmed
            
            volumes = [float(c.get('volume', 0) or 0) for c in candle_data[-6:] if c]
            vol_slope = 0.0
            volume_accelerating = False
            if len(volumes) >= 4:
                first_half = sum(volumes[:len(volumes)//2]) / max(1, len(volumes)//2)
                second_half = sum(volumes[len(volumes)//2:]) / max(1, len(volumes) - len(volumes)//2)
                if first_half > 0:
                    vol_slope = (second_half - first_half) / first_half
                volume_accelerating = vol_slope >= self.config.get('expansion_volume_slope_threshold', 0.10)
            context['vol_slope'] = vol_slope
            context['volume_accelerating'] = volume_accelerating
            
            time_reset_min = self.config.get('expansion_time_reset_min', 45)
            time_reset = True
            context['time_reset'] = time_reset
            
            expansion_triggered = (
                (range_compression or breakout_confirmed) and
                volume_accelerating and
                time_reset
            )
            context['expansion_triggered'] = expansion_triggered
            
            # 🔥 Jan 19, 2026: Copy live regime values to context for telemetry
            context['prior_pump_pct'] = token_data.get('live_regime_prior_pump', 0)
            context['ath_ratio'] = token_data.get('live_regime_ath_ratio', 1.0)
            context['time_since_peak_min'] = token_data.get('live_regime_time_since_peak', 0)
            context['volume_slope'] = vol_slope
            context['breakout_candles'] = closes_above_range
            
            token_data['expansion_triggered'] = expansion_triggered
            token_data['expansion_context'] = context
            
            logger.info(
                f"   🚀 EXPANSION_TRIGGER [{token_name}]: {expansion_triggered} | "
                f"compression={range_compression} | breakout={breakout_confirmed} | "
                f"vol_slope={vol_slope:.2f} | time_reset={time_reset}"
            )
            
            if expansion_triggered:
                return True, "EXPANSION_TRIGGER=TRUE: Compression break + volume acceleration", context
            else:
                reasons = []
                if not range_compression and not breakout_confirmed:
                    reasons.append("no compression/breakout")
                if not volume_accelerating:
                    reasons.append(f"volume not accelerating (slope={vol_slope:.2f})")
                if not time_reset:
                    reasons.append("too soon after last expansion")
                
                return False, f"EXPANSION_TRIGGER=FALSE: {', '.join(reasons)}", context
                
        except Exception as e:
            logger.error(f"   ❌ Expansion Trigger error: {e}")
            token_data['expansion_triggered'] = True
            context['expansion_triggered'] = True
            return True, f"Expansion check error: {e}", context
    
    def _classify_structure_type(
        self,
        candle_data: Optional[List[Dict[str, Any]]],
        token_data: Dict[str, Any],
        chart_data: Optional[Dict[str, Any]] = None
    ) -> Tuple[str, bool, str]:
        """
        🔥 STRUCTURE STATE MACHINE (Jan 17, 2026) - Expert-approved system
        
        Classifies tokens by market structure phase to block post-P&D trash.
        Runs BEFORE Ignition Engine.
        
        Structure Types:
        - TYPE_A (ACCUMULATION→BREAKOUT): Fresh structure, no prior pump → PASS
        - TYPE_B (PUMP→PULLBACK→RECLAIM): Healthy reset after pump → CONDITIONAL
        - TYPE_C (DISTRIBUTION→DRIFT): Post-pump drift, no HL → BLOCK
        - TYPE_D (DEAD RANGE): No volume, stuck in range → BLOCK
        
        Returns: (structure_type, passed, reason)
        
        Expert refinement: TYPE C requires RECENCY WINDOW check
        - Pump >150%
        - Time since peak >30min
        - No higher low formed since peak
        - Volume trend flat or declining
        """
        if not self.config.get('enable_structure_state_machine', True):
            return "TYPE_A", True, ""
        
        token_name = token_data.get('name', 'Unknown')
        token_age_minutes = token_data.get('token_age_minutes', 0) or 0
        
        if not candle_data or len(candle_data) < 10:
            logger.info(f"   ⚠️ Structure State Machine [{token_name}]: Insufficient candle data, defaulting to TYPE_A")
            token_data['structure_type'] = 'TYPE_A'
            return "TYPE_A", True, ""
        
        try:
            prices = [float(c.get('close', 0) or c.get('high', 0)) for c in candle_data if c]
            highs = [float(c.get('high', 0) or c.get('close', 0)) for c in candle_data if c]
            lows = [float(c.get('low', 0) or c.get('close', 0)) for c in candle_data if c]
            
            if not prices or len(prices) < 10:
                token_data['structure_type'] = 'TYPE_A'
                return "TYPE_A", True, ""
            
            current_price = prices[-1] if prices else 0
            min_price = min(p for p in prices if p > 0) if any(p > 0 for p in prices) else 1
            max_price = max(prices) if prices else 0
            ath_index = prices.index(max_price) if max_price in prices else 0
            
            if min_price <= 0:
                min_price = 1
            if max_price <= 0:
                token_data['structure_type'] = 'TYPE_A'
                return "TYPE_A", True, ""
            
            prior_pump_pct = ((max_price - min_price) / min_price) * 100
            ath_ratio = current_price / max_price if max_price > 0 else 1.0
            candles_since_peak = len(candle_data) - 1 - ath_index
            time_since_peak_minutes = candles_since_peak
            
            type_a_max_pump = self.config.get('structure_type_a_max_prior_pump_pct', 100.0)
            type_b_max_pump = self.config.get('structure_type_b_max_prior_pump_pct', 150.0)
            type_b_min_pullback = self.config.get('structure_type_b_min_pullback_pct', 25.0)
            type_c_min_pump = self.config.get('structure_type_c_min_pump_pct', 150.0)
            type_c_time_threshold = self.config.get('structure_type_c_time_since_peak_min', 30.0)
            type_c_ath_ratio = self.config.get('structure_type_c_ath_ratio', 0.60)
            type_d_min_age = self.config.get('structure_type_d_min_age_minutes', 60.0)
            type_d_volume_ratio = self.config.get('structure_type_d_volume_ratio_threshold', 0.3)
            
            has_higher_low = False
            if len(lows) >= 5 and ath_index < len(lows) - 3:
                post_peak_lows = lows[ath_index:]
                if len(post_peak_lows) >= 3:
                    for i in range(2, len(post_peak_lows)):
                        if post_peak_lows[i] > post_peak_lows[i-2] * 1.02:
                            has_higher_low = True
                            break
            
            volumes = [float(c.get('volume', 0) or 0) for c in candle_data if c]
            volume_declining = False
            if len(volumes) >= 10:
                first_half_vol = sum(volumes[:len(volumes)//2])
                second_half_vol = sum(volumes[len(volumes)//2:])
                if first_half_vol > 0 and second_half_vol < first_half_vol * 0.5:
                    volume_declining = True
            
            avg_volume = sum(volumes) / len(volumes) if volumes else 0
            recent_volume = sum(volumes[-5:]) / 5 if len(volumes) >= 5 else avg_volume
            volume_ratio = recent_volume / avg_volume if avg_volume > 0 else 1.0
            
            pullback_pct = ((max_price - current_price) / max_price) * 100 if max_price > 0 else 0
            
            token_data['structure_prior_pump_pct'] = prior_pump_pct
            token_data['structure_ath_ratio'] = ath_ratio
            token_data['structure_time_since_peak'] = time_since_peak_minutes
            token_data['structure_has_higher_low'] = has_higher_low
            token_data['structure_volume_declining'] = volume_declining
            token_data['structure_pullback_pct'] = pullback_pct
            
            if prior_pump_pct >= type_c_min_pump and \
               time_since_peak_minutes >= type_c_time_threshold and \
               ath_ratio < type_c_ath_ratio and \
               not has_higher_low and \
               volume_declining:
                reason = f"STRUCTURE_TYPE_C: Distribution/drift detected - pump +{prior_pump_pct:.0f}%, {time_since_peak_minutes:.0f}min since peak, at {ath_ratio*100:.0f}% of ATH, no HL, volume dying"
                logger.warning(f"   🚫 Structure State Machine [{token_name}]: TYPE_C BLOCK - {reason}")
                token_data['structure_type'] = 'TYPE_C'
                return "TYPE_C", False, reason
            
            if token_age_minutes >= type_d_min_age and volume_ratio < type_d_volume_ratio:
                recent_range = max(highs[-10:]) - min(lows[-10:]) if len(highs) >= 10 else 0
                price_range_pct = (recent_range / current_price) * 100 if current_price > 0 else 0
                
                if price_range_pct < 15:
                    reason = f"STRUCTURE_TYPE_D: Dead range - volume {volume_ratio*100:.0f}% of avg, range {price_range_pct:.1f}%, age {token_age_minutes:.0f}min"
                    logger.warning(f"   🚫 Structure State Machine [{token_name}]: TYPE_D BLOCK - {reason}")
                    token_data['structure_type'] = 'TYPE_D'
                    return "TYPE_D", False, reason
            
            if prior_pump_pct >= type_a_max_pump and prior_pump_pct < type_b_max_pump:
                if pullback_pct >= type_b_min_pullback and has_higher_low:
                    logger.info(f"   ⚠️ Structure State Machine [{token_name}]: TYPE_B - Pump +{prior_pump_pct:.0f}% with {pullback_pct:.0f}% pullback, HL formed → CONDITIONAL")
                    token_data['structure_type'] = 'TYPE_B'
                    token_data['structure_type_b_risk'] = True
                    return "TYPE_B", True, ""
            
            logger.info(f"   ✅ Structure State Machine [{token_name}]: TYPE_A - Fresh structure, pump +{prior_pump_pct:.0f}%")
            token_data['structure_type'] = 'TYPE_A'
            return "TYPE_A", True, ""
            
        except Exception as e:
            logger.error(f"   ❌ Structure State Machine error: {e}")
            token_data['structure_type'] = 'TYPE_A'
            return "TYPE_A", True, ""

    # =========================================================================
    # STAGE 2-4: DUAL-PATH ENTRY PIPELINE (Mar 2026)
    # =========================================================================

    def _compute_structure_score(
        self,
        token_data: Dict[str, Any],
        chart_data: Optional[Dict[str, Any]],
        candle_data: Optional[List[Dict[str, Any]]],
    ) -> int:
        """
        Pipeline restructuring (Apr 2026): Structure Score (0-100).
        
        Evaluates structural quality independent of pattern detection:
        +20 — >= 2 higher lows
        +20 — trendline respected
        +20 — resistance tested >= 2 times
        +20 — increasing volume
        +20 — tight consolidation
        """
        score = 0
        
        try:
            _cd = candle_data or []
            if len(_cd) < 5:
                token_data['structure_score'] = 0
                return 0
            
            closes = [float(c.get('close', 0) or 0) for c in _cd if float(c.get('close', 0) or 0) > 0]
            highs_s = [float(c.get('high', 0) or 0) for c in _cd if float(c.get('close', 0) or 0) > 0]
            lows_s = [float(c.get('low', 0) or 0) for c in _cd if float(c.get('close', 0) or 0) > 0]
            vols_s = [float(c.get('volume', 0) or 0) for c in _cd]
            
            if len(closes) < 5:
                token_data['structure_score'] = 0
                return 0
            
            _recent_lows = lows_s[-min(15, len(lows_s)):]
            hl_count = 0
            for j in range(1, len(_recent_lows)):
                if _recent_lows[j] > _recent_lows[j-1] * 1.003:
                    hl_count += 1
            if hl_count >= 2:
                score += 20
            elif hl_count >= 1:
                score += 10
            
            _diag = (chart_data.get('diagonal_analysis') or {}) if chart_data else {}
            if not _diag:
                _diag = token_data.get('diagonal_analysis') or {}
            if _diag.get('ascending_support') or _diag.get('trendline_respected'):
                score += 20
            elif float(token_data.get('trendline_score', 0) or 0) > 50:
                score += 15
            
            _res = float(
                (chart_data.get('resistance_level', 0) if chart_data else 0) or
                token_data.get('resistance_level', 0) or 0
            )
            if _res > 0 and len(highs_s) >= 5:
                _touch_count = sum(1 for h in highs_s[-15:] if abs(h - _res) / _res < 0.03)
                if _touch_count >= 2:
                    score += 20
                elif _touch_count >= 1:
                    score += 10
            
            _valid_vols = [v for v in vols_s[-10:] if v > 0]
            if len(_valid_vols) >= 4:
                _first_half = sum(_valid_vols[:len(_valid_vols)//2]) / max(1, len(_valid_vols)//2)
                _second_half = sum(_valid_vols[len(_valid_vols)//2:]) / max(1, len(_valid_vols) - len(_valid_vols)//2)
                if _first_half > 0 and _second_half / _first_half >= 1.2:
                    score += 20
                elif _first_half > 0 and _second_half / _first_half >= 1.0:
                    score += 10
            
            if len(closes) >= 8:
                _recent_c = closes[-8:]
                _mean_c = sum(_recent_c) / len(_recent_c)
                if _mean_c > 0:
                    _range_pct = (max(_recent_c) - min(_recent_c)) / _mean_c * 100
                    if _range_pct < 8:
                        score += 20
                    elif _range_pct < 15:
                        score += 10
            
        except Exception as e:
            logger.debug(f"   Structure score calc error: {e}")
            score = 0
        
        score = min(100, max(0, score))
        token_data['structure_score'] = score
        return score
    
    def _compute_structure_pattern_score(
        self,
        confirmed_pattern: Optional[str],
        pattern_stage: str,
        pattern_confidence: int,
        pressure_score: int,
        token_stage: str,
    ) -> int:
        """
        Stage 2 pattern score (0-30 pts) for the STRUCTURE path.
        
        Apr 2026 reweight: pattern=30 max, volume=30 max, structure=+10 bonus.

        STRONG  (conf>=45, confirmed/breaking) → 30
        EARLY   (pressure>=60)                 → 22
        SPECULATIVE (pressure>=45 + accum stage) → 15
        else                                   → 0
        """
        if confirmed_pattern and pattern_stage in ('confirmed', 'breaking') and pattern_confidence >= 45:
            return 30
        if pressure_score >= 60:
            return 22
        _accum_stages = {
            'shakeout', 'accumulation', 'pre_breakout_pressure',
            'reclassified_bounce', 'reclassified_pressure',
        }
        if pressure_score >= 45 and str(token_stage).lower() in _accum_stages:
            return 15
        return 0

    def _compute_signal_type(self, pattern_score: int, pressure_score: int) -> str:
        """Map pattern_score + pressure_score to STRONG/EARLY/SPECULATIVE/NONE."""
        if pattern_score >= 30:
            return 'STRONG'
        if pattern_score >= 22 or pressure_score >= 60:
            return 'EARLY'
        if pattern_score >= 15:
            return 'SPECULATIVE'
        return 'NONE'

    def _determine_pipeline_entry_type(
        self,
        token_data: Dict[str, Any],
        chart_data: Optional[Dict[str, Any]],
        total_score: int,
    ) -> str:
        """
        Stage 4: Classify entry type as SUPPORT / BREAKOUT / TREND / DEFER.

        Wraps the existing classify_entry_context() for SUPPORT and BREAKOUT detection
        (single source of truth), then extends with TREND detection per task spec.

        Returns 'DEFER' when none of the 3 valid triggers fire — the caller will
        emit a STAGE4_ENTRY_TIMING DEFER (30 s, resume_stage=4).
        """
        try:
            # Strict priority order: SUPPORT → BREAKOUT → TREND → DEFER
            # classify_entry_context() is the single source of truth for SUPPORT/BREAKOUT.

            _ctx = classify_entry_context(token_data, chart_data)

            # ── 1. SUPPORT (highest priority — best risk/reward) ──────────────────
            if _ctx == 'SUPPORT_ENTRY':
                # 🆕 Task #12: YOUNG TOKEN DOWNTREND GATE — Support bounce in a dump is fake.
                # If a token is < 3 hours old AND its 1h price change is < -12%, "near support"
                # is NOT genuine support — it is just a temporary pause in an ongoing dump.
                # The "support level" was identified from only a few candles of price history,
                # making it unreliable. Route to DEFER with specific reason so the caller can
                # surface "young token downtrend — not genuine support" to the user.
                _age_s4 = float(token_data.get('age_hours', 24) or 24)
                # priceChange sits directly on token_data (or chart_data) — same pattern
                # used throughout entry_gates.py (see lines 1485-1486, 3516-3518 etc.)
                _pdata_src_s4 = token_data if token_data.get('priceChange') else (chart_data or token_data)
                _h1_s4 = float(
                    (_pdata_src_s4.get('priceChange', {}) or {}).get('h1', 0) or 0
                )
                if _age_s4 < 3 and _h1_s4 < -12:
                    _name_s4 = token_data.get('name', '?')
                    logger.warning(
                        f"   🚨 [STAGE4 | YOUNG_DOWNTREND_GATE] {_name_s4}: "
                        f"age={_age_s4:.1f}h, 1h={_h1_s4:.0f}% — SUPPORT_ENTRY blocked "
                        f"(young token downtrend, not genuine support) → DEFER"
                    )
                    # Store specific reason so caller can surface it instead of generic message
                    token_data['_stage4_young_downtrend_defer'] = (
                        f"young token downtrend — not genuine support "
                        f"(age={_age_s4:.1f}h, 1h={_h1_s4:.0f}%)"
                    )
                    if METRICS_DB_AVAILABLE and not token_data.get('_s3_gate_counted'):
                        token_data['_s3_gate_counted'] = True
                        token_data['_s3_first_gate'] = 'YOUNG_DOWN'
                        metrics_db.add_rejection_reason('STAGE3_YOUNG_DOWN')
                    return 'DEFER'
                return 'SUPPORT'

            # ── 2. BREAKOUT ───────────────────────────────────────────────────────
            # breakout_confirmed semantics: price > resistance AND volume expanding.
            # Also accepts forced breakout (diagonal_breakout or EXPANSION phase).
            _res_level = float(
                (chart_data.get('resistance_level', 0) if chart_data else 0) or
                token_data.get('resistance_level', 0) or 0
            )
            _cur_price = float(
                (chart_data.get('current_price', 0) if chart_data else 0) or
                token_data.get('current_price', 0) or token_data.get('price', 0) or 0
            )
            _vol_expanding = (
                float(token_data.get('volume_ratio', 0) or
                      (chart_data.get('volume_ratio', 0) if chart_data else 0) or 0) >= 1.5
            )
            # Strict breakout: price must be above resistance level
            _price_above_res = (_res_level > 0 and _cur_price > _res_level)
            # breakout_confirmed = price > resistance AND (volume expanding OR forced structural breakout)
            _diagonal_breakout = (
                (chart_data.get('diagonal_breakout', False) if chart_data else False) or
                token_data.get('diagonal_breakout', False)
            )
            _market_phase = str(
                (chart_data.get('market_phase', '') if chart_data else '') or
                token_data.get('market_phase', '') or ''
            ).upper()
            _forced_breakout = _diagonal_breakout or _market_phase == 'EXPANSION'
            _breakout_confirmed = _price_above_res and (_vol_expanding or _forced_breakout)

            if _ctx in ('BREAKOUT_ENTRY', 'MOMENTUM_ENTRY') or _breakout_confirmed:
                if _breakout_confirmed or _forced_breakout:
                    return 'BREAKOUT'

            # ── 3. TREND (lowest priority — continuation / late entry) ────────────
            # Requires HH+HL structure confirmed AND resistance not within 10%
            hh_hl_ok = (
                token_data.get('has_higher_high', False) and
                token_data.get('has_higher_low', False)
            )
            dist_to_res = float(
                token_data.get('distance_to_resistance', 100) or
                (chart_data.get('distance_to_resistance', 100) if chart_data else 100) or
                100
            )
            if hh_hl_ok and dist_to_res > 10:
                return 'TREND'

            # ── 4. DEFER — no valid trigger found ─────────────────────────────────
            return 'DEFER'
        except Exception:
            return 'DEFER'

    def _check_breakout_quality(
        self,
        candle_data: Optional[List[Dict[str, Any]]],
        token_data: Dict[str, Any],
        chart_data: Optional[Dict[str, Any]],
        entry_type: str,
    ) -> Tuple[bool, str, bool]:
        """
        🔥 BREAKOUT QUALITY FILTER (Mar 2026, Task #10) — Expert Missing Piece #3.

        Applies ONLY to BREAKOUT entry_type at the moment the signal is about to fire.
        Validates three structural quality signals:

        1. CANDLE BODY QUALITY — reject if body/range < 40% OR close in lower 40% of range.
           These are wicky candles (liquidity grabs) that briefly cross resistance and close weak.

        2. VOLUME CONVICTION — reject if breakout candle volume < 1.5x the 10-candle average.
           A breakout without volume is a low-conviction push that fails under any selling pressure.

        3. IMMEDIATE REJECTION GUARD — if the candle after the breakout is available AND shows
           a red engulfing pattern (open ≥ breakout close AND close ≤ breakout open), defer entry
           to see if the rejection holds.

        Flat-base breakout, ignition entries, SUPPORT, and TREND entries are NOT affected.

        Returns: (passed, reason, should_defer)
          passed=True  → quality confirmed, proceed
          passed=False, should_defer=False → hard reject (liquidity grab / weak push)
          passed=False, should_defer=True  → defer (immediate rejection, wait for recovery)
        """
        token_name = token_data.get('name', 'Unknown')

        if not self.config.get('enable_breakout_quality_filter', True):
            return True, '', False

        if entry_type != 'BREAKOUT':
            return True, '', False  # Only applies to BREAKOUT entries

        # Exempt ignition / momentum fast-track entries.
        # These are force-classified as BREAKOUT by the Stage 2 momentum path when
        # vol_ratio>=1.5 AND price>resistance — they have their own quality criteria
        # built into the Stage 2 fast-track logic (volume already confirmed at 1.5x).
        if token_data.get('_s2_force_entry_type') == 'BREAKOUT':
            logger.debug(
                f"   ℹ️ [BQF] {token_name}: ignition/momentum fast-track — BQF exempt"
            )
            return True, '', False

        # Exempt flat-base breakout entries.
        # Flat-base entries have their own distinct quality criteria (tight compression +
        # prior impulse requirements in bullish_pattern_detector).  Applying candle-body /
        # volume thresholds designed for classic resistance BREAKOUTS would incorrectly
        # filter out breakouts from low-volatility bases where the candle bodies are small
        # by nature during the compression phase.
        _confirmed_pattern = str(
            token_data.get('confirmed_pattern', '') or
            token_data.get('bullish_pattern', '') or
            token_data.get('pattern_name', '') or ''
        ).lower()
        if 'flat_base' in _confirmed_pattern:
            logger.debug(
                f"   ℹ️ [BQF] {token_name}: flat_base entry — BQF exempt"
            )
            return True, '', False

        if not candle_data or len(candle_data) < 2:
            return True, '', False  # Insufficient data — fail-open

        try:
            body_min    = float(self.config.get('bqf_body_ratio_min', 0.40))
            close_min   = float(self.config.get('bqf_close_pos_min', 0.40))
            vol_conv    = float(self.config.get('bqf_volume_conviction', 1.5))
            vol_lookback = int(self.config.get('bqf_vol_lookback', 10))

            # Resistance level — used to identify which candle is the breakout candle
            res_level = float(
                (chart_data.get('resistance_level', 0) if chart_data else 0) or
                token_data.get('resistance_level', 0) or 0
            )

            # Identify breakout candle and optional followup candle.
            # Priority: check if candle[-2] crossed resistance (most recent closed candle),
            # with candle[-1] as the live/followup candle; then fall back to candle[-1].
            breakout_candle = None
            followup_candle = None

            c_last = candle_data[-1]
            c_prev = candle_data[-2]

            if res_level > 0:
                last_close = float(c_last.get('close', 0) or 0)
                prev_close = float(c_prev.get('close', 0) or 0)
                if prev_close > res_level:
                    # The candle[-2] is the breakout candle; candle[-1] is the followup
                    breakout_candle = c_prev
                    followup_candle = c_last
                elif last_close > res_level:
                    # The most recent candle is the breakout candle; no followup yet
                    breakout_candle = c_last
                    followup_candle = None
                else:
                    # Can't identify which candle broke resistance — use latest
                    breakout_candle = c_last
                    followup_candle = None
            else:
                # No resistance level: use latest candle as breakout candle
                breakout_candle = c_last
                followup_candle = None

            # Extract OHLCV from breakout candle
            bo_open   = float(breakout_candle.get('open', 0)   or 0)
            bo_high   = float(breakout_candle.get('high', 0)   or 0)
            bo_low    = float(breakout_candle.get('low', 0)    or 0)
            bo_close  = float(breakout_candle.get('close', 0)  or 0)
            bo_volume = float(breakout_candle.get('volume', 0) or 0)

            if bo_high <= bo_low or bo_close <= 0:
                return True, '', False  # Degenerate candle — fail-open

            total_range = bo_high - bo_low
            body        = abs(bo_close - bo_open)

            # ── Check 1: Candle body quality ──────────────────────────────────────
            body_ratio  = body / total_range if total_range > 0 else 1.0
            close_pos   = (bo_close - bo_low) / total_range if total_range > 0 else 1.0

            if body_ratio < body_min:
                reason = (
                    f"BQF_WICK_BREAKOUT: body_ratio={body_ratio:.2f} < {body_min:.2f} — "
                    f"wicky candle (body={body:.6f}, range={total_range:.6f}). "
                    f"Liquidity grab / fake breakout — rejecting."
                )
                logger.warning(f"   🚫 [BQF | REJECT] {token_name}: {reason}")
                token_data['bqf_rejected'] = True
                token_data['bqf_reject_reason'] = 'WICK_BREAKOUT'
                return False, reason, False  # Hard reject

            if close_pos < close_min:
                reason = (
                    f"BQF_WEAK_CLOSE: close_position={close_pos:.2f} < {close_min:.2f} — "
                    f"closed in lower {close_min*100:.0f}% of candle range. "
                    f"Breakout rejected at resistance — rejecting."
                )
                logger.warning(f"   🚫 [BQF | REJECT] {token_name}: {reason}")
                token_data['bqf_rejected'] = True
                token_data['bqf_reject_reason'] = 'WEAK_CLOSE'
                return False, reason, False  # Hard reject

            # ── Check 2: Volume conviction ────────────────────────────────────────
            # Average volume = mean of the 10 candles BEFORE the breakout candle
            # (i.e., candle_data[-(vol_lookback+1):-1] when breakout is candle[-1],
            #  or candle_data[-(vol_lookback+2):-2] when breakout is candle[-2])
            try:
                if followup_candle is not None:
                    # breakout candle is candle[-2]
                    vol_window = candle_data[-(vol_lookback + 2):-2]
                else:
                    # breakout candle is candle[-1]
                    vol_window = candle_data[-(vol_lookback + 1):-1]

                vol_values = [float(c.get('volume', 0) or 0) for c in vol_window if c]
                avg_vol = sum(vol_values) / len(vol_values) if vol_values else 0

                if avg_vol > 0 and bo_volume < avg_vol * vol_conv:
                    reason = (
                        f"BQF_LOW_VOLUME: breakout_vol={bo_volume:.0f} < "
                        f"{vol_conv:.1f}x avg({avg_vol:.0f}) = {avg_vol*vol_conv:.0f}. "
                        f"Weak-conviction push — rejecting."
                    )
                    logger.warning(f"   🚫 [BQF | REJECT] {token_name}: {reason}")
                    token_data['bqf_rejected'] = True
                    token_data['bqf_reject_reason'] = 'LOW_VOLUME'
                    return False, reason, False  # Hard reject
            except Exception:
                pass  # Volume check failure is non-fatal

            # ── Check 3: Immediate rejection guard ───────────────────────────────
            # Only fires if we have the candle after the breakout candle.
            # Red engulf = followup opens AT OR ABOVE breakout close AND
            #              closes AT OR BELOW breakout open (full reversal of the breakout candle).
            if followup_candle is not None:
                fu_open  = float(followup_candle.get('open',  0) or 0)
                fu_close = float(followup_candle.get('close', 0) or 0)
                if (fu_open > 0 and fu_close > 0 and bo_close > 0 and bo_open > 0):
                    is_red_engulf = (
                        fu_open  >= bo_close * 0.995 and  # Opened at/near breakout close
                        fu_close <= bo_open  * 1.005 and  # Closed at/below breakout open
                        fu_close < fu_open               # Followup candle is bearish
                    )
                    if is_red_engulf:
                        reason = (
                            f"BQF_IMMEDIATE_REJECTION: Followup candle red-engulfed breakout "
                            f"(bo: {bo_open:.6f}→{bo_close:.6f}, fu: {fu_open:.6f}→{fu_close:.6f}) — "
                            f"deferring to see if price recovers."
                        )
                        logger.warning(f"   ⏳ [BQF | DEFER] {token_name}: {reason}")
                        token_data['bqf_deferred'] = True
                        token_data['bqf_defer_reason'] = 'IMMEDIATE_REJECTION'
                        return False, reason, True  # DEFER (not hard block)

            # ── Passed all quality checks ─────────────────────────────────────────
            logger.info(
                f"   ✅ [BQF | PASS] {token_name}: body_ratio={body_ratio:.2f} "
                f"close_pos={close_pos:.2f} vol={bo_volume:.0f} — genuine breakout"
            )
            token_data['bqf_rejected'] = False
            token_data['bqf_body_ratio'] = body_ratio
            token_data['bqf_close_pos']  = close_pos
            return True, '', False

        except Exception as e:
            logger.error(f"   ❌ Breakout Quality Filter error: {e}")
            return True, '', False  # Fail-open on error

    def _run_stages_2_to_4(
        self,
        token_data: Dict[str, Any],
        chart_data: Optional[Dict[str, Any]],
        candle_data: Optional[List[Dict[str, Any]]],
        token_name: str,
        resume_from_stage: int = 2,
    ) -> Dict[str, Any]:
        """
        4-Stage Dual-Path Entry Pipeline — Stages 2-4 (Mar 2026).

        resume_from_stage: When a deferred token returns for re-check,
          set this to skip already-passed stages (2=full run, 3=skip Stage2,
          4=skip Stage2+3).

        Stage 2: Pattern / breakout scoring → STRONG/EARLY/SPECULATIVE tiers.
        Stage 3: Binary PASS/DEFER entry timing filter (no score influence).
        Stage 4: Entry type routing (SUPPORT / BREAKOUT / TREND).
        Final:   Score-based BUY/SPECULATIVE/DEFER decision.

        Returns dict with keys: passed, entry_score, signal_tier, entry_type,
        defer_reason (if not passed), defer_resume_stage (if not passed).
        """
        token_data['stage4_passed'] = False

        stage_score   = float(token_data.get('stage_score', 10) or 10)
        pipeline_path = token_data.get('pipeline_path', 'STRUCTURE')

        # ── Volume scoring (0-25 pts) ──────────────────────────────────────────
        # Momentum Path: use breakout candle ratio (last candle vs avg of prior candles).
        # Structure Path: use 5-min average ratio (stored in chart_data or token_data).
        # Both fall back to token_data['volume_ratio'] if candle data is unavailable.
        vol_ratio = 1.0
        if pipeline_path == 'MOMENTUM':
            # Breakout candle vol vs prior average
            try:
                _cd = candle_data or []
                _vols = [float(c.get('volume', 0) or 0) for c in _cd if float(c.get('volume', 0) or 0) > 0]
                if len(_vols) >= 2:
                    _avg_v = sum(_vols[:-1]) / len(_vols[:-1])
                    vol_ratio = _vols[-1] / _avg_v if _avg_v > 0 else 1.0
            except Exception:
                pass
        else:
            # Structure Path: 5-min average ratio from chart_data, else compute from candles
            try:
                _chart_vol = float(
                    (chart_data.get('volume_ratio', 0) if chart_data else 0) or
                    token_data.get('volume_ratio', 0) or 0
                )
                if _chart_vol > 0:
                    vol_ratio = _chart_vol
                else:
                    _cd = candle_data or []
                    _vols = [float(c.get('volume', 0) or 0) for c in _cd if float(c.get('volume', 0) or 0) > 0]
                    if len(_vols) >= 3:
                        _avg_v = sum(_vols[:-3]) / max(1, len(_vols[:-3])) if len(_vols) > 3 else sum(_vols[:-1]) / len(_vols[:-1])
                        vol_ratio = sum(_vols[-3:]) / 3 / _avg_v if _avg_v > 0 else 1.0
            except Exception:
                pass
        if vol_ratio <= 0:
            vol_ratio = float(token_data.get('volume_ratio', 1.0) or 1.0)

        if vol_ratio >= 2.0:
            volume_score = 30
        elif vol_ratio >= 1.5:
            volume_score = 22
        elif vol_ratio >= 1.0:
            volume_score = 12
        else:
            volume_score = 5

        # ── Shared Stage 2 inputs (needed even when resuming from Stage 3+) ───
        confirmed_pattern  = token_data.get('confirmed_pattern')
        pattern_stage      = token_data.get('pattern_stage', 'none')
        pattern_confidence = int(token_data.get('pattern_confidence', 0) or 0)
        pressure_score     = int(token_data.get('pressure_score', 0) or 0)
        # token_stage: authoritative source is token_data['token_stage'] (set by Stage 1 classifier).
        # Fall back to 'stage' (legacy key) then 'lifecycle_stage' for backward compat.
        token_stage        = str(token_data.get('token_stage') or
                                 token_data.get('stage') or
                                 token_data.get('lifecycle_stage') or 'accumulation').lower()

        signal_type      = token_data.get('pipeline_signal_type', 'NONE')
        pattern_score    = int(token_data.get('_s2_pattern_score', 0) or 0)
        force_entry_type = None
        skip_stage4      = False

        # ── Stage 2 (now ALWAYS runs — stale cache cleared on every re-entry) ────
        # Removing the resume_from_stage <= 2 guard fixes the root cause of tokens
        # like COMIC/JOE reaching Stage 4 with stale _s2_pattern_score from a
        # prior run.  The caller (defer-loop processing) now clears all Stage 2
        # fields before calling this function, so we always start fresh.
        if True:  # Stage 2 always runs
            signal_type      = 'NONE'
            pattern_score    = 0
            force_entry_type = None
            skip_stage4      = False
            # Reset Stage 4 zombie counter: returning to Stage 2 = full re-evaluation
            token_data['stage4_reentries_count'] = 0

            _s2_structure_score = self._compute_structure_score(token_data, chart_data, candle_data)

            _raw_pattern_decision = str(token_data.get('_raw_pattern_decision', 'DEFER'))
            if _raw_pattern_decision == 'DEFER':
                _token_nm = token_data.get('name', '?')
                if _s2_structure_score >= 50:
                    logger.info(
                        f"   ✅ STAGE2_STRUCTURE_PASS [{_token_nm}]: "
                        f"structure_score={_s2_structure_score} >= 50 — structure independently passes Stage 2"
                    )
                elif pattern_confidence >= 45:
                    logger.info(
                        f"   ✅ STAGE2_CONF_BYPASS [{_token_nm}]: "
                        f"pattern=DEFER but conf={pattern_confidence} >= 45 — allowing"
                    )
                else:
                    if METRICS_DB_AVAILABLE and metrics_db:
                        try:
                            metrics_db.add_rejection_reason('STAGE2_NO_BULLISH_PATTERN')
                        except Exception:
                            pass
                    logger.info(
                        f"   ⛔ STAGE2_NO_BULLISH_PATTERN [{_token_nm}]: "
                        f"detector=DEFER, conf={pattern_confidence}<45, structure={_s2_structure_score}<55"
                    )
                    _log_eval_outcome(
                        token_data, 'NO_PATTERN', 'STAGE2_NO_BULLISH_PATTERN',
                        f"Pattern=DEFER conf={pattern_confidence} structure={_s2_structure_score} pressure={pressure_score}"
                    )
                    return {
                        'passed': False,
                        'defer_reason': (
                            f"STAGE2_NO_BULLISH_PATTERN: No confirmed bullish structure. "
                            f"conf={pattern_confidence}, structure_score={_s2_structure_score}, "
                            f"pressure={pressure_score}/100. Wait for pattern or structure to develop."
                        ),
                        'defer_resume_stage': 2,
                        'entry_score': 0,
                        'signal_tier': 'DEFER',
                        'entry_type': 'NONE',
                    }

            # ── Stage 2 structure presence check (Task #16) ─────────────────
            # Computed once; used by BOTH momentum and structure paths to decide
            # whether to apply the structure guard. A token "has structure" if it
            # already has a confirmed bullish pattern, a detected support level, or
            # an active ascending trendline — any of these is sufficient.
            # Prefer chart_data diagonal analysis; fall back to token_data when
            # chart_data is absent OR its diagonal_analysis dict is empty/None
            # (avoids false "no structure" when trendline lives in token_data).
            _diag_s2 = (chart_data.get('diagonal_analysis') or {}) if chart_data else {}
            if not _diag_s2:
                _diag_s2 = token_data.get('diagonal_analysis') or {}
            # Explicitly check token_data.diagonal_analysis for ascending_support too.
            # When chart_data.diagonal_analysis exists but has unrelated keys (non-empty),
            # the fallback above won't trigger, but token_data may still hold a valid
            # ascending trendline detected at Stage 1 — always check both to avoid false defers.
            _td_diag = token_data.get('diagonal_analysis') or {}
            _s2_has_structure = bool(
                confirmed_pattern or
                _s2_structure_score >= 50 or
                float((chart_data.get('support_level', 0) if chart_data else 0) or
                      (chart_data.get('support_price', 0) if chart_data else 0) or
                      token_data.get('support_level', 0) or
                      token_data.get('support_price', 0) or 0) > 0 or
                _diag_s2.get('ascending_support') or
                _td_diag.get('ascending_support')
            )

            # Momentum fast-track applies to MOMENTUM path AND BOTH path when breakout
            # confirmation is present (vol_ratio + price>resistance). 'BOTH' means
            # Stage 1 detected pre_breakout_pressure with structural breakout signals.
            _is_momentum_eligible = pipeline_path in ('MOMENTUM', 'BOTH')
            if _is_momentum_eligible:
                _closes = []
                try:
                    _closes = [float(c.get('close', 0) or 0) for c in (candle_data or []) if float(c.get('close', 0) or 0) > 0]
                except Exception:
                    pass
                _current = _closes[-1] if _closes else 0
                _res = float(
                    (chart_data.get('resistance_level', 0) if chart_data else 0) or
                    token_data.get('resistance_level', 0) or 0
                )
                # Momentum fast-track requires strict price > resistance confirmation per spec.
                # When resistance is detected: price MUST be above it.
                # When resistance is NOT detected (= 0): check diagonal breakout + expansion fallback.
                _above_res = (_res > 0 and _current > _res)

                # ── Breakout resistance fallback (Task #16) ─────────────────────
                # When resistance = 0 (ChartAnalyzer couldn't detect it), allow a BREAKOUT
                # if a diagonal breakout OR expansion phase is confirmed, AND price is
                # actually accelerating (price_change_5m ≥ 2%) to filter noisy diagonals.
                _breakout_confirmed = _above_res
                # Fallback only applies when resistance was NOT detected (res==0).
                # If resistance IS detected but price is still below it, the token has
                # NOT broken out — do NOT apply the diagonal/expansion fallback.
                if not _above_res and _res == 0 and vol_ratio >= 1.5:
                    _diag_analysis   = (chart_data.get('diagonal_analysis', {}) or {}) if chart_data else {}
                    _diagonal_break  = _diag_analysis.get('breakout_type') == 'bullish_diagonal_break'
                    _expansion_phase = bool((chart_data.get('expansion_phase') if chart_data else False) or
                                           token_data.get('expansion_phase'))
                    _price_chg_5m    = float(token_data.get('price_change_5min_pct', 0) or
                                             (chart_data.get('price_change_5m', 0) if chart_data else 0) or 0)
                    _range_expansion = bool((chart_data.get('range_expansion') if chart_data else False) or
                                           token_data.get('range_expansion'))
                    # Expansion confirmation: price accelerating ≥ 2% OR range is expanding.
                    # Either signal is sufficient to avoid filtering out a legitimate diagonal breakout.
                    _expansion_confirmed = _price_chg_5m >= 2.0 or _range_expansion
                    if (_diagonal_break or _expansion_phase) and _expansion_confirmed:
                        _breakout_confirmed = True
                        logger.info(
                            f"   🚀 BREAKOUT_FALLBACK_FIRED [{token_data.get('name', '?')}]: "
                            f"diagonal={_diagonal_break} expansion={_expansion_phase} "
                            f"price_chg={_price_chg_5m:.1f}% range_exp={_range_expansion} "
                            f"vol={vol_ratio:.1f}x (no resistance level)"
                        )
                    else:
                        logger.info(
                            f"   📊 BREAKOUT_NO_RESISTANCE [{token_data.get('name', '?')}]: "
                            f"vol={vol_ratio:.1f}x, resistance=0, diagonal={_diagonal_break}, "
                            f"expansion={_expansion_phase}, price_chg={_price_chg_5m:.1f}%, "
                            f"range_exp={_range_expansion} — no fallback"
                        )

                # ── Stage 2 structure guard + momentum override (Task #16) ──────
                # _s2_has_structure was computed before the momentum/structure split above.
                # Guard fires when there is NO structure AND the momentum fast-track did not
                # already confirm a breakout.
                #
                # MOMENTUM OVERRIDE RESTRICTED: vol≥1.8 + pressure≥60 alone is no longer
                # sufficient. Override is ONLY allowed when a forming pattern exists with
                # confidence >= 50 — momentum can accelerate a real structure but cannot
                # replace one.
                if not _s2_has_structure and not _breakout_confirmed:
                    _pat_stage_raw     = str(token_data.get('pattern_stage', '') or '')
                    _pat_conf_raw      = int(token_data.get('pattern_confidence', 0) or 0)
                    _momentum_override = (
                        vol_ratio >= 1.8
                        and pressure_score >= 60
                        and _pat_stage_raw == 'forming'
                        and _pat_conf_raw >= 50
                    )
                    if _momentum_override:
                        if METRICS_DB_AVAILABLE and metrics_db:
                            try:
                                metrics_db.add_rejection_reason('STAGE2_MOMENTUM_OVERRIDE')
                            except Exception:
                                pass
                        logger.info(
                            f"   ⚡ STAGE2_MOMENTUM_OVERRIDE [{token_data.get('name', '?')}]: "
                            f"no structure but vol={vol_ratio:.1f}x ≥1.8 + pressure={pressure_score} ≥60 — passing"
                        )
                    else:
                        if METRICS_DB_AVAILABLE and metrics_db:
                            try:
                                metrics_db.add_rejection_reason('STAGE2_NO_STRUCTURE')
                            except Exception:
                                pass
                        logger.info(
                            f"   ⏳ DEFER STAGE2_NO_STRUCTURE [{token_data.get('name', '?')}]: "
                            f"no pattern/trendline/support, vol={vol_ratio:.1f}x, pressure={pressure_score} — wait"
                        )
                        _log_eval_outcome(
                            token_data, 'NO_PATTERN', 'STAGE2_NO_STRUCTURE',
                            f"No pattern/trendline/support. vol={vol_ratio:.1f}x pressure={pressure_score}/100"
                        )
                        return {
                            'passed': False,
                            'defer_reason': (
                                f"STAGE2_NO_STRUCTURE: No bullish pattern, trendline, or support detected. "
                                f"Vol={vol_ratio:.1f}x pressure={pressure_score}/100. "
                                f"Wait for structure to form (ascending triangle, bull flag, or support hold)."
                            ),
                            'defer_resume_stage': 2,
                            'entry_score': 0,
                            'signal_tier': 'DEFER',
                            'entry_type': 'NONE',
                        }

                if vol_ratio >= 1.5 and _breakout_confirmed:
                    pattern_score    = 30
                    signal_type      = 'STRONG'
                    force_entry_type = 'BREAKOUT'
                    skip_stage4      = True
                else:
                    pattern_score = self._compute_structure_pattern_score(
                        confirmed_pattern, pattern_stage, pattern_confidence,
                        pressure_score, token_stage
                    )
                    signal_type = self._compute_signal_type(pattern_score, pressure_score)
            else:
                # ── Structure path: apply structure guard (Task #16) ─────────
                # Same logic as momentum path but no breakout_confirmed override.
                # MOMENTUM OVERRIDE RESTRICTED: same rule as momentum path —
                # requires a forming pattern with confidence >= 50.
                if not _s2_has_structure:
                    _pat_stage_raw         = str(token_data.get('pattern_stage', '') or '')
                    _pat_conf_raw          = int(token_data.get('pattern_confidence', 0) or 0)
                    _str_momentum_override = (
                        vol_ratio >= 1.8
                        and pressure_score >= 60
                        and _pat_stage_raw == 'forming'
                        and _pat_conf_raw >= 50
                    )
                    if _str_momentum_override:
                        if METRICS_DB_AVAILABLE and metrics_db:
                            try:
                                metrics_db.add_rejection_reason('STAGE2_MOMENTUM_OVERRIDE')
                            except Exception:
                                pass
                        logger.info(
                            f"   ⚡ STAGE2_MOMENTUM_OVERRIDE [{token_data.get('name', '?')}]: "
                            f"structure path, no structure but vol={vol_ratio:.1f}x ≥1.8 "
                            f"+ pressure={pressure_score} ≥60 — passing"
                        )
                    else:
                        if METRICS_DB_AVAILABLE and metrics_db:
                            try:
                                metrics_db.add_rejection_reason('STAGE2_NO_STRUCTURE')
                            except Exception:
                                pass
                        logger.info(
                            f"   ⏳ DEFER STAGE2_NO_STRUCTURE [{token_data.get('name', '?')}]: "
                            f"structure path, no pattern/trendline/support, "
                            f"vol={vol_ratio:.1f}x, pressure={pressure_score} — wait"
                        )
                        _log_eval_outcome(
                            token_data, 'NO_PATTERN', 'STAGE2_NO_STRUCTURE',
                            f"Structure path: no pattern/trendline/support. vol={vol_ratio:.1f}x pressure={pressure_score}/100"
                        )
                        return {
                            'passed': False,
                            'defer_reason': (
                                f"STAGE2_NO_STRUCTURE: No bullish pattern, trendline, or support detected. "
                                f"Vol={vol_ratio:.1f}x pressure={pressure_score}/100. "
                                f"Wait for structure to form (ascending triangle, bull flag, or support hold)."
                            ),
                            'defer_resume_stage': 2,
                            'entry_score': 0,
                            'signal_tier': 'DEFER',
                            'entry_type': 'NONE',
                        }
                pattern_score = self._compute_structure_pattern_score(
                    confirmed_pattern, pattern_stage, pattern_confidence,
                    pressure_score, token_stage
                )
                signal_type = self._compute_signal_type(pattern_score, pressure_score)

            if pattern_score < 15 and _s2_structure_score < 50:
                if METRICS_DB_AVAILABLE and metrics_db:
                    try:
                        metrics_db.add_rejection_reason('STAGE2_NO_PATTERN')
                    except Exception:
                        pass
                _log_eval_outcome(
                    token_data, 'NO_PATTERN', 'STAGE2_NO_PATTERN',
                    f"Pressure {pressure_score}/100, pattern={pattern_score}<15, structure={_s2_structure_score}<50"
                )
                return {
                    'passed': False,
                    'defer_reason': (
                        f"STAGE2_NO_PATTERN: pattern_score={pattern_score}<15, structure={_s2_structure_score}<50, "
                        f"pressure={pressure_score}/100. Wait for pattern or structure."
                    ),
                    'defer_resume_stage': 2,
                    'entry_score': 0,
                    'signal_tier': 'DEFER',
                    'entry_type': 'NONE',
                }
            # Persist Stage 2 outputs (for diagnostic logging only — never read back as cache)
            token_data['_s2_pattern_score']    = pattern_score
            token_data['pipeline_signal_type'] = signal_type
            token_data['_s2_skip_stage4']      = skip_stage4
            token_data['_s2_force_entry_type'] = force_entry_type

            # ── PATTERN_PIPELINE_CONFLICT monitor ───────────────────────────
            # Sanity check: if detector says DEFER but pipeline computed a non-NONE
            # signal_type, that is a logic error (should never happen after the
            # STAGE2_NO_BULLISH_PATTERN gate above — logs as a regression canary).
            _rpd = str(token_data.get('_raw_pattern_decision', 'DEFER'))
            if _rpd == 'DEFER' and signal_type != 'NONE':
                logger.warning(
                    f"   ⚠️ PATTERN_PIPELINE_CONFLICT [{token_data.get('name', '?')}]: "
                    f"detector=DEFER but pipeline signal_type={signal_type} — "
                    f"gate logic error, investigate immediately"
                )

        # ── Pressure contribution (0-28 pts) ──────────────────────────────────
        pressure_contribution = min(28, int(pressure_score * 0.30))

        # Task #17: Stage 2 pass counter (now Stage 2 always runs)
        if METRICS_DB_AVAILABLE and metrics_db:
            try:
                metrics_db.log_stage_passed(2)
            except Exception:
                pass

        # ── Stage 3: BINARY ENTRY TIMING FILTER (Apr 2026 v2) ──────────────
        # Stage 3 is a pure PASS/DEFER gate. No score influence.
        # Bad entry timing → DEFER. Good timing → PASS unchanged.
        # PND recovery / blow-off conditions → size_down (not score penalty).

        if resume_from_stage <= 3:
            _s3_name = token_data.get('name', '?')
            _s3_defer_reason = None

            try:
                _s3_closes = [float(c.get('close', 0) or 0) for c in (candle_data or []) if float(c.get('close', 0) or 0) > 0]
                _s3_current = _s3_closes[-1] if _s3_closes else 0
                _s3_res = float(
                    (chart_data.get('resistance_level', 0) if chart_data else 0) or
                    token_data.get('resistance_level', 0) or 0
                )
                _s3_sup = float(
                    (chart_data.get('support_level', 0) if chart_data else 0) or
                    token_data.get('support_level', 0) or 0
                )

                _s3_price_above_resistance = _s3_res > 0 and _s3_current > _s3_res
                if _s3_res > 0 and _s3_current > 0:
                    _res_dist_pct = ((_s3_res - _s3_current) / _s3_current) * 100
                    if 0 < _res_dist_pct < 3 and not _s3_price_above_resistance:
                        _s3_vol_ratio = float(
                            (chart_data.get('volume_ratio', 1.0) if chart_data else 1.0) or
                            token_data.get('volume_ratio', 1.0) or 1.0
                        )
                        _s3_has_partial_breakout = _s3_vol_ratio >= 1.3
                        if _s3_has_partial_breakout:
                            current_size = token_data.get('size_adjustment', 1.0)
                            token_data['size_adjustment'] = min(current_size, 0.5)
                            token_data['size_down_reasons'] = token_data.get('size_down_reasons', []) + ['NEAR_RESISTANCE_PARTIAL']
                            if 'conviction_penalty' not in token_data:
                                token_data['conviction_penalty'] = 0
                            token_data['conviction_penalty'] = token_data.get('conviction_penalty', 0) + 3
                            logger.info(
                                f"   ⚠️ STAGE3_NEAR_RESISTANCE_SIZE_DOWN [{_s3_name}]: {_res_dist_pct:.1f}% to resistance "
                                f"but vol={_s3_vol_ratio:.1f}x >= 1.3x — SIZE_DOWN 0.5x instead of DEFER"
                            )
                        else:
                            _s3_resistance_validated = bool(
                                (chart_data.get('resistance_validated', False) if chart_data else False) or
                                token_data.get('resistance_validated', False)
                            )
                            _s3_touch_count = int(
                                (chart_data.get('resistance_touch_count', 0) if chart_data else 0) or
                                token_data.get('resistance_touch_count', 0) or 0
                            )
                            _s3_confirmed_rejection = _s3_resistance_validated or _s3_touch_count >= 2
                            if _s3_confirmed_rejection:
                                _s3_defer_reason = (
                                    f"STAGE3_NEAR_RESISTANCE: price is {_res_dist_pct:.1f}% from "
                                    f"{'validated' if _s3_resistance_validated else str(_s3_touch_count) + '-touch'} "
                                    f"resistance, vol={_s3_vol_ratio:.1f}x < 1.3x — confirmed rejection zone"
                                )
                                logger.info(f"   ⛔ STAGE3_NEAR_RESISTANCE [{_s3_name}]: {_res_dist_pct:.1f}% to confirmed resistance — DEFER")
                            else:
                                current_size = token_data.get('size_adjustment', 1.0)
                                token_data['size_adjustment'] = min(current_size, 0.6)
                                token_data['size_down_reasons'] = token_data.get('size_down_reasons', []) + ['NEAR_UNCONFIRMED_RESISTANCE']
                                if 'conviction_penalty' not in token_data:
                                    token_data['conviction_penalty'] = 0
                                token_data['conviction_penalty'] = token_data.get('conviction_penalty', 0) + 2
                                logger.info(
                                    f"   ⚠️ STAGE3_NEAR_RESISTANCE_SIZE_DOWN [{_s3_name}]: {_res_dist_pct:.1f}% to unconfirmed resistance, "
                                    f"vol={_s3_vol_ratio:.1f}x — SIZE_DOWN 0.6x (not confirmed rejection)"
                                )

                if not _s3_defer_reason:
                    _is_breakout_entry = bool(
                        force_entry_type == 'BREAKOUT' or
                        token_data.get('entry_type') == 'BREAKOUT' or
                        (pipeline_path == 'MOMENTUM') or
                        (_s3_res > 0 and _s3_current > _s3_res)
                    )
                    if _is_breakout_entry and vol_ratio < 1.3:
                        _s3_defer_reason = (
                            f"STAGE3_WEAK_BREAKOUT: breakout entry but vol={vol_ratio:.1f}x < 1.3x — "
                            f"insufficient volume conviction, wait for confirmation"
                        )
                        logger.info(f"   ⛔ STAGE3_WEAK_BREAKOUT [{_s3_name}]: vol={vol_ratio:.1f}x < 1.3x — DEFER")

                if not _s3_defer_reason and _s3_res > 0 and _s3_sup > 0 and _s3_current > 0 and not _s3_price_above_resistance:
                    _upside_pct = ((_s3_res - _s3_current) / _s3_current) * 100
                    _downside_pct = ((_s3_current - _s3_sup) / _s3_current) * 100
                    if _upside_pct < 6 and _downside_pct > 15:
                        _s3_defer_reason = (
                            f"STAGE3_BAD_RR: upside={_upside_pct:.1f}% downside={_downside_pct:.1f}% — "
                            f"unfavorable risk/reward, wait for better entry"
                        )
                        logger.info(
                            f"   ⛔ STAGE3_BAD_RR [{_s3_name}]: "
                            f"upside={_upside_pct:.1f}% downside={_downside_pct:.1f}% — DEFER"
                        )

            except Exception as _s3_err:
                logger.debug(f"   Stage 3 entry timing calc error: {_s3_err}")

            if _s3_defer_reason:
                if METRICS_DB_AVAILABLE and metrics_db:
                    try:
                        metrics_db.add_rejection_reason('STAGE3_ENTRY_TIMING')
                    except Exception:
                        pass
                _log_eval_outcome(
                    token_data, 'S3', 'STAGE3_ENTRY_TIMING',
                    _s3_defer_reason[:500]
                )
                return {
                    'passed': False,
                    'defer_reason': _s3_defer_reason,
                    'defer_resume_stage': 3,
                    'entry_score': 0,
                    'signal_tier': 'DEFER',
                    'entry_type': 'NONE',
                }

            _pnd_recovery = int(token_data.get('s3_lifetime_pnd_penalty', 0) or 0)
            if _pnd_recovery > 0:
                current_size = token_data.get('size_adjustment', 1.0)
                token_data['size_adjustment'] = min(current_size, 0.5)
                token_data['size_down_reasons'] = token_data.get('size_down_reasons', []) + ['PND_RECOVERY']
                logger.info(f"   ⚠️ PND_RECOVERY_SIZE_DOWN [{_s3_name}]: size_adjustment=0.5x (recovery override)")

            _blowoff_flag = int(token_data.get('blow_off_hl_penalty', 0) or 0)
            if _blowoff_flag > 0:
                current_size = token_data.get('size_adjustment', 1.0)
                token_data['size_adjustment'] = min(current_size, 0.5)
                token_data['size_down_reasons'] = token_data.get('size_down_reasons', []) + ['BLOW_OFF_HL']
                logger.info(f"   ⚠️ BLOW_OFF_SIZE_DOWN [{_s3_name}]: size_adjustment=0.5x (higher-low caution)")

            token_data['s3_contextual_penalty'] = 0
            logger.info(f"   ✅ STAGE3_PASS [{_s3_name}]: entry timing acceptable")

        if resume_from_stage <= 3 and METRICS_DB_AVAILABLE and metrics_db:
            try:
                metrics_db.log_stage_passed(3)
            except Exception:
                pass

        # Stage 1 gate_penalty credit
        stage_gate_penalty = min(0.5, float(token_data.get('stage_gate_penalty', 0) or 0))
        stage_score_adj    = max(0.0, stage_score - stage_gate_penalty)

        # ── Structure bonus (Apr 2026 v2) ─────────────────────────────────────
        _struct_score = int(token_data.get('structure_score', 0) or 0)
        _structure_bonus = 15 if _struct_score >= 60 else (8 if _struct_score >= 40 else 0)

        # ── Final score (0-100) ────────────────────────────────────────────────
        # Stage 3 is now binary (PASS/DEFER) — no penalty subtraction.
        raw_score   = stage_score_adj + pattern_score + volume_score + pressure_contribution + _structure_bonus
        total_score = max(0, min(100, int(raw_score)))

        token_data['score_factors'] = {
            'stage': round(stage_score_adj, 1),
            'pattern': round(pattern_score, 1),
            'volume': round(volume_score, 1),
            'pressure': round(pressure_contribution, 1),
            'structure': _structure_bonus,
        }

        # Task #17: Log all-token pipeline score for distribution tracking
        if METRICS_DB_AVAILABLE and metrics_db:
            try:
                metrics_db.log_pipeline_score(total_score)
            except Exception:
                pass

        if STAGE4_BYPASS:
            if total_score >= 75:
                _bypass_tier = 'STRONG_BUY'
            elif total_score >= 60:
                _bypass_tier = 'BUY'
            else:
                _bypass_tier = 'SPECULATIVE'

            _bypass_entry = 'BREAKOUT'
            if force_entry_type:
                _bypass_entry = force_entry_type

            token_data['entry_score']          = total_score
            token_data['signal_tier']          = _bypass_tier
            token_data['entry_type']           = _bypass_entry
            token_data['pipeline_signal_type'] = signal_type
            if total_score >= 50:
                token_data['stage4_passed'] = True

            logger.info(
                f"   ⏩ STAGE4_BYPASS [{token_name}]: "
                f"score={total_score}/100 tier={_bypass_tier} type={_bypass_entry} | "
                f"stage={stage_score_adj:.0f} pat={pattern_score} vol={volume_score} "
                f"pressure={pressure_contribution} struct={_structure_bonus}"
            )
            _log_eval_outcome(
                token_data, 'S4', 'S4_BYPASS',
                f"score={total_score} tier={_bypass_tier} type={_bypass_entry} — Stage 4 bypassed, sent to AI"
            )
            return {
                'passed': True,
                'entry_score': total_score,
                'signal_tier': _bypass_tier,
                'entry_type':  _bypass_entry,
            }

        # ── Hard pattern gate before Stage 4 scoring ───────────────────────────
        # No token should reach Stage 4 without confirmed or forming bullish structure.
        # This catches any token that slipped past Stage 2 (e.g., via BREAKOUT fast-track)
        # but now has no pattern backing it up at scoring time.
        _s4_pattern_stage = str(token_data.get('pattern_stage', 'none') or 'none')
        _s4_pattern_conf  = int(token_data.get('pattern_confidence', 0) or 0)
        _s4_confirmed_pat = token_data.get('confirmed_pattern')
        _s4_structure_sc  = int(token_data.get('structure_score', 0) or 0)
        _s4_valid_stages  = ('forming', 'confirmed', 'breaking')

        _s4_has_pattern_or_structure = bool(
            _s4_confirmed_pat or
            _s4_pattern_stage in _s4_valid_stages or
            _s4_pattern_conf >= 45 or
            _s4_structure_sc >= 50
        )

        if not _s4_has_pattern_or_structure:
            _gate_reason = (
                f"conf={_s4_pattern_conf}<45, structure={_s4_structure_sc}<50, "
                f"stage={_s4_pattern_stage}, no confirmed pattern"
            )
            if METRICS_DB_AVAILABLE and metrics_db:
                try:
                    metrics_db.add_rejection_reason('NO_CONFIRMED_BULLISH_PATTERN_STAGE4')
                except Exception:
                    pass
            _log_eval_outcome(
                token_data, 'S4', 'STAGE4_NO_PATTERN',
                _gate_reason
            )
            return {
                'passed': False,
                'defer_reason': (
                    f"NO_CONFIRMED_BULLISH_PATTERN_STAGE4: {_gate_reason}. "
                    f"Returning to Stage 2 for full pattern re-evaluation."
                ),
                'defer_resume_stage': 2,
                'entry_score': total_score,
                'signal_tier': 'DEFER',
                'entry_type': 'NONE',
            }

        # ── Stage 4 zombie cap — evict tokens stuck in Stage 4 too long ────────
        _s4_reentries = int(token_data.get('stage4_reentries_count', 0) or 0)
        if _s4_reentries > 2:
            if METRICS_DB_AVAILABLE and metrics_db:
                try:
                    metrics_db.add_rejection_reason('STAGE4_ZOMBIE_EVICT')
                except Exception:
                    pass
            logger.info(
                f"   🧟 STAGE4_ZOMBIE_EVICT [{token_data.get('name', '?')}]: "
                f"stage4_reentries={_s4_reentries} > 2 — evicting to Stage 2"
            )
            _log_eval_outcome(
                token_data, 'S4', 'STAGE4_ZOMBIE_EVICT',
                f"stage4_reentries={_s4_reentries} > 2 — evicting to Stage 2"
            )
            token_data['stage4_reentries_count'] = 0  # Reset counter
            return {
                'passed': False,
                'defer_reason': (
                    f"STAGE4_ZOMBIE_EVICT: Token looped Stage 4 {_s4_reentries} times without entry. "
                    f"Full re-evaluation from Stage 2."
                ),
                'defer_resume_stage': 2,
                'entry_score': total_score,
                'signal_tier': 'DEFER',
                'entry_type': 'NONE',
            }
        # Increment Stage 4 re-entry counter for next loop
        token_data['stage4_reentries_count'] = _s4_reentries + 1

        # ── Stage 4 Final Decision (Apr 2026) ────────────────────────────────
        # Simple rule: score >= 50 → SEND SIGNAL. No hidden filters.
        # Score tier mapping:
        if total_score >= 50:
            token_data['stage4_passed'] = True
            logger.info(
                f"   🏁 STAGE4_PASSED [{token_data.get('name', '?')}]: "
                f"score={total_score}/100 — stage4_passed=True (downstream blocking disallowed)"
            )

        if total_score >= 75:
            signal_tier = 'STRONG_BUY'
        elif total_score >= 60:
            signal_tier = 'BUY'
        elif total_score >= 50:
            signal_tier = 'SPECULATIVE'
        else:
            _log_eval_outcome(
                token_data, 'LOW_SCORE', 'STAGE_SCORE_LOW',
                f"score {total_score}/100 below 50 (stage={stage_score_adj:.0f} pat={pattern_score} vol={volume_score} struct_bonus={_structure_bonus} pressure={pressure_contribution})"
            )
            return {
                'passed': False,
                'defer_reason': (
                    f"STAGE_SCORE_LOW: Entry score {total_score}/100 below 50pt minimum "
                    f"(stage={stage_score_adj:.0f} pattern={pattern_score} vol={volume_score} "
                    f"struct_bonus={_structure_bonus} pressure={pressure_contribution})."
                ),
                'defer_resume_stage': 2,
                'entry_score': total_score,
                'signal_tier': 'DEFER',
                'entry_type': 'NONE',
            }

        # ── Stage 4: Entry type ────────────────────────────────────────────────
        entry_type: str
        if force_entry_type:
            entry_type = force_entry_type
        elif skip_stage4:
            entry_type = 'BREAKOUT'
        else:
            _et = self._determine_pipeline_entry_type(token_data, chart_data, total_score)
            if _et == 'DEFER':
                # No valid trigger — STAGE4_ENTRY_TIMING defer (30s)
                if METRICS_DB_AVAILABLE and metrics_db:
                    try:
                        metrics_db.add_rejection_reason('STAGE4_ENTRY_TIMING')
                    except Exception:
                        pass
                # 🆕 Task #12: Surface specific young-downtrend reason if that gate fired
                _young_dt_reason = token_data.pop('_stage4_young_downtrend_defer', None)
                _defer_msg = (
                    f"STAGE4_ENTRY_TIMING: {_young_dt_reason} — re-check in 30s."
                    if _young_dt_reason else
                    f"STAGE4_ENTRY_TIMING: No SUPPORT/BREAKOUT/TREND trigger found "
                    f"(score={total_score}/100). Re-check in 30s for entry window."
                )
                if DEFER_AUDIT_AVAILABLE and defer_audit_logger:
                    try:
                        # Use whichever Stage 3 gate fired first (set via _s3_first_gate sentinel).
                        # YOUNG_DOWN, HOLDER, WYCKOFF etc. all set _s3_first_gate via the same
                        # first-gate-only sentinel in token_data — no special-case overrides needed.
                        _s4_defer_type = token_data.get('_s3_first_gate') or 'S4'
                        defer_audit_logger.log_defer(token_data, candle_data, _defer_msg, _s4_defer_type, chart_data)
                    except Exception:
                        pass
                _log_eval_outcome(
                    token_data, 'S4', 'STAGE4_ENTRY_TIMING',
                    f"score={total_score} — no SUPPORT/BREAKOUT/TREND trigger"
                )
                return {
                    'passed': False,
                    'defer_reason': _defer_msg,
                    'defer_resume_stage': 4,
                    'entry_score': total_score,
                    'signal_tier': 'DEFER',
                    'entry_type': 'NONE',
                }
            entry_type = _et

        token_data['entry_score']          = total_score
        token_data['signal_tier']          = signal_tier
        token_data['entry_type']           = entry_type
        token_data['pipeline_signal_type'] = signal_type

        # ── Breakout Quality Filter (Task #10) ────────────────────────────────
        # Applied AFTER entry_type is resolved — only fires for BREAKOUT entries.
        # Rejects fake breakouts (wicky candles), low-conviction volume, and
        # immediate post-breakout rejection patterns before the signal is issued.
        try:
            _bqf_passed, _bqf_reason, _bqf_defer = self._check_breakout_quality(
                candle_data, token_data, chart_data, entry_type
            )
            if not _bqf_passed:
                if METRICS_DB_AVAILABLE and metrics_db:
                    try:
                        _bqf_key = 'BQF_DEFER' if _bqf_defer else 'BQF_REJECT'
                        metrics_db.add_rejection_reason(_bqf_key)
                    except Exception:
                        pass
                if _bqf_defer:
                    _log_eval_outcome(token_data, 'S4', 'BQF_DEFER', (_bqf_reason or '')[:500])
                    return {
                        'passed': False,
                        'defer_reason': _bqf_reason,
                        'defer_resume_stage': 4,
                        'entry_score': total_score,
                        'signal_tier': 'DEFER',
                        'entry_type': 'NONE',
                    }
                else:
                    _log_eval_outcome(token_data, 'S4', 'BQF_REJECT', (_bqf_reason or '')[:500])
                    return {
                        'passed': False,
                        'defer_reason': _bqf_reason,
                        'defer_resume_stage': 2,
                        'entry_score': total_score,
                        'signal_tier': 'DEFER',
                        'entry_type': 'NONE',
                    }
        except Exception as _bqf_err:
            logger.error(f"   ❌ BQF call error: {_bqf_err}")
            # Non-fatal — proceed to issue signal even if BQF had an error

        logger.info(
            f"   ✅ PIPELINE [{token_name}]: "
            f"score={total_score}/100 tier={signal_tier} type={entry_type} | "
            f"stage={stage_score_adj:.0f} pat={pattern_score} vol={volume_score} "
            f"struct_bonus={_structure_bonus} pressure={pressure_contribution} "
            f"structure_score={_struct_score} "
            f"(resumed_from_stage={resume_from_stage})"
        )

        return {
            'passed': True,
            'entry_score': total_score,
            'signal_tier': signal_tier,
            'entry_type':  entry_type,
        }


# =============================================================================
# 🔥 IGNITION ENGINE v1.0 (Jan 10, 2026) - Expert-approved system
# =============================================================================

class IgnitionEngine:
    """
    Ignition Score System - Detects tokens about to pump
    
    Score 0-100 based on 4 pillars:
    - Energy (0-40): Volume spike, buyer pressure, trade velocity
    - Breakout (0-30): Range escape detection
    - Freshness (0-20): Kill old cycles
    - Supply (0-10): Holder concentration
    
    Decision thresholds:
    - ≥70: BUY → MODE_C (runner protection)
    - 55-69: BUY → MODE_B (standard)
    - <55: REJECT
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or GATE_CONFIG
        self._starvation_relaxed = False  # Track if we're in relaxed mode
        self._last_starvation_check = 0
    
    def _check_ai_starvation(self) -> bool:
        """
        🔧 Jan 22, 2026: AI Starvation Safety Valve (Expert recommendation)
        
        When social_passed >= 50/hour BUT ai_analyzed < 5/hour,
        the AI is being starved and thresholds need relaxing.
        
        Returns True if starvation detected and thresholds should be relaxed.
        """
        import time
        current_time = time.time()
        
        # Check at most once per minute to avoid spamming
        if current_time - self._last_starvation_check < 60:
            return self._starvation_relaxed
        self._last_starvation_check = current_time
        
        if not METRICS_DB_AVAILABLE or metrics_db is None:
            return False
        
        try:
            stats = metrics_db.get_current_stats()
            if not stats:
                return False
            
            social_passed = stats.get('social_passed', 0)
            ai_analyzed = stats.get('ai_analyzed', 0)
            
            # Starvation condition: Many tokens pass social but few reach AI
            if social_passed >= 50 and ai_analyzed < 5:
                if not self._starvation_relaxed:
                    logger.warning(f"🚨 AI STARVATION DETECTED: {social_passed} passed social but only {ai_analyzed} reached AI - RELAXING thresholds")
                    self._starvation_relaxed = True
                return True
            else:
                if self._starvation_relaxed:
                    logger.info(f"✅ AI starvation resolved: {ai_analyzed} tokens now reaching AI")
                    self._starvation_relaxed = False
                return False
                
        except Exception as e:
            logger.error(f"❌ Error checking AI starvation: {e}")
            return False
    
    def _get_relaxed_threshold(self, key: str, normal_value: float, relaxed_value: float) -> float:
        """Get threshold value - relaxed if in starvation mode"""
        if self._check_ai_starvation():
            return relaxed_value
        return normal_value
    
    def get_age_zone(self, token_age_minutes: float, market_cap: float = 0) -> Tuple[str, str]:
        """
        Contextual age zones (replaces hard 60-min minimum)
        
        Returns: (zone_name, zone_rule)
        - TOO_EARLY: <3 min, BLOCK
        - EARLY_ZONE: 3-25 min, STRICT_RULES (no vertical pumps)
        - CORE_ZONE: 10-90 min, STANDARD (main hunting zone)
        - MATURE_ZONE: 90-120 min, CAUTIOUS
        - LATE_ZONE: >120 min, BREAKOUT_ONLY
        """
        too_early = self.config.get('age_zone_too_early_min', 3)
        early_max = self.config.get('age_zone_early_max_min', 25)
        core_max = self.config.get('age_zone_core_max_min', 90)
        late_min = self.config.get('age_zone_late_min', 120)
        
        if token_age_minutes < too_early:
            return "TOO_EARLY", "BLOCK"
        elif token_age_minutes < early_max:
            return "EARLY_ZONE", "STRICT_RULES"
        elif token_age_minutes < core_max:
            return "CORE_ZONE", "STANDARD"
        elif token_age_minutes < late_min:
            return "MATURE_ZONE", "CAUTIOUS"
        else:
            return "LATE_ZONE", "BREAKOUT_ONLY"
    
    def check_dead_token(
        self,
        token_age_minutes: float,
        candle_data: Optional[List[Dict[str, Any]]],
        token_data: Dict[str, Any]
    ) -> Tuple[bool, str]:
        """
        Dead Token Filter - Block stagnant tokens that never pumped
        
        Block if:
        - Token age > 90 min
        - AND never exceeded +35% from first 15-min range
        
        Returns: (passed: bool, reason: str)
        """
        if not self.config.get('enable_dead_token_filter', True):
            return True, ""

        # Reset per-cycle flags so they never carry stale state into subsequent evaluations
        token_data['dt_volume_spike_bypass'] = False

        token_name = token_data.get('name', 'Unknown')
        age_threshold = self.config.get('dead_token_age_threshold_min', 90)
        
        normal_pump_threshold = self.config.get('dead_token_pump_threshold_pct', 15.0)
        relaxed_pump_threshold = 8.0  # Task #40: Lowered from 10% to 8% in starvation mode
        pump_threshold = self._get_relaxed_threshold('dead_token_pump', normal_pump_threshold, relaxed_pump_threshold)
        
        if token_age_minutes < age_threshold:
            return True, ""
        
        if not candle_data or len(candle_data) < 20:
            return True, ""
        
        try:
            first_15_candles = candle_data[:15]
            first_range_high = max(float(c.get('high', 0) or c.get('close', 0)) for c in first_15_candles if c)
            first_range_low = min(float(c.get('low', 0) or c.get('open', 0)) for c in first_15_candles if c and float(c.get('low', 0) or c.get('open', 0)) > 0)
            
            if first_range_high <= 0 or first_range_low <= 0:
                return True, ""
            
            all_prices = [float(c.get('high', 0) or c.get('close', 0)) for c in candle_data if c]
            max_price_ever = max(all_prices) if all_prices else 0
            
            if max_price_ever <= 0 or first_range_high <= 0:
                return True, ""
            
            max_gain_from_range = ((max_price_ever - first_range_high) / first_range_high) * 100
            
            token_data['dead_token_max_gain'] = max_gain_from_range
            
            if max_gain_from_range < pump_threshold:
                # 🔧 Task #20: Check for volume spike (revival signal) before deferring
                # If recent volume is spiking, the token may be reviving — use penalty path instead
                _dt_has_vol_spike = False
                try:
                    if candle_data and len(candle_data) >= 10:
                        _recent_vols = [float(c.get('volume', 0) or 0) for c in candle_data[-5:] if c]
                        _all10_vols = [float(c.get('volume', 0) or 0) for c in candle_data[-10:] if c]
                        _positive_vols = [v for v in _all10_vols if v > 0]
                        if _recent_vols and _positive_vols:
                            _sorted = sorted(_positive_vols)
                            _median_vol = _sorted[len(_sorted) // 2]
                            _max_recent = max(_recent_vols)
                            if _median_vol > 0 and _max_recent >= _median_vol * 1.5:
                                _dt_has_vol_spike = True
                except Exception:
                    pass

                if _dt_has_vol_spike:
                    reason = f"DEAD_TOKEN_VOL_SPIKE: +{max_gain_from_range:.1f}% ever (need ≥+{pump_threshold:.0f}%) but volume spike detected — revival signal"
                    logger.info(f"   ⚡ Dead Token [{token_name}]: vol spike detected → penalty path, not defer")
                    token_data['dt_volume_spike_bypass'] = True
                    return False, reason, 'PENALTY'

                reason = f"DEAD_TOKEN: Only +{max_gain_from_range:.1f}% gain ever (need ≥+{pump_threshold:.0f}%) - token never pumped"
                logger.warning(f"   🚫 Dead Token Filter [{token_name}]: {reason}")
                return False, reason, 'DEFER'
            
            logger.info(f"   ✅ Dead Token Filter [{token_name}]: Max gain +{max_gain_from_range:.1f}% (passed)")
            return True, ""
            
        except Exception as e:
            logger.error(f"   ❌ Dead Token Filter error: {e}")
            return True, ""
    
    def compute_ignition_score(
        self,
        token_data: Dict[str, Any],
        chart_data: Optional[Dict[str, Any]],
        candle_data: Optional[List[Dict[str, Any]]],
        holder_data: Optional[Dict[str, Any]] = None
    ) -> Tuple[int, Dict[str, Any]]:
        """
        Compute Ignition Score (0-100)
        
        Components:
        - Energy (0-40): Volume spike + buyer pressure + trade velocity
        - Breakout (0-30): Range escape detection
        - Freshness (0-20): Penalize old cycles
        - Supply (0-10): Holder concentration
        
        Returns: (score, breakdown_dict)
        """
        token_name = token_data.get('name', 'Unknown')
        breakdown = {
            'energy': 0,
            'breakout': 0,
            'freshness': 20,
            'supply': 0,
            'negative_override': False,
            'reasons': []
        }
        
        # =========================================================================
        # NEGATIVE OVERRIDE: Vertical pump + no base = score 0
        # =========================================================================
        wyckoff_has_base = token_data.get('wyckoff_has_base', True)
        wyckoff_pump_speed = token_data.get('wyckoff_pump_speed', 0)
        
        if wyckoff_pump_speed > 5 and not wyckoff_has_base:
            breakdown['negative_override'] = True
            breakdown['reasons'].append(f"NEGATIVE_OVERRIDE: Vertical pump ({wyckoff_pump_speed:.1f}%/min) with no base")
            logger.warning(f"   🔥 Ignition [{token_name}]: NEGATIVE OVERRIDE - Vertical pump without base → score=0")
            return 0, breakdown
        
        # =========================================================================
        # ENERGY (0-40 pts): Volume spike + buyer pressure + trade velocity
        # =========================================================================
        energy_score = 0
        
        vol_5min = token_data.get('volume_5min', 0) or token_data.get('vol_5min', 0) or 0
        vol_15min_avg = token_data.get('volume_15min_avg', 0) or (vol_5min * 0.5)
        
        if vol_15min_avg > 0:
            volume_ratio = vol_5min / vol_15min_avg
            if volume_ratio >= 2.0:
                energy_score += 15
                breakdown['reasons'].append(f"Volume spike: {volume_ratio:.1f}x (+15)")
        
        buy_volume = token_data.get('buy_volume', 0) or chart_data.get('buy_volume', 0) if chart_data else 0
        sell_volume = token_data.get('sell_volume', 0) or chart_data.get('sell_volume', 0) if chart_data else 0
        
        if sell_volume > 0:
            buyer_ratio = buy_volume / sell_volume
            if buyer_ratio >= 1.8:
                energy_score += 15
                breakdown['reasons'].append(f"Buyer pressure: {buyer_ratio:.1f}x (+15)")
        elif buy_volume > 0:
            energy_score += 10
            breakdown['reasons'].append("Strong buying, no sells (+10)")
        
        trades_5min = token_data.get('trades_5min', 0) or token_data.get('txns_5min', 0) or 0
        trades_baseline = token_data.get('trades_baseline', 10)
        
        if trades_baseline > 0 and trades_5min >= trades_baseline * 2:
            energy_score += 10
            breakdown['reasons'].append(f"Trade velocity: {trades_5min}/{trades_baseline} (+10)")
        
        liquidity = token_data.get('liquidity', 0) or token_data.get('liquidity_usd', 0) or 0
        if liquidity >= 50000:
            energy_score += 5
            breakdown['reasons'].append(f"Strong liquidity: ${liquidity:,.0f} (+5)")
        
        breakdown['energy'] = min(40, energy_score)
        
        # =========================================================================
        # BREAKOUT (0-30 pts): Range escape detection
        # =========================================================================
        breakout_score = 0
        
        if candle_data and len(candle_data) >= 15:
            first_15_candles = candle_data[:15]
            range_high = max(float(c.get('high', 0) or c.get('close', 0)) for c in first_15_candles if c)
            
            current_price = token_data.get('current_price', 0)
            if current_price <= 0 and candle_data:
                current_price = float(candle_data[-1].get('close', 0))
            
            if range_high > 0 and current_price > 0:
                breakout_pct = ((current_price - range_high) / range_high) * 100
                
                if breakout_pct >= 5:
                    breakout_score = 25
                    breakdown['reasons'].append(f"Strong breakout: +{breakout_pct:.1f}% above range (+25)")
                elif breakout_pct >= 2:
                    breakout_score = 15
                    breakdown['reasons'].append(f"Breakout: +{breakout_pct:.1f}% above range (+15)")
                elif breakout_pct >= 0:
                    breakout_score = 5
                    breakdown['reasons'].append(f"At range high (+5)")
                
                has_base = token_data.get('wyckoff_has_base', False)
                if breakout_pct >= 2 and has_base:
                    breakout_score = 30
                    breakdown['reasons'].append("Breakout with base formation (+30)")
        
        breakdown['breakout'] = min(30, breakout_score)
        
        # =========================================================================
        # FRESHNESS (0-20 pts): Penalize old cycles
        # =========================================================================
        freshness_score = 20
        
        token_age = token_data.get('token_age_minutes', 0) or 0
        
        if token_age > 120:
            freshness_score -= 10
            breakdown['reasons'].append(f"Old token: {token_age:.0f}min (-10)")
        elif token_age > 60:
            freshness_score -= 5
            breakdown['reasons'].append(f"Mature token: {token_age:.0f}min (-5)")
        
        current_price = token_data.get('current_price', 0)
        ath_price = token_data.get('ath_price', 0) or chart_data.get('ath_24h', 0) if chart_data else 0
        launch_price = token_data.get('launch_price', 0)
        
        if launch_price > 0 and current_price > 0:
            pump_from_launch = ((current_price - launch_price) / launch_price) * 100
            if pump_from_launch >= 300:
                freshness_score -= 10
                breakdown['reasons'].append(f"Already pumped {pump_from_launch:.0f}% (-10)")
        
        if ath_price > 0 and current_price > 0:
            ath_ratio = current_price / ath_price
            if ath_ratio < 0.5:
                freshness_score -= 10
                breakdown['reasons'].append(f"At {ath_ratio:.0%} of ATH (-10)")
        
        breakdown['freshness'] = max(0, freshness_score)
        
        # =========================================================================
        # SUPPLY (0-10 pts): Holder concentration
        # =========================================================================
        supply_score = 0
        
        if holder_data:
            top10_pct = holder_data.get('top10_concentration', 100)
            max_cluster = holder_data.get('max_cluster_pct', 0)
        else:
            top10_pct = token_data.get('top10_holder_pct', 100)
            max_cluster = token_data.get('max_cluster_pct', 0)
        
        if top10_pct <= 55:
            supply_score += 5
            breakdown['reasons'].append(f"Clean top10: {top10_pct:.0f}% (+5)")
        
        if max_cluster <= 25:
            supply_score += 5
            breakdown['reasons'].append(f"No large clusters (+5)")
        
        breakdown['supply'] = min(10, supply_score)
        
        # =========================================================================
        # FINAL SCORE
        # =========================================================================
        total_score = breakdown['energy'] + breakdown['breakout'] + breakdown['freshness'] + breakdown['supply']
        
        logger.info(f"   🔥 Ignition [{token_name}]: Score={total_score}/100 "
                   f"(E:{breakdown['energy']} B:{breakdown['breakout']} F:{breakdown['freshness']} S:{breakdown['supply']})")
        
        return total_score, breakdown
    
    def get_entry_mode(self, ignition_score: int) -> str:
        """
        Determine entry mode based on ignition score
        
        Returns: 'MODE_C', 'MODE_B', or 'REJECT'
        """
        threshold_c = self.config.get('ignition_score_threshold_mode_c', 70)
        threshold_b = self.config.get('ignition_score_threshold_mode_b', 55)
        
        if ignition_score >= threshold_c:
            return 'MODE_C'
        elif ignition_score >= threshold_b:
            return 'MODE_B'
        else:
            return 'REJECT'
    
    def check_straight_line_pump(
        self,
        candle_data: Optional[List[Dict[str, Any]]],
        token_data: Dict[str, Any]
    ) -> Tuple[bool, str]:
        """
        Block straight-line pumps without retest (EARLY/CORE zone rule)
        
        Runners almost always: break → pullback → then go
        Straight lines are exit ramps.
        
        Returns: (passed: bool, reason: str)
        """
        if not candle_data or len(candle_data) < 15:
            return True, ""
        
        token_name = token_data.get('name', 'Unknown')
        
        try:
            prices = [float(c.get('close', 0)) for c in candle_data[-20:] if c and float(c.get('close', 0)) > 0]
            
            if len(prices) < 10:
                return True, ""
            
            up_moves = 0
            down_moves = 0
            for i in range(1, len(prices)):
                if prices[i] > prices[i-1]:
                    up_moves += 1
                elif prices[i] < prices[i-1]:
                    down_moves += 1
            
            total_moves = up_moves + down_moves
            if total_moves == 0:
                return True, ""
            
            up_ratio = up_moves / total_moves
            
            total_gain = ((prices[-1] - prices[0]) / prices[0]) * 100 if prices[0] > 0 else 0
            
            if up_ratio > 0.85 and total_gain > 30:
                reason = f"STRAIGHT_LINE_PUMP: {up_ratio:.0%} up candles, +{total_gain:.1f}% gain - no pullback/retest"
                logger.warning(f"   🚫 Straight Line Check [{token_name}]: {reason}")
                return False, reason
            
            return True, ""
            
        except Exception as e:
            logger.error(f"   ❌ Straight line check error: {e}")
            return True, ""


ignition_engine = IgnitionEngine()


# Singleton instance
entry_gates = EntryGates()


def calculate_position_size_multiplier(
    ignition_score: int,
    structure_type: str,
    entry_mode: str,
    token_data: Dict[str, Any] = None
) -> Tuple[float, str]:
    """
    🔥 Jan 17, 2026: Conviction-Based Position Sizing
    🔧 Jan 20, 2026: Added SIZE_DOWN support for low ignition scores
    
    Determines position size multiplier based on ignition score and structure type.
    
    Position Sizing Rules:
    - Score ≥75 + TYPE_A (accumulation) = 1.0x (FULL SIZE)
    - Score 75-84 + TYPE_B = 0.75x
    - Score 65-74 + TYPE_A = 0.6x
    - Score 65-74 + TYPE_B = 0.5x (CAPPED)
    - Score 45-64 + any = 0.4x (minimum for MODE_B entry)
    - Score <45 + SIZE_DOWN = 0.25x (reduced size, not rejected)
    - MODE_C always gets 0.75x minimum (runner protection)
    
    Returns: (multiplier: float, display_text: str)
    """
    multiplier = 0.5  # Default
    
    # 🔥 Jan 20, 2026: Check for SIZE_DOWN from low ignition or expansion timeout
    has_size_penalty = False
    if token_data:
        has_size_penalty = token_data.get('ignition_size_penalty', False)
        if entry_mode == 'SIZE_DOWN':
            has_size_penalty = True
    
    # Normalize structure type
    struct = structure_type.upper() if structure_type else 'UNKNOWN'
    
    if ignition_score >= 75:
        if struct == 'TYPE_A':
            multiplier = 1.0
        elif struct == 'TYPE_B':
            multiplier = 0.75
        else:
            multiplier = 0.6
    elif ignition_score >= 65:
        if struct == 'TYPE_A':
            multiplier = 0.6
        elif struct == 'TYPE_B':
            multiplier = 0.5
        else:
            multiplier = 0.5
    elif ignition_score >= 45:
        # 🔧 Jan 20, 2026: Score 45-64 (new minimum for MODE_B entry)
        multiplier = 0.4
    else:
        # 🔧 Jan 20, 2026: Score <45 - SIZE_DOWN, reduced size instead of reject
        multiplier = 0.25
    
    # 🔥 Jan 20, 2026: Apply SIZE_DOWN penalty
    if has_size_penalty:
        multiplier = min(multiplier, 0.25)
        logger.info(f"   📉 SIZE_DOWN applied: multiplier capped at 0.25x")
    
    # MODE_C floor: runners get at least 0.75x (unless SIZE_DOWN)
    if entry_mode == 'MODE_C' and multiplier < 0.75 and not has_size_penalty:
        multiplier = 0.75
    
    # Convert to percentage range
    base_min = 3  # 3%
    base_max = 7  # 7%
    
    if multiplier >= 1.0:
        display = "5-7% portfolio (FULL SIZE)"
    elif multiplier >= 0.75:
        display = "4-6% portfolio"
    elif multiplier >= 0.6:
        display = "3-5% portfolio"
    elif multiplier >= 0.5:
        display = "2-4% portfolio"
    elif multiplier >= 0.4:
        display = "1-3% portfolio (cautious)"
    else:
        display = "0.5-1.5% portfolio (SIZE_DOWN)"
    
    return multiplier, display


def classify_entry_context(token_data: Dict[str, Any], chart_data: Dict[str, Any] = None) -> str:
    """
    Entry Context Classifier (Feb 20, 2026)
    Tags entries as SUPPORT_ENTRY, BREAKOUT_ENTRY, or MOMENTUM_ENTRY.
    This classification determines pullback tolerance in the exit system:
    - SUPPORT_ENTRY: Tight stops (entered near support, should hold)
    - BREAKOUT_ENTRY: Medium tolerance (entered on breakout, needs room)
    - MOMENTUM_ENTRY: Wide tolerance (entered during momentum, expect pullbacks)
    """
    try:
        support_proximity = (
            (chart_data.get('support_proximity', 'unknown') if chart_data else 'unknown') or
            token_data.get('support_proximity', 'unknown')
        )
        resistance_proximity = (
            (chart_data.get('resistance_proximity', 'unknown') if chart_data else 'unknown') or
            token_data.get('resistance_proximity', 'unknown')
        )
        distance_to_support = (
            (chart_data.get('distance_to_support_pct', 50) if chart_data else 50) or
            token_data.get('distance_to_support_pct', 50)
        )
        
        diagonal_breakout = (
            (chart_data.get('diagonal_breakout', False) if chart_data else False) or
            token_data.get('diagonal_breakout', False)
        )
        
        market_phase = (
            (chart_data.get('market_phase', 'UNKNOWN') if chart_data else 'UNKNOWN') or
            token_data.get('market_phase', 'UNKNOWN')
        )
        
        if support_proximity in ['near', 'at_support'] or distance_to_support < 5:
            entry_type = 'SUPPORT_ENTRY'
        elif diagonal_breakout or market_phase == 'EXPANSION':
            entry_type = 'BREAKOUT_ENTRY'
        elif distance_to_support > 20:
            entry_type = 'MOMENTUM_ENTRY'
        else:
            entry_type = 'BREAKOUT_ENTRY'
        
        token_data['entry_context'] = entry_type
        logger.info(f"   🏷️ Entry Context: {entry_type} (support_dist={distance_to_support:.1f}%, phase={market_phase})")
        
        return entry_type
    except Exception as e:
        logger.debug(f"Entry context classification failed: {e}")
        token_data['entry_context'] = 'BREAKOUT_ENTRY'
        return 'BREAKOUT_ENTRY'


def evaluate_entry(token_data: Dict[str, Any],
                   chart_data: Dict[str, Any] = None,
                   pattern_match_data: Dict[str, Any] = None) -> Tuple[bool, List[str], bool]:
    """
    Convenience function to evaluate entry gates
    
    Returns:
        Tuple of (passed: bool, rejection_reasons: List[str], is_hard_block: bool)
        
    🔥 Jan 3, 2026: Added is_hard_block return value
    - If is_hard_block=True, NO signal should be sent (not even LEARNING)
    - Hard blocks: RSI, Wyckoff, Continuation gate failures
    """
    # 🆕 Feb 20, 2026: Classify entry context before evaluating gates
    classify_entry_context(token_data, chart_data)
    
    return entry_gates.evaluate(token_data, chart_data, pattern_match_data)


def pre_ai_timing_gate(token_data: Dict[str, Any], candle_data: Optional[List[Dict[str, Any]]] = None) -> Tuple[bool, str]:
    """
    🔥 PRE-AI TIMING GATE (Jan 30, 2026) - LAYER 1.5
    
    This gate runs for ALL tokens RIGHT BEFORE AI analysis.
    It checks for downtrend patterns that should NOT bypass DEDE.
    
    Expert insight: RAM, Penguin, GCSI bypassed DEDE because Entry Gates
    are snapshot-based and only run at discovery. This gate runs EVERY TIME
    before AI analysis to catch tokens that slipped through.
    
    Logic (DEDE-Lite, stateless):
    - Check if lower-lows present
    - Check if momentum slope < 0 (price falling)
    - Check if no higher-low formed
    - If ALL three conditions met → DEFER (force DEDE path)
    
    BULLISH OVERRIDE (Jan 30, 2026):
    - Even in downtrend, allow PASS if:
      - Close above resistance (close > recent highs)
      - AND volume expanding (current volume > 1.5x average)
    - This catches legitimate V-reversals and post-rug recoveries
    
    CRITICAL RULES:
    - Never BLOCK, only DEFER
    - FAIL-DEFER on errors (not fail-open) - safety first
    - Thin and stateless (unlike full DEDE)
    
    Returns:
        (passed: bool, reason: str)
        - passed=True: Token can proceed to AI
        - passed=False: Token should be DEFERRED to DEDE queue
    """
    token_name = token_data.get('name', 'Unknown')
    
    # Get candle data from token_data if not provided
    if not candle_data:
        candle_data = token_data.get('candle_data') or token_data.get('chart_data', {}).get('candles', [])
    
    if not candle_data or len(candle_data) < 10:
        # 🔧 FAIL-DEFER: Not enough data = defer (don't buy weakness by accident)
        reason = "PRE_AI_TIMING_DEFER: Insufficient candle data for timing analysis"
        logger.warning(f"   🔻 Pre-AI Timing Gate [{token_name}]: {reason} ({len(candle_data) if candle_data else 0} candles), DEFER")
        return False, reason
    
    try:
        # Get last 10-15 candles for analysis
        recent_candles = candle_data[-15:] if len(candle_data) >= 15 else candle_data[-10:]
        
        # Extract lows, closes, highs, and volumes
        lows = [float(c.get('low', 0) or c.get('close', 0)) for c in recent_candles if c]
        closes = [float(c.get('close', 0)) for c in recent_candles if c]
        highs = [float(c.get('high', 0) or c.get('close', 0)) for c in recent_candles if c]
        volumes = [float(c.get('volume', 0) or 0) for c in recent_candles if c]
        
        if len(lows) < 5 or len(closes) < 5:
            # 🔧 FAIL-DEFER: Not enough data = defer (safety first)
            reason = "PRE_AI_TIMING_DEFER: Insufficient price data for analysis"
            logger.warning(f"   🔻 Pre-AI Timing Gate [{token_name}]: {reason}, DEFER")
            return False, reason
        
        # ============================================
        # CHECK 1: COUNT CONSECUTIVE LOWER-LOWS
        # 🔧 Jan 31, 2026: Relaxed from 2 to 3+ CONSECUTIVE lower-lows
        # "Messy early chop" (1-2 LLs) is not a downtrend - it's normal memecoin volatility
        # ============================================
        consecutive_lower_lows = 0
        max_consecutive = 0
        for i in range(1, len(lows)):
            if lows[i] > 0 and lows[i-1] > 0 and lows[i] < lows[i-1] * 0.99:  # 1% tolerance
                consecutive_lower_lows += 1
                max_consecutive = max(max_consecutive, consecutive_lower_lows)
            else:
                consecutive_lower_lows = 0  # Reset on non-lower-low
        
        # 🔧 RELAXED: Require 3+ CONSECUTIVE lower-lows (not just any 2)
        has_severe_lower_lows = max_consecutive >= 3
        
        # ============================================
        # CHECK 2: MOMENTUM SLOPE (SIGNIFICANT DROP?)
        # 🔧 Jan 31, 2026: Relaxed thresholds - only catch OBVIOUS falling knives
        # ============================================
        last_5_closes = closes[-5:]
        if len(last_5_closes) >= 5:
            price_change_pct = ((last_5_closes[-1] - last_5_closes[0]) / last_5_closes[0]) * 100 if last_5_closes[0] > 0 else 0
        else:
            price_change_pct = 0
        
        # Also check 8-candle slope for trend
        if len(closes) >= 8:
            slope_8 = ((closes[-1] - closes[-8]) / closes[-8]) * 100 if closes[-8] > 0 else 0
        else:
            slope_8 = 0
        
        # 🔧 RELAXED: Require 8-10% drop (not just 3-5%)
        # This only catches OBVIOUS falling knives, not normal pullbacks
        has_significant_drop = price_change_pct < -8 or slope_8 < -10
        
        # ============================================
        # CHECK 3: HIGHER-LOW CHECK (BULLISH STRUCTURE?)
        # ============================================
        has_higher_low = False
        for i in range(len(lows) - 4, len(lows) - 1):
            if i > 0 and lows[i] > lows[i-1] * 1.02:  # Higher low with 2% tolerance
                has_higher_low = True
                break
        
        # ============================================
        # CHECK 3.5: BEARISH STRUCTURE FILTER (Feb 2, 2026)
        # 🔥 NEW: Detect "under bearish trendline" pattern
        # Expert observation: CLAW, Pussycoin, SOL2, Epstein Inu all entered
        # under dominant bearish trendlines and only pumped AFTER breaking them
        # 
        # Proxy for trendline detection (simpler than diagonal lines):
        # - 3+ consecutive lower-highs in last 10 candles
        # - Price below 20-candle MA with negative slope
        # ============================================
        consecutive_lower_highs = 0
        max_consecutive_lh = 0
        for i in range(1, len(highs)):
            if highs[i] > 0 and highs[i-1] > 0 and highs[i] < highs[i-1] * 0.99:
                consecutive_lower_highs += 1
                max_consecutive_lh = max(max_consecutive_lh, consecutive_lower_highs)
            else:
                consecutive_lower_highs = 0

        # T001 (Mar 2026): Non-consecutive window count — catches bearish TLs interrupted by flat candles
        # e.g. LH → LH → flat → LH → LH scores max_consecutive=2 (misses), window_lh_count=4 (catches)
        window_highs = highs[-15:] if len(highs) >= 15 else highs
        window_lh_count = sum(
            1 for i in range(1, len(window_highs))
            if window_highs[i] > 0 and window_highs[i-1] > 0
            and window_highs[i] < window_highs[i-1] * 0.99
        )

        # T001 (Mar 2026): Lower-low window count — AND condition prevents ascending triangles being
        # classified as bearish (ascending triangle has lower highs but RISING lows).
        # Use 0.995 threshold (less noise-sensitive than 0.99 — avoids micro-dips triggering LL count)
        window_lows = lows[-15:] if len(lows) >= 15 else lows
        window_ll_count = sum(
            1 for i in range(1, len(window_lows))
            if window_lows[i] > 0 and window_lows[i-1] > 0
            and window_lows[i] < window_lows[i-1] * 0.995
        )

        # True bearish structure = lower highs AND lower lows (both ceiling dropping and floor crumbling)
        has_bearish_structure = (max_consecutive_lh >= 3 or window_lh_count >= 4) and window_ll_count >= 3

        # T001 (Mar 2026): Bearish Ceiling Pattern — PATTY fix
        # Distinguishes bearish ceiling (lower highs + FLAT lows) from ascending triangle (lower highs + RISING lows).
        # An ascending triangle has lower highs but the lows are steadily rising — that is a bullish coiling pattern,
        # not a bearish ceiling. Only classify as bearish ceiling when lows are flat or declining AND the
        # pattern has been forming for >= 10 candles (short LH sequences in 3-5 candles = noise, not structure).
        lows_are_rising = False
        if len(window_lows) >= 6:
            _n = len(window_lows)
            _first_half_avg  = sum(window_lows[:_n//2])  / (_n//2)
            _second_half_avg = sum(window_lows[_n//2:]) / (_n - _n//2)
            lows_are_rising = _first_half_avg > 0 and _second_half_avg > _first_half_avg * 1.03

        # Pattern span: distance from first to last lower-high in the sequence (in candle indices)
        lh_indices = [
            i for i in range(1, len(window_highs))
            if window_highs[i] > 0 and window_highs[i-1] > 0
            and window_highs[i] < window_highs[i-1] * 0.99
        ]
        pattern_span = (lh_indices[-1] - lh_indices[0]) if len(lh_indices) >= 2 else 0
        pattern_duration_ok = pattern_span >= 10  # Must span ≥10 candles to be structural

        has_bearish_ceiling = (
            (max_consecutive_lh >= 3 or window_lh_count >= 4)
            and not lows_are_rising
            and pattern_duration_ok
        )
        
        # Check if price is below declining moving average (20-candle MA per expert spec)
        price_below_declining_ma = False
        if len(closes) >= 15:  # Need enough candles for 20-period analysis
            # Calculate moving average (use available candles, up to 20)
            ma_period = min(20, len(closes))
            ma_current = sum(closes[-ma_period:]) / ma_period
            
            # Calculate older MA for slope
            older_period = min(10, len(closes) - 5)
            if older_period > 0 and len(closes) >= older_period + 5:
                ma_older = sum(closes[-(older_period + 5):-5]) / older_period
            else:
                ma_older = ma_current
            
            current_price = closes[-1] if closes else 0
            if ma_current > 0 and ma_older > 0:
                ma_slope = ((ma_current - ma_older) / ma_older) * 100
                # Price below declining MA = bearish
                if current_price < ma_current * 0.98 and ma_slope < -1:  # Below MA by 2%+ and MA declining 1%+
                    price_below_declining_ma = True
        
        # Combine: bearish structure = lower-highs + below declining MA
        # T001 (Mar 2026): Also include bearish ceiling (lower highs + flat lows + >= 10 candle span)
        is_under_bearish_trendline = (has_bearish_structure or has_bearish_ceiling) and price_below_declining_ma
        
        # ============================================
        # CHECK 4: BULLISH OVERRIDE (Jan 30, 2026)
        # Close above resistance + volume expansion = true trend shift
        # ============================================
        close_above_resistance = False
        volume_expanding = False
        
        if len(highs) >= 5 and len(closes) >= 1:
            # Resistance = max of last 5-10 highs (excluding current)
            resistance_high = max(highs[:-1]) if len(highs) > 1 else highs[0]
            current_close = closes[-1]
            
            # Close above resistance if current close > recent high peak
            if current_close > resistance_high * 1.01:  # 1% above resistance
                close_above_resistance = True
        
        if len(volumes) >= 5:
            # Volume expansion = current volume > 1.5x average
            avg_volume = sum(volumes[:-1]) / len(volumes[:-1]) if len(volumes) > 1 else volumes[0]
            current_volume = volumes[-1]
            
            if avg_volume > 0 and current_volume > avg_volume * 1.5:
                volume_expanding = True
        
        bullish_override = close_above_resistance and volume_expanding
        
        # ============================================
        # CHECK 5: VOLUME DECREASING (Jan 31, 2026)
        # 🔧 NEW: Only defer if volume is ALSO declining (no buying pressure)
        # ============================================
        volume_decreasing = False
        if len(volumes) >= 5:
            # Compare recent 3 candles vs previous 3 candles
            recent_vol_avg = sum(volumes[-3:]) / 3 if len(volumes) >= 3 else volumes[-1]
            older_vol_avg = sum(volumes[-6:-3]) / 3 if len(volumes) >= 6 else volumes[0]
            
            if older_vol_avg > 0 and recent_vol_avg < older_vol_avg * 0.8:  # 20% volume drop
                volume_decreasing = True
        
        # ============================================
        # DECISION: DEFER ON OBVIOUS FALLING KNIVES OR BEARISH STRUCTURE
        # 🔧 Jan 31, 2026: Relaxed - all 4 conditions must be met for falling knife
        # 🔥 Feb 2, 2026: Added bearish structure filter for trendline detection
        # ============================================
        # DEFER IF:
        # PATTERN 1 (Falling Knife):
        # - 3+ consecutive lower-lows (severe, not messy chop)
        # - 8-10% drop (significant, not normal pullback)
        # - No higher-low (no bullish structure)
        # - Volume decreasing (no buying pressure)
        # 
        # PATTERN 2 (Under Bearish Trendline) - NEW Feb 2:
        # - 3+ consecutive lower-highs
        # - Price below declining moving average
        # 
        # UNLESS: bullish override (close above resistance + volume expanding)
        
        is_obvious_falling_knife = (
            has_severe_lower_lows and      # 3+ consecutive lower-lows
            has_significant_drop and        # 8-10% drop
            not has_higher_low and          # No bullish structure
            volume_decreasing               # Volume declining
        )
        
        # 🔥 Feb 2, 2026: NEW - Defer if under bearish trendline structure
        is_bearish_entry = is_under_bearish_trendline and not has_higher_low
        
        # 🔥 Feb 6, 2026: EMERGING BEARISH TRENDLINE DETECTION (2-point system)
        # Catches Jerry/Black Trout patterns with only 2 lower-highs forming a projected line
        is_emerging_bearish_tl = False
        emerging_tl_reason = ''
        try:
            from chart_analyzer import ChartAnalyzer
            _chart_analyzer = ChartAnalyzer()
            emerging_tl_data = _chart_analyzer.detect_emerging_bearish_trendline(candles, current_price)
            if emerging_tl_data.get('emerging_bearish', False):
                distance = emerging_tl_data.get('distance_to_resistance_pct', 100)
                confidence = emerging_tl_data.get('confidence', 0)
                if distance < 15 and confidence > 0.5:
                    is_emerging_bearish_tl = True
                    emerging_tl_reason = f"EMERGING BEARISH TL: {distance:.1f}% from projected resistance (conf: {confidence:.0%})"
                    logger.warning(f"   ⚠️ [PRE-AI TIMING GATE | EMERGING BEARISH TL] {token_name}: {emerging_tl_reason}")
                elif distance < 20 and confidence > 0.7:
                    logger.info(f"   ⚠️ [PRE-AI TIMING GATE] {token_name}: Approaching potential bearish TL ({distance:.1f}% away) - reducing conviction")
                    if 'conviction_penalty' not in token_data:
                        token_data['conviction_penalty'] = 0
                    token_data['conviction_penalty'] = token_data.get('conviction_penalty', 0) + 2
            token_data['emerging_bearish_trendline'] = emerging_tl_data
        except Exception as e:
            logger.debug(f"Emerging bearish TL detection failed: {e}")
        
        # T003 (Mar 2026): Bearish trendline = DEFER (never hard block)
        # User decision: deferring allows DEDE to re-evaluate when the bearish TL breaks.
        # That breakout moment is often the best entry (DOH Market pattern).
        # HIGH confidence bearish TL → DEFER immediately.
        # MODERATE bearish TL → penalize bullish context score by -1 (already done above in detection).
        # Bullish override with impulse CAN override moderate bearish TL → falls through to normal gates.
        
        # Classify bearish trendline severity
        is_high_confidence_bearish_tl = is_bearish_entry  # 3+ lower highs + below declining MA
        is_moderate_bearish_tl = is_emerging_bearish_tl    # 2-point projection system

        if is_high_confidence_bearish_tl:
            if bullish_override:
                # Bullish override (close above resistance + volume expansion) CAN bypass moderate structure
                logger.info(f"   🚀 [PRE-AI TIMING GATE] {token_name}: Bearish TL but BULLISH OVERRIDE active — deferring for DEDE re-check with bullish signal")
            reason = (f"PRE_AI_TIMING_DEFER: BEARISH TRENDLINE - consec_LH={max_consecutive_lh}, "
                      f"window_LHs={window_lh_count}/15, window_LLs={window_ll_count}/15, "
                      f"has_bearish_ceiling={has_bearish_ceiling}, pattern_span={pattern_span}, "
                      f"price below declining MA → DEFER (waiting for bearish TL break and reversal)")
            logger.warning(f"   ⏳ [PRE-AI TIMING GATE | BEARISH TL DEFER] {token_name}: {reason}")
            token_data['pre_ai_timing_gate_analysis'] = {
                'consecutive_lower_lows': max_consecutive,
                'consecutive_lower_highs': max_consecutive_lh,
                'price_change_5min_pct': price_change_pct,
                'slope_8min_pct': slope_8,
                'has_higher_low': has_higher_low,
                'has_bearish_structure': has_bearish_structure,
                'is_under_bearish_trendline': is_under_bearish_trendline,
                'volume_decreasing': volume_decreasing,
                'close_above_resistance': close_above_resistance,
                'volume_expanding': volume_expanding,
                'is_bearish_entry': is_bearish_entry,
                'is_emerging_bearish_tl': is_emerging_bearish_tl,
                'decision': 'BEARISH_TL_DEFER'
            }
            token_data['pre_ai_timing_defer'] = True
            token_data['pre_ai_timing_hard_block'] = False
            token_data['pre_ai_timing_reason'] = reason
            token_data['defer_reason'] = reason
            token_data['defer_recheck'] = True
            return False, reason

        if is_moderate_bearish_tl:
            if bullish_override:
                # Volume impulse can override an emerging/moderate bearish TL
                logger.info(f"   🚀 [PRE-AI TIMING GATE | BULLISH OVERRIDE] {token_name}: Emerging bearish TL BUT bullish impulse override — PASS")
                token_data['pre_ai_timing_defer'] = False
            else:
                reason = (f"PRE_AI_TIMING_DEFER: {emerging_tl_reason} → DEFER (emerging bearish TL, "
                          f"watching for breakout above projected resistance)")
                logger.warning(f"   ⏳ [PRE-AI TIMING GATE | BEARISH TL DEFER] {token_name}: {reason}")
                token_data['pre_ai_timing_gate_analysis'] = {
                    'is_emerging_bearish_tl': is_emerging_bearish_tl,
                    'decision': 'EMERGING_BEARISH_TL_DEFER'
                }
                token_data['pre_ai_timing_defer'] = True
                token_data['pre_ai_timing_hard_block'] = False
                token_data['pre_ai_timing_reason'] = reason
                token_data['defer_reason'] = reason
                token_data['defer_recheck'] = True
                return False, reason
        
        # DEFER: Falling knives only (can be overridden by bullish signals)
        should_defer = is_obvious_falling_knife
        
        if should_defer:
            if bullish_override:
                logger.info(f"   🚀 [PRE-AI TIMING GATE | BULLISH OVERRIDE] {token_name}: Falling knife BUT close above resistance + volume expansion - PASS")
                
                token_data['pre_ai_timing_gate_analysis'] = {
                    'consecutive_lower_lows': max_consecutive,
                    'consecutive_lower_highs': max_consecutive_lh,
                    'price_change_5min_pct': price_change_pct,
                    'slope_8min_pct': slope_8,
                    'has_higher_low': has_higher_low,
                    'has_bearish_structure': has_bearish_structure,
                    'is_under_bearish_trendline': is_under_bearish_trendline,
                    'volume_decreasing': volume_decreasing,
                    'close_above_resistance': close_above_resistance,
                    'volume_expanding': volume_expanding,
                    'decision': 'PASS_BULLISH_OVERRIDE'
                }
                token_data['pre_ai_timing_defer'] = False
                
                return True, ""
            
            reason = f"PRE_AI_TIMING_DEFER: OBVIOUS falling knife - {max_consecutive} consecutive LLs, drop={price_change_pct:+.1f}%/5min, vol declining, no HL"
            
            logger.warning(f"   🔻 [PRE-AI TIMING GATE | DEFER] {token_name}: {reason}")
            
            token_data['pre_ai_timing_gate_analysis'] = {
                'consecutive_lower_lows': max_consecutive,
                'consecutive_lower_highs': max_consecutive_lh,
                'price_change_5min_pct': price_change_pct,
                'slope_8min_pct': slope_8,
                'has_higher_low': has_higher_low,
                'has_bearish_structure': has_bearish_structure,
                'is_under_bearish_trendline': is_under_bearish_trendline,
                'volume_decreasing': volume_decreasing,
                'close_above_resistance': close_above_resistance,
                'volume_expanding': volume_expanding,
                'is_obvious_falling_knife': is_obvious_falling_knife,
                'is_bearish_entry': is_bearish_entry,
                'is_emerging_bearish_tl': is_emerging_bearish_tl,
                'decision': 'DEFER'
            }
            token_data['pre_ai_timing_defer'] = True
            token_data['pre_ai_timing_reason'] = reason
            
            return False, reason
        
        # PASSED - no falling knife or bearish structure detected, proceed to AI
        logger.info(f"   ✅ [PRE-AI TIMING GATE | PASS] {token_name}: consecutive_LLs={max_consecutive}, consecutive_LHs={max_consecutive_lh}, drop={price_change_pct:+.1f}%, HL={has_higher_low}")
        
        token_data['pre_ai_timing_gate_analysis'] = {
            'consecutive_lower_lows': max_consecutive,
            'consecutive_lower_highs': max_consecutive_lh,
            'price_change_5min_pct': price_change_pct,
            'slope_8min_pct': slope_8,
            'has_higher_low': has_higher_low,
            'has_bearish_structure': has_bearish_structure,
            'is_under_bearish_trendline': is_under_bearish_trendline,
            'volume_decreasing': volume_decreasing,
            'is_obvious_falling_knife': is_obvious_falling_knife,
            'is_bearish_entry': is_bearish_entry,
            'decision': 'PASS'
        }
        token_data['pre_ai_timing_defer'] = False
        
        return True, ""
        
    except Exception as e:
        # 🔧 FAIL-DEFER: On error, defer (don't buy weakness by accident)
        reason = f"PRE_AI_TIMING_DEFER: Error during timing analysis - {str(e)[:50]}"
        logger.error(f"   ❌ Pre-AI Timing Gate error for {token_name}: {e} → DEFER")
        return False, reason


# =============================================================================
# 🔥 FAST EXPANSION BYPASS (Feb 3, 2026) - Expert-approved system
# =============================================================================
# Allows tokens showing clear expansion signals to bypass DEDE waiting queue
# 
# CRITERIA (3-of-4 required):
# 1. MANDATORY: 2+ higher-lows (bullish structure)
# PLUS any 2-of-3:
# 2. Volume surge (2x average)
# 3. Resistance reclaim (price above recent high)
# 4. Rising MA (price above rising 10-candle moving average)
#
# USE CASE: Prevents missing obvious runners while still filtering garbage
# =============================================================================

def check_fast_expansion_bypass(token_data: dict, config: dict = None) -> Tuple[bool, str, dict]:
    """
    🔥 Fast Expansion Bypass Check (Feb 3, 2026)
    
    Determines if a token in WAITING_FOR_EXPANSION or DEFER state
    should be fast-tracked to entry based on strong expansion signals.
    
    Args:
        token_data: Token data dict with OHLCV data
        config: Optional config override (uses GATE_CONFIG by default)
        
    Returns:
        Tuple of (bypass_granted, reason, analysis_dict)
    """
    if config is None:
        config = GATE_CONFIG
    
    token_name = token_data.get('name', 'UNKNOWN')
    
    # Check if feature is enabled
    if not config.get('enable_fast_expansion_bypass', True):
        return False, "Fast Expansion Bypass disabled", {}
    
    try:
        # Get OHLCV data
        candles = token_data.get('candles', token_data.get('ohlcv', []))
        if not candles or len(candles) < 10:
            return False, "Insufficient candle data", {}
        
        # Extract data
        closes = [c.get('close', c.get('c', 0)) for c in candles if isinstance(c, dict)]
        highs = [c.get('high', c.get('h', 0)) for c in candles if isinstance(c, dict)]
        lows = [c.get('low', c.get('l', 0)) for c in candles if isinstance(c, dict)]
        volumes = [c.get('volume', c.get('v', 0)) for c in candles if isinstance(c, dict)]
        
        if len(closes) < 10 or len(lows) < 10:
            return False, "Insufficient data after parsing", {}
        
        # ======================================================================
        # CRITERION 1 (MANDATORY): 2+ higher-lows (bullish structure)
        # ======================================================================
        min_higher_lows = config.get('fast_expansion_min_higher_lows', 2)
        higher_low_count = 0
        
        for i in range(1, len(lows)):
            if lows[i] > lows[i-1] * 1.01:  # 1% tolerance for higher-low
                higher_low_count += 1
        
        has_required_higher_lows = higher_low_count >= min_higher_lows
        
        if not has_required_higher_lows:
            analysis = {
                'higher_low_count': higher_low_count,
                'required': min_higher_lows,
                'decision': 'FAIL_MISSING_HIGHER_LOWS'
            }
            return False, f"Only {higher_low_count} higher-lows (need {min_higher_lows})", analysis
        
        # ======================================================================
        # CRITERION 2: Volume surge (2x average)
        # ======================================================================
        volume_surge = config.get('fast_expansion_volume_surge', 2.0)
        has_volume_surge = False
        
        if len(volumes) >= 5:
            avg_volume = sum(volumes[:-1]) / len(volumes[:-1]) if len(volumes) > 1 else volumes[0]
            current_volume = volumes[-1]
            
            if avg_volume > 0:
                volume_ratio = current_volume / avg_volume
                has_volume_surge = volume_ratio >= volume_surge
            else:
                volume_ratio = 0
        else:
            volume_ratio = 0
        
        # ======================================================================
        # CRITERION 3: Resistance reclaim (close above recent high)
        # ======================================================================
        resistance_reclaim_pct = config.get('fast_expansion_resistance_reclaim_pct', 1.0)
        has_resistance_reclaim = False
        
        if len(highs) >= 10 and len(closes) >= 1:
            # Resistance = max high from candles 5-15 ago (excluding recent 5)
            resistance_range = highs[max(0, len(highs)-15):max(0, len(highs)-5)]
            if resistance_range:
                resistance = max(resistance_range)
                current_close = closes[-1]
                
                if resistance > 0:
                    has_resistance_reclaim = current_close > resistance * (1 + resistance_reclaim_pct / 100)
            else:
                resistance = 0
        else:
            resistance = 0
        
        # ======================================================================
        # CRITERION 4: Rising MA (price above rising 10-candle moving average)
        # ======================================================================
        ma_slope_threshold = config.get('fast_expansion_ma_slope_threshold', 3.0)
        has_rising_ma = False
        
        if len(closes) >= 15:
            # Calculate current 10-candle MA
            ma_current = sum(closes[-10:]) / 10
            # Calculate older MA (5 candles back)
            ma_older = sum(closes[-15:-5]) / 10
            
            current_price = closes[-1]
            
            if ma_older > 0 and ma_current > 0:
                ma_slope = ((ma_current - ma_older) / ma_older) * 100
                # Rising MA: positive slope AND price above MA
                has_rising_ma = (ma_slope >= ma_slope_threshold and current_price > ma_current)
            else:
                ma_slope = 0
        else:
            ma_slope = 0
            ma_current = 0
        
        # ======================================================================
        # DECISION: 2+ higher-lows (mandatory) PLUS 2-of-3 criteria
        # ======================================================================
        secondary_criteria_count = sum([has_volume_surge, has_resistance_reclaim, has_rising_ma])
        
        # Build analysis dict
        analysis = {
            'higher_low_count': higher_low_count,
            'required_higher_lows': min_higher_lows,
            'has_required_higher_lows': has_required_higher_lows,
            'has_volume_surge': has_volume_surge,
            'volume_ratio': volume_ratio if 'volume_ratio' in dir() else 0,
            'has_resistance_reclaim': has_resistance_reclaim,
            'resistance': resistance if 'resistance' in dir() else 0,
            'current_close': closes[-1] if closes else 0,
            'has_rising_ma': has_rising_ma,
            'ma_slope': ma_slope if 'ma_slope' in dir() else 0,
            'ma_current': ma_current if 'ma_current' in dir() else 0,
            'secondary_criteria_count': secondary_criteria_count,
            'required_secondary': 2
        }
        
        # Need 2+ higher-lows AND 2-of-3 secondary criteria
        bypass_granted = has_required_higher_lows and secondary_criteria_count >= 2
        
        if bypass_granted:
            criteria_met = []
            if has_volume_surge:
                criteria_met.append(f"volume_surge ({volume_ratio:.1f}x)")
            if has_resistance_reclaim:
                criteria_met.append("resistance_reclaim")
            if has_rising_ma:
                criteria_met.append(f"rising_MA ({ma_slope:.1f}%)")
            
            reason = f"FAST_EXPANSION_BYPASS: {higher_low_count} HLs + {', '.join(criteria_met)}"
            analysis['decision'] = 'BYPASS_GRANTED'
            
            logger.info(f"🚀 [FAST EXPANSION BYPASS] {token_name}: GRANTED - {reason}")
        else:
            analysis['decision'] = 'BYPASS_DENIED'
            reason = f"Only {secondary_criteria_count}/3 secondary criteria (need 2)"
            
            logger.debug(f"   [FAST EXPANSION BYPASS] {token_name}: DENIED - {reason}")
        
        return bypass_granted, reason, analysis
        
    except Exception as e:
        logger.error(f"   ❌ Fast Expansion Bypass error for {token_name}: {e}")
        return False, f"Error: {str(e)[:50]}", {'decision': 'ERROR'}
