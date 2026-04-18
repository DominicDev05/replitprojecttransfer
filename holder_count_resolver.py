"""
holder_count_resolver.py — Apr 18, 2026

Resolves the TRUE total holder count for a Solana token using a 4-tier waterfall.
Synchronous (uses requests). First non-zero result wins.

Why this exists:
  Helius getTokenLargestAccounts only returns the TOP 20 accounts.
  DexScreener's main /tokens endpoint does not include holder counts at all.
  Without a real holder count, the security gate cannot detect airdrop/sybil
  rug patterns (e.g. 7,541 holders at $157K MC = avg $20/wallet).

Tier order (each wrapped with ~3s timeout, 120s in-process cache):
  1. DexScreener GraphQL — `holders` field on getToken query
  2. Solana Tracker     — GET /tokens/{addr}/holders → len(array)
  3. SolScan v2         — GET /v2/token/holders → 'total' field, fallback to length
  4. Helius             — getProgramAccounts(SPL Token, mint filter, dataSlice 0)
                          → authoritative ground truth, slowest

Returns: (count: int, source: str)  where source ∈ {'dex_gql','st','solscan','helius_pa','none'}
        count == 0 means all tiers failed.
"""
from __future__ import annotations

import os
import time
import logging
from typing import Tuple, Optional, Dict

import requests

logger = logging.getLogger(__name__)

# ── Caching ────────────────────────────────────────────────────────────────
_CACHE: Dict[str, Tuple[int, str, float]] = {}
_CACHE_TTL_SEC = 120

# ── Endpoints / keys ───────────────────────────────────────────────────────
_DEX_GQL_URL = "https://io.dexscreener.com/dex/graphql"
_DEX_GQL_QUERY = """
query GetTokenDetails($tokenAddress: String!, $chainId: String!) {
  getToken(tokenAddress: $tokenAddress, chainId: $chainId) { holders }
}
""".strip()

_SOLANA_TRACKER_BASE = "https://data.solanatracker.io"
_SOLSCAN_BASE = "https://api.solscan.io"
_SPL_TOKEN_PROGRAM = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA"


def _now() -> float:
    return time.time()


def _cache_get(token: str) -> Optional[Tuple[int, str]]:
    rec = _CACHE.get(token)
    if not rec:
        return None
    count, source, ts = rec
    if _now() - ts > _CACHE_TTL_SEC:
        _CACHE.pop(token, None)
        return None
    return count, source


def _cache_put(token: str, count: int, source: str) -> None:
    _CACHE[token] = (count, source, _now())


# ── Tier 1: DexScreener GraphQL ────────────────────────────────────────────
def _try_dexscreener_graphql(token: str, timeout: float = 3.0) -> int:
    try:
        payload = {
            "operationName": "GetTokenDetails",
            "query": _DEX_GQL_QUERY,
            "variables": {"tokenAddress": token, "chainId": "solana"},
        }
        r = requests.post(
            _DEX_GQL_URL, json=payload, timeout=timeout,
            headers={"Accept": "application/json", "Content-Type": "application/json"},
        )
        if r.status_code != 200:
            return 0
        data = r.json() or {}
        holders = (((data.get("data") or {}).get("getToken") or {}).get("holders")) or 0
        return int(holders) if holders else 0
    except Exception as e:
        logger.debug(f"   dex_gql holders failed: {type(e).__name__}: {e}")
        return 0


# ── Tier 2: Solana Tracker /tokens/{addr}/holders ──────────────────────────
def _try_solana_tracker(token: str, timeout: float = 3.0) -> int:
    api_key = os.environ.get("SOLANA_TRACKER_API_KEY") or os.environ.get("SOLANATRACKER_API_KEY")
    if not api_key:
        return 0
    try:
        url = f"{_SOLANA_TRACKER_BASE}/tokens/{token}/holders"
        r = requests.get(
            url, timeout=timeout,
            headers={"x-api-key": api_key, "Accept": "application/json"},
        )
        if r.status_code != 200:
            return 0
        data = r.json()
        # API returns either {'total': N, 'accounts': [...]} or just a list
        if isinstance(data, dict):
            total = data.get("total") or data.get("totalHolders") or 0
            if total:
                return int(total)
            accs = data.get("accounts") or data.get("holders") or []
            return len(accs) if isinstance(accs, list) else 0
        if isinstance(data, list):
            return len(data)
        return 0
    except Exception as e:
        logger.debug(f"   solana_tracker holders failed: {type(e).__name__}: {e}")
        return 0


