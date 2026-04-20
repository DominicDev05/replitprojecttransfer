"""Advanced Cluster Detection v2.0 (Apr 2026)

Multi-hop funding trace, Union-Find cluster merging, graph structure analysis,
temporal pattern detection, dynamic thresholds, and composite risk scoring.

Called by HolderConcentrationAnalyzer._detect_wallet_clusters() after initial
1-hop tracing to catch engineered distributions that pass basic analysis.

Key upgrades over v1:
  1. Multi-hop funding (2-3 hops) — traces indirect funding chains
  2. SOL funding trace — catches pattern where one entity funds many wallets
     with SOL, each buying independently on the bonding curve
  3. Union-Find cluster merging — merges clusters sharing indirect ancestors
  4. Graph structure analysis — hub-spoke, even distribution, symmetry
  5. Time-based analysis — burst detection, rapid distribution
  6. Composite risk scoring — replaces binary sell/no-sell decision
  7. Dynamic thresholds — context-aware based on token age, holders, MC
"""

import asyncio
import logging
import statistics
import time
from collections import Counter, defaultdict
from typing import Any, Dict, List, Optional, Tuple

import requests

logger = logging.getLogger(__name__)

PUMPFUN_WHITELISTED = {
    '39azUYFWPz3VHgKCf3VChUwbpURdCHRxjWVowf5jUJjg',
    'Ce6TQqeHC9p8KetsN6JsjHK7UTZk7nasjjnr7XxXp9F1',
    '6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P',
    'PSwapMdSai8tjrEXcxFeQth87xC4rRsa4VA5mhGhXkP',
    '5Q544fKrFoe6tsEbD7S8EmxGTJYAKtTVhAW5Q5pge4j1',
    '675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8',
    'CAMMCzo5YL8w4VFF8KVHrK22GGUsp5VTaW7grrKgrWqK',
    'JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4',
    # Apr 20, 2026: SPL infrastructure that frequently surfaces as a false
    # "shared funder" via the SOL-funding heuristic. These are programs/mints,
    # never coordinated actors, so they should never trigger union-find merges.
    'TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA',  # SPL Token Program
    'ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL',  # Associated Token Account Program
    'So11111111111111111111111111111111111111112',   # Wrapped SOL mint
    '11111111111111111111111111111111',              # System Program
    'ComputeBudget111111111111111111111111111111',   # Compute Budget Program
}


class UnionFind:
    """Disjoint set for merging wallet clusters that share indirect connections."""

    def __init__(self):
        self.parent = {}
        self.rank = {}

    def find(self, x):
        if x not in self.parent:
            self.parent[x] = x
            self.rank[x] = 0
        if self.parent[x] != x:
            self.parent[x] = self.find(self.parent[x])
        return self.parent[x]

    def union(self, x, y):
        rx, ry = self.find(x), self.find(y)
        if rx == ry:
            return
        if self.rank[rx] < self.rank[ry]:
            rx, ry = ry, rx
        self.parent[ry] = rx
        if self.rank[rx] == self.rank[ry]:
            self.rank[rx] += 1

    def connected(self, x, y):
        return self.find(x) == self.find(y)


