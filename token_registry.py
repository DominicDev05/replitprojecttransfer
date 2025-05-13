#!/usr/bin/env python3
"""
Token Registry Module

This module provides a SQLite-based token registry for tracking discovered tokens,
preventing duplicate processing, and maintaining token history.
"""

import os
import time
import sqlite3
import logging
import asyncio
import json
from typing import Dict, List, Any, Set, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("token_registry")

class TokenRegistry:
    """
    SQLite-based token registry for efficient deduplication and token tracking.
    
    Features:
    - Fast token lookup via indexed SQLite database
    - Token status tracking across pipeline stages
    - Configurable token retention period
    - Thread-safe access
    """
    
    def __init__(self, db_path: str, retention_days: int = 7):
        """
        Initialize the token registry.
        
        Args:
            db_path: Path to the SQLite database file
            retention_days: Number of days to retain token records
        """
        self.db_path = db_path
        self.retention_days = retention_days
        self.lock = asyncio.Lock()
        
        # Initialize database
        self._init_db()
    
    def _init_db(self):
        """Initialize the SQLite database with required tables"""
        try:
            # Ensure directory exists
            os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
            
            # Connect to database
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Create tokens table if it doesn't exist
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS tokens (
                    address TEXT PRIMARY KEY,
                    symbol TEXT,
                    name TEXT,
                    discovery_time INTEGER,
                    filtered INTEGER DEFAULT 0,
                    security_verified INTEGER DEFAULT 0,
                    social_verified INTEGER DEFAULT 0,
                    buy_signal INTEGER DEFAULT 0,
                    sell_signal INTEGER DEFAULT 0,
                    take_profit INTEGER DEFAULT 0,
                    metadata TEXT
                )
            ''')
            
            # Create index on discovery_time for faster cleanup
            cursor.execute('CREATE INDEX IF NOT EXISTS idx_discovery_time ON tokens(discovery_time)')
            
            # Commit changes and close connection
            conn.commit()
            conn.close()
            
            logger.info(f"Token registry initialized at {self.db_path}")
        
        except Exception as e:
            logger.error(f"Error initializing token registry: {e}")
    
    async def add_token(self, address: str, symbol: str = "", name: str = "", metadata: Dict[str, Any] = None) -> bool:
        """
        Add a new token to the registry.
        
        Args:
            address: Token address
            symbol: Token symbol
            name: Token name
            metadata: Additional token metadata
            
        Returns:
            True if successful, False otherwise
        """
        if not address:
            return False
        
        async with self.lock:
            try:
                # Connect to database
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                # Check if token already exists
                cursor.execute('SELECT address FROM tokens WHERE address = ?', (address,))
                if cursor.fetchone():
                    # Update discovery time to current time
                    cursor.execute(
                        'UPDATE tokens SET discovery_time = ? WHERE address = ?',
                        (int(time.time()), address)
                    )
                else:
                    # Insert new token
                    cursor.execute(
                        'INSERT INTO tokens (address, symbol, name, discovery_time, metadata) VALUES (?, ?, ?, ?, ?)',
                        (address, symbol, name, int(time.time()), json.dumps(metadata or {}))
                    )
                
                # Commit changes and close connection
                conn.commit()
                conn.close()
                
                return True
            
            except Exception as e:
                logger.error(f"Error adding token {address} to registry: {e}")
                return False
    
    async def update_token_status(self, address: str, stage: str, passed: bool) -> bool:
        """
        Update token status for a specific pipeline stage.
        
        Args:
            address: Token address
            stage: Pipeline stage name ('filtered', 'security_verified', 'social_verified', 
                   'buy_signal', 'sell_signal', 'take_profit')
            passed: Whether the token passed the stage
            
        Returns:
            True if successful, False otherwise
        """
        if not address or stage not in ['filtered', 'security_verified', 'social_verified', 
                                       'buy_signal', 'sell_signal', 'take_profit']:
            return False
        
        async with self.lock:
            try:
                # Connect to database
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                # Update token status
                cursor.execute(
                    f'UPDATE tokens SET {stage} = ? WHERE address = ?',
                    (1 if passed else 0, address)
                )
                
                # Commit changes and close connection
                conn.commit()
                conn.close()
                
                return True
            
            except Exception as e:
                logger.error(f"Error updating token {address} status for stage {stage}: {e}")
                return False
    
    async def update_token_metadata(self, address: str, metadata: Dict[str, Any]) -> bool:
        """
        Update token metadata.
        
        Args:
            address: Token address
            metadata: Token metadata to update
            
        Returns:
            True if successful, False otherwise
        """
        if not address:
            return False
        
        async with self.lock:
            try:
                # Connect to database
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                # Get existing metadata
                cursor.execute('SELECT metadata FROM tokens WHERE address = ?', (address,))
                result = cursor.fetchone()
                if not result:
                    return False
                
                # Merge metadata
                existing_metadata = json.loads(result[0] or '{}')
                updated_metadata = {**existing_metadata, **metadata}
                
                # Update token metadata
                cursor.execute(
                    'UPDATE tokens SET metadata = ? WHERE address = ?',
                    (json.dumps(updated_metadata), address)
                )
                
                # Commit changes and close connection
                conn.commit()
                conn.close()
                
                return True
            
            except Exception as e:
                logger.error(f"Error updating token {address} metadata: {e}")
                return False
    
    async def is_token_processed(self, address: str) -> bool:
        """
        Check if a token has already been processed.
        
        Args:
            address: Token address
            
        Returns:
            True if token exists in registry, False otherwise
        """
        if not address:
            return False
        
        async with self.lock:
            try:
                # Connect to database
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                # Check if token exists
                cursor.execute('SELECT address FROM tokens WHERE address = ?', (address,))
                result = cursor.fetchone() is not None
                
                # Close connection
                conn.close()
                
                return result
            
            except Exception as e:
                logger.error(f"Error checking if token {address} is processed: {e}")
                return False
    
    async def get_token_status(self, address: str) -> Dict[str, Any]:
        """
        Get token status information.
        
        Args:
            address: Token address
            
        Returns:
            Dictionary with token status information
        """
        if not address:
            return {}
        
        async with self.lock:
            try:
                # Connect to database
                conn = sqlite3.connect(self.db_path)
                conn.row_factory = sqlite3.Row  # Return rows as dictionaries
                cursor = conn.cursor()
                
                # Get token status
                cursor.execute(
                    'SELECT * FROM tokens WHERE address = ?',
                    (address,)
                )
                row = cursor.fetchone()
                
                # Close connection
                conn.close()
                
                if not row:
                    return {}
                
                # Convert row to dictionary
                result = dict(row)
                
                # Parse metadata
                if 'metadata' in result and result['metadata']:
                    result['metadata'] = json.loads(result['metadata'])
                else:
                    result['metadata'] = {}
                
                return result
            
            except Exception as e:
                logger.error(f"Error getting token {address} status: {e}")
                return {}
    
    async def get_tokens_by_stage(self, stage: str, passed: bool = True, limit: int = 100) -> List[Dict[str, Any]]:
        """
        Get tokens that have passed or failed a specific pipeline stage.
        
        Args:
            stage: Pipeline stage name ('filtered', 'security_verified', 'social_verified', 
                  'buy_signal', 'sell_signal', 'take_profit')
            passed: Whether to get tokens that passed (True) or failed (False) the stage
            limit: Maximum number of tokens to return
            
        Returns:
            List of token dictionaries
        """
        if stage not in ['filtered', 'security_verified', 'social_verified', 
                        'buy_signal', 'sell_signal', 'take_profit']:
            return []
        
        async with self.lock:
            try:
                # Connect to database
                conn = sqlite3.connect(self.db_path)
                conn.row_factory = sqlite3.Row  # Return rows as dictionaries
                cursor = conn.cursor()
                
                # Get tokens by stage
                cursor.execute(
                    f'SELECT * FROM tokens WHERE {stage} = ? ORDER BY discovery_time DESC LIMIT ?',
                    (1 if passed else 0, limit)
                )
                rows = cursor.fetchall()
                
                # Close connection
                conn.close()
                
                # Convert rows to dictionaries
                result = []
                for row in rows:
                    token_dict = dict(row)
                    
                    # Parse metadata
                    if 'metadata' in token_dict and token_dict['metadata']:
                        token_dict['metadata'] = json.loads(token_dict['metadata'])
                    else:
                        token_dict['metadata'] = {}
                    
                    result.append(token_dict)
                
                return result
            
            except Exception as e:
                logger.error(f"Error getting tokens by stage {stage}: {e}")
                return []
    
    async def cleanup_old_tokens(self) -> int:
        """
        Remove tokens older than the retention period.
        
        Returns:
            Number of tokens removed
        """
        retention_seconds = self.retention_days * 86400  # days to seconds
        cutoff_time = int(time.time()) - retention_seconds
        
        async with self.lock:
            try:
                # Connect to database
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                # Delete old tokens
                cursor.execute(
                    'DELETE FROM tokens WHERE discovery_time < ?',
                    (cutoff_time,)
                )
                
                # Get number of deleted rows
                deleted_count = cursor.rowcount
                
                # Commit changes and close connection
                conn.commit()
                conn.close()
                
                if deleted_count > 0:
                    logger.info(f"Removed {deleted_count} tokens older than {self.retention_days} days")
                
                return deleted_count
            
            except Exception as e:
                logger.error(f"Error cleaning up old tokens: {e}")
                return 0
    
    async def get_token_count(self) -> int:
        """
        Get the total number of tokens in the registry.
        
        Returns:
            Number of tokens
        """
        async with self.lock:
            try:
                # Connect to database
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                # Get token count
                cursor.execute('SELECT COUNT(*) FROM tokens')
                count = cursor.fetchone()[0]
                
                # Close connection
                conn.close()
                
                return count
            
            except Exception as e:
                logger.error(f"Error getting token count: {e}")
                return 0
    
    async def get_stage_statistics(self) -> Dict[str, Dict[str, int]]:
        """
        Get statistics for each pipeline stage.
        
        Returns:
            Dictionary with stage statistics
        """
        stages = ['filtered', 'security_verified', 'social_verified', 
                 'buy_signal', 'sell_signal', 'take_profit']
        
        result = {}
        
        async with self.lock:
            try:
                # Connect to database
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                
                # Get total token count
                cursor.execute('SELECT COUNT(*) FROM tokens')
                total_tokens = cursor.fetchone()[0]
                
                # Get statistics for each stage
                for stage in stages:
                    # Get tokens that passed this stage
                    cursor.execute(f'SELECT COUNT(*) FROM tokens WHERE {stage} = 1')
                    passed = cursor.fetchone()[0]
                    
                    # Calculate percentage
                    percentage = (passed / total_tokens * 100) if total_tokens > 0 else 0
                    
                    # Add to result
                    result[stage] = {
                        'total': total_tokens,
                        'passed': passed,
                        'percentage': round(percentage, 2)
                    }
                
                # Close connection
                conn.close()
                
                return result
            
            except Exception as e:
                logger.error(f"Error getting stage statistics: {e}")
                return {stage: {'total': 0, 'passed': 0, 'percentage': 0} for stage in stages}

# Test function
async def test_registry():
    """Test the token registry functionality"""
    # Create registry
    registry = TokenRegistry("test_registry.db")
    
    # Add a token
    address = "So11111111111111111111111111111111111111112"
    await registry.add_token(address, "SOL", "Solana", {"price": 1.0})
    
    # Check if token exists
    exists = await registry.is_token_processed(address)
    print(f"Token exists: {exists}")
    
    # Update token status
    await registry.update_token_status(address, "filtered", True)
    await registry.update_token_status(address, "security_verified", True)
    
    # Get token status
    status = await registry.get_token_status(address)
    print(f"Token status: {status}")
    
    # Get tokens by stage
    filtered_tokens = await registry.get_tokens_by_stage("filtered", True)
    print(f"Filtered tokens: {len(filtered_tokens)}")
    
    # Get statistics
    stats = await registry.get_stage_statistics()
    print(f"Stage statistics: {stats}")
    
    # Cleanup old tokens
    cleaned = await registry.cleanup_old_tokens()
    print(f"Cleaned up {cleaned} tokens")

if __name__ == "__main__":
    asyncio.run(test_registry())