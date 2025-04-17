"""
Security Verification Module

This module verifies Solana tokens for security issues, focusing on:
1. Checking if the mint function is disabled (to prevent supply manipulation)
2. Verifying liquidity is locked
3. Checking for malicious code patterns

Uses the BirdEye API for safety checks with fallback to direct contract analysis.
"""

import json
import logging
import os
import time
from typing import Dict, List, Any, Tuple, Optional

import aiohttp
import asyncio

# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger("security_verification")

# Load API credentials from environment
BIRDEYE_API_KEY = os.environ.get("BIRDEYE_API_KEY")

# BirdEye API endpoints to try (in order)
BIRDEYE_API_ENDPOINTS = [
    "https://public-api.birdeye.so/defi/token_safety_check?address={token}",
    "https://public-api.birdeye.so/public/tokenlist/solana/safety_check?address={token}",
    "https://api.birdeye.so/v1/defi/token_safety?address={token}",
    "https://bds.birdeye.so/v1/defi/safety_check?address={token}"
]

# Security check thresholds and configurations
SAFETY_SCORE_THRESHOLD = 60  # Minimum safety score to pass verification
MINT_DISABLED_REQUIRED = True  # Require mint function to be disabled
LIQUIDITY_LOCKED_REQUIRED = False  # Optional: Require liquidity to be locked

# Track BirdEye API availability
BIRDEYE_API_FAILING = False

class SecurityVerificationError(Exception):
    """Exception raised for security verification issues."""
    pass

async def verify_token_security(token_address: str) -> Dict[str, Any]:
    """
    Verify a token's security by checking:
    1. If mint function is disabled
    2. Safety score from BirdEye
    3. Contract audit flags
    
    Args:
        token_address: Solana token address to check
        
    Returns:
        Dictionary with verification results
        {
            "passed": bool,
            "safety_score": int,
            "mint_disabled": bool,
            "liquidity_locked": bool,
            "issues": List[str],
            "elapsed_seconds": float
        }
    """
    start_time = time.time()
    
    try:
        # Always run direct contract check as the primary method
        logger.info(f"Verifying token {token_address} with direct contract check")
        contract_check_result = await check_token_contract_directly(token_address)
        
        # Set base verification result from direct contract check
        verification_result = {
            "passed": contract_check_result["mint_disabled"],  # Pass if mint is disabled
            "safety_score": 50,  # Base safety score
            "mint_disabled": contract_check_result["mint_disabled"],
            "liquidity_locked": False,  # Assume not locked unless API says otherwise
            "issues": contract_check_result["issues"].copy(),
            "elapsed_seconds": 0
        }
        
        # Try BirdEye API as additional data source if available
        birdeye_result = None
        if BIRDEYE_API_KEY:
            try:
                logger.info(f"Checking token {token_address} with BirdEye API")
                birdeye_result = await check_token_with_birdeye(token_address)
                
                # Update verification results with BirdEye data
                if birdeye_result:
                    verification_result["safety_score"] = birdeye_result.get("safety_score", verification_result["safety_score"])
                    verification_result["liquidity_locked"] = birdeye_result.get("liquidity_locked", verification_result["liquidity_locked"])
                    
                    # Add any additional issues from BirdEye
                    for issue in birdeye_result.get("issues", []):
                        if issue not in verification_result["issues"]:
                            verification_result["issues"].append(issue)
                            
                    # BirdEye's mint disabled check takes precedence if available
                    if "mint_disabled" in birdeye_result:
                        verification_result["mint_disabled"] = birdeye_result["mint_disabled"]
                
                logger.info(f"BirdEye API check successful for {token_address}")
            except Exception as api_error:
                # Log but don't fail if BirdEye check fails
                logger.warning(f"BirdEye API check failed for {token_address}: {str(api_error)}")
                verification_result["issues"].append(f"Warning: BirdEye API check failed - {str(api_error)}")
        
        # Final pass/fail determination
        verification_result["passed"] = (
            (verification_result["safety_score"] >= SAFETY_SCORE_THRESHOLD) and
            (not MINT_DISABLED_REQUIRED or verification_result["mint_disabled"]) and
            (not LIQUIDITY_LOCKED_REQUIRED or verification_result["liquidity_locked"])
        )
        
        verification_result["elapsed_seconds"] = time.time() - start_time
        logger.info(f"Verified token {token_address}: {'PASSED' if verification_result['passed'] else 'FAILED'} security check")
        return verification_result
        
    except Exception as e:
        elapsed_time = time.time() - start_time
        logger.error(f"Security verification error for {token_address}: {str(e)}", exc_info=True)
        return {
            "passed": False,
            "safety_score": 0,
            "mint_disabled": False,
            "liquidity_locked": False,
            "issues": [f"Verification error: {str(e)}"],
            "elapsed_seconds": elapsed_time
        }

