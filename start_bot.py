#!/usr/bin/env python3
"""
Simple startup script for the token discovery bot
Automatically starts Flask web dashboard in background
"""

# ================================
# FORCE PYTHON CACHE CLEAR
# ================================
import sys
# Clear Python bytecode cache to ensure we're running latest code
if hasattr(sys, 'dont_write_bytecode'):
    sys.dont_write_bytecode = True

# ================================
# AUTO-START FLASK WEB DASHBOARD
# ================================
import subprocess
import os
import time
import logging
import socket

def check_port_open(port, host='0.0.0.0', timeout=1):
    """Check if a port is open and accepting connections"""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(timeout)
        result = sock.connect_ex((host if host != '0.0.0.0' else '127.0.0.1', port))
        sock.close()
        return result == 0
    except:
        return False

# Start Flask/gunicorn in background (for web dashboard)
# ⚠️ DEPLOYMENT CHECK: Skip Flask subprocess if running in Replit deployment
# (deployment already manages the web server)
is_deployed = os.environ.get('REPL_DEPLOYMENT') == '1' or os.environ.get('REPLIT_DEPLOYMENT') == '1'

flask_log = None  # Initialize to prevent unbound errors
flask_process = None  # Initialize to prevent unbound errors

if is_deployed:
    print("🚀 Running in DEPLOYMENT mode - web dashboard managed by Replit")
else:
    print("🌐 Starting Flask web dashboard in background (workspace mode)...")
    
    # Production-safe: No PIPE (prevents deadlock), no --reload (prevents instability)
    flask_log = open('/tmp/flask_gunicorn.log', 'a')
    flask_process = subprocess.Popen(
        ['gunicorn', '--bind', '0.0.0.0:5000', 'main:app', '--workers', '2'],
        stdout=flask_log,
        stderr=flask_log,
        start_new_session=True  # Detach from parent
    )
    print(f"✅ Flask web dashboard started (PID: {flask_process.pid})")

# Verify Flask actually started successfully (skip if deployed)
if flask_process is not None:
    print("⏳ Verifying Flask startup...")
    startup_verified = False
    for attempt in range(10):  # Try for 10 seconds
        time.sleep(1)

        # Check if process is still alive
        if flask_process.poll() is not None:
            print(f"❌ CRITICAL: Flask exited early with code {flask_process.returncode}")
            print("📋 Last 20 lines of Flask log:")
            if flask_log is not None:
                flask_log.close()
            with open('/tmp/flask_gunicorn.log', 'r') as f:
                lines = f.readlines()
                print(''.join(lines[-20:]))
            print("⚠️ Continuing without web dashboard...")
            flask_process = None  # Mark as failed
            break

        # Check if port is accepting connections
        if check_port_open(5000):
            startup_verified = True
            print(f"✅ Flask verified running on port 5000 after {attempt + 1}s")
            break

    if not startup_verified and flask_process is not None:
        print("⚠️ Flask may not be fully ready, but continuing with bot startup...")
else:
    print("✅ Web dashboard handled by deployment - skipping local verification")

# ================================
# START TRADING BOT
# ================================
print("🤖 Starting Solana memecoin trading bot...")

# 🚫 NUCLEAR OPTION: Universal content-based blocker (patches ALL telegram methods)
import telegram_universal_blocker  # BLOCKS old format reports across all libraries

# 🛡️ CRITICAL: Install Telegram Network Guard FIRST to prevent bypasses
import telegram_network_guard  # This auto-installs protection

# 🔍 DEBUGGING: Install Telegram interceptor to trace all sends
import telegram_interceptor

import asyncio

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import the discovery modules directly
from solana_tracker_filtered_discovery import SolanaTrackerFilteredDiscovery
from simple_market_validator import validate_token_market_cap
# 🔒 NEW PUMP.FUN SECURITY GATE: 3-layer verification (GoPlus + On-Chain + Holder Concentration)
from pumpfun_security_gate import PumpFunSecurityGate
from social_verification import SocialVerifier
from super_ai_engine import initialize_super_ai, get_super_ai
from dexscreener_data_verifier import verify_token_data
from watchlist_manager import WatchlistManager
from watchlist_trigger import compute_trigger_score, batch_fetch_prices
from chart_analyzer import analyze_token_trend, chart_analyzer
from unified_sender import signal_bus  # BULLETPROOF DEDUPLICATION
# from fresh_telegram_sender import send_telegram_signal  # OLD - NO DEDUPLICATION
from token_memory_utils import load_discovered_token_memory, save_discovered_token_memory
from simple_rejection_tracker import rejection_tracker
# ENHANCEMENT: Import new hardening systems
from redis_rejection_cache import mark_token_rejected, is_token_rejected
from database_archiver import archive_rejected_token
from monitoring_hooks import increment_rugs_blocked, track_discovery_time, track_signal_sent, log_metrics_summary
from real_time_roi_tracker import roi_tracker
from signal_ratio_manager import signal_ratio_manager
import json
import time
from datetime import datetime

# Configure logging FIRST before any logger calls
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import retry system with fallback (may not be available in all deployments)
try:
    from token_retry_system import retry_system
except ImportError:
    logger.warning("⚠️ token_retry_system not available - retry functionality disabled")
    retry_system = None

# Import reliability monitor
from bot_reliability_monitor import heartbeat, start_monitoring

# Import Berlin timezone hourly reporter
from berlin_hourly_scheduler import berlin_scheduler

# 🔥 Import production logger for deployment visibility
from production_logger import prod_log
from deferred_entry_decision_engine import evaluate_deferred_token, DEDEDecision

USE_AI_AGENT = os.environ.get('USE_AI_AGENT', 'false').lower() == 'true'

if USE_AI_AGENT:
    from ai_decision_agent import evaluate_token as ai_evaluate_token, is_fallback_mode as ai_is_fallback, check_minimum_edge
    from ai_data_collector import collect_token_data as ai_collect_data
    from ai_decision_logger import log_decision as ai_log_decision
    import ai_wait_queue_manager as ai_wait_queue

# 🔥 CRITICAL FIX (Jan 12, 2026): Robust token age calculation
# Handles milliseconds vs seconds timestamps, timezone-aware strings, and clamps to >=0
def calculate_token_age_minutes(created_at, current_time_seconds=None) -> float:
    """
    Calculate token age in minutes from various timestamp formats.
    
    Args:
        created_at: Can be int/float (epoch ms or s), ISO string, or None
        current_time_seconds: Current time in seconds (defaults to time.time())
    
    Returns:
        Age in minutes, always >= 0
    """
    if current_time_seconds is None:
        current_time_seconds = time.time()
    
    if created_at is None:
        return 0.0
    
    try:
        # Handle numeric timestamps (could be seconds or milliseconds)
        if isinstance(created_at, (int, float)):
            # Detect milliseconds (timestamp > year 2001 in ms = 1e12)
            if created_at > 1e12:
                created_at_seconds = created_at / 1000
            else:
                created_at_seconds = created_at
            
            age_seconds = current_time_seconds - created_at_seconds
            age_minutes = max(0, age_seconds / 60)  # Clamp to >= 0
            return age_minutes
        
        # Handle ISO datetime strings
        if isinstance(created_at, str):
            from datetime import datetime, timezone
            
            # Normalize ISO string (handle 'Z' suffix)
            iso_str = str(created_at)
            if iso_str.endswith('Z'):
                iso_str = iso_str.replace('Z', '+00:00')
            
            # Parse and convert to timestamp
            try:
                created_dt = datetime.fromisoformat(iso_str)
                # If naive datetime, assume UTC
                if created_dt.tzinfo is None:
                    created_dt = created_dt.replace(tzinfo=timezone.utc)
                created_at_seconds = created_dt.timestamp()
            except ValueError:
                # Try parsing as epoch string
                created_at_seconds = float(iso_str)
                if created_at_seconds > 1e12:
                    created_at_seconds = created_at_seconds / 1000
            
            age_seconds = current_time_seconds - created_at_seconds
            age_minutes = max(0, age_seconds / 60)  # Clamp to >= 0
            return age_minutes
        
        # Unknown type - return 0
        logger.warning(f"⚠️ Unknown created_at type: {type(created_at)} = {created_at}")
        return 0.0
        
    except Exception as e:
        logger.warning(f"⚠️ Age calculation failed for {created_at}: {e}")
        return 0.0

async def _run_defer_audit_loop(audit_logger) -> None:
    """
    Combined background task for the Defer Audit System:
    - Every 30 min: fetch prices for pending records, apply MODE B simulation
    - Daily at 8am Berlin: send accuracy Telegram report
    """
    from zoneinfo import ZoneInfo
    BERLIN = ZoneInfo("Europe/Berlin")
    last_daily_report_date = None

    while True:
        await asyncio.sleep(1800)

        try:
            await audit_logger._check_pending_outcomes()
        except Exception:
            pass

        try:
            await audit_logger.link_trade_outcomes()
        except Exception:
            pass

        # DEFER ACCURACY daily report disabled (user preference — no longer needed)
        # await audit_logger.send_defer_accuracy_report()


