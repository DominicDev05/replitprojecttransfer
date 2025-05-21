#!/usr/bin/env python3
"""
Filter-Based Token Discovery Pipeline

This module implements a token discovery pipeline using criteria-based filtering
instead of keyword searching to find promising tokens on Solana.

Key features:
1. Filter-based discovery focused on token metrics (age, market cap, volume)
2. Automated security verification using multiple data sources
3. Social sentiment analysis via Twitter data
4. One-token-per-stage processing for better tracking
"""

import os
import time
import json
import logging
import asyncio
import traceback
from typing import Dict, List, Any, Optional
from datetime import datetime

# Import our filter-based discovery
from filter_based_discovery import FilterBasedDiscovery

# Import verification and analysis components
from security_verification import SecurityVerifier
from social_verification import SocialVerifier

# Import signal generation
import reliable_telegram_sender

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("logs/filter_pipeline.log")
    ]
)
logger = logging.getLogger("filter_pipeline")

# Create necessary directories
os.makedirs("logs", exist_ok=True)
os.makedirs("data", exist_ok=True)
os.makedirs("signals", exist_ok=True)

# Constants
PIPELINE_STATE_FILE = "data/filter_pipeline_state.json"

class DecisionMaker:
    """Decision component that evaluates token metrics and determines signal worthiness."""
    
    def __init__(self):
        """Initialize the decision maker"""
        # Decision thresholds
        self.min_score_threshold = 55  # Lowered from 70
        self.security_weight = 0.4     # 40% weight on security
        self.social_weight = 0.3       # 30% weight on social
        self.volume_weight = 0.3       # 30% weight on volume
        
        logger.info("Initialized DecisionMaker")
        logger.info(f"Using threshold: {self.min_score_threshold}")
        logger.info(f"Weights: Security={self.security_weight}, Social={self.social_weight}, Volume={self.volume_weight}")
    
    def evaluate_token(self, token: Dict[str, Any]) -> Dict[str, Any]:
        """
        Evaluate token to determine if it's worthy of a signal
        
        Args:
            token: Token data with security and social verification
            
        Returns:
            Token with decision data added
        """
        if not token:
            logger.warning("No token to evaluate")
            return {}
        
        try:
            # Extract scores from verifications
            security_data = token.get("security", {})
            social_data = token.get("social", {})
            
            security_score = security_data.get("security_score", 0)
            social_score = social_data.get("social_score", 0)
            
            # Calculate volume-based score
            volume_5m = token.get("volume_5m", 0)
            volume_score = min(100, volume_5m / 500)  # Scale: 500 volume = 100 score
            
            # Calculate weighted total score
            total_score = (
                security_score * self.security_weight +
                social_score * self.social_weight +
                volume_score * self.volume_weight
            )
            
            # Determine if worthy of a signal
            signal_worthy = total_score >= self.min_score_threshold
            
            # Calculate price targets
            current_price = token.get("price", 0)
            take_profit_target = current_price * 1.5  # 50% profit target
            stop_loss = current_price * 0.8  # 20% stop loss
            
            # Add decision data to token
            token["decision"] = {
                "decision_score": total_score,
                "signal_worthy": signal_worthy,
                "security_contribution": security_score * self.security_weight,
                "social_contribution": social_score * self.social_weight,
                "volume_contribution": volume_score * self.volume_weight,
                "take_profit_target": take_profit_target,
                "stop_loss": stop_loss,
                "evaluation_timestamp": time.time()
            }
            
            if signal_worthy:
                logger.info(f"Token {token.get('symbol')} PASSED decision with score {total_score:.1f}")
            else:
                logger.info(f"Token {token.get('symbol')} FAILED decision with score {total_score:.1f}")
            
            return token
        except Exception as e:
            logger.error(f"Error evaluating token {token.get('symbol', 'Unknown')}: {e}")
            token["decision"] = {
                "decision_score": 0,
                "signal_worthy": False,
                "error": str(e),
                "evaluation_timestamp": time.time()
            }
            return token

