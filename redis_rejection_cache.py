#!/usr/bin/env python3
"""
Redis Rejection Caching System

ENHANCEMENT: Prevents requeue of rejected tokens using Redis cache
When rejecting, write redis.set(f"token:{address}:rejected","1",ex=86400)
Before processing, skip if key exists.
"""

import os
import logging
from typing import Optional

logger = logging.getLogger(__name__)

class RedisRejectionCache:
    """
    Redis-based rejection caching to prevent reprocessing rejected tokens
    """
    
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
            logger.info("✅ Redis rejection cache enabled")
            
        except ImportError:
            logger.warning("⚠️ Redis not installed - rejection cache disabled")
            self._init_fallback_cache()
        except Exception as e:
            logger.warning(f"⚠️ Redis connection failed - using fallback cache: {e}")
            self._init_fallback_cache()
    
    def _init_fallback_cache(self):
        """Initialize in-memory fallback cache when Redis unavailable"""
        self.fallback_cache = {}
        import time
        self.fallback_cache_timestamps = {}
        logger.info("✅ Fallback in-memory rejection cache enabled")
    
    def mark_token_rejected(self, token_address: str, reason: str = "rejected") -> bool:
        """
        ENHANCEMENT: Mark token as rejected with 24-hour expiration
        
        Args:
            token_address: Token address to mark as rejected
            reason: Rejection reason
            
        Returns:
            True if successfully cached, False otherwise
        """
        try:
            if self.cache_enabled and self.redis_client:
                # Redis caching with 24-hour expiration
                cache_key = f"token:{token_address}:rejected"
                self.redis_client.set(cache_key, "1", ex=86400)  # 24 hours
                logger.info(f"✅ REDIS_CACHE: Marked {token_address[:8]}... as rejected for 24h")
                return True
            else:
                # Fallback to in-memory cache
                import time
                self.fallback_cache[token_address] = True
                self.fallback_cache_timestamps[token_address] = time.time()
                logger.info(f"✅ FALLBACK_CACHE: Marked {token_address[:8]}... as rejected")
                return True
                
        except Exception as e:
            logger.error(f"❌ Failed to cache rejection for {token_address[:8]}...: {e}")
            return False
    
    def is_token_rejected(self, token_address: str) -> bool:
        """
        Check if token is in rejection cache
        
        Args:
            token_address: Token address to check
            
        Returns:
            True if token is cached as rejected, False otherwise
        """
        try:
            if self.cache_enabled and self.redis_client:
                # Check Redis cache
                cache_key = f"token:{token_address}:rejected"
                result = self.redis_client.get(cache_key)
                if result:
                    logger.info(f"🚫 REDIS_CACHE_HIT: {token_address[:8]}... already rejected")
                    return True
            else:
                # Check fallback cache with expiration
                import time
                if token_address in self.fallback_cache:
                    timestamp = self.fallback_cache_timestamps.get(token_address, 0)
                    if time.time() - timestamp < 86400:  # 24 hours
                        logger.info(f"🚫 FALLBACK_CACHE_HIT: {token_address[:8]}... already rejected")
                        return True
                    else:
                        # Expired - remove from cache
                        del self.fallback_cache[token_address]
                        del self.fallback_cache_timestamps[token_address]
            
            return False
            
        except Exception as e:
            logger.error(f"❌ Failed to check rejection cache for {token_address[:8]}...: {e}")
            return False
    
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
                self.redis_client.delete(cache_key)
                logger.info(f"✅ REDIS_CLEAR: Cleared rejection for {token_address[:8]}...")
            else:
                if token_address in self.fallback_cache:
                    del self.fallback_cache[token_address]
                    del self.fallback_cache_timestamps[token_address]
                logger.info(f"✅ FALLBACK_CLEAR: Cleared rejection for {token_address[:8]}...")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to clear rejection cache for {token_address[:8]}...: {e}")
            return False

# Global singleton instance
rejection_cache = RedisRejectionCache()

def mark_token_rejected(token_address: str, reason: str = "rejected") -> bool:
    """Mark token as rejected for 24 hours"""
    return rejection_cache.mark_token_rejected(token_address, reason)

def is_token_rejected(token_address: str) -> bool:
    """Check if token is in rejection cache"""
    return rejection_cache.is_token_rejected(token_address)

def clear_token_rejection(token_address: str) -> bool:
    """Clear token from rejection cache"""
    return rejection_cache.clear_token_rejection(token_address)