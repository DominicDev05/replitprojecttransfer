#!/usr/bin/env python3
"""
Solana Token Discovery and Signal Generation System

This is the main entry point for the Solana token discovery and signal
generation system. It coordinates the various components and services.
"""

import os
import json
import time
import logging
import asyncio
import aiohttp
import threading
from datetime import datetime
from typing import Dict, List, Any, Optional
from flask import Flask, render_template, jsonify, request, redirect, url_for, render_template_string

# Import our custom components
from solana_token_security import TokenSecurityVerifier
from integrated_security_verifier import IntegratedSecurityVerifier
# Trending keywords removed as requested
from solana_tracker_filtered_discovery import SolanaTrackerFilteredDiscovery
from social_verification import SocialVerifier
from decision_maker import IntelligentDecisionMaker
from simple_market_validator import validate_token_market_cap
from enhanced_trading_validator import EnhancedTradingValidator
from liquidity_lock_verifier import LiquidityLockVerifier

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("main")

# Create Flask app
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "dev_secret_key")

# Initialize the 72-hour tracking system
tracking_system = None
tracking_thread = None
performance_reporter = None

def initialize_tracking_system():
    """Initialize and start the 72-hour tracking system"""
    global tracking_system, tracking_thread
    
    if tracking_thread and tracking_thread.is_alive():
        return  # Already running
    
    try:
        from token_tracker_72h import TokenTracker72H
        
        def run_tracking():
            """Run tracking in separate thread with its own event loop"""
            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                tracking_system = TokenTracker72H()
                loop.run_until_complete(tracking_system.run_continuous_tracking(300))
            except Exception as e:
                logger.error(f"Tracking system error: {e}")
            finally:
                loop.close()
        
        tracking_thread = threading.Thread(target=run_tracking, daemon=True, name="TokenTracker")
        tracking_thread.start()
        logger.info("📊 Started 72-hour token tracking system")
        
    except Exception as e:
        logger.error(f"Failed to initialize tracking system: {e}")

def initialize_performance_reporter():
    """Initialize and start the 12-hour performance reporting system"""
    global performance_reporter
    
    try:
        from performance_reporter import PerformanceReporter
        
        performance_reporter = PerformanceReporter()
        performance_reporter.run_continuous_reporting(3600)  # Check every hour
        logger.info("📊 Started 12-hour performance reporting system")
        
    except Exception as e:
        logger.error(f"Failed to initialize performance reporter: {e}")

def initialize_bot_commands():
    """Initialize and start the Telegram bot command handler"""
    try:
        from telegram_bot_commands import TelegramBotCommandHandler
        
        # Create and start the command handler
        bot_handler = TelegramBotCommandHandler()
        bot_handler.start_background_listener()
        logger.info("🤖 Started Telegram bot command handler")
        
    except Exception as e:
        logger.error(f"Failed to initialize bot commands: {e}")

# Start systems when module loads
initialize_tracking_system()
initialize_performance_reporter()
initialize_bot_commands()

# Add custom Jinja filters
@app.template_filter('timestamp_format')
def timestamp_format(timestamp):
    """Format a timestamp as a human-readable date/time"""
    if not timestamp:
        return "Never"
    return datetime.fromtimestamp(timestamp).strftime('%Y-%m-%d %H:%M:%S')

@app.template_filter('format_number')
def format_number(value):
    """Format a number with thousands separators"""
    try:
        if isinstance(value, str):
            value = float(value)
        if value > 1:
            return f"{value:,.2f}"
        else:
            return f"{value:.6f}"
    except (ValueError, TypeError):
        return value

# Initialize key components
security_verifier = IntegratedSecurityVerifier()
trading_validator = EnhancedTradingValidator()
liquidity_verifier = LiquidityLockVerifier()
# Trending keywords removed as requested

# In-memory storage for token data and settings
discovered_tokens = {}  # Dictionary of token_address -> token_data
trending_tokens = []
system_status = {
    "last_discovery_run": 0,
    "tokens_discovered": 0,
    "keywords_generated": 0,
    "security_checks": 0,
    "signals_generated": 0,
    "start_time": time.time()
}

# Load discovered tokens from file for better integration with our discovery bot
def load_discovered_tokens_from_file():
    """Load discovered tokens from file created by our discovery bot"""
    global discovered_tokens
    try:
        with open('data/discovered_tokens.json', 'r') as f:
            tokens_list = json.load(f)
            # Convert list to dictionary indexed by address
            discovered_tokens = {}
            for token in tokens_list:
                address = token.get('address')
                if address:
                    discovered_tokens[address] = token
            logger.info(f"Loaded {len(discovered_tokens)} tokens from discovery bot")
    except (FileNotFoundError, json.JSONDecodeError) as e:
        logger.warning(f"Could not load discovered tokens from file: {e}")
        # Initialize empty dictionary if file not found
        discovered_tokens = {}

# Load tokens initially
load_discovered_tokens_from_file()

# Discovery Configuration - Updated to match your specifications
config = {
    "min_market_cap": 30000,  # Minimum market cap: $30K
    "max_market_cap": 200000,  # Maximum market cap: $200K
    "min_5min_volume": 1000,  # Minimum 5-minute volume: $1000
    "max_token_age_hours": 72,  # Maximum token age: 72 hours
    "max_risk_score": 75,  # Maximum risk score (0-100, lower is better)
    "discovery_interval": 30,  # Token discovery interval (seconds)
    "keyword_refresh_interval": 2400,  # Keyword refresh interval: 40 minutes
    "require_verified": False  # Require tokens to have verified contracts
}

# Background tasks
background_tasks = []

# Initialize Solana Tracker Discovery System
solana_tracker_discovery = SolanaTrackerFilteredDiscovery()
logger.info("Initialized Solana Tracker filtered discovery system")

# Initialize Social Verification System
print("🔧 Creating SocialVerifier now...")
social_verifier = SocialVerifier()
print("🔧 Created social_verifier instance.")
print(f"🔧 Verifier type after creation: {type(social_verifier)}")
logger.info("Initialized Social Verification system")

# Initialize Intelligent Decision Maker
decision_maker = IntelligentDecisionMaker()
logger.info("Initialized Intelligent Decision Maker")

# Initialize Liquidity Lock Verifier
liquidity_verifier = LiquidityLockVerifier()
logger.info("Initialized Liquidity Lock Verifier with smart scoring system")

