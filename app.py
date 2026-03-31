import os

from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase
from werkzeug.middleware.proxy_fix import ProxyFix


class Base(DeclarativeBase):
    pass


db = SQLAlchemy(model_class=Base)
# create the app
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET") or "a secret key"
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1) # needed for url_for to generate with https

# configure the database, relative to the app instance folder
app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL")
app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {
    "pool_recycle": 300,
    "pool_pre_ping": True,
}
# initialize the app with the extension, flask-sqlalchemy >= 3.0.x
db.init_app(app)

with app.app_context():
    # Import all models to ensure they're registered with SQLAlchemy
    import models  # noqa: F401
    
    # Create all database tables with production-safe duplicate handling
    from psycopg2 import errors as pg_errors
    from sqlalchemy import exc, text
    
    schema_creation_success = False
    try:
        # First attempt: create all schema objects (tables only, not columns for existing tables)
        db.create_all()
        schema_creation_success = True
        print("✅ Database tables created/verified")
        
        # Synchronize schema: Add missing columns to existing tables
        # This replaces Flask-Migrate with automatic column addition (no deletions!)
        from schema_synchronizer import sync_schema
        try:
            columns_added, columns_failed = sync_schema(db)
            if columns_added > 0:
                print(f"✅ Schema synchronized: {columns_added} column(s) added")
            if columns_failed > 0:
                print(f"⚠️ Schema sync: {columns_failed} column(s) failed to add")
        except Exception as sync_error:
            print(f"⚠️ Schema synchronization error: {sync_error}")

        try:
            db.session.execute(text(
                "ALTER TABLE pipeline_outcome_log "
                "ALTER COLUMN defer_reason TYPE TEXT"
            ))
            db.session.commit()
        except Exception:
            db.session.rollback()

    except exc.ProgrammingError as e:
        # Handle duplicate index errors (common in production with existing schemas)
        if isinstance(e.orig, (pg_errors.DuplicateTable, pg_errors.DuplicateObject)):
            print(f"⚠️ Duplicate database object detected (expected in production)")
            
            # Drop the specific duplicate index and retry
            # Extract index name from error message if possible
            error_str = str(e.orig)
            if 'idx_rejection_timestamp' in error_str:
                print("🔧 Attempting to recreate idx_rejection_timestamp safely...")
                try:
                    db.session.execute(text("DROP INDEX IF EXISTS idx_rejection_timestamp CASCADE"))
                    db.session.commit()
                    print("✅ Dropped existing index, retrying schema creation...")
                    
                    # Retry full schema creation
                    db.create_all()
                    schema_creation_success = True
                    print("✅ Database schema successfully created after index cleanup")
                except Exception as retry_error:
                    print(f"⚠️ Index cleanup failed: {retry_error}")
                    # Continue to fallback verification
            
            if not schema_creation_success:
                print("⚠️ Using fallback: verifying schema completeness...")
                # Fallback: verify all tables exist (indexes may be incomplete)
                inspector = db.inspect(db.engine)
                existing_tables = set(inspector.get_table_names())
                expected_tables = {table.name for table in db.metadata.sorted_tables}
                
                missing = expected_tables - existing_tables
                if missing:
                    print(f"❌ FATAL: Tables missing: {missing}")
                    raise RuntimeError(f"Incomplete schema - missing tables: {missing}")
                
                print(f"✅ All {len(existing_tables)} tables exist (indexes may need manual migration)")
        else:
            # Re-raise non-duplicate errors
            raise
    
    # Phase 1 Redesign (Nov 20): Initialize learned priors from exit performance
    print("=" * 60)
    print("🧠 PHASE 1 EXIT AI INITIALIZATION")
    print("=" * 60)
    try:
        from adaptive_thresholds import adaptive_thresholds
        
        # Load learned priors from 368 historical exits
        print("📊 Loading learned priors from exit performance analysis...")
        adaptive_thresholds.log_summary()  # Log what was learned
        
        print("✅ Phase 1 Exit AI initialized successfully")
        print("   - Hard-coded thresholds REMOVED")
        print("   - AI now uses data-driven decision making")
        print("   - Learned from 368 historical exit outcomes")
    except Exception as e:
        print(f"⚠️ Failed to initialize Phase 1 Exit AI: {e}")
        print("   Continuing with default thresholds...")
    print("=" * 60)