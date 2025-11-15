#!/usr/bin/env python3
"""
Advanced Reinforcement Learning Agent for Solana Memecoin Trading

Implements contextual RL with BUY/HOLD/SELL_PARTIAL/SELL_ALL decisions
using historical signal replay and comprehensive feature extraction.
"""

import json
import numpy as np
import pandas as pd
import logging
import pickle
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Any, Optional
from dataclasses import dataclass
from enum import Enum
import random
import math

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("rl_agent")

class Action(Enum):
    """Trading actions available to the RL agent"""
    BUY = 0
    HOLD = 1
    SELL_PARTIAL = 2
    SELL_ALL = 3

@dataclass
class ContextualFeatures:
    """Comprehensive contextual features for RL decision making"""
    # Market timing features
    pump_speed: float  # Rate of price increase (% per minute)
    time_of_day: float  # Hour of day normalized (0-1)
    day_of_week: float  # Day of week normalized (0-1)
    
    # Whale and volume features
    whale_involvement: float  # Large wallet concentration (0-1)
    liquidity_depth: float  # Liquidity relative to market cap
    volume_acceleration: float  # Rate of volume increase
    bot_trading_ratio: float  # Estimated bot vs human trading
    
    # Token fundamentals
    social_score: float  # Social media engagement
    age_hours: float  # Token age in hours
    market_cap: float  # Current market cap
    conviction_score: float  # System conviction score
    
    # Technical indicators
    price_momentum: float  # Short-term momentum
    volume_profile: float  # Volume distribution pattern
    liquidity_stability: float  # Liquidity change rate
    
    # Risk indicators
    rug_probability: float  # Estimated rug pull risk
    recent_momentum: float  # Momentum in last 30 minutes
    peak_distance: float  # Distance from recent peak

@dataclass
class TradingState:
    """Current state of a trading position"""
    position_size: float  # Current position (0-1)
    entry_price: float
    current_price: float
    max_roi: float  # Peak ROI achieved
    current_roi: float
    time_held: float  # Hours held
    features: ContextualFeatures

@dataclass
class RewardComponents:
    """Components of the reward function"""
    profit_reward: float  # Direct profit/loss
    drawdown_penalty: float  # Penalty for large drawdowns
    rug_penalty: float  # Heavy penalty for rug pulls
    timing_bonus: float  # Bonus for good timing
    risk_adjustment: float  # Risk-adjusted returns

