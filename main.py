import os
import sys
import json
import time
import random
import logging
import requests
import threading
from datetime import datetime
from typing import Dict, List, Any
from flask import Flask, jsonify, render_template, request, Response

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("discovery.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("discovery")

# Constants
DISCOVERY_INTERVAL = 900  # 15 minutes
MAX_AGE_HOURS = 48
MIN_MARKET_CAP = 10000
MAX_MARKET_CAP = 10000000
MIN_LIQUIDITY = 5000
DATA_DIR = "data"

# Memecoin keywords
MEMECOIN_KEYWORDS = [
    "pepe", "doge", "shib", "cat", "dog", "moon", "ai", "elon", "based", 
    "meme", "wojak", "chad", "inu", "coin", "sol", "solana", "trump", "biden",
    "floki", "shiba", "crypto", "kitty"
]

# User agents
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0"
]

# Create flask app
app = Flask(__name__)

# Global variables
discovery_thread = None
discovery_running = False
latest_tokens = []
discovered_tokens = set()
token_data = {}
stats = {
    "last_run": None,
    "discovery_runs": 0,
    "total_tokens_found": 0,
    "memecoin_candidates": 0
}

# Ensure data directory exists
os.makedirs(DATA_DIR, exist_ok=True)

def get_headers():
    """Get browser-like headers"""
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "application/json",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": "https://dexscreener.com/",
        "Origin": "https://dexscreener.com"
    }

def search_tokens(query):
    """Search for tokens using DexScreener API"""
    try:
        url = f'https://api.dexscreener.com/latest/dex/search?q={query}'
        response = requests.get(url, headers=get_headers(), timeout=10)
        
        if response.status_code == 200:
            data = response.json()
            return data.get("pairs", [])
        else:
            logger.warning(f"Search failed with status {response.status_code}")
            return []
    except Exception as e:
        logger.error(f"Error searching tokens: {e}")
        return []

def filter_memecoin_candidates(pairs):
    """
    Filter pairs to find memecoin candidates.
    
    Args:
        pairs: List of token pairs from DexScreener
        
    Returns:
        List of memecoin candidates
    """
    candidates = []
    
    for pair in pairs:
        # Only process Solana tokens
        if pair.get("chainId") != "solana":
            continue
        
        base_token = pair.get("baseToken", {})
        token_address = base_token.get("address")
        
        # Skip tokens without address
        if not token_address:
            continue
        
        # Check memecoin keywords
        name = base_token.get("name", "").lower()
        symbol = base_token.get("symbol", "").lower()
        
        if not any(kw in name or kw in symbol for kw in MEMECOIN_KEYWORDS):
            continue
        
        # Check age if available
        created_at = pair.get("pairCreatedAt")
        if created_at:
            try:
                # Convert to seconds if in milliseconds
                if created_at > 1000000000000:
                    created_at = created_at / 1000
                
                # Calculate age in hours
                age_hours = (time.time() - created_at) / 3600
                
                # Skip if too old
                if age_hours > MAX_AGE_HOURS:
                    continue
                
            except:
                pass
        
        # Check market cap
        market_cap = pair.get("fdv")
        if market_cap:
            try:
                market_cap = float(market_cap)
                
                # Skip if outside our target range
                if market_cap < MIN_MARKET_CAP or market_cap > MAX_MARKET_CAP:
                    continue
            except:
                pass
        
        # Check liquidity
        liquidity = pair.get("liquidity", {}).get("usd")
        if liquidity:
            try:
                liquidity = float(liquidity)
                
                # Skip if liquidity is too low
                if liquidity < MIN_LIQUIDITY:
                    continue
            except:
                pass
        
        # Create token data
        token = {
            "address": token_address,
            "name": base_token.get("name"),
            "symbol": base_token.get("symbol"),
            "price": pair.get("priceUsd"),
            "price_change_24h": pair.get("priceChange", {}).get("h24"),
            "liquidity": liquidity,
            "volume_24h": pair.get("volume", {}).get("h24"),
            "market_cap": market_cap,
            "created_at": created_at,
            "dex_id": pair.get("dexId"),
            "source": "dexscreener",
            "discovery_time": datetime.now().isoformat()
        }
        
        # Add to candidates
        candidates.append(token)
    
    return candidates

def load_discovered_tokens():
    """Load previously discovered tokens"""
    global discovered_tokens, token_data
    
    try:
        token_file = os.path.join(DATA_DIR, "memecoin_candidates.json")
        if os.path.exists(token_file):
            with open(token_file, "r") as f:
                data = json.load(f)
                tokens = data.get("tokens", [])
                
                for token in tokens:
                    addr = token.get("address")
                    if addr:
                        discovered_tokens.add(addr)
                        token_data[addr] = token
                
                logger.info(f"Loaded {len(discovered_tokens)} previously discovered tokens")
    except Exception as e:
        logger.error(f"Error loading previous tokens: {e}")

def save_discovered_tokens():
    """Save discovered tokens"""
    global token_data
    
    try:
        # Ensure data directory exists
        os.makedirs(DATA_DIR, exist_ok=True)
        
        token_file = os.path.join(DATA_DIR, "memecoin_candidates.json")
        
        # Convert token data to list
        tokens = list(token_data.values())
        
        # Sort by discovery score (if available) or liquidity
        tokens.sort(
            key=lambda x: x.get("discovery_score", 0) or float(x.get("liquidity", 0) or 0),
            reverse=True
        )
        
        with open(token_file, "w") as f:
            json.dump({"tokens": tokens}, f, indent=2)
            
        logger.info(f"Saved {len(tokens)} tokens to {token_file}")
    except Exception as e:
        logger.error(f"Error saving tokens: {e}")

