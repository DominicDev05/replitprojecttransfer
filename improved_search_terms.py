#!/usr/bin/env python3
"""
Improved Dynamic Search Terms Generator

This module dynamically generates and optimizes search terms for token discovery
by analyzing trending tokens, social media, and historic performance data.

Key features:
- High-relevance term generation for memecoin discovery
- Trend analysis based on historical data
- Token naming pattern recognition
- Performance tracking with success metrics
"""

import os
import json
import time
import logging
import random
from typing import Dict, List, Any, Set, Tuple, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Constants
DATA_DIR = "data"
SEARCH_TERMS_FILE = os.path.join(DATA_DIR, "search_terms.json")
PERFORMANCE_FILE = os.path.join(DATA_DIR, "search_term_performance.json")
TRENDING_TOKENS_FILE = os.path.join(DATA_DIR, "social_verified_tokens.json")

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)


class ImprovedSearchTermGenerator:
    """
    Generates dynamic, high-relevance search terms for token discovery
    """
    
    def __init__(self):
        """Initialize the search term generator"""
        # Base categories of search terms
        self.base_categories = {
            "animals": [
                "ape", "cat", "dog", "frog", "monkey", "pepe", "doge", "rat", "mouse", 
                "capybara", "fish", "bird", "duck", "cow", "bull", "bear", "dragon", 
                "panda", "fox", "wolf", "gorilla", "lion", "tiger", "eagle", "snake", 
                "shark", "whale", "dolphin", "pig", "goat", "chicken", "shiba", "inu",
                "hamster", "squirrel", "penguin", "koala", "kangaroo", "octopus"
            ],
            "memes": [
                "meme", "wojak", "chad", "moon", "rocket", "safe", "degen", "based", 
                "fomo", "hodl", "diamond", "hands", "rug", "pump", "dump", "stonk", 
                "bagholder", "bro", "frens", "fren", "wagmi", "ngmi", "cope", "pepe"
            ],
            "ai": [
                "ai", "gpt", "chat", "bot", "openai", "claude", "llm", "gemini", 
                "mistral", "llama", "vision", "neural", "ml", "agi", "intelligence",
                "anthropic", "consciousness", "sentiment", "language", "model"
            ],
            "trends": [
                "viral", "trend", "twitter", "tiktok", "x", "meta", "zuck", "elon", 
                "solana", "sol", "eth", "btc", "bitcoin", "ethereum", "musk", "sam", 
                "sbf", "cope", "bonk", "low", "cap", "micro", "nano", "alpha"
            ],
            "finance": [
                "coin", "token", "crypto", "defi", "dao", "nft", "money", "cash", 
                "rich", "poor", "wealth", "millionaire", "billionaire", "dollar", 
                "cent", "bank", "finance", "salary", "protocol", "stake", "yield"
            ],
            "emotions": [
                "fomo", "fear", "greed", "joy", "sad", "happy", "angry", "calm", 
                "excited", "bored", "tired", "energetic", "lazy", "anxious", "secure"
            ],
            "descriptors": [
                "big", "small", "nano", "micro", "macro", "mega", "giga", "ultra", 
                "super", "hyper", "meta", "alpha", "beta", "omega", "prime", "based",
                "sigma", "delta", "lambda", "theta", "gamma", "max", "min", "pro"
            ]
        }
        
        # High-relevance terms - these are most likely to find memecoins
        self.high_relevance_terms = [
            "inu", "pepe", "doge", "shib", "elon", "moon", "safe", "cum", "chad",
            "wojak", "coin", "cat", "kitty", "frog", "meme", "ai", "base", "based",
            "gpt", "chat", "monkey", "ape", "kong", "bull", "bear", "pump", "dump",
            "farm", "food", "baby", "dad", "father", "mother", "son", "sol", "solana"
        ]
        
        # Performance tracking for search terms
        self.term_performance = self._load_performance()
        
        # Currently active search terms
        self.current_terms = self._load_search_terms()
    
    def _load_search_terms(self) -> List[str]:
        """Load saved search terms from file"""
        try:
            if os.path.exists(SEARCH_TERMS_FILE):
                with open(SEARCH_TERMS_FILE, 'r') as f:
                    terms = json.load(f)
                    if isinstance(terms, list):
                        logger.info(f"Loaded {len(terms)} search terms")
                        return terms
        except Exception as e:
            logger.error(f"Error loading search terms: {e}")
        
        # Generate initial terms if not found
        return self._generate_base_terms()
    
    def _save_search_terms(self, terms: List[str]):
        """Save search terms to file"""
        try:
            with open(SEARCH_TERMS_FILE, 'w') as f:
                json.dump(terms, f, indent=2)
            logger.info(f"Saved {len(terms)} search terms")
        except Exception as e:
            logger.error(f"Error saving search terms: {e}")
    
    def _load_performance(self) -> Dict[str, Dict[str, int]]:
        """Load search term performance data"""
        try:
            if os.path.exists(PERFORMANCE_FILE):
                with open(PERFORMANCE_FILE, 'r') as f:
                    return json.load(f)
        except Exception as e:
            logger.error(f"Error loading performance data: {e}")
        
        # Default empty performance data
        return {}
    
    def _save_performance(self):
        """Save performance data to file"""
        try:
            with open(PERFORMANCE_FILE, 'w') as f:
                json.dump(self.term_performance, f, indent=2)
            logger.info("Saved search term performance data")
        except Exception as e:
            logger.error(f"Error saving performance data: {e}")
    
    def _generate_base_terms(self) -> List[str]:
        """Generate base set of search terms"""
        # Select a subset of high-relevance terms
        terms = list(self.high_relevance_terms)
        
        # Add some from each category
        for category, category_terms in self.base_categories.items():
            # Take up to 5 random terms from each category
            sample_count = min(5, len(category_terms))
            terms.extend(random.sample(category_terms, sample_count))
        
        # Remove duplicates and sort
        unique_terms = list(set(terms))
        unique_terms.sort()
        
        logger.info(f"Generated {len(unique_terms)} base search terms")
        return unique_terms
    
    def _extract_patterns_from_tokens(self, tokens: List[Dict[str, Any]]) -> List[str]:
        """
        Extract common patterns from successful tokens
        
        Args:
            tokens: List of successful token data
            
        Returns:
            List of extracted patterns
        """
        patterns = []
        
        for token in tokens:
            name = token.get("name", "").lower()
            symbol = token.get("symbol", "").lower()
            
            # Extract substrings that might be meaningful
            for word in name.split():
                if len(word) >= 3:
                    patterns.append(word)
            
            # Use symbol as potential pattern
            if len(symbol) >= 3:
                patterns.append(symbol)
        
        # Count occurrences and take most common
        pattern_counts = {}
        for pattern in patterns:
            pattern_counts[pattern] = pattern_counts.get(pattern, 0) + 1
        
        # Sort by occurrence count
        sorted_patterns = sorted(pattern_counts.items(), key=lambda x: x[1], reverse=True)
        
        # Take top patterns
        return [p[0] for p in sorted_patterns[:20]]
    
    def update_term_performance(self, term: str, discovered: int, filtered: int):
        """
        Update performance metrics for a search term
        
        Args:
            term: Search term
            discovered: Number of tokens discovered with this term
            filtered: Number of those tokens that passed filtering
        """
        if term not in self.term_performance:
            self.term_performance[term] = {
                "discovered": 0,
                "filtered": 0,
                "last_updated": int(time.time())
            }
        
        # Update counts
        self.term_performance[term]["discovered"] += discovered
        self.term_performance[term]["filtered"] += filtered
        self.term_performance[term]["last_updated"] = int(time.time())
        
        # Save updated performance data
        self._save_performance()
    
    def get_search_terms(self, count: int = 20) -> List[str]:
        """
        Get optimized search terms for token discovery
        
        Args:
            count: Number of terms to return
            
        Returns:
            List of search terms
        """
        # If we have existing terms, use them
        if self.current_terms and len(self.current_terms) >= count:
            return self.current_terms[:count]
        
        # Generate new terms based on performance and trending data
        return self.refresh_search_terms(count)
    
    def refresh_search_terms(self, count: int = 20) -> List[str]:
        """
        Refresh and optimize search terms based on performance
        
        Args:
            count: Target number of terms
            
        Returns:
            List of optimized search terms
        """
        terms = []
        
        # Add high-performing terms if available
        if self.term_performance:
            # Calculate success rate (filtered/discovered)
            success_rates = {}
            for term, perf in self.term_performance.items():
                discovered = perf.get("discovered", 0)
                filtered = perf.get("filtered", 0)
                
                if discovered > 0:
                    success_rates[term] = filtered / discovered
                else:
                    success_rates[term] = 0
            
            # Take top performers
            top_performers = sorted(success_rates.items(), key=lambda x: x[1], reverse=True)
            terms.extend([t[0] for t in top_performers[:10]])
        
        # Add terms from successful tokens if available
        try:
            if os.path.exists(TRENDING_TOKENS_FILE):
                with open(TRENDING_TOKENS_FILE, 'r') as f:
                    trending_tokens = json.load(f)
                    
                if trending_tokens:
                    patterns = self._extract_patterns_from_tokens(trending_tokens)
                    terms.extend(patterns[:10])
        except Exception as e:
            logger.error(f"Error extracting patterns from tokens: {e}")
        
        # Fill remaining slots with high-relevance and base terms
        remaining = count - len(terms)
        if remaining > 0:
            # Use high-relevance terms first
            if len(self.high_relevance_terms) >= remaining:
                terms.extend(random.sample(self.high_relevance_terms, remaining))
            else:
                # Add all high-relevance terms
                terms.extend(self.high_relevance_terms)
                
                # Fill remaining with base terms
                still_needed = count - len(terms)
                if still_needed > 0:
                    base_terms = self._generate_base_terms()
                    random.shuffle(base_terms)
                    terms.extend(base_terms[:still_needed])
        
        # Remove duplicates and ensure we have the right count
        unique_terms = list(set(terms))
        
        # Add more if we need them
        while len(unique_terms) < count:
            base_terms = self._generate_base_terms()
            for term in base_terms:
                if term not in unique_terms:
                    unique_terms.append(term)
                    if len(unique_terms) >= count:
                        break
        
        # Trim excess
        final_terms = unique_terms[:count]
        
        # Save for future use
        self.current_terms = final_terms
        self._save_search_terms(final_terms)
        
        return final_terms


def get_dynamic_search_terms(count: int = 20) -> List[str]:
    """
    Get dynamic search terms for token discovery
    
    Args:
        count: Number of terms to return
        
    Returns:
        List of optimized search terms
    """
    generator = ImprovedSearchTermGenerator()
    return generator.get_search_terms(count)


def main():
    """Test the improved search term generator"""
    generator = ImprovedSearchTermGenerator()
    
    # Get optimized search terms
    terms = generator.get_search_terms(30)
    logger.info(f"Generated {len(terms)} search terms:")
    for term in terms:
        logger.info(f"  - {term}")
    
    # Add some simulated performance data
    for term in terms[:5]:
        # Simulate discovering 10 tokens with 3 passing filters
        generator.update_term_performance(term, 10, 3)
    
    # Refresh terms with updated performance
    updated_terms = generator.refresh_search_terms(30)
    logger.info(f"Refreshed {len(updated_terms)} search terms after performance update")


if __name__ == "__main__":
    main()