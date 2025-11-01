"""
Test script to verify token_performance table gets updated correctly after exit signals.

This script tests the fix for the bug where tokens weren't being saved to token_performance
when production logger failed or raised exceptions.
"""

import logging
from datetime import datetime
from models import app, db, ExitSignal, TokenPerformance
from unified_sender import _update_token_performance

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_token_performance_update():
    """Test that _update_token_performance works correctly"""
    
    with app.app_context():
        # Create a test exit signal
        test_token_address = "TEST_TOKEN_ADDR_12345"
        test_token_name = "Test Token"
        
        # Clean up any existing test data
        ExitSignal.query.filter_by(token_address=test_token_address).delete()
        TokenPerformance.query.filter_by(token_address=test_token_address).delete()
        db.session.commit()
        
        logger.info("🧪 Creating test exit signal...")
        
        # Create a test exit signal
        exit_signal = ExitSignal()
        exit_signal.token_address = test_token_address
        exit_signal.token_name = test_token_name
        exit_signal.token_symbol = "TEST"
        exit_signal.entry_timestamp = datetime.utcnow()
        exit_signal.entry_price = 0.0001
        exit_signal.entry_market_cap = 50000
        exit_signal.entry_liquidity = 20000
        exit_signal.entry_signal_type = "AI"
        exit_signal.entry_conviction_score = 75
        exit_signal.entry_ai_confidence = 60.0
        exit_signal.exit_timestamp = datetime.utcnow()
        exit_signal.exit_price = 0.00015
        exit_signal.exit_market_cap = 75000
        exit_signal.exit_type = "SELL"
        exit_signal.exit_roi_pct = 50.0
        exit_signal.max_roi_pct = 80.0
        exit_signal.hours_held = 0.5
        exit_signal.percent_to_exit = 100.0
        exit_signal.ai_exit_reasoning = "Test exit - loss protection"
        exit_signal.outcome_category = "WIN"
        
        db.session.add(exit_signal)
        db.session.commit()
        logger.info(f"✅ Test exit signal created with ID: {exit_signal.id}")
        
        # Now test the _update_token_performance function
        logger.info("🧪 Testing _update_token_performance...")
        try:
            _update_token_performance(test_token_address)
            logger.info("✅ _update_token_performance completed without errors")
        except Exception as e:
            logger.error(f"❌ _update_token_performance failed: {e}", exc_info=True)
            return False
        
        # Verify the token_performance record was created
        perf_record = TokenPerformance.query.filter_by(token_address=test_token_address).first()
        
        if perf_record:
            logger.info("✅ SUCCESS: TokenPerformance record created!")
            logger.info(f"   Token: {perf_record.token_name}")
            logger.info(f"   Total ROI: {perf_record.total_roi_pct}%")
            logger.info(f"   Max ROI: {perf_record.max_roi_pct}%")
            logger.info(f"   Outcome: {perf_record.outcome_category}")
            logger.info(f"   $10 return: ${perf_record.investment_10_return:.2f}")
            
            # Clean up test data
            ExitSignal.query.filter_by(token_address=test_token_address).delete()
            TokenPerformance.query.filter_by(token_address=test_token_address).delete()
            db.session.commit()
            logger.info("🧹 Test data cleaned up")
            
            return True
        else:
            logger.error("❌ FAILED: TokenPerformance record NOT created!")
            return False

if __name__ == "__main__":
    logger.info("="*80)
    logger.info("🧪 Starting token_performance update test...")
    logger.info("="*80)
    
    success = test_token_performance_update()
    
    logger.info("="*80)
    if success:
        logger.info("✅ TEST PASSED: Bug fix is working correctly!")
    else:
        logger.info("❌ TEST FAILED: Bug fix needs more work")
    logger.info("="*80)
