import json
import sys
from datetime import datetime

def load_json_file(filename):
    with open(filename, 'r') as f:
        return json.load(f)

def extract_token_addresses(tokens):
    return {token.get('address'): token for token in tokens}

def main():
    print("Comparing token discovery files to check for actual changes")
    
    # Load the files from before and after our monitoring window
    before_file = 'discovered_tokens_20250430_095555.json'
    after_file = 'discovered_tokens_20250430_103013.json'
    
    print(f"Before file: {before_file}")
    print(f"After file: {after_file}")
    
    before_tokens = load_json_file(before_file)
    after_tokens = load_json_file(after_file)
    
    print(f"Before tokens count: {len(before_tokens)}")
    print(f"After tokens count: {len(after_tokens)}")
    
    # Get addresses for comparison
    before_addresses = extract_token_addresses(before_tokens)
    after_addresses = extract_token_addresses(after_tokens)
    
    # Find new tokens
    new_addresses = set(after_addresses.keys()) - set(before_addresses.keys())
    removed_addresses = set(before_addresses.keys()) - set(after_addresses.keys())
    
    print(f"\nNew tokens discovered: {len(new_addresses)}")
    for addr in new_addresses:
        token = after_addresses[addr]
        print(f"- {token.get('name')} ({token.get('symbol')}): {addr}")
        print(f"  Price: {token.get('price')}, Market Cap: {token.get('fdv', 'N/A')}")
        print(f"  Created: {datetime.fromtimestamp(token.get('created_at', 0)/1000).strftime('%Y-%m-%d %H:%M:%S')}")
    
    print(f"\nRemoved tokens: {len(removed_addresses)}")
    for addr in removed_addresses:
        token = before_addresses[addr]
        print(f"- {token.get('name')} ({token.get('symbol')}): {addr}")
    
    # Check filtered tokens
    before_filtered = []
    after_filtered = []
    
    try:
        before_filtered = load_json_file('data/filtered_tokens_095555.json')
    except:
        try:
            before_filtered = load_json_file('data/latest_filtered.json')
        except:
            pass
    
    try:
        after_filtered = load_json_file('data/filtered_tokens_103013.json')
    except:
        try:
            after_filtered = load_json_file('data/latest_filtered.json')
        except:
            pass
    
    print(f"\nFiltered tokens before: {len(before_filtered)}")
    print(f"Filtered tokens after: {len(after_filtered)}")
    
    # Security verified tokens
    before_security = []
    after_security = []
    
    try:
        before_security = load_json_file('data/verified_tokens_095555.json')
    except:
        try:
            before_security = load_json_file('data/latest_verified.json')
        except:
            pass
    
    try:
        after_security = load_json_file('data/verified_tokens_103013.json')
    except:
        try:
            after_security = load_json_file('data/latest_verified.json')
        except:
            pass
    
    print(f"\nSecurity verified tokens before: {len(before_security)}")
    print(f"Security verified tokens after: {len(after_security)}")
    
    # Social verified tokens
    before_social = []
    after_social = []
    
    try:
        before_social = load_json_file('data/social_verified_095555.json')
    except:
        try:
            before_social = load_json_file('data/latest_social_verified.json')
        except:
            pass
    
    try:
        after_social = load_json_file('data/social_verified_103013.json')
    except:
        try:
            after_social = load_json_file('data/latest_social_verified.json')
        except:
            pass
    
    print(f"\nSocial verified tokens before: {len(before_social)}")
    print(f"Social verified tokens after: {len(after_social)}")
    
    # Signals
    before_signals = []
    after_signals = []
    
    try:
        before_signals = load_json_file('data/signals_095555.json')
    except:
        try:
            before_signals = load_json_file('data/latest_signals.json')
        except:
            pass
    
    try:
        after_signals = load_json_file('data/signals_103013.json')
    except:
        try:
            after_signals = load_json_file('data/latest_signals.json')
        except:
            pass
    
    print(f"\nSignals before: {len(before_signals)}")
    print(f"Signals after: {len(after_signals)}")
    
    # Now look at the actual pipeline runs
    pipeline_runs = 0
    try:
        with open('pipeline.log', 'r') as f:
            logs = f.readlines()
            # Count discovery runs after 9:55
            discovery_runs = [line for line in logs if "Starting discovery run" in line and "2025-04-30" in line]
            for run in discovery_runs:
                if "09:55" not in run:
                    pipeline_runs += 1
    except:
        pass
    
    print(f"\nPipeline discovery runs during monitoring period: {pipeline_runs}")
    
if __name__ == "__main__":
    main()