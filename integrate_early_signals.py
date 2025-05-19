"""
Integrate Early Token Signals

This script connects our early token signal generator to the main token discovery pipeline.
"""

import os
import json
import asyncio
import logging
from typing import Dict, List, Any

from early_token_signals import EarlyTokenSignalGenerator
from integrate_security_verification import verify_token_batch

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("early_signals.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("early_signals_integration")

# Create signals directory
SIGNALS_DIR = "signals/early_stage"
os.makedirs(SIGNALS_DIR, exist_ok=True)

# Create data directory
DATA_DIR = "data/early_tokens"
os.makedirs(DATA_DIR, exist_ok=True)

async def load_tokens_from_discovery() -> List[Dict]:
    """
    Load tokens from the discovery system.
    
    Returns:
        List of token objects
    """
    try:
        # Check if discovery results file exists
        discovery_file = "data/discovery_results/discovered_tokens.json"
        if os.path.exists(discovery_file):
            with open(discovery_file, 'r') as f:
                data = json.load(f)
                
            # Extract tokens from the discovery results
            tokens = []
            for address, token_data in data.items():
                token = token_data.get("token", {})
                # Ensure token has address
                token["address"] = address
                tokens.append(token)
                
            logger.info(f"Loaded {len(tokens)} tokens from discovery results")
            return tokens
                
        # No discovery file yet
        logger.warning("Discovery results file not found")
        return []
        
    except Exception as e:
        logger.error(f"Error loading tokens from discovery: {e}")
        return []
        
async def load_social_data() -> Dict:
    """
    Load social verification data.
    
    Returns:
        Dictionary of social data by token address
    """
    try:
        # In a real implementation, this would load actual social verification data
        # For now, use sample data for testing
        social_data = {
            "XVKWh9d3CtfkmGWe22sNdj9pE7sexZ6xiR9uqt1pump": {
                "mention_count": 3,
                "unique_accounts": 2
            },
            "3EMheh5MPVWpAGDdXnGBgs6uaukKL29zv65uuXxspump": {
                "mention_count": 1,
                "unique_accounts": 1
            }
        }
        
        logger.info(f"Loaded social data for {len(social_data)} tokens")
        return social_data
        
    except Exception as e:
        logger.error(f"Error loading social data: {e}")
        return {}
        
async def save_early_tokens(tokens: List[Dict]) -> None:
    """
    Save early tokens to file for tracking.
    
    Args:
        tokens: List of early-stage tokens
    """
    try:
        # Save tokens by address
        early_tokens = {token["address"]: token for token in tokens}
        
        filename = os.path.join(DATA_DIR, "early_stage_tokens.json")
        with open(filename, 'w') as f:
            json.dump(early_tokens, f, indent=2)
            
        logger.info(f"Saved {len(tokens)} early-stage tokens to {filename}")
        
    except Exception as e:
        logger.error(f"Error saving early tokens: {e}")
        
async def process_early_tokens():
    """Process early-stage tokens and generate signals."""
    try:
        logger.info("Starting early token signal processing")
        
        # Load tokens from discovery
        tokens = await load_tokens_from_discovery()
        
        if not tokens:
            logger.warning("No tokens found to process")
            return
            
        logger.info(f"Processing {len(tokens)} tokens")
        
        # Load social data
        social_data = await load_social_data()
        
        # Verify token security
        verification_results = await verify_token_batch(tokens)
        
        # Filter for tokens that passed security verification
        safe_tokens = []
        for result in verification_results:
            if result.get("is_safe", False):
                # Find the corresponding token data
                for token in tokens:
                    if token.get("address") == result.get("token_address"):
                        # Add security data to token
                        token["security_verification"] = result
                        safe_tokens.append(token)
                        break
        
        logger.info(f"Found {len(safe_tokens)} safe tokens after security verification")
        
        # Save early tokens for tracking
        await save_early_tokens(safe_tokens)
        
        # Generate signals for early tokens
        generator = EarlyTokenSignalGenerator()
        signals = await generator.process_token_batch(safe_tokens, social_data)
        
        logger.info(f"Generated {len(signals)} early-stage token signals")
        
        # Log summary of signals
        if signals:
            logger.info("Early-stage signals summary:")
            for signal in signals:
                logger.info(f"  - {signal['symbol']} ({signal['name']}): "
                           f"${signal['market_cap']:,.2f} market cap, "
                           f"${signal['volume_5m']:,.2f} 5m volume, "
                           f"{signal['confidence']:.1f}% confidence")
                
    except Exception as e:
        logger.error(f"Error processing early tokens: {e}")
        
async def main():
    """Main entry point."""
    try:
        await process_early_tokens()
    except Exception as e:
        logger.error(f"Error in main: {e}")
        
if __name__ == "__main__":
    asyncio.run(main())