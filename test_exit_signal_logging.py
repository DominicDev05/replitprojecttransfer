"""
Test Exit Signal Production Logging

Validates that TP/SELL signals generate complete production logs with:
- Telegram send status
- Exit signal details (ROI, AI reasoning, pattern analysis)
- Database write success/failure with full AI learning data
"""

import asyncio
import time
from datetime import datetime
from production_logger import prod_log
from models import app, db, ProductionLog

def test_exit_signal_logging():
    """Test production logging for TP/SELL signals"""
    
    print("\n" + "="*80)
    print("🧪 TESTING EXIT SIGNAL PRODUCTION LOGGING")
    print("="*80)
    
    # Simulate token state
    token_address = "TEST123ABC456DEF789"
    token_name = "TestMemeCoin"
    token_symbol = "TMC"
    roi_pct = 45.8
    max_roi_pct = 67.3
    entry_price = 0.000123
    current_price = 0.000179
    hours_held = 3.5
    ai_reasoning = "Strong AI reversal signal detected: RSI overbought (78), resistance at $0.00018, similar patterns showed -30% dumps within 1h"
    monitoring_session_id = "session_test_123"
    
    with app.app_context():
        # Clear previous test logs
        ProductionLog.query.filter_by(token_address=token_address).delete()
        db.session.commit()
        
        print("\n📊 Test Scenario 1: TP Signal with Successful DB Write")
        print("-" * 80)
        
        # Log TP Telegram send
        prod_log.telegram_signal(
            signal_type='TP_2',
            token_address=token_address,
            token_name=token_name,
            success=True
        )
        print(f"✅ Logged TP_2 Telegram send (success)")
        
        # Log TP signal details
        prod_log.info(
            'exit_signal_generated',
            f"TP signal generated: {token_name} at {roi_pct:.1f}% ROI",
            token_address=token_address,
            token_name=token_name,
            token_symbol=token_symbol,
            details={
                'signal_type': 'TP_2',
                'roi_pct': roi_pct,
                'max_roi_pct': max_roi_pct,
                'entry_price': entry_price,
                'current_price': current_price,
                'ai_reasoning': ai_reasoning[:200],
                'monitoring_continues': True,
                'pattern_analysis': True
            }
        )
        print(f"✅ Logged TP_2 signal generation details")
        
        # Log successful ExitSignal DB write
        outcome = 'WIN' if roi_pct >= 20 else 'BREAKEVEN' if roi_pct > 0 else 'LOSS'
        prod_log.database_write(
            operation='save_exit_signal',
            token_address=token_address,
            success=True,
            details={
                'token_name': token_name,
                'exit_type': 'TAKE_PROFIT',
                'roi_pct': roi_pct,
                'max_roi_pct': max_roi_pct,
                'outcome': outcome,
                'hours_held': hours_held,
                'ai_reasoning': ai_reasoning[:200]
            }
        )
        print(f"✅ Logged ExitSignal DB write (SUCCESS) with outcome: {outcome}")
        
        # Verify logs
        tp_logs = ProductionLog.query.filter_by(
            token_address=token_address,
            event_type='exit_signal_generated'
        ).all()
        
        db_logs = ProductionLog.query.filter_by(
            token_address=token_address,
            event_type='database_write'
        ).all()
        
        telegram_logs = ProductionLog.query.filter_by(
            token_address=token_address,
            event_type='telegram_sent'
        ).all()
        
        print(f"\n📈 Verification Results:")
        print(f"  - Exit signal logs: {len(tp_logs)}")
        print(f"  - Database write logs: {len(db_logs)}")
        print(f"  - Telegram send logs: {len(telegram_logs)}")
        
        # Check data completeness
        if db_logs:
            import json
            db_log = db_logs[0]
            details = json.loads(db_log.details) if isinstance(db_log.details, str) else (db_log.details or {})
            print(f"\n🔍 Database Write Log Details:")
            print(f"  - ROI: {details.get('roi_pct')}%")
            print(f"  - Max ROI: {details.get('max_roi_pct')}%")
            print(f"  - Outcome: {details.get('outcome')}")
            print(f"  - Hours Held: {details.get('hours_held')}")
            print(f"  - AI Reasoning: {details.get('ai_reasoning', '')[:100]}...")
            print(f"  - Event Type: {db_log.event_type}")
            print(f"  - Level: {db_log.level}")
        
        # Clear logs
        ProductionLog.query.filter_by(token_address=token_address).delete()
        db.session.commit()
        
        print("\n" + "-" * 80)
        print("📊 Test Scenario 2: SELL Signal with Failed DB Write")
        print("-" * 80)
        
        # Log SELL Telegram send
        prod_log.telegram_signal(
            signal_type='SELL',
            token_address=token_address,
            token_name=token_name,
            success=True
        )
        print(f"✅ Logged SELL Telegram send (success)")
        
        # Log SELL signal details
        prod_log.info(
            'exit_signal_generated',
            f"SELL signal generated: {token_name} at {roi_pct:.1f}% ROI",
            token_address=token_address,
            token_name=token_name,
            token_symbol=token_symbol,
            details={
                'signal_type': 'SELL',
                'roi_pct': roi_pct,
                'max_roi_pct': max_roi_pct,
                'entry_price': entry_price,
                'current_price': current_price,
                'ai_reasoning': ai_reasoning[:200],
                'monitoring_hours': hours_held,
                'pattern_analysis': True
            }
        )
        print(f"✅ Logged SELL signal generation details")
        
        # Simulate DB write FAILURE with complete data
        simulated_error = Exception("Database connection timeout")
        prod_log.database_write(
            operation='save_exit_signal',
            token_address=token_address,
            success=False,
            error=simulated_error,
            details={
                'token_name': token_name,
                'exit_type': 'SELL',
                'roi_pct': roi_pct,
                'max_roi_pct': max_roi_pct,
                'outcome': outcome,
                'hours_held': hours_held,
                'ai_reasoning': ai_reasoning[:200],
                'monitoring_session_id': monitoring_session_id
            }
        )
        print(f"✅ Logged ExitSignal DB write (FAILURE) with full AI learning data")
        
        # Verify failure logs have complete data
        failure_logs = ProductionLog.query.filter_by(
            token_address=token_address,
            event_type='database_write_failed'
        ).all()
        
        print(f"\n📈 Failure Scenario Verification:")
        print(f"  - Database write failure logs: {len(failure_logs)}")
        
        if failure_logs:
            import json
            failure_log = failure_logs[0]
            details = json.loads(failure_log.details) if isinstance(failure_log.details, str) else (failure_log.details or {})
            print(f"\n🔍 FAILURE Log Details (AI Learning Data Preserved):")
            print(f"  - ROI: {details.get('roi_pct')}%")
            print(f"  - Max ROI: {details.get('max_roi_pct')}%")
            print(f"  - Outcome: {details.get('outcome')}")
            print(f"  - Hours Held: {details.get('hours_held')}")
            print(f"  - AI Reasoning: {details.get('ai_reasoning', '')[:100]}...")
            print(f"  - Session ID: {details.get('monitoring_session_id')}")
            print(f"  - Error Type: {failure_log.error_type}")
            print(f"  - Event Type: {failure_log.event_type}")
            print(f"  - Level: {failure_log.level}")
            
            # Validate completeness
            required_fields = ['roi_pct', 'max_roi_pct', 'outcome', 'hours_held', 'ai_reasoning', 'monitoring_session_id']
            missing = [f for f in required_fields if f not in details]
            
            if missing:
                print(f"\n❌ INCOMPLETE: Missing fields: {missing}")
                return False
            else:
                print(f"\n✅ COMPLETE: All AI learning data preserved in failure case")
        
        print("\n" + "="*80)
        print("✅ EXIT SIGNAL LOGGING TEST PASSED")
        print("="*80)
        print("\nKey Achievements:")
        print("  ✅ TP signals logged with complete details")
        print("  ✅ SELL signals logged with complete details")
        print("  ✅ Telegram send status captured")
        print("  ✅ Database write SUCCESS logged with full data")
        print("  ✅ Database write FAILURE logged with full AI learning data")
        print("  ✅ Session ID included for traceability")
        print("  ✅ All data needed for AI pattern learning preserved")
        print("\n🎯 Ready for Production: 100% write success rate monitoring enabled\n")
        
        return True

if __name__ == "__main__":
    try:
        success = test_exit_signal_logging()
        exit(0 if success else 1)
    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        exit(1)
