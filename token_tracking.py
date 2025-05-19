"""
Token Tracking System

This module tracks tokens that have already been processed by the pipeline
to prevent duplicate processing.
"""

import os
import json
import time
import logging
from typing import Dict, List, Any, Set

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("token_tracking")

# Directory for token tracking
TRACKING_DIR = "data/token_tracking"
os.makedirs(TRACKING_DIR, exist_ok=True)

# File paths
PROCESSED_TOKENS_FILE = os.path.join(TRACKING_DIR, "processed_tokens.json")
EARLY_TOKENS_FILE = os.path.join(TRACKING_DIR, "early_stage_tokens.json")
NORMAL_TOKENS_FILE = os.path.join(TRACKING_DIR, "normal_tokens.json")

class TokenTracker:
    """Token tracking system for preventing duplicate processing."""
    
    def __init__(self):
        """Initialize the token tracker."""
        self.processed_tokens = self._load_processed_tokens()
        self.early_tokens = self._load_early_tokens()
        self.normal_tokens = self._load_normal_tokens()
        
    def is_token_processed(self, token_address: str) -> bool:
        """
        Check if a token has already been processed.
        
        Args:
            token_address: Token address to check
            
        Returns:
            True if token has been processed, False otherwise
        """
        return token_address in self.processed_tokens
    
    def remove_token_from_processed(self, token_address: str) -> None:
        """
        Remove a token from the processed list.
        Used for testing purposes.
        
        Args:
            token_address: Token address to remove
        """
        if token_address in self.processed_tokens:
            self.processed_tokens.remove(token_address)
            logger.info(f"Removed {token_address} from processed tokens")
            self._save_processed_tokens()
            
        if token_address in self.early_tokens:
            self.early_tokens.remove(token_address)
            logger.info(f"Removed {token_address} from early stage tokens")
            self._save_early_tokens()
            
        if token_address in self.normal_tokens:
            self.normal_tokens.remove(token_address)
            logger.info(f"Removed {token_address} from normal tokens")
            self._save_normal_tokens()
        
    def _load_processed_tokens(self) -> Set[str]:
        """
        Load processed token addresses from file.
        
        Returns:
            Set of processed token addresses
        """
        try:
            if os.path.exists(PROCESSED_TOKENS_FILE):
                with open(PROCESSED_TOKENS_FILE, 'r') as f:
                    data = json.load(f)
                    
                # Convert to set for faster lookups
                return set(data.get("addresses", []))
            else:
                return set()
        except Exception as e:
            logger.error(f"Error loading processed tokens: {e}")
            return set()
            
    def _load_early_tokens(self) -> Dict[str, Dict]:
        """
        Load early stage tokens from file.
        
        Returns:
            Dictionary of early tokens by address
        """
        try:
            if os.path.exists(EARLY_TOKENS_FILE):
                with open(EARLY_TOKENS_FILE, 'r') as f:
                    return json.load(f)
            else:
                return {}
        except Exception as e:
            logger.error(f"Error loading early tokens: {e}")
            return {}
            
    def _load_normal_tokens(self) -> Dict[str, Dict]:
        """
        Load normal tokens from file.
        
        Returns:
            Dictionary of normal tokens by address
        """
        try:
            if os.path.exists(NORMAL_TOKENS_FILE):
                with open(NORMAL_TOKENS_FILE, 'r') as f:
                    return json.load(f)
            else:
                return {}
        except Exception as e:
            logger.error(f"Error loading normal tokens: {e}")
            return {}
            
    def _save_processed_tokens(self) -> None:
        """Save processed token addresses to file."""
        try:
            data = {
                "addresses": list(self.processed_tokens),
                "count": len(self.processed_tokens),
                "last_updated": time.time()
            }
            
            with open(PROCESSED_TOKENS_FILE, 'w') as f:
                json.dump(data, f, indent=2)
                
            logger.info(f"Saved {len(self.processed_tokens)} processed token addresses")
        except Exception as e:
            logger.error(f"Error saving processed tokens: {e}")
            
    def _save_early_tokens(self) -> None:
        """Save early stage tokens to file."""
        try:
            with open(EARLY_TOKENS_FILE, 'w') as f:
                json.dump(self.early_tokens, f, indent=2)
                
            logger.info(f"Saved {len(self.early_tokens)} early stage tokens")
        except Exception as e:
            logger.error(f"Error saving early tokens: {e}")
            
    def _save_normal_tokens(self) -> None:
        """Save normal tokens to file."""
        try:
            with open(NORMAL_TOKENS_FILE, 'w') as f:
                json.dump(self.normal_tokens, f, indent=2)
                
            logger.info(f"Saved {len(self.normal_tokens)} normal tokens")
        except Exception as e:
            logger.error(f"Error saving normal tokens: {e}")
            
    def is_processed(self, token_address: str) -> bool:
        """
        Check if token has already been processed.
        
        Args:
            token_address: Token address to check
            
        Returns:
            True if already processed, False otherwise
        """
        return token_address in self.processed_tokens
        
    def mark_as_processed(self, token_address: str) -> None:
        """
        Mark token as processed.
        
        Args:
            token_address: Token address to mark
        """
        if token_address not in self.processed_tokens:
            self.processed_tokens.add(token_address)
            self._save_processed_tokens()
            
    def add_early_token(self, token: Dict) -> None:
        """
        Add token to early stage tokens.
        
        Args:
            token: Token data
        """
        token_address = token.get("address")
        
        if not token_address:
            logger.warning("Attempted to add token without address")
            return
            
        # Mark as processed
        self.mark_as_processed(token_address)
        
        # Add to early tokens
        self.early_tokens[token_address] = {
            "token": token,
            "added_at": time.time(),
            "market_cap": token.get("market_cap"),
            "volume_5m": token.get("_parsed_volume_5m"),
            "age_hours": token.get("age_hours")
        }
        
        self._save_early_tokens()
        logger.info(f"Added {token.get('symbol')} to early stage tokens")
        
    def add_normal_token(self, token: Dict) -> None:
        """
        Add token to normal tokens.
        
        Args:
            token: Token data
        """
        token_address = token.get("address")
        
        if not token_address:
            logger.warning("Attempted to add token without address")
            return
            
        # Mark as processed
        self.mark_as_processed(token_address)
        
        # Add to normal tokens
        self.normal_tokens[token_address] = {
            "token": token,
            "added_at": time.time(),
            "market_cap": token.get("market_cap"),
            "volume_5m": token.get("_parsed_volume_5m"),
            "age_hours": token.get("age_hours")
        }
        
        self._save_normal_tokens()
        logger.info(f"Added {token.get('symbol')} to normal tokens")
        
    def filter_new_tokens(self, tokens: List[Dict]) -> List[Dict]:
        """
        Filter tokens to only include ones that haven't been processed yet.
        
        Args:
            tokens: List of tokens to filter
            
        Returns:
            List of unprocessed tokens
        """
        new_tokens = []
        
        for token in tokens:
            token_address = token.get("address")
            
            if token_address and not self.is_processed(token_address):
                new_tokens.append(token)
                
        logger.info(f"Filtered {len(tokens)} tokens to {len(new_tokens)} new tokens")
        
        return new_tokens
        
    def get_token_counts(self) -> Dict[str, int]:
        """
        Get counts of tracked tokens.
        
        Returns:
            Dictionary with token counts
        """
        return {
            "processed": len(self.processed_tokens),
            "early_stage": len(self.early_tokens),
            "normal": len(self.normal_tokens)
        }

