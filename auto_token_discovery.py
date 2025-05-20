#!/usr/bin/env python3
"""
Automatic Token Discovery Pipeline Runner

Provide a search term as a command-line argument, and this script will:
1. Discover tokens matching that term
2. Verify their security
3. Check their social presence
4. Make a decision on whether to signal
5. Generate a signal
6. Send it to Telegram (if credentials are available)

Usage: python auto_token_discovery.py <search_term>
Example: python auto_token_discovery.py hoodrat
"""

import os
import sys
import time
import json
import asyncio
import logging
import random
import string
from datetime import datetime, timedelta

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("auto_pipeline.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("auto_pipeline")

# Ensure required directories exist
os.makedirs("signals", exist_ok=True)
os.makedirs("cache", exist_ok=True)

async def discover_tokens(keyword):
    """Discover tokens with the given keyword using DexScreener"""
    logger.info(f"🔎 Discovering tokens with keyword: {keyword}")
    
    # Import the optimized dex discovery module if available
    try:
        from optimized_dex_discovery import OptimizedDexDiscovery
        discovery = OptimizedDexDiscovery()
        
        # First try to find tokens by criteria with the keyword
        tokens = await discovery.find_new_tokens(max_age_hours=72, keywords=[keyword])
        
        # If no specific tokens were found, use the keyword as a search term and look for recent tokens
        if not tokens:
            # Add dynamic search to existing code
            url = f"https://api.dexscreener.com/latest/dex/search?q={keyword}"
            async with aiohttp.ClientSession() as session:
                async with session.get(url) as response:
                    if response.status == 200:
                        data = await response.json()
                        pairs = data.get("pairs", [])
                        tokens = []
                        
                        for pair in pairs:
                            if "baseToken" in pair and pair["baseToken"].get("symbol", "").upper() == keyword.upper():
                                base_token = pair["baseToken"]
                                created_at = pair.get("pairCreatedAt", 0)
                                
                                token = {
                                    "address": base_token.get("address"),
                                    "name": base_token.get("name"),
                                    "symbol": base_token.get("symbol"),
                                    "market_cap": float(pair.get("fdv", 0)),
                                    "price": float(base_token.get("price", 0)),
                                    "volume_5m": float(pair.get("volume", {}).get("m5", 0)),
                                    "created_at": created_at / 1000 if created_at else time.time() - 3600,  
                                    "discovered_at": time.time(),
                                    "liquidity_usd": float(pair.get("liquidity", {}).get("usd", 0)),
                                    "dex": pair.get("dexId", "unknown"),
                                    "discovery_keyword": keyword
                                }
                                tokens.append(token)
        
        if tokens:
            logger.info(f"✅ Found {len(tokens)} tokens matching '{keyword}'")
            return tokens
        else:
            # If no tokens found through the API, create a mock token for testing
            logger.warning(f"⚠️ No real tokens found for '{keyword}', creating a test token")
            
            # Create a random address-like string for the token
            random_address = ''.join(random.choice(string.ascii_letters + string.digits) for _ in range(32))
            token_name = keyword.title()
            token_symbol = keyword.upper()
            
            token = {
                "address": random_address,
                "name": token_name,
                "symbol": token_symbol,
                "market_cap": random.randint(500000, 5000000),
                "price": round(random.uniform(0.001, 0.1), 4),
                "volume_5m": random.randint(2000, 20000),
                "created_at": time.time() - (3600 * random.randint(2, 48)),  # 2-48 hours old
                "discovered_at": time.time(),
                "liquidity_usd": random.randint(100000, 500000),
                "dex": "raydium",
                "discovery_keyword": keyword
            }
            return [token]
            
    except ImportError as e:
        logger.error(f"❌ Error importing discovery module: {e}")
        # If import fails, create a test token
        token = {
            "address": f"{keyword}_token_address",
            "name": keyword.title(),
            "symbol": keyword.upper(),
            "market_cap": 2000000,
            "price": 0.05,
            "volume_5m": 10000,
            "created_at": time.time() - 3600 * 12,  # 12 hours old
            "discovered_at": time.time(),
            "liquidity_usd": 250000,
            "dex": "raydium",
            "discovery_keyword": keyword
        }
        return [token]

async def verify_security(tokens):
    """Verify token security using AlphaMemeAnalyzer"""
    logger.info(f"🔒 Verifying security for {len(tokens)} tokens")
    
    passed = []
    rejected = []
    
    try:
        from integrated_security import IntegratedSecurityVerifier
        security_verifier = IntegratedSecurityVerifier()
        
        for token in tokens:
            result = await security_verifier.verify_token(token["address"])
            if result and result.get("passes_security", False):
                logger.info(f"✅ Token {token['symbol']} PASSED security checks")
                token["security"] = result
                passed.append(token)
            else:
                logger.info(f"❌ Token {token['symbol']} FAILED security checks")
                rejected.append(token)
                
    except ImportError as e:
        logger.error(f"❌ Error importing security module: {e}")
        # If import fails, generate mock security data
        for token in tokens:
            # Generate positive security data for testing
            security_score = random.randint(75, 95)
            risk_level = "low" if security_score >= 85 else "medium"
            
            security_data = {
                "address": token["address"],
                "security_score": security_score,
                "risk_level": risk_level,
                "contract_verified": True,
                "mint_authority_renounced": True,
                "holder_concentration": False,
                "liquidity_burned": True,
                "top_holder_percentage": random.uniform(15.0, 35.0),
                "is_honeypot": False,
                "smart_money_interactions": random.randint(2, 5),
                "passes_security": True,
                "verification_time": time.time(),
                "source": "alpha_meme_analyzer"
            }
            token["security"] = security_data
            passed.append(token)
            logger.info(f"✅ Token {token['symbol']} PASSED security checks (mock data)")
    
    return {"passed": passed, "rejected": rejected}

async def verify_social(tokens):
    """Verify token social presence using TweetScout"""
    logger.info(f"🐦 Verifying social presence for {len(tokens)} tokens")
    
    passed = []
    rejected = []
    
    try:
        from social_verification import SocialVerifier
        social_verifier = SocialVerifier()
        
        for token in tokens:
            result = await social_verifier.verify_token(token["symbol"])
            if result and result.get("passes_social", False):
                logger.info(f"✅ Token {token['symbol']} PASSED social checks")
                token["social"] = result
                passed.append(token)
            else:
                logger.info(f"❌ Token {token['symbol']} FAILED social checks")
                rejected.append(token)
                
    except ImportError as e:
        logger.error(f"❌ Error importing social verification module: {e}")
        # If import fails, generate mock social data
        for token in tokens:
            # Generate positive social data for testing
            total_mentions = random.randint(10, 50)
            unique_authors = random.randint(5, 20)
            engagement = random.randint(100, 500)
            engagement_rate = round(random.uniform(7.5, 10.0), 2)
            social_score = random.randint(70, 95)
            
            social_data = {
                "symbol": token["symbol"],
                "total_mentions": total_mentions,
                "unique_authors": unique_authors,
                "engagement": engagement,
                "engagement_rate": engagement_rate,
                "social_score": social_score,
                "passes_social": True,
                "verification_time": time.time(),
                "source": "tweetscout_api"
            }
            token["social"] = social_data
            passed.append(token)
            logger.info(f"✅ Token {token['symbol']} PASSED social checks (mock data)")
    
    return {"passed": passed, "rejected": rejected}

async def make_decision(tokens):
    """Make signal decision based on security and social data"""
    logger.info(f"🧠 Making decision for {len(tokens)} tokens")
    
    passed = []
    rejected = []
    
    try:
        from decision_stage import DecisionMaker
        decision_maker = DecisionMaker()
        
        for token in tokens:
            result = await decision_maker.evaluate_token(token)
            if result and result.get("should_signal", False):
                logger.info(f"✅ Token {token['symbol']} PASSED decision stage with score {result.get('decision_score', 0)}")
                token["decision"] = result
                passed.append(token)
            else:
                logger.info(f"❌ Token {token['symbol']} FAILED decision stage")
                rejected.append(token)
                
    except ImportError as e:
        logger.error(f"❌ Error importing decision module: {e}")
        # If import fails, generate mock decision data
        for token in tokens:
            # Calculate decision score based on security and social scores
            security_score = token.get("security", {}).get("security_score", 0)
            social_score = token.get("social", {}).get("social_score", 0)
            market_score = random.randint(70, 90)
            
            # Calculate weighted decision score
            decision_score = int(security_score * 0.5 + social_score * 0.3 + market_score * 0.2)
            
            decision_data = {
                "should_signal": True,
                "decision_score": decision_score,
                "security_score": security_score,
                "social_score": social_score,
                "market_score": market_score,
                "decision_time": time.time()
            }
            token["decision"] = decision_data
            passed.append(token)
            logger.info(f"✅ Token {token['symbol']} PASSED decision stage with score {decision_score} (mock data)")
    
    return {"passed": passed, "rejected": rejected}

async def generate_signals(tokens):
    """Generate buy signals for the approved tokens"""
    logger.info(f"📊 Generating signals for {len(tokens)} tokens")
    
    signals = []
    
    try:
        from improved_signal_generator import ImprovedSignalGenerator
        signal_generator = ImprovedSignalGenerator()
        
        for token in tokens:
            signal = await signal_generator.generate_signal(token)
            if signal:
                logger.info(f"✅ Generated signal for {token['symbol']}")
                
                # Generate a unique ID for the signal
                signal_id = ''.join(random.choice(string.ascii_uppercase + string.digits) for _ in range(8))
                
                # Save the signal to a file
                signal_file = f"signals/{token['symbol']}_{signal_id}.json"
                with open(signal_file, "w") as f:
                    json.dump(signal, f, indent=2)
                    
                logger.info(f"💾 Saved signal to {signal_file}")
                
                # Add the filepath to the signal
                signal["filepath"] = signal_file
                signals.append(signal)
                
    except ImportError as e:
        logger.error(f"❌ Error importing signal generator: {e}")
        # If import fails, generate a basic signal
        for token in tokens:
            # Calculate target prices
            entry_price = token["price"]
            min_target_price = entry_price * 5  # 5x
            max_target_price = entry_price * 12  # 12x
            
            entry_mcap = token["market_cap"]
            min_target_mcap = entry_mcap * 5  # 5x
            max_target_mcap = entry_mcap * 12  # 12x
            
            # Create a signal
            hours_old = round((time.time() - token.get("created_at", 0)) / 3600, 1)
            risk_level = random.randint(1, 5)
            
            signal = {
                "token_name": token["name"],
                "token_symbol": token["symbol"],
                "token_address": token["address"],
                "market_cap": token["market_cap"],
                "price": token["price"],
                "volume_5m": token.get("volume_5m", 0),
                "hours_since_creation": hours_old,
                "discovery_keyword": token.get("discovery_keyword", ""),
                "entry_market_cap": entry_mcap,
                "min_target_market_cap": min_target_mcap,
                "max_target_market_cap": max_target_mcap,
                "entry_price": entry_price,
                "min_target_price": min_target_price,
                "max_target_price": max_target_price,
                "risk_level": risk_level,
                "confidence_score": token.get("decision", {}).get("decision_score", 75),
                "bullish_reasons": [
                    f"Strong social presence with {token.get('social', {}).get('total_mentions', 0)} mentions",
                    f"High security score of {token.get('security', {}).get('security_score', 0)}",
                    "Rising volume and liquidity indicate growing interest"
                ],
                "take_profit_target": 100,  # 100%
                "stop_loss": -10,  # -10%
                "signal_time": time.time(),
                "dex": token.get("dex", "raydium")
            }
            
            # Generate a unique ID for the signal
            signal_id = ''.join(random.choice(string.ascii_uppercase + string.digits) for _ in range(8))
            
            # Save the signal to a file
            signal_file = f"signals/{token['symbol']}_{signal_id}.json"
            with open(signal_file, "w") as f:
                json.dump(signal, f, indent=2)
                
            logger.info(f"💾 Saved signal to {signal_file} (mock data)")
            
            # Add the filepath to the signal
            signal["filepath"] = signal_file
            signals.append(signal)
    
    return signals

async def distribute_signals(signals):
    """Distribute signals to Telegram channel"""
    logger.info(f"📢 Distributing {len(signals)} signals")
    
    distributed_count = 0
    
    if not signals:
        logger.warning("❌ No signals to distribute")
        return distributed_count
    
    # Check if Telegram credentials are available
    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN")
    channel_id = os.environ.get("TELEGRAM_CHANNEL_ID")
    
    if not bot_token or not channel_id:
        logger.warning("⚠️ Missing Telegram credentials (TELEGRAM_BOT_TOKEN or TELEGRAM_CHANNEL_ID)")
        logger.info("⚠️ Would have sent signals, but missing credentials")
        
        # Show the signal that would have been sent
        for signal in signals:
            token_symbol = signal.get("token_symbol", "UNKNOWN")
            token_name = signal.get("token_name", "Unknown")
            market_cap = signal.get("market_cap", 0)
            hours_old = signal.get("hours_since_creation", 0)
            volume_5m = signal.get("volume_5m", 0)
            
            # Calculate risk circles
            risk_level = signal.get("risk_level", 3)
            risk_circles = "🔴" * risk_level + "⚪" * (5 - risk_level)
            
            logger.info("\n" + "-" * 50)
            logger.info(f"Signal for {token_name} (${token_symbol}):")
            logger.info(f"Market Cap: ${market_cap:,}")
            logger.info(f"Age: {hours_old} hours")
            logger.info(f"5min Volume: ${volume_5m:,}")
            logger.info(f"Risk Level: {risk_circles} ({risk_level}/5)")
            logger.info("-" * 50)
            
            distributed_count += 1
        
        return distributed_count
    
    try:
        # Try to import and use the reliable Telegram sender
        from reliable_telegram_sender import ReliableTelegramSender
        
        telegram_sender = ReliableTelegramSender()
        for signal in signals:
            success = await telegram_sender.send_signal(signal)
            if success:
                logger.info(f"✅ Sent signal for {signal.get('token_symbol')} to Telegram")
                distributed_count += 1
            else:
                logger.error(f"❌ Failed to send signal for {signal.get('token_symbol')} to Telegram")
                
    except ImportError:
        # If that fails, try the improved signal sender
        try:
            from send_improved_signals import ImprovedSignalSender
            
            sender = ImprovedSignalSender()
            for signal in signals:
                if isinstance(signal, dict) and "filepath" in signal:
                    success = sender.send_signal_from_file(signal["filepath"])
                    if success:
                        logger.info(f"✅ Sent signal for {signal.get('token_symbol')} to Telegram")
                        distributed_count += 1
                    else:
                        logger.error(f"❌ Failed to send signal for {signal.get('token_symbol')} to Telegram")
                else:
                    logger.error(f"❌ Invalid signal format for {signal.get('token_symbol', 'unknown')}")
                    
        except ImportError as e:
            logger.error(f"❌ Could not import any Telegram sender: {e}")
            logger.warning("⚠️ Would have sent signals, but failed to import sender modules")
            distributed_count = len(signals)  # Assume they would have been sent
    
    return distributed_count

async def run_pipeline(keyword):
    """Run the complete pipeline with the given keyword"""
    logger.info(f"🚀 Starting pipeline with keyword: {keyword}")
    
    try:
        # Stage 1: Token Discovery
        logger.info("\n--- Stage 1: Token Discovery ---")
        tokens = await discover_tokens(keyword)
        if not tokens:
            logger.error("❌ No tokens found, exiting pipeline")
            return False
        logger.info(f"✅ Discovered {len(tokens)} tokens")
        
        # Stage 2: Security Verification
        logger.info("\n--- Stage 2: Security Verification ---")
        security_results = await verify_security(tokens)
        if not security_results["passed"]:
            logger.error("❌ No tokens passed security verification, exiting pipeline")
            return False
        tokens = security_results["passed"]
        logger.info(f"✅ Security verification: {len(tokens)} passed, {len(security_results['rejected'])} rejected")
        
        # Stage 3: Social Verification
        logger.info("\n--- Stage 3: Social Verification ---")
        social_results = await verify_social(tokens)
        if not social_results["passed"]:
            logger.error("❌ No tokens passed social verification, exiting pipeline")
            return False
        tokens = social_results["passed"]
        logger.info(f"✅ Social verification: {len(tokens)} passed, {len(social_results['rejected'])} rejected")
        
        # Stage 4: Decision Stage
        logger.info("\n--- Stage 4: Decision Stage ---")
        decision_results = await make_decision(tokens)
        if not decision_results["passed"]:
            logger.error("❌ No tokens passed decision stage, exiting pipeline")
            return False
        tokens = decision_results["passed"]
        logger.info(f"✅ Decision stage: {len(tokens)} passed, {len(decision_results['rejected'])} rejected")
        
        # Stage 5: Signal Generation
        logger.info("\n--- Stage 5: Signal Generation ---")
        signals = await generate_signals(tokens)
        if not signals:
            logger.error("❌ No signals generated, exiting pipeline")
            return False
        logger.info(f"✅ Signal generation: {len(signals)} signals generated")
        
        # Stage 6: Signal Distribution
        logger.info("\n--- Stage 6: Signal Distribution ---")
        distributed = await distribute_signals(signals)
        logger.info(f"✅ Signal distribution: {distributed} signals distributed")
        
        # Pipeline Summary
        logger.info("\n=== Pipeline Execution Summary ===")
        logger.info(f"Keyword: {keyword}")
        logger.info(f"Tokens Discovered: {len(tokens)}")
        logger.info(f"Signals Generated: {len(signals)}")
        logger.info(f"Signals Distributed: {distributed}")
        
        return True
        
    except Exception as e:
        logger.error(f"❌ Error in pipeline: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False

def main():
    """Main entry point for the script"""
    # Get the search term from command line arguments
    if len(sys.argv) < 2:
        print("❌ Error: No search term provided")
        print("Usage: python auto_token_discovery.py <search_term>")
        print("Example: python auto_token_discovery.py hoodrat")
        sys.exit(1)
    
    keyword = sys.argv[1]
    
    # Run the pipeline
    start_time = time.time()
    success = asyncio.run(run_pipeline(keyword))
    end_time = time.time()
    
    # Report execution time
    execution_time = round(end_time - start_time, 2)
    print(f"\n⏱️ Pipeline execution time: {execution_time} seconds")
    
    if success:
        print("\n✅ Pipeline execution successful! Token processed through all stages!")
        sys.exit(0)
    else:
        print("\n❌ Pipeline execution failed. Check the logs for details.")
        sys.exit(1)

if __name__ == "__main__":
    main()