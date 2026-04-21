# Rug Detection Gap — Brief for External Expert

**Last updated:** Apr 21, 2026
**Author:** Internal handoff
**TL;DR:** Two specific rug-pull patterns slip through every check we have access to without paying for a graph-history API. We can detect one (TUNDE-class) locally; we cannot detect three (TROLL2 / GROVE / Sob class) without seeing the historical funding graph between wallets. We're hoping you can point at a third path we missed.

---

## 1. What we're trying to catch

We trade Pump.fun memecoin launches. The bot fires ~10 BUY signals per day. Across the last few weeks we audited every losing trade and the losses cluster into two distinct rug patterns that share one property: **the wallets that dump on us are coordinated, but no individual wallet looks suspicious in any single-snapshot view.**

### Pattern A — "Insider dense ball" (TROLL2 archetype)

- 30–50 medium-size wallets all interconnected
- Each holds 0.5–2% of supply
- Combined: 30–60% of supply
- Not visible to any concentration check (no single wallet > 2%)
- Visible in transaction graph: wallets were funded by the same 2–3 source wallets in a short window before the token launched

### Pattern B — "Sybil snowflake swarm" (GROVE archetype)

- 200+ tiny wallets in fan-out star clusters
- Each holds 0.1–0.5% of supply
- Combined: anything from 20% to 70%
- Top10 holders look completely benign (often ≤ 1.6% combined)
- Visible in transaction graph: dozens of star-pattern fan-outs from a small set of seed wallets

### Pattern C — "Uniform grid" (TUNDE archetype) — **WE CAN CATCH THIS**

- 10–20 wallets each holding a near-identical % (σ < 0.4%)
- Combined ≥ 35%
- **Visible from holder snapshot alone** because the per-wallet % is statistically too uniform to be organic
- We have a working detector for this (described in §5)

The expert problem is patterns A and B.

---

## 2. Ground truth — losses we audited

These are the four rugs from Apr 20 that motivated this whole investigation. All four passed our security gate, fired BUY signals, and lost money:

| Token  | Mint                                              | Pattern | Top1 % | Top5 %  | Top10 % | Outcome |
|--------|---------------------------------------------------|---------|--------|---------|---------|---------|
| TROLL2 | `BYjzkhNBf5vSVNgeJtoe2ysJBsvJ4XGfnSUoHg1Fpump`    | A — dense ball | 13.3% | 18.6% | 22.6% | +66% peak then full rug |
| GROVE  | `5ozUbPb1VbpqocghmwccFZpvjLXDC4CkKg3mmYvYpump`    | B — snowflake | 0.4% | 1.2% | 1.6% | full rug |
| Sob    | `6HWCFjAHKszFhmK4NuMtg4zUXYqzjNyvEvWHF8Kopump`    | A — dense ball | 11.2% | 21.8% | 28.4% | full rug |
| TUNDE  | `3rwkHaAZ4fY8Y4EwDhUG4YCN3GrmxFkt7RWVCqqsLq4A`    | C — uniform grid | 4.1% | 17.9% | 31.7% | full rug — **our new check now blocks this** |

For comparison, two **clean tokens that pumped successfully**:

| Token     | Mint                                              | Top1 % | Top5 %  | Top10 % | Outcome |
|-----------|---------------------------------------------------|--------|---------|---------|---------|
| KICAU     | `GqfH94prwfx5xSPXLqGTPEcUn94G2Zm65s2Xh2khpump`    | 8.7%   | 23.4%   | 35.1%   | clean +200% pump |
| Just HOLD | `5vRKL81u2DfjEWoN5Z5hyiVtKCvijRxAGqShNKXTpump`    | 6.2%   | 20.1%   | 32.4%   | clean pump |

**The headline finding from our calibration:** GROVE's top10 (1.6%) is *lower* than KICAU's top1 (8.7%). There is no holder-concentration threshold that keeps KICAU and rejects GROVE. The two are indistinguishable in any single-snapshot view — only graph history separates them.

---

## 3. Data sources we have today

### 3a. Free / paid APIs already wired

| Source            | What we use it for                              | Limitation re: rug detection |
|-------------------|-------------------------------------------------|------------------------------|
| RugCheck          | Top 20 holders + percentages                    | Snapshot only, no funding history |
| GoPlus            | Honeypot / mint authority / freeze authority    | Pre-deployment checks only |
| DexScreener       | Price, liquidity, age, volume                   | Market data, not on-chain wallet graph |
| Solana Tracker    | Real-time token data                            | Same — market-level only |
| Helius RPC        | `getTokenSupply`, `getAccountInfo`, `getTransaction` | Per-call cost; multi-hop graph traversal would burn ~50 calls/token at our scan rate |
| BirdEye           | OHLCV fallback                                  | Market data only |
| Jupiter           | Token list / price fallback                     | Market data only |
| TweetScout        | Twitter signal verification                     | Off-chain |
| SolScan           | Token security fallback                         | Snapshot only |

### 3b. APIs we evaluated and ruled out

| Source             | Why ruled out |
|--------------------|---------------|
| **Bubblemaps V1**  | **API has been sunset.** Every call to `api-legacy.bubblemaps.io/map-data` returns HTTP 400 with `{"message":"Bubblemaps V1 has been sunset"}`. Was the only free graph-history source we knew about. |
| **Bubblemaps V2**  | Invite-only, no public pricing, beta with no SLA. Quote: "We only give API keys to hand-picked partners. Rate limit negotiated case by case." `api@bubblemaps.io` is the only contact. We are not pursuing. |

### 3c. The expensive option we have not tried

