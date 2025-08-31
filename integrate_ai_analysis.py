#!/usr/bin/env python3
"""
AI Analysis Integration

Integrates the AI final analysis stage into the existing pipeline.
This will be called after conviction scoring and before Telegram sending.
"""

import logging
import sys
import os

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ai_final_analysis_stage import AIFinalAnalysisStage
from bulletproof_signal_tracker import track_signal

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AIAnalysisIntegrator:
    """
    Integrates AI analysis into the pipeline
    """
    
    def __init__(self):
        self.ai_analyzer = AIFinalAnalysisStage()
        logger.info("🤖 AI Analysis Integrator initialized")
    
    def process_token_with_ai(self, token_data: dict, conviction_score: int) -> dict:
        """
        Process token through AI analysis stage
        
        Args:
            token_data: Token data from previous pipeline stages
            conviction_score: Conviction score from previous stage
            
        Returns:
            Dict with AI decision and enhanced token data
        """
        
        logger.info(f"🤖 Processing {token_data.get('name', 'Unknown')} through AI analysis")
        
        # Add conviction score to token data
        token_data['conviction_score'] = conviction_score
        
        # Run AI analysis
        ai_decision = self.ai_analyzer.make_final_decision(token_data)
        
        # Enhanced token data with AI insights
        enhanced_token_data = token_data.copy()
        enhanced_token_data.update({
            'ai_decision': ai_decision['recommendation'],
            'ai_score': ai_decision['decision_score'],
            'ai_reasoning': ai_decision['reasoning'],
            'ai_chart_score': ai_decision['chart_analysis'].get('pattern_score', 0),
            'ai_historical_confidence': ai_decision['historical_analysis'].get('confidence', 0.0),
            'ai_similar_tokens_count': ai_decision['similar_tokens_count'],
            'ai_analysis_timestamp': ai_decision['timestamp']
        })
        
        # Always track the AI analysis attempt (regardless of decision)
        try:
            # Add AI analysis info for tracking
            tracking_data = enhanced_token_data.copy()
            tracking_data['stage'] = 'ai_analysis'
            tracking_data['ai_passed'] = ai_decision['recommendation'] == 'ACCEPT'
            
            # Track with bulletproof system
            track_signal(tracking_data, False, "ai_analysis_stage")
            logger.info(f"✅ AI analysis tracked for {token_data.get('name', 'Unknown')}")
            
        except Exception as e:
            logger.error(f"❌ Failed to track AI analysis: {e}")
        
        return {
            'token_data': enhanced_token_data,
            'ai_decision': ai_decision,
            'should_send_signal': ai_decision['recommendation'] == 'ACCEPT'
        }
    
    def get_enhanced_telegram_message(self, token_data: dict, ai_decision: dict) -> str:
        """
        Generate enhanced Telegram message with AI insights
        """
        
        base_message = f"""
🚨 AI-VERIFIED SIGNAL 🤖

🪙 {token_data.get('name', 'Unknown')} (${token_data.get('symbol', 'UNK')})
💰 Market Cap: ${token_data.get('market_cap', 0):,.0f}
📊 Conviction Score: {token_data.get('conviction_score', 0)}/12
🤖 AI Score: {ai_decision['decision_score']:.1f}/10

📈 AI Analysis:
• Chart Pattern Score: {ai_decision['chart_analysis'].get('pattern_score', 0)}/10
• Similar Tokens Found: {ai_decision['similar_tokens_count']}
• Historical Success Rate: {ai_decision['historical_analysis'].get('profit_rate', 0)*100:.0f}%

🧠 AI Reasoning:
{ai_decision['reasoning']}

🎯 Targets:
Entry → ${token_data.get('market_cap', 0):,.0f}
Min Target → ${token_data.get('market_cap', 0) * 3:,.0f} (3x)
Max Target → ${token_data.get('market_cap', 0) * 8:,.0f} (8x)
"""
        
        return base_message.strip()


def test_ai_integration():
    """Test the AI integration system"""
    integrator = AIAnalysisIntegrator()
    
    # Test token data
    test_token = {
        'name': 'Test AI Token',
        'symbol': 'AIT',
        'address': 'TestAIAddress123',
        'market_cap': 200000,
        'liquidity': 40000,
        'volume_24h': 400000,
        'age_hours': 3.5,
        'social_score': 78,
        'risk_level': 2
    }
    
    # Test with conviction score 8
    result = integrator.process_token_with_ai(test_token, 8)
    
    print(f"AI Decision: {result['ai_decision']['recommendation']}")
    print(f"AI Score: {result['ai_decision']['decision_score']:.1f}/10")
    print(f"Should Send Signal: {result['should_send_signal']}")
    print(f"Reasoning: {result['ai_decision']['reasoning']}")
    
    if result['should_send_signal']:
        enhanced_message = integrator.get_enhanced_telegram_message(
            result['token_data'], 
            result['ai_decision']
        )
        print("\nEnhanced Telegram Message:")
        print(enhanced_message)
    
    return result


if __name__ == "__main__":
    logger.info("🧪 Testing AI integration...")
    test_ai_integration()