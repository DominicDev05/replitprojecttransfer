import asyncio
import json
import logging
import time
import os

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('stats_updater')

async def update_stats():
    """Update discovery stats to show pipeline progress"""
    # Create sample discovery stats
    tokens_count = 20
    filtered_count = tokens_count  # 100% pass rate for testing
    security_count = 10  # 50% pass rate
    social_count = 5  # 50% of security pass rate
    
    # Create stats structure
    stats = {
        "timestamp": int(time.time()),
        "discoveries": {
            "total": tokens_count,
            "latest": tokens_count
        },
        "filtered": {
            "total_passed": filtered_count,
            "pass_rate": round(filtered_count / tokens_count * 100) if tokens_count else 0,
        },
        "verified": {
            "total_passed": security_count,
            "pass_rate": round(security_count / filtered_count * 100) if filtered_count else 0,
        },
        "social_verified": {
            "total_passed": social_count,
            "pass_rate": round(social_count / security_count * 100) if security_count else 0,
        }
    }
    
    # Ensure data directory exists
    os.makedirs('data', exist_ok=True)
    
    # Save the stats
    with open('data/discovery_stats.json', 'w') as f:
        json.dump(stats, f, indent=2)
    
    # Create placeholder files
    tokens = [{"address": f"ADDR{i}", "name": f"Token{i}", "symbol": f"TKN{i}"} for i in range(tokens_count)]
    filtered = tokens[:filtered_count]
    security = tokens[:security_count]
    social = tokens[:social_count]
    
    with open('data/latest_discovered.json', 'w') as f:
        json.dump(tokens, f, indent=2)
    
    with open('data/latest_filtered.json', 'w') as f:
        json.dump(filtered, f, indent=2)
    
    with open('data/latest_verified.json', 'w') as f:
        json.dump(security, f, indent=2)
    
    with open('data/latest_social_verified.json', 'w') as f:
        json.dump(social, f, indent=2)
    
    logger.info(f"Updated stats: {stats}")
    logger.info(f"Created files with {tokens_count} tokens, {filtered_count} filtered, {security_count} security verified, {social_count} social verified")

if __name__ == "__main__":
    asyncio.run(update_stats())
