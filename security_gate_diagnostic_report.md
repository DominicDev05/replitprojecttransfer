# Security Gate Diagnostic Report
**Date:** April 9, 2026  
**Period analyzed:** April 8 17:00 — April 9 02:00 Berlin  
**Result:** 0/1,157 tokens passed security (0% pass rate across 8 hourly reports)

---

## Executive Summary

Three independent blocking mechanisms are rejecting 100% of tokens. They must all be addressed — fixing only one will not restore any throughput because any surviving token is immediately caught by another.

| Blocker | Share of Rejections | Root Cause |
|---|---|---|
| `type_d_rug_cluster_blocked` | ~70% (PRIMARY) | Hop-1 funding trace + 30% cluster threshold too aggressive |
| `not_pumpfun_origin` | ~15% | Pump.fun API returning HTTP 530 → pumpswap tokens can't be verified |
| `SECURITY SYSTEM FAILURE` | ~10% | `token_age_hours` NameError crashes holder check → fail-closed |
| `type_c_coordinated_cluster_blocked` | ~3% | Same cluster mechanism at 20% threshold |
| `COORDINATED_BUY` | ~2% | 35 txs/10s threshold (already raised from 20, mostly fine) |

---

## BLOCKER 1: `type_d_rug_cluster_blocked` (PRIMARY — ~70% of all blocks)

### What it does
The holder concentration analyzer traces the top 20 holders' recent transactions back 1 hop via Helius RPC (`getSignaturesForAddress` + `getTransaction`) to find who funded each wallet. Wallets sharing the same funding source are grouped into "clusters." If any single cluster holds ≥30% of token supply, the token is immediately blocked as `TYPE_D_RUG`.

### Where in the code
- **Threshold:** `pumpfun_security_gate.py` line 487: `self.type_d_cluster_block = 0.30`
- **Blocking logic:** `pumpfun_security_gate.py` lines 2716-2744
- **Hop-1 trace:** `pumpfun_security_gate.py` lines 2576-2618 → `_trace_token_source_sync()` lines 3113-3192
- **Source clustering:** `pumpfun_security_gate.py` lines 2620-2626

### Why it's blocking everything
The hop-1 funding trace finds a "source wallet" for each holder by looking at their recent token transactions. On Pump.fun, most buyers purchase tokens through the same AMM/bonding curve flow. When 3+ wallets happen to have traded via a common intermediary (DEX aggregator, shared exchange hot wallet, or even the same market maker), they get grouped as a "cluster."

**Production evidence from logs:**
```
VOUGHTCOIN: cluster_size=3, cluster_percentage=0.3174 (31.7%) → BLOCKED
Neucoin: cluster_size=9, cluster_percentage=0.6673 (66.7%) → BLOCKED
Pappy The Poodle: cluster_size=6, cluster_percentage=0.7645 (76.5%) → BLOCKED
solanaclawd: cluster_size=7, cluster_percentage=0.6948 (69.5%) → BLOCKED
```

- VOUGHTCOIN has been evaluated **12+ times** across the analysis window and blocked every single time with the same 3-wallet cluster at ~31-35%
- The same tokens appear repeatedly because the system retries them, wasting Helius RPC calls each time

**The fundamental problem:** On Pump.fun, a 3-wallet cluster holding 30% is NORMAL, not suspicious. Early buyers on a token with few holders will naturally control large portions. A fresh token with 30 holders where 3 bought through the same Jupiter route will trivially hit 30%.

### Why the previous fix didn't help
The `advanced_cluster_detector.py` fix (raising score threshold 45→60, removing tautological override) only affects the advanced multi-hop analysis (lines 2630-2696). But the TYPE_D block at line 2716 runs AFTER the advanced detector, using the `source_clusters` dict (which may have been merged by the advanced detector, making clusters BIGGER). So the advanced detector fix was necessary but not sufficient — the simpler TYPE_D check still catches everything.

