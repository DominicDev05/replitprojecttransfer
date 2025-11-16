#!/usr/bin/env python3
"""
INTEGRATED SUCCESS PATTERN SYSTEM
=================================

Main integration system that combines all three phases of the success pattern implementation:

Phase 1: Filter Updates (IMPLEMENTED)
- Market cap range: $165,452 - $400,216 (optimal success zone)
- Conviction minimum: 8+ (based on 37 winner analysis) 
- ROI target: 141% median (2.4x multiplier)

Phase 2: Pattern Matching (IMPLEMENTED)
- Score tokens against 37 winner patterns
- Reject tokens <50% similarity
- Prioritize tokens 90%+ similarity  

Phase 3: Performance Monitoring (IMPLEMENTED)
- Track against 141% ROI benchmark
- Validate MC distribution matches winner patterns
- Auto-adjust thresholds if performance deviates >20%

INTEGRATION FLOW:
Token Discovery → Filter Updates → Pattern Matching → Signal Generation → Performance Monitoring
"""

import logging
from typing import Dict, List, Any, Tuple
from pattern_matching_engine import analyze_token_patterns, pattern_engine
from performance_monitoring_system import record_signal_outcome, performance_monitor
from decision_maker import IntelligentDecisionMaker

logger = logging.getLogger(__name__)

