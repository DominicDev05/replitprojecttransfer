"""
Integrate Early Signals With Main Pipeline

This module connects the early token signals component 
with the main discovery pipeline.
"""

import os
import json
import asyncio
import logging
from typing import Dict, List, Any, Optional

from early_token_signals import EarlyTokenSignalGenerator
import token_tracking

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("early_signals_integration.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("early_signals_integration")

# Create necessary directories
os.makedirs("signals/early_stage", exist_ok=True)
os.makedirs("data/token_tracking", exist_ok=True)

class EarlySignalsIntegration:
    """Integration layer between early signals and main pipeline."""
    
    def __init__(self):
        """Initialize the early signals integration."""
        self.generator = EarlyTokenSignalGenerator()
        
    async def process_discovered_tokens(self, tokens: List[Dict]) -> Dict[str, Any]:
        """
        Process tokens discovered by the main pipeline.
        
        Args:
            tokens: List of tokens discovered by the main pipeline
            
        Returns:
            Processing results
        """
        if not tokens:
            logger.info("No tokens to process")
            return {"processed": 0, "early_signals": 0, "normal_tokens": 0}
            
        logger.info(f"Processing {len(tokens)} tokens for early-stage opportunities")
        
        # Filter out already processed tokens
        unprocessed_tokens = token_tracking.filter_new_tokens(tokens)
        
        if len(unprocessed_tokens) < len(tokens):
            logger.info(f"Filtered out {len(tokens) - len(unprocessed_tokens)} already processed tokens")
            
        if not unprocessed_tokens:
            logger.info("No new tokens to process")
            return {"processed": 0, "early_signals": 0, "normal_tokens": 0}
            
        # Process tokens with early signal generator
        signals = await self.generator.process_token_batch(unprocessed_tokens)
        
        # Get token counts
        counts = token_tracking.get_token_counts()
        
        result = {
            "processed": len(unprocessed_tokens),
            "early_signals": len(signals),
            "normal_tokens": len(unprocessed_tokens) - len(signals),
            "total_processed": counts["processed"],
            "total_early": counts["early_stage"],
            "total_normal": counts["normal"]
        }
        
        logger.info(f"Processed {result['processed']} tokens: "
                    f"{result['early_signals']} early signals, "
                    f"{result['normal_tokens']} normal tokens")
                    
        return result
        
async def test_integration():
    """Test the early signals integration."""
    # Sample tokens for testing
    tokens = [
        {
            "symbol": "TIME", 
            "name": "What if you could buy Time?", 
            "address": "XVKWh9d3CtfkmGWe22sNdj9pE7sexZ6xiR9uqt1pump",
            "market_cap": 103116.0,
            "_parsed_volume_5m": 2138.57,
            "age_hours": 23.0
        },
        {
            "symbol": "IMT", 
            "name": "INTERNET MONEY THINGYS", 
            "address": "3EMheh5MPVWpAGDdXnGBgs6uaukKL29zv65uuXxspump",
            "market_cap": 185164.0,
            "_parsed_volume_5m": 304.5,
            "age_hours": 24.5
        },
        {
            "symbol": "WOOLLY", 
            "name": "New X Crypto Account", 
            "address": "47CsNM9ySEK4RMZDQij5vDJ7hnHR9D8M25q7yfPppump",
            "market_cap": 1581242.0,
            "_parsed_volume_5m": 20083.27,
            "age_hours": 60.5
        }
    ]
    
    # Process tokens
    integration = EarlySignalsIntegration()
    result = await integration.process_discovered_tokens(tokens)
    
    # Print results
    print("Integration test results:")
    print(f"Processed: {result['processed']} tokens")
    print(f"Early signals: {result['early_signals']}")
    print(f"Normal tokens: {result['normal_tokens']}")
    print(f"Total processed tokens: {result['total_processed']}")
    
if __name__ == "__main__":
    asyncio.run(test_integration())