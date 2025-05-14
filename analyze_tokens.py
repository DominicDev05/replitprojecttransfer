#!/usr/bin/env python3
import json
from datetime import datetime, timedelta

# Load the token registry
with open('data/token_registry.json', 'r') as f:
    registry = json.load(f)

# Calculate time thresholds
now = datetime.now()
hours_to_check = 2  # Exactly 2 hours
time_ago = now - timedelta(hours=hours_to_check)
time_ago_ts = time_ago.timestamp()

# Analyze tokens
tokens_past_2h = []
filtered_passed = []
security_passed = []
social_passed = []

for token_data in registry.values():
    # Check if token was registered in the time period
    if token_data.get('first_registered', 0) > time_ago_ts:
        tokens_past_2h.append(token_data)
        
        # Check if it passed filtering
        filtering_rejected = False
        for history in token_data.get('processing_history', []):
            if history.get('action') == 'process' and 'result' in history and history['result'].startswith('rejected') and history.get('process') == 'filter':
                filtering_rejected = True
                break
        
        if not filtering_rejected:
            filtered_passed.append(token_data)
            
            # Check if it passed security verification
            security_result = token_data.get('security_verification_result', '')
            if security_result and not security_result.startswith('rejected'):
                security_passed.append(token_data)
                
                # Check if it passed social verification
                social_result = token_data.get('social_verification_result', '')
                if social_result and not social_result.startswith('rejected'):
                    social_passed.append(token_data)

# Print results
print(f"Analysis of tokens registered in the past {hours_to_check} hours (since {time_ago.strftime('%Y-%m-%d %H:%M:%S')}):")
print(f"Total discovered: {len(tokens_past_2h)}")
print(f"Passed filtering: {len(filtered_passed)}")
print(f"Passed security verification: {len(security_passed)}")
print(f"Passed social verification: {len(social_passed)}")

if tokens_past_2h:
    print("\nRecently discovered tokens:")
    for i, token in enumerate(tokens_past_2h[:5]):
        registered_time = datetime.fromtimestamp(token.get('first_registered', 0))
        print(f"{i+1}. {token.get('name')} ({token.get('symbol')})")
        print(f"   Registered: {registered_time.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"   Market Cap: ${token.get('market_cap', 0):,.2f}")
        print(f"   Age (hours): {token.get('age_hours', 'Unknown')}")
        print(f"   Volume 24h: ${token.get('volume_24h', 0):,.2f}")
        
        # Check status at each stage
        filter_status = "Passed"
        for history in token.get('processing_history', []):
            if history.get('action') == 'process' and history.get('process') == 'filter' and 'result' in history:
                if history['result'].startswith('rejected'):
                    filter_status = f"Rejected: {history['result']}"
                break
                
        security_status = token.get('security_verification_result', 'Not processed')
        social_status = token.get('social_verification_result', 'Not processed')
        
        print(f"   Filter stage: {filter_status}")
        print(f"   Security verification: {security_status}")
        print(f"   Social verification: {social_status}")
        print("")
else:
    print("\nNo tokens discovered in the past 2 hours.")

# Check recent log entries to determine API health
print("\nAPI Health Status:")
issues_detected = False

# Parse API status from workflow logs
workflow_logs = {}
birdeye_status = "unknown"
dexscreener_status = "unknown"
jupiter_status = "unknown"
solscan_status = "unknown"
helius_status = "unknown"

# Check current live logs
try:
    with open('ultimate_pipeline.log', 'r') as f:
        log_lines = f.readlines()
        for line in log_lines[-100:]:
            if "API health check:" in line:
                if "birdeye API health check:" in line:
                    birdeye_status = line.split("birdeye API health check:")[1].split("(")[0].strip()
                elif "dexscreener API health check:" in line:
                    dexscreener_status = line.split("dexscreener API health check:")[1].split("(")[0].strip()
                elif "jupiter API health check:" in line:
                    jupiter_status = line.split("jupiter API health check:")[1].split("(")[0].strip()
                elif "solscan API health check:" in line:
                    solscan_status = line.split("solscan API health check:")[1].split("(")[0].strip()
                elif "helius API health check:" in line:
                    helius_status = line.split("helius API health check:")[1].split("(")[0].strip()
except:
    pass

# Also check the API health monitor logs
try:
    with open('api_health_monitor.log', 'r') as f:
        log_lines = f.readlines()
        for line in log_lines[-30:]:
            if "BirdEye API health check:" in line:
                birdeye_status = line.split("BirdEye API health check:")[1].split("(")[0].strip()
            elif "DexScreener API health check:" in line:
                dexscreener_status = line.split("DexScreener API health check:")[1].split("(")[0].strip()
            elif "Jupiter API health check:" in line:
                jupiter_status = line.split("Jupiter API health check:")[1].split("(")[0].strip()
except:
    pass

# Check if there are issues with any API
if birdeye_status not in ["healthy", "unknown"]:
    issues_detected = True
if dexscreener_status not in ["healthy", "unknown"]:
    issues_detected = True
if jupiter_status not in ["healthy", "unknown"]:
    issues_detected = True
if solscan_status not in ["healthy", "unknown"]:
    issues_detected = True
if helius_status not in ["healthy", "unknown"]:
    issues_detected = True

# Store the API statuses
api_statuses = {
    "BirdEye": birdeye_status,
    "DexScreener": dexscreener_status, 
    "Jupiter": jupiter_status,
    "Solscan": solscan_status,
    "Helius": helius_status
}

for api, status in api_statuses.items():
    print(f"{api}: {status}")

# Output just the numbers requested
print("\nLast 2 hours stats:")
print(f"Discovered: {len(tokens_past_2h)}")
print(f"Passed filtering: {len(filtered_passed)}")
print(f"Passed security: {len(security_passed)}")
print(f"Passed social: {len(social_passed)}")
print(f"Issues with APIs: {'Yes' if issues_detected else 'No'}")