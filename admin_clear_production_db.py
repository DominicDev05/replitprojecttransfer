#!/usr/bin/env python3
"""
ADMIN SCRIPT: Clear production database
Run this on your DEPLOYMENT (not workspace) to clear all data
"""

import os
import sys
from models import app, db
from sqlalchemy import text

def clear_production_database():
    """Clear all data from production database tables"""
    
    print("="*70)
    print("⚠️  PRODUCTION DATABASE CLEANUP")
    print("="*70)
    
    # Verify we're connected
    with app.app_context():
        db_url = str(db.engine.url)
        db_host = db_url.split('@')[1] if '@' in db_url else 'unknown'
        print(f"\n📍 Connected to: {db_host}")
        
        # Confirm before proceeding
        print("\n⚠️  WARNING: This will delete ALL data from production database!")
        print("   This action cannot be undone.\n")
        
        response = input("Type 'DELETE ALL DATA' to confirm: ")
        if response != "DELETE ALL DATA":
            print("\n❌ Cancelled. No data was deleted.")
            return
        
        print("\n🗑️  Deleting data from all tables...")
        
        tables = [
            'exit_signals',
            'signal_history',
            'discovered_tokens',
            'telegram_audit_log',
            'hourly_statistics',
            'token_rejections',
            'processing_stats',
            'rejection_analytics',
            'entry_chart_patterns',
            'exit_chart_patterns',
            'production_logs',
            'token_performance'
        ]
        
        deleted_counts = {}
        for table in tables:
            try:
                # Count rows before deletion
                count_result = db.session.execute(text(f"SELECT COUNT(*) FROM {table}")).fetchone()
                row_count = count_result[0] if count_result else 0
                
                # Delete all rows
                db.session.execute(text(f"TRUNCATE TABLE {table} CASCADE"))
                deleted_counts[table] = row_count
                
                print(f"   ✅ {table}: Deleted {row_count} rows")
            except Exception as e:
                print(f"   ⚠️  {table}: {str(e)}")
        
        # Commit the changes
        db.session.commit()
        
        print("\n" + "="*70)
        print("✅ PRODUCTION DATABASE CLEANUP COMPLETE")
        print("="*70)
        
        total_deleted = sum(deleted_counts.values())
        print(f"\n📊 Total rows deleted: {total_deleted:,}")
        
        print("\n🎯 Database is now clean and ready for fresh data collection!")
        print("   Restart your deployment to ensure all systems pick up the clean state.\n")

if __name__ == "__main__":
    clear_production_database()
