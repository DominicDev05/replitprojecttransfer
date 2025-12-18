"""
🔥 BACKFILL SCRIPT: Populate exit_signals.chart_pattern and trend_direction from exit_chart_patterns

Dec 18, 2025 - Fixes the exit learning pipeline by copying chart data from 
exit_chart_patterns table to exit_signals table for historical records.

Run this script ONCE on production to fix existing data:
    python backfill_exit_chart_data.py

The script will:
1. Find all exit_signals with NULL chart_pattern or trend_direction
2. Look up the corresponding exit_chart_patterns record
3. Copy candlestick_pattern -> chart_pattern, trend_direction -> trend_direction
4. Report how many records were updated
"""

import logging
from datetime import datetime

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def run_backfill():
    """Run the backfill to populate chart data in exit_signals from exit_chart_patterns"""
    try:
        from app import app, db
        from models import ExitSignal, ExitChartPatterns
        from sqlalchemy import text
        
        with app.app_context():
            # Count records before
            total_exit_signals = db.session.query(ExitSignal).count()
            null_chart_pattern = db.session.query(ExitSignal).filter(
                ExitSignal.chart_pattern.is_(None)
            ).count()
            null_trend = db.session.query(ExitSignal).filter(
                ExitSignal.trend_direction.is_(None)
            ).count()
            
            logger.info(f"📊 BEFORE BACKFILL:")
            logger.info(f"   Total exit_signals: {total_exit_signals}")
            logger.info(f"   NULL chart_pattern: {null_chart_pattern}")
            logger.info(f"   NULL trend_direction: {null_trend}")
            
            # Strategy 1: Try to link via exit_signal_id (most accurate)
            updated_via_id = 0
            exit_signals_with_null_chart = db.session.query(ExitSignal).filter(
                (ExitSignal.chart_pattern.is_(None)) | (ExitSignal.trend_direction.is_(None))
            ).all()
            
            for es in exit_signals_with_null_chart:
                # Try to find matching exit_chart_pattern by exit_signal_id
                ecp = db.session.query(ExitChartPatterns).filter(
                    ExitChartPatterns.exit_signal_id == es.id
                ).order_by(ExitChartPatterns.exit_timestamp.desc()).first()
                
                if ecp:
                    # Update exit_signal with chart data
                    if es.chart_pattern is None and ecp.candlestick_pattern:
                        es.chart_pattern = ecp.candlestick_pattern
                    if es.trend_direction is None and ecp.trend_direction:
                        es.trend_direction = ecp.trend_direction
                    if es.support_level is None and ecp.support_level:
                        es.support_level = ecp.support_level
                    if es.resistance_level is None and ecp.resistance_level:
                        es.resistance_level = ecp.resistance_level
                    updated_via_id += 1
                    logger.debug(f"✅ Updated {es.token_symbol} (ID:{es.id}) via exit_signal_id link")
            
            db.session.commit()
            logger.info(f"📊 Updated {updated_via_id} records via exit_signal_id link")
            
            # Strategy 2: Fallback - link via token_address for older records
            updated_via_address = 0
            exit_signals_still_null = db.session.query(ExitSignal).filter(
                (ExitSignal.chart_pattern.is_(None)) | (ExitSignal.trend_direction.is_(None))
            ).all()
            
            for es in exit_signals_still_null:
                # Try to find matching exit_chart_pattern by token_address (less accurate but still useful)
                ecp = db.session.query(ExitChartPatterns).filter(
                    ExitChartPatterns.token_address == es.token_address
                ).order_by(ExitChartPatterns.exit_timestamp.desc()).first()
                
                if ecp:
                    # Only update if timestamps are close (within 2 hours)
                    time_diff = abs((es.exit_timestamp - ecp.exit_timestamp).total_seconds()) if es.exit_timestamp and ecp.exit_timestamp else float('inf')
                    
                    if time_diff < 7200:  # 2 hours
                        if es.chart_pattern is None and ecp.candlestick_pattern:
                            es.chart_pattern = ecp.candlestick_pattern
                        if es.trend_direction is None and ecp.trend_direction:
                            es.trend_direction = ecp.trend_direction
                        if es.support_level is None and ecp.support_level:
                            es.support_level = ecp.support_level
                        if es.resistance_level is None and ecp.resistance_level:
                            es.resistance_level = ecp.resistance_level
                        updated_via_address += 1
                        logger.debug(f"✅ Updated {es.token_symbol} (ID:{es.id}) via token_address fallback (time_diff={time_diff:.0f}s)")
            
            db.session.commit()
            logger.info(f"📊 Updated {updated_via_address} records via token_address fallback")
            
            # Count records after
            null_chart_pattern_after = db.session.query(ExitSignal).filter(
                ExitSignal.chart_pattern.is_(None)
            ).count()
            null_trend_after = db.session.query(ExitSignal).filter(
                ExitSignal.trend_direction.is_(None)
            ).count()
            
            logger.info(f"")
            logger.info(f"📊 AFTER BACKFILL:")
            logger.info(f"   NULL chart_pattern: {null_chart_pattern_after} (was {null_chart_pattern})")
            logger.info(f"   NULL trend_direction: {null_trend_after} (was {null_trend})")
            logger.info(f"   Total updated: {updated_via_id + updated_via_address}")
            logger.info(f"")
            
            # Show sample of updated data
            sample = db.session.query(ExitSignal).filter(
                ExitSignal.chart_pattern.isnot(None)
            ).order_by(ExitSignal.id.desc()).limit(5).all()
            
            if sample:
                logger.info(f"📊 Sample of updated records:")
                for s in sample:
                    logger.info(f"   ID:{s.id} {s.token_symbol}: pattern={s.chart_pattern}, trend={s.trend_direction}")
            
            return updated_via_id + updated_via_address
            
    except Exception as e:
        logger.error(f"❌ Backfill failed: {e}")
        import traceback
        traceback.print_exc()
        return 0