class SignalGenerator:
    """Generates buy signals for tokens that pass all verification steps."""
    
    def __init__(self):
        """Initialize the signal generator"""
        self.signals_dir = "signals"
        self.processed_signals = set()
        
        # Create directory if needed
        os.makedirs(self.signals_dir, exist_ok=True)
        
        # Load processed signals
        self._load_processed_signals()
        
        logger.info("Initialized SignalGenerator")
    
    def _load_processed_signals(self):
        """Load set of already processed signal addresses"""
        try:
            signal_file = os.path.join(self.signals_dir, "processed_signals.json")
            if os.path.exists(signal_file):
                with open(signal_file, "r") as f:
                    self.processed_signals = set(json.load(f))
                logger.info(f"Loaded {len(self.processed_signals)} processed signals")
        except Exception as e:
            logger.error(f"Error loading processed signals: {e}")
    
    def _save_processed_signals(self):
        """Save set of processed signal addresses"""
        try:
            signal_file = os.path.join(self.signals_dir, "processed_signals.json")
            with open(signal_file, "w") as f:
                json.dump(list(self.processed_signals), f)
        except Exception as e:
            logger.error(f"Error saving processed signals: {e}")
    
    def generate_signal(self, token: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Generate a signal for a verified token
        
        Args:
            token: Verified token data
            
        Returns:
            Signal data or None if failed
        """
        if not token:
            logger.warning("No token data provided for signal generation")
            return None
        
        try:
            # Skip if already processed this token
            address = token.get("address")
            if not address:
                logger.warning("Token missing address, cannot generate signal")
                return None
                
            if address in self.processed_signals:
                logger.info(f"Token {token.get('symbol')} already processed, skipping")
                return None
            
            # Check if token passed decision stage
            decision = token.get("decision", {})
            if not decision.get("signal_worthy", False):
                logger.info(f"Token {token.get('symbol')} not signal worthy, skipping")
                return None
            
            # Extract token data
            symbol = token.get("symbol", "")
            name = token.get("name", "Unknown")
            
            # Format creation time
            created_at = token.get("created_at", 0)
            age_hours = (time.time() - created_at) / 3600 if created_at > 0 else 24
            
            # Get security and social data
            security = token.get("security", {})
            social = token.get("social", {})
            
            # Create signal
            signal = {
                "symbol": symbol,
                "name": name,
                "address": address,
                "price": token.get("price", 0),
                "market_cap": token.get("market_cap", 0),
                "volume_5min": token.get("volume_5m", 0),
                "liquidity": token.get("liquidity_usd", 0),
                "age_hours": age_hours,
                "security_score": security.get("security_score", 0),
                "social_score": social.get("social_score", 0),
                "confidence_score": int(decision.get("decision_score", 0)),
                "risk_level": security.get("risk_level", 3)
            }
            
            # Save signal to file for record
            signal_file = os.path.join(self.signals_dir, f"{symbol}_{address[-8:]}.json")
            with open(signal_file, "w") as f:
                json.dump(signal, f, indent=2)
            
            # Mark as processed
            self.processed_signals.add(address)
            self._save_processed_signals()
            
            logger.info(f"Generated BUY signal for {symbol} with confidence {signal['confidence_score']}")
            
            return signal
        except Exception as e:
            logger.error(f"Error generating signal for {token.get('symbol', 'Unknown')}: {e}")
            return None

class FilterPipeline:
    """
    Main pipeline that processes tokens through various stages:
    
    Discovery → Security → Social → Decision → Signal
    
    Each stage holds at most one token at a time for better tracking.
    """
    
    def __init__(self):
        """Initialize the filter pipeline"""
        # Initialize components
        self.discovery = FilterBasedDiscovery()
        self.security_verifier = SecurityVerifier()
        self.social_verifier = SocialVerifier()
        self.decision_maker = DecisionMaker()
        self.signal_generator = SignalGenerator()
        
        # Pipeline state
        self.stages = {
            "discovery": None,
            "security": None,
            "social": None,
            "decision": None,
            "signal": None
        }
        
        # Stats
        self.stats = {
            "start_time": time.time(),
            "discoveries": 0,
            "security_passed": 0,
            "social_passed": 0,
            "decision_passed": 0,
            "signals_generated": 0,
            "signals_sent": 0
        }
        
        # Load state if exists
        self._load_state()
        
        logger.info("Initialized FilterPipeline")
    
    def _load_state(self):
        """Load pipeline state from file"""
        try:
            if os.path.exists(PIPELINE_STATE_FILE):
                with open(PIPELINE_STATE_FILE, "r") as f:
                    data = json.load(f)
                    self.stages = data.get("stages", self.stages)
                    self.stats = data.get("stats", self.stats)
                logger.info("Loaded pipeline state")
        except Exception as e:
            logger.error(f"Error loading pipeline state: {e}")
    
    def _save_state(self):
        """Save pipeline state to file"""
        try:
            with open(PIPELINE_STATE_FILE, "w") as f:
                json.dump({
                    "stages": self.stages,
                    "stats": self.stats,
                    "last_update": time.time()
                }, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving pipeline state: {e}")
    
    async def discover_token(self) -> bool:
        """
        Discover a new token for processing
        
        Returns:
            True if successful, False otherwise
        """
        # Skip if discovery stage already has a token
        if self.stages["discovery"]:
            return True
        
        # Get next token from discovery system
        token = await self.discovery.get_next_token()
        
        if not token:
            logger.info("No new tokens available, running discovery")
            await self.discovery.discover_tokens(force=True)
            token = await self.discovery.get_next_token()
            
            if not token:
                logger.warning("Still no tokens available after discovery")
                return False
        
        # Place token in discovery stage
        self.stages["discovery"] = token
        self.stats["discoveries"] += 1
        
        logger.info(f"Discovered token: {token['symbol']} ({token['name']})")
        logger.info(f"Market Cap: ${token['market_cap']:,.2f}, 5min Volume: ${token['volume_5m']:,.2f}")
        
        self._save_state()
        return True
    
    async def process_security(self) -> bool:
        """
        Process security verification for the token in discovery stage
        
        Returns:
            True if successful, False otherwise
        """
        # Skip if security stage already has a token
        if self.stages["security"]:
            return True
        
        # Skip if discovery stage is empty
        token = self.stages["discovery"]
        if not token:
            return False
        
        try:
            # Verify token security
            logger.info(f"Verifying security for {token['symbol']}")
            
            address = token["address"]
            security_result = await self.security_verifier.verify_token(address)
            
            if security_result.get("passed", False):
                logger.info(f"Token {token['symbol']} passed security verification")
                
                # Add security data to token
                token["security"] = security_result
                
                # Move to security stage
                self.stages["security"] = token
                self.stages["discovery"] = None
                
                # Update stats
                self.stats["security_passed"] += 1
                
                self._save_state()
                return True
            else:
                logger.info(f"Token {token['symbol']} failed security verification")
                
                # Mark as processed since it failed
                self.discovery.mark_token_as_processed(address)
                
                # Clear discovery stage
                self.stages["discovery"] = None
                self._save_state()
                
                return False
        except Exception as e:
            logger.error(f"Error in security verification for {token['symbol']}: {e}")
            logger.error(traceback.format_exc())
            
            # Mark as processed due to error
            self.discovery.mark_token_as_processed(token["address"])
            
            # Clear discovery stage
            self.stages["discovery"] = None
            self._save_state()
            
            return False
    
    async def process_social(self) -> bool:
        """
        Process social verification for the token in security stage
        
        Returns:
            True if successful, False otherwise
        """
        # Skip if social stage already has a token
        if self.stages["social"]:
            return True
        
        # Skip if security stage is empty
        token = self.stages["security"]
        if not token:
            return False
        
        try:
            # Verify token social metrics
            logger.info(f"Verifying social metrics for {token['symbol']}")
            
            # Call social verifier with a list containing just this token
            token_list = [token]
            verified_tokens = await self.social_verifier.verify_tokens(token_list)
            
            if verified_tokens and len(verified_tokens) > 0:
                # We passed social verification
                verified_token = verified_tokens[0]
                logger.info(f"Token {token['symbol']} passed social verification")
                
                # Move to social stage
                self.stages["social"] = verified_token
                self.stages["security"] = None
                
                # Update stats
                self.stats["social_passed"] += 1
                
                self._save_state()
                return True
            else:
                logger.info(f"Token {token['symbol']} failed social verification")
                
                # Mark as processed since it failed
                self.discovery.mark_token_as_processed(token["address"])
                
                # Clear security stage
                self.stages["security"] = None
                self._save_state()
                
                return False
        except Exception as e:
            logger.error(f"Error in social verification for {token['symbol']}: {e}")
            logger.error(traceback.format_exc())
            
            # Mark as processed due to error
            self.discovery.mark_token_as_processed(token["address"])
            
            # Clear security stage
            self.stages["security"] = None
            self._save_state()
            
            return False
    
    async def process_decision(self) -> bool:
        """
        Process decision making for the token in social stage
        
        Returns:
            True if successful, False otherwise
        """
        # Skip if decision stage already has a token
        if self.stages["decision"]:
            return True
        
        # Skip if social stage is empty
        token = self.stages["social"]
        if not token:
            return False
        
        try:
            # Make decision
            logger.info(f"Making decision for {token['symbol']}")
            
            evaluated_token = self.decision_maker.evaluate_token(token)
            
            # Move to decision stage regardless of result
            self.stages["decision"] = evaluated_token
            self.stages["social"] = None
            
            # Update stats if worthy
            if evaluated_token.get("decision", {}).get("signal_worthy", False):
                self.stats["decision_passed"] += 1
                logger.info(f"Token {token['symbol']} passed decision stage")
            else:
                logger.info(f"Token {token['symbol']} failed decision stage")
            
            self._save_state()
            return True
        except Exception as e:
            logger.error(f"Error in decision making for {token['symbol']}: {e}")
            logger.error(traceback.format_exc())
            
            # Mark as processed due to error
            self.discovery.mark_token_as_processed(token["address"])
            
            # Clear social stage
            self.stages["social"] = None
            self._save_state()
            
            return False
    
    async def process_signal(self) -> bool:
        """
        Process signal generation for the token in decision stage
        
        Returns:
            True if successful, False otherwise
        """
        # Skip if signal stage already has a token
        if self.stages["signal"]:
            return True
        
        # Skip if decision stage is empty
        token = self.stages["decision"]
        if not token:
            return False
        
        try:
            # Generate signal
            logger.info(f"Generating signal for {token['symbol']}")
            
            signal = self.signal_generator.generate_signal(token)
            
            # Mark token as processed
            self.discovery.mark_token_as_processed(token["address"])
            
            if signal:
                # Signal was generated - move to signal stage
                self.stages["signal"] = token
                self.stages["decision"] = None
                
                # Update stats
                self.stats["signals_generated"] += 1
                
                # Send signal to Telegram
                logger.info(f"Sending signal for {token['symbol']} to Telegram")
                sent = reliable_telegram_sender.send_buy_signal(signal)
                
                if sent:
                    logger.info(f"Signal sent successfully for {token['symbol']}")
                    self.stats["signals_sent"] += 1
                else:
                    logger.error(f"Failed to send signal for {token['symbol']}")
                
                self._save_state()
                return True
            else:
                # No signal was generated - clear decision stage
                logger.info(f"No signal generated for {token['symbol']}")
                self.stages["decision"] = None
                self._save_state()
                return False
        except Exception as e:
            logger.error(f"Error in signal generation for {token['symbol']}: {e}")
            logger.error(traceback.format_exc())
            
            # Mark as processed due to error
            self.discovery.mark_token_as_processed(token["address"])
            
            # Clear decision stage
            self.stages["decision"] = None
            self._save_state()
            
            return False
    
    async def complete_signal(self) -> bool:
        """
        Complete signal processing and clear signal stage
        
        Returns:
            True if successful, False otherwise
        """
        # Skip if signal stage is empty
        token = self.stages["signal"]
        if not token:
            return False
        
        # Clear signal stage
        logger.info(f"Completing signal for {token['symbol']}")
        self.stages["signal"] = None
        self._save_state()
        
        return True
    
    async def process_pipeline_cycle(self) -> None:
        """Process one complete pipeline cycle"""
        # Process each stage in sequence
        await self.discover_token()
        await self.process_security()
        await self.process_social()
        await self.process_decision()
        await self.process_signal()
        await self.complete_signal()
        
        # Log stats periodically
        if self.stats["discoveries"] % 10 == 0:
            self._log_stats()
    
    def _log_stats(self) -> None:
        """Log pipeline statistics"""
        runtime = (time.time() - self.stats["start_time"]) / 3600  # hours
        
        logger.info(f"Pipeline Stats after {runtime:.1f} hours:")
        logger.info(f"  Tokens discovered: {self.stats['discoveries']}")
        logger.info(f"  Security passed: {self.stats['security_passed']} ({self.stats['security_passed'] / max(1, self.stats['discoveries']) * 100:.1f}%)")
        logger.info(f"  Social passed: {self.stats['social_passed']} ({self.stats['social_passed'] / max(1, self.stats['security_passed']) * 100:.1f}%)")
        logger.info(f"  Decision passed: {self.stats['decision_passed']} ({self.stats['decision_passed'] / max(1, self.stats['social_passed']) * 100:.1f}%)")
        logger.info(f"  Signals generated: {self.stats['signals_generated']}")
        logger.info(f"  Signals sent: {self.stats['signals_sent']}")
    
    async def run(self, iterations: int = -1, interval: float = 5.0) -> None:
        """
        Run the pipeline for a specified number of iterations
        
        Args:
            iterations: Number of iterations (-1 for infinite)
            interval: Interval between iterations in seconds
        """
        try:
            iteration = 0
            
            # Log starting message
            logger.info("Starting filter-based token discovery pipeline")
            logger.info("Using one-token-per-stage processing with continuous discovery")
            
            # Run pipeline cycles
            while iterations == -1 or iteration < iterations:
                iteration += 1
                logger.info(f"Pipeline cycle {iteration}")
                
                # Run one complete pipeline cycle
                await self.process_pipeline_cycle()
                
                # Pause between iterations
                if iterations == -1 or iteration < iterations:
                    await asyncio.sleep(interval)
        except KeyboardInterrupt:
            logger.info("Pipeline stopped by user")
        except Exception as e:
            logger.error(f"Error in pipeline: {e}")
            logger.error(traceback.format_exc())
        finally:
            # Clean up
            await self.discovery.close()
            logger.info("Pipeline stopped")

async def main():
    """Run the filter-based token discovery pipeline"""
    pipeline = FilterPipeline()
    await pipeline.run(iterations=-1, interval=5.0)

if __name__ == "__main__":
    asyncio.run(main())