class AdvancedClusterDetector:
    """Enhanced cluster detection with multi-hop funding, graph analysis,
    and temporal patterns."""

    def __init__(self, rpc_url: str):
        self.rpc_url = rpc_url

    def _trace_token_source_sync(
        self, token_address: str, wallet_address: str
    ) -> Tuple[Optional[str], Optional[int]]:
        """Trace 1 hop back: who sent this token to wallet_address?
        Returns (source_address, block_time) or (None, None)."""
        try:
            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getSignaturesForAddress",
                "params": [wallet_address, {"limit": 5}],
            }
            response = requests.post(self.rpc_url, json=payload, timeout=3)
            if response.status_code != 200:
                return None, None

            signatures = response.json().get("result", [])
            if not signatures:
                return None, None

            for sig_info in signatures[:3]:
                signature = sig_info.get("signature", "")
                if not signature:
                    continue

                tx_payload = {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "getTransaction",
                    "params": [
                        signature,
                        {
                            "encoding": "jsonParsed",
                            "maxSupportedTransactionVersion": 0,
                        },
                    ],
                }
                tx_response = requests.post(
                    self.rpc_url, json=tx_payload, timeout=3
                )
                if tx_response.status_code != 200:
                    continue

                tx_result = tx_response.json().get("result")
                if not tx_result:
                    continue

                meta = tx_result.get("meta", {})
                tx_block_time = tx_result.get("blockTime")
                pre_balances = meta.get("preTokenBalances", [])
                post_balances = meta.get("postTokenBalances", [])

                for post_bal in post_balances:
                    if post_bal.get("mint") == token_address:
                        owner = post_bal.get("owner", "")
                        if owner == wallet_address:
                            for pre_bal in pre_balances:
                                if pre_bal.get("mint") == token_address:
                                    sender = pre_bal.get("owner", "")
                                    if sender and sender != wallet_address:
                                        return sender, tx_block_time

            return None, None
        except Exception:
            return None, None

    def _get_sol_funder_sync(self, wallet_address: str) -> Optional[str]:
        """Trace who initially funded this wallet with SOL.
        Looks at the oldest available transaction to find the SOL sender."""
        try:
            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getSignaturesForAddress",
                "params": [wallet_address, {"limit": 20}],
            }
            response = requests.post(self.rpc_url, json=payload, timeout=3)
            if response.status_code != 200:
                return None

            sigs = response.json().get("result", [])
            if not sigs:
                return None

            oldest_sig = sigs[-1].get("signature")
            if not oldest_sig:
                return None

            tx_payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getTransaction",
                "params": [
                    oldest_sig,
                    {"encoding": "json", "maxSupportedTransactionVersion": 0},
                ],
            }
            tx_response = requests.post(
                self.rpc_url, json=tx_payload, timeout=4
            )
            if tx_response.status_code != 200:
                return None

            tx = tx_response.json().get("result")
            if not tx:
                return None

            meta = tx.get("meta") or {}
            pre_bals = meta.get("preBalances") or []
            post_bals = meta.get("postBalances") or []
            acct_keys_raw = (
                tx.get("transaction", {}).get("message", {}).get("accountKeys")
                or []
            )
            acct_keys = []
            for ak in acct_keys_raw:
                if isinstance(ak, str):
                    acct_keys.append(ak)
                elif isinstance(ak, dict):
                    acct_keys.append(ak.get("pubkey", ""))

            for idx, (pre, post) in enumerate(zip(pre_bals, post_bals)):
                if idx >= len(acct_keys):
                    break
                addr = acct_keys[idx]
                if addr == wallet_address:
                    continue
                if pre > post and pre - post > 5000:
                    return addr

            return None
        except Exception:
            return None

    async def _trace_batch(
        self,
        token_address: str,
        addresses: List[str],
        use_sol_funding: bool = False,
        timeout: float = 25.0,
    ) -> Dict[str, Tuple[Optional[str], Optional[int]]]:
        """Trace a batch of addresses in parallel.
        Returns {address: (source, block_time)} for token traces
        or {address: (sol_funder, None)} for SOL funding traces."""
        results = {}

        async def trace_one(addr):
            try:
                if use_sol_funding:
                    funder = await asyncio.wait_for(
                        asyncio.to_thread(self._get_sol_funder_sync, addr),
                        timeout=5.0,
                    )
                    return addr, (funder, None)
                else:
                    source, bt = await asyncio.wait_for(
                        asyncio.to_thread(
                            self._trace_token_source_sync,
                            token_address,
                            addr,
                        ),
                        timeout=5.0,
                    )
                    return addr, (source, bt)
            except (asyncio.TimeoutError, Exception):
                return addr, (None, None)

        try:
            batch_results = await asyncio.wait_for(
                asyncio.gather(*[trace_one(a) for a in addresses]),
                timeout=timeout,
            )
            for addr, result in batch_results:
                if result[0]:
                    results[addr] = result
        except asyncio.TimeoutError:
            logger.debug(
                f"[ADV_CLUSTER] Batch trace global timeout after {timeout}s"
            )

        return results

    async def trace_multi_hop(
        self,
        token_address: str,
        funding_sources_hop1: Dict[str, str],
        holder_addresses: List[str],
    ) -> Dict:
        """Extend 1-hop funding sources to 2-3 hops.

        Hop 2A: Token transfer trace for unique hop-1 sources (max 12)
        Hop 2B: SOL funding trace for unique hop-1 sources (max 8)
        Hop 3:  Token trace for sources appearing 2+ times in hop 2 (max 5)

        Returns dict with hop2/hop3 results, timing data, and all link edges.
        """
        all_links = []
        timing_data = {}

        for wallet, source in funding_sources_hop1.items():
            all_links.append((wallet, source))

        traced_set = set(funding_sources_hop1.keys()) | set(holder_addresses)
        # Apr 20, 2026: deterministic order so two runs on the same token pick
        # the same hop2 targets. Previously set-iteration order was hash-randomised,
        # which made the gate non-reproducible (token could pass once and fail next).
        unique_sources = sorted([
            s
            for s in set(funding_sources_hop1.values()) - traced_set - PUMPFUN_WHITELISTED
            if s and len(s) > 20
        ])

        hop2_token_targets = unique_sources[:12]
        hop2_sol_targets = unique_sources[:8]

        hop2_token = {}
        hop2_sol = {}

        hop2_task_types = []
        hop2_tasks = []
        if hop2_token_targets:
            hop2_task_types.append("token")
            hop2_tasks.append(
                self._trace_batch(
                    token_address,
                    hop2_token_targets,
                    use_sol_funding=False,
                    timeout=25.0,
                )
            )
        if hop2_sol_targets:
            hop2_task_types.append("sol")
            hop2_tasks.append(
                self._trace_batch(
                    token_address,
                    hop2_sol_targets,
                    use_sol_funding=True,
                    timeout=20.0,
                )
            )

        if hop2_tasks:
            hop2_results = await asyncio.gather(*hop2_tasks, return_exceptions=True)

            for idx, task_type in enumerate(hop2_task_types):
                if idx >= len(hop2_results) or isinstance(hop2_results[idx], Exception):
                    continue
                if task_type == "token":
                    for addr, (source, bt) in hop2_results[idx].items():
                        if source and source not in PUMPFUN_WHITELISTED:
                            hop2_token[addr] = source
                            all_links.append((addr, source))
                            if bt:
                                timing_data[addr] = bt
                elif task_type == "sol":
                    for addr, (funder, _) in hop2_results[idx].items():
                        if funder and funder not in PUMPFUN_WHITELISTED:
                            hop2_sol[addr] = funder
                            all_links.append((addr, funder))

        logger.info(
            f"[ADV_CLUSTER] Hop 2: {len(hop2_token)} token links, "
            f"{len(hop2_sol)} SOL links for {token_address[:8]}"
        )

        all_hop2_parents = list(hop2_token.values()) + list(hop2_sol.values())
        parent_counts = Counter(all_hop2_parents)
        frequent_parents = [
            p
            for p, c in parent_counts.items()
            if c >= 2
            and p not in PUMPFUN_WHITELISTED
            and p not in traced_set
        ][:5]

        hop3_token = {}
        if frequent_parents:
            logger.info(
                f"[ADV_CLUSTER] Hop 3: tracing {len(frequent_parents)} "
                f"frequent parents for {token_address[:8]}"
            )
            results = await self._trace_batch(
                token_address,
                frequent_parents,
                use_sol_funding=False,
                timeout=15.0,
            )
            for addr, (source, bt) in results.items():
                if source and source not in PUMPFUN_WHITELISTED:
                    hop3_token[addr] = source
                    all_links.append((addr, source))
                    if bt:
                        timing_data[addr] = bt

        return {
            "hop2_token": hop2_token,
            "hop2_sol": hop2_sol,
            "hop3_token": hop3_token,
            "timing_data": timing_data,
            "all_links": all_links,
        }

    def merge_clusters(
        self,
        holder_addresses: List[str],
        funding_sources_hop1: Dict[str, str],
        multi_hop_data: Dict,
    ) -> Dict[str, List[str]]:
        """Build Union-Find from all hops. Two holder wallets end up in the
        same cluster if they share ANY ancestor via token transfer or SOL
        funding, even through intermediate wallets.

        Returns {cluster_root: [holder_addr1, holder_addr2, ...]}
        Only returns clusters with 2+ holder members.
        """
        uf = UnionFind()

        for addr in holder_addresses:
            uf.find(addr)

        # Apr 20, 2026: POPULAR-FUNDER GUARD.
        # The SOL-funder heuristic frequently returns shared infrastructure
        # (retail trading bots like Trojan/BullX/Photon, swap routers, etc.)
        # as the "funder" for many holders. If a single source was traced as
        # the parent for >=30% of holders OR for 4+ holders in absolute terms,
        # treat it as shared infrastructure and refuse to union from it.
        # This is dynamic — no need to hardcode bot addresses that change.
        all_links = list(multi_hop_data.get("all_links", []))
        source_holder_counts: Dict[str, set] = defaultdict(set)
        for wallet, source in funding_sources_hop1.items():
            if wallet in holder_addresses:
                source_holder_counts[source].add(wallet)
        # walk hop2 links too: if a hop1 source S ultimately resolves to parent P
        # for many holders, P is also shared infrastructure.
        wallet_to_source = dict(funding_sources_hop1)
        for a, b in all_links:
            # a was funded by b; if a is itself a hop1 source, then b funds
            # all the holders that a funds.
            for wallet, source in wallet_to_source.items():
                if source == a and wallet in holder_addresses:
                    source_holder_counts[b].add(wallet)

        holder_count = max(1, len(holder_addresses))
        popular_threshold = max(4, int(0.30 * holder_count))
        shared_infra: set = {
            src for src, holders in source_holder_counts.items()
            if len(holders) >= popular_threshold
        }
        if shared_infra:
            logger.info(
                f"[ADV_CLUSTER] Popular-funder guard: skipping {len(shared_infra)} "
                f"shared-infra source(s) appearing as parent for >={popular_threshold} holders"
            )

        skip_set = PUMPFUN_WHITELISTED | shared_infra

        for wallet, source in funding_sources_hop1.items():
            if source not in skip_set:
                uf.union(wallet, source)

        for a, b in all_links:
            if a not in skip_set and b not in skip_set:
                uf.union(a, b)

        groups = defaultdict(list)
        for addr in holder_addresses:
            root = uf.find(addr)
            groups[root].append(addr)

        return {
            root: members
            for root, members in groups.items()
            if len(members) >= 2
        }

    def analyze_graph_structure(
        self,
        merged_clusters: Dict[str, List[str]],
        holder_amounts: Dict[str, float],
        total_supply: float,
        all_links: List[Tuple[str, str]],
    ) -> List[Dict]:
        """Detect suspicious graph patterns in merged clusters.

        Patterns:
        1. HUB_SPOKE — central distributor wallet feeding many holders
        2. EVEN_DISTRIBUTION — suspiciously equal token amounts (low Gini)
        3. SYMMETRIC_AMOUNTS — low coefficient of variation across cluster
        4. HIGH_CENTRALITY_NODE — non-holder connecting multiple clusters
        """
        flags = []

        out_degree = defaultdict(int)
        for src, _dst in all_links:
            out_degree[src] += 1

        for root, members in merged_clusters.items():
            amounts = [
                holder_amounts.get(m, 0) for m in members if holder_amounts.get(m, 0) > 0
            ]
            if len(amounts) < 2:
                continue

            cluster_pct = sum(amounts) / total_supply if total_supply > 0 else 0
            member_set = set(members)

            hub_nodes = defaultdict(int)
            for src, dst in all_links:
                if dst in member_set and src not in member_set:
                    hub_nodes[src] += 1

            for hub, spoke_count in hub_nodes.items():
                if spoke_count >= 4:
                    flags.append(
                        {
                            "type": "HUB_SPOKE",
                            "cluster_root": root,
                            "hub_address": hub[:12],
                            "spoke_count": spoke_count,
                            "cluster_pct": cluster_pct,
                            "member_count": len(members),
                            "severity": "HIGH"
                            if spoke_count >= 6 or cluster_pct >= 0.15
                            else "MEDIUM",
                            "risk_contribution": 20
                            if spoke_count >= 6
                            else 15,
                        }
                    )

            gini = self._gini_coefficient(amounts)
            if gini < 0.15 and len(amounts) >= 4:
                flags.append(
                    {
                        "type": "EVEN_DISTRIBUTION",
                        "cluster_root": root,
                        "gini": round(gini, 4),
                        "member_count": len(amounts),
                        "cluster_pct": cluster_pct,
                        "severity": "HIGH" if gini < 0.08 else "MEDIUM",
                        "risk_contribution": 20 if gini < 0.08 else 12,
                    }
                )

            if len(amounts) >= 3:
                mean_amt = statistics.mean(amounts)
                std_amt = (
                    statistics.stdev(amounts) if len(amounts) >= 2 else 0
                )
                cv = std_amt / mean_amt if mean_amt > 0 else 999
                if cv < 0.20 and len(amounts) >= 4:
                    flags.append(
                        {
                            "type": "SYMMETRIC_AMOUNTS",
                            "cluster_root": root,
                            "cv": round(cv, 4),
                            "member_count": len(amounts),
                            "cluster_pct": cluster_pct,
                            "severity": "HIGH" if cv < 0.10 else "MEDIUM",
                            "risk_contribution": 18 if cv < 0.10 else 10,
                        }
                    )

        for node, degree in out_degree.items():
            if degree >= 5 and node not in PUMPFUN_WHITELISTED:
                connected_roots = set()
                for src, dst in all_links:
                    if src == node:
                        for r, mems in merged_clusters.items():
                            if dst in mems:
                                connected_roots.add(r)
                if len(connected_roots) >= 2:
                    flags.append(
                        {
                            "type": "HIGH_CENTRALITY_NODE",
                            "node": node[:12],
                            "out_degree": degree,
                            "clusters_connected": len(connected_roots),
                            "severity": "HIGH",
                            "risk_contribution": 25,
                        }
                    )

        return flags

    @staticmethod
    def _gini_coefficient(values: List[float]) -> float:
        """Gini coefficient: 0 = perfect equality, 1 = perfect inequality."""
        if not values or len(values) < 2:
            return 1.0
        sorted_vals = sorted(values)
        n = len(sorted_vals)
        total = sum(sorted_vals)
        if total == 0:
            return 0.0
        cumulative = 0.0
        gini_sum = 0.0
        for i, v in enumerate(sorted_vals):
            cumulative += v
            gini_sum += (2 * (i + 1) - n - 1) * v
        return gini_sum / (n * total)

    async def analyze_distribution_timing(
        self,
        token_address: str,
        timing_data: Dict[str, int],
        merged_clusters: Dict[str, List[str]],
    ) -> List[Dict]:
        """Analyze temporal patterns in token distribution.

        Part 1: Per-cluster timing from multi-hop trace data
        Part 2: Token-wide signature timing for overall pattern
        """
        flags = []

        for root, members in merged_clusters.items():
            member_times = [timing_data[m] for m in members if m in timing_data]
            if len(member_times) < 3:
                continue

            member_times.sort()
            span = member_times[-1] - member_times[0]

            burst_window = 60
            max_burst = 0
            for i in range(len(member_times)):
                burst = sum(
                    1
                    for t in member_times[i:]
                    if t - member_times[i] <= burst_window
                )
                max_burst = max(max_burst, burst)

            if max_burst >= 4:
                flags.append(
                    {
                        "type": "CLUSTER_BURST_DISTRIBUTION",
                        "cluster_root": root,
                        "burst_count": max_burst,
                        "total_in_cluster": len(member_times),
                        "span_seconds": span,
                        "severity": "HIGH" if max_burst >= 6 else "MEDIUM",
                        "risk_contribution": 20 if max_burst >= 6 else 12,
                    }
                )

            if span < 300 and len(member_times) >= 4:
                flags.append(
                    {
                        "type": "RAPID_CLUSTER_DISTRIBUTION",
                        "cluster_root": root,
                        "span_seconds": span,
                        "member_count": len(member_times),
                        "severity": "HIGH",
                        "risk_contribution": 18,
                    }
                )

        try:
            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getSignaturesForAddress",
                "params": [token_address, {"limit": 100}],
            }
            response = await asyncio.to_thread(
                requests.post, self.rpc_url, json=payload, timeout=5
            )
            if response.status_code == 200:
                sigs = response.json().get("result", [])
                timestamps = sorted(
                    [s["blockTime"] for s in sigs if s.get("blockTime")]
                )

                if len(timestamps) >= 10:
                    intervals = [
                        timestamps[i + 1] - timestamps[i]
                        for i in range(len(timestamps) - 1)
                    ]
                    if intervals:
                        mean_interval = sum(intervals) / len(intervals)
                        if mean_interval > 0:
                            big_gaps = sum(
                                1
                                for iv in intervals
                                if iv > mean_interval * 5
                            )
                            if big_gaps >= 2 and len(timestamps) >= 20:
                                flags.append(
                                    {
                                        "type": "BIMODAL_ACTIVITY",
                                        "gap_count": big_gaps,
                                        "tx_count": len(timestamps),
                                        "severity": "MEDIUM",
                                        "risk_contribution": 8,
                                    }
                                )
        except Exception:
            pass

        return flags

    @staticmethod
    def calculate_dynamic_thresholds(
        token_age_hours: float,
        holder_count: int,
        market_cap_usd: float,
    ) -> Dict:
        """Adjust cluster thresholds based on token context.
        Younger tokens with fewer holders get stricter thresholds."""

        if token_age_hours < 1:
            age_factor = 0.70
        elif token_age_hours < 3:
            age_factor = 0.80
        elif token_age_hours < 8:
            age_factor = 0.90
        elif token_age_hours < 24:
            age_factor = 1.0
        else:
            age_factor = 1.10

        if holder_count < 30:
            holder_factor = 0.75
        elif holder_count < 100:
            holder_factor = 0.85
        elif holder_count < 500:
            holder_factor = 1.0
        else:
            holder_factor = 1.10

        if market_cap_usd < 30000:
            mc_factor = 0.75
        elif market_cap_usd < 100000:
            mc_factor = 0.85
        elif market_cap_usd < 500000:
            mc_factor = 1.0
        else:
            mc_factor = 1.05

        combined = max(0.50, min(1.30, age_factor * holder_factor * mc_factor))

        return {
            "single_cluster_block_pct": max(
                0.15, min(0.30, 0.25 * combined)
            ),
            "combined_cluster_block_pct": max(
                0.40, min(0.70, 0.50 * combined)
            ),
            "risk_score_block_threshold": max(
                60, min(85, int(70 * combined))
            ),
            "combined_multiplier": round(combined, 3),
            "age_factor": age_factor,
            "holder_factor": holder_factor,
            "mc_factor": mc_factor,
        }

    def score_cluster_risk(
        self,
        cluster_root: str,
        cluster_members: List[str],
        holder_amounts: Dict[str, float],
        total_supply: float,
        structure_flags: List[Dict],
        timing_flags: List[Dict],
        thresholds: Dict,
        has_sold: bool = False,
    ) -> Dict:
        """Composite risk score for a cluster (0-100).

        Replaces the binary sell/no-sell decision. A cluster can be blocked
        even without sells if structural + timing signals are strong enough.
        """
        amounts = [
            holder_amounts.get(m, 0)
            for m in cluster_members
            if holder_amounts.get(m, 0) > 0
        ]
        cluster_pct = sum(amounts) / total_supply if total_supply > 0 else 0

        score = 0
        reasons = []

        if cluster_pct >= 0.30:
            score += 45
            reasons.append(f"pct={cluster_pct:.1%}[extreme]")
        elif cluster_pct >= 0.20:
            score += 35
            reasons.append(f"pct={cluster_pct:.1%}[high]")
        elif cluster_pct >= 0.15:
            score += 25
            reasons.append(f"pct={cluster_pct:.1%}[elevated]")
        elif cluster_pct >= 0.10:
            score += 15
            reasons.append(f"pct={cluster_pct:.1%}[moderate]")
        elif cluster_pct >= 0.05:
            score += 5
            reasons.append(f"pct={cluster_pct:.1%}[low]")

        member_count = len(cluster_members)
        if member_count >= 10:
            score += 15
            reasons.append(f"size={member_count}")
        elif member_count >= 6:
            score += 10
            reasons.append(f"size={member_count}")
        elif member_count >= 3:
            score += 5
            reasons.append(f"size={member_count}")

        for flag in structure_flags:
            score += flag.get("risk_contribution", 0)
            reasons.append(flag["type"])

        for flag in timing_flags:
            score += flag.get("risk_contribution", 0)
            reasons.append(flag["type"])

        if has_sold:
            score += 30
            reasons.append("SELLS_DETECTED")

        score = min(100, score)

        block_threshold = thresholds.get("risk_score_block_threshold", 60)
        single_block_pct = thresholds.get("single_cluster_block_pct", 0.20)

        should_block = (
            score >= block_threshold
            or (has_sold and cluster_pct >= single_block_pct)
        )

        if score >= 80:
            confidence_penalty = 0.45
        elif score >= 60:
            confidence_penalty = 0.35
        elif score >= 45:
            confidence_penalty = 0.25
        elif score >= 30:
            confidence_penalty = 0.20
        elif score >= 15:
            confidence_penalty = 0.10
        else:
            confidence_penalty = 0.0

        block_reason = None
        if should_block:
            block_reason = (
                f"ADV_CLUSTER_RISK: score={score}/{block_threshold} "
                f"cluster={cluster_pct:.1%} members={member_count} "
                f"factors=[{', '.join(reasons)}]"
            )

        return {
            "risk_score": score,
            "block_threshold": block_threshold,
            "should_block": should_block,
            "confidence_penalty": confidence_penalty,
            "cluster_pct": cluster_pct,
            "member_count": member_count,
            "reasons": reasons,
            "block_reason": block_reason,
            "has_sold": has_sold,
        }

    async def enhance_cluster_analysis(
        self,
        token_address: str,
        holder_addresses: List[str],
        holder_amounts: Dict[str, float],
        total_supply: float,
        funding_sources_hop1: Dict[str, str],
        token_age_hours: float = 12.0,
        holder_count: int = 100,
        market_cap_usd: float = 200000.0,
    ) -> Dict:
        """Main entry point. Takes existing 1-hop data and enhances with
        multi-hop tracing, cluster merging, and structural analysis.

        Returns comprehensive analysis with merged clusters and risk scores.
        """
        result = {
            "enhanced": True,
            "hop2_traced": 0,
            "hop3_traced": 0,
            "merged_clusters": {},
            "cluster_risks": {},
            "structure_flags": [],
            "timing_flags": [],
            "thresholds": {},
            "highest_risk_score": 0,
            "should_block_any": False,
            "block_reason": None,
            "total_confidence_penalty": 0.0,
        }

        try:
            multi_hop = await self.trace_multi_hop(
                token_address, funding_sources_hop1, holder_addresses
            )
            result["hop2_traced"] = len(
                multi_hop.get("hop2_token", {})
            ) + len(multi_hop.get("hop2_sol", {}))
            result["hop3_traced"] = len(multi_hop.get("hop3_token", {}))

            logger.info(
                f"[ADV_CLUSTER] Multi-hop complete for {token_address[:8]}: "
                f"hop2={result['hop2_traced']}, hop3={result['hop3_traced']}"
            )

            merged = self.merge_clusters(
                holder_addresses, funding_sources_hop1, multi_hop
            )
            result["merged_clusters"] = merged

            if not merged:
                logger.info(
                    f"[ADV_CLUSTER] No merged clusters for {token_address[:8]}"
                )
                return result

            for root, members in merged.items():
                cluster_pct = (
                    sum(holder_amounts.get(m, 0) for m in members)
                    / total_supply
                    if total_supply > 0
                    else 0
                )
                logger.info(
                    f"[ADV_CLUSTER] Merged cluster: {len(members)} members, "
                    f"{cluster_pct:.1%} supply, root={root[:8]}"
                )

            structure_flags = self.analyze_graph_structure(
                merged,
                holder_amounts,
                total_supply,
                multi_hop.get("all_links", []),
            )
            result["structure_flags"] = structure_flags

            if structure_flags:
                logger.warning(
                    f"[ADV_CLUSTER] Structure flags for {token_address[:8]}: "
                    f"{[f['type'] for f in structure_flags]}"
                )

            raw_timing = multi_hop.get("timing_data", {})
            holder_timing = dict(raw_timing)
            for wallet, source in funding_sources_hop1.items():
                if source in raw_timing and wallet not in holder_timing:
                    holder_timing[wallet] = raw_timing[source]
            hop2_all = {}
            hop2_all.update(multi_hop.get("hop2_token", {}))
            hop2_all.update(multi_hop.get("hop2_sol", {}))
            for addr, parent in hop2_all.items():
                if addr in raw_timing:
                    for wallet, source in funding_sources_hop1.items():
                        if source == addr and wallet not in holder_timing:
                            holder_timing[wallet] = raw_timing[addr]

            timing_flags = await self.analyze_distribution_timing(
                token_address, holder_timing, merged
            )
            result["timing_flags"] = timing_flags

            if timing_flags:
                logger.warning(
                    f"[ADV_CLUSTER] Timing flags for {token_address[:8]}: "
                    f"{[f['type'] for f in timing_flags]}"
                )

            thresholds = self.calculate_dynamic_thresholds(
                token_age_hours, holder_count, market_cap_usd
            )
            result["thresholds"] = thresholds

            max_risk = 0
            max_penalty = 0.0

            for root, members in merged.items():
                my_structure = [
                    f
                    for f in structure_flags
                    if f.get("cluster_root") == root
                ]
                my_structure += [
                    f
                    for f in structure_flags
                    if f.get("type") == "HIGH_CENTRALITY_NODE"
                ]
                my_timing = [
                    f
                    for f in timing_flags
                    if f.get("cluster_root") == root
                ]

                risk = self.score_cluster_risk(
                    root,
                    members,
                    holder_amounts,
                    total_supply,
                    my_structure,
                    my_timing,
                    thresholds,
                    has_sold=False,
                )
                result["cluster_risks"][root] = risk

                if risk["risk_score"] > max_risk:
                    max_risk = risk["risk_score"]
                if risk["confidence_penalty"] > max_penalty:
                    max_penalty = risk["confidence_penalty"]
                if risk["should_block"]:
                    result["should_block_any"] = True
                    result["block_reason"] = risk["block_reason"]

            result["highest_risk_score"] = max_risk
            result["total_confidence_penalty"] = max_penalty

        except Exception as e:
            logger.error(
                f"[ADV_CLUSTER] Enhancement error for {token_address[:8]}: {e}"
            )
            result["error"] = str(e)

        return result
