"""
Task #13: Defer Audit System + Truth Layer

Records every Stage 3 (FK / DT) and Stage 4 (entry-timing) defer event with:
  1. Numeric trigger detail (falling_knife_analysis dict etc.)
  2. Five independent Truth Layer checks:
       - truth_trend         (last-5-close direction)
       - truth_hl_score      (-10 to +10, HH+HL vs LL+LH across last 10 candles)
       - truth_support_proximity (within 5% of last known support)
       - truth_pattern       (Ascending Triangle / Bull Flag / Higher-Low Only / NO_PATTERN)
       - truth_trendline_context (BELOW_RESISTANCE / ABOVE_SUPPORT / NEUTRAL)
  3. Bot expectation fields (stage, pattern, trend at defer time)
  4. Setup quality score (0-100)

Outcome tracking: every 30 minutes for 4 hours, simulates a simplified MODE B trade.
  TP1 at +20% (sell 30%), TP2 at +55% (sell 25%),
  SL at -15% if TP1 never hit, breakeven stop if TP1 hit, trailing -10% from peak after TP2.

Verdicts:
  WINNER_MISSED — max_roi >= +20%
  CORRECT_BLOCK — max_roi < +10% AND min_roi < -10%
  UNCLEAR       — everything else

Daily Telegram report at 8am Berlin:
  - Accuracy % by defer type (FK / DT / S4)
  - Root cause frequency (STAGE1_MISCLASSIFICATION / TREND_CONFLICT / STAGE3_TOO_STRICT / PATTERN_MISSED / CORRECT_DECISION)
  - Top 5 WINNER_MISSED with candlestick chart images
"""

import os
import io
import logging
import asyncio
import aiohttp
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional

logger = logging.getLogger("defer_audit")


# ─────────────────────────────────────────────────────────────────────────────
# Truth Layer helpers  (no entry_gates logic reused — fully independent)
# ─────────────────────────────────────────────────────────────────────────────

def _compute_trend(closes: list) -> str:
    """Last 5 closes: 3+ rising → UPTREND, 3+ falling → DOWNTREND, else NEUTRAL."""
    if len(closes) < 5:
        return 'NEUTRAL'
    last5 = closes[-5:]
    ups   = sum(1 for i in range(1, len(last5)) if last5[i] > last5[i - 1])
    downs = sum(1 for i in range(1, len(last5)) if last5[i] < last5[i - 1])
    if ups >= 3:
        return 'UPTREND'
    if downs >= 3:
        return 'DOWNTREND'
    return 'NEUTRAL'


def _compute_hl_score(candles: list) -> int:
    """
    Count HH+HL (bullish) vs LH+LL (bearish) candle-pair transitions across
    the last 10 candles.  Returns a score clipped to [-10, +10].
    """
    recent = candles[-10:] if len(candles) >= 10 else candles
    if len(recent) < 3:
        return 0
    highs = [float(c.get('high', c.get('close', 0))) for c in recent]
    lows  = [float(c.get('low',  c.get('close', 0))) for c in recent]
    bullish = 0
    bearish = 0
    for i in range(1, len(highs)):
        if highs[i] > highs[i - 1] and lows[i] > lows[i - 1]:
            bullish += 1
        elif highs[i] < highs[i - 1] and lows[i] < lows[i - 1]:
            bearish += 1
    return max(-10, min(10, bullish - bearish))


def _compute_support_proximity(token_data: dict, chart_data: Optional[dict]) -> bool:
    """Return True if current price is within 5% of a known support level."""
    for src in (chart_data, token_data):
        if not src:
            continue
        if src.get('support_proximity'):
            return True
        dist = src.get('distance_to_support_pct')
        if dist is not None:
            try:
                return abs(float(dist)) <= 5.0
            except (TypeError, ValueError):
                pass
    return False


def _compute_pattern(candles: list) -> str:
    """
    Heuristic pattern detection (independent of BullishPatternDetector):
      - ASCENDING_TRIANGLE: 2+ equal highs (±3%) + rising lows
      - BULL_FLAG: >20% prior move + shallow downward channel + decreasing volume
      - HIGHER_LOW_ONLY: two or more rising lows with no full pattern
      - NO_PATTERN: none of the above
    """
    if len(candles) < 10:
        return 'NO_PATTERN'
    recent  = candles[-15:] if len(candles) >= 15 else candles
    highs   = [float(c.get('high',   c.get('close', 0))) for c in recent]
    lows    = [float(c.get('low',    c.get('close', 0))) for c in recent]
    closes  = [float(c.get('close',  0))                 for c in recent]
    volumes = [float(c.get('volume', 0))                 for c in recent]

    # Ascending Triangle
    if len(highs) >= 6:
        peak = max(highs[-6:])
        equal_highs  = sum(1 for h in highs[-6:] if peak > 0 and abs(h - peak) / peak <= 0.03)
        lows_rising  = sum(1 for i in range(1, min(len(lows), 6))
                           if lows[-i] > lows[-i - 1] * 1.005) >= 2
        if equal_highs >= 2 and lows_rising:
            return 'ASCENDING_TRIANGLE'

    # Bull Flag
    if len(closes) >= 10 and closes[0] > 0:
        early_move = (max(closes[:5]) - closes[0]) / closes[0] * 100
        if early_move > 20:
            last5 = closes[-5:]
            if len(last5) >= 3:
                correction = (last5[-1] - max(last5)) / max(last5) * 100 if max(last5) > 0 else 0
                vol_dec    = (len(volumes) >= 5 and
                              volumes[-5] > 0 and volumes[-1] < volumes[-5] * 0.8)
                if correction > -15 and vol_dec:
                    return 'BULL_FLAG'

    # Higher Low Only
    if len(lows) >= 4:
        hl_count = sum(1 for i in range(1, len(lows)) if lows[i] > lows[i - 1] * 1.005)
        if hl_count >= 2:
            return 'HIGHER_LOW_ONLY'

    return 'NO_PATTERN'


def _compute_trendline_context(candles: list) -> str:
    """
    Uses proper line geometry from the last 3 local highs / lows:

    BELOW_RESISTANCE:
      - Last 3 local highs form a strictly descending sequence (each < previous),
        confirming a downward resistance trendline.
      - Project that line to the current candle index.
      - Current price is at or below the projected resistance line.

    ABOVE_SUPPORT:
      - Last 3 local lows form a strictly ascending sequence (each > previous),
        confirming an upward support trendline.
      - Project that line to the current candle index.
      - Current price is at or above the projected support line.

    NEUTRAL otherwise.
    """
    if len(candles) < 10:
        return 'NEUTRAL'
    recent = candles[-20:] if len(candles) >= 20 else candles
    n      = len(recent)
    highs  = [float(c.get('high',  c.get('close', 0))) for c in recent]
    lows   = [float(c.get('low',   c.get('close', 0))) for c in recent]
    closes = [float(c.get('close', 0))                  for c in recent]
    if not closes:
        return 'NEUTRAL'
    current_price = closes[-1]
    current_x     = n - 1  # index of the last candle

    # Collect (index, value) for local highs and lows
    local_highs_iv: list = []
    local_lows_iv:  list = []
    for i in range(1, n - 1):
        if highs[i] > highs[i - 1] and highs[i] >= highs[i + 1]:
            local_highs_iv.append((i, highs[i]))
        if lows[i] < lows[i - 1] and lows[i] <= lows[i + 1]:
            local_lows_iv.append((i, lows[i]))

    # ── Resistance check (last 3 local highs form descending line) ────────────
    if len(local_highs_iv) >= 3:
        lh = local_highs_iv[-3:]            # [(x0,y0), (x1,y1), (x2,y2)]
        y_vals = [y for _, y in lh]
        if y_vals[0] > y_vals[1] > y_vals[2]:  # strictly descending
            # Slope from first to last pivot
            x0, y0 = lh[0]
            x2, y2 = lh[2]
            dx = x2 - x0
            if dx > 0:
                slope = (y2 - y0) / dx
                projected = y2 + slope * (current_x - x2)
                if current_price <= projected:
                    return 'BELOW_RESISTANCE'

    # ── Support check (last 3 local lows form ascending line) ─────────────────
    if len(local_lows_iv) >= 3:
        ll = local_lows_iv[-3:]             # [(x0,y0), (x1,y1), (x2,y2)]
        y_vals = [y for _, y in ll]
        if y_vals[0] < y_vals[1] < y_vals[2]:  # strictly ascending
            x0, y0 = ll[0]
            x2, y2 = ll[2]
            dx = x2 - x0
            if dx > 0:
                slope = (y2 - y0) / dx
                projected = y2 + slope * (current_x - x2)
                if current_price >= projected:
                    return 'ABOVE_SUPPORT'

    return 'NEUTRAL'


def _compute_setup_quality(trend: str, hl_score: int, pattern: str, candles: list) -> int:
    """
    0–100 composite score across four equal dimensions (+25 each):
      1. Trend–structure alignment
      2. Structure clarity (|hl_score|)
      3. Pattern clarity
      4. Volume confirmation (rising volume in last 5 candles)
    """
    score = 0

    # 1. Trend alignment
    if trend == 'UPTREND' and hl_score > 0:
        score += 25
    elif trend == 'DOWNTREND' and hl_score < 0:
        score += 25
    elif trend == 'NEUTRAL' and abs(hl_score) <= 2:
        score += 12

    # 2. Structure clarity
    score += min(int(abs(hl_score) * 2.5), 25)

    # 3. Pattern clarity
    pattern_pts = {
        'ASCENDING_TRIANGLE': 25,
        'BULL_FLAG':          20,
        'HIGHER_LOW_ONLY':    10,
        'NO_PATTERN':          0,
    }
    score += pattern_pts.get(pattern, 0)

    # 4. Volume confirmation
    if candles and len(candles) >= 5:
        vols = [float(c.get('volume', 0)) for c in candles[-5:] if c]
        if len(vols) >= 3 and vols[0] > 0:
            if vols[-1] > vols[0] * 1.1:
                score += 25
            else:
                score += 10

    return min(100, score)


