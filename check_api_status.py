#!/usr/bin/env python3
"""
Check API Status

This script checks the status of various API services and their websites
to help diagnose issues.
"""

import os
import requests
import time
import json
import logging
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def check_website(url, name):
    """Check if a website is reachable"""
    logger.info(f"Checking {name} website: {url}")
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/100.0.4896.127 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9"
        }
        response = requests.get(url, headers=headers, timeout=10)
        logger.info(f"Response Status: {response.status_code}")
        if response.status_code == 200:
            logger.info(f"✅ {name} website is accessible")
            logger.info(f"Response content type: {response.headers.get('Content-Type', 'unknown')}")
            logger.info(f"Response size: {len(response.content)} bytes")
            return True
        else:
            logger.warning(f"❌ {name} website returned status code {response.status_code}")
            return False
    except Exception as e:
        logger.error(f"❌ Error accessing {name} website: {e}")
        return False

def check_api_key_validity(name, key):
    """Check if an API key has the correct format"""
    logger.info(f"Checking {name} API key format...")
    
    if name == "SOLSCAN":
        # Solscan API keys are typically JWTs (long string with dots)
        if key and len(key) > 50 and "." in key:
            logger.info(f"✅ {name} API key format appears valid (JWT format)")
            return True
        else:
            logger.warning(f"❌ {name} API key format appears invalid (not a JWT)")
            return False
    
    elif name == "TWEETSCOUT":
        # TweetScout API keys are typically UUIDs
        if key and len(key) > 30 and "-" in key:
            logger.info(f"✅ {name} API key format appears valid (UUID format)")
            return True
        else:
            logger.warning(f"❌ {name} API key format appears invalid (not a UUID)")
            return False
    
    elif name == "BIRDEYE":
        # BirdEye API keys are typically hex strings
        if key and len(key) > 20:
            logger.info(f"✅ {name} API key format appears valid")
            return True
        else:
            logger.warning(f"❌ {name} API key format appears invalid")
            return False
    
    return None

def check_solscan():
    """Check Solscan API and website status"""
    logger.info("\n=== Checking Solscan ===")
    
    # Check website
    website_ok = check_website("https://solscan.io", "Solscan")
    
    # Check API key
    api_key = os.environ.get("SOLSCAN_API_KEY")
    if not api_key:
        logger.warning("❌ SOLSCAN_API_KEY not found in environment variables")
        return False
    
    key_valid = check_api_key_validity("SOLSCAN", api_key)
    
    # Try a basic API request
    logger.info("Trying Solscan API request...")
    
    token_address = "So11111111111111111111111111111111111111112"  # Wrapped SOL
    
    # Try V2 endpoint
    try:
        v2_url = "https://api.solscan.io/v2/token/meta"
        headers = {
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/100.0.4896.127 Safari/537.36",
            "Origin": "https://solscan.io",
            "Referer": "https://solscan.io/",
            "Authorization": f"Bearer {api_key}"
        }
        params = {"token": token_address}
        
        response = requests.get(v2_url, headers=headers, params=params, timeout=10)
        logger.info(f"API V2 Response Status: {response.status_code}")
        
        if response.status_code == 200:
            logger.info("✅ Solscan API V2 is accessible")
            try:
                data = response.json()
                logger.info(f"Response data: {json.dumps(data)[:200]}...")
            except:
                logger.warning("Response is not valid JSON")
            return True
        else:
            logger.warning(f"❌ Solscan API V2 returned status code {response.status_code}")
            try:
                error_data = response.json()
                logger.warning(f"Error data: {json.dumps(error_data)}")
            except:
                logger.warning(f"Error response: {response.text[:200]}")
    
    except Exception as e:
        logger.error(f"❌ Error accessing Solscan API V2: {e}")
    
    # Try V1 endpoint
    try:
        v1_url = "https://public-api.solscan.io/token/meta"
        headers = {
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/100.0.4896.127 Safari/537.36",
            "token": api_key
        }
        params = {"tokenAddress": token_address}
        
        response = requests.get(v1_url, headers=headers, params=params, timeout=10)
        logger.info(f"API V1 Response Status: {response.status_code}")
        
        if response.status_code == 200:
            logger.info("✅ Solscan API V1 is accessible")
            try:
                data = response.json()
                logger.info(f"Response data: {json.dumps(data)[:200]}...")
            except:
                logger.warning("Response is not valid JSON")
            return True
        else:
            logger.warning(f"❌ Solscan API V1 returned status code {response.status_code}")
            try:
                error_data = response.json()
                logger.warning(f"Error data: {json.dumps(error_data)}")
            except:
                logger.warning(f"Error response: {response.text[:200]}")
    
    except Exception as e:
        logger.error(f"❌ Error accessing Solscan API V1: {e}")
    
    return False

