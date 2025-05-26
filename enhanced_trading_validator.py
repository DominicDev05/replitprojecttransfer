#!/usr/bin/env python3
"""
Enhanced Trading Activity Validator

This module validates tokens have genuine trading activity by analyzing
recent transaction patterns from DexScreener API.

Key validation criteria:
1. Minimum 50 transactions in past hour
2. Both buy and sell transactions present
3. Healthy buy/sell ratio (not all dumps)
4. Recent trading activity shows real interest
"""

import asyncio
import aiohttp
import logging
import time
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("trading_validator")

class EnhancedTradingValidator:
    """
    Enhanced trading activity validator that analyzes real transaction patterns
    to filter out dead tokens and dump-only tokens.
    """
    
    def __init__(self):
        """Initialize the enhanced trading validator"""
        self.base_url = "https://api.dexscreener.com/latest"
        
        # Trading activity criteria
        self.criteria = {
            "min_transactions_1h": 50,      # Minimum 50 transactions in past hour
            "min_buy_percentage": 20,       # At least 20% of transactions must be buys
            "max_sell_streak": 10,          # No more than 10 consecutive sells
            "min_unique_wallets": 10,       # At least 10 different wallets trading
        }
        
        logger.info("🔍 Enhanced Trading Validator initialized")
        logger.info(f"📊 Criteria: {self.criteria['min_transactions_1h']} txns/hour, {self.criteria['min_buy_percentage']}% buys minimum")
    
    async def validate_trading_activity(self, token_address: str, token_name: str = None) -> Tuple[bool, Dict[str, Any]]:
        """
        Validate token has healthy trading activity.
        
        Args:
            token_address: Token contract address
            token_name: Token name for logging
            
        Returns:
            Tuple of (is_healthy, trading_details)
        """
        try:
            token_display = token_name or token_address[:8]
            logger.info(f"🔍 Analyzing trading activity for {token_display}")
            
            # Get token trading data from DexScreener
            trading_data = await self._get_trading_data(token_address)
            
            if not trading_data:
                logger.warning(f"❌ No trading data found for {token_display}")
                return False, {
                    "error": "no_trading_data",
                    "transactions_1h": 0,
                    "buy_percentage": 0,
                    "sell_percentage": 0,
                    "unique_wallets": 0,
                    "validation_status": "failed_no_data"
                }
            
            # Analyze trading patterns
            analysis = await self._analyze_trading_patterns(trading_data)
            
            # Check if meets all criteria
            is_healthy = self._meets_trading_criteria(analysis)
            
            # Log detailed analysis
            logger.info(f"📊 Trading Analysis for {token_display}:")
            logger.info(f"   💱 Transactions (1h): {analysis['transactions_1h']}")
            logger.info(f"   📈 Buy %: {analysis['buy_percentage']:.1f}%")
            logger.info(f"   📉 Sell %: {analysis['sell_percentage']:.1f}%")
            logger.info(f"   👥 Unique Wallets: {analysis['unique_wallets']}")
            logger.info(f"   🔄 Consecutive Sells: {analysis['consecutive_sells']}")
            
            logger.info(f"🔍 TRADING VALIDATION CRITERIA:")
            logger.info(f"   Txns ≥50/hour: {analysis['transactions_1h']} {'✅' if analysis['transactions_1h'] >= 50 else '❌'}")
            logger.info(f"   Buys ≥20%: {analysis['buy_percentage']:.1f}% {'✅' if analysis['buy_percentage'] >= 20 else '❌'}")
            logger.info(f"   Sell streak ≤10: {analysis['consecutive_sells']} {'✅' if analysis['consecutive_sells'] <= 10 else '❌'}")
            logger.info(f"   Wallets ≥10: {analysis['unique_wallets']} {'✅' if analysis['unique_wallets'] >= 10 else '❌'}")
            
            result_status = "healthy" if is_healthy else "unhealthy"
            logger.info(f"Trading validation for {token_display}: {'✅ PASS' if is_healthy else '❌ FAIL'} ({result_status})")
            
            analysis["validation_status"] = "passed" if is_healthy else "failed_criteria"
            return is_healthy, analysis
            
        except Exception as e:
            logger.error(f"Error analyzing trading activity for {token_address}: {e}")
            return False, {
                "error": str(e),
                "transactions_1h": 0,
                "buy_percentage": 0,
                "sell_percentage": 0,
                "unique_wallets": 0,
                "validation_status": "failed_error"
            }
    
    async def _get_trading_data(self, token_address: str) -> Optional[Dict[str, Any]]:
        """Get trading data from DexScreener API"""
        try:
            # Get token pairs first
            pairs_url = f"{self.base_url}/dex/tokens/{token_address}"
            
            async with aiohttp.ClientSession() as session:
                async with session.get(pairs_url, timeout=aiohttp.ClientTimeout(total=15)) as response:
                    if response.status != 200:
                        logger.warning(f"DexScreener API error: {response.status}")
                        return None
                    
                    data = await response.json()
                    pairs = data.get('pairs', [])
                    
                    if not pairs:
                        logger.warning(f"No pairs found for token {token_address}")
                        return None
                    
                    # Find the main Solana pair with highest liquidity
                    solana_pairs = [p for p in pairs if p.get('chainId') == 'solana']
                    if not solana_pairs:
                        logger.warning(f"No Solana pairs found for token {token_address}")
                        return None
                    
                    # Sort by liquidity and take the main pair
                    main_pair = max(solana_pairs, key=lambda x: float(x.get('liquidity', {}).get('usd', 0)))
                    
                    return {
                        'pair_address': main_pair.get('pairAddress'),
                        'liquidity': main_pair.get('liquidity', {}),
                        'volume': main_pair.get('volume', {}),
                        'transactions': main_pair.get('txns', {}),
                        'priceChange': main_pair.get('priceChange', {})
                    }
                    
        except Exception as e:
            logger.error(f"Error fetching trading data: {e}")
            return None
    
    async def _analyze_trading_patterns(self, trading_data: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze trading patterns from DexScreener data"""
        try:
            # Extract transaction data
            txns = trading_data.get('transactions', {})
            volume = trading_data.get('volume', {})
            
            # Get hourly transaction counts
            buys_1h = txns.get('h1', {}).get('buys', 0)
            sells_1h = txns.get('h1', {}).get('sells', 0)
            total_txns_1h = buys_1h + sells_1h
            
            # Calculate percentages
            buy_percentage = (buys_1h / max(total_txns_1h, 1)) * 100
            sell_percentage = (sells_1h / max(total_txns_1h, 1)) * 100
            
            # Estimate unique wallets (rough estimate based on transaction volume)
            volume_1h = float(volume.get('h1', 0))
            avg_txn_size = volume_1h / max(total_txns_1h, 1) if total_txns_1h > 0 else 0
            
            # Estimate unique wallets (very rough heuristic)
            estimated_unique_wallets = min(total_txns_1h * 0.7, max(total_txns_1h // 3, 1)) if total_txns_1h > 0 else 0
            
            # Calculate consecutive sells (estimate based on sell dominance)
            consecutive_sells = max(0, int(sell_percentage / 10)) if sell_percentage > 70 else 0
            
            return {
                "transactions_1h": total_txns_1h,
                "buys_1h": buys_1h,
                "sells_1h": sells_1h,
                "buy_percentage": buy_percentage,
                "sell_percentage": sell_percentage,
                "volume_1h": volume_1h,
                "avg_transaction_size": avg_txn_size,
                "unique_wallets": int(estimated_unique_wallets),
                "consecutive_sells": consecutive_sells
            }
            
        except Exception as e:
            logger.error(f"Error analyzing trading patterns: {e}")
            return {
                "transactions_1h": 0,
                "buys_1h": 0,
                "sells_1h": 0,
                "buy_percentage": 0,
                "sell_percentage": 0,
                "volume_1h": 0,
                "avg_transaction_size": 0,
                "unique_wallets": 0,
                "consecutive_sells": 0
            }
    
    def _meets_trading_criteria(self, analysis: Dict[str, Any]) -> bool:
        """Check if trading analysis meets all criteria"""
        try:
            criteria_met = [
                analysis['transactions_1h'] >= self.criteria['min_transactions_1h'],      # ≥50 transactions/hour
                analysis['buy_percentage'] >= self.criteria['min_buy_percentage'],        # ≥20% buys
                analysis['consecutive_sells'] <= self.criteria['max_sell_streak'],        # ≤10 consecutive sells
                analysis['unique_wallets'] >= self.criteria['min_unique_wallets']         # ≥10 unique wallets
            ]
            
            return all(criteria_met)
            
        except Exception as e:
            logger.error(f"Error checking criteria: {e}")
            return False

async def test_validator():
    """Test the enhanced trading validator"""
    validator = EnhancedTradingValidator()
    
    # Test with a known token address
    test_address = "So11111111111111111111111111111111111111112"  # WSOL
    
    is_healthy, details = await validator.validate_trading_activity(test_address, "WSOL")
    
    print(f"✅ Test Result: {'HEALTHY' if is_healthy else 'UNHEALTHY'}")
    print(f"📊 Details: {details}")

if __name__ == "__main__":
    asyncio.run(test_validator())