import time
import logging
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


@dataclass
class TokenWatchState:
    address: str
    name: str
    added_at: float

    tl_touch_count: int = 0
    resistance_level: float = 0
    support_level: float = 0
    price_at_add: float = 0
    last_known_price: float = 0
    last_known_volume: float = 0
    price_history: list = field(default_factory=list)

    trigger_score: float = 0
    maturity_score: float = 0
    scan_tier: str = 'MEDIUM'

    last_scan_time: float = 0
    last_full_analysis_time: float = 0
    cooldown_until: float = 0
    full_analysis_count: int = 0

    lifecycle_stage: str = 'watching'
    add_reason: str = ''


SCAN_INTERVALS = {'HIGH': 60, 'MEDIUM': 180, 'LOW': 600}
MAX_WATCHLIST = 150
MAX_TOKEN_AGE_SECONDS = 86400  # 24 hours


class WatchlistManager:

    def __init__(self):
        self._tokens: Dict[str, TokenWatchState] = {}
        self._pending_full_analysis: set = set()
        self._scan_cycle_count: int = 0

    def add_token(self, address: str, name: str, token_data: dict, add_reason: str = '',
                  initial_tier: str = 'MEDIUM') -> bool:
        if address in self._tokens:
            return False

        if len(self._tokens) >= MAX_WATCHLIST:
            self._evict_lowest_priority()
            if len(self._tokens) >= MAX_WATCHLIST:
                logger.debug(f"📋 WATCHLIST FULL: cannot add {name}")
                return False

        price = (token_data.get('price') or token_data.get('priceUsd') or
                 token_data.get('current_price') or 0)
        volume = token_data.get('volume_24h') or token_data.get('volume') or 0

        diag = token_data.get('diagonal_analysis') or {}
        asc = diag.get('ascending_support') or {}
        tl_touches = asc.get('touches', 0) if isinstance(asc, dict) else 0

        support = (token_data.get('support_price') or token_data.get('support_level') or 0)
        resistance = (token_data.get('resistance_price') or token_data.get('resistance_level') or 0)

        state = TokenWatchState(
            address=address,
            name=name,
            added_at=time.time(),
            price_at_add=price,
            last_known_price=price,
            last_known_volume=volume,
            tl_touch_count=tl_touches,
            support_level=support,
            resistance_level=resistance,
            add_reason=add_reason,
            last_scan_time=0,
        )
        # Allow callers to request a specific starting tier (e.g. HIGH for resistance-breakout watches).
        if initial_tier in ('HIGH', 'MEDIUM', 'LOW'):
            state.scan_tier = initial_tier
        self._tokens[address] = state
        logger.info(f"📋 WATCHLIST ADD: {name} ({address[:8]}...) | reason={add_reason} | "
                    f"tl_touches={tl_touches} | total={len(self._tokens)}")
        return True

    def remove_token(self, address: str, reason: str = '') -> bool:
        if address in self._tokens:
            name = self._tokens[address].name
            del self._tokens[address]
            self._pending_full_analysis.discard(address)
            logger.info(f"📋 WATCHLIST REMOVE: {name} ({address[:8]}...) | reason={reason} | "
                        f"remaining={len(self._tokens)}")
            return True
        return False

    def is_watching(self, address: str) -> bool:
        return address in self._tokens

    def get_due_tokens(self) -> List[TokenWatchState]:
        now = time.time()
        due = []
        for addr, state in self._tokens.items():
            if now < state.cooldown_until:
                continue
            interval = SCAN_INTERVALS.get(state.scan_tier, 180)
            if now - state.last_scan_time >= interval:
                due.append(state)
        due.sort(key=lambda s: (
            0 if s.scan_tier == 'HIGH' else (1 if s.scan_tier == 'MEDIUM' else 2),
            -s.trigger_score
        ))
        return due

    def update_after_lightweight(self, address: str, current_price: float,
                                  current_volume: float, trigger_score: float):
        if address not in self._tokens:
            return
        state = self._tokens[address]
        now = time.time()

        state.last_known_price = current_price
        state.last_known_volume = current_volume
        state.trigger_score = trigger_score
        state.last_scan_time = now

        if current_price > 0:
            state.price_history.append((now, current_price))
            if len(state.price_history) > 20:
                state.price_history.pop(0)

        if trigger_score > 70 or state.tl_touch_count >= 2:
            state.scan_tier = 'HIGH'
        elif trigger_score > 30:
            state.scan_tier = 'MEDIUM'
        else:
            state.scan_tier = 'LOW'

    def update_structural_memory(self, address: str, tl_touches: int,
                                  support: float = 0, resistance: float = 0):
        if address not in self._tokens:
            return
        state = self._tokens[address]
        old_touches = state.tl_touch_count
        state.tl_touch_count = max(state.tl_touch_count, tl_touches)
        if support > 0:
            state.support_level = support
        if resistance > 0:
            state.resistance_level = resistance
        if state.tl_touch_count > old_touches:
            logger.info(f"📋 WATCHLIST TL PROGRESS: {state.name} touches {old_touches}→{state.tl_touch_count}")
            if state.tl_touch_count >= 2:
                state.scan_tier = 'HIGH'

    def mark_full_analysis_done(self, address: str):
        if address in self._tokens:
            self._tokens[address].last_full_analysis_time = time.time()
            self._tokens[address].full_analysis_count += 1
        self._pending_full_analysis.discard(address)

    def queue_full_analysis(self, address: str):
        if address in self._tokens:
            self._pending_full_analysis.add(address)

    def pop_pending_full_analysis(self) -> List[Tuple[str, str]]:
        result = []
        for addr in list(self._pending_full_analysis):
            if addr in self._tokens:
                result.append((addr, self._tokens[addr].name))
        self._pending_full_analysis.clear()
        return result

    def run_lifecycle_cleanup(self) -> int:
        now = time.time()
        to_remove = []
        for addr, state in self._tokens.items():
            if now - state.added_at > MAX_TOKEN_AGE_SECONDS:
                to_remove.append((addr, '24h_expired'))
                continue
            if state.last_known_price == 0 and now - state.last_scan_time > 600:
                to_remove.append((addr, 'price_dead'))
                continue
            if state.lifecycle_stage == 'expired':
                to_remove.append((addr, 'lifecycle_expired'))
                continue
        for addr, reason in to_remove:
            self.remove_token(addr, reason)
        return len(to_remove)

    def get_stats(self) -> dict:
        tiers: Dict[str, int] = {'HIGH': 0, 'MEDIUM': 0, 'LOW': 0}
        for s in self._tokens.values():
            tiers[s.scan_tier] = tiers.get(s.scan_tier, 0) + 1
        return {
            'total': len(self._tokens),
            'tiers': tiers,
            'pending_analysis': len(self._pending_full_analysis),
        }

    def _evict_lowest_priority(self):
        if not self._tokens:
            return
        candidates = sorted(
            self._tokens.values(),
            key=lambda s: (
                0 if s.scan_tier == 'LOW' else (1 if s.scan_tier == 'MEDIUM' else 2),
                s.trigger_score,
                -s.added_at,
            )
        )
        if candidates:
            self.remove_token(candidates[0].address, 'watchlist_full_eviction')
