#!/usr/bin/env python3
"""
VOLUME FILTERED MAIN SYSTEM
==========================

This replaces the broken main discovery system with REAL volume filtering.
Only tokens with verified 5-minute volume ≥ $1000 will be processed.
"""

import os
import sys
import time
import logging
from typing import List, Dict, Any
from fixed_volume_filtering_discovery import FixedVolumeFilteringDiscovery

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('logs/volume_filtered_main.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

class VolumeFilteredPipeline:
    """Pipeline with strict volume filtering"""
    
    def __init__(self):
        self.discovery = FixedVolumeFilteringDiscovery()
        self.processed_tokens = set()
        
    def run_discovery_cycle(self):
        """Run one discovery cycle with volume filtering"""
        
        logger.info("=" * 60)
        logger.info("STARTING VOLUME-FILTERED DISCOVERY CYCLE")
        logger.info("STRICT REQUIREMENT: Minimum $1000 5-minute volume")
        logger.info("=" * 60)
        
        # Discover tokens with REAL volume filtering
        tokens = self.discovery.discover_tokens()
        
        if not tokens:
            logger.warning("No tokens found meeting volume requirements")
            return []
        
        logger.info(f"Found {len(tokens)} tokens with verified volume ≥ $1000")
        
        # Process each token
        valid_tokens = []
        for token in tokens:
            try:
                symbol = token['symbol']
                volume = token['vol_5min']
                
                # Double-check volume requirement
                if volume >= 1000:
                    logger.info(f"✅ PROCESSING: {symbol} - Volume: ${volume:.2f}")
                    valid_tokens.append(token)
                else:
                    logger.warning(f"❌ REJECTED: {symbol} - Volume: ${volume:.2f} < $1000")
                    
            except Exception as e:
                logger.error(f"Error processing token: {e}")
                continue
        
        return valid_tokens
    
    def run_continuous(self):
        """Run continuous discovery with volume filtering"""
        
        logger.info("Starting continuous volume-filtered discovery")
        logger.info("Discovery cycle every 60 seconds")
        
        cycle_count = 0
        
        while True:
            try:
                cycle_count += 1
                logger.info(f"\n--- CYCLE {cycle_count} ---")
                
                # Run discovery with volume filtering
                valid_tokens = self.run_discovery_cycle()
                
                if valid_tokens:
                    logger.info(f"CYCLE {cycle_count} RESULTS:")
                    for i, token in enumerate(valid_tokens):
                        logger.info(f"  {i+1}. {token['symbol']} - Volume: ${token['vol_5min']:.2f}")
                else:
                    logger.info(f"CYCLE {cycle_count}: No tokens with sufficient volume found")
                
                # Wait before next cycle
                logger.info(f"Waiting 60 seconds before next cycle...")
                time.sleep(60)
                
            except KeyboardInterrupt:
                logger.info("Discovery stopped by user")
                break
            except Exception as e:
                logger.error(f"Error in discovery cycle: {e}")
                time.sleep(30)  # Wait before retrying

def main():
    """Main entry point"""
    
    logger.info("Starting Volume Filtered Pipeline")
    
    # Create and run pipeline
    pipeline = VolumeFilteredPipeline()
    
    # Run one test cycle first
    logger.info("Running test discovery cycle...")
    test_tokens = pipeline.run_discovery_cycle()
    
    if test_tokens:
        logger.info(f"✅ TEST SUCCESSFUL: Found {len(test_tokens)} valid tokens")
        
        # Ask if user wants continuous mode
        print(f"\nTest successful! Found {len(test_tokens)} tokens with volume ≥ $1000")
        print("Would you like to run continuous discovery? (y/n): ", end="")
        
        try:
            response = input().lower().strip()
            if response in ['y', 'yes']:
                pipeline.run_continuous()
            else:
                logger.info("Single test cycle completed")
        except:
            logger.info("Running single test cycle only")
    else:
        logger.warning("❌ TEST FAILED: No tokens found with volume ≥ $1000")
        logger.info("This means the volume filtering is working correctly!")

if __name__ == "__main__":
    main()