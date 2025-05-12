#!/usr/bin/env python3
"""
Integrate Enhanced APIs

This script seamlessly integrates the enhanced API clients and error handling
into the main token discovery pipeline.
"""

import os
import sys
import json
import logging
import asyncio
from typing import Dict, List, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("api_integration.log")
    ]
)
logger = logging.getLogger(__name__)

# Import our enhanced API components
from pipeline_api_integration import PipelineAPIIntegration
from api_reliability_monitor import ApiReliabilityMonitor

class EnhancedPipeline:
    """
    Enhanced token discovery pipeline that integrates our improved API clients
    with the main pipeline.
    """
    
    def __init__(self):
        """Initialize the enhanced pipeline"""
        # Initialize our enhanced API integration
        self.api = PipelineAPIIntegration()
        
        # Initialize the API monitor
        self.monitor = ApiReliabilityMonitor()
        
        logger.info("Enhanced pipeline initialized with robust API error handling")
    
    async def run_discovery(self, max_tokens=50, max_age_hours=48):
        """
        Run the token discovery process with enhanced API reliability
        
        Args:
            max_tokens: Maximum number of tokens to discover
            max_age_hours: Maximum age of tokens in hours
            
        Returns:
            List of discovered tokens
        """
        logger.info(f"Starting enhanced token discovery (max: {max_tokens}, age: {max_age_hours}h)")
        
        # Get trending tokens with our enhanced client
        logger.info("Fetching trending tokens with enhanced API client")
        trending_tokens = await self.api.get_trending_tokens(limit=max_tokens)
        
        if not trending_tokens:
            logger.warning("No trending tokens found, discovery failed")
            return []
        
        logger.info(f"Found {len(trending_tokens)} trending tokens")
        
        # Filter by age if creation date is available
        filtered_tokens = []
        for token in trending_tokens:
            # If token has creation_time field, filter by age
            if "creation_time" in token:
                creation_time = token["creation_time"]
                age_hours = (time.time() - creation_time) / 3600
                
                if age_hours <= max_age_hours:
                    filtered_tokens.append(token)
            else:
                # If no creation time available, include token
                filtered_tokens.append(token)
        
        logger.info(f"Filtered to {len(filtered_tokens)} tokens within age limit")
        
        # Enhance tokens with security verification
        logger.info("Enhancing tokens with security verification")
        token_addresses = [token["token_address"] for token in filtered_tokens if "token_address" in token]
        
        if not token_addresses:
            logger.warning("No valid token addresses found")
            return filtered_tokens
        
        # Use batch verification to be more efficient
        verification_results = await self.api.verify_batch_tokens(token_addresses[:20])  # Limit to 20 for performance
        
        # Combine verification results with token data
        for token in filtered_tokens:
            if "token_address" in token and token["token_address"] in verification_results:
                result = verification_results[token["token_address"]]
                
                # Add verification data
                token["verified"] = result["verified"]
                token["risk_level"] = result["security_data"]["risk_level"]
                token["risk_factors"] = result["security_data"]["risk_factors"]
                token["secure_factors"] = result["security_data"]["secure_factors"]
        
        logger.info("Token discovery completed successfully")
        return filtered_tokens
    
    async def save_results(self, tokens, filename="enhanced_discovered_tokens.json"):
        """
        Save discovery results to file
        
        Args:
            tokens: List of discovered tokens
            filename: Output filename
        """
        try:
            with open(filename, "w") as f:
                json.dump(tokens, f, indent=2)
            
            logger.info(f"Saved {len(tokens)} tokens to {filename}")
            return True
        except Exception as e:
            logger.error(f"Error saving results: {str(e)}")
            return False
    
    async def close(self):
        """Close API clients"""
        await self.api.close()
        logger.info("API clients closed")

async def main():
    """Main function"""
    pipeline = EnhancedPipeline()
    
    try:
        # Run discovery process
        tokens = await pipeline.run_discovery()
        
        # Save results
        if tokens:
            await pipeline.save_results(tokens)
            
            # Print some sample tokens
            logger.info("\nSample discovered tokens:")
            for i, token in enumerate(tokens[:5]):
                logger.info(f"Token {i+1}: {token.get('symbol', 'Unknown')} - {token.get('token_address', 'No Address')}")
                logger.info(f"  Verified: {token.get('verified', False)}")
                logger.info(f"  Risk Level: {token.get('risk_level', 'Unknown')}")
                
                risk_factors = token.get('risk_factors', [])
                if risk_factors:
                    logger.info(f"  Risk Factors: {', '.join(risk_factors)}")
            
            logger.info(f"\nTotal Tokens: {len(tokens)}")
        else:
            logger.warning("No tokens discovered")
    finally:
        # Close API clients
        await pipeline.close()

if __name__ == "__main__":
    import time
    asyncio.run(main())