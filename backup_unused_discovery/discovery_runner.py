#!/usr/bin/env python3
"""
Standalone Discovery Runner

This module runs the token discovery loop independently of Flask/Gunicorn.
Designed to run as a separate process to avoid WSGI compatibility issues.
"""

import asyncio
import logging
import os
import time
import json
import psutil
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("discovery_runner")

# Import your existing discovery modules
from solana_tracker_filtered_discovery import SolanaTrackerDiscovery
from social_verification import SocialVerifier
from decision_maker import DecisionMaker
from integrated_security_verifier import IntegratedSecurityVerifier

# Global system status
system_status = {
    "discovery_runner_started": time.time(),
    "cycles_completed": 0,
    "tokens_processed": 0,
    "signals_generated": 0,
    "last_heartbeat": time.time()
}

async def heartbeat_monitor():
    """Monitor process health and memory usage"""
    while True:
        try:
            proc = psutil.Process(os.getpid())
            memory_mb = proc.memory_info().rss / 1024**2
            system_status["last_heartbeat"] = time.time()
            
            logger.info(f"💓 HEARTBEAT - PID: {proc.pid} | Memory: {memory_mb:.2f}MB | Cycles: {system_status['cycles_completed']}")
            await asyncio.sleep(60)  # Heartbeat every minute
        except Exception as e:
            logger.error(f"Heartbeat error: {e}")
            await asyncio.sleep(60)

async def discovery_logic():
    """Main discovery logic extracted from main.py"""
    global system_status
    
    # Initialize components
    solana_tracker_discovery = SolanaTrackerDiscovery()
    social_verifier = SocialVerifier()
    decision_generator = DecisionMaker()
    integrated_security_verifier = IntegratedSecurityVerifier()
    
    # Load 24-hour memory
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
    processed_tokens = set()
    
    # Update timestamp
    system_status["last_discovery_run"] = time.time()
    
    # Clean up old tokens from memory (remove tokens older than 24 hours)
    current_time = time.time()
    tokens_to_remove = []
    for token_name, timestamp in discovered_token_memory.items():
        if current_time - timestamp > 86400:  # 24 hours = 86400 seconds
            tokens_to_remove.append(token_name)
    
    for token_name in tokens_to_remove:
        del discovered_token_memory[token_name]
        logger.info(f"🗑️ Removed {token_name} from 24-hour memory")
    
    # Get pre-filtered tokens from Solana Tracker
    filtered_tokens = solana_tracker_discovery.discover_tokens()
    
    if filtered_tokens:
        logger.info(f"✅ Found {len(filtered_tokens)} pre-filtered tokens from Solana Tracker")
        
        # Process ALL unprocessed tokens in this cycle
        tokens_processed = 0
        for token_data in filtered_tokens:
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
                with open(memory_file, 'w') as f:
                    json.dump(discovered_token_memory, f)
                logger.info(f"📝 Added {token_name} to 24-hour memory")
                
                # Security verification with timeout
                logger.info(f"🔒 Running security verification for {token_name}")
                try:
                    is_safe, details = await asyncio.wait_for(
                        integrated_security_verifier.verify_token_security(token_address),
                        timeout=30
                    )
                    
                    if details:
                        risk_score = details.get('risk_score', 10)
                        source = details.get('source', 'Unknown')
                        logger.info(f"📊 Risk Assessment: {risk_score}/10 | Source: {source}")
                        
                        if risk_score > 4.0:
                            logger.info(f"❌ Token rejected: Risk score {risk_score}/10 exceeds threshold of 4.0/10")
                            is_safe = False
                    
                    # Wait 5 seconds after security scan
                    logger.info("⏱️ Waiting 5 seconds after security scan...")
                    await asyncio.sleep(5)
                    
                    if is_safe:
                        logger.info(f"✅ Token {token_name} PASSED security verification (Risk: {risk_score}/10)")
                        logger.info(f"🔄 Continuing to social verification for {token_name}")
                        
                        # Social verification with timeout
                        logger.info(f"🐦 Running social verification for {token_name}")
                        try:
                            social_data = await asyncio.wait_for(
                                social_verifier.verify_token_social(token_name, token_symbol),
                                timeout=30
                            )
                            
                            if social_data and social_data.get("verification_status") == "PASS":
                                logger.info(f"✅ Token {token_name} PASSED social verification")
                                
                                # Decision making
                                token_data.update({
                                    "security": details,
                                    "social": social_data
                                })
                                
                                decision, score, analysis = await asyncio.wait_for(
                                    decision_generator.make_decision(token_data),
                                    timeout=15
                                )
                                
                                if decision in ["buy", "strong_buy"]:
                                    # Import and send signal
                                    from reliable_telegram_sender import send_buy_signal
                                    from ml_target_predictor import MLTargetPredictor
                                    
                                    # Collect data for ML training
                                    try:
                                        predictor = MLTargetPredictor()
                                        predictor.collect_token_data(token_data)
                                        logger.info(f"📊 Token data collected for ML training")
                                    except Exception as e:
                                        logger.warning(f"Failed to collect ML data: {e}")
                                    
                                    success = send_buy_signal(token_data)
                                    signal_type = analysis.get("signal_type", "BUY")
                                    
                                    logger.info(f"🚀 SIGNAL GENERATED for {token_data.get('name', 'Unknown')}")
                                    logger.info(f"Signal Type: {signal_type} | Score: {score:.1f}/100")
                                    logger.info(f"Telegram Sent: {'✅' if success else '❌'}")
                                    
                                    system_status["signals_generated"] += 1
                                else:
                                    logger.info(f"📊 Token {token_name} did not meet signal criteria (Score: {score:.1f}/100)")
                            else:
                                logger.info(f"❌ Token {token_name} failed social verification")
                        except asyncio.TimeoutError:
                            logger.error(f"❌ Social verification timeout (30s) for {token_name}")
                        except Exception as e:
                            logger.error(f"❌ Social verification error for {token_name}: {e}")
                    else:
                        if details:
                            risk_score = details.get('risk_score', 'Unknown')
                            risk_factors = details.get('risk_factors', [])
                            source = details.get('source', 'Security System')
                            logger.info(f"❌ Rejected unsafe token: {token_address}")
                            logger.info(f"   📊 Risk Score: {risk_score}/10 | Source: {source}")
                            if risk_factors:
                                logger.info(f"   ⚠️  Risk Factors: {', '.join(risk_factors[:3])}")
                
                except asyncio.TimeoutError:
                    logger.error(f"❌ Security verification timeout (30s) for {token_name}")
                except Exception as e:
                    logger.error(f"❌ Error processing token {token_name}: {e}")
                
                system_status["tokens_processed"] += 1
                logger.info(f"✅ Processed token: {token_name} ({token_address})")
                
                # Small delay between tokens
                await asyncio.sleep(1)
                
            except Exception as e:
                import traceback
                logger.error(f"❌ Error processing token {token_data.get('name', 'Unknown')}: {e}")
                logger.error(f"Full traceback: {traceback.format_exc()}")
                continue
        
        if tokens_processed == 0:
            logger.info("No unprocessed tokens found in this cycle - continuing discovery")
    else:
        logger.info("❌ No tokens found in this Solana Tracker discovery cycle")

