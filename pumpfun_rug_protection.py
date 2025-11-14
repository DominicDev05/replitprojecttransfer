#!/usr/bin/env python3
"""
PUMP.FUN RUG PROTECTION - PRODUCTION READY
===========================================

Prevents the ONLY 4 remaining rug scenarios for Pump.fun tokens:
1. Mint authority not revoked → dev can mint infinite tokens
2. Freeze authority not revoked → dev can freeze wallets  
3. Honeypot (cannot sell)
4. Large dev wallet allocation → dev dumps supply

Uses GoPlus API + Helius RPC with fail-closed security.
"""

import os
import logging
import aiohttp
import asyncio
from typing import Dict, Any, Optional, Tuple

logger = logging.getLogger(__name__)


class PumpFunRugProtection:
    """
    Production-ready rug protection for Pump.fun tokens
    
    Security Thresholds:
    - Mint authority: Must be null (HARD BLOCK)
    - Freeze authority: Must be null (HARD BLOCK)  
    - Honeypot: Must be '0' (HARD BLOCK)
    - Top holder: Max 25% (HARD BLOCK)
    - Top 5 holders: Max 60% (HARD BLOCK)
    """
    
    def __init__(self):
        self.goplus_api_key = os.environ.get('GOPLUS_API_KEY', '')
        self.helius_api_key = os.environ.get('HELIUS_API_KEY', '')
        self.helius_rpc = f"https://rpc.helius.xyz/?api-key={self.helius_api_key}"
        
        # Security thresholds
        self.max_top_holder_pct = 0.25  # 25%
        self.max_top5_pct = 0.60  # 60%
        
        logger.info("🛡️ Pump.fun Rug Protection initialized")
        logger.info(f"   Thresholds: Top holder ≤25%, Top 5 ≤60%")
    
    async def verify_token(self, token_address: str, dexscreener_data: Optional[Dict[str, Any]] = None) -> Tuple[bool, Dict[str, Any]]:
        """
        Verify Pump.fun token is rug-proof
        
        Args:
            token_address: Solana token address
            dexscreener_data: Optional DexScreener data
            
        Returns:
            Tuple of (is_safe, details)
        """
        logger.info(f"🛡️ RUG CHECK: {token_address[:8]}...")
        
        try:
            async with aiohttp.ClientSession() as session:
                # Run checks in parallel for performance
                goplus_task = self._check_goplus(session, token_address)
                helius_task = self._check_holders_helius(session, token_address)
                
                goplus_result, helius_result = await asyncio.gather(
                    goplus_task, helius_task, return_exceptions=True
                )
                
                # Handle exceptions
                if isinstance(goplus_result, Exception):
                    logger.error(f"❌ GoPlus check failed: {goplus_result}")
                    goplus_result = (False, f"goplus_error: {type(goplus_result).__name__}")
                
                if isinstance(helius_result, Exception):
                    logger.error(f"❌ Helius check failed: {helius_result}")
                    helius_result = (False, f"helius_error: {type(helius_result).__name__}")
                
                # Unpack results
                goplus_safe, goplus_reason = goplus_result
                helius_safe, helius_reason = helius_result
                
                # Final decision: BOTH must pass
                is_safe = goplus_safe and helius_safe
                
                # Compile risk factors and block reason
                risk_flags = []
                block_reason = None
                
                if not goplus_safe:
                    risk_flags.append(goplus_reason)
                    if not block_reason:
                        block_reason = goplus_reason
                
                if not helius_safe:
                    risk_flags.append(helius_reason)
                    if not block_reason:
                        block_reason = helius_reason
                
                # Match standard security details structure for downstream compatibility
                details = {
                    'token_address': token_address,
                    'is_safe': is_safe,
                    'source': 'pumpfun_rug_protection',
                    'security_score': 10 if is_safe else 0,
                    'security_summary': f"Pump.fun Rug Check: {'PASSED' if is_safe else 'FAILED'}",
                    'risk_flags': risk_flags,
                    'block_reason': block_reason,
                    'goplus_check': {'safe': goplus_safe, 'reason': goplus_reason},
                    'holder_check': {'safe': helius_safe, 'reason': helius_reason},
                    'rug_scenarios_checked': [
                        'mint_authority_revoked',
                        'freeze_authority_revoked',
                        'no_honeypot',
                        'dev_wallet_concentration'
                    ],
                    'thresholds': {
                        'max_top_holder': f"{self.max_top_holder_pct:.0%}",
                        'max_top5': f"{self.max_top5_pct:.0%}"
                    }
                }
                
                if is_safe:
                    logger.info(f"✅ RUG CHECK PASSED: {token_address[:8]}")
                else:
                    logger.error(f"🚨 RUG CHECK FAILED: {token_address[:8]} - {block_reason}")
                
                return is_safe, details
                
        except Exception as e:
            logger.error(f"❌ Rug protection check failed: {e}")
            # Return standardized structure even on exception
            return False, {
                'token_address': token_address,
                'is_safe': False,
                'source': 'pumpfun_rug_protection',
                'security_score': 0,
                'security_summary': f"Pump.fun Rug Check: EXCEPTION",
                'risk_flags': [f"exception_{type(e).__name__}"],
                'block_reason': f"rug_protection_exception: {type(e).__name__}",
                'error': str(e),
                'rug_scenarios_checked': [
                    'mint_authority_revoked',
                    'freeze_authority_revoked',
                    'no_honeypot',
                    'dev_wallet_concentration'
                ]
            }
    
    async def _check_goplus(self, session: aiohttp.ClientSession, token_address: str) -> Tuple[bool, str]:
        """
        Check mint/freeze authority and honeypot via GoPlus API
        
        Returns:
            Tuple of (is_safe, reason)
        """
        try:
            url = "https://api.gopluslabs.io/api/v1/solana/token_security"
            params = {'contract_addresses': token_address}
            headers = {}
            if self.goplus_api_key:
                headers['Authorization'] = f'Bearer {self.goplus_api_key}'
            
            async with session.get(url, params=params, headers=headers, timeout=aiohttp.ClientTimeout(total=5)) as response:
                if response.status != 200:
                    return (False, f"goplus_api_error_{response.status}")
                
                data = await response.json()
                
                if 'result' not in data or token_address not in data['result']:
                    return (False, "no_goplus_data")
                
                token_data = data['result'][token_address]
                
                # CHECK 1: Mint authority must be revoked
                mint_authority = token_data.get('mint_authority')
                if not self._is_authority_revoked(mint_authority):
                    return (False, f"mint_authority_not_revoked: {mint_authority}")
                
                # CHECK 2: Freeze authority must be revoked
                freeze_authority = token_data.get('freeze_authority')
                if not self._is_authority_revoked(freeze_authority):
                    return (False, f"freeze_authority_not_revoked: {freeze_authority}")
                
                # CHECK 3: Not a honeypot
                is_honeypot = str(token_data.get('is_honeypot', '0'))
                if is_honeypot == '1':
                    return (False, "honeypot_detected")
                
                # CHECK 4: Can sell all
                can_sell = str(token_data.get('can_sell_all', '1'))
                if can_sell != '1':
                    return (False, "cannot_sell_all")
                
                return (True, "goplus_passed")
                
        except asyncio.TimeoutError:
            return (False, "goplus_timeout")
        except Exception as e:
            return (False, f"goplus_exception: {type(e).__name__}")
    
    async def _check_holders_helius(self, session: aiohttp.ClientSession, token_address: str) -> Tuple[bool, str]:
        """
        Check holder concentration via Helius RPC
        
        CRITICAL: Uses ACTUAL total supply from mint account, not just sum of largest accounts
        
        Returns:
            Tuple of (is_safe, reason)
        """
        try:
            # STEP 1: Get mint account info for decimals AND total supply
            mint_info = await self._get_mint_info(session, token_address)
            if not mint_info:
                return (False, "no_mint_info")
            
            decimals = mint_info.get('decimals', 9)
            supply_str = mint_info.get('supply')
            
            if not supply_str:
                return (False, "no_supply_data")
            
            # Convert supply to actual number (accounting for decimals)
            total_supply_raw = int(supply_str)
            if total_supply_raw == 0:
                return (False, "zero_total_supply")
            
            # STEP 2: Get largest token accounts
            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getTokenLargestAccounts",
                "params": [token_address]
            }
            
            async with session.post(self.helius_rpc, json=payload, timeout=aiohttp.ClientTimeout(total=5)) as response:
                if response.status != 200:
                    return (False, f"helius_api_error_{response.status}")
                
                data = await response.json()
                
                if 'result' not in data or 'value' not in data['result']:
                    return (False, "no_holder_data")
                
                largest_accounts = data['result']['value']
                
                if not largest_accounts or len(largest_accounts) == 0:
                    return (False, "no_largest_accounts")
                
                # STEP 3: Calculate percentages using ACTUAL total supply
                amounts = [int(acc.get('amount', 0)) for acc in largest_accounts]
                
                # Check top holder percentage (vs ACTUAL total supply)
                top_holder_pct = amounts[0] / total_supply_raw if len(amounts) > 0 else 0
                if top_holder_pct > self.max_top_holder_pct:
                    return (False, f"top_holder_exceeds_threshold: {top_holder_pct:.1%} > {self.max_top_holder_pct:.0%}")
                
                # Check top 5 combined percentage (vs ACTUAL total supply)
                top5_amount = sum(amounts[:5]) if len(amounts) >= 5 else sum(amounts)
                top5_pct = top5_amount / total_supply_raw
                if top5_pct > self.max_top5_pct:
                    return (False, f"top5_exceeds_threshold: {top5_pct:.1%} > {self.max_top5_pct:.0%}")
                
                logger.info(f"✅ Holder check: top1={top_holder_pct:.1%}, top5={top5_pct:.1%} (supply={total_supply_raw})")
                return (True, f"holders_passed (top1:{top_holder_pct:.1%}, top5:{top5_pct:.1%})")
                
        except asyncio.TimeoutError:
            return (False, "helius_timeout")
        except Exception as e:
            logger.error(f"Holder check exception: {e}")
            return (False, f"helius_exception: {type(e).__name__}")
    
    async def _get_mint_info(self, session: aiohttp.ClientSession, token_address: str) -> Optional[Dict[str, Any]]:
        """Get mint account info for decimals"""
        try:
            payload = {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "getAccountInfo",
                "params": [token_address, {"encoding": "jsonParsed"}]
            }
            
            async with session.post(self.helius_rpc, json=payload, timeout=aiohttp.ClientTimeout(total=3)) as response:
                if response.status == 200:
                    data = await response.json()
                    if 'result' in data and data['result'] and data['result']['value']:
                        parsed = data['result']['value'].get('data', {}).get('parsed', {})
                        return parsed.get('info', {})
            return None
        except:
            return None
    
    def _is_authority_revoked(self, authority) -> bool:
        """
        Check if authority is revoked (null/empty/zero)
        
        ANY non-null value = NOT revoked = UNSAFE
        """
        return (
            authority is None or
            authority == '' or
            authority == '0' or
            authority == 0 or
            str(authority).lower() == 'null' or
            str(authority).lower() == 'none'
        )


# Async helper for integration
async def verify_pumpfun_token(token_address: str, dexscreener_data: Optional[Dict[str, Any]] = None) -> Tuple[bool, Dict[str, Any]]:
    """
    Async helper to verify a Pump.fun token
    
    Args:
        token_address: Solana token address
        dexscreener_data: Optional DexScreener data
        
    Returns:
        Tuple of (is_safe, details)
    """
    protector = PumpFunRugProtection()
    return await protector.verify_token(token_address, dexscreener_data)
