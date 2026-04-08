"""
Production Event Logger - Real-time Deployment Visibility

Streams critical production events to database for workspace debugging.
All database writes are non-blocking and fail-safe (errors don't crash bot).

Usage:
    from production_logger import prod_log
    
    # Log info event
    prod_log.info("token_discovered", "New token found", 
                  token_address="ABC123", token_name="TestToken")
    
    # Log error with stack trace
    prod_log.error("db_write_failed", "Failed to mark token", 
                   token_address="ABC123", error=exception)
"""

import json
import traceback
from datetime import datetime, timedelta
from models import app, db, ProductionLog


class ProductionLogger:
    """
    Non-blocking production event logger with automatic cleanup.
    """
    
    def __init__(self):
        self.enabled = True
        self._last_cleanup = datetime.utcnow()
    
    def _log(self, level, event_type, message, token_address=None, token_name=None, 
             token_symbol=None, details=None, error=None, execution_time_ms=None):
        """
        Internal logging method - fail-safe, never crashes bot.
        """
        if not self.enabled:
            return
        
        try:
            # Prepare log entry
            log_entry = ProductionLog(
                timestamp=datetime.utcnow(),
                level=level,
                event_type=event_type,
                message=message,
                token_address=token_address,
                token_name=token_name,
                token_symbol=token_symbol,
                execution_time_ms=execution_time_ms
            )
            
            # Add JSON details if provided
            if details:
                log_entry.details = json.dumps(details, default=str)
            
            # Add error information if provided
            if error:
                log_entry.error_type = type(error).__name__
                log_entry.stack_trace = ''.join(traceback.format_exception(type(error), error, error.__traceback__))
            
            # Write to database (within app context)
            with app.app_context():
                db.session.add(log_entry)
                db.session.commit()
                
            # Auto-cleanup old logs (once per hour)
            self._auto_cleanup()
                
        except Exception as e:
            try:
                print(f"⚠️ Production logger failed (non-fatal): {e}")
            except Exception:
                pass
    
    def _auto_cleanup(self):
        """
        Automatically delete logs older than 7 days.
        Runs once per hour to prevent database bloat.
        """
        try:
            now = datetime.utcnow()
            
            # Only run cleanup once per hour
            if (now - self._last_cleanup).total_seconds() < 3600:
                return
            
            self._last_cleanup = now
            cutoff_date = now - timedelta(days=7)
            
            with app.app_context():
                deleted_count = db.session.query(ProductionLog)\
                    .filter(ProductionLog.timestamp < cutoff_date)\
                    .delete()
                
                if deleted_count > 0:
                    db.session.commit()
                    print(f"✅ Cleaned up {deleted_count} old production logs (>7 days)")
                    
        except Exception as e:
            try:
                print(f"⚠️ Log cleanup failed (non-fatal): {e}")
            except Exception:
                pass
    
    def info(self, event_type, message, **kwargs):
        """Log INFO level event"""
        self._log('INFO', event_type, message, **kwargs)
    
    def warning(self, event_type, message, **kwargs):
        """Log WARNING level event"""
        self._log('WARNING', event_type, message, **kwargs)
    
    def error(self, event_type, message, **kwargs):
        """Log ERROR level event"""
        self._log('ERROR', event_type, message, **kwargs)
    
    def critical(self, event_type, message, **kwargs):
        """Log CRITICAL level event"""
        self._log('CRITICAL', event_type, message, **kwargs)
    
    def token_discovered(self, token_address, token_name, market_cap, liquidity):
        """Convenience method for token discovery events"""
        self.info(
            'token_discovered',
            f"New token discovered: {token_name}",
            token_address=token_address,
            token_name=token_name,
            details={'market_cap': market_cap, 'liquidity': liquidity}
        )
    
    def database_write(self, operation, token_address, success, error=None, details=None):
        """Convenience method for database write events"""
        if success:
            self.info(
                'database_write',
                f"Database {operation} succeeded",
                token_address=token_address,
                details=details
            )
        else:
            self.error(
                'database_write_failed',
                f"Database {operation} failed",
                token_address=token_address,
                error=error,
                details=details
            )
    
    def telegram_signal(self, signal_type, token_address, token_name, success, error=None):
        """Convenience method for Telegram signal events"""
        if success:
            self.info(
                'telegram_sent',
                f"Telegram {signal_type} signal sent: {token_name}",
                token_address=token_address,
                token_name=token_name,
                details={'signal_type': signal_type}
            )
        else:
            self.error(
                'telegram_failed',
                f"Telegram {signal_type} signal failed: {token_name}",
                token_address=token_address,
                token_name=token_name,
                error=error,
                details={'signal_type': signal_type}
            )
    
    def monitoring_event(self, event_type, token_address, token_name, success, details=None, error=None):
        """Convenience method for monitoring events"""
        if success:
            self.info(
                f'monitoring_{event_type}',
                f"Monitoring {event_type}: {token_name}",
                token_address=token_address,
                token_name=token_name,
                details=details
            )
        else:
            self.error(
                f'monitoring_{event_type}_failed',
                f"Monitoring {event_type} failed: {token_name}",
                token_address=token_address,
                token_name=token_name,
                error=error,
                details=details
            )
    
    # ========================================
    # PIPELINE STAGE LOGGING (Architect-recommended structured logging)
    # ========================================
    
    def pipeline_stage(self, stage, token_address, token_name, outcome, reason=None, metrics=None, execution_time_ms=None):
        """
        Log pipeline stage transitions with standardized format.
        
        Stages: DISCOVERY, VOLUME_FILTER, CHART_FILTER, MARKET_VALIDATION, SECURITY_CHECK, 
                SOCIAL_VERIFICATION, AI_ANALYSIS, SIGNAL_GENERATION, MONITORING_START
        
        Outcomes: PASS, FAIL, SKIP, ERROR
        """
        details = {
            'stage': stage,
            'outcome': outcome,
            'reason': reason or 'No reason provided'
        }
        if metrics:
            details['metrics'] = metrics
        
        level = 'INFO' if outcome in ['PASS', 'SKIP'] else 'WARNING'
        message = f"[{stage}] {outcome}: {token_name} - {reason or 'OK'}"
        
        self._log(level, f'pipeline_{stage.lower()}', message,
                 token_address=token_address, token_name=token_name,
                 details=details, execution_time_ms=execution_time_ms)
    
    def ai_decision(self, decision_type, token_address, token_name, confidence, signal_type=None, 
                   reasoning=None, metrics=None, execution_time_ms=None):
        """
        Log AI decision (Entry AI or Exit AI) with full context.
        
        decision_type: ENTRY_AI, EXIT_AI, CONSENSUS_CHECK
        """
        details = {
            'decision_type': decision_type,
            'confidence': confidence,
            'signal_type': signal_type,
            'reasoning': reasoning
        }
        if metrics:
            details['metrics'] = metrics
        
        message = f"[{decision_type}] {signal_type or 'Decision'} @ {confidence}% confidence: {token_name}"
        
        self.info(f'ai_{decision_type.lower()}', message,
                 token_address=token_address, token_name=token_name,
                 details=details, execution_time_ms=execution_time_ms)
    
    def exit_decision(self, action, token_address, token_name, roi, exit_score, hold_score, 
                     reasoning=None, chart_analysis=None, execution_time_ms=None):
        """
        Log Exit AI decision with scoring breakdown.
        
        action: HOLD, SELL, TP_1, TP_2, TP_3, TP_4
        """
        details = {
            'action': action,
            'current_roi': roi,
            'exit_score': exit_score,
            'hold_score': hold_score,
            'score_margin': exit_score - hold_score,
            'reasoning': reasoning,
            'chart_analysis': chart_analysis
        }
        
        message = f"[EXIT AI] {action} @ {roi:+.1f}% ROI | Exit={exit_score:.2f} Hold={hold_score:.2f}: {token_name}"
        
        self.info('exit_ai_decision', message,
                 token_address=token_address, token_name=token_name,
                 details=details, execution_time_ms=execution_time_ms)
    
    def monitoring_lifecycle(self, lifecycle_event, session_id, token_address, token_name, 
                           details=None, execution_time_ms=None):
        """
        Log monitoring lifecycle events with session tracking.
        
        lifecycle_event: SESSION_START, HEARTBEAT, ATH_UPDATE, SESSION_STOP
        """
        event_details = {
            'lifecycle_event': lifecycle_event,
            'session_id': session_id
        }
        if details:
            event_details.update(details)
        
        message = f"[MONITORING] {lifecycle_event} - {token_name} (session: {session_id[:8]}...)"
        
        self.info(f'monitoring_{lifecycle_event.lower()}', message,
                 token_address=token_address, token_name=token_name,
                 details=event_details, execution_time_ms=execution_time_ms)
    
    def signal_bus(self, bus_event, token_address, token_name, signal_type, 
                  outcome, reason=None, details=None):
        """
        Log signal bus operations (queue, dedupe, send, fallback).
        
        bus_event: QUEUE_INTAKE, DEDUPE_CHECK, TELEGRAM_SEND, DB_PERSIST, FALLBACK
        outcome: SUCCESS, DUPLICATE, FAILED, SKIPPED
        """
        event_details = {
            'bus_event': bus_event,
            'signal_type': signal_type,
            'outcome': outcome,
            'reason': reason
        }
        if details:
            event_details.update(details)
        
        message = f"[SIGNAL BUS] {bus_event} - {signal_type} for {token_name}: {outcome}"
        
        level = 'INFO' if outcome in ['SUCCESS', 'DUPLICATE', 'SKIPPED'] else 'WARNING'
        self._log(level, f'signal_bus_{bus_event.lower()}', message,
                 token_address=token_address, token_name=token_name,
                 details=event_details)
    
    def security_check(self, token_address, token_name, security_score, flags, 
                      passed, rejection_reason=None, metrics=None, execution_time_ms=None):
        """
        Log security verification results with structured scoring.
        """
        details = {
            'security_score': security_score,
            'flags': flags,
            'passed': passed,
            'rejection_reason': rejection_reason,
            'metrics': metrics or {}
        }
        
        outcome = "PASS" if passed else "FAIL"
        message = f"[SECURITY] {outcome} - Score: {security_score} - {token_name}"
        
        level = 'INFO' if passed else 'WARNING'
        self._log(level, 'security_check', message,
                 token_address=token_address, token_name=token_name,
                 details=details, execution_time_ms=execution_time_ms)


