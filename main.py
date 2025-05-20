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
from datetime import datetime
from typing import Dict, List, Any, Optional
from flask import Flask, render_template, jsonify, request, redirect, url_for
from datetime import datetime

# Import our custom components
from solana_token_security import TokenSecurityVerifier
from integrated_security_verifier import IntegratedSecurityVerifier
from trending_keyword_generator import TrendingKeywordGenerator

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("main")

# Create Flask app
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "dev_secret_key")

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
keyword_generator = TrendingKeywordGenerator()

# In-memory storage for token data and settings
discovered_tokens = {}
trending_tokens = []
system_status = {
    "last_discovery_run": 0,
    "tokens_discovered": 0,
    "keywords_generated": 0,
    "security_checks": 0,
    "signals_generated": 0
}

# Configuration settings
config = {
    "max_token_age_hours": 72,
    "min_market_cap": 40000,
    "max_market_cap": 15000000,
    "min_5min_volume": 300,
    "discovery_interval": 30,  # seconds
    "keyword_refresh_interval": 40 * 60,  # 40 minutes
    "require_verified": False,
    "max_risk_score": 7.0
}

# Background tasks
background_tasks = []

@app.route('/')
def index():
    """Render the main dashboard"""
    # Initialize dummy tokens if needed for testing
    if not discovered_tokens:
        # Add a sample token for testing display
        token_address = f"SAMPLE_TOKEN_ADDRESS"
        discovered_tokens[token_address] = {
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
    
    # Convert discovered tokens to list for template
    tokens_list = list(discovered_tokens.values())
    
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
    """Main token discovery loop"""
    logger.info("Starting token discovery loop")
    
    while True:
        try:
            # Get next keyword to search
            keyword = keyword_generator.get_next_keyword()
            logger.info(f"Searching for tokens with keyword: {keyword}")
            
            # Update timestamp
            system_status["last_discovery_run"] = time.time()
            
            # Simulate token discovery (in a real implementation, this would
            # query various APIs to find matching tokens)
            # For this example, we'll just create a dummy token
            token_address = f"DUMMY_{int(time.time())}"
            token_data = {
                "address": token_address,
                "name": f"Token {keyword}",
                "symbol": keyword[:4].upper(),
                "market_cap": 100000,
                "volume_5m": 500,
                "price": 0.001,
                "discovered_at": time.time(),
                "discovery_keyword": keyword
            }
            
            # Verify token safety
            is_safe, security_details = await security_verifier.verify_token_safety(
                token_address,
                max_risk_score=config["max_risk_score"],
                require_verification=config["require_verified"]
            )
            
            # Only process safe tokens
            if is_safe:
                token_data["security"] = security_details
                token_data["safety_summary"] = security_verifier.get_safety_summary(
                    token_address, security_details
                )
                
                # Store the token
                discovered_tokens[token_address] = token_data
                system_status["tokens_discovered"] += 1
                logger.info(f"Discovered new token: {token_data['name']} ({token_address})")
            else:
                logger.info(f"Rejected unsafe token: {token_address}")
            
            system_status["security_checks"] += 1
            
            # Update trending tokens periodically
            current_time = time.time()
            if "last_trending_update" not in system_status or \
               current_time - system_status.get("last_trending_update", 0) > config["keyword_refresh_interval"]:
                await update_trending_tokens()
                system_status["last_trending_update"] = current_time
            
            # Wait before next discovery
            await asyncio.sleep(config["discovery_interval"])
        
        except Exception as e:
            logger.error(f"Error in token discovery: {e}")
            await asyncio.sleep(10)  # Wait a bit longer on error

async def update_trending_tokens():
    """Update trending tokens and generate keywords"""
    global trending_tokens
    
    logger.info("Updating trending tokens and keywords")
    
    try:
        # In a real implementation, this would fetch trending tokens from
        # various APIs. For this example, we'll use dummy data
        trending_tokens = [
            {"name": "Solana Floor", "symbol": "FLOOR", "market_cap": 5000000},
            {"name": "Bonk", "symbol": "BONK", "market_cap": 12000000},
            {"name": "Dogwifhat", "symbol": "WIF", "market_cap": 8000000},
            {"name": "Wen Token", "symbol": "WEN", "market_cap": 3000000},
            {"name": "Silly Dragon", "symbol": "SILLY", "market_cap": 1500000},
            {"name": "Meme Kombat", "symbol": "MK", "market_cap": 6000000},
            {"name": "Toshi", "symbol": "TOSHI", "market_cap": 2500000}
        ]
        
        # Generate keywords from trending tokens
        added_count = await keyword_generator.update_keywords_from_trending(trending_tokens)
        system_status["keywords_generated"] += added_count
        
        logger.info(f"Updated trending tokens and generated {added_count} new keywords")
        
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
            
            # Update token data
            discovered_tokens[token_address]["security"] = security_details
            discovered_tokens[token_address]["is_safe"] = is_safe
            discovered_tokens[token_address]["safety_summary"] = security_verifier.get_safety_summary(
                token_address, security_details
            )
            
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
    background_tasks = [
        asyncio.create_task(update_system_status()),
        asyncio.create_task(discover_tokens()),
        asyncio.create_task(update_trending_tokens())
    ]
    
    logger.info("Application started successfully")

@app.route('/restart')
def restart_app():
    """Restart the application and reinitialize components"""
    asyncio.create_task(startup())
    return jsonify({"status": "restarting"})

# Set up a proper way to run background tasks with Flask
import threading

# Initialize on startup
def run_async_tasks():
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(startup())
    
# Start background tasks in a separate thread
startup_thread = threading.Thread(target=run_async_tasks)
startup_thread.daemon = True
startup_thread.start()

if __name__ == "__main__":
    # Run the Flask app
    app.run(host="0.0.0.0", port=5000, debug=True)