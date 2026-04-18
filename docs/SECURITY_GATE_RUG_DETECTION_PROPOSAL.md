# Security Gate — Rug Detection Improvements

**Status:** Proposal / discussion document
**Date:** April 18, 2026
**Author:** Engineering
**Trigger incident:** $CHILLASTER (`6wWk5pMXNPCwsMLJQMPHeBxKiV7uk2THFK4ddEoipump`)
— signal sent, token rugged shortly after, Bubblemap shows one giant
whale wallet plus a dense connected cluster.

---

## 1. Summary of the Problem

Two rugs in 24 hours passed our security gate despite our cluster
detector and concentration check correctly seeing the underlying
patterns. The detection layer worked. The **decision rules on top of
that data are too lenient**, and one critical heuristic — "the biggest
wallet is probably the LP, ignore it" — is making the gate functionally
blind to whales whenever they happen to sit in slot #1 or #2 of the
holder list.

| Token | Holders | MC | Rug pattern | What detector saw | Why we passed it |
|---|---|---|---|---|---|
| `$uncpope` | 7,541 | $157K | Mass airdrop, $20/wallet | Helius top-20 only → looked normal | Holder-count blind spot. **Fixed Apr 18** with multi-source resolver + airdrop-signature hard block. |
| `$CHILLASTER` | unknown | $271K → rug | One whale + 9-wallet co-funded cluster (60% supply) | Cluster detector merged 9 wallets / 60% supply / single root funder, severity=high | (a) Hard block requires 10+ wallets; this had 9. (b) "LP exclusion" heuristic dropped the visible whale as "probably LP". (c) Soft 45% penalty was informational, AI agent ignored it. |

This document covers the two open questions:

1. **Can we positively identify the LP / bonding curve address instead
   of guessing?** → **Yes. It's deterministic on Solana.**
2. **What should our cluster rules look like?** → Tighten the
   thresholds and convert the worst penalties into hard blocks.

---

## 2. The CHILLASTER Incident — Forensic Walkthrough

From production logs at 04:59:31–04:59:34 UTC (entry):

```
🔍 Cluster Detection: Got 20 accounts (Helius top-20 only)
[ADV_CLUSTER] Merged cluster: 9 members, 60.0% supply, root=L4kp4Pqr
[ADV_CLUSTER] CHILLASTER: 1 merged clusters (was 3 hop-1)
⚠️ CLUSTER PENALTY: 9 wallets from L4kp4Pqr... hold 60.0% → 45% penalty (high)
💧 LP EXCLUDED (heuristic): Skipped top 2 holders (33.3%) as likely LP/bonding curve
📊 HOLDER CONCENTRATION (LP excluded): Top1=3.9%, Top5=19.3%, Top10=37.8%
🔍 Sell Check: No sells detected in cluster
✅ Cluster check passed: CHILLASTER (DEX=pumpswap)
✅ NON-PUMPFUN PASS (PARTIAL): UNKNOWN APIs allowed (critical checks passed)
```

### What this tells us

1. The advanced cluster detector did its job. It walked funding edges
   across hops, merged three hop-1 clusters into one, and concluded
   **9 wallets / 60% / single root funder, severity=high**. This is a
   textbook coordinated holder cluster — the exact pattern visible in
   the Bubblemap.
2. The **hard-block rule for this pattern requires 10+ wallets**. We
   had 9. So it fell into the soft penalty ladder instead and got the
   maximum 45% penalty — but a penalty does not reject the trade,
   it only lowers a downstream confidence number that the AI agent
   then ignored because Quality (71) and Timing (66) were already
   strong.
3. The **LP-exclusion heuristic dropped the visible whale.** For a
   Pump.fun-origin token the gate blindly skips the top 2 holders as
   "probably the bonding curve / LP", recomputes Top1 from what's
   left, and gets `Top1=3.9%` — which looks fine. The actual whale on
   the right of the Bubblemap is one of the wallets we just deleted
   from the analysis.
4. The **NON-PUMPFUN PARTIAL PASS branch** is the same loophole that
   let $uncpope through. It interprets "PASS-with-penalty" as "PASS"
   for the purposes of the partial-pass gate.

