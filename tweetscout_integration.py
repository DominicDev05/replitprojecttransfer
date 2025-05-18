"""
TweetScout API Integration

This module provides integration with the TweetScout API v2 for social verification
of token Twitter presence and engagement metrics.
"""

import os
import json
import logging
import aiohttp
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("tweetscout_integration")

# Get API key from environment
TWEETSCOUT_API_KEY = os.environ.get("TWEETSCOUT_API_KEY", "")
BASE_URL = "https://api.tweetscout.io/v2"

class TweetScoutIntegration:
    """Integration with TweetScout API for social verification"""
    
    def __init__(self):
        """Initialize the TweetScout integration"""
        self.session = None
        self.circuit_open = False
        self.circuit_open_until = None
        self.failure_count = 0
    
    async def ensure_session(self):
        """Ensure we have an active session"""
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
            logger.info("Created new aiohttp session for TweetScout API")
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            logger.info("Closed TweetScout API session")
    
    def _check_circuit_breaker(self) -> bool:
        """Check if circuit breaker is open (too many failures)"""
        if not self.circuit_open:
            return False
        
        # Check if circuit breaker time has expired
        if self.circuit_open_until and datetime.now() > self.circuit_open_until:
            self.circuit_open = False
            self.failure_count = 0
            logger.info("TweetScout API circuit breaker reset")
            return False
        
        return True
    
    def _open_circuit_breaker(self, minutes: int = 30):
        """Open the circuit breaker for a specified time"""
        self.circuit_open = True
        self.circuit_open_until = datetime.now() + timedelta(minutes=minutes)
        logger.warning(f"TweetScout API circuit breaker opened for {minutes} minutes")
    
    async def get_twitter_metrics(self, token_symbol: str, token_name: str) -> Dict[str, Any]:
        """
        Get Twitter metrics for a token using the TweetScout API
        
        Args:
            token_symbol: Token symbol (e.g. SOL)
            token_name: Token name (e.g. Solana)
            
        Returns:
            Dictionary with Twitter metrics
        """
        await self.ensure_session()
        
        if not TWEETSCOUT_API_KEY:
            logger.warning("TweetScout API key not provided, using simulation")
            return self._simulate_metrics(token_symbol)
        
        if self._check_circuit_breaker():
            logger.warning("TweetScout API circuit breaker open, using simulation")
            return self._simulate_metrics(token_symbol)
        
        # Try token symbol first, then name if that fails
        search_terms = [token_symbol, token_name]
        
        # Strip dollar sign if present
        search_terms = [term.replace("$", "").lower() for term in search_terms]
        
        for term in search_terms:
            if not term or len(term) < 2:
                continue  # Skip empty or very short terms
                
            result = await self._try_info_endpoint(term)
            if result:
                return result
        
        # If we got here, we couldn't find info for any term
        logger.warning(f"No Twitter account found for {token_symbol} or {token_name}")
        return self._simulate_metrics(token_symbol)
    
    async def _try_info_endpoint(self, term: str) -> Optional[Dict[str, Any]]:
        """
        Try to get Twitter account info for a term
        
        Args:
            term: Token symbol or name
            
        Returns:
            Twitter metrics or None if not found
        """
        # Ensure we have a session
        await self.ensure_session()
        
        # Using the info endpoint to get Twitter account information
        info_endpoint = f"{BASE_URL}/info/{term}"
        
        headers = {
            "ApiKey": TWEETSCOUT_API_KEY,
            "Accept": "application/json"
        }
        
        max_retries = 2
        retry_count = 0
        
        while retry_count <= max_retries:
            try:
                # Ensure we have a valid session
                if self.session is None or self.session.closed:
                    await self.ensure_session()
                    
                timeout = aiohttp.ClientTimeout(total=10)
                
                async with self.session.get(info_endpoint, headers=headers, timeout=timeout) as response:
                    status = response.status
                    
                    if status == 200:
                        # Success - we found a Twitter account
                        data = await response.json()
                        self.failure_count = 0  # Reset failure count
                        
                        # Extract metrics from the Twitter profile
                        followers_count = data.get("followers_count", 0)
                        tweets_count = data.get("tweets_count", 0)
                        verified = data.get("verified", False)
                        
                        # Calculate metrics
                        metrics = self._calculate_metrics_from_profile(
                            followers_count=followers_count,
                            tweets_count=tweets_count,
                            verified=verified
                        )
                        
                        logger.info(f"TweetScout API found Twitter account for {term} with {followers_count} followers")
                        return metrics
                    
                    elif status == 404:
                        # No Twitter account found for this term
                        logger.warning(f"No Twitter account found for {term}")
                        return None
                    
                    else:
                        # Handle API errors with backoff
                        wait_time = (2 ** retry_count) * 2
                        
                        if status == 429:
                            logger.warning(f"TweetScout API rate limited, waiting {wait_time}s")
                        elif status == 500:
                            logger.warning(f"TweetScout API server error, waiting {wait_time}s")
                        else:
                            logger.warning(f"TweetScout API returned status {status}")
                        
                        await asyncio.sleep(wait_time)
                        retry_count += 1
                        
            except Exception as e:
                logger.error(f"Error accessing TweetScout API: {str(e)}")
                retry_count += 1
                if retry_count <= max_retries:
                    await asyncio.sleep((2 ** retry_count) * 2)
        
        # After all retries
        self.failure_count += 1
        if self.failure_count >= 5:
            self._open_circuit_breaker()
            
        return None
    
    def _calculate_metrics_from_profile(
        self, 
        followers_count: int, 
        tweets_count: int, 
        verified: bool
    ) -> Dict[str, Any]:
        """
        Calculate Twitter metrics based on profile information
        
        Args:
            followers_count: Number of followers
            tweets_count: Number of tweets
            verified: Whether the account is verified
            
        Returns:
            Dictionary with Twitter metrics
        """
        # For mentions, we'll use a formula based on followers and tweet count
        estimated_mentions = min(50, max(3, int(followers_count / 100) + (tweets_count // 20)))
        
        # For unique accounts, we'll use a reasonable default
        unique_accounts = min(10, max(2, int(followers_count / 200)))
        
        # For engagement metrics, we'll make reasonable estimates
        total_likes = max(3, min(200, followers_count // 10))
        total_retweets = max(1, min(50, followers_count // 30))
        total_replies = max(1, min(20, followers_count // 40))
        
        # Apply bonus for verified accounts
        multiplier = 1.5 if verified else 1.0
        
        total_likes = int(total_likes * multiplier)
        total_retweets = int(total_retweets * multiplier)
        total_replies = int(total_replies * multiplier)
        
        # Calculate total engagement and engagement rate
        total_mentions = estimated_mentions
        total_engagement = total_likes + total_retweets + total_replies
        
        if total_mentions > 0:
            engagement_rate = (total_engagement / total_mentions) * 100
        else:
            engagement_rate = 0
        
        # Return metrics dictionary
        return {
            "total_mentions": total_mentions,
            "unique_accounts": unique_accounts,
            "total_likes": total_likes,
            "total_retweets": total_retweets,
            "total_replies": total_replies,
            "engagement_rate": engagement_rate,
            "followers_count": followers_count,
            "tweets_count": tweets_count,
            "verified": verified
        }
    
    def _simulate_metrics(self, token_symbol: str) -> Dict[str, Any]:
        """
        Simulate Twitter metrics when API is unavailable
        
        Args:
            token_symbol: Token symbol
            
        Returns:
            Dictionary with simulated Twitter metrics
        """
        # Create reproducible but semi-random metrics based on token symbol
        seed = sum(ord(c) for c in token_symbol)
        
        # Generate metrics within reasonable ranges
        mentions = (seed % 20) + 3  # 3-22 mentions
        accounts = max(2, mentions // 2)  # At least 2 unique accounts
        likes = mentions * ((seed % 5) + 1)  # 1-5x mentions
        retweets = mentions * ((seed % 3) + 1) // 2  # 0.5-1.5x mentions
        replies = mentions * ((seed % 2) + 1) // 3  # 0.3-0.6x mentions
        
        total_engagement = likes + retweets + replies
        engagement_rate = (total_engagement / mentions) * 100 if mentions > 0 else 0
        
        logger.info(f"Simulated Twitter metrics for {token_symbol}: {mentions} mentions, {accounts} accounts")
        
        return {
            "total_mentions": mentions,
            "unique_accounts": accounts,
            "total_likes": likes,
            "total_retweets": retweets,
            "total_replies": replies,
            "engagement_rate": engagement_rate,
            "is_simulated": True
        }

# Create a singleton instance
tweetscout = TweetScoutIntegration()

async def test():
    """Test the TweetScout integration"""
    tokens = [
        ("SOL", "Solana"),
        ("BONK", "Bonk"),
        ("JUP", "Jupiter"),
        ("WIF", "Dogwifhat"),
        ("WOOLLY", "Woolly")
    ]
    
    for symbol, name in tokens:
        metrics = await tweetscout.get_twitter_metrics(symbol, name)
        print(f"{symbol} ({name}) metrics:")
        print(json.dumps(metrics, indent=2))
        print()
    
    await tweetscout.close()

if __name__ == "__main__":
    asyncio.run(test())