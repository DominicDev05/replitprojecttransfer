#!/usr/bin/env python3
"""
Pipeline Integration Fix

This module addresses integration issues in the token discovery pipeline:
1. Fixed asyncio event loop issues
2. Resource cleanup and management
3. Session pooling for better performance
4. Efficient duplicate handling
"""

import os
import sys
import time
import json
import asyncio
import logging
from typing import Dict, List, Any, Optional, Set, Union
from pathlib import Path
import sqlite3
from datetime import datetime, timedelta
import signal

# Import aiohttp for async requests
try:
    import aiohttp
except ImportError:
    logging.error("aiohttp not found. Please install it with 'pip install aiohttp'")
    sys.exit(1)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("pipeline_integration.log")
    ]
)
logger = logging.getLogger(__name__)

# Constants
DB_PATH = "token_registry.db"
MAX_CONCURRENCY = 5
TOKEN_CACHE_DIR = "token_cache"

class TokenRegistry:
    """
    Persistent token registry using SQLite for efficient duplicate detection
    """
    
    def __init__(self, db_path=DB_PATH, reset_cache=False):
        """
        Initialize token registry
        
        Args:
            db_path: Path to SQLite database
            reset_cache: Whether to reset the cache for testing
        """
        self.db_path = db_path
        self.conn = None
        self.memory_cache = set()  # Fast in-memory cache
        self.max_memory_cache = 10000
        self.reset_cache = reset_cache
        
        # Initialize database
        self._init_db()
    
    def _init_db(self):
        """Initialize database tables"""
        try:
            # Create db directory if needed
            os.makedirs(os.path.dirname(self.db_path) or '.', exist_ok=True)
            
            # Connect to database
            self.conn = sqlite3.connect(self.db_path)
            cursor = self.conn.cursor()
            
            # If reset requested, drop the tokens table
            if self.reset_cache:
                logger.warning("Resetting token registry as requested")
                cursor.execute("DROP TABLE IF EXISTS tokens")
                self.conn.commit()
            
            # Create tokens table if not exists
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS tokens (
                address TEXT PRIMARY KEY,
                first_seen REAL,
                last_seen REAL,
                source TEXT,
                metadata TEXT
            )
            """)
            
            # Create index for faster queries
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_first_seen ON tokens(first_seen)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_last_seen ON tokens(last_seen)")
            
            # Commit changes
            self.conn.commit()
            
            # Preload recent tokens to memory cache if not resetting
            if not self.reset_cache:
                self._preload_cache()
            
            logger.info(f"Initialized token registry at {self.db_path}")
            
        except sqlite3.Error as e:
            logger.error(f"Database error: {e}")
            if self.conn:
                self.conn.close()
            self.conn = None
    
    def _preload_cache(self):
        """Preload recent tokens to memory cache"""
        try:
            if not self.conn:
                return
                
            cursor = self.conn.cursor()
            
            # Get recent tokens (last 24 hours)
            yesterday = time.time() - (24 * 60 * 60)
            cursor.execute("SELECT address FROM tokens WHERE last_seen > ? LIMIT ?", 
                         (yesterday, self.max_memory_cache))
            
            # Add to memory cache
            for row in cursor.fetchall():
                self.memory_cache.add(row[0])
                
            logger.info(f"Preloaded {len(self.memory_cache)} tokens to memory cache")
            
        except sqlite3.Error as e:
            logger.error(f"Error preloading cache: {e}")
    
    def contains(self, token_address: str) -> bool:
        """
        Check if token has been seen before
        
        Args:
            token_address: Token address
            
        Returns:
            True if token in registry
        """
        # Check memory cache first (fast)
        if token_address in self.memory_cache:
            return True
        
        # Check database (slower)
        try:
            if not self.conn:
                return False
                
            cursor = self.conn.cursor()
            cursor.execute("SELECT 1 FROM tokens WHERE address = ? LIMIT 1", (token_address,))
            
            exists = cursor.fetchone() is not None
            
            # Add to memory cache if found
            if exists:
                self.memory_cache.add(token_address)
                
                # Update last_seen timestamp
                cursor.execute("UPDATE tokens SET last_seen = ? WHERE address = ?",
                             (time.time(), token_address))
                self.conn.commit()
            
            return exists
            
        except sqlite3.Error as e:
            logger.error(f"Error checking token: {e}")
            return False
    
    def add(self, token_address: str, source: str = "unknown", metadata: Optional[Dict] = None) -> None:
        """
        Add token to registry
        
        Args:
            token_address: Token address
            source: Token source
            metadata: Optional token metadata
        """
        # Add to memory cache
        self.memory_cache.add(token_address)
        
        # Limit memory cache size
        if len(self.memory_cache) > self.max_memory_cache:
            # Remove random element (approximates LRU)
            self.memory_cache.pop()
        
        # Add to database
        try:
            if not self.conn:
                return
                
            cursor = self.conn.cursor()
            now = time.time()
            
            # Convert metadata to JSON if provided
            metadata_json = json.dumps(metadata) if metadata else None
            
            # Insert or update token
            cursor.execute("""
            INSERT OR REPLACE INTO tokens (address, first_seen, last_seen, source, metadata)
            VALUES (?, COALESCE((SELECT first_seen FROM tokens WHERE address = ?), ?), ?, ?, ?)
            """, (token_address, token_address, now, now, source, metadata_json))
            
            self.conn.commit()
            
        except sqlite3.Error as e:
            logger.error(f"Error adding token: {e}")
    
    def cleanup(self, max_age_days: int = 30) -> int:
        """
        Remove old tokens from registry
        
        Args:
            max_age_days: Maximum age in days
            
        Returns:
            Number of tokens removed
        """
        try:
            if not self.conn:
                return 0
                
            cursor = self.conn.cursor()
            
            # Calculate cutoff time
            cutoff = time.time() - (max_age_days * 24 * 60 * 60)
            
            # Delete old tokens
            cursor.execute("DELETE FROM tokens WHERE last_seen < ?", (cutoff,))
            
            removed = cursor.rowcount
            self.conn.commit()
            
            logger.info(f"Removed {removed} old tokens from registry")
            
            return removed
            
        except sqlite3.Error as e:
            logger.error(f"Error cleaning up registry: {e}")
            return 0
    
    def count(self) -> Dict[str, Union[int, Dict[str, int]]]:
        """
        Get token counts
        
        Returns:
            Dictionary with count statistics
        """
        try:
            if not self.conn:
                return {"total": 0, "recent": 0}
                
            cursor = self.conn.cursor()
            
            # Get total count
            cursor.execute("SELECT COUNT(*) FROM tokens")
            total = cursor.fetchone()[0]
            
            # Get recent count (last 24 hours)
            yesterday = time.time() - (24 * 60 * 60)
            cursor.execute("SELECT COUNT(*) FROM tokens WHERE last_seen > ?", (yesterday,))
            recent = cursor.fetchone()[0]
            
            # Get source breakdown
            cursor.execute("SELECT source, COUNT(*) FROM tokens GROUP BY source")
            sources = {row[0]: row[1] for row in cursor.fetchall()}
            
            return {
                "total": total,
                "recent": recent,
                "by_source": sources
            }
            
        except sqlite3.Error as e:
            logger.error(f"Error counting tokens: {e}")
            return {"total": 0, "recent": 0}
    
    def is_token_processed(self, token_address: str) -> bool:
        """
        Alias for contains() to maintain API compatibility
        
        Args:
            token_address: Token address
            
        Returns:
            True if token has been processed before
        """
        return self.contains(token_address)
    
    def add_token(self, token_address: str, source: str = "unknown", metadata: Optional[Dict] = None) -> None:
        """
        Alias for add() to maintain API compatibility
        
        Args:
            token_address: Token address
            source: Token source
            metadata: Optional token metadata
        """
        return self.add(token_address, source, metadata)
        
    def close(self):
        """Close database connection"""
        if self.conn:
            try:
                self.conn.commit()
                self.conn.close()
                self.conn = None
            except sqlite3.Error as e:
                logger.error(f"Error closing database: {e}")

class SessionManager:
    """
    Global session manager to prevent session leaks
    """
    
    def __init__(self):
        """Initialize session manager"""
        self.sessions = {}
        self.last_used = {}
        self.max_idle_time = 300  # seconds
    
    async def get_session(self, name: str) -> aiohttp.ClientSession:
        """
        Get or create a session
        
        Args:
            name: Session name
            
        Returns:
            Active aiohttp session
        """
        # Check if session exists and is active
        session = self.sessions.get(name)
        
        if session is None or session.closed:
            # Create new session
            timeout = aiohttp.ClientTimeout(total=30, connect=10)
            session = aiohttp.ClientSession(timeout=timeout)
            self.sessions[name] = session
            
        # Update last used time
        self.last_used[name] = time.time()
        
        return session
    
    async def cleanup_idle(self) -> int:
        """
        Close idle sessions
        
        Returns:
            Number of sessions closed
        """
        now = time.time()
        closed = 0
        
        for name, last_time in list(self.last_used.items()):
            if now - last_time > self.max_idle_time:
                # Close idle session
                session = self.sessions.pop(name, None)
                if session and not session.closed:
                    await session.close()
                    closed += 1
                
                # Remove from last used
                del self.last_used[name]
        
        return closed
    
    async def close_all(self):
        """Close all sessions"""
        for name, session in list(self.sessions.items()):
            if session and not session.closed:
                await session.close()
                
        self.sessions.clear()
        self.last_used.clear()

class PipelineIntegrationFix:
    """
    Fixes integration issues in the token discovery pipeline
    """
    
    def __init__(self):
        """Initialize pipeline integration fix"""
        # Create singleton instances
        self.token_registry = TokenRegistry()
        self.session_manager = SessionManager()
        
        # Create cache directory
        os.makedirs(TOKEN_CACHE_DIR, exist_ok=True)
        
        # Concurrency control
        self.semaphore = asyncio.Semaphore(MAX_CONCURRENCY)
        
        # Cancellation support
        self.tasks = set()
        self.should_stop = False
    
    async def run_task_with_limits(self, coro, *args, **kwargs):
        """
        Run a task with concurrency limits and tracking
        
        Args:
            coro: Coroutine to run
            *args, **kwargs: Arguments for coroutine
            
        Returns:
            Task result
        """
        async with self.semaphore:
            task = asyncio.create_task(coro(*args, **kwargs))
            
            # Add to tracking set
            self.tasks.add(task)
            task.add_done_callback(self.tasks.discard)
            
            try:
                return await task
            except asyncio.CancelledError:
                logger.info(f"Task cancelled: {coro.__name__}")
                raise
    
    async def process_tokens(self, tokens, processor_func):
        """
        Process tokens in parallel with controlled concurrency
        
        Args:
            tokens: List of tokens to process
            processor_func: Function to process each token
            
        Returns:
            List of processed tokens
        """
        # Filter out tokens already in registry
        unique_tokens = []
        for token in tokens:
            address = token.get("address")
            if not address:
                continue
                
            if not self.token_registry.contains(address):
                unique_tokens.append(token)
        
        if not unique_tokens:
            logger.info("No new tokens to process")
            return []
        
        logger.info(f"Processing {len(unique_tokens)} new tokens (filtered from {len(tokens)} total)")
        
        # Process in parallel with concurrency limit
        tasks = []
        
        for token in unique_tokens:
            if self.should_stop:
                logger.info("Stopping token processing")
                break
                
            tasks.append(self.run_task_with_limits(processor_func, token))
            
            # Add to registry
            self.token_registry.add(
                token.get("address"), 
                token.get("source", "unknown"),
                {"symbol": token.get("symbol"), "name": token.get("name")}
            )
        
        # Wait for all tasks
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Filter out exceptions
        processed = []
        for result in results:
            if isinstance(result, Exception):
                logger.warning(f"Error processing token: {result}")
            elif result:
                processed.append(result)
        
        return processed
    
    def stop(self):
        """Stop all running tasks"""
        logger.info("Stopping all tasks")
        self.should_stop = True
        
        # Cancel all tasks
        for task in self.tasks:
            task.cancel()
    
    async def periodic_cleanup(self, interval=3600):
        """
        Run periodic cleanup tasks
        
        Args:
            interval: Cleanup interval in seconds
        """
        while not self.should_stop:
            try:
                # Clean up token registry
                self.token_registry.cleanup()
                
                # Clean up idle sessions
                closed = await self.session_manager.cleanup_idle()
                if closed > 0:
                    logger.info(f"Closed {closed} idle sessions")
                
                # Wait for next cleanup
                for _ in range(interval // 10):
                    if self.should_stop:
                        break
                    await asyncio.sleep(10)
                    
            except Exception as e:
                logger.error(f"Error in periodic cleanup: {e}")
                await asyncio.sleep(60)  # Short sleep on error
    
    async def close(self):
        """Clean up resources"""
        # Stop all tasks
        self.stop()
        
        # Close session manager
        await self.session_manager.close_all()
        
        # Close token registry
        self.token_registry.close()

async def test_pipeline_integration():
    """Test pipeline integration fix"""
    logger.info("Testing Pipeline Integration Fix")
    
    # Initialize fix
    fix = PipelineIntegrationFix()
    
    try:
        # Test token registry
        logger.info("Testing token registry...")
        
        test_tokens = [
            {"address": "TEST1111111111111111111111111111111111111111", "symbol": "TEST1", "name": "Test Token 1", "source": "test"},
            {"address": "TEST2222222222222222222222222222222222222222", "symbol": "TEST2", "name": "Test Token 2", "source": "test"},
            {"address": "TEST3333333333333333333333333333333333333333", "symbol": "TEST3", "name": "Test Token 3", "source": "test"}
        ]
        
        # Add test tokens
        for token in test_tokens:
            fix.token_registry.add(token["address"], token["source"], {"symbol": token["symbol"], "name": token["name"]})
        
        # Check if tokens exist
        for token in test_tokens:
            exists = fix.token_registry.contains(token["address"])
            logger.info(f"Token {token['symbol']} exists: {exists}")
        
        # Get counts
        counts = fix.token_registry.count()
        logger.info(f"Token counts: {counts}")
        
        # Test session manager
        logger.info("Testing session manager...")
        
        session1 = await fix.session_manager.get_session("test1")
        session2 = await fix.session_manager.get_session("test2")
        
        logger.info(f"Created test sessions: {len(fix.session_manager.sessions)}")
        
        # Test cleanup
        closed = await fix.session_manager.cleanup_idle()
        logger.info(f"Closed {closed} idle sessions")
        
        # Test parallel processing
        logger.info("Testing parallel processing...")
        
        async def process_token(token):
            # Simulate processing delay
            await asyncio.sleep(0.1)
            return {**token, "processed": True}
        
        results = await fix.process_tokens(test_tokens, process_token)
        
        logger.info(f"Processed {len(results)} tokens")
        
        # Start cleanup task
        cleanup_task = asyncio.create_task(fix.periodic_cleanup(interval=10))
        
        # Run for a bit
        await asyncio.sleep(2)
        
        # Cancel cleanup task
        cleanup_task.cancel()
        try:
            await cleanup_task
        except asyncio.CancelledError:
            pass
        
        logger.info("Pipeline integration test completed")
        
        return True
        
    finally:
        await fix.close()

if __name__ == "__main__":
    # Set up signal handlers
    def handle_signals():
        loop = asyncio.get_event_loop()
        for signame in ('SIGINT', 'SIGTERM'):
            loop.add_signal_handler(
                getattr(signal, signame),
                lambda: asyncio.create_task(shutdown())
            )
    
    async def shutdown():
        logger.info("Shutdown requested")
        for task in asyncio.all_tasks():
            if task is not asyncio.current_task():
                task.cancel()
    
    # Run test
    async def main():
        try:
            handle_signals()
            success = await test_pipeline_integration()
            return success
        except Exception as e:
            logger.error(f"Error in main: {e}")
            return False
    
    success = asyncio.run(main())
    sys.exit(0 if success else 1)