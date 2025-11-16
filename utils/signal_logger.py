"""
3-Layer Signal Logging System
Ensures ALL signals sent to Telegram are logged to:
1. Console (real-time debug)
2. File (persistent forensic audit)
3. Database (queryable analytics)

If any layer fails, the others still keep the record.
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional

log_dir = Path("logs")
log_dir.mkdir(parents=True, exist_ok=True)
signal_log_path = log_dir / "signals.log"

signal_logger = logging.getLogger("signal_logger")
signal_logger.setLevel(logging.INFO)
signal_logger.propagate = False

file_handler = logging.FileHandler(signal_log_path, mode="a", encoding="utf-8")
file_handler.setFormatter(logging.Formatter("%(message)s"))
signal_logger.addHandler(file_handler)

console_handler = logging.StreamHandler()
console_handler.setFormatter(logging.Formatter("%(message)s"))
signal_logger.addHandler(console_handler)


def log_signal(
    address: str, 
    signal_type: str, 
    session_id: str, 
    payload: Dict[str, Any],
    token_name: Optional[str] = None,
    token_symbol: Optional[str] = None
):
    """
    Record a signal event to file + console (atomic and always safe).
    This runs independently of database writes - if DB fails, we still have the log.
    
    Args:
        address: Token contract address
        signal_type: BUY, LEARNING, TP_1, TP_2, TP_3, TP_4, SELL
        session_id: Monitoring session UUID
        payload: Additional signal data (roi, price, mc, reason, etc.)
        token_name: Optional token name
        token_symbol: Optional token symbol
    """
    record = {
        "timestamp": datetime.utcnow().isoformat(),
        "token_address": address,
        "token_name": token_name,
        "token_symbol": token_symbol,
        "signal_type": signal_type,
        "monitoring_session_id": session_id,
        "payload": payload,
    }
    
    try:
        signal_logger.info(json.dumps(record, ensure_ascii=False))
    except Exception as e:
        logging.error(f"❌ CRITICAL: Failed to write to signal log: {e}")


def log_telegram_send(
    address: str,
    signal_type: str,
    success: bool,
    message_text: str,
    error: Optional[str] = None,
    telegram_response: Optional[dict] = None,
    conviction: Optional[int] = None
):
    """
    Log Telegram send attempt (success or failure) to ALL 3 layers independently.
    This captures the actual Telegram API interaction.
    
    Args:
        address: Token contract address
        signal_type: Type of signal being sent (BUY_SIGNAL, LEARNING_SIGNAL, TP_1, etc.)
        success: Whether Telegram send succeeded
        message_text: Full message text sent to Telegram
        error: Error message if failed
        telegram_response: Raw Telegram API response
        conviction: Conviction score (0-15) for BUY/LEARNING signals
    """
    record = {
        "timestamp": datetime.utcnow().isoformat(),
        "event": "TELEGRAM_SEND",
        "token_address": address,
        "signal_type": signal_type,
        "success": success,
        "message_preview": message_text[:200] if message_text else None,
        "error": error,
        "telegram_response": telegram_response
    }
    
    # Layer 1 & 2: Console + File
    try:
        signal_logger.info(json.dumps(record, ensure_ascii=False))
    except Exception as e:
        logging.error(f"❌ CRITICAL: Failed to log Telegram send to file: {e}")
    
    # Layer 3: Database (independent write, survives even if business transaction fails)
    try:
        from models import app, db, TelegramAuditLog
        import os
        
        with app.app_context():
            # Extract token info from message if possible
            token_name = None
            token_symbol = None
            if "🪙" in message_text:
                try:
                    token_line = message_text.split("🪙")[1].split("\n")[0].strip()
                    parts = token_line.split("($")
                    if len(parts) == 2:
                        token_name = parts[0].strip()
                        token_symbol = parts[1].rstrip(")")
                except:
                    pass
            
            # Extract signal category (BUY, LEARNING, TP, SELL) from signal_type
            # signal_type format: "BUY_SIGNAL", "LEARNING_SIGNAL", "TP_1", "SELL_SIGNAL"
            if "_" in signal_type:
                signal_category = signal_type.split("_")[0]  # BUY, LEARNING, TP, SELL
            else:
                signal_category = signal_type
            
            audit_log = TelegramAuditLog(
                message_type=signal_type,
                channel_id=os.environ.get("TELEGRAM_CHANNEL_ID", "UNKNOWN"),
                message_text=message_text,
                message_length=len(message_text) if message_text else 0,
                token_address=address if address != "UNKNOWN" else None,
                token_name=token_name,
                token_symbol=token_symbol,
                signal_type=signal_category,  # NEW: Save signal category to dedicated column
                conviction=conviction,  # NEW: Save conviction score
                status_code=200 if success else 500,
                success=success,
                error_message=error,
                telegram_response=json.dumps(telegram_response) if telegram_response else None
            )
            
            db.session.add(audit_log)
            db.session.commit()
            
    except Exception as db_error:
        # Database write failure is NOT fatal - file logging still succeeded
        # CRITICAL: Must rollback to prevent PendingRollbackError on next DB operation
        try:
            from models import app, db
            with app.app_context():
                db.session.rollback()
        except Exception as rollback_error:
            logging.error(f"⚠️ Failed to rollback session after DB write failure: {rollback_error}")
        logging.error(f"⚠️ Failed to write Telegram send to database (file log still captured): {db_error}")


def log_database_operation(
    address: str,
    signal_type: str,
    operation: str,
    success: bool,
    error: Optional[str] = None,
    verification_passed: bool = None
):
    """
    Log database write operations for signals.
    Helps track database write failures.
    
    Args:
        address: Token contract address
        signal_type: Type of signal
        operation: DB operation (INSERT, VERIFY, COMMIT, etc.)
        success: Whether operation succeeded
        error: Error message if failed
        verification_passed: Whether post-write verification passed
    """
    record = {
        "timestamp": datetime.utcnow().isoformat(),
        "event": "DATABASE_OPERATION",
        "token_address": address,
        "signal_type": signal_type,
        "operation": operation,
        "success": success,
        "verification_passed": verification_passed,
        "error": error
    }
    
    try:
        signal_logger.info(json.dumps(record, ensure_ascii=False))
    except Exception as e:
        logging.error(f"❌ CRITICAL: Failed to log DB operation: {e}")
