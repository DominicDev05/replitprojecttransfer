"""
AI Decision Database Queries

Separate module to avoid circular imports:
- app.py imports models.py
- models.py imports ai_exit_decision_engine.py
- ai_exit_decision_engine.py should NOT import app.py (circular!)

Solution: This module imports app.py and provides database query functions.
ai_exit_decision_engine.py imports THIS module (no circular dependency).
"""

import logging
import time
from typing import Dict, Any, List, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


def query_recent_ai_decisions(limit: int = 100, action_type: str = None) -> List[Dict[str, Any]]:
    """
    Query recent AI decisions from production database for learning
    Returns decisions in same format as decisions_history for compatibility
    
    This function is in a separate module to avoid circular imports.
    """
    try:
        # Import database (safe here - no circular dependency)
        from app import app, db
        from models import AIExitDecisions
        from flask import has_app_context
        
        # Ensure we have an app context
        if not has_app_context():
            # Create app context for background tasks
            with app.app_context():
                return _execute_query(db, AIExitDecisions, limit, action_type)
        else:
            # Already in app context (from Flask request)
            return _execute_query(db, AIExitDecisions, limit, action_type)
            
    except ImportError as e:
        # Module not found or import error
        logger.warning(f"⚠️ Database import failed: {e}", exc_info=True)
        return []
    except Exception as e:
        # Other database errors
        logger.warning(f"⚠️ Database query failed: {e}", exc_info=True)
        return []


def _execute_query(db, AIExitDecisions, limit: int, action_type: str = None) -> List[Dict[str, Any]]:
    """Execute the actual database query (called inside app context)"""
    # Build query
    query = db.session.query(AIExitDecisions).order_by(AIExitDecisions.decision_timestamp.desc())
    
    # Filter by action type if specified
    if action_type:
        query = query.filter(AIExitDecisions.action_type == action_type)
    
    # Limit results
    query = query.limit(limit)
    
    # Execute query
    db_decisions = query.all()
    
    # Convert to decisions_history format for compatibility
    decisions = []
    for db_decision in db_decisions:
        decision_record = {
            'decision': {
                'action_type': db_decision.action_type,
                'percent_to_exit': db_decision.percent_to_exit,
                'reasoning': db_decision.reasoning,
                'confidence': db_decision.confidence
            },
            'token_context': {
                'symbol': db_decision.token_symbol,
                'address': db_decision.token_address,
                'entry_price': db_decision.entry_price,
                'current_price': db_decision.current_price,
                'market_cap': db_decision.market_cap,
                'entry_market_cap': 0,  # Not stored in DB yet
                'liquidity': db_decision.liquidity,
                'trend_direction': db_decision.trend_direction
            },
            'tracking_state': {
                'entry_time': 0,  # Not stored in DB yet
                'current_roi': db_decision.current_roi,
                'max_roi': db_decision.max_roi_achieved,
                'drawdown': db_decision.drawdown_from_peak
            },
            'decision_timestamp': db_decision.decision_timestamp.timestamp() if db_decision.decision_timestamp else time.time()
        }
        decisions.append(decision_record)
    
    logger.debug(f"✅ Queried {len(decisions)} decisions from database (limit={limit}, action_type={action_type})")
    return decisions
