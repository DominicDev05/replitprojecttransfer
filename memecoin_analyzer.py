"""
Memecoin Analysis and Classification Module

This module provides advanced heuristics to identify and classify potential memecoins
based on token characteristics, patterns, and behaviors.
"""

import os
import json
import logging
import asyncio
import random
import re
from typing import Dict, List, Any, Optional, Set, Tuple
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("memecoin_analyzer")

# Constants
DATA_DIR = "data"
KEYWORD_FILE = os.path.join(DATA_DIR, "memecoin_keywords.json")
TOKEN_PATTERNS_FILE = os.path.join(DATA_DIR, "token_patterns.json")

# Default meme keywords if no file exists
DEFAULT_MEME_KEYWORDS = [
    # Animal-inspired memes - VERY strong memecoin indicators
    "dog", "doge", "shib", "shiba", "cat", "kitty", "kitten", "puppy", "monkey", "ape", "frog", "pepe", 
    "toad", "fox", "wolf", "bear", "bull", "panda", "fish", "whale", "dolphin", "shark",
    "rabbit", "bunny", "mouse", "rat", "bird", "eagle", "owl", "duck", "goose", "pig", "hog",
    "inu", "bonk", "floki", "samo", "snek",
    
    # Internet culture - Strong memecoin indicators
    "meme", "chad", "wojak", "moon", "pepe", "dank", "lol", "kek", "moons", "lambo", "hodl", 
    "fomo", "fud", "gm", "gn", "lfg", "ngmi", "wagmi", "based", "anon", "tendies", "sigma",
    "alpha", "beta", "yolo", "cope", "nft", "wen", "wif", "degen", "frens", "fren", "rare",
    "wojak", "npc", "doomer", "chad", "gigachad", "bro", "bruh", "dude", "vibe", "vibes",
    
    # Popular memes - Strong memecoin indicators
    "stonks", "karen", "rick", "morty", "sponge", "bob", "pika", "mario", "luigi", 
    "floki", "homer", "bart", "patrick", "squid", "elon", "trump", "biden", "kanye", "dior",
    "gucci", "versace", "jordan", "nike", "adidas", "supreme", 
    
    # Solana ecosystem - Moderate memecoin indicators
    "sol", "solana", "bonk", "samo", "sunny", "degen", "moon", "giga", "mega", "turbo", 
    "saga", "mango", "pyth", "jito", "rain", "squirrel", "snek", "flip", "flop",
    
    # Internet expressions/slang
    "lmao", "wtf", "lol", "omg", "rofl", "gg", "ez", "noob", "pwn", "hax", "wow", "cool",
    "nice", "sus", "epic", "pog", "poggers", "kappa", "pepega", "monka", "kek", "lul",
    
    # Common memecoin prefixes/suffixes
    "baby", "daddy", "mommy", "king", "queen", "lord", "master", "boy", "girl", "prince",
    "princess", "emperor", "empire", "gen", "ultra", "mega", "giga", "tera", "super",
    "hyper", "magic", "cyber", "space", "star", "moon", "sun", "galaxy", "cosmic", "atomic",
    "rocket", "fast", "turbo", "nitro", "boost", "up", "high", "low", "down", "big", "small",
    "mini", "mega", "max", "pro", "elite", "premium", "prime", "gold", "silver", "bronze",
    "platinum", "diamond", "ruby", "emerald", "sapphire", "crystal", "power", "energy",
    "force", "speed", "quick", "swift", "slow", "fast", "blast", "boom", "bang", "pow", "zap",
    
    # Crypto-specific terms
    "coin", "token", "swap", "yield", "farm", "harvest", "stake", "mine", "airdrop", "drop",
    "presale", "sale", "ico", "ido", "ilo", "dao", "defi", "cefi", "nft", "chain", "block",
    "hash", "wallet", "key", "crypto", "currency", "satoshi", "nakamoto"
]

# Token patterns (regex)
DEFAULT_TOKEN_PATTERNS = {
    "all_caps": r'^[A-Z0-9]+$',  # All uppercase (common in memecoins)
    "repetitive_chars": r'(.)\1{2,}',  # Three or more repeating characters
    "numbered": r'.*\d+$',  # Ends with numbers
    "special_chars": r'[^\w\s]',  # Contains special characters
    "short_symbols": r'^[A-Za-z0-9]{1,3}$',  # Very short symbols (1-3 chars)
}

