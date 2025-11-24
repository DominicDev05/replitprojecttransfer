"""
Migration script to add missing created_at column to signal_history table.
Run this BEFORE restarting the bot with new code.
"""
import os
import psycopg2
from datetime import datetime

def migrate_database():
    """Add created_at column to signal_history table if it doesn't exist"""
    
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        print("❌ ERROR: DATABASE_URL not set!")
        return False
    
    try:
        # Connect to database
        conn = psycopg2.connect(database_url)
        cursor = conn.cursor()
        
        print("✅ Connected to production database")
        
        # Check if column already exists
        cursor.execute("""
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_name='signal_history' AND column_name='created_at';
        """)
        
        if cursor.fetchone():
            print("✅ Column 'created_at' already exists in signal_history - skipping")
        else:
            # Add the column with default value
            print("🔨 Adding 'created_at' column to signal_history table...")
            cursor.execute("""
                ALTER TABLE signal_history 
                ADD COLUMN created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW() NOT NULL;
            """)
            
            # Backfill existing rows to use signal_timestamp as created_at
            cursor.execute("""
                UPDATE signal_history 
                SET created_at = signal_timestamp 
                WHERE created_at IS NULL;
            """)
            
            conn.commit()
            print("✅ Column added and backfilled successfully!")
        
        # Create monitoring_sessions table if it doesn't exist
        # (This should be created by db.create_all(), but let's be safe)
        cursor.execute("""
            SELECT table_name 
            FROM information_schema.tables 
            WHERE table_name='monitoring_sessions';
        """)
        
        if cursor.fetchone():
            print("✅ Table 'monitoring_sessions' already exists")
        else:
            print("⚠️ Table 'monitoring_sessions' doesn't exist - will be created by db.create_all()")
        
        cursor.close()
        conn.close()
        
        print("\n🎉 Migration completed successfully!")
        print("✅ You can now restart the bot safely")
        return True
        
    except Exception as e:
        print(f"❌ Migration failed: {e}")
        import traceback
        print(traceback.format_exc())
        return False

if __name__ == "__main__":
    print("=" * 60)
    print("DATABASE MIGRATION: Add created_at column to signal_history")
    print("=" * 60)
    print()
    
    success = migrate_database()
    
    if not success:
        print("\n❌ Migration failed - DO NOT restart bot yet!")
        exit(1)
    else:
        print("\n✅ Migration successful - safe to restart bot")
        exit(0)