---

## 3. Question 1 — Can We Actually Identify the LP?

**Yes, and it's deterministic.** Right now we use a position-based
guess ("top 1 or top 2 is probably LP"). That's wrong whenever a whale
holds more than the bonding curve does, or whenever a token has
migrated to a DEX whose pool wallet doesn't sit at the very top of the
list. We can replace that guess with on-chain truth.

### 3.1 How LP / Bonding-Curve Addresses Are Derived on Solana

LP and bonding-curve accounts are **Program Derived Addresses (PDAs)**.
Given the token mint, we can compute the exact address that *must*
hold the tokens — no guessing, no API call required.

#### a) Pump.fun Bonding Curve (pre-graduation)
- Program ID: `6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P`
- PDA seeds: `["bonding-curve", <mint>]`

```python
from solders.pubkey import Pubkey
PUMP_PROGRAM = Pubkey.from_string("6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P")
def bonding_curve_pda(mint: Pubkey) -> Pubkey:
    return Pubkey.find_program_address([b"bonding-curve", bytes(mint)], PUMP_PROGRAM)[0]
```

The token account that actually holds the supply is the **Associated
Token Account (ATA)** of this PDA for that mint. We can compute that
deterministically too.

#### b) PumpSwap Pool (post-graduation, the case CHILLASTER was in)
- Program ID: `pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA`
- PDA seeds: `["pool", index_u16=0, <creator>, <base_mint>, <quote_mint=WSOL>]`

For Pump-graduated pools the index is always `0` and the creator is
the Pump migration authority — both known constants. So given just
the mint we can compute the PumpSwap pool PDA, then derive its base
and quote token vaults.

#### c) Raydium AMM v4 (the other graduation target)
- Program ID: `675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8`
- The pool's authority and vaults are stored in the pool state
  account. We can either fetch the pool account once and cache its
  vault addresses, or query DexScreener — which already returns the
  `pairAddress` — and read the vaults from there.

#### d) Raydium CPMM (newer standard pools)
- Program ID: `CPMMoo8L3F4NbTegBCKVNunggL7H1ZpdTHKxQB5qKP1C`
- Same pattern — vaults derivable from pool state.

### 3.2 What This Replaces

The current LP filter (`pumpfun_security_gate.py:1225-1243`):

```python
filtered_accounts, excluded_info = self._filter_lp_addresses(...)
if lp_excluded_count == 0:
    # Fall back to BLIND position skip
    skip_count = 2 if is_pumpfun_origin else 1
    ...
```

The blind fallback is what is biting us. Replacement:

```python
known_lp_addresses = compute_lp_set(mint, dex_id, dexscreener_pair_address)
# returns the deterministic set of token accounts that hold liquidity:
#   {bonding_curve_ata, pumpswap_base_vault, raydium_base_vault, ...}
filtered = [a for a in largest_accounts if a['address'] not in known_lp_addresses]
# If a "top-1" wallet is NOT in this set, it's a real holder — never silently dropped
```

### 3.3 Trade-offs

| Pros | Cons |
|---|---|
| Eliminates the false-positive whale → LP misclassification (the CHILLASTER pathology) | Requires implementing PDA derivation for 4 program types (Pump bonding curve, PumpSwap, Raydium v4, Raydium CPMM) |
| Zero extra API calls — pure local computation | One-time effort to identify each program's account layout for vault discovery |
| Works offline / cached | If a new DEX appears we have to add support; until then, fall back to the heuristic *but warn loudly* |
| Catches the case where the "LP" wallet is actually the rug developer's reserve sitting at slot #1 | Token accounts vs owner accounts: Helius `getTokenLargestAccounts` returns ATAs; we must compare ATAs to ATAs (already true today) |

**Recommendation:** Implement deterministic LP detection for Pump
bonding curve + PumpSwap + Raydium v4 (covers ~99% of our universe).
Keep the position heuristic only as a fallback for unknown DEXes,
and **never** apply it silently — log a `LP_HEURISTIC_USED` warning
and require stricter cluster thresholds when it fires.

---

## 4. Question 2 — What Cluster Rules Should We Use?