async def run_discovery():
    """Main discovery loop with proper error handling and monitoring"""
    logger.info("🚀 Starting standalone discovery runner")
    logger.info(f"💻 Process PID: {os.getpid()}")
    
    while True:
        try:
            logger.info("🔄 STARTING NEW DISCOVERY CYCLE")
            
            # Run discovery logic with timeout protection
            await asyncio.wait_for(discovery_logic(), timeout=300)  # 5-minute timeout per cycle
            
            system_status["cycles_completed"] += 1
            logger.info(f"✅ Discovery cycle #{system_status['cycles_completed']} completed")
            
            # Wait 5 minutes before next discovery cycle
            logger.info("⏱️ Waiting 5 minutes before next discovery...")
            await asyncio.sleep(300)  # 5 minutes = 300 seconds
            logger.info("⏰ 5-minute wait completed, continuing loop...")
            
        except asyncio.TimeoutError:
            logger.error("⚠️ Discovery cycle timed out! Continuing to next cycle...")
            await asyncio.sleep(10)
        except Exception as e:
            import traceback
            logger.error(f"❌ CRITICAL ERROR in discovery loop: {e}")
            logger.error(f"Full traceback: {traceback.format_exc()}")
            await asyncio.sleep(30)  # Wait longer after errors

async def main():
    """Main entry point - runs discovery and heartbeat concurrently"""
    logger.info("🌟 Discovery Runner starting...")
    
    # Run discovery loop and heartbeat monitor concurrently
    await asyncio.gather(
        run_discovery(),
        heartbeat_monitor()
    )

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("👋 Discovery runner stopped by user")
    except Exception as e:
        logger.error(f"💥 Fatal error: {e}")