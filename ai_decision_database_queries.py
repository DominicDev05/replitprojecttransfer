"""
AI Decision Database Queries

Separate module to avoid circular imports:
- app.py imports models.py
- models.py imports ai_exit_decision_engine.py
- ai_exit_decision_engine.py should NOT import app.py (circular!)

Solution: This module imports app.py and provides database query/save functions.
ai_exit_decision_engine.py imports THIS module (no circular dependency).
"""

import logging
import time
from typing import Dict, Any, List, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


def save_ai_decision_to_database(decision_data: Dict[str, Any]) -> bool:
    """
    Save AI exit decision to production database
    Returns True if successful, False if failed
    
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
                return _execute_save(db, AIExitDecisions, decision_data)
        else:
            # Already in app context (from Flask request)
            return _execute_save(db, AIExitDecisions, decision_data)
            
    except ImportError as e:
        # Module not found or import error
        logger.warning(f"⚠️ Database import failed during save: {e}", exc_info=True)
        return False
    except Exception as e:
        # Other database errors
        logger.warning(f"⚠️ Database save failed: {e}", exc_info=True)
        return False


def _execute_save(db, AIExitDecisions, decision_data: Dict[str, Any]) -> bool:
    """Execute the actual database save (called inside app context)"""
    try:
        # Create database record from decision_data
        ai_decision = AIExitDecisions(
            # Token identification
            token_address=decision_data.get('token_address', ''),
            token_symbol=decision_data.get('token_symbol', 'UNKNOWN'),
            token_name=decision_data.get('token_name', ''),
            
            # Decision output
            action_type=decision_data.get('action_type', 'UNKNOWN'),
            percent_to_exit=decision_data.get('percent_to_exit', 0),
            reasoning=decision_data.get('reasoning', '')[:500],  # Limit to 500 chars
            confidence=decision_data.get('confidence', 0),
            
            # Scores that led to decision
            exit_score=decision_data.get('exit_score'),
            hold_score=decision_data.get('hold_score'),
            score_gap=decision_data.get('score_gap'),
            threshold_required=decision_data.get('threshold_required'),
            threshold_met=decision_data.get('threshold_met', False),
            ai_confidence_override=decision_data.get('ai_confidence_override', False),
            
            # Position context at decision time
            current_roi=decision_data.get('current_roi', 0),
            max_roi_achieved=decision_data.get('max_roi_achieved', 0),
            drawdown_from_peak=decision_data.get('drawdown_from_peak', 0),
            time_in_trade_hours=decision_data.get('time_in_trade_hours', 0),
            tp_signals_sent=decision_data.get('tp_signals_sent', 0),
            
            # Technical context
            trend_direction=decision_data.get('trend_direction', 'unknown'),
            momentum_score=decision_data.get('momentum_score', 0.5),
            roi_velocity_5min=decision_data.get('roi_velocity_5min', 0),
            
            # Market context
            current_price=decision_data.get('current_price', 0),
            entry_price=decision_data.get('entry_price', 0),
            market_cap=decision_data.get('market_cap', 0),
            liquidity=decision_data.get('liquidity', 0),
            
            # 🔥 NEW: Danger Index data (Nov 26, 2025)
            danger_index=decision_data.get('danger_index'),
            danger_level=decision_data.get('danger_level', 'unknown'),
            
            # Danger Index component scores
            velocity_danger=decision_data.get('velocity_danger'),
            support_danger=decision_data.get('support_danger'),
            reversal_danger=decision_data.get('reversal_danger'),
            liquidity_danger=decision_data.get('liquidity_danger'),
            volume_danger=decision_data.get('volume_danger'),
            social_danger=decision_data.get('social_danger'),
            risk_danger=decision_data.get('risk_danger'),
            
            # 🔥 NEW: Support/Resistance data
            support_level=decision_data.get('support_level'),
            resistance_level=decision_data.get('resistance_level'),
            support_strength=decision_data.get('support_strength', 'unknown'),
            support_proximity=decision_data.get('support_proximity', 'unknown'),
            support_break_detected=decision_data.get('support_break_detected', False),
            
            # 🔥 NEW: Extended velocity/acceleration
            roi_velocity_15min=decision_data.get('roi_velocity_15min'),
            roi_acceleration=decision_data.get('roi_acceleration'),
            
            # 🔥 NEW: ATH tracking
            dump_from_ath_pct=decision_data.get('dump_from_ath_pct'),
            time_since_ath_minutes=decision_data.get('time_since_ath_minutes'),
            
            # Decision metadata
            decision_timestamp=datetime.utcnow(),
            created_at=datetime.utcnow()
        )
        
        # Save to database
        db.session.add(ai_decision)
        db.session.commit()
        
        logger.info(f"✅ AI decision saved to database: {decision_data.get('action_type')} for {decision_data.get('token_symbol', 'UNKNOWN')}")
        return True
        
    except Exception as e:
        logger.error(f"❌ Failed to save AI decision to database: {e}", exc_info=True)
        try:
            db.session.rollback()
        except Exception as rollback_error:
            logger.debug(f"Rollback also failed: {rollback_error}")
        return False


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
