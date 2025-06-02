#!/usr/bin/env python3
"""
Meta Trend Matcher

Identifies tokens that align with current trending narratives and meme cycles.
Provides narrative boost scoring for the sniper decision system.
"""

import logging
from typing import Dict, List, Any, Optional

logger = logging.getLogger(__name__)

class MetaTrendMatcher:
    """
    Analyzes tokens for alignment with trending narratives and meta trends.
    """
    
    def __init__(self):
        """Initialize the meta trend matcher"""
        # Current trending keywords (updated regularly based on market cycles)
        self.trending_keywords = [
            "trump", "ai", "pepe", "memegpt", "zombie", "solana", "anime", 
            "president", "elon", "biden", "doge", "pink", "maga", "barbie", 
            "cooking", "terrific", "cat", "dog", "frog", "moon", "rocket",
            "diamond", "hodl", "lambo", "chad", "based", "wojak", "apu"
        ]
        
        # Narrative categories with different boost values
        self.narrative_categories = {
            "political": ["trump", "biden", "president", "maga", "election"],
            "tech": ["ai", "memegpt", "robot", "neural", "chat", "gpt"],
            "classic_meme": ["pepe", "doge", "wojak", "apu", "chad"],
            "animal": ["cat", "dog", "frog", "monkey", "hamster", "bird"],
            "cultural": ["anime", "barbie", "zombie", "pink", "cooking"],
            "crypto_native": ["solana", "diamond", "hodl", "lambo", "moon", "rocket"]
        }
        
        logger.info("Meta Trend Matcher initialized with trending keywords")
    
    def analyze_narrative_fit(self, token_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze how well a token fits current trending narratives.
        
        Args:
            token_data: Token information including name, symbol, social data
            
        Returns:
            Dictionary with narrative analysis and boost score
        """
        try:
            token_name = token_data.get("name", "").lower()
            token_symbol = token_data.get("symbol", "").lower()
            social_data = token_data.get("social", {})
            
            # Extract social content for analysis
            social_content = []
            if isinstance(social_data, dict) and "details" in social_data:
                details = social_data["details"]
                if isinstance(details, dict) and "tweets" in details:
                    tweets = details["tweets"]
                    if isinstance(tweets, list):
                        for tweet in tweets[:10]:  # Analyze top 10 tweets
                            if isinstance(tweet, dict) and "text" in tweet:
                                social_content.append(tweet["text"].lower())
            
            # Analyze narrative matches
            matches = self._find_narrative_matches(token_name, token_symbol, social_content)
            
            # Calculate narrative boost score
            boost_score = self._calculate_narrative_boost(matches)
            
            # Generate narrative reasoning
            narrative_reasons = self._generate_narrative_reasons(matches)
            
            return {
                "narrative_boost": boost_score,
                "matched_categories": list(matches.keys()),
                "matched_keywords": [kw for cat_matches in matches.values() for kw in cat_matches],
                "narrative_reasons": narrative_reasons,
                "meta_alignment": "strong" if boost_score >= 10 else "moderate" if boost_score >= 5 else "weak"
            }
            
        except Exception as e:
            logger.error(f"Error in narrative analysis: {e}")
            return {
                "narrative_boost": 0,
                "matched_categories": [],
                "matched_keywords": [],
                "narrative_reasons": [],
                "meta_alignment": "none"
            }
    
    def _find_narrative_matches(self, token_name: str, token_symbol: str, social_content: List[str]) -> Dict[str, List[str]]:
        """
        Find which narrative categories and keywords match the token.
        """
        matches = {}
        
        # Check each narrative category
        for category, keywords in self.narrative_categories.items():
            category_matches = []
            
            for keyword in keywords:
                # Check token name
                if keyword in token_name:
                    category_matches.append(keyword)
                # Check token symbol
                elif keyword in token_symbol:
                    category_matches.append(keyword)
                # Check social content
                elif any(keyword in content for content in social_content):
                    category_matches.append(keyword)
            
            if category_matches:
                matches[category] = list(set(category_matches))  # Remove duplicates
        
        return matches
    
    def _calculate_narrative_boost(self, matches: Dict[str, List[str]]) -> int:
        """
        Calculate narrative boost score based on matches.
        """
        boost_score = 0
        
        # Base scoring by category
        category_values = {
            "political": 15,      # High boost for political narratives
            "tech": 12,          # AI/tech trends are strong
            "classic_meme": 10,   # Established meme value
            "animal": 8,         # Animal memes are popular
            "cultural": 6,       # Cultural references
            "crypto_native": 5   # Crypto-specific terms
        }
        
        for category, keywords in matches.items():
            base_value = category_values.get(category, 3)
            # Multiply by number of matching keywords (capped at 3)
            keyword_multiplier = min(len(keywords), 3)
            boost_score += base_value * keyword_multiplier
        
        # Cap maximum boost at 20
        return min(boost_score, 20)
    
    def _generate_narrative_reasons(self, matches: Dict[str, List[str]]) -> List[str]:
        """
        Generate bullish narrative reasons based on matches.
        """
        reasons = []
        
        if "political" in matches:
            reasons.append("Aligned with political meme trend")
        if "tech" in matches:
            reasons.append("Riding AI/tech narrative wave")
        if "classic_meme" in matches:
            reasons.append("Classic meme with proven appeal")
        if "animal" in matches:
            reasons.append("Animal meme with viral potential")
        if len(matches) >= 2:
            reasons.append("Multi-narrative convergence")
        
        return reasons[:2]  # Return top 2 reasons
    
    def get_trending_keywords(self) -> List[str]:
        """
        Get current list of trending keywords.
        """
        return self.trending_keywords.copy()
    
    def update_trending_keywords(self, new_keywords: List[str]) -> None:
        """
        Update trending keywords list.
        """
        self.trending_keywords = new_keywords
        logger.info(f"Updated trending keywords: {len(new_keywords)} keywords")

# Global instance
meta_matcher = MetaTrendMatcher()