import os
import json
import time
import logging
import traceback
from datetime import datetime

logger = logging.getLogger(__name__)

MODEL_NAME = os.environ.get('AI_AGENT_MODEL', 'gpt-4o-mini')
API_TIMEOUT = 15
MAX_RETRIES = 1
FALLBACK_COOLDOWN = 300
MIN_CALL_INTERVAL = 2.0

_last_call_time = 0
_api_errors_recent = []
_fallback_mode = False
_fallback_activated_at = 0


def _get_client():
    try:
        from openai import OpenAI
        api_key = os.environ.get('OPENAI_API_KEY')
        if not api_key:
            logger.error("OPENAI_API_KEY not set")
            return None
        return OpenAI(api_key=api_key, timeout=API_TIMEOUT)
    except ImportError:
        logger.error("openai package not installed")
        return None


def _enforce_rate_limit():
    global _last_call_time
    now = time.time()
    elapsed = now - _last_call_time
    if elapsed < MIN_CALL_INTERVAL:
        time.sleep(MIN_CALL_INTERVAL - elapsed)
    _last_call_time = time.time()


def _track_api_error():
    global _api_errors_recent, _fallback_mode, _fallback_activated_at
    now = time.time()
    _api_errors_recent = [t for t in _api_errors_recent if now - t < 600]
    _api_errors_recent.append(now)
    if len(_api_errors_recent) >= 3:
        _fallback_mode = True
        _fallback_activated_at = now
        logger.error("AI_AGENT: 3+ API errors in 10 min — FALLBACK MODE ACTIVATED")


def _check_fallback_recovery():
    global _fallback_mode, _fallback_activated_at, _api_errors_recent
    if not _fallback_mode:
        return
    if time.time() - _fallback_activated_at > FALLBACK_COOLDOWN:
        logger.info("AI_AGENT: Attempting API recovery check...")
        _fallback_mode = False
        _api_errors_recent = []


def is_fallback_mode():
    _check_fallback_recovery()
    return _fallback_mode


def _system_classify_mode(ai_mode, mode_signals, quality, timing):
    ms = mode_signals or {}
    bo = ms.get('breakout_detected', False)
    vol = ms.get('volume_trend')
    alignment = ms.get('multi_tf_alignment', 0)
    bearish = ms.get('multi_tf_bearish_count', 0)
    nr = ms.get('near_resistance')
    structure = ms.get('structure_type', 'unknown')

    if ai_mode == 'SWING':
        if (bo and vol == 'expanding' and alignment >= 3
                and bearish == 0 and quality >= 70 and timing >= 65):
            return 'RUNNER', 'SYSTEM_UPGRADE_RUNNER_SIGNALS_MET'

    if ai_mode in ('SWING', 'RUNNER'):
        if (nr is True and not bo and vol in ('declining', 'steady')
                and structure != 'higher_lows'):
            return 'SCALP', 'SYSTEM_DOWNGRADE_WEAK_NEAR_RESISTANCE'

    if ai_mode == 'SWING':
        if bearish >= 3 and vol == 'declining':
            return 'SCALP', 'SYSTEM_DOWNGRADE_BEARISH_DECLINING'

    return ai_mode, None


# ─────────────────────────────────────────────────────────────────────────
# v1.6 (Apr 22, 2026): BUY-validator helpers
# ─────────────────────────────────────────────────────────────────────────
import re as _v16_re

# Setups eligible per lifecycle phase (PART 5 of v1.6 prompt)
_V16_PHASE_ELIGIBLE_SETUPS = {
    'PRE_BOND': {'MOMENTUM_INITIATION'},
    'JUST_BONDED': {'SUPPORT_BOUNCE', 'BREAKOUT'},
    'POST_BOND_MATURE': {'SUPPORT_BOUNCE', 'BREAKOUT', 'CONTINUATION', 'MOMENTUM_INITIATION'},
}

# Structural terms that satisfy the "STRUCTURAL" reasoning criterion (PART 6).
# Multi-word phrases stay as plain substrings; single words use word boundaries
# below to avoid false positives like "channel" matching "hl".
# Apr 23, 2026: expanded vocab to include trend/momentum/bullish/bearish so
# legit BUYs like "CONTINUATION at $X — confirmed uptrend" pass the validator.
_V16_STRUCTURAL_PHRASES = (
    'swing high', 'swing low', 'higher high', 'higher low',
    'lower high', 'lower low',
)
_V16_STRUCTURAL_WORD_RE = _v16_re.compile(
    r'\b(support|resistance|breakout|reaction|pullback|consolidation|'
    r'range|reclaim|continuation|hh|hl|lh|ll|'
    r'uptrend|downtrend|trend|bullish|bearish|momentum|reversal)\b',
    _v16_re.IGNORECASE,
)