# Global instance
prod_log = ProductionLogger()


# Quick query helpers for workspace debugging and AI learning visibility
def get_ai_learning_stats():
    """
    Get AI learning statistics - shows what the AI has learned from exit signals.
    
    Returns:
        dict: Statistics about AI learning progress
    """
    try:
        from models import app, db, ExitSignal
        
        with app.app_context():
            total_exits = ExitSignal.query.count()
            
            if total_exits == 0:
                return {
                    'total_exits': 0,
                    'message': 'No exit signals yet - AI will start learning after first exit'
                }
            
            # Get outcome breakdown
            wins = ExitSignal.query.filter_by(outcome_category='WIN').count()
            losses = ExitSignal.query.filter_by(outcome_category='LOSS').count()
            breakeven = ExitSignal.query.filter_by(outcome_category='BREAKEVEN').count()
            
            # Get exit type breakdown
            tp_exits = ExitSignal.query.filter(ExitSignal.exit_type.like('TP%')).count()
            sell_exits = ExitSignal.query.filter_by(exit_type='SELL').count()
            
            # Calculate average ROI
            avg_roi_query = db.session.query(db.func.avg(ExitSignal.exit_roi_pct)).scalar()
            avg_roi = round(float(avg_roi_query), 2) if avg_roi_query else 0
            
            # Calculate average max ROI (best potential)
            avg_max_roi_query = db.session.query(db.func.avg(ExitSignal.max_roi_pct)).scalar()
            avg_max_roi = round(float(avg_max_roi_query), 2) if avg_max_roi_query else 0
            
            # Get most recent exit
            latest_exit = ExitSignal.query.order_by(ExitSignal.exit_timestamp.desc()).first()
            
            return {
                'total_exits': total_exits,
                'win_rate': round((wins / total_exits) * 100, 1) if total_exits > 0 else 0,
                'outcomes': {
                    'wins': wins,
                    'losses': losses,
                    'breakeven': breakeven
                },
                'exit_types': {
                    'take_profits': tp_exits,
                    'sells': sell_exits
                },
                'performance': {
                    'avg_roi_at_exit': avg_roi,
                    'avg_max_roi_potential': avg_max_roi,
                    'avg_opportunity_missed': round(avg_max_roi - avg_roi, 2)
                },
                'latest_exit': {
                    'token': latest_exit.token_symbol if latest_exit else None,
                    'exit_type': latest_exit.exit_type if latest_exit else None,
                    'roi': latest_exit.exit_roi_pct if latest_exit else None,
                    'timestamp': latest_exit.exit_timestamp.isoformat() if latest_exit and latest_exit.exit_timestamp else None
                },
                'message': f'AI is learning from {total_exits} historical exits'
            }
    except Exception as e:
        return {'error': str(e)}