class EnvironmentReplay:
    """Environment for replaying historical signals with RL agent"""
    
    def __init__(self, historical_data_path: str):
        self.historical_data = self._load_historical_data(historical_data_path)
        self.current_episode = 0
        self.current_step = 0
        self.state = None
        self.episode_rewards = []
        
    def _load_historical_data(self, path: str) -> List[Dict]:
        """Load historical trading data"""
        try:
            with open(path, 'r') as f:
                data = json.load(f)
            logger.info(f"✅ Loaded {len(data)} historical signals for RL training")
            return data
        except Exception as e:
            logger.error(f"❌ Failed to load historical data: {e}")
            return []
    
    def _extract_contextual_features(self, signal_data: Dict) -> ContextualFeatures:
        """Extract comprehensive contextual features from signal data"""
        
        if not signal_data:
            logger.warning("⚠️ Empty signal_data provided to feature extraction")
            # Return default features if no data
            return self._get_default_features()
        
        # Time-based features - handle both ISO strings and float timestamps
        timestamp = signal_data.get('timestamp', '')
        try:
            if isinstance(timestamp, str):
                # Handle ISO format timestamp
                dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
            elif isinstance(timestamp, (int, float)):
                # Handle Unix timestamp
                dt = datetime.fromtimestamp(timestamp)
            else:
                # Use current time as fallback
                dt = datetime.now()
            
            time_of_day = dt.hour / 24.0
            day_of_week = dt.weekday() / 6.0
        except Exception as e:
            logger.warning(f"⚠️ Failed to parse timestamp {timestamp}: {e}")
            time_of_day = 0.5
            day_of_week = 0.5
        
        # Market features
        market_cap = signal_data.get('market_cap_at_signal', 0)
        liquidity = signal_data.get('liquidity_at_signal', 0)
        volume_5m = signal_data.get('volume_5min_at_signal', 0)
        volume_24h = signal_data.get('volume_24h_at_signal', 0)
        
        # Calculate derived features
        liquidity_depth = liquidity / max(market_cap, 1) if market_cap > 0 else 0
        volume_acceleration = volume_5m / max(volume_24h / 288, 1) if volume_24h > 0 else 0
        
        # Whale involvement (estimated from volume patterns)
        bot_ratio = min(volume_acceleration / 10.0, 1.0) if volume_acceleration > 5 else 0
        whale_involvement = max(0, min(1, (volume_5m - 1000) / 10000)) if volume_5m > 1000 else 0
        
        # Price and momentum features
        age_hours = signal_data.get('age_hours_at_signal', 24)
        social_score = signal_data.get('social_score', 50) / 100.0
        conviction_score = signal_data.get('conviction_score', 0) / 20.0  # Max conviction score is 20
        
        # Calculate pump speed (estimated from age and market cap)
        pump_speed = max(0, min(10, market_cap / max(age_hours * 10000, 1)))
        
        # Risk features
        rug_probability = self._calculate_rug_probability(signal_data)
        
        return ContextualFeatures(
            pump_speed=pump_speed,
            time_of_day=time_of_day,
            day_of_week=day_of_week,
            whale_involvement=whale_involvement,
            liquidity_depth=liquidity_depth,
            volume_acceleration=volume_acceleration,
            bot_trading_ratio=bot_ratio,
            social_score=social_score,
            age_hours=age_hours / 24.0,  # Normalize to days
            market_cap=math.log10(max(market_cap, 1000)) / 6.0,  # Log scale, normalized
            conviction_score=conviction_score,
            price_momentum=pump_speed / 10.0,
            volume_profile=min(1.0, volume_5m / 50000),
            liquidity_stability=1.0 - abs(liquidity_depth - 0.2) / 0.2,
            rug_probability=rug_probability,
            recent_momentum=pump_speed / 5.0,
            peak_distance=0.0  # Will be updated during episode
        )
    
    def _calculate_rug_probability(self, signal_data: Dict) -> float:
        """Calculate estimated rug pull probability based on features"""
        risk_factors = 0
        
        # Low liquidity relative to market cap
        mc = signal_data.get('market_cap_at_signal', 0)
        liq = signal_data.get('liquidity_at_signal', 0)
        if mc > 0 and liq / mc < 0.1:
            risk_factors += 0.3
        
        # Very new token
        age = signal_data.get('age_hours_at_signal', 24)
        if age < 2:
            risk_factors += 0.2
        
        # Excessive volume vs market cap
        vol_5m = signal_data.get('volume_5min_at_signal', 0)
        if mc > 0 and vol_5m / mc > 0.5:
            risk_factors += 0.2
        
        # Low social engagement
        social = signal_data.get('social_score', 50)
        if social < 30:
            risk_factors += 0.2
        
        # Negative conviction
        conviction = signal_data.get('conviction_score', 0)
        if conviction < 0:
            risk_factors += 0.3
        
        return min(1.0, risk_factors)
    
    def _get_default_features(self) -> ContextualFeatures:
        """Return default contextual features for error cases"""
        return ContextualFeatures(
            pump_speed=0.0,
            time_of_day=0.5,
            day_of_week=0.5,
            whale_involvement=0.0,
            liquidity_depth=0.2,
            volume_acceleration=0.0,
            bot_trading_ratio=0.0,
            social_score=0.5,
            age_hours=1.0,
            market_cap=0.3,
            conviction_score=0.0,
            price_momentum=0.0,
            volume_profile=0.1,
            liquidity_stability=0.8,
            rug_probability=0.5,
            recent_momentum=0.0,
            peak_distance=0.0
        )
    
    def reset(self) -> Optional[TradingState]:
        """Reset environment to start new episode"""
        # Safety check: ensure we have historical data
        if not self.historical_data:
            logger.error("❌ No historical data available for reset")
            return None
            
        if self.current_episode >= len(self.historical_data):
            logger.info(f"✅ Completed all {len(self.historical_data)} episodes")
            return None
        
        signal = self.historical_data[self.current_episode]
        if not signal:
            logger.warning(f"⚠️ Empty signal at episode {self.current_episode}")
            self.current_episode += 1
            return self.reset()  # Try next episode
        
        try:
            features = self._extract_contextual_features(signal)
            
            # Safety check: ensure we have valid price data
            entry_price = signal.get('price_at_signal', 0)
            if entry_price <= 0:
                entry_price = 0.001  # Default minimum price
            
            self.state = TradingState(
                position_size=0.0,
                entry_price=entry_price,
                current_price=entry_price,
                max_roi=0.0,
                current_roi=0.0,
                time_held=0.0,
                features=features
            )
            
            self.current_step = 0
            return self.state
            
        except Exception as e:
            logger.error(f"❌ Failed to reset environment for episode {self.current_episode}: {e}")
            self.current_episode += 1
            return self.reset()  # Try next episode
    
    def step(self, action: Action) -> Tuple[TradingState, RewardComponents, bool, Dict]:
        """Execute action and return new state, reward, done, info"""
        
        if self.state is None:
            return None, RewardComponents(0, 0, 0, 0, 0), True, {}
        
        signal = self.historical_data[self.current_episode]
        
        # Get actual outcome from historical data
        final_roi = signal.get('final_roi', 0) if 'final_roi' in signal else 0
        max_roi = signal.get('max_roi', 0) if 'max_roi' in signal else final_roi
        was_rug = signal.get('was_major_loss', False)
        
        # Calculate position changes based on action
        old_position = self.state.position_size
        
        if action == Action.BUY and self.state.position_size < 1.0:
            self.state.position_size = min(1.0, self.state.position_size + 0.5)
        elif action == Action.SELL_PARTIAL and self.state.position_size > 0:
            self.state.position_size = max(0.0, self.state.position_size - 0.3)
        elif action == Action.SELL_ALL:
            self.state.position_size = 0.0
        # HOLD does nothing to position
        
        # Simulate price progression (simplified)
        progress = self.current_step / 20.0  # 20 steps per episode
        self.state.current_roi = final_roi * progress + max_roi * (1 - abs(progress - 0.5) * 2)
        self.state.max_roi = max(self.state.max_roi, self.state.current_roi)
        self.state.time_held = progress * 24  # Max 24 hours
        
        # Calculate reward components
        reward = self._calculate_reward(action, old_position, was_rug, final_roi, max_roi)
        
        # Episode ends after 20 steps or if position is 0
        done = self.current_step >= 19 or self.state.position_size == 0
        
        if done:
            self.current_episode += 1
        
        self.current_step += 1
        
        info = {
            'signal_name': signal.get('token_name', 'Unknown'),
            'actual_final_roi': final_roi,
            'actual_max_roi': max_roi,
            'was_rug': was_rug
        }
        
        return self.state, reward, done, info
    
    def _calculate_reward(self, action: Action, old_position: float, 
                         was_rug: bool, final_roi: float, max_roi: float) -> RewardComponents:
        """Calculate comprehensive reward based on action and outcomes"""
        
        # Base profit reward (position-weighted)
        position_change = self.state.position_size - old_position
        profit_reward = self.state.current_roi * self.state.position_size / 100.0
        
        # Drawdown penalty
        drawdown = max(0, self.state.max_roi - self.state.current_roi)
        drawdown_penalty = -drawdown * self.state.position_size / 100.0
        
        # Massive penalty for rug pulls
        rug_penalty = -5.0 * self.state.position_size if was_rug else 0.0
        
        # Timing bonus for good exits
        timing_bonus = 0.0
        if action in [Action.SELL_PARTIAL, Action.SELL_ALL] and self.state.current_roi > 20:
            timing_bonus = 0.5 * position_change  # Reward taking profits
        
        # Risk adjustment based on features
        risk_adj = -self.state.features.rug_probability * self.state.position_size
        
        return RewardComponents(
            profit_reward=profit_reward,
            drawdown_penalty=drawdown_penalty,
            rug_penalty=rug_penalty,
            timing_bonus=timing_bonus,
            risk_adjustment=risk_adj
        )