# Patterns that satisfy the "EVIDENCE-BASED" reasoning criterion (PART 6)
# - "1.5x", "2x" volume multiples
# - "+15%", "12%" percentage moves
# - "3 candles", "5 candles" candle counts
# Apr 23, 2026: also accept qualitative evidence terms (high volume,
# strong volume, growing holders, expanding liquidity) since the model
# often describes evidence without a numeric multiplier.
_V16_EVIDENCE_RE = _v16_re.compile(
    r'(\d+(?:\.\d+)?\s*x\b|\d+(?:\.\d+)?\s*%|\d+\s*candle|\d+\s*holder|'
    r'\bvolume\s*\d|'
    r'\b(?:high|strong|expanding|growing|spiking|surging|elevated)[-\s]+'
    r'(?:volume|liquidity|holders?|buys?|interest|mcap|market\s*cap))',
    _v16_re.IGNORECASE,
)

# A specific price reference: either has a $ prefix (e.g. $0.12, $1.23, $48)
# or has 3+ decimals indicating a memecoin price (e.g. 0.000048).
_V16_PRICE_RE = _v16_re.compile(r'(\$\d+(?:\.\d+)?|\d*\.\d{3,})')


def _v16_reason_is_specific(reasoning):
    if not isinstance(reasoning, str) or not reasoning.strip():
        return False
    return bool(_V16_PRICE_RE.search(reasoning))


def _v16_reason_is_structural(reasoning):
    if not isinstance(reasoning, str):
        return False
    low = reasoning.lower()
    if any(phrase in low for phrase in _V16_STRUCTURAL_PHRASES):
        return True
    return bool(_V16_STRUCTURAL_WORD_RE.search(low))


def _v16_reason_has_evidence(reasoning):
    if not isinstance(reasoning, str):
        return False
    return bool(_V16_EVIDENCE_RE.search(reasoning))


def _v16_reason_has_banned_phrase(reasoning):
    try:
        from ai_prompt_templates import BANNED_REASONING_PHRASES
    except Exception:
        return False
    if not isinstance(reasoning, str):
        return False
    low = reasoning.lower()
    return any(phrase in low for phrase in BANNED_REASONING_PHRASES)


def _tag_override_reasoning(data, override_tag):
    """Prepend an [OVERRIDE: TAG] marker to reasoning so the override reason
    surfaces in downstream consumers (hourly report, AIDecision DB row).
    Apr 23, 2026: added so we can see WHICH validator killed each BUY without
    grepping logs."""
    try:
        orig = (data.get('reasoning') or '').strip()
        new_dec = data.get('decision', '?')
        old_dec = data.get('original_decision') or 'BUY'
        prefix = f"[{old_dec}→{new_dec}: {override_tag}] "
        if not orig.startswith('[') or override_tag not in orig:
            data['reasoning'] = prefix + orig
    except Exception:
        pass


def _v16_normalize_buy_fields(data):
    """Coerce v1.6 fields into canonical types/casing.

    setup_type → upper-case string in {SUPPORT_BOUNCE, BREAKOUT, CONTINUATION,
                                       MOMENTUM_INITIATION, NONE} or None
    lifecycle_phase → upper-case string in {PRE_BOND, JUST_BONDED,
                                            POST_BOND_MATURE} or None
    confluence_signals → list[str] of valid C1..C9 codes (de-duped, upper-case)
    entry_price / stop_price → float or None
    """
    try:
        from ai_prompt_templates import (
            VALID_SETUP_TYPES, VALID_LIFECYCLE_PHASES, VALID_CONFLUENCE_CODES,
        )
    except Exception:
        return

    raw_setup = data.get('setup_type')
    if isinstance(raw_setup, str):
        s = raw_setup.upper().strip()
        data['setup_type'] = s if s in VALID_SETUP_TYPES else None
    else:
        data['setup_type'] = None

    raw_phase = data.get('lifecycle_phase')
    if isinstance(raw_phase, str):
        p = raw_phase.upper().strip()
        data['lifecycle_phase'] = p if p in VALID_LIFECYCLE_PHASES else None
    else:
        data['lifecycle_phase'] = None

    raw_codes = data.get('confluence_signals')
    if isinstance(raw_codes, list):
        cleaned = []
        for c in raw_codes:
            if not isinstance(c, str):
                continue
            cu = c.upper().strip()
            if cu in VALID_CONFLUENCE_CODES and cu not in cleaned:
                cleaned.append(cu)
        data['confluence_signals'] = cleaned
    else:
        data['confluence_signals'] = []

    for fld in ('entry_price', 'stop_price'):
        v = data.get(fld)
        if v is None:
            data[fld] = None
            continue
        try:
            f = float(v)
            data[fld] = f if f > 0 else None
        except (TypeError, ValueError):
            data[fld] = None


