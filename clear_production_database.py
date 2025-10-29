#!/usr/bin/env python3
"""
Clear PRODUCTION database - Use this in the Database pane
Run this SQL in the PRODUCTION database tab
"""

sql_commands = """
-- Clear all data from production database tables
TRUNCATE TABLE exit_signals CASCADE;
TRUNCATE TABLE signal_history CASCADE;
TRUNCATE TABLE discovered_tokens CASCADE;
TRUNCATE TABLE telegram_audit_log CASCADE;
TRUNCATE TABLE hourly_statistics CASCADE;
TRUNCATE TABLE token_rejections CASCADE;
TRUNCATE TABLE processing_stats CASCADE;
TRUNCATE TABLE rejection_analytics CASCADE;
TRUNCATE TABLE entry_chart_patterns CASCADE;
TRUNCATE TABLE exit_chart_patterns CASCADE;
TRUNCATE TABLE production_logs CASCADE;
TRUNCATE TABLE token_performance CASCADE;

-- Verify cleanup
SELECT 
    'exit_signals' as table_name, COUNT(*) as row_count FROM exit_signals
UNION ALL
SELECT 'signal_history', COUNT(*) FROM signal_history
UNION ALL
SELECT 'discovered_tokens', COUNT(*) FROM discovered_tokens
UNION ALL
SELECT 'telegram_audit_log', COUNT(*) FROM telegram_audit_log
UNION ALL
SELECT 'token_performance', COUNT(*) FROM token_performance;
"""

print("=" * 70)
print("PRODUCTION DATABASE CLEANUP SQL")
print("=" * 70)
print("\n1. Open Replit Database pane")
print("2. Switch to 'Production Database' (top-right toggle)")
print("3. Copy and paste the SQL below:\n")
print("=" * 70)
print(sql_commands)
print("=" * 70)
print("\n✅ This will delete all old data from production database")
print("🔄 After cleanup, restart your deployment to pick up new auto-update code\n")
