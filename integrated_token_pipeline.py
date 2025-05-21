#!/usr/bin/env python3
"""
Integrated Token Discovery and Processing Pipeline

This module combines the filter-based discovery with the stage-based processing
pipeline to discover and process Solana tokens efficiently.

Features:
1. Uses filter-based discovery to find promising tokens based on criteria
2. Implements one-token-per-stage processing logic
3. Each token moves through stages: discover → security verification → social verification → decision → signal
4. Tokens are tracked to avoid duplicate processing
"""

import os
import json
import time
import asyncio
import logging
import traceback
from typing import Dict, List, Any, Optional, Union
from datetime import datetime

# Import filter-based discovery system (implement this separately)
from filter_based_discovery import FilterBasedDiscovery

# Import verification components
from security_verification import SecurityVerifier
from social_verification import SocialVerifier

# Import signal sender
import reliable_telegram_sender

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("logs/integrated_pipeline.log")
    ]
)
logger = logging.getLogger("integrated_pipeline")

# Create necessary directories
os.makedirs("logs", exist_ok=True)
os.makedirs("data", exist_ok=True)
os.makedirs("signals", exist_ok=True)
os.makedirs("token_cache", exist_ok=True)
os.makedirs("security_cache", exist_ok=True)
os.makedirs("social_cache", exist_ok=True)

# Constants
PIPELINE_STATE_FILE = "data/pipeline_state.json"

class DecisionStage:
    """Decision making stage that evaluates token metrics and determines signal worthiness."""
    
    def __init__(self):
        """Initialize the decision stage"""
        logger.info("Initialized DecisionStage")
    
    async def evaluate_token(self, token: Dict[str, Any]) -> Dict[str, Any]:
        """
        Evaluate a token to determine if it should generate a signal.
        
        Args:
            token: Token to evaluate with security and social data
            
        Returns:
            Evaluated token with decision data
        """
        if not token:
            logger.warning("No token to evaluate")
            return {}
        
        try:
            # Get security and social scores
            security_data = token.get("security", {})
            social_data = token.get("social", {})
            
            security_score = security_data.get("security_score", 0)
            social_score = social_data.get("social_score", 0)
            
            # Calculate volume-based score (for 5min volume)
            volume_5m = token.get("volume_5m", 0)
            volume_score = min(100, volume_5m / 500)  # Adjusted to allow more tokens
            
            # Calculate total score with weights
            total_score = (
                security_score * 0.4 +  # 40% weight on security
                social_score * 0.3 +    # 30% weight on social
                volume_score * 0.3      # 30% weight on volume
            )
            
            # Determine if token is worthy of a signal
            signal_worthy = total_score >= 55  # Lowered threshold from 70
            
            # Calculate price targets
            current_price = token.get("price", 0)
            take_profit_target = current_price * 1.5  # 50% profit target
            stop_loss = current_price * 0.8  # 20% stop loss
            
            # Add decision data to token
            token["decision"] = {
                "decision_score": total_score,
                "signal_worthy": signal_worthy,
                "take_profit_target": take_profit_target,
                "stop_loss": stop_loss,
                "evaluation_timestamp": time.time()
            }
            
            logger.info(f"Token {token.get('symbol')} decision: {'PASS' if signal_worthy else 'FAIL'} with score: {total_score:.1f}")
            
            return token
            
        except Exception as e:
            logger.error(f"Error evaluating token {token.get('symbol', 'Unknown')}: {e}")
            token["decision"] = {
                "decision_score": 0,
                "signal_worthy": False,
                "evaluation_timestamp": time.time(),
                "error": str(e)
            }
            return token