def _v16_check_buy(data):
    """Run the 8 v1.6 BUY validators in priority order.

    Returns (ok: bool, reason: Optional[str]). Caller is responsible for
    coercing the decision when ok=False.
    """
    setup = data.get('setup_type')
    phase = data.get('lifecycle_phase')
    codes = data.get('confluence_signals') or []
    reasoning = data.get('reasoning', '')
    entry = data.get('entry_price')
    stop = data.get('stop_price')

    # 1. Setup must be present and not NONE
    if not setup or setup == 'NONE':
        return False, 'BUY_WITHOUT_SETUP'

    # 2. No banned phrase in reasoning
    if _v16_reason_has_banned_phrase(reasoning):
        return False, 'BANNED_PHRASE_IN_BUY_REASONING'

    # 3. Reasoning must satisfy at least 2 of 3 quality sub-checks (PART 6).
    # Apr 23, 2026: relaxed from ALL-3 to 2-of-3. The 3-of-3 rule was killing
    # legitimate BUYs (e.g. SOCK CONTINUATION at $X with high volume) where
    # the reasoning had a price + structural term but lacked a numeric
    # evidence multiplier. 2-of-3 keeps the discipline while allowing real
    # signals through.
    _reason_checks = [
        _v16_reason_is_specific(reasoning),
        _v16_reason_is_structural(reasoning),
        _v16_reason_has_evidence(reasoning),
    ]
    if sum(1 for ok in _reason_checks if ok) < 2:
        return False, 'REASONING_NOT_SPECIFIC'

    # 4. Lifecycle phase must be present
    if not phase:
        return False, 'MISSING_LIFECYCLE_PHASE'

    # 5. Setup must be eligible for the lifecycle phase (PART 5)
    eligible = _V16_PHASE_ELIGIBLE_SETUPS.get(phase, set())
    if setup not in eligible:
        return False, 'SETUP_PHASE_MISMATCH'

    # 6. Confluence floor — FULL conviction needs ≥2 codes (PART 7),
    #    HALF/QUARTER need ≥1.
    pos_size = (data.get('position_size') or '').upper()
    required_codes = 2 if pos_size == 'FULL' else 1
    if len(codes) < required_codes:
        return False, 'INSUFFICIENT_CONFLUENCE'

    # 7. Entry and stop prices must be non-null positive floats
    if entry is None or stop is None:
        return False, 'MISSING_PRICE_LEVELS'

    # 7b. Stop must be strictly below entry (long-only system).
    if stop >= entry:
        return False, 'STOP_DISTANCE_OUT_OF_BOUNDS'

    # 8. Stop distance must be in [4%, 15%]
    try:
        stop_distance_pct = (entry - stop) / entry * 100.0
    except (ZeroDivisionError, TypeError):
        return False, 'MISSING_PRICE_LEVELS'
    if stop_distance_pct < 4.0 or stop_distance_pct > 15.0:
        return False, 'STOP_DISTANCE_OUT_OF_BOUNDS'

    return True, None


def _v16_coerce_buy_to_wait(data, reason):
    """Demote a malformed BUY to WAIT, synthesizing minimal watch_details
    so the WAIT validator accepts the response. If no plausible
    invalidation_price can be synthesized, fall back to SKIP."""
    data['_v16_override_reason'] = reason
    data['original_decision'] = 'BUY'

    entry = data.get('entry_price')
    stop = data.get('stop_price')

    invalidation = None
    if isinstance(stop, (int, float)) and stop > 0:
        invalidation = float(stop)
    elif isinstance(entry, (int, float)) and entry > 0:
        invalidation = float(entry) * 0.92  # default 8% below entry

    if invalidation is None:
        # Cannot synthesize — fall through to SKIP so the response stays
        # well-formed for downstream consumers.
        data['decision'] = 'SKIP'
        _tag_override_reasoning(data, reason)
        return

    data['decision'] = 'WAIT'
    if not isinstance(data.get('watch_details'), dict):
        data['watch_details'] = {}
    data['watch_details'].setdefault('triggers', [{
        'type': 'volume_expansion',
        'price': float(entry) if isinstance(entry, (int, float)) else None,
        'volume_req': '1.5x average',
    }])
    data['watch_details']['invalidation_price'] = invalidation
    data['watch_details'].setdefault('max_wait_min', 20)
    _tag_override_reasoning(data, reason)


