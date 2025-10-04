"""
AI-Driven Exit Decision Engine
Makes dynamic, contextual profit-taking decisions based on real-time analysis
"""

import logging
from typing import Dict, Any, Optional, List, Tuple
import time
import json
from dataclasses import dataclass, asdict
import os

logger = logging.getLogger(__name__)

@dataclass
class ExitDecision:
    """Represents an AI exit decision"""
    action_type: str  # 'partial', 'full', 'trail_adjust', 'hold'
    percent_to_exit: float  # 0-100
    reasoning: str
    confidence: float  # 0-1
    technical_context: Dict[str, Any]
    risk_assessment: Dict[str, Any]
    potential_upside: float
    decision_timestamp: float
    
class TechnicalContextAggregator:
    """Aggregates technical indicators and market context"""
    
    def __init__(self):
        self.logger = logger
        
    def get_technical_context(self, token_data: Dict[str, Any], tracking_state) -> Dict[str, Any]:
        """Get comprehensive technical context for decision making"""
        try:
            current_roi = tracking_state.current_roi_pct
            max_roi = tracking_state.max_roi_pct
            drawdown_from_peak = tracking_state.drawdown_from_peak_pct
            time_in_trade = (time.time() - tracking_state.entry_time) / 3600  # hours
            
            # Technical indicators
            context = {
                # Performance metrics
                'current_roi': current_roi,
                'max_roi_achieved': max_roi,
                'drawdown_from_peak': drawdown_from_peak,
                'time_in_trade_hours': time_in_trade,
                
                # Trend analysis
                'trend_direction': token_data.get('chart_trend', 'unknown'),
                'trend_strength': self._assess_trend_strength(token_data),
                'momentum_score': self._calculate_momentum_score(token_data, tracking_state),
                
                # Risk factors
                'volatility_regime': self._assess_volatility_regime(tracking_state),
                'reversal_signals': self._detect_reversal_signals(token_data, tracking_state),
                'resistance_proximity': self._check_resistance_proximity(current_roi, max_roi),
                
                # Market structure
                'volume_profile': self._analyze_volume_profile(token_data),
                'liquidity_health': self._assess_liquidity_health(token_data),
                'social_momentum': token_data.get('social_score', 0),
                
                # Position context
                'profit_velocity': self._calculate_profit_velocity(tracking_state),
                'time_decay_factor': self._calculate_time_decay(time_in_trade)
            }
            
            return context
            
        except Exception as e:
            logger.error(f"Error getting technical context: {e}")
            return {'error': str(e), 'current_roi': 0}
    
    def _assess_trend_strength(self, token_data: Dict[str, Any]) -> float:
        """Assess trend strength (0-1)"""
        chart_score = token_data.get('chart_score', 0)
        if chart_score is None:
            return 0.5
        
        # Normalize chart score to 0-1
        normalized = max(0, min(1, (chart_score + 5) / 10))  # -5 to 5 -> 0 to 1
        return normalized
    
    def _calculate_momentum_score(self, token_data: Dict[str, Any], tracking_state) -> float:
        """Calculate momentum score based on recent performance"""
        try:
            current_roi = tracking_state.current_roi_pct
            max_roi = tracking_state.max_roi_pct
            
            # Recent momentum = how close we are to recent peak
            if max_roi > 0:
                momentum = current_roi / max_roi
            else:
                momentum = 0.5
                
            # Adjust for volume activity
            volume_mc_ratio = token_data.get('volume_mc_ratio', 0)
            if volume_mc_ratio > 2:  # High activity
                momentum *= 1.2
            elif volume_mc_ratio < 0.5:  # Low activity
                momentum *= 0.8
                
            return max(0, min(1, momentum))
            
        except Exception:
            return 0.5
    
    def _assess_volatility_regime(self, tracking_state) -> str:
        """Assess current volatility regime"""
        drawdown = abs(tracking_state.drawdown_from_peak_pct)
        
        if drawdown < 5:
            return 'low'
        elif drawdown < 15:
            return 'moderate' 
        else:
            return 'high'
    
    def _detect_reversal_signals(self, token_data: Dict[str, Any], tracking_state) -> Dict[str, Any]:
        """Detect potential trend reversal signals"""
        signals = {
            'bearish_signals': 0,
            'bullish_signals': 0,
            'reversal_risk': 'low'
        }
        
        try:
            # Check drawdown from peak
            drawdown = tracking_state.drawdown_from_peak_pct
            if drawdown > 20:
                signals['bearish_signals'] += 2
            elif drawdown > 10:
                signals['bearish_signals'] += 1
                
            # Check trend direction vs ROI
            trend = token_data.get('chart_trend', 'unknown')
            current_roi = tracking_state.current_roi_pct
            
            if trend == 'bearish' and current_roi > 20:
                signals['bearish_signals'] += 2
            elif trend == 'death_spiral':
                signals['bearish_signals'] += 3
            elif trend == 'bullish':
                signals['bullish_signals'] += 1
                
            # Assess overall reversal risk
            total_bearish = signals['bearish_signals']
            if total_bearish >= 3:
                signals['reversal_risk'] = 'high'
            elif total_bearish >= 2:
                signals['reversal_risk'] = 'moderate'
            else:
                signals['reversal_risk'] = 'low'
                
        except Exception as e:
            logger.error(f"Error detecting reversal signals: {e}")
            
        return signals
    
    def _check_resistance_proximity(self, current_roi: float, max_roi: float) -> str:
        """Check proximity to resistance levels"""
        if current_roi >= 180:  # Near 200% (3x)
            return 'major_resistance'
        elif current_roi >= 80:   # Near 100% (2x)
            return 'significant_resistance'
        elif current_roi >= 45:  # Near 50%
            return 'minor_resistance'
        else:
            return 'clear'
    
    def _analyze_volume_profile(self, token_data: Dict[str, Any]) -> str:
        """Analyze volume profile"""
        volume_mc_ratio = token_data.get('volume_mc_ratio', 0)
        
        if volume_mc_ratio > 3:
            return 'explosive'
        elif volume_mc_ratio > 1.5:
            return 'high'
        elif volume_mc_ratio > 0.5:
            return 'moderate'
        else:
            return 'low'
    
    def _assess_liquidity_health(self, token_data: Dict[str, Any]) -> str:
        """Assess liquidity health"""
        liquidity = token_data.get('liquidity', 0)
        market_cap = token_data.get('market_cap', 1)
        
        if liquidity > 0:
            ratio = liquidity / market_cap
            if ratio > 0.3:
                return 'excellent'
            elif ratio > 0.15:
                return 'good'
            elif ratio > 0.05:
                return 'fair'
            else:
                return 'poor'
        return 'unknown'
    
    def _calculate_profit_velocity(self, tracking_state) -> float:
        """Calculate how fast profits are being made"""
        try:
            time_hours = (time.time() - tracking_state.entry_time) / 3600
            if time_hours > 0:
                return tracking_state.current_roi_pct / time_hours
            return 0
        except:
            return 0
    
    def _calculate_time_decay(self, time_hours: float) -> float:
        """Calculate time decay factor (opportunity cost)"""
        # After 24 hours, opportunity cost increases
        if time_hours > 24:
            return 1.0 + (time_hours - 24) / 24 * 0.1
        return 1.0

