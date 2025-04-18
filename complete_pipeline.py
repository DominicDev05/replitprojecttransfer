#!/usr/bin/env python3
"""
Complete Memecoin Discovery Pipeline

This module integrates all pipeline components with enhanced API resilience:
1. Token Discovery - Finding new tokens from multiple sources
2. Token Filtering - Filtering based on market metrics
3. Security Verification - Verifying token security
4. Social Verification - Analyzing social signals
5. Signal Generation - Generating trading signals
"""

import asyncio
import logging
import os
import sys
import time
from datetime import datetime
from typing import Dict, List, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("pipeline.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("complete_pipeline")

# Pipeline metrics
pipeline_metrics = {
    "tokens_discovered": 0,
    "tokens_filtered": 0,
    "tokens_security_passed": 0,
    "tokens_social_verified": 0,
    "signals_generated": 0,
    "api_errors": 0,
    "api_fallbacks_used": 0
}

async def run_complete_pipeline(
    discovery_limit: int = 100,
    max_age_hours: int = 48,
    min_market_cap: int = 50000,
    min_liquidity: int = 25000,
    min_volume: int = 5000,
    track_metrics: bool = True
) -> Dict[str, Any]:
    """
    Run the complete token discovery pipeline
    
    Parameters:
    - discovery_limit: Maximum number of tokens to discover
    - max_age_hours: Maximum age of tokens in hours
    - min_market_cap: Minimum market cap in USD
    - min_liquidity: Minimum liquidity in USD
    - min_volume: Minimum 24h volume in USD
    - track_metrics: Whether to track pipeline metrics
    
    Returns:
    - Pipeline results including metrics
    """
    # Reset metrics if tracking
    if track_metrics:
        reset_metrics()
    
    logger.info("Starting complete pipeline")
    start_time = time.time()
    
    # Step 1: Token Discovery
    logger.info("STEP 1: Token Discovery")
    discovered_tokens = await discover_tokens(limit=discovery_limit, max_age_hours=max_age_hours)
    logger.info(f"Discovered {len(discovered_tokens)} tokens")
    
    if track_metrics:
        pipeline_metrics["tokens_discovered"] = len(discovered_tokens)
    
    # Step 2: Token Filtering
    logger.info("STEP 2: Token Filtering")
    filtered_tokens = filter_tokens(
        discovered_tokens,
        min_market_cap=min_market_cap,
        min_liquidity=min_liquidity,
        min_volume=min_volume
    )
    logger.info(f"Filtered to {len(filtered_tokens)} tokens meeting criteria")
    
    if track_metrics:
        pipeline_metrics["tokens_filtered"] = len(filtered_tokens)
    
    # Step 3: Security Verification
    logger.info("STEP 3: Security Verification")
    secure_tokens = await verify_token_security(filtered_tokens)
    logger.info(f"Found {len(secure_tokens)} tokens passing security checks")
    
    if track_metrics:
        pipeline_metrics["tokens_security_passed"] = len(secure_tokens)
    
    # Step 4: Social Verification
    logger.info("STEP 4: Social Verification")
    validated_tokens = await verify_social_signals(secure_tokens)
    logger.info(f"Found {len(validated_tokens)} tokens with positive social signals")
    
    if track_metrics:
        pipeline_metrics["tokens_social_verified"] = len(validated_tokens)
    
    # Step 5: Signal Generation
    logger.info("STEP 5: Signal Generation")
    signals = generate_signals(validated_tokens)
    logger.info(f"Generated {len(signals)} trading signals")
    
    if track_metrics:
        pipeline_metrics["signals_generated"] = len(signals)
    
    # Log pipeline metrics
    elapsed_time = time.time() - start_time
    logger.info(f"Pipeline completed in {elapsed_time:.2f} seconds")
    
    if track_metrics:
        logger.info("Pipeline metrics:")
        for key, value in pipeline_metrics.items():
            logger.info(f"- {key}: {value}")
    
    # Return results including metrics
    results = {
        "tokens": validated_tokens,
        "signals": signals,
        "elapsed_time": elapsed_time
    }
    
    if track_metrics:
        results.update(pipeline_metrics)
    
    return results

def reset_metrics():
    """Reset pipeline metrics"""
    for key in pipeline_metrics:
        pipeline_metrics[key] = 0

async def discover_tokens(limit: int = 100, max_age_hours: int = 48) -> List[Dict]:
    """
    Discover tokens from multiple sources
    
    Parameters:
    - limit: Maximum number of tokens to discover
    - max_age_hours: Maximum age of tokens in hours
    
    Returns:
    - List of discovered tokens
    """
    try:
        # Skip BirdEye for now and directly use DexScreener due to ongoing API permission issues
        logger.info("Using DexScreener for token discovery (skipping BirdEye)")
        pipeline_metrics["api_fallbacks_used"] += 1
        
        # Import DexScreener discovery
        from enhanced_dexscreener_discovery import discover_tokens as dexscreener_discover_tokens
        
        # Get tokens from DexScreener
        tokens = await dexscreener_discover_tokens(max_tokens=limit, max_age_hours=max_age_hours)
        
        if tokens:
            logger.info(f"DexScreener discovery found {len(tokens)} tokens")
            return tokens
        
        # If DexScreener failed, return empty list
        logger.error("DexScreener discovery failed")
        pipeline_metrics["api_errors"] += 1
        return []
        
    except Exception as e:
        logger.error(f"Error in token discovery: {e}", exc_info=True)
        pipeline_metrics["api_errors"] += 1
        return []

def filter_tokens(
    tokens: List[Dict],
    min_market_cap: int = 50000,
    min_liquidity: int = 25000,
    min_volume: int = 5000
) -> List[Dict]:
    """
    Filter tokens based on market metrics
    
    Parameters:
    - tokens: List of tokens to filter
    - min_market_cap: Minimum market cap in USD
    - min_liquidity: Minimum liquidity in USD
    - min_volume: Minimum 24h volume in USD
    
    Returns:
    - Filtered list of tokens
    """
    filtered = []
    
    for token in tokens:
        # Extract metrics with fallbacks for missing data
        market_cap = token.get("market_cap", 0)
        liquidity = token.get("liquidity", 0)
        volume_24h = token.get("volume_24h", 0)
        
        # Apply filters
        if market_cap >= min_market_cap and liquidity >= min_liquidity and volume_24h >= min_volume:
            # Token passes all filters
            filtered.append(token)
            
    return filtered

async def verify_token_security(tokens: List[Dict]) -> List[Dict]:
    """
    Verify token security
    
    Parameters:
    - tokens: List of tokens to verify
    
    Returns:
    - List of tokens that pass security checks
    """
    # For now, we're implementing a simplified security check since we can't access BirdEye API
    logger.info("Using simplified security verification (skipping BirdEye)")
    secure_tokens = []
    
    for token in tokens:
        # Get token address
        token_address = token.get("address")
        if not token_address:
            continue
        
        try:
            # Perform basic checks based on available data
            market_cap = token.get("market_cap", 0)
            liquidity = token.get("liquidity", 0)
            volume_24h = token.get("volume_24h", 0)
            age_hours = token.get("age_hours", 0)
            
            # Calculate risk level
            risk_level = 3  # Default medium risk
            
            # Lower risk for tokens with higher market cap, liquidity, and older age
            if market_cap > 500000 and liquidity > 100000 and age_hours > 24:
                risk_level = 2  # Lower risk
            
            # Higher risk for very new tokens with low liquidity
            if age_hours < 6 and liquidity < 50000:
                risk_level = 4  # Higher risk
            
            # Generate security result
            security_result = {
                "risk_level": risk_level,
                "passed": risk_level <= 3,  # Pass tokens with risk level 3 or lower
                "liquidity_check": liquidity >= 25000,
                "market_cap_check": market_cap >= 50000,
                "age_check": age_hours <= 48,
                "rejection_reason": "High risk token" if risk_level > 3 else None
            }
            
            # Add security data to token
            token["security"] = security_result
            
            # Add to secure tokens if it passed
            if security_result["passed"]:
                secure_tokens.append(token)
            else:
                logger.info(f"Token failed security: {token.get('symbol')} ({token_address})")
                logger.info(f"Reason: {security_result.get('rejection_reason', 'Unknown')}")
                
        except Exception as e:
            logger.error(f"Error in security verification for {token_address}: {e}")
            pipeline_metrics["api_errors"] += 1
            
    return secure_tokens

async def verify_social_signals(tokens: List[Dict]) -> List[Dict]:
    """
    Verify social signals for tokens
    
    Parameters:
    - tokens: List of tokens to verify
    
    Returns:
    - List of tokens with positive social signals
    """
    validated_tokens = []
    
    for token in tokens:
        # Get token data
        token_symbol = token.get("symbol", "")
        token_name = token.get("name", "")
        
        try:
            # Import enhanced TweetScout client
            from enhanced_tweetscout import EnhancedTweetScoutClient
            
            # Create social analysis
            async with EnhancedTweetScoutClient() as client:
                # Check social mentions using both symbol and name
                social_data = await client.search_social_mentions(
                    token_symbol=token_symbol,
                    token_name=token_name,
                    days=2  # Check last 2 days of social activity
                )
                
                # Get trending data using symbol
                trending_data = await client.get_trending_analysis(token_symbol=token_symbol)
                
                # Add social data to token
                token["social"] = {
                    "mentions": social_data,
                    "trending": trending_data
                }
                
                # Determine if token has positive social signals
                has_positive_signals = (
                    social_data 
                    and not social_data.get("error") 
                    and social_data.get("total_mentions", 0) > 5
                ) or (
                    trending_data 
                    and not trending_data.get("error") 
                    and trending_data.get("is_trending", False)
                )
                
                if has_positive_signals:
                    # Token has positive social signals
                    validated_tokens.append(token)
                else:
                    logger.info(f"Token failed social verification: {token_symbol}")
                    
        except Exception as e:
            logger.error(f"Error in social verification for {token_symbol}: {e}")
            pipeline_metrics["api_errors"] += 1
            
    return validated_tokens

def generate_signals(tokens: List[Dict]) -> List[Dict]:
    """
    Generate trading signals for tokens
    
    Parameters:
    - tokens: List of tokens to generate signals for
    
    Returns:
    - List of trading signals
    """
    signals = []
    
    for token in tokens:
        # Extract token data
        token_address = token.get("address", "")
        token_symbol = token.get("symbol", "")
        token_name = token.get("name", "")
        
        # Calculate confidence score based on available metrics
        market_cap = token.get("market_cap", 0)
        liquidity = token.get("liquidity", 0)
        volume_24h = token.get("volume_24h", 0)
        
        # Extract social data if available
        social_data = token.get("social", {})
        mentions_data = social_data.get("mentions", {})
        trending_data = social_data.get("trending", {})
        
        # Calculate simple confidence score
        confidence_score = 0
        
        # Market metrics contribute up to 50 points
        if market_cap > 500000:
            confidence_score += 20
        elif market_cap > 100000:
            confidence_score += 10
            
        if liquidity > 100000:
            confidence_score += 15
        elif liquidity > 50000:
            confidence_score += 10
            
        if volume_24h > 50000:
            confidence_score += 15
        elif volume_24h > 10000:
            confidence_score += 10
            
        # Social metrics contribute up to 40 points
        mentions_count = mentions_data.get("total_mentions", 0)
        if mentions_count > 20:
            confidence_score += 20
        elif mentions_count > 10:
            confidence_score += 10
            
        is_trending = trending_data.get("is_trending", False)
        if is_trending:
            confidence_score += 20
            
        # Security metrics contribute up to 10 points
        security_data = token.get("security", {})
        if security_data.get("risk_level", 5) <= 2:
            confidence_score += 10
        elif security_data.get("risk_level", 5) <= 3:
            confidence_score += 5
            
        # Generate signal if confidence score is high enough
        if confidence_score >= 70:  # 70% confidence threshold
            signal = {
                "token_address": token_address,
                "token_symbol": token_symbol,
                "token_name": token_name,
                "signal_type": "BUY",
                "confidence_score": confidence_score,
                "price": token.get("price", 0),
                "market_cap": market_cap,
                "liquidity": liquidity,
                "volume_24h": volume_24h,
                "timestamp": datetime.now().isoformat(),
                "risk_level": security_data.get("risk_level", 3),
                "take_profit_target": token.get("price", 0) * 2.0,  # 100% gain
                "stop_loss": token.get("price", 0) * 0.8,  # 20% loss
                "social_metrics": {
                    "mentions": mentions_count,
                    "is_trending": is_trending,
                    "trend_score": trending_data.get("trend_score", 0)
                }
            }
            
            signals.append(signal)
            
    return signals

if __name__ == "__main__":
    # Test the pipeline
    logger.info("Testing complete pipeline")
    results = asyncio.run(run_complete_pipeline(discovery_limit=10))
    logger.info(f"Pipeline test completed with {len(results.get('signals', []))} signals generated")