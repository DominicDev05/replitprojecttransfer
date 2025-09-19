#!/usr/bin/env python3
"""
Learning AI System

AI that compares incoming tokens to historical 48h performance data.
Makes YES/NO decisions based on similarity to winners vs losers.
"""

import json
import os
import logging
from datetime import datetime
from typing import Dict, List, Any, Optional, Tuple
import math

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("learning_ai")

class LearningAI:
    """AI that learns from historical 48h performance to make predictions"""
    
    def __init__(self):
        self.historical_data_file = "roi_tracking/latest_roi.json"
        self.learning_threshold = 7.0  # Similarity threshold for predictions
        self.historical_signals = []
        self.winners = []  # Tokens with good 48h performance
        self.losers = []   # Tokens with bad 48h performance
        
        # Load historical data
        self.load_historical_data()
    
    def load_historical_data(self):
        """Load historical performance data for learning"""
        try:
            if os.path.exists(self.historical_data_file):
                with open(self.historical_data_file, 'r') as f:
                    data = json.load(f)
                
                self.historical_signals = data.get("signals_with_roi", [])
                
                # Categorize based on 48h performance (assuming current ROI represents 48h performance)
                for signal in self.historical_signals:
                    roi = signal.get("current_roi", 0)
                    
                    # Focus on sustained growth - winners are those with good 48h performance
                    if roi >= 30:  # 30%+ is considered good sustained growth
                        self.winners.append(signal)
                    elif roi <= -20:  # -20% or worse is considered bad
                        self.losers.append(signal)
                
                logger.info(f"📚 Loaded {len(self.historical_signals)} historical signals")
                logger.info(f"🏆 Found {len(self.winners)} winners (30%+ ROI)")
                logger.info(f"💸 Found {len(self.losers)} losers (-20%+ loss)")
                
            else:
                logger.warning("❌ No historical data found - AI cannot learn")
                
        except Exception as e:
            logger.error(f"Error loading historical data: {e}")
    
    def calculate_similarity(self, token_data: Dict[str, Any], historical_token: Dict[str, Any]) -> float:
        """Calculate similarity between current token and historical token"""
        
        # Key features for comparison (normalized to 0-1 scale)
        features = [
            'market_cap_at_signal',
            'liquidity_at_signal', 
            'age_hours_at_signal',
            'volume_24h_at_signal',
            'conviction_score'
        ]
        
        similarities = []
        
        for feature in features:
            current_val = token_data.get(feature, 0)
            historical_val = historical_token.get(feature, 0)
            
            if current_val == 0 and historical_val == 0:
                similarities.append(1.0)  # Both zero = perfect match
            elif current_val == 0 or historical_val == 0:
                similarities.append(0.0)  # One zero = no match
            else:
                # Calculate percentage similarity (closer values = higher similarity)
                ratio = min(current_val, historical_val) / max(current_val, historical_val)
                similarities.append(ratio)
        
        # Average similarity across all features
        return sum(similarities) / len(similarities) if similarities else 0.0
    
    def find_most_similar_tokens(self, token_data: Dict[str, Any], historical_list: List[Dict], top_n: int = 5) -> List[Tuple[Dict, float]]:
        """Find most similar historical tokens"""
        
        similarities = []
        
        for historical_token in historical_list:
            similarity = self.calculate_similarity(token_data, historical_token)
            similarities.append((historical_token, similarity))
        
        # Sort by similarity (highest first)
        similarities.sort(key=lambda x: x[1], reverse=True)
        
        return similarities[:top_n]
    
    def make_prediction(self, token_data: Dict[str, Any]) -> Dict[str, Any]:
        """Make AI prediction based on historical similarity"""
        
        if not self.winners and not self.losers:
            return {
                "decision": "REJECT",
                "confidence": 0.0,
                "reason": "No historical data available for learning",
                "similar_winners": [],
                "similar_losers": []
            }
        
        # Find similar winners and losers
        similar_winners = self.find_most_similar_tokens(token_data, self.winners, top_n=3)
        similar_losers = self.find_most_similar_tokens(token_data, self.losers, top_n=3)
        
        # Calculate average similarity to winners vs losers
        winner_avg_similarity = sum(sim[1] for sim in similar_winners) / len(similar_winners) if similar_winners else 0.0
        loser_avg_similarity = sum(sim[1] for sim in similar_losers) / len(similar_losers) if similar_losers else 0.0
        
        # BULLISH CONFIDENCE-BASED DECISION LOGIC (80/20 SYSTEM)
        if winner_avg_similarity > loser_avg_similarity and winner_avg_similarity >= 0.6:
            # HIGH CONFIDENCE (≥75%): Strong bullish prediction
            decision = "APPROVE"
            confidence = min(85, winner_avg_similarity * 100 + 10)  # Boost confidence for clear winners
            reason = self._generate_bullish_prediction_reasoning(token_data, similar_winners, confidence)
            
        elif winner_avg_similarity > loser_avg_similarity and winner_avg_similarity >= 0.4:
            # MODERATE CONFIDENCE (50-74%): Learning signals with bullish potential  
            decision = "APPROVE"
            confidence = max(50, min(74, winner_avg_similarity * 100))
            reason = self._generate_learning_bullish_reasoning(token_data, similar_winners, confidence)
            
        elif winner_avg_similarity > loser_avg_similarity and winner_avg_similarity >= 0.25:
            # LOW-MODERATE CONFIDENCE: Cautious bullish with learning focus
            decision = "APPROVE" 
            confidence = max(50, winner_avg_similarity * 100)
            reason = self._generate_cautious_bullish_reasoning(token_data, similar_winners, confidence)
            
        elif loser_avg_similarity > winner_avg_similarity and loser_avg_similarity >= 0.7:
            # HIGH SIMILARITY TO LOSERS: Clear rejection
            decision = "REJECT"
            confidence = loser_avg_similarity * 100
            reason = f"❌ High risk: Similar to historical losers with {loser_avg_similarity:.1%} similarity. Expected losses based on patterns."
        else:
            # UNCLEAR PATTERNS: Default to moderate confidence learning approach
            decision = "APPROVE"
            confidence = 55.0  
            reason = self._generate_pattern_learning_reasoning(token_data, winner_avg_similarity, loser_avg_similarity)
        
        return {
            "decision": decision,
            "confidence": confidence,
            "reason": reason,
            "winner_similarity": winner_avg_similarity,
            "loser_similarity": loser_avg_similarity,
            "similar_winners": [
                {
                    "token_name": sim[0].get("token_name", "Unknown"),
                    "roi": sim[0].get("current_roi", 0),
                    "similarity": sim[1]
                }
                for sim in similar_winners
            ],
            "similar_losers": [
                {
                    "token_name": sim[0].get("token_name", "Unknown"), 
                    "roi": sim[0].get("current_roi", 0),
                    "similarity": sim[1]
                }
                for sim in similar_losers
            ]
        }
    
    def analyze_token(self, token_data: Dict[str, Any]) -> Dict[str, Any]:
        """Main AI analysis function - called by the pipeline"""
        
        token_name = token_data.get("token_name", "Unknown")
        
        logger.info(f"🤖 AI analyzing {token_name} against {len(self.historical_signals)} historical tokens...")
        
        # Make prediction
        prediction = self.make_prediction(token_data)
        
        # Log decision
        decision = prediction["decision"]
        confidence = prediction["confidence"]
        reason = prediction["reason"]
        
        if decision == "APPROVE":
            logger.info(f"✅ AI APPROVED {token_name} (confidence: {confidence:.1f}%)")
            logger.info(f"   Reason: {reason}")
            
            # Log similar winners
            for winner in prediction["similar_winners"][:2]:
                logger.info(f"   Similar to: {winner['token_name']} ({winner['roi']:+.1f}% ROI, {winner['similarity']:.1%} similar)")
        
        else:
            logger.warning(f"❌ AI REJECTED {token_name} (confidence: {confidence:.1f}%)")
            logger.info(f"   Reason: {reason}")
        
        # Return full analysis
        return {
            "ai_decision": decision,
            "ai_confidence": confidence,
            "ai_reasoning": reason,
            "prediction_details": prediction,
            "timestamp": datetime.now().isoformat()
        }
    
    def get_learning_stats(self) -> Dict[str, Any]:
        """Get current learning statistics"""
        return {
            "total_historical_signals": len(self.historical_signals),
            "winners_count": len(self.winners),
            "losers_count": len(self.losers),
            "learning_status": "active" if self.historical_signals else "no_data"
        }
    
    def _generate_bullish_prediction_reasoning(self, token_data: Dict[str, Any], similar_winners: List[Tuple], confidence: float) -> str:
        """Generate high-confidence bullish prediction with specific reasoning"""
        token_name = token_data.get("token_name", "Token")
        market_cap = token_data.get("market_cap_at_signal", 0)
        volume_24h = token_data.get("volume_24h_at_signal", 0)
        age_hours = token_data.get("age_hours_at_signal", 0)
        conviction = token_data.get("conviction_score", 8)
        
        # Get best similar winner for comparison
        if similar_winners:
            best_winner = similar_winners[0][0]  # First element is the token data
            winner_roi = best_winner.get("current_roi", 0)
            winner_name = best_winner.get("token_name", "Similar Winner")
            similarity = similar_winners[0][1]
            
            bullish_reasons = []
            
            # Historical winner comparison
            if winner_roi > 100:
                bullish_reasons.append(f"Similar to winner {winner_name} which gained {winner_roi:+.0f}% with {similarity:.1%} pattern match")
            elif winner_roi > 50:
                bullish_reasons.append(f"Matches profitable pattern of {winner_name} (+{winner_roi:+.0f}% ROI)")
            else:
                bullish_reasons.append(f"Historical pattern indicates profit potential based on {len(similar_winners)} similar winners")
            
            # Market positioning
            if 100000 <= market_cap <= 500000:
                bullish_reasons.append(f"Optimal ${market_cap:,.0f} market cap in proven explosive growth zone")
            elif market_cap < 200000:
                bullish_reasons.append(f"Low ${market_cap:,.0f} market cap offers maximum upside potential")
            
            # Volume signals
            if volume_24h > 800000:
                bullish_reasons.append(f"Strong ${volume_24h:,.0f} trading volume indicates institutional accumulation")
            elif volume_24h > 300000:
                bullish_reasons.append(f"Solid ${volume_24h:,.0f} volume shows growing market interest")
            
            # Timing signals
            if 2 <= age_hours <= 24:
                bullish_reasons.append(f"Perfect timing at {age_hours:.1f}h old - past initial risks, still early stage")
            
            # Conviction signals
            if conviction >= 9:
                bullish_reasons.append(f"High conviction score {conviction}/12 confirms multiple bullish factors aligned")
            
            primary_reason = bullish_reasons[0] if bullish_reasons else "Strong historical winner pattern detected"
            supporting_reasons = bullish_reasons[1:3]  # Up to 2 additional reasons
            
            reasoning = f"🚀 BULLISH WINNER PATTERN ({confidence:.0f}% AI confidence): {primary_reason}"
            
            if supporting_reasons:
                reasoning += f". Additional bullish signals: {' + '.join(supporting_reasons)}"
            
            reasoning += f". Expect significant gains based on historical pattern analysis."
            
            return reasoning
        else:
            return f"🚀 BULLISH PREDICTION ({confidence:.0f}% confidence): Strong winner patterns detected despite limited historical data. High profit potential identified."
    
    def _generate_learning_bullish_reasoning(self, token_data: Dict[str, Any], similar_winners: List[Tuple], confidence: float) -> str:
        """Generate moderate confidence bullish reasoning for learning signals"""
        token_name = token_data.get("token_name", "Token")
        market_cap = token_data.get("market_cap_at_signal", 0)
        volume_24h = token_data.get("volume_24h_at_signal", 0)
        conviction = token_data.get("conviction_score", 8)
        
        bullish_potential = []
        
        if similar_winners:
            avg_winner_roi = sum(w[0].get("current_roi", 0) for w in similar_winners) / len(similar_winners)
            bullish_potential.append(f"Similar winners averaged {avg_winner_roi:+.0f}% returns showing profit potential")
        
        if market_cap > 0:
            if 150000 <= market_cap <= 800000:
                bullish_potential.append(f"${market_cap:,.0f} market cap in moderate growth opportunity zone")
            elif market_cap < 300000:
                bullish_potential.append(f"${market_cap:,.0f} market cap offers good upside potential")
        
        if volume_24h > 400000:
            bullish_potential.append(f"${volume_24h:,.0f} volume indicates building momentum")
        
        if conviction >= 8:
            bullish_potential.append(f"Conviction score {conviction}/12 suggests bullish factors present")
        
        if not bullish_potential:
            bullish_potential.append("Moderate bullish signals detected for learning purposes")
        
        primary_signal = bullish_potential[0]
        additional_signal = bullish_potential[1] if len(bullish_potential) > 1 else None
        
        reasoning = f"📈 LEARNING BULLISH ({confidence:.0f}% confidence): {primary_signal}"
        
        if additional_signal:
            reasoning += f". {additional_signal}"
        
        reasoning += f". Monitoring for profit opportunities and pattern validation."
        
        return reasoning
    
    def _generate_cautious_bullish_reasoning(self, token_data: Dict[str, Any], similar_winners: List[Tuple], confidence: float) -> str:
        """Generate cautious bullish reasoning with learning focus"""
        token_name = token_data.get("token_name", "Token")
        market_cap = token_data.get("market_cap_at_signal", 0)
        
        cautious_signals = []
        
        if similar_winners:
            winner_count = len(similar_winners)
            cautious_signals.append(f"{winner_count} similar profitable tokens suggest potential upside")
        
        if market_cap > 0:
            cautious_signals.append(f"${market_cap:,.0f} market cap positioning allows for growth potential")
        
        cautious_signals.append("Limited historical data requires careful monitoring")
        
        primary_signal = cautious_signals[0] if cautious_signals else "Some bullish indicators present"
        
        reasoning = f"⚠️ CAUTIOUS BULLISH ({confidence:.0f}% confidence): {primary_signal}"
        reasoning += f". Proceeding with measured optimism for learning and potential gains."
        
        return reasoning
    
    def _generate_pattern_learning_reasoning(self, token_data: Dict[str, Any], winner_similarity: float, loser_similarity: float) -> str:
        """Generate reasoning for unclear pattern cases"""
        token_name = token_data.get("token_name", "Token")
        market_cap = token_data.get("market_cap_at_signal", 0)
        
        if winner_similarity > 0.2:
            return f"📊 PATTERN LEARNING (55% confidence): Weak winner similarity ({winner_similarity:.1%}) suggests modest profit potential. Learning opportunity for AI pattern development."
        elif loser_similarity > 0.2:
            return f"📊 PATTERN LEARNING (55% confidence): Mixed signals with some loser similarity ({loser_similarity:.1%}). Monitoring for unexpected opportunities while managing risk."
        else:
            return f"📊 PATTERN LEARNING (55% confidence): Unique pattern not matching historical data. Exploring new profitable opportunities while building AI learning database."

def main():
    """Test the learning AI system"""
    
    # Initialize AI
    ai = LearningAI()
    
    # Get learning stats
    stats = ai.get_learning_stats()
    print(f"\n🤖 LEARNING AI INITIALIZED")
    print(f"📚 Historical signals: {stats['total_historical_signals']}")
    print(f"🏆 Winners in database: {stats['winners_count']}")
    print(f"💸 Losers in database: {stats['losers_count']}")
    print(f"🧠 Learning status: {stats['learning_status']}")
    
    # Example token data (similar to what pipeline provides)
    example_token = {
        "token_name": "Test Token",
        "market_cap_at_signal": 300000,
        "liquidity_at_signal": 150000,
        "age_hours_at_signal": 15.0,
        "volume_24h_at_signal": 500000,
        "conviction_score": 8.5
    }
    
    # Test AI analysis
    print(f"\n🧪 TESTING AI WITH EXAMPLE TOKEN:")
    result = ai.analyze_token(example_token)
    
    print(f"Decision: {result['ai_decision']}")
    print(f"Confidence: {result['ai_confidence']:.1f}%")
    print(f"Reasoning: {result['ai_reasoning']}")

if __name__ == "__main__":
    main()