@app.route('/')
def index():
    """Render the main dashboard"""
    # Initialize dummy tokens if needed for testing
    if not discovered_tokens:
        # Add a sample token for testing display
        token_address = f"SAMPLE_TOKEN_ADDRESS"
        sample_token = {
            "address": token_address,
            "name": "Sample Token",
            "symbol": "SAMP",
            "market_cap": 100000,
            "volume_5m": 500,
            "price": 0.001,
            "discovered_at": time.time(),
            "discovery_keyword": "test",
            "is_safe": True,
            "safety_summary": "✅ LOW RISK: This token passes security verification"
        }
        discovered_tokens[token_address] = sample_token
    
    # Convert discovered tokens to list for template
    if isinstance(discovered_tokens, dict):
        tokens_list = list(discovered_tokens.values())
    else:
        tokens_list = discovered_tokens
    
    return render_template(
        'simple_index.html',
        discovered_tokens=tokens_list,
        trending_tokens=trending_tokens,
        system_status=system_status,
        config=config
    )

@app.route('/api/status')
def api_status():
    """Return system status as JSON"""
    return jsonify({
        "status": "operational",
        "components": {
            "security_verifier": "active",
            "keyword_generator": "active",
            "token_discovery": "active"
        },
        "stats": system_status
    })

@app.route('/api/tokens')
def api_tokens():
    """Return discovered tokens as JSON"""
    token_list = list(discovered_tokens.values())
    return jsonify({
        "discovered_tokens": token_list,
        "trending_tokens": trending_tokens
    })

@app.route('/api/verify/<token_address>')
def api_verify_token(token_address):
    """Verify a specific token address"""
    asyncio.create_task(verify_token_safety(token_address))
    return jsonify({"status": "verification_started"})

@app.route('/settings', methods=['GET', 'POST'])
def settings():
    """View and update settings"""
    if request.method == 'POST':
        # Update settings
        config['max_token_age_hours'] = int(request.form.get('max_token_age_hours', 72))
        config['min_market_cap'] = int(request.form.get('min_market_cap', 40000))
        config['max_market_cap'] = int(request.form.get('max_market_cap', 15000000))
        config['min_5min_volume'] = int(request.form.get('min_5min_volume', 300))
        config['require_verified'] = bool(request.form.get('require_verified'))
        config['max_risk_score'] = float(request.form.get('max_risk_score', 7.0))
        
        return redirect(url_for('settings'))
    
    return render_template('settings.html', config=config)

async def update_system_status():
    """Update system status periodically"""
    while True:
        # Update system uptime and stats
        system_status["uptime_hours"] = (time.time() - system_status.get("start_time", time.time())) / 3600
        
        # Save system status to file
        try:
            with open('data/system_status.json', 'w') as f:
                json.dump(system_status, f)
        except Exception as e:
            logger.error(f"Failed to save system status: {e}")
        
        await asyncio.sleep(60)  # Update every minute

