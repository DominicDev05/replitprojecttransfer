"""
Run security verification on discovered tokens

This script scans early-stage tokens and checks their security profile
using Solana Tracker API.
"""

import asyncio
import json
import os
import logging
from typing import Dict, List, Any

from integrate_security_verification import verify_token_batch, log_token_risk_factors

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("security_verification.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("security_runner")

# Directory paths
DATA_DIR = "data/discovery_results"
os.makedirs(DATA_DIR, exist_ok=True)
RESULTS_DIR = "data/security_results"
os.makedirs(RESULTS_DIR, exist_ok=True)

async def load_discovered_tokens(filename: str = "data/discovery_results/discovered_tokens.json") -> List[Dict]:
    """
    Load discovered tokens from file.
    
    Args:
        filename: Path to discovered tokens file
        
    Returns:
        List of discovered tokens
    """
    try:
        if os.path.exists(filename):
            with open(filename, 'r') as f:
                discovered = json.load(f)
                
            # Convert dictionary to list of tokens
            tokens = []
            for address, data in discovered.items():
                token = data.get("token", {})
                token["address"] = address  # Ensure address is included
                tokens.append(token)
                
            logger.info(f"Loaded {len(tokens)} tokens from {filename}")
            return tokens
        else:
            logger.warning(f"File not found: {filename}")
            return []
    except Exception as e:
        logger.error(f"Error loading tokens: {e}")
        return []
        
async def load_pipeline_tokens() -> List[Dict]:
    """
    Load tokens directly from the database.
    
    Returns:
        List of tokens from database
    """
    # This is a placeholder - in a real implementation you would
    # query the database directly here
    try:
        # For now, use sample tokens for testing
        tokens = [
            {
                "symbol": "TIME", 
                "name": "What if you could buy Time?", 
                "address": "FGS3T6FU4KKNYssZU4eLGZb5UemUabw79tNXNLCVv1bu",
                "market_cap": 501040.0
            },
            {
                "symbol": "IMT", 
                "name": "INTERNET MONEY THINGYS", 
                "address": "3EMheh5MPVWpAGDdXnGBgs6uaukKL29zv65uuXxspump",
                "market_cap": 185164.0
            },
            {
                "symbol": "WOOLLY", 
                "name": "New X Crypto Account", 
                "address": "47CsNM9ySEK4RMZDQij5vDJ7hnHR9D8M25q7yfPppump",
                "market_cap": 1033564.0
            }
        ]
        
        logger.info(f"Loaded {len(tokens)} tokens from pipeline")
        return tokens
    except Exception as e:
        logger.error(f"Error loading pipeline tokens: {e}")
        return []
        
async def save_verification_results(results: List[Dict]) -> None:
    """
    Save verification results to file.
    
    Args:
        results: Verification results to save
    """
    try:
        filename = os.path.join(RESULTS_DIR, "security_verification.json")
        
        # Save results as a dictionary keyed by token address
        results_dict = {r.get("token_address"): r for r in results}
        
        with open(filename, 'w') as f:
            json.dump(results_dict, f, indent=2)
            
        logger.info(f"Saved verification results for {len(results)} tokens to {filename}")
    except Exception as e:
        logger.error(f"Error saving verification results: {e}")
        
async def record_issues(results: List[Dict]) -> None:
    """
    Record security issues for analysis.
    
    Args:
        results: Verification results
    """
    try:
        issues = []
        
        for result in results:
            if not result.get("is_safe", False):
                # This token has security issues
                issues.append({
                    "token_address": result.get("token_address"),
                    "symbol": result.get("symbol"),
                    "name": result.get("name"),
                    "risk_level": result.get("risk_level"),
                    "risk_score": result.get("risk_score"),
                    "risk_factors": result.get("risk_factors", []),
                    "holder_analysis": result.get("holder_analysis")
                })
                
        if issues:
            filename = os.path.join(RESULTS_DIR, "security_issues.json")
            
            with open(filename, 'w') as f:
                json.dump(issues, f, indent=2)
                
            logger.info(f"Recorded {len(issues)} tokens with security issues")
            
            # Log summary of issues
            logger.info("Security issues summary:")
            for issue in issues:
                logger.info(f"  - {issue.get('symbol')} ({issue.get('name')}): {issue.get('risk_level').upper()} risk")
    except Exception as e:
        logger.error(f"Error recording issues: {e}")
        
async def main():
    """Main entry point."""
    logger.info("Starting security verification")
    
    # Load tokens from both sources
    discovered_tokens = await load_discovered_tokens()
    pipeline_tokens = await load_pipeline_tokens()
    
    # Combine tokens, preferring discovered tokens if duplicates
    address_map = {}
    for token in discovered_tokens + pipeline_tokens:
        address = token.get("address")
        if address and address not in address_map:
            address_map[address] = token
            
    tokens = list(address_map.values())
    
    if not tokens:
        logger.warning("No tokens found to verify")
        return
        
    logger.info(f"Verifying security for {len(tokens)} tokens")
    
    # Verify token security
    results = await verify_token_batch(tokens)
    
    if not results:
        logger.warning("No verification results returned")
        return
        
    # Log results
    for result in results:
        log_token_risk_factors(result)
        
    # Save results
    await save_verification_results(results)
    
    # Record issues
    await record_issues(results)
    
    # Summary
    safe_tokens = [r for r in results if r.get("is_safe", False)]
    unsafe_tokens = [r for r in results if not r.get("is_safe", False)]
    
    logger.info(f"Security verification completed for {len(results)} tokens")
    logger.info(f"Safe tokens: {len(safe_tokens)}")
    logger.info(f"Unsafe tokens: {len(unsafe_tokens)}")

if __name__ == "__main__":
    asyncio.run(main())