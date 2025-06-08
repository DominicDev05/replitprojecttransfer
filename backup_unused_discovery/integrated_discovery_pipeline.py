#!/usr/bin/env python3
"""
Integrated Solana Token Discovery Pipeline

This module integrates the improved Solana Tracker discovery system
into the main token discovery pipeline, replacing the old system.
"""

import os
import time
import json
import asyncio
import logging
import random
from datetime import datetime
from typing import Dict, Any, List, Optional

# Import the improved discovery system
from improved_solana_tracker import ImprovedSolanaTrackerDiscovery

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    filename='integrated_pipeline.log'
)
logger = logging.getLogger("integrated_pipeline")

# Create a console handler for better visibility
console = logging.StreamHandler()
console.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
console.setFormatter(formatter)
logger.addHandler(console)

class IntegratedDiscoveryPipeline:
    """
    Integrated discovery pipeline using Solana Tracker API.
    """
    
    def __init__(self):
        """Initialize the integrated discovery pipeline"""
        # Initialize the improved Solana Tracker discovery
        self.tracker_discovery = ImprovedSolanaTrackerDiscovery()
        
        # Standard criteria for production use
        self.criteria = {
            "max_age_hours": 72,
            "min_market_cap": 30000,
            "max_market_cap": 15000000,
            "min_volume_5m": 1000,
            "min_liquidity": 5000
        }
        
        # Token processing queue
        self.token_queue = []
        
        # Processing status tracking
        self.processing_results = {
            "discovered": 0,
            "security_verified": 0,
            "social_verified": 0,
            "passed_decision": 0,
            "signals_generated": 0
        }
        
        # Token data storage
        self.processed_tokens_file = "integrated_processed_tokens.json"
        self.processed_tokens = set()
        self._load_processed_tokens()
    
    def _load_processed_tokens(self):
        """Load processed tokens from file"""
        try:
            with open(self.processed_tokens_file, "r") as f:
                self.processed_tokens = set(json.load(f))
            logger.info(f"Loaded {len(self.processed_tokens)} processed tokens")
        except (FileNotFoundError, json.JSONDecodeError):
            logger.info("No processed tokens file found, starting fresh")
            self.processed_tokens = set()
    
    def _save_processed_tokens(self):
        """Save processed tokens to file"""
        with open(self.processed_tokens_file, "w") as f:
            json.dump(list(self.processed_tokens), f)
        logger.info(f"Saved {len(self.processed_tokens)} processed tokens")
    
    async def discover_tokens(self):
        """Discover new tokens using Solana Tracker"""
        logger.info("Starting token discovery...")
        
        tokens = await self.tracker_discovery.discover_tokens(self.criteria)
        
        # Filter out already processed tokens
        new_tokens = []
        for token in tokens:
            address = token.get('address')
            if address and address not in self.processed_tokens:
                new_tokens.append(token)
        
        # Add to processing queue
        self.token_queue.extend(new_tokens)
        
        # Update statistics
        self.processing_results["discovered"] += len(new_tokens)
        
        logger.info(f"Discovered {len(new_tokens)} new tokens, {len(self.token_queue)} in queue")
        return len(new_tokens)
    
    async def security_verification(self, token):
        """
        Perform security verification on a token.
        
        Args:
            token: Token data
            
        Returns:
            Security score between 0 and 100, or None if verification failed
        """
        logger.info(f"Performing security verification for {token.get('symbol')} ({token.get('address')})")
        
        # Placeholder for actual security verification logic
        # Would integrate with your existing security verification module
        
        # For testing, simulate security verification with a random score
        # In production, replace with actual security verification
        security_score = random.randint(60, 95)
        
        # Simulate some percentage of failures
        if random.random() < 0.1:  # 10% chance of failure
            logger.warning(f"Security verification failed for {token.get('symbol')}")
            return None
        
        logger.info(f"Security verification passed with score {security_score}")
        self.processing_results["security_verified"] += 1
        return security_score
    
    async def social_verification(self, token):
        """
        Perform social verification on a token.
        
        Args:
            token: Token data
            
        Returns:
            Social score between 0 and 100, or None if verification failed
        """
        logger.info(f"Performing social verification for {token.get('symbol')} ({token.get('address')})")
        
        # Placeholder for actual social verification logic
        # Would integrate with your existing social verification module
        
        # For testing, simulate social verification with a random score
        # In production, replace with actual social verification
        social_score = random.randint(50, 90)
        
        # Simulate some percentage of failures
        if random.random() < 0.2:  # 20% chance of failure
            logger.warning(f"Social verification failed for {token.get('symbol')}")
            return None
        
        logger.info(f"Social verification passed with score {social_score}")
        self.processing_results["social_verified"] += 1
        return social_score
    
    async def decision_stage(self, token, security_score, social_score):
        """
        Decide whether to generate a signal for a token.
        
        Args:
            token: Token data
            security_score: Security verification score
            social_score: Social verification score
            
        Returns:
            Whether to generate a signal
        """
        logger.info(f"Decision stage for {token.get('symbol')} ({token.get('address')})")
        
        # Calculate a total score based on the weighted security, social, and volume scores
        volume_score = min(100, token.get('volume_5m', 0) / 20)  # Score based on 5min volume
        
        # Weight the scores
        total_score = (
            security_score * 0.4 +  # 40% security
            social_score * 0.3 +    # 30% social
            volume_score * 0.3      # 30% volume
        )
        
        # Decision threshold (80 out of 100)
        threshold = 80
        
        result = total_score >= threshold
        
        if result:
            logger.info(f"Token {token.get('symbol')} passed decision with score {total_score:.1f}")
            self.processing_results["passed_decision"] += 1
        else:
            logger.info(f"Token {token.get('symbol')} failed decision with score {total_score:.1f} (threshold: {threshold})")
        
        return result
    
    async def generate_signal(self, token, security_score, social_score):
        """
        Generate a signal for a token.
        
        Args:
            token: Token data
            security_score: Security verification score
            social_score: Social verification score
            
        Returns:
            Signal data
        """
        logger.info(f"Generating signal for {token.get('symbol')} ({token.get('address')})")
        
        # Placeholder for actual signal generation logic
        # Would integrate with your existing signal generation module
        
        # Calculate risk level (1-5, lower is safer)
        risk_level = 6 - int(security_score / 20)  # Transform 0-100 to 5-1
        risk_level = max(1, min(5, risk_level))    # Ensure between 1 and 5
        
        # Calculate market cap-based targets
        market_cap = token.get('market_cap', 0)
        
        # Larger multiplier for smaller market caps
        if market_cap < 100000:
            multiplier = 10
        elif market_cap < 500000:
            multiplier = 7
        elif market_cap < 1000000:
            multiplier = 5
        elif market_cap < 5000000:
            multiplier = 3
        else:
            multiplier = 2
        
        # Adjust multiplier based on security & social factors
        security_adjustment = (security_score - 50) / 100  # -0.5 to +0.5
        social_adjustment = (social_score - 50) / 100      # -0.5 to +0.5
        
        adjusted_multiplier = multiplier * (1 + security_adjustment + social_adjustment)
        
        # Format target nicely
        formatted_target = f"{adjusted_multiplier:.1f}x"
        
        # Signal data
        signal = {
            "token": {
                "name": token.get('name'),
                "symbol": token.get('symbol'),
                "address": token.get('address'),
                "price": token.get('price', 0),
                "market_cap": market_cap,
                "volume_5m": token.get('volume_5m', 0),
                "age_hours": token.get('age_hours', 0)
            },
            "analysis": {
                "security_score": security_score,
                "social_score": social_score,
                "risk_level": risk_level,
                "target_multiplier": adjusted_multiplier,
                "formatted_target": formatted_target
            },
            "timestamp": time.time()
        }
        
        # In a real implementation, this would send the signal to Telegram
        # For now, just log it and save to file
        with open(f"signals/{token.get('symbol')}_{int(time.time())}.json", "w") as f:
            os.makedirs("signals", exist_ok=True)
            json.dump(signal, f, indent=2)
        
        logger.info(f"Generated signal for {token.get('symbol')} with target {formatted_target}")
        self.processing_results["signals_generated"] += 1
        
        return signal
    
    async def process_token(self, token):
        """
        Process a single token through the entire pipeline.
        
        Args:
            token: Token data
            
        Returns:
            Whether processing was successful
        """
        symbol = token.get('symbol', 'Unknown')
        address = token.get('address', '')
        
        try:
            logger.info(f"Processing token: {symbol} ({address})")
            
            # Add to processed tokens to avoid reprocessing
            self.processed_tokens.add(address)
            self._save_processed_tokens()
            
            # 1. Security verification
            security_score = await self.security_verification(token)
            if security_score is None:
                logger.warning(f"Token {symbol} failed security verification")
                return False
            
            # 2. Social verification
            social_score = await self.social_verification(token)
            if social_score is None:
                logger.warning(f"Token {symbol} failed social verification")
                return False
            
            # 3. Decision stage
            signal_decision = await self.decision_stage(token, security_score, social_score)
            if not signal_decision:
                logger.info(f"Token {symbol} did not pass decision stage")
                return False
            
            # 4. Generate and send signal
            signal = await self.generate_signal(token, security_score, social_score)
            if signal:
                logger.info(f"Successfully generated signal for {symbol}")
                return True
            else:
                logger.warning(f"Failed to generate signal for {symbol}")
                return False
            
        except Exception as e:
            logger.error(f"Error processing token {symbol}: {e}")
            return False
    
    async def process_queue(self):
        """Process all tokens in the queue"""
        logger.info(f"Processing queue with {len(self.token_queue)} tokens")
        
        processed_count = 0
        
        while self.token_queue:
            token = self.token_queue.pop(0)
            success = await self.process_token(token)
            processed_count += 1
            
            # Add a small delay between tokens to avoid overloading external APIs
            await asyncio.sleep(2)
        
        logger.info(f"Processed {processed_count} tokens")
        return processed_count
    
    async def run_discovery_cycle(self):
        """Run a complete discovery cycle"""
        start_time = time.time()
        logger.info("Starting discovery cycle")
        
        # Discovery phase
        await self.discover_tokens()
        
        # Processing phase
        await self.process_queue()
        
        # Print statistics
        duration = time.time() - start_time
        logger.info(f"Discovery cycle completed in {duration:.1f} seconds")
        logger.info(f"Statistics: {self.processing_results}")
    
    async def start(self, run_once=False):
        """
        Start the pipeline.
        
        Args:
            run_once: Whether to run just once or continuously
        """
        try:
            if run_once:
                await self.run_discovery_cycle()
            else:
                while True:
                    await self.run_discovery_cycle()
                    
                    # Wait before next cycle (30 seconds)
                    logger.info("Waiting 30 seconds before next cycle")
                    await asyncio.sleep(30)
        finally:
            # Clean up resources
            await self.tracker_discovery.close()

async def main():
    """Run the integrated discovery pipeline"""
    pipeline = IntegratedDiscoveryPipeline()
    
    # For testing, run a single cycle
    # In production, set run_once=False for continuous operation
    await pipeline.start(run_once=True)

if __name__ == "__main__":
    # Create signals directory if it doesn't exist
    os.makedirs("signals", exist_ok=True)
    
    # Run the pipeline
    asyncio.run(main())