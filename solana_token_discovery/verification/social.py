"""
Social Verification Module

This module analyzes social media presence and community interest for tokens,
particularly focusing on Twitter mentions and engagement.
"""

import os
import time
import json
import logging
from typing import Dict, List, Any, Optional, Tuple

from solana_token_discovery.api.tweetscout.client import TweetScoutAPIClient

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("social_verification")

class SocialVerification:
    def __init__(self):
        """Initialize social verification component"""
        self.tweetscout_client = TweetScoutAPIClient()
        self.min_social_score = 10  # Lowered from 20 to catch early pump.fun tokens
        self.min_mentions = 1  # Lowered from 3 to catch emerging narratives
        self.session = None
        self.cache = {}
        self.cache_file = "social_cache/social_verification.json"
        self.last_cache_save = 0
        self.cache_save_interval = 300  # 5 minutes
        self._load_cache()

    def _load_cache(self) -> None:
        """Load cache from file"""
        try:
            if os.path.exists(self.cache_file):
                with open(self.cache_file, "r") as f:
                    self.cache = json.load(f)
                logger.info(f"Loaded social cache with {len(self.cache)} entries")
        except Exception as e:
            logger.error(f"Error loading social cache: {str(e)}")

    def _save_cache(self) -> None:
        """Save cache to file"""
        try:
            # Create directory if it doesn't exist
            os.makedirs(os.path.dirname(self.cache_file), exist_ok=True)

            with open(self.cache_file, "w") as f:
                json.dump(self.cache, f)
            self.last_cache_save = time.time()
            logger.info(f"Saved social cache with {len(self.cache)} entries")
        except Exception as e:
            logger.error(f"Error saving social cache: {str(e)}")

    async def verify_token_social(self, token_data: Dict[str, Any]) -> Tuple[bool, Dict[str, Any]]:
        """Verify social metrics for a single token"""
        try:
            token_name = token_data.get('name', '')
            token_symbol = token_data.get('symbol', '')

            logger.info(f"Verifying social metrics for {token_name} ({token_symbol})")

            try:
                logger.info(f"Calling TweetScout API for {token_symbol}")
                social_metrics = await self.tweetscout_client.calculate_social_score(token_symbol)
                
                if not social_metrics:
                    logger.info(f"No social data found for {token_symbol}")
                    return False, {"error": "No social data", "score": 0}
                    
                logger.info(f"Received TweetScout response for {token_symbol}: {social_metrics}")
                
            except Exception as e:
                logger.error(f"TweetScout API error for {token_symbol}: {str(e)}")
                return False, {"error": f"API error: {str(e)}", "score": 0}

            # Calculate final social score
            social_score = social_metrics.get('total_social_score', 0)
            mention_count = social_metrics.get('mention_count_24h', 0)

            # Determine if token passes verification
            is_viable = (social_score >= self.min_social_score and 
                        mention_count >= self.min_mentions)

            details = {
                "social_score": social_score,
                "mention_count_24h": mention_count,
                "engagement_24h": social_metrics.get('engagement_24h', 0),
                "sentiment_score": social_metrics.get('sentiment_score', 0),
                "momentum_score": social_metrics.get('momentum_score', 0),
                "viral_score": social_metrics.get('viral_score', 0)
            }

            status = "✅ PASS" if is_viable else "❌ FAIL"
            logger.info(f"Social verification for {token_symbol}: {status} (Score: {social_score}/100)")

            return is_viable, details

        except Exception as e:
            logger.error(f"Error in social verification for {token_data.get('symbol', '')}: {e}")
            return False, {"error": str(e), "score": 0}

    async def verify_tokens(self, tokens: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        """Verify multiple tokens"""
        result = {
            "passed": [],
            "rejected": []
        }

        for token in tokens:
            is_viable, details = await self.verify_token_social(token)
            token["social"] = details

            if is_viable:
                result["passed"].append(token)
            else:
                result["rejected"].append(token)

        return result

    async def close(self):
        """Close any open connections"""
        if self.session and not self.session.closed:
            await self.session.close()