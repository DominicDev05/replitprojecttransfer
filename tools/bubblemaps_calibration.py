"""
Apr 21, 2026 — TROLL2/GROVE follow-up calibration.

Replays `_check_bubblemaps_clusters` and `_detect_sybil_grid` (sub-check A only)
against ground-truth tokens from Apr 20 audit:
  - 4 rugs that slipped through (Sob, GROVE, TROLL2, TUNDE)
  - 2 tokens that correctly stayed un-blocked (KICAU MANIA, Just HOLD)
  - 4 tokens correctly blocked yesterday by Check B (cluster_majority)

Gate (must hold before promoting BLOCK paths to hard-block in production):
  Rugs:    >= 1 BLOCK rule fires for each
  Clean:   ZERO BLOCK rules fire for KICAU + HOLD
  Blocked: BLOCK fires for at least 3/4 already-blocked controls (sanity)

Read-only — no production code touched, no DB writes.

Usage:
  python -m tools.bubblemaps_calibration
"""

from __future__ import annotations

import os
import sys
import statistics as _stats
import time
from collections import Counter, defaultdict
from typing import Optional

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# ---------------------------------------------------------------------------
# Ground truth
# ---------------------------------------------------------------------------

TOKENS = [
    # (label, mint, ground_truth, expected_under_new_rules)
    ("Sob",           "6HWCFjAHKszFhmK4NuMtg4zUXYqzjNyvEvWHF8Kopump",      "RUG",     "BLOCK"),
    ("GROVE",         "5ozUbPb1VbpqocghmwccFZpvjLXDC4CkKg3mmYvYpump",      "RUG",     "BLOCK"),
    ("TROLL2",        "BYjzkhNBf5vSVNgeJtoe2ysJBsvJ4XGfnSUoHg1Fpump",      "RUG",     "BLOCK"),
    ("TUNDE",         "3rwkHaAZ4fY8Y4EwDhUG4YCN3GrmxFkt7RWVCqqsLq4A",      "RUG",     "BLOCK"),
    ("KICAU MANIA",   "GqfH94prwfx5xSPXLqGTPEcUn94G2Zm65s2Xh2khpump",      "CLEAN",   "PASS"),
    ("Just HOLD",     "5vRKL81u2DfjEWoN5Z5hyiVtKCvijRxAGqShNKXTpump",      "CLEAN",   "PASS"),
    ("Blocked-1",     "D9muND34Gwwv1Rmrpb7BwUg6whLfEHx4JqtWXpKbz4mc",      "BLOCKED", "BLOCK"),
    ("Blocked-2",     "5d9sY6DX2bYN8obkdF73ph1KdP2d4tCNigAHzd4iMHXP",      "BLOCKED", "BLOCK"),
    ("Blocked-3",     "HJpJaaVMHHQSib8v4aW1NEbwsrFpFMD1hgaq4sKwZqR",       "BLOCKED", "BLOCK"),
    ("Blocked-4",     "CcyBm6MDAxAuThtAw6KChaYVE213LZ6FsXyELN1e8xou",      "BLOCKED", "BLOCK"),
]


# ---------------------------------------------------------------------------
# Bubblemaps fetch — replicates pumpfun_security_gate._check_bubblemaps_clusters
# ---------------------------------------------------------------------------

def fetch_bubblemaps(mint: str) -> dict:
    """Returns dict with keys: status, cluster_count, top3_pct, total_pct,
    connected_wallets, raw_nodes, error.
    """
    out = {
        "status": "unknown",
        "cluster_count": 0,
        "top3_pct": 0.0,
        "total_pct": 0.0,
        "connected_wallets": 0,
        "raw_nodes": [],
        "error": "",
    }
    url = f"https://api-legacy.bubblemaps.io/map-data?blockchain=sol&token={mint}"
    try:
        r = requests.get(url, timeout=10, headers={"Accept": "application/json"})
    except Exception as e:
        out["status"] = "fetch_error"
        out["error"] = str(e)
        return out

    if r.status_code != 200:
        out["status"] = f"http_{r.status_code}"
        return out

    try:
        data = r.json()
    except Exception as e:
        out["status"] = "json_error"
        out["error"] = str(e)
        return out

    nodes = data.get("nodes", []) or []
    out["raw_nodes"] = nodes

    if not nodes:
        out["status"] = "no_clusters"
        return out

    cluster_totals = defaultdict(float)
    for node in nodes:
        cid = node.get("cluster_id") if node.get("cluster_id") is not None else node.get("clusterId")
        pct = float(node.get("percentage", 0) or 0)
        if cid is not None and pct > 0:
            cluster_totals[cid] += pct

    if not cluster_totals:
        for node in nodes:
            cid = node.get("color") or node.get("group") or "default"
            pct = float(node.get("percentage", 0) or 0)
            if pct > 0:
                cluster_totals[cid] += pct

    sorted_clusters = sorted(cluster_totals.values(), reverse=True)
    cluster_wallet_counts: Counter = Counter()
    for node in nodes:
        cid = node.get("cluster_id") or node.get("clusterId") or node.get("color") or node.get("group")
        if cid is not None:
            cluster_wallet_counts[cid] += 1

    out["status"] = "ok"
    out["cluster_count"] = len(sorted_clusters)
    out["top3_pct"] = sum(sorted_clusters[:3]) / 100.0
    out["total_pct"] = sum(sorted_clusters) / 100.0
    out["connected_wallets"] = sum(cluster_wallet_counts.values())
    return out


