"""
Main Pipeline Implementation

This module connects all stages of the Solana token discovery pipeline
and processes tokens from keyword search through signal generation.
"""

import os
import time
import json
import logging
import asyncio
import traceback
from typing import List, Dict, Any, Optional, Set
from datetime import datetime

# Import all pipeline stages
from trending_keyword_generator import TrendingKeywordGenerator
from optimized_dex_discovery import OptimizedDexDiscovery
from security_verification import SecurityVerification
from social_verification import SocialVerification
from decision_stage import DecisionStage

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/main_pipeline.log", mode="a"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("main_pipeline")

# Create necessary directories
os.makedirs("logs", exist_ok=True)
os.makedirs("data", exist_ok=True)
os.makedirs("signals", exist_ok=True)
os.makedirs("token_cache", exist_ok=True)
os.makedirs("security_cache", exist_ok=True)
os.makedirs("social_cache", exist_ok=True)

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
    
    async def generate_signals(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Generate signals for tokens that passed all verification stages.
        
        Args:
            tokens: List of verified tokens
            
        Returns:
            List of generated signals
        """
        if not tokens:
            logger.info("No tokens to generate signals for")
            return []
        
        logger.info(f"Generating signals for {len(tokens)} tokens")
        
        signals = []
        
        for token in tokens:
            try:
                # Skip if we already processed this token
                address = token.get("address")
                if address in self.processed_signals:
                    logger.info(f"Token {token.get('symbol')} already processed, skipping")
                    continue
                
                # Extract necessary data
                symbol = token.get("symbol", "")
                name = token.get("name", "Unknown")
                security_data = token.get("security", {})
                social_data = token.get("social", {})
                decision_data = token.get("decision", {})
                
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
                        "score": decision_data.get("decision_score", 0)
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
                
                # Add to signals list
                signals.append(signal)
                
                # Mark as processed
                self.processed_signals.add(address)
                
                logger.info(f"Generated BUY signal for {symbol} with confidence {signal['confidence_score']}")
            
            except Exception as e:
                logger.error(f"Error generating signal for token {token.get('symbol', '')}: {e}")
        
        # Save processed signals list
        if signals:
            self._save_processed_signals()
        
        logger.info(f"Generated {len(signals)} signals")
        return signals

class TelegramDistributor:
    """
    Telegram distributor component that sends signals to Telegram channels.
    
    Note: This is a simple implementation. In a real-world scenario,
    you would integrate with a proper Telegram client.
    """
    
    def __init__(self):
        """Initialize the Telegram distributor"""
        logger.info("Initialized TelegramDistributor (simulation)")
    
    async def send_signals(self, signals: List[Dict[str, Any]]) -> int:
        """
        Send signals to Telegram channels.
        
        Args:
            signals: List of signals to send
            
        Returns:
            Number of signals sent
        """
        if not signals:
            logger.info("No signals to send to Telegram")
            return 0
        
        logger.info(f"Simulating sending {len(signals)} signals to Telegram")
        
        # In a real implementation, you would send to actual Telegram channels
        # For now, we'll just log what would be sent
        
        for signal in signals:
            token = signal.get("token", {})
            symbol = token.get("symbol", "")
            name = token.get("name", "Unknown")
            price = token.get("price", 0)
            market_cap = token.get("market_cap", 0)
            volume_5m = token.get("volume_5m", 0)
            age_hours = token.get("age_hours", 0)
            
            # Format the message
            message = f"""🚨 *NEW TOKEN ALERT* 🚨

*{name} ({symbol})*
💰 Price: ${price:.6f}
📊 Market Cap: ${market_cap:,.2f}
📈 Volume (5m): ${volume_5m:,.2f}
⏱️ Age: {age_hours:.2f} hours

🔍 Security Score: {signal.get('security', {}).get('score', 0)}/100
📣 Social Score: {signal.get('social', {}).get('score', 0)}/100
✅ Confidence: {signal.get('confidence_score', 0)}%

*This is an automated signal. Do your own research before trading.*"""
            
            logger.info(f"Would send to Telegram:\n{message}\n")
        
        return len(signals)

class SolanaTokenPipeline:
    """
    Main pipeline that connects all stages of the Solana token discovery process.
    """
    
    def __init__(self):
        """Initialize the Solana token pipeline"""
        # Initialize all pipeline components
        self.keyword_generator = TrendingKeywordGenerator()
        self.token_discovery = OptimizedDexDiscovery()
        self.security_verification = SecurityVerification()
        self.social_verification = SocialVerification()
        self.decision_stage = DecisionStage()
        self.signal_generator = SignalGenerator()
        self.telegram_distributor = TelegramDistributor()
        
        # Pipeline configuration
        self.discovery_interval = 30  # 30 seconds between token discoveries
        self.keyword_update_interval = 2400  # 40 minutes between keyword updates
        
        # Pipeline state
        self.last_keyword_update = 0
        self.current_keyword_index = 0
        self.keywords = []
        
        # Statistics
        self.discovery_count = 0
        self.tokens_found = 0
        self.security_passed = 0
        self.social_passed = 0
        self.decision_passed = 0
        self.signals_generated = 0
        
        logger.info("Initialized SolanaTokenPipeline")
    
    async def update_keywords(self) -> None:
        """Update trending keywords if needed"""
        # Check if update is needed
        if time.time() - self.last_keyword_update >= self.keyword_update_interval or not self.keywords:
            logger.info("Updating trending keywords")
            
            # Get new keywords
            self.keywords = await self.keyword_generator.get_keywords()
            self.last_keyword_update = time.time()
            self.current_keyword_index = 0
            
            logger.info(f"Updated {len(self.keywords)} trending keywords")
    
    async def get_next_keyword(self) -> str:
        """Get the next keyword for discovery"""
        # Update keywords if needed
        await self.update_keywords()
        
        # Get next keyword
        if not self.keywords:
            return "sol"  # Fallback keyword
        
        keyword = self.keywords[self.current_keyword_index]
        
        # Update index for next time
        self.current_keyword_index = (self.current_keyword_index + 1) % len(self.keywords)
        
        return keyword
    
    async def run_discovery_cycle(self, keyword: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Run a single discovery cycle with the given keyword.
        
        Args:
            keyword: Keyword to use (if None, get next keyword)
            
        Returns:
            List of discovered tokens
        """
        if keyword is None:
            keyword = await self.get_next_keyword()
        
        logger.info(f"Starting discovery cycle with keyword: {keyword}")
        
        # 1. Discover tokens
        tokens = await self.token_discovery.search_tokens(keyword)
        logger.info(f"Discovered {len(tokens)} tokens with keyword '{keyword}'")
        self.discovery_count += 1
        self.tokens_found += len(tokens)
        
        return tokens
    
    async def run_verification_cycle(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Run verification stages for discovered tokens.
        
        Args:
            tokens: List of discovered tokens
            
        Returns:
            List of tokens that passed all verifications
        """
        if not tokens:
            logger.info("No tokens to verify")
            return []
        
        logger.info(f"Starting verification for {len(tokens)} tokens")
        
        # 2. Security verification
        security_result = await self.security_verification.verify_tokens(tokens)
        security_passed = security_result.get("passed", [])
        logger.info(f"Security verification: {len(security_passed)}/{len(tokens)} passed")
        self.security_passed += len(security_passed)
        
        if not security_passed:
            logger.info("No tokens passed security verification")
            return []
        
        # 3. Social verification
        social_result = await self.social_verification.verify_tokens(security_passed)
        social_passed = social_result.get("passed", [])
        logger.info(f"Social verification: {len(social_passed)}/{len(security_passed)} passed")
        self.social_passed += len(social_passed)
        
        if not social_passed:
            logger.info("No tokens passed social verification")
            return []
        
        # 4. Decision stage
        decision_result = await self.decision_stage.process_tokens(social_passed)
        decision_passed = decision_result.get("passed", [])
        logger.info(f"Decision stage: {len(decision_passed)}/{len(social_passed)} passed")
        self.decision_passed += len(decision_passed)
        
        return decision_passed
    
    async def run_signal_cycle(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Generate and distribute signals for verified tokens.
        
        Args:
            tokens: List of verified tokens
            
        Returns:
            List of generated signals
        """
        if not tokens:
            logger.info("No tokens for signal generation")
            return []
        
        logger.info(f"Starting signal generation for {len(tokens)} tokens")
        
        # 5. Generate signals
        signals = await self.signal_generator.generate_signals(tokens)
        logger.info(f"Signal generation: {len(signals)} signals generated")
        self.signals_generated += len(signals)
        
        if not signals:
            logger.info("No signals generated")
            return []
        
        # 6. Distribute signals
        sent_count = await self.telegram_distributor.send_signals(signals)
        logger.info(f"Signal distribution: {sent_count} signals sent")
        
        return signals
    
    async def run_pipeline_cycle(self, keyword: Optional[str] = None) -> Dict[str, Any]:
        """
        Run a complete pipeline cycle with the given keyword.
        
        Args:
            keyword: Keyword to use (if None, get next keyword)
            
        Returns:
            Dictionary with cycle results
        """
        try:
            # Run discovery
            tokens = await self.run_discovery_cycle(keyword)
            
            # Run verification
            verified_tokens = await self.run_verification_cycle(tokens)
            
            # Run signal generation
            signals = await self.run_signal_cycle(verified_tokens)
            
            # Return results
            return {
                "keyword": keyword,
                "tokens_discovered": len(tokens),
                "tokens_verified": len(verified_tokens),
                "signals_generated": len(signals)
            }
        
        except Exception as e:
            logger.error(f"Error in pipeline cycle: {e}")
            logger.error(traceback.format_exc())
            return {
                "keyword": keyword,
                "error": str(e)
            }
    
    async def run_continuous(self, test_mode: bool = False) -> None:
        """
        Run the pipeline continuously.
        
        Args:
            test_mode: If True, run with a specific test keyword ("NO")
        """
        logger.info(f"Starting continuous pipeline {'in test mode' if test_mode else ''}")
        
        try:
            if test_mode:
                # Just run once with the test keyword
                logger.info("Running test cycle with keyword 'NO'")
                result = await self.run_pipeline_cycle("NO")
                logger.info(f"Test cycle result: {result}")
                return
            
            # Run continuously
            while True:
                # Run a cycle
                await self.run_pipeline_cycle()
                
                # Show statistics
                logger.info("Pipeline statistics:")
                logger.info(f"  Discovery cycles: {self.discovery_count}")
                logger.info(f"  Tokens found: {self.tokens_found}")
                logger.info(f"  Security passed: {self.security_passed}")
                logger.info(f"  Social passed: {self.social_passed}")
                logger.info(f"  Decision passed: {self.decision_passed}")
                logger.info(f"  Signals generated: {self.signals_generated}")
                
                # Wait before next cycle
                logger.info(f"Waiting {self.discovery_interval} seconds for next cycle")
                await asyncio.sleep(self.discovery_interval)
        
        except asyncio.CancelledError:
            logger.info("Pipeline cancelled")
        
        except Exception as e:
            logger.error(f"Error in continuous pipeline: {e}")
            logger.error(traceback.format_exc())
        
        finally:
            # Close all sessions
            await self.token_discovery.close()
            await self.security_verification.close()
            await self.social_verification.close()
            
            logger.info("Pipeline stopped")

async def main():
    """Main entry point"""
    # Create the pipeline
    pipeline = SolanaTokenPipeline()
    
    # Run in test mode with keyword "NO"
    await pipeline.run_continuous(test_mode=True)

if __name__ == "__main__":
    # Run the pipeline
    asyncio.run(main())