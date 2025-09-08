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
        
        # RELAXED DECISION LOGIC FOR DATA COLLECTION PHASE
        if winner_avg_similarity > loser_avg_similarity and winner_avg_similarity >= 0.3:  # Lowered from 0.6 to 0.3
            decision = "APPROVE"
            confidence = winner_avg_similarity * 100
            reason = f"Similar to historical winners (avg similarity: {winner_avg_similarity:.1%})"
        elif loser_avg_similarity > winner_avg_similarity and loser_avg_similarity >= 0.8:  # Raised from 0.6 to 0.8 (need very high similarity to losers to reject)
            decision = "REJECT" 
            confidence = loser_avg_similarity * 100
            reason = f"Very similar to historical losers (avg similarity: {loser_avg_similarity:.1%})"
        else:
            # RELAXED DEFAULT: APPROVE for data collection (was REJECT)
            decision = "APPROVE"
            confidence = 60.0  # Moderate confidence for data collection
            reason = "Approved for data collection - building learning database"
        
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