async def main():
    """Main bot loop"""
    # 🔥 CRITICAL FIX: Push Flask app context for database operations
    from models import app, db
    app.app_context().push()
    logger.info("✅ Flask app context initialized for database operations")

    # 🔥 CRITICAL FIX: Bootstrap database schema (create tables if missing)
    # This ensures discovered_tokens, signal_history, exit_signals tables exist
    try:
        # 🔥 IMPORT ALL MODELS TO ENSURE TABLES ARE CREATED
        # Import here to ensure they're loaded before db.create_all()
        from models import (
            MonitoringSession, SignalHistory, DiscoveredToken,
            TokenRejection, ExitSignal, PositionContext, HourlyStatistics,
            TelegramAuditLog, ProductionLog, TokenPerformance,
            EntryChartPatterns, ExitChartPatterns, AIRejection,
            DeferAuditLog
        )
        logger.info("✅ All database models imported")
        
        # 🔥 ENHANCED LOGGING: Verify database connection and log details
        logger.info("💾 [DATABASE STARTUP] Verifying database connection...")
        
        # Test database connection
        db_engine = db.engine
        connection = db_engine.connect()
        
        # Log database connection details (masked for security)
        db_url_masked = str(db_engine.url).split('@')[1] if '@' in str(db_engine.url) else 'unknown'
        logger.info(f"💾 [DATABASE STARTUP] Connected to: {db_url_masked}")
        logger.info(f"💾 [DATABASE STARTUP] Driver: {db_engine.dialect.name}")
        try:
            # Pool size may not be available in all SQLAlchemy versions
            pool_size = getattr(db_engine.pool, 'size', 'unknown')
            logger.info(f"💾 [DATABASE STARTUP] Pool size: {pool_size}")
        except Exception:
            logger.info(f"💾 [DATABASE STARTUP] Pool info: available")
        
        # Test a simple query
        result = connection.execute(db.text("SELECT 1"))
        result.close()
        connection.close()
        logger.info("💾 [DATABASE STARTUP] Connection test PASSED ✅")
        
        # Create/verify schema - THIS WILL NOW CREATE monitoring_sessions TABLE!
        from psycopg2 import errors as pg_errors
        from sqlalchemy import exc, text
        
        schema_creation_success = False
        try:
            # First attempt: create all schema objects
            db.create_all()
            schema_creation_success = True
            logger.info("✅ Database schema verified/created - all tables ready")
            logger.info("🔥 CRITICAL: monitoring_sessions table created - exit AI can now work!")
        except exc.ProgrammingError as create_error:
            # Handle duplicate index errors (common in production with existing schemas)
            if isinstance(create_error.orig, (pg_errors.DuplicateTable, pg_errors.DuplicateObject)):
                logger.warning(f"⚠️ Duplicate database object detected (expected in production)")
                
                # Drop the specific duplicate index and retry
                error_str = str(create_error.orig)
                if 'idx_rejection_timestamp' in error_str:
                    logger.info("🔧 Attempting to recreate idx_rejection_timestamp safely...")
                    try:
                        db.session.execute(text("DROP INDEX IF EXISTS idx_rejection_timestamp CASCADE"))
                        db.session.commit()
                        logger.info("✅ Dropped existing index, retrying schema creation...")
                        
                        # Retry full schema creation
                        db.create_all()
                        schema_creation_success = True
                        logger.info("✅ Database schema successfully created after index cleanup")
                    except Exception as retry_error:
                        logger.warning(f"⚠️ Index cleanup failed: {retry_error}")
                        # Continue to fallback verification
                
                if not schema_creation_success:
                    logger.warning("⚠️ Using fallback: verifying schema completeness...")
                    # Fallback: verify all tables exist (indexes may be incomplete)
                    inspector = db.inspect(db.engine)
                    existing_tables = set(inspector.get_table_names())
                    expected_tables = {table.name for table in db.metadata.sorted_tables}
                    
                    missing = expected_tables - existing_tables
                    if missing:
                        logger.critical(f"❌ FATAL: Tables missing: {missing}")
                        raise RuntimeError(f"Incomplete schema - missing tables: {missing}")
                    
                    logger.info(f"✅ All {len(existing_tables)} tables exist (indexes may need manual migration)")
            else:
                # Re-raise non-duplicate errors
                raise
        
        # 🔥 ENHANCED LOGGING: Verify critical tables exist
        inspector = db.inspect(db.engine)
        tables = inspector.get_table_names()
        critical_tables = ['signal_history', 'exit_signals', 'discovered_tokens', 'production_logs']
        
        for table in critical_tables:
            if table in tables:
                logger.info(f"💾 [DATABASE STARTUP] Table '{table}' exists ✅")
            else:
                logger.error(f"💾 [DATABASE STARTUP] Table '{table}' MISSING ❌")
        
        logger.info(f"💾 [DATABASE STARTUP] Total tables: {len(tables)}")
        prod_log.info('bot_startup', '✅ Database schema verified/created - all tables ready')
        
        # Run schema synchronizer to add any new columns to existing tables
        # (db.create_all() only creates missing tables, not missing columns)
        try:
            from schema_synchronizer import sync_schema
            cols_added, cols_failed = sync_schema(db)
            if cols_added:
                logger.info(f"✅ [SCHEMA SYNC] Added {cols_added} missing column(s) to production DB")
            if cols_failed:
                logger.warning(f"⚠️ [SCHEMA SYNC] {cols_failed} column(s) failed to add")
        except Exception as _ss_err:
            logger.warning(f"⚠️ [SCHEMA SYNC] Schema sync error (non-fatal): {_ss_err}")
        
        # 🔥 CRITICAL: Initialize SuperAI with database session for AI learning
        logger.info("🧠 [SUPER AI] Initializing AI learning system with database...")
        try:
            initialize_super_ai()
            
            # CRITICAL HEALTH CHECK: Verify SuperAI loaded successfully
            ai_engine = get_super_ai()
            pattern_count = len(ai_engine.historical_data)
            
            # 🔧 TRANSACTION SAFETY: Rollback any failed transactions before health check
            # If SuperAI had database errors, transaction might be in error state
            if db.session.is_active:
                try:
                    db.session.rollback()
                    logger.debug("🔄 [DATABASE] Rolled back session before health check")
                except Exception as rollback_error:
                    logger.debug(f"⚠️ Session rollback warning (safe to ignore): {rollback_error}")
            
            # Check database to distinguish bootstrap from load failure
            from models import TokenPerformance
            try:
                db_record_count = db.session.query(TokenPerformance).filter(
                    TokenPerformance.total_roi_pct.isnot(None)
                ).count()
            except Exception as count_error:
                # If count fails (e.g., missing columns), assume bootstrap mode
                logger.warning(f"⚠️ [DATABASE] Could not query TokenPerformance: {count_error}")
                logger.warning(f"⚠️ [DATABASE] Assuming bootstrap mode - will rely on JSON fallback")
                db.session.rollback()  # Clear error state
                db_record_count = 0
            
            if pattern_count == 0:
                if db_record_count > 0:
                    # FAILURE MODE: Database has data but SuperAI didn't load it
                    logger.critical(f"❌ FATAL: Database has {db_record_count} TokenPerformance records but SuperAI loaded 0 patterns!")
                    logger.critical(f"❌ FATAL: This indicates a loading bug - check SQL query, filtering logic, and database session")
                    logger.critical(f"❌ FATAL: Bot cannot operate with degraded AI when historical data exists")
                    prod_log.critical('super_ai_load_failure', f'SuperAI failed to load {db_record_count} existing patterns from database')
                    raise RuntimeError(f"SuperAI failed to load {db_record_count} existing patterns from database - check logs for SQL errors")
                else:
                    # BOOTSTRAP MODE: First deployment, no data yet (expected)
                    logger.warning("⚠️ [BOOTSTRAP MODE] No historical data in token_performance table yet")
                    logger.warning("⚠️ [BOOTSTRAP MODE] Bot will collect data from first signals")
                    logger.warning("⚠️ [BOOTSTRAP MODE] 75% confidence threshold will block signals until data accumulates")
                    prod_log.info('super_ai_bootstrap', 'SuperAI initialized in bootstrap mode - no historical data yet')
            else:
                logger.info(f"✅ [SUPER AI] AI learning system initialized with {pattern_count} historical patterns")
                logger.info(f"📊 [SUPER AI] Database has {db_record_count} TokenPerformance records")
                prod_log.info('super_ai_initialized', f'SuperAI loaded {pattern_count} patterns from database')
                
        except RuntimeError as critical_error:
            # Critical errors (load failure with existing data) should stop the bot
            logger.critical(f"❌ FATAL: Cannot start bot - SuperAI initialization failed: {critical_error}")
            raise SystemExit(1)
        except Exception as ai_init_error:
            logger.error(f"❌ [SUPER AI] Failed to initialize AI system: {ai_init_error}", exc_info=True)
            logger.critical("❌ FATAL: Unexpected error during SuperAI initialization")
            raise SystemExit(1)
        
    except Exception as schema_error:
        logger.critical(f"❌ FATAL: Cannot create database schema: {schema_error}")
        logger.critical(f"❌ FATAL: Error type: {type(schema_error).__name__}")
        import traceback
        logger.critical(f"❌ FATAL: Traceback:\n{traceback.format_exc()}")
        prod_log.critical('database_bootstrap_failed', 'Failed to create database schema', error=schema_error)
        logger.critical("🛑 Bot cannot start without database tables - exiting")
        raise SystemExit(1)

    logger.info("🚀 Starting Solana Token Discovery Bot")
    logger.info("📊 Token tracking system has been reset - tracking new tokens only")

    if USE_AI_AGENT:
        logger.info("🧠 ========================================")
        logger.info("🧠 AI AGENT MODE: ENABLED (GPT-4o-mini)")
        logger.info("🧠 Entry pipeline: Security → AI Agent")
        logger.info("🧠 Stages 2-4 + SuperAI: BYPASSED")
        logger.info("🧠 ========================================")
        try:
            ai_wait_queue.rebuild_from_db()
            _queue_status = ai_wait_queue.get_queue_status()
            logger.info(f"🧠 AI WAIT queue rebuilt: {_queue_status.get('total', 0)} tokens restored from DB")
        except Exception as _wq_err:
            logger.warning(f"⚠️ AI WAIT queue rebuild failed (starting empty): {_wq_err}")
        prod_log.info('ai_agent_mode', '🧠 AI Agent mode ENABLED — Stages 2-4 + SuperAI bypassed')
    else:
        logger.info("📊 Legacy pipeline mode: Stages 1-4 + SuperAI")

    # Start reliability monitoring
    start_monitoring()

    # Start Berlin hourly report scheduler in background
    asyncio.create_task(berlin_scheduler.run())
    logger.info("✅ Berlin hourly report scheduler started - reports at XX:00 only")

    # Start passive learning tracker (learns from tokens post-exit)
    from passive_learning_tracker import passive_learning_tracker
    asyncio.create_task(passive_learning_tracker.run())
    logger.info("✅ Passive learning tracker started - hourly post-exit tracking")

    # Start Defer Audit System: outcome checker (30-min) + daily 8am Berlin report
    try:
        from defer_audit_system import defer_audit_logger as _defer_audit
        asyncio.create_task(_run_defer_audit_loop(_defer_audit))
        logger.info("✅ Defer Audit System started - outcome checker + daily 8am report")
    except Exception as _da_err:
        logger.warning(f"⚠️ Defer Audit System not started: {_da_err}")

    # Task #18: Start Signal Outcome Tracker (independent 4-hour price tracker for BUY signals)
    try:
        from signal_outcome_tracker import signal_outcome_tracker as _sot
        async def _run_signal_outcome_loop(_tracker) -> None:
            while True:
                await asyncio.sleep(1800)  # every 30 minutes
                try:
                    await _tracker.check_pending_outcomes()
                except Exception:
                    pass
        asyncio.create_task(_run_signal_outcome_loop(_sot))
        logger.info("✅ Signal Outcome Tracker started - checks BUY signal outcomes every 30 min")
    except Exception as _sot_err:
        logger.warning(f"⚠️ Signal Outcome Tracker not started: {_sot_err}")

    _ai_triggered_tokens = asyncio.Queue()

    if USE_AI_AGENT:
        async def _run_ai_wait_queue_monitor():
            while True:
                try:
                    await asyncio.sleep(60)
                    ai_wait_queue.cleanup_expired()
                    queue_status = ai_wait_queue.get_queue_status()
                    waiting_count = queue_status.get('active_count', 0)
                    if waiting_count == 0:
                        continue

                    wait_addresses = list(ai_wait_queue._wait_queue.keys())

                    prices = {}
                    for addr in wait_addresses:
                        try:
                            import requests as _req
                            _resp = _req.get(f"https://api.dexscreener.com/latest/dex/tokens/{addr}", timeout=5)
                            if _resp.status_code == 200:
                                _pairs = _resp.json().get('pairs', [])
                                if _pairs:
                                    prices[addr] = float(_pairs[0].get('priceUsd', 0) or 0)
                        except Exception:
                            pass
                        await asyncio.sleep(0.5)

                    triggered = ai_wait_queue.check_all_triggers(current_prices=prices)
                    if triggered:
                        logger.info(f"🧠 AI WAIT QUEUE: {len(triggered)} token(s) triggered for re-evaluation")

                    for t_info in triggered:
                        _tw_addr = t_info.get('address')
                        _tw_entry = t_info.get('entry', {})
                        _tw_trigger = t_info.get('trigger')
                        _tw_price = t_info.get('current_price', 0)

                        logger.info(f"🧠 WAIT RE-EVAL WORKER: {_tw_entry.get('symbol', _tw_addr)} triggered by {_tw_trigger}")
                        try:
                            _tw_token_data = _tw_entry.get('token_data', {})
                            _tw_data_packet = await ai_collect_data(_tw_addr, _tw_token_data, partial=True)
                            _tw_prev_eval = _tw_entry.get('latest_eval')
                            _tw_ai_result = ai_evaluate_token(_tw_data_packet, previous_eval=_tw_prev_eval, trigger_info=_tw_trigger)
                            _tw_decision = _tw_ai_result.get('decision', 'SKIP')

                            _tw_eval_num = _tw_entry.get('evaluation_count', 0) + 1
                            try:
                                _tw_dec_id = ai_log_decision(
                                    ai_result=_tw_ai_result, data_packet=_tw_data_packet,
                                    evaluation_type='WAIT_REEVAL', evaluation_number=_tw_eval_num,
                                    wait_token_id=_tw_entry.get('db_id'),
                                    previous_decision_id=_tw_entry.get('latest_decision_id'),
                                    data_collection_ms=_tw_data_packet.get('_collection_ms', 0)
                                )
                            except Exception:
                                _tw_dec_id = None

                            if _tw_decision == 'BUY':
                                await _ai_triggered_tokens.put({
                                    'address': _tw_addr,
                                    'entry': _tw_entry,
                                    'trigger': _tw_trigger,
                                    'current_price': _tw_price,
                                    'ai_result': _tw_ai_result,
                                    'decision_id': _tw_dec_id,
                                    '_ready_to_signal': True,
                                })
                                logger.info(f"🚀 WAIT→BUY: {_tw_entry.get('symbol', _tw_addr)} — queued for signal")
                            elif _tw_decision == 'WAIT':
                                ai_wait_queue.update_after_reeval(_tw_addr, _tw_ai_result, _tw_dec_id)
                                logger.info(f"⏳ WAIT→WAIT: {_tw_entry.get('symbol', _tw_addr)} — still waiting (eval #{_tw_eval_num})")
                            else:
                                ai_wait_queue.resolve(_tw_addr, 'AI_SKIP_ON_REEVAL')
                                logger.info(f"❌ WAIT→SKIP: {_tw_entry.get('symbol', _tw_addr)}")
                        except Exception as _tw_err:
                            logger.error(f"❌ WAIT re-eval error for {_tw_addr}: {_tw_err}")

                except Exception as _wq_loop_err:
                    logger.error(f"❌ AI WAIT queue monitor error: {_wq_loop_err}")
                    await asyncio.sleep(30)

        asyncio.create_task(_run_ai_wait_queue_monitor())
        logger.info("✅ AI WAIT queue monitor started - checks triggers every 60s")

    # Initialize components
    solana_tracker_discovery = SolanaTrackerFilteredDiscovery()
    # 🔒 NEW: Initialize Pump.fun Security Gate with 3-layer verification
    security_verifier = PumpFunSecurityGate(fail_closed=True)
    social_verifier = SocialVerifier()
    # 📋 Watchlist: continuous token monitoring for developing bullish setups
    watchlist_manager = WatchlistManager()

    # Initialize token monitoring system for take-profit and sell signals
    # 🔥 CRITICAL: Initialize to None BEFORE try block for proper variable scope
    token_monitor_manager = None
    try:
        from token_monitoring_manager import token_monitor_manager, _recently_closed, _REENTRY_COOLDOWN_SECONDS
        await token_monitor_manager.recovery_startup()
        logger.info("✅ Token monitoring system initialized successfully")
        prod_log.info('monitoring_init', '✅ Token monitoring system initialized successfully')

        # Inject state_manager into berlin_scheduler to show active positions
        berlin_scheduler.state_manager = token_monitor_manager.state_manager
        logger.info("✅ Berlin scheduler connected to monitoring state")
    except Exception as e:
        # 🛡️ DEFENSIVE: Full traceback logging for fresh deployment debugging
        import traceback
        error_traceback = ''.join(traceback.format_exception(type(e), e, e.__traceback__))
        logger.error(f"❌ Failed to initialize token monitoring system: {e}")
        logger.error(f"📋 Full traceback:\n{error_traceback}")
        prod_log.error('monitoring_init_failed', f'Failed to initialize monitoring system: {e}\n{error_traceback}')
        logger.error(f"⚠️ Continuing without monitoring - signals will be sent but no exit tracking")
        token_monitor_manager = None  # Explicitly set to None on failure

    # ✅ Use unified telegram sender (single source of truth - no more duplicates!)

    processed_tokens = set()
    last_reset_time = time.time()
    _signals_expected = 0
    _signals_sent = 0
    
    # 🔥 DEFER QUEUE (Jan 11, 2026): Tokens too new (<3min) are queued for recheck
    # Dict of {token_address: {'token_data': data, 'defer_until': timestamp, 'discovered_at': timestamp}}
    deferred_tokens = {}

    # Task #23 (Mar 2026): ADAPTIVE REJECTION COOLDOWN
    # Hard-blocked tokens are cached here to skip re-evaluation until the cooldown expires.
    # Format: {token_address: {'expires': float, 'reason': str}}
    _rejection_cooldown: Dict[str, dict] = {}

    # Cooldown durations by blocking check type (seconds)
    _REJECTION_COOLDOWN_MAP = {
        'PND_VERTICAL_DUMPS': 3600,
        'DEAD_TOKEN': 3600,
        'NO_STRUCTURE': 1800,
        'LIVE_REGIME_DEAD_REBOUND': 1200,
        'STRUCTURE_TYPE_D': 900,
        'ENTRY_GATE_HARD_BLOCK': 1200,
    }
    _REJECTION_COOLDOWN_DEFAULT = 1200  # 20 min fallback

    while True:
        try:
            # Send heartbeat to reliability monitor
            heartbeat()

            logger.info("🔍 Starting discovery cycle...")

            # Load memory
            discovered_token_memory = load_discovered_token_memory()
            current_time = time.time()

            # Reset processed tokens every 30 minutes to allow reprocessing
            if current_time - last_reset_time > 1800:  # 30 minutes
                processed_tokens.clear()
                last_reset_time = current_time
                logger.info("🔄 Reset processed tokens cache - allowing reprocessing")
            
            # 🔥 PROCESS DEFERRED TOKENS (Jan 11, 2026)
            # Check if any deferred tokens are now ready for re-evaluation
            ready_deferred = []
            expired_deferred = []
            for addr, defer_info in list(deferred_tokens.items()):
                if current_time >= defer_info['defer_until']:
                    token_copy = defer_info['token_data'].copy()
                    token_copy['_defer_discovered_at'] = defer_info['discovered_at']
                    token_copy['_dede_snapshot'] = defer_info.get('dede_snapshot', {})
                    # 🔥 Mar 2026: Carry defer_resume_stage so Stage 1 re-check path is preserved
                    _resume_stage = defer_info.get('defer_resume_stage', 0)
                    _defer_type = defer_info.get('defer_type', '')
                    if _resume_stage:
                        token_copy['_defer_resume_stage'] = _resume_stage
                    if _defer_type:
                        token_copy['_defer_type'] = _defer_type
                    _is_stage1 = _resume_stage == 1
                    # Stage-4 visibility fix: token_data.copy() preserves _outcome_logged_hour
                    # from the prior Stage-3 evaluation. If the re-evaluation happens within the
                    # same UTC hour, _log_eval_outcome silently skips Stage-4 log entries
                    # (dedup guard fires). Clear both the per-dict flag and the module-level
                    # global so Stage-4 outcomes appear in the evaluated-tokens timeline.
                    token_copy.pop('_outcome_logged_hour', None)
                    token_copy.pop('_outcome_logged', None)
                    try:
                        from entry_gates import clear_outcome_log_for_token as _clear_outcome
                        _clear_outcome(token_copy.get('address') or token_copy.get('token_address') or '')
                    except Exception:
                        pass
                    ready_deferred.append(token_copy)
                    _eval_path = "Stage 1 re-check" if _is_stage1 else "DEDE evaluation"
                    logger.info(f"⏰ DEFER READY: {defer_info['token_data'].get('name', 'Unknown')} - now ready for {_eval_path}")
                elif current_time - defer_info['discovered_at'] > 10800:  # 3-hour pipeline lifetime
                    expired_deferred.append(addr)
                    logger.info(f"⌛ DEFER EXPIRED: {defer_info['token_data'].get('name', 'Unknown')} - exceeded 3-hour pipeline lifetime")
                elif defer_info.get('defer_type') in ('BEARISH_TL', 'EMERGING_BEARISH_TL', 'PRE_AI_TIMING'):
                    # 🔥 Feb 6, 2026: FAST RE-ENTRY ON TRENDLINE FLIP
                    # Deferred tokens that were blocked by bearish trendline can re-enter
                    # early if the trendline appears broken (price above projected resistance)
                    try:
                        emerging_tl = defer_info['token_data'].get('emerging_bearish_trendline', {})
                        projected_res = emerging_tl.get('projected_resistance', 0)
                        current_price_check = defer_info['token_data'].get('price', 0) or defer_info['token_data'].get('priceUsd', 0)
                        if projected_res > 0 and current_price_check > projected_res * 1.02:
                            token_copy = defer_info['token_data'].copy()
                            token_copy['_defer_discovered_at'] = defer_info['discovered_at']
                            token_copy['_dede_snapshot'] = defer_info.get('dede_snapshot', {})
                            token_copy['trendline_flip_reentry'] = True
                            # Same Stage-4 visibility fix as the timer-expiry path above
                            token_copy.pop('_outcome_logged_hour', None)
                            token_copy.pop('_outcome_logged', None)
                            try:
                                from entry_gates import clear_outcome_log_for_token as _clear_outcome
                                _clear_outcome(token_copy.get('address') or token_copy.get('token_address') or '')
                            except Exception:
                                pass
                            ready_deferred.append(token_copy)
                            token_name_tl = defer_info['token_data'].get('name', 'Unknown')
                            logger.info(f"🔄 TRENDLINE FLIP RE-ENTRY: {token_name_tl} - price above projected bearish resistance → fast re-entry")
                    except Exception:
                        pass
            
            # Remove ready and expired tokens from defer queue
            for addr in [d.get('address') for d in ready_deferred] + expired_deferred:
                if addr in deferred_tokens:
                    del deferred_tokens[addr]
            
            if ready_deferred:
                logger.info(f"🔄 Re-processing {len(ready_deferred)} deferred tokens")

            # Get tokens from discovery
            filtered_tokens = solana_tracker_discovery.discover_tokens()

            # METRICS FIX: Log ACTUAL discovery count EVERY cycle (even if no tokens to process)
            # This ensures hourly reports are accurate regardless of downstream filtering
            actual_discovered = solana_tracker_discovery.last_discovery_count
            actual_volume_passed = solana_tracker_discovery.last_volume_passed_count
            berlin_scheduler.log_discovery(actual_discovered)
            berlin_scheduler.log_volume_passed(actual_volume_passed)
            logger.info(f"📊 METRICS: {actual_discovered} discovered → {actual_volume_passed} passed volume → {len(filtered_tokens)} for processing")

            # 🔥 COMBINE: Fresh discoveries + ready deferred tokens + watchlist-triggered tokens
            all_tokens_to_process = []

            if USE_AI_AGENT:
                while not _ai_triggered_tokens.empty():
                    try:
                        _atr = _ai_triggered_tokens.get_nowait()
                        if _atr.get('_ready_to_signal'):
                            _abr_addr = _atr.get('address', '')
                            _abr_entry = _atr.get('entry', {})
                            _abr_td = _abr_entry.get('token_data', {}).copy()
                            _abr_td['address'] = _abr_addr
                            _abr_td['_ai_wait_buy_ready'] = True
                            _abr_td['_ai_wait_buy_result'] = _atr
                            _abr_td['is_reevaluation'] = True
                            all_tokens_to_process.append(_abr_td)
                            logger.info(f"🧠 WAIT→BUY PRIORITY: {_abr_td.get('name', _abr_addr[:12])} — queued first")
                        else:
                            _ai_triggered_tokens.put_nowait(_atr)
                    except asyncio.QueueEmpty:
                        break

            if filtered_tokens:
                all_tokens_to_process.extend(filtered_tokens)

            # 📋 WATCHLIST: Pop any tokens queued for full analysis by the lightweight scan
            try:
                _wl_pending = watchlist_manager.pop_pending_full_analysis()
                if _wl_pending:
                    logger.info(f"📋 WATCHLIST: {len(_wl_pending)} token(s) queued for full analysis this cycle")
                    for _wl_addr, _wl_name in _wl_pending:
                        # Minimal dict — market validation step will fetch fresh data
                        all_tokens_to_process.append({
                            'address': _wl_addr,
                            'mint': _wl_addr,
                            'name': _wl_name,
                            'is_watchlist_reeval': True,
                        })
            except Exception as _wle:
                logger.debug(f"📋 Watchlist pending pop error: {_wle}")

            if ready_deferred:
                # Mark deferred tokens so we handle them differently
                # 🔥 CRITICAL FIX (Jan 12, 2026): Use robust age calculation helper
                for t in ready_deferred:
                    t['is_deferred_recheck'] = True
                    # 🔥 CRITICAL: Clear the defer flag so it doesn't auto-requeue
                    t['defer_recheck'] = False
                    t['defer_reason'] = None
                    
                    # 🔥 Jan 20, 2026: Clear token_state for re-evaluation
                    # This allows the entry gates to re-evaluate expansion trigger fresh
                    if t.get('token_state') == 'WAITING_FOR_EXPANSION':
                        t['is_expansion_recheck'] = True
                        t['token_state'] = None  # Clear state so gates re-evaluate
                        logger.info(f"   🔄 EXPANSION RECHECK: {t.get('name', 'Unknown')} - clearing state for re-evaluation")
                    
                    # 🔥 FIXED: Use robust helper that handles ms vs s timestamps
                    original_created_at = t.get('created_at') or t.get('createdAt')
                    if original_created_at:
                        new_age = calculate_token_age_minutes(original_created_at, current_time)
                        t['token_age_minutes'] = new_age
                        t['age_hours'] = new_age / 60
                        logger.info(f"   📅 Updated age for {t.get('name', 'Unknown')}: {new_age:.1f} min (created_at={original_created_at})")
                    else:
                        # No created_at - estimate from defer queue using stored discovery time
                        original_age = t.get('token_age_minutes', 0) or 0
                        defer_discovered_at = t.get('_defer_discovered_at')
                        if defer_discovered_at:
                            elapsed_since_defer = current_time - defer_discovered_at
                            t['token_age_minutes'] = max(0, original_age + (elapsed_since_defer / 60))
                        else:
                            t['token_age_minutes'] = max(0, original_age + 3.5)
                        t['age_hours'] = t['token_age_minutes'] / 60
                        logger.info(f"   📅 Approximate age for {t.get('name', 'Unknown')}: {t['token_age_minutes']:.1f} min (no created_at)")
                all_tokens_to_process.extend(ready_deferred)
            
            if all_tokens_to_process:
                logger.info(f"✅ Found {len(all_tokens_to_process)} tokens for processing (fresh: {len(filtered_tokens) if filtered_tokens else 0}, deferred: {len(ready_deferred)})")

                # Sort tokens by market cap descending to process best candidates first
                filtered_tokens_sorted = sorted(all_tokens_to_process, 
                                               key=lambda x: x.get("market_cap", 0), 
                                               reverse=True)

                for token_data in filtered_tokens_sorted:
                    try:
                        token_address = token_data.get("address")
                        token_name = token_data.get("name", "")
                        is_reevaluation = token_data.get("is_reevaluation", False)
                        is_deferred_recheck = token_data.get("is_deferred_recheck", False)

                        if not token_address or not token_name:
                            continue

                        # Task #23 (Mar 2026): BYPASS GUARD — initialize decision to REJECT at the
                        # start of every iteration so a stale "BUY" from a previous token can NEVER
                        # propagate to the final signal-send check at line ~1930.
                        decision = "REJECT"

                        # Task #23 (Mar 2026): ADAPTIVE REJECTION COOLDOWN
                        # Skip re-evaluation of hard-blocked tokens until their cooldown expires.
                        _rc_entry = _rejection_cooldown.get(token_address)
                        if _rc_entry and time.time() < _rc_entry['expires']:
                            _rc_remaining = int(_rc_entry['expires'] - time.time())
                            logger.debug(
                                f"⏳ REJECTION_COOLDOWN: {token_name} ({token_address[:8]}) "
                                f"hard-blocked — {_rc_remaining}s remaining ({_rc_entry['reason']})"
                            )
                            continue
                        elif _rc_entry:
                            del _rejection_cooldown[token_address]  # Expired — clean up

                        # T006 (Mar 2026): RE-ENTRY COOLDOWN — skip tokens closed in last 30 minutes
                        # Prevents the FRED problem: re-discovering a token we just exited and
                        # sending a second BUY signal before the position is fully out of system.
                        try:
                            _rc = _recently_closed if '_recently_closed' in dir() else {}
                            _close_ts = _rc.get(token_address, 0)
                            if _close_ts > 0:
                                _elapsed = time.time() - _close_ts
                                if _elapsed < _REENTRY_COOLDOWN_SECONDS:
                                    logger.info(f"🔒 RE_ENTRY_COOLDOWN: {token_name} closed {_elapsed:.0f}s ago — skipping for {(_REENTRY_COOLDOWN_SECONDS - _elapsed):.0f}s more")
                                    continue
                        except Exception:
                            pass

                        # ENHANCED DUPLICATE CHECK: Skip if already processed this session
                        # BUT: Allow re-evaluation candidates, deferred rechecks, AND watchlist re-evals to bypass
                        is_watchlist_reeval = token_data.get("is_watchlist_reeval", False)
                        if token_address in processed_tokens and not is_reevaluation and not is_deferred_recheck and not is_watchlist_reeval:
                            logger.info(f"⏭️ Skipping {token_name} - already processed this session")
                            continue
                        
                        # 🔥 Jan 22, 2026: DEFER QUEUE BYPASS FIX
                        # Skip tokens already in the defer queue - let the queue process them
                        # This prevents tokens from being re-discovered and reset to "waited 0.0min"
                        if not is_deferred_recheck and token_address in deferred_tokens:
                            defer_info = deferred_tokens[token_address]
                            wait_time = (current_time - defer_info.get('discovered_at', current_time)) / 60
                            logger.info(f"⏭️ DEFER_QUEUE_SKIP: {token_name} already in defer queue (waiting {wait_time:.1f}min) - letting queue process it")
                            continue
                        
                        # 🔥 Jan 22, 2026: EARLY DEDUPLICATION - Check BEFORE any processing
                        # This prevents duplicate tokens from wasting API calls on volume/security/social checks
                        # Previously this check happened AFTER security, causing inflated funnel metrics
                        if not is_reevaluation and not is_deferred_recheck:
                            from utils.discovery_deduplicator import check_token_already_discovered
                            
                            already_discovered, discovery_info = check_token_already_discovered(token_address)
                            
                            if already_discovered and discovery_info:
                                was_signaled = discovery_info.get('was_signaled', False)
                                monitoring_started = discovery_info.get('monitoring_started', False)
                                
                                if was_signaled or monitoring_started:
                                    # Token was actually processed - block to prevent duplicate signals/monitoring
                                    logger.info(f"🚫 EARLY_DEDUP: {token_name} ({token_address[:8]}...) already signaled/monitored - blocking before pipeline")
                                    rejection_tracker.log_rejection(token_data, "EARLY_DUPLICATE",
                                        f"Token already processed (signaled={was_signaled}, monitored={monitoring_started})")
                                    continue
                                # else: Token discovered but never signaled/monitored - allow retry

                        # Re-evaluation candidates get a second chance
                        if is_reevaluation:
                            logger.info(f"🔄 RETRY CANDIDATE: Re-evaluating {token_name} - retry system candidate")
                        
                        # 🔥 Deferred tokens get a recheck after aging past 3 minutes
                        if is_deferred_recheck:
                            logger.info(f"⏰ DEFER RECHECK: Re-evaluating {token_name} - token has aged past 3 minutes")

                            # 🔥 Mar 2026: Stage 1 re-check path — skip DEDE for STAGE1_BAD_PHASE tokens.
                            # These tokens were deferred because Stage 1 detected a bad lifecycle phase
                            # (blow_off_top, distribution, dump_bleed_out). After the 3-min cooldown,
                            # we re-run Stage 1 + all entry gates from scratch — NOT DEDE, which would
                            # evaluate structural signals that are irrelevant to a lifecycle phase re-check.
                            _is_stage1_recheck = (
                                token_data.get('_defer_resume_stage') == 1
                                or token_data.get('_defer_type') == 'STAGE1_BAD_PHASE'
                            )
                            # Mar 2026: Pipeline Stage 2/3/4 re-checks all bypass DEDE
                            # (Stage 2: STAGE2_NO_PATTERN deferrals re-run pattern detection only,
                            #  Stage 3/4: token already passed structural quality gates on first run)
                            _pipeline_resume_stage = int(token_data.get('_defer_resume_stage') or 0)
                            _is_pipeline_recheck = (
                                _pipeline_resume_stage in (2, 3, 4)
                                or token_data.get('_defer_type') in (
                                    'STAGE2_NO_PATTERN', 'STAGE3_REAL_FLAG',
                                    'STAGE4_ENTRY_TIMING', 'STAGE_PIPELINE_ERROR',
                                )
                                or (token_data.get('_defer_type', '').startswith('PIPELINE_STAGE'))
                            )
                            if _is_stage1_recheck:
                                _s1rc_name = token_data.get('name', 'Unknown')
                                logger.info(
                                    f"🔄 STAGE1 RE-CHECK: {_s1rc_name} — bypassing DEDE, "
                                    f"re-running full entry gate pipeline from Stage 1"
                                )
                                # Clear stage1_bad_phase so Stage 1 re-evaluates fresh
                                for _k in ('stage1_bad_phase', 'stage1_defer_reason',
                                           'token_stage', 'pipeline_path', 'stage_score'):
                                    token_data.pop(_k, None)
                                # Fall through to entry gates below (DEDE block is skipped)
                            elif _is_pipeline_recheck:
                                _prc_name = token_data.get('name', 'Unknown')
                                logger.info(
                                    f"🔄 PIPELINE RE-CHECK (Stage {_pipeline_resume_stage}): {_prc_name} — "
                                    f"bypassing DEDE, re-running entry gates"
                                )
                                # Promote _defer_resume_stage → defer_resume_stage so evaluate()
                                # can read it and pass it to _run_stages_2_to_4().
                                # IMPORTANT: Do NOT pop defer_resume_stage — evaluate() needs it.
                                token_data['defer_resume_stage'] = _pipeline_resume_stage
                                # Clear previous pipeline results (but keep defer_resume_stage)
                                for _k in ('entry_score', 'signal_tier', 'entry_type',
                                           'pipeline_signal_type', 's3_contextual_penalty',
                                           'defer_recheck', 'defer_reason'):
                                    token_data.pop(_k, None)
                                # Fall through to entry gates below (DEDE block is skipped)
                            else:
                                # 🔥 Jan 26, 2026: DEDE (Deferred Entry Decision Engine) evaluation
                                # Deferred tokens must EARN their entry through structure reclaim & signal scoring
                                try:
                                    dede_snapshot = token_data.get('_dede_snapshot', {})
                                    if dede_snapshot:
                                        logger.info(f"🔍 DEDE EVAL: {token_name} - running quality gate evaluation")
                                    
                                        # Run DEDE evaluation (async)
                                        dede_result = await evaluate_deferred_token(
                                            token_address=token_address,
                                            token_name=token_name,
                                            defer_snapshot=dede_snapshot,
                                            current_data=token_data
                                        )
                                        
                                        # Handle DEDE decision
                                        if dede_result.decision == DEDEDecision.DEFER_EXPIRE:
                                            logger.warning(f"❌ DEDE EXPIRE: {token_name} - {dede_result.reason}")
                                            rejection_tracker.log_rejection(token_data, "DEDE_EXPIRE", dede_result.reason)
                                            # T003 (Mar 2026): Add to watchlist instead of freezing in processed_tokens.
                                            # Patterns like ascending triangles take 20+ minutes to confirm — the old
                                            # behaviour froze the token for up to 20 min after DEDE, missing the breakout.
                                            _wl_added = watchlist_manager.add_token(
                                                address=token_address, name=token_name,
                                                token_data=token_data, add_reason='DEDE_EXPIRE'
                                            )
                                            if not _wl_added:
                                                processed_tokens.add(token_address)  # watchlist full or duplicate
                                            continue  # Skip this token - monitoring via watchlist
                                        
                                        elif dede_result.decision == DEDEDecision.KEEP_WAITING:
                                            logger.info(f"⏳ DEDE WAIT: {token_name} - {dede_result.reason}")
                                            # Re-add to defer queue for another check
                                            deferred_tokens[token_address] = {
                                                'token_data': token_data.copy(),
                                                'defer_until': current_time + 60,  # Re-check in 1 minute
                                                'discovered_at': token_data.get('_defer_discovered_at', current_time),
                                                'defer_type': 'DEDE_WAITING',
                                                'dede_snapshot': {
                                                    **dede_snapshot,
                                                    'defer_attempts': dede_result.defer_attempts
                                                }
                                            }
                                            continue  # Skip this token for now
                                        
                                        elif dede_result.decision == DEDEDecision.DEFER_BUY:
                                            logger.info(f"✅ DEDE UPGRADE: {token_name} - {dede_result.reason}")
                                            logger.info(f"   🟢 Signals: {dede_result.signals.to_telegram_string()}")
                                            
                                            # Store DEDE result for Telegram GREEN LIGHTS display
                                            token_data['dede_result'] = {
                                                'decision': 'DEFER_BUY',
                                                'signals': {
                                                    'structure_reclaim': dede_result.signals.structure_reclaim,
                                                    'volume_expansion': dede_result.signals.volume_expansion,
                                                    'compression_expansion': dede_result.signals.compression_expansion,
                                                    'strength_vs_low': dede_result.signals.strength_vs_low
                                                },
                                                'passed_signals': dede_result.passed_signals,
                                                'required_signals': dede_result.required_signals,
                                                'telegram_display': dede_result.signals.to_telegram_string()
                                            }
                                            
                                            # Apply position sizing (60% for deferred buys)
                                            token_data['dede_position_multiplier'] = dede_result.position_size_multiplier
                                            token_data['dede_stop_mode'] = dede_result.stop_mode
                                            token_data['is_dede_buy'] = True
                                            
                                            logger.info(f"   📊 Position: {dede_result.position_size_multiplier*100:.0f}% size, {dede_result.stop_mode} stop mode")
                                            # Continue to entry gates with DEDE-approved status
                                    else:
                                        # 🔥 FAIL-CLOSED: No snapshot = re-queue for proper evaluation
                                        logger.warning(f"⚠️ DEDE: {token_name} - no snapshot data, re-queueing for proper evaluation")
                                        deferred_tokens[token_address] = {
                                            'token_data': token_data.copy(),
                                            'defer_until': current_time + 60,
                                            'discovered_at': token_data.get('_defer_discovered_at', current_time),
                                            'defer_type': 'DEDE_NO_SNAPSHOT',
                                            'dede_snapshot': {
                                                'initial_mc': token_data.get('market_cap', 0),
                                                'initial_liquidity': token_data.get('liquidity', 0),
                                                'initial_holders': token_data.get('holder_count', 0),
                                                'defer_started_at': current_time,
                                                'defer_attempts': 1
                                            }
                                        }
                                        continue  # 🔥 FAIL-CLOSED: Don't proceed to entry gates
                                except Exception as dede_error:
                                    logger.error(f"❌ DEDE ERROR: {token_name} - {dede_error}")
                                    # 🔥 FAIL-CLOSED: On error, keep waiting (don't let bad tokens through)
                                    deferred_tokens[token_address] = {
                                        'token_data': token_data.copy(),
                                        'defer_until': current_time + 60,
                                        'discovered_at': token_data.get('_defer_discovered_at', current_time),
                                        'defer_type': 'DEDE_ERROR_RETRY',
                                        'dede_snapshot': token_data.get('_dede_snapshot', {})
                                    }
                                    continue  # 🔥 FAIL-CLOSED: Don't proceed to entry gates

                        # PERSISTENT DUPLICATE CHECK: Skip if in 24h memory (by contract address ONLY)
                        # BUT: Allow re-evaluation candidates AND deferred rechecks to bypass 24h memory
                        # 🔥 CRITICAL FIX: Now only checks contract address, NOT token name
                        if not is_reevaluation and not is_deferred_recheck:
                            if token_address in discovered_token_memory:
                                logger.info(f"⏭️ Skipping {token_name} ({token_address[:8]}...) - processed within last 24 hours")
                                processed_tokens.add(token_address)
                                continue

                        # 🔥 UNIFIED LOGGING: DISCOVERY START
                        symbol = token_data.get("symbol", "UNK")
                        logger.info(f"[{symbol} | DISCOVERY | START | 🆕 NEW]")
                        logger.info(f"   Address: {token_address[:16]}...")

                        # Note: Signal deduplication moved to after security checks (line ~883)

                        # CLARITY: Log distinction between first-time tokens and retry candidates
                        if is_reevaluation:
                            logger.info(f"🔄 RETRY: Processing retry candidate: {token_name}")
                        else:
                            logger.info(f"🆕 FIRST-TIME: Processing new token: {token_name}")

                        # RETRY SYSTEM: Check if token should be processed based on cooldown logic
                        if retry_system is not None:
                            try:
                                should_process, retry_reason = retry_system.should_process_token(token_data)
                                if not should_process:
                                    logger.info(f"🔄 [RetrySystem] Skipping {token_name}: {retry_reason}")
                                    processed_tokens.add(token_address)
                                    continue
                            except Exception as e:
                                logger.warning(f"⚠️ Retry system check failed for {token_name}: {e}")

                        # 🆕 EARLY DUPLICATE CHECK (Nov 22, 2025)
                        # Check cross-process bulletproof deduplicator BEFORE expensive operations
                        # This filters out tokens that already have signals sent (within 24h for buy)
                        try:
                            from bulletproof_signal_deduplicator import bulletproof_dedup
                            if bulletproof_dedup.is_duplicate_signal(token_data, "buy"):
                                logger.info(f"⏭️ EARLY FILTER: {token_name} already has signal sent - skipping expensive processing")
                                processed_tokens.add(token_address)
                                continue
                        except Exception as e:
                            logger.debug(f"Early duplicate check failed (non-critical): {e}")
                        
                        # MEMORY FIX: Save token to memory immediately when processing starts
                        # This prevents infinite reprocessing of rejected tokens
                        # 🔥 CRITICAL FIX: Store by contract address ONLY (not by name)
                        discovered_token_memory[token_address] = current_time
                        save_discovered_token_memory(discovered_token_memory)
                        logger.info(f"💾 Saved {token_name} ({token_address[:8]}...) to memory to prevent reprocessing")

                        # NEW: DexScreener data verification and correction
                        logger.info(f"🔍 Verifying data with DexScreener for {token_name}")
                        verified_data, was_corrected = await verify_token_data(token_data)

                        if was_corrected:
                            logger.info(f"✅ Data corrected by DexScreener for {token_name}")
                            token_data = verified_data

                        # 🔥 MOVED (Dec 6, 2025): Volume checks moved to EARLY stage (Passed Volume)
                        # Extract age for volume thresholds
                        project_age_hours = token_data.get("project_age_hours", 0)
                        age_hours = token_data.get("age_hours", project_age_hours)
                        token_data['age_hours'] = age_hours
                        
                        volume_24h = token_data.get("volume_24h", 0)
                        market_cap = token_data.get("market_cap", 1)
                        liquidity = token_data.get("liquidity", 0)
                        
                        # 🚨 BULLETPROOF VOLUME MANIPULATION GUARD (EARLY STAGE)
                        from bulletproof_volume_guard import check_token_manipulation
                        is_manipulated, manipulation_reason = check_token_manipulation(token_data)
                        if is_manipulated:
                            logger.error(f"🚫 VOLUME MANIPULATION BLOCK: {token_name} - {manipulation_reason}")
                            rejection_tracker.log_rejection(token_data, "VOLUME_MANIPULATION", manipulation_reason)
                            if retry_system is not None:
                                try:
                                    retry_system.record_permanent_block(token_data, f"Volume manipulation: {manipulation_reason}")
                                except Exception as e:
                                    logger.warning(f"⚠️ Retry system failed: {e}")
                            processed_tokens.add(token_address)
                            continue
                        
                        # 🔍 REAL-TIME MARKET VALIDATION (EARLY STAGE)
                        logger.info(f"🔍 Real-time market validation for {token_name}")
                        is_valid, market_data, rejection_reason = validate_token_market_cap(token_address)
                        if not is_valid:
                            logger.warning(f"❌ Market validation FAILED: {token_name} - {rejection_reason}")
                            rejection_tracker.log_rejection(token_data, "MARKET_VALIDATION", rejection_reason)
                            if retry_system is not None:
                                try:
                                    retry_system.record_rejection(token_data, rejection_reason)
                                except Exception as e:
                                    logger.warning(f"⚠️ Retry system failed: {e}")
                            processed_tokens.add(token_address)
                            continue
                        
                        # Check market cap range from real-time data
                        if market_data:
                            current_market_cap = market_data.get('market_cap', 0)
                            if current_market_cap < 25000:
                                rejection_reason = f"Market cap ${current_market_cap:,.0f} below $25K minimum"
                                logger.warning(f"❌ REJECTED {token_name}: {rejection_reason}")
                                rejection_tracker.log_rejection(token_data, "MARKET_VALIDATION", rejection_reason)
                                processed_tokens.add(token_address)
                                continue
                            elif current_market_cap > 5000000:
                                rejection_reason = f"Market cap ${current_market_cap:,.0f} above $5M maximum"
                                logger.warning(f"❌ REJECTED {token_name}: {rejection_reason}")
                                rejection_tracker.log_rejection(token_data, "MARKET_VALIDATION", rejection_reason)
                                processed_tokens.add(token_address)
                                continue
                            logger.info(f"✅ Market validation PASSED: ${current_market_cap:,.0f}")
                        
                        # Log volume metrics
                        liquidity_mc_ratio = liquidity / market_cap if market_cap > 0 else 0
                        vol_mc_ratio = volume_24h / market_cap if market_cap > 0 else 0
                        logger.info(f"✅ VOLUME STAGE PASSED: {token_name} - Vol/MC: {vol_mc_ratio:.1f}x, Liq/MC: {liquidity_mc_ratio:.1%}")

                        # 80/20 BULLISH SYSTEM: Enhanced chart analysis for quality signals
                        logger.info(f"📈 Analyzing chart trends for {token_name}")
                        chart_analysis = await analyze_token_trend(token_address)

                        trend_score = chart_analysis.get('trend_score', 0)
                        trend_direction = chart_analysis.get('trend_direction', 'neutral')
                        lifecycle_stage = chart_analysis.get('lifecycle_stage', 'unknown')

                        # Apr 2026: Chart trend pre-filter REMOVED.
                        # Death spiral / bearish+decline scoring was over-blocking legit pullback tokens
                        # before the AI agent could evaluate them. Downstream coverage:
                        #   - AI agent: does its own 4-TF trend analysis → SKIP on bad timing
                        #   - Legacy pipeline: Stage 1 lifecycle + BEARISH_TREND_STRUCTURE in entry_gates
                        #   - Security gate: catches scams/rugs independently of chart pattern
                        # Chart data is still collected and passed to downstream systems as context.

                        # Log chart analysis for downstream decision making
                        is_bullish_trend = trend_direction in ['bullish', 'strong_bullish']
                        logger.info(f"📊 CHART ANALYSIS: {token_name} - {trend_direction} trend (score: {trend_score}, stage: {lifecycle_stage})")
                        logger.info(f"🎯 80/20 SYSTEM: {'✅ BULLISH' if is_bullish_trend else '⚠️ NON-BULLISH'} trend detected - passing to conviction scoring")

                        # Add enhanced chart data to token_data for 80/20 conviction scoring
                        token_data.update({
                            'trend_direction': chart_analysis.get('trend_direction', 'neutral'),
                            'trend_score': chart_analysis.get('trend_score', 0),
                            'lifecycle_stage': chart_analysis.get('lifecycle_stage', 'unknown'),
                            'chart_analysis_available': chart_analysis.get('analysis_available', True),
                            'is_bullish_trend': is_bullish_trend,
                            'chart_confidence': chart_analysis.get('confidence', 0.5)
                        })

                        logger.info(f"📊 Chart data for 80/20 system: {trend_direction} trend (score: {trend_score}), {lifecycle_stage} stage, bullish: {is_bullish_trend}")

                        # 🔒 PUMP.FUN SECURITY GATE - Fresh Token Graceful Mode (Dec 5, 2025)
                        token_age_hours = token_data.get('age_hours', 24.0)  # Default to 24h if not available
                        is_fresh = token_age_hours < 1.0  # Less than 60 minutes
                        mode_label = "🆕 Fresh Token Mode" if is_fresh else "📅 Standard Mode"
                        
                        logger.info(f"🔒 Running Pump.fun security verification for {token_name} ({mode_label})")
                        logger.info(f"   Token age: {token_age_hours:.2f}h - {'UNKNOWN blocks will be skipped' if is_fresh else 'full fail-closed checks'}")
                        logger.info(f"   Core checks: Freeze authority, Wallet clusters, Honeypot")

                        try:
                            # Pass DexScreener data AND token age for graceful mode
                            is_safe, security_details = await security_verifier.verify_token(token_address, token_data, token_age_hours)
                            
                            try:
                                if is_safe:
                                    prod_log.info('pumpfun_security_gate_pass', f'✅ Token {token_name} PASSED all 3 security checks', token_address=token_address, details=security_details)
                                else:
                                    rejection_reason = security_details.get('rejection_reason', 'Unknown security failure')
                                    prod_log.error('pumpfun_security_gate_block', f'❌ Token {token_name} BLOCKED: {rejection_reason}', token_address=token_address, details=security_details)
                            except Exception:
                                pass

                            if not is_safe:
                                # 🔧 FIX (Dec 5, 2025): Use actual rejection reason, not generic message
                                actual_rejection = security_details.get('rejection_reason', 'Unknown')
                                blocking_check = security_details.get('blocking_check', 'unknown')
                                blocking_details = security_details.get('blocking_details', {})
                                
                                # Build informative rejection message
                                rejection_reason = f"Security BLOCKED by {blocking_check}: {actual_rejection}"
                                if blocking_details:
                                    detail_str = ', '.join([f"{k}={v}" for k, v in list(blocking_details.items())[:3]])
                                    rejection_reason += f" ({detail_str})"
                                
                                logger.warning(f"❌ SECURITY VERIFICATION FAILED for {token_name}: {rejection_reason}")
                                logger.warning(f"   🔍 Blocking check: {blocking_check}")
                                logger.warning(f"   📋 Details: {blocking_details}")
                                rejection_tracker.log_rejection(token_data, "SECURITY", rejection_reason)

                                try:
                                    _sec_reason_key = f"SEC_{blocking_check.upper().replace(' ', '_')}"
                                    if 'metrics_db' in dir():
                                        metrics_db.add_rejection_reason(_sec_reason_key)
                                except Exception as _mr_err:
                                    pass

                                # Task #23: Store in rejection cooldown so we don't re-check this
                                # token every 3 min when it's a clear hard block.
                                if token_address:
                                    _cooldown_key = blocking_check.upper().replace(' ', '_')
                                    _cooldown_secs = _REJECTION_COOLDOWN_MAP.get(_cooldown_key, _REJECTION_COOLDOWN_DEFAULT)
                                    _rejection_cooldown[token_address] = {
                                        'expires': time.time() + _cooldown_secs,
                                        'reason': blocking_check,
                                    }
                                    logger.info(
                                        f"⏳ REJECTION_COOLDOWN SET: {token_name} → {_cooldown_key} "
                                        f"for {_cooldown_secs//60}min"
                                    )
                                continue

                            # Add security data to token profile
                            token_data['security_verification'] = security_details
                            token_data['security_verified'] = True  # Flag required by emergency safety gate
                            risk_score = security_details.get("risk_score", 0)
                            
                            # 🔥 EXPERT OPTIMIZATION (Dec 7, 2025): Apply confidence penalty from security UNKNOWN results
                            # UNKNOWN = penalty (10-20%), not blocking
                            security_confidence_penalty = security_details.get("confidence_penalty", 0)
                            if security_confidence_penalty > 0:
                                logger.warning(f"⚠️ Security confidence penalty: -{security_confidence_penalty*100:.0f}% (UNKNOWN results detected)")
                            token_data['security_confidence_penalty'] = security_confidence_penalty
                            
                            # 🆕 Dec 9, 2025: Extract whale_activity_tier from security details for AI learning
                            holders_details = security_details.get('holders', {})
                            logger.info(f"🐋 DEBUG: holders_details keys = {list(holders_details.keys()) if holders_details else 'NONE'}")
                            
                            if holders_details and isinstance(holders_details, dict):
                                # 🔥 FIX Dec 28/29, 2025: Extract cluster detection penalty from holders
                                # When cluster detection fails (no Helius data), apply 25% penalty (was 15%)
                                cluster_confidence_penalty = holders_details.get('cluster_confidence_penalty', 0)
                                cluster_detection_failed = holders_details.get('cluster_detection_failed', False)
                                token_data['cluster_detection_failed'] = cluster_detection_failed
                                
                                if cluster_detection_failed:
                                    # 🚨 VERY PROMINENT WARNING for deployment logs
                                    logger.warning(f"=" * 50)
                                    logger.warning(f"🚨 CLUSTER CHECK FAILED: {token_name} ({token_address[:8]})")
                                    logger.warning(f"   Helius API unavailable - wallet clusters UNVERIFIED")
                                    logger.warning(f"   This token has HIGHER RUG RISK!")
                                    logger.warning(f"=" * 50)
                                
                                if cluster_confidence_penalty > 0:
                                    logger.warning(f"⚠️ CLUSTER DETECTION PENALTY: -{cluster_confidence_penalty*100:.0f}% (cluster check failed/skipped)")
                                    security_confidence_penalty += cluster_confidence_penalty
                                    token_data['security_confidence_penalty'] = security_confidence_penalty

                                # Task #26: Bubblemaps unavailability penalty
                                bubblemaps_penalty = holders_details.get('bubblemaps_confidence_penalty', 0)
                                if bubblemaps_penalty > 0:
                                    logger.warning(f"⚠️ BUBBLEMAPS PENALTY: -{bubblemaps_penalty*100:.0f}% (Bubblemaps API unavailable)")
                                    security_confidence_penalty += bubblemaps_penalty
                                    token_data['security_confidence_penalty'] = security_confidence_penalty

                                # Task #27: Sybil mid-tier soft penalty (suspicious-but-not-certain distribution)
                                sybil_mid_penalty = holders_details.get('sybil_mid_tier_penalty', 0)
                                if sybil_mid_penalty > 0:
                                    logger.warning(f"⚠️ SYBIL_MID_TIER PENALTY: -{sybil_mid_penalty*100:.0f}% (suspicious mid-tier distribution — passing to AI)")
                                    security_confidence_penalty += sybil_mid_penalty
                                    token_data['security_confidence_penalty'] = security_confidence_penalty

                                cluster_profiles = holders_details.get('cluster_profiles', [])
                                if cluster_profiles:
                                    token_data['cluster_profiles'] = cluster_profiles
                                    _worst = max(cluster_profiles, key=lambda p: p.get('cluster_score', 0))
                                    logger.info(f"📊 CLUSTER DATA FOR AI: {len(cluster_profiles)} clusters, worst: {_worst.get('severity','?')} ({_worst.get('max_cluster_share',0)}% share, score={_worst.get('cluster_score',0)})")

                                origin_details = security_details.get('origin', {})
                                if isinstance(origin_details, dict):
                                    _origin_conf = origin_details.get('verification_confidence', 'high')
                                    token_data['origin_verification_confidence'] = _origin_conf
                                    _origin_penalty = origin_details.get('origin_confidence_penalty', 0)
                                    if _origin_penalty > 0:
                                        logger.warning(f"⚠️ ORIGIN PENALTY: -{_origin_penalty*100:.0f}% (API down, origin unverified)")
                                        security_confidence_penalty += _origin_penalty
                                        token_data['security_confidence_penalty'] = security_confidence_penalty

                                # Task #27: Fresh wallet soft penalty (80%+ fresh wallets but not 100% confirmed)
                                fresh_wallet_penalty = holders_details.get('fresh_wallet_penalty', 0)
                                if fresh_wallet_penalty > 0:
                                    logger.warning(f"⚠️ FRESH_WALLET PENALTY: -{fresh_wallet_penalty*100:.0f}% (80%+ holders have wallets <7d old — suspicious but passing to AI)")
                                    security_confidence_penalty += fresh_wallet_penalty
                                    token_data['security_confidence_penalty'] = security_confidence_penalty

                                # Task #24: Shared-funder soft penalty (2 holders funded by same wallet, big combined %)
                                shared_funder_penalty = holders_details.get('shared_funder_penalty', 0)
                                if shared_funder_penalty > 0:
                                    logger.warning(f"⚠️ SHARED_FUNDER PENALTY: -{shared_funder_penalty*100:.0f}% (2 top holders funded by same wallet — possible multi-wallet disguise)")
                                    security_confidence_penalty += shared_funder_penalty
                                    token_data['security_confidence_penalty'] = security_confidence_penalty

                                # Volume consolidation penalty — token is >12h old with very low volume
                                # Passes to AI but with reduced confidence so it doesn't become a signal
                                # unless the AI pattern analysis sees something compelling
                                if token_data.get('low_volume_consolidation'):
                                    _lvc_penalty = 0.20
                                    logger.warning(
                                        f"⚠️ LOW_VOL_CONSOLIDATION PENALTY: -{_lvc_penalty*100:.0f}% "
                                        f"(>12h old, <5% vol/MC — possible accumulation phase)"
                                    )
                                    security_confidence_penalty += _lvc_penalty
                                    token_data['security_confidence_penalty'] = security_confidence_penalty

                                # Extract whale data for AI learning
                                token_data['whale_activity_tier'] = holders_details.get('whale_activity_tier')
                                token_data['whale_buy_ratio'] = holders_details.get('whale_buy_ratio')
                                token_data['top_holder_pct'] = holders_details.get('top_holder_pct', 0)
                                token_data['top5_combined_pct'] = holders_details.get('top5_combined_pct', 0)
                                # 🔥 FIX Dec 14, 2025: Map top_holder_pct to holder_concentration for AI database save
                                # Keep as 0-1 ratio to match downstream expectations
                                token_data['holder_concentration'] = holders_details.get('top_holder_pct', 0)
                                # 🔥 FIX Dec 14, 2025: Extract wallet_cluster_risk from cluster_check
                                # cluster_check can be a status string OR a dict with cluster_result.details
                                # Map to risk tier: completed/passed = low, otherwise extract from dict or leave unset
                                cluster_check = holders_details.get('cluster_check')
                                if isinstance(cluster_check, dict):
                                    # Dict case: extract risk tier from cluster_result.details
                                    risk_level = cluster_check.get('risk_level') or cluster_check.get('risk') or cluster_check.get('cluster_risk')
                                    if risk_level and isinstance(risk_level, str):
                                        token_data['wallet_cluster_risk'] = risk_level.lower()
                                    elif cluster_check.get('passed', True):  # Default to low if passed
                                        token_data['wallet_cluster_risk'] = 'low'
                                elif isinstance(cluster_check, str):
                                    # String case: status string ("completed", "not_run", "skipped_*")
                                    if cluster_check == 'completed' or cluster_check.startswith('skipped'):
                                        token_data['wallet_cluster_risk'] = 'low'  # Passed or skipped = low risk
                                # 🔥 FIX Dec 14, 2025: Also check holders for lp_lock_pct (common path for Pump.fun)
                                if holders_details.get('lp_lock_pct') is not None:
                                    token_data['lp_lock_pct'] = float(holders_details.get('lp_lock_pct'))
                                if token_data.get('whale_activity_tier'):
                                    logger.info(f"🐋 Whale activity: {token_data['whale_activity_tier']} (top1={token_data['top_holder_pct']*100:.1f}%, top5={token_data['top5_combined_pct']*100:.1f}%)")
                                else:
                                    logger.warning(f"⚠️ DEBUG: whale_activity_tier NOT in holders_details: {holders_details}")
                            
                            # 🔥 FIX Dec 14, 2025: Extract lp_lock_pct from security details
                            # LP lock comes from RugCheck or is assumed 100% for Pump.fun bonding curve tokens
                            if token_data.get('lp_lock_pct') is None:
                                lp_lock_details = security_details.get('lp_lock', {}) or security_details.get('rugcheck', {})
                                if lp_lock_details and isinstance(lp_lock_details, dict):
                                    lp_lock_pct = lp_lock_details.get('lpLockedPct') or lp_lock_details.get('lp_lock_pct') or lp_lock_details.get('locked_pct')
                                    if lp_lock_pct is not None:
                                        token_data['lp_lock_pct'] = float(lp_lock_pct)
                                        logger.info(f"🔒 LP Lock: {lp_lock_pct:.1f}%")
                            # Default to 100% for Pump.fun tokens (bonding curve = locked by design)
                            if token_data.get('lp_lock_pct') is None and security_details.get('dex_platform', '').lower() in ['pumpfun', 'pump.fun', 'pumpswap', 'pumpfun-amm']:
                                token_data['lp_lock_pct'] = 100.0
                                logger.info(f"🔒 LP Lock: 100% (Pump.fun bonding curve = locked by design)")
                            
                            logger.info(f"✅ Security verification PASSED for {token_name} (Risk score: {risk_score}/10, penalty: {security_confidence_penalty*100:.0f}%)")

                            # Track security pass for hourly metrics
                            berlin_scheduler.log_security_passed()
                            
                            # 🆕 Dec 6, 2025: Track social as passed IMMEDIATELY after security
                            # Social is a BONUS system, not a gate - all tokens that pass security also "pass" social
                            # This ensures funnel metrics accurately reflect the non-blocking social stage
                            berlin_scheduler.log_social_passed()
                            
                            # 🔥 Jan 22, 2026: SIMPLIFIED - Early dedup now handles blocking signaled/monitored tokens
                            # This section only needs to mark first-time discoveries
                            from utils.discovery_deduplicator import mark_token_discovered
                            
                            # Mark token as discovered with entry metrics (for first-time discoveries)
                            mark_success = mark_token_discovered(
                                token_address=token_address,
                                token_name=token_name,
                                token_symbol=token_data.get('symbol', token_name),
                                entry_price=token_data.get('price', 0),
                                entry_market_cap=token_data.get('market_cap', 0),
                                entry_liquidity=token_data.get('liquidity', 0)
                            )
                            
                            if mark_success:
                                logger.info(f"✅ FIRST TIME DISCOVERY: {token_name} - Entry MC ${token_data.get('market_cap', 0):,.0f}")
                                try:
                                    prod_log.token_discovered(
                                        token_address=token_address,
                                        token_name=token_name,
                                        market_cap=token_data.get('market_cap', 0),
                                        liquidity=token_data.get('liquidity', 0)
                                    )
                                    prod_log.database_write(
                                        operation='mark_discovered',
                                        token_address=token_address,
                                        success=True,
                                        details={'entry_price': token_data.get('price', 0), 'entry_mc': token_data.get('market_cap', 0)}
                                    )
                                except Exception:
                                    pass
                            else:
                                logger.warning(f"⚠️ Failed to mark {token_name} as discovered (continuing anyway)")
                                try:
                                    prod_log.database_write(
                                        operation='mark_discovered',
                                        token_address=token_address,
                                        success=False,
                                        details={'token_name': token_name}
                                    )
                                except Exception:
                                    pass

                        except OSError as io_err:
                            import traceback
                            logger.error(f"❌ Infrastructure I/O error for {token_name}: {io_err}")
                            logger.error(f"   📋 Traceback: {traceback.format_exc()[-500:]}")
                            logger.warning(f"⚠️ I/O error is infrastructure (not security) — short cooldown, will retry")
                            continue

                        except Exception as e:
                            import traceback
                            logger.error(f"❌ Security verification error for {token_name}: {e}")
                            logger.error(f"   📋 Traceback: {traceback.format_exc()[-500:]}")

                            rejection_reason = f"Security verification failed with error: {str(e)[:100]} - BLOCKED for safety (zero tolerance for security failures)"
                            logger.error(f"🚫 SECURITY SYSTEM FAILURE BLOCK: {token_name} - {rejection_reason}")
                            rejection_tracker.log_rejection(token_data, "SECURITY_SYSTEM_FAILURE", rejection_reason)

                            continue

                        # ENHANCED CHART ANALYSIS
                        logger.info(f"📊 Running chart analysis for {token_name}")
                        chart_analysis = {}
                        try:
                            chart_analysis = await chart_analyzer.analyze_token_chart(token_address)

                            # Add chart data to token profile
                            token_data.update(chart_analysis)
                            logger.info(f"✅ Chart analysis complete: {chart_analysis.get('trend_direction', 'unknown')} trend, {chart_analysis.get('chart_pattern', 'unknown')} pattern")

                        except Exception as e:
                            logger.warning(f"Chart analysis failed for {token_name}: {e}")
                            # Add default chart data
                            token_data.update({
                                'chart_pattern': 'unknown',
                                'trend_direction': 'unknown',
                                'volume_trend': 'unknown',
                                'support_level': 0,
                                'resistance_level': 0,
                                'price_momentum': 0,
                                'volatility': 0
                            })

                        # 🆕 SOCIAL AS BONUS (Dec 5, 2025): Social assessment, NOT gate
                        # Social data is a BONUS to AI confidence, not a rejection reason
                        logger.info(f"🐦 Running social assessment for {token_name}")
                        social_details = await social_verifier.assess_social(token_data)
                        
                        social_available = social_details.get("social_available", False)
                        social_boost = social_details.get("social_boost", 0)
                        social_status = social_details.get("social_status", "unknown")
                        
                        if social_available:
                            logger.info(f"✅ Social data AVAILABLE for {token_name}: {social_status} (+{social_boost}% boost)")
                        else:
                            logger.info(f"📊 No social data for {token_name} - proceeding to AI with baseline confidence")
                        
                        # Track social assessment for metrics
                        rejection_tracker.log_success(token_data, "SOCIAL_ASSESSMENT")
                        # Note: log_social_passed() already called after security pass (social is a bonus, not gate)

                        # Map social data for AI scoring (includes social_available and social_boost)
                        token_data.update({
                            "social_score": social_details.get("social_score", 50),  # Neutral baseline if no data
                            "social_available": social_available,
                            "social_boost": social_boost,
                            "social_status": social_status,
                            "tweet_count": social_details.get("tweet_count", 0),
                            "unique_users": social_details.get("unique_users", 0),
                            "avg_engagement": social_details.get("avg_engagement", 0),
                            "engagement_ratio": social_details.get("engagement_ratio", 0),
                            "volume_5min": social_details.get("volume_5min", 0),
                            "volume_30min_avg": social_details.get("volume_30min_avg", 1),
                            "price_slope": 1,  # Positive momentum assumed
                            "narrative_match": True
                        })

                        # HISTORICAL MEMORY ANALYSIS
                        logger.info(f"🧠 Analyzing historical patterns for {token_name}")
                        try:
                            from historical_memory import historical_memory
                            similar_tokens = historical_memory.find_similar_tokens(token_data)

                            if similar_tokens:
                                historical_analysis = historical_memory.analyze_historical_outcomes(similar_tokens)
                                token_data['historical_analysis'] = historical_analysis

                                logger.info(f"🔍 Historical analysis: {historical_analysis['success_rate']}% success rate, "
                                          f"{historical_analysis['confidence']}% confidence → {historical_analysis['prediction']}")
                            else:
                                logger.info(f"📊 No similar historical patterns found for {token_name}")
                                token_data['historical_analysis'] = {'success_rate': 50, 'confidence': 30, 'prediction': 'insufficient_data'}

                        except Exception as e:
                            logger.warning(f"Historical analysis failed for {token_name}: {e}")
                            token_data['historical_analysis'] = {'success_rate': 50, 'confidence': 30, 'prediction': 'error'}

                        # ═══════════════════════════════════════════════════════════════
                        # 🧠 AI AGENT PIPELINE (Apr 2026)
                        # When USE_AI_AGENT=true, bypass Stages 2-4 + SuperAI entirely.
                        # Flow: collect multi-TF data → GPT-4o-mini evaluation → BUY/WAIT/SKIP
                        # Security gate + mechanical safeguards still apply.
                        # ═══════════════════════════════════════════════════════════════
                        if USE_AI_AGENT and not ai_is_fallback():
                            try:
                                berlin_scheduler.log_pipeline_entry(
                                    token_data.get('token_stage', 'ai_direct'),
                                    token_data.get('pipeline_path', 'AI_AGENT')
                                )
                            except Exception:
                                pass
                            try:
                                _ai_triggered_list = []
                                while not _ai_triggered_tokens.empty():
                                    try:
                                        _ai_triggered_list.append(_ai_triggered_tokens.get_nowait())
                                    except asyncio.QueueEmpty:
                                        break

                                is_wait_reeval = False
                                prev_eval = None
                                trigger_info = None

                                _ready_to_signal_result = None
                                if token_data.get('_ai_wait_buy_ready'):
                                    _ready_to_signal_result = token_data.get('_ai_wait_buy_result', {})
                                    is_wait_reeval = True
                                    logger.info(f"🧠 WAIT→BUY READY: {token_name} — pre-evaluated from queue, sending signal")
                                else:
                                    for _tw in _ai_triggered_list:
                                        if _tw.get('address') == token_address:
                                            if _tw.get('_ready_to_signal'):
                                                _ready_to_signal_result = _tw
                                                is_wait_reeval = True
                                                logger.info(f"🧠 WAIT→BUY READY: {token_name} — pre-evaluated, sending signal")
                                            else:
                                                is_wait_reeval = True
                                                trigger_info = _tw.get('trigger')
                                                _entry = _tw.get('entry', {})
                                                prev_eval = _entry.get('latest_eval')
                                                logger.info(f"🧠 WAIT RE-EVAL: {token_name} triggered by {trigger_info}")
                                            break
                                        else:
                                            await _ai_triggered_tokens.put(_tw)

                                if ai_wait_queue.is_in_queue(token_address) and not is_wait_reeval:
                                    logger.info(f"⏳ AI_WAIT_QUEUE: {token_name} already in WAIT queue — skipping new eval")
                                    continue

                                if _ready_to_signal_result:
                                    ai_result = _ready_to_signal_result.get('ai_result', {})
                                    data_packet = {}
                                    _collection_ms = 0
                                else:
                                    logger.info(f"🧠 AI AGENT: Collecting multi-timeframe data for {token_name}...")
                                    data_packet = await ai_collect_data(
                                        token_address,
                                        token_data,
                                        partial=is_wait_reeval
                                    )
                                    _collection_ms = data_packet.get('_collection_ms', 0)
                                    logger.info(f"🧠 AI AGENT: Data collected in {_collection_ms}ms — evaluating with GPT-4o-mini...")

                                    ai_result = ai_evaluate_token(
                                        data_packet,
                                        previous_eval=prev_eval,
                                        trigger_info=trigger_info
                                    )

                                ai_decision = ai_result.get('decision', 'SKIP')
                                ai_quality = ai_result.get('token_quality', {})
                                ai_timing = ai_result.get('entry_timing', {})
                                ai_confidence = ai_result.get('confidence', 0)
                                ai_reasoning = ai_result.get('reasoning', 'AI analysis completed')
                                ai_cost = ai_result.get('_api_cost', 0)
                                ai_call_ms = ai_result.get('_ai_call_ms', 0)

                                quality_score = ai_quality.get('score', 0) if isinstance(ai_quality, dict) else 0
                                timing_score = ai_timing.get('score', 0) if isinstance(ai_timing, dict) else 0
                                quality_grade = ai_quality.get('grade', '?') if isinstance(ai_quality, dict) else '?'
                                timing_grade = ai_timing.get('grade', '?') if isinstance(ai_timing, dict) else '?'

                                logger.info(
                                    f"🧠 AI DECISION: {token_name} → {ai_decision} "
                                    f"(Q={quality_score}/{quality_grade}, T={timing_score}/{timing_grade}, "
                                    f"conf={ai_confidence}) [{ai_call_ms}ms, ${ai_cost:.4f}]"
                                )

                                _eval_type = 'WAIT_REEVAL' if is_wait_reeval else 'NEW'
                                _eval_number = 1
                                _wait_token_id = None
                                _prev_decision_id = None
                                if is_wait_reeval:
                                    _wq_entry = ai_wait_queue.get_entry(token_address)
                                    if _wq_entry:
                                        _eval_number = _wq_entry.get('evaluation_count', 0) + 1
                                        _wait_token_id = _wq_entry.get('db_id')
                                        _prev_decision_id = _wq_entry.get('latest_decision_id')

                                if _ready_to_signal_result:
                                    decision_id = _ready_to_signal_result.get('decision_id')
                                else:
                                    try:
                                        decision_id = ai_log_decision(
                                            ai_result=ai_result,
                                            data_packet=data_packet,
                                            evaluation_type=_eval_type,
                                            evaluation_number=_eval_number,
                                            wait_token_id=_wait_token_id,
                                            previous_decision_id=_prev_decision_id,
                                            data_collection_ms=_collection_ms
                                        )
                                    except Exception as _log_err:
                                        logger.error(f"AI decision log failed: {_log_err}")
                                        decision_id = None

                                    berlin_scheduler.log_ai_analyzed(ai_decision)
                                    berlin_scheduler.log_ai_agent_eval(ai_decision, tp_mode=ai_result.get('tp_mode'))

                                if ai_decision == 'SKIP':
                                    logger.info(f"❌ AI SKIP: {token_name} — {ai_reasoning[:120]}")
                                    rejection_tracker.log_rejection(token_data, "AI_AGENT_SKIP",
                                        f"Q={quality_score}/{quality_grade} T={timing_score}/{timing_grade} | {ai_reasoning[:100]}")
                                    if is_wait_reeval:
                                        ai_wait_queue.resolve(token_address, 'AI_SKIP_ON_REEVAL')
                                    processed_tokens.add(token_address)
                                    continue

                                elif ai_decision == 'WAIT':
                                    if is_wait_reeval:
                                        ai_wait_queue.update_after_reeval(token_address, ai_result, decision_id)
                                        logger.info(f"⏳ AI WAIT (re-eval): {token_name} — still waiting, eval #{_eval_number}")
                                    else:
                                        ai_wait_queue.add_token(token_address, ai_result, token_data, decision_id)
                                        logger.info(f"⏳ AI WAIT (new): {token_name} — added to WAIT queue")
                                    _qs = ai_wait_queue.get_queue_status()
                                    logger.info(f"   📋 AI WAIT queue: {_qs.get('active_count', 0)} tokens")
                                    continue

                                elif ai_decision == 'BUY':
                                    _MIN_BUY_QUALITY = 55
                                    _MIN_BUY_CONFIDENCE = 50
                                    if quality_score < _MIN_BUY_QUALITY or ai_confidence < _MIN_BUY_CONFIDENCE:
                                        logger.info(
                                            f"⛔ AI BUY BELOW THRESHOLD: {token_name} — "
                                            f"Q={quality_score} (min {_MIN_BUY_QUALITY}) "
                                            f"conf={ai_confidence} (min {_MIN_BUY_CONFIDENCE}) → demoted to SKIP"
                                        )
                                        rejection_tracker.log_rejection(token_data, "AI_BUY_BELOW_THRESHOLD",
                                            f"Q={quality_score}/{quality_grade} T={timing_score}/{timing_grade} conf={ai_confidence}")
                                        processed_tokens.add(token_address)
                                        if is_wait_reeval:
                                            ai_wait_queue.resolve(token_address, 'BUY_BELOW_THRESHOLD')
                                        continue

                                    _edge_ok, _edge_reason = check_minimum_edge(ai_result, data_packet.get('mode_signals', {}))
                                    if not _edge_ok:
                                        logger.info(
                                            f"⛔ AI TRADE FILTER: {token_name} — {_edge_reason} → demoted to SKIP"
                                        )
                                        rejection_tracker.log_rejection(token_data, f"AI_TRADE_FILTER_{_edge_reason}",
                                            f"Q={quality_score} T={timing_score} conf={ai_confidence}")
                                        processed_tokens.add(token_address)
                                        if is_wait_reeval:
                                            ai_wait_queue.resolve(token_address, f'TRADE_FILTER_{_edge_reason}')
                                        continue

                                    if quality_score >= 75 and timing_score >= 75:
                                        ai_position_size = 'FULL'
                                        size_adjustment = 1.0
                                    elif quality_score >= 55 and timing_score >= 55:
                                        ai_position_size = 'HALF'
                                        size_adjustment = 0.5
                                    else:
                                        ai_position_size = 'QUARTER'
                                        size_adjustment = 0.25

                                    if quality_score >= 80:
                                        signal_type = 'SNIPER'
                                        signal_category = 'SNIPER'
                                    elif quality_score >= 70:
                                        signal_type = 'HIGH_CONVICTION'
                                        signal_category = 'HIGH_CONVICTION'
                                    else:
                                        signal_type = 'EARLY_ENTRY'
                                        signal_category = 'EARLY_ENTRY'

                                    decision = "BUY"
                                    conviction_score = max(1, ai_confidence // 10)
                                    final_confidence = float(ai_confidence)

                                    token_data['ai_confidence'] = final_confidence
                                    token_data['ai_reasoning'] = ai_reasoning
                                    token_data['signal_category'] = signal_category
                                    token_data['confidence_percentage'] = final_confidence
                                    token_data['ml_confidence_used'] = True
                                    token_data['bullish_prediction_type'] = 'BUY_SIGNAL'
                                    token_data['super_ai_engine_version'] = f'AI_AGENT_{ai_result.get("_prompt_version", "1.0")}'
                                    token_data['conviction_score'] = conviction_score
                                    token_data['entry_confidence'] = final_confidence
                                    token_data['size_adjustment'] = size_adjustment
                                    token_data['ai_position_size'] = ai_position_size
                                    _ai_pos_map = {'FULL': 'HIGH', 'HALF': 'MEDIUM', 'QUARTER': 'LOW'}
                                    _position_confidence = _ai_pos_map.get(ai_position_size, 'MEDIUM')
                                    token_data['ai_quality_score'] = quality_score
                                    token_data['ai_quality_grade'] = quality_grade
                                    token_data['ai_timing_score'] = timing_score
                                    token_data['ai_timing_grade'] = timing_grade
                                    token_data['ai_risk_reward'] = ai_result.get('entry_timing', {}).get('risk_reward', '') if isinstance(ai_result.get('entry_timing'), dict) else ai_result.get('risk_reward', '')
                                    token_data['ai_tp_mode'] = ai_result.get('tp_mode', 'SWING')
                                    token_data['entry_gate_failed'] = False
                                    token_data['entry_gate_hard_block'] = False

                                    super_ai_result = {
                                        'signal_type': 'BUY',
                                        'confidence': final_confidence,
                                        'ai_reasoning': ai_reasoning,
                                        'category': signal_category,
                                        'conviction_score': conviction_score,
                                        'ai_engine_version': token_data['super_ai_engine_version'],
                                    }

                                    logger.info(
                                        f"🚀 AI BUY: {token_name} | {signal_type} | "
                                        f"Size={ai_position_size} | Q={quality_score}/{quality_grade} "
                                        f"T={timing_score}/{timing_grade} | Conf={ai_confidence}%"
                                    )

                                    _stale_price = float(token_data.get('price', 0) or 0)
                                    if _stale_price > 0:
                                        try:
                                            import requests as _req_fresh
                                            _dex_url = f"https://api.dexscreener.com/latest/dex/tokens/{token_address}"
                                            _fresh_resp = _req_fresh.get(_dex_url, timeout=5)
                                            if _fresh_resp.status_code == 200:
                                                _pairs = _fresh_resp.json().get('pairs', [])
                                                if _pairs:
                                                    _fresh_price = float(_pairs[0].get('priceUsd', 0) or 0)
                                                    _fresh_mc = float(_pairs[0].get('marketCap', 0) or _pairs[0].get('fdv', 0) or 0)
                                                    _fresh_liq = float(_pairs[0].get('liquidity', {}).get('usd', 0) or 0) if isinstance(_pairs[0].get('liquidity'), dict) else float(_pairs[0].get('liquidity', 0) or 0)
                                                    if _fresh_price > 0:
                                                        _drift = abs(_fresh_price - _stale_price) / _stale_price
                                                        if _drift > 0.15:
                                                            logger.warning(
                                                                f"⚠️ [STALE_PRICE] {token_name}: "
                                                                f"drift={_drift:.1%} — blocking stale BUY"
                                                            )
                                                            rejection_tracker.log_rejection(token_data, "AI_STALE_PRICE",
                                                                f"Price drifted {_drift:.1%} since data collection")
                                                            continue
                                                        token_data['price'] = _fresh_price
                                                        if _fresh_mc > 0:
                                                            token_data['market_cap'] = _fresh_mc
                                                        if _fresh_liq > 0:
                                                            token_data['liquidity'] = _fresh_liq
                                        except Exception:
                                            pass

                                    try:
                                        from signal_deduplicator import should_send_signal
                                        if not should_send_signal(token_address):
                                            logger.info(f"⏭️ AI BUY dedup: {token_name} — signal already sent recently")
                                            processed_tokens.add(token_address)
                                            continue
                                    except Exception:
                                        pass

                                    telegram_success = await signal_bus.send_buy_signal(
                                        token_data=token_data,
                                        signal_type=signal_type,
                                        conviction_score=conviction_score,
                                        ai_reasoning=ai_reasoning,
                                        super_ai_result=super_ai_result
                                    )

                                    if telegram_success:
                                        if is_wait_reeval:
                                            ai_wait_queue.resolve(token_address, 'BUY_SIGNAL')
                                        try:
                                            from signal_deduplicator import mark_signal_sent
                                            mark_signal_sent(token_address)
                                        except Exception:
                                            pass
                                        processed_tokens.add(token_address)
                                        try:
                                            watchlist_manager.remove_token(token_address, reason='AI_BUY_SIGNAL')
                                        except Exception:
                                            pass
                                        logger.info(f"📤 AI BUY signal sent for {token_name}")
                                        prod_log.telegram_signal(
                                            signal_type=signal_type,
                                            token_address=token_address,
                                            token_name=token_name,
                                            success=True
                                        )
                                        _signals_sent += 1
                                        _signals_expected += 1
                                        try:
                                            berlin_scheduler.log_signal_sent(signal_type)
                                        except Exception:
                                            pass

                                        if token_monitor_manager is not None:
                                            try:
                                                entry_price = token_data.get('price', 0)
                                                entry_mc = token_data.get('market_cap', 0)
                                                symbol = token_data.get('symbol', token_name)
                                                if signal_type in ['SNIPER', 'HIGH_CONVICTION']:
                                                    multipliers = [1.5, 2.0, 3.0]
                                                elif signal_type == 'EARLY_ENTRY':
                                                    multipliers = [1.3, 1.8, 2.5]
                                                else:
                                                    multipliers = [1.3, 1.5, 2.0]

                                                monitoring_started = await token_monitor_manager.start_monitoring_token(
                                                    address=token_address,
                                                    symbol=symbol,
                                                    name=token_name,
                                                    entry_price=entry_price,
                                                    entry_market_cap=int(entry_mc),
                                                    take_profit_multipliers=multipliers,
                                                    entry_liquidity=int(token_data.get('liquidity', 0)),
                                                    chart_momentum=token_data.get('trend_direction', 'neutral'),
                                                    social_strength=token_data.get('social_score', 50),
                                                    conviction_score=conviction_score,
                                                    signal_type=signal_type,
                                                    signal_category=signal_category,
                                                    ai_confidence=final_confidence,
                                                    position_confidence=_position_confidence,
                                                    ai_tp_mode=token_data.get('ai_tp_mode', 'SWING'),
                                                    breakout_entry_resistance=float(data_packet.get('indicators', {}).get('resistance', 0) or 0),
                                                    tp_zones=ai_result.get('tp_zones')  # 🆕 Apr 17, 2026 chart-anchored TP
                                                )
                                                if monitoring_started:
                                                    logger.info(f"✅ AI monitoring ACTIVE for {token_name}")
                                                else:
                                                    logger.error(f"❌ AI monitoring FAILED to start for {token_name}")
                                            except Exception as _mon_err:
                                                logger.error(f"❌ AI monitoring error for {token_name}: {_mon_err}")
                                        else:
                                            logger.error(f"❌ Token monitor not available for {token_name}")
                                    else:
                                        logger.error(f"❌ AI BUY Telegram send FAILED for {token_name}")
                                        prod_log.telegram_signal(
                                            signal_type=signal_type,
                                            token_address=token_address,
                                            token_name=token_name,
                                            success=False
                                        )

                                    continue

                            except Exception as _ai_agent_err:
                                logger.error(f"❌ AI Agent pipeline error for {token_name}: {_ai_agent_err}", exc_info=True)
                                rejection_tracker.log_rejection(token_data, "AI_AGENT_ERROR", str(_ai_agent_err))
                                continue

                        elif USE_AI_AGENT and ai_is_fallback():
                            logger.warning(f"⚠️ AI FALLBACK: {token_name} — routing through legacy pipeline")

                        # 🚪 ENTRY GATES: Smart entry filtering (Dec 26, 2025)
                        # Block tokens that have already pumped, low volume, poor win rates, or bearish setups
                        # 🔥 Jan 3, 2026: Now returns is_hard_block - if True, skip ALL signals including LEARNING
                        try:
                            from entry_gates import evaluate_entry, pre_ai_timing_gate, check_fast_expansion_bypass
                            
                            # Prepare pattern match data from historical analysis for win rate check
                            pattern_match_data = None
                            if 'weighted_win_rate' in token_data or 'historical_analysis' in token_data:
                                hist_analysis = token_data.get('historical_analysis', {})
                                pattern_match_data = {
                                    'weighted_win_rate': token_data.get('weighted_win_rate', hist_analysis.get('success_rate', 0))
                                }
                            
                            # Evaluate all entry gates - 🔥 Now returns 3 values including is_hard_block
                            gates_passed, gate_rejections, is_hard_block = evaluate_entry(
                                token_data=token_data,
                                chart_data=chart_analysis,
                                pattern_match_data=pattern_match_data
                            )

                            # 🔥 STAGE1 BAD PHASE DEFER (Mar 2026)
                            # Token is in blow-off top / distribution / dump-bleed stage with no
                            # reclassification signal — defer exactly 3 minutes for re-check.
                            # resume_stage=1 means it re-enters the full pipeline from Stage 1.
                            if token_data.get('stage1_bad_phase', False):
                                _s1_existing = deferred_tokens.get(token_address, {})
                                _s1_first_seen = _s1_existing.get('discovered_at', current_time)
                                deferred_tokens[token_address] = {
                                    'token_data':        token_data.copy(),
                                    'defer_until':       current_time + 180,
                                    'discovered_at':     _s1_first_seen,
                                    'defer_type':        'STAGE1_BAD_PHASE',
                                    'defer_resume_stage': 1,
                                    'dede_snapshot':     {
                                        'initial_mc':       token_data.get('market_cap', 0),
                                        'initial_liquidity': token_data.get('liquidity', 0),
                                        'initial_holders':  token_data.get('holder_count', 0),
                                        'defer_started_at': current_time,
                                        'defer_attempts':   1,
                                        'defer_reason':     token_data.get('stage1_defer_reason', ''),
                                    }
                                }
                                logger.info(
                                    f"   ⏳ STAGE1 DEFER: {token_name} queued for 3-min recheck "
                                    f"({token_data.get('stage1_defer_reason', '')})"
                                )
                                rejection_tracker.log_rejection(
                                    token_data,
                                    "STAGE1_BAD_PHASE",
                                    token_data.get('stage1_defer_reason', 'Bad phase - blow-off/distribution/dump')
                                )
                                continue

                            # 🔥 Jan 11, 2026: Check for DEFER instead of hard block
                            # Deferred tokens get added to the recheck queue instead of being permanently blocked
                            if token_data.get('defer_recheck', False):
                                # Mar 2026: Stage-aware defer timing
                                # Restart logic:
                                #   Stage 1/2/3 defers → always restart from Stage 1 (fresh re-evaluation)
                                #   Stage 4 defers     → restart from Stage 4 (fast re-check), BUT after
                                #                        20 minutes of Stage 4 retries fall back to Stage 1.
                                _orig_resume_stage = int(token_data.get('defer_resume_stage', 2) or 2)
                                _existing_defer    = deferred_tokens.get(token_address, {})
                                # Preserve the original time this token first entered the pipeline queue
                                _pipeline_first_seen = _existing_defer.get('discovered_at', current_time)

                                if _orig_resume_stage == 4:
                                    # Stage 4: quick 30-second re-checks, with a 20-minute hard cap
                                    _stage4_first_defer = _existing_defer.get('stage4_first_defer_at', current_time)
                                    if current_time - _stage4_first_defer > 600:  # Task #29: 10-min cap (was 20 min)
                                        # Fall back to Stage 1 — the entry window clearly isn't forming
                                        logger.info(
                                            f"   ⏰ STAGE4 TIMER: {token_name} — 10-min limit reached, "
                                            f"resetting to Stage 1"
                                        )
                                        _resume_stage = 1
                                        defer_seconds = 180
                                        _stage4_first_defer = None  # Clear timer for next Stage 4 cycle
                                    else:
                                        _resume_stage = 4
                                        defer_seconds = 30
                                else:
                                    # Stage 1/2/3: always go back to Stage 1
                                    _resume_stage = 1
                                    defer_seconds = 180
                                    _stage4_first_defer = None

                                token_age_minutes = token_data.get('token_age_minutes', 0) or 0
                                # Calculate when token will be 3+ minutes old (for age-zone deferrals)
                                time_until_ready = max(0, (3 - token_age_minutes) * 60)
                                # Pipeline re-checks (Stage 4) skip the age-zone buffer;
                                # Stage 1 restarts respect it if this is a brand-new token.
                                _is_pipeline_resume = _resume_stage == 4
                                if _is_pipeline_resume:
                                    defer_until = current_time + defer_seconds
                                else:
                                    defer_until = current_time + max(time_until_ready + 15, defer_seconds)
                                
                                # Determine defer_type for later routing.
                                # Preserve explicit stage codes (STAGE2_NO_PATTERN,
                                # STAGE3_REAL_FLAG, STAGE4_ENTRY_TIMING, etc.) as
                                # the primary defer_type for metrics/reporting.
                                _defer_reason_str = token_data.get('defer_reason', '')
                                _is_pipeline_defer = (
                                    _defer_reason_str.startswith('STAGE')
                                    or _defer_reason_str.startswith('SPECULATIVE')
                                    or _defer_reason_str.startswith('STAGE_FLOOR')
                                    or _orig_resume_stage >= 3  # Stage 3/4 re-checks always pipeline
                                )
                                if _is_pipeline_defer:
                                    # Extract the explicit stage code (the text before the first ':')
                                    _raw_code = _defer_reason_str.split(':')[0].strip() if ':' in _defer_reason_str else _defer_reason_str.strip()
                                    # Valid explicit codes — use them directly
                                    _explicit_codes = {
                                        'STAGE1_BAD_PHASE', 'STAGE2_NO_PATTERN',
                                        'STAGE3_REAL_FLAG', 'STAGE4_ENTRY_TIMING',
                                        'STAGE_PIPELINE_ERROR',
                                    }
                                    # Use _orig_resume_stage (the gate that blocked, not restart stage)
                                    # so Stage 3 tokens blocked by STRUCTURE/WYCKOFF/etc. still appear
                                    # under PIPELINE_STAGE3 in reports, even though they restart from Stage 1
                                    _defer_type_str = _raw_code if _raw_code in _explicit_codes else f'PIPELINE_STAGE{_orig_resume_stage}'
                                else:
                                    _defer_type_str = 'AGE_ZONE'

                                # 🔥 Jan 26, 2026: DEDE snapshot data for quality-gating deferred entries
                                defer_snapshot = {
                                    'defer_started_at': current_time,
                                    'defer_price': token_data.get('price', 0) or token_data.get('priceUsd', 0),
                                    'post_dump_low': token_data.get('price', 0) or token_data.get('priceUsd', 0),
                                    'mc_at_defer': token_data.get('market_cap', 0) or token_data.get('fdv', 0),
                                    'liquidity_at_defer': token_data.get('liquidity_usd', 0) or token_data.get('liquidity', {}).get('usd', 0) if isinstance(token_data.get('liquidity'), dict) else token_data.get('liquidity_usd', 0),
                                    'holders_at_defer': token_data.get('holders', 0),
                                    'defer_reason': _defer_type_str,
                                    'defer_attempts': 0
                                }
                                deferred_tokens[token_address] = {
                                    'token_data': token_data.copy(),
                                    'defer_until': defer_until,
                                    'discovered_at': _pipeline_first_seen,  # preserved from first pipeline entry
                                    'stage4_first_defer_at': _stage4_first_defer,  # 20-min Stage 4 cap timer
                                    'defer_type': _defer_type_str,
                                    'defer_resume_stage': _resume_stage,
                                    'dede_snapshot': defer_snapshot  # DEDE evaluation data
                                }
                                logger.info(
                                    f"   ⏳ DEFERRED: {token_name} — "
                                    f"stage={_resume_stage} recheck in {int(defer_until - current_time)}s"
                                )
                                logger.info(f"   📋 Defer queue size: {len(deferred_tokens)}")
                                rejection_tracker.log_rejection(
                                    token_data,
                                    _defer_type_str,
                                    _defer_reason_str or f'Pipeline defer stage {_resume_stage}'
                                )

                                # RESISTANCE_AUTHORITY / RESISTANCE_PROXIMITY defers:
                                # also add to watchlist at HIGH tier (60-second scans).
                                # The 3-minute defer queue alone is too slow — the breakout
                                # window is often shorter than 3 minutes, causing the bot to
                                # miss the entry and find the token already overextended on
                                # the next re-check.  Watchlist triggers a full re-evaluation
                                # the moment a volume surge + price move is detected.
                                # Belt-and-suspenders: the defer queue entry is kept as-is.
                                if (_defer_reason_str.startswith('RESISTANCE_AUTHORITY')
                                        or _defer_reason_str.startswith('RESISTANCE_PROXIMITY')):
                                    try:
                                        _wl_added = watchlist_manager.add_token(
                                            address=token_address,
                                            name=token_name,
                                            token_data=token_data,
                                            add_reason='RESISTANCE_BREAKOUT_WATCH',
                                            initial_tier='HIGH',
                                        )
                                        if _wl_added:
                                            logger.info(
                                                f"   🔭 WATCHLIST: {token_name} — "
                                                f"watching for resistance breakout+retest (HIGH tier, 60s scans)"
                                            )
                                    except Exception:
                                        pass

                                # Don't add to 24h memory - allow recheck
                                # Don't add to processed_tokens - allow immediate requeue if discovered again
                                continue  # Skip to next token for now
                            
                            # 🔥 Jan 20, 2026: WAITING_FOR_EXPANSION state - expert recommendation
                            # Tokens waiting for expansion get added to recheck queue instead of being rejected
                            # This allows early entry when the expansion trigger fires
                            if token_data.get('token_state') == 'WAITING_FOR_EXPANSION':
                                
                                # 🔥 Feb 3, 2026: FAST EXPANSION BYPASS - check if token shows clear runner signals
                                # Obvious runners with 2+ higher-lows + 2-of-3 secondary criteria skip DEDE queue
                                fast_bypass_granted = False
                                try:
                                    fast_bypass_granted, bypass_reason, bypass_analysis = check_fast_expansion_bypass(token_data)
                                    if fast_bypass_granted:
                                        logger.info(f"🚀 [FAST EXPANSION BYPASS] {token_name}: {bypass_reason} → Skipping DEDE queue, proceeding to SuperAI")
                                        token_data['fast_expansion_bypass'] = True
                                        token_data['fast_expansion_analysis'] = bypass_analysis
                                        token_data['token_state'] = 'FAST_BYPASS'  # Clear WAITING state
                                        # Explicitly fall through to SuperAI processing (no continue/defer queue)
                                except Exception as e:
                                    logger.debug(f"Fast Expansion Bypass check failed for {token_name}: {e}")
                                    fast_bypass_granted = False
                                
                                # Only defer if bypass was NOT granted - bypassed tokens proceed to SuperAI
                                if not fast_bypass_granted:
                                    # Add to defer queue for expansion re-evaluation every 60 seconds
                                    defer_until = current_time + 60  # Re-check in 1 minute
                                    max_wait_time = 600  # Max 10 minutes waiting for expansion
                                    
                                    # Check if already in queue (update defer time) or new addition
                                    existing_defer = deferred_tokens.get(token_address, {})
                                    first_discovered = existing_defer.get('discovered_at', current_time)
                                    wait_time = current_time - first_discovered
                                    
                                    if wait_time > max_wait_time:
                                        # Waited too long for expansion - allow entry anyway with reduced size
                                        logger.warning(f"   ⏰ EXPANSION TIMEOUT: {token_name} - waited {wait_time/60:.1f}min for expansion, allowing entry with SIZE_DOWN")
                                        token_data['expansion_timeout'] = True
                                        token_data['ignition_size_penalty'] = True
                                        token_data['ignition_entry_mode'] = 'SIZE_DOWN'  # 🔥 Ensure SIZE_DOWN is honored downstream
                                        # Continue to SuperAI instead of blocking
                                    else:
                                        # 🔥 Jan 22, 2026: Enhanced defer queue logging
                                        is_new_to_queue = token_address not in deferred_tokens
                                        
                                        # 🔥 Jan 26, 2026: DEDE snapshot data - preserve existing or create new
                                        existing_snapshot = deferred_tokens.get(token_address, {}).get('dede_snapshot', {})
                                        if is_new_to_queue:
                                            defer_snapshot = {
                                                'defer_started_at': first_discovered,
                                                'defer_price': token_data.get('price', 0) or token_data.get('priceUsd', 0),
                                                'post_dump_low': token_data.get('price', 0) or token_data.get('priceUsd', 0),
                                                'mc_at_defer': token_data.get('market_cap', 0) or token_data.get('fdv', 0),
                                                'liquidity_at_defer': token_data.get('liquidity_usd', 0) or token_data.get('liquidity', {}).get('usd', 0) if isinstance(token_data.get('liquidity'), dict) else token_data.get('liquidity_usd', 0),
                                                'holders_at_defer': token_data.get('holders', 0),
                                                'defer_reason': 'WAITING_FOR_EXPANSION',
                                                'defer_attempts': 0
                                            }
                                        else:
                                            # Update attempt count, keep original snapshot data
                                            defer_snapshot = existing_snapshot.copy()
                                            defer_snapshot['defer_attempts'] = defer_snapshot.get('defer_attempts', 0) + 1
                                            # Update post_dump_low if current price is lower
                                            current_price = token_data.get('price', 0) or token_data.get('priceUsd', 0)
                                            if current_price > 0 and current_price < defer_snapshot.get('post_dump_low', float('inf')):
                                                defer_snapshot['post_dump_low'] = current_price
                                        
                                        deferred_tokens[token_address] = {
                                            'token_data': token_data.copy(),
                                            'defer_until': defer_until,
                                            'discovered_at': first_discovered,
                                            'defer_type': 'WAITING_FOR_EXPANSION',
                                            'waiting_reason': token_data.get('waiting_reason', 'No expansion trigger yet'),
                                            'dede_snapshot': defer_snapshot  # DEDE evaluation data
                                        }
                                        queue_action = "QUEUED" if is_new_to_queue else "UPDATED"
                                        logger.info(f"   ⏳ DEFER_{queue_action}: {token_name} | type=EXPANSION | waited={wait_time/60:.1f}min | attempts={defer_snapshot.get('defer_attempts', 0)} | reason={token_data.get('waiting_reason', 'No expansion trigger')[:50]}")
                                        logger.info(f"   📋 Defer queue size: {len(deferred_tokens)} (EXPANSION: {len([d for d in deferred_tokens.values() if d.get('defer_type') == 'WAITING_FOR_EXPANSION'])})")
                                        continue  # Skip to next token for now
                            
                            # 🔥 Jan 3, 2026 CRITICAL FIX: Hard blocks skip ALL signals (not just BUY)
                            # This prevents LEARNING signals from bypassing safety-critical gates
                            if is_hard_block:
                                rejection_reason = f"HARD BLOCK: {', '.join(token_data.get('entry_gate_hard_block_reasons', gate_rejections))}"
                                logger.warning(f"🛑 HARD BLOCK: {token_name} - {rejection_reason}")
                                logger.warning(f"   → No signal will be sent (not even LEARNING)")
                                
                                # Track the rejection for metrics
                                rejection_tracker.log_rejection(token_data, "ENTRY_GATE_HARD_BLOCK", rejection_reason)
                                
                                # 🔥 SKIP ALL FURTHER PROCESSING - no SuperAI, no signal
                                token_data['entry_gate_failed'] = True
                                token_data['entry_gate_reasons'] = gate_rejections
                                token_data['entry_gate_hard_block'] = True
                                continue  # Skip to next token, don't send any signal
                            
                            elif not gates_passed:
                                # Soft block - Log gate failure but CONTINUE to SuperAI for LEARNING signals
                                rejection_reason = f"Entry gates failed: {', '.join(gate_rejections)}"
                                logger.warning(f"🚫 ENTRY GATE (soft): {token_name} - {rejection_reason}")
                                logger.info(f"📊 Continuing to SuperAI for LEARNING collection (BUY blocked)")
                                
                                # Track the rejection for metrics
                                rejection_tracker.log_rejection(token_data, "ENTRY_GATE", rejection_reason)
                                
                                # Task #42: Stage 4 is FINAL authority — if stage4_passed=True,
                                # override entry_gate_failed to False so the AI BUY→REJECT override
                                # at line 1918 does NOT fire. Soft gate concerns become conviction/size
                                # penalties instead of signal blockers.
                                _stage4_override = token_data.get('stage4_passed', False)
                                if _stage4_override:
                                    logger.info(
                                        f"🔄 STAGE4_AUTHORITY [{token_name}]: stage4_passed=True overrides "
                                        f"soft gate failure → entry_gate_failed=False. "
                                        f"Original rejections: {', '.join(gate_rejections[:3])}"
                                    )
                                    token_data['entry_gate_failed'] = False
                                    token_data['entry_gate_reasons'] = []
                                    token_data['entry_gate_hard_block'] = False
                                    token_data['stage4_authority_override'] = True
                                    if 'conviction_penalty' not in token_data:
                                        token_data['conviction_penalty'] = 0
                                    token_data['conviction_penalty'] = token_data.get('conviction_penalty', 0) + 3
                                    _current_size = token_data.get('size_adjustment', 1.0)
                                    token_data['size_adjustment'] = min(_current_size, 0.75)
                                    gates_passed = True
                                else:
                                    token_data['entry_gate_failed'] = True
                                    token_data['entry_gate_reasons'] = gate_rejections
                                    token_data['entry_gate_hard_block'] = False

                                    # 📋 WATCHLIST: Add for continuous monitoring — setup may mature later
                                    try:
                                        watchlist_manager.add_token(
                                            address=token_address, name=token_name,
                                            token_data=token_data,
                                            add_reason=f"SOFT_DEFER:{','.join(gate_rejections[:2])}"
                                        )
                                    except Exception:
                                        pass
                                
                                # DON'T continue - let SuperAI run so we collect LEARNING data
                            else:
                                logger.info(f"✅ Entry gates PASSED for {token_name} - proceeding to AI analysis")
                                token_data['entry_gate_failed'] = False
                                token_data['entry_gate_reasons'] = []
                                token_data['entry_gate_hard_block'] = False

                            _entry_score = int(token_data.get('entry_score', 0) or 0)
                            if _entry_score >= 50:
                                logger.info(
                                    f"📋 SIGNAL_ELIGIBLE [{token_name}]: score={_entry_score}/100 "
                                    f"tier={token_data.get('signal_tier', 'UNKNOWN')} "
                                    f"type={token_data.get('entry_type', 'UNKNOWN')} "
                                    f"gate_failed={token_data.get('entry_gate_failed', False)}"
                                )
                                _signals_expected += 1
                                
                        except Exception as gate_error:
                            logger.error(f"❌ Entry gate evaluation error for {token_name}: {gate_error}")
                            # 🔥 Jan 3, 2026: On error, FAIL-CLOSED - block signal for safety
                            logger.warning(f"🛑 FAIL-CLOSED: Blocking {token_name} due to gate error")
                            token_data['entry_gate_failed'] = True
                            token_data['entry_gate_hard_block'] = True
                            token_data['entry_gate_reasons'] = [f"GATE_ERROR: {gate_error}"]
                            rejection_tracker.log_rejection(token_data, "ENTRY_GATE_ERROR", str(gate_error))
                            continue  # Skip to next token

                        # =========================================================================
                        # 🔥 PRE-AI TIMING GATE (Jan 30, 2026) - LAYER 1.5
                        # Expert insight: RAM, Penguin, GCSI bypassed DEDE because Entry Gates
                        # are snapshot-based. This gate runs for ALL tokens BEFORE AI to catch
                        # downtrend patterns that should go through DEDE, not straight to AI.
                        # 
                        # If downtrend detected → DEFER to DEDE queue (never blocks, only defers)
                        # =========================================================================
                        try:
                            candle_data = token_data.get('candle_data', [])
                            timing_gate_passed, timing_gate_reason = pre_ai_timing_gate(token_data, candle_data)
                            
                            if not timing_gate_passed:
                                _stage4_passed = token_data.get('stage4_passed', False)

                                if _stage4_passed:
                                    logger.info(
                                        f"🔄 PRE-AI TIMING GATE → SIZE_DOWN [{token_name}]: "
                                        f"stage4_passed=True, converting DEFER/BLOCK to SIZE_DOWN. "
                                        f"Original reason: {timing_gate_reason[:120]}"
                                    )
                                    token_data['pre_ai_timing_size_down'] = True
                                    token_data['pre_ai_timing_original_reason'] = timing_gate_reason
                                    _current_size = token_data.get('size_adjustment', 1.0)
                                    token_data['size_adjustment'] = min(_current_size, 0.5)
                                    if 'conviction_penalty' not in token_data:
                                        token_data['conviction_penalty'] = 0
                                    token_data['conviction_penalty'] = token_data.get('conviction_penalty', 0) + 5
                                    logger.info(
                                        f"   📉 SIZE_DOWN applied [{token_name}]: "
                                        f"size_adjustment={token_data['size_adjustment']}, "
                                        f"conviction_penalty +5 (timing gate concern despite stage4_passed)"
                                    )
                                else:
                                    is_hard_block = token_data.get('pre_ai_timing_hard_block', False)

                                    if is_hard_block:
                                        logger.error(f"🚫 PRE-AI TIMING GATE: {token_name} → HARD BLOCK (bearish trendline)")
                                        logger.error(f"   Reason: {timing_gate_reason}")
                                        rejection_tracker.log_rejection(token_data, "PRE_AI_TIMING_HARD_BLOCK", timing_gate_reason)
                                        continue

                                    logger.warning(f"🔻 PRE-AI TIMING GATE: {token_name} → DEFER to DEDE")
                                    logger.warning(f"   Reason: {timing_gate_reason}")

                                    token_data['defer_recheck'] = True
                                    token_data['defer_reason'] = timing_gate_reason
                                    token_data['token_state'] = 'PRE_AI_TIMING_DEFER'

                                    token_address = token_data.get('address', '')
                                    defer_attempts = token_data.get('defer_attempts', 0) + 1
                                    token_data['defer_attempts'] = defer_attempts

                                    if token_address and token_address not in deferred_tokens:
                                        deferred_tokens[token_address] = {
                                            'token_data': token_data.copy(),
                                            'defer_until': time.time() + 180,
                                            'discovered_at': token_data.get('discovery_time', time.time()),
                                            'defer_reason': timing_gate_reason,
                                            'dede_snapshot': {
                                                'market_cap': token_data.get('market_cap', 0),
                                                'liquidity': token_data.get('liquidity', 0),
                                                'holder_count': token_data.get('holder_count', 0),
                                                'current_price': token_data.get('current_price', 0),
                                                'defer_price': token_data.get('current_price', 0),
                                                'defer_attempts': defer_attempts
                                            }
                                        }
                                        logger.info(f"   ⏳ Added to defer queue: {token_name} (attempt {defer_attempts})")
                                    else:
                                        logger.info(f"   ⏭️ Already in defer queue: {token_name}")

                                    rejection_tracker.log_rejection(token_data, "PRE_AI_TIMING_DEFER", timing_gate_reason)
                                    continue
                            
                            logger.info(f"✅ Pre-AI Timing Gate PASSED for {token_name} - proceeding to AI analysis")
                            
                        except Exception as timing_error:
                            # Fail-open: if timing gate errors, continue to AI
                            logger.error(f"❌ Pre-AI Timing Gate error for {token_name}: {timing_error}")
                            logger.info(f"   Continuing to AI (fail-open)")

                        # ─────────────────────────────────────────────────────────────────────
                        # DECISION CONTRACT — Stage 2 ↔ Super AI Authority Hierarchy (Task #32)
                        #
                        # Pattern Gate = STRUCTURE AUTHORITY (mandatory shape + formation quality)
                        # Super AI     = CONTEXT FILTER     (narrative, momentum, risk calibration)
                        #
                        # Authority truth table (8 states):
                        #  1. Pattern=DEFER, defer_recheck=True   → AI never called  → Deferred ✅
                        #  2. Pattern=DEFER, hard_block           → AI never called  → REJECT   ✅
                        #  3. Pattern=BUY,   gates pass,  AI=BUY  → BUY              ✅
                        #  4. Pattern=BUY,   gates pass,  AI=REJECT→ REJECT (AI veto — AI_REJECTION log)
                        #  5. Pattern=BUY,   gates pass,  AI=LEARN → LEARNING        ✅
                        #  6. Pattern=BUY,   soft block,  AI=BUY  → REJECT (gate overrides — AI_OVERRIDE_BLOCKED log)
                        #  7. Pattern=DEFER, soft block,  AI=BUY  → REJECT (gate overrides — CRITICAL AI_OVERRIDE_BLOCKED log)
                        #  8. Pattern=BUY,   soft block,  AI=REJECT→ REJECT (AI also rejects — AI_REJECTION log)
                        #
                        # Key rule: entry_gate_failed=True ALWAYS overrides AI — even if AI says BUY.
                        # ─────────────────────────────────────────────────────────────────────
                        # 🚀 SUPER AI ENGINE: Unified intelligence system with dual signal types
                        try:
                            # Prepare comprehensive token data for super AI
                            # 🔥 FIX (Nov 23, 2025): Added 'address' field for chart pattern analysis
                            # 🆕 Dec 5, 2025: Added social_available and social_boost for SOCIAL AS BONUS system
                            ai_token_data = {
                                'address': token_data.get('address', ''),  # CRITICAL: Required for chart pattern fetching
                                'name': token_data.get('name', 'Unknown'),
                                'symbol': token_data.get('symbol', ''),  # Also useful for logging
                                'market_cap': token_data.get('market_cap', 0),
                                'liquidity': token_data.get('liquidity', 0),
                                'social_score': token_data.get('social_score', 50),
                                'social_available': token_data.get('social_available', False),  # New field
                                'social_boost': token_data.get('social_boost', 0),  # New field
                                'age_hours': token_data.get('age_hours', 24),
                                'volume_24h': token_data.get('volume_24h', 0),
                                'volume_5min': token_data.get('volume_5min', 0),
                                'tweet_count': token_data.get('tweet_count', 0),
                                'unique_users': token_data.get('unique_users', 0),
                                'trending_acceleration': token_data.get('trending_acceleration', 1.0),
                                'risk_score': token_data.get('risk_score', 0),
                                'trend_direction': token_data.get('trend_direction', 'neutral'),
                                'trend_score': token_data.get('trend_score', 0),
                                'current_price': token_data.get('current_price', 0),  # Also useful for chart analysis
                                # 🆕 Dec 9, 2025: New AI learning sub-factors
                                'dex_pair_count': token_data.get('dex_pair_count'),
                                'whale_activity_tier': token_data.get('whale_activity_tier'),
                                'whale_buy_ratio': token_data.get('whale_buy_ratio'),
                                'top_holder_pct': token_data.get('top_holder_pct'),
                                'top5_combined_pct': token_data.get('top5_combined_pct'),
                                # 🆕 Task #11: Entry pipeline data (pre-computed by entry_gates Stages 1-4)
                                # SuperAI is now the FINAL consensus layer — it receives all computed intelligence
                                'entry_type':           token_data.get('entry_type'),           # BREAKOUT/SUPPORT/TREND/SPECULATIVE
                                'signal_tier':          token_data.get('signal_tier'),           # STRONG_BUY/BUY/SPECULATIVE
                                'entry_score':          token_data.get('entry_score', 0),        # 0-100 composite pipeline score
                                'confirmed_pattern':    token_data.get('confirmed_pattern'),     # flat_base, bull_flag, etc.
                                'pattern_confidence':   token_data.get('pattern_confidence', 0), # 0-100
                                'pattern_stage':        token_data.get('pattern_stage', 'none'), # forming/confirmed/breaking
                                'pressure_score':       token_data.get('pressure_score', 0),     # 0-100 buying pressure
                                'token_stage':          token_data.get('token_stage'),           # lifecycle stage
                                'stage_score':          token_data.get('stage_score', 0),        # stage confidence
                                'pipeline_path':        token_data.get('pipeline_path'),         # MOMENTUM/STRUCTURE
                                'ignition_score':       token_data.get('ignition_score', 0),     # ignition engine score
                                'expansion_triggered':  token_data.get('expansion_triggered', False),
                                's3_wyckoff_weak':      token_data.get('s3_wyckoff_weak', False),
                                's3_continuation_weak': token_data.get('s3_continuation_weak', False),
                                's3_past_pump':         token_data.get('s3_past_pump', False),
                            }

                            # Analyze token with super AI (use getter to access initialized singleton)
                            super_ai_result = get_super_ai().analyze_token(ai_token_data)

                            signal_type_decision = super_ai_result.get('signal_type', 'REJECT')
                            raw_ai_confidence = super_ai_result.get('confidence', 0)
                            ai_reasoning = super_ai_result.get('ai_reasoning', 'AI analysis completed')
                            signal_category = super_ai_result.get('category', 'UNKNOWN')
                            
                            # 🔥 EXPERT OPTIMIZATION (Dec 7, 2025): Apply security confidence penalty
                            # UNKNOWN security results = 10-20% confidence reduction instead of blocking
                            # CHANGE #6: LEARNING signals bypass most penalties to enable data collection
                            security_penalty = token_data.get('security_confidence_penalty', 0)
                            penalty_points = security_penalty * 100  # Convert 0.15 to 15%
                            
                            # Learning signals only get 25% of the penalty (still penalized but more lenient)
                            if signal_type_decision == "LEARNING":
                                reduced_penalty = penalty_points * 0.25
                                final_confidence = max(0, raw_ai_confidence - reduced_penalty)
                                if penalty_points > 0:
                                    logger.info(f"🔧 LEARNING penalty (reduced 75%): {raw_ai_confidence:.1f}% - {reduced_penalty:.0f}% = {final_confidence:.1f}%")
                            else:
                                final_confidence = max(0, raw_ai_confidence - penalty_points)
                                if penalty_points > 0:
                                    logger.info(f"🔧 Applying security penalty: {raw_ai_confidence:.1f}% - {penalty_points:.0f}% = {final_confidence:.1f}%")

                            logger.info(f"🤖 SUPER AI DECISION: {token_name} → {signal_type_decision} ({final_confidence:.1f}%)")
                            logger.info(f"   Category: {signal_category}")
                            logger.info(f"   Reasoning: {ai_reasoning[:150]}...")
                            
                            # 🆕 Task #11: Clean gate-fail override (replaces retroactive mutation)
                            # SuperAI ran with full enriched data (useful for data collection),
                            # but if entry gates failed we enforce REJECT — regardless of signal state.
                            # Unconditional check future-proofs against any non-REJECT state returning
                            # from SuperAI (e.g. LEARNING, NEW_STATE) that might re-emerge later.
                            if token_data.get('entry_gate_failed', False):
                                gate_reasons = token_data.get('entry_gate_reasons', [])
                                _raw_pd = token_data.get('_raw_pattern_decision', 'UNKNOWN')
                                logger.warning(
                                    f"🚫 GATE REJECT: {token_name} (AI={signal_type_decision}) → REJECT "
                                    f"(entry gates failed | pattern={_raw_pd})"
                                )
                                logger.warning(f"   Gate failures: {', '.join(gate_reasons)}")
                                # Task #32: Emit AI_OVERRIDE_BLOCKED when AI returned BUY but gate blocks
                                if signal_type_decision in ('BUY', 'LEARNING'):
                                    if _raw_pd == 'DEFER':
                                        logger.critical(
                                            f"🚨 CRITICAL: AI_OVERRIDE_BLOCKED [{token_name}] — "
                                            f"AI returned {signal_type_decision} but pattern=DEFER and gates failed. "
                                            f"Pattern gate holds authority. Enforcing REJECT."
                                        )
                                    else:
                                        logger.warning(
                                            f"⚠️ AI_OVERRIDE_BLOCKED [{token_name}] — "
                                            f"AI returned {signal_type_decision} but entry gates failed "
                                            f"(pattern={_raw_pd}). Enforcing REJECT."
                                        )
                                signal_type_decision = "REJECT"
                                signal_category = "ENTRY_GATE_REJECT"
                                final_confidence = 0.0
                            elif not token_data.get('entry_gate_failed', False) and signal_type_decision == 'REJECT':
                                # Task #32: Gates PASSED but AI vetoed — log as AI_REJECTION for auditability
                                _raw_pd = token_data.get('_raw_pattern_decision', 'UNKNOWN')
                                logger.info(
                                    f"🤖 AI_REJECTION [{token_name}] — gates passed (pattern={_raw_pd}) "
                                    f"but AI returned REJECT. Reasoning: {ai_reasoning[:120]}"
                                )
                            
                            # 🔥 FIX (Dec 2, 2025): Add AI learning fields to token_data BEFORE database save
                            # Previous fix was in wrong location - fields must be set BEFORE _record_signal_to_database
                            if signal_type_decision in ["BUY", "LEARNING"]:
                                # 🔥 FIX Dec 8, 2025: Use REAL conviction from super_ai_result, not simplified calculation
                                # Bug: Was using int(final_confidence / 10) which gave 5 for 51% confidence
                                # But super_ai_result already has the REAL conviction from AdaptiveConvictionSystem
                                early_conviction_score = super_ai_result.get('conviction_score', int(final_confidence / 10))
                                
                                # Add all AI learning fields to token_data for database persistence
                                token_data['conviction_score'] = early_conviction_score
                                token_data['entry_confidence'] = final_confidence
                                token_data['ai_confidence'] = final_confidence
                                token_data['signal_category'] = signal_category
                                
                                # Get chart analysis fields from super_ai_result
                                chart_pattern_analysis = super_ai_result.get('chart_pattern_analysis', {})
                                if chart_pattern_analysis:
                                    token_data['lifecycle_stage'] = chart_pattern_analysis.get('lifecycle_stage')
                                    token_data['peak_distance_pct'] = chart_pattern_analysis.get('peak_distance_pct')
                                    token_data['h1_change'] = chart_pattern_analysis.get('h1_change') or chart_pattern_analysis.get('change_h1')
                                    token_data['volume_profile'] = chart_pattern_analysis.get('volume_profile') or chart_pattern_analysis.get('volume_trend')
                                    token_data['momentum_score'] = chart_pattern_analysis.get('momentum_score') or chart_pattern_analysis.get('price_momentum')
                                    token_data['volatility'] = chart_pattern_analysis.get('volatility')
                                    token_data['trend_direction'] = chart_pattern_analysis.get('trend_direction')
                                    token_data['trend_score'] = chart_pattern_analysis.get('trend_score')
                                    logger.info(f"📊 AI learning fields added: conviction={early_conviction_score}, lifecycle={chart_pattern_analysis.get('lifecycle_stage')}")
                                    
                                    # Also try to get from chart_analysis if available
                                    if chart_analysis and chart_analysis.get('analysis_available', False):
                                        if not token_data.get('lifecycle_stage'):
                                            token_data['lifecycle_stage'] = chart_analysis.get('lifecycle_stage')
                                        if not token_data.get('peak_distance_pct'):
                                            token_data['peak_distance_pct'] = chart_analysis.get('peak_distance_pct')
                                        if not token_data.get('h1_change'):
                                            token_data['h1_change'] = chart_analysis.get('h1_change') or chart_analysis.get('change_h1')
                                        if not token_data.get('volatility'):
                                            token_data['volatility'] = chart_analysis.get('volatility') or chart_analysis.get('indicators', {}).get('volatility')
                                        if not token_data.get('trend_direction'):
                                            token_data['trend_direction'] = chart_analysis.get('trend_direction')
                                        if not token_data.get('trend_score'):
                                            token_data['trend_score'] = chart_analysis.get('trend_score')
                                        # 🔥 FIX Dec 4, 2025: momentum_score was NOT being extracted from chart_analysis
                                        # chart_pattern_analysis doesn't have it - only chart_analysis does (from chart_analyzer.analyze_token_trend)
                                        if not token_data.get('momentum_score') or token_data.get('momentum_score', 0) < 1:
                                            scaled_momentum = chart_analysis.get('momentum_score')
                                            if scaled_momentum and scaled_momentum >= 1:  # Scaled value is 0-100, not raw 0.0001
                                                token_data['momentum_score'] = scaled_momentum
                                                logger.info(f"📊 [FIX] Got scaled momentum_score from chart_analysis: {scaled_momentum}")
                                    
                                    # 🔥 FIX (Dec 3, 2025): Store super_ai_result in token_data for later database calls
                                    # Bug: _record_signal_to_database at line 1312 tried to get 'super_ai_result_for_db'
                                    # but this key was NEVER SET, causing chart patterns to never be saved!
                                    token_data['super_ai_result_for_db'] = super_ai_result
                                    logger.info(f"💾 [FIX] Stored super_ai_result_for_db in token_data for {token_name}")
                                
                                # 🔥 CRITICAL FIX (Nov 22, 2025): Save chart patterns IMMEDIATELY after AI analysis
                                # This guarantees patterns are saved before ANY other code path (Telegram, queue, etc.)
                                # Architect recommendation: Decouple persistence from Telegram send to ensure execution
                                if signal_type_decision in ["BUY", "LEARNING"]:
                                    try:
                                        logger.info(f"💾 [PERSISTENCE] Attempting to save chart patterns for {token_name}...")
                                        logger.info(f"💾 [PERSISTENCE] Chart data available: {super_ai_result.get('chart_pattern_analysis') is not None}")
                                        
                                        # Import here to avoid circular dependencies
                                        from unified_sender import _record_signal_to_database
                                        
                                        # Save signal + chart patterns BEFORE any queue/telegram operations
                                        # This is the ONLY place patterns should be saved to avoid duplicates
                                        persistence_success = _record_signal_to_database(
                                            token_data=token_data,
                                            signal_type=signal_type_decision,  # 🔥 FIX: Use decision (BUY/LEARNING), not category
                                            monitoring_session_id=None,  # Not monitoring yet
                                            super_ai_result=super_ai_result,  # Contains chart_pattern_analysis
                                            monitoring_active=False  # Monitoring starts later
                                        )
                                        
                                        if persistence_success:
                                            logger.info(f"✅ [PERSISTENCE] Entry chart pattern saved to database for {token_name}")
                                        else:
                                            logger.error(f"❌ [PERSISTENCE] Failed to save entry chart pattern for {token_name}")
                                    except Exception as persist_error:
                                        # Log error but don't block signal - patterns are nice-to-have, signal is critical
                                        logger.error(f"❌ [PERSISTENCE] Exception saving chart patterns for {token_name}: {persist_error}", exc_info=True)

                                # Track AI analysis statistics
                                berlin_scheduler.log_ai_analyzed(signal_category)

                                # Handle signal types
                                if signal_type_decision == "REJECT":
                                    logger.warning(f"❌ SUPER AI REJECTED: {token_name} - {ai_reasoning}")
                                    rejection_tracker.log_rejection(token_data, "SUPER_AI_REJECT", f"Score:{final_confidence:.0f}% | {ai_reasoning}")
                                    
                                    # 🚫 AI REJECTION LEARNING: Log to database for mistake review
                                    from ai_rejection_logger import log_ai_rejection
                                    log_ai_rejection(
                                        token_data=token_data,
                                        rejection_category="TOO_RISKY",
                                        rejection_reason=ai_reasoning,
                                        ai_confidence=final_confidence,
                                        ai_conviction=0  # No conviction score for rejected tokens
                                    )
                                    continue

                                elif signal_type_decision == "LEARNING":
                                    logger.info(f"📚 LEARNING SIGNAL: {token_name} - Approved for data collection")
                                    # 🔥 Nov 28, 2025 - LEARNING signals now run same exhaustion check as BUY
                                    # This prevents entering at peaks for any monitored position
                                    decision = "LEARNING"
                                    signal_type = "LEARNING"
                                    # 🔥 FIX Dec 8, 2025: Use REAL conviction from super_ai_result
                                    conviction_score = super_ai_result.get('conviction_score', int(final_confidence / 10))

                                elif signal_type_decision == "BUY":
                                    # Note: Gate downgrade already handled above before persistence
                                    # If we reach here with BUY, gates passed
                                    logger.info(f"🚀 BUY SIGNAL: {token_name} - {signal_category}")
                                    decision = "BUY"
                                    signal_type = signal_category  # SNIPER, HIGH_CONVICTION, or EARLY_ENTRY
                                    # 🔥 FIX Dec 8, 2025: Use REAL conviction from super_ai_result
                                    conviction_score = super_ai_result.get('conviction_score', int(final_confidence / 10))
                                
                                # 🔥 Nov 28, 2025 - MICRO-EXHAUSTION CHECK FOR ALL SIGNALS (Entry Timing Fix)
                                # Problem: Bot was buying at peaks (Boomer, MLG, Quby, Wukong, Mirage)
                                # Solution: Check for peak exhaustion signals BEFORE approving ANY signal
                                # LEARNING signals now get the same protection as BUY signals
                                if signal_type_decision in ["BUY", "LEARNING"]:
                                    try:
                                        from micro_exhaustion_detector import analyze_entry_exhaustion
                                        
                                        exhaustion_result = analyze_entry_exhaustion(token_data, chart_analysis)
                                        exhaustion_score = exhaustion_result.get('exhaustion_score', 0)
                                        exhaustion_level = exhaustion_result.get('exhaustion_level', 'SAFE')
                                        should_avoid = exhaustion_result.get('should_avoid_entry', False)
                                        
                                        # Store exhaustion data on token for tracking
                                        token_data['exhaustion_score'] = exhaustion_score
                                        token_data['exhaustion_level'] = exhaustion_level
                                        token_data['exhaustion_reasoning'] = exhaustion_result.get('reasoning', '')
                                        
                                        # 📊 TELEMETRY: Log exhaustion check for production verification
                                        try:
                                            from ai_rejection_logger import log_ai_rejection
                                            log_ai_rejection(
                                                token_data=token_data,
                                                rejection_category="EXHAUSTION_CHECK",
                                                rejection_reason=f"Signal: {signal_type_decision}, Level: {exhaustion_level}, Score: {exhaustion_score}/100, Avoided: {should_avoid}, Reason: {exhaustion_result.get('reasoning', '')[:100]}",
                                                ai_confidence=final_confidence,
                                                ai_conviction=conviction_score
                                            )
                                            logger.info(f"📊 Exhaustion telemetry logged: {token_name} - {exhaustion_level} ({exhaustion_score}/100)")
                                        except Exception as db_err:
                                            logger.debug(f"Exhaustion telemetry log failed: {db_err}")
                                        
                                        if should_avoid:
                                            # Downgrade signal when exhaustion is dangerous
                                            original_decision = decision
                                            original_signal = signal_type
                                            
                                            if signal_type_decision == "BUY":
                                                # Downgrade BUY to LEARNING
                                                logger.warning(f"🚫 EXHAUSTION BLOCK: {token_name} - {exhaustion_level} ({exhaustion_score}/100)")
                                                logger.warning(f"   Reason: {exhaustion_result.get('reasoning', 'Peak detected')}")
                                                logger.warning(f"   Original: BUY/{signal_category} → Downgraded to LEARNING")
                                                decision = "LEARNING"
                                                signal_type = "LEARNING"
                                                ai_reasoning = f"[EXHAUSTION DOWNGRADE] {exhaustion_result.get('reasoning', '')} | Original: {ai_reasoning}"
                                            else:
                                                # LEARNING signal at exhaustion - still track but warn loudly
                                                logger.warning(f"⚠️ LEARNING AT EXHAUSTION: {token_name} - {exhaustion_level} ({exhaustion_score}/100)")
                                                logger.warning(f"   Reason: {exhaustion_result.get('reasoning', 'Peak detected')}")
                                                logger.warning(f"   Signal maintained for tracking, but caution advised!")
                                                ai_reasoning = f"[EXHAUSTION WARNING] {exhaustion_result.get('reasoning', '')} | {ai_reasoning}"
                                            
                                            # Log rejection for learning
                                            rejection_tracker.log_rejection(token_data, "EXHAUSTION_BLOCK", 
                                                f"Peak exhaustion {exhaustion_level}: {exhaustion_result.get('reasoning', '')[:100]}")
                                        else:
                                            logger.info(f"✅ Exhaustion check passed: {exhaustion_level} ({exhaustion_score}/100)")
                                    except Exception as exh_error:
                                        logger.error(f"Exhaustion check error for {token_name}: {exh_error}")
                                        # On error, proceed with original decision
                                
                                elif signal_type_decision not in ["REJECT", "BUY", "LEARNING"]:
                                    logger.error(f"Unknown signal type: {signal_type_decision}")
                                    continue

                            logger.info(f"🎯 SIGNAL APPROVED: {token_name} | {signal_type} | Confidence: {final_confidence:.1f}%")

                        except Exception as e:
                            logger.error(f"Super AI analysis failed for {token_name}: {e}", exc_info=True)
                            # Reject on AI failure for safety
                            rejection_tracker.log_rejection(token_data, "SUPER_AI_ERROR", str(e))
                            continue

                        # Task #23 (Mar 2026): FINAL AUTHORITY CHECK
                        # Both `decision` AND `signal_type_decision` must independently agree
                        # on BUY/LEARNING before any signal is dispatched.  This catches:
                        #   a) Stale `decision` carried from a previous loop iteration.
                        #   b) Any unknown bypass path where the REJECT `continue` was skipped.
                        # `decision` was initialized to "REJECT" at the top of this iteration,
                        # so if it's now "BUY"/"LEARNING" it must have been explicitly set.
                        if decision in ["BUY", "LEARNING"] and signal_type_decision not in ["BUY", "LEARNING"]:
                            logger.error(
                                f"🚨 [BYPASS_BLOCKED] {token_name}: decision='{decision}' but "
                                f"signal_type_decision='{signal_type_decision}' — enforcing REJECT"
                            )
                            decision = "REJECT"

                        if decision in ["BUY", "LEARNING"]:
                                logger.info(f"🎯 {decision} SIGNAL: {token_name} | {signal_type} Mode | Confidence: {final_confidence:.1f}%")

                                token_address = token_data.get('address', '')

                                # NOTE: Discovery deduplication was moved to AFTER security verification (line 567)
                                # This ensures ALL tokens get security checked, even duplicates
                                # Duplicates are blocked early to save social/AI processing costs
                                
                                # 📊 ADD SUPER AI DATA TO TOKEN for tracking and Telegram
                                token_data['ai_confidence'] = final_confidence
                                token_data['ai_reasoning'] = ai_reasoning
                                token_data['signal_category'] = signal_category
                                token_data['confidence_percentage'] = final_confidence
                                token_data['ml_confidence_used'] = True
                                token_data['bullish_prediction_type'] = "BUY_SIGNAL" if decision == "BUY" else "LEARNING_SIGNAL"
                                token_data['super_ai_engine_version'] = super_ai_result.get('ai_engine_version', 'v1.0')
                                # 🔥 FIX (Nov 22, 2025): Store full super_ai_result for chart pattern saving
                                token_data['super_ai_result'] = super_ai_result
                                
                                # 🔥 FIX (Dec 2, 2025): Add AI learning fields for entry_chart_patterns database
                                # These fields were missing, causing entry_chart_patterns to have all NULL values
                                token_data['conviction_score'] = conviction_score
                                token_data['entry_confidence'] = final_confidence
                                # Get additional fields from chart_analysis if available and has data
                                if chart_analysis and chart_analysis.get('analysis_available', False):
                                    token_data['lifecycle_stage'] = chart_analysis.get('lifecycle_stage')
                                    token_data['peak_distance_pct'] = chart_analysis.get('peak_distance_pct')
                                    token_data['h1_change'] = chart_analysis.get('h1_change') or chart_analysis.get('price_change_1h') or chart_analysis.get('change_h1')
                                    token_data['volume_profile'] = chart_analysis.get('volume_profile') or chart_analysis.get('volume_trend')
                                    token_data['momentum_score'] = chart_analysis.get('momentum_score') or chart_analysis.get('price_momentum')
                                    token_data['volatility'] = chart_analysis.get('volatility') or chart_analysis.get('indicators', {}).get('volatility')
                                    token_data['trend_direction'] = chart_analysis.get('trend_direction')
                                    token_data['trend_score'] = chart_analysis.get('trend_score')
                                    # 🆕 Jan 1, 2026: Structure Gate data is now set directly by entry_gates
                                    # Entry_gates stores: wyckoff_score, wyckoff_quality, entry_rsi, entry_rsi_overbought
                                    # Log what we have for AI learning visibility
                                    wyckoff_score = token_data.get('wyckoff_score', 'N/A')
                                    entry_rsi = token_data.get('entry_rsi', 'N/A')
                                    logger.info(f"📊 Added chart_analysis fields to token_data: lifecycle={chart_analysis.get('lifecycle_stage')}, trend={chart_analysis.get('trend_direction')}, RSI={entry_rsi}, Wyckoff={wyckoff_score}")
                                else:
                                    logger.warning(f"⚠️ Chart analysis not available for {token_name} - AI learning fields from chart will be NULL")

                                # 🔥 Dec 13, 2025 - VELOCITY GATE: Block BUY signals during extreme pump spikes
                                # Problem: Bot was buying at the TOP of pump and dumps (LIGHTSOFF, Headache, Barbie67)
                                # Solution: Block BUY when h1_change > +250% AND token is younger than 25 minutes
                                # This gate runs AFTER h1_change is populated from chart_analysis
                                try:
                                    h1_change = token_data.get('h1_change') or 0
                                    
                                    # Calculate age from multiple sources for reliability
                                    # Priority: createdAt timestamp > age_hours > UNKNOWN (triggers safety block)
                                    age_minutes = None  # Start as unknown
                                    age_source = "unknown"
                                    
                                    # Try to get age from createdAt timestamp (most reliable)
                                    created_at = token_data.get('createdAt') or token_data.get('created_at') or token_data.get('pairCreatedAt')
                                    if created_at:
                                        # Convert to seconds if in milliseconds
                                        if created_at > 1e12:
                                            created_at = created_at / 1000
                                        age_minutes = (time.time() - created_at) / 60
                                        age_source = "createdAt"
                                    else:
                                        # Fallback to age_hours if createdAt not available
                                        age_hours = token_data.get('age_hours') or token_data.get('project_age_hours')
                                        if age_hours is not None and age_hours > 0:
                                            age_minutes = age_hours * 60
                                            age_source = "age_hours"
                                    
                                    # VELOCITY GATE THRESHOLDS
                                    velocity_threshold = 250  # Block if > +250% in 1 hour
                                    velocity_age_limit = 25   # Only apply to tokens < 25 minutes old
                                    
                                    # SAFETY: If age is unknown AND velocity is high, block BUY as precaution
                                    if age_minutes is None and h1_change > velocity_threshold:
                                        if decision == "BUY":
                                            logger.warning(f"🚀⛔ VELOCITY GATE BLOCKED (AGE UNKNOWN): {token_name}")
                                            logger.warning(f"   h1_change: +{h1_change:.1f}% > {velocity_threshold}% threshold")
                                            logger.warning(f"   Age: UNKNOWN - cannot verify safety, blocking BUY as precaution")
                                            rejection_tracker.log_rejection(token_data, "VELOCITY_GATE_AGE_UNKNOWN",
                                                f"BUY blocked: +{h1_change:.1f}%/1h, age unknown - cannot verify pump safety")
                                            continue  # Skip this token - can't verify it's safe
                                        else:
                                            logger.warning(f"⚠️ VELOCITY WARNING (AGE UNKNOWN): {token_name} +{h1_change:.1f}%/1h - LEARNING continues with caution")
                                            token_data['velocity_gate_warning'] = True
                                    
                                    # Normal velocity gate when age is known
                                    if age_minutes is not None and h1_change > velocity_threshold and age_minutes < velocity_age_limit:
                                        logger.warning(f"🚀⛔ VELOCITY GATE BLOCKED: {token_name}")
                                        logger.warning(f"   h1_change: +{h1_change:.1f}% > {velocity_threshold}% threshold")
                                        logger.warning(f"   Age: {age_minutes:.1f}min < {velocity_age_limit}min limit")
                                        logger.warning(f"   This is likely a pump top - waiting for consolidation")
                                        
                                        if decision == "BUY":
                                            # Block BUY signal entirely - don't even track as LEARNING during pump
                                            logger.warning(f"   🛑 BUY SIGNAL BLOCKED - not sending (pump top risk)")
                                            rejection_tracker.log_rejection(token_data, "VELOCITY_GATE_BUY_BLOCKED",
                                                f"BUY blocked: +{h1_change:.1f}%/1h at {age_minutes:.1f}min old - pump top")
                                            continue  # Skip this token entirely - don't send BUY during pump
                                        else:
                                            # LEARNING signal - warn but continue tracking for data collection
                                            logger.warning(f"   ⚠️ LEARNING signal at velocity spike - tracking with caution")
                                            token_data['velocity_gate_warning'] = True
                                            token_data['ai_reasoning'] = f"[VELOCITY WARNING] +{h1_change:.1f}%/1h at {age_minutes:.1f}min | {token_data.get('ai_reasoning', '')}"
                                    elif h1_change > 100:
                                        # Log high velocity tokens that passed (for monitoring)
                                        logger.info(f"⚡ High velocity passed: {token_name} +{h1_change:.1f}%/1h at {age_minutes:.1f}min (threshold: {velocity_threshold}% at <{velocity_age_limit}min)")
                                except Exception as vel_error:
                                    logger.error(f"Velocity gate error for {token_name}: {vel_error}")
                                    # On error, proceed with original decision

                                # Log AI metrics
                                try:
                                    from pipeline_metrics_logger import log_ai_decision
                                    log_ai_decision({
                                        'token_name': token_name,
                                        'token_address': token_data.get('address', ''),
                                        'timestamp': time.time(),
                                        'ai_confidence': final_confidence,
                                        'signal_category': signal_category,
                                        'signal_type': signal_type_decision,
                                        'conviction_score': conviction_score,
                                        'market_cap': token_data.get('market_cap', 0),
                                        'ai_reasoning': ai_reasoning[:200] + ('...' if len(ai_reasoning) > 200 else ''),
                                        'pattern_match_count': super_ai_result.get('pattern_match_count', 0),
                                        'historical_win_rate': super_ai_result.get('historical_win_rate', 0)
                                    })
                                except Exception as e:
                                    logger.warning(f"Failed to log AI metrics for {token_name}: {e}")

                                # STORE IN HISTORICAL MEMORY for future learning
                                try:
                                    from historical_memory import historical_memory
                                    historical_memory.store_token_profile(token_data, signal_type, conviction_score)
                                    logger.info(f"💾 Stored in historical memory: {token_name}")
                                except Exception as e:
                                    logger.warning(f"Failed to store in historical memory: {e}")

                                # REGISTER FOR OUTCOME TRACKING
                                try:
                                    from outcome_tracker import register_signal_for_tracking
                                    register_signal_for_tracking(token_data, signal_type, conviction_score)
                                    logger.info(f"📊 Registered for outcome tracking: {token_name}")
                                except Exception as e:
                                    logger.warning(f"Failed to register for outcome tracking: {e}")

                                # NOTE: processed_tokens.add() moved to AFTER successful send
                                # This allows retries if send fails (e.g., Telegram outage)

                                # Track signal FIRST before Telegram (capture all signals)
                                from signal_performance_tracker import signal_performance_tracker
                                tracking_success = signal_performance_tracker.log_signal(token_data, signal_type, conviction_score)

                                if tracking_success:
                                    logger.info(f"✅ Signal logged for performance tracking: {token_name}")
                                else:
                                    logger.warning(f"⚠️ Signal tracking failed for {token_name}")

                                # Add required fields for Telegram formatting
                                # Ensure conviction_score is properly handled (fix confidence calculation)
                                if conviction_score >= 0:
                                    calculated_confidence = min(100, max(10, (conviction_score / 20.0) * 100))  # Convert to 0-100% (max conviction=20), min 10%
                                    token_data['confidence_score'] = int(calculated_confidence)
                                    logger.info(f"🎯 Confidence calculated: conviction={conviction_score} → confidence={calculated_confidence}%")
                                else:
                                    token_data['confidence_score'] = 50  # Use moderate default instead of 0
                                    # Only override confidence if AI hasn't already set it
                                    existing_confidence = token_data.get('confidence_percentage', 0)
                                    ml_used = token_data.get('ml_confidence_used', False)

                                    if ml_used and existing_confidence > 0:
                                        logger.info(f"✅ Preserving AI confidence {existing_confidence}% despite negative conviction {conviction_score}")
                                    else:
                                        logger.warning(f"⚠️ Negative conviction score {conviction_score}, using 50% confidence")
                                token_data['signal_type'] = signal_type
                                token_data['risk_level'] = 2  # Low risk for passed tokens
                                token_data['super_ai_result'] = super_ai_result  # Store for pattern persistence

                                # Prepare signal metadata for unified sender (tiered confidence checks happen there)
                                ai_reasoning = token_data.get('ai_reasoning', 'AI analysis complete')
                                final_confidence = token_data.get('ai_confidence', 50)
                                signal_category = token_data.get('signal_category', 'LEARNING_SIGNAL')

                                logger.info(f"✅ Preparing signal: {token_name} - {signal_category} ({final_confidence:.1f}% confidence)")

                                # Log to ratio manager before sending
                                signal_ratio_manager.log_signal_sent(token_data, signal_category, final_confidence, ai_reasoning)

                                # >>> TRACE LOGGING: Main bot preparing to send signal
                                print(f"\n>>> TELEGRAM SEND PATH PREPARING: [start_bot.py] [main] token={token_address[:16]}... decision={signal_type}")
                                print(f">>> SEND DATA: signal_type={signal_type}, conviction_score={conviction_score}, final_confidence={final_confidence}")
                                print(f">>> AI_REASONING: {ai_reasoning[:100]}...")
                                print(f">>> TOKEN_DATA CONFIDENCE FIELDS: ai_confidence={token_data.get('ai_confidence')}, confidence_percentage={token_data.get('confidence_percentage')}, confidence_score={token_data.get('confidence_score')}\n")
                                logger.info(f">>> TELEGRAM SEND PATH PREPARING: [start_bot.py] token={token_name}, signal_type={signal_type}")

                                # SIGNAL DUPLICATE CHECK: Skip if signal already sent recently
                                # CRITICAL: This check happens AFTER ALL validation (security/social/conviction)
                                # Only tokens that passed everything reach this point
                                try:
                                    from signal_deduplicator import should_send_signal

                                    if not should_send_signal(token_address):
                                        logger.info(f"⏭️ Skipping {token_name} - signal already sent recently")
                                        processed_tokens.add(token_address)
                                        continue
                                except Exception as e:
                                    logger.warning(f"Signal deduplication check failed for {token_name}: {e}")

                                # 📊 TASK #14: Log to Trade Audit System BEFORE Telegram send
                                # decision == 'BUY' covers all signal categories (SNIPER/HIGH_CONVICTION/EARLY_ENTRY)
                                # signal_type is the category string, not 'BUY' — use decision variable
                                if decision == 'BUY':
                                    try:
                                        from defer_audit_system import defer_audit_logger as _trade_audit
                                        _candles = None
                                        if chart_analysis:
                                            _candles = chart_analysis.get('candles') or chart_analysis.get('candle_data')
                                        if not _candles and super_ai_result:
                                            _cpa = super_ai_result.get('chart_pattern_analysis') or {}
                                            _candles = _cpa.get('candles') or _cpa.get('candle_data')
                                        _trade_audit.log_trade_entry(token_data, _candles, chart_analysis)
                                        logger.debug(f"[TradeAudit] Entry logged for {token_name}")
                                    except Exception as _ta_err:
                                        logger.debug(f"[TradeAudit] log_trade_entry non-fatal: {_ta_err}")

                                # ─────────────────────────────────────────────────────────────
                                # Task #25 (Mar 2026): FRESH PRICE VALIDATION BEFORE SEND
                                # Re-fetch live price from DexScreener and compare against the
                                # price embedded in token_data (which was set during discovery,
                                # potentially several minutes ago). If price has moved >25%,
                                # the setup may be stale — apply a 10% AI confidence penalty.
                                try:
                                    _stale_price = float(token_data.get('price', 0) or 0)
                                    if _stale_price > 0:
                                        import asyncio as _aio
                                        _dex_url = f"https://api.dexscreener.com/latest/dex/tokens/{token_address}"
                                        _fresh_resp = await _aio.get_event_loop().run_in_executor(
                                            None, lambda: __import__('requests').get(_dex_url, timeout=5)
                                        )
                                        if _fresh_resp.status_code == 200:
                                            _dex_data = _fresh_resp.json()
                                            _pairs = _dex_data.get('pairs') or []
                                            if _pairs:
                                                _fresh_price = float(_pairs[0].get('priceUsd', 0) or 0)
                                                if _fresh_price > 0:
                                                    _drift = abs(_fresh_price - _stale_price) / _stale_price
                                                    if _drift > 0.25:
                                                        _direction = "↑" if _fresh_price > _stale_price else "↓"
                                                        logger.warning(
                                                            f"⚠️ [STALE_PRICE] {token_name}: "
                                                            f"discovery={_stale_price:.8f} → live={_fresh_price:.8f} "
                                                            f"({_direction}{_drift:.1%} drift) — "
                                                            f"applying 10% confidence penalty"
                                                        )
                                                        _old_conf = token_data.get('ai_confidence', 0)
                                                        token_data['ai_confidence'] = round(_old_conf * 0.90, 4)
                                                        token_data['price'] = _fresh_price
                                                        token_data['stale_price_drift'] = round(_drift, 4)
                                                    else:
                                                        logger.debug(
                                                            f"✅ [FRESH_PRICE] {token_name}: "
                                                            f"drift={_drift:.1%} — price still valid"
                                                        )
                                                        token_data['price'] = _fresh_price
                                except Exception as _fp_err:
                                    logger.debug(f"[FRESH_PRICE] Non-fatal error for {token_name}: {_fp_err}")
                                # ─────────────────────────────────────────────────────────────

                                # BULLETPROOF DEDUPLICATION - Unified sender with cross-process protection
                                # 🔥 FIX (Nov 22, 2025): Pass super_ai_result to enable chart pattern saving
                                telegram_success = await signal_bus.send_buy_signal(
                                    token_data=token_data,
                                    signal_type=signal_type,
                                    conviction_score=conviction_score,
                                    ai_reasoning=ai_reasoning,
                                    super_ai_result=super_ai_result  # Enable pattern saving
                                )

                                # Mark in persistent deduplicator if Telegram success
                                if telegram_success:
                                    try:
                                        from signal_deduplicator import mark_signal_sent
                                        mark_signal_sent(token_address)
                                    except Exception as e:
                                        logger.warning(f"Failed to mark signal as sent: {e}")
                                    
                                    # MARK AS PROCESSED only after successful send
                                    # This allows retries if send fails (e.g., Telegram outage)
                                    processed_tokens.add(token_address)
                                    # Remove from watchlist — position is now being tracked by token_monitor_manager
                                    try:
                                        watchlist_manager.remove_token(token_address, reason='BUY_SIGNAL_SENT')
                                    except Exception:
                                        pass

                                if telegram_success:
                                    logger.info(f"📤 Telegram signal sent for {token_name}")
                                    prod_log.telegram_signal(
                                        signal_type=signal_type,
                                        token_address=token_address,
                                        token_name=token_name,
                                        success=True
                                    )
                                    _signals_sent += 1
                                    _lost = _signals_expected - _signals_sent
                                    logger.info(
                                        f"📊 SIGNAL_PIPELINE_METRIC: sent={_signals_sent} "
                                        f"expected={_signals_expected} lost={_lost}"
                                    )

                                    try:
                                        berlin_scheduler.log_signal_sent(signal_type)
                                        logger.info(f"📊 Hourly metrics updated: {signal_type} signal counted")
                                    except Exception as scheduler_error:
                                        logger.warning(f"⚠️ Berlin scheduler logging failed (non-fatal): {scheduler_error}")
                                        # Continue with monitoring startup even if metrics fail

                                    # 🎯 START TOKEN MONITORING FOR EXIT SIGNALS
                                    # 🔥 CRITICAL: Check if token_monitor_manager is initialized
                                    logger.info(f"🔍 [MONITORING STARTUP] Attempting to start monitoring for {token_name} (signal_type={signal_type})")
                                    
                                    if token_monitor_manager is None:
                                        logger.error(f"❌ [MONITORING STARTUP] Token monitoring system NOT AVAILABLE - skipping monitoring for {token_name}")
                                        logger.error(f"⚠️ [MONITORING STARTUP] Signal sent but NO EXIT TRACKING - monitoring initialization failed at startup")
                                        logger.error(f"🚨 [MONITORING STARTUP] This token will have NO intelligent exits - manual intervention required!")
                                        prod_log.error('monitoring_startup_failed', f'Monitoring system unavailable for {token_name}', 
                                                      details={'token_address': token_address, 'signal_type': signal_type})
                                    else:
                                        try:
                                            # Get entry price and market cap for monitoring
                                            entry_price = token_data.get('price', 0)
                                            entry_mc = token_data.get('market_cap', 0)
                                            symbol = token_data.get('symbol', token_name)
                                            
                                            logger.info(f"📊 [MONITORING STARTUP] Entry data: price=${entry_price}, MC=${entry_mc}, symbol={symbol}")

                                            # Determine take-profit multipliers based on signal type
                                            if signal_type in ['SNIPER', 'HIGH_CONVICTION']:
                                                multipliers = [1.5, 2.0, 3.0]  # Aggressive targets
                                                logger.info(f"🎯 [MONITORING STARTUP] Using AGGRESSIVE TP targets for {signal_type}: {multipliers}")
                                            elif signal_type == 'EARLY_ENTRY':
                                                multipliers = [1.3, 1.8, 2.5]  # Moderate targets
                                                logger.info(f"🎯 [MONITORING STARTUP] Using MODERATE TP targets for {signal_type}: {multipliers}")
                                            else:  # LEARNING signals
                                                multipliers = [1.3, 1.5, 2.0]  # Conservative targets
                                                logger.info(f"📚 [MONITORING STARTUP] Using CONSERVATIVE TP targets for {signal_type}: {multipliers}")

                                            logger.info(f"⚡ [MONITORING STARTUP] Calling token_monitor_manager.start_monitoring_token() for {token_name}...")
                                            
                                            # 🔥 Jan 26, 2026: Get DEDE stop mode if this is a deferred entry
                                            dede_stop_mode = token_data.get('dede_stop_mode', None)
                                            
                                            # Start monitoring with AI-driven exit decisions
                                            monitoring_started = await token_monitor_manager.start_monitoring_token(
                                            address=token_address,
                                            symbol=symbol,
                                            name=token_name,
                                            entry_price=entry_price,
                                            entry_market_cap=int(entry_mc),
                                            take_profit_multipliers=multipliers,
                                            entry_liquidity=int(token_data.get('liquidity', 0)),
                                            chart_momentum=token_data.get('trend_direction', 'neutral'),
                                            social_strength=token_data.get('social_score', 50),
                                            conviction_score=conviction_score,
                                            signal_type=signal_type,
                                            signal_category=signal_category,  # 🔥 Dec 2, 2025: Pass signal_category for AI learning
                                            ai_confidence=final_confidence,
                                            initial_stop_mode=dede_stop_mode,  # 🔥 Jan 26, 2026: Force MODE_B for DEDE buys
                                            position_confidence=token_data.get('position_confidence', 'MEDIUM')  # 🆕 T004 Feb 26, 2026
                                        )

                                            if monitoring_started:
                                                logger.info(f"✅ [MONITORING STARTUP] SUCCESS! AI monitoring ACTIVE for {token_name}")
                                                logger.info(f"🤖 [MONITORING STARTUP] Exit AI will track: ATH, dump detection, intelligent TPs")
                                                logger.info(f"📈 [MONITORING STARTUP] Watching for exit signals with {len(multipliers)} TP levels")
                                                prod_log.monitoring_event(
                                                    event_type='started',
                                                    token_address=token_address,
                                                    token_name=token_name,
                                                    success=True,
                                                    details={'signal_type': signal_type, 'entry_price': entry_price, 'entry_mc': entry_mc, 'tp_multipliers': multipliers}
                                                )
                                                
                                                # Get the monitoring session ID from the state
                                                try:
                                                    monitor = token_monitor_manager.monitors.get(token_address)
                                                    if monitor and hasattr(monitor, 'state'):
                                                        session_id = monitor.state.monitoring_session_id

                                                        # 🔥 CRITICAL ATOMIC UPDATE: Update discovered_tokens FIRST, then UPDATE SignalHistory
                                                        # This ensures if process crashes, discovered_tokens has the truth
                                                        # SignalHistory is less critical (can be missing) but discovered_tokens MUST be correct
                                                        from utils.discovery_deduplicator import update_token_signal_sent

                                                        try:
                                                            # STEP 1: Update discovered_tokens (this is the source of truth)
                                                            # 🔥 SAFETY: Safe cast liquidity to avoid TypeError on non-numeric values
                                                            safe_liquidity = int(float(token_data.get('liquidity', 0)))
                                                            
                                                            dt_success = update_token_signal_sent(
                                                                token_address=token_address,
                                                                signal_type=signal_type,
                                                                monitoring_session_id=session_id,
                                                                token_name=token_name,
                                                                token_symbol=symbol,
                                                                entry_price=entry_price,
                                                                entry_market_cap=entry_mc,
                                                                entry_liquidity=safe_liquidity,
                                                                lifecycle_stage=token_data.get('lifecycle_stage'),
                                                                trend_direction=token_data.get('trend_direction'),
                                                                trend_score=token_data.get('trend_score'),
                                                                ai_confidence=final_confidence,
                                                                conviction_score=conviction_score
                                                            )

                                                            # 🔥 CRITICAL: Check return value (can be False if token not found)
                                                            if not dt_success:
                                                                raise RuntimeError(f"discovered_tokens update returned False - token not found or update failed")

                                                            logger.info(f"✅ [DATABASE] [1/2] Updated discovered_tokens with monitoring session: {session_id[:12]}...")

                                                            # STEP 2: UPDATE existing SignalHistory record to activate monitoring
                                                            # 🔥 FIX Dec 8, 2025: Use UPDATE instead of INSERT to prevent duplicate signals
                                                            # The signal was already saved at line ~920 with monitoring_active=False
                                                            # Now we just update that record to set monitoring_active=True
                                                            logger.info(f"💾 [DATABASE] [2/2] Activating monitoring on existing signal_history record")
                                                            logger.info(f"💾 [DATABASE] Token: {token_name} ({token_address[:12]}...)")
                                                            logger.info(f"💾 [DATABASE] Session: {session_id[:12]}...")
                                                            
                                                            from unified_sender import _activate_monitoring_on_signal
                                                            db_success = _activate_monitoring_on_signal(
                                                                token_address=token_address,
                                                                monitoring_session_id=session_id
                                                            )

                                                            if db_success:
                                                                logger.info(f"✅ [DATABASE] [2/2] Entry signal saved to signal_history table successfully")
                                                                logger.info(f"✅ [DATABASE] Database connection: {os.environ.get('DATABASE_URL', 'NOT_SET')[:50]}...")
                                                                logger.info(f"🎯 [DATABASE] ATOMIC SUCCESS: Both tables updated, monitoring active, AI learning enabled")
                                                            else:
                                                                # SignalHistory failed but discovered_tokens succeeded
                                                                # This is OK - discovered_tokens is source of truth
                                                                # Monitoring will continue but without historical record (non-fatal)
                                                                logger.error(f"❌ [DATABASE] CRITICAL: signal_history write failed but discovered_tokens succeeded")
                                                                logger.error(f"❌ [DATABASE] Exit signals WILL FAIL (no entry record to reference)")
                                                                logger.error(f"⚠️ [DATABASE] Monitoring continues but AI learning DISABLED for this token")

                                                        except Exception as db_error:
                                                            # discovered_tokens update failed (either raised exception OR returned False)
                                                            # This is CRITICAL - Stop monitoring to prevent zombie state
                                                            logger.error(f"❌ [DATABASE] CRITICAL: Failed to update discovered_tokens: {db_error}")
                                                            logger.error(f"❌ [DATABASE] Error type: {type(db_error).__name__}")
                                                            logger.error(f"❌ [DATABASE] Full traceback:", exc_info=True)
                                                            logger.error(f"❌ [DATABASE] Database connection: {os.environ.get('DATABASE_URL', 'NOT_SET')[:50]}...")
                                                            logger.error(f"❌ [DATABASE] Stopping monitoring to prevent zombie state")

                                                            try:
                                                                from token_tracking_state import StopReason
                                                                await token_monitor_manager.stop_monitoring_token(token_address, reason=StopReason.ERROR)
                                                                logger.error(f"🛑 Stopped monitoring for {token_name} - database persistence failed")
                                                            except Exception as stop_error:
                                                                logger.error(f"❌ Failed to stop monitoring after DB failure: {stop_error}")
                                                except Exception as e:
                                                    logger.error(f"❌ Failed to persist monitoring session to database: {e}")
                                                    # CRITICAL: If database persistence fails, stop monitoring to avoid zombie state
                                                    try:
                                                        from token_tracking_state import StopReason
                                                        await token_monitor_manager.stop_monitoring_token(token_address, reason=StopReason.ERROR)
                                                        logger.error(f"🛑 Stopped monitoring for {token_name} due to database persistence failure")
                                                    except Exception as stop_error:
                                                        logger.error(f"❌ Failed to stop monitoring after DB error: {stop_error}")
                                            else:
                                                logger.error(f"❌ [MONITORING STARTUP] FAILED to start monitoring for {token_name}")
                                                logger.error(f"⚠️ [MONITORING STARTUP] monitoring_started returned False - check token_monitoring_manager logs")
                                                prod_log.error('monitoring_startup_failed', f'Failed to start monitoring for {token_name}',
                                                              details={'token_address': token_address, 'signal_type': signal_type})
                                                logger.error(f"🚨 CRITICAL: Failed to start monitoring for {token_name} - Check for historical exits or database errors!")
                                                logger.error(f"🚨 Signal was sent but monitoring never started - This is a BUG that needs investigation")
                                                prod_log.monitoring_event(
                                                    event_type='start_failed',
                                                    token_address=token_address,
                                                    token_name=token_name,
                                                    success=False,
                                                    details={'signal_type': signal_type, 'reason': 'monitoring_started returned False'}
                                                )

                                                # 🔥 FIX Dec 8, 2025: Signal already saved at line 921 with monitoring_active=False
                                                # DO NOT INSERT again here - that created duplicate SignalHistory records!
                                                # The existing record with monitoring_active=False is the correct final state
                                                logger.warning(f"⚠️ SignalHistory already exists with monitoring_active=FALSE (from line 921)")
                                                logger.warning(f"⚠️ No duplicate INSERT needed - signal is already recorded correctly")

                                        except Exception as monitor_error:
                                            logger.error(f"❌ Error starting token monitoring for {token_name}: {monitor_error}")
                                            prod_log.monitoring_event(
                                                event_type='start_error',
                                                token_address=token_address,
                                                token_name=token_name,
                                                success=False,
                                                error=monitor_error,
                                                details={'signal_type': signal_type}
                                            )
                                            # Don't fail the signal if monitoring fails

                                else:
                                    logger.error(f"❌ Failed to send Telegram signal for {token_name}")
                                    prod_log.telegram_signal(
                                        signal_type=signal_type,
                                        token_address=token_address,
                                        token_name=token_name,
                                        success=False
                                    )
                                    rejection_tracker.log_rejection(token_data, "TELEGRAM_FAILED", "Telegram delivery failed")
                                    # NOTE: Do NOT add to processed_tokens - allow retry if Telegram recovers
                        else:
                            rejection_reason = f"Conviction score {conviction_score}/12 insufficient for signal generation"
                            logger.info(f"❌ No buy signal for {token_name} | Conviction: {conviction_score}/12")
                            rejection_tracker.log_rejection(token_data, "CONVICTION", rejection_reason)
                            processed_tokens.add(token_address)  # Mark as processed - don't retry low conviction

                        logger.info(f"✅ Processed token: {token_name}")

                    except Exception as e:
                        logger.error(f"❌ Error processing token {token_data.get('name', 'Unknown')}: {e}")
                        continue
            else:
                logger.info("❌ No tokens found in this discovery cycle")

            # ENHANCEMENT: Log operational metrics summary every cycle
            log_metrics_summary()

            # 📋 WATCHLIST SCAN: Lightweight price/volume check on all monitored tokens
            # Only runs full analysis on tokens where trigger score > 60 (queued for next cycle)
            try:
                _wl_stats = watchlist_manager.get_stats()
                if _wl_stats['total'] > 0:
                    logger.info(f"📋 WATCHLIST SCAN: {_wl_stats['total']} tokens "
                                f"(HIGH={_wl_stats['tiers']['HIGH']} MEDIUM={_wl_stats['tiers']['MEDIUM']} LOW={_wl_stats['tiers']['LOW']})")
                    _wl_due = watchlist_manager.get_due_tokens()
                    if _wl_due:
                        _wl_addresses = [s.address for s in _wl_due]
                        _wl_prices = batch_fetch_prices(_wl_addresses)
                        _wl_triggered = 0
                        for _wl_state in _wl_due:
                            _pdata = _wl_prices.get(_wl_state.address.lower(), {})
                            _cur_price = _pdata.get('price', 0) or _wl_state.last_known_price
                            _cur_vol = _pdata.get('volume', 0) or _wl_state.last_known_volume
                            _tscore, _treason = compute_trigger_score(_wl_state, _cur_price, _cur_vol)
                            watchlist_manager.update_after_lightweight(
                                _wl_state.address, _cur_price, _cur_vol, _tscore
                            )
                            if _cur_price == 0:
                                watchlist_manager.remove_token(_wl_state.address, 'price_unavailable')
                                continue
                            now_t = time.time()
                            if _tscore > 60 and (now_t - _wl_state.last_full_analysis_time) > 300:
                                logger.info(f"📋 WATCHLIST TRIGGER: {_wl_state.name} "
                                            f"score={_tscore:.0f} ({_treason}) → queuing full analysis")
                                watchlist_manager.queue_full_analysis(_wl_state.address)
                                watchlist_manager.mark_full_analysis_done(_wl_state.address)
                                _wl_triggered += 1
                        if _wl_triggered:
                            logger.info(f"📋 WATCHLIST: {_wl_triggered} token(s) triggered → will process next cycle")
                    # Lifecycle cleanup (remove dead/old tokens)
                    watchlist_manager.run_lifecycle_cleanup()

                # Write stats to shared file for hourly report
                try:
                    _wl_hourly_file = '/tmp/watchlist_hourly.json'
                    _existing_hourly = {}
                    try:
                        with open(_wl_hourly_file, 'r') as _wf:
                            _existing_hourly = json.load(_wf)
                    except Exception:
                        pass
                    _existing_hourly['total'] = _wl_stats['total']
                    _existing_hourly['tiers'] = _wl_stats['tiers']
                    _existing_hourly['triggered_this_hour'] = (
                        _existing_hourly.get('triggered_this_hour', 0) + _wl_triggered
                    )
                    _existing_hourly['last_scan'] = time.time()
                    with open(_wl_hourly_file, 'w') as _wf:
                        json.dump(_existing_hourly, _wf)
                except Exception:
                    pass
            except Exception as _wl_err:
                logger.warning(f"⚠️ Watchlist scan error: {_wl_err}")

            # NOTE: Hourly reports handled by Berlin scheduler running in background (sends at XX:00 only)

            # OPTIMIZED: Wait 3 minutes for high-frequency discovery (20 cycles/hour for 50+ tokens)
            # 🔥 FIX Dec 8, 2025: Send heartbeats during wait to prevent reliability monitor restart
            logger.info("⏱️ Waiting 3 minutes before next discovery...")
            wait_seconds = 180
            heartbeat_interval = 30  # Send heartbeat every 30 seconds
            for _ in range(wait_seconds // heartbeat_interval):
                heartbeat()  # Keep reliability monitor happy
                await asyncio.sleep(heartbeat_interval)

        except Exception as e:
            logger.error(f"❌ CRITICAL ERROR in discovery loop: {e}")
            import traceback
            logger.error(f"📋 Traceback: {traceback.format_exc()}")
            await asyncio.sleep(10)
        except (KeyboardInterrupt, SystemExit):
            # 🔥 FIX Dec 8, 2025: Proper cleanup on shutdown
            logger.info("🛑 Shutdown signal received - cleaning up...")
            break
    
    # 🔥 FIX Dec 8, 2025: Close aiohttp sessions to prevent "Unclosed connector" warnings
    logger.info("🧹 Closing chart analyzer session...")
    try:
        await chart_analyzer.close()
        logger.info("✅ Chart analyzer session closed")
    except Exception as e:
        logger.warning(f"⚠️ Error closing chart analyzer: {e}")

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("🛑 Bot stopped by user")
    except Exception as e:
        logger.error(f"🔥 Fatal error: {e}")
    finally:
        # Cleanup: Stop Flask when bot exits
        if 'flask_process' in globals() and flask_process is not None:
            print("🛑 Stopping Flask web dashboard...")
            try:
                flask_process.terminate()
                flask_process.wait(timeout=5)
                print("✅ Flask stopped cleanly")
            except Exception as cleanup_error:
                print(f"⚠️ Error stopping Flask: {cleanup_error}")
                try:
                    flask_process.kill()
                except:
                    pass

        # Close Flask log file
        if 'flask_log' in globals() and flask_log is not None and not flask_log.closed:
            try:
                flask_log.close()
            except:
                pass