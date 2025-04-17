"""
Token Discovery Module

Discovers new tokens on the Solana blockchain from multiple sources.
"""

import time
import asyncio
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional, Set, Tuple

from solana_token_discovery.config.settings import settings
from solana_token_discovery.utils.logger import Logger
from solana_token_discovery.models.schemas import Token, TokenStatus, PipelineStage, AuditLog, TokenSnapshot
from solana_token_discovery.database.mongodb.client import mongodb_client
from solana_token_discovery.api.birdeye.client import BirdEyeAPIClient
from solana_token_discovery.api.solscan.client import SolScanAPIClient

logger = Logger("discovery")

class TokenDiscovery:
    """
    Token discovery from various sources, including DEX listings,
    API endpoints, and blockchain monitoring.
    """
    
    def __init__(self):
        """Initialize the token discovery component"""
        self.birdeye_client = BirdEyeAPIClient(pipeline="discovery")
        self.solscan_client = SolScanAPIClient(pipeline="discovery")
        self.db = mongodb_client
        
        # Keep track of discovered tokens to prevent duplicates within a session
        self.discovered_tokens: Set[str] = set()
        
        # Cache for token symbols to prevent duplicate symbol lookups
        self.token_symbol_cache: Dict[str, str] = {}
        
        # Initialize last discovery time
        self.last_discovery_time = datetime.utcnow() - timedelta(
            seconds=settings.pipeline.discovery_interval_seconds
        )
        
        logger.info("Initialized token discovery component")
    
    async def discover_tokens(self) -> List[str]:
        """
        Discover new tokens from multiple sources.
        
        Returns:
            List of discovered token addresses
        """
        # Check if it's time to discover new tokens
        now = datetime.utcnow()
        if (now - self.last_discovery_time).total_seconds() < settings.pipeline.discovery_interval_seconds:
            logger.debug(
                "Skipping token discovery, not enough time elapsed since last discovery",
                last_discovery=self.last_discovery_time,
                interval_seconds=settings.pipeline.discovery_interval_seconds
            )
            return []
        
        # Update last discovery time
        self.last_discovery_time = now
        
        logger.info("Starting token discovery")
        
        # Discover from multiple sources
        discovered_tokens = []
        
        try:
            # Discover from BirdEye
            birdeye_tokens = await self._discover_from_birdeye()
            discovered_tokens.extend(birdeye_tokens)
            logger.info(f"Discovered {len(birdeye_tokens)} tokens from BirdEye")
            
            # Discover from SolScan
            solscan_tokens = await self._discover_from_solscan()
            discovered_tokens.extend(solscan_tokens)
            logger.info(f"Discovered {len(solscan_tokens)} tokens from SolScan")
            
            # Log discovery results
            logger.info(
                f"Token discovery completed",
                total_discovered=len(discovered_tokens)
            )
            
            return discovered_tokens
        except Exception as e:
            logger.error(f"Error in token discovery", error=str(e))
            raise
    
    async def _discover_from_birdeye(self) -> List[str]:
        """
        Discover new tokens from BirdEye API.
        
        Returns:
            List of discovered token addresses
        """
        try:
            # Get new tokens from BirdEye API
            tokens = self.birdeye_client.get_new_tokens(limit=50)
            
            discovered_tokens = []
            for token_data in tokens:
                token_address = token_data.get('address')
                
                # Skip if token address is invalid or already discovered
                if not token_address or token_address in self.discovered_tokens:
                    continue
                
                # Check if token already exists in database
                existing_token = self.db.get_token(token_address)
                if existing_token:
                    self.discovered_tokens.add(token_address)
                    continue
                
                # Process the new token
                token_model = self._create_token_model_from_birdeye(token_data)
                if token_model:
                    # Insert token into database
                    self.db.insert_token(token_model)
                    discovered_tokens.append(token_address)
                    self.discovered_tokens.add(token_address)
                    
                    # Create audit log
                    audit_log = AuditLog(
                        action="discover_token",
                        pipeline_stage=PipelineStage.DISCOVERY,
                        token_address=token_address,
                        token_symbol=token_model.symbol,
                        details={
                            "source": "birdeye",
                            "initial_market_cap": token_model.market_cap,
                            "initial_price": token_model.price_usd
                        }
                    )
                    self.db.insert_audit_log(audit_log)
                    
                    # Create initial token snapshot
                    snapshot = TokenSnapshot(
                        token_address=token_address,
                        token_symbol=token_model.symbol,
                        pipeline_stage=PipelineStage.DISCOVERY,
                        price_usd=token_model.price_usd,
                        market_cap=token_model.market_cap,
                        liquidity_usd=token_model.liquidity_usd,
                        volume_24h=token_model.volume_24h,
                        raw_data=token_data
                    )
                    self.db.insert_token_snapshot(snapshot)
            
            return discovered_tokens
        except Exception as e:
            logger.error(f"Error discovering tokens from BirdEye", error=str(e))
            return []
    
    async def _discover_from_solscan(self) -> List[str]:
        """
        Discover new tokens from SolScan API.
        
        Returns:
            List of discovered token addresses
        """
        try:
            # Get recent tokens from SolScan API
            tokens = self.solscan_client.get_recent_tokens(limit=50)
            
            discovered_tokens = []
            for token_data in tokens:
                token_address = token_data.get('mintAddress')
                
                # Skip if token address is invalid or already discovered
                if not token_address or token_address in self.discovered_tokens:
                    continue
                
                # Check if token already exists in database
                existing_token = self.db.get_token(token_address)
                if existing_token:
                    self.discovered_tokens.add(token_address)
                    continue
                
                # Process the new token
                token_model = self._create_token_model_from_solscan(token_data)
                if token_model:
                    # Insert token into database
                    self.db.insert_token(token_model)
                    discovered_tokens.append(token_address)
                    self.discovered_tokens.add(token_address)
                    
                    # Create audit log
                    audit_log = AuditLog(
                        action="discover_token",
                        pipeline_stage=PipelineStage.DISCOVERY,
                        token_address=token_address,
                        token_symbol=token_model.symbol,
                        details={
                            "source": "solscan",
                            "initial_market_cap": token_model.market_cap,
                            "initial_price": token_model.price_usd
                        }
                    )
                    self.db.insert_audit_log(audit_log)
                    
                    # Create initial token snapshot
                    snapshot = TokenSnapshot(
                        token_address=token_address,
                        token_symbol=token_model.symbol,
                        pipeline_stage=PipelineStage.DISCOVERY,
                        price_usd=token_model.price_usd,
                        market_cap=token_model.market_cap,
                        volume_24h=token_model.volume_24h,
                        raw_data=token_data
                    )
                    self.db.insert_token_snapshot(snapshot)
            
            return discovered_tokens
        except Exception as e:
            logger.error(f"Error discovering tokens from SolScan", error=str(e))
            return []
    
    def _create_token_model_from_birdeye(self, token_data: Dict[str, Any]) -> Optional[Token]:
        """
        Create a Token model from BirdEye API data.
        
        Args:
            token_data: Token data from BirdEye API
            
        Returns:
            Token model or None if invalid
        """
        try:
            token_address = token_data.get('address')
            symbol = token_data.get('symbol', '')
            name = token_data.get('name', 'Unknown Token')
            decimals = int(token_data.get('decimals', 9))
            
            # Get additional token details
            try:
                token_info = self.birdeye_client.get_token_info(token_address)
                price_data = self.birdeye_client.get_token_price(token_address)
                price_usd = float(price_data.get('value', 0))
                market_cap = float(price_data.get('marketCap', 0))
                liquidity_usd = float(price_data.get('liquidity', 0))
                volume_24h = float(token_data.get('volume24h', 0))
            except Exception as e:
                logger.warning(
                    f"Error getting token details from BirdEye",
                    token_address=token_address,
                    error=str(e)
                )
                price_usd = 0.0
                market_cap = 0.0
                liquidity_usd = 0.0
                volume_24h = 0.0
            
            # Create token model
            token = Token(
                address=token_address,
                name=name,
                symbol=symbol,
                decimals=decimals,
                discovery_source="birdeye",
                price_usd=price_usd,
                market_cap=market_cap,
                liquidity_usd=liquidity_usd,
                volume_24h=volume_24h,
                status=TokenStatus.DISCOVERED,
                pipeline_stage=PipelineStage.DISCOVERY
            )
            
            return token
        except Exception as e:
            logger.error(
                f"Error creating token model from BirdEye data",
                token_address=token_data.get('address', 'unknown'),
                error=str(e)
            )
            return None
    
    def _create_token_model_from_solscan(self, token_data: Dict[str, Any]) -> Optional[Token]:
        """
        Create a Token model from SolScan API data.
        
        Args:
            token_data: Token data from SolScan API
            
        Returns:
            Token model or None if invalid
        """
        try:
            token_address = token_data.get('mintAddress')
            symbol = token_data.get('symbol', '')
            name = token_data.get('name', 'Unknown Token')
            decimals = int(token_data.get('decimals', 9))
            
            # Get additional token details
            try:
                token_info = self.solscan_client.get_token_info(token_address)
                market_info = self.solscan_client.get_token_market_info(token_address)
                
                # Extract price and market cap if available
                price_usd = 0.0
                market_cap = 0.0
                volume_24h = 0.0
                liquidity_usd = 0.0
                
                if market_info and 'data' in market_info:
                    for market in market_info['data']:
                        if 'priceUsd' in market:
                            price_usd = float(market.get('priceUsd', 0))
                        if 'marketCap' in market:
                            market_cap = float(market.get('marketCap', 0))
                        if 'volume24h' in market:
                            volume_24h = float(market.get('volume24h', 0))
                        if 'liquidity' in market:
                            liquidity_usd = float(market.get('liquidity', 0))
            except Exception as e:
                logger.warning(
                    f"Error getting token details from SolScan",
                    token_address=token_address,
                    error=str(e)
                )
                price_usd = 0.0
                market_cap = 0.0
                liquidity_usd = 0.0
                volume_24h = 0.0
            
            # Create token model
            token = Token(
                address=token_address,
                name=name,
                symbol=symbol,
                decimals=decimals,
                discovery_source="solscan",
                price_usd=price_usd,
                market_cap=market_cap,
                liquidity_usd=liquidity_usd,
                volume_24h=volume_24h,
                status=TokenStatus.DISCOVERED,
                pipeline_stage=PipelineStage.DISCOVERY
            )
            
            return token
        except Exception as e:
            logger.error(
                f"Error creating token model from SolScan data",
                token_address=token_data.get('mintAddress', 'unknown'),
                error=str(e)
            )
            return None

# Create a global discovery instance
token_discovery = TokenDiscovery()