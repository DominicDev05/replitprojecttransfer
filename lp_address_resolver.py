"""
lp_address_resolver.py — Apr 18, 2026

Identifies which token-account addresses (the ATAs returned by Helius
getTokenLargestAccounts) belong to the token's liquidity pool, AMM vault,
or bonding curve — i.e. which large holders should be EXCLUDED from
holder-concentration analysis because they are protocol-owned, not
human-owned.

Replaces the previous blind position-skip heuristic ("drop top 1 or 2
holders, hope they're LP"), which let CHILLASTER's whale wallet sneak
through because the whale was sitting in slot #1 and got dropped as
"probably LP".

How it works
------------
1. Build the deterministic LP OWNER set for this token:
     - DexScreener `pairAddress` (the AMM pool PDA — owns the pool's
       base/quote token vaults). Works for PumpSwap, Raydium AMM v4,
       Raydium CPMM, Orca, Meteora, etc. — any DEX DexScreener tracks.
     - Hardcoded protocol authorities (Pump.fun program, fee account,
       PumpSwap authority, etc.) — already exist in the security gate.
2. Batch-resolve OWNER addresses for the candidate ATAs in a single
   getMultipleAccounts(jsonParsed) RPC call.
3. Mark an ATA as LP if its owner is in the LP owner set.

Cost: 1 RPC call per token, ~300-800ms. Cached 5 min per token.

Returns: set of ATA addresses that are LP-owned.

Conservative design
-------------------
- If the RPC call fails (timeout, 429, etc.), returns an EMPTY set.
  Caller is responsible for deciding whether to fall back to the legacy
  heuristic or to treat all top holders as real (preferred — fail safe,
  not fail open).
- Pre-graduation Pump.fun bonding curve detection is NOT included here
  yet (would require PDA derivation via solders/base58, neither of
  which is installed). For active-bonding-curve tokens the bonding
  curve account reliably sits at top-1 and is owned by the Pump program
  authority — which IS in the hardcoded set.
"""
from __future__ import annotations

import os
import time
import logging
from typing import Iterable, Set, Dict, List, Optional, Any

import requests

logger = logging.getLogger(__name__)

# Hardcoded LP/curve OWNER addresses (program authorities, not vaults).
# Anything owned by these is liquidity, not a human holder.
KNOWN_LP_OWNERS: Set[str] = {
    # Pump.fun
    "39azUYFWPz3VHgKCf3VChUwbpURdCHRxjWVowf5jUJjg",  # Pump.fun program authority
    "Ce6TQqeHC9p8KetsN6JsjHK7UTZk7nasjjnr7XxXp9F1",  # Pump.fun fee account
    "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P",   # Pump bonding-curve program
    # PumpSwap
    "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA",   # PumpSwap AMM program
    "PSwapMdSai8tjrEXcxFeQth87xC4rRsa4VA5mhGhXkP",   # PumpSwap (legacy)
    # Raydium
    "5Q544fKrFoe6tsEbD7S8EmxGTJYAKtTVhAW5Q5pge4j1",  # Raydium AMM v4 authority
    "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8",  # Raydium AMM v4 program
    "CPMMoo8L3F4NbTegBCKVNunggL7H1ZpdTHKxQB5qKP1C",  # Raydium CPMM program
    "CAMMCzo5YL8w4VFF8KVHrK22GGUsp5VTaW7grrKgrWqK",  # Raydium CLMM program
    # Burn / dead addresses (LP-burned tokens)
    "1nc1nerator11111111111111111111111111111111",
    "11111111111111111111111111111111",
}

# In-process cache: token_address → (lp_ata_set, timestamp)
_LP_CACHE: Dict[str, tuple] = {}
_CACHE_TTL_SEC = 300


def _extract_pair_addresses(dexscreener_data: Optional[Dict[str, Any]]) -> List[str]:
    """Pull every pairAddress we can find out of the DexScreener payload."""
    if not dexscreener_data:
        return []
    out: List[str] = []
    direct = dexscreener_data.get("pairAddress") or dexscreener_data.get("pair_address")
    if direct:
        out.append(direct)
    pairs = dexscreener_data.get("pairs") or []
    if isinstance(pairs, list):
        for p in pairs:
            if isinstance(p, dict):
                pa = p.get("pairAddress") or p.get("pair_address")
                if pa and pa not in out:
                    out.append(pa)
    return out


