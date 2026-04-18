"""
Validator harness for chart_resistance_detector (Apr 17, 2026 — Part 7 §2.10.2).

Reads a JSON of expert-marked charts and reports precision/recall.
Gate to live launch: recall >= 80% AND precision >= 60% on >= 20 marked charts.

Input JSON format:
[
  {
    "token": "ABC",
    "candles_5m": [{"t":..., "o":..., "h":..., "l":..., "c":..., "v":...}, ...],
    "candles_15m": [...] | null,
    "current_price": 1.23,
    "marked_resistances": [1.30, 1.55, 2.10]   // expert-confirmed levels
  },
  ...
]

A predicted zone counts as a TRUE POSITIVE if it lands within ±2% of any marked level.

Run:
  python chart_resistance_detector_validator.py path/to/marked_charts.json
"""
import json
import sys
from typing import List, Dict

from chart_resistance_detector import detect_zones


TOLERANCE_PCT = 2.0  # ±2% match window


def _within_tolerance(predicted: float, target: float) -> bool:
    if target <= 0:
        return False
    return abs(predicted - target) / target * 100.0 <= TOLERANCE_PCT


def _zone_price(z) -> float:
    """Return the representative price of a zone dict."""
    if isinstance(z, dict):
        return float(z.get('price') or z.get('center') or z.get('level') or 0)
    return float(getattr(z, 'price', 0) or getattr(z, 'center', 0))


def evaluate(charts: List[Dict]) -> Dict:
    total_marked = 0
    total_predicted = 0
    true_positives = 0
    matched_marks = 0
    per_chart = []

    for ch in charts:
        token = ch.get('token', '?')
        marked = list(ch.get('marked_resistances') or [])
        candles_5m = ch.get('candles_5m') or []
        candles_15m = ch.get('candles_15m')
        current_price = float(ch.get('current_price') or 0)

        result = detect_zones(candles_5m, candles_15m, current_price)
        predicted_prices = [_zone_price(z) for z in (result.resistance_zones or [])] if result else []
        predicted_prices = [p for p in predicted_prices if p > 0]

        tp = 0
        # Predicted zones that match at least one marked level
        for pp in predicted_prices:
            if any(_within_tolerance(pp, m) for m in marked):
                tp += 1
        # Marked levels that get matched by at least one predicted zone (for recall)
        m_hits = 0
        for m in marked:
            if any(_within_tolerance(pp, m) for pp in predicted_prices):
                m_hits += 1

        total_marked += len(marked)
        total_predicted += len(predicted_prices)
        true_positives += tp
        matched_marks += m_hits

        per_chart.append({
            'token': token,
            'marked': len(marked),
            'predicted': len(predicted_prices),
            'tp': tp,
            'matched_marks': m_hits,
            'detection_quality': getattr(result, 'detection_quality', None) if result else None,
        })

    precision = (true_positives / total_predicted * 100.0) if total_predicted > 0 else 0.0
    recall = (matched_marks / total_marked * 100.0) if total_marked > 0 else 0.0

    return {
        'n_charts': len(charts),
        'total_marked': total_marked,
        'total_predicted': total_predicted,
        'true_positives': true_positives,
        'matched_marks': matched_marks,
        'precision_pct': round(precision, 2),
        'recall_pct': round(recall, 2),
        'gate_pass': (recall >= 80.0 and precision >= 60.0 and len(charts) >= 20),
        'per_chart': per_chart,
    }


def main():
    if len(sys.argv) < 2:
        print("usage: python chart_resistance_detector_validator.py <marked_charts.json>")
        sys.exit(2)
    with open(sys.argv[1], 'r') as f:
        charts = json.load(f)
    if not isinstance(charts, list):
        print("ERROR: input JSON must be a list of chart objects")
        sys.exit(2)
    report = evaluate(charts)
    print(json.dumps(report, indent=2))
    sys.exit(0 if report['gate_pass'] else 1)


if __name__ == '__main__':
    main()
