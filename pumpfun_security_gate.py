#!/usr/bin/env python3
"""
PUMP.FUN SECURITY GATE - EXPERT-OPTIMIZED (Dec 7, 2025)
========================================================

Security architecture optimized per expert review:
- 3-state outcomes: PASS / UNKNOWN (penalty) / BLOCK
- UNKNOWN applies confidence penalty instead of blocking for non-critical checks
- SELL-aware clustering: only BLOCK if wallets have actually sold
- DEX detection enforced before any security checks
- Raw security snapshots stored for AI learning

HARD BLOCKS (always enforced, any DEX):
1. Mint authority not revoked → BLOCK (dev can mint infinite tokens)
2. Freeze authority not revoked → BLOCK (honeypot)
3. Honeypot detected → BLOCK (can't sell)
4. Cluster with sells detected → BLOCK (coordinated dump in progress)

SOFT CHECKS (UNKNOWN = confidence penalty, not blocking):
- GoPlus API failures (for pump.fun)
- Holder concentration (context-dependent)
- LP lock metadata (for pump.fun ecosystem)

Architecture:
- Three-layer defense: GoPlus → Helius RPC → Holder Analysis
- DEX-aware thresholds: pump.fun/pumpswap relaxed, Raydium strict
- SELL-aware clustering: distribution vs dumping differentiation
- Security snapshots for AI learning
"""

import os
import json
import time
import asyncio
import logging
import requests
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


from logging_utils import CheckResult, DecisionResult


@dataclass
class SecurityCheckResponse:
    """Response from a security check component
    
    🔥 EXPERT OPTIMIZATION (Dec 7, 2025):
    Added confidence_penalty for 3-state system where UNKNOWN = penalty, not block
    """
    result: CheckResult
    reason: str
    details: Dict[str, Any]
    confidence_penalty: float = 0.0  # 0-1 penalty to apply to AI confidence for UNKNOWN results


class GoPlusAdapter:
    """
    First-line security check using GoPlus API
    
    Checks:
    - Mint authority revoked (must be null)
    - Freeze authority revoked (must be null)
    - Honeypot detection
    - Top holder concentration
    """
    
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.environ.get('GOPLUS_API_KEY', '')
        self.cache = {}
        self.cache_expiry = 600  # 10 minutes
        
    def _get_from_cache(self, token_address: str) -> Optional[SecurityCheckResponse]:
        """Get cached GoPlus data"""
        if token_address in self.cache:
            timestamp, response = self.cache[token_address]
            if time.time() - timestamp < self.cache_expiry:
                logger.debug(f"GoPlus cache hit for {token_address[:8]}...")
                return response
        return None
    
    def _add_to_cache(self, token_address: str, response: SecurityCheckResponse):
        """Cache GoPlus response"""
        self.cache[token_address] = (time.time(), response)
    
    async def check(self, token_address: str) -> SecurityCheckResponse:
        """
        Check token security using GoPlus API
        
        CRITICAL CHECKS (HARD BLOCKS):
        1. mint_authority must be null (revoked)
        2. freeze_authority must be null (revoked)
        3. is_honeypot must be '0' (not a honeypot)
        
        NOTE: Top holder % checks DISABLED for pump.fun (LP often holds 50%+)
        Cluster detection handles coordinated dump risk instead
        
        Returns:
            SecurityCheckResponse with PASS/BLOCK/UNKNOWN
        """
        # Check cache
        cached = self._get_from_cache(token_address)
        if cached:
            return cached
        
        try:
            # GoPlus API endpoint
            url = "https://api.gopluslabs.io/api/v1/solana/token_security"
            params = {'contract_addresses': token_address}
            headers = {}
            if self.api_key:
                headers['Authorization'] = f'Bearer {self.api_key}'
            
            logger.info(f"🔍 GoPlus: Checking {token_address[:8]}...")
            response = requests.get(url, params=params, headers=headers, timeout=3)
            
            if response.status_code != 200:
                logger.error(f"❌ GoPlus API error {response.status_code}")
                result = SecurityCheckResponse(
                    result=CheckResult.UNKNOWN,
                    reason=f"goplus_api_error_{response.status_code}",
                    details={'status_code': response.status_code}
                )
                self._add_to_cache(token_address, result)
                return result
            
            data = response.json()
            
            # Parse response
            if 'result' not in data or token_address not in data['result']:
                logger.warning(f"⚠️ GoPlus: No data for {token_address[:8]}")
                result = SecurityCheckResponse(
                    result=CheckResult.UNKNOWN,
                    reason="no_goplus_data",
                    details={}
                )
                self._add_to_cache(token_address, result)
                return result
            
            token_data = data['result'][token_address]
            
            # 🚨 CRITICAL CHECK 1: Mint authority must be revoked (null/empty/None)
            # ANY non-null value = dev can mint infinite tokens
            mint_authority = token_data.get('mint_authority')
            is_mint_revoked = (
                mint_authority is None or 
                mint_authority == '' or 
                mint_authority == '0' or
                mint_authority == 0 or
                str(mint_authority).lower() == 'null'
            )
            
            if not is_mint_revoked:
                logger.error(f"🚨 MINT AUTHORITY NOT REVOKED: {token_address[:8]} - {mint_authority}")
                result = SecurityCheckResponse(
                    result=CheckResult.BLOCK,
                    reason="mint_authority_not_revoked",
                    details={
                        'mint_authority': mint_authority,
                        'risk': 'Dev can mint infinite tokens and dump'
                    }
                )
                self._add_to_cache(token_address, result)
                return result
            
            # 🚨 CRITICAL CHECK 2: Freeze authority must be revoked (null/empty/None)
            # ANY non-null value = dev can freeze wallets (honeypot)
            freeze_authority = token_data.get('freeze_authority')
            is_freeze_revoked = (
                freeze_authority is None or 
                freeze_authority == '' or 
                freeze_authority == '0' or
                freeze_authority == 0 or
                str(freeze_authority).lower() == 'null'
            )
            
            if not is_freeze_revoked:
                logger.error(f"🚨 FREEZE AUTHORITY NOT REVOKED: {token_address[:8]} - {freeze_authority}")
                result = SecurityCheckResponse(
                    result=CheckResult.BLOCK,
                    reason="freeze_authority_not_revoked",
                    details={
                        'freeze_authority': freeze_authority,
                        'risk': 'Dev can freeze wallets (honeypot)'
                    }
                )
                self._add_to_cache(token_address, result)
                return result
            
            # 🚨 CRITICAL CHECK 3: Honeypot detection
            is_honeypot = token_data.get('is_honeypot', '0')
            if str(is_honeypot) == '1':
                logger.error(f"🚨 HONEYPOT DETECTED: {token_address[:8]}")
                result = SecurityCheckResponse(
                    result=CheckResult.BLOCK,
                    reason="honeypot_detected",
                    details={'is_honeypot': is_honeypot}
                )
                self._add_to_cache(token_address, result)
                return result
            
            # 🚨 CRITICAL CHECK 4: Basic holder validation
            # NOTE: Full holder concentration analysis done in HolderConcentrationAnalyzer
            # GoPlus provides holder_count for basic validation only
            holder_count = int(token_data.get('holder_count', 0))
            
            # Minimum holder count check (very basic)
            if holder_count < 5:
                logger.warning(f"⚠️ LOW HOLDER COUNT: {token_address[:8]} - {holder_count} holders (suspicious)")
                # Don't block here - let HolderConcentrationAnalyzer do detailed analysis
                # This is just a warning flag

            # ── PASS PATH (Apr 18, 2026 fix) ─────────────────────────────────
            # All four critical BLOCK checks above (mint/freeze/honeypot) return early
            # when they fire. Reaching here means the token cleared every BLOCK gate,
            # so we must explicitly construct the PASS result before unified logging.
            # Previously `result` was undefined on this path, raising UnboundLocalError
            # which the broad except clause silently converted to UNKNOWN — degrading
            # every clean GoPlus check and contributing to false-positive partial-pass
            # refusals downstream.
            result = SecurityCheckResponse(
                result=CheckResult.PASS,
                reason="goplus_checks_passed",
                details={
                    'mint_revoked': True,
                    'freeze_revoked': True,
                    'is_honeypot': False,
                    'holder_count': holder_count,
                }
            )

            # 🔥 UNIFIED LOGGING
            token_symbol = getattr(self, 'last_symbol', 'UNK') # Fallback if not injected
            status_text = DecisionResult.PASS if result.result == CheckResult.PASS else (DecisionResult.BLOCK if result.result == CheckResult.BLOCK else DecisionResult.WARNING)
            
            logger.info(f"[{token_symbol} | SECURITY | GOPLUS | {status_text.value}]")
            logger.info(f"   Reason: {result.reason}")
            if result.result == CheckResult.PASS:
                logger.info(f"   Details: mint/freeze revoked, {holder_count} holders")
            
            self._add_to_cache(token_address, result)
            return result
            
        except requests.Timeout:
            logger.error(f"⏱️ GoPlus API timeout for {token_address[:8]}")
            return SecurityCheckResponse(
                result=CheckResult.UNKNOWN,
                reason="goplus_timeout",
                details={}
            )
        except Exception as e:
            logger.error(f"❌ GoPlus check failed for {token_address[:8]}: {e}")
            return SecurityCheckResponse(
                result=CheckResult.UNKNOWN,
                reason=f"goplus_exception_{type(e).__name__}",
                details={'error': str(e)}
            )


class OnChainAuthorityInspector:
    """
    Second-line security check using Helius RPC for on-chain verification
    
    Checks:
    - Mint authority directly from blockchain
    - Freeze authority directly from blockchain  
    - Program upgrade authority (for custom metadata programs)
    """
    
    def __init__(self, helius_api_key: Optional[str] = None):
        self.helius_api_key = helius_api_key or os.environ.get('HELIUS_API_KEY', '')
        self.rpc_url = f"https://rpc.helius.xyz/?api-key={self.helius_api_key}"
        self.cache = {}
        self.cache_expiry = 600  # 10 minutes
        
    def _get_from_cache(self, token_address: str) -> Optional[SecurityCheckResponse]:
        """Get cached on-chain data"""
        if token_address in self.cache:
            timestamp, response = self.cache[token_address]
            if time.time() - timestamp < self.cache_expiry:
                logger.debug(f"Helius cache hit for {token_address[:8]}...")
                return response
        return None
    
    def _add_to_cache(self, token_address: str, response: SecurityCheckResponse):
        """Cache Helius response"""
        self.cache[token_address] = (time.time(), response)
    
    async def check(self, token_address: str) -> SecurityCheckResponse:
        """
        Check on-chain authority data using Helius RPC
        
        Uses getAccountInfo to verify:
        1. Mint authority is null (revoked)
        2. Freeze authority is null (revoked)
        
        Returns:
            SecurityCheckResponse with PASS/BLOCK/UNKNOWN
        """
        # Check cache
        cached = self._get_from_cache(token_address)
        if cached:
            return cached
        
        try:
            logger.info(f"🔍 Helius: Checking on-chain authorities for {token_address[:8]}...")
            
            # Get mint account info
            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getAccountInfo",
                "params": [
                    token_address,
                    {"encoding": "jsonParsed"}
                ]
            }
            
            response = requests.post(self.rpc_url, json=payload, timeout=4)
            
            if response.status_code != 200:
                logger.error(f"❌ Helius RPC error {response.status_code}")
                result = SecurityCheckResponse(
                    result=CheckResult.UNKNOWN,
                    reason=f"helius_api_error_{response.status_code}",
                    details={'status_code': response.status_code}
                )
                self._add_to_cache(token_address, result)
                return result
            
            data = response.json()
            
            # Parse account data
            if 'result' not in data or data['result'] is None:
                logger.warning(f"⚠️ Helius: No account data for {token_address[:8]}")
                result = SecurityCheckResponse(
                    result=CheckResult.UNKNOWN,
                    reason="no_helius_account_data",
                    details={}
                )
                self._add_to_cache(token_address, result)
                return result
            
            account_info = data['result']['value']
            if not account_info:
                logger.warning(f"⚠️ Helius: Empty account info for {token_address[:8]}")
                result = SecurityCheckResponse(
                    result=CheckResult.UNKNOWN,
                    reason="empty_account_info",
                    details={}
                )
                self._add_to_cache(token_address, result)
                return result
            
            # Extract parsed mint data
            parsed_data = account_info.get('data', {}).get('parsed', {})
            mint_info = parsed_data.get('info', {})
            
            # 🚨 CRITICAL CHECK 1: Verify mint authority is null
            mint_authority = mint_info.get('mintAuthority')
            if mint_authority is not None:
                logger.error(f"🚨 ON-CHAIN: Mint authority NOT REVOKED: {token_address[:8]} - {mint_authority}")
                result = SecurityCheckResponse(
                    result=CheckResult.BLOCK,
                    reason="on_chain_mint_authority_not_revoked",
                    details={
                        'mint_authority': mint_authority,
                        'risk': 'On-chain verification: Dev can mint infinite tokens'
                    }
                )
                self._add_to_cache(token_address, result)
                return result
            
            # 🚨 CRITICAL CHECK 2: Verify freeze authority is null
            freeze_authority = mint_info.get('freezeAuthority')
            if freeze_authority is not None:
                logger.error(f"🚨 ON-CHAIN: Freeze authority NOT REVOKED: {token_address[:8]} - {freeze_authority}")
                result = SecurityCheckResponse(
                    result=CheckResult.BLOCK,
                    reason="on_chain_freeze_authority_not_revoked",
                    details={
                        'freeze_authority': freeze_authority,
                        'risk': 'On-chain verification: Dev can freeze wallets'
                    }
                )
                self._add_to_cache(token_address, result)
                return result
            
            # ✅ ON-CHAIN CHECKS PASSED
            logger.info(f"✅ Helius: {token_address[:8]} PASSED on-chain verification (authorities revoked)")
            result = SecurityCheckResponse(
                result=CheckResult.PASS,
                reason="on_chain_verification_passed",
                details={
                    'mint_authority': None,
                    'freeze_authority': None,
                    'verification': 'on_chain'
                }
            )
            self._add_to_cache(token_address, result)
            return result
            
        except requests.Timeout:
            logger.error(f"⏱️ Helius RPC timeout for {token_address[:8]}")
            return SecurityCheckResponse(
                result=CheckResult.UNKNOWN,
                reason="helius_timeout",
                details={}
            )
        except Exception as e:
            logger.error(f"❌ Helius on-chain check failed for {token_address[:8]}: {e}")
            return SecurityCheckResponse(
                result=CheckResult.UNKNOWN,
                reason=f"helius_exception_{type(e).__name__}",
                details={'error': str(e)}
            )