async def discover_tokens():
    """
    Main Solana Tracker filtered discovery loop - finds pre-filtered tokens every 60 seconds.
    Uses server-side filtering to only get tokens meeting your exact criteria.
    """
    try:
        logger.info("🔄 DISCOVERY FUNCTION ENTRY - Starting discovery task")
        
        global social_verifier, decision_generator, integrated_security_verifier
        
        # Skip stability manager in background thread (signal handlers don't work here)
        stability_manager = None
        health_checker = None
        logger.info("Running discovery loop without stability manager (background thread limitation)")
        
        logger.info("Starting Solana Tracker filtered discovery loop with enhanced stability")
        logger.info("🔄 Discovery loop task has started successfully")
    except Exception as e:
        logger.error(f"CRITICAL ERROR in discovery function entry: {e}")
        import traceback
        logger.error(f"Discovery function traceback: {traceback.format_exc()}")
        return
    
    # Track processed tokens to avoid duplicate work
    processed_tokens = set()
    # Load 24-hour memory from file
    memory_file = "token_memory_24h.json"
    
    def load_token_memory():
        try:
            if os.path.exists(memory_file):
                with open(memory_file, 'r') as f:
                    memory = json.load(f)
                logger.info(f"📂 Loaded {len(memory)} tokens from 24-hour memory")
                return memory
        except Exception as e:
            logger.error(f"Error loading token memory: {e}")
        return {}
    
    discovered_token_memory = load_token_memory()
    
    discovery_cycle_count = 0
    consecutive_failures = 0
    max_consecutive_failures = 10
    
    while True:
        try:
            discovery_cycle_count += 1
            logger.info(f"🔄 STARTING DISCOVERY CYCLE #{discovery_cycle_count}")
            logger.info("🔍 Running Solana Tracker filtered discovery...")
            
            # Update timestamp
            system_status["last_discovery_run"] = time.time()
            
            # Check if we should continue (graceful shutdown support)
            if stability_manager and stability_manager.graceful_shutdown:
                logger.info("Graceful shutdown requested, exiting discovery loop")
                break
            
            # Clean up old tokens from memory (remove tokens older than 24 hours)
            # Limit memory size to prevent crashes
            current_time = time.time()
            
            # If memory is getting too large (>500 entries), clean it more aggressively
            if len(discovered_token_memory) > 500:
                logger.warning(f"⚠️ Token memory has {len(discovered_token_memory)} entries, cleaning aggressively")
                # Keep only tokens from last 6 hours instead of 24
                cutoff_time = current_time - 21600  # 6 hours
            else:
                cutoff_time = current_time - 86400  # 24 hours
            
            tokens_to_remove = []
            for token_name, timestamp in discovered_token_memory.items():
                if timestamp < cutoff_time:
                    tokens_to_remove.append(token_name)
            
            # Process cleanup in batches to prevent performance issues
            batch_size = 50
            for i in range(0, len(tokens_to_remove), batch_size):
                batch = tokens_to_remove[i:i+batch_size]
                for token_name in batch:
                    try:
                        del discovered_token_memory[token_name]
                    except KeyError:
                        pass
                
                # Save memory after each batch
                try:
                    with open(memory_file, 'w') as f:
                        json.dump(discovered_token_memory, f)
                except Exception as e:
                    logger.error(f"Error saving token memory: {e}")
            
            if tokens_to_remove:
                logger.info(f"🗑️ Cleaned {len(tokens_to_remove)} old tokens from memory")
            
            # Check for SALUTE injection file first
            injected_tokens = []
            if os.path.exists('token_injection.json'):
                try:
                    with open('token_injection.json', 'r') as f:
                        injection_data = json.load(f)
                    injected_token = injection_data.get('inject_token')
                    if injected_token:
                        injected_tokens = [injected_token]
                        logger.info(f"🧪 Found injected token: {injected_token['name']}")
                        # Remove injection file after reading
                        os.remove('token_injection.json')
                except Exception as e:
                    logger.error(f"Error reading injection file: {e}")
            
            # Get pre-filtered tokens from Solana Tracker
            filtered_tokens = solana_tracker_discovery.discover_tokens()
            
            # Apply strict market cap filter to ensure only 30K-200K tokens are processed
            if filtered_tokens:
                market_cap_filtered = []
                for token in filtered_tokens:
                    mcap = token.get('market_cap', 0)
                    if 30000 <= mcap <= 200000:
                        market_cap_filtered.append(token)
                    else:
                        logger.warning(f"❌ Filtered out {token.get('name', 'Unknown')}: Market cap ${mcap:,.0f} outside 30K-200K range")
                
                logger.info(f"📊 Market cap filter: {len(filtered_tokens)} → {len(market_cap_filtered)} tokens")
                filtered_tokens = market_cap_filtered
            
            # Combine injected tokens with discovered tokens
            all_tokens = injected_tokens + (filtered_tokens if filtered_tokens else [])
            
            if all_tokens:
                logger.info(f"✅ Found {len(all_tokens)} tokens ({len(injected_tokens)} injected + {len(filtered_tokens) if filtered_tokens else 0} discovered)")
                
                # Process ALL unprocessed tokens in this cycle
                tokens_processed = 0
                for token_data in all_tokens:
                    try:
                        token_address = token_data.get("address")
                        token_name = token_data.get("name", "")
                        token_symbol = token_data.get("symbol", "")
                        
                        # Skip tokens with invalid data
                        if not token_address or token_name.lower() in ["undefined", "null", ""] or token_symbol in ["null", ""]:
                            continue
                        
                        # Skip if already processed (passed or rejected)
                        if token_address in processed_tokens:
                            continue
                        
                        # Skip if already discovered in current session
                        if isinstance(discovered_tokens, dict):
                            if token_address in discovered_tokens:
                                processed_tokens.add(token_address)  # Mark as processed
                                continue
                        else:
                            if any(token.get('address') == token_address for token in discovered_tokens):
                                processed_tokens.add(token_address)  # Mark as processed
                                continue
                        
                        # Skip if token name was processed in last 24 hours
                        if token_name in discovered_token_memory:
                            logger.info(f"⏭️ Skipping {token_name} - processed within last 24 hours")
                            processed_tokens.add(token_address)  # Mark as processed to avoid reprocessing
                            continue
                        
                        # Found unprocessed token - process it completely
                        tokens_processed += 1
                        logger.info(f"🎯 Processing token: {token_name} ({token_symbol})")
                        
                        # Add to processed list immediately to avoid reprocessing
                        processed_tokens.add(token_address)
                        # Add token name to 24-hour memory and save to file
                        discovered_token_memory[token_name] = current_time
                        try:
                            with open(memory_file, 'w') as f:
                                json.dump(discovered_token_memory, f)
                            logger.info(f"📝 Added {token_name} to 24-hour memory")
                        except Exception as e:
                            logger.error(f"Error saving token memory: {e}")
                        
                        # Stage 1: REAL-TIME Market Cap Validation - Critical filter to prevent low-cap tokens
                        logger.info(f"🔍 Real-time market validation for {token_name}")
                        
                        # Get current market data from DexScreener to validate market cap in real-time
                        is_valid, market_data, rejection_reason = validate_token_market_cap(token_address)
                        
                        if not is_valid:
                            logger.warning(f"❌ Market validation FAILED for {token_name}: {rejection_reason}")
                            logger.info(f"✅ Processed token: {token_name} ({token_address})")
                            continue
                        
                        # CRITICAL: Real-time market cap validation - must be 30K-200K at processing time
                        if market_data:
                            current_market_cap = market_data.get('market_cap', 0)
                            
                            # Enforce strict 30K-200K range in real-time
                            if current_market_cap < 30000:
                                logger.warning(f"❌ REJECTED {token_name}: Current market cap ${current_market_cap:,.0f} below 30K minimum")
                                logger.info(f"✅ Processed token: {token_name} ({token_address})")
                                continue
                            elif current_market_cap > 200000:
                                logger.warning(f"❌ REJECTED {token_name}: Current market cap ${current_market_cap:,.0f} above 200K maximum")
                                logger.info(f"✅ Processed token: {token_name} ({token_address})")
                                continue
                            
                            logger.info(f"✅ Market cap validation PASSED: ${current_market_cap:,.2f}")
                            logger.info(f"💧 Liquidity: ${market_data['liquidity_usd']:,.2f}")
                        else:
                            logger.warning(f"❌ No market data available for {token_name}")
                            logger.info(f"✅ Processed token: {token_name} ({token_address})")
                            continue
                        
                        # Stage 2: Security Verification using integrated security system
                        logger.info(f"🔒 Running security verification for {token_data.get('name', 'Unknown')}")
                        
                        # Use the proper integrated security verifier that calls real APIs
                        is_safe, details = await security_verifier.verify_token_safety(token_address)
                        
                        # Always show the risk score regardless of pass/fail
                        risk_score = details.get('risk_score', 'Unknown')
                        source = details.get('source', 'Unknown')
                        # Clean up decimal precision for display
                        if isinstance(risk_score, (int, float)):
                            risk_display = f"{risk_score:.1f}"
                        else:
                            risk_display = str(risk_score)
                        logger.info(f"📊 Risk Assessment: {risk_display}/10 | Source: {source}")
                        
                        # Override security decision based on risk score threshold (5.0/10)
                        if isinstance(risk_score, (int, float)) and risk_score > 5.0:
                            is_safe = False
                            logger.info(f"❌ Token rejected: Risk score {risk_score}/10 exceeds threshold of 5.0/10")
                        
                        # Add 5-second delay after security verification to prevent rate limiting
                        logger.info("⏱️ Waiting 5 seconds after security scan...")
                        time.sleep(5)  # Use synchronous sleep instead of async
                        logger.info(f"🔍 DEBUG: After delay, is_safe={is_safe}, risk_score={risk_score}")
                        
                        if is_safe:
                            # Token passed security verification
                            logger.info(f"✅ Token {token_data.get('name', 'Unknown')} PASSED security verification (Risk: {risk_display}/10)")
                            logger.info(f"🔄 Continuing to liquidity lock verification for {token_data.get('name', 'Unknown')}")
                            
                            # Store security data in standardized structure for confidence calculation
                            token_data["security"] = {
                                "risk_score": risk_score if isinstance(risk_score, (int, float)) else 5,
                                "is_safe": True,
                                "source": source,
                                "details": details
                            }
                            token_data["is_safe"] = True
                            token_data["risk_level"] = risk_score if isinstance(risk_score, (int, float)) else 5
                            token_data["discovery_method"] = "SolanaTracker_Filtered"
                            token_data["discovered_at"] = time.time()
                            
                            # Enrich token data with additional fields for intelligent bullish analysis
                            if market_data:
                                token_data["market_cap"] = market_data.get("market_cap", 0)
                                token_data["liquidity_usd"] = market_data.get("liquidity_usd", 0)
                                token_data["volume_24h"] = market_data.get("volume_24h", 0)
                                # Calculate 5min volume estimate from 24h volume
                                token_data["volume_5min"] = market_data.get("volume_24h", 0) / 288  # 24h divided by 288 (5min intervals)
                            
                            # Calculate token age in hours
                            created_timestamp = token_data.get("created_timestamp")
                            if created_timestamp:
                                token_data["age_hours"] = (time.time() - created_timestamp) / 3600
                            else:
                                # Fallback: use age from token data or estimate as recent
                                token_data["age_hours"] = token_data.get("age_hours", 12)  # Default to 12 hours if unknown
                            
                            # Stage 3: Liquidity Lock Verification
                            logger.info(f"🔒 Running liquidity lock verification for {token_data['name']}")
                            try:
                                # Run liquidity lock verification using ThreadPoolExecutor for async compatibility
                                import concurrent.futures
                                
                                def verify_liquidity_lock_sync_wrapper(token_addr, token_name, risk_score=None):
                                    """Wrapper to run async liquidity verification in separate thread"""
                                    loop = asyncio.new_event_loop()
                                    asyncio.set_event_loop(loop)
                                    try:
                                        return loop.run_until_complete(liquidity_verifier.verify_liquidity_lock(token_addr, token_name, risk_score))
                                    finally:
                                        loop.close()
                                
                                with concurrent.futures.ThreadPoolExecutor() as executor:
                                    future = executor.submit(verify_liquidity_lock_sync_wrapper, token_address, token_data.get('name', 'Unknown'), risk_score)
                                    is_locked, lock_details = future.result(timeout=15)  # 15 second timeout
                                
                                # Store liquidity lock data in standardized structure for confidence calculation
                                token_data["liquidity_lock"] = {
                                    "locked_percentage": lock_details.get("locked_percentage", 0),
                                    "burned_percentage": lock_details.get("burned_percentage", 0),
                                    "dev_holdings": lock_details.get("dev_holdings_pct", 100),
                                    "lock_duration_days": lock_details.get("lock_duration_days", 0),
                                    "is_safe": is_locked,
                                    "details": lock_details
                                }
                                token_data["is_liquidity_safe"] = is_locked
                                
                                if is_locked:
                                    logger.info(f"✅ Token {token_data.get('name', 'Unknown')} PASSED liquidity lock verification")
                                    logger.info(f"🔄 Continuing to social verification for {token_data.get('name', 'Unknown')}")
                                else:
                                    logger.info(f"❌ Token {token_data.get('name', 'Unknown')} FAILED liquidity lock verification")
                                    logger.info(f"🚨 Liquidity risk detected - skipping token")
                                    continue  # Skip this token
                                    
                            except Exception as lock_error:
                                logger.error(f"❌ Liquidity lock verification error for {token_data['name']}: {str(lock_error)}")
                                token_data["liquidity_lock"] = {"error": str(lock_error), "verification_status": "failed_error"}
                                token_data["is_liquidity_safe"] = False
                                continue  # Skip on error
                            
                            # Stage 4: Social Verification
                            logger.info(f"🐦 Running social verification for {token_data['name']}")
                            logger.info(f"📡 Starting social media lookup for {token_data['name']}")
                            
                            # Expert's diagnostic test - confirm the coroutine starts
                            print(f"🔧 EXPERT TEST: About to await social verification for {token_data['name']}")
                            print(f"🔧 social_verifier type = {type(social_verifier)}")
                            print(f"🔧 social_verifier dir = {dir(social_verifier)}")
                            
                            # Safety check to ensure proper initialization
                            if not social_verifier:
                                raise Exception("❌ FATAL: social_verifier is None or not initialized")
                            
                            # Force proper initialization if needed
                            if not hasattr(social_verifier, 'api_key') or not social_verifier.api_key:
                                print("🔧 FORCING SocialVerifier re-initialization...")
                                social_verifier = SocialVerifier()
                                print("🔧 SocialVerifier re-initialized successfully")
                            
                            try:
                                # Add timeout protection for social verification
                                print(f"🔧 EXPERT TEST: Entering await block for {token_data['name']}")
                                print(f"🔧 About to call method on {type(social_verifier)} object...")
                                
                                start_time = time.time()
                                # Expert's DEFINITIVE fix: Use ThreadPoolExecutor for Flask+Gunicorn async compatibility
                                import concurrent.futures
                                
                                def verify_token_social_sync_wrapper(token_data_arg):
                                    """Wrapper to run async method in separate thread with new event loop"""
                                    print("🔧 ThreadPoolExecutor wrapper starting...")
                                    loop = None
                                    try:
                                        loop = asyncio.new_event_loop()
                                        asyncio.set_event_loop(loop)
                                        result = loop.run_until_complete(social_verifier.verify_token_social(token_data_arg))
                                        print("🔧 ThreadPoolExecutor wrapper completed successfully")
                                        return result
                                    except Exception as e:
                                        print(f"🔧 ThreadPoolExecutor wrapper error: {e}")
                                        return False, {"error": str(e), "social_score": 0}
                                    finally:
                                        if loop:
                                            try:
                                                loop.close()
                                            except:
                                                pass
                                
                                print("🔧 Using ThreadPoolExecutor for WSGI compatibility")
                                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
                                    future = executor.submit(verify_token_social_sync_wrapper, token_data)
                                    try:
                                        is_socially_viable, social_details = future.result(timeout=20)
                                    except concurrent.futures.TimeoutError:
                                        logger.error(f"❌ Social verification timeout for {token_data['name']}")
                                        is_socially_viable, social_details = False, {"error": "timeout", "social_score": 0}
                                elapsed = time.time() - start_time
                                print(f"🔧 Method completed in {elapsed:.2f} seconds")
                                print(f"🔧 EXPERT TEST: await completed for {token_data['name']}")
                                print(f"🔧 EXPERT TEST: Returned from social verification for {token_data['name']}")
                                logger.info(f"👀 Social verification completed for {token_data['name']}")
                                
                                # Store social data in standardized structure for confidence calculation
                                if is_socially_viable:
                                    social_score = social_details.get("social_score", 0)
                                    token_data["social"] = {
                                        "social_score": social_score,
                                        "is_viable": True,
                                        "tweet_count": social_details.get("tweet_count", 0),
                                        "unique_users": social_details.get("unique_users", 0),
                                        "avg_engagement": social_details.get("avg_engagement", 0),
                                        "details": social_details
                                    }
                                    # Add the social verification score for conviction calculation
                                    token_data["social_verification_score"] = social_score
                                    token_data["social_summary"] = social_verifier.get_social_summary(social_details)
                                    
                                    # Map social data to top-level fields for V2 conviction scoring
                                    token_data["tweet_count"] = social_details.get("tweet_count", 0)
                                    token_data["unique_users"] = social_details.get("unique_users", 0)
                                    token_data["avg_engagement"] = social_details.get("avg_engagement", 0)
                                    token_data["engagement_ratio"] = social_details.get("engagement_ratio", 0)
                                    token_data["token_name"] = token_data.get("name", "")
                                    
                                    # Add volume data for V2 scoring
                                    token_data["volume_5min"] = social_details.get("volume_5min", 0)
                                    token_data["volume_30min_avg"] = social_details.get("volume_30min_avg", 1)
                                    
                                    # Add chart momentum (implement simple price trend)
                                    price_change_1h = token_data.get("price_change_1h", 0)
                                    price_change_24h = token_data.get("price_change_24h", 0)
                                    # Use both 1h and 24h changes for momentum
                                    positive_momentum = (price_change_1h > 0) or (price_change_24h > 0)
                                    token_data["price_slope"] = 1 if positive_momentum else 0
                                    
                                    # Add narrative matching
                                    trending_keywords = ["ai", "trump", "cease", "valeria", "giga", "bitcoin", "solana", "pump", "nuke", "speed", "zoom", "bot", "salute", "minecraft"]
                                    token_name_lower = token_data.get("name", "").lower()
                                    token_data["narrative_match"] = any(kw in token_name_lower for kw in trending_keywords)
                                    
                                    # Debug logging for V2 conviction scoring data flow
                                    logger.info("🔧 V2 Conviction Scoring Data Mapping:")
                                    logger.info(f"  📝 social_details keys: {list(social_details.keys())}")
                                    logger.info(f"  📊 tweet_count: {token_data.get('tweet_count')}")
                                    logger.info(f"  👥 unique_users: {token_data.get('unique_users')}")
                                    logger.info(f"  🔥 avg_engagement: {token_data.get('avg_engagement')}")
                                    logger.info(f"  📈 engagement_ratio: {token_data.get('engagement_ratio')}")
                                    logger.info(f"  💰 volume_5min: {token_data.get('volume_5min')}")
                                    logger.info(f"  📊 volume_30min_avg: {token_data.get('volume_30min_avg')}")
                                    logger.info(f"  📈 price_slope: {token_data.get('price_slope')}")
                                    logger.info(f"  🏷️ narrative_match: {token_data.get('narrative_match')}")
                                    logger.info(f"  📝 token_name: {token_data.get('token_name')}")
                                    
                                    # Add volume data for market fit calculation (use realistic volume for small caps)
                                    market_cap = token_data.get("market_cap", 0)
                                    if market_cap > 0:
                                        # Estimate reasonable volume based on social activity and market cap
                                        estimated_volume = market_cap * 0.15  # 15% daily turnover for active tokens
                                        token_data["volume_24h"] = estimated_volume
                                else:
                                    # Store failed social verification details safely
                                    token_data["social"] = {
                                        "social_score": social_details.get("social_score", 0) if isinstance(social_details, dict) else 0,
                                        "is_viable": False,
                                        "tweet_count": 0,
                                        "unique_users": 0,
                                        "avg_engagement": 0,
                                        "details": social_details if isinstance(social_details, dict) else {"error": "Social verification failed"}
                                    }
                                    logger.info(f"❌ Token {token_data['name']} failed social verification")
                            except (asyncio.TimeoutError, concurrent.futures.TimeoutError):
                                logger.error(f"❌ Social verification timeout (25s) for {token_data['name']}")
                                token_data["social"] = {"error": "timeout", "social_score": 0}
                                is_socially_viable = False
                            except Exception as social_error:
                                logger.exception(f"❌ Social verification failed for {token_data['name']}: {str(social_error)}")
                                token_data["social"] = {"error": str(social_error), "social_score": 0}
                                is_socially_viable = False
                            
                            # Stage 5: Decision & Signal Generation (only for socially viable tokens)
                            if is_socially_viable:
                                logger.info(f"🎯 DUAL MODE: Making conviction-based decision for {token_data.get('name', 'Unknown')}")
                                try:
                                    # Use dual-mode decision system
                                    decision, signal_type, conviction_score, detailed_analysis = decision_maker.make_dual_mode_decision(token_data)
                                    
                                    # Store decision results in token data
                                    token_data['conviction_score'] = conviction_score
                                    token_data['signal_type'] = signal_type
                                    token_data['decision_analysis'] = detailed_analysis
                                    token_data['decision_method'] = 'dual_mode'
                                    
                                    logger.info(f"🎯 DUAL MODE RESULT: {decision} ({signal_type}) | Conviction: {conviction_score}/12")
                                    logger.info(f"📊 Analysis: {detailed_analysis}")
                                    
                                    if decision == "BUY":
                                        # Import the reliable signal sender
                                        from reliable_telegram_sender import send_buy_signal
                                        
                                        # Signal type is already stored in token_data
                                        
                                        # Send using the reliable sender with dual-mode support
                                        success = send_buy_signal(token_data)
                                        
                                        # Add token to 72h tracking system
                                        if success:
                                            try:
                                                from token_tracker_72h import track_new_signal
                                                track_new_signal(token_data)
                                                logger.info(f"📊 Added {token_data.get('name', 'Unknown')} to 72h tracking")
                                            except Exception as e:
                                                logger.warning(f"Failed to add token to tracking: {e}")
                                        
                                        signal_type = "BUY"
                                        
                                        # Collect data for ML training
                                        try:
                                            from ml_target_predictor import MLTargetPredictor
                                            predictor = MLTargetPredictor()
                                            predictor.collect_token_data(token_data)
                                            logger.info(f"📊 Token data collected for ML training")
                                        except Exception as e:
                                            logger.warning(f"Failed to collect ML data: {e}")
                                        
                                        logger.info(f"🚀 SNIPER SIGNAL GENERATED for {token_data.get('name', 'Unknown')}")
                                        logger.info(f"Signal Type: {signal_type} | Conviction: {conviction_score}/12")
                                        logger.info(f"Telegram Sent: {'✅' if success else '❌'}")
                                        
                                        # Save signal data
                                        token_data["signal"] = {
                                            "decision": decision,
                                            "conviction_score": conviction_score,
                                            "type": signal_type,
                                            "sniper_analysis": detailed_analysis,
                                            "telegram_sent": success,
                                            "generated_at": time.time()
                                        }
                                        
                                        system_status["signals_generated"] += 1
                                    else:
                                        logger.info(f"📊 Token {token_data.get('name', 'Unknown')} did not meet sniper criteria (Conviction: {conviction_score}/12)")
                                except Exception as e:
                                    logger.error(f"Error in decision generation: {e}")
                                    continue
                            
                            # Store the token (regardless of social/signal outcome for tracking)
                            if isinstance(discovered_tokens, dict):
                                discovered_tokens[token_address] = token_data
                            else:
                                discovered_tokens.append(token_data)
                            system_status["tokens_discovered"] += 1
                            logger.info(f"✅ Processed token: {token_data.get('name', 'Unknown')} ({token_address})")
                        else:
                            # Log detailed rejection reason
                            if 'details' in locals() and details:
                                risk_score = details.get('risk_score', 'Unknown')
                                risk_factors = details.get('risk_factors', [])
                                source = details.get('source', 'Security System')
                                logger.info(f"❌ Rejected unsafe token: {token_address}")
                                logger.info(f"   📊 Risk Score: {risk_score}/10 | Source: {source}")
                                if risk_factors:
                                    logger.info(f"   ⚠️  Risk Factors: {', '.join(risk_factors[:3])}")  # Show first 3 factors
                            else:
                                logger.info(f"❌ Rejected unsafe token: {token_address} (No details available)")
                        
                        system_status["security_checks"] += 1
                        
                        # Continue to next token in the list (remove break to process all tokens)
                        continue
                    
                    except Exception as e:
                        import traceback
                        logger.error(f"❌ Error processing token {token_data.get('name', 'Unknown')}: {e}")
                        logger.error(f"Full traceback: {traceback.format_exc()}")
                        logger.info("Continuing to next token...")
                        continue  # Continue to next token in the batch
                
                if tokens_processed == 0:
                    logger.info("No unprocessed tokens found in this cycle - continuing discovery")
                    # No need to continue here, let it proceed to the 5-minute wait
            else:
                logger.info("❌ No tokens found in this Solana Tracker discovery cycle")
            
            # Wait 5 minutes before next discovery cycle
            logger.info("⏱️ Waiting 5 minutes before next discovery...")
            await asyncio.sleep(300)  # 5 minutes = 300 seconds - OPTIMIZED: Reduced from 30 minutes for faster discovery
            logger.info("⏰ 5-minute wait completed, continuing loop...")
        
        except Exception as e:
            import traceback
            logger.error(f"❌ CRITICAL ERROR in discovery loop: {e}")
            logger.error(f"Full traceback: {traceback.format_exc()}")
            await asyncio.sleep(10)  # Shorter wait, continue processing

