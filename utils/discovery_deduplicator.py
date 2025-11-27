"""
CRITICAL: Discovery Pipeline Deduplication
Prevents the same token from entering the pipeline multiple times.
This is the FIRST LINE OF DEFENSE against duplicate monitoring sessions.

Purpose:
- Ensure one token = one monitoring session EVER
- Preserve first entry price for accurate ROI calculations
- Prevent processing waste on already-seen tokens
"""
import logging
from datetime import datetime
from typing import Optional, Tuple
from models import app, db, DiscoveredToken
from production_logger import prod_log

logger = logging.getLogger(__name__)


def check_token_already_discovered(token_address: str) -> Tuple[bool, Optional[dict]]:
    """
    Check if token has already entered the discovery pipeline.
    
    Returns:
        (already_discovered, token_info)
        - already_discovered: True if token was already processed
        - token_info: Dict with first discovery details if found, None otherwise
    """
    try:
        with app.app_context():
            discovered = DiscoveredToken.query.filter_by(token_address=token_address).first()
            
            if discovered:
                # Update discovery count and last seen
                discovered.discovery_count += 1
                discovered.last_seen_at = datetime.utcnow()
                db.session.commit()
                
                token_info = {
                    'first_discovered_at': discovered.first_discovered_at,
                    'discovery_count': discovered.discovery_count,
                    'was_signaled': discovered.was_signaled,
                    'signal_type': discovered.signal_type,
                    'monitoring_started': discovered.monitoring_started,
                    'entry_price': discovered.entry_price,
                    'entry_market_cap': discovered.entry_market_cap,
                    'token_name': discovered.token_name,
                    'token_symbol': discovered.token_symbol
                }
                
                logger.info(f"🔄 Token {token_address[:8]}... already discovered {discovered.discovery_count} times (first: {discovered.first_discovered_at})")
                return True, token_info
            
            return False, None
            
    except Exception as e:
        logger.error(f"❌ Error checking discovered token {token_address[:8]}...: {e}")
        # Fail-open: If we can't check, allow processing (better than blocking legitimate tokens)
        return False, None


def mark_token_discovered(
    token_address: str,
    token_name: str,
    token_symbol: str,
    entry_price: float,
    entry_market_cap: float,
    entry_liquidity: float = 0,
    lifecycle_stage: Optional[str] = None,
    trend_direction: Optional[str] = None,
    trend_score: Optional[int] = None,
    ai_confidence: Optional[float] = None,
    conviction_score: Optional[int] = None
) -> bool:
    """
    Mark a token as discovered (first time entering pipeline).
    This should be called BEFORE any processing happens.
    
    🆕 Nov 27, 2025: Now accepts chart analysis data for AI learning audit trail.
    
    Returns:
        True if successfully marked, False otherwise
    """
    try:
        with app.app_context():
            # Check if already exists (race condition protection)
            existing = DiscoveredToken.query.filter_by(token_address=token_address).first()
            if existing:
                logger.warning(f"⚠️ Token {token_address[:8]}... already marked as discovered")
                return True
            
            # 🔥 VALIDATION LAYER: Validate metrics before database write
            from validators.metrics import validate_before_db_write
            
            metrics_to_validate = {
                'market_cap': entry_market_cap,
                'price': entry_price,
                'liquidity': entry_liquidity,
            }
            
            if not validate_before_db_write(metrics_to_validate, 'discovered_tokens', token_symbol):
                logger.error(f"🚫 VALIDATION FAILED - Blocking discovered_tokens write for {token_symbol}")
                return False  # Block the write
            
            discovered = DiscoveredToken(
                token_address=token_address,
                token_name=token_name,
                token_symbol=token_symbol,
                entry_price=entry_price,
                entry_market_cap=entry_market_cap,
                entry_liquidity=entry_liquidity,
                lifecycle_stage=lifecycle_stage,
                trend_direction=trend_direction,
                trend_score=trend_score,
                ai_confidence=ai_confidence,
                conviction_score=conviction_score,
                first_discovered_at=datetime.utcnow(),
                last_seen_at=datetime.utcnow(),
                discovery_count=1
            )
            
            db.session.add(discovered)
            db.session.commit()
            
            logger.info(f"✅ Marked token {token_symbol} ({token_address[:8]}...) as discovered at MC ${entry_market_cap:,.0f}")
            prod_log.database_write(
                operation='mark_discovered',
                token_address=token_address,
                success=True,
                details={
                    'token_name': token_name,
                    'token_symbol': token_symbol,
                    'entry_price': entry_price,
                    'entry_mc': entry_market_cap,
                    'entry_liquidity': entry_liquidity
                }
            )
            return True
            
    except Exception as e:
        logger.error(f"❌ Error marking token {token_address[:8]}... as discovered: {e}")
        logger.error(f"❌ Exception type: {type(e).__name__}")
        logger.error(f"❌ Full error: {str(e)}", exc_info=True)
        prod_log.database_write(
            operation='mark_discovered',
            token_address=token_address,
            success=False,
            error=e,
            details={
                'token_name': token_name,
                'token_symbol': token_symbol
            }
        )
        try:
            db.session.rollback()
        except:
            pass
        return False


