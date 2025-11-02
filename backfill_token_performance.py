#!/usr/bin/env python3
"""
Backfill token_performance table from existing exit_signals.
This script repairs the data loss caused by the validation bug.

Run this in production to populate token_performance for all tokens
that have exit signals but no performance records.
"""

import logging
from models import db, app
from unified_sender import _update_token_performance

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def backfill_token_performance():
    """
    Backfill token_performance table from all exit_signals.
    """
    with app.app_context():
        # Get all unique token addresses from exit_signals
        from sqlalchemy import text
        
        query = text("""
            SELECT DISTINCT token_address, token_name 
            FROM exit_signals 
            WHERE token_address NOT IN (
                SELECT token_address FROM token_performance
            )
            ORDER BY token_name
        """)
        
        missing_tokens = db.session.execute(query).fetchall()
        
        logger.info(f"🔍 Found {len(missing_tokens)} tokens with exit signals but no token_performance record")
        
        if len(missing_tokens) == 0:
            logger.info("✅ No backfill needed - all tokens already in token_performance")
            return
        
        success_count = 0
        fail_count = 0
        
        for token_address, token_name in missing_tokens:
            try:
                logger.info(f"📊 Backfilling: {token_name} ({token_address})")
                _update_token_performance(token_address)
                success_count += 1
                logger.info(f"  ✅ Success ({success_count}/{len(missing_tokens)})")
            except Exception as e:
                fail_count += 1
                logger.error(f"  ❌ Failed: {e}")
                continue
        
        logger.info(f"\n🎉 BACKFILL COMPLETE!")
        logger.info(f"   ✅ Success: {success_count}")
        logger.info(f"   ❌ Failed: {fail_count}")
        logger.info(f"   📊 Total processed: {len(missing_tokens)}")

if __name__ == "__main__":
    logger.info("🚀 Starting token_performance backfill...")
    backfill_token_performance()
    logger.info("✅ Backfill script completed!")
