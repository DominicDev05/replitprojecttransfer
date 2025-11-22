#!/usr/bin/env python3
"""
Database migration: Add Exit AI learning columns to multiple tables
Critical fix to enable Exit AI learning and passive tracking
"""

from models import app, db

def run_migration():
    """Add missing columns for Exit AI learning system"""
    with app.app_context():
        print("🔧 Running migration: Add Exit AI learning columns...")
        
        from sqlalchemy import inspect
        inspector = inspect(db.engine)
        
        # Migration 1: exit_signals table
        print("\n1️⃣ Checking exit_signals table...")
        exit_cols = [col['name'] for col in inspector.get_columns('exit_signals')]
        
        with db.engine.connect() as conn:
            if 'peak_mc_after_exit' not in exit_cols:
                print("  Adding peak_mc_after_exit column...")
                conn.execute(db.text("""
                    ALTER TABLE exit_signals 
                    ADD COLUMN peak_mc_after_exit DOUBLE PRECISION
                """))
                conn.commit()
                print("  ✅ peak_mc_after_exit added")
            else:
                print("  ✅ peak_mc_after_exit already exists")
            
            if 'peak_roi_after_exit' not in exit_cols:
                print("  Adding peak_roi_after_exit column...")
                conn.execute(db.text("""
                    ALTER TABLE exit_signals 
                    ADD COLUMN peak_roi_after_exit DOUBLE PRECISION
                """))
                conn.commit()
                print("  ✅ peak_roi_after_exit added")
            else:
                print("  ✅ peak_roi_after_exit already exists")
        
        # Migration 2: entry_chart_patterns table
        print("\n2️⃣ Checking entry_chart_patterns table...")
        entry_pattern_cols = [col['name'] for col in inspector.get_columns('entry_chart_patterns')]
        
        with db.engine.connect() as conn:
            if 'token_name' not in entry_pattern_cols:
                print("  Adding token_name column...")
                conn.execute(db.text("""
                    ALTER TABLE entry_chart_patterns 
                    ADD COLUMN token_name VARCHAR(200)
                """))
                conn.commit()
                print("  ✅ token_name added")
            else:
                print("  ✅ token_name already exists")
        
        # Migration 3: exit_chart_patterns table
        print("\n3️⃣ Checking exit_chart_patterns table...")
        exit_pattern_cols = [col['name'] for col in inspector.get_columns('exit_chart_patterns')]
        
        with db.engine.connect() as conn:
            if 'token_name' not in exit_pattern_cols:
                print("  Adding token_name column...")
                conn.execute(db.text("""
                    ALTER TABLE exit_chart_patterns 
                    ADD COLUMN token_name VARCHAR(200)
                """))
                conn.commit()
                print("  ✅ token_name added")
            else:
                print("  ✅ token_name already exists")
        
        # Migration 4: passive_learning_states table
        print("\n4️⃣ Checking passive_learning_states table...")
        passive_cols = [col['name'] for col in inspector.get_columns('passive_learning_states')]
        
        with db.engine.connect() as conn:
            if 'token_name' not in passive_cols:
                print("  Adding token_name column...")
                conn.execute(db.text("""
                    ALTER TABLE passive_learning_states 
                    ADD COLUMN token_name VARCHAR(200)
                """))
                conn.commit()
                print("  ✅ token_name added")
            else:
                print("  ✅ token_name already exists")
        
        print("\n✅ Migration completed successfully!")
        print("\n📊 Updated schema:")
        print("  exit_signals:")
        print("    - peak_mc_after_exit: DOUBLE PRECISION")
        print("    - peak_roi_after_exit: DOUBLE PRECISION")
        print("  entry_chart_patterns:")
        print("    - token_name: VARCHAR(200)")
        print("  exit_chart_patterns:")
        print("    - token_name: VARCHAR(200)")
        print("  passive_learning_states:")
        print("    - token_name: VARCHAR(200)")
        print("\nThis enables Exit AI learning and 7-day post-exit tracking!")

if __name__ == "__main__":
    run_migration()
