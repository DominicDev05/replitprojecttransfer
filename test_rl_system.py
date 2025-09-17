#!/usr/bin/env python3
"""
End-to-End Test for RL System

Tests all the critical fixes and ensures the complete RL system works properly.
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from rl_training_system import RLTrainingSystem
from rl_integration import RLTradingIntegration, initialize_rl, get_rl_enhanced_analysis
from reinforcement_learning_agent import Action

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("rl_test")

def create_test_data():
    """Create minimal test data for RL training"""
    test_data = []
    
    # Create 20 test signals with varied outcomes
    for i in range(20):
        signal = {
            'token_address': f'test_token_{i}',
            'timestamp': '2025-09-17T12:00:00Z',
            'token_name': f'TestToken{i}',
            'market_cap_at_signal': 100000 + i * 10000,
            'liquidity_at_signal': 20000 + i * 2000,
            'volume_5min_at_signal': 5000 + i * 500,
            'volume_24h_at_signal': 200000 + i * 20000,
            'age_hours_at_signal': 6 + i,
            'social_score': 40 + i * 2,
            'conviction_score': -2 + i,
            'price_at_signal': 0.001 + i * 0.0001,
            'final_roi': -20 + i * 10,  # Range from -20% to 170%
            'max_roi': max(-20 + i * 10, (-20 + i * 10) * 1.5),
            'was_major_loss': i < 3  # First 3 are major losses
        }
        test_data.append(signal)
    
    return test_data

def test_data_loading():
    """Test 1: Data Loading with Safety Guards"""
    logger.info("🧪 Test 1: Data Loading with Safety Guards")
    
    # Create test data
    test_data = create_test_data()
    
    # Save test data
    with open('test_rl_data.json', 'w') as f:
        json.dump(test_data, f, indent=2)
    
    try:
        system = RLTrainingSystem()
        
        # Test with sufficient data
        success = system.load_historical_data()
        
        if success and system.environment and len(system.environment.historical_data) >= 10:
            logger.info("✅ Data loading test PASSED - Loaded sufficient data")
        else:
            logger.error("❌ Data loading test FAILED - Insufficient data")
            return False
        
        # Test data order fix (environment should have data)
        if system.environment.historical_data:
            logger.info("✅ Data order fix PASSED - Environment has data")
        else:
            logger.error("❌ Data order fix FAILED - Environment empty")
            return False
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Data loading test FAILED with exception: {e}")
        return False

def test_agent_creation_and_persistence():
    """Test 2: Agent Creation and Model Persistence"""
    logger.info("🧪 Test 2: Agent Creation and Model Persistence")
    
    try:
        system = RLTrainingSystem()
        
        if not system.load_historical_data():
            logger.error("❌ Failed to load data for agent test")
            return False
        
        # Test agent creation
        success = system.create_agent()
        if not success or not system.agent:
            logger.error("❌ Agent creation test FAILED")
            return False
        logger.info("✅ Agent creation PASSED")
        
        # Test model saving
        test_model_path = "test_model.pkl"
        system.agent.save_model(test_model_path)
        
        if not Path(test_model_path).exists():
            logger.error("❌ Model saving test FAILED")
            return False
        logger.info("✅ Model saving PASSED")
        
        # Test model loading
        new_agent = system.create_agent()
        if system.agent.load_model(test_model_path):
            logger.info("✅ Model loading PASSED")
        else:
            logger.error("❌ Model loading test FAILED")
            return False
        
        # Cleanup
        Path(test_model_path).unlink(missing_ok=True)
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Agent test FAILED with exception: {e}")
        return False

def test_timestamp_handling():
    """Test 3: Timestamp Handling (ISO and Float)"""
    logger.info("🧪 Test 3: Timestamp Handling")
    
    try:
        system = RLTrainingSystem()
        system.load_historical_data()
        
        if not system.environment:
            logger.error("❌ No environment for timestamp test")
            return False
        
        # Test ISO timestamp
        iso_signal = {
            'timestamp': '2025-09-17T12:30:45Z',
            'market_cap_at_signal': 100000,
            'liquidity_at_signal': 20000
        }
        
        features_iso = system.environment._extract_contextual_features(iso_signal)
        if 0 <= features_iso.time_of_day <= 1:
            logger.info("✅ ISO timestamp handling PASSED")
        else:
            logger.error("❌ ISO timestamp handling FAILED")
            return False
        
        # Test float timestamp
        float_signal = {
            'timestamp': 1726574445.0,  # Unix timestamp
            'market_cap_at_signal': 100000,
            'liquidity_at_signal': 20000
        }
        
        features_float = system.environment._extract_contextual_features(float_signal)
        if 0 <= features_float.time_of_day <= 1:
            logger.info("✅ Float timestamp handling PASSED")
        else:
            logger.error("❌ Float timestamp handling FAILED")
            return False
        
        # Test empty data handling
        features_empty = system.environment._extract_contextual_features({})
        if features_empty and hasattr(features_empty, 'time_of_day'):
            logger.info("✅ Empty data handling PASSED")
        else:
            logger.error("❌ Empty data handling FAILED")
            return False
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Timestamp test FAILED with exception: {e}")
        return False

def test_training_process():
    """Test 4: Complete Training Process"""
    logger.info("🧪 Test 4: Complete Training Process")
    
    try:
        system = RLTrainingSystem()
        
        # Load data
        if not system.load_historical_data():
            logger.error("❌ Failed to load data for training test")
            return False
        
        # Create agent
        if not system.create_agent():
            logger.error("❌ Failed to create agent for training test")
            return False
        
        # Run short training (10 episodes for speed)
        training_results = system.train_agent(episodes=10)
        
        if training_results and 'episodes_completed' in training_results:
            episodes = training_results['episodes_completed']
            logger.info(f"✅ Training PASSED - Completed {episodes} episodes")
        else:
            logger.error("❌ Training test FAILED - No results")
            return False
        
        # Test evaluation
        eval_results = system.evaluate_agent(test_episodes=5)
        
        if eval_results and 'test_episodes' in eval_results:
            logger.info("✅ Evaluation PASSED")
        else:
            logger.error("❌ Evaluation test FAILED")
            return False
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Training test FAILED with exception: {e}")
        return False

def test_live_recommendations():
    """Test 5: Live Recommendation System"""
    logger.info("🧪 Test 5: Live Recommendation System")
    
    try:
        system = RLTrainingSystem()
        
        # Setup system
        if not system.load_historical_data():
            logger.error("❌ Failed to load data for recommendation test")
            return False
            
        if not system.create_agent():
            logger.error("❌ Failed to create agent for recommendation test")
            return False
        
        # Test recommendation with valid signal
        test_signal = {
            'timestamp': '2025-09-17T12:00:00Z',
            'market_cap_at_signal': 150000,
            'liquidity_at_signal': 30000,
            'volume_5min_at_signal': 8000,
            'volume_24h_at_signal': 300000,
            'age_hours_at_signal': 12,
            'social_score': 60,
            'conviction_score': 8,
            'price_at_signal': 0.002
        }
        
        action, confidence, explanation = system.get_live_recommendation(test_signal)
        
        if isinstance(action, Action) and 0 <= confidence <= 1 and explanation:
            logger.info(f"✅ Live recommendation PASSED - {action.name}, {confidence:.2f}, {explanation[:50]}...")
        else:
            logger.error("❌ Live recommendation test FAILED")
            return False
        
        # Test recommendation with empty signal (should handle gracefully)
        action_empty, conf_empty, exp_empty = system.get_live_recommendation({})
        
        if action_empty == Action.HOLD and "No signal data" in exp_empty:
            logger.info("✅ Empty signal handling PASSED")
        else:
            logger.error("❌ Empty signal handling FAILED")
            return False
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Recommendation test FAILED with exception: {e}")
        return False

def test_integration_layer():
    """Test 6: Integration Layer"""
    logger.info("🧪 Test 6: Integration Layer")
    
    try:
        # Test integration initialization
        integration = RLTradingIntegration()
        
        # Test enhanced analysis
        test_signal = {
            'timestamp': '2025-09-17T12:00:00Z',
            'market_cap_at_signal': 200000,
            'conviction_score': 7,
            'token_name': 'TestToken'
        }
        
        enhanced = integration.enhance_signal_analysis(test_signal)
        
        if enhanced and 'rl_analysis' in enhanced and 'composite_decision' in enhanced:
            logger.info("✅ Integration layer PASSED")
        else:
            logger.error("❌ Integration layer test FAILED")
            return False
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Integration test FAILED with exception: {e}")
        return False

def cleanup_test_files():
    """Clean up test files"""
    test_files = [
        'test_rl_data.json',
        'temp_rl_data.json',
        'test_model.pkl',
        'rl_training_report.json'
    ]
    
    for file in test_files:
        Path(file).unlink(missing_ok=True)

def main():
    """Run all RL system tests"""
    logger.info("🚀 Starting RL System End-to-End Tests")
    logger.info("=" * 60)
    
    test_results = []
    
    # Run all tests
    tests = [
        ("Data Loading with Safety Guards", test_data_loading),
        ("Agent Creation and Model Persistence", test_agent_creation_and_persistence),
        ("Timestamp Handling", test_timestamp_handling),
        ("Complete Training Process", test_training_process),
        ("Live Recommendation System", test_live_recommendations),
        ("Integration Layer", test_integration_layer)
    ]
    
    for test_name, test_func in tests:
        try:
            result = test_func()
            test_results.append((test_name, result))
            
            if result:
                logger.info(f"✅ {test_name}: PASSED")
            else:
                logger.error(f"❌ {test_name}: FAILED")
                
        except Exception as e:
            logger.error(f"💥 {test_name}: CRASHED - {e}")
            test_results.append((test_name, False))
        
        logger.info("-" * 60)
    
    # Summary
    passed = sum(1 for _, result in test_results if result)
    total = len(test_results)
    
    logger.info("📊 TEST SUMMARY")
    logger.info(f"Passed: {passed}/{total}")
    logger.info(f"Success Rate: {passed/total*100:.1f}%")
    
    if passed == total:
        logger.info("🎉 ALL TESTS PASSED! RL system is fully functional.")
    else:
        logger.error(f"❌ {total - passed} tests failed. RL system needs fixes.")
    
    # Cleanup
    cleanup_test_files()
    
    return passed == total

if __name__ == "__main__":
    main()