def _parse_and_validate(response_text, mode_signals=None):
    from ai_prompt_templates import VALID_TRIGGER_TYPES

    try:
        data = json.loads(response_text)
    except json.JSONDecodeError as e:
        return None, f"INVALID_JSON: {str(e)}"

    if isinstance(data.get('token_quality'), (int, float)):
        score = int(data['token_quality'])
        data['token_quality'] = {
            'score': score,
            'grade': _score_to_grade(score),
            'strengths': data.pop('quality_strengths', []),
            'weaknesses': data.pop('quality_weaknesses', []),
        }

    if isinstance(data.get('entry_timing'), (int, float)):
        score = int(data['entry_timing'])
        data['entry_timing'] = {
            'score': score,
            'grade': _score_to_grade(score),
            'structure': data.pop('timing_structure', ''),
            'momentum': data.pop('timing_momentum', ''),
            'risk_reward': data.pop('risk_reward', 'neutral'),
        }

    if 'decision' not in data:
        return None, "MISSING_FIELD:decision"

    if 'confidence' not in data:
        tq = data.get('token_quality', {})
        et = data.get('entry_timing', {})
        tq_score = tq.get('score', 0) if isinstance(tq, dict) else int(tq)
        et_score = et.get('score', 0) if isinstance(et, dict) else int(et)
        data['confidence'] = int((tq_score + et_score) / 2)

    if 'reasoning' not in data:
        data['reasoning'] = data.get('analysis', data.get('summary', 'No reasoning provided'))

    if data['decision'] not in ('BUY', 'WAIT', 'SKIP'):
        return None, f"INVALID_DECISION:{data['decision']}"

    data['confidence'] = int(data['confidence'])
    if not (0 <= data['confidence'] <= 100):
        data['confidence'] = max(0, min(100, data['confidence']))

    tq = data.get('token_quality', {})
    et = data.get('entry_timing', {})

    if not isinstance(tq, dict):
        tq = {'score': int(tq) if isinstance(tq, (int, float)) else 0}
        data['token_quality'] = tq
    if not isinstance(et, dict):
        et = {'score': int(et) if isinstance(et, (int, float)) else 0}
        data['entry_timing'] = et

    if 'score' not in tq:
        tq['score'] = 0
    if 'score' not in et:
        et['score'] = 0

    tq['score'] = int(tq.get('score', 0))
    et['score'] = int(et.get('score', 0))

    ANCHORED_SCORES = {72, 65, 70, 75, 68}
    if tq['score'] in ANCHORED_SCORES or et['score'] in ANCHORED_SCORES or data.get('confidence') in ANCHORED_SCORES:
        anchored_fields = []
        if tq['score'] in ANCHORED_SCORES:
            anchored_fields.append(f"quality={tq['score']}")
        if et['score'] in ANCHORED_SCORES:
            anchored_fields.append(f"timing={et['score']}")
        if data.get('confidence') in ANCHORED_SCORES:
            anchored_fields.append(f"confidence={data.get('confidence')}")
        logger.warning(f"ANCHORED_SCORE_DETECTED: {', '.join(anchored_fields)} — applying ±3 jitter to break anchoring")
        import random
        if tq['score'] in ANCHORED_SCORES:
            tq['score'] = max(0, min(100, tq['score'] + random.choice([-3, -2, -1, 1, 2, 3])))
        if et['score'] in ANCHORED_SCORES:
            et['score'] = max(0, min(100, et['score'] + random.choice([-3, -2, -1, 1, 2, 3])))
        if data.get('confidence') in ANCHORED_SCORES:
            data['confidence'] = max(0, min(100, int(data['confidence']) + random.choice([-3, -2, -1, 1, 2, 3])))
        data['_anchoring_detected'] = True

    if 'grade' not in tq:
        tq['grade'] = _score_to_grade(tq['score'])
    if 'grade' not in et:
        et['grade'] = _score_to_grade(et['score'])

    # 🆕 v1.6 (Apr 22, 2026): normalize new BUY-related fields BEFORE any
    # decision validators run. The WAIT→BUY backend override (deleted in
    # v1.6) used to live here — it created BUYs that bypassed the v1.6
    # quality-of-reasoning and structural-evidence requirements.
    _v16_normalize_buy_fields(data)

    if data['decision'] == 'BUY':
        v16_ok, v16_reason = _v16_check_buy(data)
        if not v16_ok:
            logger.warning(
                f"V16_VALIDATOR_BLOCK: BUY → demoted | reason={v16_reason} | "
                f"Q={tq['score']} T={et['score']} conf={data['confidence']} | "
                f"setup={data.get('setup_type')} phase={data.get('lifecycle_phase')} "
                f"confluence={data.get('confluence_signals')} "
                f"entry={data.get('entry_price')} stop={data.get('stop_price')}"
            )
            _v16_coerce_buy_to_wait(data, v16_reason)

    if data['decision'] == 'BUY':
        _val_override = None
        if tq['score'] < 55:
            logger.warning(f"VALIDATION_OVERRIDE: AI said BUY but quality={tq['score']} < 55 | timing={et['score']} conf={data['confidence']} → SKIP")
            _val_override = 'QUALITY_BELOW_55'
        elif et['score'] < 50:
            logger.warning(f"VALIDATION_OVERRIDE: AI said BUY but timing={et['score']} < 50 | quality={tq['score']} conf={data['confidence']} → SKIP")
            _val_override = 'TIMING_BELOW_50'
        elif data['confidence'] < 50:
            logger.warning(f"VALIDATION_OVERRIDE: AI said BUY but confidence={data['confidence']} < 50 | quality={tq['score']} timing={et['score']} → SKIP")
            _val_override = 'CONFIDENCE_BELOW_50'
        if _val_override:
            data['original_decision'] = 'BUY'
            data['decision'] = 'SKIP'
            data['_override_reason'] = _val_override
            _tag_override_reasoning(data, _val_override)

    if data['decision'] == 'BUY' and not data.get('position_size'):
        data['position_size'] = 'QUARTER'

    VALID_TP_MODES = {'SCALP', 'SWING', 'RUNNER'}
    raw_tp_mode = str(data.get('tp_mode', '')).upper().strip()
    if raw_tp_mode in VALID_TP_MODES:
        data['tp_mode'] = raw_tp_mode
    else:
        data['tp_mode'] = 'SWING'

    data['tp_mode_raw'] = data['tp_mode']
    data['tp_mode_override_reason'] = None

    if data['tp_mode'] == 'RUNNER':
        ms = mode_signals or {}
        override_reason = None
        has_breakout_combo = (ms.get('breakout_detected') and ms.get('volume_trend') == 'expanding')
        runner_quality_gate = 70 if has_breakout_combo else 75
        if tq['score'] < runner_quality_gate:
            override_reason = f'RUNNER_QUALITY_BELOW_{runner_quality_gate}'
        elif et['score'] < 65:
            override_reason = 'RUNNER_TIMING_BELOW_65'
        elif ms.get('volume_trend') == 'declining':
            override_reason = 'RUNNER_VOLUME_DECLINING'
        elif ms.get('multi_tf_bearish_count', 0) >= 2:
            override_reason = 'RUNNER_BEARISH_TFS_GTE_2'
        if override_reason:
            logger.warning(f"TP_MODE_OVERRIDE: RUNNER → SWING ({override_reason})")
            data['tp_mode'] = 'SWING'
            data['tp_mode_override_reason'] = override_reason

    system_mode, system_override = _system_classify_mode(
        data['tp_mode'], mode_signals, tq['score'], et['score']
    )
    if system_override:
        logger.warning(f"SYSTEM_MODE_OVERRIDE: {data['tp_mode']} → {system_mode} ({system_override})")
        data['tp_mode_override_reason'] = system_override
        data['tp_mode'] = system_mode

    ms_conf = mode_signals or {}
    _mc_bo = ms_conf.get('breakout_detected', False)
    _mc_vol = ms_conf.get('volume_trend')
    _mc_align = ms_conf.get('multi_tf_alignment', 0)
    _mc_bearish = ms_conf.get('multi_tf_bearish_count', 0)
    if data['tp_mode'] == 'RUNNER' and _mc_bo and _mc_vol == 'expanding' and _mc_align >= 3 and _mc_bearish == 0:
        data['mode_confidence'] = 'high'
    elif data['tp_mode'] == 'SCALP' and (_mc_bearish >= 2 or _mc_vol == 'declining'):
        data['mode_confidence'] = 'high'
    elif data['tp_mode'] == 'SWING':
        data['mode_confidence'] = 'medium'
    else:
        data['mode_confidence'] = 'low'

    if data['decision'] == 'BUY':
        ms = mode_signals or {}
        entry_block_reason = None
        nr = ms.get('near_resistance')
        bo = ms.get('breakout_detected', False)
        sup_dist = ms.get('support_distance_pct')
        res_dist = ms.get('resistance_distance_pct')
        downtrend = ms.get('downtrend_detected', False)
        downtrend_rsn = ms.get('downtrend_reason')

        # Continuation entry signals (per continuation_entry_spec.md §5.1, §12.1)
        ce_valid = bool(ms.get('continuation_entry_valid', False))
        ce_pattern = ms.get('continuation_pattern')
        ce_strength = ms.get('continuation_strength')
        near_support_flag = (sup_dist is not None and sup_dist < 8) and not downtrend

        # §12.1 entry priority: breakout > near_support > continuation
        if bo:
            entry_type_chosen = 'breakout'
        elif near_support_flag:
            entry_type_chosen = 'near_support'
        elif ce_valid:
            entry_type_chosen = 'continuation'
        else:
            entry_type_chosen = 'unknown'
        data['entry_type_chosen'] = entry_type_chosen
        data['entry_flags'] = {
            'near_support': near_support_flag,
            'breakout': bool(bo),
            'continuation': ce_valid,
        }

        # Feature flag — when off, behavior must be identical to legacy validator
        ce_feature_on = os.environ.get('USE_CONTINUATION_ENTRY', 'false').lower() == 'true'
        ext_threshold = 25 if ce_feature_on else 15
        ce_exempt = ce_feature_on and ce_valid

        # Hard blocks (continuation does NOT exempt these per §5.1)
        if downtrend and not bo and sup_dist is not None and sup_dist < 8:
            entry_block_reason = f'DOWNTREND_SUPPORT_BOUNCE_{downtrend_rsn}'
        elif nr is True and not bo:
            entry_block_reason = 'NEAR_RESISTANCE_NO_BREAKOUT'
        # Continuation-exempt blocks: EXTENDED_FROM_SUPPORT, MID_RANGE_NO_EDGE, BAD_RR_RATIO
        # Threshold loosened 15→25 only when feature flag is ON
        elif sup_dist is not None and sup_dist > ext_threshold and not bo and not ce_exempt:
            entry_block_reason = 'EXTENDED_FROM_SUPPORT'
        elif (sup_dist is not None and res_dist is not None
              and sup_dist > 8 and res_dist > 8 and not bo and not ce_exempt):
            entry_block_reason = 'MID_RANGE_NO_EDGE'
        elif (sup_dist is not None and res_dist is not None
              and sup_dist > 0 and res_dist > 0 and not ce_exempt):
            rr_ratio = res_dist / sup_dist
            if rr_ratio < 1.5:
                entry_block_reason = f'BAD_RR_RATIO_{rr_ratio:.1f}'

        # §12.6 WEAK tier elevated Q/T threshold check — ONLY when continuation is the chosen entry
        if (not entry_block_reason and ce_valid and ce_strength == 'WEAK'
                and entry_type_chosen == 'continuation'):
            try:
                from continuation_entry_detector import passes_weak_tier_score_threshold
                q_score = tq.get('score') if isinstance(tq, dict) else None
                t_score = et.get('score') if isinstance(et, dict) else None
                if q_score is None or t_score is None or not passes_weak_tier_score_threshold(q_score, t_score):
                    entry_block_reason = 'WEAK_CONTINUATION_INSUFFICIENT_SCORE'
            except Exception as _ce_e:
                logger.debug(f"WEAK tier threshold check error: {_ce_e}")

        # §12.6 position size cap for continuation tiers
        if not entry_block_reason and ce_valid and entry_type_chosen == 'continuation':
            existing_size = data.get('position_size', 'FULL')
            cap_reason = 'none'
            if ce_strength == 'WEAK':
                data['position_size'] = 'QUARTER'
                cap_reason = 'tier_weak_cap'
            elif ce_strength == 'MEDIUM' and existing_size == 'FULL':
                data['position_size'] = 'HALF'
                cap_reason = 'tier_medium_cap'
            data['position_size_cap_reason'] = cap_reason

        if entry_block_reason:
            ce_block = ms.get('continuation_block_reason')
            logger.warning(
                f"ENTRY_VALIDATION_BLOCK: BUY → SKIP | {entry_block_reason} "
                f"(nr={nr}, bo={bo}, sup={sup_dist}, res={res_dist}, downtrend={downtrend}, "
                f"ce_valid={ce_valid}, ce_pattern={ce_pattern}, ce_strength={ce_strength}, "
                f"ce_block={ce_block})"
            )
            data['decision'] = 'SKIP'
            data['_override_reason'] = entry_block_reason
        elif ce_valid and entry_type_chosen == 'continuation':
            logger.info(
                f"ENTRY_VALIDATION_PASS via CONTINUATION: pattern={ce_pattern} "
                f"tier={ce_strength} sup_dist={sup_dist} res_dist={res_dist} "
                f"size={data.get('position_size')}"
            )

    if data['decision'] == 'WAIT':
        wd = data.get('watch_details')
        if not wd:
            raw_triggers = data.get('wait_triggers', data.get('triggers', []))
            inv_price = data.get('invalidation_price')
            if raw_triggers or inv_price:
                wd = {'triggers': [], 'invalidation_price': inv_price}
                for rt in raw_triggers:
                    ttype = rt.get('type', rt.get('trigger', ''))
                    if ttype in VALID_TRIGGER_TYPES:
                        wd['triggers'].append({
                            'type': ttype,
                            'price': rt.get('price'),
                            'volume_req': rt.get('volume_req', rt.get('volume_requirement', '')),
                        })
                data['watch_details'] = wd

        # ── T1 (Apr 23 2026): WAIT_WITHOUT_TRIGGERS salvage ────────────────
        # Previously we returned None here, dropping the eval entirely. Now
        # we synthesize a default volume_expansion trigger so the WAIT joins
        # the wait queue and gets a chance to upgrade to BUY on real signal.
        if not wd or not wd.get('triggers'):
            reasoning_text = data.get('reasoning') or ''
            current_price = data.get('current_price') or data.get('entry_price')
            try:
                current_price = float(current_price) if current_price else None
            except (TypeError, ValueError):
                current_price = None

            price_match = _V16_PRICE_RE.search(reasoning_text)
            extracted_price = None
            if price_match:
                try:
                    extracted_price = float(price_match.group(1).lstrip('$'))
                except (TypeError, ValueError):
                    extracted_price = None
            trigger_price = extracted_price or current_price

            low_reason = reasoning_text.lower()
            if 'resistance' in low_reason or 'breakout' in low_reason:
                synth_type = 'breakout_above'
            elif 'support' in low_reason or 'pullback' in low_reason or 'reclaim' in low_reason:
                synth_type = 'pullback_to'
            else:
                synth_type = 'volume_expansion'
            if synth_type not in VALID_TRIGGER_TYPES:
                synth_type = next(iter(VALID_TRIGGER_TYPES))

            inv_price = wd.get('invalidation_price') if wd else None
            if inv_price is None and current_price:
                inv_price = current_price * 0.92
            if inv_price is None:
                # truly no price context — cannot salvage
                return None, "WAIT_WITHOUT_TRIGGERS"

            wd = wd or {}
            wd['triggers'] = [{
                'type': synth_type,
                'price': trigger_price,
                'volume_req': '1.5x average',
            }]
            wd['invalidation_price'] = inv_price
            wd.setdefault('max_wait_min', 20)
            data['watch_details'] = wd
            data['_wait_salvaged'] = True
            logger.warning(
                f"WAIT_WITHOUT_TRIGGERS_SALVAGED: synth_type={synth_type} "
                f"price={trigger_price} inv={inv_price}"
            )
        for trigger in wd['triggers']:
            raw_type = trigger.get('type', trigger.get('trigger', ''))
            if raw_type not in VALID_TRIGGER_TYPES:
                return None, f"INVALID_TRIGGER:{raw_type}"
            trigger['type'] = raw_type
        if 'invalidation_price' not in wd or wd['invalidation_price'] is None:
            return None, "WAIT_WITHOUT_INVALIDATION"

    if not tq.get('strengths'):
        tq['strengths'] = []
    if not tq.get('weaknesses'):
        tq['weaknesses'] = []
    if not et.get('rr_detail'):
        et['rr_detail'] = ''

    return data, "OK"