def check_tweetscout():
    """Check TweetScout API and website status"""
    logger.info("\n=== Checking TweetScout ===")
    
    # Check website
    website_ok = check_website("https://tweetscout.io", "TweetScout")
    
    # Check API key
    api_key = os.environ.get("TWEETSCOUT_API_KEY")
    if not api_key:
        logger.warning("❌ TWEETSCOUT_API_KEY not found in environment variables")
        return False
    
    key_valid = check_api_key_validity("TWEETSCOUT", api_key)
    
    # Check if TweetScout service has a status page
    logger.info("Checking for TweetScout status page...")
    status_urls = [
        "https://tweetscout.io/status",
        "https://tweetscout.io/api/status",
        "https://status.tweetscout.io"
    ]
    
    for url in status_urls:
        try:
            response = requests.get(url, timeout=5)
            if response.status_code == 200:
                logger.info(f"✅ TweetScout status page found: {url}")
                try:
                    data = response.json()
                    logger.info(f"Status data: {json.dumps(data)[:200]}...")
                except:
                    logger.info(f"Status page content: {response.text[:200]}...")
                break
        except:
            logger.info(f"No status page at {url}")
    
    # Try to identify API documentation
    logger.info("Checking for TweetScout API documentation...")
    doc_urls = [
        "https://tweetscout.io/docs",
        "https://tweetscout.io/api/docs",
        "https://tweetscout.io/documentation",
        "https://docs.tweetscout.io"
    ]
    
    for url in doc_urls:
        try:
            response = requests.get(url, timeout=5)
            if response.status_code == 200:
                logger.info(f"✅ TweetScout documentation found: {url}")
                break
        except:
            logger.info(f"No documentation at {url}")
    
    # Try a basic API request using both V1 and V2 styles and different auth methods
    logger.info("Trying TweetScout API requests with different auth methods...")
    
    token_symbol = "SOL"
    
    # Define different authentication methods to try
    auth_methods = [
        {
            "name": "x-api-key header",
            "headers": {"x-api-key": api_key}
        },
        {
            "name": "Authorization header",
            "headers": {"Authorization": f"Bearer {api_key}"}
        },
        {
            "name": "apiKey header",
            "headers": {"apiKey": api_key}
        },
        {
            "name": "api-key header",
            "headers": {"api-key": api_key}
        },
        {
            "name": "apiKey query param",
            "params": {"apiKey": api_key}
        },
        {
            "name": "api_key query param",
            "params": {"api_key": api_key}
        },
        {
            "name": "key query param",
            "params": {"key": api_key}
        }
    ]
    
    # Base headers for all requests
    base_headers = {
        "Accept": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/100.0.4896.127 Safari/537.36"
    }
    
    # Define endpoints to try
    base_urls = [
        "https://api.tweetscout.io",
        "https://api.tweetscout.io/v1",
        "https://api.tweetscout.io/v2",
        "https://tweetscout.io/api"
    ]
    
    endpoints = [
        f"/token/{token_symbol}",
        f"/tokens/{token_symbol}",
        f"/metrics/token/{token_symbol}",
        f"/search?q={token_symbol}"
    ]
    
    # Try each combination
    found_working_endpoint = False
    
    for base_url in base_urls:
        if found_working_endpoint:
            break
            
        for endpoint in endpoints:
            if found_working_endpoint:
                break
                
            url = base_url + endpoint
            logger.info(f"\nTesting endpoint: {url}")
            
            for auth in auth_methods:
                # Combine headers
                headers = base_headers.copy()
                headers.update(auth.get("headers", {}))
                
                # Get params
                params = auth.get("params", {})
                
                logger.info(f"  Trying with {auth['name']}")
                
                try:
                    response = requests.get(url, headers=headers, params=params, timeout=10)
                    logger.info(f"  Response Status: {response.status_code}")
                    
                    if response.status_code == 200:
                        logger.info(f"✅ TweetScout API is accessible with {auth['name']}")
                        try:
                            data = response.json()
                            logger.info(f"  Response data: {json.dumps(data)[:200]}...")
                        except:
                            logger.warning("  Response is not valid JSON")
                        
                        found_working_endpoint = True
                        break
                    elif response.status_code == 404:
                        logger.info(f"  Endpoint not found: {url}")
                    elif response.status_code in [401, 403]:
                        logger.info(f"  Authentication failed with {auth['name']}")
                        try:
                            error_data = response.json()
                            logger.info(f"  Error data: {json.dumps(error_data)[:200]}...")
                        except:
                            logger.info(f"  Error response: {response.text[:200]}...")
                
                except Exception as e:
                    logger.warning(f"  Error accessing {url} with {auth['name']}: {e}")
    
    return found_working_endpoint