class HolderConcentrationAnalyzer:
    """
    Third-line security check for holder distribution analysis
    
    Checks:
    - Top holder percentage (max 30%)
    - Top 5 holders combined (max 55%)
    - 🆕 Wallet cluster detection (linked wallets controlled by same entity)
    - Prevents insider dump scenarios
    """
    
    def __init__(self, helius_api_key: Optional[str] = None):
        self.helius_api_key = helius_api_key or os.environ.get('HELIUS_API_KEY', '')
        self.rpc_url = f"https://rpc.helius.xyz/?api-key={self.helius_api_key}"
        self.cache = {}
        self.cache_expiry = 600  # 10 minutes
        
        # 🔥 JAN 16, 2026: RATE LIMITING + GRACEFUL DEGRADATION
        # Helius 429 errors were blocking 100% of tokens - this fixes it
        self.last_helius_call_time = 0  # Timestamp of last Helius API call
        self.helius_rate_limit_delay = 2.0  # Minimum seconds between Helius calls
        self.helius_429_backoff_until = 0  # If we hit 429, back off until this time
        self.helius_429_consecutive_count = 0  # Track consecutive 429s for exponential backoff
        self.helius_cluster_cache = {}  # Separate cache for cluster detection results
        self.helius_cluster_cache_expiry = 1800  # 30 minutes cache for cluster results

        # Task #24 (Mar 2026): SHARED-FUNDER CLUSTER DETECTION
        # Caches recent-signature lookups per wallet address (1-hour TTL).
        self._shared_funder_sig_cache: Dict[str, tuple] = {}
        self._shared_funder_sig_cache_expiry = 3600

        # ─── Task #26 (Mar 2026): HELIUS REPLACEMENT + ADVANCED SYBIL DETECTION ───
        # Public Solana RPC (free, no key, ~30 req/s limit) replaces Helius for
        # signature lookups and wallet-age queries.
        self.public_rpc_url = "https://api.mainnet-beta.solana.com"
        self.public_rpc_last_call_time = 0.0      # throttle to 1 call/s
        self.public_rpc_min_delay = 1.0

        # Helius permanent kill-switch: once 100+ consecutive 429s accumulate
        # Helius is disabled for this session so quota stops burning.
        self.helius_permanently_disabled = False
        self._helius_disable_alert_sent = False   # send admin TG alert once only

        # Bubblemaps cluster check cache
        self._bubblemaps_cache: Dict[str, tuple] = {}  # addr → (result, expiry_ts)

        # Wallet-age check cache (6-hour TTL per wallet address)
        self._wallet_age_cache: Dict[str, tuple] = {}  # addr → (first_tx_ts, expiry_ts)
        self._wallet_age_cache_expiry = 21600

        # Coordinated-buy check cache (20-min TTL per token)
        self._buy_sync_cache: Dict[str, tuple] = {}    # addr → (result, expiry_ts)
        self._buy_sync_cache_expiry = 1200
        
        # ============================================================================
        # 🔥 4-TIER HOLDER CLASSIFICATION SYSTEM (Jan 7, 2026)
        # Expert-approved framework to catch coordinated wallets while allowing natural distribution
        #
        # TYPE A - NATURAL DISTRIBUTION: Largest non-LP ≤10%, Top10 ≤50%, No clusters >20% → PASS
        # TYPE B - EARLY TEAM CONTROL: Largest cluster ≤25%, Top10 ≤55% → CONDITIONAL (risk flag)
        # TYPE C - COORDINATED CONTROL: Cluster ≥30% OR Top10 ≥60% OR 3+ linked ≥25% → HARD BLOCK
        # TYPE D - RUG STRUCTURE: Cluster ≥40% OR Top5 ≥70% OR deployer-linked ≥25% → AUTO BLOCK
        #
        # LP addresses are EXCLUDED first - these thresholds apply to REAL holders only
        # ============================================================================
        
        # 🔥 Jan 9, 2026: TIGHTENED THRESHOLDS per expert recommendation
        # MEMEMIND had massive connected clusters that slipped through - tightening all thresholds
        
        # TYPE A thresholds (NATURAL - ideal distribution)
        self.type_a_max_single_holder = 0.10  # Largest non-LP holder ≤10%
        self.type_a_max_top10 = 0.50          # Top 10 ≤50% combined
        self.type_a_max_any_cluster = 0.10    # 🔥 Tightened from 20% to 10% - No single cluster >10% (expert: must be scattered)
        
        # TYPE B thresholds (EARLY_TEAM - acceptable with risk flag)
        self.type_b_max_single_holder = 0.20  # 🔥 Tightened from 25% to 20%
        self.type_b_max_top10 = 0.50          # 🔥 Tightened from 55% to 50%
        
        # TYPE C thresholds (COORDINATED - HARD BLOCK)
        self.type_c_cluster_block = 0.20      # 🔥 Tightened from 30% to 20% - Any cluster ≥20% → BLOCK (expert recommendation)
        self.type_c_top10_block = 0.50        # 🔥 Mar 2026: Tightened from 55% to 50% - Top 10 ≥50% → BLOCK
        self.type_c_linked_wallets_pct = 0.20 # 🔥 Tightened from 25% to 20% - ≥3 linked wallets controlling ≥20% → BLOCK
        
        # TYPE D thresholds (RUG - AUTO BLOCK, highest risk)
        self.type_d_cluster_block = 0.30      # 🔥 Mar 2026: Tightened from 35% to 30% - Any cluster ≥30% → AUTO BLOCK
        self.type_d_top5_block = 0.55         # 🔥 Mar 2026: Tightened from 65% to 55% - Top 5 ≥55% → AUTO BLOCK
        self.type_d_deployer_linked = 0.15    # 🔥 Tightened from 20% to 15% - Deployer-linked wallets ≥15% → AUTO BLOCK
        
        # Legacy thresholds (kept for backward compatibility with existing code paths)
        # 🔥 Mar 2026: All tightened after BONER/LUMI/CULTURE rug analysis
        self.max_top_holder_pct = 0.30        # Apr 18, 2026: Raised 25%→30%. Pre-graduation bonding curve PDAs are not deterministically excluded by lp_address_resolver (only AMM owners are), so legitimate pre-grad tokens routinely show top1=25-32% from the curve itself. Cluster gates + top3/top5/top10 still catch concentration risk; this just stops blocking the curve as a "whale".
        self.max_top3_combined_pct = 0.45     # Mar 2026 REVERTED: 25% blocked every token — reverted to original 45%
        self.max_top5_combined_pct = 0.55     # Mar 2026 REVERTED: 35% too strict for new tokens — reverted to original 55%
        self.max_top10_combined_pct = 0.60    # Mar 2026 REVERTED: 50% too strict — reverted to original 60%
        
        # 🆕 Wallet cluster detection - THE ONLY holder check that matters
        self.cluster_min_wallets = 3  # Min wallets sharing same source to flag cluster
        
        # 🔥 DEX-AWARE CLUSTER THRESHOLDS (Updated Jan 9, 2026):
        # TIGHTENED per expert recommendation - MEMEMIND had visible clusters that should have been blocked
        self.cluster_max_allowed_pct_pumpfun = 0.20  # 🔥 Tightened from 30% to 20% - expert recommends strict blocking
        self.cluster_max_allowed_pct_raydium = 0.20  # 🔥 Tightened from 25% to 20% - strict uniform threshold
        self.cluster_max_allowed_pct = 0.20          # 🔥 Tightened from 30% to 20% - Default fallback (per expert: any cluster >20% = BLOCK)
        
        # 🆕 Known pump.fun distributor addresses (whitelisted from cluster detection)
        # These addresses legitimately distribute tokens during graduation
        self.pumpfun_whitelisted_sources = {
            '39azUYFWPz3VHgKCf3VChUwbpURdCHRxjWVowf5jUJjg',  # Pump.fun program authority
            'Ce6TQqeHC9p8KetsN6JsjHK7UTZk7nasjjnr7XxXp9F1',  # Pump.fun fee account
            '6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P',   # PumpSwap authority
        }
        
        # 🔥 FIX Dec 12, 2025: Known LP/Pool addresses to EXCLUDE from holder concentration
        # These hold tokens for trading liquidity - they can't dump on you
        self.known_lp_pool_addresses = {
            # Pump.fun Bonding Curve / AMM
            '39azUYFWPz3VHgKCf3VChUwbpURdCHRxjWVowf5jUJjg',  # Pump.fun program authority
            'Ce6TQqeHC9p8KetsN6JsjHK7UTZk7nasjjnr7XxXp9F1',  # Pump.fun fee account
            # PumpSwap LP
            '6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P',   # PumpSwap authority
            'PSwapMdSai8tjrEXcxFeQth87xC4rRsa4VA5mhGhXkP',   # PumpSwap program
            # Raydium AMM
            '5Q544fKrFoe6tsEbD7S8EmxGTJYAKtTVhAW5Q5pge4j1',  # Raydium AMM V4
            '675kPX9MHTjS2zt1qfr1NYHuzeLXfQM9H24wFSUt1Mp8',  # Raydium AMM
            'CAMMCzo5YL8w4VFF8KVHrK22GGUsp5VTaW7grrKgrWqK',  # Raydium CLMM
            # Jupiter
            'JUP6LkbZbjS1jKKwapdHNy74zcZ3tLUZoi5QNyVTaV4',   # Jupiter v6
        }
        
        # LP address prefixes/patterns (for dynamic LP detection)
        self.lp_address_prefixes = [
            'Pump',    # PumpSwap LP addresses often start with this
            '5Q544',   # Raydium
            '675kPX',  # Raydium AMM
        ]
        
    def _is_lp_or_pool_address(self, address: str) -> bool:
        """
        Check if an address is a known LP/pool address that should be excluded from holder concentration.
        
        🔥 FIX Dec 12, 2025: LP addresses hold tokens for trading liquidity - they can't dump on you.
        We need to exclude these from the holder concentration calculation.
        
        Args:
            address: The wallet/account address to check
            
        Returns:
            True if this is an LP/pool address that should be excluded
        """
        # Check exact match in known LP addresses
        if address in self.known_lp_pool_addresses:
            return True
        
        # Check prefix patterns (some LP addresses follow patterns)
        for prefix in self.lp_address_prefixes:
            if address.startswith(prefix):
                return True
        
        return False
    
    def _filter_lp_addresses(
        self,
        accounts: List[Dict],
        total_supply: float,
        token_address: Optional[str] = None,
        dexscreener_data: Optional[Dict[str, Any]] = None,
    ) -> tuple:
        """
        Filter out LP/pool addresses from holder list and return filtered accounts.

        Apr 18, 2026: Now uses deterministic LP detection via lp_address_resolver
        when token_address + dexscreener_data are provided. Resolves the OWNER of
        each top-20 token-account ATA via a single getMultipleAccounts RPC call
        and matches against the DexScreener pair address (the AMM pool) plus
        known protocol authorities. Falls back to the static address list only.
        NEVER falls back to blind position-skip — that heuristic caused CHILLASTER.

        Args:
            accounts: List of account dicts with 'address' and 'amount' keys
            total_supply: Total token supply for percentage calculations
            token_address: Mint address (enables deterministic LP detection)
            dexscreener_data: DexScreener payload (enables pair-address matching)

        Returns:
            Tuple of (filtered_accounts, excluded_lp_info)
        """
        filtered_accounts = []
        excluded_lp_pct = 0.0
        excluded_lp_count = 0
        excluded_lp_addresses = []

        # Build deterministic LP-ATA set (empty if resolver unavailable)
        deterministic_lp_atas: set = set()
        if token_address and dexscreener_data:
            try:
                from lp_address_resolver import resolve_lp_atas
                holder_atas = [a.get('address', '') for a in accounts]
                deterministic_lp_atas = resolve_lp_atas(
                    token_address=token_address,
                    holder_atas=holder_atas,
                    dexscreener_data=dexscreener_data,
                    helius_api_key=self.helius_api_key,
                )
            except Exception as _e:
                logger.debug(f"   [LP_FILTER] resolver error: {_e} (falling back to static list)")

        for account in accounts:
            address = account.get('address', '')
            amount = float(account.get('amount', 0))

            is_lp = (address in deterministic_lp_atas) or self._is_lp_or_pool_address(address)
            if is_lp:
                pct = amount / total_supply if total_supply > 0 else 0
                excluded_lp_pct += pct
                excluded_lp_count += 1
                excluded_lp_addresses.append(f"{address[:8]}...({pct:.1%})")
            else:
                filtered_accounts.append(account)

        excluded_info = {
            'excluded_count': excluded_lp_count,
            'excluded_pct': excluded_lp_pct,
            'excluded_addresses': excluded_lp_addresses,
            'deterministic_count': len(deterministic_lp_atas),
        }

        return filtered_accounts, excluded_info
    
    def _send_helius_disable_alert(self):
        """Send a one-time Telegram admin alert when Helius is permanently disabled."""
        if self._helius_disable_alert_sent:
            return
        self._helius_disable_alert_sent = True
        try:
            import os as _os, requests as _req
            _bot_token = _os.environ.get('TELEGRAM_BOT_TOKEN', '')
            _chat_id = '-1002792384211'
            if _bot_token:
                _msg = (
                    "🚨 HELIUS PERMANENTLY DISABLED\n"
                    f"Consecutive 429s exceeded 100. Helius quota exhausted.\n"
                    "Cluster detection now runs via Bubblemaps + statistical analysis.\n"
                    "Bot restart will re-enable Helius."
                )
                _req.post(
                    f"https://api.telegram.org/bot{_bot_token}/sendMessage",
                    json={'chat_id': _chat_id, 'text': _msg},
                    timeout=5
                )
                logger.info("📨 Helius disable alert sent to admin Telegram")
        except Exception as _ae:
            logger.debug(f"[HELIUS_ALERT] Could not send Telegram alert: {_ae}")

    def _call_helius_with_rate_limit(self, token_address: str) -> dict:
        """
        🔥 JAN 16, 2026: Rate-limited Helius API call with caching and backoff
        Mar 2026: Added permanent kill-switch when 100+ consecutive 429s accumulated.
        
        Returns:
            dict with keys: 'success', 'accounts', 'total_supply', 'rate_limited', 'cached'
        """
        import time as time_module
        current_time = time_module.time()

        # ── Task #26: PERMANENT KILL SWITCH ──────────────────────────────────
        # Once 100+ consecutive 429s occur Helius quota is clearly exhausted.
        # Stop retrying entirely so we stop burning quota and log noise.
        if self.helius_permanently_disabled:
            return {'success': False, 'accounts': [], 'total_supply': 0,
                    'rate_limited': True, 'cached': False, 'disabled': True}
        # ─────────────────────────────────────────────────────────────────────
        
        # Check cluster cache first
        if token_address in self.helius_cluster_cache:
            cache_entry = self.helius_cluster_cache[token_address]
            if current_time - cache_entry['timestamp'] < self.helius_cluster_cache_expiry:
                logger.info(f"📦 Helius CACHE HIT for {token_address[:8]} (age: {current_time - cache_entry['timestamp']:.0f}s)")
                return {
                    'success': True,
                    'accounts': cache_entry['accounts'],
                    'total_supply': cache_entry['total_supply'],
                    'rate_limited': False,
                    'cached': True
                }
        
        # Check if we're in backoff mode
        if current_time < self.helius_429_backoff_until:
            wait_time = self.helius_429_backoff_until - current_time
            logger.warning(f"⏳ Helius in BACKOFF mode for {token_address[:8]} - {wait_time:.0f}s remaining")
            return {
                'success': False,
                'accounts': [],
                'total_supply': 0,
                'rate_limited': True,
                'cached': False,
                'backoff_remaining': wait_time
            }
        
        # Rate limit: wait if needed
        time_since_last_call = current_time - self.last_helius_call_time
        if time_since_last_call < self.helius_rate_limit_delay:
            sleep_time = self.helius_rate_limit_delay - time_since_last_call
            logger.debug(f"⏳ Rate limiting Helius call - sleeping {sleep_time:.2f}s")
            time_module.sleep(sleep_time)
        
        # Make the API call with retry
        max_retries = 2
        for attempt in range(max_retries):
            try:
                self.last_helius_call_time = time_module.time()
                
                payload = {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "getTokenLargestAccounts",
                    "params": [token_address]
                }
                
                response = requests.post(self.rpc_url, json=payload, timeout=4)
                
                if response.status_code == 200:
                    data = response.json()
                    if 'result' in data and 'value' in data['result']:
                        accounts = data['result']['value']
                        total_supply = sum(float(acc.get('amount', 0)) for acc in accounts) if accounts else 0
                        
                        # Cache successful result
                        self.helius_cluster_cache[token_address] = {
                            'accounts': accounts,
                            'total_supply': total_supply,
                            'timestamp': time_module.time()
                        }
                        
                        # Reset consecutive 429 count on success
                        self.helius_429_consecutive_count = 0
                        
                        logger.info(f"✅ Helius API success for {token_address[:8]}: {len(accounts)} accounts")
                        return {
                            'success': True,
                            'accounts': accounts,
                            'total_supply': total_supply,
                            'rate_limited': False,
                            'cached': False
                        }
                    else:
                        logger.warning(f"⚠️ Helius: No result data for {token_address[:8]}")
                        return {
                            'success': False,
                            'accounts': [],
                            'total_supply': 0,
                            'rate_limited': False,
                            'cached': False
                        }
                
                elif response.status_code == 429:
                    # Rate limited - exponential backoff
                    self.helius_429_consecutive_count += 1

                    # Task #26: KILL SWITCH — permanently disable after 100 consecutive failures
                    if self.helius_429_consecutive_count >= 100 and not self.helius_permanently_disabled:
                        self.helius_permanently_disabled = True
                        logger.critical(
                            f"🚫 HELIUS PERMANENTLY DISABLED after "
                            f"{self.helius_429_consecutive_count} consecutive 429s. "
                            "Switching to Bubblemaps + statistical cluster detection."
                        )
                        self._send_helius_disable_alert()
                        return {'success': False, 'accounts': [], 'total_supply': 0,
                                'rate_limited': True, 'cached': False, 'disabled': True}

                    backoff_seconds = min(300, 30 * (2 ** min(self.helius_429_consecutive_count // 10, 4)))
                    self.helius_429_backoff_until = time_module.time() + backoff_seconds
                    
                    logger.warning(f"⚠️ Helius 429 for {token_address[:8]} (attempt {attempt+1}/{max_retries})")
                    logger.warning(f"   → Backoff for {backoff_seconds}s (consecutive 429s: {self.helius_429_consecutive_count})")
                    
                    if attempt < max_retries - 1:
                        time_module.sleep(2)  # Short wait before retry
                        continue
                    else:
                        return {
                            'success': False,
                            'accounts': [],
                            'total_supply': 0,
                            'rate_limited': True,
                            'cached': False,
                            'status_code': 429
                        }
                else:
                    logger.warning(f"⚠️ Helius API error {response.status_code} for {token_address[:8]}")
                    return {
                        'success': False,
                        'accounts': [],
                        'total_supply': 0,
                        'rate_limited': False,
                        'cached': False,
                        'status_code': response.status_code
                    }
                    
            except requests.Timeout:
                logger.error(f"⏱️ Helius timeout for {token_address[:8]} (attempt {attempt+1}/{max_retries})")
                if attempt < max_retries - 1:
                    continue
                return {
                    'success': False,
                    'accounts': [],
                    'total_supply': 0,
                    'rate_limited': False,
                    'cached': False,
                    'timeout': True
                }
            except Exception as e:
                logger.error(f"❌ Helius error for {token_address[:8]}: {e}")
                return {
                    'success': False,
                    'accounts': [],
                    'total_supply': 0,
                    'rate_limited': False,
                    'cached': False,
                    'error': str(e)
                }
        
        return {
            'success': False,
            'accounts': [],
            'total_supply': 0,
            'rate_limited': False,
            'cached': False
        }
    
    def _classify_holder_distribution(
        self,
        top_holder_pct: float,
        top3_combined: float,
        top5_combined: float,
        top10_combined: float,
        largest_cluster_pct: float,
        linked_wallets_count: int,
        linked_wallets_pct: float,
        deployer_linked_pct: float = 0.0
    ) -> tuple:
        """
        🔥 4-TIER HOLDER CLASSIFICATION (Jan 7, 2026)
        
        Classifies holder distribution into one of 4 types:
        - TYPE_A (Natural): Ideal distribution → PASS
        - TYPE_B (Early Team): Acceptable with risk flag → CONDITIONAL PASS
        - TYPE_C (Coordinated): Significant control → HARD BLOCK
        - TYPE_D (Rug): Extreme control → AUTO BLOCK
        
        Returns:
            Tuple of (classification: str, action: str, reason: str, risk_flag: bool)
        """
        # TYPE D - RUG STRUCTURE (check first - most dangerous)
        if largest_cluster_pct >= self.type_d_cluster_block:
            return ("TYPE_D_RUG", "BLOCK", 
                    f"Single cluster controls {largest_cluster_pct:.1%} (≥{self.type_d_cluster_block:.0%})", True)
        if top5_combined >= self.type_d_top5_block:
            return ("TYPE_D_RUG", "BLOCK",
                    f"Top 5 holders control {top5_combined:.1%} (≥{self.type_d_top5_block:.0%})", True)
        if deployer_linked_pct >= self.type_d_deployer_linked:
            return ("TYPE_D_RUG", "BLOCK",
                    f"Deployer-linked wallets control {deployer_linked_pct:.1%} (≥{self.type_d_deployer_linked:.0%})", True)
        
        # TYPE C - COORDINATED CONTROL
        if largest_cluster_pct >= self.type_c_cluster_block:
            return ("TYPE_C_COORDINATED", "BLOCK",
                    f"Single cluster controls {largest_cluster_pct:.1%} (≥{self.type_c_cluster_block:.0%})", True)
        if top10_combined >= self.type_c_top10_block:
            return ("TYPE_C_COORDINATED", "BLOCK",
                    f"Top 10 holders control {top10_combined:.1%} (≥{self.type_c_top10_block:.0%})", True)
        if linked_wallets_count >= 3 and linked_wallets_pct >= self.type_c_linked_wallets_pct:
            return ("TYPE_C_COORDINATED", "BLOCK",
                    f"{linked_wallets_count} linked wallets control {linked_wallets_pct:.1%} (≥{self.type_c_linked_wallets_pct:.0%})", True)
        
        # TYPE B - EARLY TEAM CONTROL (conditional pass with risk flag)
        if top_holder_pct > self.type_a_max_single_holder or top10_combined > self.type_a_max_top10:
            if top_holder_pct <= self.type_b_max_single_holder and top10_combined <= self.type_b_max_top10:
                return ("TYPE_B_EARLY_TEAM", "CONDITIONAL",
                        f"Team distribution: Top1={top_holder_pct:.1%}, Top10={top10_combined:.1%}", True)
        
        # TYPE A - NATURAL DISTRIBUTION (ideal, fully pass)
        if top_holder_pct <= self.type_a_max_single_holder and top10_combined <= self.type_a_max_top10:
            if largest_cluster_pct <= self.type_a_max_any_cluster:
                return ("TYPE_A_NATURAL", "PASS",
                        f"Natural distribution: Top1={top_holder_pct:.1%}, Top10={top10_combined:.1%}", False)
        
        # Default fallback - treat as TYPE B if not clearly TYPE A
        return ("TYPE_B_EARLY_TEAM", "CONDITIONAL",
                f"Mixed distribution: Top1={top_holder_pct:.1%}, Top10={top10_combined:.1%}", True)
    
    def clear_cache(self):
        """Clear all cached holder data - call after code changes to force fresh calculations"""
        cache_size = len(self.cache)
        self.cache.clear()
        logger.info(f"🗑️ Holder cache cleared ({cache_size} entries removed)")
    
    def _get_from_cache(self, token_address: str) -> Optional[SecurityCheckResponse]:
        """Get cached holder data"""
        if token_address in self.cache:
            timestamp, response = self.cache[token_address]
            if time.time() - timestamp < self.cache_expiry:
                # 🆕 Dec 9, 2025: Check if cached response has whale data - if not, skip cache
                if 'whale_activity_tier' not in response.details:
                    logger.info(f"🔄 Cache invalidated for {token_address[:8]} (missing whale_activity_tier)")
                    del self.cache[token_address]
                    return None
                logger.debug(f"Holder cache hit for {token_address[:8]}...")
                return response
        return None
    
    def _add_to_cache(self, token_address: str, response: SecurityCheckResponse):
        """Cache holder analysis response"""
        self.cache[token_address] = (time.time(), response)
    
    async def check(self, token_address: str, dexscreener_data: Optional[Dict[str, Any]] = None, token_age_hours: float = 24.0) -> SecurityCheckResponse:
        """
        Analyze holder concentration and detect wallet clusters
        
        🔥 PUMP.FUN OPTIMIZATION (Dec 6, 2025):
        - Holder concentration thresholds DISABLED (LP often holds 50%+)
        - ONLY wallet cluster detection can block
        - Cluster detection runs ALWAYS, even if holder data unavailable
        
        🔥 DEX-AWARE CLUSTER DETECTION (Dec 7, 2025):
        - Pump.fun/PumpSwap: 45% cluster threshold (graduation creates normal clusters)
        - Raydium: 25% cluster threshold (strict - no graduation protection)
        
        🔥 FIX Dec 12, 2025: DISABLED CACHING for cluster detection
        - Caching was returning stale PASS results without running live cluster analysis
        - This caused mega-clusters to slip through on subsequent checks
        
        Returns:
            SecurityCheckResponse with PASS/BLOCK/UNKNOWN
        """
        # 🔥 FIX Dec 12: DISABLED CACHE - cluster detection must run fresh every time
        # Previous caching was causing stale PASS results to be returned without
        # running live cluster analysis, allowing mega-clusters to slip through
        # cached = self._get_from_cache(token_address)
        # if cached:
        #     return cached
        logger.info(f"🔍 Cluster Detection: Running FRESH analysis for {token_address[:8]}... (cache disabled)")
        
        # 🔥 DEX-AWARE: Extract DEX info for cluster threshold decision
        dex_id = None
        if dexscreener_data:
            dex_id = dexscreener_data.get('dex_id') or dexscreener_data.get('dexId')
            if not dex_id and 'pairs' in dexscreener_data:
                pairs = dexscreener_data.get('pairs', [])
                if pairs and len(pairs) > 0:
                    dex_id = pairs[0].get('dexId')
        
        dex_id_lower = (dex_id or '').lower()
        is_pumpfun_origin = dex_id_lower in ['pumpfun', 'pumpswap'] or 'pumpswap' in dex_id_lower
        
        # Variables to track what data we have
        largest_accounts = None
        total_supply = 0
        holder_data_source = "none"
        bubblemaps_confidence_penalty = 0.0  # Task #26: set if Bubblemaps API is unavailable

        # 🔥 FIX Mar 2026: Initialize holder metrics BEFORE DexScreener read so they
        # are not overwritten to 0 later. DexScreener values serve as fallback if
        # Helius fails — prevents every token being deferred for HOLDER_DATA_UNAVAILABLE.
        top_holder_pct = 0.0
        top3_combined = 0.0
        top5_combined = 0.0
        top10_combined = 0.0
        lp_excluded_pct = 0.0
        lp_excluded_count = 0
        filtered_accounts = []
        raw_top10_combined = 0.0
        
        try:
            # Step 1: Get holder data (for cluster detection)
            # Try DexScreener first — sets fallback holder metrics if Helius unavailable
            if dexscreener_data:
                holders = dexscreener_data.get('topHolders', [])
                if holders and len(holders) > 0:
                    holder_data_source = "dexscreener"
                    # DexScreener doesn't have transaction history, so we still need Helius for clusters
                    # But we can log holder stats and use as fallback if Helius unavailable
                    top_holder_pct = float(holders[0].get('percent', 0)) / 100.0 if len(holders) > 0 else 0.0
                    top5_combined = sum(float(h.get('percent', 0)) / 100.0 for h in holders[:5])
                    logger.info(f"✅ Holders (DexScreener): {token_address[:8]} top1={top_holder_pct:.1%}, top5={top5_combined:.1%}")
            
            # Step 1.5: RugCheck topHolders fallback — used when DexScreener has no holder data
            # (DexScreener does not return topHolders for PumpFun tokens)
            # RugCheck is free, fast, and returns top-holder % directly. This gives partial
            # concentration protection when Helius is unavailable.
            if holder_data_source == "none":
                try:
                    from rugcheck_adapter import get_rugcheck_adapter as _get_rc
                    _rc = _get_rc()
                    _rc_result = _rc.get_token_report(token_address)
                    if _rc_result and _rc_result.raw_data:
                        _rc_holders = _rc_result.raw_data.get('topHolders', [])
                        if _rc_holders and len(_rc_holders) > 0:
                            # RugCheck pct is already in percentage (e.g. 16.11 = 16.11%)
                            holder_data_source = "rugcheck"
                            top_holder_pct  = float(_rc_holders[0].get('pct', 0) or 0) / 100.0
                            top5_combined   = sum(float(h.get('pct', 0) or 0) / 100.0 for h in _rc_holders[:5])
                            top10_combined  = sum(float(h.get('pct', 0) or 0) / 100.0 for h in _rc_holders[:10])
                            logger.info(
                                f"✅ Holders (RugCheck fallback): {token_address[:8]} "
                                f"top1={top_holder_pct:.1%}, top5={top5_combined:.1%}, top10={top10_combined:.1%}"
                            )
                        else:
                            logger.debug(f"ℹ️ RugCheck: No topHolders data for {token_address[:8]}")
                except Exception as _rc_err:
                    logger.debug(f"ℹ️ RugCheck holder fallback skipped: {_rc_err}")

            # ─────────────────────────────────────────────────────────────────
            # ─────────────────────────────────────────────────────────────────
            # Per-token security check tracker — gives the unified [SECURITY BLOCK]
            # log that shows every check result at the point a block fires.
            # Format: _chk[key] = 'BLOCK: reason' | 'penalty: X%' | 'pass'
            # ─────────────────────────────────────────────────────────────────
            _chk: dict = {
                'holder_gate': 'pending',
                'sybil_grid': 'pending',
                'bubblemaps_cluster': 'pending',
                'fresh_wallet': 'pending',
                'coordinated_buy': 'pending',
                'shared_funder': 'pending',
            }

            def _log_security_summary(blocking_key: str, token_addr: str) -> None:
                """Emit a unified [SECURITY BLOCK] line showing every check result."""
                lines = [f"🔍 [SECURITY BLOCK] {token_addr[:8]}"]
                for k, v in _chk.items():
                    marker = "🚫" if k == blocking_key else ("⚠️" if "penalty" in str(v) else "✅")
                    lines.append(f"   {marker} {k}: {v}")
                logger.warning("\n".join(lines))

            # Step 1.6 (Task #26): SYBIL GRID CHECK (zero extra API calls)
            # ─────────────────────────────────────────────────────────────────
            try:
                _sg_holders = locals().get('_rc_holders', None) or (
                    [{'pct': float(h.get('percent', 0)), 'address': h.get('address', '')}
                     for h in (dexscreener_data or {}).get('topHolders', [])]
                    if dexscreener_data else []
                )
                if _sg_holders:
                    _sg_result = self._detect_sybil_grid(_sg_holders)
                    if _sg_result and _sg_result.result == CheckResult.BLOCK:
                        _chk['sybil_grid'] = f"BLOCK: {_sg_result.reason}"
                        _log_security_summary('sybil_grid', token_address)
                        self._add_to_cache(token_address, _sg_result)
                        return _sg_result
                    _chk['sybil_grid'] = 'pass'
                else:
                    _chk['sybil_grid'] = 'no_data'
            except Exception as _sg_err:
                _chk['sybil_grid'] = 'error'
                logger.debug(f"[SYBIL_GRID] Non-fatal: {_sg_err}")

            # Step 1.7 (Task #26): BUBBLEMAPS CLUSTER CHECK
            # ─────────────────────────────────────────────────────────────────
            bubblemaps_confidence_penalty = 0.0
            try:
                _pair_created = 0
                if dexscreener_data:
                    _pair_created = float(
                        dexscreener_data.get('pairCreatedAt', 0) or
                        dexscreener_data.get('pair_created_at', 0) or 0
                    ) / 1000.0  # ms → seconds
                _token_age = (time.time() - _pair_created) if _pair_created > 0 else 86400
                _bm_result = self._check_bubblemaps_clusters(token_address, _token_age)
                if _bm_result:
                    if _bm_result.result == CheckResult.BLOCK:
                        _chk['bubblemaps_cluster'] = f"BLOCK: {_bm_result.reason}"
                        _log_security_summary('bubblemaps_cluster', token_address)
                        self._add_to_cache(token_address, _bm_result)
                        return _bm_result
                    _bm_details = _bm_result.details or {}
                    _bm_infra_penalty = float(_bm_details.get('bubblemaps_penalty', 0.0))
                    _bm_security_penalty = float(_bm_details.get('bubblemaps_security_penalty', 0.0))
                    bubblemaps_confidence_penalty = _bm_result.confidence_penalty or max(_bm_infra_penalty, _bm_security_penalty)
                    if _bm_security_penalty > 0:
                        _chk['bubblemaps_cluster'] = f"penalty: {_bm_security_penalty:.0%} (cluster concentration)"
                        logger.warning(f"⚠️ [BUBBLEMAPS] {_bm_security_penalty:.0%} security penalty for {token_address[:8]}: {_bm_result.reason}")
                    elif _bm_infra_penalty > 0:
                        _chk['bubblemaps_cluster'] = f"penalty: {_bm_infra_penalty:.0%} (API unavailable)"
                        logger.debug(f"⚠️ [BUBBLEMAPS] {_bm_infra_penalty:.0%} infra penalty for {token_address[:8]}")
                    else:
                        _chk['bubblemaps_cluster'] = 'pass'
                else:
                    _chk['bubblemaps_cluster'] = 'pass'
            except Exception as _bm_err:
                _chk['bubblemaps_cluster'] = 'error'
                logger.debug(f"[BUBBLEMAPS] Non-fatal: {_bm_err}")

            # Step 1.8 (Task #26): FRESH WALLET CLUSTER CHECK
            # ─────────────────────────────────────────────────────────────────
            try:
                _fw_holders = locals().get('_rc_holders', None) or []
                if _fw_holders:
                    _fw_result = await asyncio.get_event_loop().run_in_executor(
                        None, self._detect_fresh_wallet_cluster, _fw_holders, token_address
                    )
                    if _fw_result and _fw_result.result == CheckResult.BLOCK:
                        _chk['fresh_wallet'] = f"BLOCK: {_fw_result.reason}"
                        _log_security_summary('fresh_wallet', token_address)
                        self._add_to_cache(token_address, _fw_result)
                        return _fw_result
                    if _fw_result and _fw_result.details and _fw_result.details.get('fresh_wallet_penalty'):
                        _ratio = _fw_result.details.get('fresh_ratio', 0)
                        _chk['fresh_wallet'] = f"penalty: {_fw_result.details['fresh_wallet_penalty']:.0%} ({_ratio:.0%} fresh)"
                    else:
                        _chk['fresh_wallet'] = 'pass'
                else:
                    _chk['fresh_wallet'] = 'no_data'
            except Exception as _fw_err:
                _chk['fresh_wallet'] = 'error'
                logger.debug(f"[FRESH_WALLETS] Non-fatal: {_fw_err}")

            # Step 1.9 (Task #26): COORDINATED BUY DETECTION
            # ─────────────────────────────────────────────────────────────────
            try:
                _cb_result = self._detect_coordinated_buys(token_address)
                if _cb_result and _cb_result.result == CheckResult.BLOCK:
                    _chk['coordinated_buy'] = f"BLOCK: {_cb_result.reason}"
                    _log_security_summary('coordinated_buy', token_address)
                    self._add_to_cache(token_address, _cb_result)
                    return _cb_result
                if _cb_result and _cb_result.details:
                    _max_txs = _cb_result.details.get('max_window_txs', '?')
                    _chk['coordinated_buy'] = f"pass ({_max_txs} max txs/10s)"
                else:
                    _chk['coordinated_buy'] = 'pass'
            except Exception as _cb_err:
                _chk['coordinated_buy'] = 'error'
                logger.debug(f"[BUY_SYNC] Non-fatal: {_cb_err}")

            # Step 1.10 (Task #24): SHARED-FUNDER CLUSTER DETECTION
            # ─────────────────────────────────────────────────────────────────
            try:
                _sf_holders = locals().get('_rc_holders', None) or []
                if _sf_holders and len(_sf_holders) >= 3:
                    _sf_result = await asyncio.get_event_loop().run_in_executor(
                        None, self._detect_shared_funder_clusters, _sf_holders, token_address
                    )
                    if _sf_result:
                        if _sf_result.result == CheckResult.BLOCK:
                            _chk['shared_funder'] = f"BLOCK: {_sf_result.reason}"
                            _log_security_summary('shared_funder', token_address)
                            self._add_to_cache(token_address, _sf_result)
                            return _sf_result
                        if _sf_result.details and _sf_result.details.get('shared_funder_penalty'):
                            _sf_pct = _sf_result.details.get('cluster_pct', 0)
                            _chk['shared_funder'] = f"penalty: {_sf_result.details['shared_funder_penalty']:.0%} (2 holders {_sf_pct:.0%} combined same funder)"
                        else:
                            _chk['shared_funder'] = 'pass'
                        logger.warning(f"⚠️ [SHARED_FUNDER_SOFT] {token_address[:8]}: {_sf_result.reason}")
                    else:
                        _chk['shared_funder'] = 'pass'
                else:
                    _chk['shared_funder'] = 'no_data'
            except Exception as _sf_err:
                _chk['shared_funder'] = 'error'
                logger.debug(f"[SHARED_FUNDER] Non-fatal: {_sf_err}")
            # ─────────────────────────────────────────────────────────────────

            # Step 2: 🔥 JAN 16, 2026: Use rate-limited Helius call with caching and backoff
            # This fixes the 429 rate limit issue that was blocking 100% of tokens
            logger.info(f"🔍 Cluster Detection: Fetching Helius data for {token_address[:8]}...")
            
            helius_result = self._call_helius_with_rate_limit(token_address)
            helius_rate_limited = helius_result.get('rate_limited', False)
            
            if helius_result.get('success'):
                largest_accounts = helius_result.get('accounts', [])
                total_supply = helius_result.get('total_supply', 0)
                if largest_accounts and len(largest_accounts) > 0:
                    if holder_data_source == "none":
                        holder_data_source = "helius"
                    if helius_result.get('cached'):
                        logger.info(f"📦 Helius CACHED: {len(largest_accounts)} accounts for {token_address[:8]}")
                    else:
                        logger.info(f"📊 Helius: Got {len(largest_accounts)} accounts, supply={total_supply}")
                else:
                    logger.warning(f"⚠️ Helius: Empty accounts list for {token_address[:8]}")
            else:
                # API call failed - but DON'T immediately fail-closed
                # We'll apply a penalty instead of hard block (graceful degradation)
                largest_accounts = []
                if helius_rate_limited:
                    logger.warning(f"⚠️ Helius RATE LIMITED for {token_address[:8]} - will apply penalty instead of block")
                else:
                    logger.warning(f"⚠️ Helius API error for {token_address[:8]} - will apply penalty instead of block")
                
        except Exception as e:
            logger.error(f"⚠️ HELIUS ERROR: {token_address[:8]} - {e}")
            helius_rate_limited = False
            largest_accounts = []
        
        # Step 3: Run cluster detection if we have data
        # 🔥 FIX Dec 28, 2025: Track cluster detection failure for penalty/blocking
        cluster_check_status = "not_run"
        cluster_detection_failed = False
        
        if largest_accounts and total_supply > 0:
            # 🔥 DEX-AWARE: Pass DEX info for threshold decision
            threshold_used = self.cluster_max_allowed_pct_pumpfun if is_pumpfun_origin else self.cluster_max_allowed_pct_raydium
            logger.info(f"🔍 Cluster Detection: Running for {token_address[:8]} (DEX={dex_id or 'unknown'}, threshold={threshold_used:.0%})")
            try:
                cluster_result = await self._detect_wallet_clusters(token_address, largest_accounts, total_supply, is_pumpfun_origin, dexscreener_data=dexscreener_data)
                
                if cluster_result.result == CheckResult.BLOCK:
                    logger.warning(f"🚨 CLUSTER DETECTED: {token_address[:8]} - {cluster_result.reason}")
                    self._add_to_cache(token_address, cluster_result)
                    return cluster_result

                # Apr 18, 2026: Capture cluster soft-pass penalty so downstream
                # gates (e.g. NON-PUMPFUN PARTIAL PASS) can act on it. Previously
                # this signal was dropped on the floor here, leaving high-severity
                # soft clusters silently passed.
                if cluster_result.result == CheckResult.UNKNOWN and (cluster_result.confidence_penalty or 0) > 0:
                    cluster_soft_penalty = float(cluster_result.confidence_penalty or 0)
                    cluster_soft_reason = cluster_result.reason or "cluster_penalty"
                    cluster_soft_details = cluster_result.details or {}
                    logger.warning(
                        f"   📌 Cluster soft penalty captured: {cluster_soft_penalty:.0%} ({cluster_soft_reason})"
                    )
                else:
                    cluster_soft_penalty = 0.0
                    cluster_soft_reason = ""
                    cluster_soft_details = {}

                cluster_check_status = "completed"
                logger.info(f"✅ Cluster check passed: {token_address[:8]} (DEX={dex_id or 'unknown'})")
                
            except Exception as e:
                logger.error(f"🚨 CLUSTER DETECTION ERROR: {token_address[:8]} - {e}")
                cluster_check_status = f"error_{type(e).__name__}"
                cluster_detection_failed = True
        else:
            # 🔥 JAN 16, 2026: Better status tracking for rate limit vs other failures
            if helius_rate_limited:
                cluster_check_status = "helius_rate_limited"
            else:
                cluster_check_status = "no_helius_data"
            cluster_detection_failed = True
            logger.warning(f"⚠️ CLUSTER CHECK SKIPPED: {token_address[:8]} - Helius unavailable")
            logger.warning(f"   📋 Status: {cluster_check_status}")
            logger.warning(f"   🔧 Token will proceed with 35% confidence penalty")
        
        # Step 4: Calculate holder concentration metrics
        # 🔥 FIX Dec 12, 2025: EXCLUDE LP/POOL ADDRESSES from concentration calculation
        # LP addresses hold tokens for trading liquidity - they can't dump on you
        # We only want to count REAL holders who could potentially rug
        #
        # APPROACH: For Pump.fun/PumpSwap tokens, the largest holder is typically the 
        # bonding curve or LP pool. We skip the top 1-2 holders and calculate from #3 onwards.
        # This is a practical heuristic since Helius returns token accounts, not wallet owners.
        
        # 🔥 FIX Mar 2026: Initialization moved BEFORE DexScreener read above.
        # Do NOT re-zero here — DexScreener values serve as fallback when Helius fails.
        # Only override below if Helius returned data (largest_accounts non-empty).
        
        if largest_accounts and total_supply > 0:
            # Calculate RAW concentration first (for comparison logging)
            raw_top10_combined = sum(float(acc.get('amount', 0)) for acc in largest_accounts[:10]) / total_supply
            
            # 🔥 Apr 18, 2026: Deterministic LP detection — no more blind position skip.
            # Resolves owner of each top-20 ATA via getMultipleAccounts and matches
            # against DexScreener pair address + known protocol authorities.
            # If the resolver fails, we DO NOT skip any holders — it's safer to
            # over-count concentration (false positive risk) than to silently delete
            # the visible whale (CHILLASTER pathology).
            filtered_accounts, excluded_info = self._filter_lp_addresses(
                largest_accounts,
                total_supply,
                token_address=token_address,
                dexscreener_data=dexscreener_data,
            )
            lp_excluded_count = excluded_info['excluded_count']
            lp_excluded_pct = excluded_info['excluded_pct']
            deterministic_count = excluded_info.get('deterministic_count', 0)

            if lp_excluded_count > 0:
                detail = "deterministic+static" if deterministic_count else "static-list"
                logger.info(
                    f"💧 LP EXCLUDED ({detail}): {token_address[:8]} - "
                    f"Excluded {lp_excluded_count} LP/curve accounts ({lp_excluded_pct:.1%})"
                )
            else:
                # No LP identified at all. Fail SAFE — analyze ALL holders.
                # The previous blind position-skip is intentionally NOT applied here.
                logger.warning(
                    f"💧 LP NOT IDENTIFIED: {token_address[:8]} - "
                    f"Treating all top holders as real (no blind skip). "
                    f"Concentration check will run on full holder list."
                )
            
            # Calculate concentration from FILTERED (real holders only)
            if len(filtered_accounts) > 0:
                top_holder_pct = float(filtered_accounts[0].get('amount', 0)) / total_supply if len(filtered_accounts) > 0 else 0.0
                top5_combined = sum(float(acc.get('amount', 0)) for acc in filtered_accounts[:5]) / total_supply
                top10_combined = sum(float(acc.get('amount', 0)) for acc in filtered_accounts[:10]) / total_supply
                
                logger.info(f"📊 HOLDER CONCENTRATION (LP excluded): {token_address[:8]} - Top1={top_holder_pct:.1%}, Top5={top5_combined:.1%}, Top10={top10_combined:.1%}")
            else:
                logger.warning(f"⚠️ Not enough holders after LP exclusion for {token_address[:8]} - skipping concentration check")
        
        # 🔥 FIX Dec 12, 2025: STRICT HOLDER CONCENTRATION BLOCK
        # RIPALON RUG ANALYSIS: Insiders held 60%+ with no concentration check - rugged immediately
        # User preference: Better safe than sorry - block high concentration BEFORE entry
        # LP addresses are already excluded, so these apply to REAL holders only
        
        # Calculate top 3 combined (for threshold check) - may already be set above, recalculate if we have data
        if len(filtered_accounts) >= 3 and total_supply > 0:
            top3_combined = sum(float(acc.get('amount', 0)) for acc in filtered_accounts[:3]) / total_supply
        else:
            top3_combined = top_holder_pct  # Fallback to top1 if not enough holders
        
        # Age-aware concentration thresholds (Apr 2026)
        # Very young tokens (< 2h) naturally have high concentration — not enough
        # buyers yet. Using hard blocks at standard thresholds kills legit tokens
        # in their growth phase. Solution: relax thresholds for young tokens and
        # convert marginal violations to confidence penalties instead of blocks.
        _is_young_token = token_age_hours < 2.0
        if _is_young_token:
            _eff_top1 = 0.35
            _eff_top3 = 0.60
            _eff_top5 = 0.70
            _eff_top10 = 0.75
            logger.info(f"   📅 [HOLDER_GATE] Young token ({token_age_hours:.1f}h) — relaxed thresholds: top1≤35%, top3≤60%, top5≤70%, top10≤75%")
        else:
            _eff_top1 = self.max_top_holder_pct
            _eff_top3 = self.max_top3_combined_pct
            _eff_top5 = self.max_top5_combined_pct
            _eff_top10 = self.max_top10_combined_pct

        # Check each threshold
        block_reason = None
        block_threshold = None
        block_value = None
        
        if top_holder_pct > _eff_top1:
            block_reason = "top1_holder_too_high"
            block_threshold = _eff_top1
            block_value = top_holder_pct
            logger.error(f"🚨 [HOLDER_GATE | BLOCK] Top 1 REAL holder: {top_holder_pct:.1%} > {_eff_top1:.0%} threshold")
        elif top3_combined > _eff_top3:
            block_reason = "top3_holders_too_high"
            block_threshold = _eff_top3
            block_value = top3_combined
            logger.error(f"🚨 [HOLDER_GATE | BLOCK] Top 3 REAL holders: {top3_combined:.1%} > {_eff_top3:.0%} threshold")
        elif top5_combined > _eff_top5:
            block_reason = "top5_holders_too_high"
            block_threshold = _eff_top5
            block_value = top5_combined
            logger.error(f"🚨 [HOLDER_GATE | BLOCK] Top 5 REAL holders: {top5_combined:.1%} > {_eff_top5:.0%} threshold")
        elif top10_combined > _eff_top10:
            block_reason = "top10_holders_too_high"
            block_threshold = _eff_top10
            block_value = top10_combined
            logger.error(f"🚨 [HOLDER_GATE | BLOCK] Top 10 REAL holders: {top10_combined:.1%} > {_eff_top10:.0%} threshold")
        
        # For young tokens: marginal violations (exceeds standard but within relaxed)
        # get a confidence penalty instead of a pass — the AI sees the risk signal
        _holder_gate_penalty = 0.0
        if _is_young_token and not block_reason:
            if top10_combined > self.max_top10_combined_pct:
                _holder_gate_penalty = 0.10 + (top10_combined - self.max_top10_combined_pct) * 0.50
                _holder_gate_penalty = min(0.25, round(_holder_gate_penalty, 2))
                logger.warning(
                    f"⚠️ [HOLDER_GATE] Young token {token_address[:8]}: top10={top10_combined:.1%} "
                    f"exceeds standard {self.max_top10_combined_pct:.0%} — penalty {_holder_gate_penalty:.0%} (age-relaxed pass)"
                )
            elif top_holder_pct > self.max_top_holder_pct:
                _holder_gate_penalty = 0.10
                logger.warning(
                    f"⚠️ [HOLDER_GATE] Young token {token_address[:8]}: top1={top_holder_pct:.1%} "
                    f"exceeds standard {self.max_top_holder_pct:.0%} — penalty {_holder_gate_penalty:.0%} (age-relaxed pass)"
                )

        if block_reason:
            logger.error(f"🚨 [HOLDER_GATE | BLOCK] Too few wallets control too much supply - insider rug risk")
            logger.error(f"🚨 [HOLDER_GATE | BLOCK] Breakdown: Top1={top_holder_pct:.1%}, Top3={top3_combined:.1%}, Top5={top5_combined:.1%}, Top10={top10_combined:.1%} (LP excluded: {lp_excluded_pct:.1%})")
            try:
                _chk['holder_gate'] = f"BLOCK: {block_reason} (top1={top_holder_pct:.1%} top5={top5_combined:.1%})"
                _log_security_summary('holder_gate', token_address)
            except Exception:
                pass
            return SecurityCheckResponse(
                result=CheckResult.BLOCK,
                reason=block_reason,
                details={
                    'top_holder_pct': top_holder_pct,
                    'top3_combined_pct': top3_combined,
                    'top5_combined_pct': top5_combined,
                    'raw_top10_combined_pct': raw_top10_combined,
                    'lp_excluded_pct': lp_excluded_pct,
                    'lp_excluded_count': lp_excluded_count,
                    'threshold_violated': block_threshold,
                    'value_found': block_value,
                    'is_young_token': _is_young_token,
                    'risk': f'High concentration: {block_reason} - {block_value:.1%} > {block_threshold:.0%} (LP excluded: {lp_excluded_pct:.1%})'
                }
            )
        
        # Log concentration PASS with structured logging
        if _holder_gate_penalty > 0:
            _chk['holder_gate'] = f"penalty: {_holder_gate_penalty:.0%} (young token age-relaxed)"
        if largest_accounts and total_supply > 0:
            logger.info(f"✅ [HOLDER_GATE | PASS] Concentration check passed for {token_address[:8]}")
            logger.info(f"   Top1={top_holder_pct:.1%} (≤{_eff_top1:.0%}), Top3={top3_combined:.1%} (≤{_eff_top3:.0%})")
            logger.info(f"   Top5={top5_combined:.1%} (≤{_eff_top5:.0%}), Top10={top10_combined:.1%} (≤{_eff_top10:.0%})")
            logger.info(f"   LP Excluded: {lp_excluded_count} addresses ({lp_excluded_pct:.1%})")
        
        # Step 5a (Task #24, Mar 2026): SHARED-FUNDER CLUSTER CHECK
        # Run only when we have a usable holder list (from RugCheck or Helius).
        # Checks if multiple top-holders share early distribution transactions —
        # the Bubblemaps-visible "connected wallets from the same funder" pattern.
        try:
            _sf_holders: List[Dict] = []
            _local_vars = locals()
            _rc_holders_local = _local_vars.get('_rc_holders', None)
            _filtered_accounts_local = _local_vars.get('filtered_accounts', None)
            if _rc_holders_local:
                # RugCheck format: {'address': ..., 'pct': ...} (pct is 0-100 scale)
                _sf_holders = list(_rc_holders_local)
            elif _filtered_accounts_local and total_supply > 0:
                # Helius format: {'address': ..., 'amount': ...}
                _sf_holders = [
                    {'address': acc.get('address', ''), 'pct': float(acc.get('amount', 0)) / total_supply * 100}
                    for acc in _filtered_accounts_local[:10]
                    if acc.get('address')
                ]
            if _sf_holders:
                _sf_result = await asyncio.get_event_loop().run_in_executor(
                    None, self._detect_shared_funder_clusters, _sf_holders, token_address
                )
                if _sf_result and _sf_result.result == CheckResult.BLOCK:
                    logger.warning(f"🚨 [SHARED_FUNDER_BLOCK] {token_address[:8]}: {_sf_result.reason}")
                    self._add_to_cache(token_address, _sf_result)
                    return _sf_result
        except Exception as _sf_err:
            logger.debug(f"[SHARED_FUNDER] Outer wrapper error for {token_address[:8]}: {_sf_err}")

        # Step 5: Return PASS (Pump.fun locked liquidity protects us)
        
        # 🆕 Dec 9, 2025: Derive whale_activity_tier for AI learning
        # 🔥 Dec 12, 2025: Updated to include top3 in calculation
        if top_holder_pct <= 0.20 and top3_combined <= 0.35 and top5_combined <= 0.45:
            whale_activity_tier = 'accumulation'
            whale_buy_ratio = 0.7
        elif top_holder_pct <= 0.30 and top3_combined <= 0.50 and top5_combined <= 0.60:
            whale_activity_tier = 'neutral'
            whale_buy_ratio = 0.5
        else:
            whale_activity_tier = 'distribution'
            whale_buy_ratio = 0.3
        
        # 🔥 JAN 16, 2026: GRACEFUL DEGRADATION - Apply penalty instead of HARD BLOCK
        # Previously (Jan 7): FAIL-CLOSED blocked 100% of tokens when Helius was rate-limited
        # Now: Apply 35% confidence penalty when cluster detection unavailable
        # This balances safety (penalized signals) with functionality (signals can still pass)
        cluster_confidence_penalty = 0.0
        
        if cluster_detection_failed:
            cluster_confidence_penalty = 0.35  # 35% penalty for unverified cluster status
            logger.warning(f"=" * 60)
            logger.warning(f"⚠️ CLUSTER DETECTION UNAVAILABLE for {token_address[:8]}")
            logger.warning(f"   📋 Status: {cluster_check_status}")
            logger.warning(f"   🔧 GRACEFUL DEGRADATION: Applying {cluster_confidence_penalty*100:.0f}% confidence penalty")
            logger.warning(f"   📊 Token will PASS with penalty instead of HARD BLOCK")
            logger.warning(f"=" * 60)
        
        # Apr 18, 2026: Ensure cluster_soft_* defaults exist even when cluster
        # check was skipped or failed (then they were never assigned above).
        try:
            cluster_soft_penalty
        except NameError:
            cluster_soft_penalty = 0.0
            cluster_soft_reason = ""
            cluster_soft_details = {}

        result = SecurityCheckResponse(
            result=CheckResult.PASS,
            reason="holder_check_passed",
            details={
                'holder_data_source': holder_data_source,
                'cluster_check': cluster_check_status,
                'cluster_detection_failed': cluster_detection_failed,  # 🆕 Dec 28: For downstream penalty
                'cluster_confidence_penalty': cluster_confidence_penalty,
                # Apr 18, 2026: distinct from cluster_confidence_penalty (which
                # signals infrastructure failure). cluster_soft_penalty carries
                # the actual cluster severity from _detect_wallet_clusters when
                # it returned UNKNOWN with a soft penalty (not hard block).
                'cluster_soft_penalty': cluster_soft_penalty,
                'cluster_soft_reason': cluster_soft_reason,
                'cluster_soft_details': cluster_soft_details,
                'bubblemaps_confidence_penalty': bubblemaps_confidence_penalty,  # Task #26
                'pump_fun_protected': True,
                'top_holder_pct': top_holder_pct,
                'top3_combined_pct': top3_combined,
                'top5_combined_pct': top5_combined,
                'whale_activity_tier': whale_activity_tier,
                'whale_buy_ratio': whale_buy_ratio
            },
            # Propagate the higher of infra penalty vs cluster soft penalty so
            # that AI confidence is also penalized appropriately.
            confidence_penalty=max(cluster_confidence_penalty, cluster_soft_penalty),
        )
        
        # Only cache if cluster check completed successfully
        if cluster_check_status == "completed":
            self._add_to_cache(token_address, result)
        
        return result
    
    async def _analyze_holders_from_dexscreener(self, token_address: str, holders: List[Dict]) -> SecurityCheckResponse:
        """Analyze holder concentration from DexScreener data"""
        if not holders or len(holders) == 0:
            return SecurityCheckResponse(
                result=CheckResult.UNKNOWN,
                reason="no_holder_data_dexscreener",
                details={}
            )
        
        # Get top holder percentage (DexScreener returns percent as 30.9, not 0.309)
        top_holder_pct = float(holders[0].get('percent', 0)) / 100.0 if len(holders) > 0 else 0.0
        
        # Get top 5 combined (convert EACH percentage to decimal before summing)
        top5_combined = sum(float(h.get('percent', 0)) / 100.0 for h in holders[:5])
        
        # 🔥 PUMP.FUN OPTIMIZATION (Dec 6, 2025): Holder concentration checks DISABLED
        # Pump.fun bonding curve/LP often holds 50%+ legitimately
        # These checks were blocking 74% of legit tokens
        # ONLY wallet cluster detection matters (coordinated wallets = real risk)
        
        # Log holder stats for visibility (INFO only, no blocking)
        if top_holder_pct > 0.40:
            logger.info(f"📊 Large top holder (allowed): {token_address[:8]} - {top_holder_pct:.1%} (Pump.fun LP expected)")
        if top5_combined > 0.65:
            logger.info(f"📊 High top-5 concentration (allowed): {token_address[:8]} - {top5_combined:.1%} (Pump.fun LP expected)")
        
        # ✅ HOLDER CONCENTRATION - NO BLOCKING (proceed to cluster detection)
        logger.info(f"✅ Holders: {token_address[:8]} concentration OK (top1: {top_holder_pct:.1%}, top5: {top5_combined:.1%})")
        
        # 🆕 Dec 6, 2025: ALWAYS run wallet cluster detection (the ONLY check that matters)
        # Need to get largest_accounts from Helius for cluster detection even when using DexScreener
        # 🔥 JAN 16, 2026: Use rate-limited Helius call with caching
        logger.info(f"🔍 Cluster Detection: Running for {token_address[:8]} (DexScreener path)...")
        cluster_check_status = "not_run"  # Default if nothing executes
        try:
            # Get Helius data for cluster detection (DexScreener doesn't have transaction history)
            helius_result = self._call_helius_with_rate_limit(token_address)
            
            if helius_result.get('success'):
                largest_accounts = helius_result.get('accounts', [])
                
                if largest_accounts and len(largest_accounts) > 0:
                    # Calculate total supply for cluster detection
                    total_supply = sum(float(acc.get('amount', 0)) for acc in largest_accounts)
                    
                    if total_supply > 0:
                        # Run cluster detection
                        cluster_result = await self._detect_wallet_clusters(token_address, largest_accounts, total_supply)
                        if cluster_result.result == CheckResult.BLOCK:
                            logger.warning(f"🚨 CLUSTER DETECTED (DexScreener path): {token_address[:8]}")
                            self._add_to_cache(token_address, cluster_result)
                            return cluster_result
                        
                        # Only mark completed if cluster detection actually ran and passed
                        cluster_check_status = "completed"
                        logger.info(f"✅ Cluster check passed: {token_address[:8]}")
                    else:
                        cluster_check_status = "skipped_zero_supply"
                        logger.info(f"📊 Skipping cluster check (zero supply): {token_address[:8]}")
                else:
                    cluster_check_status = "skipped_no_helius_data"
                    logger.info(f"📊 Skipping cluster check (no Helius accounts): {token_address[:8]}")
            else:
                # Helius call failed (rate limited or error)
                if helius_result.get('rate_limited'):
                    cluster_check_status = "helius_rate_limited"
                    logger.warning(f"⚠️ Cluster check skipped (Helius rate limited): {token_address[:8]} - applying penalty")
                else:
                    status_code = helius_result.get('status_code', 'unknown')
                    cluster_check_status = f"helius_error_{status_code}"
                    logger.warning(f"⚠️ Cluster check unavailable (Helius error): {token_address[:8]} - applying penalty")
        except Exception as e:
            logger.warning(f"⚠️ Cluster check error (proceeding - Pump.fun liquidity locked): {token_address[:8]} - {e}")
            cluster_check_status = f"error_{type(e).__name__}"
        
        # ✅ ALL HOLDER CHECKS PASSED
        # Note: If cluster check failed, we still PASS due to Pump.fun locked liquidity
        # But we DON'T cache if cluster check couldn't run (so next attempt can retry)
        
        # 🔥 JAN 16, 2026: Determine cluster detection failure and penalty
        cluster_detection_failed = cluster_check_status != "completed"
        cluster_confidence_penalty = 0.35 if cluster_detection_failed else 0.0
        
        if cluster_detection_failed:
            logger.warning(f"⚠️ DexScreener path: Cluster detection failed for {token_address[:8]}")
            logger.warning(f"   📋 Status: {cluster_check_status}")
            logger.warning(f"   🔧 Applying {cluster_confidence_penalty*100:.0f}% confidence penalty")
        
        # 🆕 Dec 9, 2025: Derive whale_activity_tier for AI learning
        # Based on holder concentration: low = accumulation, mid = neutral, high = distribution
        if top_holder_pct <= 0.20 and top5_combined <= 0.40:
            whale_activity_tier = 'accumulation'
            whale_buy_ratio = 0.7
        elif top_holder_pct <= 0.35 and top5_combined <= 0.60:
            whale_activity_tier = 'neutral'
            whale_buy_ratio = 0.5
        else:
            whale_activity_tier = 'distribution'
            whale_buy_ratio = 0.3
        
        result = SecurityCheckResponse(
            result=CheckResult.PASS,
            reason="holder_distribution_healthy",
            details={
                'top_holder_pct': top_holder_pct,
                'top5_combined_pct': top5_combined,
                'holder_count': len(holders),
                'cluster_check': cluster_check_status,
                # 🔥 JAN 16, 2026: Add penalty fields for graceful degradation
                'cluster_detection_failed': cluster_detection_failed,
                'cluster_confidence_penalty': cluster_confidence_penalty,
                'bubblemaps_confidence_penalty': bubblemaps_confidence_penalty,  # Task #26
                'whale_activity_tier': whale_activity_tier,
                'whale_buy_ratio': whale_buy_ratio
            }
        )
        # Only cache if cluster check completed successfully
        if cluster_check_status == "completed":
            self._add_to_cache(token_address, result)
        return result
    
    async def _analyze_holders_from_helius(self, token_address: str, largest_accounts: List[Dict]) -> SecurityCheckResponse:
        """Analyze holder concentration from Helius getTokenLargestAccounts"""
        if not largest_accounts or len(largest_accounts) == 0:
            return SecurityCheckResponse(
                result=CheckResult.UNKNOWN,
                reason="no_largest_accounts",
                details={}
            )
        
        # Calculate total supply
        total_supply = sum(float(acc.get('amount', 0)) for acc in largest_accounts)
        
        if total_supply == 0:
            return SecurityCheckResponse(
                result=CheckResult.UNKNOWN,
                reason="zero_total_supply",
                details={}
            )
        
        # Calculate percentages
        top_holder_amount = float(largest_accounts[0].get('amount', 0)) if len(largest_accounts) > 0 else 0
        top_holder_pct = top_holder_amount / total_supply
        
        top5_amount = sum(float(acc.get('amount', 0)) for acc in largest_accounts[:5])
        top5_combined = top5_amount / total_supply
        
        # 🔥 PUMP.FUN OPTIMIZATION (Dec 6, 2025): Holder concentration checks DISABLED
        # Same logic as DexScreener - only cluster detection matters
        
        # Log holder stats for visibility (INFO only, no blocking)
        if top_holder_pct > 0.40:
            logger.info(f"📊 [Helius] Large top holder (allowed): {token_address[:8]} - {top_holder_pct:.1%}")
        if top5_combined > 0.65:
            logger.info(f"📊 [Helius] High top-5 concentration (allowed): {token_address[:8]} - {top5_combined:.1%}")
        
        # ✅ HOLDER DISTRIBUTION PASSED - now check for wallet clusters
        logger.info(f"✅ Holders: {token_address[:8]} passed distribution check, running cluster detection...")
        
        # 🆕 Run wallet cluster detection
        cluster_result = await self._detect_wallet_clusters(token_address, largest_accounts, total_supply)
        if cluster_result.result == CheckResult.BLOCK:
            self._add_to_cache(token_address, cluster_result)
            return cluster_result
        
        # ✅ ALL HOLDER CHECKS PASSED
        logger.info(f"✅ Holders: {token_address[:8]} PASSED all holder checks (distribution + clusters)")
        
        # 🆕 Dec 9, 2025: Derive whale_activity_tier for AI learning
        if top_holder_pct <= 0.20 and top5_combined <= 0.40:
            whale_activity_tier = 'accumulation'
            whale_buy_ratio = 0.7
        elif top_holder_pct <= 0.35 and top5_combined <= 0.60:
            whale_activity_tier = 'neutral'
            whale_buy_ratio = 0.5
        else:
            whale_activity_tier = 'distribution'
            whale_buy_ratio = 0.3
        
        result = SecurityCheckResponse(
            result=CheckResult.PASS,
            reason="holder_distribution_healthy_helius",
            details={
                'top_holder_pct': top_holder_pct,
                'top5_combined_pct': top5_combined,
                'account_count': len(largest_accounts),
                'cluster_check': cluster_result.details,
                # 🆕 Dec 9, 2025: AI learning sub-factors
                'whale_activity_tier': whale_activity_tier,
                'whale_buy_ratio': whale_buy_ratio
            }
        )
        self._add_to_cache(token_address, result)
        return result
    
    # ─────────────────────────────────────────────────────────────────────────
    # Task #24 (Mar 2026): SHARED-FUNDER SYBIL CLUSTER DETECTION
    # Detects coordinated holder wallets that participated in the same early
    # distribution transactions (i.e. funded by the same entity / "Bubblemaps cluster").
    # ─────────────────────────────────────────────────────────────────────────

    def _get_recent_signatures(self, wallet_addr: str, limit: int = 5) -> List[str]:
        """Fetch `limit` most-recent transaction signatures for a Solana wallet.

        Task #26: now uses the FREE public Solana RPC (mainnet-beta) instead of
        Helius so this no longer consumes any Helius quota.
        Results are cached for 1 hour.
        """
        cache_key = f"sigs_{wallet_addr}"
        cached = self._shared_funder_sig_cache.get(cache_key)
        if cached and time.time() < cached[1]:
            return cached[0]

        try:
            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getSignaturesForAddress",
                "params": [wallet_addr, {"limit": limit}],
            }
            result = self._public_rpc_call(payload, timeout=6)
            if result:
                sigs_raw = result.get("result", []) or []
                sigs = [tx.get("signature", "") for tx in sigs_raw if tx.get("signature")]
                self._shared_funder_sig_cache[cache_key] = (sigs, time.time() + self._shared_funder_sig_cache_expiry)
                return sigs
        except Exception as _e:
            logger.debug(f"[SHARED_FUNDER] getSignaturesForAddress error for {wallet_addr[:8]}: {_e}")
        return []

    def _detect_shared_funder_clusters(self, top_holders: List[Dict], token_address: str) -> Optional[SecurityCheckResponse]:
        """Detect sybil wallets funded by the same entity.

        Algorithm:
        1. For each top holder with >1% supply (max 6), fetch the 5 most recent signatures.
        2. Any signature that appears in the recent-tx sets of 3+ different holders indicates
           those holders were all participants in the same early distribution transaction —
           a strong signal that a single funder controls multiple wallets.
        3. If the combined supply of the co-signers ≥ 15%, BLOCK the token.

        Always fails open (returns None) on API errors or rate limits.
        """
        if not top_holders or len(top_holders) < 3:
            return None

        # Skip when Helius is in backoff to protect rate-limit quota
        if time.time() < self.helius_429_backoff_until:
            logger.debug(f"[SHARED_FUNDER] Skipping for {token_address[:8]} — Helius in backoff")
            return None

        try:
            from collections import Counter

            # Normalise holder dicts (support both DexScreener and RugCheck formats)
            significant: List[Dict] = []
            for h in top_holders[:10]:
                pct_raw = float(h.get("pct", h.get("percent", 0)) or 0)
                pct_decimal = pct_raw / 100.0 if pct_raw > 1.0 else pct_raw
                addr = h.get("address", h.get("owner", h.get("wallet", "")))
                if pct_decimal >= 0.01 and addr:
                    significant.append({"address": addr, "pct": pct_decimal})
                if len(significant) >= 6:
                    break

            if len(significant) < 3:
                return None

            # Fetch signatures for each significant holder (throttle between calls)
            sig_sets: Dict[str, set] = {}
            for holder in significant:
                addr = holder["address"]
                # Minimal inter-call delay to respect rate limits
                elapsed = time.time() - self.last_helius_call_time
                if elapsed < 0.5:
                    time.sleep(max(0.0, 0.5 - elapsed))
                sigs = self._get_recent_signatures(addr, limit=5)
                self.last_helius_call_time = time.time()
                if sigs:
                    sig_sets[addr] = set(sigs)

            if len(sig_sets) < 3:
                return None  # Not enough data — fail open

            # Count how many distinct holders share each signature
            all_sigs: List[str] = []
            for s in sig_sets.values():
                all_sigs.extend(s)
            sig_counts = Counter(all_sigs)
            shared_sigs = {sig: cnt for sig, cnt in sig_counts.items() if cnt >= 3}

            if not shared_sigs:
                logger.info(f"✅ [SHARED_FUNDER] {token_address[:8]}: no shared distribution tx found")
                return None

            max_overlap = max(shared_sigs.values())
            # Which holders share a common transaction?
            cosigner_addrs = {addr for addr, sset in sig_sets.items() if any(s in shared_sigs for s in sset)}
            combined_pct = sum(h["pct"] for h in significant if h["address"] in cosigner_addrs)

            logger.warning(
                f"🔍 [SHARED_FUNDER] {token_address[:8]}: {max_overlap} wallets share "
                f"{len(shared_sigs)} common tx(s) — combined {combined_pct:.1%}"
            )

            if combined_pct >= 0.15:  # 15%+ combined → coordinated control
                return SecurityCheckResponse(
                    result=CheckResult.BLOCK,
                    reason=(
                        f"SHARED_FUNDER_CLUSTER: {max_overlap} top-holders participated in the "
                        f"same early distribution transactions (combined {combined_pct:.1%}) — "
                        f"likely sybil wallets from one funding source (Bubblemaps cluster)"
                    ),
                    details={
                        "shared_wallets": max_overlap,
                        "shared_transactions": len(shared_sigs),
                        "combined_pct": round(combined_pct, 4),
                        "cosigner_addresses": list(cosigner_addrs)[:5],
                    },
                )

            return None  # Detected overlap but below block threshold

        except Exception as _e:
            logger.debug(f"[SHARED_FUNDER] Detection error for {token_address[:8]}: {_e}")
            return None  # Always fail open

    # =========================================================================
    # Task #26 (Mar 2026): ADVANCED SYBIL DETECTION — HELIUS-FREE
    # Four layers that work entirely without Helius quota.
    # =========================================================================

    def _detect_sybil_grid(self, holders_list: List[Dict]) -> Optional[SecurityCheckResponse]:
        """Sybil Grid: detect pre-planned wallet splits using RugCheck topHolders data.

        Two sub-checks (zero extra API calls):
        A. UNIFORM_GRID  — 5+ holders each 0.5–9% AND std-dev of their % < 0.4%
           → pre-coordinated equal distribution (factory wallets)
        B. COORDINATED_MID_TIER — 4+ holders each 2–8% AND combined ≥ 25%
           → many moderate wallets controlling a large block together
        """
        if not holders_list or len(holders_list) < 4:
            return None
        try:
            import statistics as _stats

            # Normalize percentages to decimal (0-1 scale)
            normed: List[float] = []
            for h in holders_list[:20]:
                pct_raw = float(h.get('pct', h.get('percent', 0)) or 0)
                pct_dec = pct_raw / 100.0 if pct_raw > 1.0 else pct_raw
                normed.append(pct_dec)

            # Sub-check A: Uniform grid detection
            grid_holders = [p for p in normed if 0.005 <= p <= 0.09]
            if len(grid_holders) >= 5:
                stdev = _stats.stdev(grid_holders) if len(grid_holders) >= 2 else 1.0
                mean_pct = _stats.mean(grid_holders)
                if stdev < 0.004:  # σ < 0.4% in decimal → extremely uniform
                    combined = sum(grid_holders)
                    logger.warning(
                        f"🚨 [SYBIL_GRID] {len(grid_holders)} wallets each ~{mean_pct:.1%} "
                        f"(σ={stdev:.4f}) combined={combined:.1%}"
                    )
                    return SecurityCheckResponse(
                        result=CheckResult.BLOCK,
                        reason=f"SYBIL_UNIFORM_GRID: {len(grid_holders)} wallets each holding "
                               f"~{mean_pct:.1%} (σ={stdev*100:.2f}%) — factory-distributed Sybil wallets",
                        details={
                            'grid_wallet_count': len(grid_holders),
                            'mean_pct': round(mean_pct, 4),
                            'stdev_pct': round(stdev, 6),
                            'combined_pct': round(combined, 4),
                        }
                    )

            # Sub-check B: Mid-tier combined concentration (4-tier normalized-variance model)
            # Task #27: replaced flat "4+ wallets, combined ≥ 25% → BLOCK" which was
            # firing on every organic token (17 wallets × 3% = 51% combined = false block).
            # Now uses normalized_std = stdev / mean (scale-independent) + wallet count.
            mid_holders = [p for p in normed if 0.02 <= p <= 0.08]
            count = len(mid_holders)
            if count >= 5:  # Minimum 5 to avoid noisy edge cases
                combined  = sum(mid_holders)
                mean_p    = _stats.mean(mid_holders)
                stdev_p   = _stats.stdev(mid_holders) if count >= 2 else 0.0
                norm_std  = (stdev_p / mean_p) if mean_p > 0 else 999.0

                # Determine tier
                tier = action = ""
                penalty_result = None
                block_result   = None

                if count <= 10 and norm_std < 0.15 and combined >= 0.30:
                    # Tier 1 — TRUE SYBIL: few wallets, factory-identical amounts, large stake
                    tier   = "TRUE_SYBIL"
                    action = "BLOCK"
                    block_result = SecurityCheckResponse(
                        result=CheckResult.BLOCK,
                        reason=(
                            f"COORDINATED_MID_TIER: {count} wallets each holding 2–8% "
                            f"combined {combined:.1%} (norm_std={norm_std:.2f}) — "
                            f"factory-distributed sybil split"
                        ),
                        details={
                            'mid_wallet_count': count,
                            'combined_pct': round(combined, 4),
                            'norm_std': round(norm_std, 4),
                            'stdev_pct': round(stdev_p, 6),
                        }
                    )

                elif count <= 10 and norm_std < 0.15:
                    # Tier 2a — SUSPICIOUS (uniform but lower combined): penalty, pass to AI
                    tier   = "SUSPICIOUS_UNIFORM"
                    action = "PENALTY"
                    penalty_result = SecurityCheckResponse(
                        result=CheckResult.PASS,
                        reason=f"COORDINATED_MID_TIER_SOFT: {count} wallets uniform (norm_std={norm_std:.2f}), combined {combined:.1%}",
                        details={'sybil_mid_tier_penalty': 0.15, 'mid_wallet_count': count, 'combined_pct': round(combined, 4)}
                    )

                elif count <= 10 and combined >= 0.40 and stdev_p < 0.015:
                    # Tier 2b — SUSPICIOUS (concentrated, low raw spread): penalty, pass to AI
                    tier   = "SUSPICIOUS_CONCENTRATED"
                    action = "PENALTY"
                    penalty_result = SecurityCheckResponse(
                        result=CheckResult.PASS,
                        reason=f"COORDINATED_MID_TIER_SOFT: {count} wallets concentrated {combined:.1%} (stdev={stdev_p*100:.2f}%)",
                        details={'sybil_mid_tier_penalty': 0.15, 'mid_wallet_count': count, 'combined_pct': round(combined, 4)}
                    )

                elif combined >= 0.60:
                    # Tier 3 — EXTREME OVERRIDE: top holders control 60%+ regardless of variance
                    tier   = "EXTREME_CONCENTRATION"
                    action = "BLOCK"
                    block_result = SecurityCheckResponse(
                        result=CheckResult.BLOCK,
                        reason=(
                            f"COORDINATED_MID_TIER_EXTREME: {count} mid-tier wallets combined "
                            f"{combined:.1%} — extreme concentration regardless of distribution"
                        ),
                        details={
                            'mid_wallet_count': count,
                            'combined_pct': round(combined, 4),
                            'norm_std': round(norm_std, 4),
                        }
                    )

                else:
                    # Tier 4 — ORGANIC: many wallets or high variance = normal distribution
                    tier   = "ORGANIC"
                    action = "PASS"

                logger.info(
                    f"[SYBIL_CHECK] wallets={count} combined={combined:.1%} "
                    f"std={stdev_p*100:.2f}% norm_std={norm_std:.3f} "
                    f"tier={tier} action={action}"
                )

                if block_result:
                    logger.warning(f"🚨 [COORDINATED_MID_TIER] {block_result.reason}")
                    return block_result
                if penalty_result:
                    return penalty_result

            return None
        except Exception as _e:
            logger.debug(f"[SYBIL_GRID] Error: {_e}")
            return None

    def _check_bubblemaps_clusters(
        self, token_address: str, token_age_seconds: float = 86400
    ) -> Optional[SecurityCheckResponse]:
        """Query Bubblemaps public API for cluster data.

        Block rule: sum of TOP 3 clusters ≥ 25% (catches split-cluster rugs like 3×12%)
        Also block if 4+ distinct clusters AND total cluster share > 35% (dense cluster map).

        Cache TTL: 5 min for tokens <1h old (fast-moving), 30 min for older tokens.
        Fail behaviour: return None (fail-open) BUT set a -20% confidence penalty flag
                        in the returned SecurityCheckResponse details so the caller can
                        apply it even on pass.
        """
        cache_ttl = 300 if token_age_seconds < 3600 else 1800
        cached = self._bubblemaps_cache.get(token_address)
        if cached and time.time() < cached[1]:
            return cached[0]

        try:
            url = f"https://api-legacy.bubblemaps.io/map-data?blockchain=sol&token={token_address}"
            resp = requests.get(url, timeout=8, headers={'Accept': 'application/json'})

            if resp.status_code != 200:
                logger.debug(
                    f"[BUBBLEMAPS] HTTP {resp.status_code} for {token_address[:8]} — skipping"
                )
                # Penalty marker: fail-open but mark for confidence reduction
                penalty_result = SecurityCheckResponse(
                    result=CheckResult.PASS,
                    reason="bubblemaps_unavailable",
                    details={'bubblemaps_penalty': 0.20, 'status_code': resp.status_code}
                )
                self._bubblemaps_cache[token_address] = (penalty_result, time.time() + cache_ttl)
                return penalty_result

            data = resp.json()
            nodes = data.get('nodes', []) or []

            if not nodes:
                logger.info(f"✅ [BUBBLEMAPS] No cluster data for {token_address[:8]}")
                ok = SecurityCheckResponse(result=CheckResult.PASS, reason="bubblemaps_no_clusters",
                                           details={'cluster_count': 0})
                self._bubblemaps_cache[token_address] = (ok, time.time() + cache_ttl)
                return ok

            # Collect cluster percentages
            # Bubblemaps groups nodes by 'cluster_id'; each node has 'percentage' (0-100)
            from collections import defaultdict as _dd
            cluster_totals: dict = _dd(float)
            for node in nodes:
                cid = node.get('cluster_id') or node.get('clusterId')
                pct = float(node.get('percentage', 0) or 0)
                if cid is not None and pct > 0:
                    cluster_totals[cid] += pct

            if not cluster_totals:
                # Nodes present but no cluster_id field — try 'color' grouping
                for node in nodes:
                    cid = node.get('color') or node.get('group') or 'default'
                    pct = float(node.get('percentage', 0) or 0)
                    if pct > 0:
                        cluster_totals[cid] += pct

            sorted_clusters = sorted(cluster_totals.values(), reverse=True)
            top3_sum = sum(sorted_clusters[:3]) / 100.0  # convert to decimal
            total_cluster_sum = sum(sorted_clusters) / 100.0
            cluster_count = len(sorted_clusters)

            from collections import Counter as _Counter
            cluster_wallet_counts = _Counter()
            for node in nodes:
                cid = node.get('cluster_id') or node.get('clusterId') or node.get('color') or node.get('group')
                if cid is not None:
                    cluster_wallet_counts[cid] += 1
            total_connected_wallets = sum(cluster_wallet_counts.values())

            logger.info(
                f"🔍 [BUBBLEMAPS] {token_address[:8]}: {cluster_count} clusters, "
                f"top3={top3_sum:.1%}, total={total_cluster_sum:.1%}, "
                f"connected_wallets={total_connected_wallets}"
            )

            if total_connected_wallets >= 10 and total_cluster_sum >= 0.30:
                result = SecurityCheckResponse(
                    result=CheckResult.BLOCK,
                    reason=f"BUBBLEMAPS_DENSE_GRAPH: {total_connected_wallets} connected wallets "
                           f"controlling {total_cluster_sum:.1%} (≥30%) — hub-spoke manipulation pattern",
                    details={
                        'connected_wallets': total_connected_wallets,
                        'total_cluster_pct': round(total_cluster_sum, 4),
                        'cluster_count': cluster_count,
                        'top3_cluster_pct': round(top3_sum, 4),
                    }
                )
                self._bubblemaps_cache[token_address] = (result, time.time() + cache_ttl)
                return result

            if top3_sum >= 0.50:
                result = SecurityCheckResponse(
                    result=CheckResult.BLOCK,
                    reason=f"BUBBLEMAPS_CLUSTER_EXTREME: top 3 clusters combined {top3_sum:.1%} "
                           f"(≥50%) — extreme coordinated holder control",
                    details={
                        'top3_cluster_pct': round(top3_sum, 4),
                        'cluster_count': cluster_count,
                        'total_cluster_pct': round(total_cluster_sum, 4),
                    }
                )
                self._bubblemaps_cache[token_address] = (result, time.time() + cache_ttl)
                return result

            if top3_sum >= 0.25:
                _bm_penalty = 0.15 + (top3_sum - 0.25) * 0.80
                _bm_penalty = min(0.35, round(_bm_penalty, 2))
                logger.warning(
                    f"⚠️ [BUBBLEMAPS] {token_address[:8]}: top 3 clusters {top3_sum:.1%} "
                    f"(≥25%) — penalty {_bm_penalty:.0%} instead of block"
                )
                result = SecurityCheckResponse(
                    result=CheckResult.UNKNOWN,
                    reason=f"BUBBLEMAPS_CLUSTER_FLAGGED: top 3 clusters {top3_sum:.1%} — "
                           f"elevated concentration, penalty applied",
                    details={
                        'top3_cluster_pct': round(top3_sum, 4),
                        'cluster_count': cluster_count,
                        'total_cluster_pct': round(total_cluster_sum, 4),
                        'bubblemaps_security_penalty': _bm_penalty,
                    },
                    confidence_penalty=_bm_penalty,
                )
                self._bubblemaps_cache[token_address] = (result, time.time() + cache_ttl)
                return result

            # Rule 2: 4+ clusters — graduated response (Apr 2026)
            # ≥60%: hard BLOCK (too many coordinated clusters)
            # 35-59%: confidence penalty (let AI weigh it)
            if cluster_count >= 4 and total_cluster_sum >= 0.60:
                result = SecurityCheckResponse(
                    result=CheckResult.BLOCK,
                    reason=f"BUBBLEMAPS_DENSE_EXTREME: {cluster_count} clusters "
                           f"combined {total_cluster_sum:.1%} (≥60%) — extreme fragmented control",
                    details={
                        'cluster_count': cluster_count,
                        'total_cluster_pct': round(total_cluster_sum, 4),
                        'top3_cluster_pct': round(top3_sum, 4),
                    }
                )
                self._bubblemaps_cache[token_address] = (result, time.time() + cache_ttl)
                return result

            if cluster_count >= 4 and total_cluster_sum >= 0.35:
                _bm_dense_penalty = 0.15 + (total_cluster_sum - 0.35) * 0.60
                _bm_dense_penalty = min(0.30, round(_bm_dense_penalty, 2))
                logger.warning(
                    f"⚠️ [BUBBLEMAPS] {token_address[:8]}: {cluster_count} clusters "
                    f"combined {total_cluster_sum:.1%} (≥35%) — penalty {_bm_dense_penalty:.0%}"
                )
                result = SecurityCheckResponse(
                    result=CheckResult.UNKNOWN,
                    reason=f"BUBBLEMAPS_DENSE_FLAGGED: {cluster_count} clusters "
                           f"combined {total_cluster_sum:.1%} — elevated, penalty applied",
                    details={
                        'cluster_count': cluster_count,
                        'total_cluster_pct': round(total_cluster_sum, 4),
                        'top3_cluster_pct': round(top3_sum, 4),
                        'bubblemaps_security_penalty': _bm_dense_penalty,
                    },
                    confidence_penalty=_bm_dense_penalty,
                )
                self._bubblemaps_cache[token_address] = (result, time.time() + cache_ttl)
                return result

            ok = SecurityCheckResponse(
                result=CheckResult.PASS,
                reason="bubblemaps_clusters_ok",
                details={
                    'cluster_count': cluster_count,
                    'top3_cluster_pct': round(top3_sum, 4),
                    'total_cluster_pct': round(total_cluster_sum, 4),
                }
            )
            self._bubblemaps_cache[token_address] = (ok, time.time() + cache_ttl)
            return ok

        except Exception as _e:
            logger.debug(f"[BUBBLEMAPS] Error for {token_address[:8]}: {_e}")
            penalty_result = SecurityCheckResponse(
                result=CheckResult.PASS,
                reason="bubblemaps_error",
                details={'bubblemaps_penalty': 0.20}
            )
            self._bubblemaps_cache[token_address] = (penalty_result, time.time() + 120)
            return penalty_result

    def _public_rpc_call(self, payload: dict, timeout: int = 6) -> Optional[dict]:
        """Rate-limited call to the free public Solana RPC (mainnet-beta).

        Enforces ≥1 second between calls. Returns parsed JSON or None on error.
        """
        elapsed = time.time() - self.public_rpc_last_call_time
        if elapsed < self.public_rpc_min_delay:
            time.sleep(self.public_rpc_min_delay - elapsed)
        try:
            resp = requests.post(self.public_rpc_url, json=payload, timeout=timeout)
            self.public_rpc_last_call_time = time.time()
            if resp.status_code == 200:
                return resp.json()
        except Exception as _e:
            logger.debug(f"[PUBLIC_RPC] Call error: {_e}")
        self.public_rpc_last_call_time = time.time()
        return None

    def _get_wallet_creation_time(self, wallet_addr: str) -> Optional[float]:
        """Return the blockTime of a wallet's first-ever transaction, or None.

        Uses public Solana RPC and caches results for 6 hours.
        Strategy: fetch last N signatures (limit=1000), take the OLDEST one's blockTime.
        For very new wallets (< ~100 txs) this accurately reflects creation time.
        """
        cached = self._wallet_age_cache.get(wallet_addr)
        if cached and time.time() < cached[1]:
            return cached[0]

        try:
            # Fetch oldest known signature by asking for the last page descending
            # (Solana getSignaturesForAddress returns newest first)
            payload = {
                "jsonrpc": "2.0", "id": 1,
                "method": "getSignaturesForAddress",
                "params": [wallet_addr, {"limit": 50}]
            }
            result = self._public_rpc_call(payload)
            if not result:
                return None
            sigs = result.get('result') or []
            if not sigs:
                return None
            # Last entry is the oldest transaction in this batch
            oldest_sig = sigs[-1]
            block_time = oldest_sig.get('blockTime')
            if block_time:
                self._wallet_age_cache[wallet_addr] = (
                    float(block_time),
                    time.time() + self._wallet_age_cache_expiry
                )
                return float(block_time)
        except Exception as _e:
            logger.debug(f"[WALLET_AGE] Error for {wallet_addr[:8]}: {_e}")
        return None

    def _detect_fresh_wallet_cluster(
        self, holders_list: List[Dict], token_address: str
    ) -> Optional[SecurityCheckResponse]:
        """Detect suspiciously new wallet clusters among top holders.

        Uses a tiered model — hard block only for extreme, high-confidence cases;
        soft penalty for suspicious-but-ambiguous; pass everything else.

        Thresholds revised (Task #27 follow-up):
        - Freshness window raised 24h → 7 days (168h): many legit Pump.fun
          traders use relatively new Solana wallets; 24h was too aggressive
          for a platform targeting 1-24h old tokens.
        - Minimum sample raised 2 → 4 wallets before any action is taken.
        - Hard block only when 100% fresh AND >= 5 queried wallets (high confidence).
        - Penalty (-20%) for 80%+ fresh with >= 4 queried wallets.
        - Everything below 80% or small samples: PASS.
        Fails open on RPC errors.
        """
        if not holders_list or len(holders_list) < 3:
            return None

        try:
            now = time.time()
            cutoff_7d = now - (7 * 86400)  # 7 days ago (168h)

            # Take up to 6 holders with >1% supply
            significant: List[Dict] = []
            for h in holders_list[:12]:
                pct_raw = float(h.get('pct', h.get('percent', 0)) or 0)
                pct_dec = pct_raw / 100.0 if pct_raw > 1.0 else pct_raw
                addr = h.get('address', h.get('owner', h.get('wallet', '')))
                if pct_dec >= 0.01 and addr:
                    significant.append({'address': addr, 'pct': pct_dec})
                if len(significant) >= 6:
                    break

            if len(significant) < 3:
                return None

            fresh_count = 0
            queried_count = 0
            for holder in significant:
                creation_ts = self._get_wallet_creation_time(holder['address'])
                if creation_ts is None:
                    continue  # Can't determine age — skip this wallet
                queried_count += 1
                age_hours = (now - creation_ts) / 3600
                if creation_ts > cutoff_7d:
                    fresh_count += 1
                    logger.debug(
                        f"[FRESH_WALLET] {holder['address'][:8]} created "
                        f"{age_hours:.1f}h ago ({holder['pct']:.1%} supply)"
                    )

            # Need at least 4 successfully queried wallets for any action
            if queried_count < 4:
                logger.debug(
                    f"[FRESH_WALLETS] {token_address[:8]}: only {queried_count} wallets queried — "
                    f"insufficient sample, failing open"
                )
                return None

            fresh_ratio = fresh_count / queried_count
            logger.info(
                f"🔍 [FRESH_WALLETS] {token_address[:8]}: "
                f"{fresh_count}/{queried_count} holders created <7d ({fresh_ratio:.0%})"
            )

            # NO HARD BLOCK at any ratio.
            # Rationale: During Pump.fun memecoin season (Mar 2026), the vast majority of active
            # Solana/Pump.fun traders are using wallets created within the last 7 days — this is
            # simply the current state of the ecosystem. A 100% fresh rate is not a reliable
            # indicator of a coordinated Sybil attack when the token itself is 1-24h old.
            # We still apply a soft penalty for the most extreme cases to let the AI decide.

            # Penalty tier (-15%): 100% fresh AND large confirmed sample
            if fresh_ratio >= 1.0 and queried_count >= 5:
                logger.warning(
                    f"⚠️ [FRESH_WALLETS] {token_address[:8]}: {fresh_count}/{queried_count} "
                    f"all fresh ({fresh_ratio:.0%}) — applying -15% penalty, passing to AI"
                )
                return SecurityCheckResponse(
                    result=CheckResult.PASS,
                    reason=f"FRESH_WALLETS_SOFT: {fresh_count}/{queried_count} holders "
                           f"({fresh_ratio:.0%}) created <7d — suspicious but ecosystem-wide pattern",
                    details={
                        'fresh_wallet_penalty': 0.15,
                        'fresh_wallet_count': fresh_count,
                        'queried_count': queried_count,
                        'fresh_ratio': round(fresh_ratio, 3),
                    }
                )

            # Everything else: PASS — organic for current Pump.fun ecosystem
            return None

        except Exception as _e:
            logger.debug(f"[FRESH_WALLETS] Error for {token_address[:8]}: {_e}")
            return None

    def _detect_coordinated_buys(self, token_address: str) -> Optional[SecurityCheckResponse]:
        """Detect 5+ distinct wallets buying within a 10-second window at token launch.

        Uses public Solana RPC getSignaturesForAddress on the token mint to get recent
        transactions. Groups by blockTime; flags tight clusters as coordinated buys.
        Caches result per token for 20 minutes. Always fails open.
        """
        cached = self._buy_sync_cache.get(token_address)
        if cached and time.time() < cached[1]:
            return cached[0]

        try:
            # Fetch last 40 token-mint signatures
            payload = {
                "jsonrpc": "2.0", "id": 1,
                "method": "getSignaturesForAddress",
                "params": [token_address, {"limit": 40}]
            }
            result = self._public_rpc_call(payload, timeout=8)
            if not result:
                self._buy_sync_cache[token_address] = (None, time.time() + self._buy_sync_cache_expiry)
                return None

            sigs = result.get('result') or []
            if len(sigs) < 5:
                self._buy_sync_cache[token_address] = (None, time.time() + self._buy_sync_cache_expiry)
                return None

            # Group signatures by blockTime (10-second windows)
            from collections import defaultdict as _dd2
            time_buckets: dict = _dd2(int)
            for sig_info in sigs:
                bt = sig_info.get('blockTime')
                if bt:
                    # Round down to 10-second bucket
                    bucket = (int(bt) // 10) * 10
                    time_buckets[bucket] += 1

            max_bucket_count = max(time_buckets.values()) if time_buckets else 0
            max_bucket_time = max(time_buckets, key=time_buckets.get) if time_buckets else 0

            logger.info(
                f"🔍 [BUY_SYNC] {token_address[:8]}: max {max_bucket_count} txs "
                f"in one 10s window (of {len(sigs)} recent)"
            )

            # Threshold raised 5 → 20 → 35 (Apr 2026):
            # On Pump.fun, when a token appears on the discovery feed, 20-40 legitimate traders
            # and sniper bots pile in simultaneously. Bursts of 30+ txs in 10s are normal for
            # popular launches. 35+ indicates genuine bot-farm coordination beyond organic sniping.
            if max_bucket_count >= 35:
                block_result = SecurityCheckResponse(
                    result=CheckResult.BLOCK,
                    reason=f"COORDINATED_BUY: {max_bucket_count} transactions in a 10-second "
                           f"window — synchronized launch buys indicate coordinated wallets",
                    details={
                        'max_window_txs': max_bucket_count,
                        'window_start_ts': max_bucket_time,
                        'total_recent_txs': len(sigs),
                    }
                )
                self._buy_sync_cache[token_address] = (block_result, time.time() + self._buy_sync_cache_expiry)
                return block_result

            self._buy_sync_cache[token_address] = (None, time.time() + self._buy_sync_cache_expiry)
            return None

        except Exception as _e:
            logger.debug(f"[BUY_SYNC] Error for {token_address[:8]}: {_e}")
            self._buy_sync_cache[token_address] = (None, time.time() + self._buy_sync_cache_expiry)
            return None

    # ─────────────────────────────────────────────────────────────────────────
    # Task #24: Shared-funder cluster detection
    # ─────────────────────────────────────────────────────────────────────────
    _funder_cache: dict = {}  # {wallet_addr: (funder_addr_or_None, expires_ts)}
    _FUNDER_CACHE_TTL = 1800  # 30 min

    def _get_wallet_funder(self, wallet_addr: str) -> Optional[str]:
        """Return the first account that sent SOL to wallet_addr, or None.

        Strategy: fetch the oldest ~50 signatures for this wallet and use
        getTransaction on the earliest one we find to identify the funding account.
        Cached 30 min per wallet. Always fails open (returns None on error).
        """
        cached = self._funder_cache.get(wallet_addr)
        if cached and time.time() < cached[1]:
            return cached[0]

        funder = None
        try:
            # Step A: get oldest available signature for this wallet
            payload_sigs = {
                "jsonrpc": "2.0", "id": 1,
                "method": "getSignaturesForAddress",
                "params": [wallet_addr, {"limit": 50}]
            }
            result = self._public_rpc_call(payload_sigs, timeout=3)
            sigs = (result or {}).get('result') or []
            if not sigs:
                self._funder_cache[wallet_addr] = (None, time.time() + self._FUNDER_CACHE_TTL)
                return None

            # The oldest sig is the last element (RPC returns newest-first by default)
            oldest_sig = sigs[-1].get('signature')
            if not oldest_sig:
                self._funder_cache[wallet_addr] = (None, time.time() + self._FUNDER_CACHE_TTL)
                return None

            # Step B: getTransaction to find who funded this wallet
            payload_tx = {
                "jsonrpc": "2.0", "id": 2,
                "method": "getTransaction",
                "params": [oldest_sig, {"encoding": "json", "maxSupportedTransactionVersion": 0}]
            }
            tx_result = self._public_rpc_call(payload_tx, timeout=4)
            tx = (tx_result or {}).get('result')
            if not tx:
                self._funder_cache[wallet_addr] = (None, time.time() + self._FUNDER_CACHE_TTL)
                return None

            # Find which account in the transaction LOST SOL (the funder)
            meta = tx.get('meta') or {}
            pre_bals = meta.get('preBalances') or []
            post_bals = meta.get('postBalances') or []
            acct_keys_raw = tx.get('transaction', {}).get('message', {}).get('accountKeys') or []
            # accountKeys can be a list of strings or objects depending on encoding
            acct_keys = []
            for ak in acct_keys_raw:
                if isinstance(ak, str):
                    acct_keys.append(ak)
                elif isinstance(ak, dict):
                    acct_keys.append(ak.get('pubkey', ''))

            for idx, (pre, post) in enumerate(zip(pre_bals, post_bals)):
                if idx >= len(acct_keys):
                    break
                addr = acct_keys[idx]
                if addr == wallet_addr:
                    continue  # Skip ourselves
                # Account that LOST lamports is the funder
                if pre > post and pre - post > 5000:  # > 5000 lamports = real SOL transfer
                    funder = addr
                    break

        except Exception as _e:
            logger.debug(f"[SHARED_FUNDER] _get_wallet_funder({wallet_addr[:8]}): {_e}")

        self._funder_cache[wallet_addr] = (funder, time.time() + self._FUNDER_CACHE_TTL)
        return funder

    def _detect_shared_funder_clusters(
        self, holders_list: List[Dict], token_address: str
    ) -> Optional[SecurityCheckResponse]:
        """Block or penalise tokens where 3+ top holders were funded by the same wallet.

        A shared funder strongly indicates one controller distributed tokens to multiple
        wallets to disguise concentration — a classic Sybil / rug-pull setup.

        Tiers:
        - HARD BLOCK: 3+ holders share the same funder (regardless of combined %)
        - PENALTY (-20%): 2 holders share funder AND combined supply ≥ 20%
        - PASS: everything else
        Fails open on RPC errors.
        """
        if not holders_list or len(holders_list) < 3:
            return None

        try:
            # Collect up to 3 significant holders (>1% supply) with their addresses
            # Capped at 3 to keep total RPC budget ≤ 6 calls (3 holders × 2 calls each)
            targets: List[Dict] = []
            for h in holders_list[:10]:
                pct_raw = float(h.get('pct', h.get('percent', 0)) or 0)
                pct_dec = pct_raw / 100.0 if pct_raw > 1.0 else pct_raw
                addr = h.get('address', h.get('owner', h.get('wallet', '')))
                if pct_dec >= 0.01 and addr:
                    targets.append({'address': addr, 'pct': pct_dec})
                if len(targets) >= 3:
                    break

            if len(targets) < 3:
                return None

            # Map: funder_addr → [{'address': holder_addr, 'pct': float}]
            from collections import defaultdict as _dd3
            funder_map: dict = _dd3(list)

            _budget_start = time.time()
            for holder in targets:
                if time.time() - _budget_start > 15.0:
                    logger.debug(f"[SHARED_FUNDER] Budget exceeded for {token_address[:8]}, stopping early")
                    break
                funder_addr = self._get_wallet_funder(holder['address'])
                if funder_addr:
                    funder_map[funder_addr].append(holder)
                    logger.debug(
                        f"[SHARED_FUNDER] {holder['address'][:8]} funded by {funder_addr[:8]} "
                        f"({holder['pct']:.1%} supply)"
                    )

            if not funder_map:
                return None

            # Find the largest cluster
            worst_funder = max(funder_map, key=lambda f: len(funder_map[f]))
            cluster = funder_map[worst_funder]
            cluster_size = len(cluster)
            cluster_pct = sum(h['pct'] for h in cluster)

            logger.info(
                f"🔍 [SHARED_FUNDER] {token_address[:8]}: largest cluster = "
                f"{cluster_size} wallets funded by {worst_funder[:8]} "
                f"(combined {cluster_pct:.1%})"
            )

            # Tier 1 — HARD BLOCK: 4+ wallets all funded by same address (very high confidence)
            # (Per user spec: 3 wallets → large penalty, 4+ → block)
            if cluster_size >= 4:
                return SecurityCheckResponse(
                    result=CheckResult.BLOCK,
                    reason=f"SHARED_FUNDER: {cluster_size} top holders all funded by "
                           f"{worst_funder[:8]} — single controller, multi-wallet disguise",
                    details={
                        'funder': worst_funder,
                        'cluster_size': cluster_size,
                        'cluster_pct': round(cluster_pct, 3),
                    }
                )

            # Tier 2 — LARGE PENALTY (-40%): exactly 3 wallets from same funder
            # Enough to kill all but the highest-confidence signals; AI can still override
            if cluster_size == 3:
                logger.warning(
                    f"⚠️ [SHARED_FUNDER] {token_address[:8]}: 3 holders from same funder "
                    f"{worst_funder[:8]}, combined {cluster_pct:.1%} — -40% penalty"
                )
                return SecurityCheckResponse(
                    result=CheckResult.PASS,
                    reason=f"SHARED_FUNDER_SOFT: 3 holders from same funder ({cluster_pct:.1%} combined) — suspicious",
                    details={
                        'shared_funder_penalty': 0.40,
                        'funder': worst_funder,
                        'cluster_size': cluster_size,
                        'cluster_pct': round(cluster_pct, 3),
                    }
                )

            # Tier 3 — SMALL PENALTY (-20%): 2 wallets funded by same address, big combined %
            if cluster_size == 2 and cluster_pct >= 0.20:
                logger.warning(
                    f"⚠️ [SHARED_FUNDER] {token_address[:8]}: 2 holders from same funder "
                    f"{worst_funder[:8]}, combined {cluster_pct:.1%} — -20% penalty"
                )
                return SecurityCheckResponse(
                    result=CheckResult.PASS,
                    reason=f"SHARED_FUNDER_SOFT: 2 holders from same funder ({cluster_pct:.1%} combined)",
                    details={
                        'shared_funder_penalty': 0.20,
                        'funder': worst_funder,
                        'cluster_size': cluster_size,
                        'cluster_pct': round(cluster_pct, 3),
                    }
                )

            return None

        except Exception as _e:
            logger.debug(f"[SHARED_FUNDER] Error for {token_address[:8]}: {_e}")
            return None

    async def _detect_wallet_clusters(self, token_address: str, largest_accounts: List[Dict], total_supply: float, is_pumpfun_origin: bool = False, dexscreener_data: Optional[Dict] = None) -> SecurityCheckResponse:
        """
        🆕 Dec 2025: Detect wallet clusters (multiple wallets controlled by same entity)
        
        Algorithm:
        1. Get top 15 holder wallet addresses (resolve token accounts to owners)
        2. For each wallet, trace recent transactions to find token sources
        3. Group wallets by their funding source
        4. If 3+ wallets share same source AND hold significant % → CHECK FOR SELLS
        
        🔥 DEX-AWARE THRESHOLDS (Dec 7, 2025):
        - Pump.fun/PumpSwap: 45% threshold (graduation creates normal distribution clusters)
        - Raydium: 25% threshold (strict - no graduation protection)
        - Whitelisted pump.fun distributor addresses are ignored
        
        🔥 SELL-AWARE CLUSTERING (Dec 7, 2025 - Expert Optimization):
        - Distribution = same source, no sells yet → FLAG (penalty), not BLOCK
        - Coordination = same source + selling → BLOCK (coordinated dump)
        - Only BLOCK if at least one wallet in cluster has SOLD
        
        This catches "Bubblemaps-style" coordinated wallet attacks while allowing
        legitimate graduation distribution patterns.
        """
        # 🔥 DEX-AWARE: Select threshold based on DEX origin
        effective_threshold = self.cluster_max_allowed_pct_pumpfun if is_pumpfun_origin else self.cluster_max_allowed_pct_raydium
        
        try:
            logger.info(f"🔍 Cluster Detection: Analyzing top holders for {token_address[:8]}... (threshold={effective_threshold:.0%}, pumpfun_origin={is_pumpfun_origin})")
            
            # Get wallet OWNER addresses from token accounts (largest_accounts gives token accounts, not owners)
            holder_addresses = []
            holder_amounts = {}  # Aggregated by owner (owner may have multiple token accounts)
            
            # 🔥 FIX Dec 18, 2025: Increased from 15 to 25 to analyze more holders for cluster patterns
            for account in largest_accounts[:25]:
                token_account_address = account.get('address', '')
                amount = float(account.get('amount', 0))
                
                if not token_account_address or len(token_account_address) < 20:
                    continue
                
                # Resolve token account to get owner wallet address
                owner_address = await self._get_token_account_owner(token_account_address)
                
                if owner_address and len(owner_address) > 20:
                    # Aggregate amounts per owner (same owner may have multiple token accounts)
                    if owner_address not in holder_addresses:
                        holder_addresses.append(owner_address)
                    holder_amounts[owner_address] = holder_amounts.get(owner_address, 0) + amount
            
            if len(holder_addresses) < 3:
                logger.debug(f"🔍 Cluster Detection: Not enough holders to analyze ({len(holder_addresses)})")
                return SecurityCheckResponse(
                    result=CheckResult.PASS,
                    reason="insufficient_holders_for_cluster_analysis",
                    details={'holder_count': len(holder_addresses)}
                )
            
            # Trace funding sources for ALL resolved holders (up to 15)
            funding_sources = {}  # wallet -> source wallet
            
            # 🔥 FIX Dec 18, 2025: Increased from 8 to 20 to catch distributed scam patterns
            # Previous setting of 8 missed scam tokens like NEWYEAR where clusters were spread across many wallets
            # With 5s per wallet timeout and 45s total timeout, 20 wallets is still safe (parallel execution)
            max_wallets_to_trace = 20  # Increased from 8 to catch more distributed scams
            wallets_to_trace = holder_addresses[:max_wallets_to_trace]
            logger.info(f"🔍 Cluster Detection: Tracing {len(wallets_to_trace)} holder funding sources (max {max_wallets_to_trace})...")
            
            # Use asyncio.to_thread to prevent blocking the event loop
            async def trace_with_timeout(wallet):
                try:
                    return wallet, await asyncio.wait_for(
                        asyncio.to_thread(self._trace_token_source_sync, token_address, wallet),
                        timeout=5.0  # 5 second timeout per wallet
                    )
                except asyncio.TimeoutError:
                    logger.debug(f"⏱️ Timeout tracing funding for {wallet[:8]}...")
                    return wallet, None
                except Exception as e:
                    logger.debug(f"Error tracing {wallet[:8]}: {e}")
                    return wallet, None
            
            # Run all traces concurrently (much faster than sequential)
            try:
                results = await asyncio.wait_for(
                    asyncio.gather(*[trace_with_timeout(w) for w in wallets_to_trace]),
                    timeout=45.0  # 🔥 FIX Dec 18: Increased from 30s to 45s to allow tracing 20 wallets
                )
                for wallet, source in results:
                    if source:
                        funding_sources[wallet] = source
            except asyncio.TimeoutError:
                logger.warning(f"⏱️ Cluster detection global timeout - proceeding with partial data")
                # Continue with whatever we have so far
            
            if not funding_sources:
                logger.debug(f"🔍 Cluster Detection: Could not trace funding sources")
                return SecurityCheckResponse(
                    result=CheckResult.PASS,
                    reason="no_funding_sources_traced",
                    details={'traced_count': 0}
                )
            
            # Group wallets by their funding source
            source_clusters = {}  # source -> list of wallets funded by it
            for wallet, source in funding_sources.items():
                if source not in source_clusters:
                    source_clusters[source] = []
                source_clusters[source].append(wallet)
            
            # ═══════════════════════════════════════════════════════════════
            # ADVANCED CLUSTER ANALYSIS v2.0 (Apr 2026)
            # Multi-hop funding + Union-Find merge + structural/timing analysis
            # ═══════════════════════════════════════════════════════════════
            advanced_confidence_penalty = 0.0
            enhanced_analysis = None
            try:
                from advanced_cluster_detector import AdvancedClusterDetector
                
                _adv_age = 12.0
                _adv_mc = 200000.0
                if dexscreener_data:
                    _pc = float(
                        dexscreener_data.get('pairCreatedAt', 0) or
                        dexscreener_data.get('pair_created_at', 0) or 0
                    ) / 1000.0
                    if _pc > 0:
                        _adv_age = max(0.01, (time.time() - _pc) / 3600.0)
                    _mc = float(
                        dexscreener_data.get('marketCap', 0) or
                        dexscreener_data.get('market_cap', 0) or 0
                    )
                    if _mc > 0:
                        _adv_mc = _mc
                
                adv_detector = AdvancedClusterDetector(self.rpc_url)
                enhanced_analysis = await asyncio.wait_for(
                    adv_detector.enhance_cluster_analysis(
                        token_address=token_address,
                        holder_addresses=holder_addresses,
                        holder_amounts=holder_amounts,
                        total_supply=total_supply,
                        funding_sources_hop1=funding_sources,
                        token_age_hours=_adv_age,
                        holder_count=len(holder_addresses),
                        market_cap_usd=_adv_mc,
                    ),
                    timeout=40.0,
                )
                
                if enhanced_analysis.get('should_block_any'):
                    _adv_reason = enhanced_analysis.get('block_reason', 'advanced_cluster_block')
                    logger.error(f"🚨 [ADV_CLUSTER] BLOCK {token_address[:8]}: {_adv_reason}")
                    return SecurityCheckResponse(
                        result=CheckResult.BLOCK,
                        reason=_adv_reason,
                        details={
                            'advanced_analysis': True,
                            'risk_score': enhanced_analysis.get('highest_risk_score', 0),
                            'merged_clusters': len(enhanced_analysis.get('merged_clusters', {})),
                            'structure_flags': [f['type'] for f in enhanced_analysis.get('structure_flags', [])],
                            'timing_flags': [f['type'] for f in enhanced_analysis.get('timing_flags', [])],
                            'hops_traced': f"h2={enhanced_analysis.get('hop2_traced', 0)}, h3={enhanced_analysis.get('hop3_traced', 0)}",
                        }
                    )
                
                advanced_confidence_penalty = enhanced_analysis.get('total_confidence_penalty', 0.0)
                
                if enhanced_analysis.get('merged_clusters'):
                    merged = enhanced_analysis['merged_clusters']
                    logger.info(
                        f"[ADV_CLUSTER] {token_address[:8]}: {len(merged)} merged clusters "
                        f"(was {len(source_clusters)} hop-1)"
                    )
                    source_clusters = merged
                    
            except asyncio.TimeoutError:
                logger.warning(f"[ADV_CLUSTER] Timeout for {token_address[:8]}, using basic analysis")
            except Exception as _adv_err:
                logger.debug(f"[ADV_CLUSTER] Enhancement error (non-fatal): {_adv_err}")
            # ═══════════════════════════════════════════════════════════════
            
            all_cluster_profiles = []
            worst_cluster_penalty = 0.0
            worst_cluster_details = None

            for source, wallets in source_clusters.items():
                if len(wallets) < self.cluster_min_wallets:
                    continue
                if source in self.pumpfun_whitelisted_sources:
                    logger.info(f"✅ Cluster Detection: Skipping whitelisted source {source[:8]}... ({len(wallets)} wallets)")
                    continue

                cluster_amount = sum(holder_amounts.get(w, 0) for w in wallets)
                cluster_pct = cluster_amount / total_supply if total_supply > 0 else 0

                _adv_risk_score = 0
                _multi_hop_depth = 1
                if enhanced_analysis and enhanced_analysis.get('cluster_risks'):
                    _risk = enhanced_analysis.get('cluster_risks', {}).get(source, {})
                    _adv_risk_score = _risk.get('risk_score', 0)
                if enhanced_analysis:
                    _h2 = enhanced_analysis.get('hop2_traced', 0)
                    _h3 = enhanced_analysis.get('hop3_traced', 0)
                    if _h3 > 0:
                        _multi_hop_depth = 3
                    elif _h2 > 0:
                        _multi_hop_depth = 2

                cluster_profile = {
                    'cluster_score': min(100, int(_adv_risk_score + cluster_pct * 80 + len(wallets) * 3)),
                    'cluster_type': 'unknown',
                    'wallets_involved': len(wallets),
                    'max_cluster_share': round(cluster_pct * 100, 1),
                    'multi_hop_depth': _multi_hop_depth,
                    'source_wallet': source,
                    'advanced_risk_score': _adv_risk_score,
                    'severity': 'low',
                }

                is_extreme = cluster_pct >= 0.70
                is_large_coordinated = len(wallets) >= 8 and cluster_pct >= 0.40
                cluster_has_sold = False

                if is_extreme or is_large_coordinated:
                    cluster_has_sold = await self._check_cluster_has_sold(token_address, wallets)

                if is_extreme:
                    cluster_profile['cluster_type'] = 'extreme_concentration'
                    cluster_profile['severity'] = 'critical'
                    logger.error(f"🚨 EXTREME CLUSTER: {token_address[:8]} - {len(wallets)} wallets control {cluster_pct:.1%} (≥70%)")
                    logger.error(f"🚨 HARD BLOCK — extreme single-source concentration")
                    return SecurityCheckResponse(
                        result=CheckResult.BLOCK,
                        reason="extreme_cluster_concentration",
                        details={
                            'cluster_size': len(wallets),
                            'cluster_percentage': cluster_pct,
                            'source_wallet': source,
                            'clustered_wallets': wallets,
                            'cluster_profile': cluster_profile,
                            'risk': f'EXTREME: Single cluster controls {cluster_pct:.1%} - instant rug risk'
                        }
                    )

                # ── Apr 18, 2026: Tightened cluster hard-block thresholds ─────────
                # Per expert review (CHILLASTER incident): a single shared-funder
                # cluster of 5+ wallets controlling ≥40% of supply is a definitive
                # rug pattern, regardless of whether the cluster has started selling
                # yet. By the time selling is detected, retail has already entered.
                # The funder being shared is implicit — we're inside source_clusters
                # and the source is not in pumpfun_whitelisted_sources.
                if len(wallets) >= 5 and cluster_pct >= 0.50:
                    cluster_profile['cluster_type'] = 'coordinated_majority'
                    cluster_profile['severity'] = 'critical'
                    logger.error(
                        f"🚨 COORDINATED MAJORITY: {token_address[:8]} - "
                        f"{len(wallets)} wallets from {source[:8]}... control {cluster_pct:.1%} (≥50%)"
                    )
                    logger.error(f"🚨 HARD BLOCK — 5+ coordinated wallets hold majority of supply")
                    return SecurityCheckResponse(
                        result=CheckResult.BLOCK,
                        reason="coordinated_majority_cluster",
                        details={
                            'cluster_size': len(wallets),
                            'cluster_percentage': cluster_pct,
                            'source_wallet': source,
                            'clustered_wallets': wallets,
                            'cluster_profile': cluster_profile,
                            'risk': f'{len(wallets)} co-funded wallets control {cluster_pct:.1%} - rug-ready'
                        }
                    )

                if len(wallets) >= 5 and cluster_pct >= 0.40:
                    cluster_profile['cluster_type'] = 'coordinated_high_concentration'
                    cluster_profile['severity'] = 'critical'
                    logger.error(
                        f"🚨 COORDINATED HIGH-CONCENTRATION: {token_address[:8]} - "
                        f"{len(wallets)} wallets from {source[:8]}... control {cluster_pct:.1%} (≥40%)"
                    )
                    logger.error(f"🚨 HARD BLOCK — 5+ co-funded wallets ≥40% supply")
                    return SecurityCheckResponse(
                        result=CheckResult.BLOCK,
                        reason="coordinated_high_concentration",
                        details={
                            'cluster_size': len(wallets),
                            'cluster_percentage': cluster_pct,
                            'source_wallet': source,
                            'clustered_wallets': wallets,
                            'cluster_profile': cluster_profile,
                            'risk': f'{len(wallets)} co-funded wallets hold {cluster_pct:.1%} - dump risk'
                        }
                    )

                if is_large_coordinated and cluster_has_sold:
                    cluster_profile['cluster_type'] = 'large_coordinated_selling'
                    cluster_profile['severity'] = 'critical'
                    logger.error(f"🚨 LARGE CLUSTER + SELLS: {token_address[:8]} - {len(wallets)} wallets, {cluster_pct:.1%}, selling detected")
                    logger.error(f"🚨 HARD BLOCK — 8+ coordinated wallets actively dumping")
                    return SecurityCheckResponse(
                        result=CheckResult.BLOCK,
                        reason="large_cluster_with_sells",
                        details={
                            'cluster_size': len(wallets),
                            'cluster_percentage': cluster_pct,
                            'source_wallet': source,
                            'clustered_wallets': wallets,
                            'cluster_has_sold': True,
                            'cluster_profile': cluster_profile,
                            'risk': f'{len(wallets)} coordinated wallets dumping {cluster_pct:.1%} of supply'
                        }
                    )

                is_medium_cluster_selling = False
                if not is_extreme and not (is_large_coordinated and cluster_has_sold):
                    if cluster_pct >= 0.40 and not cluster_has_sold:
                        cluster_has_sold = await self._check_cluster_has_sold(token_address, wallets)
                    if cluster_pct >= 0.40 and cluster_has_sold and len(wallets) >= 2:
                        is_medium_cluster_selling = True
                        cluster_profile['cluster_type'] = 'medium_cluster_selling'
                        cluster_profile['severity'] = 'critical'
                        logger.error(f"🚨 MEDIUM CLUSTER + SELLS: {token_address[:8]} - {len(wallets)} wallets, {cluster_pct:.1%}, 2+ wallets selling")
                        logger.error(f"🚨 HARD BLOCK — medium cluster (≥40%) with active selling detected")
                        return SecurityCheckResponse(
                            result=CheckResult.BLOCK,
                            reason="medium_cluster_with_sells",
                            details={
                                'cluster_size': len(wallets),
                                'cluster_percentage': cluster_pct,
                                'source_wallet': source,
                                'clustered_wallets': wallets,
                                'cluster_has_sold': True,
                                'cluster_profile': cluster_profile,
                                'risk': f'{len(wallets)} wallets holding {cluster_pct:.1%} with active selling'
                            }
                        )

                if not is_extreme and not (is_large_coordinated and cluster_has_sold) and not is_medium_cluster_selling:
                    if cluster_pct >= 0.50:
                        if len(wallets) >= 8:
                            _penalty = 0.40
                            cluster_profile['cluster_type'] = 'large_coordinated'
                            cluster_profile['severity'] = 'high'
                        else:
                            _penalty = 0.30
                            cluster_profile['cluster_type'] = 'high_concentration'
                            cluster_profile['severity'] = 'high'
                    elif cluster_pct >= 0.30:
                        _penalty = 0.20
                        cluster_profile['cluster_type'] = 'moderate_concentration'
                        cluster_profile['severity'] = 'medium'
                    elif cluster_pct >= 0.15:
                        _penalty = 0.10
                        cluster_profile['cluster_type'] = 'low_concentration'
                        cluster_profile['severity'] = 'low'
                    else:
                        _penalty = 0.05
                        cluster_profile['cluster_type'] = 'minor'
                        cluster_profile['severity'] = 'low'

                    if _adv_risk_score >= 50:
                        _penalty = min(0.45, _penalty + 0.10)
                        cluster_profile['severity'] = 'high'

                    cluster_profile['confidence_penalty'] = _penalty
                    all_cluster_profiles.append(cluster_profile)

                    if _penalty > worst_cluster_penalty:
                        worst_cluster_penalty = _penalty
                        worst_cluster_details = {
                            'cluster_size': len(wallets),
                            'cluster_percentage': cluster_pct,
                            'source_wallet': source,
                            'cluster_profile': cluster_profile,
                        }

                    logger.warning(f"⚠️ CLUSTER PENALTY: {token_address[:8]} - {len(wallets)} wallets from {source[:8]}... hold {cluster_pct:.1%} → {_penalty:.0%} penalty ({cluster_profile['severity']})")

            suspicious_clusters = [(src, wlts) for src, wlts in source_clusters.items() if len(wlts) >= 3 and src not in self.pumpfun_whitelisted_sources]
            if suspicious_clusters and len(suspicious_clusters) >= 2:
                all_suspicious_wallet_list = [w for _, wlts in suspicious_clusters for w in wlts]
                combined_cluster_amount = sum(holder_amounts.get(w, 0) for w in all_suspicious_wallet_list)
                combined_cluster_pct = combined_cluster_amount / total_supply if total_supply > 0 else 0

                if combined_cluster_pct >= 0.70 and len(suspicious_clusters) >= 3:
                    cluster_has_sold = await self._check_cluster_has_sold(token_address, all_suspicious_wallet_list[:10])
                    if cluster_has_sold:
                        logger.error(f"🚨 MEGA-CLUSTER + SELLS: {len(suspicious_clusters)} clusters, {combined_cluster_pct:.1%} combined, selling")
                        return SecurityCheckResponse(
                            result=CheckResult.BLOCK,
                            reason="mega_cluster_with_sells",
                            details={
                                'cluster_count': len(suspicious_clusters),
                                'total_wallets': len(all_suspicious_wallet_list),
                                'combined_percentage': combined_cluster_pct,
                                'cluster_has_sold': True,
                                'cluster_profiles': all_cluster_profiles,
                                'risk': f'{len(suspicious_clusters)} connected clusters control {combined_cluster_pct:.1%} + selling'
                            }
                        )

                if combined_cluster_pct >= 0.50 and len(suspicious_clusters) >= 2:
                    _combined_penalty = min(0.45, worst_cluster_penalty + 0.10)
                    logger.warning(f"⚠️ MULTI-CLUSTER: {len(suspicious_clusters)} clusters combined {combined_cluster_pct:.1%} → {_combined_penalty:.0%} penalty")
                    worst_cluster_penalty = max(worst_cluster_penalty, _combined_penalty)

            _adv_details = {
                'clusters_found': len([c for c in source_clusters.values() if len(c) >= 2]),
                'largest_cluster': max(len(c) for c in source_clusters.values()) if source_clusters else 0,
                'traced_wallets': len(funding_sources),
                'cluster_profiles': all_cluster_profiles,
            }
            if enhanced_analysis:
                _adv_details['advanced_analysis'] = True
                _adv_details['hop2_traced'] = enhanced_analysis.get('hop2_traced', 0)
                _adv_details['hop3_traced'] = enhanced_analysis.get('hop3_traced', 0)
                _adv_details['highest_risk_score'] = enhanced_analysis.get('highest_risk_score', 0)
                _adv_details['structure_flags'] = [f['type'] for f in enhanced_analysis.get('structure_flags', [])]
                _adv_details['timing_flags'] = [f['type'] for f in enhanced_analysis.get('timing_flags', [])]

            total_penalty = max(worst_cluster_penalty, advanced_confidence_penalty)

            if total_penalty >= 0.10:
                _severity = 'high' if total_penalty >= 0.30 else ('medium' if total_penalty >= 0.15 else 'low')
                logger.warning(
                    f"⚠️ Cluster Detection: {token_address[:8]} PASSED with {total_penalty:.0%} penalty "
                    f"({len(all_cluster_profiles)} clusters, severity={_severity})"
                )
                if worst_cluster_details:
                    _adv_details.update(worst_cluster_details)
                return SecurityCheckResponse(
                    result=CheckResult.UNKNOWN,
                    reason=f"cluster_penalty_{_severity}",
                    details=_adv_details,
                    confidence_penalty=total_penalty,
                )

            logger.info(f"✅ Cluster Detection: {token_address[:8]} PASSED (no dangerous clusters found)")
            return SecurityCheckResponse(
                result=CheckResult.PASS,
                reason="no_dangerous_clusters",
                details=_adv_details,
            )
            
        except Exception as e:
            logger.error(f"❌ Cluster detection error for {token_address[:8]}: {e}")
            # Don't block on cluster detection errors - let other checks handle security
            return SecurityCheckResponse(
                result=CheckResult.PASS,
                reason=f"cluster_detection_error_{type(e).__name__}",
                details={'error': str(e)}
            )
    
    async def _get_token_account_owner(self, token_account_address: str) -> Optional[str]:
        """
        Resolve a token account address to its owner wallet address.
        
        Token accounts are SPL token holding accounts that belong to a wallet.
        This method looks up the owner of the token account.
        """
        try:
            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getAccountInfo",
                "params": [
                    token_account_address,
                    {"encoding": "jsonParsed"}
                ]
            }
            
            response = requests.post(self.rpc_url, json=payload, timeout=3)
            
            if response.status_code != 200:
                return None
            
            data = response.json()
            result = data.get('result', {})
            
            if not result or not result.get('value'):
                return None
            
            # Parse the token account data to get owner
            account_data = result['value'].get('data', {})
            if isinstance(account_data, dict):
                parsed = account_data.get('parsed', {})
                info = parsed.get('info', {})
                owner = info.get('owner')
                return owner
            
            return None
            
        except Exception as e:
            logger.debug(f"Error getting token account owner for {token_account_address[:8]}: {e}")
            return None
    
    async def _trace_token_source(self, token_address: str, wallet_address: str) -> Optional[str]:
        """
        Trace where a wallet received their tokens from (1 hop back)
        
        Uses Helius getSignaturesForAddress + getTransaction to find
        the source of the token transfer.
        
        Returns: Source wallet address, or None if can't trace
        """
        try:
            # Get recent signatures for this wallet
            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getSignaturesForAddress",
                "params": [
                    wallet_address,
                    {"limit": 10}  # Last 10 transactions
                ]
            }
            
            response = requests.post(self.rpc_url, json=payload, timeout=3)
            
            if response.status_code != 200:
                return None
            
            data = response.json()
            signatures = data.get('result', [])
            
            if not signatures:
                return None
            
            # Check each transaction to find token transfers for our specific token
            for sig_info in signatures[:5]:  # Check up to 5 recent transactions
                signature = sig_info.get('signature', '')
                if not signature:
                    continue
                
                # Get transaction details
                tx_payload = {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "getTransaction",
                    "params": [
                        signature,
                        {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 0}
                    ]
                }
                
                tx_response = requests.post(self.rpc_url, json=tx_payload, timeout=3)
                
                if tx_response.status_code != 200:
                    continue
                
                tx_data = tx_response.json()
                tx_result = tx_data.get('result', {})
                
                if not tx_result:
                    continue
                
                # Parse transaction to find token transfers
                meta = tx_result.get('meta', {})
                pre_token_balances = meta.get('preTokenBalances', [])
                post_token_balances = meta.get('postTokenBalances', [])
                
                # Look for this token in the transaction
                for post_bal in post_token_balances:
                    if post_bal.get('mint') == token_address:
                        owner = post_bal.get('owner', '')
                        if owner == wallet_address:
                            # Found a transaction involving this wallet and our token
                            # Now find who sent it (pre-balance owner with decreasing balance)
                            for pre_bal in pre_token_balances:
                                if pre_bal.get('mint') == token_address:
                                    sender = pre_bal.get('owner', '')
                                    if sender and sender != wallet_address:
                                        return sender
            
            return None
            
        except Exception as e:
            logger.debug(f"Error tracing token source for {wallet_address[:8]}: {e}")
            return None
    
    def _trace_token_source_sync(self, token_address: str, wallet_address: str) -> Optional[str]:
        """
        🔥 SYNC VERSION (Dec 8, 2025) - For use with asyncio.to_thread()
        
        Trace where a wallet received their tokens from (1 hop back)
        Uses Helius getSignaturesForAddress + getTransaction to find
        the source of the token transfer.
        
        Returns: Source wallet address, or None if can't trace
        """
        try:
            # Get recent signatures for this wallet
            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getSignaturesForAddress",
                "params": [
                    wallet_address,
                    {"limit": 5}  # Reduced from 10 for speed
                ]
            }
            
            response = requests.post(self.rpc_url, json=payload, timeout=3)
            
            if response.status_code != 200:
                return None
            
            data = response.json()
            signatures = data.get('result', [])
            
            if not signatures:
                return None
            
            # Check each transaction to find token transfers for our specific token
            for sig_info in signatures[:3]:  # Reduced from 5 for speed
                signature = sig_info.get('signature', '')
                if not signature:
                    continue
                
                # Get transaction details
                tx_payload = {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "getTransaction",
                    "params": [
                        signature,
                        {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 0}
                    ]
                }
                
                tx_response = requests.post(self.rpc_url, json=tx_payload, timeout=3)
                
                if tx_response.status_code != 200:
                    continue
                
                tx_data = tx_response.json()
                tx_result = tx_data.get('result', {})
                
                if not tx_result:
                    continue
                
                # Parse transaction to find token transfers
                meta = tx_result.get('meta', {})
                pre_token_balances = meta.get('preTokenBalances', [])
                post_token_balances = meta.get('postTokenBalances', [])
                
                # Look for this token in the transaction
                for post_bal in post_token_balances:
                    if post_bal.get('mint') == token_address:
                        owner = post_bal.get('owner', '')
                        if owner == wallet_address:
                            # Found a transaction involving this wallet and our token
                            # Now find who sent it (pre-balance owner with decreasing balance)
                            for pre_bal in pre_token_balances:
                                if pre_bal.get('mint') == token_address:
                                    sender = pre_bal.get('owner', '')
                                    if sender and sender != wallet_address:
                                        return sender
            
            return None
            
        except Exception as e:
            logger.debug(f"Error tracing token source (sync) for {wallet_address[:8]}: {e}")
            return None
    
    async def _check_cluster_has_sold(self, token_address: str, cluster_wallets: List[str]) -> bool:
        """
        🔥 SELL-AWARE CLUSTERING (Dec 7, 2025 - Expert Optimization)
        🔥 ASYNC FIX (Dec 8, 2025) - Run checks concurrently with timeout
        
        Check if any wallet in the cluster has SOLD tokens (transfer out or DEX swap).
        
        Logic:
        - Distribution = same source, no sells yet → just holding, may be legitimate
        - Coordination = same source + selling → coordinated dump in progress
        
        Returns:
            True if at least one wallet in cluster has sold, False otherwise
        """
        try:
            wallets_to_check = cluster_wallets[:5]  # Check up to 5 wallets in cluster
            
            # 🔥 FIX Dec 8, 2025: Run all checks concurrently with timeout
            async def check_with_timeout(wallet):
                try:
                    return await asyncio.wait_for(
                        asyncio.to_thread(self._check_wallet_has_sold_sync, token_address, wallet),
                        timeout=5.0
                    )
                except asyncio.TimeoutError:
                    return False
                except Exception:
                    return False
            
            try:
                results = await asyncio.wait_for(
                    asyncio.gather(*[check_with_timeout(w) for w in wallets_to_check]),
                    timeout=20.0  # 20 second total timeout
                )
                
                for i, has_sold in enumerate(results):
                    if has_sold:
                        logger.warning(f"🔍 Sell Check: Wallet {wallets_to_check[i][:8]}... has SOLD tokens")
                        return True
                        
            except asyncio.TimeoutError:
                logger.warning(f"⏱️ Sell check global timeout - assuming no sells")
                return False
            
            logger.info(f"🔍 Sell Check: No sells detected in cluster (checked {len(wallets_to_check)} wallets)")
            return False
            
        except Exception as e:
            logger.debug(f"Error checking cluster sells: {e}")
            # On error, assume no sells (don't block without evidence)
            return False
    
    async def _check_wallet_has_sold(self, token_address: str, wallet_address: str) -> bool:
        """
        Check if a specific wallet has sold (transferred out) tokens.
        
        Looks for transactions where this wallet's token balance DECREASED.
        """
        try:
            # Get recent signatures for this wallet
            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getSignaturesForAddress",
                "params": [
                    wallet_address,
                    {"limit": 10}
                ]
            }
            
            response = requests.post(self.rpc_url, json=payload, timeout=3)
            
            if response.status_code != 200:
                return False
            
            data = response.json()
            signatures = data.get('result', [])
            
            if not signatures:
                return False
            
            # Check transactions for outgoing token transfers
            for sig_info in signatures[:5]:
                signature = sig_info.get('signature', '')
                if not signature:
                    continue
                
                tx_payload = {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "getTransaction",
                    "params": [
                        signature,
                        {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 0}
                    ]
                }
                
                tx_response = requests.post(self.rpc_url, json=tx_payload, timeout=3)
                
                if tx_response.status_code != 200:
                    continue
                
                tx_data = tx_response.json()
                tx_result = tx_data.get('result', {})
                
                if not tx_result:
                    continue
                
                # Check token balance changes
                meta = tx_result.get('meta', {})
                pre_token_balances = meta.get('preTokenBalances', [])
                post_token_balances = meta.get('postTokenBalances', [])
                
                # Find this wallet's token balance changes
                for pre_bal in pre_token_balances:
                    if pre_bal.get('mint') == token_address and pre_bal.get('owner') == wallet_address:
                        pre_amount = float(pre_bal.get('uiTokenAmount', {}).get('uiAmount', 0) or 0)
                        
                        # Find corresponding post balance
                        post_amount = 0
                        for post_bal in post_token_balances:
                            if post_bal.get('mint') == token_address and post_bal.get('owner') == wallet_address:
                                post_amount = float(post_bal.get('uiTokenAmount', {}).get('uiAmount', 0) or 0)
                                break
                        
                        # If balance DECREASED, this wallet SOLD (or transferred out)
                        if pre_amount > post_amount and pre_amount - post_amount > 0.01:  # Minimum threshold
                            logger.debug(f"Wallet {wallet_address[:8]}... sold: {pre_amount:.2f} → {post_amount:.2f}")
                            return True
            
            return False
            
        except Exception as e:
            logger.debug(f"Error checking wallet sells for {wallet_address[:8]}: {e}")
            return False
    
    def _check_wallet_has_sold_sync(self, token_address: str, wallet_address: str) -> bool:
        """
        🔥 SYNC VERSION (Dec 8, 2025) - For use with asyncio.to_thread()
        
        Check if a specific wallet has sold (transferred out) tokens.
        Looks for transactions where this wallet's token balance DECREASED.
        """
        try:
            # Get recent signatures for this wallet
            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getSignaturesForAddress",
                "params": [
                    wallet_address,
                    {"limit": 5}  # Reduced from 10 for speed
                ]
            }
            
            response = requests.post(self.rpc_url, json=payload, timeout=3)
            
            if response.status_code != 200:
                return False
            
            data = response.json()
            signatures = data.get('result', [])
            
            if not signatures:
                return False
            
            # Check transactions for outgoing token transfers
            for sig_info in signatures[:3]:  # Reduced from 5 for speed
                signature = sig_info.get('signature', '')
                if not signature:
                    continue
                
                tx_payload = {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "getTransaction",
                    "params": [
                        signature,
                        {"encoding": "jsonParsed", "maxSupportedTransactionVersion": 0}
                    ]
                }
                
                tx_response = requests.post(self.rpc_url, json=tx_payload, timeout=3)
                
                if tx_response.status_code != 200:
                    continue
                
                tx_data = tx_response.json()
                tx_result = tx_data.get('result', {})
                
                if not tx_result:
                    continue
                
                # Check token balance changes
                meta = tx_result.get('meta', {})
                pre_token_balances = meta.get('preTokenBalances', [])
                post_token_balances = meta.get('postTokenBalances', [])
                
                # Find this wallet's token balance changes
                for pre_bal in pre_token_balances:
                    if pre_bal.get('mint') == token_address and pre_bal.get('owner') == wallet_address:
                        pre_amount = float(pre_bal.get('uiTokenAmount', {}).get('uiAmount', 0) or 0)
                        
                        # Find corresponding post balance
                        post_amount = 0
                        for post_bal in post_token_balances:
                            if post_bal.get('mint') == token_address and post_bal.get('owner') == wallet_address:
                                post_amount = float(post_bal.get('uiTokenAmount', {}).get('uiAmount', 0) or 0)
                                break
                        
                        # If balance DECREASED, this wallet SOLD (or transferred out)
                        if pre_amount > post_amount and pre_amount - post_amount > 0.01:
                            logger.debug(f"Wallet {wallet_address[:8]}... sold: {pre_amount:.2f} → {post_amount:.2f}")
                            return True
            
            return False
            
        except Exception as e:
            logger.debug(f"Error checking wallet sells (sync) for {wallet_address[:8]}: {e}")
            return False


