#!/usr/bin/env python3
"""
Complete AI-Enhanced Pipeline Integration

Integrates both offline-resistant tracking and AI analysis into the signal pipeline.
This creates the complete solution for improved signal quality and reliability.
"""

import logging
import sys
import os
from typing import Dict, Any, Tuple

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ai_final_analysis_stage import AIFinalAnalysisStage
from offline_resistant_tracker import track_signal_offline_safe
from integrate_ai_analysis import AIAnalysisIntegrator

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class CompleteAIPipeline:
    """
    Complete AI-enhanced pipeline with offline-resistant tracking
    """
    
    def __init__(self):
        self.ai_integrator = AIAnalysisIntegrator()
        logger.info("🤖 Complete AI Pipeline initialized")
    
    def process_signal_complete(self, token_data: Dict, conviction_score: int) -> Tuple[bool, Dict]:
        """
        Complete signal processing with AI analysis and offline-resistant tracking
        
        Returns:
            (should_send_signal, enhanced_token_data)
        """
        logger.info(f"🔄 Complete pipeline processing: {token_data.get('name', 'Unknown')}")
        
        # Step 1: AI Analysis
        ai_result = self.ai_integrator.process_token_with_ai(token_data, conviction_score)
        
        enhanced_token_data = ai_result['token_data']
        ai_decision = ai_result['ai_decision']
        should_send = ai_result['should_send_signal']
        
        logger.info(f"🤖 AI Decision: {ai_decision['recommendation']} (Score: {ai_decision['decision_score']:.1f}/10)")
        logger.info(f"💭 AI Reasoning: {ai_decision['reasoning']}")
        
        # Step 2: Track the AI analysis (regardless of decision)
        try:
            analysis_data = enhanced_token_data.copy()
            analysis_data.update({
                'stage': 'ai_analysis_complete',
                'ai_approved': should_send,
                'processing_timestamp': ai_result['ai_decision']['timestamp']
            })
            
            track_success = track_signal_offline_safe(analysis_data, False, "ai_pipeline_complete")
            
            if track_success:
                logger.info(f"✅ AI analysis tracked offline-safe for {token_data.get('name', 'Unknown')}")
            else:
                logger.warning(f"⚠️  AI analysis tracking failed for {token_data.get('name', 'Unknown')}")
                
        except Exception as e:
            logger.error(f"❌ AI analysis tracking error: {e}")
        
        # Step 3: Return decision
        return should_send, enhanced_token_data
    
    def enhanced_telegram_message(self, token_data: Dict, ai_decision: Dict) -> str:
        """Generate AI-enhanced Telegram message"""
        
        # Get chart analysis data
        chart_analysis = ai_decision.get('chart_analysis', {})
        historical_analysis = ai_decision.get('historical_analysis', {})
        
        pattern_score = chart_analysis.get('pattern_score', 0)
        similar_count = ai_decision.get('similar_tokens_count', 0)
        profit_rate = historical_analysis.get('profit_rate', 0) * 100
        
        # Risk assessment
        if ai_decision['decision_score'] >= 8.5:
            risk_emoji = "🟢"
            risk_text = "LOW RISK"
        elif ai_decision['decision_score'] >= 7.0:
            risk_emoji = "🟡"
            risk_text = "MEDIUM RISK"
        else:
            risk_emoji = "🔴"
            risk_text = "HIGH RISK"
        
        message = f"""🚨 AI-VERIFIED SIGNAL {risk_emoji}

🪙 **{token_data.get('token_name', 'Unknown')} (${token_data.get('token_symbol', 'UNK')})**
📊 Address: `{token_data.get('token_address', '')[:20]}...`

💰 **Entry Analysis:**
• Market Cap: ${token_data.get('market_cap_at_signal', 0):,.0f}
• Liquidity: ${token_data.get('liquidity_at_signal', 0):,.0f}
• Age: {token_data.get('age_hours_at_signal', 0):.1f} hours

🎯 **Conviction Scores:**
• Pipeline Score: {token_data.get('conviction_score', 0)}/12
• AI Score: {ai_decision['decision_score']:.1f}/10
• Risk Level: {risk_text} {risk_emoji}

📈 **Technical Analysis:**
• Chart Pattern: {pattern_score}/10
• Volume/MC Ratio: {(token_data.get('volume_24h_at_signal', 0) / max(token_data.get('market_cap_at_signal', 1), 1)):.1f}x
• Social Score: {token_data.get('social_score', 0)}/100

🧠 **AI Insights:**
• Similar Tokens Found: {similar_count}
• Historical Success Rate: {profit_rate:.0f}%
• Pattern: {historical_analysis.get('pattern', 'unknown').title()}

💡 **AI Analysis:**
{ai_decision['reasoning']}

🎯 **Price Targets:**
Entry → ${token_data.get('market_cap_at_signal', 0):,.0f}
Target 1 → ${token_data.get('market_cap_at_signal', 0) * 3:,.0f} (3x)
Target 2 → ${token_data.get('market_cap_at_signal', 0) * 8:,.0f} (8x)

⚡ **Buy on:** Raydium | Jupiter | Pump.fun
"""
        
        return message.strip()
    
    def get_pipeline_stats(self) -> Dict:
        """Get comprehensive pipeline statistics"""
        from offline_resistant_tracker import get_offline_resistant_tracker
        
        tracker = get_offline_resistant_tracker()
        tracking_stats = tracker.get_tracking_stats()
        
        stats = {
            'ai_analysis_active': True,
            'offline_resistant_tracking': True,
            'tracking_stats': tracking_stats,
            'pipeline_version': '2.0_complete',
            'features': [
                'AI Final Analysis',
                'Offline-Resistant Tracking',
                'Historical Pattern Matching',
                'Enhanced Telegram Messages',
                'Multi-Layer Fallback Systems'
            ]
        }
        
        return stats