### Additional cascade: TYPE_C at 20%
After the TYPE_D check (≥30%), there's a TYPE_C check at line 2747 with an even LOWER threshold of 20%. So even if TYPE_D threshold were raised above 30%, TYPE_C at 20% would block essentially every token with any shared funding source.

**Thresholds (all in `pumpfun_security_gate.py`):**
- Line 482: `type_c_cluster_block = 0.20` (20%)
- Line 487: `type_d_cluster_block = 0.30` (30%)
- Line 503: `cluster_max_allowed_pct_pumpfun = 0.20` (20%)

### Whitelist too small
Only 3 addresses are whitelisted (line 509-513):
- Pump.fun program authority
- Pump.fun fee account
- PumpSwap authority

This misses: Jupiter aggregator, Raydium program, common CEX hot wallets, market maker wallets, and the many intermediate routing wallets that legitimate trades flow through.

---

## BLOCKER 2: `not_pumpfun_origin` (~15% of blocks)

### What it does
Before running security checks, the system verifies the token actually originated from Pump.fun. For tokens on PumpSwap DEX, it calls the Pump.fun API to confirm bonding curve graduation.

### Where in the code
- **Origin check:** `pumpfun_security_gate.py` lines 3915-3949
- **Blocking logic:** `pumpfun_security_gate.py` lines 4100-4109

### Why it's blocking tokens
The Pump.fun API is consistently returning HTTP 530 (Cloudflare origin server error). When this happens, the code falls back to checking if the token address ends with "pump" (line 3922). Most legitimate graduated tokens do NOT have this suffix, so they fail verification.

**Production evidence:**
```
BEAST TOKEN: graduation_status='UNVERIFIED_NO_PUMP_SUFFIX', check_source='DexScreener (pumpswap but NO pump suffix - API 5xx: API status 530)'
Russian Oil Asset Reserve: same pattern, dex_ids_found=['meteora', 'pumpswap']
```

**The assumption is wrong:** The code comment says "Real Pump.fun graduated tokens ALWAYS have 'pump' suffix in their address" (line 3917). This is incorrect. Pump.fun token addresses are derived from the mint keypair — they don't necessarily contain "pump" in the address. Only tokens created with vanity addresses happen to end in "pump."

### Impact
Every legitimate graduated PumpSwap token gets blocked when the Pump.fun API is down (which appears to be consistently returning 530 right now).

---

## BLOCKER 3: `SECURITY SYSTEM FAILURE` — NameError (~10% of blocks)

### What it does
The `HolderConcentrationAnalyzer.check()` method uses age-aware concentration thresholds. Line 1273 references `token_age_hours` to determine if a token is "young" (< 2 hours) and should get relaxed thresholds.

### Where in the code
- **Usage:** `pumpfun_security_gate.py` line 1273: `_is_young_token = token_age_hours < 2.0`
- **Method signature:** `pumpfun_security_gate.py` line 888: `async def check(self, token_address: str, dexscreener_data: ...)`
- **Caller:** `pumpfun_security_gate.py` line 4149: `holder_result = await self.holders.check(token_address, dexscreener_data)`

### Why it crashes
`token_age_hours` is NOT a parameter to the `check()` method (line 888). It's only defined as a parameter on `verify_token()` (line 4015) and `_verify_token_inner()` (line 4047). The `check()` method never receives it and never assigns it locally. So when execution reaches line 1273, Python raises `NameError: name 'token_age_hours' is not defined`.

**Why it doesn't crash EVERY token:** The age-aware threshold code is only reached when there are enough holders with specific concentration patterns (≥3 filtered accounts). Many tokens hit the TYPE_D cluster block BEFORE reaching this code path.

**Production evidence:**
```
🚫 SECURITY SYSTEM FAILURE BLOCK: gooncoin - Security verification failed with error: name 'token_age_hours' is not defined
🚫 SECURITY SYSTEM FAILURE BLOCK: The Garden of Earthly Delights - same error
🚫 SECURITY SYSTEM FAILURE BLOCK: VOUGHTCOIN - same error
🚫 SECURITY SYSTEM FAILURE BLOCK: Art Of Word - same error
🚫 SECURITY SYSTEM FAILURE BLOCK: Fair.lol - same error
```