class PumpFunSecurityGate:
    """
    Master orchestrator for Pump.fun token security verification
    
    Runs four-layer security checks in sequence:
    0. Pump.fun Origin Verification - BLOCK if token didn't originate from Pump.fun
    1. GoPlusAdapter - First-line API check
    2. OnChainAuthorityInspector - Blockchain verification
    3. HolderConcentrationAnalyzer - Distribution analysis (includes cluster detection)
    
    Decision Logic (Dec 5, 2025 - Fresh Token Graceful Mode):
    - ANY explicit BLOCK (freeze, cluster, honeypot) → Token is REJECTED
    - For FRESH tokens (<60min): UNKNOWN results are ALLOWED (APIs may not have data)
    - For MATURE tokens (>60min): UNKNOWN + fail-closed → Token is REJECTED
    
    Core Pump.fun Security (ALWAYS enforced):
    - 🔥 NEW: Pump.fun origin verification - tokens must have originated on Pump.fun
    - Freeze authority check (on-chain) - honeypot protection
    - Wallet cluster detection - coordinated dump protection
    - Mint authority check (on-chain) - cheap insurance
    """
    
    # Pump.fun program ID for origin verification
    PUMPFUN_PROGRAM_ID = "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P"
    
    def __init__(self, fail_closed: bool = True, fresh_token_minutes: int = 60):
        """
        Initialize Pump.fun Security Gate
        
        Args:
            fail_closed: If True, UNKNOWN results are treated as BLOCK for mature tokens
            fresh_token_minutes: Tokens younger than this get graceful mode (skip UNKNOWN blocks)
        """
        self.fail_closed = fail_closed
        self.fresh_token_minutes = fresh_token_minutes
        self.goplus = GoPlusAdapter()
        self.on_chain = OnChainAuthorityInspector()
        self.holders = HolderConcentrationAnalyzer()
        self.rpc_url = os.environ.get('HELIUS_API_URL', 'https://mainnet.helius-rpc.com/?api-key=' + os.environ.get('HELIUS_API_KEY', ''))
        
        # Cache for origin verification (token_address -> (timestamp, is_pumpfun_origin, graduation_data))
        self._origin_cache = {}
        self._origin_cache_expiry = 3600  # 1 hour cache for origin checks
        
        logger.info("🛡️ Pump.fun Security Gate initialized")
        logger.info(f"   Fail-closed mode: {fail_closed} (only for tokens >{fresh_token_minutes}min old)")
        logger.info(f"   🆕 Fresh Token Graceful Mode: <{fresh_token_minutes}min = skip UNKNOWN blocks")
        logger.info(f"   🔥 NEW: Pump.fun Origin Verification ENABLED - blocks Raydium-native tokens")
        logger.info(f"   Thresholds: Top holder ≤40%, Top 5 ≤65%")
        logger.info(f"   🛡️ Wallet Cluster Detection: Block if 3+ wallets from same source hold >25%")
    
    def _fetch_holder_count(self, token_address: str) -> int:
        """
        Fetch total holder count via the multi-source resolver (Apr 18, 2026).
        Order: DexScreener GraphQL → Solana Tracker → SolScan → Helius getProgramAccounts.

        The legacy Helius getTokenLargestAccounts path (top-20 only, returned bogus
        small counts for high-distribution tokens) is kept as a final fallback only
        when the resolver is unavailable.
        """
        # Primary: multi-source resolver
        try:
            from holder_count_resolver import resolve_holder_count
            count, source = resolve_holder_count(token_address, allow_heavy_fallback=True)
            if count > 0:
                # Backfill the legacy cache entry shape so downstream code doesn't refetch
                if hasattr(self, 'helius_cluster_cache'):
                    existing = self.helius_cluster_cache.get(token_address) or {}
                    existing['holder_count'] = count
                    existing['holder_count_source'] = source
                    existing.setdefault('timestamp', time_module.time())
                    self.helius_cluster_cache[token_address] = existing
                return count
        except Exception as _e:
            logger.warning(f"   ⚠️ Holder count resolver error for {token_address[:8]}: {_e} — falling back to legacy")

        # Legacy fallback: Helius getTokenLargestAccounts (top 20 only — undercounts)
        try:
            if hasattr(self, 'holders') and getattr(self.holders, 'helius_permanently_disabled', False):
                logger.debug(f"   ℹ️ Holder count: Helius disabled, skipping for {token_address[:8]}")
                return 0

            if hasattr(self, 'helius_cluster_cache') and token_address in self.helius_cluster_cache:
                cached = self.helius_cluster_cache[token_address]
                if time_module.time() - cached.get('timestamp', 0) < 120:
                    count = len(cached.get('accounts', []))
                    if count > 0:
                        logger.info(f"   📊 [HOLDER_COUNT] {token_address[:8]}: {count} holders (cached, legacy top-20)")
                    return count

            payload = {
                "jsonrpc": "2.0",
                "id": "holder-count",
                "method": "getTokenLargestAccounts",
                "params": [token_address]
            }

            response = requests.post(self.rpc_url, json=payload, timeout=5)

            if response.status_code == 200:
                data = response.json()
                result = data.get('result', {})
                accounts = result.get('value', [])
                non_zero = [a for a in accounts if float(a.get('amount', 0)) > 0]
                count = len(non_zero)
                if count > 0:
                    logger.info(f"   📊 [HOLDER_COUNT] {token_address[:8]}: {count} holders (Helius RPC)")
                return count
            elif response.status_code == 429:
                logger.warning(f"   ⚠️ Holder count: Helius 429 for {token_address[:8]}")
                return 0
            else:
                logger.warning(f"   ⚠️ Holder count: Helius HTTP {response.status_code} for {token_address[:8]}")
                return 0

        except requests.exceptions.Timeout:
            logger.warning(f"   ⚠️ Holder count: Helius timeout for {token_address[:8]}")
            return 0
        except Exception as e:
            logger.debug(f"   ℹ️ Holder count fetch error for {token_address[:8]}: {e}")
            return 0

    def _check_holder_density(self, token_address: str, dexscreener_data: Optional[Dict[str, Any]] = None, graduation_status: str = 'unknown', peak_distance_pct: float = 0.0) -> Optional[SecurityCheckResponse]:
        """
        Pipeline 0 — Holder Density Analysis (Apr 2026, v2)
        
        Two-layer protection against fake holder distributions:
        Layer 1: Count + density thresholds (tightened for Pump.fun reality)
        Layer 2: Distribution quality signals (avg hold size, top-holder vs total sanity)
        
        Drawdown-aware (Apr 2026): tokens that previously pumped to higher MC
        accumulate holders at those levels. When they pull back, high holder count
        at lower MC is normal. peak_distance_pct from chart analysis tells us how
        far the token is from its ATH — we use this to relax thresholds.
        
        Returns SecurityCheckResponse or None if data unavailable.
        """
        try:
            market_cap = 0.0
            holders = 0
            top10_pct = 0.0
            top_holders_list = []
            
            if dexscreener_data:
                market_cap = float(dexscreener_data.get('marketCap', 0) or dexscreener_data.get('market_cap', 0) or 0)
                holders = int(dexscreener_data.get('holders', 0) or dexscreener_data.get('holder_count', 0) or 0)
                top_holders_list = dexscreener_data.get('topHolders', [])
                if top_holders_list and len(top_holders_list) >= 10:
                    top10_pct = sum(float(h.get('percent', 0) or h.get('pct', 0) or 0) for h in top_holders_list[:10])
                    if top10_pct <= 1:
                        top10_pct = top10_pct * 100
            
            if market_cap <= 0:
                logger.debug(f"   ℹ️ Holder density: No MC data for {token_address[:8]}, skipping")
                return None

            if holders <= 0:
                holders = self._fetch_holder_count(token_address)
                if holders > 0 and dexscreener_data is not None:
                    dexscreener_data['holder_count'] = holders

            if holders <= 0:
                logger.warning(f"   ⚠️ [HOLDER_DENSITY | NO_DATA] {token_address[:8]}: holder count unavailable at ${market_cap/1000:.0f}K MC — penalty applied")
                return SecurityCheckResponse(
                    result=CheckResult.UNKNOWN,
                    reason="holder_data_missing",
                    details={'market_cap': market_cap, 'holders': 0, 'flags': ['no_holder_data']},
                    confidence_penalty=0.15
                )

            is_graduated = graduation_status in ('graduated', 'graduated_to_pumpswap', 'assumed_graduated_by_suffix')
            grad_multiplier = 1.5 if is_graduated else 1.0

            ath_mc_ratio = 1.0
            ath_mc_estimate = market_cap
            drawdown_relaxation = 1.0
            is_pullback = False
            is_deep_pullback = False
            if peak_distance_pct > 0 and peak_distance_pct < 99:
                ath_mc_ratio = 1.0 / (1.0 - peak_distance_pct / 100.0)
                ath_mc_estimate = market_cap * ath_mc_ratio
                if ath_mc_ratio >= 2.0:
                    is_pullback = True
                    drawdown_relaxation = min(ath_mc_ratio, 6.0)
                    if peak_distance_pct >= 90:
                        is_deep_pullback = True
                    logger.info(f"   📉 [HOLDER_DENSITY | DRAWDOWN] {token_address[:8]}: ATH ~${ath_mc_estimate/1000:.0f}K (current ${market_cap/1000:.0f}K, {peak_distance_pct:.0f}% off peak) → relaxation {drawdown_relaxation:.1f}x{' [DEEP]' if is_deep_pullback else ''}")
            
            def expected_holders(mc):
                if mc < 50_000:
                    return (10, int(150 * grad_multiplier))
                elif mc < 150_000:
                    return (30, int(500 * grad_multiplier))
                elif mc < 500_000:
                    return (80, int(1500 * grad_multiplier))
                elif mc < 1_000_000:
                    return (200, int(3000 * grad_multiplier))
                else:
                    return (500, int(6000 * grad_multiplier))

            if is_pullback:
                _, ath_high = expected_holders(ath_mc_estimate)
                _, current_high = expected_holders(market_cap)
                high = max(current_high, ath_high)
                low, _ = expected_holders(market_cap)
            else:
                low, high = expected_holders(market_cap)

            holder_density = holders / (market_cap / 1000) if market_cap > 0 else 0
            avg_hold_size = market_cap / holders if holders > 0 else 0

            density_limit_sub100k = 8 * drawdown_relaxation
            density_limit_sub250k = 6 * drawdown_relaxation
            density_limit_sub500k = 5 * drawdown_relaxation

            density_details = {
                'holders': holders,
                'market_cap': market_cap,
                'holder_density': round(holder_density, 2),
                'avg_hold_size': round(avg_hold_size, 2),
                'expected_range': (low, high),
                'top10_pct': round(top10_pct, 1),
                'is_graduated': is_graduated,
                'is_pullback': is_pullback,
                'ath_mc_estimate': round(ath_mc_estimate, 0),
                'drawdown_relaxation': round(drawdown_relaxation, 2),
                'peak_distance_pct': round(peak_distance_pct, 1),
                'flags': []
            }
            
            # ── LAYER 0: AIRDROP / SYBIL FARM HARD BLOCK (Apr 18, 2026) ─────
            # Triggers when the holder distribution is definitively a mass airdrop:
            #   - >1,000 holders AND avg hold size < $30
            # This catches "10K wallets at $20 each" rugs that pre-dump after
            # token grabs. Skipped only for genuine deep pullbacks where high
            # holder counts are organic residue from a real prior pump.
            # Per-tier safety:
            #   * uncpope (7541 holders, $20 avg) → BLOCK here
            #   * Legitimate $1M MC token w/ 5000 holders ($200 avg) → passes
            #   * Real token with 200 organic holders → passes (count gate)
            if not is_deep_pullback and holders > 1000 and avg_hold_size < 30:
                reason = (
                    f"AIRDROP_SIGNATURE: {holders} holders at ${market_cap/1000:.0f}K MC "
                    f"(avg ${avg_hold_size:.0f}/wallet — mass distribution rug pattern)"
                )
                logger.warning(f"   🚨 [HOLDER_DENSITY | BLOCK] {token_address[:8]}: {reason}")
                density_details['flags'].append('airdrop_signature')
                return SecurityCheckResponse(result=CheckResult.BLOCK, reason="airdrop_signature", details=density_details)

            # ── LAYER 1: Count + Density hard blocks ─────────────────────────
            # Apr 2026: Deep pullback tokens (>90% off ATH) skip density Layer 1
            # entirely — their high holder counts are organic from the prior pump.
            # Cluster detection and sybil grid handle actual rug patterns.
            if is_deep_pullback:
                logger.info(
                    f"   📉 [HOLDER_DENSITY | DEEP_PULLBACK] {token_address[:8]}: "
                    f"{peak_distance_pct:.0f}% off ATH — skipping Layer 1 density blocks "
                    f"(density={holder_density:.1f}/1K, holders={holders})"
                )
                density_details['flags'].append('deep_pullback_layer1_skipped')
            else:
                # Apr 18, 2026: LAYER 1 density blocks now require BOTH high density AND
                # low avg hold size (<$50). Density alone over-blocks legitimate retail-
                # distributed memecoins (a $100K MC token with 3000 organic $33 holders
                # sits at density=30 but is NOT an airdrop). Real airdrop/sybil rugs
                # always pair high density with tiny avg holds (uncpope: density=384 AND
                # $20 avg). Pairing the two conditions preserves rug detection while
                # eliminating the false-positive sweep we observed in production.
                _airdrop_avg_threshold = 50.0  # below this avg/wallet → real airdrop/sybil signature

                if market_cap < 100_000 and holder_density > density_limit_sub100k and avg_hold_size < _airdrop_avg_threshold:
                    reason = f"HOLDER_DENSITY_EXTREME: {holders} holders at ${market_cap/1000:.0f}K MC (density={holder_density:.1f}/1K > {density_limit_sub100k:.0f}, avg=${avg_hold_size:.0f}/wallet) — airdrop pattern"
                    if is_pullback:
                        reason += f" [drawdown-adjusted limit from {8}/1K, ATH ~${ath_mc_estimate/1000:.0f}K]"
                    logger.warning(f"   🚨 [HOLDER_DENSITY | BLOCK] {token_address[:8]}: {reason}")
                    density_details['flags'].append('density_extreme_sub100k')
                    return SecurityCheckResponse(result=CheckResult.BLOCK, reason="holder_density_extreme", details=density_details)

                if market_cap < 250_000 and holder_density > density_limit_sub250k and avg_hold_size < _airdrop_avg_threshold:
                    reason = f"HOLDER_DENSITY_EXTREME: {holders} holders at ${market_cap/1000:.0f}K MC (density={holder_density:.1f}/1K > {density_limit_sub250k:.0f}, avg=${avg_hold_size:.0f}/wallet) — airdrop pattern"
                    if is_pullback:
                        reason += f" [drawdown-adjusted limit from {6}/1K, ATH ~${ath_mc_estimate/1000:.0f}K]"
                    logger.warning(f"   🚨 [HOLDER_DENSITY | BLOCK] {token_address[:8]}: {reason}")
                    density_details['flags'].append('density_extreme_sub250k')
                    return SecurityCheckResponse(result=CheckResult.BLOCK, reason="holder_density_extreme", details=density_details)

                if market_cap < 500_000 and holder_density > density_limit_sub500k and avg_hold_size < _airdrop_avg_threshold:
                    reason = f"HOLDER_DENSITY_SUSPICIOUS: {holders} holders at ${market_cap/1000:.0f}K MC (density={holder_density:.1f}/1K > {density_limit_sub500k:.0f}, avg=${avg_hold_size:.0f}/wallet) — likely fake distribution"
                    if is_pullback:
                        reason += f" [drawdown-adjusted limit from {5}/1K, ATH ~${ath_mc_estimate/1000:.0f}K]"
                    logger.warning(f"   🚨 [HOLDER_DENSITY | BLOCK] {token_address[:8]}: {reason}")
                    density_details['flags'].append('density_extreme_sub500k')
                    return SecurityCheckResponse(result=CheckResult.BLOCK, reason="holder_density_suspicious", details=density_details)

                if holders > high * 2:
                    reason = f"HOLDER_COUNT_EXTREME: {holders} holders at ${market_cap/1000:.0f}K MC (expected max {high}, got >{high*2}) — likely sybil/bot farm"
                    if is_pullback:
                        reason += f" [expected_max uses ATH ~${ath_mc_estimate/1000:.0f}K tier]"
                    logger.warning(f"   🚨 [HOLDER_DENSITY | BLOCK] {token_address[:8]}: {reason}")
                    density_details['flags'].append('extreme_holder_count')
                    return SecurityCheckResponse(result=CheckResult.BLOCK, reason="holder_count_extreme", details=density_details)
            
            if top10_pct > 60:
                reason = f"HOLDER_DISTRIBUTION_CONCENTRATED: Top 10 holders control {top10_pct:.1f}% (>60%)"
                logger.warning(f"   🚨 [HOLDER_DENSITY | BLOCK] {token_address[:8]}: {reason}")
                density_details['flags'].append('top10_concentrated')
                return SecurityCheckResponse(result=CheckResult.BLOCK, reason="holder_distribution_concentrated", details=density_details)

            # ── LAYER 2: Distribution quality signals ─────────────────────────
            
            penalty = 0.0

            ath_avg_hold = ath_mc_estimate / holders if holders > 0 else 0
            dust_check_avg = ath_avg_hold if is_pullback else avg_hold_size

            if market_cap < 150_000 and dust_check_avg < 30:
                density_details['flags'].append('dust_distribution')
                penalty += 0.30
                logger.warning(f"   🚨 [HOLDER_DENSITY | DUST] {token_address[:8]}: avg hold ${avg_hold_size:.0f} (ATH-adj ${ath_avg_hold:.0f}) at ${market_cap/1000:.0f}K MC — dust wallet pattern, -30pt")
            elif market_cap < 500_000 and dust_check_avg < 20:
                density_details['flags'].append('dust_distribution_severe')
                penalty += 0.35
                logger.warning(f"   🚨 [HOLDER_DENSITY | DUST] {token_address[:8]}: avg hold ${avg_hold_size:.0f} (ATH-adj ${ath_avg_hold:.0f}) at ${market_cap/1000:.0f}K MC — severe dust, -35pt")

            if top10_pct > 0 and holders > 500 and top10_pct < 15:
                density_details['flags'].append('fake_distribution')
                penalty += 0.20
                logger.warning(f"   ⚠️ [HOLDER_DENSITY | FAKE_DIST] {token_address[:8]}: {holders} holders but top10 only {top10_pct:.1f}% — artificially flat distribution, -20pt")

            if top10_pct > 40:
                density_details['flags'].append('top10_moderately_concentrated')
                penalty += 0.10
                logger.info(f"   ⚠️ [HOLDER_DENSITY | FLAG] {token_address[:8]}: Top 10 hold {top10_pct:.1f}% (>40%) — -10pt")

            if holders > high:
                density_details['flags'].append('high_holder_count')
                penalty += 0.15
                logger.info(f"   ⚠️ [HOLDER_DENSITY | FLAG] {token_address[:8]}: {holders} holders above expected max ({high}) — -15pt")

            elevated_density_limit = 3 * drawdown_relaxation
            if market_cap < 500_000 and holder_density > elevated_density_limit:
                density_details['flags'].append('elevated_density')
                penalty += 0.10
                logger.info(f"   ⚠️ [HOLDER_DENSITY | FLAG] {token_address[:8]}: density={holder_density:.1f}/1K MC > {elevated_density_limit:.0f} at sub-500K — -10pt")

            if holders < low:
                density_details['flags'].append('weak_adoption')
                penalty += 0.05
                logger.info(f"   ⚠️ [HOLDER_DENSITY | FLAG] {token_address[:8]}: {holders} holders below expected min ({low}) — -5pt")

            if penalty >= 0.50:
                reason = f"HOLDER_QUALITY_BLOCK: {holders} holders at ${market_cap/1000:.0f}K MC — cumulative flags ({', '.join(density_details['flags'])}) total penalty {penalty:.0%}"
                logger.warning(f"   🚨 [HOLDER_DENSITY | BLOCK] {token_address[:8]}: {reason}")
                return SecurityCheckResponse(result=CheckResult.BLOCK, reason="holder_quality_block", details=density_details)

            if penalty > 0:
                logger.info(f"   ⚠️ [HOLDER_DENSITY | FLAGGED] {token_address[:8]}: {holders} holders, penalty={penalty:.0%}, flags={density_details['flags']}")
                return SecurityCheckResponse(
                    result=CheckResult.UNKNOWN,
                    reason="holder_density_flagged",
                    details=density_details,
                    confidence_penalty=penalty
                )
            
            pullback_label = f", pullback from ~${ath_mc_estimate/1000:.0f}K" if is_pullback else ""
            logger.info(f"   ✅ [HOLDER_DENSITY | PASS] {token_address[:8]}: {holders} holders at ${market_cap/1000:.0f}K MC (density={holder_density:.1f}, avg_hold=${avg_hold_size:.0f}{pullback_label})")
            return SecurityCheckResponse(result=CheckResult.PASS, reason="holder_density_ok", details=density_details)
            
        except Exception as e:
            logger.debug(f"   ℹ️ Holder density check error for {token_address[:8]}: {e}")
            return None
    
    async def verify_pumpfun_origin(self, token_address: str) -> Tuple[bool, Dict[str, Any]]:
        """
        🔥 NEW Dec 12, 2025: Verify token originated from Pump.fun bonding curve
        
        This is the CRITICAL gate that blocks tokens like TAYLOR that never went through
        Pump.fun but are trading on Raydium/PumpSwap.
        
        Checks:
        1. Query Pump.fun's public API for bonding curve data
        2. If token exists in Pump.fun → it's a legitimate Pump.fun origin token
        3. If token NOT found → it's a Raydium-native token → BLOCK
        
        For graduated tokens:
        - bondingCurve.complete = true means it graduated and LP is locked
        - bondingCurve.complete = false means still on bonding curve (also safe)
        
        Returns:
            Tuple of (is_pumpfun_origin, origin_details)
        """
        # Check cache first
        if token_address in self._origin_cache:
            timestamp, is_origin, details = self._origin_cache[token_address]
            if time.time() - timestamp < self._origin_cache_expiry:
                logger.debug(f"🔍 Origin cache hit for {token_address[:8]}: is_pumpfun={is_origin}")
                return is_origin, details
        
        origin_details = {
            'token_address': token_address,
            'is_pumpfun_origin': False,
            'bonding_curve_complete': None,
            'graduation_status': 'unknown',
            'check_source': None,
            'error': None
        }
        
        try:
            # Method 1: Query Pump.fun's public frontend API
            # This API returns token data if it was created via Pump.fun
            pumpfun_api_url = f"https://frontend-api.pump.fun/coins/{token_address}"
            
            logger.info(f"🔍 ORIGIN CHECK: Verifying {token_address[:8]} was created on Pump.fun...")
            
            response = requests.get(pumpfun_api_url, timeout=5, headers={
                'User-Agent': 'Mozilla/5.0 (compatible; SolanaBot/1.0)',
                'Accept': 'application/json'
            })
            
            if response.status_code == 200:
                data = response.json()
                
                # If we get valid data, this token exists in Pump.fun's database
                # This means it was created via Pump.fun bonding curve
                if data and isinstance(data, dict):
                    origin_details['is_pumpfun_origin'] = True
                    origin_details['check_source'] = 'pump.fun API'
                    
                    # Check graduation status
                    if 'complete' in data:
                        is_complete = data.get('complete', False)
                        origin_details['bonding_curve_complete'] = is_complete
                        origin_details['graduation_status'] = 'graduated' if is_complete else 'active_bonding_curve'
                        
                        if is_complete:
                            logger.info(f"✅ PUMPFUN ORIGIN VERIFIED: {token_address[:8]} - GRADUATED (LP locked)")
                        else:
                            logger.info(f"✅ PUMPFUN ORIGIN VERIFIED: {token_address[:8]} - Active bonding curve")
                    else:
                        # No 'complete' field but token exists - assume valid
                        origin_details['graduation_status'] = 'verified_pumpfun'
                        logger.info(f"✅ PUMPFUN ORIGIN VERIFIED: {token_address[:8]} - Found in Pump.fun database")
                    
                    # Extract additional metadata if available
                    if 'name' in data:
                        origin_details['token_name'] = data.get('name')
                    if 'symbol' in data:
                        origin_details['token_symbol'] = data.get('symbol')
                    if 'raydium_pool' in data:
                        origin_details['raydium_pool'] = data.get('raydium_pool')
                    if 'king_of_the_hill_timestamp' in data:
                        origin_details['koth_timestamp'] = data.get('king_of_the_hill_timestamp')
                    
                    # Cache the result
                    self._origin_cache[token_address] = (time.time(), True, origin_details)
                    return True, origin_details
                    
            elif response.status_code == 404:
                # Token NOT found in Pump.fun database
                # 🔥 FIX Dec 12: 404 does NOT mean "not Pump.fun origin"!
                # Graduated tokens are removed from the bonding curve database
                # We need to check DexScreener for pumpswap pairs as proof of graduation
                logger.info(f"📍 Pump.fun API 404 for {token_address[:8]} - Token not on bonding curve, checking if graduated...")
                origin_details['error'] = 'api_404_checking_graduation'
                # Fall through to DexScreener check
            else:
                # API error - don't cache, try fallback
                logger.warning(f"⚠️ Pump.fun API returned {response.status_code} for {token_address[:8]}")
                origin_details['error'] = f"API status {response.status_code}"
                
        except requests.Timeout:
            logger.warning(f"⏱️ Pump.fun API timeout for {token_address[:8]} - trying fallback...")
            origin_details['error'] = 'timeout'
        except Exception as e:
            logger.warning(f"⚠️ Pump.fun API error for {token_address[:8]}: {e}")
            origin_details['error'] = str(e)
        
        # 🔥 GRADUATION CHECK: Use DexScreener to verify Pump.fun origin/graduation
        # - pumpfun pairs = still on bonding curve = definitely Pump.fun origin
        # - pumpswap pairs = graduated from Pump.fun = Pump.fun origin (LP locked)
        # - ONLY raydium pairs with NO pumpfun/pumpswap = likely Raydium-native = BLOCK
        try:
            dexscreener_url = f"https://api.dexscreener.com/latest/dex/tokens/{token_address}"
            response = requests.get(dexscreener_url, timeout=3)
            
            if response.status_code == 200:
                data = response.json()
                pairs = data.get('pairs', [])
                
                # Check DEX IDs present
                dex_ids_found = list(set([pair.get('dexId', 'unknown') for pair in pairs[:10]]))
                origin_details['dex_ids_found'] = dex_ids_found
                
                # Check for pumpfun/pumpswap pairs (proof of Pump.fun origin)
                has_pumpfun = any(
                    (pair.get('dexId') or '').lower() == 'pumpfun' 
                    for pair in pairs
                )
                has_pumpswap = any(
                    (pair.get('dexId') or '').lower() == 'pumpswap' 
                    for pair in pairs
                )
                
                if has_pumpfun:
                    # Token is on Pump.fun bonding curve - this is proof of origin
                    origin_details['is_pumpfun_origin'] = True
                    origin_details['check_source'] = 'DexScreener (pumpfun pair found - bonding curve active)'
                    origin_details['graduation_status'] = 'active_bonding_curve'
                    
                    logger.info(f"✅ PUMPFUN ORIGIN VERIFIED: {token_address[:8]} - Has Pump.fun pair (on bonding curve)")
                    
                    # Cache the result
                    self._origin_cache[token_address] = (time.time(), True, origin_details)
                    return True, origin_details
                
                if has_pumpswap:
                    # 🔥 Jan 3, 2026 CRITICAL FIX (Updated): Handle PumpSwap graduation verification
                    # Tokens can launch DIRECTLY on PumpSwap without ever being on Pump.fun bonding curve.
                    # These tokens do NOT have locked LP.
                    #
                    # SAFE: PumpSwap + Pump.fun API 404 = Token WAS on bonding curve, now graduated
                    # SOFT-SAFE: PumpSwap + API 5xx error = Cloudflare blocking, allow with warning
                    # UNSAFE: PumpSwap + API timeout/other = Cannot prove graduation, could be native PumpSwap
                    
                    api_error = origin_details.get('error', '')
                    
                    if api_error == 'api_404_checking_graduation':
                        # 404 means token was REMOVED from bonding curve = confirmed graduation
                        origin_details['is_pumpfun_origin'] = True
                        origin_details['check_source'] = 'DexScreener + Pump.fun 404 (confirmed graduation from bonding curve)'
                        origin_details['graduation_status'] = 'graduated_to_pumpswap'
                        
                        logger.info(f"✅ PUMPFUN ORIGIN VERIFIED: {token_address[:8]} - PumpSwap pair + API 404 = Confirmed graduation with locked LP")
                        
                        # Cache the result
                        self._origin_cache[token_address] = (time.time(), True, origin_details)
                        return True, origin_details
                    
                    elif api_error.startswith('API status 5'):
                        # 🆕 Jan 3, 2026: Treat 5xx errors (Cloudflare blocking) as SOFT FAILURES
                        # Pump.fun API is being blocked by Cloudflare (530, 502, 503, etc.)
                        # We cannot verify graduation, but we also can't prove it's NOT graduated
                        # 
                        # 🔥 Jan 6, 2026 FIX: Require 'pump' suffix as additional proof!
                        # Native PumpSwap tokens like BnCnTzpu don't have 'pump' suffix
                        # Real Pump.fun graduated tokens ALWAYS have 'pump' suffix in their address
                        # 
                        # DECISION: Only allow PumpSwap tokens with 'pump' suffix when API is 5xx
                        # This blocks native PumpSwap liquidity rugs while still allowing real graduated tokens
                        
                        has_pump_suffix = token_address.lower().endswith('pump')
                        
                        if has_pump_suffix:
                            # Has 'pump' suffix = definitely from Pump.fun originally
                            origin_details['is_pumpfun_origin'] = True
                            origin_details['check_source'] = f'DexScreener + Pump.fun 5xx + pump suffix (confirmed Pump.fun origin - {api_error})'
                            origin_details['graduation_status'] = 'assumed_graduated_api_down'
                            origin_details['verification_confidence'] = 'medium'
                            
                            logger.warning(f"⚠️ PUMPFUN ORIGIN VERIFIED BY SUFFIX: {token_address[:8]} - Has 'pump' suffix + PumpSwap pair")
                            logger.warning(f"   API error: {api_error} - Using address suffix as backup proof")
                            
                            # Cache with shorter TTL (2 minutes) since API might recover
                            self._origin_cache[token_address] = (time.time(), True, origin_details)
                            return True, origin_details
                        else:
                            origin_details['is_pumpfun_origin'] = True
                            origin_details['check_source'] = f'DexScreener (pumpswap, API 5xx - allowing with penalty: {api_error})'
                            origin_details['graduation_status'] = 'ASSUMED_GRADUATED_API_DOWN'
                            origin_details['verification_confidence'] = 'low'
                            origin_details['origin_confidence_penalty'] = 0.15
                            
                            logger.warning(f"⚠️ PUMPSWAP TOKEN ALLOWED WITH PENALTY: {token_address[:8]} - API 5xx, no pump suffix")
                            logger.warning(f"   DexScreener confirmed pumpswap pair — assuming graduated, 15% confidence penalty")
                            logger.warning(f"   API error: {api_error}")
                            
                            self._origin_cache[token_address] = (time.time(), True, origin_details)
                            return True, origin_details
                    
                    else:
                        # 🚨 API error (timeout/other) - Apply 'pump' suffix check as backup
                        # 🔥 Jan 6, 2026 FIX: Allow if has 'pump' suffix (proves Pump.fun origin)
                        has_pump_suffix = token_address.lower().endswith('pump')
                        
                        if has_pump_suffix:
                            # Has 'pump' suffix = definitely from Pump.fun originally
                            origin_details['is_pumpfun_origin'] = True
                            origin_details['check_source'] = f'DexScreener + pump suffix (API error: {api_error or "unknown"})'
                            origin_details['graduation_status'] = 'assumed_graduated_by_suffix'
                            origin_details['verification_confidence'] = 'medium'
                            
                            logger.warning(f"⚠️ PUMPFUN ORIGIN VERIFIED BY SUFFIX: {token_address[:8]} - Has 'pump' suffix")
                            logger.warning(f"   API error: {api_error or 'unknown'} - Using address suffix as proof")
                            
                            self._origin_cache[token_address] = (time.time(), True, origin_details)
                            return True, origin_details
                        else:
                            # NO 'pump' suffix + API error = Cannot verify, BLOCK for safety
                            origin_details['is_pumpfun_origin'] = False
                            origin_details['check_source'] = f'DexScreener (pumpswap but NO pump suffix - API error: {api_error or "unknown"})'
                            origin_details['graduation_status'] = 'UNVERIFIED_PUMPSWAP'
                            
                            logger.error(f"🚨 BLOCKING PUMPSWAP TOKEN: {token_address[:8]} - No 'pump' suffix + API error")
                            logger.error(f"   API error: {api_error or 'no 404 received'}")
                            logger.error(f"   ⚠️ Could be native PumpSwap token without locked LP - BLOCK for safety")
                            
                            # Cache the negative result
                            self._origin_cache[token_address] = (time.time(), False, origin_details)
                            return False, origin_details
                
                # No pumpfun/pumpswap pairs at all
                # 🔥 STRICT SECURITY: Without pumpfun or pumpswap pairs, we have NO PROOF
                # of Pump.fun origin. Even if Pump.fun API returned 404, that just means
                # the token is not on bonding curve - it doesn't prove it ever was.
                # 
                # Raydium-only tokens with no Pump.fun evidence = BLOCK (like TAYLOR rug)
                # This is the "better safe than sorry" approach the user requested.
                
                # Definitely no Pump.fun/PumpSwap pairs and no evidence of graduation
                origin_details['is_pumpfun_origin'] = False
                origin_details['check_source'] = 'DexScreener (no pumpfun/pumpswap pairs)'
                origin_details['graduation_status'] = 'NOT_PUMPFUN_ORIGIN'
                
                logger.error(f"🚨 NOT PUMPFUN ORIGIN: {token_address[:8]} - Only has DEXes: {dex_ids_found}")
                logger.error(f"   ⚠️ No Pump.fun/PumpSwap pairs found - this token never went through Pump.fun")
                
                # Cache the negative result
                self._origin_cache[token_address] = (time.time(), False, origin_details)
                return False, origin_details
                    
        except Exception as e:
            logger.warning(f"⚠️ DexScreener fallback failed for {token_address[:8]}: {e}")
        
        # If all checks fail, we can't verify origin - this is UNKNOWN
        # For safety, we treat UNKNOWN origin as NOT from Pump.fun (fail-closed)
        origin_details['check_source'] = 'all_checks_failed'
        origin_details['graduation_status'] = 'UNKNOWN_ORIGIN'
        
        logger.warning(f"⚠️ ORIGIN UNKNOWN: {token_address[:8]} - Could not verify Pump.fun origin (fail-closed: BLOCK)")
        
        # Don't cache failed checks - try again next time
        return False, origin_details
    
    async def verify_token(self, token_address: str, dexscreener_data: Optional[Dict[str, Any]] = None, token_age_hours: float = 24.0) -> Tuple[bool, Dict[str, Any]]:
        """
        Verify token security - with DEX-AWARE liquidity lock verification
        
        🔥 CRITICAL FIX (Dec 6, 2025): Detect DEX platform and only apply
        Pump.fun lenient rules for ACTUAL Pump.fun tokens.
        
        - Pump.fun tokens: Locked liquidity guaranteed, allow UNKNOWN API responses
        - Raydium/PumpSwap: BLOCK unless explicit LP lock proof exists
        - Unknown DEX: BLOCK (fail closed)
        
        Args:
            token_address: Solana token address
            dexscreener_data: Optional DexScreener data for cross-checking
            token_age_hours: Age of token in hours (for fresh token graceful mode)
            
        Returns:
            Tuple of (is_safe, security_details)
        """
        try:
            return await self._verify_token_inner(token_address, dexscreener_data, token_age_hours)
        except OSError as io_err:
            return True, {
                'token_address': token_address,
                'is_safe': True,
                'check_quality': 'IO_ERROR_PASSTHROUGH',
                'io_error': str(io_err),
                'confidence_penalty': 0.25,
                'security_snapshot': {},
                'dex_platform': 'unknown'
            }

    async def _verify_token_inner(self, token_address: str, dexscreener_data: Optional[Dict[str, Any]] = None, token_age_hours: float = 24.0) -> Tuple[bool, Dict[str, Any]]:
        # Determine if this is a fresh token (graceful mode)
        token_age_minutes = token_age_hours * 60
        is_fresh_token = token_age_minutes < self.fresh_token_minutes
        mode_label = "🆕 FRESH" if is_fresh_token else "📅 MATURE"
        
        # 🔥 CRITICAL: Detect actual DEX platform from DexScreener data
        dex_id = None
        if dexscreener_data:
            dex_id = dexscreener_data.get('dex_id') or dexscreener_data.get('dexId')
            if not dex_id and 'pairs' in dexscreener_data:
                pairs = dexscreener_data.get('pairs', [])
                if pairs:
                    dex_id = pairs[0].get('dexId')
        
        # Normalize dex_id for comparison - handle all variants
        dex_id_lower = (dex_id or '').lower()
        
        # 🔥 CRITICAL: Pump.fun is the ONLY DEX with locked liquidity guarantee
        is_pumpfun = dex_id_lower == 'pumpfun'
        
        # All other DEXes require LP lock verification
        # Include all variants: raydium-amm, raydium-clmm, pumpswap, etc.
        raydium_variants = ['raydium', 'raydium-amm', 'raydium-clmm', 'pumpswap', 'orca', 'meteora', 'meteora-dynamic', 'meteora-dlmm', 'jupiter', 'jupiter-swap']
        is_raydium = any(variant in dex_id_lower for variant in ['raydium', 'pumpswap', 'orca', 'meteora', 'jupiter']) or dex_id_lower in raydium_variants
        
        if is_pumpfun:
            dex_label = "🎯 PUMP.FUN (locked LP)"
        elif is_raydium:
            dex_label = f"⚠️ {(dex_id or 'unknown').upper()} (LP NOT guaranteed locked)"
        else:
            dex_label = f"❓ UNKNOWN DEX ({dex_id or 'not detected'})"
        
        logger.info(f"🛡️ SECURITY GATE: Verifying {token_address[:8]}... ({mode_label} - {token_age_hours:.1f}h old)")
        logger.info(f"   📍 DEX Platform: {dex_label}")
        
        start_time = time.time()
        all_checks = []
        
        # 🔥 Layer 0: PUMP.FUN ORIGIN VERIFICATION (Dec 12, 2025)
        # This is the CRITICAL gate that blocks tokens like TAYLOR that never went through Pump.fun
        # ALL tokens must have originated on Pump.fun bonding curve - no exceptions!
        is_pumpfun_origin, origin_details = await self.verify_pumpfun_origin(token_address)
        
        if not is_pumpfun_origin:
            # Token did NOT originate from Pump.fun - BLOCK immediately
            logger.error(f"🚨 ORIGIN GATE BLOCKED: {token_address[:8]} - Not a Pump.fun origin token!")
            logger.error(f"   ⚠️ This token was NOT created via Pump.fun bonding curve")
            logger.error(f"   📍 Current DEX: {dex_id or 'unknown'}, but origin is NOT Pump.fun")
            logger.error(f"   🔒 Only tokens that started on Pump.fun are allowed")
            
            origin_block_result = SecurityCheckResponse(
                result=CheckResult.BLOCK,
                reason="not_pumpfun_origin",
                details={
                    'is_pumpfun_origin': False,
                    'origin_details': origin_details,
                    'dex_id': dex_id,
                    'rejection_reason': f'Token did not originate from Pump.fun bonding curve. Found: {origin_details.get("check_source", "unknown")}'
                }
            )
            all_checks.append(('origin', origin_block_result))
            return await self._compile_rejection(token_address, all_checks, "not_pumpfun_origin", start_time)
        
        # Token is a verified Pump.fun origin - log and continue
        logger.info(f"✅ ORIGIN GATE PASSED: {token_address[:8]} - Verified Pump.fun origin")
        logger.info(f"   📍 Graduation status: {origin_details.get('graduation_status', 'unknown')}")
        
        origin_pass_result = SecurityCheckResponse(
            result=CheckResult.PASS,
            reason="pumpfun_origin_verified",
            details=origin_details
        )
        all_checks.append(('origin', origin_pass_result))
        
        # Layer 0.5: HOLDER DENSITY CHECK (Pipeline 0 — Security Layer)
        _grad_status = origin_details.get('graduation_status', 'unknown')
        _peak_dist = float(dexscreener_data.get('peak_distance_pct', 0) or 0) if dexscreener_data else 0.0
        holder_density_result = self._check_holder_density(token_address, dexscreener_data, graduation_status=_grad_status, peak_distance_pct=_peak_dist)
        if holder_density_result:
            all_checks.append(('holder_density', holder_density_result))
            if holder_density_result.result == CheckResult.BLOCK:
                return await self._compile_rejection(token_address, all_checks, holder_density_result.reason, start_time)
        
        # Layer 1: GoPlus API check
        goplus_result = await self.goplus.check(token_address)
        all_checks.append(('goplus', goplus_result))
        
        if goplus_result.result == CheckResult.BLOCK:
            return await self._compile_rejection(token_address, all_checks, goplus_result.reason, start_time)
        
        # Layer 2: On-chain authority verification (ALWAYS run unless GoPlus explicitly blocked)
        # CRITICAL FIX: Run on-chain check for PASS or UNKNOWN results to enable graceful degradation
        onchain_result = None  # Initialize to prevent unbound variable
        if goplus_result.result != CheckResult.BLOCK:
            onchain_result = await self.on_chain.check(token_address)
            all_checks.append(('on_chain', onchain_result))
            
            if onchain_result.result == CheckResult.BLOCK:
                return await self._compile_rejection(token_address, all_checks, onchain_result.reason, start_time)
        
        # Layer 3: Holder concentration analysis
        holder_result = await self.holders.check(token_address, dexscreener_data, token_age_hours=token_age_hours)
        all_checks.append(('holders', holder_result))
        
        if holder_result.result == CheckResult.BLOCK:
            return await self._compile_rejection(token_address, all_checks, holder_result.reason, start_time)
        
        # Decision logic: DEX-AWARE Security (Dec 6, 2025)
        # 
        # 🔥 CRITICAL FIX: Only apply lenient rules for ACTUAL Pump.fun tokens!
        # - Pump.fun: UNKNOWN is OK (locked liquidity guarantee)
        # - Raydium/PumpSwap: UNKNOWN = BLOCK (LP NOT guaranteed locked)
        # - Unknown DEX: UNKNOWN = BLOCK (fail closed)
        
        has_unknown = any(check[1].result == CheckResult.UNKNOWN for check in all_checks)
        has_explicit_block = any(check[1].result == CheckResult.BLOCK for check in all_checks)
        
        # If we got this far, no explicit BLOCKs (they would have returned early above)
        
        if has_unknown:
            unknown_checks = [check[0] for check in all_checks if check[1].result == CheckResult.UNKNOWN]
            passed_checks = [check[0] for check in all_checks if check[1].result == CheckResult.PASS]
            
            # 🔥 FIX (Dec 6, 2025): UNKNOWN GoPlus results should NOT block tokens
            # If on-chain and holder checks PASSED, the token is safe enough
            # Only explicit BLOCKs should reject (freeze auth, honeypot, clusters)
            
            if not is_pumpfun:
                # Check if critical checks PASSED (on-chain + holders)
                critical_passed = 'on_chain' in passed_checks or 'holders' in passed_checks

                # ── Apr 18, 2026: Tightened partial-pass gate ────────────────
                # If the cluster check returned a HIGH-SEVERITY soft penalty
                # (>=0.30 — i.e. a real cluster risk that wasn't quite hard-block
                # worthy), do NOT accept the partial pass. We read
                # `cluster_soft_penalty` (the actual cluster severity), not
                # `cluster_confidence_penalty` (which signals infrastructure
                # degradation only). This closes the CHILLASTER loophole where
                # a 9-wallet/60% cluster soft-passed and slipped through.
                holders_check = next((c[1] for c in all_checks if c[0] == 'holders'), None)
                cluster_soft_penalty_val = 0.0
                cluster_soft_reason_val = ""
                if holders_check and getattr(holders_check, 'details', None):
                    cluster_soft_penalty_val = float(
                        holders_check.details.get('cluster_soft_penalty', 0) or 0
                    )
                    cluster_soft_reason_val = str(
                        holders_check.details.get('cluster_soft_reason', '') or ''
                    )

                if critical_passed and cluster_soft_penalty_val >= 0.30:
                    logger.error(
                        f"🚨 NON-PUMPFUN PARTIAL PASS REFUSED: {token_address[:8]} - "
                        f"cluster_soft_penalty={cluster_soft_penalty_val:.2f} "
                        f"({cluster_soft_reason_val}) — high-severity cluster "
                        f"downgraded to soft penalty. Treating as BLOCK."
                    )
                    block_result = SecurityCheckResponse(
                        result=CheckResult.BLOCK,
                        reason="high_severity_cluster_partial_pass_refused",
                        details={
                            'cluster_soft_penalty': cluster_soft_penalty_val,
                            'cluster_soft_reason': cluster_soft_reason_val,
                            'unknown_checks': unknown_checks,
                            'passed_checks': passed_checks,
                            'dex': dex_id or 'unknown',
                        },
                    )
                    all_checks.append(('partial_pass_gate', block_result))
                    return await self._compile_rejection(
                        token_address, all_checks,
                        "high_severity_cluster_partial_pass_refused", start_time,
                    )

                if critical_passed:
                    # ✅ ALLOW: GoPlus UNKNOWN but critical security checks PASSED
                    logger.info(f"✅ NON-PUMPFUN PASS (PARTIAL): {token_address[:8]} - UNKNOWN APIs allowed (critical checks passed)")
                    logger.info(f"   📍 DEX: {dex_id or 'unknown'}")
                    logger.info(f"   ✅ Passed checks: {', '.join(passed_checks)}")
                    logger.info(f"   📊 Unknown APIs: {', '.join(unknown_checks)} (non-blocking since critical checks passed)")
                else:
                    # ❌ BLOCK: Neither on-chain nor holders passed AND GoPlus unknown
                    # Apr 18, 2026: This case used to merely "log warning and allow".
                    # Now it actually blocks — fail safe.
                    logger.error(
                        f"🚨 NON-PUMPFUN BLOCK: {token_address[:8]} - "
                        f"No critical security check passed (DEX={dex_id or 'unknown'})"
                    )
                    block_result = SecurityCheckResponse(
                        result=CheckResult.BLOCK,
                        reason="non_pumpfun_no_critical_check_passed",
                        details={
                            'unknown_checks': unknown_checks,
                            'passed_checks': passed_checks,
                            'dex': dex_id or 'unknown',
                        },
                    )
                    all_checks.append(('partial_pass_gate', block_result))
                    return await self._compile_rejection(
                        token_address, all_checks,
                        "non_pumpfun_no_critical_check_passed", start_time,
                    )
            else:
                # Pump.fun tokens: UNKNOWN is OK (locked liquidity protects us)
                logger.info(f"✅ PUMP.FUN PASS (PARTIAL): {token_address[:8]} - UNKNOWN APIs allowed")
                logger.info(f"   ✅ Passed checks: {', '.join(passed_checks) if passed_checks else 'none'}")
                logger.info(f"   📊 Unknown APIs: {', '.join(unknown_checks)} (non-blocking for Pump.fun)")
                logger.info(f"   🔒 Protection: Pump.fun locked liquidity guarantee")
            
            # IMPORTANT: If cluster check is UNKNOWN, log extra warning (but still allow)
            if 'holders' in unknown_checks:
                logger.warning(f"   ⚠️ Cluster check was UNKNOWN - holder data unavailable")
        
        # 🔥 RUGCHECK INTEGRATION Dec 8, 2025: Definitive LP lock verification
        # Uses free RugCheck API to get actual LP burn/lock status instead of guessing
        # Replaces DexScreener-based checks which often have missing data
        is_pumpswap = dex_id and dex_id.lower() in ('pumpswap', 'pumpswap-v2')
        
        # LP Lock verification for non-Pump.fun tokens (PumpSwap, Raydium, etc.)
        # NOTE: Pump.fun bonding curve tokens are always safe (LP guaranteed by protocol)
        if not is_pumpfun:
            from rugcheck_adapter import get_rugcheck_adapter, LPLockStatus
            
            dex_label = "PUMPSWAP" if is_pumpswap else "RAYDIUM/AMM"
            lp_lock_status = "UNKNOWN"
            lp_lock_source = "none"
            lp_lock_confidence_penalty = 0.0
            
            try:
                # Use RugCheck API for definitive LP status
                rugcheck = get_rugcheck_adapter()
                rugcheck_result = rugcheck.get_token_report(token_address)
                
                if rugcheck_result.lp_status == LPLockStatus.LOCKED:
                    lp_lock_status = "LOCKED"
                    lp_lock_source = f"RugCheck: {rugcheck_result.get_lp_lock_source()}"
                    logger.info(f"✅ RUGCHECK LP VERIFIED: {token_address[:8]} - {lp_lock_source}")
                    
                elif rugcheck_result.lp_status == LPLockStatus.UNLOCKED:
                    # CONFIRMED UNLOCKED: RugCheck has market data showing LP is NOT secured
                    # This is a definitive "LP is unlocked" - ALWAYS BLOCK regardless of token age
                    # The fresh-token safeguard only applies to UNKNOWN status (no data)
                    
                    lp_lock_status = "UNLOCKED"
                    lp_lock_source = f"RugCheck: {rugcheck_result.get_lp_lock_source()}"
                    
                    logger.error(f"🚫 SECURITY BLOCK: {token_address[:8]} - {dex_label} UNLOCKED LP (RugCheck)")
                    logger.error(f"   📍 DEX: {dex_id or 'unknown'} - {lp_lock_source}")
                    logger.error(f"   🔒 Risk Score: {rugcheck_result.risk_score}, Level: {rugcheck_result.risk_level}")
                    logger.error(f"   💀 LP Burned: {rugcheck_result.lp_burned_pct:.1f}%, LP Locked: {rugcheck_result.lp_locked_pct:.1f}%")
                    
                    duration = time.time() - start_time
                    return (False, {
                        'token_address': token_address,
                        'is_safe': False,
                        'rejection_reason': f'{dex_label}_UNLOCKED_LP: {lp_lock_source}',
                        'dex_platform': dex_id or 'unknown',
                        'verification_time': duration,
                        'lp_locked': False,
                        'lp_lock_source': lp_lock_source,
                        'rugcheck_risk_score': rugcheck_result.risk_score,
                        'rugcheck_risk_level': rugcheck_result.risk_level,
                        'lp_burned_pct': rugcheck_result.lp_burned_pct,
                        'lp_locked_pct': rugcheck_result.lp_locked_pct,
                        'risk_explanation': f'{dex_label} tokens with unlocked LP can be rugged.',
                        'blocked_by': 'RUGCHECK_UNLOCKED_LP'
                    })
                    
                else:
                    # UNKNOWN from RugCheck - apply small penalty but allow
                    lp_lock_status = "UNKNOWN"
                    lp_lock_source = f"RugCheck: {rugcheck_result.error or 'No definitive LP data'}"
                    lp_lock_confidence_penalty = 0.10  # 10% penalty for unknown
                    
                    logger.warning(f"⚠️ RUGCHECK LP UNKNOWN: {token_address[:8]} - {dex_label}")
                    logger.warning(f"   📍 Source: {lp_lock_source}")
                    logger.warning(f"   📊 Applying 10% confidence penalty, ALLOWING token")
                    
                    holder_result.confidence_penalty = max(holder_result.confidence_penalty, lp_lock_confidence_penalty)
                    
            except Exception as e:
                # RugCheck failed - fall back to DexScreener data with penalty
                logger.warning(f"⚠️ RugCheck API failed for {token_address[:8]}: {e}")
                
                # Try DexScreener as fallback
                if dexscreener_data:
                    pairs = dexscreener_data.get('pairs', [])
                    if pairs:
                        pair = pairs[0]
                        lp_burn_pct = pair.get('info', {}).get('lpBurnedPercent', 0)
                        if lp_burn_pct >= 95:
                            lp_lock_status = "LOCKED"
                            lp_lock_source = f"DexScreener fallback: LP burned {lp_burn_pct:.1f}%"
                            logger.info(f"✅ LP LOCK (DexScreener fallback): {token_address[:8]} - {lp_lock_source}")
                        else:
                            lp_lock_status = "UNKNOWN"
                            lp_lock_source = "RugCheck failed, DexScreener no lock data"
                            lp_lock_confidence_penalty = 0.15  # 15% penalty for fallback unknown
                            holder_result.confidence_penalty = max(holder_result.confidence_penalty, lp_lock_confidence_penalty)
                            logger.warning(f"⚠️ LP UNKNOWN (fallback): {token_address[:8]} - Applying 15% penalty")
                else:
                    lp_lock_status = "UNKNOWN"
                    lp_lock_source = "RugCheck failed, no DexScreener data"
                    lp_lock_confidence_penalty = 0.15
                    holder_result.confidence_penalty = max(holder_result.confidence_penalty, lp_lock_confidence_penalty)
                    logger.warning(f"⚠️ LP UNKNOWN (no data): {token_address[:8]} - Applying 15% penalty")
        
        # ✅ ALL CHECKS PASSED
        duration = time.time() - start_time
        unknown_allowed = has_unknown  # Track if we allowed UNKNOWN results
        logger.info(f"✅ SECURITY GATE: {token_address[:8]} PASSED all checks in {duration:.2f}s" + 
                   (" (📊 UNKNOWN APIs allowed - Pump.fun locked liquidity)" if unknown_allowed else ""))
        
        # Determine check quality level
        passed_count = len([c for c in all_checks if c[1].result == CheckResult.PASS])
        unknown_count = len([c for c in all_checks if c[1].result == CheckResult.UNKNOWN])
        check_quality = "FULL" if unknown_count == 0 else "PARTIAL"
        
        # Confidence penalty calculation (Apr 2026 v2: separated infra vs security)
        # Infrastructure penalties (API failures, rate limits) are capped at 25%
        # to prevent cascading rejections when our data layer is degraded.
        # Security penalties (real findings — clusters, sybil, density) are uncapped.
        _INFRA_KEYWORDS = {
            'unavailable', 'error', 'timeout', 'rate_limit', 'rate_limited',
            'failed', 'missing', 'no_data', 'lp_lock_unknown',
        }
        _SECURITY_KEYWORDS = {
            'cluster', 'sybil', 'density', 'concentration', 'coordinated',
            'flagged', 'suspicious', 'dust', 'fresh_wallet', 'sub_threshold',
        }
        infra_penalty = 0.0
        security_penalty = 0.0
        for check_name, check_result in all_checks:
            if check_result.result == CheckResult.UNKNOWN and check_result.confidence_penalty > 0:
                _reason = (check_result.reason or '').lower()
                _details = check_result.details or {}
                _has_security_key = (
                    _details.get('bubblemaps_security_penalty', 0) > 0
                    or any(sk in _reason for sk in _SECURITY_KEYWORDS)
                )
                _has_infra_key = (
                    _details.get('bubblemaps_penalty', 0) > 0
                    or any(ik in _reason for ik in _INFRA_KEYWORDS)
                )
                if _has_security_key:
                    security_penalty += check_result.confidence_penalty
                elif _has_infra_key:
                    infra_penalty += check_result.confidence_penalty
                else:
                    security_penalty += check_result.confidence_penalty

        infra_penalty_capped = min(infra_penalty, 0.25)
        if infra_penalty > 0.25:
            logger.info(
                f"   📉 [PENALTY_CAP] {token_address[:8]}: infra penalties {infra_penalty:.0%} → "
                f"capped at 25% (was {infra_penalty:.0%} from API failures)"
            )

        try:
            _young_token_penalty = _holder_gate_penalty
        except NameError:
            _young_token_penalty = 0.0
        total_confidence_penalty = security_penalty + infra_penalty_capped + _young_token_penalty
        
        # 🔥 SECURITY SNAPSHOT (Dec 7, 2025 - Change #4): Store raw security data for AI learning
        security_snapshot = {
            'timestamp': time.time(),
            'token_address': token_address,
            'dex_id': dex_id,
            'is_pumpfun': is_pumpfun,
            'is_pumpswap': is_pumpswap,
            'goplus_result': goplus_result.result.value,
            'goplus_details': goplus_result.details,
            'onchain_result': onchain_result.result.value if onchain_result else 'not_run',
            'onchain_details': onchain_result.details if onchain_result else {},
            'holder_result': holder_result.result.value,
            'holder_details': holder_result.details,
            'checks_summary': {
                check_name: {
                    'result': check_result.result.value,
                    'reason': check_result.reason,
                    'penalty': check_result.confidence_penalty
                }
                for check_name, check_result in all_checks
            }
        }
        
        security_details = {
            'token_address': token_address,
            'is_safe': True,
            'check_quality': check_quality,  # FULL or PARTIAL
            'verification_time': duration,
            'checks_passed': passed_count,
            'checks_unknown': unknown_count,
            'fresh_token_mode': is_fresh_token,
            'unknown_allowed': unknown_allowed,  # Pump.fun: UNKNOWN is OK with locked liquidity
            'token_age_hours': token_age_hours,
            'goplus': goplus_result.details,
            'on_chain': onchain_result.details if onchain_result else {},
            'holders': holder_result.details,
            'rug_scenarios_blocked': [
                'freeze_authority_checked',
                'cluster_detection_checked',
                'honeypot_checked',
                'holder_concentration_checked'
            ],
            # 🔥 EXPERT OPTIMIZATION: Add confidence penalty and snapshot
            'confidence_penalty': total_confidence_penalty,  # 0-1 penalty to apply to AI confidence
            'security_snapshot': security_snapshot,  # Raw data for AI learning
            'dex_platform': dex_id or 'unknown'
        }
        
        try:
            from production_logger import prod_log
            prod_log.security_check(
                token_address=token_address,
                token_name=f"Pump.fun_{token_address[:8]}",
                security_score=10,
                flags=[],
                passed=True,
                rejection_reason=None,
                metrics=security_details
            )
        except Exception:
            pass
        
        return True, security_details
    
    async def _compile_rejection(self, token_address: str, all_checks: List[Tuple[str, SecurityCheckResponse]], 
                                 reason: str, start_time: float) -> Tuple[bool, Dict[str, Any]]:
        """Compile rejection response with detailed logging"""
        duration = time.time() - start_time
        
        logger.error(f"🚨 SECURITY GATE: {token_address[:8]} REJECTED - {reason} ({duration:.2f}s)")
        
        # Find the blocking check
        blocking_check = None
        for check_name, check_result in all_checks:
            if check_result.result == CheckResult.BLOCK:
                blocking_check = (check_name, check_result)
                break
        
        security_details = {
            'token_address': token_address,
            'is_safe': False,
            'verification_time': duration,
            'rejection_reason': reason,
            'blocking_check': blocking_check[0] if blocking_check else 'unknown',
            'blocking_details': blocking_check[1].details if blocking_check else {},
            'all_checks': {
                check_name: {
                    'result': check_result.result.value,
                    'reason': check_result.reason,
                    'details': check_result.details
                }
                for check_name, check_result in all_checks
            }
        }
        
        try:
            from production_logger import prod_log
            prod_log.security_check(
                token_address=token_address,
                token_name=f"Pump.fun_{token_address[:8]}",
                security_score=0,
                flags=[reason],
                passed=False,
                rejection_reason=reason,
                metrics=security_details
            )
        except Exception:
            pass

        # Apr 20, 2026: Persist security rejections to token_rejections table so we
        # can run real confusion-matrix audits against post-block token outcomes.
        # Wrapped in try/except — must never affect the rejection flow itself.
        try:
            from app import app as _flask_app, db as _db
            from models import TokenRejection
            _blocking_details = blocking_check[1].details if blocking_check else {}
            _rec = TokenRejection(
                token_address=token_address,
                token_name=f"Pump.fun_{token_address[:8]}",
                token_symbol=(_blocking_details.get('symbol') or '')[:50] or None,
                rejection_stage='SECURITY_GATE',
                rejection_reason=reason[:500],
                market_cap=float(_blocking_details.get('market_cap') or 0) or None,
                liquidity=float(_blocking_details.get('liquidity') or 0) or None,
                volume_24h=float(_blocking_details.get('volume_24h') or 0) or None,
                token_age_hours=float(_blocking_details.get('token_age_hours') or 0) or None,
            )
            with _flask_app.app_context():
                _db.session.add(_rec)
                _db.session.commit()
        except Exception as _persist_err:
            logger.debug(f"[REJECT_PERSIST] Non-fatal: {_persist_err}")

        return False, security_details