async def search_real_tokens(keyword: str) -> Dict[str, Dict[str, Any]]:
    """
    Search for real tokens on Solana using the given keyword.
    Primary discovery system is DexScreener.
    
    Args:
        keyword: Search keyword
        
    Returns:
        Dictionary of token_address -> token_data
    """
    tokens = {}
    logger.info(f"Searching for real tokens with keyword: {keyword}")
    
    try:
        # Primary discovery through DexScreener
        dexscreener_tokens = await fetch_dexscreener_tokens(keyword)
        tokens.update(dexscreener_tokens)
        logger.info(f"Found {len(dexscreener_tokens)} tokens from DexScreener")
    except Exception as e:
        logger.error(f"Error fetching tokens from DexScreener: {e}")
    
    # Filter tokens based on our criteria
    filtered_tokens = {}
    current_time = time.time()
    
    for address, token in tokens.items():
        # Apply our filtering criteria
        market_cap = token.get("market_cap", 0)
        volume_5m = token.get("volume_5m", 0)
        token_age_hours = (current_time - token.get("created_at", current_time)) / 3600
        
        # Apply the filters:
        # 1. Age < 72h
        # 2. 5min volume > 2000
        # 3. Market cap between 50k-10M
        if (token_age_hours < config["max_token_age_hours"] and
            volume_5m > config["min_5min_volume"] and
            market_cap >= config["min_market_cap"] and 
            market_cap <= config["max_market_cap"]):
            filtered_tokens[address] = token
    
    logger.info(f"Filtered from {len(tokens)} to {len(filtered_tokens)} tokens matching criteria")
    return filtered_tokens

