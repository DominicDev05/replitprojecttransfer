#!/usr/bin/env python3
"""
AI Rejection Learning System - Logs tokens rejected by AI for learning from mistakes.

This module captures every token the AI decides not to send as a signal, allowing:
- Manual review of rejected top performers
- Feedback loop for AI improvement  
- Pattern analysis of what the AI is missing

🔥 FIX (Dec 3, 2025): Added retry logic for SSL connection failures
"""

import logging
import time
from datetime import datetime
from typing import Dict, Any
from app import app, db
from models import AIRejection

logger = logging.getLogger("ai_rejection_logger")


def _db_retry_wrapper(operation_func, operation_name: str, max_retries: int = 3):
    """
    🔥 DATABASE RETRY HELPER (Dec 3, 2025)
    Handles SSL connection failures with retry logic.
    """
    from sqlalchemy.exc import InterfaceError, OperationalError, InvalidRequestError, StatementError, DBAPIError
    
    last_error = None
    
    for attempt in range(max_retries):
        try:
            if attempt > 0:
                logger.info(f"🔄 [AI REJECTION RETRY] Attempt {attempt + 1}/{max_retries} for {operation_name}")
                try:
                    db.session.rollback()
                    db.session.remove()
                except Exception:
                    pass
                time.sleep(0.5 * (2 ** attempt))  # Exponential backoff
            
            return operation_func()
            
        except (InterfaceError, OperationalError, InvalidRequestError, StatementError, DBAPIError) as db_error:
            last_error = db_error
            error_str = str(db_error).lower()
            
            if 'ssl' in error_str or 'connection' in error_str or 'closed' in error_str:
                logger.warning(f"⚠️ [AI REJECTION] SSL/Connection error on attempt {attempt + 1}: {db_error}")
                try:
                    db.session.rollback()
                    db.session.remove()
                    db.engine.dispose()
                except Exception:
                    pass
            else:
                logger.error(f"❌ [AI REJECTION] Database error: {db_error}")
                raise
                
        except Exception as e:
            logger.error(f"❌ [AI REJECTION] Unexpected error: {e}")
            raise
    
    logger.error(f"❌ [AI REJECTION] All {max_retries} retries failed for {operation_name}")
    if last_error:
        raise last_error
    raise RuntimeError(f"All {max_retries} retries failed for {operation_name}")


def log_ai_rejection(
    token_data: Dict[str, Any],
    rejection_category: str,
    rejection_reason: str,
    ai_confidence: float = 0.0,
    ai_conviction: int = 0
) -> bool:
    """
    Log AI rejection to console and database.
    
    Args:
        token_data: Token information dictionary
        rejection_category: Category of rejection (TOO_RISKY, LOW_CONFIDENCE, etc.)
        rejection_reason: Detailed AI reasoning for rejection
        ai_confidence: AI confidence score (0-100)
        ai_conviction: AI conviction score (0-20)
        
    Returns:
        True if successfully saved to database, False otherwise
        
    🔥 FIX (Dec 3, 2025): Added retry logic for SSL connection failures
    """
    # Extract token information for early validation
    token_address = token_data.get('mint', token_data.get('address', ''))[:64]
    token_name = token_data.get('name', 'Unknown')[:200]
    
    # Validate token address (skip empty/invalid addresses)
    if not token_address or len(token_address) < 8:
        logger.debug(f"⏭️ Skipping AI rejection log - invalid token address: {token_address}")
        return True  # Not an error, just skip
    
    # 🚫 AI REJECT: Console logging with required format
    logger.info(f"🚫 AI REJECT: {token_name} ({token_address[:8]}...), because {rejection_reason[:100]}")
    
    def _do_db_write():
        with app.app_context():
            token_symbol = token_data.get('symbol', '')[:50]
            
            # Extract token metrics
            market_cap = float(token_data.get('market_cap', 0) or 0)
            liquidity = float(token_data.get('liquidity', 0) or 0)
            price = float(token_data.get('price', 0) or 0)
            volume_24h = float(token_data.get('volume_24h', 0) or 0)
            
            # Extract social metrics
            social_score = float(token_data.get('social_score', 0) or 0)
            twitter_mentions = int(token_data.get('tweet_count', 0) or 0)
            twitter_users = int(token_data.get('unique_users', 0) or 0)
            
            # Check for existing rejection (deduplication within 1 hour)
            from sqlalchemy import and_
            from datetime import timedelta
            one_hour_ago = datetime.utcnow() - timedelta(hours=1)
            existing = AIRejection.query.filter(
                and_(
                    AIRejection.token_address == token_address,
                    AIRejection.rejection_category == rejection_category,
                    AIRejection.rejection_timestamp >= one_hour_ago
                )
            ).first()
            
            if existing:
                logger.debug(f"⏭️ Skipping duplicate AI rejection: {token_name} (already rejected in last hour)")
                return True  # Not an error, just already logged
            
            # Create database record
            ai_rejection = AIRejection(
                token_address=token_address,
                token_name=token_name,
                token_symbol=token_symbol,
                rejection_timestamp=datetime.utcnow(),
                rejection_reason=rejection_reason[:5000],  # Truncate if too long
                rejection_category=rejection_category,
                ai_confidence=ai_confidence,
                ai_conviction=ai_conviction,
                market_cap=market_cap,
                liquidity=liquidity,
                price=price,
                volume_24h=volume_24h,
                social_score=social_score,
                twitter_mentions=twitter_mentions,
                twitter_users=twitter_users,
                marked_as_mistake=False,
                added_to_training=False
            )
            
            # Save to database
            db.session.add(ai_rejection)
            db.session.commit()
            
            logger.debug(f"💾 AI rejection saved to database: {token_name}")
            return True
    
    try:
        return _db_retry_wrapper(_do_db_write, f"ai_rejection_{token_name}", max_retries=3)
    except Exception as e:
        logger.error(f"❌ Failed to log AI rejection for {token_name}: {e}")
        try:
            db.session.rollback()
        except:
            pass
        return False
