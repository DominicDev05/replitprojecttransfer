#!/usr/bin/env python3
"""
Enhanced Solana Token Discovery Pipeline

This script implements the complete token discovery and analysis pipeline
with multi-API support and automatic fallbacks.
"""

import os
import sys
import asyncio
import logging
import json
import time
from typing import Dict, List, Optional, Any
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Import our unified client
from solana_token_client import SolanaTokenClient

class DiscoveryPipeline:
    """
    Enhanced Solana Token Discovery Pipeline
    """
    
    def __init__(self):
        """Initialize the pipeline"""
        self.client = SolanaTokenClient()
    
    async def discover_tokens(self, limit=5):
        """
        Discover new tokens
        
        Parameters:
        - limit: Maximum number of tokens to discover
        
        Returns:
        - list: Discovered tokens
        """
        logger.info(f"Discovering up to {limit} tokens...")
        
        tokens = await self.client.discover_tokens(limit=limit, max_age_hours=48)
        logger.info(f"✅ Discovered {len(tokens)} tokens")
        return tokens
    
    async def analyze_token(self, token):
        """
        Analyze a single token
        
        Parameters:
        - token: Token data
        
        Returns:
        - dict: Analysis results
        """
        token_address = token.get("address", "")
        token_name = token.get("name", "")
        token_symbol = token.get("symbol", "")
        
        logger.info(f"Analyzing token {token_name} ({token_symbol})...")
        
        # Get detailed token info
        token_details = await self.client.get_token_details(token_address)
        
        # Format the analysis result
        analysis = {
            "address": token_address,
            "name": token_details.get("name", token_name),
            "symbol": token_details.get("symbol", token_symbol),
            "price": token_details.get("price", token.get("price", 0)),
            "liquidity": token_details.get("liquidity", 0),
            "volume_24h": token_details.get("volume_24h", 0),
            "market_cap": token_details.get("market_cap", 0),
            "holders": token_details.get("holders", 0),
            "security": token_details.get("security", {
                "is_safe": False,
                "risk_level": 3,
                "risk_factors": []
            }),
            "created_at": token_details.get("created_at", token.get("created_at", int(time.time() * 1000))),
            "timestamp": int(time.time())
        }
        
        return analysis
    
    async def calculate_buy_signal(self, analysis):
        """
        Calculate buy signal based on token analysis
        
        Parameters:
        - analysis: Token analysis data
        
        Returns:
        - dict: Buy signal data
        """
        # Extract key metrics
        price = analysis.get("price", 0)
        liquidity = analysis.get("liquidity", 0)
        volume_24h = analysis.get("volume_24h", 0)
        market_cap = analysis.get("market_cap", 0)
        risk_level = analysis.get("security", {}).get("risk_level", 5)
        
        # Calculate confidence score components
        price_score = min(100, max(0, 50 if price > 0 else 0))
        liquidity_score = min(100, max(0, int(liquidity / 10000)))
        volume_score = min(100, max(0, int(volume_24h / 10000)))
        risk_score = min(100, max(0, (5 - risk_level) * 20))
        
        # Calculate final confidence score
        confidence_score = (price_score + liquidity_score + volume_score + risk_score) / 4
        
        # Signal decision logic
        threshold = 70
        should_buy = confidence_score >= threshold and risk_level <= 3
        
        # Reason for signal
        reason = self._get_signal_reason(confidence_score, threshold, risk_level)
        
        return {
            "token": analysis.get("name"),
            "symbol": analysis.get("symbol"),
            "address": analysis.get("address"),
            "price": price,
            "confidence_score": round(confidence_score),
            "should_buy": should_buy,
            "reason": reason,
            "market_cap": market_cap,
            "volume_24h": volume_24h,
            "liquidity": liquidity,
            "timestamp": int(time.time())
        }
    
    def _get_signal_reason(self, confidence_score, threshold, risk_level):
        """Get the reason for the signal decision"""
        if confidence_score < threshold:
            return f"Low confidence score ({round(confidence_score)}%)"
        elif risk_level > 3:
            return f"High risk level ({risk_level}/5)"
        else:
            return "Good potential memecoin"
    
    async def run_pipeline(self, token_limit=3):
        """
        Run the full pipeline
        
        Parameters:
        - token_limit: Maximum number of tokens to analyze
        
        Returns:
        - dict: Pipeline results
        """
        logger.info(f"Starting enhanced token discovery pipeline (limit: {token_limit})...")
        
        # Step 1: Discover tokens
        tokens = await self.discover_tokens(limit=token_limit)
        
        if not tokens:
            logger.error("❌ No tokens discovered, exiting pipeline")
            return {
                "discovered": 0,
                "analyzed": 0,
                "viable": 0,
                "tokens": [],
                "viable_tokens": []
            }
        
        logger.info(f"Discovered {len(tokens)} tokens")
        
        # Step 2: Analyze each token
        analyses = []
        for i, token in enumerate(tokens):
            logger.info(f"Processing token {i+1}/{len(tokens)}: {token.get('name', 'Unknown')} ({token.get('symbol', 'Unknown')})")
            
            try:
                # Analyze token
                analysis = await self.analyze_token(token)
                
                # Generate buy signal
                signal = await self.calculate_buy_signal(analysis)
                
                # Add to results
                result = {
                    "token": token,
                    "analysis": analysis,
                    "signal": signal
                }
                analyses.append(result)
                
                logger.info(f"✅ Analysis complete for {token.get('name', 'Unknown')}")
                logger.info(f"  - Price: ${analysis.get('price', 0)}")
                logger.info(f"  - Market Cap: ${analysis.get('market_cap', 0)}")
                logger.info(f"  - Confidence: {signal.get('confidence_score', 0)}%")
                logger.info(f"  - Signal: {'BUY' if signal.get('should_buy', False) else 'PASS'}")
                logger.info(f"  - Reason: {signal.get('reason', 'Unknown')}")
                
            except Exception as e:
                logger.error(f"❌ Error analyzing token {token.get('name', 'Unknown')}: {e}")
                continue
            
            # Add delay to avoid rate limits
            if i < len(tokens) - 1:
                await asyncio.sleep(1)
        
        # Step 3: Filter viable tokens (ones with buy signals)
        viable_tokens = [r for r in analyses if r["signal"]["should_buy"]]
        
        logger.info(f"\nFound {len(viable_tokens)}/{len(analyses)} viable tokens")
        
        if len(viable_tokens) > 0:
            logger.info("Viable tokens:")
            for i, result in enumerate(viable_tokens):
                signal = result["signal"]
                logger.info(f"{i+1}. {signal['token']} ({signal['symbol']})")
                logger.info(f"   - Price: ${signal['price']}")
                logger.info(f"   - Confidence: {signal['confidence_score']}%")
                logger.info(f"   - Reason: {signal['reason']}")
                logger.info(f"   - Market Cap: ${signal['market_cap']}")
                logger.info("")
        
        pipeline_results = {
            "discovered": len(tokens),
            "analyzed": len(analyses),
            "viable": len(viable_tokens),
            "tokens": analyses,
            "viable_tokens": viable_tokens,
            "timestamp": int(time.time())
        }
        
        # Write results to file
        with open("pipeline_results.json", "w") as f:
            json.dump(pipeline_results, f, indent=2)
            
        logger.info("Pipeline results saved to pipeline_results.json")
        
        return pipeline_results

async def main():
    """Main function"""
    try:
        # Create and run the pipeline
        pipeline = DiscoveryPipeline()
        results = await pipeline.run_pipeline(token_limit=3)
        
        # Print summary
        logger.info("\nPipeline Summary:")
        logger.info(f"Tokens Discovered: {results['discovered']}")
        logger.info(f"Tokens Analyzed: {results['analyzed']}")
        logger.info(f"Viable Tokens: {results['viable']}")
        
        return True
    except Exception as e:
        logger.error(f"❌ Error in pipeline: {e}")
        return False

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)