class AIExitDecisionEngine:
    """Main AI decision engine for exit strategies"""
    
    def __init__(self):
        self.logger = logger
        self.context_aggregator = TechnicalContextAggregator()
        self.decisions_history = []
        self.load_historical_decisions()
        
    def make_exit_decision(self, token_data: Dict[str, Any], tracking_state) -> ExitDecision:
        """Make intelligent exit decision based on current context"""
        try:
            # 🚨 CRITICAL RUG KILL-SWITCH 🚨
            # Check for liquidity removal (rug pull) before any analysis
            current_liquidity = token_data.get('liquidity', 0)
            if current_liquidity == 0:
                logger.error(f"🚨 RUG PULL DETECTED: {token_data.get('name', 'Unknown')} has ZERO liquidity!")
                logger.error(f"🚨 EMERGENCY EXIT: Overriding all AI decisions - immediate exit required")
                return ExitDecision(
                    action_type='emergency_rug_exit',
                    percent_to_exit=100.0,
                    reasoning='🚨 CRITICAL RUG PULL ALERT: Liquidity removed ($0) - immediate exit required. Token is no longer tradeable.',
                    confidence=1.0,
                    technical_context={'emergency': True, 'liquidity': 0, 'rug_detected': True},
                    risk_assessment={'risk_level': 'CRITICAL', 'rug_pull': True},
                    potential_upside=0.0,
                    decision_timestamp=time.time()
                )
            
            # Additional safety check for very low liquidity
            if current_liquidity > 0 and current_liquidity < 5000:
                logger.warning(f"⚠️ LOW LIQUIDITY WARNING: {token_data.get('name', 'Unknown')} liquidity: ${current_liquidity:,.0f}")
                # Continue with analysis but flag as high risk
            
            # Get technical context
            context = self.context_aggregator.get_technical_context(token_data, tracking_state)
            
            # Analyze potential actions
            potential_actions = self._evaluate_potential_actions(context, tracking_state)
            
            # Select best action
            best_action = self._select_best_action(potential_actions, context)
            
            # Create decision
            decision = ExitDecision(
                action_type=best_action['type'],
                percent_to_exit=best_action['percent'],
                reasoning=best_action['reasoning'],
                confidence=best_action['confidence'],
                technical_context=context,
                risk_assessment=best_action['risk_assessment'],
                potential_upside=best_action['upside_potential'],
                decision_timestamp=time.time()
            )
            
            # Log decision for learning
            self._log_decision(decision, token_data, tracking_state)
            
            return decision
            
        except Exception as e:
            logger.error(f"Error making exit decision: {e}")
            return self._create_hold_decision(f"Error in decision making: {e}")
    
    def _evaluate_potential_actions(self, context: Dict[str, Any], tracking_state) -> List[Dict[str, Any]]:
        """Evaluate all potential actions"""
        actions = []
        current_roi = context.get('current_roi', 0)
        
        # Action 1: Hold (default)
        hold_score = self._score_hold_action(context, tracking_state)
        actions.append({
            'type': 'hold',
            'percent': 0,
            'score': hold_score,
            'reasoning': self._generate_hold_reasoning(context),
            'confidence': hold_score,
            'risk_assessment': {'risk_level': 'moderate'},
            'upside_potential': context.get('momentum_score', 0.5)
        })
        
        # Action 2: Partial exit (20-60%)
        # 🚨 CRITICAL FIX: Lower threshold to 15% to catch more profit opportunities
        if current_roi > 15:  # Consider partial exits earlier
            partial_score = self._score_partial_exit(context, tracking_state)
            percent = self._calculate_optimal_partial_percent(context)
            actions.append({
                'type': 'partial',
                'percent': percent,
                'score': partial_score,
                'reasoning': self._generate_partial_exit_reasoning(context, percent),
                'confidence': partial_score,
                'risk_assessment': self._assess_partial_exit_risk(context),
                'upside_potential': context.get('momentum_score', 0.5) * 0.7  # Reduced after partial
            })
        
        # Action 3: Full exit
        if current_roi > 10:  # Consider if reasonable profit
            full_score = self._score_full_exit(context, tracking_state)
            actions.append({
                'type': 'full',
                'percent': 100,
                'score': full_score,
                'reasoning': self._generate_full_exit_reasoning(context),
                'confidence': full_score,
                'risk_assessment': {'risk_level': 'low'},
                'upside_potential': 0
            })
        
        return actions
    
    def _score_hold_action(self, context: Dict[str, Any], tracking_state) -> float:
        """Score the hold action"""
        score = 0.5  # Base score
        current_roi = context.get('current_roi', 0)
        
        # 🚨 CRITICAL FIX: Heavily penalize holding at high ROI to trigger profit-taking
        # The goal is 30% gains - strongly encourage exits beyond that
        if current_roi > 100:  # 2x gains
            score -= 0.5  # Strong penalty for holding at 100%+ ROI
        elif current_roi > 60:  # 60%+ gains
            score -= 0.35  # Heavy penalty
        elif current_roi > 40:  # 40%+ gains  
            score -= 0.25  # Moderate penalty
        elif current_roi > 25:  # 25%+ gains (near target)
            score -= 0.15  # Light penalty
        
        # Positive factors for holding (reduced weight)
        momentum = context.get('momentum_score', 0.5)
        trend_strength = context.get('trend_strength', 0.5)
        
        # Reduce momentum/trend influence when profitable
        momentum_weight = 0.2 if current_roi > 30 else 0.3
        trend_weight = 0.1 if current_roi > 30 else 0.2
        
        score += momentum * momentum_weight
        score += trend_strength * trend_weight
        
        # Negative factors
        reversal_risk = context.get('reversal_signals', {}).get('reversal_risk', 'low')
        if reversal_risk == 'high':
            score -= 0.4
        elif reversal_risk == 'moderate':
            score -= 0.2
            
        # Resistance proximity
        resistance = context.get('resistance_proximity', 'clear')
        if resistance == 'major_resistance':
            score -= 0.3
        elif resistance == 'significant_resistance':
            score -= 0.1
        
        return max(0, min(1, score))
    
    def _score_partial_exit(self, context: Dict[str, Any], tracking_state) -> float:
        """Score partial exit action"""
        score = 0.7  # 🚨 CRITICAL FIX: Start higher to favor profit-taking
        
        current_roi = context.get('current_roi', 0)
        
        # 🚨 CRITICAL FIX: Aggressively increase score at target ROI levels
        # Goal is 30% gains - strongly encourage exits at/above that level
        if current_roi > 100:  # 2x gains - VERY attractive for partial exit
            score += 0.3
        elif current_roi > 60:  # 60%+ gains - highly attractive
            score += 0.25
        elif current_roi > 40:  # 40%+ gains - attractive
            score += 0.2
        elif current_roi > 25:  # 25%+ gains (near 30% target) - moderately attractive
            score += 0.15
        elif current_roi > 20:  # 20%+ gains - somewhat attractive
            score += 0.1
            
        # Risk factors increase partial exit attractiveness  
        reversal_risk = context.get('reversal_signals', {}).get('reversal_risk', 'low')
        if reversal_risk == 'high':
            score += 0.3
        elif reversal_risk == 'moderate':
            score += 0.15
            
        # Volatility increases partial exit appeal
        volatility = context.get('volatility_regime', 'low')
        if volatility == 'high':
            score += 0.2
        elif volatility == 'moderate':
            score += 0.1
        
        return max(0, min(1, score))
    
    def _score_full_exit(self, context: Dict[str, Any], tracking_state) -> float:
        """Score full exit action"""
        score = 0.3  # Conservative base
        current_roi = context.get('current_roi', 0)
        
        # 🚨 CRITICAL FIX: Boost full exit at extreme ROI levels (100%+)
        if current_roi > 150:  # 2.5x+ gains - consider full exit
            score += 0.3
        elif current_roi > 100:  # 2x gains - moderately consider full exit
            score += 0.2
        
        # Strong signals for full exit
        reversal_risk = context.get('reversal_signals', {}).get('reversal_risk', 'low')
        if reversal_risk == 'high':
            score += 0.5
            
        # Death spiral or very bearish
        trend = context.get('technical_context', {}).get('chart_trend', 'unknown')
        if trend == 'death_spiral':
            score += 0.6
        elif trend == 'bearish':
            score += 0.3
            
        # Major resistance + high ROI
        resistance = context.get('resistance_proximity', 'clear')
        if resistance == 'major_resistance' and current_roi > 150:
            score += 0.4
            
        return max(0, min(1, score))
    
    def _select_best_action(self, actions: List[Dict[str, Any]], context: Dict[str, Any]) -> Dict[str, Any]:
        """Select the best action from evaluated options"""
        current_roi = context.get('current_roi', 0)
        
        # 🚨 CRITICAL GUARANTEE: Force partial exits at target ROI levels
        # Goal is 30% gains - ensure we ALWAYS exit at/above that threshold
        if current_roi >= 30:
            # At 30%+ ROI, FORCE partial exit regardless of other factors
            partial_actions = [a for a in actions if a['type'] == 'partial']
            if partial_actions:
                logger.warning(f"🎯 FORCED PARTIAL EXIT at {current_roi:.1f}% ROI (target achieved)")
                return partial_actions[0]
        
        # At extreme ROI (80%+), strongly consider full exit
        if current_roi >= 80:
            full_actions = [a for a in actions if a['type'] == 'full']
            if full_actions:
                # Boost full exit score at extreme levels
                full_actions[0]['score'] = max(full_actions[0]['score'], 0.8)
        
        # Find action with highest score
        best_action = max(actions, key=lambda x: x['score'])
        
        # Add learning from similar historical situations
        historical_context = self._get_similar_historical_contexts(context)
        if historical_context:
            best_action = self._adjust_action_with_historical_learning(best_action, historical_context)
        
        return best_action
    
    def _calculate_optimal_partial_percent(self, context: Dict[str, Any]) -> float:
        """Calculate optimal percentage for partial exit based on dynamic conditions"""
        current_roi = context.get('current_roi', 0)
        reversal_risk = context.get('reversal_signals', {}).get('reversal_risk', 'low')
        momentum = context.get('momentum_score', 0.5)
        volatility = context.get('volatility_regime', 'low')
        resistance = context.get('resistance_proximity', 'clear')
        time_hours = context.get('time_in_trade_hours', 0)
        
        # Start with dynamic base based on ROI magnitude
        if current_roi > 200:      # >3x - be very aggressive
            base_percent = 65.0
        elif current_roi > 150:    # >2.5x - aggressive profit taking
            base_percent = 55.0
        elif current_roi > 100:    # >2x - moderate profit taking  
            base_percent = 45.0
        elif current_roi > 75:     # >1.75x - cautious profit taking
            base_percent = 35.0
        elif current_roi > 50:     # >1.5x - minimal profit taking
            base_percent = 25.0
        else:                      # <1.5x - very conservative
            base_percent = 20.0
        
        # Risk-based adjustments
        if reversal_risk == 'high':
            base_percent += 20  # Get out faster
        elif reversal_risk == 'moderate':
            base_percent += 10
        elif reversal_risk == 'low':
            base_percent -= 5   # Hold more
            
        # Momentum adjustments
        if momentum > 0.8:      # Very strong momentum
            base_percent -= 15  # Hold more, ride the wave
        elif momentum > 0.6:    # Good momentum
            base_percent -= 10
        elif momentum < 0.3:    # Weak momentum
            base_percent += 15  # Exit more
            
        # Volatility adjustments
        if volatility == 'high':
            base_percent += 10  # More volatile = take profits
        elif volatility == 'low':
            base_percent -= 5   # Stable = hold more
            
        # Resistance adjustments
        if resistance == 'major_resistance':
            base_percent += 15  # Big resistance ahead
        elif resistance == 'significant_resistance':
            base_percent += 10
            
        # Time-based adjustments (opportunity cost)
        if time_hours > 48:     # Been in trade too long
            base_percent += 10
        elif time_hours > 24:
            base_percent += 5
            
        return max(15, min(85, base_percent))
    
    def _generate_hold_reasoning(self, context: Dict[str, Any]) -> str:
        """Generate reasoning for hold decision"""
        current_roi = context.get('current_roi', 0)
        momentum = context.get('momentum_score', 0.5)
        trend_strength = context.get('trend_strength', 0.5)
        
        reasons = []
        
        if momentum > 0.7:
            reasons.append("strong momentum continues")
        if trend_strength > 0.6:
            reasons.append("trend remains strong")
        if current_roi < 30:
            reasons.append("early in potential move")
            
        if not reasons:
            reasons.append("no clear exit signals")
            
        return f"Hold position: {', '.join(reasons)}. ROI: +{current_roi:.1f}%"
    
    def _generate_partial_exit_reasoning(self, context: Dict[str, Any], percent: float) -> str:
        """Generate reasoning for partial exit"""
        current_roi = context.get('current_roi', 0)
        reversal_risk = context.get('reversal_signals', {}).get('reversal_risk', 'low')
        volatility = context.get('volatility_regime', 'low')
        resistance = context.get('resistance_proximity', 'clear')
        
        reasons = []
        
        if reversal_risk in ['moderate', 'high']:
            reasons.append(f"{reversal_risk} reversal risk")
        if volatility == 'high':
            reasons.append("high volatility regime")
        if resistance in ['significant_resistance', 'major_resistance']:
            reasons.append(f"approaching {resistance.replace('_', ' ')}")
        if current_roi > 100:
            reasons.append("substantial gains achieved")
            
        if not reasons:
            reasons.append("prudent risk management")
            
        return f"Take {percent:.0f}% profits: {', '.join(reasons)}. Current ROI: +{current_roi:.1f}%"
    
    def _generate_full_exit_reasoning(self, context: Dict[str, Any]) -> str:
        """Generate reasoning for full exit"""
        current_roi = context.get('current_roi', 0)
        reversal_risk = context.get('reversal_signals', {}).get('reversal_risk', 'low')
        
        reasons = []
        
        if reversal_risk == 'high':
            reasons.append("high reversal risk detected")
        
        chart_trend = context.get('chart_trend', 'unknown')
        if chart_trend == 'death_spiral':
            reasons.append("death spiral pattern")
        elif chart_trend == 'bearish':
            reasons.append("bearish trend confirmed")
            
        if not reasons:
            reasons.append("risk management")
            
        return f"Full exit: {', '.join(reasons)}. Final ROI: +{current_roi:.1f}%"
    
    def _assess_partial_exit_risk(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """Assess risk of partial exit"""
        momentum = context.get('momentum_score', 0.5)
        
        if momentum > 0.7:
            risk_level = 'moderate'  # Might miss more upside
        else:
            risk_level = 'low'
            
        return {
            'risk_level': risk_level,
            'upside_risk': momentum > 0.7,
            'downside_protection': True
        }
    
    def _create_hold_decision(self, reasoning: str) -> ExitDecision:
        """Create default hold decision"""
        return ExitDecision(
            action_type='hold',
            percent_to_exit=0,
            reasoning=reasoning,
            confidence=0.5,
            technical_context={},
            risk_assessment={'risk_level': 'unknown'},
            potential_upside=0.5,
            decision_timestamp=time.time()
        )
    
    def _log_decision(self, decision: ExitDecision, token_data: Dict[str, Any], tracking_state):
        """Log decision for learning"""
        try:
            decision_record = {
                'decision': asdict(decision),
                'token_context': {
                    'symbol': token_data.get('symbol', 'UNKNOWN'),
                    'address': token_data.get('address', ''),
                    'entry_price': getattr(tracking_state, 'entry_price', 0),
                    'current_price': getattr(tracking_state, 'current_price', 0),
                    'market_cap': token_data.get('current_market_cap', tracking_state.current_market_cap),  # **FIX: Use current market cap**
                    'entry_market_cap': token_data.get('entry_market_cap', tracking_state.entry_market_cap),
                    'liquidity': token_data.get('liquidity', 0)
                },
                'tracking_state': {
                    'entry_time': getattr(tracking_state, 'entry_time', 0),
                    'current_roi': getattr(tracking_state, 'current_roi_pct', 0),
                    'max_roi': getattr(tracking_state, 'max_roi_pct', 0),
                    'drawdown': getattr(tracking_state, 'drawdown_from_peak_pct', 0)
                }
            }
            
            self.decisions_history.append(decision_record)
            self._save_decisions_history()
            
            logger.info(f"🧠 AI Decision: {decision.action_type} - {decision.reasoning}")
            
        except Exception as e:
            logger.error(f"Error logging decision: {e}")
    
    def _get_similar_historical_contexts(self, current_context: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Find similar historical contexts for learning"""
        # Simplified similarity search - can be enhanced with ML techniques
        similar = []
        current_roi = current_context.get('current_roi', 0)
        
        for record in self.decisions_history[-20:]:  # Last 20 decisions
            historical_roi = record.get('tracking_state', {}).get('current_roi', 0)
            if abs(historical_roi - current_roi) < 30:  # Similar ROI range
                similar.append(record)
        
        return similar
    
    def _adjust_action_with_historical_learning(self, action: Dict[str, Any], historical_contexts: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Adjust action based on historical learning"""
        # This is where we can implement more sophisticated learning
        # For now, just log that we're considering historical context
        if historical_contexts:
            logger.info(f"🧠 Considering {len(historical_contexts)} similar historical contexts")
            
        return action
    
    def load_historical_decisions(self):
        """Load historical decisions for learning"""
        try:
            decisions_file = "data/ai_exit_decisions.json"
            if os.path.exists(decisions_file):
                with open(decisions_file, 'r') as f:
                    self.decisions_history = json.load(f)
                logger.info(f"📚 Loaded {len(self.decisions_history)} historical exit decisions")
            else:
                self.decisions_history = []
        except Exception as e:
            logger.error(f"Error loading decisions history: {e}")
            self.decisions_history = []
    
    def _save_decisions_history(self):
        """Save decisions history"""
        try:
            os.makedirs("data", exist_ok=True)
            with open("data/ai_exit_decisions.json", 'w') as f:
                # Keep only last 1000 decisions to prevent file bloat
                recent_decisions = self.decisions_history[-1000:] if len(self.decisions_history) > 1000 else self.decisions_history
                json.dump(recent_decisions, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving decisions history: {e}")

# Global instance
ai_exit_engine = AIExitDecisionEngine()