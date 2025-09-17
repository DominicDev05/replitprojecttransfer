#!/usr/bin/env python3
"""
RL Integration Module

Integrates reinforcement learning with the main trading system
"""

import logging
import json
from typing import Dict, Any, Optional
from pathlib import Path
from rl_training_system import RLTrainingSystem
from reinforcement_learning_agent import Action

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("rl_integration")

class RLTradingIntegration:
    """Integration layer between RL system and main trading bot"""
    
    def __init__(self):
        self.rl_active = False
        self.training_completed = False
        self.model_version = "1.0"
        
    def initialize_rl_system(self) -> bool:
        """Initialize and train the RL system if needed"""
        
        logger.info("🤖 Initializing RL trading system...")
        
        try:
            # Check if model already exists
            import pickle
            from pathlib import Path
            
            model_path = Path("models/rl_trading_agent.pkl")
            
            if model_path.exists():
                logger.info("✅ Found existing RL model, ready to use")
                self.rl_active = True
                self.training_completed = True
                return True
            else:
                logger.info("🚀 No existing model found, training new RL agent...")
                return self.train_new_model()
                
        except Exception as e:
            logger.error(f"❌ RL initialization failed: {e}")
            return False
    
    def train_new_model(self, episodes: int = 1000) -> bool:
        """Train a new RL model"""
        
        logger.info(f"🎯 Training new RL model with {episodes} episodes...")
        
        try:
            # Create training system instance
            training_system = RLTrainingSystem()
            
            # Load historical data
            if not training_system.load_historical_data():
                logger.error("❌ Failed to load historical data for training")
                return False
            
            # Create agent
            if not training_system.create_agent():
                logger.error("❌ Failed to create RL agent")
                return False
                
            # Train agent
            training_results = training_system.train_agent(episodes)
            if not training_results:
                logger.error("❌ Training returned empty results")
                return False
            
            # Evaluate agent
            eval_results = training_system.evaluate_agent()
            
            # Save model
            training_system.save_model()
            
            logger.info("🎉 RL training completed successfully!")
            logger.info(f"📊 Win Rate: {eval_results.get('win_rate_percent', 0):.1f}%")
            logger.info(f"💰 Avg Profit: {eval_results.get('average_profit_percent', 0):.1f}%")
            logger.info(f"🧠 States Learned: {training_results.get('q_table_size', 0)}")
            
            self.rl_active = True
            self.training_completed = True
            
            # Save training report
            results = {
                'training': training_results,
                'evaluation': eval_results,
                'status': 'success'
            }
            
            with open("rl_training_report.json", 'w') as f:
                json.dump(results, f, indent=2)
            
            return True
                
        except Exception as e:
            logger.error(f"❌ RL training exception: {e}")
            return False
    
    def get_trading_decision(self, signal_data: Dict) -> Dict[str, Any]:
        """Get RL-based trading decision for a signal"""
        
        if not self.rl_active:
            return {
                'rl_recommendation': 'HOLD',
                'rl_confidence': 0.5,
                'rl_explanation': 'RL system not active',
                'rl_active': False
            }
        
        try:
            # Create training system instance
            training_system = RLTrainingSystem()
            
            # Load historical data for feature extraction
            if not training_system.load_historical_data():
                logger.warning("⚠️ Could not load historical data for RL recommendation")
                return {
                    'rl_recommendation': 'HOLD',
                    'rl_confidence': 0.5,
                    'rl_explanation': 'No historical data available for RL',
                    'rl_active': False
                }
            
            # Create agent and try to load pre-trained model
            if not training_system.create_agent():
                logger.error("❌ Failed to create RL agent")
                return {
                    'rl_recommendation': 'HOLD',
                    'rl_confidence': 0.5,
                    'rl_explanation': 'Failed to create RL agent',
                    'rl_active': False
                }
            
            # Try to load existing model
            model_path = Path("models/rl_trading_agent.pkl")
            if model_path.exists() and training_system.agent:
                if not training_system.agent.load_model(str(model_path)):
                    logger.warning("⚠️ Failed to load pre-trained model, using default")
            
            # Get recommendation
            action, confidence, explanation = training_system.get_live_recommendation(signal_data)
            
            return {
                'rl_recommendation': action.name,
                'rl_confidence': confidence,
                'rl_explanation': explanation,
                'rl_active': True,
                'model_version': self.model_version
            }
                
        except Exception as e:
            logger.error(f"❌ RL decision exception: {e}")
            return {
                'rl_recommendation': 'HOLD',
                'rl_confidence': 0.5,
                'rl_explanation': f'RL system error: {e}',
                'rl_active': False
            }
    
    def enhance_signal_analysis(self, signal_data: Dict) -> Dict[str, Any]:
        """Enhance signal analysis with RL insights"""
        
        # Get RL recommendation
        rl_decision = self.get_trading_decision(signal_data)
        
        # Add contextual RL insights
        enhanced_analysis = signal_data.copy()
        enhanced_analysis.update({
            'rl_enhanced': True,
            'rl_analysis': rl_decision,
            'composite_decision': self._create_composite_decision(signal_data, rl_decision)
        })
        
        return enhanced_analysis
    
    def _create_composite_decision(self, signal_data: Dict, rl_decision: Dict) -> Dict[str, Any]:
        """Create composite decision combining existing logic with RL"""
        
        # Get existing conviction score
        conviction_score = signal_data.get('conviction_score', 0)
        
        # Get RL recommendation
        rl_action = rl_decision.get('rl_recommendation', 'HOLD')
        rl_confidence = rl_decision.get('rl_confidence', 0.5)
        
        # Composite scoring
        composite_score = 0
        reasoning = []
        
        # Factor in conviction score
        if conviction_score >= 9:  # SNIPER mode
            composite_score += 3
            reasoning.append(f"High conviction ({conviction_score})")
        elif conviction_score >= 7:  # EARLY_ENTRY mode
            composite_score += 2
            reasoning.append(f"Medium conviction ({conviction_score})")
        elif conviction_score < 0:
            composite_score -= 2
            reasoning.append(f"Negative conviction ({conviction_score})")
        
        # Factor in RL recommendation
        if rl_action == 'BUY' and rl_confidence > 0.7:
            composite_score += 2
            reasoning.append(f"RL strongly recommends BUY ({rl_confidence*100:.0f}%)")
        elif rl_action == 'BUY' and rl_confidence > 0.5:
            composite_score += 1
            reasoning.append(f"RL recommends BUY ({rl_confidence*100:.0f}%)")
        elif rl_action in ['SELL_PARTIAL', 'SELL_ALL']:
            composite_score -= 1
            reasoning.append(f"RL recommends {rl_action}")
        
        # Final decision
        if composite_score >= 4:
            decision = "STRONG_BUY"
        elif composite_score >= 2:
            decision = "BUY"
        elif composite_score <= -2:
            decision = "AVOID"
        else:
            decision = "HOLD"
        
        return {
            'decision': decision,
            'composite_score': composite_score,
            'confidence': min(1.0, (composite_score + 3) / 6.0),
            'reasoning': reasoning,
            'rl_weight': 0.4,  # 40% weight to RL, 60% to conviction
            'conviction_weight': 0.6
        }

# Global RL integration instance
rl_integration = RLTradingIntegration()

def initialize_rl():
    """Initialize RL system - called once at startup"""
    return rl_integration.initialize_rl_system()

def get_rl_enhanced_analysis(signal_data: Dict) -> Dict[str, Any]:
    """Get RL-enhanced signal analysis"""
    return rl_integration.enhance_signal_analysis(signal_data)

def force_retrain_rl(episodes: int = 1000) -> bool:
    """Force retrain RL model with new data"""
    return rl_integration.train_new_model(episodes)