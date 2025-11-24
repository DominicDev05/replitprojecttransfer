#!/usr/bin/env python3
"""
Database migration: Add Exit AI learning columns to multiple tables
Critical fix to enable Exit AI learning and passive tracking
"""

import logging
from models import app, db

logger = logging.getLogger(__name__)

def run_migration():
    """Add missing columns for Exit AI learning system"""
    with app.app_context():
        logger.info("🔧 Running migration: Add Exit AI learning columns...")
        
        from sqlalchemy import inspect
        inspector = inspect(db.engine)
        
        # Migration 1: exit_signals table
        logger.info("1️⃣ Checking exit_signals table...")
        exit_cols = [col['name'] for col in inspector.get_columns('exit_signals')]
        
        with db.engine.connect() as conn:
            if 'peak_mc_after_exit' not in exit_cols:
                logger.info("  Adding peak_mc_after_exit column...")
                conn.execute(db.text("""
                    ALTER TABLE exit_signals 
                    ADD COLUMN peak_mc_after_exit DOUBLE PRECISION
                """))
                conn.commit()
                logger.info("  ✅ peak_mc_after_exit added")
            else:
                logger.info("  ✅ peak_mc_after_exit already exists")
            
            if 'peak_roi_after_exit' not in exit_cols:
                logger.info("  Adding peak_roi_after_exit column...")
                conn.execute(db.text("""
                    ALTER TABLE exit_signals 
                    ADD COLUMN peak_roi_after_exit DOUBLE PRECISION
                """))
                conn.commit()
                logger.info("  ✅ peak_roi_after_exit added")
            else:
                logger.info("  ✅ peak_roi_after_exit already exists")
        
        # Migration 2: entry_chart_patterns table
        logger.info("2️⃣ Checking entry_chart_patterns table...")
        entry_pattern_cols = [col['name'] for col in inspector.get_columns('entry_chart_patterns')]
        
        with db.engine.connect() as conn:
            if 'token_name' not in entry_pattern_cols:
                logger.info("  Adding token_name column...")
                conn.execute(db.text("""
                    ALTER TABLE entry_chart_patterns 
                    ADD COLUMN token_name VARCHAR(200)
                """))
                conn.commit()
                logger.info("  ✅ token_name added")
            else:
                logger.info("  ✅ token_name already exists")
        
        # Migration 3: exit_chart_patterns table
        logger.info("3️⃣ Checking exit_chart_patterns table...")
        exit_pattern_cols = [col['name'] for col in inspector.get_columns('exit_chart_patterns')]
        
        with db.engine.connect() as conn:
            if 'token_name' not in exit_pattern_cols:
                logger.info("  Adding token_name column...")
                conn.execute(db.text("""
                    ALTER TABLE exit_chart_patterns 
                    ADD COLUMN token_name VARCHAR(200)
                """))
                conn.commit()
                logger.info("  ✅ token_name added")
            else:
                logger.info("  ✅ token_name already exists")
        
        # Migration 4: passive_learning_states table
        logger.info("4️⃣ Checking passive_learning_states table...")
        passive_cols = [col['name'] for col in inspector.get_columns('passive_learning_states')]
        
        with db.engine.connect() as conn:
            if 'token_name' not in passive_cols:
                logger.info("  Adding token_name column...")
                conn.execute(db.text("""
                    ALTER TABLE passive_learning_states 
                    ADD COLUMN token_name VARCHAR(200)
                """))
                conn.commit()
                logger.info("  ✅ token_name added")
            else:
                logger.info("  ✅ token_name already exists")
        
        logger.info("✅ Migration completed successfully!")
        logger.info("📊 Updated schema:")
        logger.info("  exit_signals:")
        logger.info("    - peak_mc_after_exit: DOUBLE PRECISION")
        logger.info("    - peak_roi_after_exit: DOUBLE PRECISION")
        logger.info("  entry_chart_patterns:")
        logger.info("    - token_name: VARCHAR(200)")
        logger.info("  exit_chart_patterns:")
        logger.info("    - token_name: VARCHAR(200)")
        logger.info("  passive_learning_states:")
        logger.info("    - token_name: VARCHAR(200)")
        logger.info("This enables Exit AI learning and 7-day post-exit tracking!")

if __name__ == "__main__":
    run_migration()
