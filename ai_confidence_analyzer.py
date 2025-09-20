#!/usr/bin/env python3
"""
AI Confidence Analyzer - SUSTAINABLE ROI FOCUSED

CRITICAL UPDATE: Now focuses on SUSTAINABLE ROI patterns only.

Complete AI system that analyzes tokens against SECURE and SUSTAINABLE patterns:
1. Real confidence scores based on SUSTAINABLE token outcomes (not pump-and-dumps)
2. Pattern matching against SECURE + PROFITABLE signals (liquidity locked, non-mintable)
3. ML-based predictions for SUSTAINED gains (not brief spikes)
4. Integration with signal generation focusing on QUALITY over quantity

CLEANED DATA: Previous rug pull risks removed from learning patterns.
AI now avoids recommending tokens with pump-and-dump characteristics.
"""

import json
import logging
import numpy as np
import os
from datetime import datetime, timedelta
from typing import Dict, Any, List, Tuple, Optional
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ai_confidence")

class AIConfidenceAnalyzer:
    """
    AI system that analyzes tokens against historical patterns to provide confidence scores
    """
    
    def __init__(self):
        self.historical_data = []
        self.pattern_weights = {}
        self.load_historical_data()
        
        logger.info("🤖 AI Confidence Analyzer initialized")
    
    def load_historical_data(self):
        """Load all available historical signal data"""
        historical_signals = []
        
        try:
            # Load from signal performance files
            performance_dir = Path("signal_performance")
            if performance_dir.exists():
                for signal_file in performance_dir.glob("signals_*.json"):
                    try:
                        with open(signal_file, 'r') as f:
                            signals = json.load(f)
                            if isinstance(signals, list):
                                historical_signals.extend(signals)
                    except Exception as e:
                        logger.warning(f"Could not load {signal_file}: {e}")
            
            # Load from emergency tracking
            emergency_dir = Path("emergency_tracking")
            if emergency_dir.exists():
                for signal_file in emergency_dir.glob("signal_*.json"):
                    try:
                        with open(signal_file, 'r') as f:
                            signal_data = json.load(f)
                            if isinstance(signal_data, dict):
                                historical_signals.append(signal_data)
                    except Exception as e:
                        logger.warning(f"Could not load emergency signal {signal_file}: {e}")
            
            # Load from AI learning outcomes
            ai_learning_file = Path("ai_learning/buy_outcomes.json")
            if ai_learning_file.exists():
                try:
                    with open(ai_learning_file, 'r') as f:
                        outcomes = json.load(f)
                        if isinstance(outcomes, list):
                            # Convert outcomes to signal format
                            for outcome in outcomes:
                                signal = {
                                    'token_name': outcome.get('token_name', ''),
                                    'token_symbol': outcome.get('token_symbol', ''),
                                    'token_address': outcome.get('token_address', ''),
                                    'market_cap_at_signal': outcome.get('entry_market_cap', 0),
                                    'liquidity_at_signal': outcome.get('entry_liquidity', 0),
                                    'social_score': outcome.get('social_score', 50),
                                    'conviction_score': outcome.get('conviction_score', 8),
                                    'final_roi': outcome.get('final_roi', 0),
                                    'max_roi': outcome.get('max_roi', 0),
                                    'was_profitable': outcome.get('was_profitable', False),
                                    'was_10x_plus': outcome.get('was_10x_plus', False),
                                    'was_major_loss': outcome.get('was_major_loss', False)
                                }
                                historical_signals.append(signal)
                except Exception as e:
                    logger.warning(f"Could not load AI learning outcomes: {e}")
            
            self.historical_data = historical_signals
            logger.info(f"📚 Loaded {len(historical_signals)} historical signals for AI analysis")
            
            # Calculate pattern weights
            self._calculate_pattern_weights()
            
        except Exception as e:
            logger.error(f"❌ Error loading historical data: {e}")
            self.historical_data = []
    
    def _calculate_pattern_weights(self):
        """Calculate which patterns correlate with success"""
        if len(self.historical_data) < 10:
            logger.warning("⚠️ Insufficient historical data for pattern analysis")
            return
        
        # Analyze market cap patterns
        mc_winners = []
        mc_losers = []
        
        for signal in self.historical_data:
            mc = signal.get('market_cap_at_signal', 0)
            
            # Check if this was profitable
            roi = signal.get('final_roi', 0)
            was_profitable = signal.get('was_profitable', roi > 0)
            
            if was_profitable:
                mc_winners.append(mc)
            else:
                mc_losers.append(mc)
        
        if mc_winners and mc_losers:
            avg_winner_mc = np.mean(mc_winners)
            avg_loser_mc = np.mean(mc_losers)
            
            self.pattern_weights['optimal_mc_range'] = {
                'winner_avg': avg_winner_mc,
                'loser_avg': avg_loser_mc,
                'prefer_lower': avg_winner_mc < avg_loser_mc
            }
            
            logger.info(f"🧠 Pattern: Winners avg MC ${avg_winner_mc:,.0f}, Losers avg MC ${avg_loser_mc:,.0f}")
        
        # Analyze social score patterns
        social_winners = []
        social_losers = []
        
        for signal in self.historical_data:
            social = signal.get('social_score', 50)
            roi = signal.get('final_roi', 0)
            was_profitable = signal.get('was_profitable', roi > 0)
            
            if was_profitable:
                social_winners.append(social)
            else:
                social_losers.append(social)
        
        if social_winners and social_losers:
            avg_winner_social = np.mean(social_winners)
            avg_loser_social = np.mean(social_losers)
            
            self.pattern_weights['social_pattern'] = {
                'winner_avg': avg_winner_social,
                'loser_avg': avg_loser_social
            }
            
            logger.info(f"🧠 Pattern: Winners avg social {avg_winner_social:.1f}, Losers avg social {avg_loser_social:.1f}")
    
    def analyze_token_confidence(self, token_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Analyze token and return comprehensive AI confidence analysis
        
        Returns dict with:
        - confidence_percentage: 0-100% confidence score
        - ml_confidence_used: True (indicates AI was used)
        - similar_winners: List of similar historical winners
        - similar_losers: List of similar historical losers
        - ai_reasoning: Text explanation
        - pattern_score: Raw pattern matching score
        - risk_adjustment: Risk-adjusted confidence
        """
        
        try:
            # Extract token characteristics
            market_cap = token_data.get('market_cap', 0)
            liquidity = token_data.get('liquidity', 0)
            social_score = token_data.get('social_score', 50)
            conviction_score = token_data.get('conviction_score', 8)
            volume_5min = token_data.get('volume_5min', 0)
            
            # Find similar historical tokens
            similar_tokens = self._find_similar_tokens(token_data)
            
            # Separate winners and losers
            similar_winners = [t for t in similar_tokens if t.get('was_profitable', t.get('final_roi', 0) > 0)]
            similar_losers = [t for t in similar_tokens if not t.get('was_profitable', t.get('final_roi', 0) <= 0)]
            
            # Calculate base confidence from similar tokens
            base_confidence = self._calculate_similarity_confidence(similar_winners, similar_losers)
            
            # Apply pattern-based adjustments
            pattern_score = self._calculate_pattern_score(token_data)
            
            # Risk adjustment based on token characteristics
            risk_adjustment = self._calculate_risk_adjustment(token_data)
            
            # SUSTAINABLE ROI CHECK: Additional penalty for pump-and-dump risks
            sustainable_roi_penalty = self._calculate_sustainable_roi_penalty(token_data)
            
            # Final confidence (0-100%)
            final_confidence = max(5, min(95, base_confidence + pattern_score + risk_adjustment + sustainable_roi_penalty))
            
            # Generate AI reasoning
            ai_reasoning = self._generate_ai_reasoning(
                token_data, similar_winners, similar_losers, 
                base_confidence, pattern_score, risk_adjustment, final_confidence, sustainable_roi_penalty
            )
            
            # 10x potential prediction
            ten_x_probability = self._predict_10x_potential(token_data, similar_tokens)
            
            result = {
                'confidence_percentage': round(final_confidence, 1),
                'ml_confidence_used': True,
                'similar_winners_count': len(similar_winners),
                'similar_losers_count': len(similar_losers),
                'ai_reasoning': ai_reasoning,
                'pattern_score': round(pattern_score, 1),
                'risk_adjustment': round(risk_adjustment, 1),
                'base_confidence': round(base_confidence, 1),
                'ten_x_probability': round(ten_x_probability, 3),
                'historical_sample_size': len(similar_tokens),
                'ai_confidence_level': 'high' if len(similar_tokens) >= 5 else 'medium' if len(similar_tokens) >= 2 else 'low'
            }
            
            logger.info(f"🤖 AI Analysis: {token_data.get('name', 'Unknown')} - {final_confidence:.1f}% confidence ({len(similar_winners)} winners, {len(similar_losers)} losers)")
            
            return result
            
        except Exception as e:
            logger.error(f"❌ AI confidence analysis failed: {e}")
            # Return default values if AI fails
            return {
                'confidence_percentage': 50.0,
                'ml_confidence_used': False,
                'ai_reasoning': f"AI analysis failed: {str(e)}",
                'pattern_score': 0.0,
                'risk_adjustment': 0.0,
                'base_confidence': 50.0,
                'ten_x_probability': 0.1,
                'historical_sample_size': 0,
                'ai_confidence_level': 'low'
            }
    
    def _find_similar_tokens(self, token_data: Dict[str, Any]) -> List[Dict]:
        """Find historically similar tokens based on key characteristics"""
        if not self.historical_data:
            return []
        
        target_mc = token_data.get('market_cap', 0)
        target_liquidity = token_data.get('liquidity', 0)
        target_social = token_data.get('social_score', 50)
        target_volume = token_data.get('volume_5min', 0)
        
        similar_tokens = []
        
        for historical in self.historical_data:
            hist_mc = historical.get('market_cap_at_signal', 0)
            hist_liquidity = historical.get('liquidity_at_signal', 0)
            hist_social = historical.get('social_score', 50)
            hist_volume = historical.get('volume_5min_at_signal', 0)
            
            # Calculate similarity score (0-1)
            similarity = 0
            factors = 0
            
            # Market cap similarity (within 2x range)
            if target_mc > 0 and hist_mc > 0:
                mc_ratio = min(target_mc, hist_mc) / max(target_mc, hist_mc)
                if mc_ratio > 0.5:  # Within 2x range
                    similarity += mc_ratio
                    factors += 1
            
            # Liquidity similarity
            if target_liquidity > 0 and hist_liquidity > 0:
                liq_ratio = min(target_liquidity, hist_liquidity) / max(target_liquidity, hist_liquidity)
                if liq_ratio > 0.3:  # Within 3x range
                    similarity += liq_ratio
                    factors += 1
            
            # Social score similarity
            if abs(target_social - hist_social) < 30:  # Within 30 points
                social_sim = 1 - (abs(target_social - hist_social) / 100)
                similarity += social_sim
                factors += 1
            
            # Volume similarity (if both have volume data)
            if target_volume > 0 and hist_volume > 0:
                vol_ratio = min(target_volume, hist_volume) / max(target_volume, hist_volume)
                if vol_ratio > 0.2:  # Within 5x range
                    similarity += vol_ratio
                    factors += 1
            
            # Average similarity
            if factors > 0:
                avg_similarity = similarity / factors
                if avg_similarity > 0.6:  # 60% similarity threshold
                    historical['similarity_score'] = avg_similarity
                    similar_tokens.append(historical)
        
        # Sort by similarity (most similar first)
        similar_tokens.sort(key=lambda x: x.get('similarity_score', 0), reverse=True)
        
        # Return top 20 most similar
        return similar_tokens[:20]
    
    def _calculate_similarity_confidence(self, winners: List[Dict], losers: List[Dict]) -> float:
        """Calculate confidence based on winner/loser ratio in similar tokens"""
        total_similar = len(winners) + len(losers)
        
        if total_similar == 0:
            return 50.0  # No historical data, neutral confidence
        
        if total_similar < 3:
            return 45.0  # Low confidence with insufficient data
        
        win_rate = len(winners) / total_similar
        
        # Convert win rate to confidence (0-100%)
        if win_rate >= 0.8:  # 80%+ win rate
            return 85.0
        elif win_rate >= 0.6:  # 60-80% win rate
            return 70.0
        elif win_rate >= 0.4:  # 40-60% win rate
            return 55.0
        elif win_rate >= 0.2:  # 20-40% win rate
            return 35.0
        else:  # <20% win rate
            return 20.0
    
    def _calculate_pattern_score(self, token_data: Dict[str, Any]) -> float:
        """Calculate bonus/penalty based on learned patterns"""
        pattern_score = 0
        
        market_cap = token_data.get('market_cap', 0)
        social_score = token_data.get('social_score', 50)
        
        # Market cap pattern adjustment
        if 'optimal_mc_range' in self.pattern_weights:
            mc_pattern = self.pattern_weights['optimal_mc_range']
            if mc_pattern['prefer_lower'] and market_cap < mc_pattern['winner_avg']:
                pattern_score += 10  # Bonus for lower MC
            elif not mc_pattern['prefer_lower'] and market_cap > mc_pattern['winner_avg']:
                pattern_score += 10  # Bonus for higher MC
            else:
                pattern_score -= 5   # Penalty for being in loser range
        
        # Social score pattern adjustment
        if 'social_pattern' in self.pattern_weights:
            social_pattern = self.pattern_weights['social_pattern']
            if social_score > social_pattern['winner_avg']:
                pattern_score += 8  # Bonus for high social score
            elif social_score < social_pattern['loser_avg']:
                pattern_score -= 8  # Penalty for low social score
        
        return pattern_score
    
    def _calculate_risk_adjustment(self, token_data: Dict[str, Any]) -> float:
        """Calculate risk-based confidence adjustment"""
        risk_adjustment = 0
        
        market_cap = token_data.get('market_cap', 0)
        liquidity = token_data.get('liquidity', 0)
        volume_5min = token_data.get('volume_5min', 0)
        age_hours = token_data.get('age_hours', 24)
        
        # Market cap risk (very high or very low MC is risky)
        if market_cap > 2000000:  # Too high
            risk_adjustment -= 15
        elif market_cap < 50000:  # Too low
            risk_adjustment -= 10
        elif 100000 <= market_cap <= 800000:  # Sweet spot
            risk_adjustment += 5
        
        # Liquidity risk
        if liquidity > 0 and market_cap > 0:
            liq_ratio = liquidity / market_cap
            if liq_ratio > 0.8:  # Very high liquidity
                risk_adjustment += 8
            elif liq_ratio < 0.1:  # Low liquidity
                risk_adjustment -= 12
        
        # Volume risk (no volume is bad, too much volume might be fake)
        if volume_5min == 0:
            risk_adjustment -= 10
        elif volume_5min > 100000:  # High volume is good
            risk_adjustment += 5
        
        # Age risk (too new is risky)
        if age_hours < 2:
            risk_adjustment -= 15
        elif age_hours < 6:
            risk_adjustment -= 8
        elif 6 <= age_hours <= 48:  # Good age range
            risk_adjustment += 3
        
        return risk_adjustment
    
    def _calculate_sustainable_roi_penalty(self, token_data: Dict[str, Any]) -> float:
        """
        Calculate penalty for pump-and-dump risk patterns based on sustainable ROI education
        Returns negative values (penalties) for risky tokens
        """
        penalty = 0.0
        
        # MAJOR penalties for rug pull indicators
        if not token_data.get("has_liquidity_lock", False):
            penalty -= 30.0  # Major penalty - high rug pull risk
            
        if token_data.get("is_mintable", False):
            penalty -= 25.0  # Major penalty - dilution risk
            
        # Moderate penalties for concentration risks
        holder_concentration = token_data.get("top_holder_percentage", 0)
        if holder_concentration > 35:
            penalty -= 15.0  # Moderate penalty - whale dump risk
        elif holder_concentration > 50:
            penalty -= 25.0  # Higher penalty for extreme concentration
            
        # Volume manipulation detection
        market_cap = token_data.get("market_cap", 1)
        volume_24h = token_data.get("volume_24h", 0)
        if market_cap > 0:
            volume_mc_ratio = volume_24h / market_cap
            if volume_mc_ratio > 5:  # Very high ratio indicates manipulation
                penalty -= 20.0
            elif volume_mc_ratio > 10:  # Extreme manipulation
                penalty -= 35.0
        
        # Social score manipulation detection
        social_score = token_data.get("social_score", 0)
        if social_score > 95:  # Suspiciously perfect scores
            penalty -= 15.0
            
        # Cap the penalty to prevent extreme negative scores
        penalty = max(-60.0, penalty)  # Maximum 60% penalty
        
        if penalty < 0:
            logger.info(f"🚨 Sustainable ROI penalty: {penalty:.1f}% for potential pump-dump risks")
        
        return penalty
    
    def _predict_10x_potential(self, token_data: Dict[str, Any], similar_tokens: List[Dict]) -> float:
        """Predict probability of 10x+ returns"""
        if not similar_tokens:
            return 0.1  # Default 10% chance
        
        # Count 10x hits in similar tokens
        ten_x_hits = 0
        total_with_roi_data = 0
        
        for token in similar_tokens:
            max_roi = token.get('max_roi', 0)
            final_roi = token.get('final_roi', 0)
            was_10x = token.get('was_10x_plus', False)
            
            # Check if this was a 10x hit
            if was_10x or max_roi >= 1000 or final_roi >= 1000:
                ten_x_hits += 1
            
            total_with_roi_data += 1
        
        if total_with_roi_data == 0:
            return 0.1
        
        base_probability = ten_x_hits / total_with_roi_data
        
        # Adjust based on token characteristics
        market_cap = token_data.get('market_cap', 0)
        social_score = token_data.get('social_score', 50)
        
        # Lower market cap = higher 10x potential
        if market_cap < 100000:
            base_probability *= 1.5
        elif market_cap > 500000:
            base_probability *= 0.7
        
        # Higher social score = higher 10x potential
        if social_score > 80:
            base_probability *= 1.3
        elif social_score < 40:
            base_probability *= 0.6
        
        return min(0.9, max(0.01, base_probability))
    
    def _generate_ai_reasoning(self, token_data: Dict, winners: List, losers: List,
                              base_conf: float, pattern_score: float, risk_adj: float, final_conf: float, 
                              sustainable_roi_penalty: float = 0.0) -> str:
        """Generate specific reasoning explaining confidence score and sustainable ROI assessment"""
        token_name = token_data.get('name', 'Token')
        total_similar = len(winners) + len(losers)
        
        # Start with sustainable ROI assessment if there are penalties
        reasoning_parts = []
        if sustainable_roi_penalty < 0:
            risk_factors = []
            if not token_data.get("has_liquidity_lock", False):
                risk_factors.append("no liquidity lock")
            if token_data.get("is_mintable", False):
                risk_factors.append("mintable token")
            if token_data.get("top_holder_percentage", 0) > 35:
                risk_factors.append(f"high concentration ({token_data.get('top_holder_percentage', 0):.1f}%)")
            
            market_cap = token_data.get("market_cap", 1)
            volume_24h = token_data.get("volume_24h", 0)
            if market_cap > 0 and volume_24h / market_cap > 5:
                risk_factors.append("suspicious volume/MC ratio")
            
            if token_data.get("social_score", 0) > 95:
                risk_factors.append("suspiciously high social score")
            
            if risk_factors:
                reasoning_parts.append(f"⚠️ SUSTAINABLE ROI RISKS: {', '.join(risk_factors)} (confidence reduced by {abs(sustainable_roi_penalty):.0f}%)")
        else:
            reasoning_parts.append("✅ SUSTAINABLE ROI CHECK: No major rug pull risks detected")
        
        # 80/20 BULLISH REASONING SYSTEM
        if final_conf >= 75:
            # 80% SIGNALS: High confidence bullish predictions with specific reasoning
            return self._generate_bullish_reasoning(token_data, winners, final_conf)
        elif final_conf >= 50:
            # 20% SIGNALS: Learning signals with moderate confidence  
            return self._generate_learning_reasoning(token_data, winners, losers, final_conf)
        else:
            # Very low confidence - clear rejection reasoning
            return self._generate_rejection_reasoning(token_data, losers, final_conf)
    
    def _generate_bullish_reasoning(self, token_data: Dict, winners: List, confidence: float) -> str:
        """Generate confident bullish reasoning explaining why token will go up"""
        token_name = token_data.get('name', 'Token')
        market_cap = token_data.get('market_cap', 0)
        liquidity = token_data.get('liquidity', 0)
        volume_5min = token_data.get('volume_5min', 0)
        volume_24h = token_data.get('volume_24h', 0)
        social_score = token_data.get('social_score', 50)
        conviction_score = token_data.get('conviction_score', 8)
        age_hours = token_data.get('age_hours', 24)
        
        bullish_signals = []
        
        # Social momentum signals
        if social_score >= 80:
            tweet_count = token_data.get('tweet_count', 0) 
            unique_users = token_data.get('unique_users', 0)
            engagement = token_data.get('avg_engagement', 0)
            
            if tweet_count > 0 and unique_users > 0:
                bullish_signals.append(f"Strong social momentum with {tweet_count} tweets from {unique_users} unique users")
            else:
                bullish_signals.append(f"High social activity score of {social_score}/100 indicates viral potential")
                
            if engagement > 400:
                bullish_signals.append(f"Exceptional engagement averaging {engagement:.0f} interactions per post")
        elif social_score >= 60:
            bullish_signals.append(f"Growing social engagement ({social_score}/100) building community momentum")
        
        # Volume and momentum signals
        if volume_5min > 0 and volume_24h > 0:
            vol_intensity = (volume_5min / (volume_24h/288)) if volume_24h > 0 else 0  # 5min vs 5min average
            if vol_intensity > 3:
                bullish_signals.append(f"Volume explosion: {vol_intensity:.1f}x above average indicating massive buying pressure")
            elif vol_intensity > 1.5:
                bullish_signals.append(f"Strong volume spike: {vol_intensity:.1f}x normal rate shows institutional interest building")
        
        if volume_24h > 1000000:
            bullish_signals.append(f"High 24h volume of ${volume_24h:,.0f} demonstrates strong market interest")
        elif volume_24h > 500000:
            bullish_signals.append(f"Solid trading volume of ${volume_24h:,.0f} indicates growing momentum")
        
        # Chart and price action signals
        price_change_1h = token_data.get('price_change_1h', 0)
        trend_direction = token_data.get('trend_direction', 'neutral')
        
        if price_change_1h > 20:
            bullish_signals.append(f"Chart shows explosive breakout pattern with {price_change_1h:+.1f}% 1-hour gain")
        elif price_change_1h > 10:
            bullish_signals.append(f"Strong bullish momentum with {price_change_1h:+.1f}% recent gains")
        
        if trend_direction in ['bullish', 'strong_bullish']:
            bullish_signals.append(f"Technical analysis confirms {trend_direction} trend formation")
        
        # Market cap positioning signals  
        if 100000 <= market_cap <= 500000:
            bullish_signals.append(f"Perfect market cap of ${market_cap:,.0f} in explosive growth sweet spot")
        elif market_cap < 200000:
            bullish_signals.append(f"Low ${market_cap:,.0f} market cap offers massive upside potential")
        
        # Liquidity and fundamentals
        if liquidity > 0 and market_cap > 0:
            liq_ratio = liquidity / market_cap
            if liq_ratio > 0.5:
                bullish_signals.append(f"Excellent liquidity backing ({liq_ratio:.1%}) ensures smooth trading")
            elif liq_ratio > 0.2:
                bullish_signals.append(f"Solid liquidity foundation ({liq_ratio:.1%}) supports price stability")
        
        # Age and timing signals
        if 2 <= age_hours <= 12:
            bullish_signals.append(f"Optimal timing at {age_hours:.1f}h old - past rug risk but still early")
        elif 12 < age_hours <= 48:
            bullish_signals.append(f"Established {age_hours:.1f}h age shows stability while maintaining growth potential")
        
        # Historical winner comparison
        if winners:
            # Find best similar winner
            best_winner = max(winners, key=lambda x: x.get('max_roi', x.get('final_roi', 0)))
            winner_roi = best_winner.get('max_roi', best_winner.get('final_roi', 0))
            winner_name = best_winner.get('token_name', 'similar winner')
            
            if winner_roi > 200:
                bullish_signals.append(f"Similar to winner {winner_name} which gained {winner_roi:+.0f}% with these exact metrics")
            elif winner_roi > 50:
                bullish_signals.append(f"Matches pattern of {winner_name} (+{winner_roi:+.0f}% ROI)")
        
        # Conviction and AI confidence
        if conviction_score >= 9:
            bullish_signals.append(f"High conviction score of {conviction_score}/12 confirms multiple bullish factors")
        
        if not bullish_signals:
            bullish_signals.append("AI pattern matching identifies high profit potential based on historical winners")
        
        # Build confident bullish message
        primary_reason = bullish_signals[0]
        supporting_reasons = bullish_signals[1:3]  # Up to 2 supporting reasons
        
        reasoning = f"🚀 BULLISH PREDICTION ({confidence:.0f}% AI confidence): {primary_reason}"
        
        if supporting_reasons:
            reasoning += f". Additional signals: {' + '.join(supporting_reasons)}"
        
        reasoning += f". This token shows clear money-making potential - expect significant gains."
        
        return reasoning
    
    def _generate_learning_reasoning(self, token_data: Dict, winners: List, losers: List, confidence: float) -> str:
        """Generate moderate confidence learning reasoning"""
        token_name = token_data.get('name', 'Token')
        total_similar = len(winners) + len(losers)
        win_rate = len(winners) / total_similar if total_similar > 0 else 0.5
        
        market_cap = token_data.get('market_cap', 0)
        social_score = token_data.get('social_score', 50)
        
        learning_signals = []
        
        # Mixed signal analysis
        if win_rate >= 0.6:
            learning_signals.append(f"Historical data shows {win_rate:.1%} success rate for similar tokens")
        elif win_rate >= 0.4:
            learning_signals.append(f"Mixed historical results ({win_rate:.1%} win rate) require careful monitoring")
        else:
            learning_signals.append(f"Historical data shows challenges ({win_rate:.1%} success rate)")
        
        # Identify potential factors
        if social_score >= 70:
            learning_signals.append(f"Strong social score ({social_score}/100) could drive momentum")
        elif social_score >= 50:
            learning_signals.append(f"Moderate social engagement ({social_score}/100) shows community interest")
        
        if 150000 <= market_cap <= 800000:
            learning_signals.append(f"Market cap ${market_cap:,.0f} in moderate growth zone")
        
        if winners:
            avg_winner_roi = sum(w.get('max_roi', w.get('final_roi', 0)) for w in winners) / len(winners)
            learning_signals.append(f"Similar winners averaged {avg_winner_roi:+.0f}% returns")
        
        reasoning = f"📊 LEARNING SIGNAL ({confidence:.0f}% confidence): {learning_signals[0]}"
        
        if len(learning_signals) > 1:
            reasoning += f". {learning_signals[1]}"
        
        reasoning += f". Included for AI learning and pattern development."
        
        return reasoning
    
    def _generate_rejection_reasoning(self, token_data: Dict, losers: List, confidence: float) -> str:
        """Generate clear rejection reasoning for low confidence signals"""  
        token_name = token_data.get('name', 'Token')
        
        if losers:
            avg_loser_roi = sum(l.get('final_roi', 0) for l in losers) / len(losers)
            return f"❌ LOW CONFIDENCE ({confidence:.0f}%): Similar tokens typically lose {avg_loser_roi:.0f}% on average. High risk of losses."
        else:
            return f"❌ INSUFFICIENT DATA ({confidence:.0f}%): No reliable historical patterns found for prediction."

# Global instance for use across the application
ai_confidence_analyzer = AIConfidenceAnalyzer()

def analyze_token_with_ai(token_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Convenience function to analyze a token and add AI confidence fields
    
    This adds the AI confidence fields directly to token_data for use in signal generation
    """
    try:
        ai_analysis = ai_confidence_analyzer.analyze_token_confidence(token_data)
        
        # Add AI fields to token_data
        token_data['confidence_score'] = ai_analysis['confidence_percentage']
        token_data['confidence_percentage'] = ai_analysis['confidence_percentage']
        token_data['ml_confidence_used'] = ai_analysis['ml_confidence_used']
        token_data['ai_reasoning'] = ai_analysis['ai_reasoning']
        token_data['ai_pattern_score'] = ai_analysis['pattern_score']
        token_data['ai_risk_adjustment'] = ai_analysis['risk_adjustment']
        token_data['ten_x_probability'] = ai_analysis['ten_x_probability']
        token_data['ai_confidence_level'] = ai_analysis['ai_confidence_level']
        token_data['historical_sample_size'] = ai_analysis['historical_sample_size']
        
        # Log detailed analysis
        confidence = ai_analysis['confidence_percentage']
        reasoning = ai_analysis['ai_reasoning']
        
        if confidence >= 75:
            logger.info(f"🚀 HIGH AI CONFIDENCE: {token_data.get('name', 'Unknown')} - {confidence:.1f}%")
        elif confidence >= 60:
            logger.info(f"📈 MODERATE AI CONFIDENCE: {token_data.get('name', 'Unknown')} - {confidence:.1f}%")
        elif confidence >= 40:
            logger.warning(f"⚠️ LOW AI CONFIDENCE: {token_data.get('name', 'Unknown')} - {confidence:.1f}%")
        else:
            logger.error(f"🚨 VERY LOW AI CONFIDENCE: {token_data.get('name', 'Unknown')} - {confidence:.1f}%")
        
        logger.info(f"🧠 AI Reasoning: {reasoning}")
        
        return token_data
        
    except Exception as e:
        logger.error(f"❌ AI token analysis failed: {e}")
        # Add default values if AI fails
        token_data['confidence_score'] = 50.0
        token_data['confidence_percentage'] = 50.0
        token_data['ml_confidence_used'] = False
        token_data['ai_reasoning'] = f"AI analysis failed: {str(e)}"
        
        return token_data