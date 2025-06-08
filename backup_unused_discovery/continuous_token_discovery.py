"""
Continuous Token Discovery

This module implements a continuous token discovery system that
generates new keywords every 5 minutes and uses them to discover tokens.
"""

import os
import json
import time
import asyncio
import logging
from typing import Dict, List, Any, Optional, Set

from trending_keyword_generator import get_trending_keywords, generate_new_keywords

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("continuous_discovery.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("continuous_discovery")

# Create data directories
os.makedirs("data/continuous_discovery", exist_ok=True)

class ContinuousDiscovery:
    """
    Implements continuous token discovery using trending keywords.
    """
    
    def __init__(self):
        """Initialize the continuous discovery system"""
        # File paths
        self.discovered_tokens_file = "data/continuous_discovery/discovered_tokens.json"
        
        # State
        self.discovered_tokens = {}
        self.discovery_stats = {
            "total_discovered": 0,
            "last_hour": 0,
            "keywords_used": [],
            "last_run": 0
        }
        
        # Filter criteria - extremely relaxed to catch more tokens
        self.filter_criteria = {
            "market_cap": {
                "min": 10000,   # Very low minimum market cap ($10K)
                "max": 15000000  # $15M unchanged
            },
            "volume": {
                "min_5min": 100,  # Very low minimum 5-minute volume ($100)
            },
            "age": {
                "max_hours": 120  # Increased maximum age (5 days)
            }
        }
        
        # Load state
        self._load_state()
        
        logger.info("Continuous discovery initialized")
    
    def _load_state(self):
        """Load discovered tokens from file"""
        try:
            if os.path.exists(self.discovered_tokens_file):
                with open(self.discovered_tokens_file, "r") as f:
                    data = json.load(f)
                    
                    self.discovered_tokens = data.get("tokens", {})
                    self.discovery_stats = data.get("stats", self.discovery_stats)
                    
                logger.info(f"Loaded {len(self.discovered_tokens)} discovered tokens")
        except Exception as e:
            logger.error(f"Error loading state: {e}")
    
    def _save_state(self):
        """Save discovered tokens to file"""
        try:
            data = {
                "tokens": self.discovered_tokens,
                "stats": self.discovery_stats
            }
            
            with open(self.discovered_tokens_file, "w") as f:
                json.dump(data, f, indent=2)
                
            logger.info(f"Saved {len(self.discovered_tokens)} discovered tokens")
        except Exception as e:
            logger.error(f"Error saving state: {e}")
    
    def _save_discovered_tokens(self, tokens: List[Dict[str, Any]]):
        """
        Save newly discovered tokens for pipeline consumption.
        
        Args:
            tokens: List of token dictionaries
        """
        try:
            timestamp = {"timestamp": {"$date": {"$numberLong": str(int(time.time() * 1000))}}}
            
            # Tag tokens with discovery source and priority
            for token in tokens:
                token["source"] = "continuous_discovery"
                token["high_priority"] = True  # Mark as high priority for processing
            
            # Output path for pipeline consumption
            output_path = "data/continuous_discovery/new_tokens.json"
            
            # Add timestamp
            data = {"tokens": tokens, "metadata": timestamp}
            
            with open(output_path, "w") as f:
                json.dump(data, f, indent=2)
                
            logger.info(f"Saved {len(tokens)} tokens to {output_path} for pipeline consumption")
            
        except Exception as e:
            logger.error(f"Error saving discovered tokens: {e}")
    
    def track_token(self, token: Dict[str, Any]) -> bool:
        """
        Track a token.
        
        Args:
            token: Token data
            
        Returns:
            True if token is newly discovered, False if already tracked
        """
        address = token.get("address")
        
        if not address:
            logger.warning("Token missing address, cannot track")
            return False
            
        is_new = address not in self.discovered_tokens
        
        if is_new:
            # Add to discovered tokens
            self.discovered_tokens[address] = {
                "token": token,
                "discovery_time": time.time()
            }
            
            # Update stats
            self.discovery_stats["total_discovered"] += 1
            
            # Save state
            self._save_state()
            
        return is_new
    
    def _filter_token(self, token: Dict[str, Any]) -> bool:
        """
        Filter token based on criteria.
        
        Args:
            token: Token data
            
        Returns:
            True if token passes filter, False otherwise
        """
        try:
            # Extract token data
            market_cap = float(token.get("market_cap", 0))
            volume_5m = float(token.get("_parsed_volume_5m", 0))
            age_hours = float(token.get("age_hours", 0))
            
            # Apply filters
            if market_cap < self.filter_criteria["market_cap"]["min"]:
                return False
                
            if market_cap > self.filter_criteria["market_cap"]["max"]:
                return False
                
            if volume_5m < self.filter_criteria["volume"]["min_5min"]:
                return False
                
            if age_hours > self.filter_criteria["age"]["max_hours"]:
                return False
                
            return True
            
        except Exception as e:
            logger.error(f"Error filtering token: {e}")
            return False
    
    async def discover_tokens_with_keyword(self, keyword: str) -> List[Dict[str, Any]]:
        """
        Discover tokens with a specific keyword.
        
        Args:
            keyword: Keyword to use for discovery
            
        Returns:
            List of discovered tokens
        """
        from optimized_dex_discovery import OptimizedDexDiscovery
        
        logger.info(f"Discovering tokens with keyword: '{keyword}'")
        
        # Initialize DexScreener client
        dex_discovery = OptimizedDexDiscovery()
        
        try:
            await dex_discovery.ensure_session()
            
            # Find tokens with keyword
            tokens = await dex_discovery.find_new_tokens(
                max_age_hours=self.filter_criteria["age"]["max_hours"],
                keywords=[keyword]
            )
            
            logger.info(f"Found {len(tokens)} tokens with keyword '{keyword}'")
            
            return tokens
            
        except Exception as e:
            logger.error(f"Error discovering tokens with keyword '{keyword}': {e}")
            return []
            
        finally:
            # Close session
            await dex_discovery.close()
    
    async def run_discovery_cycle(self) -> List[Dict[str, Any]]:
        """
        Run a discovery cycle using fresh keywords.
        
        Returns:
            List of newly discovered tokens
        """
        # Get trending keywords
        keywords = get_trending_keywords(10)  # Use 10 fresh keywords per cycle
        
        # Update stats
        self.discovery_stats["keywords_used"] = keywords
        self.discovery_stats["last_run"] = time.time()
        
        # Track all newly discovered tokens
        all_discovered = []
        newly_discovered = []
        
        # Loop through keywords
        for keyword in keywords:
            # Discover tokens with keyword
            tokens = await self.discover_tokens_with_keyword(keyword)
            
            # Filter tokens
            filtered_tokens = [t for t in tokens if self._filter_token(t)]
            
            logger.info(f"Found {len(filtered_tokens)} tokens matching criteria with keyword '{keyword}'")
            
            # Track tokens
            for token in filtered_tokens:
                all_discovered.append(token)
                
                # Track token
                is_new = self.track_token(token)
                
                if is_new:
                    newly_discovered.append(token)
                    logger.info(f"Discovered new token: {token.get('symbol')} ({token.get('name')})")
        
        # Update last hour stats
        one_hour_ago = time.time() - 3600
        self.discovery_stats["last_hour"] = len([
            t for t in self.discovered_tokens.values()
            if t["discovery_time"] >= one_hour_ago
        ])
        
        # Save state
        self._save_state()
        
        # Save newly discovered tokens for pipeline consumption
        if newly_discovered:
            self._save_discovered_tokens(newly_discovered)
        
        return newly_discovered
    
    def get_discovery_stats(self) -> Dict[str, Any]:
        """
        Get discovery statistics.
        
        Returns:
            Dictionary with statistics
        """
        # Update last hour stats
        one_hour_ago = time.time() - 3600
        last_hour = len([
            t for t in self.discovered_tokens.values()
            if t["discovery_time"] >= one_hour_ago
        ])
        
        # Last day stats
        one_day_ago = time.time() - 86400
        last_day = len([
            t for t in self.discovered_tokens.values()
            if t["discovery_time"] >= one_day_ago
        ])
        
        return {
            "total_discovered": self.discovery_stats["total_discovered"],
            "last_hour": last_hour,
            "last_day": last_day,
            "keywords_used": self.discovery_stats["keywords_used"],
            "last_run": self.discovery_stats["last_run"],
            "filter_criteria": self.filter_criteria
        }

# Global instance
continuous_discovery = ContinuousDiscovery()

async def run_discovery() -> List[Dict[str, Any]]:
    """
    Run a discovery cycle.
    
    Returns:
        List of newly discovered tokens
    """
    return await continuous_discovery.run_discovery_cycle()

def get_stats() -> Dict[str, Any]:
    """
    Get discovery statistics.
    
    Returns:
        Dictionary with statistics
    """
    return continuous_discovery.get_discovery_stats()

async def discovery_daemon():
    """Run continuous discovery daemon"""
    logger.info("Starting continuous discovery daemon")
    
    # Generate initial keywords
    generate_new_keywords(50)
    
    try:
        while True:
            # Run a discovery cycle
            new_tokens = await run_discovery()
            
            stats = get_stats()
            logger.info(f"Discovery stats: total={stats['total_discovered']}, last_hour={stats['last_hour']}, last_day={stats['last_day']}")
            
            # Sleep for a bit before the next cycle (30 seconds)
            # We're running more frequently than keyword generation to ensure we use
            # all available keywords
            await asyncio.sleep(30)
            
    except asyncio.CancelledError:
        logger.info("Continuous discovery daemon cancelled")
    except Exception as e:
        logger.error(f"Error in continuous discovery daemon: {e}")

async def run_daemon():
    """Run the continuous discovery daemon"""
    # Start daemon
    task = asyncio.create_task(discovery_daemon())
    
    try:
        # Run indefinitely
        await asyncio.sleep(float("inf"))
    except asyncio.CancelledError:
        # Cancel daemon
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

async def test_discovery():
    """Test the continuous discovery system"""
    try:
        # Run a discovery cycle
        print("Running discovery cycle...")
        new_tokens = await run_discovery()
        
        print(f"Discovered {len(new_tokens)} new tokens")
        
        for i, token in enumerate(new_tokens[:5]):
            print(f"\nToken {i+1}:")
            print(f"  Symbol: {token.get('symbol')}")
            print(f"  Name: {token.get('name')}")
            print(f"  Address: {token.get('address')}")
            print(f"  Market Cap: ${token.get('market_cap'):,.2f}")
            print(f"  Volume (5m): ${token.get('_parsed_volume_5m'):,.2f}")
            print(f"  Age: {token.get('age_hours'):,.1f} hours")
            
        # Get stats
        print("\nDiscovery stats:")
        stats = get_stats()
        for key, value in stats.items():
            if key == "keywords_used":
                print(f"  Keywords: {', '.join(value)}")
            elif key == "filter_criteria":
                print(f"  Filter criteria:")
                for k, v in value.items():
                    print(f"    {k}: {v}")
            elif key == "last_run":
                if value > 0:
                    from datetime import datetime
                    print(f"  Last run: {datetime.fromtimestamp(value).strftime('%Y-%m-%d %H:%M:%S')}")
                else:
                    print(f"  Last run: Never")
            else:
                print(f"  {key}: {value}")
                
    except Exception as e:
        print(f"Error in test: {e}")

if __name__ == "__main__":
    # Run the test
    asyncio.run(test_discovery())