# Global instance for easy access
tracker = TokenTracker()

def filter_new_tokens(tokens: List[Dict]) -> List[Dict]:
    """
    Filter tokens to only include ones that haven't been processed yet.
    
    Args:
        tokens: List of tokens to filter
        
    Returns:
        List of unprocessed tokens
    """
    return tracker.filter_new_tokens(tokens)
    
def mark_as_processed(token_address: str) -> None:
    """
    Mark token as processed.
    
    Args:
        token_address: Token address to mark
    """
    tracker.mark_as_processed(token_address)
    
def add_early_token(token: Dict) -> None:
    """
    Add token to early stage tokens.
    
    Args:
        token: Token data
    """
    tracker.add_early_token(token)
    
def add_normal_token(token: Dict) -> None:
    """
    Add token to normal tokens.
    
    Args:
        token: Token data
    """
    tracker.add_normal_token(token)
    
def is_processed(token_address: str) -> bool:
    """
    Check if token has already been processed.
    
    Args:
        token_address: Token address to check
        
    Returns:
        True if already processed, False otherwise
    """
    return tracker.is_processed(token_address)
    
def get_token_counts() -> Dict[str, int]:
    """
    Get counts of tracked tokens.
    
    Returns:
        Dictionary with token counts
    """
    return tracker.get_token_counts()