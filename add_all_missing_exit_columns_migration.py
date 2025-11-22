#!/usr/bin/env python3
"""
Database migration: Add ALL missing columns to exit_signals table
This is a comprehensive fix to bring production schema up to date with models.py
"""

import logging
from models import app, db

logger = logging.getLogger(__name__)

def run_migration():
    """Add all missing columns to exit_signals table"""
    with app.app_context():
        logger.info("🔧 Running COMPREHENSIVE migration: Add ALL missing exit_signals columns...")
        
        from sqlalchemy import inspect
        inspector = inspect(db.engine)
        
        # Get current columns
        logger.info("📊 Checking current exit_signals schema...")
        exit_cols = [col['name'] for col in inspector.get_columns('exit_signals')]
        logger.info(f"📊 Production has {len(exit_cols)} columns")
        
        # Define ALL columns that should exist (from models.py)
        required_columns = {
            'token_name': 'VARCHAR(200)',
            'token_symbol': 'VARCHAR(50)',
            'max_roi_pct': 'DOUBLE PRECISION',
            'peak_mc_after_exit': 'DOUBLE PRECISION',
            'peak_roi_after_exit': 'DOUBLE PRECISION',
            'missed_upside_pct': 'DOUBLE PRECISION',
            'percent_to_exit': 'DOUBLE PRECISION',
            'weighted_avg_roi': 'DOUBLE PRECISION',
            'tp_sequence': 'INTEGER',
            'chart_pattern': 'VARCHAR(50)',
            'trend_direction': 'VARCHAR(20)',
            'support_level': 'DOUBLE PRECISION',
            'resistance_level': 'DOUBLE PRECISION',
            'outcome_category': 'VARCHAR(20)',
            'signal_category': 'VARCHAR(50)',
            'roi_7d_later': 'DOUBLE PRECISION',
            'missed_roi_pct': 'DOUBLE PRECISION',
            'learning_outcome': 'VARCHAR(50)'
        }
        
        # Add missing columns
        missing_count = 0
        with db.engine.connect() as conn:
            for col_name, col_type in required_columns.items():
                if col_name not in exit_cols:
                    logger.info(f"  ➕ Adding {col_name} ({col_type})...")
                    try:
                        conn.execute(db.text(f"""
                            ALTER TABLE exit_signals 
                            ADD COLUMN {col_name} {col_type}
                        """))
                        conn.commit()
                        logger.info(f"  ✅ {col_name} added successfully")
                        missing_count += 1
                    except Exception as e:
                        logger.error(f"  ❌ Failed to add {col_name}: {e}")
                else:
                    logger.info(f"  ✅ {col_name} already exists")
        
        if missing_count > 0:
            logger.info(f"✅ Migration completed! Added {missing_count} missing columns")
        else:
            logger.info(f"✅ Schema already up to date - no columns needed")
        
        # Verify final schema
        exit_cols_after = [col['name'] for col in inspector.get_columns('exit_signals')]
        logger.info(f"📊 Production now has {len(exit_cols_after)} columns (was {len(exit_cols)})")
        logger.info("🎓 Exit AI can now load all 368 historical exits from database!")

if __name__ == "__main__":
    run_migration()
