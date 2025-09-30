#!/usr/bin/env python3
"""
Simple startup script for the token discovery bot
"""

# 🛡️ CRITICAL: Install Telegram Network Guard FIRST to prevent bypasses
import telegram_network_guard  # This auto-installs protection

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
from fixed_security_verification import SecureTokenVerifier
from social_verification import SocialVerifier
from V2_conviction_scoring_complete import make_dual_mode_decision
from dexscreener_data_verifier import verify_token_data
from chart_analyzer import analyze_token_trend, chart_analyzer
from unified_sender import signal_bus
from token_memory_utils import load_discovered_token_memory, save_discovered_token_memory
from simple_rejection_tracker import rejection_tracker
# ENHANCEMENT: Import new hardening systems
from redis_rejection_cache import mark_token_rejected, is_token_rejected
from database_archiver import archive_rejected_token
from monitoring_hooks import increment_rugs_blocked, track_discovery_time, track_signal_sent, log_metrics_summary
from real_time_roi_tracker import roi_tracker
from signal_ratio_manager import signal_ratio_manager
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
    security_verifier = SecureTokenVerifier()
    social_verifier = SocialVerifier()
    
    # Initialize token monitoring system for take-profit and sell signals
    try:
        from token_monitoring_manager import token_monitor_manager
        await token_monitor_manager.recovery_startup()
        logger.info("✅ Token monitoring system initialized successfully")
    except Exception as e:
        logger.error(f"❌ Failed to initialize token monitoring system: {e}")
        # Continue without monitoring (non-critical for discovery)
    
    # ✅ Use unified telegram sender (single source of truth - no more duplicates!)
    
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
                        is_reevaluation = token_data.get("is_reevaluation", False)
                        
                        if not token_address or not token_name:
                            continue
                        
                        # ENHANCED DUPLICATE CHECK: Skip if already processed this session
                        # BUT: Allow re-evaluation candidates to bypass session cache (retry system needs this)
                        if token_address in processed_tokens and not is_reevaluation:
                            logger.info(f"⏭️ Skipping {token_name} - already processed this session")
                            continue
                        
                        # Re-evaluation candidates get a second chance
                        if is_reevaluation:
                            logger.info(f"🔄 RETRY CANDIDATE: Re-evaluating {token_name} - retry system candidate")
                        
                        # PERSISTENT DUPLICATE CHECK: Skip if in 24h memory (by contract address)
                        # Check both name and address for comprehensive deduplication
                        if token_name in discovered_token_memory or token_address in discovered_token_memory:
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
                        
                        # Note: Duplicate check now handled by unified sender automatically
                        
                        # CLARITY: Log distinction between first-time tokens and retry candidates
                        if is_reevaluation:
                            logger.info(f"🔄 RETRY: Processing retry candidate: {token_name}")
                        else:
                            logger.info(f"🆕 FIRST-TIME: Processing new token: {token_name}")
                        
                        # RETRY SYSTEM: Check if token should be processed based on cooldown logic
                        try:
                            from token_retry_system import retry_system
                            should_process, retry_reason = retry_system.should_process_token(token_data)
                            if not should_process:
                                logger.info(f"🔄 [RetrySystem] Skipping {token_name}: {retry_reason}")
                                processed_tokens.add(token_address)
                                continue
                        except Exception as e:
                            logger.warning(f"Retry system check failed for {token_name}: {e}")
                        
                        # MEMORY FIX: Save token to memory immediately when processing starts
                        # This prevents infinite reprocessing of rejected tokens
                        # Store by BOTH name and address for comprehensive deduplication
                        discovered_token_memory[token_name] = current_time
                        discovered_token_memory[token_address] = current_time
                        save_discovered_token_memory(discovered_token_memory)
                        logger.info(f"💾 Saved {token_name} ({token_address[:8]}...) to memory to prevent reprocessing")
                        
                        # NEW: DexScreener data verification and correction
                        logger.info(f"🔍 Verifying data with DexScreener for {token_name}")
                        verified_data, was_corrected = await verify_token_data(token_data)
                        
                        if was_corrected:
                            logger.info(f"✅ Data corrected by DexScreener for {token_name}")
                            token_data = verified_data
                        
                        # 80/20 BULLISH SYSTEM: Enhanced chart analysis for quality signals
                        logger.info(f"📈 Analyzing chart trends for {token_name}")
                        chart_analysis = await analyze_token_trend(token_address)
                        
                        trend_score = chart_analysis.get('trend_score', 0)
                        trend_direction = chart_analysis.get('trend_direction', 'neutral')
                        lifecycle_stage = chart_analysis.get('lifecycle_stage', 'unknown')
                        
                        # STRICT BLOCKING: Only block death spirals and extreme bearish at this stage
                        # Let the 80/20 system in make_dual_mode_decision handle the rest
                        if trend_direction == 'death_spiral' or trend_score <= -4:
                            block_reason = f"Death spiral blocked - {trend_direction} (score: {trend_score})"
                            logger.warning(f"💀 DEATH SPIRAL FILTER: {token_name} blocked - {block_reason}")
                            rejection_tracker.log_rejection(token_data, "DEATH_SPIRAL_FILTER", block_reason, chart_analysis)
                            processed_tokens.add(token_address)
                            continue
                        
                        # Enhanced chart blocking logic (existing safety checks)
                        should_block, block_reason = chart_analyzer.should_block_signal(chart_analysis)
                        if should_block:
                            logger.warning(f"⚠️ CHART SAFETY FILTER: {token_name} blocked - {block_reason}")
                            rejection_tracker.log_rejection(token_data, "CHART_SAFETY_FILTER", block_reason, chart_analysis)
                            processed_tokens.add(token_address)
                            continue
                        
                        # Log chart analysis for 80/20 system decision making
                        is_bullish_trend = trend_direction in ['bullish', 'strong_bullish']
                        logger.info(f"📊 CHART ANALYSIS: {token_name} - {trend_direction} trend (score: {trend_score}, stage: {lifecycle_stage})")
                        logger.info(f"🎯 80/20 SYSTEM: {'✅ BULLISH' if is_bullish_trend else '⚠️ NON-BULLISH'} trend detected - passing to conviction scoring")
                        
                        # Add enhanced chart data to token_data for 80/20 conviction scoring
                        token_data.update({
                            'trend_direction': chart_analysis.get('trend_direction', 'neutral'),
                            'trend_score': chart_analysis.get('trend_score', 0),
                            'lifecycle_stage': chart_analysis.get('lifecycle_stage', 'unknown'),
                            'chart_analysis_available': chart_analysis.get('analysis_available', True),
                            'is_bullish_trend': is_bullish_trend,
                            'chart_confidence': chart_analysis.get('confidence', 0.5)
                        })
                        
                        logger.info(f"📊 Chart data for 80/20 system: {trend_direction} trend (score: {trend_score}), {lifecycle_stage} stage, bullish: {is_bullish_trend}")
                        
                        # NEW: Hard rejection filters BEFORE any processing (quality over quantity)
                        # LEGACY DYNAMIC FILTER DISABLED: dynamic_filter_adjustment deleted as part of cleanup
                        # Static liquidity requirement
                        liquidity_threshold = 20000  # Static threshold (was dynamic)
                        
                        if token_data.get("liquidity", 0) < liquidity_threshold:
                            rejection_reason = f"liquidity ${token_data.get('liquidity', 0):,.0f} < ${liquidity_threshold:,.0f} minimum"
                            logger.info(f"❌ HARD FILTER: {token_name} rejected - {rejection_reason}")
                            rejection_tracker.log_rejection(token_data, "HARD_FILTER", rejection_reason)
                            # Record retry for liquidity rejection
                            try:
                                retry_system.record_rejection(token_data, rejection_reason)
                            except:
                                pass
                            processed_tokens.add(token_address)
                            continue
                        
                        # Check market cap range
                        if token_data.get("market_cap", 0) > 5000000:
                            rejection_reason = f"market cap ${token_data.get('market_cap', 0):,.0f} > $5M (too late stage)"
                            logger.info(f"❌ HARD FILTER: {token_name} rejected - {rejection_reason}")
                            rejection_tracker.log_rejection(token_data, "HARD_FILTER", rejection_reason)
                            # Record retry for market cap rejection
                            try:
                                retry_system.record_rejection(token_data, rejection_reason)
                            except:
                                pass
                            processed_tokens.add(token_address)
                            continue
                        
                        # EARLY DETECTION: Allow 0+ minute tokens to catch before first pump
                        # Removed age filter - rely on discovery stage filtering instead
                        # User specifically requested 0 minute minimum for early opportunities
                        project_age_hours = token_data.get("project_age_hours", 0)
                        age_hours = token_data.get("age_hours", project_age_hours)
                        logger.info(f"⚡ EARLY DETECTION: {token_name} age {age_hours:.1f}h - no minimum age restriction")
                        
                        # NEW: Bot volume manipulation protection
                        volume_24h = token_data.get("volume_24h", 0)
                        market_cap = token_data.get("market_cap", 1)
                        liquidity = token_data.get("liquidity", 0)
                        
                        # CRITICAL: Add age_hours to token_data for dynamic volume thresholds
                        token_data['age_hours'] = age_hours
                        
                        # 🚨 BULLETPROOF VOLUME MANIPULATION GUARD (DYNAMIC AGE-BASED THRESHOLDS) 🚨
                        from bulletproof_volume_guard import check_token_manipulation
                        
                        is_manipulated, manipulation_reason = check_token_manipulation(token_data)
                        if is_manipulated:
                            logger.error(f"🚫 BULLETPROOF VOLUME BLOCK: {token_name} - {manipulation_reason}")
                            rejection_tracker.log_rejection(token_data, "VOLUME_MANIPULATION", manipulation_reason)
                            
                            # PERMANENT BLOCK: Volume manipulation tokens should NOT be retried
                            try:
                                retry_system.record_permanent_block(token_data, f"Volume manipulation: {manipulation_reason}")
                            except:
                                pass
                            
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
                            # Record retry for market validation rejection
                            try:
                                retry_system.record_rejection(token_data, rejection_reason)
                            except:
                                pass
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
                        
                        # FIXED SECURITY VERIFICATION - Using proper GoPlus API integration
                        logger.info(f"🔒 Running comprehensive security verification for {token_name}")
                        
                        # Import the FIXED security verification system
                        from fixed_security_verification import verify_token_security, verify_signal_confidence
                        
                        try:
                            # Pass DexScreener data for liquidity lock cross-checking
                            is_safe, security_details = await security_verifier.verify_token_security_goplus(token_address, token_data)
                            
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
                            
                            # 🚨 CRITICAL SECURITY FIX: REJECT ALL TOKENS WHEN SECURITY CHECK FAILS
                            # This was the exact bug causing rugs like $Plasma, $MetaMask, $Back to pass!
                            # Previous weak fallback only checked obvious names, letting sophisticated rugs through
                            
                            rejection_reason = f"Security verification failed with error: {str(e)[:100]} - BLOCKED for safety (zero tolerance for security failures)"
                            logger.error(f"🚫 SECURITY SYSTEM FAILURE BLOCK: {token_name} - {rejection_reason}")
                            rejection_tracker.log_rejection(token_data, "SECURITY_SYSTEM_FAILURE", rejection_reason)
                            
                            # BULLETPROOF: When security check fails, ALWAYS reject to prevent rugs
                            continue
                        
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
                                
                                # 🧠 AI CONFIDENCE-BASED 80/20 BULLISH SIGNAL SYSTEM
                                try:
                                    # Use BuySignalAILearning (newest system with 92 buy outcomes)
                                    from buy_signal_ai_learning import BuySignalAILearning
                                    from ai_confidence_analyzer import AIConfidenceAnalyzer
                                    
                                    learning_ai = BuySignalAILearning()
                                    confidence_analyzer = AIConfidenceAnalyzer()
                                    
                                    # Prepare comprehensive token data for AI analysis
                                    ai_token_data = {
                                        'token_name': token_data.get('name', 'Unknown'),
                                        'name': token_data.get('name', 'Unknown'),
                                        'market_cap_at_signal': token_data.get('market_cap', 0),
                                        'market_cap': token_data.get('market_cap', 0),
                                        'liquidity_at_signal': token_data.get('liquidity', 0),
                                        'liquidity': token_data.get('liquidity', 0),
                                        'age_hours_at_signal': token_data.get('age_hours', 0),
                                        'age_hours': token_data.get('age_hours', 0),
                                        'volume_24h_at_signal': token_data.get('volume_24h', 0),
                                        'volume_24h': token_data.get('volume_24h', 0),
                                        'volume_5min': token_data.get('volume_5min', 0),
                                        'social_score': token_data.get('social_score', 50),
                                        'tweet_count': token_data.get('tweet_count', 0),
                                        'unique_users': token_data.get('unique_users', 0),
                                        'avg_engagement': token_data.get('avg_engagement', 0),
                                        'price_change_1h': token_data.get('price_change_1h', 0),
                                        'trend_direction': token_data.get('trend_direction', 'neutral'),
                                        'conviction_score': conviction_score
                                    }
                                    
                                    # 🚀 AI CONFIDENCE ANALYZER: Get bullish reasoning with confidence score
                                    confidence_result = confidence_analyzer.analyze_token_confidence(ai_token_data.copy())
                                    ai_confidence_percentage = confidence_result.get('confidence_percentage', 50)
                                    ai_confidence_reasoning = confidence_result.get('ai_reasoning', 'AI analysis completed')
                                    
                                    # 📊 LEARNING AI: Historical pattern comparison using BuySignalAILearning
                                    pattern_similarity = learning_ai.calculate_pattern_similarity(ai_token_data)
                                    win_rate = pattern_similarity.get('win_rate', 50)
                                    avg_roi = pattern_similarity.get('avg_roi', 0)
                                    similar_count = pattern_similarity.get('similar_count', 0)
                                    
                                    # Make decision based on historical patterns
                                    if similar_count >= 3 and win_rate < 40:  # Clear pattern of failure
                                        learning_decision = "REJECT"
                                        learning_confidence = 100 - win_rate
                                        learning_reasoning = f"Historical pattern shows {win_rate:.0f}% win rate ({similar_count} similar tokens, avg ROI: {avg_roi:+.1f}%)"
                                    else:
                                        learning_decision = "APPROVE"
                                        learning_confidence = win_rate if similar_count >= 3 else 50
                                        learning_reasoning = f"Pattern analysis: {win_rate:.0f}% win rate from {similar_count} similar tokens"
                                    
                                    # 🎯 80/20 BULLISH SYSTEM: Combine both AI systems for final decision
                                    if learning_decision == "REJECT":
                                        # Clear rejection from historical patterns
                                        logger.warning(f"🤖 LEARNING AI REJECTED: {token_name} (confidence: {learning_confidence:.1f}%)")
                                        logger.info(f"💭 Reasoning: {learning_reasoning}")
                                        
                                        # Show similar losers for transparency
                                        similar_losers = learning_result.get('prediction_details', {}).get('similar_losers', [])
                                        for loser in similar_losers[:2]:
                                            logger.info(f"   Similar to: {loser['token_name']} ({loser['roi']:+.1f}% ROI)")
                                        
                                        rejection_tracker.log_rejection(token_data, "LEARNING_AI_HISTORICAL", learning_reasoning)
                                        continue
                                    
                                    # Both AI systems approved - determine signal type based on confidence
                                    final_confidence = max(ai_confidence_percentage, learning_confidence)
                                    
                                    # Choose the most bullish reasoning
                                    if ai_confidence_percentage >= 75 and "🚀 BULLISH" in ai_confidence_reasoning:
                                        # 80% SIGNALS: High confidence bullish predictions
                                        final_reasoning = ai_confidence_reasoning
                                        signal_category = "HIGH_CONFIDENCE_BULLISH"
                                        logger.info(f"🚀 HIGH CONFIDENCE BULLISH AI: {token_name} ({ai_confidence_percentage:.1f}% confidence)")
                                        
                                    elif learning_confidence >= 75 and "🚀 BULLISH" in learning_reasoning:
                                        # 80% SIGNALS: Historical pattern bullish
                                        final_reasoning = learning_reasoning  
                                        signal_category = "HIGH_CONFIDENCE_BULLISH"
                                        logger.info(f"🚀 HIGH CONFIDENCE LEARNING AI: {token_name} ({learning_confidence:.1f}% confidence)")
                                        
                                    elif final_confidence >= 60:
                                        # LEARNING SIGNALS: Moderate confidence for data collection
                                        if ai_confidence_percentage > learning_confidence:
                                            final_reasoning = ai_confidence_reasoning
                                        else:
                                            final_reasoning = learning_reasoning
                                        signal_category = "LEARNING_SIGNAL"
                                        logger.info(f"📈 LEARNING SIGNAL: {token_name} ({final_confidence:.1f}% confidence)")
                                        
                                    else:
                                        # CRITICAL: Block low confidence tokens - minimum 60% required
                                        logger.error(f"🚫 [LOW_CONFIDENCE_BLOCKED] {token_name}: {final_confidence:.1f}% confidence below 60% minimum threshold")
                                        rejection_tracker.log_rejection(token_data, "LOW_CONFIDENCE", f"AI confidence {final_confidence:.1f}% below 60% minimum - quality threshold for all buy signals")
                                        continue
                                    
                                    # 🎯 80/20 RATIO ENFORCEMENT: Check if signal should be allowed
                                    should_allow, ratio_reason = signal_ratio_manager.should_allow_signal(signal_category, final_confidence)
                                    
                                    if not should_allow:
                                        logger.warning(f"⚖️ 80/20 RATIO BLOCKED: {token_name} - {ratio_reason}")
                                        logger.info(signal_ratio_manager.get_stats_summary())
                                        rejection_tracker.log_rejection(token_data, "RATIO_ENFORCEMENT", ratio_reason)
                                        continue
                                    
                                    logger.info(f"✅ 80/20 RATIO APPROVED: {token_name} - {ratio_reason}")
                                    
                                    logger.info(f"🧠 AI REASONING: {final_reasoning}")
                                    
                                    # Show historical patterns for transparency
                                    similar_winners = learning_result.get('prediction_details', {}).get('similar_winners', [])
                                    if similar_winners:
                                        logger.info(f"💡 Historical Winners Pattern:")
                                        for winner in similar_winners[:2]:
                                            logger.info(f"   → {winner['token_name']}: {winner['roi']:+.1f}% ROI")
                                    
                                    # Add comprehensive AI data to token for tracking and Telegram
                                    token_data['ai_confidence'] = final_confidence
                                    token_data['ai_reasoning'] = final_reasoning
                                    token_data['ai_confidence_percentage'] = ai_confidence_percentage
                                    token_data['learning_ai_confidence'] = learning_confidence
                                    token_data['signal_category'] = signal_category
                                    token_data['bullish_prediction_type'] = "80_PERCENT" if final_confidence >= 75 else "20_PERCENT"
                                    
                                    # 📊 LOG CONFIDENCE METRICS: Persist to pipeline_stats for tracking
                                    try:
                                        from pipeline_metrics_logger import log_ai_decision
                                        log_ai_decision({
                                            'token_name': token_name,
                                            'token_address': token_data.get('address', ''),
                                            'timestamp': time.time(),
                                            'ai_confidence': final_confidence,
                                            'confidence_analyzer_score': ai_confidence_percentage,
                                            'learning_ai_score': learning_confidence,
                                            'signal_category': signal_category,
                                            'conviction_score': conviction_score,
                                            'market_cap': token_data.get('market_cap', 0),
                                            'ai_reasoning': final_reasoning[:200] + ('...' if len(final_reasoning) > 200 else ''),
                                            'historical_sample_size': confidence_result.get('historical_sample_size', 0),
                                            'pattern_score': confidence_result.get('pattern_score', 0),
                                            'risk_adjustment': confidence_result.get('risk_adjustment', 0)
                                        })
                                    except Exception as e:
                                        logger.warning(f"Failed to log AI metrics for {token_name}: {e}")
                                    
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
                                
                                # Add required fields for Telegram formatting
                                # Ensure conviction_score is properly handled (fix confidence calculation)
                                if conviction_score >= 0:
                                    calculated_confidence = min(100, max(10, (conviction_score / 16.0) * 100))  # Convert to 0-100%, min 10%
                                    token_data['confidence_score'] = int(calculated_confidence)
                                    logger.info(f"🎯 Confidence calculated: conviction={conviction_score} → confidence={calculated_confidence}%")
                                else:
                                    token_data['confidence_score'] = 50  # Use moderate default instead of 0
                                    # Only override confidence if AI hasn't already set it
                                    existing_confidence = token_data.get('confidence_percentage', 0)
                                    ml_used = token_data.get('ml_confidence_used', False)
                                    
                                    if ml_used and existing_confidence > 0:
                                        logger.info(f"✅ Preserving AI confidence {existing_confidence}% despite negative conviction {conviction_score}")
                                    else:
                                        logger.warning(f"⚠️ Negative conviction score {conviction_score}, using 50% confidence")
                                token_data['signal_type'] = signal_type
                                token_data['risk_level'] = 2  # Low risk for passed tokens
                                
                                # CRITICAL: Check confidence before sending signal (prevent 0% confidence signals)
                                ai_reasoning = token_data.get('ai_reasoning', 'AI analysis complete')
                                final_confidence = token_data.get('ai_confidence', 50)
                                signal_category = token_data.get('signal_category', 'LEARNING_SIGNAL')
                                
                                # CONFIDENCE VERIFICATION: Block low confidence signals (like Gold Card rug pull)
                                should_send, confidence_reason = verify_signal_confidence(final_confidence, token_data)
                                
                                if not should_send:
                                    logger.error(f"🚨 SIGNAL BLOCKED: {token_name} - {confidence_reason}")
                                    rejection_tracker.log_rejection(token_data, "LOW_CONFIDENCE", confidence_reason)
                                    continue
                                
                                logger.info(f"✅ Confidence check PASSED: {token_name} - {confidence_reason}")
                                
                                # Log to ratio manager before sending
                                signal_ratio_manager.log_signal_sent(token_data, signal_category, final_confidence, ai_reasoning)
                                
                                telegram_success = await signal_bus.send_buy_signal(token_data, signal_type, conviction_score, ai_reasoning)
                                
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
            
            # ENHANCEMENT: Log operational metrics summary every cycle
            log_metrics_summary()
            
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