### 4.1 What the Industry Does

We surveyed RugCheck, Bubblemaps, Solana Tracker / RugChecker.com,
DeFade, and several open-source sniper-bot rule sets. The consensus
thresholds and the rationale behind them:

| Signal | Common industry threshold | Our current rule | Verdict |
|---|---|---|---|
| Top 10 holders combined | > 50% → reject | Soft penalty only | **Too lax** |
| Single holder concentration | > 20–35% → reject | Soft penalty only | **Too lax** |
| Wallets sharing one funder ("Insider Network") | ≥ 3 wallets → critical; ≥ 5 → reject | Penalty at 4+, hard block at 8+ AND active selling | **Too lax** — 9-wallet single-funder cluster should be a hard block regardless of selling activity |
| Coordinated cluster combined supply | > 20% combined → high; > 30% → reject | Hard block at 10+ wallets AND ≥30% | **Off-by-one** — CHILLASTER had 9 wallets / 60% and slipped through |
| Wallet age at launch | < minutes old → flag | Not currently checked | Future addition |
| Bundle buys (multiple buys in launch block) | ≥ 3 wallets in same block → critical | Not currently checked | Future addition |

### 4.2 The Common Funder is the Strongest Single Signal

Every credible source (RugCheck, Bubblemaps, DeFade, the cluster
algorithm in solana-sniper-bot) agrees: **wallets that share a SOL
funding source are the most reliable on-chain signal of a coordinated
holder set**. Bubblemaps' published methodology specifically cites
"merging wallets that share funding/transfer patterns" as the basis
for clusters.

The thresholds in the wild:
- **3 wallets sharing one funder** = critical flag (warn-level)
- **5 wallets sharing one funder** = hard reject
- **Combined cluster supply > 20%** = hard reject regardless of wallet
  count — at 20% the cluster can dump-stuff the order book on its own

CHILLASTER had **9 wallets sharing one funder controlling 60% supply**.
Under any of those frameworks it is a clear hard block.

### 4.3 RugCheck's LP Locked vs LP Burned Logic (for reference)

RugCheck does not guess at LP — it inspects the *holders of the LP
token mint itself*. If the LP tokens are sitting in a known burn
address (`1nc1nerator1...`) it counts them as **burned** (permanent).
If they're sitting in a known time-locked vault (Streamflow, Jupiter
LFG Lock, Team.Finance) it counts them as **locked** (temporary). If
they're in a regular wallet they count as **unlocked** (rug risk).

This is the right model for us long-term: instead of trying to figure
out which wallet *is* the LP, look at where the LP-token-mint's
balance is held. We already partially do this for verified-locked
liquidity — we should extend it.

---

## 5. Proposed Rule Changes

These three changes, in order of impact-per-risk:

### Change 1 — Lower the hard-block thresholds for shared-funder clusters
*Catches CHILLASTER directly.*

| Pattern | Current | Proposed |
|---|---|---|
| Wallets sharing one funder + combined supply ≥ 50% | Penalty (capped 45%) | **HARD BLOCK** at any wallet count |
| Wallets sharing one funder + combined supply ≥ 30% | Hard block requires 10+ wallets | **HARD BLOCK** at 5+ wallets |
| Wallets sharing one funder + combined supply ≥ 20% | Penalty | **HARD BLOCK** at 8+ wallets, penalty otherwise |

Concrete: any single funding source controlling more than half the
supply through any number of wallets is a rug by definition. Drop the
"requires active selling" gate for the medium-cluster case — by the
time selling is detected, retail has already entered.

### Change 2 — Replace position-based LP heuristic with deterministic PDA detection
*Catches the "whale hidden as LP" pattern.*

- Implement PDA derivation for: Pump bonding curve, PumpSwap pool,
  Raydium AMM v4, Raydium CPMM.
- Compare the holder's owner address (after one
  `getTokenAccountBalance` lookup, or by holder-owner cache) against
  this set of known LP/curve addresses.
- If a "top-1" wallet is not in the LP set, it is a real holder.
  Apply the full concentration check against it.
