"""
Production Database Initializer
Creates all required tables in production database if they don't exist.
Safe to run multiple times - only creates missing tables.
"""
import os
import logging
from models import db, app, HourlyStatistics, TelegramAuditLog, ExitSignal, SignalHistory, DiscoveredToken, TokenRejection, TokenProcessingStats, RejectionAnalytics

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def init_production_database():
    """
    Initialize production database with all required tables.
    Safe to run on every startup - creates tables only if they don't exist.
    """
    try:
        with app.app_context():
            logger.info("=" * 80)
            logger.info("🔧 INITIALIZING PRODUCTION DATABASE")
            logger.info("=" * 80)
            
            # Check current database URL
            db_url = os.environ.get("DATABASE_URL", "not_set")
            is_production = "prod" in db_url.lower() or "production" in db_url.lower()
            
            logger.info(f"📊 Database: {'PRODUCTION' if is_production else 'DEVELOPMENT'}")
            logger.info(f"🔗 Connection: {db_url[:50]}...")
            
            # Create all tables (only creates missing ones)
            logger.info("🏗️ Creating tables if they don't exist...")
            db.create_all()
            
            # Verify critical tables exist
            from sqlalchemy import inspect
            inspector = inspect(db.engine)
            existing_tables = inspector.get_table_names()
            
            required_tables = [
                'hourly_statistics',
                'telegram_audit_log',
                'exit_signals',
                'signal_history',
                'discovered_tokens',
                'token_rejections',
                'processing_stats',
                'rejection_analytics'
            ]
            
            logger.info("✅ VERIFICATION:")
            all_present = True
            for table in required_tables:
                exists = table in existing_tables
                status = "✅" if exists else "❌ MISSING"
                logger.info(f"   {status} {table}")
                if not exists:
                    all_present = False
            
            if all_present:
                logger.info("=" * 80)
                logger.info("🎉 ALL TABLES PRESENT - DATABASE READY")
                logger.info("=" * 80)
                
                # Initialize hourly_statistics with first row if empty
                with db.session.begin():
                    count = db.session.query(HourlyStatistics).count()
                    if count == 0:
                        logger.info("📊 Initializing hourly_statistics with first row...")
                        first_row = HourlyStatistics()
                        db.session.add(first_row)
                        logger.info("✅ First row created")
                    else:
                        logger.info(f"📊 hourly_statistics already has {count} row(s)")
                
                return True
            else:
                logger.error("❌ SOME TABLES MISSING - CHECK DATABASE PERMISSIONS")
                return False
                
    except Exception as e:
        logger.error(f"❌ DATABASE INITIALIZATION FAILED: {e}", exc_info=True)
        return False

if __name__ == "__main__":
    success = init_production_database()
    if success:
        logger.info("✅ Database initialization completed successfully")
        exit(0)
    else:
        logger.error("❌ Database initialization failed")
        exit(1)