class SuccessPatternSystem:
    """
    Integrated system that applies all success pattern optimizations
    """
    
    def __init__(self):
        """Initialize the integrated success pattern system"""
        self.active = True
        self.success_stats = {
            'tokens_analyzed': 0,
            'patterns_matched': 0,
            'signals_generated': 0,
            'high_priority_signals': 0
        }
        
        logger.info("🎯 Success Pattern System ACTIVATED - Based on 37 winner analysis")
        logger.info("   📊 Market Cap Filter: $165K-$400K optimal range")
        logger.info("   ⭐ Conviction Minimum: 8+ (success threshold)")
        logger.info("   🎯 ROI Target: 141% median (2.4x multiplier)")
        logger.info("   🔍 Pattern Matching: Score against proven winners")
        logger.info("   📈 Performance Monitoring: Track vs benchmarks")
    
    def analyze_token_comprehensive(self, token_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Run complete success pattern analysis on a token
        
        Args:
            token_data: Token data dictionary
            
        Returns:
            Comprehensive analysis results
        """
        self.success_stats['tokens_analyzed'] += 1
        
        # Phase 1: Check if token passes updated filters (already applied in discovery)
        market_cap = token_data.get('market_cap', 0)
        conviction_score = token_data.get('conviction_score', 0)
        
        filter_results = {
            'passes_mc_filter': 165452 <= market_cap <= 400216,
            'passes_conviction_filter': conviction_score >= 8,
            'in_success_pattern_range': True
        }
        
        if not (filter_results['passes_mc_filter'] and filter_results['passes_conviction_filter']):
            logger.info(f"❌ Token {token_data.get('name', 'Unknown')} failed Phase 1 filters")
            return {
                'phase_1_filters': filter_results,
                'phase_2_pattern_matching': {'success_probability': 0, 'priority_level': 'REJECT'},
                'phase_2_conviction_decision': {'decision': 'SKIP', 'signal_type': 'BELOW_SUCCESS_PATTERN'},
                'integrated_decision': {
                    'final_decision': 'REJECT',
                    'enhanced_signal_type': 'BELOW_SUCCESS_PATTERN',
                    'comprehensive_analysis': 'Token does not meet success pattern filter criteria',
                    'confidence_level': 'very_low'
                },
                'success_probability': 0,
                'expected_roi_range': {'min_roi': 0, 'expected_roi': 0, 'max_roi': 0},
                'system_recommendation': 'REJECT: Does not meet success pattern criteria'
            }
        
        # Phase 2: Pattern Matching Analysis
        pattern_analysis = analyze_token_patterns(token_data)
        success_probability = pattern_analysis['success_probability']
        
        if success_probability >= 50:
            self.success_stats['patterns_matched'] += 1
        
        # Phase 2: Conviction Scoring with Success Pattern Thresholds
        decision_maker = IntelligentDecisionMaker()
        decision, signal_type, final_conviction_score, detailed_analysis = decision_maker.make_dual_mode_decision(token_data)
        
        # Integrate pattern matching with conviction decision
        if decision == "BUY" and success_probability >= 50:
            self.success_stats['signals_generated'] += 1
            
            if success_probability >= 90:
                self.success_stats['high_priority_signals'] += 1
                enhanced_signal_type = f"PREMIUM_{signal_type}"
                enhanced_analysis = f"🎯 PREMIUM SUCCESS PATTERN MATCH\n{detailed_analysis}\n\n📊 Pattern Analysis:\n{pattern_analysis['priority_description']}\nSuccess Probability: {success_probability}%\nSimilar Winners Found: {len(pattern_analysis['similar_winners'])}\nExpected ROI: {pattern_analysis['expected_roi_range']['expected_roi']:.0f}%"
            elif success_probability >= 70:
                enhanced_signal_type = f"HIGH_PRIORITY_{signal_type}"
                enhanced_analysis = f"⚡ HIGH PRIORITY SUCCESS PATTERN\n{detailed_analysis}\n\n📊 Pattern Analysis:\n{pattern_analysis['priority_description']}\nSuccess Probability: {success_probability}%\nExpected ROI: {pattern_analysis['expected_roi_range']['expected_roi']:.0f}%"
            else:
                enhanced_signal_type = signal_type
                enhanced_analysis = f"{detailed_analysis}\n\n📊 Pattern Analysis:\n{pattern_analysis['priority_description']}\nSuccess Probability: {success_probability}%"
        
        elif decision == "BUY" and success_probability < 50:
            # Conviction says BUY but pattern matching is poor - downgrade
            logger.warning(f"⚠️ Conviction-Pattern Conflict: {token_data.get('name')} has conviction {final_conviction_score} but poor pattern match {success_probability}%")
            decision = "MONITOR"
            enhanced_signal_type = "CONVICTION_PATTERN_CONFLICT"
            enhanced_analysis = f"⚠️ MIXED SIGNALS\nConviction Analysis: {detailed_analysis}\n\n❌ Pattern Mismatch: {pattern_analysis['priority_description']}\nSuccess Probability: {success_probability}%\n\n🔍 RECOMMENDATION: Monitor only - poor similarity to winning patterns"
        
        elif decision == "SKIP" and success_probability >= 90:
            # Pattern matching is excellent but conviction is low - worth monitoring
            logger.info(f"🤔 Pattern-Conviction Conflict: {token_data.get('name')} has excellent pattern match {success_probability}% but low conviction")
            decision = "MONITOR"
            enhanced_signal_type = "PATTERN_CONVICTION_CONFLICT" 
            enhanced_analysis = f"🤔 INTERESTING PATTERN\nExcellent Pattern Match: {pattern_analysis['priority_description']}\nSuccess Probability: {success_probability}%\n\n⚠️ Conviction Issue: {detailed_analysis}\n\n🔍 RECOMMENDATION: Monitor closely - matches winning patterns despite low conviction"
        
        else:
            # Both systems agree on SKIP/rejection
            enhanced_signal_type = signal_type
            enhanced_analysis = detailed_analysis
        
        # Compile comprehensive results
        comprehensive_analysis = {
            'phase_1_filters': filter_results,
            'phase_2_pattern_matching': pattern_analysis,
            'phase_2_conviction_decision': {
                'decision': decision,
                'signal_type': signal_type,
                'conviction_score': final_conviction_score,
                'detailed_analysis': detailed_analysis
            },
            'integrated_decision': {
                'final_decision': decision,
                'enhanced_signal_type': enhanced_signal_type,
                'comprehensive_analysis': enhanced_analysis,
                'confidence_level': 'high' if success_probability >= 90 else 
                                 'medium' if success_probability >= 70 else
                                 'low' if success_probability >= 50 else 'very_low'
            },
            'success_probability': success_probability,
            'expected_roi_range': pattern_analysis['expected_roi_range'],
            'system_recommendation': pattern_analysis['recommendation']
        }
        
        logger.info(f"🎯 Comprehensive Analysis Complete: {token_data.get('name')} - {decision} ({success_probability}% pattern match)")
        
        return comprehensive_analysis
    
    def generate_signal_report(self, comprehensive_analysis: Dict[str, Any], token_data: Dict[str, Any]) -> str:
        """
        Generate detailed signal report for Telegram/notifications
        
        Args:
            comprehensive_analysis: Complete analysis results
            token_data: Original token data
            
        Returns:
            Formatted signal report string
        """
        decision = comprehensive_analysis['integrated_decision']['final_decision']
        signal_type = comprehensive_analysis['integrated_decision']['enhanced_signal_type']
        success_prob = comprehensive_analysis['success_probability']
        expected_roi = comprehensive_analysis['expected_roi_range']['expected_roi']
        
        if decision != "BUY":
            return None  # Don't generate reports for non-buy signals
        
        # Get token basics
        name = token_data.get('name', 'Unknown')
        symbol = token_data.get('symbol', 'UNK')
        market_cap = token_data.get('market_cap', 0)
        conviction = token_data.get('conviction_score', 0)
        age_hours = token_data.get('age_hours', 0)
        
        # Format report based on signal priority
        if success_prob >= 90:
            header = "🚨 PREMIUM SUCCESS PATTERN SIGNAL 🚨"
            priority = "IMMEDIATE ACTION"
        elif success_prob >= 70:
            header = "⚡ HIGH PRIORITY SUCCESS PATTERN"
            priority = "HIGH PRIORITY"
        else:
            header = "📊 SUCCESS PATTERN SIGNAL"
            priority = "STANDARD"
        
        report = f"""{header}

🎯 **{name} (${symbol})**
📊 **Priority:** {priority}
🎲 **Pattern Match:** {success_prob}% similarity to 37 winners
⭐ **Conviction Score:** {conviction}/16
💰 **Market Cap:** ${market_cap:,.0f} (optimal range)
⏰ **Age:** {age_hours:.1f} hours
📈 **Expected ROI:** {expected_roi:.0f}% (based on winner patterns)

🔍 **Success Pattern Analysis:**
{comprehensive_analysis['system_recommendation']}

📊 **Similar Winners Found:** {len(comprehensive_analysis['phase_2_pattern_matching']['similar_winners'])}"""

        # Add similar winners info if available
        similar_winners = comprehensive_analysis['phase_2_pattern_matching']['similar_winners']
        if similar_winners and len(similar_winners) >= 3:
            top_winners = similar_winners[:3]
            report += f"\n\n🏆 **Top Similar Winners:**"
            for i, winner in enumerate(top_winners, 1):
                winner_symbol = winner['winner_symbol']
                winner_roi = winner['winner_roi']
                similarity = winner['similarity'] * 100
                report += f"\n   {i}. ${winner_symbol}: {winner_roi:.0f}% ROI (match: {similarity:.0f}%)"
        
        # Add ROI targets
        roi_range = comprehensive_analysis['expected_roi_range']
        report += f"""

🎯 **ROI Targets:**
• Minimum: {roi_range['min_roi']:.0f}%
• Expected: {roi_range['expected_roi']:.0f}%  
• Maximum: {roi_range['max_roi']:.0f}%

✅ **Based on analysis of 37 successful buy signals achieving 141% median ROI**"""
        
        return report
    
    def track_signal_performance(self, token_data: Dict[str, Any], comprehensive_analysis: Dict[str, Any], 
                               final_roi: float, hours_held: int):
        """
        Track signal performance for Phase 3 monitoring
        
        Args:
            token_data: Original token data
            comprehensive_analysis: Analysis results when signal was generated
            final_roi: Final ROI achieved
            hours_held: Hours the position was held
        """
        success_probability = comprehensive_analysis['success_probability']
        actual_success = final_roi >= 60  # Minimum success threshold
        
        # Record in performance monitoring system
        record_signal_outcome(token_data, final_roi, success_probability, actual_success)
        
        logger.info(f"📊 Performance Tracked: {token_data.get('name')} - {final_roi:.1f}% ROI after {hours_held}h (predicted: {success_probability}%)")
        
        # Update success stats
        if actual_success:
            self.success_stats['successful_signals'] = self.success_stats.get('successful_signals', 0) + 1
    
    def get_system_status(self) -> Dict[str, Any]:
        """Get current system status and performance metrics"""
        performance_dashboard = performance_monitor.get_performance_dashboard()
        
        status = {
            'system_active': self.active,
            'success_pattern_version': '37_winner_analysis',
            'processing_stats': self.success_stats,
            'performance_metrics': performance_dashboard,
            'system_health': performance_dashboard.get('system_health', 'unknown'),
            'current_filters': {
                'market_cap_range': '165,452 - 400,216',
                'conviction_minimum': 8,
                'roi_target': '141% median'
            }
        }
        
        return status


# Global integrated system instance
success_pattern_system = SuccessPatternSystem()

def analyze_token_with_success_patterns(token_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Convenience function for comprehensive token analysis
    
    Args:
        token_data: Token data dictionary
        
    Returns:
        Complete success pattern analysis
    """
    return success_pattern_system.analyze_token_comprehensive(token_data)

def generate_enhanced_signal_report(token_data: Dict[str, Any], comprehensive_analysis: Dict[str, Any]) -> str:
    """Generate enhanced signal report for notifications"""
    return success_pattern_system.generate_signal_report(comprehensive_analysis, token_data)

def track_performance(token_data: Dict[str, Any], comprehensive_analysis: Dict[str, Any], 
                     final_roi: float, hours_held: int):
    """Track signal performance"""
    return success_pattern_system.track_signal_performance(token_data, comprehensive_analysis, final_roi, hours_held)

def get_success_pattern_status():
    """Get system status"""
    return success_pattern_system.get_system_status()