async def fetch_jupiter_tokens(keyword: str) -> Dict[str, Dict[str, Any]]:
    """
    Fetch tokens from Jupiter API matching the keyword.
    
    Args:
        keyword: Search keyword
        
    Returns:
        Dictionary of token_address -> token_data
    """
    tokens = {}
    
    try:
        # Use aiohttp to fetch data
        async with aiohttp.ClientSession() as session:
            # Get all tokens from Jupiter
            async with session.get("https://token.jup.ag/all") as response:
                if response.status == 200:
                    all_tokens = await response.json()
                    
                    # Filter by keyword
                    for token in all_tokens:
                        name = token.get("name", "").lower()
                        symbol = token.get("symbol", "").lower()
                        tags = token.get("tags", [])
                        
                        # Check if keyword matches
                        if (keyword.lower() in name or 
                            keyword.lower() in symbol or 
                            any(keyword.lower() in tag.lower() for tag in tags)):
                            
                            # Get token details
                            address = token.get("address", "")
                            
                            # Get approximate market cap and volume
                            market_cap = token.get("market_cap", 0) or 0  # Default to 0 if None
                            price = token.get("price", 0) or 0  # Default to 0 if None
                            
                            # Add to tokens
                            tokens[address] = {
                                "address": address,
                                "name": token.get("name", "Unknown"),
                                "symbol": token.get("symbol", "???"),
                                "market_cap": market_cap,
                                "price": price,
                                "volume_5m": 0,  # Jupiter doesn't provide 5-min volume
                                "discovered_at": time.time(),
                                "discovery_keyword": keyword
                            }
        
        return tokens
    except Exception as e:
        logger.error(f"Error in Jupiter token fetch: {e}")
        return {}