Multi-hop funding trace via raw Helius RPC — for each top holder, walk back 2–3 hops of `getSignaturesForAddress` + `getTransaction`, identify common ancestors, merge into clusters. **Cost:** ~50 RPC calls per token × 200 tokens scanned per day = 10,000 RPC calls/day just for cluster detection, on top of our existing budget. We currently use Helius for ~3,000 calls/day, so this would 4× our spend, and we'd still be slower than Bubblemaps' indexed graph would be.

This is the obvious "engineer your way out" path. We deferred it because (a) bubblemaps V1 used to do this for free, so we never built it, and (b) the cost isn't justified if we can't first prove the graph signal would meaningfully improve win rate beyond what we already catch.

---

## 4. What our existing security gate already catches

For full context — these are the checks that fired correctly during the same Apr 20 window and *did* block other rugs:

1. **Real mint-supply concentration (Check A):** top1 ≥ 15% OR top5 ≥ 25% OR top10 ≥ 40%, computed against actual `getTokenSupply` (not the broken sum-of-top20 we used to use). Excludes bonding-curve PDAs and AMM pools.
2. **Merged-cluster supply (Check B):** uses `advanced_cluster_detector` with 1-hop funding trace via Helius. Blocks if the merged cluster (across the trace) controls > 40% of supply.
3. **Coordinated buy detection:** flags tokens where many wallets bought in the same 10-second windows.
4. **Fresh wallet cluster:** soft-penalty when many top holders are wallets that were created within hours of the launch.
5. **Holder density gate:** very tight density + low average hold size combination.
6. **Sybil shape detection (NEW Apr 21):** the uniform-grid check described in §5 below.

Of those, Check B is the one we'd want to upgrade — it does only 1 hop. TROLL2's wallets were funded 2–3 hops deep through intermediate wallets specifically to defeat 1-hop detection.

---

## 5. The local check we just shipped (TUNDE-class only)

In `pumpfun_security_gate.py` we have a function `_detect_sybil_grid` that we just re-wired and bug-fixed. It implements:

> "If 5+ holders each hold between 0.5% and 9% of supply, AND the standard deviation of their percentages is < 0.4%, AND their combined percentage is ≥ 35%, BLOCK."

Validated against the ground-truth set above:

| Token     | σ      | combined | Decision | Correct? |
|-----------|--------|----------|----------|----------|
| TUNDE     | 0.337% | 42.2%    | BLOCK    | ✅ |
| Just HOLD | 0.366% | 29.2%    | PASS     | ✅ |
| KICAU     | 1.317% | 56.7%    | PASS     | ✅ |
| TROLL2    | 1.445% | 39.4%    | PASS     | ❌ (false negative — but expected) |
| GROVE     | 1.267% | 35.7%    | PASS     | ❌ (false negative — but expected) |
| Sob       | 0.723% | 55.3%    | PASS     | ❌ (false negative — but expected) |

The TROLL2/GROVE/Sob false negatives are inherent to the snapshot view: their distributions look organic when you only see the percentages. The graph of *who funded whom and when* is what gives them away.

This check is gated behind `USE_SYBIL_GRID_BLOCK` (default off). We will turn it on in production after a 24h soak.

---

## 6. The actual question for you

Given:

- Bubblemaps V1 is dead, V2 inaccessible
- Top10 of the worst rug (GROVE, 1.6%) is *lower* than top1 of a clean winner (KICAU, 8.7%) — no concentration threshold separates them
- We can spend Helius RPC budget but each rugs-per-day catch needs to justify the cost
- We trade fast (signal latency matters — slow checks delay entry)

**Specific things we'd love your input on:**

1. **Are there free/cheap graph-history alternatives to Bubblemaps?** We've checked: Solscan (snapshot only), Helius (raw RPC, expensive at scale), BirdEye (market only), Cielo Finance (wallet history but not cluster graph), DexCheck, GMGN.ai's "smart money" view (unclear if they expose an API). Step Finance? Solana FM? Anything with a publicly-priced cluster/graph endpoint?

2. **Is there a cheaper proxy signal for "this launch was pre-funded by a coordinator"?** E.g., timing patterns of the first 50 buys, gas-price patterns, wallet-creation-age distribution, anything that doesn't require multi-hop tracing. We do already check coordinated-buy windows but TROLL2 and GROVE specifically staggered their buys to evade that.

3. **Is the multi-hop Helius trace worth building?** If yes — what's a realistic budget per token (RPC calls, latency) that's worth the catch rate? Our gut says ~50 calls × 200 tokens/day = 10k extra calls/day = ~$50/mo at Helius dev tier; trivial cost if it works, but is it the right design?

4. **Are we framing the problem right?** The Apr 20 audit assumes we want pre-entry blocks. An alternative is "let them in but exit faster on early dump signals" — and our exit logic already worked on TROLL2 (caught +66% before the dump). Maybe we should invest in exits, not entries, for this class. We'd value an outside opinion on the entry-vs-exit tradeoff.

---

## 7. Files that matter

If you want to read code:

- `pumpfun_security_gate.py` — full security pipeline. Relevant landmarks:
  - line ~1135 — bubblemaps call site (function returns None as of Apr 21)
  - line ~1165 — new sybil_grid call site
  - line ~1890 — `_detect_sybil_grid` implementation
  - line ~2050 — deprecated `_check_bubblemaps_clusters`
- `advanced_cluster_detector.py` — the 1-hop funding trace (Check B)
- `tools/cluster_audit_backtest.py` — backtest harness with all 11 ground-truth tokens
- `tools/bubblemaps_calibration.py` — the calibration that surfaced the V1 sunset
- `replit.md` — top-level architecture summary; "Apr 21, 2026" subsection has the latest changes

If you want to skip the code and just send back a recommendation in plain English, that works too — we can wire it up.
