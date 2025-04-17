"""
Initial Token Filtering Module

Filters discovered tokens based on initial criteria before detailed verification.
"""

import time
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Set, Tuple

from solana_token_discovery.config.settings import settings
from solana_token_discovery.utils.logger import Logger
from solana_token_discovery.models.schemas import Token, TokenStatus, PipelineStage, AuditLog, TokenSnapshot, RejectionReason
from solana_token_discovery.database.mongodb.client import mongodb_client
from solana_token_discovery.api.birdeye.client import BirdEyeAPIClient
from solana_token_discovery.api.solscan.client import SolScanAPIClient

logger = Logger("filtering")

class TokenFiltering:
    """
    Initial token filtering to quickly eliminate tokens that don't meet
    basic criteria before more detailed verification.
    """
    
    def __init__(self):
        """Initialize the token filtering component"""
        self.birdeye_client = BirdEyeAPIClient(pipeline="discovery")
        self.solscan_client = SolScanAPIClient(pipeline="discovery")
        self.db = mongodb_client
        
        # Initialize filtering criteria from settings
        self.min_liquidity_usd = settings.pipeline.min_liquidity_usd
        self.max_liquidity_usd = settings.pipeline.max_liquidity_usd
        self.min_market_cap_usd = settings.pipeline.min_market_cap_usd
        self.max_market_cap_usd = settings.pipeline.max_market_cap_usd
        self.min_volume_24h_usd = settings.pipeline.min_volume_24h_usd
        self.max_pair_age_hours = settings.pipeline.max_pair_age_hours
        
        # Cache for tokens that were already checked
        self.checked_tokens: Set[str] = set()
        
        logger.info("Initialized token filtering component", 
                   min_liquidity_usd=self.min_liquidity_usd,
                   max_liquidity_usd=self.max_liquidity_usd,
                   min_market_cap_usd=self.min_market_cap_usd,
                   max_market_cap_usd=self.max_market_cap_usd,
                   min_volume_24h_usd=self.min_volume_24h_usd,
                   max_pair_age_hours=self.max_pair_age_hours)
    
    async def filter_tokens(self) -> Tuple[List[str], List[str]]:
        """
        Filter newly discovered tokens based on initial criteria.
        
        Returns:
            Tuple of (accepted_tokens, rejected_tokens)
        """
        logger.info("Starting initial token filtering")
        
        # Get discovered tokens that haven't been filtered yet
        tokens = self.db.get_tokens_by_status(TokenStatus.DISCOVERED, limit=50)
        
        # Filter out tokens we already checked
        tokens_to_check = [
            token for token in tokens 
            if token['address'] not in self.checked_tokens
        ]
        
        if not tokens_to_check:
            logger.info("No new tokens to filter")
            return [], []
        
        accepted_tokens = []
        rejected_tokens = []
        
        for token_data in tokens_to_check:
            token_address = token_data['address']
            self.checked_tokens.add(token_address)
            
            # Get updated token data from APIs
            token_metrics = await self._get_token_metrics(token_address)
            
            # Skip if we couldn't get metrics
            if not token_metrics:
                continue
            
            # Update token with metrics
            self.db.update_token(token_address, token_metrics)
            
            # Check if token passes filtering criteria
            accepted, reason = self._check_filtering_criteria(token_address, token_metrics)
            
            if accepted:
                # Token passed initial filtering
                self.db.update_token_status(token_address, TokenStatus.TENTATIVE)
                self.db.update_token_pipeline_stage(token_address, PipelineStage.SECURITY_VERIFICATION)
                accepted_tokens.append(token_address)
                
                # Create audit log
                audit_log = AuditLog(
                    action="initial_filtering_passed",
                    pipeline_stage=PipelineStage.INITIAL_FILTERING,
                    token_address=token_address,
                    token_symbol=token_data['symbol'],
                    details={
                        "market_cap": token_metrics.get('market_cap'),
                        "liquidity_usd": token_metrics.get('liquidity_usd'),
                        "volume_24h": token_metrics.get('volume_24h')
                    }
                )
                self.db.insert_audit_log(audit_log)
                
                # Create token snapshot
                snapshot = TokenSnapshot(
                    token_address=token_address,
                    token_symbol=token_data['symbol'],
                    pipeline_stage=PipelineStage.INITIAL_FILTERING,
                    price_usd=token_metrics.get('price_usd'),
                    market_cap=token_metrics.get('market_cap'),
                    liquidity_usd=token_metrics.get('liquidity_usd'),
                    volume_24h=token_metrics.get('volume_24h'),
                    raw_data=token_metrics
                )
                self.db.insert_token_snapshot(snapshot)
                
                logger.info(
                    f"Token passed initial filtering",
                    token_address=token_address,
                    symbol=token_data['symbol'],
                    market_cap=token_metrics.get('market_cap'),
                    liquidity=token_metrics.get('liquidity_usd')
                )
            else:
                # Token failed initial filtering
                self.db.update_token_status(token_address, TokenStatus.REJECTED, reason)
                rejected_tokens.append(token_address)
                
                # Create audit log
                audit_log = AuditLog(
                    action="initial_filtering_rejected",
                    pipeline_stage=PipelineStage.INITIAL_FILTERING,
                    token_address=token_address,
                    token_symbol=token_data['symbol'],
                    details={
                        "rejection_reason": reason,
                        "market_cap": token_metrics.get('market_cap'),
                        "liquidity_usd": token_metrics.get('liquidity_usd'),
                        "volume_24h": token_metrics.get('volume_24h')
                    }
                )
                self.db.insert_audit_log(audit_log)
                
                logger.info(
                    f"Token rejected in initial filtering",
                    token_address=token_address,
                    symbol=token_data['symbol'],
                    reason=reason
                )
        
        logger.info(
            f"Initial filtering completed",
            total_checked=len(tokens_to_check),
            accepted=len(accepted_tokens),
            rejected=len(rejected_tokens)
        )
        
        return accepted_tokens, rejected_tokens
    
    async def _get_token_metrics(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token metrics from APIs for filtering.
        
        Args:
            token_address: Token address
            
        Returns:
            Token metrics or None if error
        """
        try:
            # Try to get token metrics from BirdEye first
            try:
                birdeye_metrics = self.birdeye_client.calculate_token_metrics(token_address)
                
                # Extract relevant metrics for filtering
                metrics = {
                    'price_usd': birdeye_metrics.get('price_usd', 0),
                    'market_cap': birdeye_metrics.get('market_cap', 0),
                    'liquidity_usd': birdeye_metrics.get('liquidity', 0),
                    'volume_24h': birdeye_metrics.get('volume_24h', 0),
                    'creation_time': datetime.fromtimestamp(birdeye_metrics.get('creation_time', 0)),
                    'holders_count': birdeye_metrics.get('holders_count', 0),
                    'top_holder_percentage': birdeye_metrics.get('top_holder_percentage', 0),
                    'circulating_supply': birdeye_metrics.get('circulating_supply', 0),
                    'total_supply': birdeye_metrics.get('total_supply', 0)
                }
                
                # Calculate age in hours
                if metrics['creation_time'].timestamp() > 0:
                    age_seconds = (datetime.utcnow() - metrics['creation_time']).total_seconds()
                    metrics['age_hours'] = age_seconds / 3600
                
                return metrics
            except Exception as e:
                logger.warning(
                    f"Error getting token metrics from BirdEye, trying SolScan",
                    token_address=token_address,
                    error=str(e)
                )
            
            # If BirdEye fails, try SolScan
            try:
                # Get token security metrics from SolScan
                solscan_metrics = self.solscan_client.calculate_token_security_metrics(token_address)
                
                # Get additional market data
                market_info = self.solscan_client.get_token_market_info(token_address)
                
                # Extract price, market cap, and liquidity from market info
                price_usd = 0
                market_cap = 0
                volume_24h = 0
                liquidity_usd = 0
                
                if market_info and 'data' in market_info:
                    for market in market_info['data']:
                        if price_usd == 0 and 'priceUsd' in market:
                            price_usd = float(market.get('priceUsd', 0))
                        if market_cap == 0 and 'marketCap' in market:
                            market_cap = float(market.get('marketCap', 0))
                        if volume_24h == 0 and 'volume24h' in market:
                            volume_24h = float(market.get('volume24h', 0))
                        if liquidity_usd == 0 and 'liquidity' in market:
                            liquidity_usd = float(market.get('liquidity', 0))
                
                # Combine data
                metrics = {
                    'price_usd': price_usd,
                    'market_cap': market_cap,
                    'liquidity_usd': liquidity_usd,
                    'volume_24h': volume_24h,
                    'creation_time': datetime.fromtimestamp(solscan_metrics.get('timestamp', 0) - solscan_metrics.get('token_age_seconds', 0)),
                    'age_hours': solscan_metrics.get('token_age_hours', 0),
                    'holders_count': solscan_metrics.get('holders_count', 0),
                    'top_holder_percentage': solscan_metrics.get('top_holder_percentage', 0),
                    'total_supply': float(solscan_metrics.get('total_supply', 0)),
                    'mint_disabled': solscan_metrics.get('mint_disabled', False),
                    'freeze_disabled': solscan_metrics.get('freeze_disabled', False),
                    'risk_level': solscan_metrics.get('risk_level', 5)
                }
                
                return metrics
            except Exception as e:
                logger.warning(
                    f"Error getting token metrics from SolScan",
                    token_address=token_address,
                    error=str(e)
                )
            
            # If both APIs fail, return None
            logger.error(
                f"Failed to get token metrics from any API",
                token_address=token_address
            )
            return None
        except Exception as e:
            logger.error(
                f"Error getting token metrics",
                token_address=token_address,
                error=str(e)
            )
            return None
    
    def _check_filtering_criteria(self, token_address: str, metrics: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """
        Check if token passes initial filtering criteria.
        
        Args:
            token_address: Token address
            metrics: Token metrics
            
        Returns:
            (accepted, rejection_reason)
        """
        # 1. Check market cap
        market_cap = metrics.get('market_cap', 0)
        if market_cap < self.min_market_cap_usd:
            return False, RejectionReason.LOW_MARKET_CAP
        if market_cap > self.max_market_cap_usd:
            return False, RejectionReason.HIGH_MARKET_CAP
        
        # 2. Check liquidity
        liquidity = metrics.get('liquidity_usd', 0)
        if liquidity < self.min_liquidity_usd:
            return False, RejectionReason.LOW_LIQUIDITY
        if liquidity > self.max_liquidity_usd:
            # We still include high liquidity tokens for now
            logger.warning(
                f"Token has high liquidity but will be accepted",
                token_address=token_address,
                liquidity=liquidity
            )
        
        # 3. Check 24h volume
        volume_24h = metrics.get('volume_24h', 0)
        if volume_24h < self.min_volume_24h_usd:
            return False, RejectionReason.LOW_VOLUME
        
        # 4. Check token age
        age_hours = metrics.get('age_hours', 0)
        if age_hours > self.max_pair_age_hours:
            return False, RejectionReason.TOO_OLD
        
        # Token passed all checks
        return True, None

# Create a global filtering instance
token_filtering = TokenFiltering()