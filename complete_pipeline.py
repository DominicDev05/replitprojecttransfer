#!/usr/bin/env python3
"""
Complete Token Discovery Pipeline

This module implements the full pipeline for discovering, analyzing, and generating
signals for Solana memecoins. It ties together all components of the system.
"""

import os
import sys
import asyncio
import logging
import json
import time
import traceback
from typing import Dict, List, Optional, Any
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Import error handling for API imports
try:
    # Try to import BirdEye API client
    if os.path.exists("birdeye_api.py"):
        from birdeye_api import BirdEyeClient
    elif os.path.exists("enhanced_birdeye.py"):
        from enhanced_birdeye import BirdEyeClient
    else:
        logger.warning("No BirdEye API client found")
        BirdEyeClient = None

    # Try to import Jupiter API client
    if os.path.exists("jupiter_api.py"):
        from jupiter_api import JupiterClient
    else:
        logger.warning("No Jupiter API client found")
        JupiterClient = None
except ImportError as e:
    logger.error(f"Error importing API clients: {e}")
    logger.warning("Using mock API clients for development")
    BirdEyeClient = None
    JupiterClient = None

class DiscoveryPipeline:
    """
    Complete end-to-end pipeline for discovering and analyzing tokens
    """
    
    def __init__(self, config=None):
        """
        Initialize the pipeline with configuration
        
        Parameters:
        - config: Optional pipeline configuration
        """
        # Default configuration
        self.default_config = {
            "max_tokens": 20,  # Maximum tokens to discover per run
            "max_age_hours": 48,  # Maximum age of tokens to discover
            "buy_confidence_threshold": 65,  # Minimum confidence for buy signal
            "min_market_cap": 30000,  # Minimum market cap in USD
            "max_market_cap": 1000000,  # Maximum market cap in USD
            "min_liquidity": 15000,  # Minimum liquidity in USD
            "max_liquidity": 500000,  # Maximum liquidity in USD
            "min_social_score": 50,  # Minimum social score
            "max_risk_level": 3,  # Maximum risk level (1-5)
            "min_volume_24h": 3000,  # Minimum 24h volume in USD
            "take_profit_percentage": 100,  # Sell when profit reaches 100%
            "stop_loss_percentage": 20,  # Sell when loss reaches 20%
            "force_sell_time_hours": 24,  # Force sell after 24 hours
        }
        
        # Override with provided config
        self.config = self.default_config.copy()
        if config:
            self.config.update(config)
        
        # Pipeline data
        self.discovered_tokens = []
        self.filtered_tokens = []
        self.verified_tokens = []
        self.buy_signals = []
        self.sell_signals = []
        self.take_profit_signals = []
        self.positions = []
        
        # Initialize API clients
        self.initialize_api_clients()
    
    def initialize_api_clients(self):
        """Initialize API clients"""
        # Initialize with default API keys
        birdeye_api_key = os.environ.get("BIRDEYE_API_KEY", "")
        telegram_api_id = os.environ.get("TELEGRAM_API_ID", "")
        telegram_api_hash = os.environ.get("TELEGRAM_API_HASH", "")
        telegram_bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
        
        # Initialize BirdEye client if available
        if BirdEyeClient:
            try:
                self.birdeye_client = BirdEyeClient(api_key=birdeye_api_key)
                logger.info("BirdEye API client initialized")
            except Exception as e:
                logger.error(f"Error initializing BirdEye client: {e}")
                self.birdeye_client = None
        else:
            logger.warning("BirdEye client not available")
            self.birdeye_client = None
        
        # Initialize Jupiter client if available
        if JupiterClient:
            try:
                self.jupiter_client = JupiterClient()
                logger.info("Jupiter API client initialized")
            except Exception as e:
                logger.error(f"Error initializing Jupiter client: {e}")
                self.jupiter_client = None
        else:
            logger.warning("Jupiter client not available")
            self.jupiter_client = None
    
    async def discover_tokens(self):
        """
        Discover new tokens from multiple sources
        
        Returns:
        - list: Discovered tokens
        """
        logger.info("Starting token discovery")
        discovered = []
        
        # Try BirdEye discovery
        if self.birdeye_client:
            try:
                logger.info("Discovering tokens from BirdEye")
                birdeye_tokens = await self.birdeye_client.discover_tokens(
                    max_age_hours=self.config["max_age_hours"],
                    max_tokens=self.config["max_tokens"]
                )
                logger.info(f"Discovered {len(birdeye_tokens)} tokens from BirdEye")
                discovered.extend(birdeye_tokens)
            except Exception as e:
                logger.error(f"Error in BirdEye discovery: {e}")
        
        # Try Jupiter discovery
        if self.jupiter_client:
            try:
                logger.info("Discovering tokens from Jupiter")
                jupiter_tokens = await self.jupiter_client.discover_tokens(
                    max_age_hours=self.config["max_age_hours"],
                    max_tokens=self.config["max_tokens"]
                )
                logger.info(f"Discovered {len(jupiter_tokens)} tokens from Jupiter")
                
                # Merge with existing tokens, avoid duplicates
                existing_addresses = {token.get("address") for token in discovered}
                for token in jupiter_tokens:
                    if token.get("address") not in existing_addresses:
                        discovered.append(token)
            except Exception as e:
                logger.error(f"Error in Jupiter discovery: {e}")
        
        # If we couldn't discover any tokens, return empty list
        if not discovered:
            logger.warning("No tokens discovered from any source")
            return []
        
        # Store the discovered tokens
        self.discovered_tokens = discovered
        logger.info(f"Total tokens discovered: {len(self.discovered_tokens)}")
        
        return self.discovered_tokens
    
    async def filter_tokens(self):
        """
        Filter tokens based on various criteria
        
        Returns:
        - list: Filtered tokens
        """
        logger.info("Filtering discovered tokens")
        
        if not self.discovered_tokens:
            logger.warning("No tokens to filter")
            return []
        
        filtered = []
        for token in self.discovered_tokens:
            # Skip tokens without required data
            if not all(key in token for key in ["address", "symbol", "name"]):
                continue
            
            # Apply filters based on configuration
            market_cap = token.get("market_cap", 0)
            liquidity = token.get("liquidity", 0)
            volume_24h = token.get("volume_24h", 0)
            
            # Skip tokens that don't meet criteria
            if not (self.config["min_market_cap"] <= market_cap <= self.config["max_market_cap"]):
                continue
            
            if not (self.config["min_liquidity"] <= liquidity <= self.config["max_liquidity"]):
                continue
            
            if volume_24h < self.config["min_volume_24h"]:
                continue
            
            # Token passed all filters
            filtered.append(token)
        
        # Store the filtered tokens
        self.filtered_tokens = filtered
        logger.info(f"Tokens after filtering: {len(self.filtered_tokens)}")
        
        return self.filtered_tokens
    
    async def verify_tokens(self):
        """
        Verify tokens for security and social metrics
        
        Returns:
        - list: Verified tokens
        """
        logger.info("Verifying filtered tokens")
        
        if not self.filtered_tokens:
            logger.warning("No tokens to verify")
            return []
        
        verified = []
        for token in self.filtered_tokens:
            # Perform security verification (for now, just simulate)
            security_score = self._simulate_security_verification(token)
            token["security_score"] = security_score
            
            # Skip tokens with high risk
            risk_level = 5 - (security_score // 20)  # 0-100 score -> 5-1 risk (inverted)
            token["risk_level"] = risk_level
            if risk_level > self.config["max_risk_level"]:
                continue
            
            # Perform social verification (for now, just simulate)
            social_score = self._simulate_social_verification(token)
            token["social_score"] = social_score
            
            # Skip tokens with low social score
            if social_score < self.config["min_social_score"]:
                continue
            
            # Calculate confidence score
            confidence = self._calculate_confidence_score(token)
            token["confidence"] = confidence
            
            # Token passed all verification
            verified.append(token)
        
        # Store the verified tokens
        self.verified_tokens = verified
        logger.info(f"Tokens after verification: {len(self.verified_tokens)}")
        
        return self.verified_tokens
    
    def _simulate_security_verification(self, token):
        """
        Simulate security verification
        
        This is a placeholder for the actual security verification logic
        """
        # In a real implementation, we would check:
        # - Contract audit status
        # - Owner control percentage
        # - Token distribution
        # - Malicious code in contract
        # - Liquidity lock status
        
        # For now, just return a random score between 50 and 100
        import random
        return random.randint(50, 100)
    
    def _simulate_social_verification(self, token):
        """
        Simulate social verification
        
        This is a placeholder for the actual social verification logic
        """
        # In a real implementation, we would check:
        # - Twitter mentions and followers
        # - Telegram group size and activity
        # - Discord presence
        # - Overall social sentiment
        
        # For now, just return a random score between 30 and 90
        import random
        return random.randint(30, 90)
    
    def _calculate_confidence_score(self, token):
        """
        Calculate confidence score for a token
        
        Parameters:
        - token: Token data
        
        Returns:
        - int: Confidence score (0-100)
        """
        # Extract relevant metrics
        security_score = token.get("security_score", 0)
        social_score = token.get("social_score", 0)
        market_cap = token.get("market_cap", 0)
        liquidity = token.get("liquidity", 0)
        volume_24h = token.get("volume_24h", 0)
        
        # Simple weighted average of metrics
        security_weight = 0.3
        social_weight = 0.3
        market_cap_weight = 0.15
        liquidity_weight = 0.15
        volume_weight = 0.1
        
        # Normalize market_cap, liquidity, and volume to 0-100 scale
        normalized_market_cap = min(100, (market_cap / self.config["max_market_cap"]) * 100)
        normalized_liquidity = min(100, (liquidity / self.config["max_liquidity"]) * 100)
        normalized_volume = min(100, (volume_24h / (self.config["max_market_cap"] * 0.5)) * 100)
        
        # Calculate weighted score
        confidence = (
            security_score * security_weight +
            social_score * social_weight +
            normalized_market_cap * market_cap_weight +
            normalized_liquidity * liquidity_weight +
            normalized_volume * volume_weight
        )
        
        return round(confidence)
    
    async def generate_signals(self):
        """
        Generate buy signals for verified tokens
        
        Returns:
        - list: Buy signals
        """
        logger.info("Generating signals for verified tokens")
        
        if not self.verified_tokens:
            logger.warning("No tokens to generate signals for")
            return []
        
        buy_signals = []
        for token in self.verified_tokens:
            confidence = token.get("confidence", 0)
            
            # Only generate buy signals for tokens above confidence threshold
            if confidence >= self.config["buy_confidence_threshold"]:
                signal = {
                    "token_address": token.get("address"),
                    "token_name": token.get("name"),
                    "token_symbol": token.get("symbol"),
                    "action": "BUY",
                    "price": token.get("price", 0),
                    "confidence": confidence,
                    "market_cap": token.get("market_cap", 0),
                    "liquidity": token.get("liquidity", 0),
                    "volume_24h": token.get("volume_24h", 0),
                    "security_score": token.get("security_score", 0),
                    "social_score": token.get("social_score", 0),
                    "risk_level": token.get("risk_level", 5),
                    "timestamp": int(time.time())
                }
                
                buy_signals.append(signal)
                
                # Create a new position for this token
                position = {
                    "token_address": token.get("address"),
                    "token_name": token.get("name"),
                    "token_symbol": token.get("symbol"),
                    "entry_price": token.get("price", 0),
                    "entry_time": int(time.time()),
                    "status": "OPEN",
                    "take_profit_price": token.get("price", 0) * (1 + self.config["take_profit_percentage"] / 100),
                    "stop_loss_price": token.get("price", 0) * (1 - self.config["stop_loss_percentage"] / 100),
                    "force_sell_time": int(time.time()) + (self.config["force_sell_time_hours"] * 3600),
                    "last_price": token.get("price", 0),
                    "last_update_time": int(time.time())
                }
                
                self.positions.append(position)
        
        # Store the buy signals
        self.buy_signals = buy_signals
        logger.info(f"Generated {len(self.buy_signals)} buy signals")
        
        return self.buy_signals
    
    async def monitor_positions(self):
        """
        Monitor open positions and generate sell/take-profit signals
        
        Returns:
        - tuple: (sell_signals, take_profit_signals)
        """
        logger.info("Monitoring open positions")
        
        # Get open positions
        open_positions = [p for p in self.positions if p.get("status") == "OPEN"]
        
        if not open_positions:
            logger.info("No open positions to monitor")
            return [], []
        
        logger.info(f"Monitoring {len(open_positions)} open positions")
        
        sell_signals = []
        take_profit_signals = []
        
        for position in open_positions:
            token_address = position.get("token_address")
            token_symbol = position.get("token_symbol")
            entry_price = position.get("entry_price", 0)
            take_profit_price = position.get("take_profit_price", 0)
            stop_loss_price = position.get("stop_loss_price", 0)
            force_sell_time = position.get("force_sell_time", 0)
            last_price = position.get("last_price", 0)
            
            # Get current price (for now, simulate price change)
            current_price = await self._get_token_price(token_address)
            
            if current_price is None:
                logger.warning(f"Couldn't get price for {token_symbol}, using last price")
                current_price = last_price
            
            # Update position with latest price
            position["last_price"] = current_price
            position["last_update_time"] = int(time.time())
            
            # Calculate profit percentage
            profit_percentage = ((current_price / entry_price) - 1) * 100
            position["current_profit_percentage"] = profit_percentage
            
            # Check if take profit reached
            if current_price >= take_profit_price:
                logger.info(f"Take profit reached for {token_symbol}: {profit_percentage:.2f}%")
                
                # Generate take profit signal
                signal = {
                    "token_address": token_address,
                    "token_symbol": token_symbol,
                    "action": "TAKE_PROFIT",
                    "price": current_price,
                    "entry_price": entry_price,
                    "profit_percentage": profit_percentage,
                    "timestamp": int(time.time())
                }
                take_profit_signals.append(signal)
                
                # Close position
                position["status"] = "CLOSED"
                position["exit_price"] = current_price
                position["exit_time"] = int(time.time())
                position["profit_percentage"] = profit_percentage
                position["close_reason"] = "TAKE_PROFIT"
            
            # Check if stop loss reached
            elif current_price <= stop_loss_price:
                logger.info(f"Stop loss reached for {token_symbol}: {profit_percentage:.2f}%")
                
                # Generate sell signal
                signal = {
                    "token_address": token_address,
                    "token_symbol": token_symbol,
                    "action": "SELL",
                    "price": current_price,
                    "entry_price": entry_price,
                    "profit_percentage": profit_percentage,
                    "reason": "STOP_LOSS",
                    "timestamp": int(time.time())
                }
                sell_signals.append(signal)
                
                # Close position
                position["status"] = "CLOSED"
                position["exit_price"] = current_price
                position["exit_time"] = int(time.time())
                position["profit_percentage"] = profit_percentage
                position["close_reason"] = "STOP_LOSS"
            
            # Check if force sell time reached
            elif force_sell_time <= int(time.time()):
                logger.info(f"Force sell time reached for {token_symbol}: {profit_percentage:.2f}%")
                
                # Generate sell signal
                signal = {
                    "token_address": token_address,
                    "token_symbol": token_symbol,
                    "action": "SELL",
                    "price": current_price,
                    "entry_price": entry_price,
                    "profit_percentage": profit_percentage,
                    "reason": "TIME_LIMIT",
                    "timestamp": int(time.time())
                }
                sell_signals.append(signal)
                
                # Close position
                position["status"] = "CLOSED"
                position["exit_price"] = current_price
                position["exit_time"] = int(time.time())
                position["profit_percentage"] = profit_percentage
                position["close_reason"] = "TIME_LIMIT"
        
        # Store the signals
        self.sell_signals.extend(sell_signals)
        self.take_profit_signals.extend(take_profit_signals)
        
        logger.info(f"Generated {len(sell_signals)} sell signals and {len(take_profit_signals)} take profit signals")
        
        return sell_signals, take_profit_signals
    
    async def _get_token_price(self, token_address):
        """
        Get current price of a token
        
        Parameters:
        - token_address: Token address
        
        Returns:
        - float: Current price or None if not found
        """
        # Try to get price from BirdEye
        if self.birdeye_client:
            try:
                price_data = await self.birdeye_client.get_token_price(token_address)
                if price_data and "price" in price_data:
                    return price_data["price"]
            except Exception as e:
                logger.error(f"Error getting price from BirdEye: {e}")
        
        # Try to get price from Jupiter
        if self.jupiter_client:
            try:
                price_data = await self.jupiter_client.get_token_price(token_address)
                if price_data and "price" in price_data:
                    return price_data["price"]
            except Exception as e:
                logger.error(f"Error getting price from Jupiter: {e}")
        
        # Simulate price change (for development only)
        # In a real implementation, we'd have proper fallbacks
        logger.warning(f"Simulating price change for {token_address}")
        # Simulate random price change between -5% and +5%
        import random
        for token in self.discovered_tokens:
            if token.get("address") == token_address:
                base_price = token.get("price", 0)
                change = random.uniform(-0.05, 0.05)
                return base_price * (1 + change)
        
        return None
    
    async def run_full_pipeline(self):
        """
        Run the full pipeline
        
        Returns:
        - dict: Pipeline run report
        """
        logger.info("Running full pipeline")
        start_time = time.time()
        
        # Run each stage of the pipeline
        await self.discover_tokens()
        await self.filter_tokens()
        await self.verify_tokens()
        await self.generate_signals()
        
        # Monitor existing positions
        await self.monitor_positions()
        
        # Create report
        duration = time.time() - start_time
        report = {
            "run_time": start_time,
            "duration": duration,
            "token_counts": {
                "discovered": len(self.discovered_tokens),
                "filtered": len(self.filtered_tokens),
                "verified": len(self.verified_tokens)
            },
            "signal_counts": {
                "buy": len(self.buy_signals),
                "sell": len(self.sell_signals),
                "take_profit": len(self.take_profit_signals)
            },
            "positions": {
                "total": len(self.positions),
                "open": len([p for p in self.positions if p.get("status") == "OPEN"]),
                "closed": len([p for p in self.positions if p.get("status") == "CLOSED"])
            }
        }
        
        logger.info(f"Pipeline completed in {duration:.2f} seconds")
        logger.info(f"Token counts: {report['token_counts']}")
        logger.info(f"Signal counts: {report['signal_counts']}")
        logger.info(f"Positions: {report['positions']}")
        
        return report

async def main():
    """Main function"""
    # Create pipeline with default config
    pipeline = DiscoveryPipeline()
    
    # Run the full pipeline
    report = await pipeline.run_full_pipeline()
    
    # Print report
    print(json.dumps(report, indent=2))

if __name__ == "__main__":
    asyncio.run(main())