def update_token_signal_sent(
    token_address: str,
    signal_type: str,
    monitoring_session_id: Optional[str] = None,
    token_name: str = "Unknown",
    token_symbol: str = "UNK",
    entry_price: float = 0,
    entry_market_cap: float = 0,
    entry_liquidity: float = 0,
    lifecycle_stage: Optional[str] = None,
    trend_direction: Optional[str] = None,
    trend_score: Optional[int] = None,
    ai_confidence: Optional[float] = None,
    conviction_score: Optional[int] = None
) -> bool:
    """
    Update discovered token record when a signal is sent.
    
    🔥 BUG FIX: UPSERT - Creates token record if missing (handles manually queued/learning tokens)
    This prevents failure for tokens that didn't go through normal discovery flow.
    
    🆕 Nov 27, 2025: Now accepts chart analysis data for AI learning audit trail.
    
    Returns:
        True if successfully updated, False otherwise
    """
    try:
        with app.app_context():
            # Use row-level lock to prevent race conditions
            discovered = DiscoveredToken.query.filter_by(token_address=token_address).with_for_update().first()
            
            # 🔥 CRITICAL FIX: UPSERT - Create if missing
            if not discovered:
                logger.warning(f"⚠️ Token {token_address[:8]}... not in discovered_tokens - creating record (manual/learning token)")
                
                # 🔥 VALIDATION LAYER: Validate metrics before database write
                # Allow placeholders (0 values) for manual/learning tokens where data may be unknown
                from validators.metrics import validate_before_db_write
                
                metrics_to_validate = {
                    'market_cap': entry_market_cap,
                    'price': entry_price,
                    'liquidity': entry_liquidity,
                }
                
                if not validate_before_db_write(metrics_to_validate, 'discovered_tokens', token_symbol, allow_placeholders=True):
                    logger.error(f"🚫 VALIDATION FAILED - Blocking discovered_tokens write for {token_symbol}")
                    return False  # Block the write
                
                discovered = DiscoveredToken(
                    token_address=token_address,
                    token_name=token_name,
                    token_symbol=token_symbol,
                    entry_price=entry_price,
                    entry_market_cap=entry_market_cap,
                    entry_liquidity=entry_liquidity,
                    lifecycle_stage=lifecycle_stage,
                    trend_direction=trend_direction,
                    trend_score=trend_score,
                    ai_confidence=ai_confidence,
                    conviction_score=conviction_score,
                    first_discovered_at=datetime.utcnow(),
                    last_seen_at=datetime.utcnow(),
                    discovery_count=1
                )
                db.session.add(discovered)
                logger.info(f"✅ Created discovered_tokens record for {token_name} ({token_address[:8]}...)")
            
            discovered.was_signaled = True
            discovered.signal_type = signal_type
            discovered.signal_sent_at = datetime.utcnow()
            
            # 🆕 Nov 27, 2025: Update chart analysis columns if provided (for AI learning)
            if lifecycle_stage is not None:
                discovered.lifecycle_stage = lifecycle_stage
            if trend_direction is not None:
                discovered.trend_direction = trend_direction
            if trend_score is not None:
                discovered.trend_score = trend_score
            if ai_confidence is not None:
                discovered.ai_confidence = ai_confidence
            if conviction_score is not None:
                discovered.conviction_score = conviction_score
            
            # 🔥 CRITICAL FIX: Only set monitoring_started=True if we have a valid session_id
            if monitoring_session_id:
                discovered.monitoring_started = True
                discovered.monitoring_session_id = monitoring_session_id
                logger.info(f"✅ Updated discovered token {token_address[:8]}... - signal_type={signal_type}, monitoring=TRUE, session_id={monitoring_session_id[:12]}...")
            else:
                # Explicit: monitoring did NOT start successfully
                discovered.monitoring_started = False
                discovered.monitoring_session_id = None
                logger.info(f"✅ Updated discovered token {token_address[:8]}... - signal_type={signal_type}, monitoring=FALSE (no session_id)")
            
            db.session.commit()
            
            # Log to production logger
            prod_log.database_write(
                operation='update_signal_sent',
                token_address=token_address,
                success=True,
                details={
                    'token_name': token_name,
                    'signal_type': signal_type,
                    'monitoring_started': bool(monitoring_session_id),
                    'monitoring_session_id': monitoring_session_id[:12] if monitoring_session_id else None
                }
            )
            
            return True
            
    except Exception as e:
        logger.error(f"❌ Error updating discovered token {token_address[:8]}...: {e}")
        logger.error(f"❌ Exception type: {type(e).__name__}")
        logger.error(f"❌ Full error: {str(e)}", exc_info=True)
        
        # Log to production logger
        prod_log.database_write(
            operation='update_signal_sent',
            token_address=token_address,
            success=False,
            error=e,
            details={
                'token_name': token_name,
                'signal_type': signal_type
            }
        )
        
        try:
            db.session.rollback()
        except:
            pass
        # Re-raise to signal failure to caller
        raise


def update_token_outcome(
    token_address: str,
    final_outcome: str,
    final_roi: Optional[float] = None
) -> bool:
    """
    Update discovered token record with final outcome.
    
    Args:
        token_address: Token contract address
        final_outcome: WIN, LOSS, MONITORING, REJECTED, etc.
        final_roi: Final ROI percentage (if applicable)
    
    Returns:
        True if successfully updated, False otherwise
    """
    try:
        with app.app_context():
            discovered = DiscoveredToken.query.filter_by(token_address=token_address).first()
            
            if not discovered:
                logger.warning(f"⚠️ Cannot update outcome - token {token_address[:8]}... not found")
                return False
            
            discovered.final_outcome = final_outcome
            if final_roi is not None:
                discovered.final_roi = final_roi
            
            db.session.commit()
            
            logger.info(f"✅ Updated outcome for {token_address[:8]}... - outcome={final_outcome}, roi={final_roi}%")
            return True
            
    except Exception as e:
        logger.error(f"❌ Error updating token outcome {token_address[:8]}...: {e}")
        try:
            db.session.rollback()
        except:
            pass
        return False