def _score_to_grade(score):
    if score >= 80:
        return 'A'
    elif score >= 60:
        return 'B'
    elif score >= 40:
        return 'C'
    return 'D'


def check_minimum_edge(ai_result, mode_signals):
    if not ai_result or ai_result.get('decision') != 'BUY':
        return True, None

    ms = mode_signals or {}
    quality = ai_result.get('token_quality', {}).get('score', 0)
    timing = ai_result.get('entry_timing', {}).get('score', 0)
    confidence = ai_result.get('confidence', 0)

    bearish = ms.get('multi_tf_bearish_count', 0)
    vol = ms.get('volume_trend')
    structure = ms.get('structure_type', 'unknown')

    if bearish >= 2 and vol == 'declining' and quality < 65:
        return False, 'CONFLICTING_SIGNALS'

    if structure in ('no_structure', 'unknown') and vol == 'declining':
        return False, 'NO_STRUCTURE_DECLINING_VOLUME'

    if 55 <= quality <= 59 and 50 <= timing <= 54 and confidence < 60:
        return False, 'MARGINAL_ALL_SCORES'

    return True, None


def _estimate_cost(input_tokens, output_tokens):
    input_cost = (input_tokens / 1_000_000) * 0.15
    output_cost = (output_tokens / 1_000_000) * 0.60
    return round(input_cost + output_cost, 6)


