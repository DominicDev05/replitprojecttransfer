#!/usr/bin/env python3
import json
from datetime import datetime, timedelta

# Load the token registry
with open('data/token_registry.json', 'r') as f:
    registry = json.load(f)

# Calculate time thresholds
now = datetime.now()
hours_to_check = 8  # Increased to 8 hours to get more data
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

# Also show total statistics
print("\nOverall Pipeline Statistics:")
total_discovered = len(registry)
total_filtered = sum(1 for t in registry.values() if any(h.get('action') == 'process' and h.get('process') == 'filter' and not h.get('result', '').startswith('rejected') for h in t.get('processing_history', [])))
total_security = sum(1 for t in registry.values() if t.get('security_verification_result') and not t.get('security_verification_result', '').startswith('rejected'))
total_social = sum(1 for t in registry.values() if t.get('social_verification_result') and not t.get('social_verification_result', '').startswith('rejected'))

print(f"Total tokens in registry: {total_discovered}")
print(f"Total passed filtering: {total_filtered}")
print(f"Total passed security verification: {total_security}")
print(f"Total passed social verification: {total_social}")