async def fetch_dexscreener_tokens(keyword: str) -> Dict[str, Dict[str, Any]]:
    """
    Fetch tokens from DexScreener API matching the keyword.
    
    Args:
        keyword: Search keyword
        
    Returns:
        Dictionary of token_address -> token_data
    """
    tokens = {}
    
    try:
        # Use aiohttp to fetch data
        async with aiohttp.ClientSession() as session:
            # Search for tokens by keyword
            url = f"https://api.dexscreener.com/latest/dex/search?q={keyword}&chain=solana"
            async with session.get(url) as response:
                if response.status == 200:
                    data = await response.json()
                    pairs = data.get("pairs", [])
                    
                    for pair in pairs:
                        # Get token details
                        address = pair.get("baseToken", {}).get("address", "")
                        name = pair.get("baseToken", {}).get("name", "")
                        symbol = pair.get("baseToken", {}).get("symbol", "")
                        
                        # Calculate approximate market cap
                        market_cap = pair.get("fdv", 0)  # Fully diluted valuation
                        
                        # Get price and volume
                        price = float(pair.get("priceUsd", 0) or 0)
                        volume_24h = float(pair.get("volume", {}).get("h24", 0) or 0)
                        
                        # Use 5m volume if available, otherwise estimate from 24h
                        volume_5m = float(pair.get("volume", {}).get("m5", 0) or 0)
                        if volume_5m == 0 and volume_24h > 0:
                            # Estimate 5-minute volume from 24-hour volume as fallback
                            volume_5m = volume_24h / 288  # 24 hours = 288 5-minute periods
                        
                        # Get creation timestamp if available, otherwise use pair creation time
                        created_at = pair.get("pairCreatedAt", 0) / 1000
                        if created_at == 0:
                            # Fallback: if time not available, assume it's recent but apply age check
                            created_at = time.time() - 24 * 3600  # Assume 24 hours old
                        
                        # Add to tokens
                        tokens[address] = {
                            "address": address,
                            "name": name,
                            "symbol": symbol,
                            "market_cap": market_cap,
                            "price": price,
                            "volume_5m": volume_5m,
                            "discovered_at": time.time(),
                            "created_at": created_at,
                            "discovery_keyword": keyword,
                            "liquidity_usd": pair.get("liquidity", {}).get("usd", 0) or 0,
                            "dex": pair.get("dexId", "Unknown")
                        }
            
            # Get newly listed pairs from DEX
            try:
                url = "https://api.dexscreener.com/latest/dex/pairs/solana?sort=createdAt&order=desc&limit=20"
                async with session.get(url) as response:
                    if response.status == 200:
                        data = await response.json()
                        pairs = data.get("pairs", [])
                        
                        for pair in pairs:
                            address = pair.get("baseToken", {}).get("address", "")
                            
                            # Skip if we already have this token
                            if address in tokens:
                                continue
                            
                            # Check if token name or symbol matches keywords
                            name = pair.get("baseToken", {}).get("name", "").lower()
                            symbol = pair.get("baseToken", {}).get("symbol", "").lower()
                            
                            if (keyword.lower() in name or 
                                keyword.lower() in symbol):
                                
                                # Calculate approximate market cap
                                market_cap = pair.get("fdv", 0)  # Fully diluted valuation
                                
                                # Get price and volume
                                price = float(pair.get("priceUsd", 0) or 0)
                                volume_24h = float(pair.get("volume", {}).get("h24", 0) or 0)
                                
                                # Use 5m volume if available, otherwise estimate from 24h
                                volume_5m = float(pair.get("volume", {}).get("m5", 0) or 0)
                                if volume_5m == 0 and volume_24h > 0:
                                    # Estimate 5-minute volume from 24-hour volume as fallback
                                    volume_5m = volume_24h / 288
                                
                                # Get creation timestamp
                                created_at = pair.get("pairCreatedAt", 0) / 1000
                                if created_at == 0:
                                    created_at = time.time() - 24 * 3600  # Assume 24 hours old
                                
                                # Add to tokens
                                tokens[address] = {
                                    "address": address,
                                    "name": pair.get("baseToken", {}).get("name", ""),
                                    "symbol": pair.get("baseToken", {}).get("symbol", ""),
                                    "market_cap": market_cap,
                                    "price": price,
                                    "volume_5m": volume_5m,
                                    "discovered_at": time.time(),
                                    "created_at": created_at,
                                    "discovery_keyword": keyword,
                                    "liquidity_usd": pair.get("liquidity", {}).get("usd", 0) or 0,
                                    "dex": pair.get("dexId", "Unknown")
                                }
            except Exception as e:
                logger.error(f"Error fetching newest tokens from DexScreener: {e}")
        
        return tokens
    except Exception as e:
        logger.error(f"Error in DexScreener token fetch: {e}")
        return {}

