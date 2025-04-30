import json
import difflib

# Load the tokens from both files
with open('discovered_tokens_20250430_095555.json', 'r') as f1:
    tokens1 = json.load(f1)

with open('discovered_tokens_20250430_103013.json', 'r') as f2:
    tokens2 = json.load(f2)

# Get the first token from each file to compare
token1 = tokens1[0]
token2 = tokens2[0]

# Create pretty-printed JSON for comparison
t1_json = json.dumps(token1, indent=2, sort_keys=True)
t2_json = json.dumps(token2, indent=2, sort_keys=True)

# Find differences
diff = difflib.unified_diff(
    t1_json.splitlines(keepends=True),
    t2_json.splitlines(keepends=True),
    fromfile='file1',
    tofile='file2'
)

# Print the differences
print('Differences between first token in each file:')
print(''.join(diff))

# Let's collect stats about value changes
changes = {}
if token1['address'] == token2['address']:
    # Same token, check each field for changes
    for key in token1:
        if key in token2 and token1[key] != token2[key]:
            changes[key] = (token1[key], token2[key])

print("\nChanged fields:")
for key, (old, new) in changes.items():
    print(f"{key}: {old} -> {new}")

# Check if these are really the same tokens in a different order
print("\nChecking if these are the same tokens possibly in different order...")

addresses1 = set(t['address'] for t in tokens1)
addresses2 = set(t['address'] for t in tokens2)

print(f"Tokens only in file1: {len(addresses1 - addresses2)}")
print(f"Tokens only in file2: {len(addresses2 - addresses1)}")
print(f"Common tokens: {len(addresses1 & addresses2)}")