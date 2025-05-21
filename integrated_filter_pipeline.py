#!/usr/bin/env python3
"""
Integrated Filter-Based Token Discovery Pipeline

This module integrates the Solana Tracker-based discovery system with
the existing security verification, social verification and signal generation
components to create a complete pipeline.
"""

import os
import json
import time
import logging
import asyncio
import random
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta

# Import discovery module
from solana_tracker_discovery import SolanaTrackerDiscovery

# Import verification components
from security_verification import SecurityVerifier
from social_verification import SocialVerifier

# Import signal generation components  
from signal_generator import SignalGenerator
from telegram_sender import TelegramSender

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("integrated_filter_pipeline.log")
    ]
)
logger = logging.getLogger("integrated_pipeline")

# Create necessary directories
os.makedirs("data", exist_ok=True)

# Constants
STAGE_QUEUES_FILE = "data/stage_queues.json"
PROCESSED_TOKENS_FILE = "data/integrated_processed_tokens.json"
DECISION_STAGE_THRESHOLD = 55  # Minimum score to pass to signal stage

class IntegratedFilterPipeline:
    """
    Integrated pipeline that combines filter-based discovery with
    existing security and social verification components.
    """
    
    def __init__(self):
        """Initialize the integrated pipeline"""
        # Initialize components
        self.discovery = SolanaTrackerDiscovery()
        self.security_verifier = SecurityVerifier()
        self.social_verifier = SocialVerifier()
        self.signal_generator = SignalGenerator()
        self.telegram_sender = TelegramSender()
        
        # Stage queues
        self.stage_queues = {
            "discovery": [],    # Tokens from discovery stage
            "security": [],     # Tokens that passed discovery and await security verification
            "social": [],       # Tokens that passed security and await social verification
            "decision": [],     # Tokens that passed social and await decision evaluation
            "signal": []        # Tokens that passed decision and await signal generation
        }
        
        # Set of processed token addresses
        self.processed_tokens = set()
        
        # Stage processing times
        self.last_stage_process = {
            "discovery": 0,     # Last time discovery stage was processed
            "security": 0,      # Last time security stage was processed
            "social": 0,        # Last time social stage was processed
            "decision": 0,      # Last time decision stage was processed
            "signal": 0         # Last time signal stage was processed
        }
        
        # Stage processing intervals (in seconds)
        self.stage_intervals = {
            "discovery": 30,    # Process discovery every 30 seconds
            "security": 60,     # Process security every 60 seconds
            "social": 120,      # Process social every 2 minutes
            "decision": 60,     # Process decision every 60 seconds
            "signal": 300       # Process signal every 5 minutes
        }
        
        # Load cached data
        self._load_cache()
        
        logger.info("Initialized IntegratedFilterPipeline")
    
    def _load_cache(self):
        """Load cached stage queues and processed tokens"""
        try:
            # Load stage queues
            if os.path.exists(STAGE_QUEUES_FILE):
                with open(STAGE_QUEUES_FILE, "r") as f:
                    saved_queues = json.load(f)
                    # Copy saved queues to stage_queues
                    for stage, queue in saved_queues.items():
                        if stage in self.stage_queues:
                            self.stage_queues[stage] = queue
                    
                    logger.info(f"Loaded stage queues with {sum(len(q) for q in self.stage_queues.values())} tokens")
            
            # Load processed tokens
            if os.path.exists(PROCESSED_TOKENS_FILE):
                with open(PROCESSED_TOKENS_FILE, "r") as f:
                    self.processed_tokens = set(json.load(f))
                    logger.info(f"Loaded {len(self.processed_tokens)} processed tokens")
        
        except Exception as e:
            logger.error(f"Error loading cache: {e}")
    
    def _save_cache(self):
        """Save stage queues and processed tokens to cache"""
        try:
            # Save stage queues
            with open(STAGE_QUEUES_FILE, "w") as f:
                json.dump(self.stage_queues, f, indent=2)
            
            # Save processed tokens
            with open(PROCESSED_TOKENS_FILE, "w") as f:
                json.dump(list(self.processed_tokens), f, indent=2)
            
            logger.info("Saved pipeline cache")
        except Exception as e:
            logger.error(f"Error saving cache: {e}")
    
    def mark_token_as_processed(self, token_address: str):
        """
        Mark a token as fully processed
        
        Args:
            token_address: Token address to mark as processed
        """
        if token_address and token_address not in self.processed_tokens:
            self.processed_tokens.add(token_address)
            
            # Also mark as processed in discovery component
            self.discovery.mark_token_as_processed(token_address)
            
            # Save cache
            self._save_cache()
            logger.info(f"Marked token {token_address} as processed")
    
    async def process_discovery_stage(self):
        """Process the discovery stage to find new tokens"""
        logger.info("Processing discovery stage")
        
        # Update last process time
        self.last_stage_process["discovery"] = time.time()
        
        try:
            # Discover new tokens
            await self.discovery.ensure_session()
            tokens = await self.discovery.discover_tokens()
            
            # Get tokens from the discovery component
            new_token_count = 0
            for _ in range(min(5, len(tokens))):  # Process up to 5 tokens at a time
                token = await self.discovery.get_next_token()
                if not token:
                    break
                
                token_address = token.get("address")
                if token_address and token_address not in self.processed_tokens:
                    # Add token address to the token record for easy access
                    token["address"] = token_address
                    
                    # Add to security queue
                    self.stage_queues["security"].append(token)
                    new_token_count += 1
                    
                    logger.info(f"Added token {token.get('symbol')} ({token_address}) to security queue")
            
            if new_token_count > 0:
                self._save_cache()
                logger.info(f"Added {new_token_count} tokens to security queue")
            else:
                logger.info("No new tokens added to security queue")
        
        except Exception as e:
            logger.error(f"Error in discovery stage: {e}")
    
    async def process_security_stage(self):
        """Process the security stage to verify token safety"""
        if not self.stage_queues["security"]:
            logger.info("No tokens in security queue")
            return
        
        logger.info(f"Processing security stage ({len(self.stage_queues['security'])} tokens in queue)")
        
        # Update last process time
        self.last_stage_process["security"] = time.time()
        
        try:
            # Process one token at a time for security verification
            token = self.stage_queues["security"].pop(0)
            token_address = token.get("address")
            
            if not token_address:
                logger.warning("Token without address found in security queue")
                return
            
            # Verify token security
            logger.info(f"Verifying security for token {token.get('symbol')} ({token_address})")
            is_safe, security_details = await self.security_verifier.verify_token_safety(token_address)
            
            # Calculate security score (0-100)
            security_score = security_details.get("score", 0) if security_details else 0
            
            # Add security information to token record
            token["security_verified"] = is_safe
            token["security_score"] = security_score
            token["security_details"] = security_details
            token["security_time"] = time.time()
            
            # If safe, add to social queue, otherwise mark as processed
            if is_safe and security_score >= 40:  # Minimum security score to proceed
                self.stage_queues["social"].append(token)
                logger.info(f"Token {token.get('symbol')} passed security verification with score {security_score}, added to social queue")
            else:
                self.mark_token_as_processed(token_address)
                logger.info(f"Token {token.get('symbol')} failed security verification with score {security_score}")
            
            # Save updated queues
            self._save_cache()
        
        except Exception as e:
            logger.error(f"Error in security stage: {e}")
    
    async def process_social_stage(self):
        """Process the social stage to verify token social presence"""
        if not self.stage_queues["social"]:
            logger.info("No tokens in social queue")
            return
        
        logger.info(f"Processing social stage ({len(self.stage_queues['social'])} tokens in queue)")
        
        # Update last process time
        self.last_stage_process["social"] = time.time()
        
        try:
            # Process one token at a time for social verification
            token = self.stage_queues["social"].pop(0)
            token_address = token.get("address")
            
            if not token_address:
                logger.warning("Token without address found in social queue")
                return
            
            # Get token symbol for social search
            token_symbol = token.get("symbol", "")
            if not token_symbol:
                logger.warning(f"Token {token_address} has no symbol for social verification")
                self.mark_token_as_processed(token_address)
                return
            
            # Verify token social presence
            logger.info(f"Verifying social presence for token {token_symbol} ({token_address})")
            social_score, social_details = await self.social_verifier.verify_token_social(
                token_symbol, token_address
            )
            
            # Add social information to token record
            token["social_score"] = social_score
            token["social_details"] = social_details
            token["social_time"] = time.time()
            
            # Add to decision queue if social score is acceptable
            if social_score >= 30:  # Minimum social score to proceed
                self.stage_queues["decision"].append(token)
                logger.info(f"Token {token.get('symbol')} passed social verification with score {social_score}, added to decision queue")
            else:
                self.mark_token_as_processed(token_address)
                logger.info(f"Token {token.get('symbol')} failed social verification with score {social_score}")
            
            # Save updated queues
            self._save_cache()
        
        except Exception as e:
            logger.error(f"Error in social stage: {e}")
    
    async def process_decision_stage(self):
        """Process the decision stage to evaluate tokens"""
        if not self.stage_queues["decision"]:
            logger.info("No tokens in decision queue")
            return
        
        logger.info(f"Processing decision stage ({len(self.stage_queues['decision'])} tokens in queue)")
        
        # Update last process time
        self.last_stage_process["decision"] = time.time()
        
        try:
            # Process one token at a time for decision evaluation
            token = self.stage_queues["decision"].pop(0)
            token_address = token.get("address")
            
            if not token_address:
                logger.warning("Token without address found in decision queue")
                return
            
            # Get scores for decision
            security_score = token.get("security_score", 0)
            social_score = token.get("social_score", 0)
            
            # Calculate volume score (0-100) based on volume and market cap
            volume_5m = token.get("volume_5m", 0)
            market_cap = token.get("market_cap", 0)
            
            volume_score = 0
            if market_cap > 0:
                # Calculate volume/market cap ratio (higher is better)
                volume_ratio = (volume_5m * 288) / market_cap  # Scale to 24h volume
                
                # Score based on ratio (5% daily volume = 100 score)
                volume_score = min(100, volume_ratio * 2000)
            
            # Calculate weighted decision score
            decision_score = (
                0.4 * security_score +  # 40% security
                0.3 * social_score +    # 30% social
                0.3 * volume_score      # 30% volume
            )
            
            # Add decision information to token record
            token["volume_score"] = volume_score
            token["decision_score"] = decision_score
            token["decision_time"] = time.time()
            
            # If decision score passes threshold, add to signal queue
            if decision_score >= DECISION_STAGE_THRESHOLD:
                self.stage_queues["signal"].append(token)
                logger.info(f"Token {token.get('symbol')} passed decision stage with score {decision_score:.1f}, added to signal queue")
            else:
                self.mark_token_as_processed(token_address)
                logger.info(f"Token {token.get('symbol')} failed decision stage with score {decision_score:.1f}")
            
            # Save updated queues
            self._save_cache()
        
        except Exception as e:
            logger.error(f"Error in decision stage: {e}")
    
    async def process_signal_stage(self):
        """Process the signal stage to generate and send signals"""
        if not self.stage_queues["signal"]:
            logger.info("No tokens in signal queue")
            return
        
        logger.info(f"Processing signal stage ({len(self.stage_queues['signal'])} tokens in queue)")
        
        # Update last process time
        self.last_stage_process["signal"] = time.time()
        
        try:
            # Process one token at a time for signal generation
            token = self.stage_queues["signal"].pop(0)
            token_address = token.get("address")
            
            if not token_address:
                logger.warning("Token without address found in signal queue")
                return
            
            # Generate signal for token
            logger.info(f"Generating signal for token {token.get('symbol')} ({token_address})")
            signal = self.signal_generator.generate_token_signal(token)
            
            # Add signal to token record
            token["signal"] = signal
            token["signal_time"] = time.time()
            
            # Send signal to Telegram
            await self.telegram_sender.send_token_signal(signal)
            
            # Mark token as processed
            self.mark_token_as_processed(token_address)
            logger.info(f"Generated and sent signal for token {token.get('symbol')}")
            
            # Save updated queues
            self._save_cache()
        
        except Exception as e:
            logger.error(f"Error in signal stage: {e}")
    
    async def run_pipeline_once(self):
        """Run the pipeline once, processing each stage if due"""
        now = time.time()
        
        # Process each stage if it's due
        if now - self.last_stage_process["discovery"] >= self.stage_intervals["discovery"]:
            await self.process_discovery_stage()
        
        if now - self.last_stage_process["security"] >= self.stage_intervals["security"]:
            await self.process_security_stage()
        
        if now - self.last_stage_process["social"] >= self.stage_intervals["social"]:
            await self.process_social_stage()
        
        if now - self.last_stage_process["decision"] >= self.stage_intervals["decision"]:
            await self.process_decision_stage()
        
        if now - self.last_stage_process["signal"] >= self.stage_intervals["signal"]:
            await self.process_signal_stage()
    
    async def run_pipeline(self, duration_seconds: int = 3600):
        """
        Run the pipeline for a specific duration
        
        Args:
            duration_seconds: Duration to run in seconds (default: 1 hour)
        """
        logger.info(f"Starting pipeline for {duration_seconds} seconds")
        
        start_time = time.time()
        end_time = start_time + duration_seconds
        
        try:
            while time.time() < end_time:
                # Run the pipeline once
                await self.run_pipeline_once()
                
                # Sleep a short time to avoid high CPU usage
                await asyncio.sleep(5)
        
        except KeyboardInterrupt:
            logger.info("Pipeline stopped by user")
        
        except Exception as e:
            logger.error(f"Error in pipeline: {e}")
        
        finally:
            # Clean up
            logger.info("Closing pipeline components")
            await self.discovery.close()
    
    def get_pipeline_stats(self) -> Dict[str, Any]:
        """
        Get pipeline statistics
        
        Returns:
            Dictionary of pipeline statistics
        """
        return {
            "queues": {stage: len(queue) for stage, queue in self.stage_queues.items()},
            "processed_tokens": len(self.processed_tokens),
            "last_process_times": {
                stage: datetime.fromtimestamp(t).strftime("%Y-%m-%d %H:%M:%S") 
                if t > 0 else "Never" 
                for stage, t in self.last_stage_process.items()
            },
            "stage_intervals": self.stage_intervals
        }

async def main():
    """Run the integrated filter pipeline"""
    pipeline = IntegratedFilterPipeline()
    
    try:
        # Show initial stats
        stats = pipeline.get_pipeline_stats()
        print("Initial pipeline stats:")
        print(f"  Queues: {stats['queues']}")
        print(f"  Processed tokens: {stats['processed_tokens']}")
        print(f"  Last process times: {stats['last_process_times']}")
        
        # Run pipeline for 1 hour (3600 seconds)
        await pipeline.run_pipeline(3600)
        
        # Show final stats
        stats = pipeline.get_pipeline_stats()
        print("\nFinal pipeline stats:")
        print(f"  Queues: {stats['queues']}")
        print(f"  Processed tokens: {stats['processed_tokens']}")
        print(f"  Last process times: {stats['last_process_times']}")
    
    except Exception as e:
        logger.error(f"Error in main: {e}")

if __name__ == "__main__":
    asyncio.run(main())