- Keep the blind position heuristic only as a last-resort fallback
  for unknown DEXes, and *boost* cluster sensitivity by 1 tier when
  it fires.

### Change 3 — Tighten the NON-PUMPFUN PARTIAL PASS branch
*Plugs the loophole that converts "PASS with penalty" into "PASS".*

When the partial-pass branch fires, also check the cluster confidence
penalty. If `cluster_confidence_penalty >= 0.30` (i.e. cluster check
returned PASS-with-high-severity), refuse the partial pass and require
explicit positive signals from at least two of: GoPlus, social,
RugCheck. Currently a single passing on-chain check is enough.

### Change 4 (optional, future) — Inspect the LP token mint balance
*RugCheck-style LP-burned/locked detection.*

For graduated tokens, look up the LP token mint, then enumerate where
those LP tokens are held. Burn address = burned, known-locker contract
= locked, regular wallet = unlocked. Replace the current single-bit
"locked liquidity verified" with a continuous score (0 = nothing
locked, 1 = 100% burned).

---

## 6. False-Positive Risk Assessment

The thing we have to balance is rug-rejection vs blocking legitimate
tokens. For each proposed change:

| Change | Could it block legit tokens? | Mitigation |
|---|---|---|
| 1: 5+ wallets / one funder / ≥30% supply = block | Possible if a launchpad funds initial holders from a single hot wallet (rare in practice — most launchpads use the bonding curve as funding, not direct transfers). | Whitelist known launchpad/CEX hot wallets in `pumpfun_whitelisted_sources` (already exists). |
| 2: PDA-based LP detection | No — strictly more accurate than the current heuristic. The only risk is a missed program; mitigated by the heuristic fallback. | Log when the fallback fires so we can add new programs as they appear. |
| 3: Tighten partial-pass branch | Could reduce signals if many tokens have high-severity cluster + UNKNOWN GoPlus. | Counterbalance by treating the explicit cluster severity as a positive risk signal: it's not "missing data", it's "data we have says rug". |
| 4: LP locked/burned scoring | No — purely additional information, used to *increase* confidence on safe tokens, not block them. | None needed. |

The conservative rollout is **Change 1 first** (it directly fixes the
CHILLASTER class of incident with minimal scope), then **Change 2**
(retire the dangerous heuristic), then **Change 3** (close the
partial-pass loophole). Change 4 is a longer-horizon improvement.

---

## 7. References

- Pump.fun bonding curve PDA: program `6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P`, seeds `["bonding-curve", mint]` ([pumpdotfun-sdk source](https://github.com/pump-fun/pump-sdk))
- PumpSwap pool PDA: program `pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA`, seeds `["pool", index_u16, creator, base_mint, quote_mint]`
- Raydium addresses: https://docs.raydium.io/raydium/protocol/developers/addresses
- RugCheck scoring methodology: https://medium.com/@alchemist1411/detecting-insiders-before-the-rug-pull-rugchecks-advanced-analytics-89f311b172fb
- Bubblemaps cluster methodology: https://blog.bubblemaps.io/find-deeper-connections-between-wallets/
- Solana Tracker rug check API: https://www.solanatracker.io/rugcheck
- DeFade Solana rug detector: https://defade.org/
- Open-source sniper bot rule reference: https://github.com/fdundjer/solana-sniper-bot

---

## 8. Open Questions for the Expert

1. Are there well-known launchpads / CEX hot wallets we should
   pre-whitelist before tightening the funder threshold to 5
   wallets? (We already have `pumpfun_whitelisted_sources` — needs
   review.)
2. For the LP token mint approach (Change 4), are there reliable
   on-chain ways to recognize Streamflow / Jupiter LFG Lock / other
   time-lock contract addresses? The current `solana_tracker_rugcheck`
   integration may already cover this.
3. Is `getProgramAccounts` with the SPL Token mint filter cheap
   enough at our query rate to use it for *every* candidate token, or
   should it stay as a tier-4 fallback only (current state)?
4. Should we treat post-graduation tokens (PumpSwap, Raydium) as
   strictly more dangerous than active-bonding-curve tokens, given
   that the locked-liquidity guarantee disappears at graduation?