class MemecoinAnalyzer:
    """
    Advanced memecoin analysis and classification system
    """
    
    def __init__(self):
        """Initialize the memecoin analyzer"""
        # Load keywords and patterns
        self.meme_keywords = self._load_keywords()
        self.token_patterns = self._load_patterns()
        
        # Known memecoin examples (addresses and names)
        self.known_memecoins = set()
        
        # Create data directory if it doesn't exist
        os.makedirs(DATA_DIR, exist_ok=True)
        
        # Initialize token stats
        self.token_stats = {
            "total_analyzed": 0,
            "identified_memecoins": 0,
            "high_probability": 0,
            "medium_probability": 0,
            "low_probability": 0
        }
    
    def _load_keywords(self) -> List[str]:
        """Load memecoin keywords from file or use defaults"""
        try:
            if os.path.exists(KEYWORD_FILE):
                with open(KEYWORD_FILE, 'r') as f:
                    data = json.load(f)
                    if isinstance(data, list) and len(data) > 0:
                        logger.info(f"Loaded {len(data)} memecoin keywords")
                        return data
        except Exception as e:
            logger.error(f"Error loading memecoin keywords: {e}")
        
        # Save default keywords
        try:
            with open(KEYWORD_FILE, 'w') as f:
                json.dump(DEFAULT_MEME_KEYWORDS, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving default keywords: {e}")
        
        return DEFAULT_MEME_KEYWORDS
    
    def _load_patterns(self) -> Dict[str, str]:
        """Load token patterns from file or use defaults"""
        try:
            if os.path.exists(TOKEN_PATTERNS_FILE):
                with open(TOKEN_PATTERNS_FILE, 'r') as f:
                    data = json.load(f)
                    if isinstance(data, dict) and len(data) > 0:
                        logger.info(f"Loaded {len(data)} token patterns")
                        return data
        except Exception as e:
            logger.error(f"Error loading token patterns: {e}")
        
        # Save default patterns
        try:
            with open(TOKEN_PATTERNS_FILE, 'w') as f:
                json.dump(DEFAULT_TOKEN_PATTERNS, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving default patterns: {e}")
        
        return DEFAULT_TOKEN_PATTERNS
    
    def analyze_token_name(self, name: Optional[str], symbol: Optional[str]) -> Dict[str, Any]:
        """
        Analyze token name and symbol for memecoin characteristics
        
        Args:
            name: Token name (or None)
            symbol: Token symbol (or None)
            
        Returns:
            Dict with analysis results
        """
        # Default scores
        name_score = 0.0
        symbol_score = 0.0
        pattern_matches = []
        keyword_matches = []
        
        # Guard against None values
        name = name or ""
        symbol = symbol or ""
        
        # Track if we had any data to analyze
        had_data = bool(name or symbol)
        
        # Normalize to lowercase for analysis
        name_lower = name.lower()
        symbol_lower = symbol.lower()
        
        # Specific exact memecoins
        high_confidence_memecoins = {
            "bonk": 0.9, "doge": 0.9, "shib": 0.9, "pepe": 0.9, "floki": 0.9,
            "samo": 0.85, "wif": 0.85
        }
        
        # Check for specific memecoin symbols
        if symbol_lower in high_confidence_memecoins:
            symbol_score += high_confidence_memecoins[symbol_lower]
        
        # Check for keywords in name
        for keyword in self.meme_keywords:
            # Full word match in name
            if re.search(r'\b' + re.escape(keyword) + r'\b', name_lower):
                keyword_matches.append(keyword)
                name_score += 0.15
            # Partial match in name
            elif keyword in name_lower:
                keyword_matches.append(keyword)
                name_score += 0.05
            
            # Full match in symbol
            if symbol_lower == keyword:
                keyword_matches.append(keyword)
                symbol_score += 0.25
            # Partial match in symbol
            elif keyword in symbol_lower:
                keyword_matches.append(keyword)
                symbol_score += 0.1
        
        # Check for token patterns
        for pattern_name, pattern in self.token_patterns.items():
            # Check pattern in symbol
            if re.search(pattern, symbol):
                pattern_matches.append(pattern_name)
                
                # Different patterns have different weights
                if pattern_name == "all_caps":
                    symbol_score += 0.1
                elif pattern_name == "repetitive_chars":
                    symbol_score += 0.15
                elif pattern_name == "short_symbols":
                    symbol_score += 0.05
                else:
                    symbol_score += 0.05
            
            # Check pattern in name
            if re.search(pattern, name):
                if pattern_name not in pattern_matches:
                    pattern_matches.append(pattern_name)
                
                # Different patterns have different weights for name
                if pattern_name == "all_caps":
                    name_score += 0.05
                elif pattern_name == "repetitive_chars":
                    name_score += 0.1
                else:
                    name_score += 0.03
        
        # Calculate combined score (weighted more toward symbol)
        combined_score = (symbol_score * 0.6) + (name_score * 0.4)
        
        # If we had no data, default to a neutral score
        if not had_data:
            combined_score = 0.5
        
        # Cap the score at 1.0
        combined_score = min(1.0, combined_score)
        
        # Classify probability
        probability_class = "low"
        if combined_score >= 0.7:
            probability_class = "high"
            self.token_stats["high_probability"] += 1
        elif combined_score >= 0.4:
            probability_class = "medium"
            self.token_stats["medium_probability"] += 1
        else:
            self.token_stats["low_probability"] += 1
        
        # Update token stats
        self.token_stats["total_analyzed"] += 1
        if combined_score >= 0.5:
            self.token_stats["identified_memecoins"] += 1
        
        return {
            "name_score": name_score,
            "symbol_score": symbol_score,
            "combined_score": combined_score,
            "probability_class": probability_class,
            "keyword_matches": keyword_matches,
            "pattern_matches": pattern_matches,
            "is_likely_memecoin": combined_score >= 0.5
        }
    
    def analyze_token_metrics(self, metrics: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze token metrics for memecoin characteristics
        
        Args:
            metrics: Token metrics including liquidity, volume, holders, etc.
            
        Returns:
            Dict with analysis results
        """
        # Default score
        metrics_score = 0.5
        supporting_factors = []
        
        # If we have no metrics data, return default score
        if not metrics:
            return {
                "metrics_score": metrics_score,
                "supporting_factors": supporting_factors,
                "adjustment": 0.0
            }
        
        # Analyze liquidity (low-to-medium liquidity is typical for new memecoins)
        liquidity = metrics.get("liquidity", 0)
        if 25000 <= liquidity <= 300000:
            metrics_score += 0.1
            supporting_factors.append(f"ideal_liquidity_{liquidity:.0f}")
        
        # Analyze market cap (small-to-medium market cap is typical for new memecoins)
        market_cap = metrics.get("market_cap", 0)
        if 70000 <= market_cap <= 11000000:
            metrics_score += 0.1
            supporting_factors.append(f"ideal_market_cap_{market_cap:.0f}")
        
        # Analyze volume (high volume relative to market cap is typical for memecoins)
        volume_24h = metrics.get("volume_24h", 0)
        volume_to_mcap = volume_24h / market_cap if market_cap > 0 else 0
        if volume_to_mcap >= 0.2:
            metrics_score += 0.15
            supporting_factors.append(f"high_volume_ratio_{volume_to_mcap:.2f}")
        
        # Analyze price (low price is typical for memecoins)
        price = metrics.get("price", 0)
        if price < 0.01:
            metrics_score += 0.05
            supporting_factors.append(f"low_price_{price}")
        
        # Cap the score at 1.0
        metrics_score = min(1.0, metrics_score)
        
        return {
            "metrics_score": metrics_score,
            "supporting_factors": supporting_factors,
            "adjustment": metrics_score - 0.5  # How much to adjust the combined score
        }
    
    def analyze_token_social(self, social_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze token social metrics for memecoin characteristics
        
        Args:
            social_data: Token social metrics including twitter, telegram, etc.
            
        Returns:
            Dict with analysis results
        """
        # Default score
        social_score = 0.5
        supporting_factors = []
        
        # If we have no social data, return default score
        if not social_data:
            return {
                "social_score": social_score,
                "supporting_factors": supporting_factors,
                "adjustment": 0.0
            }
        
        # Analyze Twitter metrics
        twitter_followers = social_data.get("twitter_followers", 0)
        twitter_activity = social_data.get("twitter_24h_activity", 0)
        
        # New memecoins often have low-to-medium follower counts but high activity
        if 100 <= twitter_followers <= 10000:
            social_score += 0.05
            supporting_factors.append(f"ideal_follower_count_{twitter_followers}")
        
        if twitter_activity >= 50:
            social_score += 0.1
            supporting_factors.append(f"high_twitter_activity_{twitter_activity}")
        
        # Analyze Telegram metrics
        telegram_members = social_data.get("telegram_members", 0)
        telegram_activity = social_data.get("telegram_24h_activity", 0)
        
        # New memecoins often have active but small Telegram groups
        if 50 <= telegram_members <= 5000:
            social_score += 0.05
            supporting_factors.append(f"ideal_telegram_size_{telegram_members}")
        
        if telegram_activity >= 100:
            social_score += 0.1
            supporting_factors.append(f"high_telegram_activity_{telegram_activity}")
        
        # Cap the score at 1.0
        social_score = min(1.0, social_score)
        
        return {
            "social_score": social_score,
            "supporting_factors": supporting_factors,
            "adjustment": social_score - 0.5  # How much to adjust the combined score
        }
    
    def estimate_memecoin_probability(self, 
                                     token_address: str, 
                                     name: Optional[str] = None, 
                                     symbol: Optional[str] = None,
                                     metrics: Optional[Dict[str, Any]] = None,
                                     social_data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Comprehensive memecoin probability estimation
        
        Args:
            token_address: Token address/mint
            name: Token name
            symbol: Token symbol
            metrics: Optional token metrics
            social_data: Optional social metrics
            
        Returns:
            Dict with probability score and analysis details
        """
        # Start with name and symbol analysis
        name_analysis = self.analyze_token_name(name, symbol)
        
        # Default combined probability to name/symbol analysis
        combined_probability = name_analysis["combined_score"]
        
        # If we have metrics data, analyze and adjust score
        metrics_analysis = None
        if metrics:
            metrics_analysis = self.analyze_token_metrics(metrics)
            # Adjust the score (can increase or decrease)
            combined_probability += metrics_analysis["adjustment"] * 0.3  # 30% weight
        
        # If we have social data, analyze and adjust score
        social_analysis = None
        if social_data:
            social_analysis = self.analyze_token_social(social_data)
            # Adjust the score (can increase or decrease)
            combined_probability += social_analysis["adjustment"] * 0.2  # 20% weight
        
        # Ensure the probability is between 0 and 1
        combined_probability = max(0.0, min(1.0, combined_probability))
        
        # Get probability classification
        probability_class = "low"
        if combined_probability >= 0.7:
            probability_class = "high"
        elif combined_probability >= 0.4:
            probability_class = "medium"
        
        return {
            "probability": combined_probability,
            "classification": probability_class,
            "is_likely_memecoin": combined_probability >= 0.5,
            "name_analysis": name_analysis,
            "metrics_analysis": metrics_analysis,
            "social_analysis": social_analysis,
            "token_address": token_address,
            "name": name,
            "symbol": symbol,
            "timestamp": datetime.now().isoformat()
        }

# Global singleton instance
_memecoin_analyzer = None

def get_memecoin_analyzer() -> MemecoinAnalyzer:
    """Get the global memecoin analyzer instance"""
    global _memecoin_analyzer
    if _memecoin_analyzer is None:
        _memecoin_analyzer = MemecoinAnalyzer()
    return _memecoin_analyzer

# Simple test function
def test_analyzer():
    """Test the memecoin analyzer with some examples"""
    analyzer = get_memecoin_analyzer()
    
    # Test cases
    test_tokens = [
        {"name": "Solana", "symbol": "SOL"},  # Not a memecoin
        {"name": "Magic Internet Money", "symbol": "MIM"},  # Not a memecoin
        {"name": "BonkCoin", "symbol": "BONK"},  # Clear memecoin
        {"name": "Shiba Inu Token", "symbol": "SHIB"},  # Clear memecoin
        {"name": "Super Doge to the Moon", "symbol": "SUPERDOGE"},  # Very clear memecoin
        {"name": "TURBO CAT 9000", "symbol": "TURBO"},  # Very clear memecoin
        {"name": "Decentralized Finance", "symbol": "DEFI"}  # Not a memecoin
    ]
    
    print("Memecoin Probability Analysis:")
    print("-" * 50)
    
    for token in test_tokens:
        analysis = analyzer.estimate_memecoin_probability(
            "dummy_address",
            name=token["name"],
            symbol=token["symbol"]
        )
        
        print(f"{token['symbol']} ({token['name']})")
        print(f"Probability: {analysis['probability']:.2f} ({analysis['classification']})")
        print(f"Is likely memecoin: {analysis['is_likely_memecoin']}")
        if analysis['name_analysis']['keyword_matches']:
            print(f"Keyword matches: {', '.join(analysis['name_analysis']['keyword_matches'])}")
        if analysis['name_analysis']['pattern_matches']:
            print(f"Pattern matches: {', '.join(analysis['name_analysis']['pattern_matches'])}")
        print("-" * 50)

if __name__ == "__main__":
    test_analyzer()