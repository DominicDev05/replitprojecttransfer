#!/usr/bin/env python3
"""
Token Discovery Pipeline

This script implements the main token discovery pipeline for finding new memecoin tokens on Solana.
It uses multiple data sources (Jupiter and BirdEye) for increased reliability.
"""

import os
import sys
import json
import time
import asyncio
import logging
import random
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Any, Optional
from dotenv import load_dotenv

# Import our unified token discovery
from unified_token_discovery import UnifiedTokenDiscovery

# Import our simplified Telegram bot for sending signals
from simplified_telegram_bot import send_message, send_buy_signal

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("pipeline.log")
    ]
)
logger = logging.getLogger(__name__)

# Telegram chat ID for sending notifications
TELEGRAM_CHAT_ID = os.environ.get('TELEGRAM_CHAT_ID') or "7426699378"

# Pipeline configuration
TOKEN_DISCOVERY_INTERVAL = 60 * 10  # Run token discovery every 10 minutes

# Token filtering criteria
MIN_MARKET_CAP = 50000    # $50K
MAX_MARKET_CAP = 500000   # $500K
MIN_LIQUIDITY = 25000     # $25K
MAX_LIQUIDITY = 300000    # $300K
MIN_VOLUME_24H = 5000     # $5K
MAX_TOKEN_AGE_HOURS = 48  # 2 days

