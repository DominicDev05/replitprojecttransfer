#!/usr/bin/env python3
"""
Token Prioritizer

This module prioritizes tokens for verification based on various criteria.
It ensures we don't overwhelm our verification systems with too many tokens.
"""

import os
import time
import json
import logging
import random
from typing import List, Dict, Any, Optional, Set

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    filename="token_prioritizer.log"
)
logger = logging.getLogger("token_prioritizer")

# Constants
MAX_TOKENS_PER_BATCH = 10  # Maximum number of tokens to process in one batch
MEMECOIN_INDICATORS = [
    "pepe", "doge", "shib", "cat", "dog", "moon", "ai", "elon", "based", 
    "meme", "wojak", "chad", "inu", "coin", "sol", "solana", "trump", "biden"
]

class TokenPrioritizer:
    """
    Prioritizes tokens for verification based on relevance for memecoins.
    """
    
    def __init__(self):
        """Initialize the token prioritizer."""
        self.known_verified_tokens = set()
        self.known_scam_tokens = set()
        self.token_scores = {}
        
        # Load previously processed tokens
        self._load_previous_tokens()
    
    def _load_previous_tokens(self):
        """Load previously processed tokens."""
        try:
            # Load verified tokens
            verified_file = os.path.join("data", "verified_tokens.json")
            if os.path.exists(verified_file):
                with open(verified_file, "r") as f:
                    data = json.load(f)
                    if isinstance(data, dict) and "tokens" in data:
                        for token in data.get("tokens", []):
                            addr = token.get("address")
                            if addr:
                                self.known_verified_tokens.add(addr)
            
            # Load scam tokens
            scam_file = os.path.join("data", "scam_tokens.json")
            if os.path.exists(scam_file):
                with open(scam_file, "r") as f:
                    data = json.load(f)
                    if isinstance(data, dict) and "tokens" in data:
                        for token in data.get("tokens", []):
                            addr = token.get("address")
                            if addr:
                                self.known_scam_tokens.add(addr)
            
            logger.info(f"Loaded {len(self.known_verified_tokens)} verified tokens and {len(self.known_scam_tokens)} scam tokens")
        except Exception as e:
            logger.error(f"Error loading previous tokens: {e}")
    
    def _calculate_token_score(self, token: Dict[str, Any]) -> float:
        """
        Calculate a relevance score for a token.
        Higher score means higher priority for verification.
        
        Args:
            token: Token dictionary
            
        Returns:
            Relevance score (0-100)
        """
        score = 0.0
        
        # Check token name and symbol
        name = token.get("name", "").lower()
        symbol = token.get("symbol", "").lower()
        
        # Base score for token with known data
        if name and symbol:
            score += 10.0
        
        # Check for memecoin indicators in name or symbol
        for indicator in MEMECOIN_INDICATORS:
            if indicator in name or indicator in symbol:
                score += 20.0
                break
        
        # Lowercase symbols are usually more legitimate
        if symbol.islower():
            score += 5.0
        
        # All caps symbols are common for memecoins
        if symbol.isupper():
            score += 15.0
        
        # Very short symbols might be more valuable
        if len(symbol) <= 4:
            score += 10.0
        
        # Very long names might be less legitimate
        if len(name) > 30:
            score -= 10.0
        
        # Check for existence of logo
        if token.get("logoURI"):
            score += 15.0
        
        # Add a small random factor (0-5) to break ties
        score += random.uniform(0, 5)
        
        # Ensure score is between 0 and 100
        return max(0, min(100, score))
    
    def prioritize_tokens(self, tokens: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Prioritize tokens for verification.
        
        Args:
            tokens: List of token dictionaries
            
        Returns:
            Prioritized list of tokens (limited to MAX_TOKENS_PER_BATCH)
        """
        # Skip tokens that have already been processed
        filtered_tokens = []
        for token in tokens:
            addr = token.get("address")
            if not addr:
                continue
            
            if addr in self.known_verified_tokens or addr in self.known_scam_tokens:
                continue
            
            filtered_tokens.append(token)
        
        # Calculate scores for all tokens
        for token in filtered_tokens:
            addr = token.get("address")
            self.token_scores[addr] = self._calculate_token_score(token)
        
        # Sort tokens by score (highest first)
        prioritized_tokens = sorted(
            filtered_tokens,
            key=lambda t: self.token_scores.get(t.get("address"), 0),
            reverse=True
        )
        
        # Limit to maximum batch size
        limited_tokens = prioritized_tokens[:MAX_TOKENS_PER_BATCH]
        
        logger.info(f"Prioritized {len(limited_tokens)}/{len(tokens)} tokens for verification")
        
        # Log some of the prioritized tokens
        for i, token in enumerate(limited_tokens[:5]):
            addr = token.get("address")
            name = token.get("name", "")
            symbol = token.get("symbol", "")
            score = self.token_scores.get(addr, 0)
            logger.info(f"  {i+1}. {name} ({symbol}) - Score: {score:.1f}")
        
        return limited_tokens
    
    def update_processed_token(self, token_address: str, is_verified: bool):
        """
        Update a token as processed.
        
        Args:
            token_address: Token address
            is_verified: Whether the token passed verification
        """
        if is_verified:
            self.known_verified_tokens.add(token_address)
        else:
            self.known_scam_tokens.add(token_address)
    
    def get_token_score(self, token_address: str) -> float:
        """
        Get the score for a token.
        
        Args:
            token_address: Token address
            
        Returns:
            Token score (0-100)
        """
        return self.token_scores.get(token_address, 0.0)

# Singleton instance
prioritizer = TokenPrioritizer()