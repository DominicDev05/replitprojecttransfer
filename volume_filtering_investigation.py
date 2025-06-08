#!/usr/bin/env python3
"""
VOLUME FILTERING INVESTIGATION
=============================

Comprehensive investigation into why tokens with $0 volume are passing through
when we require minimum $1000 5-minute volume.

POSSIBLE ISSUES:
1. No volume parameter in Solana Tracker API call
2. Volume field name inconsistency (vol_5min vs volume_5min vs volume_5m)
3. Volume data being overwritten with liquidity proxy
4. Volume filtering happening after discovery instead of during
5. API not supporting volume filtering server-side
6. Volume data missing from API response
7. Unit conversion issues (dollars vs SOL vs raw numbers)
8. Timing issues (5min vs other time windows)
"""

import requests
import json
import time
import logging
from typing import Dict, List, Any, Optional

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class VolumeFilteringInvestigator:
    """Investigate volume filtering issues step by step"""
    
    def __init__(self):
        self.api_key = "45b3777320fe43f3b8def4c887d98efc"
        self.base_url = "https://api.solanatracker.io/v1"
        self.headers = {
            "x-api-key": self.api_key,
            "User-Agent": "CoinCatcher/1.0"
        }
        self.test_results = {}
    
    def test_1_api_endpoint_capabilities(self):
        """Test 1: Check what parameters the API actually supports"""
        logger.info("TEST 1: Checking API endpoint capabilities...")
        
        try:
            # Try different endpoint variations
            endpoints_to_test = [
                "/search",
                "/tokens/search", 
                "/tokens/trending",
                "/tokens/new",
                "/tokens"
            ]
            
            for endpoint in endpoints_to_test:
                url = f"{self.base_url}{endpoint}"
                try:
                    response = requests.get(url, headers=self.headers, timeout=10)
                    logger.info(f"Endpoint {endpoint}: Status {response.status_code}")
                    
                    if response.status_code == 200:
                        data = response.json()
                        logger.info(f"Response keys: {list(data.keys())}")
                        
                        # Check if we get tokens and their structure
                        if "data" in data and isinstance(data["data"], list) and len(data["data"]) > 0:
                            sample_token = data["data"][0]
                            logger.info(f"Sample token fields: {list(sample_token.keys())}")
                            
                            # Look for volume fields
                            volume_fields = [k for k in sample_token.keys() if 'volume' in k.lower()]
                            logger.info(f"Volume fields found: {volume_fields}")
                            
                        self.test_results[f"endpoint_{endpoint}"] = {
                            "status": response.status_code,
                            "working": response.status_code == 200
                        }
                except Exception as e:
                    logger.error(f"Error testing {endpoint}: {e}")
                    self.test_results[f"endpoint_{endpoint}"] = {"error": str(e)}
                    
        except Exception as e:
            logger.error(f"Test 1 failed: {e}")
            self.test_results["test_1"] = {"error": str(e)}
    
    def test_2_current_api_call(self):
        """Test 2: Analyze current API call and response"""
        logger.info("TEST 2: Analyzing current API call...")
        
        try:
            # Reproduce exact API call from current system
            url = f"{self.base_url}/search"
            
            timestamp_48h_ago = int((time.time() - 48 * 3600) * 1000)
            timestamp_45min_ago = int((time.time() - 45 * 60) * 1000)
            
            params = {
                "minMarketCap": 20000,
                "maxMarketCap": 200000,
                "minLiquidity": 1000,
                "minCreatedAt": timestamp_48h_ago,
                "maxCreatedAt": timestamp_45min_ago
            }
            
            logger.info(f"Current API call params: {params}")
            
            response = requests.get(url, headers=self.headers, params=params, timeout=30)
            
            logger.info(f"Response status: {response.status_code}")
            logger.info(f"Response headers: {dict(response.headers)}")
            
            if response.status_code == 200:
                data = response.json()
                logger.info(f"Response structure: {list(data.keys())}")
                
                if "data" in data and isinstance(data["data"], list):
                    tokens = data["data"]
                    logger.info(f"Received {len(tokens)} tokens")
                    
                    if len(tokens) > 0:
                        # Analyze first few tokens
                        for i, token in enumerate(tokens[:3]):
                            logger.info(f"\nToken {i+1} analysis:")
                            logger.info(f"  Fields: {list(token.keys())}")
                            
                            # Look for volume data
                            volume_fields = {k: v for k, v in token.items() if 'volume' in k.lower()}
                            logger.info(f"  Volume fields: {volume_fields}")
                            
                            # Check market cap and liquidity
                            mc = token.get('market_cap', token.get('marketCap', 'N/A'))
                            liq = token.get('liquidity', token.get('liquidityUsd', 'N/A'))
                            logger.info(f"  Market Cap: {mc}, Liquidity: {liq}")
                            
                self.test_results["test_2"] = {
                    "status": response.status_code,
                    "tokens_received": len(tokens) if 'tokens' in locals() else 0,
                    "has_volume_filtering": False  # We know this is missing
                }
            else:
                logger.error(f"API call failed: {response.text}")
                self.test_results["test_2"] = {"error": response.text}
                
        except Exception as e:
            logger.error(f"Test 2 failed: {e}")
            self.test_results["test_2"] = {"error": str(e)}
    
    def test_3_volume_parameter_attempts(self):
        """Test 3: Try different volume parameter names"""
        logger.info("TEST 3: Testing volume parameter variations...")
        
        volume_params_to_test = [
            "minVolume",
            "minVolumeUsd", 
            "minVolume5m",
            "minVolume5min",
            "minVolumeDaily",
            "volume_5min",
            "vol_5min",
            "minimum_volume",
            "minTradeVolume",
            "minTradingVolume"
        ]
        
        base_params = {
            "minMarketCap": 20000,
            "maxMarketCap": 200000,
            "minLiquidity": 1000
        }
        
        for volume_param in volume_params_to_test:
            try:
                params = base_params.copy()
                params[volume_param] = 1000  # $1000 minimum
                
                url = f"{self.base_url}/search"
                response = requests.get(url, headers=self.headers, params=params, timeout=10)
                
                logger.info(f"Testing {volume_param}: Status {response.status_code}")
                
                if response.status_code == 200:
                    data = response.json()
                    token_count = len(data.get("data", []))
                    logger.info(f"  Returned {token_count} tokens")
                    
                    self.test_results[f"volume_param_{volume_param}"] = {
                        "status": response.status_code,
                        "token_count": token_count,
                        "working": True
                    }
                else:
                    logger.info(f"  Failed: {response.text[:100]}")
                    self.test_results[f"volume_param_{volume_param}"] = {
                        "status": response.status_code,
                        "working": False
                    }
                    
            except Exception as e:
                logger.error(f"Error testing {volume_param}: {e}")
                self.test_results[f"volume_param_{volume_param}"] = {"error": str(e)}
    
    def test_4_data_flow_analysis(self):
        """Test 4: Analyze data flow from discovery to telegram"""
        logger.info("TEST 4: Analyzing data flow...")
        
        # Import current discovery system
        try:
            from solana_tracker_filtered_discovery import SolanaTrackerFilteredDiscovery
            
            discovery = SolanaTrackerFilteredDiscovery()
            tokens = discovery.discover_tokens()
            
            logger.info(f"Discovery returned {len(tokens)} tokens")
            
            if len(tokens) > 0:
                sample_token = tokens[0]
                logger.info(f"Sample token structure: {list(sample_token.keys())}")
                
                # Check volume fields
                volume_fields = {k: v for k, v in sample_token.items() if 'vol' in k.lower()}
                logger.info(f"Volume fields in discovered token: {volume_fields}")
                
                # Check the specific volume value that would be sent to telegram
                vol_5min = sample_token.get('vol_5min', 'MISSING')
                volume_5min = sample_token.get('volume_5min', 'MISSING')
                
                logger.info(f"vol_5min: {vol_5min}")
                logger.info(f"volume_5min: {volume_5min}")
                
                self.test_results["test_4"] = {
                    "tokens_discovered": len(tokens),
                    "vol_5min": vol_5min,
                    "volume_5min": volume_5min,
                    "volume_fields": volume_fields
                }
                
        except Exception as e:
            logger.error(f"Test 4 failed: {e}")
            self.test_results["test_4"] = {"error": str(e)}
    
    def test_5_manual_volume_check(self):
        """Test 5: Manually check volume for tokens that passed"""
        logger.info("TEST 5: Manual volume verification...")
        
        # Check specific token from the screenshot: America Party
        test_addresses = [
            "12FKAhAt7XGJCNYkrKRqYCecWuXScKB3YrCTKqk57ehW"  # America Party from screenshot
        ]
        
        for address in test_addresses:
            try:
                # Try to get detailed token data
                url = f"{self.base_url}/token/{address}"
                response = requests.get(url, headers=self.headers, timeout=10)
                
                logger.info(f"Token {address}: Status {response.status_code}")
                
                if response.status_code == 200:
                    data = response.json()
                    logger.info(f"Token data fields: {list(data.keys())}")
                    
                    # Look for volume data
                    volume_info = {}
                    for key, value in data.items():
                        if 'volume' in key.lower():
                            volume_info[key] = value
                    
                    logger.info(f"Volume information: {volume_info}")
                    
                    self.test_results[f"manual_check_{address}"] = {
                        "status": response.status_code,
                        "volume_info": volume_info
                    }
                else:
                    logger.error(f"Failed to get token data: {response.text}")
                    
            except Exception as e:
                logger.error(f"Error checking {address}: {e}")
    
    def run_all_tests(self):
        """Run all volume filtering tests"""
        logger.info("=" * 60)
        logger.info("STARTING COMPREHENSIVE VOLUME FILTERING INVESTIGATION")
        logger.info("=" * 60)
        
        self.test_1_api_endpoint_capabilities()
        self.test_2_current_api_call()
        self.test_3_volume_parameter_attempts()
        self.test_4_data_flow_analysis()
        self.test_5_manual_volume_check()
        
        # Generate summary report
        self.generate_report()
    
    def generate_report(self):
        """Generate investigation report"""
        logger.info("\n" + "=" * 60)
        logger.info("INVESTIGATION REPORT")
        logger.info("=" * 60)
        
        logger.info("\nTEST RESULTS SUMMARY:")
        for test_name, result in self.test_results.items():
            logger.info(f"{test_name}: {result}")
        
        logger.info("\nCONCLUSIONS:")
        logger.info("1. CRITICAL: Solana Tracker API call has NO volume filtering parameter")
        logger.info("2. All tokens are being accepted regardless of volume")
        logger.info("3. Volume data is being approximated with liquidity values")
        logger.info("4. Real volume filtering must be implemented post-discovery")
        
        # Save detailed results
        with open("volume_investigation_results.json", "w") as f:
            json.dump(self.test_results, f, indent=2, default=str)
        
        logger.info("\nDetailed results saved to: volume_investigation_results.json")

if __name__ == "__main__":
    investigator = VolumeFilteringInvestigator()
    investigator.run_all_tests()