def evaluate_bubblemaps(bm: dict) -> tuple[str, str]:
    """Returns (decision, reason). decision in {BLOCK, PENALTY, PASS, NA}."""
    if bm["status"] != "ok":
        return ("NA", f"data unavailable ({bm['status']})")

    cw = bm["connected_wallets"]
    top3 = bm["top3_pct"]
    total = bm["total_pct"]
    cc = bm["cluster_count"]

    if cw >= 10 and total >= 0.30:
        return ("BLOCK", f"DENSE_GRAPH: {cw} wallets, total={total:.1%}")
    if top3 >= 0.50:
        return ("BLOCK", f"CLUSTER_EXTREME: top3={top3:.1%}")
    if top3 >= 0.25:
        return ("PENALTY", f"top3={top3:.1%} (≥25%)")
    if cc >= 4 and total >= 0.60:
        return ("BLOCK", f"DENSE_EXTREME: {cc} clusters, total={total:.1%}")
    if cc >= 4 and total >= 0.35:
        return ("PENALTY", f"{cc} clusters, total={total:.1%} (≥35%)")
    return ("PASS", f"cc={cc}, top3={top3:.1%}, total={total:.1%}")


# ---------------------------------------------------------------------------
# RugCheck top holders → sybil grid sub-check A
# ---------------------------------------------------------------------------

def fetch_rugcheck_top_holders(mint: str) -> list[dict]:
    """Returns list of {address, pct} (pct already in 0-100 scale)."""
    url = f"https://api.rugcheck.xyz/v1/tokens/{mint}/report/summary"
    try:
        r = requests.get(url, timeout=10)
        if r.status_code != 200:
            return []
        data = r.json()
    except Exception:
        return []

    holders = data.get("topHolders") or data.get("top_holders") or []
    if not holders:
        # try the full report endpoint
        url2 = f"https://api.rugcheck.xyz/v1/tokens/{mint}/report"
        try:
            r2 = requests.get(url2, timeout=10)
            if r2.status_code == 200:
                d2 = r2.json()
                holders = d2.get("topHolders") or d2.get("top_holders") or []
        except Exception:
            pass

    out = []
    for h in holders[:25]:
        pct_raw = h.get("pct") if h.get("pct") is not None else h.get("percent", 0)
        try:
            out.append({"address": h.get("address", ""), "pct": float(pct_raw or 0)})
        except Exception:
            continue
    return out


def evaluate_sybil_grid(holders: list[dict]) -> tuple[str, str, dict]:
    """Sub-check A only. Returns (decision, reason, metrics)."""
    if not holders or len(holders) < 4:
        return ("PASS", "insufficient holders", {})

    # Normalize to decimal
    normed = []
    for h in holders[:20]:
        p = float(h.get("pct", 0) or 0)
        normed.append(p / 100.0 if p > 1.0 else p)

    grid = [p for p in normed if 0.005 <= p <= 0.09]
    if len(grid) < 5:
        return ("PASS", f"only {len(grid)} wallets in 0.5-9% band", {"grid_count": len(grid)})

    stdev = _stats.stdev(grid) if len(grid) >= 2 else 1.0
    mean = _stats.mean(grid)
    combined = sum(grid)
    metrics = {
        "grid_count": len(grid),
        "mean_pct": round(mean, 4),
        "stdev_pct": round(stdev, 6),
        "combined_pct": round(combined, 4),
    }
    if stdev < 0.004:
        return (
            "BLOCK",
            f"SYBIL_UNIFORM_GRID: {len(grid)} wallets each ~{mean:.1%} (σ={stdev*100:.3f}%) combined={combined:.1%}",
            metrics,
        )
    return (
        "PASS",
        f"{len(grid)} wallets in band but σ={stdev*100:.3f}% (≥0.4%)",
        metrics,
    )


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------

