#!/usr/bin/env python3
"""
Self-Healing API Integration

This module integrates the adaptive API clients with the main pipeline,
providing a self-healing system that can automatically detect and adapt to
API changes, ensuring 24/7 operational stability.

Key features:
1. API client registry with automatic fallback
2. Endpoint discovery and monitoring
3. Automatic failover between different APIs
4. Health monitoring and statistics collection
5. A web-based dashboard for monitoring API health
"""

import os
import json
import time
import logging
import asyncio
from typing import Dict, List, Any, Optional, Set

# Import API clients
from adaptive_birdeye_client import birdeye_client
from adaptive_jupiter_client import jupiter_client
from adaptive_dexscreener_client import dexscreener_client
from adaptive_solscan_client import solscan_client
from api_endpoint_discovery import api_discovery

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    filename="api_integration.log"
)
logger = logging.getLogger("api_integration")

# Constants
STATS_FILE = "data/api_stats.json"
CHECK_INTERVAL = 300  # 5 minutes

# Ensure data directory exists
os.makedirs(os.path.dirname(STATS_FILE), exist_ok=True)

class SelfHealingApiIntegration:
    """
    Integrates adaptive API clients with the main pipeline, providing self-healing
    capabilities and automatic failover between different APIs.
    """
    
    def __init__(self):
        """Initialize the self-healing API integration"""
        self.running = False
        self.tasks = []
        self.clients = {
            "birdeye": birdeye_client,
            "jupiter": jupiter_client,
            "dexscreener": dexscreener_client,
            "solscan": solscan_client
        }
        self.stats = {
            "last_update": 0,
            "clients": {}
        }
        self.discovery_started = False
        
        # Load stats
        self._load_stats()
    
    def _load_stats(self) -> None:
        """Load stats from file"""
        try:
            if os.path.exists(STATS_FILE):
                with open(STATS_FILE, "r") as f:
                    self.stats = json.load(f)
                logger.info(f"Loaded API stats from {STATS_FILE}")
        except Exception as e:
            logger.error(f"Error loading API stats: {e}")
    
    def _save_stats(self) -> None:
        """Save stats to file"""
        try:
            self.stats["last_update"] = time.time()
            
            with open(STATS_FILE, "w") as f:
                json.dump(self.stats, f, indent=2)
            logger.info(f"Saved API stats to {STATS_FILE}")
        except Exception as e:
            logger.error(f"Error saving API stats: {e}")
    
    async def ensure_initialization(self) -> None:
        """Ensure API clients are initialized"""
        # Start API discovery if not already started
        if not self.discovery_started:
            await api_discovery.start()
            self.discovery_started = True
            logger.info("API discovery started")
        
        # Initialize all clients
        for name, client in self.clients.items():
            await client.ensure_session()
    
    async def close(self) -> None:
        """Close all clients"""
        for name, client in self.clients.items():
            await client.close()
        
        # Stop API discovery
        if self.discovery_started:
            await api_discovery.stop()
            self.discovery_started = False
    
    async def get_token_price(self, token_address: str) -> Optional[float]:
        """
        Get token price using the best available API.
        
        Args:
            token_address: Token address
            
        Returns:
            Token price or None on failure
        """
        await self.ensure_initialization()
        
        # Try to get price from each client in order of reliability
        price = None
        
        # Try BirdEye first
        price = await birdeye_client.get_token_price(token_address)
        if price is not None:
            return price
        
        # Try Jupiter next
        price = await jupiter_client.get_token_price(token_address)
        if price is not None:
            return price
        
        # Try DexScreener as a last resort
        # DexScreener doesn't have a direct token price endpoint,
        # but we can search for the token and extract the price
        search_results = await dexscreener_client.search_tokens(token_address)
        if search_results and len(search_results) > 0:
            for result in search_results:
                if result.get("address") == token_address and result.get("price") is not None:
                    price = result.get("price")
                    break
        
        return price
    
    async def find_new_tokens(self, max_age_hours: int = 48, keywords: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """
        Find new tokens using the best available APIs.
        
        Args:
            max_age_hours: Maximum age of tokens in hours
            keywords: Optional list of keywords to filter tokens
            
        Returns:
            List of new tokens
        """
        await self.ensure_initialization()
        
        all_tokens = []
        seen_addresses = set()
        
        # Try all available clients in parallel for maximum discovery
        tasks = [
            birdeye_client.find_new_tokens(max_age_hours, keywords),
            jupiter_client.find_new_tokens(max_age_hours, keywords),
            dexscreener_client.find_new_tokens(max_age_hours, keywords)
        ]
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Process results
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                logger.error(f"Error from client {i}: {result}")
                continue
                
            # Add tokens to the combined list, avoiding duplicates
            for token in result:
                token_address = token.get("address")
                if token_address and token_address not in seen_addresses:
                    all_tokens.append(token)
                    seen_addresses.add(token_address)
        
        # Sort by newest first if we have timestamp data
        all_tokens_with_ts = []
        for token in all_tokens:
            # Check if token has timestamp data
            if "timestamp" in token:
                all_tokens_with_ts.append((token.get("timestamp", 0), token))
            else:
                # Assign a default timestamp that puts it in the middle
                all_tokens_with_ts.append((int(time.time() * 1000) - (max_age_hours * 3600 * 1000 / 2), token))
        
        # Sort by timestamp, newest first
        all_tokens_with_ts.sort(reverse=True, key=lambda x: x[0])
        
        # Extract sorted tokens
        sorted_tokens = [token for _, token in all_tokens_with_ts]
        
        return sorted_tokens
    
    async def _health_check_task(self) -> None:
        """Periodic task to check API health"""
        while self.running:
            try:
                await self.ensure_initialization()
                
                # Check each client
                for name, client in self.clients.items():
                    if name not in self.stats["clients"]:
                        self.stats["clients"][name] = {
                            "success_count": 0,
                            "failure_count": 0,
                            "last_success": 0,
                            "last_failure": 0,
                            "endpoints": {}
                        }
                    
                    # Test token price endpoint
                    token_address = "So11111111111111111111111111111111111111112"  # SOL
                    start_time = time.time()
                    price = await client.get_token_price(token_address)
                    
                    # Update stats
                    if price is not None:
                        self.stats["clients"][name]["success_count"] += 1
                        self.stats["clients"][name]["last_success"] = time.time()
                        
                        if "token_price" not in self.stats["clients"][name]["endpoints"]:
                            self.stats["clients"][name]["endpoints"]["token_price"] = {
                                "success_count": 0,
                                "failure_count": 0,
                                "last_success": 0,
                                "last_failure": 0,
                                "response_times": []
                            }
                        
                        # Update endpoint stats
                        endpoint_stats = self.stats["clients"][name]["endpoints"]["token_price"]
                        endpoint_stats["success_count"] += 1
                        endpoint_stats["last_success"] = time.time()
                        endpoint_stats["response_times"].append(time.time() - start_time)
                        
                        # Keep only the last 10 response times
                        if len(endpoint_stats["response_times"]) > 10:
                            endpoint_stats["response_times"] = endpoint_stats["response_times"][-10:]
                    else:
                        self.stats["clients"][name]["failure_count"] += 1
                        self.stats["clients"][name]["last_failure"] = time.time()
                        
                        if "token_price" not in self.stats["clients"][name]["endpoints"]:
                            self.stats["clients"][name]["endpoints"]["token_price"] = {
                                "success_count": 0,
                                "failure_count": 0,
                                "last_success": 0,
                                "last_failure": 0,
                                "response_times": []
                            }
                        
                        # Update endpoint stats
                        endpoint_stats = self.stats["clients"][name]["endpoints"]["token_price"]
                        endpoint_stats["failure_count"] += 1
                        endpoint_stats["last_failure"] = time.time()
                
                # Save stats
                self._save_stats()
                
                # Wait for next check
                await asyncio.sleep(CHECK_INTERVAL)
            
            except Exception as e:
                logger.error(f"Error in health check task: {e}")
                await asyncio.sleep(60)  # Wait a bit before retrying
    
    async def start(self) -> None:
        """Start the self-healing API integration"""
        if self.running:
            return
        
        self.running = True
        
        # Start API discovery
        await self.ensure_initialization()
        
        # Start health check task
        self.tasks = [
            asyncio.create_task(self._health_check_task())
        ]
        
        logger.info("Self-healing API integration started")
    
    async def stop(self) -> None:
        """Stop the self-healing API integration"""
        if not self.running:
            return
        
        self.running = False
        
        # Cancel tasks
        for task in self.tasks:
            task.cancel()
        
        self.tasks = []
        
        # Close all clients
        await self.close()
        
        logger.info("Self-healing API integration stopped")

# Create singleton instance
api_integration = SelfHealingApiIntegration()

async def test_integration():
    """Test the self-healing API integration"""
    print("Testing Self-Healing API Integration...")
    
    # Start integration
    await api_integration.start()
    
    try:
        # Wait for initialization
        await asyncio.sleep(5)
        
        # Get token price
        print("\nTesting token price lookup...")
        token_address = "So11111111111111111111111111111111111111112"  # SOL
        price = await api_integration.get_token_price(token_address)
        print(f"  SOL price: ${price if price is not None else 'Not available'}")
        
        # Find new tokens
        print("\nFinding new tokens...")
        new_tokens = await api_integration.find_new_tokens(48)
        print(f"  Found {len(new_tokens)} new tokens")
        for i, token in enumerate(new_tokens[:5]):  # Show first 5
            print(f"  {i+1}. {token['name']} ({token['symbol']}): ${token.get('price', 'N/A')}")
        
        # Print API stats
        print("\nAPI Stats:")
        for client_name, client_stats in api_integration.stats["clients"].items():
            print(f"  {client_name}:")
            print(f"    Success: {client_stats['success_count']}")
            print(f"    Failure: {client_stats['failure_count']}")
            print(f"    Last success: {time.ctime(client_stats['last_success']) if client_stats['last_success'] else 'Never'}")
            print(f"    Last failure: {time.ctime(client_stats['last_failure']) if client_stats['last_failure'] else 'Never'}")
            
            print("    Endpoints:")
            for endpoint_name, endpoint_stats in client_stats.get("endpoints", {}).items():
                print(f"      {endpoint_name}:")
                print(f"        Success: {endpoint_stats['success_count']}")
                print(f"        Failure: {endpoint_stats['failure_count']}")
                print(f"        Last success: {time.ctime(endpoint_stats['last_success']) if endpoint_stats['last_success'] else 'Never'}")
                print(f"        Last failure: {time.ctime(endpoint_stats['last_failure']) if endpoint_stats['last_failure'] else 'Never'}")
                
                if endpoint_stats.get("response_times"):
                    avg_response_time = sum(endpoint_stats["response_times"]) / len(endpoint_stats["response_times"])
                    print(f"        Avg response time: {avg_response_time:.2f}s")
    
    finally:
        # Stop integration
        await api_integration.stop()

if __name__ == "__main__":
    asyncio.run(test_integration())