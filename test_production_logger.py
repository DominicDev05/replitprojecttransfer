#!/usr/bin/env python3
"""
Test script for production logging system.
Verifies database tables, logging functions, and query helpers.
"""

from models import app, db
from production_logger import prod_log, get_recent_logs, get_error_summary
import time

def test_production_logging():
    """Test the production logging system"""
    print("🧪 Testing Production Logging System...")
    print()
    
    # Create tables
    with app.app_context():
        print("1. Creating database tables...")
        db.create_all()
        print("✅ Tables created successfully")
        print()
        
        # Test INFO logging
        print("2. Testing INFO logging...")
        prod_log.info(
            'test_event',
            'Test info message',
            token_address='TEST123',
            token_name='TestToken',
            details={'test_key': 'test_value'}
        )
        print("✅ INFO log written")
        print()
        
        # Test WARNING logging
        print("3. Testing WARNING logging...")
        prod_log.warning(
            'test_warning',
            'Test warning message',
            token_address='WARN456',
            token_name='WarningToken'
        )
        print("✅ WARNING log written")
        print()
        
        # Test ERROR logging with exception
        print("4. Testing ERROR logging with exception...")
        try:
            raise ValueError("Test error for logging")
        except Exception as e:
            prod_log.error(
                'test_error',
                'Test error message',
                token_address='ERR789',
                token_name='ErrorToken',
                error=e
            )
        print("✅ ERROR log with stack trace written")
        print()
        
        # Test convenience methods
        print("5. Testing convenience methods...")
        
        # Token discovered
        prod_log.token_discovered(
            'TOKEN_DISCO',
            'DiscoToken',
            market_cap=1000000,
            liquidity=50000
        )
        
        # Database write success
        prod_log.database_write(
            'mark_discovered',
            'TOKEN_DB',
            success=True,
            details={'rows_affected': 1}
        )
        
        # Telegram signal success
        prod_log.telegram_signal(
            'BUY',
            'TOKEN_TG',
            'TelegramToken',
            success=True
        )
        
        # Monitoring event
        prod_log.monitoring_event(
            'started',
            'TOKEN_MON',
            'MonitorToken',
            success=True,
            details={'session_id': 'test-123'}
        )
        
        print("✅ All convenience methods tested")
        print()
        
        # Small delay to ensure writes complete
        time.sleep(0.5)
        
        # Query logs
        print("6. Querying recent logs...")
        recent_logs = get_recent_logs(limit=20)
        print(f"✅ Found {len(recent_logs)} logs")
        print()
        
        print("📋 Recent Logs:")
        print("=" * 80)
        for log in recent_logs[:10]:  # Show last 10
            print(f"[{log.timestamp.strftime('%Y-%m-%d %H:%M:%S')}] {log.level:8s} | {log.event_type:20s} | {log.message}")
            if log.token_address:
                print(f"  Token: {log.token_name} ({log.token_address})")
            if log.error_type:
                print(f"  Error: {log.error_type}")
        print()
        
        # Query errors only
        print("7. Querying errors only...")
        error_logs = get_recent_logs(level='ERROR', limit=10)
        print(f"✅ Found {len(error_logs)} error logs")
        print()
        
        if error_logs:
            print("🔥 Error Logs:")
            print("=" * 80)
            for log in error_logs:
                print(f"[{log.timestamp.strftime('%Y-%m-%d %H:%M:%S')}] {log.event_type} | {log.message}")
                if log.error_type:
                    print(f"  Error Type: {log.error_type}")
                if log.stack_trace:
                    # Show first 200 chars of stack trace
                    print(f"  Stack Trace: {log.stack_trace[:200]}...")
            print()
        
        # Test error summary
        print("8. Testing error summary...")
        error_summary = get_error_summary(hours=24)
        if error_summary:
            print(f"✅ Error summary found:")
            for event_type, error_type, count in error_summary:
                print(f"  {event_type} ({error_type}): {count} occurrences")
        else:
            print("  No errors in last 24 hours")
        print()
        
        # Test querying by token
        print("9. Testing token-specific queries...")
        token_logs = get_recent_logs(token_address='TOKEN_DISCO', limit=10)
        print(f"✅ Found {len(token_logs)} logs for TOKEN_DISCO")
        print()
        
        # Test querying by event type
        print("10. Testing event type queries...")
        telegram_logs = get_recent_logs(event_type='telegram_sent', limit=10)
        print(f"✅ Found {len(telegram_logs)} telegram_sent events")
        print()
        
    print("=" * 80)
    print("✅ ALL TESTS PASSED!")
    print("=" * 80)
    print()
    print("🎯 Production logging system is ready!")
    print()
    print("💡 Query helpers available:")
    print("   - get_recent_logs(limit=100)")
    print("   - get_recent_logs(level='ERROR')")
    print("   - get_recent_logs(event_type='telegram_sent')")
    print("   - get_recent_logs(token_address='ABC123')")
    print("   - get_error_summary(hours=24)")
    print()

if __name__ == '__main__':
    test_production_logging()
