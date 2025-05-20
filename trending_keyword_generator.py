#!/usr/bin/env python3
"""
Trending Keyword Generator

This module generates trending search keywords for token discovery
by analyzing currently trending tokens and extracting meaningful patterns.
"""

import os
import re
import json
import time
import random
import logging
import asyncio
from typing import List, Dict, Any, Set, Optional
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("trending_keywords")

class TrendingKeywordGenerator:
    """
    Generates trending search keywords based on current trending tokens
    and market patterns.
    """
    
    def __init__(self, keywords_file: str = "data/trending_keywords.json", 
                 used_keywords_file: str = "data/used_keywords.json",
                 max_keywords: int = 2500):
        """
        Initialize the trending keyword generator.
        
        Args:
            keywords_file: File to store active keywords
            used_keywords_file: File to store already used keywords
            max_keywords: Maximum number of active keywords to maintain
        """
        self.keywords_file = keywords_file
        self.used_keywords_file = used_keywords_file
        self.max_keywords = max_keywords
        
        # Ensure data directory exists
        os.makedirs(os.path.dirname(keywords_file), exist_ok=True)
        
        # Initialize keyword collections
        self.active_keywords: List[str] = []
        self.used_keywords: Set[str] = set()
        self.blacklisted_keywords: Set[str] = set()
        
        # Load existing keywords
        self._load_keywords()
        
        # Last time keywords were updated
        self.last_update_time = 0
        self.update_interval = 40 * 60  # 40 minutes in seconds
    
    def _load_keywords(self) -> None:
        """Load keywords from files"""
        # Load active keywords
        try:
            if os.path.exists(self.keywords_file):
                with open(self.keywords_file, 'r') as f:
                    self.active_keywords = json.load(f)
                logger.info(f"Loaded {len(self.active_keywords)} active keywords")
        except Exception as e:
            logger.error(f"Error loading active keywords: {e}")
            self.active_keywords = []
        
        # Load used keywords
        try:
            if os.path.exists(self.used_keywords_file):
                with open(self.used_keywords_file, 'r') as f:
                    self.used_keywords = set(json.load(f))
                logger.info(f"Loaded {len(self.used_keywords)} used keywords")
        except Exception as e:
            logger.error(f"Error loading used keywords: {e}")
            self.used_keywords = set()
        
        # Add some default keywords if we don't have any
        if not self.active_keywords:
            logger.info("No active keywords found, adding defaults")
            self._add_default_keywords()
    
    def _save_keywords(self) -> None:
        """Save keywords to files"""
        # Save active keywords
        try:
            with open(self.keywords_file, 'w') as f:
                json.dump(self.active_keywords, f)
        except Exception as e:
            logger.error(f"Error saving active keywords: {e}")
        
        # Save used keywords
        try:
            with open(self.used_keywords_file, 'w') as f:
                json.dump(list(self.used_keywords), f)
        except Exception as e:
            logger.error(f"Error saving used keywords: {e}")
    
    def _add_default_keywords(self) -> None:
        """Add default keywords when none are available"""
        default_keywords = [
            "solana", "SOL", "new token", "launch", "presale", 
            "airdrop", "memecoin", "fair launch", "degen", "100x",
            "seed", "moon", "gem", "pepe", "doge", "shiba", 
            "meme", "viral", "elon", "liquidity", "locked"
        ]
        
        for keyword in default_keywords:
            self.add_keyword(keyword)
    
    def add_keyword(self, keyword: str) -> bool:
        """
        Add a new keyword to the active keywords list.
        
        Args:
            keyword: Keyword to add
            
        Returns:
            True if added, False if already exists or blacklisted
        """
        # Don't add if blacklisted or already in active keywords
        if keyword in self.blacklisted_keywords or keyword in self.active_keywords:
            return False
        
        # Add to active keywords
        self.active_keywords.append(keyword)
        logger.info(f"Added new keyword: '{keyword}'")
        
        # Save if we've made significant changes
        if len(self.active_keywords) % 10 == 0:
            self._save_keywords()
            
        return True
    
    def mark_keyword_used(self, keyword: str) -> None:
        """
        Mark a keyword as used.
        
        Args:
            keyword: Keyword that was used
        """
        if keyword in self.active_keywords:
            self.used_keywords.add(keyword)
            logger.debug(f"Marked keyword as used: '{keyword}'")
    
    def get_next_keyword(self) -> str:
        """
        Get the next keyword to use for searching.
        
        Returns:
            Next keyword to use
        """
        # Special case: Return "NEWS" for testing
        return "NEWS"
        
        # This code will not run due to the return above
        # It's kept here for when we want to return to normal operation
        if not self.active_keywords:
            logger.warning("No active keywords available")
            self._add_default_keywords()
        
        # Get keywords that haven't been used yet
        unused_keywords = [k for k in self.active_keywords if k not in self.used_keywords]
        
        # If all keywords have been used, reset
        if not unused_keywords:
            logger.info("All keywords have been used, resetting used tracking")
            self.used_keywords.clear()
            unused_keywords = self.active_keywords
        
        # Select a keyword
        keyword = random.choice(unused_keywords)
        self.mark_keyword_used(keyword)
        
        return keyword
    
    def _extract_patterns(self, token_name: str, token_symbol: str) -> List[str]:
        """
        Extract search patterns from token name and symbol.
        
        Args:
            token_name: Token name
            token_symbol: Token symbol
            
        Returns:
            List of search patterns
        """
        patterns = []
        
        # Add the symbol directly
        if token_symbol and len(token_symbol) >= 2:
            patterns.append(token_symbol)
        
        # Process the name
        if token_name:
            # Split by common separators
            parts = re.split(r'[ \-_]', token_name)
            
            # Add individual words that are meaningful
            for part in parts:
                if len(part) >= 3 and part.lower() not in ["the", "and", "token", "coin"]:
                    patterns.append(part)
            
            # Add key phrases if present
            for phrase in ["fair launch", "airdrop", "token", "meme", "coin"]:
                if phrase in token_name.lower():
                    patterns.append(phrase)
        
        return patterns
    
    def _extract_themes(self, trending_tokens: List[Dict[str, Any]]) -> List[str]:
        """
        Extract common themes from trending tokens.
        
        Args:
            trending_tokens: List of trending token data
            
        Returns:
            List of themes
        """
        themes = []
        theme_counts = {}
        
        # Count occurrences of common themes
        common_themes = [
            ("elon", ["elon", "musk", "tesla", "x", "twitter"]),
            ("dog", ["doge", "shib", "doggo", "puppy", "dog"]),
            ("pepe", ["pepe", "frog", "kek"]),
            ("moon", ["moon", "rocket", "lambo", "mars"]),
            ("ai", ["ai", "gpt", "intelligence", "robot"]),
            ("meme", ["meme", "viral", "tiktok", "trend"]),
            ("food", ["pizza", "burger", "chicken", "food", "snack"]),
            ("solana", ["sol", "solana", "bonk", "samo"])
        ]
        
        # Check each token for theme matches
        for token in trending_tokens:
            name = token.get("name", "").lower()
            symbol = token.get("symbol", "").lower()
            combined = f"{name} {symbol}"
            
            for theme, keywords in common_themes:
                if any(keyword in combined for keyword in keywords):
                    theme_counts[theme] = theme_counts.get(theme, 0) + 1
        
        # Add themes that appear multiple times
        for theme, count in theme_counts.items():
            if count >= 2:
                themes.append(theme)
                # Also add combinations for popular themes
                if count >= 3:
                    themes.append(f"{theme} token")
                    themes.append(f"{theme} solana")
        
        return themes
    
    async def generate_keywords_from_trending(self, trending_tokens: List[Dict[str, Any]]) -> List[str]:
        """
        Generate keywords from trending tokens.
        
        Args:
            trending_tokens: List of trending token data
            
        Returns:
            List of generated keywords
        """
        generated_keywords = []
        
        # Extract direct patterns from tokens
        for token in trending_tokens:
            name = token.get("name", "")
            symbol = token.get("symbol", "")
            
            patterns = self._extract_patterns(name, symbol)
            generated_keywords.extend(patterns)
        
        # Extract themes from all trending tokens
        themes = self._extract_themes(trending_tokens)
        generated_keywords.extend(themes)
        
        # Add combination searches
        combinations = [
            "solana new",
            "solana viral",
            "solana gem",
            "solana launch",
            "sol memecoin",
            "100x potential",
            "presale solana",
            "new listing",
            "raydium launch",
            "jupiter listing"
        ]
        generated_keywords.extend(combinations)
        
        # Generate random "creative" combinations for diversity
        if trending_tokens:
            for _ in range(5):
                token1 = random.choice(trending_tokens)
                token2 = random.choice(trending_tokens)
                creative = f"{token1.get('symbol', 'SOL')} {token2.get('name', 'token')}"
                generated_keywords.append(creative)
        
        # Deduplicate and clean
        clean_keywords = []
        for keyword in generated_keywords:
            # Only use keywords with 2+ characters
            if isinstance(keyword, str) and len(keyword) >= 2:
                # Clean the keyword
                keyword = keyword.strip()
                if keyword and keyword not in clean_keywords:
                    clean_keywords.append(keyword)
        
        logger.info(f"Generated {len(clean_keywords)} keywords from trending tokens")
        return clean_keywords
    
    async def update_keywords_from_trending(self, trending_tokens: List[Dict[str, Any]]) -> int:
        """
        Update keywords based on trending tokens.
        
        Args:
            trending_tokens: List of trending token data
            
        Returns:
            Number of new keywords added
        """
        # Check if it's time to update
        current_time = time.time()
        if current_time - self.last_update_time < self.update_interval:
            time_until_update = self.update_interval - (current_time - self.last_update_time)
            logger.info(f"Skipping keyword update, next update in {int(time_until_update/60)} minutes")
            return 0
        
        # Generate new keywords
        new_keywords = await self.generate_keywords_from_trending(trending_tokens)
        
        # Add new keywords
        added_count = 0
        for keyword in new_keywords:
            if self.add_keyword(keyword):
                added_count += 1
                
                # Don't add too many at once
                if added_count >= 50:
                    break
        
        # If we have too many keywords, remove oldest ones
        if len(self.active_keywords) > self.max_keywords:
            remove_count = len(self.active_keywords) - self.max_keywords
            logger.info(f"Removing {remove_count} oldest keywords")
            
            # Move overflow to used keywords
            for i in range(remove_count):
                if self.active_keywords:
                    keyword = self.active_keywords.pop(0)
                    self.used_keywords.add(keyword)
        
        # Save changes
        self._save_keywords()
        
        # Update the last update time
        self.last_update_time = current_time
        
        logger.info(f"Added {added_count} new keywords, total active: {len(self.active_keywords)}")
        return added_count
    
    def generate_fallback_keywords(self, count: int = 20) -> List[str]:
        """
        Generate fallback keywords when no trending data is available.
        
        Args:
            count: Number of keywords to generate
            
        Returns:
            List of fallback keywords
        """
        base_keywords = [
            "solana", "sol", "new", "launch", "fair", "presale", 
            "airdrop", "memecoin", "degen", "gem", "moon",
            "viral", "trend", "hype", "elon", "doge", "pepe",
            "meme", "jupiter", "raydium", "listing", "token"
        ]
        
        fallback_keywords = []
        
        # Add some standalone keywords
        fallback_keywords.extend(random.sample(base_keywords, min(len(base_keywords), count // 2)))
        
        # Add some combinations
        for _ in range(count - len(fallback_keywords)):
            word1 = random.choice(base_keywords)
            word2 = random.choice(base_keywords)
            while word1 == word2:
                word2 = random.choice(base_keywords)
            
            combination = f"{word1} {word2}"
            if combination not in fallback_keywords:
                fallback_keywords.append(combination)
        
        logger.info(f"Generated {len(fallback_keywords)} fallback keywords")
        return fallback_keywords

async def test():
    """Test the trending keyword generator"""
    generator = TrendingKeywordGenerator()
    
    # Test with some sample trending tokens
    trending_tokens = [
        {"name": "Solana Floor", "symbol": "FLOOR"},
        {"name": "Bonk", "symbol": "BONK"},
        {"name": "Dogwifhat", "symbol": "WIF"},
        {"name": "Wen Token", "symbol": "WEN"},
        {"name": "Silly Dragon", "symbol": "SILLY"},
        {"name": "Meme Kombat", "symbol": "MK"},
        {"name": "Toshi", "symbol": "TOSHI"}
    ]
    
    # Generate keywords from trending tokens
    keywords = await generator.generate_keywords_from_trending(trending_tokens)
    print(f"Generated {len(keywords)} keywords from trending tokens:")
    print(keywords[:20])  # Show first 20 only
    
    # Test adding keywords
    added = await generator.update_keywords_from_trending(trending_tokens)
    print(f"Added {added} new keywords, total active: {len(generator.active_keywords)}")
    
    # Test getting next keyword
    for _ in range(5):
        keyword = generator.get_next_keyword()
        print(f"Next keyword: {keyword}")
    
    # Test fallback keywords
    fallback = generator.generate_fallback_keywords()
    print(f"Fallback keywords: {fallback}")

if __name__ == "__main__":
    asyncio.run(test())