def check_birdeye():
    """Check BirdEye API and website status"""
    logger.info("\n=== Checking BirdEye ===")
    
    # Check website
    website_ok = check_website("https://birdeye.so", "BirdEye")
    
    # Check API key
    api_key = os.environ.get("BIRDEYE_API_KEY")
    if not api_key:
        logger.warning("❌ BIRDEYE_API_KEY not found in environment variables")
        return False
    
    key_valid = check_api_key_validity("BIRDEYE", api_key)
    
    # Try a basic API request
    logger.info("Trying BirdEye API request...")
    
    token_address = "So11111111111111111111111111111111111111112"  # Wrapped SOL
    
    try:
        url = "https://public-api.birdeye.so/defi/price"
        headers = {
            "X-API-KEY": api_key,
            "Accept": "application/json",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/100.0.4896.127 Safari/537.36"
        }
        params = {"address": token_address}
        
        response = requests.get(url, headers=headers, params=params, timeout=10)
        logger.info(f"API Response Status: {response.status_code}")
        
        if response.status_code == 200:
            logger.info("✅ BirdEye API is accessible")
            try:
                data = response.json()
                logger.info(f"Response data: {json.dumps(data)[:200]}...")
            except:
                logger.warning("Response is not valid JSON")
            return True
        else:
            logger.warning(f"❌ BirdEye API returned status code {response.status_code}")
            try:
                error_data = response.json()
                logger.warning(f"Error data: {json.dumps(error_data)}")
            except:
                logger.warning(f"Error response: {response.text[:200]}")
    
    except Exception as e:
        logger.error(f"❌ Error accessing BirdEye API: {e}")
    
    return False

def main():
    """Main function"""
    logger.info("Checking API status for all services...")
    
    # Check BirdEye API (our working reference point)
    birdeye_ok = check_birdeye()
    
    # Check SolScan API
    solscan_ok = check_solscan()
    
    # Check TweetScout API
    tweetscout_ok = check_tweetscout()
    
    # Summary
    logger.info("\n=== API Status Summary ===")
    logger.info(f"BirdEye API: {'✅ Working' if birdeye_ok else '❌ Not Working'}")
    logger.info(f"SolScan API: {'✅ Working' if solscan_ok else '❌ Not Working'}")
    logger.info(f"TweetScout API: {'✅ Working' if tweetscout_ok else '❌ Not Working'}")

if __name__ == "__main__":
    main()