### Error handling turns bug into block
`start_bot.py` line 1455-1464: Any exception from `verify_token()` is caught as a "SECURITY SYSTEM FAILURE" and the token is blocked with "zero tolerance for security failures." This is correct behavior for real security failures, but in this case it's catching a Python bug.

---

## Additional Observations

### 1. Token retry waste
The same tokens appear in logs 5-15 times each (VOUGHTCOIN appears 12+ times). Each retry re-runs the full Helius RPC trace (20 wallets × 3 transactions each = 60 RPC calls), wastes ~10 seconds, and produces the same result. The rejection cooldown system exists but either isn't working or has a short TTL for cluster blocks.

### 2. Advanced cluster detector makes clusters BIGGER
Line 2691: `source_clusters = merged` — the advanced detector's Union-Find merging replaces the original hop-1 clusters with merged clusters. If two small clusters share a common hop-2/hop-3 ancestor (like Jupiter or Raydium), they get merged into one larger cluster, making it MORE likely to trigger the TYPE_D block.

### 3. The classification system is circular
The TYPE_D/C/B/A classification function at lines 821-835 has the same thresholds as the blocking logic at lines 2716-2747. There's no separation between "classify for informational purposes" and "block." Classification IS blocking.

---

## Required Fixes (in priority order)

### Fix 1: `token_age_hours` NameError (EASY — 1 line)
Pass `token_age_hours` to the holder check method, or extract it from `dexscreener_data` inside the method. This is a Python bug that crashes the security gate for a subset of tokens.

### Fix 2: Origin verification when Pump.fun API is down (MEDIUM)
When the Pump.fun API returns 530 and the token is on PumpSwap (dex_id = 'pumpswap'), the token should be allowed through with a confidence penalty instead of hard-blocked. The "pump suffix" assumption is factually incorrect and blocks legitimate graduated tokens.

### Fix 3: Cluster detection thresholds (MOST IMPACTFUL)
The hop-1 cluster detection with a 30% TYPE_D block and 20% TYPE_C block is fundamentally too aggressive for Pump.fun tokens. Options:
- Raise TYPE_D threshold significantly (e.g. to 60-70%)
- Raise TYPE_C threshold (e.g. to 40-50%)
- Add more addresses to the whitelist (Jupiter, Raydium, major CEX hot wallets)
- Convert cluster detection from hard-block to confidence penalty (let AI agent decide)
- Add age-awareness: fresh tokens with few holders naturally have high concentration

---

## Code Locations Quick Reference

| Item | File | Line(s) |
|---|---|---|
| TYPE_D cluster threshold (30%) | pumpfun_security_gate.py | 487 |
| TYPE_C cluster threshold (20%) | pumpfun_security_gate.py | 482 |
| TYPE_D blocking logic | pumpfun_security_gate.py | 2716-2744 |
| TYPE_C blocking logic | pumpfun_security_gate.py | 2747-2775 |
| Hop-1 funding trace | pumpfun_security_gate.py | 2576-2618 |
| Source wallet trace function | pumpfun_security_gate.py | 3113-3192 |
| Whitelist (3 addresses) | pumpfun_security_gate.py | 509-513 |
| `token_age_hours` undefined usage | pumpfun_security_gate.py | 1273 |
| Holder check method (missing param) | pumpfun_security_gate.py | 888 |
| Holder check caller | pumpfun_security_gate.py | 4149 |
| Pump.fun origin check / suffix logic | pumpfun_security_gate.py | 3915-3949 |
| Origin block return | pumpfun_security_gate.py | 4100-4109 |
| SECURITY SYSTEM FAILURE catch | start_bot.py | 1455-1464 |
| Advanced detector merge → source_clusters | pumpfun_security_gate.py | 2691 |
