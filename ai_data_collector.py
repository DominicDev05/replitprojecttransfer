import asyncio
import os
import time
import logging
from datetime import datetime
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


async def _fetch_candle_data(token_address, interval, limit):
    try:
        from dexpaprika_adapter import dexpaprika
        candles = await dexpaprika.get_ohlcv(token_address, interval=interval, limit=limit)
        if candles:
            return candles
    except Exception as e:
        logger.warning(f"DexPaprika {interval} candles failed for {token_address}: {e}")
    return None


async def _fetch_multi_timeframe_candles(token_address):
    tf_config = [
        ('5m', '5m', 60),
        ('15m', '15m', 30),
        ('1h', '1h', 24),
        ('4h', '1h', 96),
    ]

    tasks = [_fetch_candle_data(token_address, interval, limit) for _, interval, limit in tf_config]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    candle_data = {}
    for i, (tf_name, _, _) in enumerate(tf_config):
        result = results[i]
        if isinstance(result, Exception) or result is None:
            candle_data[tf_name] = None
        else:
            candle_data[tf_name] = result

    return candle_data


def _classify_trend(candles):
    if not candles or len(candles) < 5:
        return {'trend': 'unknown', 'momentum': 'unknown', 'higher_lows': False, 'lower_highs': False}

    recent = candles[-10:] if len(candles) >= 10 else candles
    closes = [c.get('close', c.get('c', 0)) for c in recent]
    highs = [c.get('high', c.get('h', 0)) for c in recent]
    lows = [c.get('low', c.get('l', 0)) for c in recent]
    volumes = [c.get('volume', c.get('v', 0)) for c in recent]

    if len(closes) < 3:
        return {'trend': 'unknown', 'momentum': 'unknown', 'higher_lows': False, 'lower_highs': False}

    higher_lows = all(lows[i] >= lows[i-1] * 0.98 for i in range(max(1, len(lows)-4), len(lows)))
    lower_highs = all(highs[i] <= highs[i-1] * 1.02 for i in range(max(1, len(highs)-4), len(highs)))

    first_half_avg = sum(closes[:len(closes)//2]) / max(1, len(closes[:len(closes)//2]))
    second_half_avg = sum(closes[len(closes)//2:]) / max(1, len(closes[len(closes)//2:]))

    if first_half_avg == 0:
        pct_change = 0
    else:
        pct_change = ((second_half_avg - first_half_avg) / first_half_avg) * 100

    if pct_change > 3:
        trend = 'bullish'
    elif pct_change < -3:
        trend = 'bearish'
    elif abs(pct_change) < 1 and not higher_lows and not lower_highs:
        trend = 'choppy'
    else:
        trend = 'neutral'

    vol_first = sum(volumes[:len(volumes)//2]) / max(1, len(volumes[:len(volumes)//2]))
    vol_second = sum(volumes[len(volumes)//2:]) / max(1, len(volumes[len(volumes)//2:]))

    if vol_first == 0:
        momentum = 'unknown'
    elif vol_second > vol_first * 1.3:
        momentum = 'accelerating'
    elif vol_second < vol_first * 0.7:
        momentum = 'decelerating'
    elif pct_change < -2 and vol_second > vol_first:
        momentum = 'reversing'
    else:
        momentum = 'steady'

    return {
        'trend': trend,
        'momentum': momentum,
        'higher_lows': higher_lows,
        'lower_highs': lower_highs,
        'pct_change': round(pct_change, 2),
    }


def _analyze_candles(candles):
    if not candles or len(candles) < 3:
        return None

    closes = [c.get('close', c.get('c', 0)) for c in candles]
    highs = [c.get('high', c.get('h', 0)) for c in candles]
    lows = [c.get('low', c.get('l', 0)) for c in candles]
    volumes = [c.get('volume', c.get('v', 0)) for c in candles]

    current_price = closes[-1] if closes else 0
    high_price = max(highs) if highs else 0
    low_price = min(lows) if lows else 0

    avg_volume = sum(volumes) / len(volumes) if volumes else 0
    recent_volume = volumes[-1] if volumes else 0

    recent_6_vols = volumes[-6:] if len(volumes) >= 6 else volumes
    declining_volume = all(recent_6_vols[i] <= recent_6_vols[i-1] for i in range(1, len(recent_6_vols))) if len(recent_6_vols) >= 2 else False

    return {
        'current_price': current_price,
        'high': high_price,
        'low': low_price,
        'avg_volume': round(avg_volume, 2),
        'recent_volume': recent_volume,
        'volume_ratio': round(recent_volume / avg_volume, 2) if avg_volume > 0 else 0,
        'candle_count': len(candles),
        'declining_volume_6_candles': declining_volume,
    }


def _calculate_rsi_simple(prices, period=14):
    if len(prices) < period + 1:
        return None
    deltas = [prices[i] - prices[i-1] for i in range(1, len(prices))]
    gains = [d if d > 0 else 0 for d in deltas[-period:]]
    losses = [-d if d < 0 else 0 for d in deltas[-period:]]
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return round(100 - (100 / (1 + rs)), 1)


def _get_support_resistance(candles):
    if not candles or len(candles) < 10:
        return {'support': None, 'resistance': None}

    closes = [c.get('close', c.get('c', 0)) for c in candles]
    highs = [c.get('high', c.get('h', 0)) for c in candles]
    lows = [c.get('low', c.get('l', 0)) for c in candles]
    current = closes[-1]

    supports = []
    resistances = []

    for i in range(2, len(lows) - 2):
        if lows[i] < lows[i-1] and lows[i] < lows[i-2] and lows[i] < lows[i+1] and lows[i] < lows[i+2]:
            if lows[i] < current:
                supports.append(lows[i])

    for i in range(2, len(highs) - 2):
        if highs[i] > highs[i-1] and highs[i] > highs[i-2] and highs[i] > highs[i+1] and highs[i] > highs[i+2]:
            if highs[i] > current:
                resistances.append(highs[i])

    nearest_support = max(supports) if supports else min(lows)
    nearest_resistance = min(resistances) if resistances else max(highs)

    support_dist = ((current - nearest_support) / current * 100) if current > 0 and nearest_support else 0
    resistance_dist = ((nearest_resistance - current) / current * 100) if current > 0 and nearest_resistance else 0

    return {
        'support': nearest_support,
        'resistance': nearest_resistance,
        'support_distance_pct': round(support_dist, 2),
        'resistance_distance_pct': round(resistance_dist, 2),
    }


async def _fetch_social_data(token_data):
    try:
        from social_verification import SocialVerifier
        verifier = SocialVerifier()
        result = await verifier.assess_social(token_data)
        return {
            'social_score': result.get('social_score'),
            'tweet_count': result.get('tweet_count', result.get('mention_count_24h', 0)),
            'unique_users': result.get('unique_users', 0),
            'avg_engagement': result.get('avg_engagement', 0),
            'sentiment_score': result.get('sentiment_score'),
            'is_trending': result.get('is_trending', False),
            'social_status': result.get('social_status', 'unknown'),
        }
    except Exception as e:
        logger.warning(f"Social data fetch failed: {e}")
        return None


def _detect_downtrend(candles_15m, candles_5m):
    if not candles_15m or len(candles_15m) < 10:
        return False, None

    highs = [c.get('high', c.get('h', 0)) for c in candles_15m]
    closes = [c.get('close', c.get('c', 0)) for c in candles_15m]

    swing_highs = []
    for i in range(2, len(highs) - 2):
        if highs[i] > highs[i-1] and highs[i] > highs[i-2] and highs[i] > highs[i+1] and highs[i] > highs[i+2]:
            swing_highs.append(highs[i])

    if len(swing_highs) >= 3:
        last_3 = swing_highs[-3:]
        if last_3[2] < last_3[1] < last_3[0]:
            return True, 'LOWER_SWING_HIGHS'

    if len(closes) >= 10:
        ma_15m = sum(closes[-10:]) / 10
        current = closes[-1]
        recent_highs = highs[-6:]
        lower_highs_forming = len(recent_highs) >= 3 and all(
            recent_highs[i] <= recent_highs[i-1] * 1.01 for i in range(1, len(recent_highs))
        )
        if current < ma_15m and lower_highs_forming:
            return True, 'BELOW_MA_LOWER_HIGHS'

    return False, None


_USE_CONTINUATION_ENTRY = os.environ.get('USE_CONTINUATION_ENTRY', 'false').lower() == 'true'

def _compute_lifecycle_data(token_data):
    """v1.6 lifecycle inputs for the AI prompt.

    Reads directly from token_data keys when present (so any upstream pipeline
    that populates these flows through transparently). Returns explicit nulls
    where data is unavailable — the prompt's PART 5 classification logic
    handles unknown values by falling back to MC/liquidity/age proxies.

    Schema:
      bonded: bool | None — True when bonding curve graduation is confirmed
      seconds_since_migration: int | None — seconds since Raydium/PumpSwap pair
        creation; only computed when bonded is known True
      bonding_curve_pct_complete: float | None — 0.0–100.0; pre-graduation only
      recent_curve_buy_volume_10m: float | None — USD buy volume on bonding
        curve over last 10m (pre-graduation only)
      prior_curve_buy_volume_10m: float | None — USD buy volume on bonding
        curve over the 10m window prior to that
    """
    bonded_raw = token_data.get('bonded')
    if bonded_raw is None:
        bcc = token_data.get('bonding_curve_complete')
        bonded = bool(bcc) if bcc is not None else None
    else:
        bonded = bool(bonded_raw)

    # v1.6: do NOT fall back to age_hours — token age != migration age, and
    # the AI's JUST_BONDED vs POST_BOND_MATURE phase classification depends on
    # accurate post-migration timing. Surface unknown as null so the AI sees
    # the gap explicitly rather than acting on a misleading inference.
    raw_ssm = token_data.get('seconds_since_migration')
    seconds_since_migration = None
    if raw_ssm is not None:
        try:
            ssm_val = int(float(raw_ssm))
            if ssm_val >= 0:
                seconds_since_migration = ssm_val
        except (TypeError, ValueError):
            seconds_since_migration = None

    def _to_float_or_none(v):
        if v is None:
            return None
        try:
            return float(v)
        except (TypeError, ValueError):
            return None

    return {
        'bonded': bonded,
        'seconds_since_migration': (
            int(seconds_since_migration) if seconds_since_migration is not None else None
        ),
        'bonding_curve_pct_complete': _to_float_or_none(
            token_data.get('bonding_curve_pct_complete')
        ),
        'recent_curve_buy_volume_10m': _to_float_or_none(
            token_data.get('recent_curve_buy_volume_10m')
        ),
        'prior_curve_buy_volume_10m': _to_float_or_none(
            token_data.get('prior_curve_buy_volume_10m')
        ),
    }


def _continuation_default_fields():
    return {
        'continuation_entry_valid': False,
        'continuation_pattern': None,
        'continuation_strength': None,
        'continuation_block_reason': None,
        'continuation_patterns_matched': [],
        'continuation_uptrend_confirmed': False,
        'continuation_uptrend_source': None,
        'continuation_volume_state': None,
        'continuation_volume_ratio': None,
        'continuation_extension_pct': None,
        'continuation_rr_ratio': None,
        'continuation_pullback_depth_pct': None,
        'continuation_range_position_pct': None,
        'continuation_candles_since_breakout': None,
    }


def _compute_mode_signals(tf_trends, candle_analysis, sr_data, multi_tf_candles=None):
    try:
        resistance_dist = sr_data.get('resistance_distance_pct')
        volume_ratio = candle_analysis.get('volume_ratio') if candle_analysis else None

        if resistance_dist is not None and resistance_dist < 0 and volume_ratio is not None and volume_ratio > 1.5:
            breakout_detected = True
        else:
            breakout_detected = False

        if resistance_dist is not None and resistance_dist > 0 and resistance_dist < 3:
            near_resistance = True
        else:
            near_resistance = None if resistance_dist is None else False

        alignment = 0
        bearish_count = 0
        for tf_name in ['5m', '15m', '1h', '4h']:
            trend_info = tf_trends.get(tf_name, {})
            trend = trend_info.get('trend', 'unknown')
            if trend == 'unknown':
                continue
            if trend in ('bullish', 'neutral'):
                alignment += 1
            if trend == 'bearish':
                bearish_count += 1

        if volume_ratio is not None:
            if volume_ratio > 1.3:
                volume_trend = "expanding"
            elif volume_ratio >= 0.7:
                volume_trend = "steady"
            else:
                volume_trend = "declining"
        else:
            volume_trend = None

        tf_5m = tf_trends.get('5m', {})
        higher_lows = tf_5m.get('higher_lows', False)
        lower_highs = tf_5m.get('lower_highs', False)
        tf_5m_trend = tf_5m.get('trend', 'unknown')

        if tf_5m_trend == 'unknown':
            structure_type = "unknown"
        elif higher_lows and not lower_highs:
            structure_type = "higher_lows"
        elif lower_highs and not higher_lows:
            structure_type = "lower_highs"
        elif higher_lows and lower_highs:
            structure_type = "range"
        else:
            structure_type = "no_structure"

        support_dist_pct = sr_data.get('support_distance_pct')
        resistance_dist_pct = sr_data.get('resistance_distance_pct')

        downtrend_detected = False
        downtrend_reason = None
        if multi_tf_candles and isinstance(multi_tf_candles, dict):
            candles_15m = multi_tf_candles.get('15m')
            candles_5m = multi_tf_candles.get('5m')
            downtrend_detected, downtrend_reason = _detect_downtrend(candles_15m, candles_5m)
            if downtrend_detected:
                logger.info(f"DOWNTREND_DETECTED: {downtrend_reason}")

        result = {
            'breakout_detected': breakout_detected,
            'near_resistance': near_resistance,
            'multi_tf_alignment': alignment,
            'multi_tf_bearish_count': bearish_count,
            'volume_trend': volume_trend,
            'structure_type': structure_type,
            'support_distance_pct': support_dist_pct,
            'resistance_distance_pct': resistance_dist_pct,
            'downtrend_detected': downtrend_detected,
            'downtrend_reason': downtrend_reason,
        }
        result.update(_continuation_default_fields())

        try:
            _c5_len = len((multi_tf_candles or {}).get('5m') or []) if multi_tf_candles else 0
            _c15_len = len((multi_tf_candles or {}).get('15m') or []) if multi_tf_candles else 0
            _c1h_len = len((multi_tf_candles or {}).get('1h') or []) if multi_tf_candles else 0
            logger.info(
                f"CE_GATE: flag={_USE_CONTINUATION_ENTRY} "
                f"mtf_present={bool(multi_tf_candles)} "
                f"5m={_c5_len} 15m={_c15_len} 1h={_c1h_len} "
                f"will_run={bool(_USE_CONTINUATION_ENTRY and multi_tf_candles)}"
            )
        except Exception:
            pass

        if _USE_CONTINUATION_ENTRY and multi_tf_candles:
            try:
                from continuation_entry_detector import evaluate_continuation
                c5 = multi_tf_candles.get('5m') or []
                c15 = multi_tf_candles.get('15m') or []
                c1h = multi_tf_candles.get('1h') or []
                current_price = None
                if c5:
                    last = c5[-1]
                    current_price = float(last.get('close', last.get('c', 0)) or 0)
                ce = evaluate_continuation(c5, c15, c1h, sr_data, current_price)
                result['continuation_entry_valid'] = ce.get('continuation_entry_valid', False)
                result['continuation_pattern'] = ce.get('continuation_pattern')
                result['continuation_strength'] = ce.get('continuation_strength')
                result['continuation_block_reason'] = ce.get('continuation_block_reason')
                result['continuation_patterns_matched'] = ce.get('continuation_patterns_matched', [])
                result['continuation_uptrend_confirmed'] = ce.get('uptrend_confirmed', False)
                result['continuation_uptrend_source'] = ce.get('uptrend_source')
                result['continuation_volume_state'] = ce.get('volume_state')
                result['continuation_volume_ratio'] = ce.get('volume_ratio')
                result['continuation_extension_pct'] = ce.get('extension_pct')
                result['continuation_rr_ratio'] = ce.get('rr_ratio')
                result['continuation_pullback_depth_pct'] = ce.get('pullback_depth_pct')
                result['continuation_range_position_pct'] = ce.get('range_position_pct')
                result['continuation_candles_since_breakout'] = ce.get('candles_since_breakout')
                if result['continuation_entry_valid']:
                    logger.info(
                        f"CONTINUATION_ENTRY_VALID: pattern={result['continuation_pattern']} "
                        f"tier={result['continuation_strength']} "
                        f"matched={result['continuation_patterns_matched']} "
                        f"vol={result['continuation_volume_state']} "
                        f"ext={result['continuation_extension_pct']} "
                        f"rr={result['continuation_rr_ratio']}"
                    )
                elif result['continuation_block_reason']:
                    logger.debug(
                        f"continuation_block: {result['continuation_block_reason']}"
                    )
            except Exception as ce_err:
                logger.warning(f"Continuation detector failed: {ce_err}")

        return result
    except Exception as e:
        logger.warning(f"Mode signals computation failed: {e}")
        fallback = {
            'breakout_detected': False,
            'near_resistance': None,
            'multi_tf_alignment': 0,
            'multi_tf_bearish_count': 0,
            'volume_trend': None,
            'structure_type': "unknown",
            'support_distance_pct': None,
            'resistance_distance_pct': None,
            'downtrend_detected': False,
            'downtrend_reason': None,
        }
        fallback.update(_continuation_default_fields())
        return fallback


async def collect_token_data(token_address, token_data, partial=False):
    start_time = time.time()

    tasks = [_fetch_multi_timeframe_candles(token_address)]
    if not partial:
        social_data_input = {
            'name': token_data.get('name', ''),
            'symbol': token_data.get('symbol', ''),
            'market_cap': token_data.get('market_cap', 0),
            'age_hours': token_data.get('age_hours', 0),
            'vol_5min': token_data.get('vol_5min', 0),
        }
        tasks.append(_fetch_social_data(social_data_input))
    else:
        tasks.append(asyncio.coroutine(lambda: None)() if False else asyncio.sleep(0))

    results = await asyncio.gather(*tasks, return_exceptions=True)

    multi_tf_candles = results[0] if not isinstance(results[0], Exception) else {}
    social = results[1] if len(results) > 1 and not isinstance(results[1], Exception) and not partial else None

    tf_trends = {}
    for tf_name in ['5m', '15m', '1h', '4h']:
        candles = multi_tf_candles.get(tf_name) if isinstance(multi_tf_candles, dict) else None
        tf_trends[tf_name] = _classify_trend(candles)

    candles_5m = multi_tf_candles.get('5m') if isinstance(multi_tf_candles, dict) else None
    candle_analysis = _analyze_candles(candles_5m)

    sr_data = _get_support_resistance(candles_5m) if candles_5m else {'support': None, 'resistance': None}

    # 🆕 Apr 17, 2026: Chart-anchored detector (Phase 1, behind feature flag)
    # When USE_CHART_ANCHORED_TP=true, compute zones for chart-anchored TP system.
    # Always runs as ADDITIVE — does not modify sr_data; legacy support/resistance
    # from _get_support_resistance is preserved for all existing consumers.
    zones_result = None
    if os.environ.get('USE_CHART_ANCHORED_TP', 'false').lower() == 'true' and candles_5m:
        try:
            from chart_resistance_detector import detect_zones
            current_price = token_data.get('price', 0) or (
                candles_5m[-1].get('close', candles_5m[-1].get('c', 0)) if candles_5m else 0
            )
            candles_15m_for_detector = multi_tf_candles.get('15m') if isinstance(multi_tf_candles, dict) else None
            zones_result = detect_zones(candles_5m, candles_15m_for_detector, current_price)
        except Exception as e:
            logger.warning(f"chart_resistance_detector failed (fallback to legacy SR): {e}")
            zones_result = None

    closes_5m = [c.get('close', c.get('c', 0)) for c in candles_5m] if candles_5m else []
    rsi = _calculate_rsi_simple(closes_5m)

    mode_signals = _compute_mode_signals(tf_trends, candle_analysis, sr_data, multi_tf_candles=multi_tf_candles if isinstance(multi_tf_candles, dict) else None)

    lifecycle = _compute_lifecycle_data(token_data)

    data_packet = {
        'token': {
            'address': token_address,
            'name': token_data.get('name', ''),
            'symbol': token_data.get('symbol', ''),
        },
        'market': {
            'market_cap': token_data.get('market_cap', 0),
            'liquidity': token_data.get('liquidity', 0),
            'liquidity_mc_ratio': round(token_data.get('liquidity', 0) / max(1, token_data.get('market_cap', 1)) * 100, 1),
            'volume_24h': token_data.get('volume_24h', token_data.get('vol_24h', 0)),
            'volume_5m': token_data.get('vol_5min', token_data.get('volume_5m', 0)),
            'price': token_data.get('price', candle_analysis.get('current_price', 0) if candle_analysis else 0),
            'age_hours': token_data.get('age_hours', 0),
            'lp_locked': token_data.get('lp_locked', token_data.get('liquidity_locked', None)),
        },
        'holders': {
            'count': token_data.get('holder_count', None),
            'top10_concentration': token_data.get('top10_concentration', None),
            'holder_growth_trend': token_data.get('holder_growth_trend', None),
            'holder_type': token_data.get('holder_type', None),
        },
        'social': social if social else {
            'social_score': None,
            'tweet_count': None,
            'unique_users': None,
            'avg_engagement': None,
            'sentiment_score': None,
            'is_trending': None,
            'social_status': 'unavailable',
        },
        'technical': {
            'rsi': rsi,
            'support': sr_data.get('support'),
            'resistance': sr_data.get('resistance'),
            'support_distance_pct': sr_data.get('support_distance_pct'),
            'resistance_distance_pct': sr_data.get('resistance_distance_pct'),
        },
        'security': {
            'confidence_penalty': token_data.get('security_confidence_penalty', 0),
            'cluster_profiles': token_data.get('cluster_profiles', []),
            'cluster_detection_failed': token_data.get('cluster_detection_failed', False),
            'origin_confidence': token_data.get('origin_verification_confidence', 'high'),
        },
        'candle_analysis': candle_analysis,
        'timeframe_trends': tf_trends,
        'mode_signals': mode_signals,
        # 🆕 Apr 22, 2026 (v1.6): lifecycle phase inputs for prompt PART 5
        'lifecycle': lifecycle,
        # 🆕 Apr 17, 2026: chart-anchored detector output (None when feature flag off)
        'chart_data': {
            'zones_result': zones_result,
            'detection_quality': zones_result.detection_quality if zones_result else None,
        },
        '_collection_ms': int((time.time() - start_time) * 1000),
    }

    if partial and token_data.get('_previous_social'):
        data_packet['social'] = token_data['_previous_social']

    return data_packet
