"""
DexScreener Address Helper

This module helps fix issues with token address lookups in DexScreener
by providing alternative formats and fallback mechanisms.

Key features:
1. Address format normalization for DexScreener API
2. Alternative lookup strategies when direct lookups fail
3. Address mapping cache to avoid repeated failures
4. Self-healing for common address format issues
"""

import os
import json
import logging
import time
from typing import Dict, List, Any, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("dexscreener_address_helper.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("dexscreener_address_helper")

# Constants
ADDRESS_MAPPING_FILE = "data/dexscreener_address_mapping.json"
CACHE_TTL = 86400  # 24 hours

# Ensure directory exists
os.makedirs(os.path.dirname(ADDRESS_MAPPING_FILE), exist_ok=True)


class DexScreenerAddressHelper:
    """
    Helper class for DexScreener address lookups.
    """
    
    def __init__(self):
        """Initialize the address helper"""
        self.address_mapping = self._load_address_mapping()
        
    def _load_address_mapping(self) -> Dict[str, Dict[str, Any]]:
        """Load address mapping from file"""
        try:
            if os.path.exists(ADDRESS_MAPPING_FILE):
                with open(ADDRESS_MAPPING_FILE, "r") as f:
                    mapping = json.load(f)
                logger.info(f"Loaded {len(mapping)} address mappings from {ADDRESS_MAPPING_FILE}")
                return mapping
            else:
                return {}
        except Exception as e:
            logger.error(f"Error loading address mapping: {e}")
            return {}
            
    def _save_address_mapping(self) -> None:
        """Save address mapping to file"""
        try:
            with open(ADDRESS_MAPPING_FILE, "w") as f:
                json.dump(self.address_mapping, f, indent=2)
            logger.info(f"Saved {len(self.address_mapping)} address mappings to {ADDRESS_MAPPING_FILE}")
        except Exception as e:
            logger.error(f"Error saving address mapping: {e}")
            
    def get_alternative_address_formats(self, address: str) -> List[str]:
        """
        Generate alternative address formats to try with DexScreener API.
        
        Args:
            address: Token address
            
        Returns:
            List of alternative address formats to try
        """
        alternatives = []
        
        # Original address
        alternatives.append(address)
        
        # Lowercase version
        alternatives.append(address.lower())
        
        # Remove "0x" prefix if present
        if address.startswith("0x"):
            alternatives.append(address[2:])
        
        # Add "0x" prefix if not present
        if not address.startswith("0x"):
            alternatives.append(f"0x{address}")
            
        # Try without "pump" suffix if present
        if address.lower().endswith("pump"):
            clean_address = address[:-4]
            alternatives.append(clean_address)
            
        return list(set(alternatives))  # Remove duplicates
        
    def add_address_mapping(self, original_address: str, working_term: str) -> None:
        """
        Add an address mapping when direct lookup fails but term search succeeds.
        
        Args:
            original_address: Original token address
            working_term: Term that successfully found the token
        """
        self.address_mapping[original_address] = {
            "term": working_term,
            "timestamp": time.time()
        }
        self._save_address_mapping()
        logger.info(f"Added address mapping: {original_address} -> term: '{working_term}'")
        
    def get_term_for_address(self, address: str) -> Optional[str]:
        """
        Get a known working search term for a given address.
        
        Args:
            address: Token address
            
        Returns:
            Working search term or None if not found
        """
        if address in self.address_mapping:
            mapping = self.address_mapping[address]
            # Check if mapping is expired
            if time.time() - mapping["timestamp"] < CACHE_TTL:
                return mapping["term"]
                
        return None