#!/usr/bin/env python3
"""
Redis Rejection Caching System - PROGRESSIVE TIMEOUTS

ENHANCEMENT: Prevents requeue of rejected tokens using progressive rejection timeouts
- 1st rejection: 15 minutes
- 2nd rejection: 15 minutes (another 15 minutes)
- 3rd rejection: 1 hour
- 4th+ rejection: 4 hours

This allows good tokens that don't initially match all criteria to be retried.
"""

import os
import json
import logging
import time
from typing import Optional, Tuple

logger = logging.getLogger(__name__)

class RedisRejectionCache:
    """
    Redis-based rejection caching with progressive timeouts
    """
    
    # Progressive timeout durations in seconds
    TIMEOUT_DURATIONS = {
        1: 900,      # 1st rejection: 15 minutes
        2: 900,      # 2nd rejection: 15 minutes
        3: 3600,     # 3rd rejection: 1 hour
        4: 14400,    # 4th+ rejection: 4 hours (default)
    }
    
    def __init__(self):
        """Initialize Redis client if available"""
        self.redis_client = None
        self.cache_enabled = False
        
        try:
            import redis
            
            # Try to connect to Redis (if available)
            redis_url = os.environ.get('REDIS_URL', 'redis://localhost:6379')
            self.redis_client = redis.from_url(redis_url, decode_responses=True)
            
            # Test connection
            self.redis_client.ping()
            self.cache_enabled = True
            logger.info("✅ Redis rejection cache enabled with PROGRESSIVE TIMEOUTS")
            
        except ImportError:
            logger.warning("⚠️ Redis not installed - rejection cache disabled")
            self._init_fallback_cache()
        except Exception as e:
            logger.warning(f"⚠️ Redis connection failed - using fallback cache: {e}")
            self._init_fallback_cache()
    
    def _init_fallback_cache(self):
        """Initialize in-memory fallback cache when Redis unavailable"""
        # Store as {address: {'count': int, 'expires_at': float}}
        self.fallback_cache = {}
        logger.info("✅ Fallback in-memory rejection cache enabled with PROGRESSIVE TIMEOUTS")
    
    def _get_timeout_duration(self, rejection_count: int) -> int:
        """
        Get timeout duration based on rejection count
        
        Args:
            rejection_count: Number of times token has been rejected
            
        Returns:
            Timeout duration in seconds
        """
        # Use timeout for rejection count, default to 4h for 4+ rejections
        return self.TIMEOUT_DURATIONS.get(rejection_count, 14400)
    
    def _get_rejection_count(self, token_address: str) -> int:
        """
        Get current rejection count for a token
        
        Args:
            token_address: Token address
            
        Returns:
            Current rejection count
        """
        try:
            if self.cache_enabled and self.redis_client:
                count_key = f"token:{token_address}:rejection_count"
                count = self.redis_client.get(count_key)
                return int(count) if count else 0
            else:
                data = self.fallback_cache.get(token_address, {})
                return data.get('count', 0)
        except Exception as e:
            logger.error(f"❌ Failed to get rejection count: {e}")
            return 0
    
    def mark_token_rejected(self, token_address: str, reason: str = "rejected") -> bool:
        """
        ENHANCEMENT: Mark token as rejected with progressive timeout
        
        Args:
            token_address: Token address to mark as rejected
            reason: Rejection reason
            
        Returns:
            True if successfully cached, False otherwise
        """
        try:
            # Get current rejection count
            current_count = self._get_rejection_count(token_address)
            new_count = current_count + 1
            
            # Get timeout duration for this rejection count
            timeout_seconds = self._get_timeout_duration(new_count)
            timeout_minutes = timeout_seconds / 60
            
            if self.cache_enabled and self.redis_client:
                # Redis caching with progressive timeout
                cache_key = f"token:{token_address}:rejected"
                count_key = f"token:{token_address}:rejection_count"
                
                # Store rejection marker with expiration
                self.redis_client.set(cache_key, str(new_count), ex=timeout_seconds)
                
                # Store rejection count (expires with rejection marker)
                self.redis_client.set(count_key, str(new_count), ex=timeout_seconds)
                
                logger.info(f"✅ REDIS_CACHE: {token_address[:8]}... rejection #{new_count} - cached for {timeout_minutes:.0f}min")
                return True
            else:
                # Fallback to in-memory cache
                expires_at = time.time() + timeout_seconds
                self.fallback_cache[token_address] = {
                    'count': new_count,
                    'expires_at': expires_at
                }
                logger.info(f"✅ FALLBACK_CACHE: {token_address[:8]}... rejection #{new_count} - cached for {timeout_minutes:.0f}min")
                return True
                
        except Exception as e:
            logger.error(f"❌ Failed to cache rejection for {token_address[:8]}...: {e}")
            return False
    
    def is_token_rejected(self, token_address: str) -> Tuple[bool, int]:
        """
        Check if token is in rejection cache
        
        Args:
            token_address: Token address to check
            
        Returns:
            Tuple of (is_rejected, rejection_count)
        """
        try:
            if self.cache_enabled and self.redis_client:
                # Check Redis cache
                cache_key = f"token:{token_address}:rejected"
                result = self.redis_client.get(cache_key)
                if result:
                    rejection_count = int(result)
                    logger.info(f"🚫 REDIS_CACHE_HIT: {token_address[:8]}... already rejected (count: {rejection_count})")
                    return True, rejection_count
            else:
                # Check fallback cache with expiration
                if token_address in self.fallback_cache:
                    data = self.fallback_cache[token_address]
                    expires_at = data.get('expires_at', 0)
                    rejection_count = data.get('count', 0)
                    
                    if time.time() < expires_at:
                        logger.info(f"🚫 FALLBACK_CACHE_HIT: {token_address[:8]}... already rejected (count: {rejection_count})")
                        return True, rejection_count
                    else:
                        # Expired - remove from cache
                        del self.fallback_cache[token_address]
            
            return False, 0
            
        except Exception as e:
            logger.error(f"❌ Failed to check rejection cache for {token_address[:8]}...: {e}")
            return False, 0
    
    def clear_token_rejection(self, token_address: str) -> bool:
        """
        Clear token from rejection cache (for manual override)
        
        Args:
            token_address: Token address to clear
            
        Returns:
            True if successfully cleared, False otherwise
        """
        try:
            if self.cache_enabled and self.redis_client:
                cache_key = f"token:{token_address}:rejected"
                count_key = f"token:{token_address}:rejection_count"
                self.redis_client.delete(cache_key)
                self.redis_client.delete(count_key)
                logger.info(f"✅ REDIS_CLEAR: Cleared rejection for {token_address[:8]}...")
            else:
                if token_address in self.fallback_cache:
                    del self.fallback_cache[token_address]
                logger.info(f"✅ FALLBACK_CLEAR: Cleared rejection for {token_address[:8]}...")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to clear rejection cache for {token_address[:8]}...: {e}")
            return False

# Global singleton instance
rejection_cache = RedisRejectionCache()

def mark_token_rejected(token_address: str, reason: str = "rejected") -> bool:
    """Mark token as rejected with progressive timeout"""
    return rejection_cache.mark_token_rejected(token_address, reason)

def is_token_rejected(token_address: str) -> Tuple[bool, int]:
    """Check if token is in rejection cache - returns (is_rejected, rejection_count)"""
    return rejection_cache.is_token_rejected(token_address)

def clear_token_rejection(token_address: str) -> bool:
    """Clear token from rejection cache"""
    return rejection_cache.clear_token_rejection(token_address)