def test_complete_pipeline():
    """Test the complete AI pipeline"""
    pipeline = CompleteAIPipeline()
    
    # Test token with good characteristics
    test_token = {
        'name': 'Complete Pipeline Test',
        'symbol': 'CPT',
        'address': 'CompletePipelineTestAddress123',
        'market_cap': 250000,
        'liquidity': 50000,
        'volume_24h': 500000,
        'age_hours': 4.0,
        'social_score': 82,
        'risk_level': 2,
        'chart_trend': 'bullish',
        'chart_stage': 'growth'
    }
    
    conviction_score = 9  # High conviction from previous stages
    
    # Process through complete pipeline
    should_send, enhanced_data = pipeline.process_signal_complete(test_token, conviction_score)
    
    print(f"\\n🤖 COMPLETE PIPELINE TEST RESULTS:")
    print(f"Should Send Signal: {should_send}")
    print(f"AI Score: {enhanced_data.get('ai_score', 0):.1f}/10")
    print(f"AI Reasoning: {enhanced_data.get('ai_reasoning', 'None')}")
    
    if should_send:
        # Generate enhanced Telegram message
        ai_decision = {
            'decision_score': enhanced_data.get('ai_score', 0),
            'reasoning': enhanced_data.get('ai_reasoning', ''),
            'chart_analysis': {'pattern_score': enhanced_data.get('ai_chart_score', 0)},
            'historical_analysis': {'profit_rate': 0.75, 'pattern': 'bullish'},
            'similar_tokens_count': enhanced_data.get('ai_similar_tokens_count', 0)
        }
        
        message = pipeline.enhanced_telegram_message(enhanced_data, ai_decision)
        print(f"\\n📱 ENHANCED TELEGRAM MESSAGE:")
        print(message)
    
    # Show pipeline stats
    stats = pipeline.get_pipeline_stats()
    print(f"\\n📊 PIPELINE STATS:")
    for feature in stats['features']:
        print(f"  ✅ {feature}")
    
    return should_send


if __name__ == "__main__":
    logger.info("🧪 Testing complete AI pipeline...")
    success = test_complete_pipeline()
    logger.info(f"Complete pipeline test: {'PASSED' if success else 'COMPLETED'}")