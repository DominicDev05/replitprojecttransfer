#!/usr/bin/env python3
"""
Database Token Archiver

ENHANCEMENT: Archive rejected tokens to database
Insert into db.archive_table: token, reason, payload, timestamp
"""

import os
import json
import logging
import time
from typing import Dict, Any, Tuple
from pathlib import Path

logger = logging.getLogger(__name__)

class DatabaseArchiver:
    """
    Archive rejected tokens to database for analysis
    """
    
    def __init__(self):
        """Initialize database connection if available"""
        self.db_enabled = False
        self.db_connection = None
        
        try:
            # Try to use the existing database setup
            import psycopg2
            
            database_url = os.environ.get('DATABASE_URL')
            if database_url:
                self.db_connection = psycopg2.connect(database_url)
                self._create_archive_table()
                self.db_enabled = True
                logger.info("✅ Database archiver enabled")
            else:
                self._init_file_fallback()
        except ImportError:
            logger.warning("⚠️ psycopg2 not available - using file fallback")
            self._init_file_fallback()
        except Exception as e:
            logger.warning(f"⚠️ Database connection failed - using file fallback: {e}")
            self._init_file_fallback()
    
    def _init_file_fallback(self):
        """Initialize file-based fallback when database unavailable"""
        self.archive_file = Path("data/rejected_tokens_archive.jsonl")
        self.archive_file.parent.mkdir(exist_ok=True)
        logger.info("✅ File-based token archiver enabled")
    
    def _create_archive_table(self):
        """Create archive table if it doesn't exist"""
        if not self.db_enabled:
            return
        
        try:
            cursor = self.db_connection.cursor()
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS rejected_tokens_archive (
                    id SERIAL PRIMARY KEY,
                    token_address VARCHAR(64) NOT NULL,
                    token_symbol VARCHAR(32),
                    token_name VARCHAR(256),
                    reason VARCHAR(512) NOT NULL,
                    rejection_stage VARCHAR(64),
                    payload JSONB,
                    timestamp TIMESTAMP DEFAULT NOW(),
                    INDEX(token_address),
                    INDEX(reason),
                    INDEX(timestamp)
                )
            """)
            self.db_connection.commit()
            logger.info("✅ Archive table created/verified")
        except Exception as e:
            logger.error(f"❌ Failed to create archive table: {e}")
    
    def archive_rejected_token(self, token_data: Dict[str, Any], reason: str, rejection_stage: str = "UNKNOWN") -> bool:
        """
        ENHANCEMENT: Archive rejected token to database/file
        
        Args:
            token_data: Token data dictionary
            reason: Rejection reason
            rejection_stage: Stage where rejection occurred
            
        Returns:
            True if successfully archived, False otherwise
        """
        try:
            token_address = token_data.get('address', 'Unknown')
            token_symbol = token_data.get('symbol', 'UNK')
            token_name = token_data.get('name', 'Unknown')
            
            archive_entry = {
                'timestamp': time.time(),
                'token_address': token_address,
                'token_symbol': token_symbol,
                'token_name': token_name,
                'reason': reason,
                'rejection_stage': rejection_stage,
                'payload': token_data
            }
            
            if self.db_enabled and self.db_connection:
                # Database archiving
                cursor = self.db_connection.cursor()
                cursor.execute("""
                    INSERT INTO rejected_tokens_archive 
                    (token_address, token_symbol, token_name, reason, rejection_stage, payload)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """, (
                    token_address,
                    token_symbol,
                    token_name,
                    reason,
                    rejection_stage,
                    json.dumps(token_data)
                ))
                self.db_connection.commit()
                logger.info(f"✅ DB_ARCHIVE: {token_symbol} ({token_address[:8]}...) - {reason}")
            else:
                # File fallback
                with open(self.archive_file, "a") as f:
                    f.write(json.dumps(archive_entry) + "\n")
                logger.info(f"✅ FILE_ARCHIVE: {token_symbol} ({token_address[:8]}...) - {reason}")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to archive rejected token: {e}")
            return False
    
    def get_rejection_stats(self) -> Dict[str, Any]:
        """
        Get rejection statistics for monitoring
        
        Returns:
            Dictionary with rejection statistics
        """
        try:
            if self.db_enabled and self.db_connection:
                cursor = self.db_connection.cursor()
                
                # Count rejections by reason (last 24 hours)
                cursor.execute("""
                    SELECT reason, COUNT(*) as count
                    FROM rejected_tokens_archive
                    WHERE timestamp > NOW() - INTERVAL '24 hours'
                    GROUP BY reason
                    ORDER BY count DESC
                """)
                reason_stats = dict(cursor.fetchall())
                
                # Count rejections by stage (last 24 hours)
                cursor.execute("""
                    SELECT rejection_stage, COUNT(*) as count
                    FROM rejected_tokens_archive
                    WHERE timestamp > NOW() - INTERVAL '24 hours'
                    GROUP BY rejection_stage
                    ORDER BY count DESC
                """)
                stage_stats = dict(cursor.fetchall())
                
                return {
                    'rejection_by_reason_24h': reason_stats,
                    'rejection_by_stage_24h': stage_stats,
                    'total_rejections_24h': sum(reason_stats.values())
                }
            else:
                return {'error': 'Database not available for stats'}
                
        except Exception as e:
            logger.error(f"❌ Failed to get rejection stats: {e}")
            return {'error': str(e)}

# Global singleton instance
archiver = DatabaseArchiver()

def archive_rejected_token(token_data: Dict[str, Any], reason: str, rejection_stage: str = "UNKNOWN") -> bool:
    """Archive rejected token to database/file"""
    return archiver.archive_rejected_token(token_data, reason, rejection_stage)

def get_rejection_stats() -> Dict[str, Any]:
    """Get rejection statistics"""
    return archiver.get_rejection_stats()