class SignalGenerator:
    """
    Signal generator component that creates actionable trading signals
    for tokens that passed all verification stages.
    """
    
    def __init__(self):
        """Initialize the signal generator"""
        self.signals_dir = "signals"
        self.processed_signals = set()  # Track processed signal addresses
        
        # Create signals directory if it doesn't exist
        os.makedirs(self.signals_dir, exist_ok=True)
        
        # Load processed signals if exists
        self._load_processed_signals()
        
        logger.info("Initialized SignalGenerator")
    
    def _load_processed_signals(self):
        """Load list of already processed signals"""
        try:
            processed_file = os.path.join(self.signals_dir, "processed_signals.json")
            if os.path.exists(processed_file):
                with open(processed_file, "r") as f:
                    self.processed_signals = set(json.load(f))
                logger.info(f"Loaded {len(self.processed_signals)} processed signals")
        except Exception as e:
            logger.error(f"Error loading processed signals: {e}")
    
    def _save_processed_signals(self):
        """Save list of processed signals"""
        try:
            processed_file = os.path.join(self.signals_dir, "processed_signals.json")
            with open(processed_file, "w") as f:
                json.dump(list(self.processed_signals), f)
            logger.info(f"Saved {len(self.processed_signals)} processed signals")
        except Exception as e:
            logger.error(f"Error saving processed signals: {e}")
    
    async def generate_signal(self, token: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Generate a signal for a token that passed all verification stages.
        
        Args:
            token: Verified token
            
        Returns:
            Generated signal or None on failure
        """
        if not token:
            logger.warning("No token to generate signal for")
            return None
        
        try:
            # Skip if we already processed this token
            address = token.get("address")
            if address in self.processed_signals:
                logger.info(f"Token {token.get('symbol')} already processed, skipping")
                return None
            
            # Check if token passed decision stage
            decision_data = token.get("decision", {})
            if not decision_data.get("signal_worthy", False):
                logger.info(f"Token {token.get('symbol')} did not pass decision stage, skipping")
                return None
            
            # Extract necessary data
            symbol = token.get("symbol", "")
            name = token.get("name", "Unknown")
            security_data = token.get("security", {})
            social_data = token.get("social", {})
            
            # Create signal
            signal = {
                "token": {
                    "address": address,
                    "symbol": symbol,
                    "name": name,
                    "price": token.get("price", 0),
                    "market_cap": token.get("market_cap", 0),
                    "volume_5m": token.get("volume_5m", 0),
                    "liquidity_usd": token.get("liquidity_usd", 0),
                    "created_at": token.get("created_at", 0),
                    "age_hours": (time.time() - token.get("created_at", 0)) / 3600,
                    "dex": token.get("dex", "Unknown")
                },
                "security": {
                    "score": security_data.get("security_score", 0),
                    "contract_verified": security_data.get("contract_verified", False),
                    "mint_authority_renounced": security_data.get("mint_authority_renounced", False)
                },
                "social": {
                    "score": social_data.get("social_score", 0),
                    "total_mentions": social_data.get("total_mentions", 0),
                    "unique_authors": social_data.get("unique_authors", 0)
                },
                "decision": {
                    "score": decision_data.get("decision_score", 0),
                    "take_profit": decision_data.get("take_profit_target", 0),
                    "stop_loss": decision_data.get("stop_loss", 0)
                },
                "signal_type": "buy",
                "confidence_score": int(decision_data.get("decision_score", 0)),
                "generated_at": time.time(),
                "timestamp": datetime.utcnow().isoformat()
            }
            
            # Save signal to file
            signal_file = os.path.join(self.signals_dir, f"{symbol}_{address[-8:]}.json")
            with open(signal_file, "w") as f:
                json.dump(signal, f, indent=2)
            
            # Mark as processed
            self.processed_signals.add(address)
            self._save_processed_signals()
            
            logger.info(f"Generated BUY signal for {symbol} with confidence {signal['confidence_score']}")
            
            return signal
        
        except Exception as e:
            logger.error(f"Error generating signal for token {token.get('symbol', '')}: {e}")
            return None

class IntegratedTokenPipeline:
    """
    Integrated token processing pipeline with stage-based processing.
    """
    
    def __init__(self):
        """Initialize the integrated pipeline"""
        # Initialize pipeline components
        self.discovery = FilterBasedDiscovery()
        self.security_verifier = SecurityVerifier()
        self.social_verifier = SocialVerifier()
        self.decision_stage = DecisionStage()
        self.signal_generator = SignalGenerator()
        
        # Pipeline stages
        self.stages = {
            "discovery": None,
            "security_verification": None,
            "social_verification": None,
            "decision": None,
            "signal_generation": None
        }
        
        # Create data directory if it doesn't exist
        os.makedirs(os.path.dirname(PIPELINE_STATE_FILE), exist_ok=True)
        
        # Load pipeline state
        self._load_pipeline_state()
        
        # Pipeline configuration
        self.discovery_interval = 30  # 30 seconds between token discoveries
        self.force_discovery_interval = 300  # 5 minutes between forced discoveries
        self.last_forced_discovery = 0
        
        # Pipeline statistics
        self.stats = {
            "discovered_count": 0,
            "security_passed": 0,
            "social_passed": 0,
            "decision_passed": 0,
            "signals_generated": 0,
            "signals_sent": 0,
            "start_time": time.time()
        }
        
        logger.info("Initialized IntegratedTokenPipeline")
    
    def _load_pipeline_state(self) -> None:
        """Load the pipeline state from file"""
        try:
            if os.path.exists(PIPELINE_STATE_FILE):
                with open(PIPELINE_STATE_FILE, 'r') as f:
                    data = json.load(f)
                    self.stages = data.get("stages", self.stages)
                logger.info("Loaded pipeline state")
        except Exception as e:
            logger.error(f"Error loading pipeline state: {e}")
            # Initialize with empty stages
            self.stages = {
                "discovery": None,
                "security_verification": None,
                "social_verification": None,
                "decision": None,
                "signal_generation": None
            }
    
    def _save_pipeline_state(self) -> None:
        """Save the pipeline state to file"""
        try:
            with open(PIPELINE_STATE_FILE, 'w') as f:
                json.dump({
                    "stages": self.stages,
                    "last_updated": time.time()
                }, f, indent=2)
            # logger.debug("Saved pipeline state")
        except Exception as e:
            logger.error(f"Error saving pipeline state: {e}")
    
    async def discover_new_token(self) -> bool:
        """
        Discover a new token and place it in the discovery stage
        
        Returns:
            True if a new token was discovered, False otherwise
        """
        # If discovery stage already has a token, we don't need a new one
        if self.stages["discovery"] is not None:
            logger.info(f"Discovery stage already has token: {self.stages['discovery']['symbol']}")
            return True
        
        # Check if we should force a new discovery
        current_time = time.time()
        if current_time - self.last_forced_discovery >= self.force_discovery_interval:
            logger.info("Forcing new token discovery")
            await self.discovery.discover_tokens(force=True)
            self.last_forced_discovery = current_time
        
        # Get a new token from the discovery system
        token = await self.discovery.get_next_token()
        
        if token is None:
            logger.warning("No new tokens available for discovery")
            return False
        
        logger.info(f"Discovered new token: {token['symbol']} ({token['name']})")
        logger.info(f"Market Cap: ${token['market_cap']:,.0f}")
        logger.info(f"5min Volume: ${token['volume_5m']:,.0f}")
        logger.info(f"Age: {(time.time() - token['created_at']) / 3600:.1f} hours")
        
        # Place token in discovery stage
        self.stages["discovery"] = token
        self._save_pipeline_state()
        
        # Update statistics
        self.stats["discovered_count"] += 1
        
        return True
    
    async def process_security_verification(self) -> bool:
        """
        Process the token in the discovery stage through security verification
        
        Returns:
            True if processing was successful, False otherwise
        """
        # Check if there's a token in the discovery stage
        if self.stages["discovery"] is None:
            logger.warning("No token in discovery stage to verify")
            return False
        
        # Check if there's already a token in the security verification stage
        if self.stages["security_verification"] is not None:
            logger.info(f"Security verification stage already has token: {self.stages['security_verification']['symbol']}")
            return True
        
        # Get the token from the discovery stage
        token = self.stages["discovery"]
        
        # Perform security verification
        logger.info(f"Performing security verification for token: {token['symbol']}")
        
        try:
            # Call the security verifier
            token_address = token["address"]
            security_result = await self.security_verifier.verify_token(token_address)
            
            # Check if verification was successful
            if security_result.get("passed", False):
                logger.info(f"Token {token['symbol']} passed security verification")
                
                # Add security data to token
                token["security"] = security_result
                token["security_verified"] = True
                
                # Move token to security verification stage
                self.stages["security_verification"] = token
                self.stages["discovery"] = None
                self._save_pipeline_state()
                
                # Update statistics
                self.stats["security_passed"] += 1
                
                return True
            else:
                logger.info(f"Token {token['symbol']} failed security verification")
                issues = security_result.get("issues", ["Unknown issue"])
                logger.info(f"Security issues: {', '.join(issues)}")
                
                # Mark token as processed since it failed verification
                self.discovery.mark_token_as_processed(token["address"])
                
                # Remove token from discovery stage
                self.stages["discovery"] = None
                self._save_pipeline_state()
                
                return False
        except Exception as e:
            logger.error(f"Error during security verification for {token['symbol']}: {e}")
            logger.error(traceback.format_exc())
            
            # Mark token as processed due to error
            self.discovery.mark_token_as_processed(token["address"])
            
            # Remove token from discovery stage
            self.stages["discovery"] = None
            self._save_pipeline_state()
            
            return False
    
    async def process_social_verification(self) -> bool:
        """
        Process the token in the security verification stage through social verification
        
        Returns:
            True if processing was successful, False otherwise
        """
        # Check if there's a token in the security verification stage
        if self.stages["security_verification"] is None:
            logger.warning("No token in security verification stage")
            return False
        
        # Check if there's already a token in the social verification stage
        if self.stages["social_verification"] is not None:
            logger.info(f"Social verification stage already has token: {self.stages['social_verification']['symbol']}")
            return True
        
        # Get the token from the security verification stage
        token = self.stages["security_verification"]
        
        # Perform social verification
        logger.info(f"Performing social verification for token: {token['symbol']}")
        
        try:
            # First build a list containing just this token
            token_list = [token]
            
            # Call the social verifier
            verified_tokens = await self.social_verifier.verify_tokens(token_list)
            
            # Check if we got any verified tokens back
            if verified_tokens and len(verified_tokens) > 0:
                # We passed social verification
                verified_token = verified_tokens[0]
                logger.info(f"Token {token['symbol']} passed social verification")
                
                # Move token to social verification stage
                self.stages["social_verification"] = verified_token
                self.stages["security_verification"] = None
                self._save_pipeline_state()
                
                # Update statistics
                self.stats["social_passed"] += 1
                
                return True
            else:
                logger.info(f"Token {token['symbol']} failed social verification")
                
                # Mark token as processed since it failed verification
                self.discovery.mark_token_as_processed(token["address"])
                
                # Remove token from security verification stage
                self.stages["security_verification"] = None
                self._save_pipeline_state()
                
                return False
        except Exception as e:
            logger.error(f"Error during social verification for {token['symbol']}: {e}")
            logger.error(traceback.format_exc())
            
            # Mark token as processed due to error
            self.discovery.mark_token_as_processed(token["address"])
            
            # Remove token from security verification stage
            self.stages["security_verification"] = None
            self._save_pipeline_state()
            
            return False
    
    async def process_decision(self) -> bool:
        """
        Process the token in the social verification stage through decision making
        
        Returns:
            True if processing was successful, False otherwise
        """
        # Check if there's a token in the social verification stage
        if self.stages["social_verification"] is None:
            logger.warning("No token in social verification stage")
            return False
        
        # Check if there's already a token in the decision stage
        if self.stages["decision"] is not None:
            logger.info(f"Decision stage already has token: {self.stages['decision']['symbol']}")
            return True
        
        # Get the token from the social verification stage
        token = self.stages["social_verification"]
        
        # Make decision
        logger.info(f"Making decision for token: {token['symbol']}")
        
        # Call the decision stage
        evaluated_token = await self.decision_stage.evaluate_token(token)
        
        # Move token to decision stage regardless of result
        self.stages["decision"] = evaluated_token
        self.stages["social_verification"] = None
        self._save_pipeline_state()
        
        # Check if token is signal worthy
        is_worthy = evaluated_token.get("decision", {}).get("signal_worthy", False)
        
        # Update statistics if worthy
        if is_worthy:
            self.stats["decision_passed"] += 1
            logger.info(f"Token {token['symbol']} passed decision stage")
        else:
            logger.info(f"Token {token['symbol']} failed decision stage")
        
        return True
    
    async def process_signal_generation(self) -> bool:
        """
        Process the token in the decision stage through signal generation
        
        Returns:
            True if processing was successful, False otherwise
        """
        # Check if there's a token in the decision stage
        if self.stages["decision"] is None:
            logger.warning("No token in decision stage")
            return False
        
        # Check if there's already a token in the signal generation stage
        if self.stages["signal_generation"] is not None:
            logger.info(f"Signal generation stage already has token: {self.stages['signal_generation']['symbol']}")
            return True
        
        # Get the token from the decision stage
        token = self.stages["decision"]
        
        # Generate signal
        logger.info(f"Generating signal for token: {token['symbol']}")
        
        # Call the signal generator
        signal = await self.signal_generator.generate_signal(token)
        
        # Mark the token as processed
        self.discovery.mark_token_as_processed(token["address"])
        
        # If signal was generated, send it to Telegram
        if signal:
            # Move token to signal generation stage
            self.stages["signal_generation"] = token
            self.stages["decision"] = None
            self._save_pipeline_state()
            
            # Update statistics
            self.stats["signals_generated"] += 1
            
            # Send signal to Telegram
            logger.info(f"Sending signal for token: {token['symbol']}")
            sent = reliable_telegram_sender.send_buy_signal(signal)
            
            if sent:
                logger.info(f"Signal for {token['symbol']} sent to Telegram")
                self.stats["signals_sent"] += 1
            else:
                logger.error(f"Failed to send signal for {token['symbol']} to Telegram")
            
            return True
        else:
            # No signal was generated, so just remove token from decision stage
            self.stages["decision"] = None
            self._save_pipeline_state()
            
            logger.info(f"No signal generated for token: {token['symbol']}")
            return False
    
    async def complete_signal_processing(self) -> bool:
        """
        Complete the signal processing and clear the signal generation stage
        
        Returns:
            True if processing was successful, False otherwise
        """
        # Check if there's a token in the signal generation stage
        if self.stages["signal_generation"] is None:
            return False
        
        # Get the token from the signal generation stage
        token = self.stages["signal_generation"]
        
        logger.info(f"Completed signal processing for token: {token['symbol']}")
        
        # Clear the signal generation stage
        self.stages["signal_generation"] = None
        self._save_pipeline_state()
        
        return True
    
    async def process_pipeline_once(self) -> None:
        """Process one step in each stage of the pipeline"""
        # Process each stage in order
        await self.discover_new_token()
        await self.process_security_verification()
        await self.process_social_verification()
        await self.process_decision()
        await self.process_signal_generation()
        await self.complete_signal_processing()
        
        # Log pipeline statistics periodically
        if self.stats["discovered_count"] % 10 == 0:
            self._log_statistics()
    
    def _log_statistics(self):
        """Log pipeline statistics"""
        runtime_hours = (time.time() - self.stats["start_time"]) / 3600
        logger.info(f"Pipeline Statistics (after {runtime_hours:.1f} hours):")
        logger.info(f"  Tokens discovered: {self.stats['discovered_count']}")
        logger.info(f"  Security passed: {self.stats['security_passed']} ({self.stats['security_passed'] / max(1, self.stats['discovered_count']) * 100:.1f}%)")
        logger.info(f"  Social passed: {self.stats['social_passed']} ({self.stats['social_passed'] / max(1, self.stats['security_passed']) * 100:.1f}%)")
        logger.info(f"  Decision passed: {self.stats['decision_passed']} ({self.stats['decision_passed'] / max(1, self.stats['social_passed']) * 100:.1f}%)")
        logger.info(f"  Signals generated: {self.stats['signals_generated']}")
        logger.info(f"  Signals sent: {self.stats['signals_sent']}")
    
    async def run_pipeline(self, iterations: int = -1, interval: float = 5.0) -> None:
        """
        Run the pipeline for a specified number of iterations
        
        Args:
            iterations: Number of iterations to run (-1 for infinite)
            interval: Time between iterations in seconds
        """
        try:
            iteration = 0
            
            while iterations == -1 or iteration < iterations:
                iteration += 1
                logger.info(f"Pipeline iteration {iteration}")
                
                # Process one step in the pipeline
                await self.process_pipeline_once()
                
                # Wait between iterations
                await asyncio.sleep(interval)
                
        except KeyboardInterrupt:
            logger.info("Pipeline stopped by user")
        except Exception as e:
            logger.error(f"Error in pipeline: {e}")
        finally:
            # Close the discovery session
            await self.discovery.close()

async def main():
    """Run the integrated token pipeline"""
    pipeline = IntegratedTokenPipeline()
    
    # Run the pipeline indefinitely with 5 seconds between iterations
    await pipeline.run_pipeline(iterations=-1, interval=5.0)

if __name__ == "__main__":
    loop = asyncio.get_event_loop()
    loop.run_until_complete(main())