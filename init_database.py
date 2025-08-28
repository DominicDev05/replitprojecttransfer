#!/usr/bin/env python3
"""
Initialize database tables for rejection tracking system.
"""

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from models import app, db

def init_database():
    """Initialize all database tables"""
    with app.app_context():
        print("Creating database tables...")
        db.create_all()
        print("✅ Database tables created successfully!")
        
        # Print table info
        print("\nCreated tables:")
        print("- token_rejections: Detailed rejection tracking")
        print("- processing_stats: Daily efficiency metrics")  
        print("- rejection_analytics: Pattern analysis")

if __name__ == "__main__":
    init_database()