
import asyncio
import json
import logging
import os
import sys
import time
from typing import List, Dict, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("pipeline_processing.log")
    ]
)
logger = logging.getLogger("pipeline_processing")

async def process_pipeline():
    try:
        logger.info("Starting full pipeline processing")
        
        # Load discovered tokens
        with open("data/latest_discovered.json", "r") as f:
            tokens = json.load(f)
        
        if not tokens:
            logger.warning("No tokens to process")
            return
            
        # Import pipeline components
        from token_filter import filter_tokens
        from social_verification import verify_batch_social_signals
        
        # Define custom security verification function
        async def verify_batch_tokens_custom(token_addresses):
            # Custom batch security verification using the available verify_token function
            try:
                from security_verification import SecurityVerifier
                
                # Initialize the verifier
                verifier = SecurityVerifier()
                
                results = {}
                for address in token_addresses:
                    try:
                        # Verify each token individually
                        token_result = await verifier.verify_token(address)
                        
                        # Determine if passed based on security score
                        security_score = token_result.get("security_score", 0)
                        passed = security_score >= 70  # Assume pass threshold is 70
                        
                        # Store the result in expected format
                        results[address] = {
                            "passed": passed,
                            "security_score": security_score,
                            "details": token_result
                        }
                    except Exception as e:
                        logger.warning(f"Error verifying token {address}: {e}")
                        results[address] = {"passed": False, "security_score": 0, "error": str(e)}
                
                return results
            except Exception as e:
                logger.error(f"Error in batch security verification: {e}")
                return {}
        
        # Step 1: Apply filters
        logger.info(f"Applying filters to {len(tokens)} discovered tokens")
        # Note: filter_tokens is not an async function, so we don't use await here
        filtered_tokens = filter_tokens(tokens)
        logger.info(f"Filter passed: {len(filtered_tokens)}/{len(tokens)} tokens")
        with open("data/latest_filtered.json", "w") as f:
            json.dump(filtered_tokens, f, indent=2)
            
        # Update the realtime counter for each filtered token
        try:
            from realtime_counter import increment_counter
            for token in filtered_tokens:
                address = token.get("address", "")
                name = token.get("name", "")
                increment_counter("filtered", address, name)
            logger.info(f"Updated realtime counter with {len(filtered_tokens)} filtered tokens")
        except ImportError:
            logger.warning("Realtime counter module not available, skipping counter update")
        
        if not filtered_tokens:
            logger.warning("No tokens passed filtering")
            with open("data/latest_verified.json", "w") as f:
                json.dump([], f, indent=2)
            with open("data/latest_social_verified.json", "w") as f:
                json.dump([], f, indent=2)
            return
        
        # Step 2: Security verification
        logger.info(f"Performing security verification on {len(filtered_tokens)} tokens")
        token_addresses = [t["address"] for t in filtered_tokens if "address" in t]
        security_results = await verify_batch_tokens_custom(token_addresses)
        
        # Extract tokens that passed security verification
        security_verified = []
        for token in filtered_tokens:
            if token.get("address") in security_results and security_results[token.get("address")].get("passed", False):
                security_verified.append(token)
        
        logger.info(f"Security verification passed: {len(security_verified)}/{len(filtered_tokens)} tokens")
        with open("data/latest_verified.json", "w") as f:
            json.dump(security_verified, f, indent=2)
            
        # Update the realtime counter for each security verified token
        try:
            from realtime_counter import increment_counter
            for token in security_verified:
                address = token.get("address", "")
                name = token.get("name", "")
                increment_counter("security_verified", address, name)
            logger.info(f"Updated realtime counter with {len(security_verified)} security verified tokens")
        except ImportError:
            logger.warning("Realtime counter module not available, skipping counter update")
        
        if not security_verified:
            logger.warning("No tokens passed security verification")
            with open("data/latest_social_verified.json", "w") as f:
                json.dump([], f, indent=2)
            return
        
        # Step 3: Social verification
        logger.info(f"Performing social verification on {len(security_verified)} tokens")
        social_results = await verify_batch_social_signals(security_verified)
        
        # Extract tokens that passed social verification
        social_verified = []
        for token in security_verified:
            if token.get("address") in social_results and social_results[token.get("address")].get("passed", False):
                social_data = social_results[token.get("address")]
                # Add social data to token
                token["social_score"] = social_data.get("score", 0)
                token["twitter_score"] = social_data.get("twitter_score", 0)
                token["telegram_score"] = social_data.get("telegram_score", 0)
                social_verified.append(token)
        
        logger.info(f"Social verification passed: {len(social_verified)}/{len(security_verified)} tokens")
        with open("data/latest_social_verified.json", "w") as f:
            json.dump(social_verified, f, indent=2)
            
        # Update the realtime counter for each social verified token
        try:
            from realtime_counter import increment_counter
            for token in social_verified:
                address = token.get("address", "")
                name = token.get("name", "")
                increment_counter("social_verified", address, name)
                
                # If confidence score is high enough, generate a buy signal
                confidence_score = token.get("confidence_score", 0)
                if confidence_score >= 70:  # 70% threshold for buy signals
                    increment_counter("buy_signal", address, name)
                    logger.info(f"Generated buy signal for {name} with confidence score {confidence_score}")
                    
                    # Send the buy signal to Telegram
                    try:
                        # Import the signal sender
                        from telegram_signal_sender import send_token_buy_signal
                        
                        # We need to run the async function
                        asyncio.create_task(send_token_buy_signal(token))
                        logger.info(f"Sent buy signal to Telegram for {name}")
                    except Exception as e:
                        logger.error(f"Error sending buy signal to Telegram: {e}")
                    
            logger.info(f"Updated realtime counter with {len(social_verified)} social verified tokens")
        except ImportError:
            logger.warning("Realtime counter module not available, skipping counter update")
        
        # Load current discovery stats to preserve history
        existing_stats = {}
        try:
            if os.path.exists("data/discovery_stats.json"):
                with open("data/discovery_stats.json", "r") as f:
                    existing_stats = json.load(f)
        except Exception as e:
            logger.warning(f"Error loading existing stats: {e}")
        
        # Initialize if missing
        if "discoveries" not in existing_stats:
            existing_stats["discoveries"] = {"total": 0, "latest": 0}
            
        # Keep the existing total discoveries, just update the current processing counts
        total_discoveries = existing_stats.get("discoveries", {}).get("total", 0)
        
        # Update discovery stats with new values but preserve history
        stats = {
            "timestamp": int(time.time()),
            "discoveries": {
                "total": total_discoveries,  # Preserve historical count
                "latest": len(tokens)  # Update with current run
            },
            "filtered": {
                "total_passed": len(filtered_tokens),
                "pass_rate": round(len(filtered_tokens) / len(tokens) * 100) if tokens else 0,
            },
            "verified": {
                "total_passed": len(security_verified),
                "pass_rate": round(len(security_verified) / len(filtered_tokens) * 100) if filtered_tokens else 0,
            },
            "social_verified": {
                "total_passed": len(social_verified),
                "pass_rate": round(len(social_verified) / len(security_verified) * 100) if security_verified else 0,
            }
        }
        
        # Save updated stats
        with open("data/discovery_stats.json", "w") as f:
            json.dump(stats, f, indent=2)
            
        logger.info(f"Updated dashboard data files with {len(tokens)} tokens")
        
        # Also update the file for the web dashboard
        with open("data/dashboard_stats.json", "w") as f:
            json.dump(stats, f, indent=2)
            
        logger.info("Full pipeline processing completed successfully")
    except Exception as e:
        logger.error(f"Error during pipeline processing: {e}")
        logger.exception("Details:")

if __name__ == "__main__":
    asyncio.run(process_pipeline())
