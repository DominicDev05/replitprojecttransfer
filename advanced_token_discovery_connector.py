"""
Advanced Token Discovery Connector

This module serves as the main connector between all enhanced token discovery systems
and the main pipeline.
"""

import os
import json
import logging
import asyncio
from typing import Dict, List, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("advanced_discovery.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("advanced_discovery")

# Create directories
os.makedirs("data/advanced_discovery", exist_ok=True)

class AdvancedDiscoveryConnector:
    """
    Connects all enhanced token discovery systems with the main pipeline.
    """
    
    def __init__(self):
        """Initialize the connector"""
        # Output file for pipeline consumption
        self.output_path = "data/advanced_discovery/discovered_tokens.json"
        
        # Discovery systems
        self.discovery_systems = []
        
        # Set default filter criteria with reduced thresholds to discover more tokens
        self.filter_criteria = {
            "market_cap": {
                "min": 20000,   # Reduced from $40K to $20K
                "max": 15000000  # $15M unchanged
            },
            "volume": {
                "min_5min": 500,  # Reduced from $2K to $500
            },
            "age": {
                "max_hours": 96  # Increased from 72 to 96 hours
            }
        }
        
        logger.info("Advanced discovery connector initialized")
    
    async def register_discovery_system(self, name: str, module_path: str):
        """
        Register a token discovery system.
        
        Args:
            name: System name
            module_path: Import path to module
        """
        try:
            # Import the module
            module = __import__(module_path, fromlist=["discover_tokens", "get_summary"])
            
            # Check if the module has required functions
            discover_func = getattr(module, "discover_tokens", None) or getattr(module, "discover_new_tokens", None)
            summary_func = getattr(module, "get_summary", None) or getattr(module, "get_discovery_summary", None) or getattr(module, "get_token_stats", None)
            
            if discover_func is None:
                logger.error(f"Module {module_path} does not have a discover_tokens function")
                return False
                
            # Add system to the list
            self.discovery_systems.append({
                "name": name,
                "module": module,
                "discover_func": discover_func,
                "summary_func": summary_func
            })
            
            logger.info(f"Registered discovery system: {name}")
            return True
            
        except Exception as e:
            logger.error(f"Error registering discovery system {name}: {e}")
            return False
    
    async def _save_discovered_tokens(self, tokens: List[Dict[str, Any]]):
        """
        Save discovered tokens to file for pipeline consumption.
        
        Args:
            tokens: List of token dictionaries
        """
        try:
            timestamp = {"timestamp": {"$date": {"$numberLong": str(int(asyncio.get_event_loop().time() * 1000))}}}
            
            # Tag tokens with discovery source and priority
            for token in tokens:
                token["source"] = "advanced_discovery"
                token["high_priority"] = True  # Mark as high priority for processing
            
            # Add timestamp
            data = {"tokens": tokens, "metadata": timestamp}
            
            with open(self.output_path, "w") as f:
                json.dump(data, f, indent=2)
                
            logger.info(f"Saved {len(tokens)} tokens to {self.output_path}")
            
        except Exception as e:
            logger.error(f"Error saving discovered tokens: {e}")
    
    def _filter_tokens(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Filter tokens based on criteria.
        
        Args:
            tokens: List of token dictionaries
            
        Returns:
            Filtered list of token dictionaries
        """
        filtered_tokens = []
        
        for token in tokens:
            try:
                # Extract token data
                market_cap = float(token.get("market_cap", 0))
                volume_5m = float(token.get("_parsed_volume_5m", 0))
                age_hours = float(token.get("age_hours", 0))
                
                # Apply filters
                if (market_cap >= self.filter_criteria["market_cap"]["min"] and 
                    market_cap <= self.filter_criteria["market_cap"]["max"] and
                    volume_5m >= self.filter_criteria["volume"]["min_5min"] and
                    age_hours <= self.filter_criteria["age"]["max_hours"]):
                    filtered_tokens.append(token)
                    
            except Exception as e:
                logger.error(f"Error filtering token: {e}")
                
        return filtered_tokens
    
    async def discover_tokens(self) -> List[Dict[str, Any]]:
        """
        Discover tokens using all registered systems.
        
        Returns:
            List of discovered tokens
        """
        all_tokens = []
        unique_addresses = set()
        system_counts = {}
        
        # Check if we have any registered systems
        if not self.discovery_systems:
            logger.warning("No discovery systems registered")
            
            # Try to register default systems
            try:
                await self.register_discovery_system("rate_limited", "rate_limited_discovery")
            except Exception as e:
                logger.error(f"Error registering default system: {e}")
            
            # Still no systems?
            if not self.discovery_systems:
                logger.error("No discovery systems available")
                return []
        
        # Run each discovery system
        for system in self.discovery_systems:
            try:
                logger.info(f"Running discovery system: {system['name']}")
                
                # Discover tokens
                discover_func = system["discover_func"]
                tokens = await discover_func()
                
                # Count tokens from this system
                system_counts[system["name"]] = len(tokens)
                
                # Add to overall list, filtering duplicates
                for token in tokens:
                    address = token.get("address")
                    
                    if address and address not in unique_addresses:
                        all_tokens.append(token)
                        unique_addresses.add(address)
                
                logger.info(f"Discovery system {system['name']} found {len(tokens)} tokens, {len(unique_addresses) - len(all_tokens) + len(tokens)} were unique")
                
            except Exception as e:
                logger.error(f"Error running discovery system {system['name']}: {e}")
        
        # Filter tokens
        filtered_tokens = self._filter_tokens(all_tokens)
        
        # Save for pipeline consumption
        if filtered_tokens:
            await self._save_discovered_tokens(filtered_tokens)
        
        logger.info(f"Discovery complete: found {len(all_tokens)} total tokens, {len(filtered_tokens)} after filtering")
        
        return filtered_tokens
    
    async def get_discovery_summary(self) -> Dict[str, Any]:
        """
        Get a summary of all discovery systems.
        
        Returns:
            Dictionary with discovery summary
        """
        summary = {
            "systems": {},
            "total_tokens": 0,
            "filter_criteria": self.filter_criteria
        }
        
        # Get summary for each system
        for system in self.discovery_systems:
            try:
                if system["summary_func"]:
                    system_summary = await system["summary_func"]()
                    summary["systems"][system["name"]] = system_summary
                    
            except Exception as e:
                logger.error(f"Error getting summary for system {system['name']}: {e}")
                summary["systems"][system["name"]] = {"error": str(e)}
        
        return summary

# Global instance
discovery_connector = AdvancedDiscoveryConnector()

async def register_discovery_system(name: str, module_path: str) -> bool:
    """
    Register a token discovery system.
    
    Args:
        name: System name
        module_path: Import path to module
        
    Returns:
        True if registration was successful
    """
    return await discovery_connector.register_discovery_system(name, module_path)

async def discover_tokens() -> List[Dict[str, Any]]:
    """
    Discover tokens using all registered systems.
    
    Returns:
        List of discovered tokens
    """
    return await discovery_connector.discover_tokens()

async def get_discovery_summary() -> Dict[str, Any]:
    """
    Get a summary of all discovery systems.
    
    Returns:
        Dictionary with discovery summary
    """
    return await discovery_connector.get_discovery_summary()

async def main():
    """Main entry point"""
    try:
        # Register discovery systems
        logger.info("Registering discovery systems...")
        
        # Register all available discovery systems
        systems = [
            ("rate_limited", "rate_limited_discovery"),
            ("better", "better_token_discovery")
        ]
        
        for name, module_path in systems:
            try:
                success = await register_discovery_system(name, module_path)
                if success:
                    logger.info(f"Successfully registered {name}")
                else:
                    logger.warning(f"Failed to register {name}")
            except Exception as e:
                logger.error(f"Error registering {name}: {e}")
        
        # Discover tokens
        logger.info("Starting token discovery...")
        tokens = await discover_tokens()
        
        print(f"Discovered {len(tokens)} tokens")
        
        # Print first few tokens
        for token in tokens[:5]:
            print(f"Token: {token.get('symbol')} ({token.get('name')})")
            print(f"  Address: {token.get('address')}")
            print(f"  Market Cap: ${token.get('market_cap', 0):,.2f}")
            print(f"  Volume 5m: ${token.get('_parsed_volume_5m', 0):,.2f}")
            print(f"  Age: {token.get('age_hours', 0):.1f} hours")
            print()
            
        # Get summary
        summary = await get_discovery_summary()
        print("\nDiscovery Summary:")
        for system_name, system_summary in summary["systems"].items():
            print(f"{system_name}: {system_summary.get('total_tracked', 0)} tokens tracked")
        
    except Exception as e:
        logger.error(f"Error in main: {e}")
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(main())