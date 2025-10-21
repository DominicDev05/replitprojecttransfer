#!/usr/bin/env python3
"""
Flexible Token Filter

This module provides a more flexible token filtering system that allows
for dynamic adjustment of filter criteria based on token availability.
"""

import os
import sys
import json
import time
import logging
from datetime import datetime
from typing import Dict, List, Any, Optional, Set, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/flexible_filter.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)

class FlexibleTokenFilter:
    """
    Flexible token filter that dynamically adjusts criteria based on token availability
    """
    
    def __init__(self):
        """Initialize the flexible token filter"""
        # Default filter parameters
        self.filter_params = {
            "discovery": {
                "age_hours_max": 168,  # 7 days
                "price_usd_min": 0.0000001,
                "market_cap_usd_min": 10000,  # $10k
                "market_cap_usd_max": 10000000  # $10M
            },
            "filter_base": {
                "age_hours_max": 96,  # 4 days
                "price_usd_min": 0.0000001,
                "market_cap_usd_min": 25000,  # $25k
                "market_cap_usd_max": 10000000,  # $10M
                "liquidity_usd_min": 10000,  # $10k
                "volume_24h_usd_min": 50000  # $50k
            },
            "filter_strict": {
                "age_hours_max": 48,  # 2 days
                "price_usd_min": 0.0000001,
                "market_cap_usd_min": 100000,  # $100k (raised based on user performance data)
                "market_cap_usd_max": 10000000,  # $10M
                "liquidity_usd_min": 50000,  # $50k
                "liquidity_usd_max": 300000,  # $300k
                "volume_24h_usd_min": 500000  # $500k
            }
        }
        
        # Adaptive parameters - these will be adjusted based on results
        self.adaptive_params = self.filter_params.copy()
        
        # Filter stats
        self.stats = {
            "timestamp": time.time(),
            "total_tokens": 0,
            "discovery_filter": {
                "total": 0,
                "passed": 0
            },
            "base_filter": {
                "total": 0,
                "passed": 0
            },
            "strict_filter": {
                "total": 0,
                "passed": 0
            },
            "final_results": {
                "total": 0
            },
            "adaptation": {
                "applied": False,
                "reason": None
            }
        }
    
    def filter_discovery(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Apply discovery filter criteria (most inclusive)
        
        Args:
            tokens: List of tokens to filter
            
        Returns:
            Filtered tokens
        """
        self.stats["total_tokens"] = len(tokens)
        self.stats["discovery_filter"]["total"] = len(tokens)
        
        filtered = []
        params = self.adaptive_params["discovery"]
        
        for token in tokens:
            # Basic validation
            if "token_address" not in token or not token["token_address"]:
                continue
            
            # Filter criteria
            if token.get("price_usd", 0) < params["price_usd_min"]:
                continue
                
            market_cap = token.get("market_cap_usd", 0)
            if market_cap < params["market_cap_usd_min"] or market_cap > params["market_cap_usd_max"]:
                continue
            
            age_hours = token.get("age_hours", 999)
            if age_hours > params["age_hours_max"]:
                continue
            
            # Add filter result to token
            token["filter_level"] = "discovery"
            
            # Add to filtered list
            filtered.append(token)
        
        self.stats["discovery_filter"]["passed"] = len(filtered)
        
        logger.info(f"Discovery filter: {len(filtered)}/{len(tokens)} tokens passed")
        return filtered
    
    def filter_base(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Apply base filter criteria (moderately strict)
        
        Args:
            tokens: List of tokens to filter
            
        Returns:
            Filtered tokens
        """
        self.stats["base_filter"]["total"] = len(tokens)
        
        filtered = []
        params = self.adaptive_params["filter_base"]
        
        for token in tokens:
            # Filter criteria
            if token.get("price_usd", 0) < params["price_usd_min"]:
                continue
                
            market_cap = token.get("market_cap_usd", 0)
            if market_cap < params["market_cap_usd_min"] or market_cap > params["market_cap_usd_max"]:
                continue
            
            liquidity = token.get("liquidity_usd", 0)
            if liquidity < params["liquidity_usd_min"]:
                continue
            
            volume_24h = token.get("volume_24h_usd", 0)
            if volume_24h < params["volume_24h_usd_min"]:
                continue
            
            age_hours = token.get("age_hours", 999)
            if age_hours > params["age_hours_max"]:
                continue
            
            # Add filter result to token
            token["filter_level"] = "base"
            
            # Add to filtered list
            filtered.append(token)
        
        self.stats["base_filter"]["passed"] = len(filtered)
        
        logger.info(f"Base filter: {len(filtered)}/{len(tokens)} tokens passed")
        return filtered
    
    def filter_strict(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Apply strict filter criteria (most restrictive)
        
        Args:
            tokens: List of tokens to filter
            
        Returns:
            Filtered tokens
        """
        self.stats["strict_filter"]["total"] = len(tokens)
        
        filtered = []
        params = self.adaptive_params["filter_strict"]
        
        for token in tokens:
            # Filter criteria
            if token.get("price_usd", 0) < params["price_usd_min"]:
                continue
                
            market_cap = token.get("market_cap_usd", 0)
            if market_cap < params["market_cap_usd_min"] or market_cap > params["market_cap_usd_max"]:
                continue
            
            liquidity = token.get("liquidity_usd", 0)
            if liquidity < params["liquidity_usd_min"] or liquidity > params["liquidity_usd_max"]:
                continue
            
            volume_24h = token.get("volume_24h_usd", 0)
            if volume_24h < params["volume_24h_usd_min"]:
                continue
            
            age_hours = token.get("age_hours", 999)
            if age_hours > params["age_hours_max"]:
                continue
            
            # Add filter result to token
            token["filter_level"] = "strict"
            
            # Add to filtered list
            filtered.append(token)
        
        self.stats["strict_filter"]["passed"] = len(filtered)
        
        logger.info(f"Strict filter: {len(filtered)}/{len(tokens)} tokens passed")
        return filtered
    
    def adapt_filter_params(self, tokens: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Adaptively adjust filter parameters based on available tokens
        
        Args:
            tokens: All discovered tokens
            
        Returns:
            Adjusted filter parameters
        """
        # If we have enough tokens, don't adapt
        strict_filtered = self.filter_strict(tokens)
        
        if len(strict_filtered) >= 5:
            logger.info(f"No adaptation needed, found {len(strict_filtered)} tokens with strict criteria")
            return self.adaptive_params
        
        logger.info(f"Not enough tokens passed strict filter ({len(strict_filtered)}), adapting parameters")
        
        # Clone original parameters
        adapted = self.filter_params.copy()
        
        # Analyze token distribution
        token_stats = self.analyze_token_distribution(tokens)
        
        # Based on token stats, adapt the parameters
        # Start with less restrictive changes and increase if needed
        adaptations_applied = []
        
        # Strategy 1: Increase age limit if most tokens are older
        if token_stats["median_age_hours"] > adapted["filter_strict"]["age_hours_max"]:
            adapted["filter_strict"]["age_hours_max"] = min(96, token_stats["median_age_hours"] * 1.5)
            adaptations_applied.append(f"Increased age limit to {adapted['filter_strict']['age_hours_max']:.1f} hours")
        
        # Strategy 2: Adjust liquidity limits based on available tokens
        if token_stats["median_liquidity"] < adapted["filter_strict"]["liquidity_usd_min"]:
            adapted["filter_strict"]["liquidity_usd_min"] = max(10000, token_stats["median_liquidity"] * 0.5)
            adaptations_applied.append(f"Decreased min liquidity to ${adapted['filter_strict']['liquidity_usd_min']:.0f}")
        
        # Strategy 3: Lower volume requirements if needed
        if token_stats["median_volume_24h"] < adapted["filter_strict"]["volume_24h_usd_min"]:
            adapted["filter_strict"]["volume_24h_usd_min"] = max(50000, token_stats["median_volume_24h"] * 0.75)
            adaptations_applied.append(f"Decreased min 24h volume to ${adapted['filter_strict']['volume_24h_usd_min']:.0f}")
        
        # Apply adaptive parameters
        self.adaptive_params = adapted
        
        # Update stats
        self.stats["adaptation"]["applied"] = True
        self.stats["adaptation"]["reason"] = "Not enough tokens passed strict filter"
        self.stats["adaptation"]["changes"] = adaptations_applied
        
        logger.info(f"Adapted filter parameters: {', '.join(adaptations_applied)}")
        
        # Test adapted parameters
        strict_filtered_adapted = self.filter_strict(tokens)
        logger.info(f"After adaptation: {len(strict_filtered_adapted)} tokens pass strict filter")
        
        return self.adaptive_params
    
    def analyze_token_distribution(self, tokens: List[Dict[str, Any]]) -> Dict[str, float]:
        """
        Analyze token distribution to inform adaptation
        
        Args:
            tokens: List of tokens to analyze
            
        Returns:
            Statistics about token distribution
        """
        if not tokens:
            return {
                "median_age_hours": 999,
                "median_market_cap": 0,
                "median_liquidity": 0,
                "median_volume_24h": 0
            }
        
        # Extract values
        age_hours = sorted([token.get("age_hours", 999) for token in tokens])
        market_caps = sorted([token.get("market_cap_usd", 0) for token in tokens])
        liquidity = sorted([token.get("liquidity_usd", 0) for token in tokens])
        volume_24h = sorted([token.get("volume_24h_usd", 0) for token in tokens])
        
        # Calculate medians
        def median(values):
            n = len(values)
            if n == 0:
                return 0
            middle = n // 2
            if n % 2 == 0:
                return (values[middle - 1] + values[middle]) / 2
            else:
                return values[middle]
        
        return {
            "median_age_hours": median(age_hours),
            "median_market_cap": median(market_caps),
            "median_liquidity": median(liquidity),
            "median_volume_24h": median(volume_24h)
        }
    
    def apply_filters(self, tokens: List[Dict[str, Any]], adapt: bool = True) -> Dict[str, Any]:
        """
        Apply all filter levels and return the results
        
        Args:
            tokens: List of tokens to filter
            adapt: Whether to adapt filter parameters based on results
            
        Returns:
            Dictionary containing filtering results
        """
        # Apply discovery filter first
        discovery_filtered = self.filter_discovery(tokens)
        
        # Adapt parameters if needed and enabled
        if adapt:
            self.adapt_filter_params(discovery_filtered)
        
        # Apply base filter to discovery filtered tokens
        base_filtered = self.filter_base(discovery_filtered)
        
        # Apply strict filter to base filtered tokens
        strict_filtered = self.filter_strict(base_filtered)
        
        # Return results
        results = {
            "original_tokens": tokens,
            "discovery_filtered": discovery_filtered,
            "base_filtered": base_filtered,
            "strict_filtered": strict_filtered,
            "stats": self.stats
        }
        
        self.stats["final_results"]["total"] = len(strict_filtered)
        
        return results
    
    def filter_tokens(self, 
                      tokens: List[Dict[str, Any]], 
                      output_file: str = None,
                      adapt: bool = True) -> Dict[str, List[Dict[str, Any]]]:
        """
        Filter tokens with all levels and save results
        
        Args:
            tokens: List of tokens to filter
            output_file: Path to save filtered results (optional)
            adapt: Whether to adapt filter parameters
            
        Returns:
            Dictionary containing filtered tokens at different levels
        """
        # Apply filters
        results = self.apply_filters(tokens, adapt)
        
        # Save results if output file specified
        if output_file:
            with open(output_file, "w") as f:
                json.dump({
                    "timestamp": time.time(),
                    "discovery_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "stats": self.stats,
                    "filter_params": self.adaptive_params,
                    "tokens": {
                        "discovery": [t for t in results["discovery_filtered"]],
                        "base": [t for t in results["base_filtered"]],
                        "strict": [t for t in results["strict_filtered"]]
                    }
                }, f, indent=2)
            
            logger.info(f"Saved filter results to {output_file}")
        
        return {
            "discovery": results["discovery_filtered"],
            "base": results["base_filtered"],
            "strict": results["strict_filtered"]
        }

def test_filter():
    """Test the flexible token filter"""
    # Load sample tokens from file if available
    sample_tokens = []
    
    if os.path.exists("data/optimized_discovered_tokens.json"):
        try:
            with open("data/optimized_discovered_tokens.json", "r") as f:
                data = json.load(f)
                if "tokens" in data:
                    sample_tokens = data["tokens"]
                    print(f"Loaded {len(sample_tokens)} tokens from file")
        except Exception as e:
            print(f"Error loading tokens: {str(e)}")
    
    # If no tokens loaded, create some sample tokens
    if not sample_tokens:
        # Create sample tokens with different properties
        sample_tokens = [
            {
                "token_address": "token1",
                "name": "Token 1",
                "symbol": "TKN1",
                "price_usd": 0.0001,
                "market_cap_usd": 1000000,
                "liquidity_usd": 200000,
                "volume_24h_usd": 800000,
                "age_hours": 24
            },
            {
                "token_address": "token2",
                "name": "Token 2",
                "symbol": "TKN2",
                "price_usd": 0.0005,
                "market_cap_usd": 500000,
                "liquidity_usd": 100000,
                "volume_24h_usd": 300000,
                "age_hours": 36
            },
            {
                "token_address": "token3",
                "name": "Token 3",
                "symbol": "TKN3",
                "price_usd": 0.0002,
                "market_cap_usd": 2000000,
                "liquidity_usd": 400000,
                "volume_24h_usd": 1200000,
                "age_hours": 72
            },
            {
                "token_address": "token4",
                "name": "Token 4",
                "symbol": "TKN4",
                "price_usd": 0.00001,
                "market_cap_usd": 100000,
                "liquidity_usd": 20000,
                "volume_24h_usd": 50000,
                "age_hours": 12
            },
            {
                "token_address": "token5",
                "name": "Token 5",
                "symbol": "TKN5",
                "price_usd": 0.001,
                "market_cap_usd": 5000000,
                "liquidity_usd": 80000,
                "volume_24h_usd": 600000,
                "age_hours": 40
            }
        ]
    
    # Create filter
    flexible_filter = FlexibleTokenFilter()
    
    # Apply filters without adaptation
    print("\nFiltering without adaptation:")
    results_no_adapt = flexible_filter.filter_tokens(sample_tokens, adapt=False)
    
    print(f"Discovery filter: {len(results_no_adapt['discovery'])} tokens")
    print(f"Base filter: {len(results_no_adapt['base'])} tokens")
    print(f"Strict filter: {len(results_no_adapt['strict'])} tokens")
    
    # Create a new filter for adaptation
    flexible_filter_adapt = FlexibleTokenFilter()
    
    # Apply filters with adaptation
    print("\nFiltering with adaptation:")
    results_adapt = flexible_filter_adapt.filter_tokens(
        sample_tokens, 
        output_file="data/flexible_filter_results.json",
        adapt=True
    )
    
    print(f"Discovery filter: {len(results_adapt['discovery'])} tokens")
    print(f"Base filter: {len(results_adapt['base'])} tokens")
    print(f"Strict filter: {len(results_adapt['strict'])} tokens")
    
    # Print adaptation changes if applied
    if flexible_filter_adapt.stats["adaptation"]["applied"]:
        print("\nAdaptation applied:")
        for change in flexible_filter_adapt.stats["adaptation"]["changes"]:
            print(f"- {change}")

if __name__ == "__main__":
    test_filter()