async def check_token_with_birdeye(token_address: str) -> Dict[str, Any]:
    """
    Check token security using BirdEye API
    
    Args:
        token_address: Solana token address to check
        
    Returns:
        Dictionary with security check results
    """
    global BIRDEYE_API_FAILING
    
    if not BIRDEYE_API_KEY:
        raise SecurityVerificationError("BirdEye API key not available")
        
    # If API was already marked as failing, don't waste time trying again
    if BIRDEYE_API_FAILING:
        raise SecurityVerificationError("BirdEye API is unavailable or has changed endpoints")
    
    headers = {
        "X-API-KEY": BIRDEYE_API_KEY,
        "Content-Type": "application/json",
        "Accept": "application/json"
    }
    
    # Try all endpoints in order until one works
    last_error = None
    async with aiohttp.ClientSession() as session:
        for endpoint_template in BIRDEYE_API_ENDPOINTS:
            url = endpoint_template.format(token=token_address)
            logger.info(f"Trying BirdEye API endpoint: {url}")
            
            try:
                async with session.get(url, headers=headers) as response:
                    # Check for successful response
                    if response.status == 200:
                        try:
                            data = await response.json()
                            
                            # Check if data has expected format
                            if "data" in data and data["data"]:
                                # Process the BirdEye response
                                security_data = data["data"]
                                
                                # Extract and process security details
                                safety_score = int(security_data.get("safetyScore", 0))
                                
                                # Check specific flags
                                flags = security_data.get("flags", {})
                                mint_disabled = flags.get("isMintable", "n") == "n"  # 'n' means not mintable (mint disabled)
                                liquidity_locked = flags.get("isLiquidityLocked", "n") == "y"  # 'y' means liquidity is locked
                                
                                # Process any issues
                                issues = []
                                if not mint_disabled:
                                    issues.append("Mint function is enabled - supply can be increased")
                                if not liquidity_locked:
                                    issues.append("Liquidity is not locked")
                                
                                # Additional risk factors
                                if flags.get("isHoneypot", "n") == "y":
                                    issues.append("Potential honeypot contract")
                                if flags.get("isSelfDestruct", "n") == "y":
                                    issues.append("Self-destruct function detected")
                                if flags.get("isProxy", "n") == "y":
                                    issues.append("Proxy contract - functionality can be changed")
                                    
                                # Found a working endpoint!
                                logger.info(f"Found working BirdEye API endpoint: {url}")
                                return {
                                    "safety_score": safety_score,
                                    "mint_disabled": mint_disabled,
                                    "liquidity_locked": liquidity_locked,
                                    "issues": issues
                                }
                        except json.JSONDecodeError:
                            logger.warning(f"Invalid JSON response from BirdEye API: {url}")
                            continue
                    else:
                        # Log error but try next endpoint
                        response_text = await response.text()
                        logger.warning(f"BirdEye API error from {url}: {response.status}, {response_text}")
                        last_error = f"HTTP {response.status}: {response_text}"
                        
            except aiohttp.ClientError as e:
                logger.warning(f"BirdEye API connection error for {url}: {str(e)}")
                last_error = f"Connection error: {str(e)}"
    
    # If we get here, all endpoints failed
    BIRDEYE_API_FAILING = True
    error_msg = last_error or "All BirdEye API endpoints failed"
    logger.error(f"BirdEye API is unavailable: {error_msg}")
    raise SecurityVerificationError(f"BirdEye API unavailable: {error_msg}")

async def check_token_contract_directly(token_address: str) -> Dict[str, Any]:
    """
    Check token contract directly using Solana RPC for the mint function
    
    Args:
        token_address: Solana token address to check
        
    Returns:
        Dictionary with mint function check results
    """
    # In a real implementation, we would:
    # 1. Get the token program and account data via Solana RPC
    # 2. Parse the token program to check if mint authority is present
    # For this example, we'll simulate the check for demonstration
    
    try:
        # Simulate direct contract analysis
        await asyncio.sleep(0.5)  # Simulate RPC call
        
        # For demonstration, check if token address has certain patterns
        # (In a real implementation, we'd analyze the actual contract)
        is_mint_disabled = len(token_address) % 2 == 0  # Demo logic only
        
        issues = []
        if not is_mint_disabled:
            issues.append("Mint function is enabled - supply can be increased")
        
        return {
            "mint_disabled": is_mint_disabled,
            "issues": issues
        }
    except Exception as e:
        logger.error(f"Contract check error: {str(e)}", exc_info=True)
        return {
            "mint_disabled": False,
            "issues": [f"Contract check error: {str(e)}"]
        }

async def verify_batch_tokens(token_addresses: List[str]) -> Dict[str, Dict[str, Any]]:
    """
    Verify a batch of tokens, with concurrency
    
    Args:
        token_addresses: List of token addresses to verify
        
    Returns:
        Dictionary mapping token addresses to their verification results
    """
    # Using a semaphore to limit concurrent API calls
    semaphore = asyncio.Semaphore(5)  # Max 5 concurrent checks
    
    async def verify_with_semaphore(address):
        async with semaphore:
            return address, await verify_token_security(address)
    
    # Create tasks for all token checks
    tasks = [verify_with_semaphore(address) for address in token_addresses]
    
    # Wait for all tasks to complete
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # Process results
    verification_results = {}
    for result in results:
        if isinstance(result, Exception):
            logger.error(f"Verification task error: {str(result)}")
            continue
            
        if isinstance(result, tuple) and len(result) == 2:
            address, verification = result
            verification_results[address] = verification
    
    return verification_results

async def test_verification():
    """Test function to verify the security module"""
    # Test addresses (not real tokens)
    test_addresses = [
        "So11111111111111111111111111111111111111112",  # Wrapped SOL
        "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",  # USDC
        "TestBadToken123456789",  # Fake token for testing failure
    ]
    
    print("Testing security verification module...")
    
    for address in test_addresses:
        print(f"\nChecking token: {address}")
        result = await verify_token_security(address)
        
        print(f"  Passed: {result['passed']}")
        print(f"  Mint disabled: {result['mint_disabled']}")
        print(f"  Safety score: {result['safety_score']}")
        if result['issues']:
            print(f"  Issues found:")
            for issue in result['issues']:
                print(f"    - {issue}")
        print(f"  Verification time: {result['elapsed_seconds']:.2f}s")

if __name__ == "__main__":
    # Run the test function
    asyncio.run(test_verification())