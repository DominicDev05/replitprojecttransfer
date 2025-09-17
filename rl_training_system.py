#!/usr/bin/env python3
"""
RL Training System for Solana Memecoin Trading

Complete training system with historical replay and performance evaluation
"""

import json
import logging
import numpy as np
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple, Any
from reinforcement_learning_agent import (
    EnvironmentReplay, DQNAgent, Action, TradingState, 
    RewardComponents, ContextualFeatures
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("rl_training")

class RLTrainingSystem:
    """Complete RL training system with evaluation and deployment"""
    
    def __init__(self):
        self.agent = None
        self.environment = None
        self.training_history = []
        self.evaluation_results = {}
        
    def load_historical_data(self) -> bool:
        """Load and prepare historical trading data"""
        
        # Try multiple potential data sources
        data_sources = [
            "signal_performance/signals_2025-09-17.json",
            "ai_learning/buy_outcomes.json", 
            "data/historical_signals.json",
            "signal_tracking/all_signals.json"
        ]
        
        historical_data = []
        
        for source in data_sources:
            if Path(source).exists():
                try:
                    with open(source, 'r') as f:
                        data = json.load(f)
                        
                    if isinstance(data, list):
                        historical_data.extend(data)
                    elif isinstance(data, dict) and 'signals' in data:
                        historical_data.extend(data['signals'])
                        
                    logger.info(f"✅ Loaded {len(data)} signals from {source}")
                except Exception as e:
                    logger.warning(f"⚠️ Failed to load {source}: {e}")
                    continue
        
        if not historical_data:
            logger.error("❌ No historical data found for RL training!")
            return False
        
        # Filter and enhance data for RL training
        enhanced_data = self._enhance_historical_data(historical_data)
        
        # Add minimum dataset size safety guard
        if len(enhanced_data) < 10:
            logger.error(f"❌ Insufficient data for RL training: {len(enhanced_data)} signals (minimum 10 required)")
            return False
        
        # Save enhanced data for environment FIRST
        with open("temp_rl_data.json", 'w') as f:
            json.dump(enhanced_data, f, indent=2)
        
        # Then construct environment with the written data
        self.environment = EnvironmentReplay("temp_rl_data.json")
        
        logger.info(f"🎯 Prepared {len(enhanced_data)} signals for RL training")
        return True
    
    def _enhance_historical_data(self, raw_data: List[Dict]) -> List[Dict]:
        """Enhance historical data with RL training features"""
        
        enhanced = []
        
        for signal in raw_data:
            try:
                # Skip if missing essential data
                if not signal.get('token_address') or not signal.get('timestamp'):
                    continue
                
                enhanced_signal = signal.copy()
                
                # Add missing fields with defaults
                enhanced_signal.setdefault('market_cap_at_signal', 200000)
                enhanced_signal.setdefault('liquidity_at_signal', 50000)
                enhanced_signal.setdefault('volume_5min_at_signal', 10000)
                enhanced_signal.setdefault('volume_24h_at_signal', 500000)
                enhanced_signal.setdefault('age_hours_at_signal', 12)
                enhanced_signal.setdefault('social_score', 50)
                enhanced_signal.setdefault('conviction_score', 0)
                enhanced_signal.setdefault('price_at_signal', 0.001)
                
                # Calculate outcomes from ROI data
                final_roi = 0
                max_roi = 0
                was_major_loss = False
                
                # Extract ROI from various formats
                if 'performance_data' in signal:
                    perf = signal['performance_data']
                    roi_24h = perf.get('roi_24h', perf.get('final_roi', 0))
                    roi_1h = perf.get('roi_1h', 0)
                    final_roi = roi_24h
                    max_roi = max(roi_1h, roi_24h, perf.get('peak_roi', 0))
                elif 'ai_analysis' in signal:
                    ai_data = signal['ai_analysis']
                    final_roi = ai_data.get('roi', 0)
                    max_roi = final_roi
                
                # Detect major losses (rugs)
                if final_roi < -50:
                    was_major_loss = True
                
                enhanced_signal['final_roi'] = final_roi
                enhanced_signal['max_roi'] = max(max_roi, final_roi)
                enhanced_signal['was_major_loss'] = was_major_loss
                
                enhanced.append(enhanced_signal)
                
            except Exception as e:
                logger.warning(f"⚠️ Failed to enhance signal: {e}")
                continue
        
        return enhanced
    
    def create_agent(self) -> bool:
        """Create and initialize the RL agent"""
        try:
            state_dim = 16  # Number of contextual features
            action_dim = 4  # BUY, HOLD, SELL_PARTIAL, SELL_ALL
            
            self.agent = DQNAgent(state_dim, action_dim)
            logger.info("✅ RL agent created successfully")
            return True
        except Exception as e:
            logger.error(f"❌ Failed to create agent: {e}")
            return False
    
    def train_agent(self, episodes: int = 1000) -> Dict[str, Any]:
        """Train the RL agent on historical data"""
        
        if not self.agent or not self.environment:
            logger.error("❌ Agent or environment not initialized!")
            return {}
        
        logger.info(f"🚀 Starting RL training for {episodes} episodes...")
        
        episode_rewards = []
        episode_actions = []
        win_rate = 0
        total_profit = 0
        
        for episode in range(episodes):
            state = self.environment.reset()
            if state is None:
                break
                
            episode_reward = 0
            actions_taken = []
            episode_profit = 0
            
            while True:
                # Agent selects action
                action = self.agent.get_action(state, training=True)
                actions_taken.append(action.name)
                
                # Environment executes action
                next_state, reward_components, done, info = self.environment.step(action)
                
                # Calculate total reward
                total_reward = (
                    reward_components.profit_reward + 
                    reward_components.drawdown_penalty + 
                    reward_components.rug_penalty + 
                    reward_components.timing_bonus + 
                    reward_components.risk_adjustment
                )
                
                episode_reward += total_reward
                episode_profit += reward_components.profit_reward
                
                # Update agent
                self.agent.update(state, action, reward_components, next_state, done)
                
                if done:
                    break
                
                state = next_state
            
            episode_rewards.append(episode_reward)
            episode_actions.append(actions_taken)
            total_profit += episode_profit
            
            # Track wins (positive episode reward)
            if episode_profit > 0:
                win_rate += 1
            
            # Log progress
            if episode % 100 == 0:
                recent_avg = np.mean(episode_rewards[-100:]) if episode_rewards else 0
                logger.info(f"Episode {episode}/{episodes} - Avg Reward: {recent_avg:.3f}")
        
        # Calculate final metrics
        win_rate = win_rate / len(episode_rewards) * 100 if episode_rewards else 0
        avg_reward = np.mean(episode_rewards) if episode_rewards else 0
        
        training_results = {
            'episodes_completed': len(episode_rewards),
            'average_reward': avg_reward,
            'total_profit': total_profit,
            'win_rate_percent': win_rate,
            'final_epsilon': self.agent.epsilon,
            'q_table_size': len(self.agent.q_table),
            'episode_rewards': episode_rewards[-100:],  # Last 100 episodes
            'most_common_actions': self._analyze_action_patterns(episode_actions)
        }
        
        self.training_history.append(training_results)
        
        logger.info("🎉 RL Training completed!")
        logger.info(f"📊 Average Reward: {avg_reward:.3f}")
        logger.info(f"💰 Win Rate: {win_rate:.1f}%")
        logger.info(f"🧠 Q-Table Size: {len(self.agent.q_table)} states")
        
        return training_results
    
    def _analyze_action_patterns(self, episode_actions: List[List[str]]) -> Dict[str, int]:
        """Analyze action patterns from training"""
        action_counts = {'BUY': 0, 'HOLD': 0, 'SELL_PARTIAL': 0, 'SELL_ALL': 0}
        
        for episode in episode_actions:
            for action in episode:
                if action in action_counts:
                    action_counts[action] += 1
        
        return action_counts
    
    def evaluate_agent(self, test_episodes: int = 100) -> Dict[str, Any]:
        """Evaluate trained agent performance"""
        
        if not self.agent or not self.environment:
            logger.error("❌ Agent or environment not ready for evaluation!")
            return {}
        
        logger.info(f"🔍 Evaluating agent on {test_episodes} episodes...")
        
        # Reset environment for evaluation
        self.environment.current_episode = 0
        
        eval_rewards = []
        eval_profits = []
        wins = 0
        major_losses = 0
        
        # Turn off exploration for evaluation
        original_epsilon = self.agent.epsilon
        self.agent.epsilon = 0.0  # Pure exploitation
        
        try:
            for episode in range(test_episodes):
                state = self.environment.reset()
                if state is None:
                    break
                
                episode_profit = 0
                
                while True:
                    action = self.agent.get_action(state, training=False)
                    next_state, reward_components, done, info = self.environment.step(action)
                    
                    episode_profit += reward_components.profit_reward
                    
                    if done:
                        eval_profits.append(episode_profit)
                        
                        if episode_profit > 0.2:  # 20% profit threshold
                            wins += 1
                        elif episode_profit < -0.5:  # Major loss threshold
                            major_losses += 1
                        
                        break
                    
                    state = next_state
            
        finally:
            # Restore exploration rate
            self.agent.epsilon = original_epsilon
        
        # Calculate evaluation metrics
        win_rate = wins / len(eval_profits) * 100 if eval_profits else 0
        avg_profit = np.mean(eval_profits) if eval_profits else 0
        major_loss_rate = major_losses / len(eval_profits) * 100 if eval_profits else 0
        
        evaluation_results = {
            'test_episodes': len(eval_profits),
            'win_rate_percent': win_rate,
            'average_profit_percent': avg_profit * 100,
            'major_loss_rate_percent': major_loss_rate,
            'best_episode_profit': max(eval_profits) * 100 if eval_profits else 0,
            'worst_episode_loss': min(eval_profits) * 100 if eval_profits else 0,
            'profit_volatility': np.std(eval_profits) * 100 if eval_profits else 0
        }
        
        self.evaluation_results = evaluation_results
        
        logger.info("📈 Evaluation completed!")
        logger.info(f"🏆 Win Rate: {win_rate:.1f}%")
        logger.info(f"💰 Avg Profit: {avg_profit*100:.1f}%")
        logger.info(f"⚠️ Major Loss Rate: {major_loss_rate:.1f}%")
        
        return evaluation_results
    
    def get_live_recommendation(self, signal_data: Dict) -> Tuple[Action, float, str]:
        """Get live trading recommendation for a new signal"""
        
        # Safety checks
        if not signal_data:
            return Action.HOLD, 0.5, "No signal data provided"
            
        if not self.agent:
            return Action.HOLD, 0.5, "Agent not trained"
        
        try:
            # Create contextual features from signal
            if not self.environment:
                return Action.HOLD, 0.5, "Environment not initialized"
            
            features = self.environment._extract_contextual_features(signal_data)
            if not features:
                return Action.HOLD, 0.5, "Failed to extract features"
            
            # Create trading state with safety checks
            entry_price = signal_data.get('price_at_signal', 0.001)
            if entry_price <= 0:
                entry_price = 0.001  # Minimum valid price
            
            state = TradingState(
                position_size=0.0,
                entry_price=entry_price,
                current_price=entry_price,
                max_roi=0.0,
                current_roi=0.0,
                time_held=0.0,
                features=features
            )
            
            # Get agent recommendation
            recommended_action = self.agent.get_action(state, training=False)
            
            # Calculate confidence based on Q-values
            confidence = 0.5  # Default confidence
            try:
                state_key = self.agent._state_to_key(state)
                if state_key in self.agent.q_table:
                    q_values = self.agent.q_table[state_key]
                    if q_values and len(q_values) > 0:
                        max_q = max(q_values)
                        confidence = min(1.0, max(0.0, (max_q + 1.0) / 2.0))
            except Exception as conf_e:
                logger.warning(f"⚠️ Failed to calculate confidence: {conf_e}")
            
            # Generate explanation
            explanation = self._generate_explanation(recommended_action, features, confidence)
            
            return recommended_action, confidence, explanation
            
        except Exception as e:
            logger.error(f"❌ Failed to get live recommendation: {e}")
            return Action.HOLD, 0.5, f"Error in recommendation: {str(e)[:100]}"
    
    def _generate_explanation(self, action: Action, features: ContextualFeatures, 
                            confidence: float) -> str:
        """Generate human-readable explanation for recommendation"""
        
        explanations = []
        
        # Action-specific reasoning
        if action == Action.BUY:
            explanations.append("🚀 RL recommends BUYING")
        elif action == Action.HOLD:
            explanations.append("⏳ RL recommends HOLDING")
        elif action == Action.SELL_PARTIAL:
            explanations.append("💰 RL recommends partial profit-taking")
        else:  # SELL_ALL
            explanations.append("🛑 RL recommends full exit")
        
        # Key feature insights
        if features.pump_speed > 5:
            explanations.append(f"High pump speed: {features.pump_speed:.1f}")
        
        if features.whale_involvement > 0.7:
            explanations.append("Strong whale activity detected")
        
        if features.rug_probability > 0.6:
            explanations.append("⚠️ High rug risk detected")
        
        if features.liquidity_depth < 0.1:
            explanations.append("⚠️ Low liquidity depth")
        
        # Confidence indicator
        confidence_desc = "High" if confidence > 0.7 else "Medium" if confidence > 0.4 else "Low"
        explanations.append(f"Confidence: {confidence_desc} ({confidence*100:.0f}%)")
        
        return " | ".join(explanations)
    
    def save_model(self, filepath: str = "models/rl_trading_agent.pkl"):
        """Save the trained agent model"""
        if self.agent:
            Path("models").mkdir(exist_ok=True)
            self.agent.save_model(filepath)
            logger.info(f"✅ RL model saved to {filepath}")
        else:
            logger.error("❌ No agent to save!")
    
    def generate_report(self) -> Dict[str, Any]:
        """Generate comprehensive training and evaluation report"""
        
        report = {
            'training_summary': self.training_history[-1] if self.training_history else {},
            'evaluation_results': self.evaluation_results,
            'agent_stats': {
                'q_table_size': len(self.agent.q_table) if self.agent else 0,
                'exploration_rate': self.agent.epsilon if self.agent else 0,
                'learning_rate': self.agent.learning_rate if self.agent else 0
            },
            'timestamp': datetime.now().isoformat()
        }
        
        return report

# Convenience functions for integration
def train_rl_system(episodes: int = 1000) -> Dict[str, Any]:
    """Convenience function to train RL system"""
    
    system = RLTrainingSystem()
    
    if not system.load_historical_data():
        return {'error': 'Failed to load historical data'}
    
    if not system.create_agent():
        return {'error': 'Failed to create agent'}
    
    training_results = system.train_agent(episodes)
    evaluation_results = system.evaluate_agent()
    
    system.save_model()
    
    return {
        'training': training_results,
        'evaluation': evaluation_results,
        'status': 'success'
    }

def get_rl_recommendation(signal_data: Dict) -> Dict[str, Any]:
    """Get RL recommendation for a signal"""
    
    try:
        # Try to load existing model
        system = RLTrainingSystem()
        if not system.load_historical_data():
            return {'error': 'No historical data available'}
        
        if not system.create_agent():
            return {'error': 'Failed to create agent'}
        
        # Try to load pre-trained model
        try:
            import pickle
            with open("models/rl_trading_agent.pkl", 'rb') as f:
                model_data = pickle.load(f)
                if system.agent:
                    system.agent.q_table = model_data['q_table']
                    system.agent.epsilon = model_data['epsilon']
        except:
            logger.warning("⚠️ No pre-trained model found, using default agent")
        
        action, confidence, explanation = system.get_live_recommendation(signal_data)
        
        return {
            'action': action.name,
            'confidence': confidence,
            'explanation': explanation,
            'status': 'success'
        }
        
    except Exception as e:
        logger.error(f"❌ RL recommendation failed: {e}")
        return {'error': str(e)}