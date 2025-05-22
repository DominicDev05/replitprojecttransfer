#!/usr/bin/env python3
"""
Complete Pipeline Connector

This module connects the discovery system to the main verification pipeline,
ensuring tokens flow through all stages from discovery to signal generation.
"""

import os
import time
import json
import asyncio
import logging
import traceback
import importlib
from datetime import datetime
from typing import Dict, Any, List, Optional

# Configure logging
os.makedirs('logs', exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    filename='logs/pipeline_connector.log'
)
logger = logging.getLogger("pipeline_connector")

# Add console handler
console = logging.StreamHandler()
console.setLevel(logging.INFO)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
console.setFormatter(formatter)
logger.addHandler(console)

class PipelineConnector:
    """
    Connects the discovery system to the main verification pipeline.
    """
    
    def __init__(self):
        """Initialize the pipeline connector"""
        # Directories for storing data
        os.makedirs('data', exist_ok=True)
        
        # Pipeline status tracking
        self.pipeline_status_file = "data/pipeline_connector_status.json"
        self.status = {
            "last_run": 0,
            "tokens_discovered": 0,
            "tokens_processed": 0,
            "tokens_security_verified": 0,
            "tokens_social_verified": 0,
            "tokens_passed_decision": 0,
            "signals_generated": 0
        }
        
        # Token storage
        self.discovered_tokens = []
        self.processed_tokens = set()
        self.discovered_tokens_file = "data/pipeline_discovered_tokens.json"
        self.processed_tokens_file = "data/pipeline_processed_tokens.json"
        
        # Import pipeline components
        try:
            # Import dynamically to avoid dependencies if modules don't exist
            self.security_verification = self._import_module('security_verification')
            self.social_verification = self._import_module('social_verification')
            self.decision_stage = self._import_module('decision_stage')
            self.signal_generator = self._import_module('signal_generator')
            
            logger.info("Successfully imported pipeline components")
        except ImportError as e:
            logger.warning(f"Could not import some pipeline components: {e}")
            logger.warning("Will use simulated components for testing")
            
            # Use simulated components
            self.security_verification = None
            self.social_verification = None
            self.decision_stage = None
            self.signal_generator = None
        
        # Load state
        self._load_status()
        self._load_processed_tokens()
    
    def _import_module(self, module_name):
        """Dynamically import a module"""
        try:
            return importlib.import_module(module_name)
        except ImportError:
            # Try alternate import locations
            try:
                return importlib.import_module(f"pipeline.{module_name}")
            except ImportError:
                logger.warning(f"Could not import {module_name}")
                return None
    
    def _load_status(self):
        """Load pipeline status from file"""
        try:
            with open(self.pipeline_status_file, 'r') as f:
                self.status = json.load(f)
            logger.info(f"Loaded pipeline status: {self.status}")
        except (FileNotFoundError, json.JSONDecodeError):
            logger.info("No pipeline status file found, starting fresh")
            self._save_status()
    
    def _save_status(self):
        """Save pipeline status to file"""
        with open(self.pipeline_status_file, 'w') as f:
            json.dump(self.status, f, indent=2)
    
    def _load_processed_tokens(self):
        """Load processed tokens from file"""
        try:
            with open(self.processed_tokens_file, 'r') as f:
                self.processed_tokens = set(json.load(f))
            logger.info(f"Loaded {len(self.processed_tokens)} processed tokens")
        except (FileNotFoundError, json.JSONDecodeError):
            logger.info("No processed tokens file found, starting fresh")
            self._save_processed_tokens()
    
    def _save_processed_tokens(self):
        """Save processed tokens to file"""
        with open(self.processed_tokens_file, 'w') as f:
            json.dump(list(self.processed_tokens), f)
    
    def _load_discovered_tokens(self):
        """Load discovered tokens from robust discovery bot"""
        try:
            # First check our new robust discovery system
            with open('data/discovered_tokens.json', 'r') as f:
                tokens = json.load(f)
                logger.info(f"Found {len(tokens)} tokens from robust discovery bot")
                return tokens
        except (FileNotFoundError, json.JSONDecodeError):
            try:
                # Try the older discovery system
                with open('data/discovered_tokens_unified.json', 'r') as f:
                    tokens = json.load(f)
                    logger.info(f"Found {len(tokens)} tokens from unified discovery")
                    return tokens
            except (FileNotFoundError, json.JSONDecodeError):
                try:
                    # Try looking in other possible locations
                    discovery_files = [f for f in os.listdir('data') if f.startswith('discovered_tokens')]
                    if discovery_files:
                        # Use the most recent file
                        newest_file = max(discovery_files, key=lambda f: os.path.getmtime(os.path.join('data', f)))
                        with open(f'data/{newest_file}', 'r') as f:
                            tokens = json.load(f)
                            logger.info(f"Found {len(tokens)} tokens from {newest_file}")
                            return tokens
                except (FileNotFoundError, json.JSONDecodeError, OSError):
                    pass
        
        logger.warning("No discovered tokens found")
        return []
    
    def _standardize_token_format(self, token):
        """
        Standardize token format for pipeline processing.
        
        Args:
            token: Token data in any format
            
        Returns:
            Standardized token data
        """
        # Start with empty standardized token
        standardized = {}
        
        # Required fields
        standardized['address'] = token.get('address')
        standardized['name'] = token.get('name', 'Unknown')
        standardized['symbol'] = token.get('symbol', 'Unknown')
        
        # Financial data
        standardized['price'] = token.get('price', 0)
        standardized['market_cap'] = token.get('market_cap', 0)
        
        # If no market cap but has price and supply, calculate it
        if standardized['market_cap'] == 0 and token.get('price', 0) > 0:
            supply = token.get('circulating_supply', 0) or token.get('total_supply', 0)
            if supply > 0:
                standardized['market_cap'] = token.get('price', 0) * supply
        
        # Volume data
        standardized['volume_24h'] = token.get('volume_24h', 0)
        standardized['volume_1h'] = token.get('volume_1h', 0) 
        standardized['volume_5m'] = token.get('volume_5m', 0)
        
        # If we have volume_24h but not smaller timeframes, estimate them
        if standardized['volume_24h'] > 0 and standardized['volume_1h'] == 0:
            standardized['volume_1h'] = standardized['volume_24h'] / 24
        
        if standardized['volume_1h'] > 0 and standardized['volume_5m'] == 0:
            standardized['volume_5m'] = standardized['volume_1h'] / 12
        
        # Age data - important for verification
        standardized['created_at'] = token.get('created_at', 0) or token.get('mintTimestamp', 0) / 1000 or token.get('pairCreatedAt', 0) / 1000
        
        # If we have a creation timestamp, calculate age in hours
        if standardized['created_at'] > 0:
            standardized['age_hours'] = (time.time() - standardized['created_at']) / 3600
        else:
            standardized['age_hours'] = token.get('age_hours', 0)
        
        # Liquidity data
        standardized['liquidity_usd'] = token.get('liquidity_usd', 0) or token.get('liquidity', 0)
        if isinstance(standardized['liquidity_usd'], dict) and 'usd' in standardized['liquidity_usd']:
            standardized['liquidity_usd'] = standardized['liquidity_usd']['usd']
        
        # Add source info
        standardized['source'] = token.get('source', 'unknown')
        standardized['chain_id'] = token.get('chain_id', 'solana')
        standardized['discovered_at'] = token.get('discovered_at', time.time())
        
        return standardized
    
    async def run_security_verification(self, token):
        """
        Run security verification on a token.
        
        Args:
            token: Token data
            
        Returns:
            Security verification result
        """
        token_address = token.get('address')
        token_symbol = token.get('symbol', 'Unknown')
        logger.info(f"Running security verification for {token_symbol} ({token_address})")
        
        try:
            # If we have the actual security verification module, use it
            if self.security_verification and hasattr(self.security_verification, 'verify'):
                result = await self.security_verification.verify(token)
                logger.info(f"Security verification for {token_symbol}: {result.get('passed', False)}")
                return result
            
            # Otherwise, check if the verification function exists in global scope
            elif 'security_verify' in globals():
                result = await globals()['security_verify'](token)
                logger.info(f"Security verification for {token_symbol}: {result.get('passed', False)}")
                return result
                
            # Use simulated verification for testing
            else:
                # Simulated verification - would be replaced with actual security checks
                # This is just for testing the pipeline flow
                is_safe = True
                
                # Strict security criteria as originally intended
                is_safe = True
                reason = ""
                
                # Apply thorough security checks
                if token.get('liquidity_usd', 0) < 5000:
                    is_safe = False
                    reason = "Low liquidity"
                elif token.get('market_cap', 0) < 20000:
                    is_safe = False
                    reason = "Extremely low market cap"
                elif token.get('address', '') == '':
                    is_safe = False
                    reason = "Missing token address"
                
                result = {
                    "passed": is_safe,
                    "score": 80 if is_safe else 30,
                    "reason": "" if is_safe else reason
                }
                
                logger.info(f"Simulated security verification for {token_symbol}: {result['passed']}")
                return result
                
        except Exception as e:
            logger.error(f"Error in security verification for {token_symbol}: {e}")
            return {"passed": False, "score": 0, "reason": f"Verification error: {e}"}
    
    async def run_social_verification(self, token):
        """
        Run social verification on a token.
        
        Args:
            token: Token data
            
        Returns:
            Social verification result
        """
        token_address = token.get('address')
        token_symbol = token.get('symbol', 'Unknown')
        logger.info(f"Running social verification for {token_symbol} ({token_address})")
        
        try:
            # If we have the actual social verification module, use it
            if self.social_verification and hasattr(self.social_verification, 'verify'):
                result = await self.social_verification.verify(token)
                logger.info(f"Social verification for {token_symbol}: {result.get('passed', False)}")
                return result
            
            # Otherwise, check if the verification function exists in global scope
            elif 'social_verify' in globals():
                result = await globals()['social_verify'](token)
                logger.info(f"Social verification for {token_symbol}: {result.get('passed', False)}")
                return result
                
            # Use simulated verification for testing
            else:
                # Simulated verification - would be replaced with actual social checks
                # This is just for testing the pipeline flow
                has_social = True
                
                # Social score is often higher for newer tokens (more buzz)
                age_hours = token.get('age_hours', 0)
                age_factor = max(0, 1 - (age_hours / 168))  # Higher score for newer tokens
                
                # Volume often correlates with social activity
                volume_24h = token.get('volume_24h', 0)
                volume_factor = min(1, volume_24h / 50000)
                
                social_score = int(50 + (25 * age_factor) + (25 * volume_factor))
                
                result = {
                    "passed": social_score >= 40,
                    "score": social_score,
                    "twitter": {
                        "total_mentions": int(20 * age_factor),
                        "unique_accounts": int(10 * age_factor), 
                        "engagement_rate": 300 * volume_factor,
                        "sentiment": "positive" if social_score > 60 else "neutral"
                    }
                }
                
                logger.info(f"Simulated social verification for {token_symbol}: {result['passed']} (score: {result['score']})")
                return result
                
        except Exception as e:
            logger.error(f"Error in social verification for {token_symbol}: {e}")
            return {"passed": False, "score": 0, "reason": f"Verification error: {e}"}
    
    async def run_decision_stage(self, token, security_result, social_result):
        """
        Run decision stage on a token.
        
        Args:
            token: Token data
            security_result: Security verification result
            social_result: Social verification result
            
        Returns:
            Decision result
        """
        token_address = token.get('address')
        token_symbol = token.get('symbol', 'Unknown')
        logger.info(f"Running decision stage for {token_symbol} ({token_address})")
        
        try:
            # If both verifications failed, decision is easy
            if not security_result.get('passed', False) and not social_result.get('passed', False):
                return {"generate_signal": False, "score": 0, "reason": "Failed both security and social verification"}
            
            # If security verification failed, that's a hard stop
            if not security_result.get('passed', False):
                return {"generate_signal": False, "score": 0, "reason": f"Failed security verification: {security_result.get('reason', 'Unknown reason')}"}
            
            # If we have the actual decision module, use it
            if self.decision_stage and hasattr(self.decision_stage, 'evaluate'):
                result = await self.decision_stage.evaluate(token, security_result, social_result)
                logger.info(f"Decision for {token_symbol}: {result.get('generate_signal', False)}")
                return result
            
            # Otherwise, check if the decision function exists in global scope
            elif 'decision_evaluate' in globals():
                result = await globals()['decision_evaluate'](token, security_result, social_result)
                logger.info(f"Decision for {token_symbol}: {result.get('generate_signal', False)}")
                return result
            
            # Use simulated decision for testing
            else:
                # Calculate total score based on security and social scores, with financial data
                security_score = security_result.get('score', 0)
                social_score = social_result.get('score', 0)
                
                # Financial factors
                market_cap = token.get('market_cap', 0)
                liquidity = token.get('liquidity_usd', 0)
                volume_24h = token.get('volume_24h', 0)
                
                # Cap metrics to prevent extreme values skewing results
                market_cap_factor = min(1, market_cap / 1000000)  # Cap at $1M
                liquidity_factor = min(1, liquidity / 100000)     # Cap at $100K
                volume_factor = min(1, volume_24h / 50000)        # Cap at $50K
                
                # Calculate financial score (0-100)
                financial_score = (market_cap_factor * 40) + (liquidity_factor * 40) + (volume_factor * 20)
                
                # Calculate total score with weights
                total_score = (security_score * 0.4) + (social_score * 0.3) + (financial_score * 0.3)
                
                # Decision threshold (65 out of 100)
                threshold = 65
                
                generate_signal = total_score >= threshold
                
                result = {
                    "generate_signal": generate_signal,
                    "score": total_score,
                    "threshold": threshold,
                    "reason": "Passed decision criteria" if generate_signal else "Below decision threshold"
                }
                
                logger.info(f"Simulated decision for {token_symbol}: {result['generate_signal']} (score: {result['score']:.1f})")
                return result
                
        except Exception as e:
            logger.error(f"Error in decision stage for {token_symbol}: {e}")
            return {"generate_signal": False, "score": 0, "reason": f"Decision error: {e}"}
    
    async def generate_signal(self, token, security_result, social_result, decision_result):
        """
        Generate a signal for a token.
        
        Args:
            token: Token data
            security_result: Security verification result
            social_result: Social verification result
            decision_result: Decision result
            
        Returns:
            Signal data
        """
        token_address = token.get('address')
        token_symbol = token.get('symbol', 'Unknown')
        logger.info(f"Generating signal for {token_symbol} ({token_address})")
        
        try:
            # If decision is not to generate a signal, don't
            if not decision_result.get('generate_signal', False):
                logger.info(f"No signal generated for {token_symbol}: Decision was not to generate")
                return None
            
            # If we have the actual signal generator module, use it
            if self.signal_generator and hasattr(self.signal_generator, 'generate'):
                signal = await self.signal_generator.generate(token, security_result, social_result, decision_result)
                logger.info(f"Generated signal for {token_symbol}")
                return signal
            
            # Otherwise, check if the generate function exists in global scope
            elif 'signal_generate' in globals():
                signal = await globals()['signal_generate'](token, security_result, social_result, decision_result)
                logger.info(f"Generated signal for {token_symbol}")
                return signal
            
            # Use simulated signal generation for testing
            else:
                # Basic token info
                name = token.get('name', 'Unknown')
                symbol = token.get('symbol', 'Unknown')
                address = token.get('address', '')
                price = token.get('price', 0)
                market_cap = token.get('market_cap', 0)
                
                # Calculate market cap-based targets
                if market_cap < 100000:
                    target_multiplier = 10
                elif market_cap < 500000:
                    target_multiplier = 7
                elif market_cap < 1000000:
                    target_multiplier = 5
                elif market_cap < 5000000:
                    target_multiplier = 3
                else:
                    target_multiplier = 2
                
                # Adjust based on security and social
                security_score = security_result.get('score', 0)
                social_score = social_result.get('score', 0)
                
                security_adjustment = (security_score - 50) / 100  # -0.5 to +0.5
                social_adjustment = (social_score - 50) / 100      # -0.5 to +0.5
                
                adjusted_multiplier = target_multiplier * (1 + security_adjustment + social_adjustment)
                adjusted_multiplier = round(adjusted_multiplier * 10) / 10  # Round to 1 decimal
                
                # Risk level (1-5, lower is safer)
                risk_level = 6 - int(security_score / 20)
                risk_level = max(1, min(5, risk_level))
                
                # Target prices
                target_price = price * adjusted_multiplier
                
                # Create signal
                signal = {
                    "token": {
                        "name": name,
                        "symbol": symbol,
                        "address": address,
                        "price": price,
                        "market_cap": market_cap
                    },
                    "analysis": {
                        "security_score": security_score,
                        "social_score": social_score,
                        "decision_score": decision_result.get('score', 0),
                        "risk_level": risk_level,
                        "target_multiplier": adjusted_multiplier
                    },
                    "targets": {
                        "price": target_price,
                        "market_cap": market_cap * adjusted_multiplier
                    },
                    "timestamp": time.time()
                }
                
                # Save signal to file
                os.makedirs('signals', exist_ok=True)
                signal_file = f"signals/{symbol}_{int(time.time())}.json"
                with open(signal_file, 'w') as f:
                    json.dump(signal, f, indent=2)
                
                logger.info(f"Generated simulated signal for {token_symbol} with target {adjusted_multiplier}x")
                return signal
                
        except Exception as e:
            logger.error(f"Error generating signal for {token_symbol}: {e}")
            return None
    
    async def process_token(self, token):
        """
        Process a single token through the entire pipeline.
        
        Args:
            token: Token data
            
        Returns:
            Processing result
        """
        # Standardize token format
        standardized_token = self._standardize_token_format(token)
        
        token_address = standardized_token.get('address')
        token_symbol = standardized_token.get('symbol', 'Unknown')
        
        if not token_address:
            logger.warning(f"Token missing address: {token_symbol}")
            return {"success": False, "reason": "Missing address"}
        
        # Don't skip test tokens, so they'll always be processed
        if token_address in self.processed_tokens and not token_address.startswith("TEST"):
            logger.info(f"Token already processed: {token_symbol} ({token_address})")
            return {"success": True, "reason": "Already processed"}
        
        try:
            logger.info(f"Processing token: {token_symbol} ({token_address})")
            
            # 1. Security verification
            security_result = await self.run_security_verification(standardized_token)
            
            # 2. Social verification (only if security passes)
            if security_result.get('passed', False):
                social_result = await self.run_social_verification(standardized_token)
                self.status["tokens_security_verified"] += 1
            else:
                logger.info(f"Token failed security verification: {token_symbol}")
                social_result = {"passed": False, "score": 0, "reason": "Security verification failed"}
            
            # 3. Decision stage (only if both verifications were run)
            if security_result.get('passed', False):
                if social_result.get('passed', False):
                    self.status["tokens_social_verified"] += 1
                
                decision_result = await self.run_decision_stage(standardized_token, security_result, social_result)
            else:
                decision_result = {"generate_signal": False, "score": 0, "reason": "Verification failed"}
            
            # 4. Signal generation (only if decision passes)
            signal = None
            if decision_result.get('generate_signal', False):
                self.status["tokens_passed_decision"] += 1
                signal = await self.generate_signal(standardized_token, security_result, social_result, decision_result)
                
                if signal:
                    self.status["signals_generated"] += 1
            
            # Mark as processed
            self.processed_tokens.add(token_address)
            self._save_processed_tokens()
            
            # Update overall stats
            self.status["tokens_processed"] += 1
            self._save_status()
            
            logger.info(f"Completed processing token: {token_symbol}")
            
            # Return the results
            return {
                "success": True,
                "token": {
                    "symbol": token_symbol,
                    "address": token_address
                },
                "security": {
                    "passed": security_result.get('passed', False),
                    "score": security_result.get('score', 0)
                },
                "social": {
                    "passed": social_result.get('passed', False),
                    "score": social_result.get('score', 0)
                },
                "decision": {
                    "generate_signal": decision_result.get('generate_signal', False),
                    "score": decision_result.get('score', 0)
                },
                "signal_generated": signal is not None
            }
            
        except Exception as e:
            logger.error(f"Error processing token {token_symbol}: {e}")
            logger.error(traceback.format_exc())
            return {"success": False, "reason": str(e)}
    
    async def run_pipeline_cycle(self):
        """Run a complete pipeline cycle"""
        logger.info("Starting pipeline cycle")
        start_time = time.time()
        
        try:
            # 1. Load discovered tokens
            tokens = self._load_discovered_tokens()
            
            if tokens:
                logger.info(f"Found {len(tokens)} tokens to process")
                self.status["tokens_discovered"] += len(tokens)
                
                # 2. Process each token
                for token in tokens:
                    result = await self.process_token(token)
                    
                    if result["success"]:
                        logger.info(f"Successfully processed token: {result.get('token', {}).get('symbol', 'Unknown')}")
                    else:
                        logger.warning(f"Failed to process token: {result.get('reason', 'Unknown error')}")
                    
                    # Process tokens quickly with minimal delay
                    await asyncio.sleep(0.1)
            else:
                logger.info("No tokens to process in this cycle")
            
            # 3. Update status and save
            self.status["last_run"] = time.time()
            self._save_status()
            
            # Log cycle statistics
            duration = time.time() - start_time
            logger.info(f"Completed pipeline cycle in {duration:.1f} seconds")
            logger.info(f"Pipeline stats: {self.status}")
            
        except Exception as e:
            logger.error(f"Error during pipeline cycle: {e}")
            logger.error(traceback.format_exc())
    
    async def start(self, interval=30):
        """Start the pipeline connector"""
        logger.info("Starting pipeline connector")
        
        try:
            while True:
                # Run pipeline cycle
                await self.run_pipeline_cycle()
                
                # Wait for next cycle
                logger.info(f"Waiting {interval} seconds for next cycle")
                await asyncio.sleep(interval)
                
        except KeyboardInterrupt:
            logger.info("Pipeline connector stopped by user")
        except Exception as e:
            logger.error(f"Unexpected error: {e}")
            logger.error(traceback.format_exc())
            logger.info("Pipeline connector stopped due to error")

async def main():
    """Main entry point"""
    print("\n===== COMPLETE PIPELINE CONNECTOR =====")
    print("Linking discovery to the full verification pipeline")
    print("This ensures tokens flow through all stages from discovery to signals")
    print("Press Ctrl+C to stop\n")
    
    connector = PipelineConnector()
    await connector.start()

if __name__ == "__main__":
    asyncio.run(main())