#!/bin/bash
# This script tests BirdEye API endpoints using curl to verify which endpoints are actually working

BIRDEYE_API_KEY=$(grep BIRDEYE_API_KEY .env | cut -d= -f2)

echo "Testing BirdEye API with key: ${BIRDEYE_API_KEY:0:5}***"

# Test endpoints
echo "=== Testing v2 endpoints ==="
echo "Testing new tokens endpoint..."
curl -s -H "X-API-KEY: $BIRDEYE_API_KEY" \
     -H "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36" \
     -H "accept: application/json" \
     -H "Origin: https://birdeye.so" \
     -H "Referer: https://birdeye.so/" \
     "https://public-api.birdeye.so/v2/tokens/solana/new?limit=3" | jq

echo -e "\n=== Testing price endpoints ==="
echo "Testing token price endpoint for BONK..."
curl -s -H "X-API-KEY: $BIRDEYE_API_KEY" \
     -H "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36" \
     -H "accept: application/json" \
     -H "Origin: https://birdeye.so" \
     -H "Referer: https://birdeye.so/" \
     "https://public-api.birdeye.so/defi/price?address=DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263&chain=solana" | jq

echo -e "\n=== Testing v1 endpoints ==="
echo "Testing token list endpoint v1..."
curl -s -H "X-API-KEY: $BIRDEYE_API_KEY" \
     -H "User-Agent: Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36" \
     -H "accept: application/json" \
     -H "Origin: https://birdeye.so" \
     -H "Referer: https://birdeye.so/" \
     "https://public-api.birdeye.so/v1/tokens?chain=solana&limit=3" | jq