def compute_truth_layer(candle_data: Optional[list],
                        token_data: dict,
                        chart_data: Optional[dict] = None) -> dict:
    """
    Run all 5 Truth Layer checks on the provided candle data.
    Returns a dict with keys matching DeferAuditLog columns.
    Safe to call with None / empty candle_data — returns neutral defaults.
    """
    if not candle_data:
        return {
            'truth_trend':             'NEUTRAL',
            'truth_hl_score':          0,
            'truth_support_proximity': False,
            'truth_pattern':           'NO_PATTERN',
            'truth_trendline_context': 'NEUTRAL',
            'setup_quality_score':     0,
        }

    closes = [float(c.get('close', 0)) for c in candle_data if c]

    trend   = _compute_trend(closes)
    hl_sc   = _compute_hl_score(candle_data)
    sup_prx = _compute_support_proximity(token_data, chart_data)
    pattern = _compute_pattern(candle_data)
    tl_ctx  = _compute_trendline_context(candle_data)
    quality = _compute_setup_quality(trend, hl_sc, pattern, candle_data)

    return {
        'truth_trend':             trend,
        'truth_hl_score':          hl_sc,
        'truth_support_proximity': sup_prx,
        'truth_pattern':           pattern,
        'truth_trendline_context': tl_ctx,
        'setup_quality_score':     quality,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Task #19: Contextual FK / DT sub-tag helpers
# ─────────────────────────────────────────────────────────────────────────────

def _fk_sub_tags(record) -> list:
    """
    Derive specific why-was-the-FK-block-wrong tags from saved defer data.
    Returns a list of zero or more tag strings (appended to root_causes_json).

    Tags:
      FK_NOT_A_KNIFE          — lower_low_count was below the FK threshold (≤2),
                                so the block fired on a shallow dip, not a real knife.
      FK_SHAKEOUT_MISREAD     — token was in accumulation/shakeout stage but FK fired anyway;
                                likely a healthy pullback misread as a knife.
      FK_BULLISH_PATTERN_PRESENT — truth layer detected a bullish chart pattern at defer time,
                                confirming the signal was actually buying structure.
      FK_VOLUME_ACCUMULATION  — candle data shows volume increasing during the alleged knife
                                (accumulation signature, not distribution).
    """
    tags = []
    detail = record.defer_detail_json or {}
    candles = record.candles_json or []

    # FK_NOT_A_KNIFE: lower_low_count below the standard FK threshold (3)
    ll_count = detail.get('lower_low_count', None)
    if ll_count is not None:
        try:
            if int(ll_count) <= 2:
                tags.append('FK_NOT_A_KNIFE')
        except (TypeError, ValueError):
            pass

    # FK_SHAKEOUT_MISREAD: shakeout exemption was active (has_higher_low=True in defer_detail_json)
    # but the FK gate still fired (e.g. young-token override or lower_low threshold hit).
    # Falls back to lifecycle stage heuristic when has_higher_low key is absent.
    has_higher_low = detail.get('has_higher_low', None)
    if has_higher_low is True:
        tags.append('FK_SHAKEOUT_MISREAD')
    elif has_higher_low is None:
        # Fallback: infer from lifecycle stage when defer context doesn't include the field
        bot_stage = (record.bot_lifecycle_stage or '').lower()
        if bot_stage in ('accumulation', 'shakeout', 'pre_breakout_pressure'):
            tags.append('FK_SHAKEOUT_MISREAD')

    # FK_BULLISH_PATTERN_PRESENT: truth layer found a bullish pattern
    truth_pat = (record.truth_pattern or '').upper()
    if truth_pat and truth_pat not in ('NO_PATTERN', 'NONE', ''):
        tags.append('FK_BULLISH_PATTERN_PRESENT')

    # FK_VOLUME_ACCUMULATION: last 5 candles show rising volume during the "knife"
    if len(candles) >= 5:
        try:
            vols = [float(c.get('volume', 0) or 0) for c in candles[-5:] if c]
            if len(vols) >= 4:
                rising = sum(1 for i in range(1, len(vols)) if vols[i] > vols[i - 1])
                if rising >= 3:
                    tags.append('FK_VOLUME_ACCUMULATION')
        except Exception:
            pass

    return tags


def _dt_sub_tags(record) -> list:
    """
    Derive specific why-was-the-DT-block-wrong tags for Dead-Token defers.

    Tags:
      DT_RECOVERING     — price was already bouncing (truth trend is UPTREND or
                          truth_hl_score > 0) at defer time.
      DT_VOLUME_SPIKE   — a volume anomaly (spike > 2× median) is visible in saved
                          candle data, suggesting a genuine re-ignition was in progress.
    """
    tags = []
    candles = record.candles_json or []

    # DT_RECOVERING: truth layer says uptrend or positive HL score
    truth_trend = (record.truth_trend or '').upper()
    truth_hl    = record.truth_hl_score or 0
    if truth_trend == 'UPTREND' or (isinstance(truth_hl, (int, float)) and truth_hl > 0):
        tags.append('DT_RECOVERING')

    # DT_VOLUME_SPIKE: any candle volume > 2× median of the snapshot
    if len(candles) >= 5:
        try:
            vols = sorted([float(c.get('volume', 0) or 0) for c in candles if c])
            if vols:
                median_vol = vols[len(vols) // 2]
                if median_vol > 0:
                    max_vol = max(vols)
                    if max_vol >= 2 * median_vol:
                        tags.append('DT_VOLUME_SPIKE')
        except Exception:
            pass

    return tags


# ─────────────────────────────────────────────────────────────────────────────
# Main audit logger class
# ─────────────────────────────────────────────────────────────────────────────

class DeferAuditLogger:
    """
    Records Stage 3 / Stage 4 defer events, tracks simulated outcomes,
    and sends a daily Telegram accuracy report.

    log_defer()             — synchronous; called inline at each defer site
    run_outcome_checker_loop() — async background task (every 30 min)
    send_defer_accuracy_report() — async; sends daily Telegram report
    get_hourly_accuracy_snippet() — synchronous; one-line string for hourly report
    """

    _instance: Optional['DeferAuditLogger'] = None

    @classmethod
    def get_instance(cls) -> 'DeferAuditLogger':
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self._telegram_token = os.environ.get('TELEGRAM_BOT_TOKEN', '')
        self._admin_channel  = '-1002792384211'

    # ── Public: synchronous log call ─────────────────────────────────────────

    def log_defer(self,
                  token_data:  dict,
                  candle_data: Optional[list],
                  defer_reason: str,
                  defer_type:  str,
                  chart_data:  Optional[dict] = None) -> None:
        """
        Write one row to defer_audit_log.
        Silently swallows all exceptions — never raises.

        defer_type: 'FK' | 'DT' | 'S4'
        """
        try:
            from app import db
            from models import DeferAuditLog

            token_address = (token_data.get('address') or
                             token_data.get('mint') or
                             token_data.get('token_address') or '')
            token_name    = token_data.get('name', 'Unknown') or 'Unknown'
            price         = float(token_data.get('price') or
                                  token_data.get('price_usd') or 0)
            age_hours     = float(token_data.get('age_hours') or
                                  (float(token_data.get('age_minutes') or 0) / 60))
            lifecycle     = (token_data.get('token_stage') or
                             token_data.get('lifecycle_stage') or
                             token_data.get('chart_stage') or 'unknown')
            dex_url       = (f"https://dexscreener.com/solana/{token_address}"
                             if token_address else '')

            # Bot expectations
            bot_pattern = str(token_data.get('confirmed_pattern') or
                              token_data.get('bullish_pattern_detected') or '') or None
            bot_trend   = str(token_data.get('trend_direction') or
                              token_data.get('chart_trend') or '') or None

            # Defer trigger detail — prefer already-computed falling_knife_analysis
            defer_detail = token_data.get('falling_knife_analysis')
            if defer_detail is None and defer_type == 'DT':
                defer_detail = {
                    'age_minutes':     float(token_data.get('age_minutes') or age_hours * 60),
                    'prior_pump_pct':  float(token_data.get('prior_pump_pct') or 0),
                }

            # Truth Layer — fresh independent assessment
            truth = compute_truth_layer(candle_data, token_data, chart_data)

            # Candle snapshot (cap at 30 candles)
            candles_snap = None
            if candle_data:
                candles_snap = candle_data[-30:] if len(candle_data) > 30 else candle_data

            record = DeferAuditLog(
                token_address          = token_address[:64],
                token_name             = token_name[:200],
                price_at_defer         = price if price > 0 else None,
                age_hours              = age_hours,
                lifecycle_stage        = lifecycle[:80],
                dexscreener_url        = dex_url[:200],
                bot_lifecycle_stage    = lifecycle[:80],
                bot_pattern_detected   = (bot_pattern[:120] if bot_pattern else None),
                bot_trend_assessment   = (bot_trend[:80] if bot_trend else None),
                defer_type             = defer_type[:10],
                defer_reason           = (defer_reason or '')[:2000],
                defer_detail_json      = defer_detail,
                truth_trend            = truth['truth_trend'],
                truth_hl_score         = truth['truth_hl_score'],
                truth_support_proximity= truth['truth_support_proximity'],
                truth_pattern          = truth['truth_pattern'],
                truth_trendline_context= truth['truth_trendline_context'],
                setup_quality_score    = truth['setup_quality_score'],
                candles_json           = candles_snap,
            )
            db.session.add(record)
            db.session.commit()
            logger.debug("[DeferAudit] Logged %s defer for %s (%s…)",
                         defer_type, token_name, token_address[:8])

            # Task #21: Individual defer Telegram alerts suppressed.
            # All defer data is now captured in PipelineOutcomeLog and shown in the
            # hourly evaluation timeline instead of per-event Telegram noise.

        except Exception as exc:
            logger.debug("[DeferAudit] log_defer non-fatal: %s", exc)
            try:
                from app import db
                db.session.rollback()
            except Exception:
                pass

    # ── Task #19: Defer alert helpers ────────────────────────────────────────

    def _build_defer_alert(self, *, token_name: str, token_address: str,
                            defer_type: str, defer_reason: str,
                            price: float, age_hours: float, lifecycle: str,
                            truth: dict, dex_url: str, token_data: dict) -> str:
        """
        Build the full-context Telegram message for a single defer event.
        Human admin reads this and labels it: Correct / False-Positive.
        """
        from datetime import datetime as _dt
        ts = _dt.utcnow().strftime('%Y-%m-%d %H:%M UTC')

        type_labels = {
            'FK': '🔪 Falling-Knife (FK)',
            'DT': '⏳ Too-Early / Dead-Token (DT)',
            'S4': '🧠 Stage-4 AI Defer (S4)',
        }
        type_label = type_labels.get(defer_type.upper(), f'📋 {defer_type}')

        # Truth layer fields
        t_trend   = truth.get('truth_trend',  'unknown')
        t_hl      = truth.get('truth_hl_score', 0)
        t_support = truth.get('truth_support_proximity', 'unknown')
        t_pattern = truth.get('truth_pattern', 'none')
        t_quality = truth.get('setup_quality_score', 0)

        # Bot context
        b_pattern_raw = token_data.get('confirmed_pattern') or token_data.get('bullish_pattern_detected') or ''
        b_pattern = b_pattern_raw if b_pattern_raw else 'Checked ✓ — none found'
        b_trend   = token_data.get('trend_direction') or token_data.get('chart_trend') or 'unknown'
        b_conv    = token_data.get('conviction_score') or token_data.get('ai_confidence') or 'n/a'
        b_score   = token_data.get('entry_score') or 'n/a'
        b_vol     = token_data.get('volume_24h') or token_data.get('volume') or 'n/a'
        b_mcap    = token_data.get('market_cap') or token_data.get('fdv') or 'n/a'

        # Support / stop-loss level from token_data
        support_level      = token_data.get('support_level')
        dist_to_support    = token_data.get('distance_to_support_pct')

        # Format large numbers
        def _fmt(v):
            try:
                v = float(v)
                return f"${v:,.0f}" if v >= 1000 else f"${v:.6f}"
            except Exception:
                return str(v)

        def _fmt_price(v):
            """Price display with enough precision for small-cap tokens."""
            try:
                v = float(v)
                if v >= 1:
                    return f"${v:,.4f}"
                elif v >= 0.001:
                    return f"${v:.6f}"
                else:
                    return f"${v:.8f}"
            except Exception:
                return str(v)

        # Build support/stop-loss line
        if support_level:
            support_str = _fmt_price(support_level)
            if dist_to_support is not None:
                try:
                    support_str += f" ({float(dist_to_support):.1f}% away)"
                except Exception:
                    pass
            stop_loss_line = f"Stop/Support: {support_str}"
        else:
            stop_loss_line = "Stop/Support: n/a (no S/R data)"

        # Stage label — flag if stage says bullish but truth says bearish
        bearish_trends = {'downtrend', 'downtrend_weak', 'bearish', 'DOWNTREND', 'BEARISH'}
        bullish_stages = {'breakout', 'markup', 'expansion', 'impulse'}
        stage_flag = ''
        if lifecycle.lower() in bullish_stages and t_trend.upper() in {t.upper() for t in bearish_trends}:
            stage_flag = ' ⚠️'

        # Trend mismatch detection
        trend_mismatch_lines = []
        bot_trend_norm  = (b_trend or '').lower().replace('_', ' ')
        truth_trend_norm = (t_trend or '').lower().replace('_', ' ')
        bot_is_bearish   = any(w in bot_trend_norm  for w in ('down', 'bear', 'neutral'))
        truth_is_bearish = any(w in truth_trend_norm for w in ('down', 'bear'))
        if truth_is_bearish and not bot_is_bearish and b_trend not in ('unknown', 'n/a', ''):
            trend_mismatch_lines = [
                f"",
                f"⚠️ TREND MISMATCH: Bot={b_trend.upper()} → Truth={t_trend.upper()}",
                f"   Bot underestimated bearish conditions.",
            ]

        # ── Build ALL CONCERNS list ─────────────────────────────────────────────
        # Compile every known issue about this token beyond the primary trigger,
        # so the reviewer sees the full picture at a glance.
        concerns = []

        # 1. Trend
        if any(w in truth_trend_norm for w in ('down', 'bear')):
            concerns.append(f"❌ Downtrend confirmed by Truth Layer ({t_trend})")
        elif bot_trend_norm in ('neutral', 'unknown', ''):
            concerns.append(f"⚠️ Trend unclear (Bot: {b_trend or 'unknown'})")

        # 2. Pattern
        if not b_pattern_raw:
            concerns.append("❌ No bullish pattern detected by bot")
        if t_pattern.lower() in ('none', 'unknown', ''):
            concerns.append("❌ No pattern identified by Truth Layer")
        elif t_pattern.lower() == 'higher_low_only':
            concerns.append(f"⚠️ Truth Layer pattern: {t_pattern} (weak — not a full reversal)")

        # 3. Expansion / size-down flags
        size_downs = token_data.get('size_down_reasons') or []
        if 'NO_EXPANSION_TRIGGER' in size_downs:
            concerns.append("⚠️ No expansion trigger — price hasn't broken out of range")
        for sd in size_downs:
            if sd != 'NO_EXPANSION_TRIGGER':
                concerns.append(f"⚠️ Size-down: {sd}")

        # 4. Stage vs trend mismatch
        if stage_flag:
            concerns.append(f"⚠️ Stage '{lifecycle}' contradicts bearish Truth Layer trend")

        # 5. S3 accumulated penalties (FK / DT / contextual)
        fk_pen = int(token_data.get('fk_borderline_penalty', 0) or 0)
        dt_pen = int(token_data.get('s3_dead_token_penalty', 0) or 0)
        ctx_pen = int(token_data.get('s3_contextual_penalty', 0) or 0)
        if fk_pen:
            concerns.append(f"⚠️ Falling-knife borderline penalty: -{fk_pen}pts")
        if dt_pen:
            concerns.append(f"⚠️ Dead-token penalty: -{dt_pen}pts")
        if ctx_pen:
            concerns.append(f"⚠️ Contextual penalty: -{ctx_pen}pts")

        # 6. Setup quality from Truth Layer
        try:
            if int(t_quality) < 50:
                concerns.append(f"❌ Low setup quality ({t_quality}/100)")
            elif int(t_quality) < 65:
                concerns.append(f"⚠️ Moderate setup quality ({t_quality}/100)")
        except Exception:
            pass

        # 7. Any extra pre-defer soft rejections stored by the gate
        for extra in (token_data.get('_pre_defer_soft_reasons') or []):
            if extra and extra not in (defer_reason,):
                concerns.append(f"⚠️ {extra[:120]}")

        concerns_lines: list
        if concerns:
            concerns_lines = ["", "📋 ALL CONCERNS"] + [f"  {c}" for c in concerns]
        else:
            concerns_lines = []

        lines = [
            f"🚨 DEFER ALERT — {type_label}",
            f"━━━━━━━━━━━━━━━━━━━━━━",
            f"Token:   {token_name}",
            f"CA:      {token_address}",
            f"Time:    {ts}",
            f"",
            f"📋 DEFER DETAILS",
            f"Type:   {defer_type}",
            f"Reason: {defer_reason[:200]}",
        ] + concerns_lines + [
            f"",
            f"📊 TOKEN CONTEXT",
            f"MCap:     {_fmt(b_mcap)}",
            f"Price:    {_fmt_price(price) if price else 'n/a'}",
            f"Age:      {age_hours:.1f}h",
            f"Stage:    {lifecycle}{stage_flag}",
            f"Volume:   {_fmt(b_vol)}",
            f"{stop_loss_line}",
            f"",
            f"🤖 BOT ANALYSIS",
            f"Pattern:    {b_pattern}",
            f"Trend:      {b_trend}",
            f"Conviction: {b_conv}",
            f"Score:      {b_score}",
            f"",
            f"🔍 TRUTH LAYER (independent)",
            f"Trend:    {t_trend}",
            f"HL Score: {t_hl}",
            f"Support:  {t_support}",
            f"Pattern:  {t_pattern}",
            f"Quality:  {t_quality}/100",
        ] + trend_mismatch_lines + [
            f"",
            f"🔗 {dex_url}",
            f"",
            f"📝 Label this defer:",
            f"✅ CORRECT  |  ❌ FALSE-POSITIVE  |  ❓ UNCLEAR",
        ]
        return "\n".join(lines)

    async def _send_defer_alert(self, text: str) -> bool:
        """Fire a Telegram message to the admin channel for a defer event."""
        return await self._send_text(text)

    # ── Async: outcome tracking loop ─────────────────────────────────────────

    async def run_outcome_checker_loop(self) -> None:
        """Background task: check pending outcomes every 30 minutes."""
        logger.info("[DeferAudit] Outcome checker loop started (30-min interval)")
        while True:
            try:
                await self._check_pending_outcomes()
            except Exception as exc:
                logger.debug("[DeferAudit] Outcome checker loop error: %s", exc)
            await asyncio.sleep(1800)

    async def _check_pending_outcomes(self) -> None:
        """Fetch current prices for unresolved records, apply MODE B simulation."""
        try:
            from app import db
            from models import DeferAuditLog

            now     = datetime.utcnow()
            cutoff  = now - timedelta(hours=4)   # records at least 4h old get final verdict

            pending = db.session.query(DeferAuditLog).filter(
                DeferAuditLog.verdict.is_(None),
                DeferAuditLog.token_address.isnot(None),
                DeferAuditLog.price_at_defer.isnot(None),
            ).all()

            for record in pending:
                try:
                    current_price = await self._fetch_current_price(record.token_address)
                    if not current_price:
                        continue

                    tracking = list(record.tracking_prices_json or [])
                    tracking.append({'ts': now.isoformat(), 'price': current_price})
                    record.tracking_prices_json = tracking

                    # Apply final verdict only after 4+ hours of tracking
                    age_h = (now - record.created_at).total_seconds() / 3600
                    if age_h >= 4.0 and len(tracking) >= 2:
                        self._compute_verdict(record)

                    db.session.commit()
                except Exception as rec_exc:
                    logger.debug("[DeferAudit] Record %s update error: %s", record.id, rec_exc)
                    db.session.rollback()

        except Exception as exc:
            logger.debug("[DeferAudit] _check_pending_outcomes error: %s", exc)

    async def _fetch_current_price(self, token_address: str) -> Optional[float]:
        """Try DexPaprika first, fall back to DexScreener."""
        # DexPaprika
        try:
            from dexpaprika_adapter import dexpaprika
            price_data = await dexpaprika.get_token_price(token_address)
            if price_data and float(price_data.get('price_usd', 0)) > 0:
                return float(price_data['price_usd'])
        except Exception:
            pass

        # DexScreener fallback
        try:
            async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=10)
            ) as session:
                url = f"https://api.dexscreener.com/latest/dex/tokens/{token_address}"
                async with session.get(url) as resp:
                    if resp.status == 200:
                        data  = await resp.json()
                        pairs = data.get('pairs') or []
                        if pairs:
                            p = float(pairs[0].get('priceUsd', 0) or 0)
                            if p > 0:
                                return p
        except Exception:
            pass

        return None

    # ── T5 (Apr 23 2026): mode-aware shadow ladders ───────────────────────
    # Defers happen BEFORE the AI sees the token, so DeferAuditLog has no
    # AI tp_mode. We pick a ladder using setup_quality_score as a proxy:
    #   <50  → SCALP   (tight TPs, fast SL — assume bad setup)
    #   50-69 → SWING  (current/legacy ladder)
    #   ≥70  → RUNNER  (wider TPs, looser trail — assume good setup)
    # Each ladder defines: tp1_pct, tp1_size, tp2_pct, tp2_size, sl_pct,
    # trail_drawdown_pct (after final TP).
    _SHADOW_LADDERS = {
        'SCALP':  {'tp1_pct': 10, 'tp1_size': 0.40, 'tp2_pct': 25,  'tp2_size': 0.35, 'sl_pct': -8,  'trail_pct': 6},
        'SWING':  {'tp1_pct': 20, 'tp1_size': 0.30, 'tp2_pct': 55,  'tp2_size': 0.25, 'sl_pct': -15, 'trail_pct': 10},
        'RUNNER': {'tp1_pct': 30, 'tp1_size': 0.25, 'tp2_pct': 100, 'tp2_size': 0.20, 'sl_pct': -15, 'trail_pct': 15},
    }

    def _shadow_mode_for(self, record) -> str:
        q = record.setup_quality_score or 0
        if q >= 70:
            return 'RUNNER'
        if q < 50:
            return 'SCALP'
        return 'SWING'

    def _compute_verdict(self, record) -> None:
        """
        Apply mode-aware MODE B simulation over all tracked prices.
        Sets simulated_max_roi, simulated_exit_roi, verdict, root_causes_json,
        and verdict_detail on the record object (caller commits).
        """
        tracking = record.tracking_prices_json or []
        entry    = record.price_at_defer
        if not entry or entry <= 0 or len(tracking) < 2:
            return

        prices = [float(p['price']) for p in tracking if p.get('price', 0) > 0]
        if not prices:
            return

        rois = [(p / entry - 1) * 100 for p in prices]
        max_roi = max(rois)
        min_roi = min(rois)

        mode    = self._shadow_mode_for(record)
        ladder  = self._SHADOW_LADDERS[mode]

        # Simulate MODE B exit walk-through using mode-specific ladder
        position   = 1.0
        exit_roi   = 0.0
        tp1_hit    = False
        tp2_hit    = False

        for i, roi in enumerate(rois):
            if position <= 0:
                break

            # TP1
            if not tp1_hit and roi >= ladder['tp1_pct']:
                tp1_hit  = True
                exit_roi += ladder['tp1_size'] * roi
                position -= ladder['tp1_size']

            # TP2
            if tp1_hit and not tp2_hit and roi >= ladder['tp2_pct']:
                tp2_hit  = True
                exit_roi += ladder['tp2_size'] * roi
                position -= ladder['tp2_size']

            # SL if TP1 never hit
            if not tp1_hit and roi <= ladder['sl_pct']:
                exit_roi += position * roi
                position  = 0
                break

            # Breakeven stop if TP1 hit but TP2 not yet
            if tp1_hit and not tp2_hit and roi <= 0:
                exit_roi += position * 0   # exit at breakeven
                position  = 0
                break

            # Trailing drawdown from peak after TP2 (mode-specific)
            if tp2_hit:
                peak = max(rois[:i + 1])
                if roi <= peak - ladder['trail_pct']:
                    exit_roi += position * roi
                    position  = 0
                    break

        # Any remaining position exits at last price
        if position > 0:
            exit_roi += position * rois[-1]

        record.simulated_max_roi  = round(max_roi, 2)
        record.simulated_exit_roi = round(exit_roi, 2)

        # Verdict
        if max_roi >= 20:
            record.verdict = 'WINNER_MISSED'
        elif max_roi < 10 and min_roi < -10:
            record.verdict = 'CORRECT_BLOCK'
        else:
            record.verdict = 'UNCLEAR'

        # Root causes
        causes: List[str] = []
        if record.verdict == 'WINNER_MISSED':
            # First cause is always the gate key (derived from defer_type) — first-gate-only rule.
            # This enables get_hourly_winner_missed_breakdown() to group by root_causes_json[0].
            _DEFER_TO_GATE_KEY = {
                # Primary defer types (create their own log_defer entries):
                'FK': 'STAGE3_FK', 'DT': 'STAGE3_DT', 'S4': 'STAGE4',
                # Hard-DEFER gates that explicitly call log_defer() with their own type:
                'HOLDER': 'STAGE3_HOLDER', 'YOUNG_DOWN': 'STAGE3_YOUNG_DOWN',
                # Soft-penalty/hard-defer Stage 3 gates: defer_type set from token_data['_s3_first_gate']
                # when Stage 4 creates the DeferAuditLog, enabling per-gate WINNER_MISSED attribution.
                'WYCKOFF': 'STAGE3_WYCKOFF', 'CONT': 'STAGE3_CONT',
                'VERT_PUMP': 'STAGE3_VERT_PUMP', 'PAST_PUMP': 'STAGE3_PAST_PUMP',
                'NEAR_RES': 'STAGE3_NEAR_RES', 'ATH': 'STAGE3_ATH',
            }
            _gate_key = _DEFER_TO_GATE_KEY.get((record.defer_type or '').upper(), 'OTHER')
            causes.append(_gate_key)

            bullish_stages = {
                'accumulation', 'shakeout', 'pre_breakout_pressure',
                'pre_breakout', 'breakout', 'launch', 'reclassified_bounce',
                'reclassified_pressure', 'trend',
            }
            bearish_stages = {
                'blow_off', 'blow-off', 'blowoff', 'distribution',
                'dump', 'dead', 'decline',
            }
            bot_stage   = (record.bot_lifecycle_stage or '').lower()
            truth_trend = record.truth_trend or ''
            truth_tl    = record.truth_trendline_context or ''
            truth_pat   = record.truth_pattern or ''

            # Contradiction: bot saw bullish stage but market was in downtrend
            # OR bot saw bearish stage but market was actually uptrending
            stage_mismatch = (
                (truth_trend == 'DOWNTREND' and bot_stage in bullish_stages) or
                (truth_trend == 'UPTREND'   and bot_stage in bearish_stages)
            )
            if stage_mismatch:
                causes.append('STAGE1_MISCLASSIFICATION')
            if truth_tl == 'BELOW_RESISTANCE':
                causes.append('TREND_CONFLICT')
            if truth_pat not in ('NO_PATTERN', ''):
                causes.append('STAGE3_TOO_STRICT')

            # Task #19: Contextual FK / DT sub-tags — explain *why* the block was wrong
            defer_type_upper = (record.defer_type or '').upper()
            if defer_type_upper == 'FK':
                causes.extend(_fk_sub_tags(record))
            elif defer_type_upper == 'DT':
                causes.extend(_dt_sub_tags(record))
        else:
            causes.append('CORRECT_DECISION')

        record.root_causes_json = causes
        record.verdict_detail   = (
            f"max={max_roi:.1f}% exit={exit_roi:.1f}% "
            f"trend={record.truth_trend} pat={record.truth_pattern} "
            f"tl={record.truth_trendline_context}"
        )

    # ── Async: daily Telegram report ─────────────────────────────────────────

    async def send_defer_accuracy_report(self) -> None:
        """
        Send a daily accuracy report to the admin Telegram channel:
        - Summary % breakdown (correct / missed / unclear)
        - Per-defer-type accuracy
        - Root cause frequency
        - Top 5 WINNER_MISSED with candlestick chart images
        """
        try:
            from app import db
            from models import DeferAuditLog

            since   = datetime.utcnow() - timedelta(hours=24)
            records = db.session.query(DeferAuditLog).filter(
                DeferAuditLog.created_at >= since,
                DeferAuditLog.verdict.isnot(None),
            ).all()

            if not records:
                await self._send_text(
                    "📋 DEFER ACCURACY REPORT (24h)\n\n"
                    "No outcomes resolved yet. Records accumulate over 4 hours of tracking."
                )
                return

            total   = len(records)
            correct = [r for r in records if r.verdict == 'CORRECT_BLOCK']
            missed  = [r for r in records if r.verdict == 'WINNER_MISSED']
            unclear = [r for r in records if r.verdict == 'UNCLEAR']

            cb_pct = len(correct) / total * 100
            wm_pct = len(missed)  / total * 100
            un_pct = len(unclear) / total * 100

            # Per defer type
            type_names = {'FK': 'Falling Knife', 'DT': 'Dead Token', 'S4': 'Entry Timing'}
            type_lines = []
            for dt in ('FK', 'DT', 'S4'):
                dt_recs = [r for r in records if r.defer_type == dt]
                if not dt_recs:
                    continue
                dt_total = len(dt_recs)
                dt_wm    = sum(1 for r in dt_recs if r.verdict == 'WINNER_MISSED')
                dt_cb    = sum(1 for r in dt_recs if r.verdict == 'CORRECT_BLOCK')
                wm_rate  = dt_wm / dt_total * 100
                flag     = ' ⚠️' if wm_rate > 25 else ''
                type_lines.append(
                    f"{type_names.get(dt, dt)}: {dt_total} | "
                    f"✅ Correct {dt_cb} ({dt_cb/dt_total*100:.0f}%) | "
                    f"❌ Missed {dt_wm} ({wm_rate:.0f}%){flag}"
                )

            # Root cause counts
            cause_counts: Dict[str, int] = {}
            for r in missed:
                for cause in (r.root_causes_json or []):
                    cause_counts[cause] = cause_counts.get(cause, 0) + 1
            cause_lines = [
                f"  {k}: {v}"
                for k, v in sorted(cause_counts.items(), key=lambda x: x[1], reverse=True)
            ]

            summary = (
                f"📋 DEFER ACCURACY REPORT (24h)\n\n"
                f"Resolved:          {total}\n"
                f"✅ Correct Block:  {len(correct)} ({cb_pct:.0f}%)\n"
                f"❌ Winner Missed:  {len(missed)}  ({wm_pct:.0f}%)\n"
                f"❓ Unclear:        {len(unclear)} ({un_pct:.0f}%)\n\n"
                f"━━ By Defer Type ━━\n"
                + "\n".join(type_lines) +
                "\n\n━━ Root Causes (missed winners) ━━\n"
                + ("\n".join(cause_lines) if cause_lines else "  None")
                + "\n\n🔍 Top 5 false positives below..."
            )
            await self._send_text(summary)

            # Top 5 WINNER_MISSED ordered by simulated_max_roi
            top5 = sorted(missed, key=lambda r: r.simulated_max_roi or 0, reverse=True)[:5]
            for r in top5:
                caption = (
                    f"❌ WINNER MISSED: {r.token_name}\n"
                    f"Deferred as: {r.defer_type} — {(r.defer_reason or '')[:80]}\n"
                    f"Truth: {r.truth_trend} | {r.truth_pattern} | "
                    f"{r.truth_trendline_context}\n"
                    f"Sim max ROI: +{r.simulated_max_roi:.0f}% | "
                    f"Quality: {r.setup_quality_score}/100\n"
                    f"Root: {', '.join(r.root_causes_json or [])}\n"
                    f"{r.dexscreener_url or ''}"
                )
                if r.candles_json:
                    chart = self._render_candle_chart(
                        r.candles_json, r.token_name or '', r.defer_type or ''
                    )
                    if chart:
                        await self._send_photo(chart, caption)
                        continue
                await self._send_text(caption)

            # ── Section 2: Trade Audit (last 7 days) ──────────────────────────
            await self._send_trade_audit_section()

        except Exception as exc:
            logger.error("[DeferAudit] send_defer_accuracy_report error: %s", exc, exc_info=True)

    async def _send_trade_audit_section(self) -> None:
        """
        Trade audit section appended to the daily 8am report.
        Queries last 7 days of resolved TradeAuditLog rows (outcome_linked_at IS NOT NULL).
        Reports: win rate, avg setup quality for wins vs losses,
                 root cause frequency table, top 3 worst losses with charts.
        """
        try:
            from app import db
            from models import TradeAuditLog

            since   = datetime.utcnow() - timedelta(days=7)
            records = db.session.query(TradeAuditLog).filter(
                TradeAuditLog.created_at >= since,
                TradeAuditLog.outcome_linked_at.isnot(None),
            ).all()

            if not records:
                await self._send_text(
                    "📈 TRADE AUDIT (7d)\n\n"
                    "No resolved trades yet. Outcomes link after positions close."
                )
                return

            total    = len(records)
            wins     = [r for r in records if r.outcome_category == 'WIN']
            bevens   = [r for r in records if r.outcome_category == 'BREAKEVEN']
            losses   = [r for r in records if r.outcome_category == 'LOSS']

            win_rate = len(wins) / total * 100
            l_rate   = len(losses) / total * 100

            # Average setup quality: wins vs losses
            def avg_quality(rows):
                vals = [r.setup_quality_score for r in rows if r.setup_quality_score is not None]
                return sum(vals) / len(vals) if vals else 0.0

            avg_q_win  = avg_quality(wins)
            avg_q_loss = avg_quality(losses)

            # Root cause frequency table (LOSS rows only)
            cause_counts: Dict[str, int] = {}
            for r in losses:
                for cause in (r.root_causes_json or []):
                    cause_counts[cause] = cause_counts.get(cause, 0) + 1
            cause_lines = [
                f"  {k}: {v}"
                for k, v in sorted(cause_counts.items(), key=lambda x: x[1], reverse=True)
            ]

            wr_flag = " ⚠️" if win_rate < 60 else ""
            summary = (
                f"📈 TRADE AUDIT (7d)\n\n"
                f"Resolved:          {total}\n"
                f"Win Rate:          {win_rate:.0f}%{wr_flag}\n"
                f"✅ WIN (≥+5%):     {len(wins)} ({win_rate:.0f}%)\n"
                f"⚪ BREAKEVEN:      {len(bevens)} ({len(bevens)/total*100:.0f}%)\n"
                f"❌ LOSS (<-5%):    {len(losses)} ({l_rate:.0f}%)\n\n"
                f"━━ Setup Quality (avg) ━━\n"
                f"  WIN  rows:  {avg_q_win:.0f}/100\n"
                f"  LOSS rows:  {avg_q_loss:.0f}/100\n"
                f"  Gap:        {avg_q_win - avg_q_loss:+.0f} pts\n\n"
                f"━━ Loss Root Causes ━━\n"
                + ("\n".join(cause_lines) if cause_lines else "  None")
                + "\n\n🔍 Top 3 worst losses below..."
            )
            await self._send_text(summary)

            # Top 3 worst losses with chart images
            top3 = sorted(losses, key=lambda r: r.real_exit_roi_pct or 0)[:3]
            for r in top3:
                roi_str  = f"{r.real_exit_roi_pct:.1f}%" if r.real_exit_roi_pct is not None else "N/A"
                max_str  = f"{r.real_max_roi_pct:.1f}%" if r.real_max_roi_pct is not None else "N/A"
                caption  = (
                    f"❌ LOSS: {r.token_name}\n"
                    f"Tier: {r.signal_tier or 'N/A'} | Entry: {r.entry_type or 'N/A'}\n"
                    f"Bot trend: {r.bot_trend_direction or 'N/A'} | Truth trend: {r.truth_trend or 'N/A'}\n"
                    f"Truth context: {r.truth_trendline_context or 'N/A'}\n"
                    f"ROI: {roi_str} | Max: {max_str}\n"
                    f"Root: {', '.join(r.root_causes_json or ['N/A'])}\n"
                    f"{r.dexscreener_url or ''}"
                )
                if r.candles_json:
                    chart = self._render_candle_chart(
                        r.candles_json, r.token_name or '', r.entry_type or 'BUY'
                    )
                    if chart:
                        await self._send_photo(chart, caption)
                        continue
                await self._send_text(caption)

        except Exception as exc:
            logger.error("[TradeAudit] _send_trade_audit_section error: %s", exc, exc_info=True)

    # ── Synchronous: hourly snippet ───────────────────────────────────────────

    def get_hourly_winner_missed_breakdown(self) -> dict:
        """
        Task #17: Returns structured WINNER_MISSED breakdown for the hourly report.
        Queries DeferAuditLog for WINNER_MISSED records in last 1h.
        Returns:
          {
            'gate_wrong_counts': {'STAGE3_FK': N, 'STAGE3_DT': M, 'STAGE4': K},
            'top_tokens': [
              {'name': str, 'roi': float, 'severity': str, 'cause': str}, ...
            ]
          }
        Returns empty dict structure on error or no records.
        """
        _EMPTY = {'gate_wrong_counts': {}, 'top_tokens': []}
        try:
            from app import db
            from models import DeferAuditLog

            since = datetime.utcnow() - timedelta(hours=1)
            missed = db.session.query(DeferAuditLog).filter(
                DeferAuditLog.created_at >= since,
                DeferAuditLog.verdict == 'WINNER_MISSED',
            ).order_by(DeferAuditLog.simulated_max_roi.desc()).all()

            if not missed:
                return _EMPTY

            # Group by root_causes_json[0] which is always the gate key (first-gate-only rule).
            # root_causes_json[0] is set from defer_type mapping in _compute_outcome_deferred().
            gate_wrong_counts = {}
            for r in missed:
                causes = r.root_causes_json or []
                gate_key = causes[0] if causes else 'OTHER'
                gate_wrong_counts[gate_key] = gate_wrong_counts.get(gate_key, 0) + 1

            # Top 3 tokens sorted by simulated_max_roi DESC with severity labels
            # Severity: >=200% (3x gain) = 🔥 HIGH, >=100% (2x gain) = ⚠️ MEDIUM, else = 🟡 LOW
            top_tokens = []
            for r in missed[:3]:
                roi = r.simulated_max_roi or 0.0
                if roi >= 200:
                    severity = '🔥'
                elif roi >= 100:
                    severity = '⚠️'
                else:
                    severity = '🟡'
                cause = ', '.join(r.root_causes_json or [])
                top_tokens.append({
                    'name': (r.token_name or '?')[:20],
                    'roi': roi,
                    'severity': severity,
                    'cause': cause or 'UNKNOWN',
                })

            return {'gate_wrong_counts': gate_wrong_counts, 'top_tokens': top_tokens}
        except Exception:
            return _EMPTY

    def get_fk_sub_reason_breakdown(self, _records=None) -> str:
        """
        Task #19: Returns a compact sub-reason breakdown for WINNER_MISSED FK/DT blocks
        in the last hour, formatted for the Gate Accuracy section.

        Example output:
          FK wrong blocks: 5 total → 3× SHAKEOUT_MISREAD, 1× BULLISH_PATTERN, 1× NOT_A_KNIFE
          DT wrong blocks: 2 total → 2× RECOVERING

        Returns empty string if no FK/DT WINNER_MISSED records exist.
        _records: optional list of records (for testing without DB access).
        """
        try:
            if _records is None:
                from app import db
                from models import DeferAuditLog

                since = datetime.utcnow() - timedelta(hours=1)
                missed = db.session.query(DeferAuditLog).filter(
                    DeferAuditLog.created_at >= since,
                    DeferAuditLog.verdict == 'WINNER_MISSED',
                    DeferAuditLog.defer_type.in_(['FK', 'DT']),
                ).all()
            else:
                missed = _records

            if not missed:
                return "  FK/DT sub-reasons: N/A — no WINNER_MISSED blocks this hour"

            # Map readable short names for display
            _TAG_LABELS = {
                'FK_NOT_A_KNIFE':           'NOT_A_KNIFE',
                'FK_SHAKEOUT_MISREAD':      'SHAKEOUT_MISREAD',
                'FK_BULLISH_PATTERN_PRESENT': 'BULLISH_PATTERN',
                'FK_VOLUME_ACCUMULATION':   'VOL_ACCUMULATION',
                'DT_RECOVERING':            'RECOVERING',
                'DT_VOLUME_SPIKE':          'VOL_SPIKE',
            }

            fk_tag_counts: dict = {}
            dt_tag_counts: dict = {}
            fk_total = 0
            dt_total = 0

            for r in missed:
                causes = r.root_causes_json or []
                sub_tags = [
                    _TAG_LABELS.get(c, c)
                    for c in causes
                    if c.startswith('FK_') or c.startswith('DT_')
                ]
                if r.defer_type == 'FK':
                    fk_total += 1
                    for t in sub_tags:
                        fk_tag_counts[t] = fk_tag_counts.get(t, 0) + 1
                elif r.defer_type == 'DT':
                    dt_total += 1
                    for t in sub_tags:
                        dt_tag_counts[t] = dt_tag_counts.get(t, 0) + 1

            lines = []
            if fk_total > 0:
                sorted_fk = sorted(fk_tag_counts.items(), key=lambda x: x[1], reverse=True)
                parts = [f"{v}× {k}" for k, v in sorted_fk]
                fk_str = ", ".join(parts) if parts else "no sub-tags"
                lines.append(f"  FK wrong blocks: {fk_total} total → {fk_str}")
            if dt_total > 0:
                sorted_dt = sorted(dt_tag_counts.items(), key=lambda x: x[1], reverse=True)
                parts = [f"{v}× {k}" for k, v in sorted_dt]
                dt_str = ", ".join(parts) if parts else "no sub-tags"
                lines.append(f"  DT wrong blocks: {dt_total} total → {dt_str}")

            return "\n".join(lines)

        except Exception as exc:
            logger.debug("[DeferAudit] get_fk_sub_reason_breakdown error: %s", exc)
            return ""

    def get_lifecycle_stage_accuracy(self, _records=None) -> str:
        """
        Task #19: Compute and return a per-stage accuracy summary for the last 24h.

        "Correct" definition (stage-performance alignment):
          accumulation / shakeout / pre_breakout / launch → correct if simulated_max_roi >= +10%
          distribution / blow_off / dump / dead           → correct if simulated_max_roi < +10%
          breakout / trend / reclassified_*               → correct if simulated_max_roi >= +20%
          all others                                       → excluded (too ambiguous)

        Only includes records where both bot_lifecycle_stage and simulated_max_roi are set.
        Returns N/A section when < 5 resolved records exist.
        _records: optional list of records (for testing without DB access).
        """
        BULLISH_STAGES = {
            'accumulation': 10, 'shakeout': 10,
            'pre_breakout': 10, 'pre_breakout_pressure': 10, 'launch': 10,
        }
        MOMENTUM_STAGES = {
            'breakout': 20, 'trend': 20,
            'reclassified_bounce': 20, 'reclassified_pressure': 20,
        }
        BEARISH_STAGES = {
            'distribution', 'blow_off', 'blow-off', 'blowoff', 'dump', 'dead', 'decline',
        }

        try:
            if _records is None:
                from app import db
                from models import DeferAuditLog

                since = datetime.utcnow() - timedelta(hours=24)
                records = db.session.query(DeferAuditLog).filter(
                    DeferAuditLog.created_at >= since,
                    DeferAuditLog.verdict.isnot(None),
                    DeferAuditLog.bot_lifecycle_stage.isnot(None),
                    DeferAuditLog.simulated_max_roi.isnot(None),
                ).all()
            else:
                records = _records

            header = "🗂️ LIFECYCLE STAGE ACCURACY (24h)"

            if len(records) < 5:
                return f"{header}\n  N/A — fewer than 5 resolved records"

            # "Correct" uses both truth_trend AND simulated_max_roi:
            #   Bullish stages  → correct when truth_trend is UPTREND   OR roi >= threshold
            #   Momentum stages → correct when truth_trend is UPTREND   AND roi >= threshold
            #   Bearish stages  → correct when truth_trend is DOWNTREND OR roi < 10
            # This matches the spec: "compare bot_lifecycle_stage against truth_trend + simulated_max_roi"

            # Accumulate per-stage correct/total
            stage_stats: dict = {}
            for r in records:
                stage = (r.bot_lifecycle_stage or '').lower().strip()
                roi   = r.simulated_max_roi or 0.0
                trend = (r.truth_trend or 'NEUTRAL').upper()

                if stage in BULLISH_STAGES:
                    threshold = BULLISH_STAGES[stage]
                    # Bullish stage was correct if price went up (uptrend) OR it made a meaningful gain
                    correct = (trend == 'UPTREND') or (roi >= threshold)
                elif stage in MOMENTUM_STAGES:
                    threshold = MOMENTUM_STAGES[stage]
                    # Momentum stage requires both uptrend AND strong gain to count as correct
                    correct = (trend == 'UPTREND') and (roi >= threshold)
                elif stage in BEARISH_STAGES:
                    # Bearish stage correct if price actually fell (downtrend) OR flat/negative gain
                    correct = (trend == 'DOWNTREND') or (roi < 10)
                else:
                    continue  # skip ambiguous / unknown stages

                if stage not in stage_stats:
                    stage_stats[stage] = {'correct': 0, 'total': 0}
                stage_stats[stage]['total'] += 1
                if correct:
                    stage_stats[stage]['correct'] += 1

            if not stage_stats:
                return f"{header}\n  N/A — no classifiable stage records"

            # Cache the stage_stats dict into hourly_metrics_db (fire-and-forget)
            try:
                from hourly_metrics_db import metrics_db as _mdb19
                _mdb19.cache_lifecycle_stage_accuracy(stage_stats)
            except Exception:
                pass

            lines = [header, ""]
            for stage in sorted(stage_stats):
                st = stage_stats[stage]
                pct = st['correct'] / st['total'] * 100 if st['total'] else 0
                flag = " ⚠️" if pct < 50 else ""
                label = stage.replace('_', ' ').title()
                lines.append(
                    f"  {label}: {pct:.0f}% correct ({st['correct']}/{st['total']}){flag}"
                )

            return "\n".join(lines)

        except Exception as exc:
            logger.debug("[DeferAudit] get_lifecycle_stage_accuracy error: %s", exc)
            return "🗂️ LIFECYCLE STAGE ACCURACY — N/A (error)"

    def get_hourly_accuracy_snippet(self) -> str:
        """
        Returns a one-line summary for the Berlin hourly report.
        Example:
          🎯 Defer shadow-trade accuracy (last 4h hold, 12 resolved): ✅ 75% correct | ❌ 17% false positive | ❓ 8% unclear
        Returns empty string if no resolved records or on error.
        """
        try:
            from app import db
            from models import DeferAuditLog

            since   = datetime.utcnow() - timedelta(hours=24)
            records = db.session.query(DeferAuditLog).filter(
                DeferAuditLog.created_at >= since,
                DeferAuditLog.verdict.isnot(None),
            ).all()

            if not records:
                return ""

            total   = len(records)
            correct = sum(1 for r in records if r.verdict == 'CORRECT_BLOCK')
            missed  = sum(1 for r in records if r.verdict == 'WINNER_MISSED')
            unclear = sum(1 for r in records if r.verdict == 'UNCLEAR')

            c_pct = correct / total * 100
            m_pct = missed  / total * 100
            u_pct = unclear / total * 100

            flag = " ⚠️" if m_pct > 25 else ""
            return (
                f"🎯 Defer shadow-trade accuracy (4h hold, {total} resolved): "
                f"✅ {c_pct:.0f}% correct | "
                f"❌ {m_pct:.0f}% false positive | "
                f"❓ {u_pct:.0f}% unclear{flag}"
            )
        except Exception:
            return ""

    # ── Private Telegram helpers ──────────────────────────────────────────────

    async def _send_text(self, text: str) -> bool:
        if not self._telegram_token:
            return False
        try:
            url = f"https://api.telegram.org/bot{self._telegram_token}/sendMessage"
            payload = {
                'chat_id': self._admin_channel,
                'text': text[:4096],
                'disable_web_page_preview': True,
            }
            async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=10)
            ) as session:
                async with session.post(url, json=payload) as resp:
                    return resp.status == 200
        except Exception as exc:
            logger.debug("[DeferAudit] _send_text error: %s", exc)
            return False

    async def _send_photo(self, photo_bytes: bytes, caption: str) -> bool:
        if not self._telegram_token or not photo_bytes:
            return False
        try:
            url  = f"https://api.telegram.org/bot{self._telegram_token}/sendPhoto"
            data = aiohttp.FormData()
            data.add_field('chat_id', self._admin_channel)
            data.add_field('caption', caption[:1024])
            data.add_field('photo', photo_bytes,
                           filename='chart.png', content_type='image/png')
            async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=20)
            ) as session:
                async with session.post(url, data=data) as resp:
                    return resp.status == 200
        except Exception as exc:
            logger.debug("[DeferAudit] _send_photo error: %s", exc)
            return False

    # ── Private chart renderer ────────────────────────────────────────────────

    def _render_candle_chart(self,
                             candles_json: list,
                             token_name:   str,
                             defer_type:   str) -> Optional[bytes]:
        """
        Render a simple dark-mode OHLCV candlestick chart via matplotlib.
        Returns PNG bytes or None on failure.
        """
        try:
            import matplotlib
            matplotlib.use('Agg')
            import matplotlib.pyplot as plt

            candles = (candles_json[-30:] if len(candles_json) > 30 else candles_json)
            if len(candles) < 3:
                return None

            o_vals = [float(c.get('open',   c.get('close', 0))) for c in candles]
            h_vals = [float(c.get('high',   c.get('close', 0))) for c in candles]
            l_vals = [float(c.get('low',    c.get('close', 0))) for c in candles]
            c_vals = [float(c.get('close',  0))                  for c in candles]

            fig, ax = plt.subplots(figsize=(10, 5))
            fig.patch.set_facecolor('#1a1a2e')
            ax.set_facecolor('#1a1a2e')

            for i, (o, h, l, c) in enumerate(zip(o_vals, h_vals, l_vals, c_vals)):
                color = '#00b894' if c >= o else '#d63031'
                ax.bar(i, abs(c - o), bottom=min(o, c), color=color, width=0.7, alpha=0.9)
                ax.plot([i, i], [l, h], color=color, linewidth=0.8)

            ax.set_title(
                f"{token_name[:40]} — {defer_type} defer",
                color='white', fontsize=9, pad=8
            )
            ax.tick_params(colors='#aaaaaa', labelsize=7)
            for spine in ('bottom', 'left'):
                ax.spines[spine].set_color('#333')
            ax.spines['top'].set_visible(False)
            ax.spines['right'].set_visible(False)
            plt.tight_layout()

            buf = io.BytesIO()
            plt.savefig(buf, format='png', dpi=120, bbox_inches='tight',
                        facecolor='#1a1a2e')
            plt.close(fig)
            buf.seek(0)
            return buf.getvalue()
        except Exception as exc:
            logger.debug("[DeferAudit] Chart render error: %s", exc)
            return None


    # ── Trade Audit: synchronous entry log ───────────────────────────────────

    def log_trade_entry(self,
                        token_data:  dict,
                        candle_data: Optional[list],
                        chart_data:  Optional[dict] = None) -> None:
        """
        Write one row to trade_audit_log for every BUY signal.
        Captures bot expectations + Truth Layer snapshot at the moment of entry.
        Silently swallows all exceptions — never blocks signal delivery.
        """
        try:
            from app import db
            from models import TradeAuditLog

            token_address = (token_data.get('address') or
                             token_data.get('mint') or
                             token_data.get('token_address') or '')
            token_name    = token_data.get('name', 'Unknown') or 'Unknown'
            entry_price   = (token_data.get('price') or
                             token_data.get('current_price') or
                             token_data.get('price_usd'))
            age_hours     = float(token_data.get('age_hours') or
                                  (float(token_data.get('age_minutes') or 0) / 60))
            dex_url       = (f"https://dexscreener.com/solana/{token_address}"
                             if token_address else '')

            # Bot expectations — read directly off token_data as set by pipeline
            confirmed_pattern  = (token_data.get('confirmed_pattern') or
                                  token_data.get('chart_pattern') or
                                  token_data.get('pattern_type') or None)
            pattern_confidence = (token_data.get('pattern_confidence') or
                                  token_data.get('pattern_score') or None)
            bot_lifecycle      = (token_data.get('token_stage') or
                                  token_data.get('lifecycle_stage') or
                                  token_data.get('chart_stage') or None)
            bot_trend          = (token_data.get('trend_direction') or
                                  token_data.get('bot_trend_direction') or
                                  token_data.get('market_trend') or None)
            pressure           = (token_data.get('pressure_score') or
                                  token_data.get('momentum_score') or None)

            # Truth Layer — fresh independent assessment (reuses Task #13 logic)
            truth = compute_truth_layer(candle_data, token_data, chart_data)

            # Candle snapshot (cap at 30 candles)
            candles_snap = None
            if candle_data:
                candles_snap = candle_data[-30:] if len(candle_data) > 30 else candle_data

            record = TradeAuditLog(
                token_address          = token_address[:64],
                token_name             = token_name[:200],
                entry_price            = float(entry_price) if entry_price else None,
                age_hours              = age_hours,
                dexscreener_url        = dex_url[:200],
                signal_tier            = str(token_data.get('signal_tier') or '')[:30],
                entry_type             = str(token_data.get('entry_type') or '')[:30],
                confirmed_pattern      = str(confirmed_pattern)[:80] if confirmed_pattern else None,
                pattern_confidence     = float(pattern_confidence) if pattern_confidence else None,
                bot_lifecycle_stage    = str(bot_lifecycle)[:80] if bot_lifecycle else None,
                bot_trend_direction    = str(bot_trend)[:30] if bot_trend else None,
                entry_score            = float(token_data.get('entry_score') or 0),
                pressure_score         = float(pressure) if pressure else None,
                truth_trend            = truth['truth_trend'],
                truth_hl_score         = truth['truth_hl_score'],
                truth_support_proximity= truth['truth_support_proximity'],
                truth_pattern          = truth['truth_pattern'],
                truth_trendline_context= truth['truth_trendline_context'],
                setup_quality_score    = truth['setup_quality_score'],
                candles_json           = candles_snap,
            )
            db.session.add(record)
            db.session.commit()
            logger.debug("[TradeAudit] Entry logged for %s (%s…)", token_name, token_address[:8])
        except Exception as exc:
            logger.debug("[TradeAudit] log_trade_entry non-fatal: %s", exc)
            try:
                from app import db
                db.session.rollback()
            except Exception:
                pass

    # ── Trade Audit: async outcome linker ────────────────────────────────────

    # Final exit types that indicate a position has fully closed
    _FINAL_EXIT_TYPES = frozenset({'SELL', 'AI_FULL', 'FULL', 'STOP_LOSS'})

    async def link_trade_outcomes(self) -> None:
        """
        Match unresolved TradeAuditLog rows to real ExitSignal outcomes.
        Runs every 30 minutes from the defer audit background loop.
        Processes all rows where outcome_linked_at IS NULL.
        Matches on token_address + entry_timestamp within 5 minutes of created_at.

        Only links when a confirmed final/closing exit row exists (SELL/AI_FULL/FULL/STOP_LOSS).
        Copies exit_roi_pct, max_roi_pct, outcome_category directly from the ExitSignal.
        """
        try:
            from app import db
            from models import TradeAuditLog, ExitSignal

            pending = db.session.query(TradeAuditLog).filter(
                TradeAuditLog.outcome_linked_at.is_(None),
                TradeAuditLog.token_address.isnot(None),
            ).all()

            for record in pending:
                try:
                    entry_window_start = record.created_at - timedelta(minutes=5)
                    entry_window_end   = record.created_at + timedelta(minutes=5)

                    exits = db.session.query(ExitSignal).filter(
                        ExitSignal.token_address == record.token_address,
                        ExitSignal.entry_timestamp >= entry_window_start,
                        ExitSignal.entry_timestamp <= entry_window_end,
                    ).order_by(ExitSignal.exit_timestamp.desc()).all()

                    # Only proceed if at least one final/closing exit row exists
                    final_exit = next(
                        (ex for ex in exits if ex.exit_type in self._FINAL_EXIT_TYPES),
                        None
                    )
                    if final_exit is None:
                        continue  # position still open or only partial TPs so far

                    # Copy canonical outcome fields directly from ExitSignal
                    record.exit_signal_id    = final_exit.id
                    record.real_exit_roi_pct = final_exit.exit_roi_pct
                    record.real_max_roi_pct  = final_exit.max_roi_pct
                    # Use the canonical outcome_category if available, else derive it
                    if final_exit.outcome_category:
                        record.outcome_category = final_exit.outcome_category
                        self._tag_root_causes(record)
                    else:
                        self._compute_trade_verdict(record)
                    record.outcome_linked_at = datetime.utcnow()
                    db.session.commit()

                except Exception as rec_exc:
                    logger.debug("[TradeAudit] Record %s link error: %s", record.id, rec_exc)
                    db.session.rollback()

        except Exception as exc:
            logger.debug("[TradeAudit] link_trade_outcomes error: %s", exc)

    # Explicitly bullish bot trend values for TREND_CONFLICT detection
    _BULLISH_TREND_VALUES = frozenset({'BULLISH', 'UP', 'UPTREND', 'STRONG_BULLISH',
                                       'STRONG_UP', 'POSITIVE', 'BUY'})

    def _tag_root_causes(self, record) -> None:
        """
        Assign root cause tags to LOSS rows.
        Called when outcome_category is already set to 'LOSS'.
        Multiple tags can apply simultaneously.

        Required tags per spec:
          TREND_CONFLICT          — bot explicitly said bullish, Truth Layer said DOWNTREND
          STAGE1_MISCLASSIFICATION — positive-growth lifecycle but truth_hl_score < 0
          PATTERN_FALSE_POSITIVE  — bot confirmed_pattern present but truth_pattern == NO_PATTERN
          BELOW_RESISTANCE_ENTRY  — truth_trendline_context was BELOW_RESISTANCE
          SETUP_LOW_QUALITY       — setup_quality_score < 40
          RANDOM_LOSS             — all checks fine; genuine market noise
        """
        if (record.outcome_category or '').upper() != 'LOSS':
            return

        causes: List[str] = []

        truth_trend  = record.truth_trend or ''
        truth_tl     = record.truth_trendline_context or ''
        truth_hl     = record.truth_hl_score or 0
        truth_pat    = record.truth_pattern or ''
        quality      = record.setup_quality_score or 0
        bot_trend    = (record.bot_trend_direction or '').upper()
        bot_stage    = record.bot_lifecycle_stage or ''
        bot_pattern  = record.confirmed_pattern or ''

        # TREND_CONFLICT: bot explicitly bullish + Truth Layer saw DOWNTREND
        if truth_trend == 'DOWNTREND' and bot_trend in self._BULLISH_TREND_VALUES:
            causes.append('TREND_CONFLICT')

        # STAGE1_MISCLASSIFICATION: bot lifecycle is growth-positive but structure is weak
        _positive_stages = ('stage1', 'stage2', 'early', 'growing', 'launch', 'new')
        if any(s in bot_stage.lower() for s in _positive_stages) and truth_hl < 0:
            causes.append('STAGE1_MISCLASSIFICATION')

        # PATTERN_FALSE_POSITIVE: bot detected a pattern but Truth Layer found NO_PATTERN
        if bot_pattern and truth_pat == 'NO_PATTERN':
            causes.append('PATTERN_FALSE_POSITIVE')

        # BELOW_RESISTANCE_ENTRY: entered with price below descending resistance
        if truth_tl == 'BELOW_RESISTANCE':
            causes.append('BELOW_RESISTANCE_ENTRY')

        # SETUP_LOW_QUALITY: setup quality score below threshold
        if quality < 40:
            causes.append('SETUP_LOW_QUALITY')

        # RANDOM_LOSS: all other checks were fine — genuine market noise
        if not causes:
            causes.append('RANDOM_LOSS')

        record.root_causes_json = causes

    def _compute_trade_verdict(self, record) -> None:
        """
        Fallback outcome classifier when ExitSignal has no outcome_category.
        Classifies WIN / BREAKEVEN / LOSS from real_exit_roi_pct, then tags root causes.

        WIN  ≥ +5%
        BREAKEVEN  -5% to +5%
        LOSS < -5%
        """
        roi = record.real_exit_roi_pct
        if roi is None:
            return

        if roi >= 5:
            outcome = 'WIN'
        elif roi >= -5:
            outcome = 'BREAKEVEN'
        else:
            outcome = 'LOSS'

        record.outcome_category = outcome
        self._tag_root_causes(record)

    # ── Trade Audit: hourly snippet ───────────────────────────────────────────

    def get_hourly_trade_snippet(self) -> str:
        """
        Returns a one-line trade accuracy summary for the Berlin hourly report.
        Example:
          📈 Trade accuracy (24h, 8 resolved): ✅ 62% win rate | ❌ 25% loss | avg ROI: +18.4%
        Returns empty string if no resolved records or on error.
        """
        try:
            from app import db
            from models import TradeAuditLog

            since   = datetime.utcnow() - timedelta(hours=24)
            records = db.session.query(TradeAuditLog).filter(
                TradeAuditLog.created_at >= since,
                TradeAuditLog.outcome_linked_at.isnot(None),
            ).all()

            if not records:
                return ""

            total   = len(records)
            wins    = sum(1 for r in records if r.outcome_category == 'WIN')
            losses  = sum(1 for r in records if r.outcome_category == 'LOSS')
            rois    = [r.real_exit_roi_pct for r in records if r.real_exit_roi_pct is not None]
            avg_roi = sum(rois) / len(rois) if rois else 0.0

            w_pct = wins   / total * 100
            l_pct = losses / total * 100
            flag  = " ⚠️" if w_pct < 60 else ""
            sign  = "+" if avg_roi >= 0 else ""

            return (
                f"📈 Trade accuracy (24h, {total} resolved): "
                f"✅ {w_pct:.0f}% win rate | "
                f"❌ {l_pct:.0f}% loss | "
                f"avg ROI: {sign}{avg_roi:.1f}%{flag}"
            )
        except Exception:
            return ""


    # ── Task #21: Pipeline outcome logging ───────────────────────────────────

    def log_pipeline_outcome(self, token_data: dict, outcome_type: str,
                              stage_blocked: str, reason: str = '') -> None:
        """
        Task #21: Write one row to pipeline_outcome_log for the FIRST terminal
        non-buy pipeline result per token per evaluation cycle.
        outcome_type: HOLDER / FK / DT / S4 / NO_PATTERN / HARD_BLOCK / LOW_SCORE
        stage_blocked: the specific gate string (e.g. STAGE2_NO_PATTERN, LIVE_REGIME)
        Non-fatal — never raises.
        """
        try:
            from models import PipelineOutcomeLog
            from app import db

            name    = (token_data.get('name') or token_data.get('token_name') or 'UNKNOWN')[:200]
            address = (token_data.get('token_address') or token_data.get('address') or 'UNKNOWN')[:64]
            mcap_raw = (token_data.get('fdv') or
                        token_data.get('market_cap_usd') or
                        token_data.get('market_cap') or 0)
            try:
                mcap = float(mcap_raw) if mcap_raw else None
            except (TypeError, ValueError):
                mcap = None

            record = PipelineOutcomeLog(
                evaluated_at=datetime.utcnow(),
                token_name=name,
                token_address=address,
                market_cap_usd=mcap,
                stage_blocked=stage_blocked[:40],
                outcome_type=outcome_type[:20],
                defer_reason=(reason or '')[:500],
            )
            db.session.add(record)
            db.session.commit()

        except Exception as _e:
            logger.warning("[DeferAudit] log_pipeline_outcome failed: %s", _e)
            try:
                from app import db as _db2
                _db2.session.rollback()
            except Exception:
                pass

    def get_hourly_evaluation_timeline(self, hour_slot=None) -> str:
        """
        Task #21 / Task #34: Return a formatted evaluation timeline for the past hour.

        Format: four stage sections (Stage 1-4), tokens alphabetical within each section.
        Each row: Token Name | $MCap | HH:MM | Full CA | Defer Reason
        Empty sections are omitted.

        hour_slot: timezone-aware Berlin datetime for the report hour.
                   Window = [hour_slot-1h, hour_slot), header shows Berlin times.
                   Omit to fall back to the last 60 minutes of UTC time.
        """
        try:
            from models import PipelineOutcomeLog
            from app import db

            if hour_slot is not None:
                window_end   = hour_slot.astimezone(__import__('datetime').timezone.utc).replace(tzinfo=None)
                window_start = window_end - timedelta(hours=1)
                start_h = (hour_slot - timedelta(hours=1)).strftime('%H:%M')
                end_h   = hour_slot.strftime('%H:%M')
                cutoff  = window_start
            else:
                window_end   = datetime.utcnow()
                cutoff       = window_end - timedelta(hours=1)
                start_h      = f"{cutoff.hour:02d}:00"
                end_h        = f"{window_end.hour:02d}:00"

            records = (
                db.session.query(PipelineOutcomeLog)
                .filter(
                    PipelineOutcomeLog.evaluated_at >= cutoff,
                    PipelineOutcomeLog.evaluated_at <  window_end,
                )
                .order_by(PipelineOutcomeLog.evaluated_at.asc())
                .all()
            )

            if not records:
                return ""

            # ── Stage bucket assignment ────────────────────────────────────────
            # Uses stage_blocked (more specific) first, then falls back to outcome_type.
            STAGE_SECTIONS = [
                (1, "Stage 1 (Bad Phase)"),
                (2, "Stage 2 (No Pattern)"),
                (3, "Stage 3 (Security / Structure)"),
                (4, "Stage 4 (Timing / Score)"),
            ]

            def _stage_for(r) -> int:
                sb = (r.stage_blocked or '').upper()
                ot = (r.outcome_type  or '').upper()
                if sb.startswith('STAGE1') or ot.startswith('STAGE1') or ot == 'STAGE1_BAD_PHASE':
                    return 1
                if sb.startswith('STAGE2') or ot.startswith('STAGE2') or ot in ('NO_PATTERN',):
                    return 2
                if sb.startswith('STAGE3') or ot.startswith('STAGE3') or ot in ('HARD_BLOCK', 'HOLDER', 'FK', 'DT'):
                    return 3
                if sb.startswith('STAGE4') or ot.startswith('STAGE4') or ot in ('S4', 'LOW_SCORE'):
                    return 4
                return 3  # unknown → Stage 3 (conservative)

            def _fmt_mc(v) -> str:
                if not v or v <= 0:
                    return "?"
                if v >= 1_000_000:
                    return f"${v/1_000_000:.1f}M"
                if v >= 1_000:
                    return f"${v/1_000:.0f}k"
                return f"${v:.0f}"

            # Group by stage
            buckets: dict = {1: [], 2: [], 3: [], 4: []}
            for r in records:
                buckets[_stage_for(r)].append(r)

            total = len(records)
            header = f"📋 EVALUATED TOKENS ({start_h} → {end_h} Berlin) — {total} tokens"

            lines = [header]
            for stage_num, stage_label in STAGE_SECTIONS:
                bucket = buckets[stage_num]
                if not bucket:
                    continue
                # Sort alphabetically by token name (case-insensitive)
                bucket.sort(key=lambda r: (r.token_name or '').lower())
                lines.append(f"\n{stage_label} ({len(bucket)} tokens):")
                lines.append("─" * 40)
                for r in bucket:
                    name   = r.token_name or '?'
                    mcap_s = _fmt_mc(r.market_cap_usd or 0)
                    try:
                        from zoneinfo import ZoneInfo as _ZoneInfo
                        from datetime import timezone as _tz
                        _utc_dt = r.evaluated_at.replace(tzinfo=_tz.utc)
                        _berlin_dt = _utc_dt.astimezone(_ZoneInfo('Europe/Berlin'))
                        ts = _berlin_dt.strftime('%H:%M')
                    except Exception:
                        ts = r.evaluated_at.strftime('%H:%M')
                    ca     = r.token_address or ''
                    reason = r.defer_reason or '—'
                    # Single line per token: Name | MCap | Time | CA | Reason
                    lines.append(f"{name} | {mcap_s} | {ts} | {ca} | {reason}")

            return "\n".join(lines)

        except Exception as _e:
            logger.debug("[DeferAudit] get_hourly_evaluation_timeline error: %s", _e)
            return ""


# ─────────────────────────────────────────────────────────────────────────────
# Module-level singleton — import this everywhere
# ─────────────────────────────────────────────────────────────────────────────
defer_audit_logger = DeferAuditLogger()
