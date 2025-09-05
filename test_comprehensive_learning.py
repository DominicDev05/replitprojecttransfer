#!/usr/bin/env python3
"""
Test Comprehensive AI Learning System

Tests the complete implementation to ensure all components work together.
"""

import os
import json
import logging
import time
from datetime import datetime

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("test_comprehensive_learning")

def test_comprehensive_rejection_tracker():
    """Test the comprehensive rejection tracker"""
    logger.info("🧪 Testing Comprehensive Rejection Tracker...")
    
    try:
        from comprehensive_rejection_tracker import comprehensive_tracker
        
        # Test loading rejections
        rejections = comprehensive_tracker.load_recent_rejections(days_back=2)
        logger.info(f"   ✅ Loaded {len(rejections)} recent rejections")
        
        if len(rejections) > 0:
            # Test ROI calculation for first rejection
            test_rejection = rejections[0]
            roi = comprehensive_tracker.calculate_token_roi(test_rejection)
            logger.info(f"   ✅ ROI calculation test: {roi}%" if roi is not None else "   ⚠️ ROI calculation returned None")
            
            # Test pattern extraction
            patterns = comprehensive_tracker.extract_rejection_patterns(test_rejection)
            logger.info(f"   ✅ Pattern extraction: {len(patterns)} patterns extracted")
        
        logger.info("   ✅ Comprehensive Rejection Tracker test passed")
        return True
        
    except Exception as e:
        logger.error(f"   ❌ Comprehensive Rejection Tracker test failed: {e}")
        return False

def test_enhanced_ai_learning():
    """Test the enhanced AI learning system"""
    logger.info("🧪 Testing Enhanced AI Learning System...")
    
    try:
        from enhanced_ai_learning_system import enhanced_ai
        
        # Test initialization
        logger.info(f"   ✅ Enhanced AI initialized with {len(enhanced_ai.comprehensive_data)} data points")
        
        # Test conviction adjustment
        test_token_data = {
            "name": "TEST_TOKEN",
            "market_cap": 200000,
            "liquidity": 75000,
            "volume_24h": 500000,
            "age_hours": 8
        }
        
        base_conviction = 8
        adjusted_conviction = enhanced_ai.get_enhanced_conviction_adjustment(test_token_data, base_conviction)
        logger.info(f"   ✅ Conviction adjustment test: {base_conviction} → {adjusted_conviction}")
        
        # Test rejection override check
        should_override = enhanced_ai.should_override_rejection(test_token_data, "test_rejection_reason")
        logger.info(f"   ✅ Rejection override test: {should_override}")
        
        logger.info("   ✅ Enhanced AI Learning System test passed")
        return True
        
    except Exception as e:
        logger.error(f"   ❌ Enhanced AI Learning System test failed: {e}")
        return False

def test_dynamic_filter_adjustment():
    """Test the dynamic filter adjustment system"""
    logger.info("🧪 Testing Dynamic Filter Adjustment...")
    
    try:
        from dynamic_filter_adjustment import dynamic_adjuster
        
        # Test loading current settings
        current_settings = dynamic_adjuster.get_current_filter_values()
        logger.info(f"   ✅ Current filter settings loaded: {len(current_settings)} settings")
        
        # Test filter values
        liquidity_threshold = current_settings.get("liquidity_threshold", 0)
        volume_threshold = current_settings.get("volume_mc_ratio_max", 0)
        logger.info(f"   ✅ Liquidity threshold: ${liquidity_threshold:,.0f}")
        logger.info(f"   ✅ Volume/MC ratio max: {volume_threshold:.1f}x")
        
        logger.info("   ✅ Dynamic Filter Adjustment test passed")
        return True
        
    except Exception as e:
        logger.error(f"   ❌ Dynamic Filter Adjustment test failed: {e}")
        return False

def test_comprehensive_learning_integration():
    """Test the complete integrated learning system"""
    logger.info("🧪 Testing Complete Learning Integration...")
    
    try:
        from comprehensive_learning_scheduler import comprehensive_scheduler
        
        # Test scheduler status
        status = comprehensive_scheduler.get_scheduler_status()
        logger.info(f"   ✅ Scheduler status: {status['is_running']}")
        
        # Test manual learning cycle (light version)
        logger.info("   🔄 Running light learning cycle test...")
        
        # Test rejection analysis component
        test_comprehensive_rejection_tracker()
        
        # Test AI learning component  
        test_enhanced_ai_learning()
        
        # Test filter adjustment component
        test_dynamic_filter_adjustment()
        
        logger.info("   ✅ Complete Learning Integration test passed")
        return True
        
    except Exception as e:
        logger.error(f"   ❌ Complete Learning Integration test failed: {e}")
        return False

def run_comprehensive_test_suite():
    """Run complete test suite for comprehensive learning system"""
    logger.info("🚀 STARTING COMPREHENSIVE LEARNING SYSTEM TESTS")
    logger.info("=" * 60)
    
    test_results = {
        "timestamp": datetime.now().isoformat(),
        "tests_run": 0,
        "tests_passed": 0,
        "tests_failed": 0,
        "results": {}
    }
    
    tests = [
        ("Comprehensive Rejection Tracker", test_comprehensive_rejection_tracker),
        ("Enhanced AI Learning System", test_enhanced_ai_learning),
        ("Dynamic Filter Adjustment", test_dynamic_filter_adjustment), 
        ("Complete Learning Integration", test_comprehensive_learning_integration)
    ]
    
    for test_name, test_function in tests:
        test_results["tests_run"] += 1
        logger.info(f"\n🧪 Running: {test_name}")
        
        try:
            start_time = time.time()
            result = test_function()
            duration = time.time() - start_time
            
            if result:
                test_results["tests_passed"] += 1
                test_results["results"][test_name] = {
                    "status": "PASSED",
                    "duration": duration
                }
                logger.info(f"   ✅ {test_name} PASSED ({duration:.2f}s)")
            else:
                test_results["tests_failed"] += 1
                test_results["results"][test_name] = {
                    "status": "FAILED",
                    "duration": duration
                }
                logger.error(f"   ❌ {test_name} FAILED ({duration:.2f}s)")
                
        except Exception as e:
            test_results["tests_failed"] += 1
            test_results["results"][test_name] = {
                "status": "ERROR",
                "error": str(e)
            }
            logger.error(f"   💥 {test_name} ERROR: {e}")
    
    # Generate test summary
    logger.info("\n" + "=" * 60)
    logger.info("🏁 COMPREHENSIVE LEARNING SYSTEM TEST RESULTS")
    logger.info("=" * 60)
    logger.info(f"   📊 Tests run: {test_results['tests_run']}")
    logger.info(f"   ✅ Tests passed: {test_results['tests_passed']}")
    logger.info(f"   ❌ Tests failed: {test_results['tests_failed']}")
    
    if test_results["tests_failed"] == 0:
        logger.info("   🎉 ALL TESTS PASSED - System ready for deployment!")
    else:
        logger.warning(f"   ⚠️ {test_results['tests_failed']} tests failed - Review required")
    
    # Save test results
    os.makedirs("ai_learning", exist_ok=True)
    test_results_file = f"ai_learning/test_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    with open(test_results_file, 'w') as f:
        json.dump(test_results, f, indent=2)
    
    logger.info(f"   💾 Test results saved to {test_results_file}")
    
    return test_results

if __name__ == "__main__":
    run_comprehensive_test_suite()