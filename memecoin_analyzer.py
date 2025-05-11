"""
Memecoin Analyzer

This module provides enhanced detection of potential memecoins through:
1. Token name and symbol analysis
2. Comprehensive database of memecoin-related keywords
3. Advanced pattern matching
4. Multi-factor scoring and probability estimation
"""

import os
import re
import json
import logging
import time
from typing import Dict, List, Any, Optional, Set, Tuple
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('memecoin_analyzer.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Constants
KEYWORD_FILE = "data/memecoin_keywords.json"
PATTERNS_FILE = "data/token_patterns.json"

class MemeTokenAnalyzer:
    """
    Enhanced memecoin detection through pattern analysis
    and keyword matching.
    """
    
    def __init__(self):
        """Initialize the memecoin analyzer"""
        # Load keywords and patterns
        self.keywords = self._load_keywords()
        self.patterns = self._load_patterns()
        
        # Ensure we have some default keywords if file doesn't exist
        if not self.keywords:
            self.keywords = [
                "doge", "shib", "pepe", "meme", "inu", "moon", "elon", "wojak", "chad",
                "froge", "frog", "cat", "doge", "kitty", "toad", "panda", "monkey", "kong",
                "bonk", "honk", "chonk", "stonk", "samo", "floki", "turbo", "ape", "mfer",
                "wtf", "lmao", "lol", "rofl", "based", "wagmi", "gm", "gn", "ngmi", "wen",
                "fomo", "yolo", "defi", "nft", "pump", "dump", "rugpull", "coin", "token",
                "finance", "diamond", "hands", "hodl", "hold", "buy", "sell", "trade", "swap",
                "stake", "yield", "farm", "harvest", "pool", "lock", "liquid", "safe", "moon",
                "rocket", "mars", "pluto", "galaxy", "star", "cosmic", "space", "universe",
                "degenerate", "degen", "defi", "gwei", "wei", "ether", "sol", "solana", "ray",
                "raydium", "serum", "saber", "orca", "whale", "shark", "fish", "jeet", "crab",
                "bull", "bear", "wolf", "elephant", "pig", "cow", "sheep", "goat", "chicken",
                "duck", "horse", "rabbit", "mouse", "rat", "tiger", "lion", "leopard", "cheetah",
                "cougar", "panther", "jaguar", "lynx", "bobcat", "tomcat", "kitten", "puppy",
                "dog", "hound", "mutt", "mongrel", "breed", "baby", "daddy", "mommy", "king",
                "queen", "prince", "princess", "lord", "lady", "sir", "dame", "knight", "dame",
                "duke", "duchess", "emperor", "empress", "tsar", "tsarina", "sultan", "sultana",
                "pharaoh", "caesar", "king", "kong", "godzilla", "kaiju", "monster", "dragon",
                "wyvern", "hydra", "chimera", "griffin", "phoenix", "unicorn", "pegasus", "centaur",
                "minotaur", "cyclops", "giant", "titan", "god", "goddess", "demon", "angel",
                "devil", "lucifer", "satan", "hell", "heaven", "purgatory", "limbo", "nirvana",
                "valhalla", "olympus", "asgard", "atlantis", "avalon", "camelot", "eldorado",
                "eden", "shambhala", "shangri", "zion", "paradise", "utopia", "dystopia", "apocalypse",
                "nibiru", "mars", "jupiter", "venus", "mercury", "saturn", "uranus", "neptune", "pluto",
                "neo", "matrix", "cyber", "pixel", "retro", "vintage", "classic", "boomer", "zoomer",
                "xennial", "millenial", "gen", "alpha", "delta", "gamma", "beta", "omega", "sigma",
                "sigma", "lambda", "theta", "alpha", "delta", "gamma", "omega", "epsilon", "zeta", "eta",
                "iota", "kappa", "mu", "nu", "xi", "pi", "rho", "tau", "upsilon", "phi", "chi", "psi"
            ]
            
            # Save keywords to file
            self._save_keywords()
        
        # Ensure we have some default patterns if file doesn't exist
        if not self.patterns:
            self.patterns = [
                {"name": "ALL_CAPS", "regex": r"^[A-Z]+$", "weight": 0.8},
                {"name": "MEME_SUFFIX", "regex": r"(?i)(coin|token|inu|doge|pepe|frog|cat|shib|moon)$", "weight": 0.9},
                {"name": "RANDOM_CHARS", "regex": r"^[a-zA-Z0-9]{1,5}$", "weight": 0.6},
                {"name": "HAS_EMOJI", "regex": r"[\U00010000-\U0010ffff]", "weight": 0.85},
                {"name": "NUMBER_SUFFIX", "regex": r"\d+$", "weight": 0.6}
            ]
            
            # Save patterns to file
            self._save_patterns()
        
        logger.info(f"Loaded {len(self.keywords)} memecoin keywords")
        logger.info(f"Loaded {len(self.patterns)} token patterns")
    
    def _load_keywords(self) -> List[str]:
        """Load memecoin keywords from file"""
        try:
            # Create directory if it doesn't exist
            os.makedirs("data", exist_ok=True)
            
            if os.path.exists(KEYWORD_FILE):
                with open(KEYWORD_FILE, "r") as f:
                    keywords = json.load(f)
                return keywords
        except Exception as e:
            logger.error(f"Error loading keywords: {e}")
        
        # Return empty list if file doesn't exist or can't be loaded
        return []
    
    def _save_keywords(self):
        """Save memecoin keywords to file"""
        try:
            # Create directory if it doesn't exist
            os.makedirs("data", exist_ok=True)
            
            with open(KEYWORD_FILE, "w") as f:
                json.dump(self.keywords, f, indent=2)
            
            logger.debug(f"Saved {len(self.keywords)} keywords to file")
        except Exception as e:
            logger.error(f"Error saving keywords: {e}")
    
    def _load_patterns(self) -> List[Dict[str, Any]]:
        """Load token patterns from file"""
        try:
            # Create directory if it doesn't exist
            os.makedirs("data", exist_ok=True)
            
            if os.path.exists(PATTERNS_FILE):
                with open(PATTERNS_FILE, "r") as f:
                    patterns_dict = json.load(f)
                
                # Convert the dictionary to a list of dictionaries with name, regex, and weight
                patterns_list = []
                for name, regex in patterns_dict.items():
                    patterns_list.append({
                        "name": name,
                        "regex": regex,
                        "weight": 0.5  # Default weight
                    })
                
                logger.info(f"Loaded {len(patterns_list)} token patterns")
                return patterns_list
        except Exception as e:
            logger.error(f"Error loading patterns: {e}")
        
        # Return default patterns if file doesn't exist or can't be loaded
        return [
            {"name": "all_caps", "regex": "^[A-Z0-9]+$", "weight": 0.5},
            {"name": "repetitive_chars", "regex": "(.)\1{2,}", "weight": 0.6},
            {"name": "numbered", "regex": ".*\d+$", "weight": 0.4},
            {"name": "special_chars", "regex": "[^\w\s]", "weight": 0.3},
            {"name": "short_symbols", "regex": "^[A-Za-z0-9]{1,3}$", "weight": 0.7}
        ]
    
    def _save_patterns(self):
        """Save token patterns to file"""
        try:
            # Create directory if it doesn't exist
            os.makedirs("data", exist_ok=True)
            
            # Convert list of pattern dictionaries back to a simple key-value dictionary
            patterns_dict = {}
            for pattern in self.patterns:
                patterns_dict[pattern["name"]] = pattern["regex"]
            
            with open(PATTERNS_FILE, "w") as f:
                json.dump(patterns_dict, f, indent=2)
            
            logger.debug(f"Saved {len(self.patterns)} patterns to file")
        except Exception as e:
            logger.error(f"Error saving patterns: {e}")
    
    def add_keyword(self, keyword: str):
        """Add a new memecoin keyword"""
        if keyword and keyword not in self.keywords:
            self.keywords.append(keyword)
            self._save_keywords()
            logger.info(f"Added keyword: {keyword}")
    
    def add_pattern(self, name: str, regex: str, weight: float):
        """Add a new token pattern"""
        pattern = {
            "name": name,
            "regex": regex,
            "weight": weight
        }
        
        # Check if pattern already exists (by name)
        for i, p in enumerate(self.patterns):
            if p["name"] == name:
                # Update existing pattern
                self.patterns[i] = pattern
                self._save_patterns()
                logger.info(f"Updated pattern: {name}")
                return
        
        # Add new pattern
        self.patterns.append(pattern)
        self._save_patterns()
        logger.info(f"Added pattern: {name}")
    
    def check_keyword_matches(self, text: str) -> Tuple[int, List[str]]:
        """
        Check how many memecoin keywords match the given text
        
        Args:
            text: Text to check (typically token name or symbol)
            
        Returns:
            Tuple of (match count, list of matched keywords)
        """
        if not text:
            return 0, []
        
        # Convert to lowercase for case-insensitive matching
        text_lower = text.lower()
        
        # Check for keyword matches
        matched_keywords = []
        for keyword in self.keywords:
            if keyword.lower() in text_lower:
                matched_keywords.append(keyword)
        
        return len(matched_keywords), matched_keywords
    
    def check_pattern_matches(self, text: str) -> Tuple[float, List[str]]:
        """
        Check which token patterns match the given text
        
        Args:
            text: Text to check (typically token name or symbol)
            
        Returns:
            Tuple of (total weight, list of matched pattern names)
        """
        if not text:
            return 0.0, []
        
        # Check for pattern matches
        matched_patterns = []
        total_weight = 0.0
        
        for pattern in self.patterns:
            regex = pattern["regex"]
            name = pattern["name"]
            weight = pattern["weight"]
            
            if re.search(regex, text):
                matched_patterns.append(name)
                total_weight += weight
        
        return total_weight, matched_patterns
    
    def estimate_memecoin_probability(self, token_address: str, name: str, symbol: str, metrics: Dict[str, Any]) -> Dict[str, Any]:
        """
        Estimate the probability that a token is a memecoin
        
        Args:
            token_address: Token address (can be empty)
            name: Token name
            symbol: Token symbol
            metrics: Token metrics (liquidity, market cap, etc.)
            
        Returns:
            Dictionary with probability, confidence, and classification
        """
        logger.debug(f"Analyzing token: {symbol} ({name})")
        
        # Start with base probability
        memecoin_probability = 0.5
        
        # Analyze name and symbol
        name_keyword_count, name_keywords = self.check_keyword_matches(name)
        symbol_keyword_count, symbol_keywords = self.check_keyword_matches(symbol)
        
        name_pattern_weight, name_patterns = self.check_pattern_matches(name)
        symbol_pattern_weight, symbol_patterns = self.check_pattern_matches(symbol)
        
        # Keyword match score (0-1)
        keyword_score = min(1.0, (name_keyword_count + symbol_keyword_count) / 4.0)
        
        # Pattern match score (0-1)
        pattern_score = min(1.0, (name_pattern_weight + symbol_pattern_weight) / 3.0)
        
        # Metric-based score (0-1)
        metric_score = 0.5  # Default neutral score
        
        # Market cap is a good indicator of memecoins (they often start small)
        market_cap = metrics.get("market_cap", 0)
        if 50000 <= market_cap <= 2000000:
            # Small market cap is common for new memecoins
            metric_score += 0.2
        elif 2000000 < market_cap <= 10000000:
            # Medium market cap is still common for memecoins, but less certain
            metric_score += 0.1
        elif market_cap > 10000000:
            # Large market cap is less likely for new memecoins
            metric_score -= 0.1
        
        # Liquidity is another good indicator (memecoins often have lower liquidity)
        liquidity = metrics.get("liquidity", 0)
        if 10000 <= liquidity <= 100000:
            # Low liquidity is common for new memecoins
            metric_score += 0.15
        elif 100000 < liquidity <= 500000:
            # Medium liquidity is still common for memecoins
            metric_score += 0.05
        elif liquidity > 500000:
            # High liquidity is less likely for new memecoins
            metric_score -= 0.05
        
        # Volume is another indicator (memecoins often have high volume relative to liquidity)
        volume_24h = metrics.get("volume_24h", 0)
        if volume_24h > 0 and liquidity > 0:
            volume_to_liquidity = volume_24h / liquidity
            if volume_to_liquidity > 2.0:
                # High volume relative to liquidity is common for memecoins
                metric_score += 0.15
            elif volume_to_liquidity > 1.0:
                # Moderate volume relative to liquidity
                metric_score += 0.05
        
        # Calculate final probability (weighted average)
        # Give more weight to keyword and pattern scores
        memecoin_probability = (
            keyword_score * 0.4 +
            pattern_score * 0.4 +
            metric_score * 0.2
        )
        
        # Determine classification
        classification = "unknown"
        confidence = round(abs(memecoin_probability - 0.5) * 2.0, 2)  # Convert to 0-1 scale
        
        if memecoin_probability >= 0.7:
            classification = "very_likely_memecoin"
        elif memecoin_probability >= 0.6:
            classification = "likely_memecoin"
        elif memecoin_probability >= 0.5:
            classification = "possibly_memecoin"
        elif memecoin_probability >= 0.4:
            classification = "probably_not_memecoin"
        else:
            classification = "very_unlikely_memecoin"
        
        # Construct result
        result = {
            "probability": round(memecoin_probability, 2),
            "confidence": confidence,
            "classification": classification,
            "factors": {
                "keyword_matches": {
                    "name": name_keywords,
                    "symbol": symbol_keywords,
                    "count": name_keyword_count + symbol_keyword_count,
                    "score": round(keyword_score, 2)
                },
                "pattern_matches": {
                    "name": name_patterns,
                    "symbol": symbol_patterns,
                    "weight": round(name_pattern_weight + symbol_pattern_weight, 2),
                    "score": round(pattern_score, 2)
                },
                "metrics_score": round(metric_score, 2)
            }
        }
        
        logger.debug(f"Memecoin analysis for {symbol}: probability={result['probability']}, classification={classification}")
        return result

# Singleton instance
_analyzer_instance = None

def get_memecoin_analyzer() -> MemeTokenAnalyzer:
    """Get the singleton memecoin analyzer instance"""
    global _analyzer_instance
    if _analyzer_instance is None:
        _analyzer_instance = MemeTokenAnalyzer()
    return _analyzer_instance