class DiscoveryPipeline:
    """
    Main discovery pipeline that finds and filters tokens
    """
    
    def __init__(self, birdeye_api_key=None):
        """
        Initialize the discovery pipeline
        
        Parameters:
        - birdeye_api_key: BirdEye API key (optional)
        """
        self.token_discovery = UnifiedTokenDiscovery(birdeye_api_key=birdeye_api_key)
        
        # Results storage
        self.discovered_tokens = []
        self.filtered_tokens = []
        self.last_run_time = 0
        
        # Execution state
        self.running = False
        self.last_error = None
    
    async def discover_tokens(self, max_tokens=20):
        """
        Run the token discovery process
        
        Parameters:
        - max_tokens: Maximum number of tokens to discover
        
        Returns:
        - List of discovered tokens
        """
        logger.info(f"Starting token discovery (max: {max_tokens})")
        
        try:
            tokens = await self.token_discovery.discover_tokens(
                max_age_hours=MAX_TOKEN_AGE_HOURS,
                max_tokens=max_tokens
            )
            
            self.discovered_tokens = tokens
            self.last_run_time = time.time()
            
            logger.info(f"Discovered {len(tokens)} tokens")
            return tokens
        except Exception as e:
            self.last_error = str(e)
            logger.error(f"Error in token discovery: {e}")
            return []
    
    def filter_tokens(self, tokens):
        """
        Filter tokens based on criteria
        
        Parameters:
        - tokens: List of tokens to filter
        
        Returns:
        - List of filtered tokens
        """
        logger.info(f"Filtering {len(tokens)} tokens")
        
        filtered = []
        
        for token in tokens:
            try:
                token["filter_status"] = "analyzing"
                
                # Apply filtering criteria
                market_cap = token.get("market_cap", 0)
                volume_24h = token.get("volume_24h", 0) 
                liquidity = token.get("liquidity", 0)
                data_source = token.get("data_source", "unknown")
                
                # CRITICAL CHECK: All tokens must have a positive market cap to be included
                if market_cap <= 0:
                    token["filter_status"] = "failed_zero_market_cap"
                    logger.warning(f"Rejecting token {token.get('symbol', 'UNKNOWN')} with zero market cap")
                    continue
                
                # For tokens without price data, we'll include them only if 
                # we can verify they have a non-zero market cap
                if not token.get("has_price_data", False):
                    if market_cap >= MIN_MARKET_CAP:
                        token["filter_status"] = "included_new"
                        filtered.append(token)
                    else:
                        token["filter_status"] = "failed_new_low_mcap"
                    continue
                
                # If we have data from DexScreener, apply more flexible criteria
                # since DexScreener might report different metrics
                if data_source == "dexscreener":
                    # More flexible criteria for DexScreener data, but still require positive market cap
                    if market_cap >= MIN_MARKET_CAP and liquidity > MIN_LIQUIDITY / 2:
                        token["filter_status"] = "passed_dexscreener"
                        filtered.append(token)
                        continue
                    
                    if market_cap >= MIN_MARKET_CAP and volume_24h > MIN_VOLUME_24H / 2:
                        token["filter_status"] = "passed_dexscreener"
                        filtered.append(token)
                        continue
                
                # Skip tokens that don't meet our criteria
                if market_cap < MIN_MARKET_CAP or market_cap > MAX_MARKET_CAP:
                    token["filter_status"] = "failed_market_cap"
                    continue
                    
                if liquidity < MIN_LIQUIDITY or liquidity > MAX_LIQUIDITY:
                    token["filter_status"] = "failed_liquidity"
                    continue
                    
                if volume_24h < MIN_VOLUME_24H:
                    token["filter_status"] = "failed_volume"
                    continue
                
                # Add the token if it passes all filters
                token["filter_status"] = "passed_all"
                filtered.append(token)
            except Exception as e:
                logger.error(f"Error filtering token {token.get('symbol')}: {e}")
                token["filter_status"] = f"error_{str(e)[:20]}"
        
        self.filtered_tokens = filtered
        logger.info(f"After filtering: {len(filtered)} tokens remain")
        
        # Log breakdown of filter results
        filter_results = {}
        for token in tokens:
            status = token.get("filter_status", "unknown")
            filter_results[status] = filter_results.get(status, 0) + 1
        
        logger.info(f"Filter results breakdown: {filter_results}")
        
        # Send buy signals for tokens that pass all filters or are very new with valid market cap
        for token in filtered:
            if token["filter_status"] in ["passed_all", "passed_dexscreener", "included_new"]:
                # Double-check market cap before sending signal
                if token.get("market_cap", 0) >= MIN_MARKET_CAP:
                    self._send_buy_signal(token)
                else:
                    logger.warning(f"Skipping signal for {token.get('symbol', 'UNKNOWN')} due to invalid market cap: ${token.get('market_cap', 0)}")
        
        return filtered
        
        return filtered
        
    def _send_buy_signal(self, token):
        """
        Send a buy signal for a token
        
        Parameters:
        - token: Token information
        """
        try:
            # Skip tokens with zero or very low market cap
            market_cap = token.get("market_cap", 0)
            if market_cap < MIN_MARKET_CAP:
                logger.warning(f"Skipping buy signal for token with market cap ${market_cap} (below minimum threshold of ${MIN_MARKET_CAP})")
                return
                
            symbol = token.get("symbol", "UNKNOWN")
            name = token.get("name", "Unknown")
            address = token.get("address", "UNKNOWN")
            
            # Get additional token metrics
            volume_24h = token.get("volume_24h", 0)
            volume_5min = int(volume_24h / 288) if volume_24h > 0 else 0  # Estimate 5min volume
            liquidity = token.get("liquidity", 0)
            
            # Calculate creation time
            created_at = token.get("created_at", None)
            if created_at:
                # Calculate hours since creation
                current_time = time.time()
                hours_since_creation = (current_time - created_at) / 3600
            else:
                hours_since_creation = 24  # Default to 24 hours
                
            # Check for pump.fun address extension
            is_pump_fun = address.lower().endswith('pump')
            
            # Calculate social score (0-100)
            social_score = token.get("social_score", 45) 
            
            # Calculate risk level (1-5)
            risk_level = 3  # Default medium risk
            
            # Adjust risk level based on various factors
            if market_cap < 100000:
                risk_level += 1  # Higher risk for very small cap
            if liquidity < 25000:
                risk_level += 1  # Higher risk for low liquidity
            if social_score > 70:
                risk_level -= 1  # Lower risk for high social score
            
            # Ensure risk level is between 1-5
            risk_level = max(1, min(5, risk_level))
            
            # Calculate confidence score (0-100)
            confidence_score = 70  # Base score
            
            # Market cap factors
            if market_cap < 100000:
                confidence_score += 10  # Small cap, higher potential
            elif market_cap > 300000:
                confidence_score -= 5
                
            # Volume factors
            if volume_24h > 25000:
                confidence_score += 5
            
            # Liquidity factors
            if liquidity > 50000:
                confidence_score += 5
                
            # Social factors
            if social_score > 60:
                confidence_score += 10
                
            # Age factors
            if hours_since_creation < 12:
                confidence_score += 10  # Very new tokens have higher potential
            elif hours_since_creation < 24:
                confidence_score += 5  # New tokens have higher potential
                
            # Cap the score between 0 and 100
            confidence_score = max(0, min(100, confidence_score))
            
            logger.info(f"🚨 Sending BUY SIGNAL for {symbol} with confidence {confidence_score}% and market cap ${market_cap}")
            
            # Send buy signal via Telegram
            success = send_buy_signal(
                TELEGRAM_CHAT_ID,
                symbol,
                name,
                address,
                confidence_score,
                market_cap,
                volume_5min=volume_5min,
                liquidity=liquidity,
                created_hours_ago=int(hours_since_creation),
                social_score=social_score,
                risk_level=risk_level,
                is_pump_fun=is_pump_fun
            )
            
            if success:
                logger.info(f"✅ BUY signal sent successfully for {symbol}")
            else:
                logger.error(f"❌ Failed to send BUY signal for {symbol}")
                
            # Save token to a list of signaled tokens
            self._save_signaled_token(token, confidence_score)
            
        except Exception as e:
            logger.error(f"Error sending buy signal: {e}")
            
    def _save_signaled_token(self, token, confidence_score):
        """
        Save a token that we've sent a signal for
        
        Parameters:
        - token: Token information
        - confidence_score: Calculated confidence score
        """
        try:
            token_info = {
                "timestamp": time.time(),
                "symbol": token.get("symbol", "UNKNOWN"),
                "name": token.get("name", "Unknown"),
                "address": token.get("address", "UNKNOWN"),
                "market_cap": token.get("market_cap", 0),
                "volume_24h": token.get("volume_24h", 0),
                "liquidity": token.get("liquidity", 0),
                "confidence_score": confidence_score,
                "data_source": token.get("data_source", "unknown")
            }
            
            # Ensure the signals directory exists
            os.makedirs("data/signals", exist_ok=True)
            
            # Save to signals file
            signals_file = "data/signals/buy_signals.json"
            signals = []
            
            # Load existing signals if available
            if os.path.exists(signals_file):
                try:
                    with open(signals_file, "r") as f:
                        signals = json.load(f)
                except Exception:
                    signals = []
            
            # Add new signal
            signals.append(token_info)
            
            # Save back to file
            with open(signals_file, "w") as f:
                json.dump(signals, f, indent=2)
                
            logger.info(f"Saved signal for {token_info['symbol']} to {signals_file}")
        except Exception as e:
            logger.error(f"Error saving signaled token: {e}")
            
    
    def save_results(self, filepath="discovered_tokens.json"):
        """
        Save discovered tokens to a file
        
        Parameters:
        - filepath: Path to save results
        """
        try:
            with open(filepath, "w") as f:
                json.dump({
                    "timestamp": time.time(),
                    "discovered_count": len(self.discovered_tokens),
                    "filtered_count": len(self.filtered_tokens),
                    "discovered_tokens": self.discovered_tokens,
                    "filtered_tokens": self.filtered_tokens
                }, f, indent=2)
                
            logger.info(f"Saved results to {filepath}")
        except Exception as e:
            logger.error(f"Error saving results: {e}")
    
    async def run_once(self, max_tokens=20):
        """
        Run one iteration of the discovery pipeline
        
        Parameters:
        - max_tokens: Maximum number of tokens to discover
        
        Returns:
        - List of filtered tokens
        """
        self.running = True
        try:
            # Step 1: Discover tokens
            tokens = await self.discover_tokens(max_tokens=max_tokens)
            
            # Step 2: Filter tokens
            filtered = self.filter_tokens(tokens)
            
            # Step 3: Save results
            self.save_results()
            
            return filtered
        finally:
            self.running = False
    
    async def run_continuous(self, max_tokens=20):
        """
        Run the discovery pipeline continuously
        
        Parameters:
        - max_tokens: Maximum number of tokens to discover per run
        """
        logger.info("Starting continuous token discovery pipeline")
        
        while True:
            try:
                start_time = time.time()
                logger.info(f"Starting pipeline run at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
                
                await self.run_once(max_tokens=max_tokens)
                
                run_time = time.time() - start_time
                logger.info(f"Pipeline run completed in {run_time:.2f} seconds")
                
                # Wait until next scheduled run time
                # We calculate the time to sleep based on our interval and the time it took to run
                sleep_time = max(1, TOKEN_DISCOVERY_INTERVAL - run_time)
                logger.info(f"Sleeping for {sleep_time:.2f} seconds until next run")
                await asyncio.sleep(sleep_time)
            except Exception as e:
                logger.error(f"Error in continuous pipeline: {e}")
                # Wait a bit before retrying after an error
                await asyncio.sleep(60)

async def main():
    """Main function to run the pipeline"""
    pipeline = DiscoveryPipeline()
    
    if len(sys.argv) > 1 and sys.argv[1] == "continuous":
        # Run continuously
        await pipeline.run_continuous(max_tokens=20)
    else:
        # Run once
        tokens = await pipeline.run_once(max_tokens=20)
        
        # Print out discovered tokens
        if tokens:
            logger.info("Discovered tokens:")
            for i, token in enumerate(tokens[:5], 1):  # Show top 5
                logger.info(f"{i}. {token['name']} ({token['symbol']}): {token['address']}")

if __name__ == "__main__":
    asyncio.run(main())