def generate_sql_for_production():
    """
    Generate raw SQL that can be run directly on production database.
    Use this if you want to run the SQL manually instead of using Python.
    """
    sql = """
-- BACKFILL: Update exit_signals with chart data from exit_chart_patterns
-- Dec 18, 2025 - Run this SQL on production to fix existing data

-- Strategy 1: Link via exit_signal_id (most accurate)
UPDATE exit_signals es
SET 
    chart_pattern = COALESCE(es.chart_pattern, ecp.candlestick_pattern),
    trend_direction = COALESCE(es.trend_direction, ecp.trend_direction),
    support_level = COALESCE(es.support_level, ecp.support_level),
    resistance_level = COALESCE(es.resistance_level, ecp.resistance_level)
FROM exit_chart_patterns ecp
WHERE ecp.exit_signal_id = es.id
  AND (es.chart_pattern IS NULL OR es.trend_direction IS NULL);

-- Strategy 2: Fallback via token_address for older records without exit_signal_id link
-- Only match if exit timestamps are within 2 hours of each other
UPDATE exit_signals es
SET 
    chart_pattern = COALESCE(es.chart_pattern, ecp.candlestick_pattern),
    trend_direction = COALESCE(es.trend_direction, ecp.trend_direction),
    support_level = COALESCE(es.support_level, ecp.support_level),
    resistance_level = COALESCE(es.resistance_level, ecp.resistance_level)
FROM (
    SELECT DISTINCT ON (token_address) *
    FROM exit_chart_patterns
    ORDER BY token_address, exit_timestamp DESC
) ecp
WHERE ecp.token_address = es.token_address
  AND (es.chart_pattern IS NULL OR es.trend_direction IS NULL)
  AND ABS(EXTRACT(EPOCH FROM (es.exit_timestamp - ecp.exit_timestamp))) < 7200;

-- Verify results
SELECT 
    COUNT(*) as total_exit_signals,
    COUNT(chart_pattern) as with_chart_pattern,
    COUNT(trend_direction) as with_trend_direction
FROM exit_signals;
"""
    print(sql)
    return sql


if __name__ == "__main__":
    logger.info("🔥 Starting Exit Chart Data Backfill...")
    logger.info("=" * 60)
    
    # Run the Python backfill
    updated = run_backfill()
    
    logger.info("=" * 60)
    logger.info(f"✅ Backfill complete! Updated {updated} records.")
    
    # Also print SQL for manual execution on production if needed
    logger.info("")
    logger.info("=" * 60)
    logger.info("📋 If you need to run SQL directly on production, here's the query:")
    logger.info("=" * 60)
    generate_sql_for_production()
