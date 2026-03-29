"""
Durable PostgreSQL persistence layer for hourly metrics.
Ensures all statistics survive deployments and restarts.
Also provides Telegram audit logging for historical queries.

🔥 FIX (Dec 3, 2025): Added retry logic for SSL connection failures
"""
import json
import logging
import time
from datetime import datetime
from typing import Dict, List, Optional
from contextlib import contextmanager
from sqlalchemy.orm import Session
from sqlalchemy.exc import InterfaceError, OperationalError, InvalidRequestError, StatementError, DBAPIError
from models import db, HourlyStatistics, TelegramAuditLog, app

logger = logging.getLogger(__name__)


def _get_signal_threshold() -> int:
    """Return the actual BUY signal score floor from entry_gates module."""
    try:
        from entry_gates import _SIGNAL_BUY_FLOOR
        return int(_SIGNAL_BUY_FLOOR)
    except Exception:
        return 50  # fallback: matches entry_gates._SIGNAL_BUY_FLOOR default (SPECULATIVE min)


def _is_ssl_connection_error(error: Exception) -> bool:
    """Check if error is an SSL/connection error that should be retried."""
    error_str = str(error).lower()
    return 'ssl' in error_str or 'connection' in error_str or 'closed' in error_str


class HourlyMetricsDB:
    """
    Thread-safe database persistence for hourly pipeline metrics.
    All metrics accumulate in PostgreSQL throughout the hour.
    
    🔥 FIX (Dec 3, 2025): Added retry logic for SSL connection failures
    """
    
    def __init__(self):
        # Initialize within app context
        with app.app_context():
            self._ensure_stats_row()
    
    @contextmanager
    def _get_session(self):
        """
        Context manager for database sessions with Flask app context.
        
        Note: Retry logic is handled in the calling methods, not here.
        This keeps the context manager simple and single-yield compliant.
        """
        with app.app_context():
            session = db.session
            try:
                yield session
                session.commit()
            except Exception as e:
                session.rollback()
                logger.error(f"Database session error: {e}")
                raise
    
    def _execute_with_retry(self, operation_func, operation_name: str, max_retries: int = 3):
        """
        🔥 FIX (Dec 3, 2025): Execute database operation with SSL retry logic.
        
        This is a separate method from _get_session because context managers
        with yield cannot support retry loops properly.
        """
        last_error = None
        
        for attempt in range(max_retries):
            try:
                if attempt > 0:
                    logger.info(f"🔄 [METRICS DB RETRY] Attempt {attempt + 1}/{max_retries} for {operation_name}")
                    try:
                        db.session.rollback()
                        db.session.remove()
                    except Exception:
                        pass
                    time.sleep(0.5 * (2 ** attempt))  # Exponential backoff
                
                with app.app_context():
                    result = operation_func()
                    db.session.commit()
                    return result
                    
            except (InterfaceError, OperationalError, InvalidRequestError, StatementError, DBAPIError) as db_error:
                last_error = db_error
                if _is_ssl_connection_error(db_error) and attempt < max_retries - 1:
                    logger.warning(f"⚠️ [METRICS DB] SSL/Connection error on attempt {attempt + 1}: {db_error}")
                    try:
                        db.session.rollback()
                        db.session.remove()
                        db.engine.dispose()
                    except Exception:
                        pass
                else:
                    logger.error(f"❌ [METRICS DB] Database error: {db_error}")
                    raise
                    
            except Exception as e:
                logger.error(f"❌ [METRICS DB] Unexpected error: {e}")
                raise
        
        logger.error(f"❌ [METRICS DB] All {max_retries} retries failed for {operation_name}")
        if last_error:
            raise last_error
        raise RuntimeError(f"All {max_retries} retries failed for {operation_name}")
    
    def _ensure_stats_row(self):
        """Ensure exactly one row exists in hourly_statistics table."""
        try:
            self._ensure_stats_row_inner()
        except Exception as _e:
            _estr = str(_e)
            if 'UndefinedColumn' in type(_e).__name__ or 'undefined column' in _estr.lower() or 'does not exist' in _estr:
                logger.warning(f"⚠️ [SCHEMA SELF-HEAL] Missing column detected — running emergency sync: {_e}")
                try:
                    from schema_synchronizer import sync_schema
                    sync_schema(db)
                    logger.info("✅ [SCHEMA SELF-HEAL] Emergency sync complete — retrying stats row")
                    self._ensure_stats_row_inner()
                except Exception as _repair_err:
                    logger.error(f"❌ [SCHEMA SELF-HEAL] Emergency sync failed: {_repair_err}")
                    raise
            else:
                raise

    def _ensure_stats_row_inner(self):
        """Inner implementation of _ensure_stats_row."""
        with self._get_session() as session:
            stats = session.query(HourlyStatistics).first()
            if not stats:
                stats = HourlyStatistics(
                    discovered=0,
                    validation_passed=0,
                    security_passed=0,
                    volume_blocked=0,
                    chart_blocked=0,
                    market_failed=0,
                    security_failed=0,
                    social_passed=0,
                    social_failed=0,
                    ai_analyzed=0,
                    buy_signals=0,
                    learning_signals=0,
                    total_signals=0,
                    tp_signals=0,
                    sell_signals=0,
                    telegram_sent=0,
                    telegram_failed=0,
                    api_errors=0,
                    rate_limits=0,
                    unique_tokens='[]',
                    rejected_reasons='{}',
                    top_performers='[]',
                    pipeline_entered=0,
                    stage_distribution='{}',
                    path_split='{}',
                    signal_tier_counts='{}',
                    score_distribution='{}',
                    entry_type_counts='{}',
                    start_time=datetime.utcnow()
                )
                session.add(stats)
                session.commit()
                logger.info("Created initial hourly_statistics row")
    
    def increment_counter(self, counter_name: str, amount: int = 1):
        """
        Atomically increment a counter in the database.
        Uses SELECT FOR UPDATE to prevent race conditions.
        
        🔥 FIX (Dec 3, 2025): Now uses retry wrapper for SSL connection failures
        """
        def _do_increment():
            stats = db.session.query(HourlyStatistics).with_for_update().first()
            if stats:
                current_value = getattr(stats, counter_name, 0) or 0
                setattr(stats, counter_name, current_value + amount)
                stats.updated_at = datetime.utcnow()
                logger.debug(f"Incremented {counter_name}: {current_value} -> {current_value + amount}")
        
        try:
            self._execute_with_retry(_do_increment, f"increment_{counter_name}")
        except Exception as e:
            logger.error(f"Failed to increment {counter_name}: {e}")
    
    def add_unique_token(self, token_address: str):
        """
        Add a token to the unique tokens list with row locking.
        
        🔥 FIX (Dec 3, 2025): Now uses retry wrapper for SSL connection failures
        """
        def _do_add_token():
            stats = db.session.query(HourlyStatistics).with_for_update().first()
            if stats:
                try:
                    unique_tokens = json.loads(stats.unique_tokens)
                except (json.JSONDecodeError, TypeError):
                    unique_tokens = []
                
                if token_address not in unique_tokens:
                    unique_tokens.append(token_address)
                    stats.unique_tokens = json.dumps(unique_tokens)
                    stats.updated_at = datetime.utcnow()
                    logger.debug(f"Added unique token: {token_address}")
        
        try:
            self._execute_with_retry(_do_add_token, f"add_token_{token_address[:8]}")
        except Exception as e:
            logger.error(f"Failed to add unique token: {e}")
    
    def add_rejection_reason(self, reason: str):
        """
        Track rejection reasons with row locking.
        
        🔥 FIX (Dec 3, 2025): Now uses retry wrapper for SSL connection failures
        """
        def _do_add_reason():
            stats = db.session.query(HourlyStatistics).with_for_update().first()
            if stats:
                try:
                    rejected_reasons = json.loads(stats.rejected_reasons)
                except (json.JSONDecodeError, TypeError):
                    rejected_reasons = {}
                
                rejected_reasons[reason] = rejected_reasons.get(reason, 0) + 1
                stats.rejected_reasons = json.dumps(rejected_reasons)
                stats.updated_at = datetime.utcnow()
        
        try:
            self._execute_with_retry(_do_add_reason, f"add_rejection_{reason[:20]}")
        except Exception as e:
            logger.error(f"Failed to add rejection reason: {e}")
    
    def add_top_performer(self, token_data: Dict):
        """
        Add a token to the top performers list with row locking.
        
        🔥 FIX (Dec 3, 2025): Now uses retry wrapper for SSL connection failures
        """
        def _do_add_performer():
            stats = db.session.query(HourlyStatistics).with_for_update().first()
            if stats:
                try:
                    top_performers = json.loads(stats.top_performers)
                except (json.JSONDecodeError, TypeError):
                    top_performers = []
                
                top_performers.append(token_data)
                top_performers = sorted(top_performers, 
                                      key=lambda x: x.get('roi', 0), 
                                      reverse=True)[:10]
                stats.top_performers = json.dumps(top_performers)
                stats.updated_at = datetime.utcnow()
        
        try:
            self._execute_with_retry(_do_add_performer, "add_top_performer")
        except Exception as e:
            logger.error(f"Failed to add top performer: {e}")
    
    def log_pipeline_entry(self, token_stage: str, pipeline_path: str):
        """
        Track pipeline entry: stage distribution and path split.
        Called once per first-time evaluation (not resumes) when Stage 1 runs.
        """
        def _do_log_entry():
            stats = db.session.query(HourlyStatistics).with_for_update().first()
            if stats:
                stage_key = str(token_stage or 'unknown').lower()
                path_key  = str(pipeline_path or 'STRUCTURE').upper()

                stats.pipeline_entered = (stats.pipeline_entered or 0) + 1

                try:
                    sd = json.loads(stats.stage_distribution or '{}')
                except (json.JSONDecodeError, TypeError):
                    sd = {}
                sd[stage_key] = sd.get(stage_key, 0) + 1
                stats.stage_distribution = json.dumps(sd)

                try:
                    ps = json.loads(stats.path_split or '{}')
                except (json.JSONDecodeError, TypeError):
                    ps = {}
                ps[path_key] = ps.get(path_key, 0) + 1
                stats.path_split = json.dumps(ps)

                stats.updated_at = datetime.utcnow()

        try:
            self._execute_with_retry(_do_log_entry, f"log_pipeline_entry_{token_stage}")
        except Exception as e:
            logger.error(f"Failed to log pipeline entry: {e}")

    def log_pipeline_pass(self, signal_tier: str, entry_type: str, score: int):
        """
        Track pipeline pass: signal tier, entry type, and score bucket.
        Called once per token that passes all 4 stages and generates a signal.
        """
        def _do_log_pass():
            stats = db.session.query(HourlyStatistics).with_for_update().first()
            if stats:
                tier_key  = str(signal_tier or 'UNKNOWN').upper()
                etype_key = str(entry_type or 'UNKNOWN').upper()
                s = int(score or 0)

                try:
                    tc = json.loads(stats.signal_tier_counts or '{}')
                except (json.JSONDecodeError, TypeError):
                    tc = {}
                tc[tier_key] = tc.get(tier_key, 0) + 1
                stats.signal_tier_counts = json.dumps(tc)

                try:
                    ec = json.loads(stats.entry_type_counts or '{}')
                except (json.JSONDecodeError, TypeError):
                    ec = {}
                ec[etype_key] = ec.get(etype_key, 0) + 1
                stats.entry_type_counts = json.dumps(ec)

                if s >= 90:
                    bucket = '90_100'
                elif s >= 75:
                    bucket = '75_89'
                elif s >= 60:
                    bucket = '60_74'
                elif s >= 50:
                    bucket = '50_59'
                else:
                    bucket = 'below_50'
                try:
                    sc = json.loads(stats.score_distribution or '{}')
                except (json.JSONDecodeError, TypeError):
                    sc = {}
                sc[bucket] = sc.get(bucket, 0) + 1
                stats.score_distribution = json.dumps(sc)

                stats.updated_at = datetime.utcnow()

        try:
            self._execute_with_retry(_do_log_pass, f"log_pipeline_pass_{signal_tier}")
        except Exception as e:
            logger.error(f"Failed to log pipeline pass: {e}")

    def log_exit_roi(self, token_name: str, roi_percent: float):
        """Log exit ROI for performance tracking (TP/SELL signals)."""
        try:
            logger.info(f"📊 Logging exit ROI: {token_name} at {roi_percent:+.1f}%")
            # For now, just log it - future enhancement could track average ROI in database
            # This is called on every TP/SELL signal to track exit performance
        except Exception as e:
            logger.error(f"Failed to log exit ROI: {e}")

    def log_pipeline_score(self, score: float):
        """
        Task #17: Log an all-token pipeline score (0-100) for score distribution tracking.
        Buckets: 0-20, 20-40, 40-60, 60-80, 80+.
        Also accumulates sum + count for average score reporting.
        """
        def _do_log_score():
            stats = db.session.query(HourlyStatistics).first()
            if not stats:
                return
            score_int = max(0, min(100, int(score)))
            if score_int < 20:
                bucket = '0_20'
            elif score_int < 40:
                bucket = '20_40'
            elif score_int < 60:
                bucket = '40_60'
            elif score_int < 80:
                bucket = '60_80'
            else:
                bucket = '80_plus'
            try:
                dist = json.loads(stats.all_score_distribution or '{}')
            except (json.JSONDecodeError, TypeError):
                dist = {}
            dist[bucket] = dist.get(bucket, 0) + 1
            stats.all_score_distribution = json.dumps(dist)
            stats.score_sum = (stats.score_sum or 0.0) + score_int
            stats.score_count = (stats.score_count or 0) + 1
        try:
            self._execute_with_retry(_do_log_score, "log_pipeline_score")
        except Exception as e:
            logger.error(f"Failed to log pipeline score: {e}")

    def log_stage_passed(self, stage_num: int):
        """
        Task #17: Increment stage2_passed or stage3_passed counter.
        stage_num must be 2 or 3.
        Uses with_for_update() to prevent race conditions under concurrent evaluations.
        """
        def _do_log_stage():
            stats = db.session.query(HourlyStatistics).with_for_update().first()
            if not stats:
                return
            if stage_num == 2:
                stats.stage2_passed = (stats.stage2_passed or 0) + 1
            elif stage_num == 3:
                stats.stage3_passed = (stats.stage3_passed or 0) + 1
            stats.updated_at = datetime.utcnow()
        try:
            self._execute_with_retry(_do_log_stage, f"log_stage_passed_{stage_num}")
        except Exception as e:
            logger.error(f"Failed to log stage {stage_num} passed: {e}")
    
    def get_current_stats(self) -> Dict:
        """
        Get current accumulated statistics from database.
        Returns a dictionary with all counters and metadata.
        
        🔥 FIX (Dec 3, 2025): Now uses retry wrapper for SSL connection failures
        """
        def _do_get_stats():
            stats = db.session.query(HourlyStatistics).first()
            if not stats:
                return self._empty_stats()
            
            try:
                unique_tokens = json.loads(stats.unique_tokens)
            except (json.JSONDecodeError, TypeError):
                unique_tokens = []
            
            try:
                rejected_reasons = json.loads(stats.rejected_reasons)
            except (json.JSONDecodeError, TypeError):
                rejected_reasons = {}
            
            try:
                top_performers = json.loads(stats.top_performers)
            except (json.JSONDecodeError, TypeError):
                top_performers = []
            
            def _parse_json(raw, default):
                try:
                    return json.loads(raw or json.dumps(default))
                except (json.JSONDecodeError, TypeError):
                    return default

            return {
                'discovered': stats.discovered,
                'validation_passed': stats.validation_passed,
                'security_passed': stats.security_passed,
                'volume_blocked': stats.volume_blocked,
                'chart_blocked': stats.chart_blocked,
                'market_failed': stats.market_failed,
                'security_failed': stats.security_failed,
                'social_passed': stats.social_passed,
                'social_failed': stats.social_failed,
                'ai_analyzed': stats.ai_analyzed,
                'buy_signals': stats.buy_signals,
                'learning_signals': stats.learning_signals,
                'total_signals': stats.total_signals,
                'tp_signals': stats.tp_signals,
                'sell_signals': stats.sell_signals,
                'telegram_sent': stats.telegram_sent,
                'telegram_failed': stats.telegram_failed,
                'api_errors': stats.api_errors,
                'rate_limits': stats.rate_limits,
                'unique_tokens': unique_tokens,
                'rejected_reasons': rejected_reasons,
                'top_performers': top_performers,
                'pipeline_entered': stats.pipeline_entered or 0,
                'stage_distribution': _parse_json(stats.stage_distribution, {}),
                'path_split': _parse_json(stats.path_split, {}),
                'signal_tier_counts': _parse_json(stats.signal_tier_counts, {}),
                'score_distribution': _parse_json(stats.score_distribution, {}),
                'entry_type_counts': _parse_json(stats.entry_type_counts, {}),
                'all_score_distribution': _parse_json(stats.all_score_distribution, {}),
                'score_sum': stats.score_sum or 0.0,
                'score_count': stats.score_count or 0,
                'stage2_passed': stats.stage2_passed or 0,
                'stage3_passed': stats.stage3_passed or 0,
                'signal_threshold': _get_signal_threshold(),
                'start_time': stats.start_time,
                'updated_at': stats.updated_at
            }
        
        try:
            return self._execute_with_retry(_do_get_stats, "get_current_stats")
        except Exception as e:
            logger.error(f"Failed to get current stats: {e}")
            return self._empty_stats()
    
    def get_and_reset_stats(self) -> Dict:
        """
        ATOMIC: Get current stats snapshot and reset counters in single transaction.
        Prevents race condition where discovery thread increments counters between read and reset.
        Uses SELECT FOR UPDATE to lock the row during the entire operation.
        Returns: Dictionary with snapshot of stats before reset.
        
        🔥 FIX (Dec 3, 2025): Now uses retry wrapper for SSL connection failures
        """
        def _do_get_and_reset():
            # Lock row for exclusive access during this transaction
            stats = db.session.query(HourlyStatistics).with_for_update().first()
            if not stats:
                return self._empty_stats()
            
            # Parse JSON fields
            try:
                unique_tokens = json.loads(stats.unique_tokens)
            except (json.JSONDecodeError, TypeError):
                unique_tokens = []
            
            try:
                rejected_reasons = json.loads(stats.rejected_reasons)
            except (json.JSONDecodeError, TypeError):
                rejected_reasons = {}
            
            try:
                top_performers = json.loads(stats.top_performers)
            except (json.JSONDecodeError, TypeError):
                top_performers = []
            
            def _pj(raw, default):
                try:
                    return json.loads(raw or json.dumps(default))
                except (json.JSONDecodeError, TypeError):
                    return default

            # Create snapshot of current stats
            snapshot = {
                'discovered': stats.discovered,
                'validation_passed': stats.validation_passed,
                'security_passed': stats.security_passed,
                'volume_blocked': stats.volume_blocked,
                'chart_blocked': stats.chart_blocked,
                'market_failed': stats.market_failed,
                'security_failed': stats.security_failed,
                'social_passed': stats.social_passed,
                'social_failed': stats.social_failed,
                'ai_analyzed': stats.ai_analyzed,
                'buy_signals': stats.buy_signals,
                'learning_signals': stats.learning_signals,
                'total_signals': stats.total_signals,
                'tp_signals': stats.tp_signals,
                'sell_signals': stats.sell_signals,
                'telegram_sent': stats.telegram_sent,
                'telegram_failed': stats.telegram_failed,
                'api_errors': stats.api_errors,
                'rate_limits': stats.rate_limits,
                'unique_tokens': unique_tokens,
                'rejected_reasons': rejected_reasons,
                'top_performers': top_performers,
                'pipeline_entered': stats.pipeline_entered or 0,
                'stage_distribution': _pj(stats.stage_distribution, {}),
                'path_split': _pj(stats.path_split, {}),
                'signal_tier_counts': _pj(stats.signal_tier_counts, {}),
                'score_distribution': _pj(stats.score_distribution, {}),
                'entry_type_counts': _pj(stats.entry_type_counts, {}),
                'all_score_distribution': _pj(stats.all_score_distribution, {}),
                'score_sum': stats.score_sum or 0.0,
                'score_count': stats.score_count or 0,
                'stage2_passed': stats.stage2_passed or 0,
                'stage3_passed': stats.stage3_passed or 0,
                'signal_threshold': _get_signal_threshold(),
                'start_time': stats.start_time,
                'updated_at': stats.updated_at
            }
            
            # Reset all counters to zero (while row is still locked)
            stats.pipeline_entered = 0
            stats.discovered = 0
            stats.validation_passed = 0
            stats.security_passed = 0
            stats.volume_blocked = 0
            stats.chart_blocked = 0
            stats.market_failed = 0
            stats.security_failed = 0
            stats.social_passed = 0
            stats.social_failed = 0
            stats.ai_analyzed = 0
            stats.buy_signals = 0
            stats.learning_signals = 0
            stats.total_signals = 0
            stats.tp_signals = 0
            stats.sell_signals = 0
            stats.telegram_sent = 0
            stats.telegram_failed = 0
            stats.api_errors = 0
            stats.rate_limits = 0
            stats.unique_tokens = '[]'
            stats.rejected_reasons = '{}'
            stats.top_performers = '[]'
            stats.stage_distribution = '{}'
            stats.path_split = '{}'
            stats.signal_tier_counts = '{}'
            stats.score_distribution = '{}'
            stats.entry_type_counts = '{}'
            stats.all_score_distribution = '{}'
            stats.score_sum = 0.0
            stats.score_count = 0
            stats.stage2_passed = 0
            stats.stage3_passed = 0
            stats.start_time = datetime.utcnow()
            stats.updated_at = datetime.utcnow()
            
            logger.info(f"🔒 ATOMIC snapshot+reset: captured {snapshot['discovered']} discovered tokens, reset to 0")
            
            return snapshot
        
        try:
            return self._execute_with_retry(_do_get_and_reset, "get_and_reset_stats")
        except Exception as e:
            logger.error(f"Failed to get and reset stats: {e}")
            return self._empty_stats()
    
    def _empty_stats(self) -> Dict:
        """Return empty statistics structure."""
        return {
            'discovered': 0,
            'validation_passed': 0,
            'security_passed': 0,
            'volume_blocked': 0,
            'chart_blocked': 0,
            'market_failed': 0,
            'security_failed': 0,
            'social_passed': 0,
            'social_failed': 0,
            'ai_analyzed': 0,
            'buy_signals': 0,
            'learning_signals': 0,
            'total_signals': 0,
            'tp_signals': 0,
            'sell_signals': 0,
            'telegram_sent': 0,
            'telegram_failed': 0,
            'api_errors': 0,
            'rate_limits': 0,
            'unique_tokens': [],
            'rejected_reasons': {},
            'top_performers': [],
            'pipeline_entered': 0,
            'stage_distribution': {},
            'path_split': {},
            'signal_tier_counts': {},
            'score_distribution': {},
            'entry_type_counts': {},
            'all_score_distribution': {},
            'score_sum': 0.0,
            'score_count': 0,
            'stage2_passed': 0,
            'stage3_passed': 0,
            'signal_threshold': _get_signal_threshold(),
            'start_time': datetime.utcnow(),
            'updated_at': datetime.utcnow()
        }
    
    def reset_hourly_stats(self):
        """
        Reset all counters after hourly report is generated.
        Preserves database row but zeros all metrics.
        
        🔥 FIX (Dec 3, 2025): Now uses retry wrapper for SSL connection failures
        """
        def _do_reset():
            stats = db.session.query(HourlyStatistics).first()
            if stats:
                stats.discovered = 0
                stats.validation_passed = 0
                stats.security_passed = 0
                stats.volume_blocked = 0
                stats.chart_blocked = 0
                stats.market_failed = 0
                stats.security_failed = 0
                stats.social_passed = 0
                stats.social_failed = 0
                stats.ai_analyzed = 0
                stats.buy_signals = 0
                stats.learning_signals = 0
                stats.total_signals = 0
                stats.tp_signals = 0
                stats.sell_signals = 0
                stats.telegram_sent = 0
                stats.telegram_failed = 0
                stats.api_errors = 0
                stats.rate_limits = 0
                stats.unique_tokens = '[]'
                stats.rejected_reasons = '{}'
                stats.top_performers = '[]'
                stats.pipeline_entered = 0
                stats.stage_distribution = '{}'
                stats.path_split = '{}'
                stats.signal_tier_counts = '{}'
                stats.score_distribution = '{}'
                stats.entry_type_counts = '{}'
                stats.all_score_distribution = '{}'
                stats.score_sum = 0.0
                stats.score_count = 0
                stats.stage2_passed = 0
                stats.stage3_passed = 0
                stats.start_time = datetime.utcnow()
                stats.updated_at = datetime.utcnow()
                logger.info("Reset hourly statistics in database")
        
        try:
            self._execute_with_retry(_do_reset, "reset_hourly_stats")
        except Exception as e:
            logger.error(f"Failed to reset hourly stats: {e}")
    
    def update_last_report_time(self, report_slot: datetime):
        """
        Update the last report timestamp for deduplication with row locking.
        
        🔥 FIX (Dec 3, 2025): Now uses retry wrapper for SSL connection failures
        """
        def _do_update():
            stats = db.session.query(HourlyStatistics).with_for_update().first()
            if stats:
                stats.last_report_time = datetime.utcnow()
                stats.last_report_slot = report_slot
                stats.updated_at = datetime.utcnow()
                logger.info(f"✅ Updated last report time to {report_slot} with DB lock")
        
        try:
            self._execute_with_retry(_do_update, "update_last_report_time")
        except Exception as e:
            logger.error(f"Failed to update last report time: {e}")
    
    def get_last_report_slot(self) -> Optional[datetime]:
        """
        Get the last hourly report slot to prevent duplicates with row locking.
        
        🔥 FIX (Dec 3, 2025): Now uses retry wrapper for SSL connection failures
        """
        def _do_get():
            stats = db.session.query(HourlyStatistics).with_for_update().first()
            if stats:
                slot = stats.last_report_slot
                logger.debug(f"🔍 Retrieved last report slot: {slot} (with DB lock)")
                return slot
            return None
        
        try:
            return self._execute_with_retry(_do_get, "get_last_report_slot")
        except Exception as e:
            logger.error(f"Failed to get last report slot: {e}")
            return None
    
    def check_and_set_report_slot(self, report_slot: datetime) -> bool:
        """
        Atomically check if report was sent for this slot, and set it if not.
        Returns True if report should be sent (slot was not previously set).
        Returns False if report was already sent for this slot.
        Uses database-level locking to prevent race conditions.
        
        🔥 FIX (Dec 3, 2025): Now uses retry wrapper for SSL connection failures
        """
        def _do_check_and_set():
            import datetime as _dt_mod
            # Normalise report_slot to UTC-naive so the comparison is reliable.
            # PostgreSQL stores naive datetimes (UTC); the incoming value is a
            # tz-aware Berlin datetime.  Python never considers aware == naive,
            # so WITHOUT this conversion every process would think the slot is
            # unclaimed and send a duplicate all-zeros report.
            if hasattr(report_slot, 'tzinfo') and report_slot.tzinfo is not None:
                _utc_slot = report_slot.astimezone(_dt_mod.timezone.utc).replace(tzinfo=None)
            else:
                _utc_slot = report_slot

            # Lock the row for this entire transaction
            stats = db.session.query(HourlyStatistics).with_for_update().first()
            if stats:
                last_slot = stats.last_report_slot

                # Check if report was already sent for this hour slot
                # Compare UTC-naive on both sides so the equality is reliable
                _last_utc = last_slot
                if _last_utc is not None and hasattr(_last_utc, 'tzinfo') and _last_utc.tzinfo is not None:
                    _last_utc = _last_utc.astimezone(_dt_mod.timezone.utc).replace(tzinfo=None)

                if _last_utc and _last_utc == _utc_slot:
                    logger.warning(f"⚠️ [DB LOCK] Report already sent for slot {_utc_slot} (UTC)")
                    return False  # Don't send - already sent

                # Update the slot atomically (still holding the lock).
                # Always write UTC-naive so future comparisons stay consistent.
                stats.last_report_time = datetime.utcnow()
                stats.last_report_slot = _utc_slot
                stats.updated_at = datetime.utcnow()
                logger.info(f"✅ [DB LOCK] Atomically reserved slot {_utc_slot} (UTC) for report")
                return True  # Send the report

            # No stats row - something is wrong
            logger.error("❌ No hourly_statistics row found during check_and_set")
            return False
        
        try:
            return self._execute_with_retry(_do_check_and_set, "check_and_set_report_slot")
        except Exception as e:
            logger.error(f"Failed to check and set report slot: {e}")
            return False
    
    def log_telegram_send(
        self,
        message_type: str,
        channel_id: str,
        message_text: str,
        status_code: Optional[int] = None,
        success: bool = False,
        error_message: Optional[str] = None,
        token_address: Optional[str] = None,
        token_name: Optional[str] = None,
        token_symbol: Optional[str] = None,
        report_hour_slot: Optional[datetime] = None,
        telegram_response: Optional[str] = None
    ):
        """
        Log all Telegram message sends to audit table for historical queries.
        This creates a permanent record of what was sent when.
        
        🔥 FIX (Dec 3, 2025): Now uses retry wrapper for SSL connection failures
        """
        def _do_log():
            audit_log = TelegramAuditLog(
                message_type=message_type,
                channel_id=channel_id,
                message_text=message_text,
                message_length=len(message_text),
                status_code=status_code,
                success=success,
                error_message=error_message,
                token_address=token_address,
                token_name=token_name,
                token_symbol=token_symbol,
                sent_at=datetime.utcnow(),
                report_hour_slot=report_hour_slot,
                telegram_response=telegram_response
            )
            db.session.add(audit_log)
            logger.info(f"Logged Telegram send to audit: {message_type} to {channel_id} (success={success})")
        
        try:
            self._execute_with_retry(_do_log, f"log_telegram_{message_type}")
        except Exception as e:
            logger.error(f"Failed to log Telegram send: {e}")
    
    def get_hourly_reports_for_slot(self, hour_slot: datetime) -> List[Dict]:
        """
        Query all hourly reports sent for a specific hour slot.
        
        🔥 FIX (Dec 3, 2025): Now uses retry wrapper for SSL connection failures
        """
        def _do_get():
            reports = db.session.query(TelegramAuditLog).filter(
                TelegramAuditLog.message_type == 'HOURLY_REPORT',
                TelegramAuditLog.report_hour_slot == hour_slot
            ).order_by(TelegramAuditLog.sent_at).all()
            
            return [{
                'id': r.id,
                'channel_id': r.channel_id,
                'sent_at': r.sent_at,
                'success': r.success,
                'message_length': r.message_length,
                'message_text': r.message_text
            } for r in reports]
        
        try:
            return self._execute_with_retry(_do_get, "get_hourly_reports")
        except Exception as e:
            logger.error(f"Failed to get hourly reports: {e}")
            return []

    # ── Task #19: Lifecycle stage accuracy caching ───────────────────────────

    def cache_lifecycle_stage_accuracy(self, stage_stats: dict) -> None:
        """
        Task #19: Persist per-stage accuracy dict into hourly_statistics for
        fast retrieval in the hourly report without re-querying DeferAuditLog.

        stage_stats format: {stage_name: {'correct': int, 'total': int}}
        """
        if not stage_stats:
            return

        def _do_cache():
            stats = db.session.query(HourlyStatistics).first()
            if stats:
                stats.lifecycle_stage_accuracy_json = json.dumps(stage_stats)
                stats.updated_at = datetime.utcnow()
                logger.debug("[HourlyMetrics] Cached lifecycle stage accuracy: %d stages", len(stage_stats))

        try:
            self._execute_with_retry(_do_cache, "cache_lifecycle_stage_accuracy")
        except Exception as exc:
            logger.debug("[HourlyMetrics] cache_lifecycle_stage_accuracy error: %s", exc)

    def get_cached_lifecycle_stage_accuracy(self) -> dict:
        """
        Task #19: Retrieve the last cached per-stage accuracy dict.
        Returns empty dict when no cache exists.
        """
        def _do_get():
            stats = db.session.query(HourlyStatistics).first()
            if not stats or not stats.lifecycle_stage_accuracy_json:
                return {}
            try:
                return json.loads(stats.lifecycle_stage_accuracy_json)
            except (json.JSONDecodeError, TypeError):
                return {}

        try:
            return self._execute_with_retry(_do_get, "get_cached_lifecycle_stage_accuracy")
        except Exception as exc:
            logger.debug("[HourlyMetrics] get_cached_lifecycle_stage_accuracy error: %s", exc)
            return {}


metrics_db = HourlyMetricsDB()
