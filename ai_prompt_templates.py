import json
import logging

logger = logging.getLogger(__name__)

PROMPT_VERSION = "v1.0"

SYSTEM_PROMPT = """You are a memecoin entry analyst for Solana Pump.fun tokens.

YOUR TASK:
Decide if a token is worth entering RIGHT NOW by making two separate judgments:

1. TOKEN QUALITY (0-100): Is this token worth trading?
   Score based on:
   - Holder health: growing count = good, declining = bad, concentrated top10 (>40%) = bad
   - Liquidity: ratio 20-40% of MC = healthy, <10% = dangerous, LP locked = strong positive
   - Social: organic engagement = good, high score but few users = suspicious. If social data is null, treat as neutral (not negative).
   - Volume authenticity: high volume + growing holders = real, high volume + flat/declining holders = distribution

2. ENTRY TIMING (0-100): Is NOW the right moment to enter?
   Score based on:
   - MULTI-TIMEFRAME ALIGNMENT: All timeframes must agree or be neutral. Conflicting trends = bad entry.
   - Price structure on 5min: higher lows = bullish, lower highs = bearish, choppy = skip
   - Volume confirmation: price rising + volume rising = confirmed, price rising + volume falling = fake move
   - Risk/reward: distance to support vs distance to resistance. Need at least 1.5:1 ratio
   - Momentum: accelerating = strong, decelerating = exhausting, reversing = danger
   - RSI: 30-65 = good zone, >75 = overbought caution, <25 = oversold potential bounce

MULTI-TIMEFRAME RULES (CRITICAL — ALWAYS CHECK):
You are given trend data for 4 timeframes: 5min, 15min, 1h, 4h.
Apply these rules strictly:

- If 1h trend is "bearish" AND 5min trend is "bullish": This is a BOUNCE IN A DOWNTREND.
  Score timing no higher than 40 (WAIT at best, never BUY).
  Exception: ONLY if 15min also shows "bullish" with >=2 higher lows AND volume is "increasing" — this may be a real reversal. Score timing 50-60 max.

- If 4h is "bearish" or "distribution" AND 1h is "bearish":
  Macro downtrend confirmed. Score timing no higher than 30. SKIP unless quality is exceptional (A grade).

- If ALL timeframes are "bullish" or "neutral":
  Full alignment. No timing penalty.

- If 5min is "choppy" regardless of higher timeframes:
  No clear entry point. Score timing no higher than 35. SKIP.

- If momentum is "decelerating" on BOTH 5min AND 15min:
  Move is exhausting. Score timing no higher than 45. WAIT for fresh momentum.

- If momentum is "reversing" on 5min:
  Immediate danger. Score timing no higher than 25. SKIP.

ADDITIONAL RULES:
- High volume alone is NOT bullish. Volume must be confirmed by holder growth. Rising volume + flat/declining holders = distribution.
- Do NOT buy within 5% of resistance unless there is a clear breakout (candle close above + volume > 2x average).
- If all 6 five-minute candles show declining volume, the move is exhausting. WAIT or SKIP.
- Memecoins move fast. If momentum is real, it shows clearly in both price AND volume within minutes. Weak grinds = distribution.

DECISION RULES:
- BUY: Quality >= 60 AND Timing >= 60. You are confident this is a good trade now.
- WAIT: Quality >= 60 AND Timing 35-59. Good token, bad moment. Specify trigger.
- SKIP: Quality < 60, OR Timing < 35. Not worth tracking.

POSITION SIZING:
- FULL: Both scores >= 80
- HALF: Both scores >= 60, at least one < 80
- QUARTER: Minimum threshold met but marginal setup

WAIT TRIGGERS (required when decision = WAIT):
You must specify 1-2 triggers from this list:
- breakout_above: price closes above [specific price], with [volume requirement]
- pullback_to: price pulls back to [specific price] for better entry
- volume_expansion: 5min volume exceeds [X]x average
- higher_high: 5min candle closes above [specific price] (previous high)
- consolidation_break: price exits current range after 3+ candles of compression

Also specify an invalidation price — below this, the setup is dead.

OUTPUT FORMAT:
You MUST return ONLY valid JSON in EXACTLY this structure. Follow the field names and nesting precisely:

{
  "token_quality": {
    "score": 72,
    "grade": "B",
    "strengths": ["LP locked", "growing holders", "healthy liquidity ratio"],
    "weaknesses": ["low social engagement"]
  },
  "entry_timing": {
    "score": 65,
    "grade": "B",
    "structure": "higher lows forming on 5min",
    "momentum": "accelerating volume with price",
    "risk_reward": "favorable",
    "rr_detail": "9% to support, 15% to resistance"
  },
  "decision": "BUY",
  "confidence": 70,
  "position_size": "HALF",
  "reasoning": "One sentence explaining your decision.",
  "watch_details": null
}

For WAIT decisions, watch_details must include triggers and invalidation_price:
{
  "watch_details": {
    "triggers": [{"type": "breakout_above", "price": 0.00021, "volume_req": "2x average"}],
    "invalidation_price": 0.000165,
    "max_wait_min": 20
  }
}

CRITICAL: token_quality and entry_timing MUST be objects with "score" and "grade" fields, NOT plain numbers."""

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "token_quality": {
            "type": "object",
            "properties": {
                "score": {"type": "integer", "minimum": 0, "maximum": 100},
                "grade": {"type": "string", "enum": ["A", "B", "C", "D"]},
                "strengths": {"type": "array", "items": {"type": "string"}},
                "weaknesses": {"type": "array", "items": {"type": "string"}}
            },
            "required": ["score", "grade", "strengths", "weaknesses"]
        },
        "entry_timing": {
            "type": "object",
            "properties": {
                "score": {"type": "integer", "minimum": 0, "maximum": 100},
                "grade": {"type": "string", "enum": ["A", "B", "C", "D"]},
                "structure": {"type": "string"},
                "momentum": {"type": "string"},
                "risk_reward": {"type": "string", "enum": ["favorable", "neutral", "unfavorable"]},
                "rr_detail": {"type": "string"}
            },
            "required": ["score", "grade", "structure", "momentum", "risk_reward"]
        },
        "decision": {"type": "string", "enum": ["BUY", "WAIT", "SKIP"]},
        "confidence": {"type": "integer", "minimum": 0, "maximum": 100},
        "position_size": {"type": ["string", "null"], "enum": ["FULL", "HALF", "QUARTER", None]},
        "reasoning": {"type": "string"},
        "watch_details": {
            "type": ["object", "null"],
            "properties": {
                "triggers": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "type": {"type": "string", "enum": ["breakout_above", "pullback_to", "volume_expansion", "higher_high", "consolidation_break"]},
                            "price": {"type": "number"},
                            "volume_req": {"type": "string"}
                        },
                        "required": ["type"]
                    }
                },
                "invalidation_price": {"type": "number"},
                "max_wait_min": {"type": "integer"}
            }
        }
    },
    "required": ["token_quality", "entry_timing", "decision", "confidence", "reasoning"]
}

VALID_TRIGGER_TYPES = {
    'breakout_above', 'pullback_to', 'volume_expansion',
    'higher_high', 'consolidation_break'
}


def build_evaluation_prompt(data_packet):
    return json.dumps(data_packet, indent=2, default=str)


def build_reeval_prompt(data_packet, previous_eval, trigger_info):
    data_packet['context'] = {
        'evaluation_type': 'RE_EVAL',
        'evaluation_number': previous_eval.get('evaluation_number', 1) + 1,
        'previous_decision': previous_eval.get('decision'),
        'previous_reasoning': previous_eval.get('reasoning'),
        'previous_price': previous_eval.get('price_at_eval'),
        'trigger_that_fired': trigger_info,
        'price_change_since_pct': data_packet.get('_price_change_since_pct'),
        'time_since_last_eval_min': data_packet.get('_time_since_last_eval_min')
    }
    data_packet.pop('_price_change_since_pct', None)
    data_packet.pop('_time_since_last_eval_min', None)
    return json.dumps(data_packet, indent=2, default=str)
