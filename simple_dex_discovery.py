#!/usr/bin/env python3
"""
Simple DexScreener Discovery Bot

This script continuously discovers new memecoin candidates from DexScreener
without complex dependencies.
"""

import os
import sys
import json
import time
import random
import logging
import requests
from datetime import datetime
from typing import Dict, List, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("simple_dex.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("simple_dex")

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
    discovered = set()
    token_data = {}
    
    try:
        token_file = os.path.join(DATA_DIR, "memecoin_candidates.json")
        if os.path.exists(token_file):
            with open(token_file, "r") as f:
                data = json.load(f)
                tokens = data.get("tokens", [])
                
                for token in tokens:
                    addr = token.get("address")
                    if addr:
                        discovered.add(addr)
                        token_data[addr] = token
                
                logger.info(f"Loaded {len(discovered)} previously discovered tokens")
    except Exception as e:
        logger.error(f"Error loading previous tokens: {e}")
    
    return discovered, token_data

def save_discovered_tokens(token_data):
    """Save discovered tokens"""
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
    logger.info("Starting memecoin discovery...")
    
    # Load previously discovered tokens
    discovered, token_data = load_discovered_tokens()
    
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
    
    # Filter to find memecoin candidates
    candidates = filter_memecoin_candidates(all_pairs)
    logger.info(f"Found {len(candidates)} potential memecoin candidates")
    
    # Filter out already discovered tokens
    new_candidates = []
    for candidate in candidates:
        addr = candidate.get("address")
        if addr not in discovered:
            new_candidates.append(candidate)
            discovered.add(addr)
            token_data[addr] = candidate
    
    logger.info(f"Discovered {len(new_candidates)} new memecoin candidates")
    
    # Save updated token data
    save_discovered_tokens(token_data)
    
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

def run_discovery_loop():
    """Run the continuous discovery loop"""
    logger.info("Starting continuous DexScreener discovery bot")
    
    try:
        while True:
            # Discover new tokens
            new_tokens = discover_new_tokens()
            
            # Sleep until next discovery
            logger.info(f"Sleeping for {DISCOVERY_INTERVAL} seconds until next discovery")
            time.sleep(DISCOVERY_INTERVAL)
            
    except KeyboardInterrupt:
        logger.info("Discovery bot stopped by user")
    except Exception as e:
        logger.error(f"Error in discovery bot: {e}")
        import traceback
        logger.error(traceback.format_exc())

if __name__ == "__main__":
    # Ensure data directory exists
    os.makedirs(DATA_DIR, exist_ok=True)
    
    # Run discovery loop
    run_discovery_loop()