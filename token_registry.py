#!/usr/bin/env python3
"""
Token Registry Module

This module maintains a registry of processed tokens to prevent duplicate processing
and provides efficient lookup capabilities for token metadata.

Key features:
1. Persistent token storage
2. Efficient token lookup by address
3. Token metadata caching
4. Processing history tracking
5. Duplicate prevention
"""

import os
import time
import json
import logging
from datetime import datetime
from typing import Dict, List, Any, Set, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("token_registry")

# Constants
DATA_DIR = "data"
REGISTRY_FILE = os.path.join(DATA_DIR, "token_registry.json")

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)

class TokenRegistry:
    """
    Maintains a registry of processed tokens.
    
    Features:
    - Persistent token storage
    - Efficient token lookup
    - Processing history tracking
    - Duplicate prevention
    """
    
    def __init__(self):
        """Initialize the token registry"""
        self.tokens = {}
        self.load_registry()
        logger.info(f"Token registry initialized with {len(self.tokens)} tokens")
    
    def load_registry(self):
        """Load token registry from file"""
        try:
            if os.path.exists(REGISTRY_FILE):
                with open(REGISTRY_FILE, "r") as f:
                    self.tokens = json.load(f)
                logger.info(f"Loaded token registry from {REGISTRY_FILE}")
            else:
                self.tokens = {}
        except Exception as e:
            logger.error(f"Error loading token registry: {e}")
            self.tokens = {}
    
    def save_registry(self):
        """Save token registry to file"""
        try:
            # Create a backup of the existing registry file
            if os.path.exists(REGISTRY_FILE):
                backup_file = f"{REGISTRY_FILE}.bak"
                try:
                    with open(REGISTRY_FILE, "r") as src, open(backup_file, "w") as dst:
                        dst.write(src.read())
                except Exception as e:
                    logger.error(f"Error creating registry backup: {e}")
            
            # Save the updated registry
            with open(REGISTRY_FILE, "w") as f:
                json.dump(self.tokens, f, indent=2)
            logger.info(f"Saved token registry to {REGISTRY_FILE}")
        except Exception as e:
            logger.error(f"Error saving token registry: {e}")
    
    def is_token_registered(self, token_address: str) -> bool:
        """
        Check if a token is already registered.
        
        Args:
            token_address: Token address to check
            
        Returns:
            True if registered, False otherwise
        """
        return token_address in self.tokens
    
    def register_token(self, token: Dict[str, Any]):
        """
        Register a new token or update an existing one.
        
        Args:
            token: Token dictionary
        """
        token_address = token.get("address")
        if not token_address:
            logger.error(f"Cannot register token without address: {token}")
            return
        
        current_time = int(time.time())
        
        if token_address in self.tokens:
            # Update existing token
            existing_token = self.tokens[token_address]
            
            # Keep processing history
            processing_history = existing_token.get("processing_history", [])
            
            # Add new processing event
            processing_event = {
                "timestamp": current_time,
                "action": "update"
            }
            processing_history.append(processing_event)
            
            # Update token data
            existing_token.update(token)
            
            # Restore processing history
            existing_token["processing_history"] = processing_history
            existing_token["last_updated"] = current_time
            
            logger.info(f"Updated token {token.get('symbol')} ({token_address})")
        else:
            # Add new token
            token_data = token.copy()
            
            # Add processing metadata
            token_data["first_registered"] = current_time
            token_data["last_updated"] = current_time
            token_data["processing_history"] = [
                {
                    "timestamp": current_time,
                    "action": "register"
                }
            ]
            
            self.tokens[token_address] = token_data
            logger.info(f"Registered new token {token.get('symbol')} ({token_address})")
        
        # Save registry after each update
        # (could be optimized with periodic saving for high-volume updates)
        self.save_registry()
    
    def get_token(self, token_address: str) -> Optional[Dict[str, Any]]:
        """
        Get token data by address.
        
        Args:
            token_address: Token address
            
        Returns:
            Token dictionary or None if not found
        """
        return self.tokens.get(token_address)
    
    def mark_token_processed(self, token_address: str, process_name: str, result: str):
        """
        Mark a token as processed by a specific process.
        
        Args:
            token_address: Token address
            process_name: Name of the process (e.g., 'security_verification')
            result: Result of the process (e.g., 'passed', 'rejected')
        """
        if token_address not in self.tokens:
            logger.warning(f"Cannot mark unregistered token as processed: {token_address}")
            return
        
        token_data = self.tokens[token_address]
        processing_history = token_data.get("processing_history", [])
        
        # Add processing event
        processing_event = {
            "timestamp": int(time.time()),
            "action": "process",
            "process": process_name,
            "result": result
        }
        processing_history.append(processing_event)
        
        # Update token data
        token_data["processing_history"] = processing_history
        token_data["last_updated"] = int(time.time())
        token_data[f"{process_name}_result"] = result
        
        # Save registry
        self.save_registry()
    
    def get_tokens_by_criteria(self, criteria: Dict[str, Any]) -> List[Dict[str, Any]]:
        """
        Get tokens that match specified criteria.
        
        Args:
            criteria: Dictionary of criteria to match
            
        Returns:
            List of matching token dictionaries
        """
        result = []
        
        for token_address, token_data in self.tokens.items():
            match = True
            
            for key, value in criteria.items():
                if key in token_data:
                    if token_data[key] != value:
                        match = False
                        break
                else:
                    match = False
                    break
            
            if match:
                result.append(token_data)
        
        return result
    
    def get_tokens_with_signals(self) -> List[Dict[str, Any]]:
        """
        Get tokens that have received trading signals.
        
        Returns:
            List of token dictionaries
        """
        result = []
        
        for token_address, token_data in self.tokens.items():
            has_buy_signal = False
            has_sell_signal = False
            has_take_profit_signal = False
            
            # Check processing history for signals
            for event in token_data.get("processing_history", []):
                if event.get("action") == "process" and event.get("process") == "signal_generation":
                    signal_result = event.get("result", "")
                    if "buy" in signal_result:
                        has_buy_signal = True
                    elif "sell" in signal_result:
                        has_sell_signal = True
                    elif "take_profit" in signal_result:
                        has_take_profit_signal = True
            
            # Include token if it has any signal
            if has_buy_signal or has_sell_signal or has_take_profit_signal:
                token_with_signals = token_data.copy()
                token_with_signals["has_buy_signal"] = has_buy_signal
                token_with_signals["has_sell_signal"] = has_sell_signal
                token_with_signals["has_take_profit_signal"] = has_take_profit_signal
                result.append(token_with_signals)
        
        return result
    
    def update_token_price(self, token_address: str, price: float):
        """
        Update token price.
        
        Args:
            token_address: Token address
            price: Current token price
        """
        if token_address not in self.tokens:
            logger.warning(f"Cannot update price for unregistered token: {token_address}")
            return
        
        token_data = self.tokens[token_address]
        
        # Store price history
        price_history = token_data.get("price_history", [])
        price_update = {
            "timestamp": int(time.time()),
            "price": price
        }
        price_history.append(price_update)
        
        # Keep only last 24 price points to limit storage
        if len(price_history) > 24:
            price_history = price_history[-24:]
        
        # Update token data
        token_data["price"] = price
        token_data["price_history"] = price_history
        token_data["last_updated"] = int(time.time())
        
        # Calculate price change if we have history
        if len(price_history) > 1:
            old_price = price_history[0]["price"]
            if old_price > 0:
                price_change = ((price - old_price) / old_price) * 100
                token_data["price_change"] = price_change
        
        # Save registry
        self.save_registry()
    
    def clean_registry(self, max_age_days: int = 30):
        """
        Clean the registry by removing old tokens.
        
        Args:
            max_age_days: Maximum age of tokens to keep (in days)
        """
        current_time = int(time.time())
        max_age_seconds = max_age_days * 24 * 60 * 60
        cutoff_time = current_time - max_age_seconds
        
        tokens_to_remove = []
        
        for token_address, token_data in self.tokens.items():
            last_updated = token_data.get("last_updated", 0)
            if last_updated < cutoff_time:
                tokens_to_remove.append(token_address)
        
        # Remove old tokens
        for token_address in tokens_to_remove:
            del self.tokens[token_address]
        
        if tokens_to_remove:
            logger.info(f"Cleaned registry: removed {len(tokens_to_remove)} old tokens")
            self.save_registry()

# Test function
def test_registry():
    """Test the token registry"""
    # Create registry
    registry = TokenRegistry()
    
    # Test token
    test_token = {
        "address": "test_token_address",
        "name": "Test Token",
        "symbol": "TEST",
        "price": 0.01,
        "liquidity": 100000,
        "volume_24h": 50000,
        "market_cap": 1000000
    }
    
    # Register token
    registry.register_token(test_token)
    
    # Verify token is registered
    assert registry.is_token_registered("test_token_address")
    
    # Get token
    token = registry.get_token("test_token_address")
    assert token is not None
    assert token["symbol"] == "TEST"
    
    # Mark token as processed
    registry.mark_token_processed("test_token_address", "security_verification", "passed")
    
    # Update token price
    registry.update_token_price("test_token_address", 0.02)
    
    # Get updated token
    updated_token = registry.get_token("test_token_address")
    assert updated_token["price"] == 0.02
    
    # Clean registry
    registry.clean_registry()
    
    print("Token registry tests passed")

if __name__ == "__main__":
    test_registry()