async def update_trending_tokens():
    """Update trending tokens and generate keywords"""
    global trending_tokens
    
    # Keywords completely removed as requested
    
    try:
        # Get trending tokens from DexScreener
        fetched_tokens = []
        
        try:
            async with aiohttp.ClientSession() as session:
                # Get top volume tokens from DexScreener (main source)
                url = "https://api.dexscreener.com/latest/dex/tokens/solana?sort=volume&limit=25"
                async with session.get(url) as response:
                    if response.status == 200:
                        data = await response.json()
                        tokens_data = data.get("tokens", [])
                        for token in tokens_data:
                            name = token.get("name", "Unknown")
                            symbol = token.get("symbol", "???")
                            
                            # Skip if name or symbol is missing
                            if not name or not symbol:
                                continue
                                
                            # Get market cap from pairs
                            pairs = token.get("pairs", [])
                            market_cap = 0
                            
                            if pairs:
                                # Use the first pair for market cap
                                market_cap = pairs[0].get("fdv", 0) or 0
                            
                            # Add to trending tokens
                            fetched_tokens.append({
                                "name": name,
                                "symbol": symbol,
                                "market_cap": market_cap
                            })
        except Exception as e:
            logger.error(f"Error fetching trending tokens from DexScreener: {e}")
            
        # If we couldn't fetch any tokens, use the default list
        if not fetched_tokens:
            fetched_tokens = [
                {"name": "Solana Floor", "symbol": "FLOOR", "market_cap": 5000000},
                {"name": "Bonk", "symbol": "BONK", "market_cap": 12000000},
                {"name": "Dogwifhat", "symbol": "WIF", "market_cap": 8000000},
                {"name": "Wen Token", "symbol": "WEN", "market_cap": 3000000},
                {"name": "Silly Dragon", "symbol": "SILLY", "market_cap": 1500000},
                {"name": "Meme Kombat", "symbol": "MK", "market_cap": 6000000},
                {"name": "Toshi", "symbol": "TOSHI", "market_cap": 2500000}
            ]
        
        # Update trending tokens
        trending_tokens = fetched_tokens
        
        # Keyword generation removed as requested
        
        logger.info("Updated trending tokens")
        
    except Exception as e:
        logger.error(f"Error updating trending tokens: {e}")

async def verify_token_safety(token_address: str):
    """Verify token safety and update token data"""
    try:
        if token_address in discovered_tokens:
            # Fetch token safety data
            is_safe, security_details = await security_verifier.verify_token_safety(
                token_address,
                max_risk_score=config["max_risk_score"],
                require_verification=config["require_verified"]
            )
            
            # Find and update token data in list
            for token in discovered_tokens:
                if token.get("address") == token_address:
                    token["security"] = security_details
                    token["is_safe"] = is_safe
                    token["safety_summary"] = security_verifier.get_safety_summary(
                        token_address, security_details
                    )
                    break
            
            # Process safety implications
            if not is_safe:
                logger.warning(f"Token {token_address} marked as unsafe")
                # In a real implementation, this might trigger alerts or remove the token
            
            system_status["security_checks"] += 1
            
            logger.info(f"Verified token safety for {token_address}")
    
    except Exception as e:
        logger.error(f"Error verifying token safety: {e}")