def get_recent_logs(limit=100, level=None, event_type=None, token_address=None):
    """
    Query recent production logs from workspace.
    
    Examples:
        # Get last 100 logs
        get_recent_logs()
        
        # Get errors only
        get_recent_logs(level='ERROR')
        
        # Get logs for specific token
        get_recent_logs(token_address='ABC123')
        
        # Get telegram events
        get_recent_logs(event_type='telegram_sent')
    """
    with app.app_context():
        query = db.session.query(ProductionLog)
        
        if level:
            query = query.filter(ProductionLog.level == level)
        if event_type:
            query = query.filter(ProductionLog.event_type == event_type)
        if token_address:
            query = query.filter(ProductionLog.token_address == token_address)
        
        return query.order_by(ProductionLog.timestamp.desc()).limit(limit).all()


def get_logs_for_token(token_address):
    """Get all logs for a specific token (useful for debugging specific signals)"""
    return get_recent_logs(token_address=token_address, limit=1000)


def get_error_summary(hours=24):
    """Get summary of errors in last N hours"""
    with app.app_context():
        cutoff = datetime.utcnow() - timedelta(hours=hours)
        
        errors = db.session.query(
            ProductionLog.event_type,
            ProductionLog.error_type,
            db.func.count(ProductionLog.id).label('count')
        ).filter(
            ProductionLog.timestamp >= cutoff,
            ProductionLog.level.in_(['ERROR', 'CRITICAL'])
        ).group_by(
            ProductionLog.event_type,
            ProductionLog.error_type
        ).all()
        
        return errors
