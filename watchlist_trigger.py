import time
import logging
import requests
from typing import Dict, Tuple

logger = logging.getLogger(__name__)

DEXSCREENER_BATCH_URL = "https://api.dexscreener.com/latest/dex/tokens/{addresses}"
BATCH_SIZE = 30
BATCH_SLEEP = 0.5  # seconds between batches
REQUEST_TIMEOUT = 3


def compute_trigger_score(state, current_price: float, current_volume: float) -> Tuple[float, str]:
    score = 0.0
    reasons = []

    if state.price_at_add <= 0 or current_price <= 0:
        return 0.0, "no_price_data"

    price_change_pct = (current_price - state.price_at_add) / state.price_at_add * 100

    if price_change_pct < -20:
        return 0.0, f"bleeding_{price_change_pct:.1f}pct"

    if price_change_pct > 10:
        score += 30
        reasons.append(f"price+{price_change_pct:.1f}%")
    elif price_change_pct > 5:
        score += 20
        reasons.append(f"price+{price_change_pct:.1f}%")
    elif price_change_pct > 0:
        score += 10
        reasons.append("price_up")
    elif price_change_pct < -10:
        score -= 10
        reasons.append(f"price{price_change_pct:.1f}%")

    if len(state.price_history) >= 3:
        recent = [p for _, p in state.price_history[-3:]]
        if recent[-1] > recent[0] and recent[-1] > recent[-2]:
            score += 20
            reasons.append("recent_uptrend")
        elif recent[-1] > recent[0]:
            score += 10
            reasons.append("recent_up")
        elif recent[-1] < recent[0] and recent[-1] < recent[-2]:
            score -= 10
            reasons.append("recent_downtrend")

    if state.tl_touch_count >= 2:
        score += 30
        reasons.append(f"TL_{state.tl_touch_count}t")
    elif state.tl_touch_count == 1:
        score += 10
        reasons.append("TL_1t_forming")

    if state.last_known_volume > 0 and current_volume > 0:
        vol_ratio = current_volume / state.last_known_volume
        if vol_ratio > 1.5:
            score += 20
            reasons.append(f"vol_surge_{vol_ratio:.1f}x")
        elif vol_ratio > 1.2:
            score += 10
            reasons.append(f"vol_up_{vol_ratio:.1f}x")
    elif current_volume > 0 and state.last_known_volume == 0:
        score += 5
        reasons.append("vol_first_data")

    score = max(0.0, min(100.0, score))
    return score, "|".join(reasons) if reasons else "no_signal"


def batch_fetch_prices(addresses: list) -> Dict[str, dict]:
    if not addresses:
        return {}

    result: Dict[str, dict] = {}
    batches = [addresses[i:i + BATCH_SIZE] for i in range(0, len(addresses), BATCH_SIZE)]

    for i, batch in enumerate(batches):
        if i > 0:
            time.sleep(BATCH_SLEEP)
        try:
            url = DEXSCREENER_BATCH_URL.format(addresses=",".join(batch))
            resp = requests.get(url, timeout=REQUEST_TIMEOUT)
            if resp.status_code != 200:
                logger.debug(f"📋 DexScreener batch {i+1}: HTTP {resp.status_code}")
                continue
            data = resp.json()
            pairs = data.get('pairs') or []
            for pair in pairs:
                addr = (pair.get('baseToken') or {}).get('address', '').lower()
                if not addr:
                    continue
                price_usd = 0.0
                try:
                    price_usd = float(pair.get('priceUsd') or 0)
                except (ValueError, TypeError):
                    pass
                vol = 0.0
                try:
                    vol = float((pair.get('volume') or {}).get('h24') or 0)
                except (ValueError, TypeError):
                    pass
                mc = 0.0
                try:
                    mc = float(pair.get('marketCap') or pair.get('fdv') or 0)
                except (ValueError, TypeError):
                    pass
                if addr not in result or result[addr].get('price', 0) < price_usd:
                    result[addr] = {'price': price_usd, 'volume': vol, 'market_cap': mc}
        except requests.Timeout:
            logger.debug(f"📋 DexScreener batch {i+1}: timeout")
        except Exception as e:
            logger.debug(f"📋 DexScreener batch {i+1}: {e}")

    return result
