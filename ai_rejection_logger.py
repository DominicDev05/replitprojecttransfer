#!/usr/bin/env python3
"""
AI Rejection Learning System - Logs tokens rejected by AI for learning from mistakes.

This module captures every token the AI decides not to send as a signal, allowing:
- Manual review of rejected top performers
- Feedback loop for AI improvement  
- Pattern analysis of what the AI is missing
"""

import logging
from datetime import datetime
from typing import Dict, Any
from app import db
from models import AIRejection

logger = logging.getLogger("ai_rejection_logger")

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
    """
    try:
        # Extract token information
        token_address = token_data.get('mint', token_data.get('address', ''))[:64]
        token_name = token_data.get('name', 'Unknown')[:200]
        token_symbol = token_data.get('symbol', '')[:50]
        
        # Validate token address (skip empty/invalid addresses)
        if not token_address or len(token_address) < 8:
            logger.debug(f"⏭️ Skipping AI rejection log - invalid token address: {token_address}")
            return True  # Not an error, just skip
        
        # 🚫 AI REJECT: Console logging with required format
        logger.info(f"🚫 AI REJECT: {token_name} ({token_address[:8]}...), because {rejection_reason[:100]}")
        
        # Extract token metrics
        market_cap = float(token_data.get('market_cap', 0) or 0)
        liquidity = float(token_data.get('liquidity', 0) or 0)
        price = float(token_data.get('price', 0) or 0)
        volume_24h = float(token_data.get('volume_24h', 0) or 0)
        
        # Extract social metrics
        social_score = float(token_data.get('social_score', 0) or 0)
        twitter_mentions = int(token_data.get('tweet_count', 0) or 0)
        twitter_users = int(token_data.get('unique_users', 0) or 0)
        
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
        
        # Save to database
        db.session.add(ai_rejection)
        db.session.commit()
        
        logger.debug(f"💾 AI rejection saved to database: {token_name}")
        return True
        
    except Exception as e:
        logger.error(f"❌ Failed to log AI rejection for {token_data.get('name', 'Unknown')}: {e}")
        try:
            db.session.rollback()
        except:
            pass
        return False
