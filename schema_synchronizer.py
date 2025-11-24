"""
Schema Synchronizer - Automatic Column Addition Without Destructive Migrations

This module safely synchronizes database schema with SQLAlchemy models by:
1. Detecting missing columns (present in models.py but not in database)
2. Adding them using ALTER TABLE ... ADD COLUMN IF NOT EXISTS
3. NEVER dropping or modifying existing columns

Philosophy: "Add new schema elements automatically, never delete existing data"
"""

import logging
from sqlalchemy import inspect, text, Column
from sqlalchemy.schema import CreateColumn
from typing import Set, Dict, List, Tuple

logger = logging.getLogger(__name__)


class SchemaSynchronizer:
    """Safely adds missing columns to existing database tables"""
    
    def __init__(self, db):
        """
        Initialize synchronizer with SQLAlchemy database instance
        
        Args:
            db: Flask-SQLAlchemy database instance
        """
        self.db = db
        self.engine = db.engine
        
    def get_missing_columns(self) -> Dict[str, List[Column]]:
        """
        Compare SQLAlchemy metadata with actual database schema
        
        Returns:
            Dict mapping table names to lists of missing Column objects
        """
        inspector = inspect(self.engine)
        missing_columns = {}
        
        for table in self.db.metadata.sorted_tables:
            table_name = table.name
            
            # Get actual columns from database
            try:
                db_columns = {col['name'] for col in inspector.get_columns(table_name)}
            except Exception as e:
                logger.warning(f"Could not inspect table {table_name}: {e}")
                continue
            
            # Get expected columns from SQLAlchemy metadata
            model_columns = {col.name for col in table.columns}
            
            # Find columns that exist in model but not in database
            missing = model_columns - db_columns
            
            if missing:
                missing_column_objs = [
                    col for col in table.columns 
                    if col.name in missing
                ]
                missing_columns[table_name] = missing_column_objs
                
        return missing_columns
    
    def add_column_safe(self, table_name: str, column: Column) -> bool:
        """
        Add a single column to a table using ALTER TABLE ADD COLUMN IF NOT EXISTS
        
        Args:
            table_name: Name of the table
            column: SQLAlchemy Column object to add
            
        Returns:
            True if column was added, False if already exists or error
        """
        try:
            # Generate the full column definition using SQLAlchemy's CreateColumn
            # This produces: column_name TYPE [constraints]
            column_def_compiled = CreateColumn(column).compile(dialect=self.engine.dialect)
            column_spec = str(column_def_compiled).replace(f'"{column.name}"', column.name)
            
            # Use raw SQL with IF NOT EXISTS (PostgreSQL 9.6+)
            # Note: IF NOT EXISTS is not standard SQL, but PostgreSQL supports it
            add_column_sql = text(f"""
                DO $$ 
                BEGIN
                    IF NOT EXISTS (
                        SELECT 1 FROM information_schema.columns 
                        WHERE table_name = :table_name 
                        AND column_name = :column_name
                    ) THEN
                        ALTER TABLE {table_name} ADD COLUMN {column_spec};
                    END IF;
                END $$;
            """)
            
            with self.engine.connect() as conn:
                conn.execute(add_column_sql, {
                    'table_name': table_name,
                    'column_name': column.name
                })
                conn.commit()
                
            logger.info(f"✅ Added column {table_name}.{column.name}")
            return True
            
        except Exception as e:
            logger.error(f"❌ CRITICAL: Failed to add column {table_name}.{column.name}: {e}")
            logger.exception(e)  # Log full traceback for debugging
            raise  # Re-raise to surface deployment failures immediately
    
    def sync(self) -> Tuple[int, int]:
        """
        Synchronize database schema with SQLAlchemy models
        
        Adds all missing columns without touching existing ones.
        
        Returns:
            Tuple of (columns_added, columns_failed)
        """
        missing = self.get_missing_columns()
        
        if not missing:
            logger.info("✅ Schema is synchronized - no missing columns detected")
            return (0, 0)
        
        logger.info("=" * 60)
        logger.info("🔄 SCHEMA SYNCHRONIZATION STARTED")
        logger.info("=" * 60)
        
        columns_added = 0
        columns_failed = 0
        
        for table_name, columns in missing.items():
            logger.info(f"📋 Table '{table_name}' missing {len(columns)} column(s):")
            
            for column in columns:
                logger.info(f"   → {column.name} ({column.type})")
                
                if self.add_column_safe(table_name, column):
                    columns_added += 1
                else:
                    columns_failed += 1
        
        logger.info("=" * 60)
        logger.info(f"✅ SCHEMA SYNCHRONIZATION COMPLETE")
        logger.info(f"   - Columns added: {columns_added}")
        logger.info(f"   - Columns failed: {columns_failed}")
        logger.info("=" * 60)
        
        return (columns_added, columns_failed)


def sync_schema(db):
    """
    Convenience function to synchronize schema
    
    Args:
        db: Flask-SQLAlchemy database instance
        
    Returns:
        Tuple of (columns_added, columns_failed)
    """
    synchronizer = SchemaSynchronizer(db)
    return synchronizer.sync()