def discover_new_tokens():
    """
    Discover new memecoin candidates from DexScreener.
    
    Returns:
        List of new memecoin candidates
    """
    global latest_tokens, discovered_tokens, token_data, stats
    
    logger.info("Starting memecoin discovery...")
    
    # Update stats
    stats["last_run"] = datetime.now().isoformat()
    stats["discovery_runs"] += 1
    
    # Use multiple search terms for better coverage
    all_pairs = []
    search_terms = ["meme", "pepe", "doge", "ai", "sol"]
    random.shuffle(search_terms)
    
    for term in search_terms[:3]:  # Limit to 3 terms per run to avoid rate limits
        logger.info(f"Searching for '{term}'...")
        pairs = search_tokens(term)
        logger.info(f"Found {len(pairs)} pairs matching '{term}'")
        all_pairs.extend(pairs)
        
        # Add a small delay between requests
        time.sleep(random.uniform(1.0, 3.0))
    
    # Update stats
    stats["total_tokens_found"] += len(all_pairs)
    
    # Filter to find memecoin candidates
    candidates = filter_memecoin_candidates(all_pairs)
    logger.info(f"Found {len(candidates)} potential memecoin candidates")
    
    # Filter out already discovered tokens
    new_candidates = []
    for candidate in candidates:
        addr = candidate.get("address")
        if addr not in discovered_tokens:
            new_candidates.append(candidate)
            discovered_tokens.add(addr)
            token_data[addr] = candidate
    
    logger.info(f"Discovered {len(new_candidates)} new memecoin candidates")
    stats["memecoin_candidates"] += len(new_candidates)
    
    # Save updated token data
    save_discovered_tokens()
    
    # Update latest tokens
    latest_tokens = new_candidates
    
    # Log top new candidates
    if new_candidates:
        top_candidates = sorted(new_candidates, 
                               key=lambda x: float(x.get("liquidity") or 0),
                               reverse=True)[:3]
        
        for i, token in enumerate(top_candidates):
            logger.info(f"New candidate {i+1}: {token.get('symbol')} ({token.get('name')})")
            logger.info(f"   Price: ${token.get('price', 'N/A')}")
            logger.info(f"   Market Cap: ${token.get('market_cap', 'N/A')}, Liquidity: ${token.get('liquidity', 'N/A')}")
    
    return new_candidates

def discovery_loop():
    """Run the continuous discovery loop"""
    global discovery_running
    
    logger.info("Starting discovery loop")
    discovery_running = True
    
    try:
        while discovery_running:
            # Discover new tokens
            discover_new_tokens()
            
            # Sleep until next discovery
            logger.info(f"Sleeping for {DISCOVERY_INTERVAL} seconds until next discovery")
            for _ in range(DISCOVERY_INTERVAL // 10):
                if not discovery_running:
                    break
                time.sleep(10)
                
    except Exception as e:
        logger.error(f"Error in discovery loop: {e}")
        import traceback
        logger.error(traceback.format_exc())
    
    discovery_running = False
    logger.info("Discovery loop stopped")

def start_discovery():
    """Start the discovery thread"""
    global discovery_thread, discovery_running
    
    if discovery_thread is None or not discovery_thread.is_alive():
        discovery_running = True
        discovery_thread = threading.Thread(target=discovery_loop)
        discovery_thread.daemon = True
        discovery_thread.start()
        logger.info("Started discovery thread")
        return True
    else:
        logger.warning("Discovery thread already running")
        return False

def stop_discovery():
    """Stop the discovery thread"""
    global discovery_running
    
    discovery_running = False
    logger.info("Stopping discovery thread")
    return True

# Initialize data
load_discovered_tokens()

# Initialize function to start discovery
def init_app():
    """Initialize the app"""
    with app.app_context():
        # Start discovery thread
        start_discovery()

# Routes
@app.route('/')
def index():
    """Index page"""
    return render_template('index.html', 
                          tokens=list(token_data.values())[:50],
                          latest=latest_tokens,
                          stats=stats,
                          discovery_running=discovery_running)

@app.route('/api/tokens')
def api_tokens():
    """API endpoint for all tokens"""
    return jsonify({
        "tokens": list(token_data.values()),
        "count": len(token_data),
        "stats": stats
    })

@app.route('/api/latest')
def api_latest():
    """API endpoint for latest discovered tokens"""
    return jsonify({
        "tokens": latest_tokens,
        "count": len(latest_tokens),
        "discovered_at": stats.get("last_run")
    })

@app.route('/api/status')
def api_status():
    """API endpoint for discovery status"""
    return jsonify({
        "running": discovery_running,
        "stats": stats
    })

@app.route('/api/start', methods=['POST'])
def api_start():
    """API endpoint to start discovery"""
    success = start_discovery()
    return jsonify({
        "success": success,
        "running": discovery_running
    })

@app.route('/api/stop', methods=['POST'])
def api_stop():
    """API endpoint to stop discovery"""
    success = stop_discovery()
    return jsonify({
        "success": success,
        "running": discovery_running
    })

@app.route('/api/discover', methods=['POST'])
def api_discover():
    """API endpoint to run a single discovery"""
    tokens = discover_new_tokens()
    return jsonify({
        "success": True,
        "tokens": tokens,
        "count": len(tokens)
    })

@app.route('/logs')
def logs():
    """Stream logs"""
    def generate():
        with open('discovery.log', 'r') as f:
            # Go to the end of file
            f.seek(0, 2)
            while True:
                line = f.readline()
                if not line:
                    time.sleep(0.1)
                    continue
                yield line
    
    return Response(generate(), mimetype='text/plain')

# Start discovery thread
init_app()

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)