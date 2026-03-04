"""
T006 (Mar 2026): Macro Timeframe Exit Filter — 5m trend detector.

Classifies the 5-minute chart into BULLISH / NEUTRAL / BEARISH using three signals:
  1. Linear regression slope over last 20 closes
  2. Higher low structure (last 4 lows)
  3. Macro support break (price vs 20-candle floor)

Used by token_monitoring_manager.py every 5 minutes per active position.
No new dependencies — pure Python stdlib only.
"""

from enum import Enum
from typing import List, Dict, Any, Tuple
import logging

logger = logging.getLogger(__name__)


class MacroTrend(Enum):
    BULLISH = "BULLISH"
    NEUTRAL = "NEUTRAL"
    BEARISH = "BEARISH"


def detect_macro_trend(ohlcv_5m: List[Dict[str, Any]]) -> Tuple[MacroTrend, str]:
    """
    Classify 5m chart into BULLISH / NEUTRAL / BEARISH.

    Args:
        ohlcv_5m: List of OHLCV candle dicts with at least 'close', 'low' keys.
                  Oldest candle first (same format as get_5m_candle_history).

    Returns:
        (MacroTrend, reason_string) — reason is a short human-readable summary
        that gets stored in state.macro_trend_reason and logged to Telegram.

    Edge cases:
        - Fewer than 10 candles → NEUTRAL (insufficient data, do not delay exits)
        - Any computation error → NEUTRAL (safe default)
        - All identical prices → NEUTRAL (slope = 0, classified as neither)
    """
    try:
        if not ohlcv_5m or len(ohlcv_5m) < 10:
            return MacroTrend.NEUTRAL, "insufficient_data"

        # Work with the most recent candles (last 20 for slope, last 4 lows for HL)
        recent = ohlcv_5m[-20:] if len(ohlcv_5m) >= 20 else ohlcv_5m

        closes = [float(c.get('close', 0) or 0) for c in recent]
        lows = [float(c.get('low', 0) or 0) for c in recent]

        # Guard against zero prices (data quality issue)
        closes = [p for p in closes if p > 0]
        lows = [p for p in lows if p > 0]

        if len(closes) < 10 or len(lows) < 4:
            return MacroTrend.NEUTRAL, "insufficient_valid_candles"

        # ── Step 1: Linear Regression Slope (normalized by mean price) ──────────
        # Expert-adjusted threshold: 0.0006 (not 0.001) to avoid misclassifying
        # real trends as neutral on 5m memecoin charts.
        n = len(closes)
        x = list(range(n))
        sum_x = sum(x)
        sum_y = sum(closes)
        sum_xy = sum(x[i] * closes[i] for i in range(n))
        sum_x2 = sum(xi * xi for xi in x)

        denom = n * sum_x2 - sum_x * sum_x
        if denom == 0:
            slope_norm = 0.0
        else:
            raw_slope = (n * sum_xy - sum_x * sum_y) / denom
            mean_price = sum_y / n if n > 0 else 1.0
            slope_norm = raw_slope / mean_price if mean_price > 0 else 0.0

        BULLISH_SLOPE_THRESHOLD = 0.0006
        BEARISH_SLOPE_THRESHOLD = -0.0006

        bullish_slope = slope_norm > BULLISH_SLOPE_THRESHOLD
        bearish_slope = slope_norm < BEARISH_SLOPE_THRESHOLD

        # ── Step 2: Higher Low Detection (last 4 candle lows) ───────────────────
        last4_lows = lows[-4:]
        higher_lows = (
            len(last4_lows) == 4 and
            last4_lows[0] < last4_lows[1] < last4_lows[2] < last4_lows[3]
        )

        # ── Step 3: Macro Support Break ──────────────────────────────────────────
        # dominant_support = lowest low of the ESTABLISHED window (excluding last 2 candles).
        # Excluding the last 2 candles is critical: if we used all candles, the crash itself
        # would set the new min — making it impossible for price to be below it. By anchoring
        # the floor to candles before the recent drop, we can detect "price crashed through floor."
        # 3% buffer accounts for memecoin wick noise.
        support_window = lows[:-2] if len(lows) >= 4 else lows
        dominant_support = min(support_window)
        current_price = closes[-1]
        macro_support_broken = current_price < dominant_support * 0.97

        # ── Classification ────────────────────────────────────────────────────────
        signals = []
        if bullish_slope:
            signals.append(f"slope+{slope_norm:.4f}")
        if higher_lows:
            signals.append("HL_structure")
        if bearish_slope:
            signals.append(f"slope{slope_norm:.4f}")
        if macro_support_broken:
            signals.append(f"support_broken({current_price:.6f}<{dominant_support:.6f}*0.97)")

        if (bullish_slope or higher_lows) and not macro_support_broken:
            reason = "bullish: " + ", ".join(signals) if signals else "bullish: slope+HL"
            logger.debug(f"📈 [MACRO TREND] BULLISH — {reason}")
            return MacroTrend.BULLISH, reason

        if bearish_slope and macro_support_broken:
            reason = "bearish: " + ", ".join(signals) if signals else "bearish: slope+support_break"
            logger.debug(f"📉 [MACRO TREND] BEARISH — {reason}")
            return MacroTrend.BEARISH, reason

        # Neutral: sideways, mixed signals, or insufficient clarity
        reason = "neutral"
        if signals:
            reason = "neutral: " + ", ".join(signals)
        logger.debug(f"➡ [MACRO TREND] NEUTRAL — {reason}")
        return MacroTrend.NEUTRAL, reason

    except Exception as e:
        logger.warning(f"detect_macro_trend error: {e} — defaulting to NEUTRAL")
        return MacroTrend.NEUTRAL, f"error: {e}"