def _build_lp_owner_set(dexscreener_data: Optional[Dict[str, Any]]) -> Set[str]:
    owners = set(KNOWN_LP_OWNERS)
    for pa in _extract_pair_addresses(dexscreener_data):
        owners.add(pa)
    return owners


def _resolve_owners_batch(
    token_account_atas: List[str],
    helius_api_key: str,
    timeout: float = 4.0,
) -> Dict[str, str]:
    """
    Returns {ata_address: owner_wallet_address} for as many of the input
    ATAs as the RPC can resolve. Empty dict on failure.
    """
    if not token_account_atas or not helius_api_key:
        return {}
    try:
        url = f"https://rpc.helius.xyz/?api-key={helius_api_key}"
        payload = {
            "jsonrpc": "2.0",
            "id": "lp-owner-resolve",
            "method": "getMultipleAccounts",
            "params": [
                token_account_atas,
                {"encoding": "jsonParsed"},
            ],
        }
        r = requests.post(url, json=payload, timeout=timeout)
        if r.status_code != 200:
            logger.debug(f"   [LP_RESOLVER] getMultipleAccounts HTTP {r.status_code}")
            return {}
        data = r.json() or {}
        values = ((data.get("result") or {}).get("value")) or []
        out: Dict[str, str] = {}
        for ata, val in zip(token_account_atas, values):
            if not val:
                continue
            try:
                parsed = ((val.get("data") or {}).get("parsed") or {})
                if parsed.get("type") != "account":
                    continue
                owner = ((parsed.get("info") or {}).get("owner"))
                if owner:
                    out[ata] = owner
            except Exception:
                continue
        return out
    except Exception as e:
        logger.debug(f"   [LP_RESOLVER] batch owner lookup failed: {type(e).__name__}: {e}")
        return {}


def resolve_lp_atas(
    token_address: str,
    holder_atas: Iterable[str],
    dexscreener_data: Optional[Dict[str, Any]] = None,
    helius_api_key: Optional[str] = None,
) -> Set[str]:
    """
    For the given list of token-account ATAs (typically the top-20 returned
    by Helius getTokenLargestAccounts), return the subset that are
    LP/AMM/curve-owned and should be excluded from holder concentration.

    Returns an empty set on failure → caller MUST fail safe (do not skip
    any holders rather than guess).
    """
    holder_atas = [a for a in holder_atas if a]
    if not holder_atas:
        return set()

    cache_key = f"{token_address}:{','.join(holder_atas[:5])}"
    cached = _LP_CACHE.get(cache_key)
    if cached and time.time() - cached[1] < _CACHE_TTL_SEC:
        return cached[0]

    api_key = helius_api_key or os.environ.get("HELIUS_API_KEY", "")
    lp_owners = _build_lp_owner_set(dexscreener_data)

    owner_map = _resolve_owners_batch(holder_atas, api_key)
    if not owner_map:
        # RPC failed entirely — fail safe with empty set.
        logger.warning(
            f"   ⚠️ [LP_RESOLVER] {token_address[:8]}: owner resolution failed "
            f"({len(holder_atas)} ATAs) — returning empty LP set (fail-safe)"
        )
        return set()

    lp_atas: Set[str] = set()
    for ata, owner in owner_map.items():
        if owner in lp_owners:
            lp_atas.add(ata)

    if lp_atas:
        logger.info(
            f"   💧 [LP_RESOLVER] {token_address[:8]}: identified "
            f"{len(lp_atas)}/{len(owner_map)} resolved holders as LP/curve "
            f"(deterministic owner match)"
        )
    else:
        logger.info(
            f"   💧 [LP_RESOLVER] {token_address[:8]}: 0 LP/curve holders identified "
            f"among top-{len(owner_map)} (all real holders)"
        )

    _LP_CACHE[cache_key] = (lp_atas, time.time())
    return lp_atas