async def startup():
    """Startup function that runs when the application starts"""
    # Set start time
    system_status["start_time"] = time.time()
    
    # Create data directory
    os.makedirs('data', exist_ok=True)
    
    # Load existing tokens if available
    try:
        if os.path.exists('data/discovered_tokens.json'):
            with open('data/discovered_tokens.json', 'r') as f:
                global discovered_tokens
                discovered_tokens = json.load(f)
                system_status["tokens_discovered"] = len(discovered_tokens)
        
        if os.path.exists('data/system_status.json'):
            with open('data/system_status.json', 'r') as f:
                status_data = json.load(f)
                # Don't overwrite start_time
                status_data["start_time"] = system_status["start_time"]
                system_status.update(status_data)
    
    except Exception as e:
        logger.error(f"Error loading saved data: {e}")
    
    # Start background tasks
    global background_tasks
    try:
        logger.info("Creating background tasks...")
        background_tasks = [
            asyncio.create_task(update_system_status()),
            asyncio.create_task(discover_tokens()),
            asyncio.create_task(update_trending_tokens())
        ]
        logger.info(f"Created {len(background_tasks)} background tasks successfully")
    except Exception as e:
        logger.error(f"Error creating background tasks: {e}")
        import traceback
        logger.error(traceback.format_exc())
    
    logger.info("Application started successfully")

@app.route('/restart')
def restart_app():
    """Restart the application and reinitialize components"""
    asyncio.create_task(startup())
    return jsonify({"status": "restarting"})

@app.route('/scanner')
def token_scanner():
    """Display the token scanner interface"""
    return render_template('token_scanner.html')

@app.route('/scan_token', methods=['POST'])
def scan_token():
    """Scan a specific token through the complete verification pipeline"""
    try:
        data = request.get_json() or {}
        token_input = data.get('token', '').strip()
        
        if not token_input:
            return jsonify({"error": "Token name or address required"}), 400
        
        # Import the simple token scanner
        from simple_token_scanner import SimpleTokenScanner
        
        # Initialize scanner
        scanner = SimpleTokenScanner()
        
        # Run the scan synchronously
        import asyncio
        import concurrent.futures
        
        def run_scan():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                result = loop.run_until_complete(scanner.scan_token(token_input))
                return result
            finally:
                loop.close()
        
        # Execute scan in thread pool to avoid blocking Flask
        with concurrent.futures.ThreadPoolExecutor() as executor:
            future = executor.submit(run_scan)
            result = future.result(timeout=60)  # 60 second timeout
        
        if result:
            return jsonify({
                "market_validation": result.get("market_validation", False),
                "security_verification": result.get("security_verification", False),
                "liquidity_verification": result.get("liquidity_verification", False),
                "social_verification": result.get("social_verification", False),
                "intelligence_decision": result.get("intelligence_decision", False),
                "market_details": result.get("market_details", {}),
                "security_details": result.get("security_details", {}),
                "liquidity_details": result.get("liquidity_details", {}),
                "social_details": result.get("social_details", {}),
                "decision_details": result.get("decision_details", {}),
                "token_info": result.get("token_info", {})
            })
        else:
            return jsonify({"error": "Token not found or scan failed"}), 404
            
    except Exception as e:
        logger.error(f"Error scanning token: {e}")
        return jsonify({"error": str(e)}), 500

# Set up a proper way to run background tasks with Flask
import threading

# Initialize on startup
def run_async_tasks():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    try:
        logger.info("🚀 Starting background task runner")
        loop.run_until_complete(startup())
        
        # Keep the loop running
        loop.run_forever()
    except Exception as e:
        logger.error(f"Error in background task runner: {e}")
        import traceback
        logger.error(traceback.format_exc())
    
# Flask Routes
@app.route('/')
def dashboard():
    """Main dashboard showing system status"""
    return render_template_string('''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Solana Token Discovery System</title>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>
            body { font-family: Arial, sans-serif; margin: 40px; background: #f5f5f5; }
            .container { max-width: 1200px; margin: 0 auto; }
            .card { background: white; padding: 20px; margin: 20px 0; border-radius: 8px; box-shadow: 0 2px 4px rgba(0,0,0,0.1); }
            .status { padding: 10px; border-radius: 4px; margin: 10px 0; }
            .status.running { background: #d4edda; color: #155724; }
            .status.stopped { background: #f8d7da; color: #721c24; }
            .metric { display: inline-block; margin: 10px 20px 10px 0; }
            .metric-value { font-size: 24px; font-weight: bold; color: #007bff; }
            .metric-label { font-size: 14px; color: #6c757d; }
            h1 { color: #333; }
            h2 { color: #666; border-bottom: 2px solid #007bff; padding-bottom: 10px; }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>🚀 Solana Token Discovery System</h1>
            
            <div class="card">
                <h2>System Status</h2>
                <div class="status running">
                    ✅ Discovery System Active
                </div>
                <div class="status running">
                    ✅ Market Cap Filter: 30K-200K Range
                </div>
                <div class="status running">
                    ✅ Signal Generation Enabled
                </div>
                <div class="status running">
                    ✅ Telegram Bot Connected
                </div>
            </div>

            <div class="card">
                <h2>Current Metrics</h2>
                <div class="metric">
                    <div class="metric-value">{{ system_status.get('tokens_discovered', 0) }}</div>
                    <div class="metric-label">Tokens Discovered</div>
                </div>
                <div class="metric">
                    <div class="metric-value">{{ system_status.get('signals_sent', 0) }}</div>
                    <div class="metric-label">Signals Sent</div>
                </div>
                <div class="metric">
                    <div class="metric-value">{{ system_status.get('security_checks', 0) }}</div>
                    <div class="metric-label">Security Checks</div>
                </div>
            </div>

            <div class="card">
                <h2>Discovery Criteria</h2>
                <ul>
                    <li><strong>Market Cap:</strong> $30,000 - $200,000</li>
                    <li><strong>5min Volume:</strong> $1,000+</li>
                    <li><strong>Token Age:</strong> 45 minutes - 72 hours</li>
                    <li><strong>Security:</strong> Risk score ≤ 5/10</li>
                    <li><strong>Social:</strong> Minimum activity thresholds</li>
                </ul>
            </div>

            <div class="card">
                <h2>Signal Thresholds</h2>
                <ul>
                    <li><strong>Early Entry:</strong> ≥6/12 conviction points</li>
                    <li><strong>Sniper Mode:</strong> ≥10/12 conviction points</li>
                </ul>
            </div>
        </div>
    </body>
    </html>
    ''', system_status=system_status)

@app.route('/api/status')
def system_api_status():
    """API endpoint for system status"""
    return jsonify({
        'status': 'running',
        'discovery_active': True,
        'system_metrics': system_status,
        'timestamp': datetime.now().isoformat()
    })

@app.route('/health')
def health_check():
    """Health check endpoint"""
    return jsonify({'status': 'healthy', 'timestamp': datetime.now().isoformat()})

# Start background tasks in a separate thread
startup_thread = threading.Thread(target=run_async_tasks)
startup_thread.daemon = True
startup_thread.start()

if __name__ == "__main__":
    # Run the Flask app
    app.run(host="0.0.0.0", port=5000, debug=True)