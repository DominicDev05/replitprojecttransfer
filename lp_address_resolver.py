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
- Apr 20, 2026: Pre-graduation Pump.fun bonding curve PDA is now
  deterministically derived per-token using solders, and added to the
  per-token LP-owner set in `_build_lp_owner_set`. This eliminates the
  "top1 routinely 25-32% from the curve" false-positive observed in
  production when the curve PDA was not in the static program-authority
  list (the curve PDA is a per-mint PDA, not the program itself).
"""
from __future__ import annotations

import os
import time
import logging
from typing import Iterable, Set, Dict, List, Optional, Any

import requests

logger = logging.getLogger(__name__)

# Pump.fun bonding-curve program — the PDA derivation seed/owner.
# Per-token curve PDA = findProgramAddress([b"bonding-curve", mint], PUMP_BC_PROGRAM)
PUMP_BC_PROGRAM = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"


def _derive_pumpfun_curve_owner(mint_address: str) -> Optional[str]:
    """Derive the Pump.fun bonding-curve PDA for a given mint.

    The bonding-curve PDA is the OWNER of the curve's token account ATA.
    Returning this PDA lets us match the top-1 ATA owner against it and
    correctly classify the curve as LP rather than as a whale holder.

    Returns None if solders is unavailable or derivation fails.
    """
    try:
        from solders.pubkey import Pubkey  # type: ignore
        mint_pk = Pubkey.from_string(mint_address)
        prog_pk = Pubkey.from_string(PUMP_BC_PROGRAM)
        pda, _bump = Pubkey.find_program_address([b"bonding-curve", bytes(mint_pk)], prog_pk)
        return str(pda)
    except Exception as e:
        logger.debug(f"   [LP_RESOLVER] curve PDA derivation failed for {mint_address[:8]}: {e}")
        return None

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


def _build_lp_owner_set(
    dexscreener_data: Optional[Dict[str, Any]],
    token_address: Optional[str] = None,
) -> Set[str]:
    owners = set(KNOWN_LP_OWNERS)
    for pa in _extract_pair_addresses(dexscreener_data):
        owners.add(pa)
    # Apr 20, 2026: Per-token Pump.fun bonding curve PDA. The curve's token
    # account ATA is owned by this PDA (a per-mint PDA), not by the program
    # itself — so without this derivation pre-grad tokens reliably show
    # top1=25-32% from the curve being misclassified as a whale holder.
    if token_address:
        curve_pda = _derive_pumpfun_curve_owner(token_address)
        if curve_pda:
            owners.add(curve_pda)
    return owners


def _resolve_owners_batch(
    token_account_atas: List[str],
    helius_api_key: str,
    timeout: float = 8.0,
    max_attempts: int = 2,
) -> Dict[str, str]:
    """
    Returns {ata_address: owner_wallet_address} for as many of the input
    ATAs as the RPC can resolve. Empty dict on failure.

    Apr 18, 2026: failure-mode improvements
      - Timeout bumped from 4s -> 8s (production was hitting timeouts under load).
      - One retry on transient failures (timeout, 5xx, 429).
      - Failure logging promoted to INFO level (was DEBUG and invisible in prod).
      - Logs HTTP status + short body snippet so we can diagnose live.
      - Verifies the jsonParsed response shape and logs which extraction step
        dropped each value so we can spot Helius response format drift.
    """
    if not token_account_atas:
        return {}
    if not helius_api_key:
        logger.info("   [LP_RESOLVER] no Helius API key — skipping owner resolution")
        return {}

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

    last_err: str = ""
    response = None
    for attempt in range(1, max_attempts + 1):
        try:
            r = requests.post(url, json=payload, timeout=timeout)
            if r.status_code == 200:
                response = r
                break
            # Retry transient failures (rate limit / server error).
            body_snip = (r.text or "")[:200].replace("\n", " ")
            last_err = f"HTTP {r.status_code} body={body_snip!r}"
            if r.status_code in (429, 500, 502, 503, 504) and attempt < max_attempts:
                logger.info(
                    f"   [LP_RESOLVER] transient failure (attempt {attempt}/{max_attempts}): {last_err} — retrying"
                )
                time.sleep(0.4 * attempt)
                continue
            logger.info(f"   [LP_RESOLVER] non-retryable failure: {last_err}")
            return {}
        except requests.Timeout:
            last_err = f"timeout after {timeout}s"
            if attempt < max_attempts:
                logger.info(
                    f"   [LP_RESOLVER] {last_err} (attempt {attempt}/{max_attempts}) — retrying"
                )
                continue
            logger.info(f"   [LP_RESOLVER] giving up: {last_err}")
            return {}
        except Exception as e:
            last_err = f"{type(e).__name__}: {e}"
            if attempt < max_attempts:
                logger.info(
                    f"   [LP_RESOLVER] request error (attempt {attempt}/{max_attempts}): {last_err} — retrying"
                )
                continue
            logger.info(f"   [LP_RESOLVER] giving up: {last_err}")
            return {}

    if response is None:
        return {}

    try:
        data = response.json() or {}
    except Exception as e:
        logger.info(f"   [LP_RESOLVER] JSON decode failed: {type(e).__name__}: {e}")
        return {}

    if "error" in data:
        logger.info(f"   [LP_RESOLVER] RPC error response: {str(data.get('error'))[:200]!r}")
        return {}

    result = data.get("result") or {}
    values = result.get("value") or []
    if not isinstance(values, list):
        logger.info(f"   [LP_RESOLVER] unexpected response shape: result.value is {type(values).__name__}")
        return {}

    out: Dict[str, str] = {}
    skipped_null = 0
    skipped_no_parsed = 0
    skipped_wrong_type = 0
    skipped_no_owner = 0
    seen_types: Set[str] = set()

    for ata, val in zip(token_account_atas, values):
        if not val:
            skipped_null += 1
            continue
        try:
            data_field = val.get("data")
            # data can come back as either a dict (jsonParsed) or a list
            # (raw base64) depending on whether parsing succeeded.
            if not isinstance(data_field, dict):
                skipped_no_parsed += 1
                continue
            parsed = data_field.get("parsed")
            if not isinstance(parsed, dict):
                skipped_no_parsed += 1
                continue
            ptype = parsed.get("type")
            seen_types.add(str(ptype))
            # SPL token accounts parse as type="account" under program="spl-token".
            if ptype != "account":
                skipped_wrong_type += 1
                continue
            owner = (parsed.get("info") or {}).get("owner")
            if owner:
                out[ata] = owner
            else:
                skipped_no_owner += 1
        except Exception as e:
            logger.debug(f"   [LP_RESOLVER] per-ATA parse error: {type(e).__name__}: {e}")
            continue

    if not out:
        logger.info(
            f"   [LP_RESOLVER] parsed 0 owners from {len(values)} accounts "
            f"(null={skipped_null}, no_parsed={skipped_no_parsed}, "
            f"wrong_type={skipped_wrong_type}, no_owner={skipped_no_owner}, "
            f"seen_types={sorted(seen_types) if seen_types else 'none'})"
        )
    return out


def _resolve_owners_program_batch(
    wallet_addresses: List[str],
    helius_api_key: str,
    timeout: float = 8.0,
    max_attempts: int = 2,
) -> Dict[str, str]:
    """
    For a list of wallet addresses, returns {wallet: program_owner} via
    getMultipleAccounts (raw encoding — we just need the top-level `owner`
    field, not parsed data). Used to detect AMM pool PDAs whose program
    owner is a known LP program (PumpSwap, Raydium, etc.).
    Empty dict on failure.
    """
    if not wallet_addresses or not helius_api_key:
        return {}
    url = f"https://rpc.helius.xyz/?api-key={helius_api_key}"
    payload = {
        "jsonrpc": "2.0",
        "id": "lp-program-resolve",
        "method": "getMultipleAccounts",
        "params": [wallet_addresses, {"encoding": "base64"}],
    }
    for attempt in range(1, max_attempts + 1):
        try:
            r = requests.post(url, json=payload, timeout=timeout)
            if r.status_code == 200:
                data = r.json() or {}
                if "error" in data:
                    return {}
                values = (data.get("result") or {}).get("value") or []
                out: Dict[str, str] = {}
                for wallet, val in zip(wallet_addresses, values):
                    if val and isinstance(val, dict):
                        prog = val.get("owner")
                        if prog:
                            out[wallet] = prog
                return out
            if r.status_code in (429, 500, 502, 503, 504) and attempt < max_attempts:
                time.sleep(0.4 * attempt)
                continue
            return {}
        except requests.Timeout:
            if attempt < max_attempts:
                continue
            return {}
        except Exception:
            return {}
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
    lp_owners = _build_lp_owner_set(dexscreener_data, token_address=token_address)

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

    # Apr 20, 2026 (S2 follow-up): Second-hop program-owner check.
    # Each PumpSwap/Raydium pool is its own per-token PDA — the WALLET owner
    # of the pool's ATA is a unique address, but that wallet itself is owned
    # by a known AMM PROGRAM (e.g. pAMMBay... for PumpSwap). Without this
    # 2nd hop, graduated tokens routinely show top1=50-90% from the pool
    # being misclassified as a whale.
    # CRITICAL: only match against AMM PROGRAMS, not burn/dead addresses
    # (System Program "11111..." is the program-owner of EVERY regular wallet,
    # so matching it would falsely flag every holder as LP).
    AMM_PROGRAMS_FOR_2ND_HOP = {
        "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P",   # Pump.fun bonding curve program
        "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA",   # PumpSwap AMM program
        "PSwapMdSai8tjrEXcxFeQth87xC4rRsa4VA5mhGhXkP",   # PumpSwap (legacy)
        "675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8",  # Raydium AMM v4 program
        "CPMMoo8L3F4NbTegBCKVNunggL7H1ZpdTHKxQB5qKP1C",  # Raydium CPMM program
        "CAMMCzo5YL8w4VFF8KVHrK22GGUsp5VTaW7grrKgrWqK",  # Raydium CLMM program
    }
    unresolved_owners = sorted({
        owner for ata, owner in owner_map.items()
        if ata not in lp_atas and owner
    })
    if unresolved_owners and api_key:
        try:
            program_map = _resolve_owners_program_batch(unresolved_owners, api_key)
            second_hop_hits = 0
            for ata, owner in owner_map.items():
                if ata in lp_atas:
                    continue
                program_owner = program_map.get(owner)
                if program_owner and program_owner in AMM_PROGRAMS_FOR_2ND_HOP:
                    lp_atas.add(ata)
                    second_hop_hits += 1
            if second_hop_hits:
                logger.info(
                    f"   💧 [LP_RESOLVER] {token_address[:8]}: 2nd-hop matched "
                    f"{second_hop_hits} pool PDA(s) (post-graduation AMM)"
                )
        except Exception as e:
            logger.info(f"   [LP_RESOLVER] 2nd-hop program check failed: {type(e).__name__}: {e}")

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
