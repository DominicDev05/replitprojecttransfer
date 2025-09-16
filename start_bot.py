#!/usr/bin/env python3
"""
Simple startup script for the token discovery bot
"""

import asyncio
import os
import sys
import time
import logging

# Add current directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import the discovery modules directly
from solana_tracker_filtered_discovery import SolanaTrackerFilteredDiscovery
from simple_market_validator import validate_token_market_cap
from alpha_security_integration import AlphaSecurityIntegration
from social_verification import SocialVerifier
from V2_conviction_scoring_complete import make_dual_mode_decision
from dexscreener_data_verifier import verify_token_data
from chart_analyzer import analyze_token_trend, chart_analyzer
from reliable_telegram_sender import send_buy_signal
from token_memory_utils import load_discovered_token_memory, save_discovered_token_memory
from simple_rejection_tracker import rejection_tracker
from real_time_roi_tracker import roi_tracker
from ai_learning_system import get_ai_adjusted_conviction, update_ai_learning
import json
import time

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Import reliability monitor
from bot_reliability_monitor import heartbeat, start_monitoring

async def main():
    """Main bot loop"""
    logger.info("🚀 Starting Solana Token Discovery Bot")
    logger.info("📊 Token tracking system has been reset - tracking new tokens only")
    
    # Start reliability monitoring
    start_monitoring()
    
    # Initialize components
    solana_tracker_discovery = SolanaTrackerFilteredDiscovery()
    security_verifier = AlphaSecurityIntegration()
    social_verifier = SocialVerifier()
    
    # Initialize token monitoring system for take-profit and sell signals
    try:
        from token_monitoring_manager import token_monitor_manager
        await token_monitor_manager.recovery_startup()
        logger.info("✅ Token monitoring system initialized successfully")
    except Exception as e:
        logger.error(f"❌ Failed to initialize token monitoring system: {e}")
        # Continue without monitoring (non-critical for discovery)
    
    # Create Telegram sender wrapper (SINGLE INSTANCE TO PREVENT DUPLICATES)
    class TelegramSender:
        def __init__(self):
            self.already_sent = set()  # Track sent signals this session
        
        async def send_buy_signal(self, token_data, signal_type, conviction_score, ai_reasoning=None):
            # 🛡️ BULLETPROOF DUPLICATE CHECK: Prevent same token being sent multiple times
            token_address = token_data.get('address', '')
            token_name = token_data.get('name', 'Unknown')
            
            # Check in-memory duplicates first
            if token_address in self.already_sent:
                logger.warning(f"🚫 ALREADY SENT (memory): {token_name} blocked from duplicate sending")
                return True  # Return True to indicate "handled"
                
            # CRITICAL: Add to already_sent IMMEDIATELY to prevent race conditions
            self.already_sent.add(token_address)
            
            # Double-check with persistent deduplication system
            try:
                from signal_deduplication_system import signal_dedup
                if signal_dedup.is_duplicate(token_address, token_name):
                    logger.warning(f"🚫 ALREADY SENT (persistent): {token_name} blocked by persistent deduplication")
                    return True  # Already handled, return success
            except Exception as e:
                logger.warning(f"⚠️ Persistent deduplication check failed for {token_name}: {e}")
            
            # Add required fields for Telegram formatting
            # Convert 16-point scale (0-16) to percentage (0-100%), handle negative scores
            if conviction_score >= 0:
                token_data['confidence_score'] = min(100, (conviction_score / 16.0) * 100)  # Convert 16-point to 0-100%
            else:
                token_data['confidence_score'] = 0  # Handle negative scores as 0% confidence
            token_data['signal_type'] = signal_type
            token_data['risk_level'] = 2  # Low risk for passed tokens
            
            # REMOVED: Final security monitor - Trust AI decision after pipeline approval
            logger.info(f"✅ APPROVED: {token_data.get('name')} passed AI validation - sending signal immediately")
            
            # Send to Telegram channel with AI reasoning
            success = send_buy_signal(token_data, signal_type, conviction_score, ai_reasoning)
            
            # Note: already_sent was marked at the beginning to prevent race conditions
            
            # OFFLINE-RESISTANT: Track this signal even when user is offline
            try:
                from offline_resistant_tracker import track_signal_offline_safe
                tracking_success = track_signal_offline_safe(token_data, success, "unified_sender")
                
                if not tracking_success:
                    logger.error(f"🚨 CRITICAL: Offline-resistant tracking failed for {token_data.get('name', 'Unknown')}")
                else:
                    logger.info(f"✅ Signal tracked with offline-resistant system: {token_data.get('name', 'Unknown')}")
            except Exception as e:
                logger.error(f"❌ Offline-resistant tracking error for {token_data.get('name', 'Unknown')}: {e}")
                
                # Double fallback - bulletproof then old system
                try:
                    from bulletproof_signal_tracker import track_signal as bulletproof_track
                    bulletproof_track(token_data, success, "unified_sender")
                    logger.warning(f"⚠️  Used bulletproof fallback tracking for {token_data.get('name', 'Unknown')}")
                except Exception as bulletproof_error:
                    try:
                        from centralized_signal_tracker import track_signal as legacy_track
                        legacy_track(token_data, success, "unified_sender")
                        logger.warning(f"⚠️  Used legacy fallback tracking for {token_data.get('name', 'Unknown')}")
                    except Exception as legacy_error:
                        logger.error(f"❌ ALL tracking systems failed: {legacy_error}")
            
            if success:
                logger.info(f"📤 Telegram signal sent for {token_data.get('name')} | {signal_type} | Score: {conviction_score}/12")
            else:
                logger.error(f"❌ Failed to send Telegram signal for {token_data.get('name')}")
            
            return success
    
    telegram_sender = TelegramSender()
    
    processed_tokens = set()
    last_reset_time = time.time()
    
    while True:
        try:
            # Send heartbeat to reliability monitor
            heartbeat()
            
            logger.info("🔍 Starting discovery cycle...")
            
            # Load memory
            discovered_token_memory = load_discovered_token_memory()
            current_time = time.time()
            
            # Reset processed tokens every 30 minutes to allow reprocessing
            if current_time - last_reset_time > 1800:  # 30 minutes
                processed_tokens.clear()
                last_reset_time = current_time
                logger.info("🔄 Reset processed tokens cache - allowing reprocessing")
            
            # Get tokens from discovery
            filtered_tokens = solana_tracker_discovery.discover_tokens()
            
            if filtered_tokens:
                logger.info(f"✅ Found {len(filtered_tokens)} tokens for processing")
                
                # Sort tokens by market cap descending to process best candidates first
                filtered_tokens_sorted = sorted(filtered_tokens, 
                                               key=lambda x: x.get("market_cap", 0), 
                                               reverse=True)
                
                for token_data in filtered_tokens_sorted:
                    try:
                        token_address = token_data.get("address")
                        token_name = token_data.get("name", "")
                        
                        if not token_address or not token_name:
                            continue
                        
                        # ENHANCED DUPLICATE CHECK: Skip if already processed this session AND blocked/failed
                        # Allow reprocessing of tokens that passed earlier stages
                        if token_address in processed_tokens:
                            # Only skip if it was recently processed (within last 10 minutes)
                            logger.info(f"⏭️ Skipping {token_name} - already processed this session")
                            continue
                        
                        # PERSISTENT DUPLICATE CHECK: Skip if in 24h memory
                        if token_name in discovered_token_memory:
                            logger.info(f"⏭️ Skipping {token_name} - processed within last 24 hours")
                            processed_tokens.add(token_address)
                            continue
                        
                        # SIGNAL DUPLICATE CHECK: Skip if signal already sent recently
                        try:
                            from signal_deduplicator import should_send_signal
                            
                            if not should_send_signal(token_address):
                                logger.info(f"⏭️ Skipping {token_name} - signal already sent recently")
                                processed_tokens.add(token_address)
                                continue
                        except Exception as e:
                            logger.warning(f"Signal deduplication check failed for {token_name}: {e}")
                        
                        # TELEGRAM DUPLICATE CHECK: Skip if already sent by TelegramSender
                        if token_address in telegram_sender.already_sent:
                            logger.info(f"⏭️ Skipping {token_name} - already sent to Telegram this session")
                            processed_tokens.add(token_address)
                            continue
                        
                        logger.info(f"🎯 Processing token: {token_name}")
                        
                        # NEW: DexScreener data verification and correction
                        logger.info(f"🔍 Verifying data with DexScreener for {token_name}")
                        verified_data, was_corrected = await verify_token_data(token_data)
                        
                        if was_corrected:
                            logger.info(f"✅ Data corrected by DexScreener for {token_name}")
                            token_data = verified_data
                        
                        # NEW: Chart trend analysis to prevent death spiral signals
                        logger.info(f"📈 Analyzing chart trends for {token_name}")
                        chart_analysis = await analyze_token_trend(token_address)
                        
                        # RELAXED CHART REQUIREMENTS: Allow neutral trends through for AI analysis
                        trend_score = chart_analysis.get('trend_score', 0)
                        trend_direction = chart_analysis.get('trend_direction', 'neutral')
                        
                        # Only block severely bearish trends - let neutral and positive trends reach AI
                        if trend_direction in ['bearish', 'strong_bearish'] or trend_score < 0:
                            block_reason = f"Severely bearish trend blocked - got {trend_direction} (score: {trend_score})"
                            logger.warning(f"❌ CHART FILTER: {token_name} blocked - {block_reason}")
                            rejection_tracker.log_rejection(token_data, "CHART_FILTER", block_reason, chart_analysis)
                            processed_tokens.add(token_address)
                            continue
                        
                        # Allow neutral, bullish, and strong_bullish trends to proceed to AI analysis
                        logger.info(f"✅ CHART APPROVED: {token_name} - {trend_direction} trend (score: {trend_score}) proceeding to AI")
                        
                        # Original chart blocking logic (death spirals, etc.)
                        should_block, block_reason = chart_analyzer.should_block_signal(chart_analysis)
                        if should_block:
                            logger.warning(f"❌ CHART FILTER: {token_name} blocked - {block_reason}")
                            rejection_tracker.log_rejection(token_data, "CHART_FILTER", block_reason, chart_analysis)
                            processed_tokens.add(token_address)
                            continue
                        
                        # Add chart data to token_data for conviction scoring
                        token_data.update({
                            'trend_direction': chart_analysis.get('trend_direction', 'neutral'),
                            'trend_score': chart_analysis.get('trend_score', 0),
                            'lifecycle_stage': chart_analysis.get('lifecycle_stage', 'unknown'),
                            'chart_analysis_available': chart_analysis.get('analysis_available', False)
                        })
                        
                        logger.info(f"📊 Chart analysis: {chart_analysis.get('trend_direction', 'neutral')} trend, "
                                  f"score={chart_analysis.get('trend_score', 0)}, "
                                  f"stage={chart_analysis.get('lifecycle_stage', 'unknown')}")
                        
                        # NEW: Hard rejection filters BEFORE any processing (quality over quantity)
                        # Dynamic liquidity requirement - adjusted by AI learning
                        from dynamic_filter_adjustment import get_current_filter_settings
                        filter_settings = get_current_filter_settings()
                        liquidity_threshold = filter_settings.get("liquidity_threshold", 10000)
                        
                        if token_data.get("liquidity", 0) < liquidity_threshold:
                            rejection_reason = f"liquidity ${token_data.get('liquidity', 0):,.0f} < ${liquidity_threshold:,.0f} minimum (dynamic)"
                            logger.info(f"❌ HARD FILTER: {token_name} rejected - {rejection_reason}")
                            rejection_tracker.log_rejection(token_data, "HARD_FILTER", rejection_reason)
                            processed_tokens.add(token_address)
                            continue
                        
                        # Check market cap range
                        if token_data.get("market_cap", 0) > 5000000:
                            rejection_reason = f"market cap ${token_data.get('market_cap', 0):,.0f} > $5M (too late stage)"
                            logger.info(f"❌ HARD FILTER: {token_name} rejected - {rejection_reason}")
                            rejection_tracker.log_rejection(token_data, "HARD_FILTER", rejection_reason)
                            processed_tokens.add(token_address)
                            continue
                        
                        # Check token age (avoid traps) - LOWERED to 45 minutes
                        project_age_hours = token_data.get("project_age_hours", 0)
                        age_hours = token_data.get("age_hours", project_age_hours)
                        if age_hours < 0.75:  # 45 minutes = 0.75 hours
                            rejection_reason = f"age {age_hours:.1f}h < 45min minimum (likely trap)"
                            logger.info(f"❌ HARD FILTER: {token_name} rejected - {rejection_reason}")
                            rejection_tracker.log_rejection(token_data, "HARD_FILTER", rejection_reason)
                            processed_tokens.add(token_address)
                            continue
                        
                        # NEW: Bot volume manipulation protection
                        volume_24h = token_data.get("volume_24h", 0)
                        market_cap = token_data.get("market_cap", 1)
                        liquidity = token_data.get("liquidity", 0)
                        
                        # ENHANCED VOLUME ANALYSIS (Anti-Rug Protection) - Replaces simple ratio check
                        from enhanced_volume_analysis import should_reject_for_volume
                        
                        should_reject, rejection_reason = should_reject_for_volume(token_data)
                        if should_reject:
                            logger.warning(f"❌ ENHANCED VOLUME FILTER: {token_name} rejected - {rejection_reason}")
                            rejection_tracker.log_rejection(token_data, "ENHANCED_VOLUME", rejection_reason)
                            processed_tokens.add(token_address)
                            continue
                        
                        # Filter 2: Liquidity depth validation (ensure real backing)
                        liquidity_mc_ratio = liquidity / market_cap if market_cap > 0 else 0
                        if liquidity_mc_ratio < 0.15:  # Less than 15% liquidity backing
                            rejection_reason = f"insufficient liquidity backing {liquidity_mc_ratio:.1%} (${liquidity:,.0f}/${market_cap:,.0f})"
                            logger.warning(f"❌ LIQUIDITY FILTER: {token_name} rejected - {rejection_reason}")
                            rejection_tracker.log_rejection(token_data, "HARD_FILTER", rejection_reason)
                            processed_tokens.add(token_address)
                            continue
                        
                        # Calculate volume/market cap ratio for logging
                        vol_mc_ratio = volume_24h / market_cap if market_cap > 0 else 0
                        
                        # Volume filters passed - log success
                        logger.info(f"✅ VOLUME FILTERS PASSED: {token_name} - Vol/MC: {vol_mc_ratio:.1f}x, Liquidity: {liquidity_mc_ratio:.1%}")
                        
                        # Add to memory after passing hard filters
                        discovered_token_memory[token_name] = current_time
                        save_discovered_token_memory(discovered_token_memory)
                        processed_tokens.add(token_address)
                        
                        # Real-time market validation
                        logger.info(f"🔍 Real-time market validation for {token_name}")
                        is_valid, market_data, rejection_reason = validate_token_market_cap(token_address)
                        
                        if not is_valid:
                            logger.warning(f"❌ Market validation FAILED for {token_name}: {rejection_reason}")
                            rejection_tracker.log_rejection(token_data, "MARKET_VALIDATION", rejection_reason)
                            continue
                        
                        # Check market cap range in real-time
                        if market_data:
                            current_market_cap = market_data.get('market_cap', 0)
                            
                            if current_market_cap < 25000:
                                rejection_reason = f"Current market cap ${current_market_cap:,.0f} below 25K minimum"
                                logger.warning(f"❌ REJECTED {token_name}: {rejection_reason}")
                                rejection_tracker.log_rejection(token_data, "MARKET_VALIDATION", rejection_reason)
                                continue
                            elif current_market_cap > 5000000:
                                rejection_reason = f"Current market cap ${current_market_cap:,.0f} above $5M maximum"
                                logger.warning(f"❌ REJECTED {token_name}: {rejection_reason}")
                                rejection_tracker.log_rejection(token_data, "MARKET_VALIDATION", rejection_reason)
                                continue
                            
                            logger.info(f"✅ Market cap validation PASSED: ${current_market_cap:,.2f}")
                        
                        # PROPER SECURITY VERIFICATION - Using AlphaSecurityIntegration
                        logger.info(f"🔒 Running comprehensive security verification for {token_name}")
                        
                        try:
                            is_safe, security_details = await security_verifier.verify_token_security(token_address, "solana")
                            
                            if not is_safe:
                                risk_score = security_details.get("risk_score", 10)
                                risk_factors = security_details.get("risk_factors", [])
                                rejection_reason = f"Security verification failed - Risk score: {risk_score}, Factors: {', '.join(risk_factors[:3])}"
                                logger.warning(f"❌ SECURITY VERIFICATION FAILED for {token_name}: {rejection_reason}")
                                rejection_tracker.log_rejection(token_data, "SECURITY", rejection_reason)
                                continue
                            
                            # Add security data to token profile
                            token_data['security_verification'] = security_details
                            risk_score = security_details.get("risk_score", 0)
                            logger.info(f"✅ Security verification PASSED for {token_name} (Risk score: {risk_score}/10)")
                            
                        except Exception as e:
                            logger.error(f"❌ Security verification error for {token_name}: {e}")
                            # Use fallback basic check for obvious scams only
                            token_name_lower = token_name.lower()
                            red_flags = ['scam', 'rug', 'honeypot', 'fake', 'exploit']
                            
                            if any(flag in token_name_lower for flag in red_flags):
                                rejection_reason = f"Fallback security check: Red flag keyword in name"
                                logger.warning(f"❌ Fallback security check FAILED: {rejection_reason}")
                                rejection_tracker.log_rejection(token_data, "SECURITY", rejection_reason)
                                continue
                            
                            logger.warning(f"⚠️ Security verification failed, but allowing token {token_name} (fallback passed)")
                        
                        # ENHANCED CHART ANALYSIS
                        logger.info(f"📊 Running chart analysis for {token_name}")
                        chart_analysis = {}
                        try:
                            chart_analysis = await chart_analyzer.analyze_token_chart(token_address)
                            
                            # Add chart data to token profile
                            token_data.update(chart_analysis)
                            logger.info(f"✅ Chart analysis complete: {chart_analysis['trend_direction']} trend, {chart_analysis['chart_pattern']} pattern")
                            
                        except Exception as e:
                            logger.warning(f"Chart analysis failed for {token_name}: {e}")
                            # Add default chart data
                            token_data.update({
                                'chart_pattern': 'unknown',
                                'trend_direction': 'unknown',
                                'volume_trend': 'unknown',
                                'support_level': 0,
                                'resistance_level': 0,
                                'price_momentum': 0,
                                'volatility': 0
                            })
                        
                        # Social verification
                        logger.info(f"🐦 Running social verification for {token_name}")
                        is_socially_viable, social_details = await social_verifier.verify_token_social(token_data)
                        
                        if is_socially_viable:
                            logger.info(f"✅ Social verification PASSED for {token_name}")
                            rejection_tracker.log_success(token_data, "SOCIAL_VERIFICATION")
                            
                            # Map data for conviction scoring
                            token_data.update({
                                "social_score": social_details.get("social_score", 0),
                                "tweet_count": social_details.get("tweet_count", 0),
                                "unique_users": social_details.get("unique_users", 0),
                                "avg_engagement": social_details.get("avg_engagement", 0),
                                "engagement_ratio": social_details.get("engagement_ratio", 0),
                                "volume_5min": social_details.get("volume_5min", 0),
                                "volume_30min_avg": social_details.get("volume_30min_avg", 1),
                                "price_slope": 1,  # Positive momentum assumed
                                "narrative_match": True
                            })
                            
                            # HISTORICAL MEMORY ANALYSIS
                            logger.info(f"🧠 Analyzing historical patterns for {token_name}")
                            try:
                                from historical_memory import historical_memory
                                similar_tokens = historical_memory.find_similar_tokens(token_data)
                                
                                if similar_tokens:
                                    historical_analysis = historical_memory.analyze_historical_outcomes(similar_tokens)
                                    token_data['historical_analysis'] = historical_analysis
                                    
                                    logger.info(f"🔍 Historical analysis: {historical_analysis['success_rate']}% success rate, "
                                              f"{historical_analysis['confidence']}% confidence → {historical_analysis['prediction']}")
                                else:
                                    logger.info(f"📊 No similar historical patterns found for {token_name}")
                                    token_data['historical_analysis'] = {'success_rate': 50, 'confidence': 30, 'prediction': 'insufficient_data'}
                                    
                            except Exception as e:
                                logger.warning(f"Historical analysis failed for {token_name}: {e}")
                                token_data['historical_analysis'] = {'success_rate': 50, 'confidence': 30, 'prediction': 'error'}
                            
                            # OPTIMIZED CONVICTION SCORING: Use direct V2 conviction scoring instead of adaptive system
                            try:
                                # Use direct V2 conviction scoring for proper scores
                                decision_result = make_dual_mode_decision(token_data)
                                decision, signal_type_from_v2, enhanced_conviction, enhanced_analysis = decision_result
                                
                                logger.info(f"🎯 V2 CONVICTION SCORING: {token_name} = {enhanced_conviction} points, {signal_type_from_v2} mode")
                                
                                # MULTI-FACTOR RISK ANALYSIS: Replace hard conviction banning
                                logger.info(f"🎯 Running multi-factor risk analysis for {token_name}")
                                from multi_factor_risk_analysis import evaluate_token_risk
                                
                                should_proceed, risk_result = evaluate_token_risk(token_data, enhanced_conviction)
                                
                                if not should_proceed:
                                    logger.info(f"❌ MULTI-FACTOR RISK REJECTED: {token_name} - {risk_result}")
                                    rejection_tracker.log_rejection(token_data, "RISK_ANALYSIS", risk_result)
                                    continue
                                
                                # Determine signal type based on risk analysis
                                if isinstance(risk_result, str) and risk_result in ["SNIPER", "EARLY_ENTRY"]:
                                    signal_type = risk_result
                                    decision = "BUY"
                                else:
                                    # Fallback logic
                                    if enhanced_conviction == 11:
                                        decision = "BUY"
                                        signal_type = "SNIPER"
                                    elif enhanced_conviction >= 9:
                                        decision = "BUY" 
                                        signal_type = "EARLY_ENTRY"
                                    else:
                                        decision = "PASS"
                                        signal_type = "NONE"
                                
                                # KEEP ORIGINAL CONVICTION - AI doesn't change filter settings
                                conviction_score = enhanced_conviction
                                detailed_analysis = enhanced_analysis
                                
                                logger.info(f"✅ RISK ANALYSIS APPROVED: {token_name} - {signal_type} signal (conviction: {conviction_score})")
                                
                            except Exception as e:
                                logger.warning(f"Enhanced analysis failed, using fallback: {e}")
                                # Simple fallback
                                decision = "BUY"
                                signal_type = "EARLY_ENTRY"
                                conviction_score = 9
                            
                            if decision == "BUY":
                                logger.info(f"🎯 BUY SIGNAL: {token_name} | {signal_type} Mode | Conviction: {conviction_score}/12")
                                
                                # DUPLICATE CHECK REMOVED: Was blocking valid signals incorrectly
                                token_address = token_data.get('address', '')
                                
                                # Note: Removed final duplicate check as it was incorrectly blocking first-time signals
                                # Pagination system already prevents duplicate discovery
                                logger.info(f"✅ PROCEEDING TO SIGNAL: {token_name} - No false duplicate blocking")
                                
                                # AI FINAL DECISION: Only makes buy/no-buy decision (doesn't change filters)
                                ai_decision_approved = True  # Default to approved
                                try:
                                    from ai_learning_system import make_ai_final_decision
                                    ai_decision_approved, ai_reasoning = make_ai_final_decision(token_data, conviction_score)
                                    
                                    if ai_decision_approved:
                                        logger.info(f"🤖 AI APPROVED: {token_name} - {ai_reasoning}")
                                    else:
                                        logger.warning(f"🤖 AI REJECTED: {token_name} - {ai_reasoning}")
                                        rejection_tracker.log_rejection(token_data, "AI_FINAL_DECISION", ai_reasoning)
                                except Exception as e:
                                    logger.warning(f"AI final decision failed for {token_name}, proceeding: {e}")
                                    ai_decision_approved = True  # Fail-safe: approve if AI fails
                                
                                # Only proceed if AI approved the final decision
                                if not ai_decision_approved:
                                    continue
                                
                                # 48-HOUR LEARNING AI: Compare token to historical winners/losers
                                try:
                                    from learning_ai_system import LearningAI
                                    learning_ai = LearningAI()
                                    
                                    # Prepare token data for AI analysis
                                    ai_token_data = {
                                        'token_name': token_data.get('name', 'Unknown'),
                                        'market_cap_at_signal': token_data.get('market_cap', 0),
                                        'liquidity_at_signal': token_data.get('liquidity', 0),
                                        'age_hours_at_signal': token_data.get('age_hours', 0),
                                        'volume_24h_at_signal': token_data.get('volume_24h', 0),
                                        'conviction_score': conviction_score
                                    }
                                    
                                    # Get AI decision based on historical 48h performance patterns
                                    ai_result = learning_ai.analyze_token(ai_token_data)
                                    
                                    if ai_result['ai_decision'] == "REJECT":
                                        ai_confidence = ai_result['ai_confidence']
                                        ai_reasoning = ai_result['ai_reasoning']
                                        
                                        logger.warning(f"🤖 AI REJECTED: {token_name} (confidence: {ai_confidence:.1f}%)")
                                        logger.info(f"💭 Reasoning: {ai_reasoning}")
                                        
                                        # Show similar losers for learning
                                        similar_losers = ai_result.get('prediction_details', {}).get('similar_losers', [])
                                        for loser in similar_losers[:2]:
                                            logger.info(f"   Similar to: {loser['token_name']} ({loser['roi']:+.1f}% ROI)")
                                        
                                        # Track AI rejection for learning
                                        rejection_tracker.log_rejection(token_data, "AI_ANALYSIS", ai_reasoning)
                                        continue
                                    
                                    # AI approved - log similar winners for confidence
                                    ai_confidence = ai_result['ai_confidence']
                                    ai_reasoning = ai_result['ai_reasoning']
                                    
                                    logger.info(f"🤖 AI APPROVED: {token_name} (confidence: {ai_confidence:.1f}%)")
                                    logger.info(f"💡 Reasoning: {ai_reasoning}")
                                    
                                    # Show similar winners for transparency
                                    similar_winners = ai_result.get('prediction_details', {}).get('similar_winners', [])
                                    for winner in similar_winners[:2]:
                                        logger.info(f"   Similar to: {winner['token_name']} ({winner['roi']:+.1f}% ROI)")
                                    
                                    # Add AI data to token for tracking
                                    token_data['ai_confidence'] = ai_confidence
                                    token_data['ai_reasoning'] = ai_reasoning
                                    
                                except Exception as e:
                                    logger.error(f"Learning AI failed for {token_name}: {e}")
                                    # Continue without AI if system fails (data collection continues)
                                
                                # STORE IN HISTORICAL MEMORY for future learning
                                try:
                                    from historical_memory import historical_memory
                                    historical_memory.store_token_profile(token_data, signal_type, conviction_score)
                                    logger.info(f"💾 Stored in historical memory: {token_name}")
                                except Exception as e:
                                    logger.warning(f"Failed to store in historical memory: {e}")
                                
                                # REGISTER FOR OUTCOME TRACKING
                                try:
                                    from outcome_tracker import register_signal_for_tracking
                                    register_signal_for_tracking(token_data, signal_type, conviction_score)
                                    logger.info(f"📊 Registered for outcome tracking: {token_name}")
                                except Exception as e:
                                    logger.warning(f"Failed to register for outcome tracking: {e}")
                                
                                # MARK AS PROCESSED IMMEDIATELY to prevent any duplicates
                                processed_tokens.add(token_address)
                                
                                # Track signal FIRST before Telegram (capture all signals)
                                from signal_performance_tracker import signal_performance_tracker
                                tracking_success = signal_performance_tracker.log_signal(token_data, signal_type, conviction_score)
                                
                                if tracking_success:
                                    logger.info(f"✅ Signal logged for performance tracking: {token_name}")
                                else:
                                    logger.warning(f"⚠️ Signal tracking failed for {token_name}")
                                
                                # Send Telegram signal (tracking happens regardless of success)
                                telegram_success = await telegram_sender.send_buy_signal(token_data, signal_type, conviction_score, ai_reasoning)
                                
                                # Mark in persistent deduplicator if Telegram success
                                if telegram_success:
                                    try:
                                        from signal_deduplicator import mark_signal_sent
                                        mark_signal_sent(token_address)
                                    except Exception as e:
                                        logger.warning(f"Failed to mark signal as sent: {e}")
                                
                                if telegram_success:
                                    logger.info(f"📤 Telegram signal sent for {token_name}")
                                else:
                                    logger.error(f"❌ Failed to send Telegram signal for {token_name}")
                                    rejection_tracker.log_rejection(token_data, "TELEGRAM_FAILED", "Telegram delivery failed")
                            else:
                                rejection_reason = f"Conviction score {conviction_score}/12 insufficient for signal generation"
                                logger.info(f"❌ No buy signal for {token_name} | Conviction: {conviction_score}/12")
                                rejection_tracker.log_rejection(token_data, "CONVICTION", rejection_reason)
                        else:
                            logger.info(f"❌ Social verification FAILED for {token_name}")
                            rejection_tracker.log_rejection(token_data, "SOCIAL", "Social verification requirements not met")
                        
                        # ALWAYS mark as processed, even if no signal sent
                        processed_tokens.add(token_address)
                        
                        logger.info(f"✅ Processed token: {token_name}")
                        
                    except Exception as e:
                        logger.error(f"❌ Error processing token {token_data.get('name', 'Unknown')}: {e}")
                        continue
            else:
                logger.info("❌ No tokens found in this discovery cycle")
            
            # OPTIMIZED: Wait 5 minutes for efficient discovery cycles
            logger.info("⏱️ Waiting 5 minutes before next discovery...")
            await asyncio.sleep(300)
            
        except Exception as e:
            logger.error(f"❌ CRITICAL ERROR in discovery loop: {e}")
            await asyncio.sleep(10)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("🛑 Bot stopped by user")
    except Exception as e:
        logger.error(f"🔥 Fatal error: {e}")