def _check_scalp_filter(mode_signals: dict):
    """
    SCALP-as-filter pre-BUY block (Part 4 §3.4).
    Returns (should_block: bool, reason: Optional[str]).

    Trigger A: 2+ bearish TFs AND near resistance
    Trigger B: near resistance AND no breakout AND volume declining
    Trigger C: 3+ bearish TFs AND volume declining
    """
    bearish = mode_signals.get('multi_tf_bearish_count', 0) or 0
    near_res = bool(mode_signals.get('near_resistance', False))
    breakout = bool(mode_signals.get('breakout_detected', False))
    vol_trend = mode_signals.get('volume_trend')

    if bearish >= 2 and near_res:
        return True, 'SCALP_FILTER_A_BEARISH_NEAR_RES'
    if near_res and (not breakout) and vol_trend == 'declining':
        return True, 'SCALP_FILTER_B_NEAR_RES_NO_BREAKOUT_DECLINING'
    if bearish >= 3 and vol_trend == 'declining':
        return True, 'SCALP_FILTER_C_HEAVY_BEARISH_DECLINING'
    return False, None


def evaluate_token(data_packet, previous_eval=None, trigger_info=None):
    from ai_prompt_templates import SYSTEM_PROMPT, PROMPT_VERSION, build_evaluation_prompt, build_reeval_prompt

    if is_fallback_mode():
        return {
            'decision': 'SKIP',
            'confidence': 0,
            'reasoning': 'AI agent in fallback mode — API errors',
            '_fallback': True,
            '_model': None,
            '_prompt_version': PROMPT_VERSION,
            '_api_cost': 0,
            '_ai_call_ms': 0,
        }

    client = _get_client()
    if not client:
        _track_api_error()
        return {
            'decision': 'SKIP',
            'confidence': 0,
            'reasoning': 'AI agent unavailable — no API key',
            '_fallback': True,
            '_model': None,
            '_prompt_version': PROMPT_VERSION,
            '_api_cost': 0,
            '_ai_call_ms': 0,
        }

    if previous_eval and trigger_info:
        user_content = build_reeval_prompt(data_packet, previous_eval, trigger_info)
    else:
        user_content = build_evaluation_prompt(data_packet)

    for attempt in range(1, MAX_RETRIES + 2):
        _enforce_rate_limit()
        call_start = time.time()

        try:
            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_content}
            ]

            if attempt > 1:
                messages.append({
                    "role": "user",
                    "content": "Your previous response was not valid JSON. Return ONLY the JSON object with all required fields: token_quality, entry_timing, lifecycle_phase, decision, setup_type, confluence_signals, confidence, reasoning. For BUY decisions also include entry_price and stop_price."
                })

            response = client.chat.completions.create(
                model=MODEL_NAME,
                messages=messages,
                temperature=0,
                max_tokens=800,
                response_format={"type": "json_object"}
            )

            call_ms = int((time.time() - call_start) * 1000)
            raw_text = response.choices[0].message.content

            input_tokens = response.usage.prompt_tokens if response.usage else 0
            output_tokens = response.usage.completion_tokens if response.usage else 0
            cost = _estimate_cost(input_tokens, output_tokens)

            parsed, status = _parse_and_validate(raw_text, mode_signals=data_packet.get('mode_signals', {}))

            if parsed and status == "OK":
                parsed['_mode_signals'] = data_packet.get('mode_signals', {})
                parsed['_model'] = MODEL_NAME
                parsed['_prompt_version'] = PROMPT_VERSION
                parsed['_api_cost'] = cost
                parsed['_ai_call_ms'] = call_ms
                parsed['_input_tokens'] = input_tokens
                parsed['_output_tokens'] = output_tokens

                # 🆕 Apr 17, 2026: Chart-anchored TP system (Phase 1, behind feature flag)
                # 1) SCALP-as-filter pre-BUY block (Part 4 §3.4 + Part 8 GAP #4 alignment)
                # 2) Attach tp_zones to BUY result so monitoring can use chart-anchored exits
                if os.environ.get('USE_CHART_ANCHORED_TP', 'false').lower() == 'true':
                    if parsed.get('decision') == 'BUY':
                        ms = data_packet.get('mode_signals', {}) or {}
                        scalp_blocked, scalp_reason = _check_scalp_filter(ms)
                        if scalp_blocked:
                            parsed['original_decision'] = 'BUY'
                            parsed['decision'] = 'SKIP'
                            parsed['skip_reason'] = scalp_reason
                            parsed.setdefault('reasoning', '')
                            parsed['reasoning'] = (
                                f"[BLOCKED_BY_SCALP_FILTER:{scalp_reason}] " + str(parsed['reasoning'])
                            )
                            logger.info(f"SCALP_FILTER_BLOCK: {scalp_reason}")

                    if parsed.get('decision') == 'BUY':
                        try:
                            from chart_resistance_detector import select_tp_zones, tp_selection_to_state_dict
                            zones_result = data_packet.get('chart_data', {}).get('zones_result')
                            entry_price = (
                                data_packet.get('market', {}).get('price', 0) or 0
                            )
                            if zones_result and entry_price > 0:
                                tp_sel = select_tp_zones(zones_result, entry_price)
                                parsed['tp_zones'] = tp_selection_to_state_dict(tp_sel)
                                logger.info(
                                    f"CHART_TP_ZONES: tp1={parsed['tp_zones']['tp1_price']} "
                                    f"tp2={parsed['tp_zones']['tp2_price']} "
                                    f"failsafe={parsed['tp_zones']['use_failsafe']}"
                                )
                            else:
                                # No zones available; mark explicit failsafe so downstream knows
                                parsed['tp_zones'] = {
                                    'tp1_price': None, 'tp2_price': None,
                                    'use_failsafe': True,
                                    'failsafe_reason': 'NO_ZONES_RESULT_AT_AGENT',
                                    'failsafe_tp1_roi': 35.0, 'failsafe_tp2_roi': 70.0,
                                    'tp1_merged': False,
                                }
                        except Exception as _e:
                            logger.warning(f"tp_zones attachment failed (non-fatal): {_e}")

                token_name = data_packet.get('token', {}).get('symbol', 'unknown')
                logger.info(
                    f"AI_DECISION: {token_name} → {parsed['decision']} "
                    f"(quality={parsed['token_quality']['score']}/{parsed['token_quality']['grade']}, "
                    f"timing={parsed['entry_timing']['score']}/{parsed['entry_timing']['grade']}, "
                    f"conf={parsed['confidence']}) [{call_ms}ms, ${cost:.4f}]"
                )
                return parsed
            else:
                logger.warning(f"AI_PARSE_FAIL attempt {attempt}: {status}")
                if attempt > MAX_RETRIES:
                    logger.error(f"AI_PARSE_FAIL: giving up after {attempt} attempts. Status: {status}")
                    return {
                        'decision': 'SKIP',
                        'confidence': 0,
                        'reasoning': f'AI parse failure: {status}',
                        '_parse_error': status,
                        '_raw_response': raw_text[:500] if raw_text else None,
                        '_model': MODEL_NAME,
                        '_prompt_version': PROMPT_VERSION,
                        '_api_cost': cost,
                        '_ai_call_ms': call_ms,
                    }

        except Exception as e:
            call_ms = int((time.time() - call_start) * 1000)
            error_str = str(e)
            logger.error(f"AI_API_ERROR attempt {attempt}: {error_str}")

            _track_api_error()

            if attempt > MAX_RETRIES:
                return {
                    'decision': 'SKIP',
                    'confidence': 0,
                    'reasoning': f'AI API error: {error_str[:200]}',
                    '_api_error': error_str[:500],
                    '_model': MODEL_NAME,
                    '_prompt_version': PROMPT_VERSION,
                    '_api_cost': 0,
                    '_ai_call_ms': call_ms,
                }

            time.sleep(5)

    return {
        'decision': 'SKIP',
        'confidence': 0,
        'reasoning': 'AI evaluation failed',
        '_model': MODEL_NAME,
        '_prompt_version': PROMPT_VERSION,
        '_api_cost': 0,
        '_ai_call_ms': 0,
    }
