#!/usr/bin/env python3
"""
Complete Token Discovery Pipeline

This script runs the complete token discovery pipeline with all API fixes integrated.
"""

import os
import sys
import asyncio
import logging
import json
import time
import datetime
from typing import Dict, List, Optional, Any
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

try:
    # Import our API modules with fixes
    from unified_token_client import UnifiedTokenClient
except ImportError as e:
    logger.error(f"Error importing UnifiedTokenClient: {e}")
    sys.exit(1)

class DiscoveryPipeline:
    """
    Complete token discovery pipeline
    """
    
    def __init__(self, config=None):
        """
        Initialize the discovery pipeline
        
        Parameters:
        - config: Optional pipeline configuration
        """
        # Default configuration
        self.config = {
            "max_tokens": 10,  # Maximum tokens to discover per run
            "max_age_hours": 48,  # Maximum age of tokens to discover
            "buy_confidence_threshold": 70,  # Minimum confidence for buy signal
            "min_market_cap": 50000,  # Minimum market cap in USD
            "max_market_cap": 500000,  # Maximum market cap in USD
            "min_liquidity": 25000,  # Minimum liquidity in USD
            "max_liquidity": 300000,  # Maximum liquidity in USD
            "min_social_score": 60,  # Minimum social score
            "max_risk_level": 3,  # Maximum risk level (1-5)
            "min_volume_24h": 5000,  # Minimum 24h volume in USD
            "take_profit_percentage": 100,  # Sell when profit reaches 100%
            "stop_loss_percentage": 20,  # Sell when loss reaches 20%
            "force_sell_time_hours": 24  # Force sell after 24 hours
        }
        
        # Override with provided config
        if config:
            self.config.update(config)
        
        # Initialize API client
        self.client = UnifiedTokenClient()
        
        # Discovered tokens
        self.discovered_tokens = []
        
        # Buy signals
        self.buy_signals = []
        
        # Tracking positions
        self.positions = []
    
    async def run_discovery(self):
        """
        Run the token discovery phase
        
        Returns:
        - List of discovered tokens
        """
        logger.info("Running token discovery phase...")
        
        # Discover tokens
        tokens = await self.client.discover_tokens(
            limit=self.config["max_tokens"],
            max_age_hours=self.config["max_age_hours"]
        )
        
        if not tokens:
            logger.warning("No tokens discovered")
            return []
        
        logger.info(f"Discovered {len(tokens)} tokens")
        self.discovered_tokens = tokens
        
        return tokens
    
    async def filter_tokens(self, tokens):
        """
        Filter tokens based on criteria
        
        Parameters:
        - tokens: List of tokens to filter
        
        Returns:
        - List of filtered tokens
        """
        logger.info(f"Filtering {len(tokens)} tokens...")
        
        filtered_tokens = []
        
        for token in tokens:
            # Get token address
            address = token.get("address")
            if not address:
                logger.warning(f"Token missing address: {token}")
                continue
            
            # Get complete token details
            try:
                details = await self.client.get_token_details(address)
                if not details:
                    logger.warning(f"Could not get details for token {address}")
                    continue
                
                # Apply filters
                market_cap = details.get("market_cap")
                liquidity = details.get("liquidity")
                volume_24h = details.get("volume_24h")
                
                # Skip if any required values are missing
                if not market_cap or not liquidity:
                    # Try to calculate market cap from supply and price
                    price = details.get("price")
                    supply = details.get("supply")
                    
                    if price and supply:
                        market_cap = price * supply
                        details["market_cap"] = market_cap
                    else:
                        logger.warning(f"Token {address} missing required metrics")
                        continue
                
                # Apply strict filters
                if market_cap < self.config["min_market_cap"] or market_cap > self.config["max_market_cap"]:
                    continue
                
                if liquidity and (liquidity < self.config["min_liquidity"] or liquidity > self.config["max_liquidity"]):
                    continue
                
                if volume_24h and volume_24h < self.config["min_volume_24h"]:
                    continue
                
                # Token passed all filters
                filtered_tokens.append(details)
            
            except Exception as e:
                logger.error(f"Error filtering token {address}: {e}")
                continue
        
        logger.info(f"Filtered down to {len(filtered_tokens)} tokens")
        return filtered_tokens
    
    async def verify_tokens(self, tokens):
        """
        Verify tokens security and social metrics
        
        Parameters:
        - tokens: List of tokens to verify
        
        Returns:
        - List of verified tokens with security and social data
        """
        logger.info(f"Verifying {len(tokens)} tokens...")
        
        verified_tokens = []
        
        for token in tokens:
            address = token.get("address")
            symbol = token.get("symbol")
            
            if not address or not symbol:
                logger.warning(f"Token missing address or symbol: {token}")
                continue
            
            try:
                # Check security
                security = await self.client.check_token_safety(address)
                if not security:
                    logger.warning(f"Could not get security check for {symbol}")
                    continue
                
                # Apply security filters
                if security.get("risk_level", 5) > self.config["max_risk_level"]:
                    logger.info(f"Token {symbol} rejected: Risk level too high ({security.get('risk_level')})")
                    continue
                
                if not security.get("is_safe", False):
                    logger.info(f"Token {symbol} rejected: Failed security check")
                    continue
                
                # Check social metrics
                social = await self.client.calculate_social_score(symbol)
                if not social:
                    logger.warning(f"Could not get social score for {symbol}")
                    continue
                
                # Apply social filters
                if social.get("social_score", 0) < self.config["min_social_score"]:
                    logger.info(f"Token {symbol} rejected: Social score too low ({social.get('social_score')})")
                    continue
                
                # Combine all data
                verified_token = {
                    **token,
                    "security": security,
                    "social": social,
                    "verification_time": int(time.time())
                }
                
                verified_tokens.append(verified_token)
            
            except Exception as e:
                logger.error(f"Error verifying token {symbol}: {e}")
                continue
        
        logger.info(f"Verified {len(verified_tokens)} tokens")
        return verified_tokens
    
    async def generate_signals(self, tokens):
        """
        Generate trading signals for verified tokens
        
        Parameters:
        - tokens: List of verified tokens
        
        Returns:
        - List of signals
        """
        logger.info(f"Generating signals for {len(tokens)} tokens...")
        
        signals = []
        
        for token in tokens:
            address = token.get("address")
            symbol = token.get("symbol")
            name = token.get("name", f"Token {symbol}")
            price = token.get("price")
            
            if not all([address, symbol, price]):
                logger.warning(f"Token missing required fields: {token}")
                continue
            
            try:
                # Run comprehensive analysis
                analysis = await self.client.analyze_token(address, symbol)
                
                # Generate signal based on analysis
                signal = {
                    "token_address": address,
                    "token_symbol": symbol,
                    "token_name": name,
                    "price": price,
                    "action": "NONE",
                    "confidence": analysis.get("confidence_score", 0),
                    "timestamp": int(time.time()),
                    "parameters": {
                        "take_profit": self.config["take_profit_percentage"],
                        "stop_loss": self.config["stop_loss_percentage"],
                        "max_hold_time": self.config["force_sell_time_hours"]
                    },
                    "analysis": analysis
                }
                
                # Determine action
                if analysis.get("should_buy", False) and analysis.get("confidence_score", 0) >= self.config["buy_confidence_threshold"]:
                    signal["action"] = "BUY"
                    self.buy_signals.append(signal)
                
                signals.append(signal)
            
            except Exception as e:
                logger.error(f"Error generating signal for {symbol}: {e}")
                continue
        
        logger.info(f"Generated {len(signals)} signals, {len(self.buy_signals)} BUY signals")
        return signals
    
    async def execute_signals(self, signals):
        """
        Execute trading signals (in a real system, this would interact with a trading API)
        
        Parameters:
        - signals: List of signals to execute
        
        Returns:
        - True if successful
        """
        logger.info(f"Executing {len(signals)} signals...")
        
        # In a real system, this would interact with a trading API
        # For now, we'll just log the signals and simulate position tracking
        
        for signal in signals:
            action = signal.get("action")
            symbol = signal.get("token_symbol")
            price = signal.get("price")
            
            if action == "BUY":
                logger.info(f"🟢 BUY signal for {symbol} at ${price:.6f}")
                
                # Simulate adding to positions
                position = {
                    "token_address": signal.get("token_address"),
                    "token_symbol": symbol,
                    "entry_price": price,
                    "entry_time": signal.get("timestamp"),
                    "take_profit_price": price * (1 + signal.get("parameters", {}).get("take_profit", 100) / 100),
                    "stop_loss_price": price * (1 - signal.get("parameters", {}).get("stop_loss", 20) / 100),
                    "max_hold_time": signal.get("timestamp") + signal.get("parameters", {}).get("max_hold_time", 24) * 3600,
                    "status": "OPEN"
                }
                
                self.positions.append(position)
            
            elif action == "SELL":
                logger.info(f"🔴 SELL signal for {symbol} at ${price:.6f}")
                
                # Update position status
                for position in self.positions:
                    if position.get("token_symbol") == symbol and position.get("status") == "OPEN":
                        position["status"] = "CLOSED"
                        position["exit_price"] = price
                        position["exit_time"] = signal.get("timestamp")
                        position["profit_percentage"] = (price / position.get("entry_price") - 1) * 100
            
            elif action == "TAKE_PROFIT":
                logger.info(f"💰 TAKE PROFIT signal for {symbol} at ${price:.6f}")
                
                # Update position status
                for position in self.positions:
                    if position.get("token_symbol") == symbol and position.get("status") == "OPEN":
                        position["status"] = "CLOSED"
                        position["exit_price"] = price
                        position["exit_time"] = signal.get("timestamp")
                        position["profit_percentage"] = (price / position.get("entry_price") - 1) * 100
                        position["close_reason"] = "TAKE_PROFIT"
        
        return True
    
    async def monitor_positions(self):
        """
        Monitor open positions for take profit/stop loss
        
        Returns:
        - List of updated positions
        """
        logger.info(f"Monitoring {len(self.positions)} positions...")
        
        # In a real system, this would fetch current prices and check against thresholds
        # For now, we'll just log the positions
        
        open_positions = [p for p in self.positions if p.get("status") == "OPEN"]
        logger.info(f"Open positions: {len(open_positions)}")
        
        for position in open_positions:
            symbol = position.get("token_symbol")
            entry_price = position.get("entry_price")
            take_profit_price = position.get("take_profit_price")
            stop_loss_price = position.get("stop_loss_price")
            max_hold_time = position.get("max_hold_time")
            
            logger.info(f"Position: {symbol}, Entry: ${entry_price:.6f}, TP: ${take_profit_price:.6f}, SL: ${stop_loss_price:.6f}")
            
            # Get current price
            address = position.get("token_address")
            current_price = None
            
            try:
                current_price = await self.client.get_token_price(address)
                
                if current_price:
                    profit_percentage = (current_price / entry_price - 1) * 100
                    logger.info(f"Current price: ${current_price:.6f}, Profit: {profit_percentage:.2f}%")
                    
                    # Check take profit
                    if current_price >= take_profit_price:
                        logger.info(f"💰 TAKE PROFIT triggered for {symbol}")
                        position["status"] = "CLOSED"
                        position["exit_price"] = current_price
                        position["exit_time"] = int(time.time())
                        position["profit_percentage"] = profit_percentage
                        position["close_reason"] = "TAKE_PROFIT"
                    
                    # Check stop loss
                    elif current_price <= stop_loss_price:
                        logger.info(f"🛑 STOP LOSS triggered for {symbol}")
                        position["status"] = "CLOSED"
                        position["exit_price"] = current_price
                        position["exit_time"] = int(time.time())
                        position["profit_percentage"] = profit_percentage
                        position["close_reason"] = "STOP_LOSS"
                
                # Check max hold time
                if time.time() > max_hold_time and position.get("status") == "OPEN":
                    logger.info(f"⏱️ MAX HOLD TIME reached for {symbol}")
                    position["status"] = "CLOSED"
                    position["exit_price"] = current_price or entry_price
                    position["exit_time"] = int(time.time())
                    position["profit_percentage"] = ((current_price or entry_price) / entry_price - 1) * 100
                    position["close_reason"] = "MAX_HOLD_TIME"
            
            except Exception as e:
                logger.error(f"Error monitoring position for {symbol}: {e}")
        
        return self.positions
    
    async def generate_report(self):
        """
        Generate a report of the pipeline run
        
        Returns:
        - Report dictionary
        """
        logger.info("Generating pipeline report...")
        
        # Count tokens at each stage
        discovered_count = len(self.discovered_tokens)
        buy_signals_count = len(self.buy_signals)
        open_positions_count = len([p for p in self.positions if p.get("status") == "OPEN"])
        closed_positions_count = len([p for p in self.positions if p.get("status") == "CLOSED"])
        
        # Calculate performance metrics
        profit_sum = sum([p.get("profit_percentage", 0) for p in self.positions if p.get("status") == "CLOSED"])
        avg_profit = profit_sum / closed_positions_count if closed_positions_count > 0 else 0
        
        profitable_positions = [p for p in self.positions if p.get("status") == "CLOSED" and p.get("profit_percentage", 0) > 0]
        win_rate = len(profitable_positions) / closed_positions_count if closed_positions_count > 0 else 0
        
        # Generate report
        report = {
            "timestamp": int(time.time()),
            "date": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "pipeline_config": self.config,
            "metrics": {
                "discovered_tokens": discovered_count,
                "buy_signals": buy_signals_count,
                "open_positions": open_positions_count,
                "closed_positions": closed_positions_count,
                "avg_profit_percentage": avg_profit,
                "win_rate": win_rate
            },
            "positions": self.positions,
            "buy_signals": self.buy_signals
        }
        
        # Log summary
        logger.info(f"Pipeline Report:")
        logger.info(f"  - Discovered Tokens: {discovered_count}")
        logger.info(f"  - Buy Signals: {buy_signals_count}")
        logger.info(f"  - Open Positions: {open_positions_count}")
        logger.info(f"  - Closed Positions: {closed_positions_count}")
        logger.info(f"  - Average Profit: {avg_profit:.2f}%")
        logger.info(f"  - Win Rate: {win_rate:.2f}")
        
        return report
    
    async def run_full_pipeline(self):
        """
        Run the full pipeline
        
        Returns:
        - Pipeline report
        """
        logger.info("==== Starting Full Pipeline Run ====")
        
        try:
            # Step 1: Discover tokens
            tokens = await self.run_discovery()
            if not tokens:
                logger.warning("No tokens discovered, aborting pipeline")
                return await self.generate_report()
            
            # Step 2: Filter tokens
            filtered_tokens = await self.filter_tokens(tokens)
            if not filtered_tokens:
                logger.warning("No tokens passed filters, aborting pipeline")
                return await self.generate_report()
            
            # Step 3: Verify tokens
            verified_tokens = await self.verify_tokens(filtered_tokens)
            if not verified_tokens:
                logger.warning("No tokens passed verification, aborting pipeline")
                return await self.generate_report()
            
            # Step 4: Generate signals
            signals = await self.generate_signals(verified_tokens)
            
            # Step 5: Execute signals
            await self.execute_signals(signals)
            
            # Step 6: Monitor positions
            await self.monitor_positions()
            
            # Step: Generate report
            report = await self.generate_report()
            
            logger.info("==== Pipeline Run Completed Successfully ====")
            return report
        
        except Exception as e:
            logger.error(f"Error in pipeline: {e}")
            # Generate report despite error
            report = await self.generate_report()
            report["error"] = str(e)
            return report

async def run_pipeline():
    """
    Run the pipeline with default configuration
    """
    pipeline = DiscoveryPipeline()
    report = await pipeline.run_full_pipeline()
    
    # Save report to file
    report_path = "pipeline_report.json"
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)
    
    logger.info(f"Report saved to {report_path}")
    return report

async def main():
    """Main function"""
    logger.info("Starting pipeline...")
    await run_pipeline()
    logger.info("Pipeline completed")

if __name__ == "__main__":
    asyncio.run(main())