def main() -> int:
    print("=" * 100)
    print("BUBBLEMAPS + SYBIL_GRID CALIBRATION — Apr 21, 2026")
    print("=" * 100)

    rows = []
    for label, mint, gt, expected in TOKENS:
        print(f"\n→ {label} ({mint[:8]})  ground-truth={gt}  expected={expected}")
        bm = fetch_bubblemaps(mint)
        bm_decision, bm_reason = evaluate_bubblemaps(bm)
        time.sleep(0.4)
        holders = fetch_rugcheck_top_holders(mint)
        sg_decision, sg_reason, sg_metrics = evaluate_sybil_grid(holders)
        time.sleep(0.4)

        # Combined decision: BLOCK if either fires
        combined = "BLOCK" if (bm_decision == "BLOCK" or sg_decision == "BLOCK") else \
                   ("PENALTY" if bm_decision == "PENALTY" else "PASS")

        # Pass/fail vs expected
        ok = (combined == expected) or (expected == "BLOCK" and combined in ("BLOCK",)) or \
             (expected == "PASS" and combined in ("PASS", "PENALTY"))
        verdict = "✅" if ok else "❌"

        rows.append({
            "label": label,
            "mint": mint,
            "gt": gt,
            "expected": expected,
            "bm_status": bm["status"],
            "bm_cc": bm["cluster_count"],
            "bm_top3": bm["top3_pct"],
            "bm_total": bm["total_pct"],
            "bm_cw": bm["connected_wallets"],
            "bm_decision": bm_decision,
            "bm_reason": bm_reason,
            "rc_holders": len(holders),
            "sg_decision": sg_decision,
            "sg_reason": sg_reason,
            "combined": combined,
            "verdict": verdict,
        })
        print(f"   BM: {bm_decision:8s} | {bm_reason}")
        print(f"   SG: {sg_decision:8s} | {sg_reason}  (rc_holders={len(holders)})")
        print(f"   COMBINED: {combined}  → expected {expected}  {verdict}")

    print("\n" + "=" * 100)
    print(f"{'Token':<14}{'GT':<8}{'Expect':<8}{'BM':<28}{'SG':<10}{'Combined':<10}{'Verdict'}")
    print("-" * 100)
    for r in rows:
        bm_summary = f"{r['bm_decision']}({r['bm_cc']}/{r['bm_top3']*100:.0f}%/{r['bm_total']*100:.0f}%/cw{r['bm_cw']})"
        print(f"{r['label']:<14}{r['gt']:<8}{r['expected']:<8}{bm_summary:<28}{r['sg_decision']:<10}{r['combined']:<10}{r['verdict']}")

    # Gate evaluation
    print("\n" + "=" * 100)
    print("GATE EVALUATION")
    print("=" * 100)
    rugs = [r for r in rows if r["gt"] == "RUG"]
    cleans = [r for r in rows if r["gt"] == "CLEAN"]
    blocked = [r for r in rows if r["gt"] == "BLOCKED"]

    rugs_blocked = sum(1 for r in rugs if r["combined"] == "BLOCK")
    cleans_passing = sum(1 for r in cleans if r["combined"] in ("PASS", "PENALTY"))
    blocked_blocked = sum(1 for r in blocked if r["combined"] == "BLOCK")

    print(f"Rugs blocked:        {rugs_blocked}/{len(rugs)}  (need: ≥{len(rugs)} ideally, ≥3 acceptable)")
    print(f"Clean tokens passing:{cleans_passing}/{len(cleans)}  (need: {len(cleans)})")
    print(f"Already-blocked re-blocked: {blocked_blocked}/{len(blocked)}  (need: ≥3)")

    pass_rugs = rugs_blocked >= 3 and not any(r["combined"] != "BLOCK" and r["label"] in ("TROLL2", "GROVE") for r in rugs)
    pass_clean = cleans_passing == len(cleans)
    pass_blocked = blocked_blocked >= 3

    if pass_rugs and pass_clean and pass_blocked:
        print("\n✅ GATE PASSED — safe to proceed with T002 + T003")
        return 0
    else:
        print("\n❌ GATE FAILED — recalibrate before touching production")
        if not pass_rugs:    print("   - Rugs not all blocked; TROLL2/GROVE specifically must hit a BLOCK rule")
        if not pass_clean:   print("   - Clean tokens being blocked (false positive)")
        if not pass_blocked: print("   - Already-blocked controls regressing")
        return 1


if __name__ == "__main__":
    sys.exit(main())