class DQNAgent:
    """Deep Q-Network agent for trading decisions"""
    
    def __init__(self, state_dim: int, action_dim: int, learning_rate: float = 0.001):
        self.state_dim = state_dim
        self.action_dim = action_dim
        self.learning_rate = learning_rate
        
        # Simple Q-table for now (can be upgraded to neural network)
        self.q_table = {}
        self.epsilon = 0.1  # Exploration rate
        self.gamma = 0.95   # Discount factor
        self.learning_rate = 0.1
        
        # Experience replay
        self.memory = []
        self.memory_size = 10000
        
    def _state_to_key(self, state: TradingState) -> str:
        """Convert state to hashable key for Q-table"""
        features = state.features
        
        # Discretize continuous features
        key_parts = [
            int(features.pump_speed * 10),
            int(features.time_of_day * 24),
            int(features.whale_involvement * 10),
            int(features.liquidity_depth * 10),
            int(features.social_score * 10),
            int(state.current_roi // 10),
            int(state.position_size * 10)
        ]
        
        return "_".join(map(str, key_parts))
    
    def get_action(self, state: TradingState, training: bool = True) -> Action:
        """Get action using epsilon-greedy policy"""
        
        if training and random.random() < self.epsilon:
            return Action(random.randint(0, 3))
        
        state_key = self._state_to_key(state)
        
        if state_key not in self.q_table:
            self.q_table[state_key] = [0.0] * 4
        
        q_values = self.q_table[state_key]
        return Action(np.argmax(q_values))
    
    def update(self, state: TradingState, action: Action, reward: RewardComponents, 
               next_state: TradingState, done: bool):
        """Update Q-values based on experience"""
        
        state_key = self._state_to_key(state)
        
        if state_key not in self.q_table:
            self.q_table[state_key] = [0.0] * 4
        
        # Calculate total reward
        total_reward = (reward.profit_reward + reward.drawdown_penalty + 
                       reward.rug_penalty + reward.timing_bonus + reward.risk_adjustment)
        
        # Q-learning update
        current_q = self.q_table[state_key][action.value]
        
        if done or next_state is None:
            target_q = total_reward
        else:
            next_state_key = self._state_to_key(next_state)
            if next_state_key not in self.q_table:
                self.q_table[next_state_key] = [0.0] * 4
            
            max_next_q = max(self.q_table[next_state_key])
            target_q = total_reward + self.gamma * max_next_q
        
        # Update Q-value
        self.q_table[state_key][action.value] += self.learning_rate * (target_q - current_q)
    
    def save_model(self, filepath: str):
        """Save the trained model"""
        try:
            # Ensure directory exists
            from pathlib import Path
            Path(filepath).parent.mkdir(parents=True, exist_ok=True)
            
            with open(filepath, 'wb') as f:
                pickle.dump({
                    'q_table': self.q_table,
                    'epsilon': self.epsilon,
                    'learning_rate': self.learning_rate,
                    'gamma': self.gamma,
                    'state_dim': self.state_dim,
                    'action_dim': self.action_dim
                }, f)
            logger.info(f"✅ Model saved to {filepath}")
        except Exception as e:
            logger.error(f"❌ Failed to save model: {e}")
    
    def load_model(self, filepath: str) -> bool:
        """Load a trained model"""
        try:
            with open(filepath, 'rb') as f:
                model_data = pickle.load(f)
            
            # Restore model state
            self.q_table = model_data.get('q_table', {})
            self.epsilon = model_data.get('epsilon', 0.1)
            self.learning_rate = model_data.get('learning_rate', 0.1)
            self.gamma = model_data.get('gamma', 0.95)
            
            logger.info(f"✅ Model loaded from {filepath} with {len(self.q_table)} states")
            return True
            
        except FileNotFoundError:
            logger.warning(f"⚠️ Model file not found: {filepath}")
            return False
        except Exception as e:
            logger.error(f"❌ Failed to load model: {e}")
            return False
    