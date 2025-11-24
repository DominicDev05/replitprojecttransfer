#!/usr/bin/env python3
"""
Database migration: Add session tracking to SignalHistory table
This prevents premature monitoring stops due to stale signal records
"""

from models import app, db

def run_migration():
    """Add monitoring_session_id and monitoring_session_start columns"""
    with app.app_context():
        print("🔧 Running migration: Add session tracking to SignalHistory...")
        
        # Check if columns already exist
        from sqlalchemy import inspect
        inspector = inspect(db.engine)
        columns = [col['name'] for col in inspector.get_columns('signal_history')]
        
        if 'monitoring_session_id' in columns and 'monitoring_session_start' in columns:
            print("✅ Columns already exist - migration skipped")
            return
        
        # Add columns using raw SQL
        with db.engine.connect() as conn:
            if 'monitoring_session_id' not in columns:
                print("  Adding monitoring_session_id column...")
                conn.execute(db.text("""
                    ALTER TABLE signal_history 
                    ADD COLUMN monitoring_session_id VARCHAR(64)
                """))
                conn.commit()
                
                print("  Creating index on monitoring_session_id...")
                conn.execute(db.text("""
                    CREATE INDEX idx_session_id ON signal_history(monitoring_session_id)
                """))
                conn.commit()
            
            if 'monitoring_session_start' not in columns:
                print("  Adding monitoring_session_start column...")
                conn.execute(db.text("""
                    ALTER TABLE signal_history 
                    ADD COLUMN monitoring_session_start TIMESTAMP
                """))
                conn.commit()
        
        print("✅ Migration completed successfully!")
        print("\n📊 Updated SignalHistory schema:")
        print("  - monitoring_session_id: VARCHAR(64) INDEXED")
        print("  - monitoring_session_start: TIMESTAMP")
        print("\nThis enables session-aware monitoring to prevent stale signal checks.")

if __name__ == "__main__":
    run_migration()