# ── Tier 3: SolScan v2 ────────────────────────────────────────────────────
def _try_solscan(token: str, timeout: float = 3.0) -> int:
    api_key = os.environ.get("SOLSCAN_API_KEY", "")
    headers = {"Accept": "application/json"}
    if api_key:
        headers["token"] = api_key
    # Try /v2/token/holders first (returns {'data': {'total': N, ...}})
    try:
        url = f"{_SOLSCAN_BASE}/v2/token/holders"
        r = requests.get(
            url, params={"tokenAddress": token, "limit": 1, "offset": 0},
            headers=headers, timeout=timeout,
        )
        if r.status_code == 200:
            data = r.json() or {}
            if isinstance(data, dict):
                inner = data.get("data") or {}
                if isinstance(inner, dict):
                    total = (
                        inner.get("total")
                        or inner.get("totalHolder")
                        or inner.get("holderCount")
                        or 0
                    )
                    if total:
                        return int(total)
                if data.get("total"):
                    return int(data["total"])
    except Exception as e:
        logger.debug(f"   solscan v2 holders failed: {type(e).__name__}: {e}")
    # Fallback to /v2/token/meta which carries holderCount on many tokens
    try:
        url = f"{_SOLSCAN_BASE}/v2/token/meta"
        r = requests.get(url, params={"tokenAddress": token}, headers=headers, timeout=timeout)
        if r.status_code == 200:
            data = (r.json() or {}).get("data") or {}
            count = data.get("holderCount") or data.get("holders") or 0
            return int(count) if count else 0
    except Exception as e:
        logger.debug(f"   solscan meta failed: {type(e).__name__}: {e}")
    return 0


# ── Tier 4: Helius getProgramAccounts (authoritative) ──────────────────────
def _try_helius_program_accounts(token: str, timeout: float = 5.0) -> int:
    api_key = os.environ.get("HELIUS_API_KEY", "")
    if not api_key:
        return 0
    try:
        url = f"https://rpc.helius.xyz/?api-key={api_key}"
        # SPL Token Account layout: 165 bytes; mint at offset 0 (32 bytes)
        # Use dataSlice to return zero-byte data — only need the count
        payload = {
            "jsonrpc": "2.0",
            "id": "holder-count",
            "method": "getProgramAccounts",
            "params": [
                _SPL_TOKEN_PROGRAM,
                {
                    "encoding": "base64",
                    "dataSlice": {"offset": 0, "length": 0},
                    "filters": [
                        {"dataSize": 165},
                        {"memcmp": {"offset": 0, "bytes": token}},
                    ],
                },
            ],
        }
        r = requests.post(url, json=payload, timeout=timeout)
        if r.status_code != 200:
            return 0
        data = r.json() or {}
        result = data.get("result") or []
        # Filter accounts with zero balance? The result includes ALL token accounts
        # for this mint; some may be empty (closed/zero-balance). We keep all here
        # since even zero-balance accounts indicate distribution attempts.
        # For more accurate "active holders", caller can subtract empty accounts.
        return len(result) if isinstance(result, list) else 0
    except Exception as e:
        logger.debug(f"   helius getProgramAccounts failed: {type(e).__name__}: {e}")
        return 0


# ── Public API ────────────────────────────────────────────────────────────
def resolve_holder_count(token_address: str, allow_heavy_fallback: bool = True) -> Tuple[int, str]:
    """
    Resolve total holder count. Returns (count, source).

    allow_heavy_fallback:
      If True, the Helius getProgramAccounts tier (slow, ~1-3s) is attempted
      when all lighter tiers fail.

    First non-zero result wins. Result cached for 120s.
    """
    if not token_address:
        return 0, "none"

    cached = _cache_get(token_address)
    if cached is not None:
        return cached

    short = token_address[:8]

    # Tier 1
    n = _try_dexscreener_graphql(token_address)
    if n > 0:
        logger.info(f"   📊 [HOLDER_COUNT] {short}: {n} (src=dex_gql)")
        _cache_put(token_address, n, "dex_gql")
        return n, "dex_gql"

    # Tier 2
    n = _try_solana_tracker(token_address)
    if n > 0:
        logger.info(f"   📊 [HOLDER_COUNT] {short}: {n} (src=solana_tracker)")
        _cache_put(token_address, n, "st")
        return n, "st"

    # Tier 3
    n = _try_solscan(token_address)
    if n > 0:
        logger.info(f"   📊 [HOLDER_COUNT] {short}: {n} (src=solscan)")
        _cache_put(token_address, n, "solscan")
        return n, "solscan"

    # Tier 4 (heavy)
    if allow_heavy_fallback:
        n = _try_helius_program_accounts(token_address)
        if n > 0:
            logger.info(f"   📊 [HOLDER_COUNT] {short}: {n} (src=helius_pa, authoritative)")
            _cache_put(token_address, n, "helius_pa")
            return n, "helius_pa"

    logger.warning(f"   ⚠️ [HOLDER_COUNT] {short}: ALL TIERS FAILED — count unavailable")
    _cache_put(token_address, 0, "none")
    return 0, "none"


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    test = "EDZ22JE9MdFt7Hy6eCTb5bjyx99Gg49oQPbgKwghpump"  # uncpope
    n, src = resolve_holder_count(test)
    print(f"\nResult: {n} holders (source={src})")
