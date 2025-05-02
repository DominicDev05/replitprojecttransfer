import json
import time
import os
import random
from datetime import datetime

def ensure_directory_exists(path):
    """Ensure the data directory exists"""
    if not os.path.exists(path):
        os.makedirs(path)

def update_stats_file(
    discovered_total, 
    discovered_latest,
    filtered_total,
    verified_total,
    social_verified_total
):
    """Update the discovery stats file with new values"""
    stats = {
        "timestamp": int(time.time()),
        "discoveries": {
            "total": discovered_total,
            "latest": discovered_latest
        },
        "filtered": {
            "total_passed": filtered_total,
            "pass_rate": round(filtered_total / discovered_total * 100) if discovered_total else 0,
        },
        "verified": {
            "total_passed": verified_total,
            "pass_rate": round(verified_total / filtered_total * 100) if filtered_total else 0,
        },
        "social_verified": {
            "total_passed": social_verified_total,
            "pass_rate": round(social_verified_total / verified_total * 100) if verified_total else 0,
        }
    }
    
    with open("data/discovery_stats.json", "w") as f:
        json.dump(stats, f, indent=2)
    
    print(f"{datetime.now().strftime('%H:%M:%S')} - Updated stats: {discovered_total} discovered, {filtered_total} filtered, {verified_total} verified, {social_verified_total} social verified")

def simulate_pipeline_updates():
    """Simulate pipeline updates by incrementing token counts"""
    # Ensure data directory exists
    ensure_directory_exists("data")
    
    # Initial values
    discovered_total = 20
    discovered_latest = 20
    filtered_total = 20
    verified_total = 15
    social_verified_total = 8
    
    # Update the stats file with initial values
    update_stats_file(
        discovered_total,
        discovered_latest,
        filtered_total,
        verified_total,
        social_verified_total
    )
    
    # Simulate pipeline updates
    for i in range(1, 11):  # Simulate 10 updates
        time.sleep(20)  # Wait 20 seconds between updates
        
        # Increment discovered tokens
        new_tokens = random.randint(1, 3)
        discovered_total += new_tokens
        discovered_latest = discovered_total
        
        # Some tokens pass filtering (80-100% pass rate)
        filtered_pass_rate = random.uniform(0.8, 1.0)
        new_filtered = int(new_tokens * filtered_pass_rate)
        filtered_total += new_filtered
        
        # Some tokens pass security verification (60-80% pass rate)
        if new_filtered > 0:
            security_pass_rate = random.uniform(0.6, 0.8)
            new_verified = int(new_filtered * security_pass_rate)
            verified_total += new_verified
        else:
            new_verified = 0
        
        # Some tokens pass social verification (40-60% pass rate)
        if new_verified > 0:
            social_pass_rate = random.uniform(0.4, 0.6)
            new_social = int(new_verified * social_pass_rate)
            social_verified_total += new_social
        
        # Update the stats file
        update_stats_file(
            discovered_total,
            discovered_latest,
            filtered_total,
            verified_total,
            social_verified_total
        )
        
        print(f"Iteration {i}/10 completed. Waiting for next update...")
    
    print("Simulation completed.")

if __name__ == "__main__":
    print("Starting pipeline update simulation...")
    simulate_pipeline_updates()