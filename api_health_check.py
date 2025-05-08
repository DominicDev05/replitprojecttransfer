"""
API Health Check

This script checks the health of each API integration and generates a detailed report.
It verifies that our enhanced error handling and retry mechanisms are working correctly.
"""

import os
import asyncio
import logging
import time
import json
from typing import Dict, Any, List, Tuple

from helius_api import HeliusAPI
from solscan_api import SolscanClient
from security_verification import SecurityVerifier

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Known test tokens (various Solana tokens for testing)
TEST_TOKENS = [
    "So11111111111111111111111111111111111111112",  # Wrapped SOL
    "EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v",  # USDC
    "Es9vMFrzaCERmJfrF4H2FYD4KCoNkY11McCe8BenwNYB",   # USDT
    "7xKXtg2CW87d97TXJSDpbD5jBkheTqA83TZRuJosgAsU",  # Bonk
    "DezXAZ8z7PnrnRJjz3wXBoRgixCa6xjnB7YaB1pPB263"   # Another token
]

async def check_helius_api() -> Dict[str, Any]:
    """
    Test Helius API health with enhanced error handling
    
    Returns:
        API health status report
    """
    logger.info("Checking Helius API health...")
    
    report = {
        "name": "Helius API",
        "status": "unknown",
        "success_rate": 0,
        "average_latency": 0,
        "errors": [],
        "details": []
    }
    
    try:
        helius = HeliusAPI()
        
        latencies = []
        successes = 0
        
        for token_address in TEST_TOKENS:
            logger.info(f"Testing token: {token_address}")
            
            # Test metadata
            start_time = time.time()
            try:
                metadata = await helius.get_token_metadata(token_address)
                latency = time.time() - start_time
                latencies.append(latency)
                
                if metadata:
                    successes += 1
                    logger.info(f"Metadata found in {latency:.2f}s")
                    report["details"].append({
                        "token": token_address,
                        "success": True,
                        "latency": latency,
                        "symbol": metadata.get("symbol", "Unknown"),
                        "name": metadata.get("name", "Unknown")
                    })
                else:
                    logger.warning(f"Failed to get metadata for {token_address}")
                    report["details"].append({
                        "token": token_address,
                        "success": False,
                        "error": "No metadata returned"
                    })
            except Exception as e:
                logger.error(f"Error getting metadata for {token_address}: {str(e)}")
                report["errors"].append(f"Metadata error for {token_address}: {str(e)}")
                report["details"].append({
                    "token": token_address,
                    "success": False,
                    "error": str(e)
                })
            
            # Brief pause to respect rate limits
            await asyncio.sleep(1)
        
        # Close the client
        await helius.close()
        
        # Calculate metrics
        if latencies:
            report["average_latency"] = sum(latencies) / len(latencies)
        
        if TEST_TOKENS:
            report["success_rate"] = (successes / len(TEST_TOKENS)) * 100
        
        # Determine overall status
        if report["success_rate"] >= 90:
            report["status"] = "healthy"
        elif report["success_rate"] >= 50:
            report["status"] = "degraded"
        else:
            report["status"] = "critical"
            
    except Exception as e:
        logger.error(f"Error checking Helius API: {str(e)}")
        report["status"] = "critical"
        report["errors"].append(str(e))
    
    logger.info(f"Helius API check completed: {report['status']}")
    return report

async def check_solscan_api() -> Dict[str, Any]:
    """
    Test Solscan API health with enhanced error handling
    
    Returns:
        API health status report
    """
    logger.info("Checking Solscan API health...")
    
    report = {
        "name": "Solscan API",
        "status": "unknown",
        "success_rate": 0,
        "average_latency": 0,
        "errors": [],
        "details": []
    }
    
    try:
        solscan = SolscanClient()
        
        latencies = []
        successes = 0
        
        for token_address in TEST_TOKENS:
            logger.info(f"Testing token: {token_address}")
            
            # Test token info
            start_time = time.time()
            try:
                token_info = await solscan.get_token_info(token_address)
                latency = time.time() - start_time
                latencies.append(latency)
                
                if token_info:
                    successes += 1
                    logger.info(f"Token info found in {latency:.2f}s")
                    report["details"].append({
                        "token": token_address,
                        "success": True,
                        "latency": latency,
                        "symbol": token_info.get("symbol", "Unknown"),
                        "name": token_info.get("name", "Unknown")
                    })
                else:
                    logger.warning(f"Failed to get info for {token_address}")
                    report["details"].append({
                        "token": token_address,
                        "success": False,
                        "error": "No token info returned"
                    })
            except Exception as e:
                logger.error(f"Error getting info for {token_address}: {str(e)}")
                report["errors"].append(f"Token info error for {token_address}: {str(e)}")
                report["details"].append({
                    "token": token_address,
                    "success": False,
                    "error": str(e)
                })
            
            # Brief pause to respect rate limits
            await asyncio.sleep(1)
        
        # Calculate metrics
        if latencies:
            report["average_latency"] = sum(latencies) / len(latencies)
        
        if TEST_TOKENS:
            report["success_rate"] = (successes / len(TEST_TOKENS)) * 100
        
        # Determine overall status
        if report["success_rate"] >= 90:
            report["status"] = "healthy"
        elif report["success_rate"] >= 50:
            report["status"] = "degraded"
        else:
            report["status"] = "critical"
            
    except Exception as e:
        logger.error(f"Error checking Solscan API: {str(e)}")
        report["status"] = "critical"
        report["errors"].append(str(e))
    
    logger.info(f"Solscan API check completed: {report['status']}")
    return report

async def check_security_verification() -> Dict[str, Any]:
    """
    Test security verification with enhanced error handling
    
    Returns:
        Verification health status report
    """
    logger.info("Checking security verification health...")
    
    report = {
        "name": "Security Verification",
        "status": "unknown",
        "success_rate": 0,
        "average_latency": 0,
        "errors": [],
        "details": []
    }
    
    try:
        verifier = SecurityVerifier()
        
        latencies = []
        successes = 0
        
        for token_address in TEST_TOKENS:
            logger.info(f"Verifying token: {token_address}")
            
            # Test verification
            start_time = time.time()
            try:
                result = await verifier.verify_token(token_address)
                latency = time.time() - start_time
                latencies.append(latency)
                
                if result and not result.get("error"):
                    successes += 1
                    logger.info(f"Verification completed in {latency:.2f}s with score {result.get('security_score', 0)}")
                    report["details"].append({
                        "token": token_address,
                        "success": True,
                        "latency": latency,
                        "security_score": result.get("security_score", 0),
                        "risk_level": result.get("risk_level", 5),
                        "passed": result.get("passed", False)
                    })
                else:
                    error = result.get("error", "Unknown verification error")
                    logger.warning(f"Verification failed for {token_address}: {error}")
                    report["details"].append({
                        "token": token_address,
                        "success": False,
                        "error": error
                    })
            except Exception as e:
                logger.error(f"Error verifying {token_address}: {str(e)}")
                report["errors"].append(f"Verification error for {token_address}: {str(e)}")
                report["details"].append({
                    "token": token_address,
                    "success": False,
                    "error": str(e)
                })
            
            # Brief pause to respect rate limits
            await asyncio.sleep(2)
        
        # Calculate metrics
        if latencies:
            report["average_latency"] = sum(latencies) / len(latencies)
        
        if TEST_TOKENS:
            report["success_rate"] = (successes / len(TEST_TOKENS)) * 100
        
        # Determine overall status
        if report["success_rate"] >= 90:
            report["status"] = "healthy"
        elif report["success_rate"] >= 50:
            report["status"] = "degraded"
        else:
            report["status"] = "critical"
            
    except Exception as e:
        logger.error(f"Error checking security verification: {str(e)}")
        report["status"] = "critical"
        report["errors"].append(str(e))
    
    logger.info(f"Security verification check completed: {report['status']}")
    return report

async def generate_api_health_report() -> Dict[str, Any]:
    """
    Generate a comprehensive API health report
    
    Returns:
        Complete health report for all APIs
    """
    logger.info("Generating API health report...")
    
    # Check each API
    helius_report = await check_helius_api()
    solscan_report = await check_solscan_api()
    security_report = await check_security_verification()
    
    # Build the complete report
    report = {
        "timestamp": int(time.time()),
        "overall_status": "unknown",
        "apis": {
            "helius": helius_report,
            "solscan": solscan_report,
            "security_verification": security_report
        },
        "summary": {
            "healthy_apis": 0,
            "degraded_apis": 0,
            "critical_apis": 0,
            "average_success_rate": 0,
            "average_latency": 0
        }
    }
    
    # Calculate summary metrics
    success_rates = []
    latencies = []
    
    for api_name, api_report in report["apis"].items():
        if api_report["status"] == "healthy":
            report["summary"]["healthy_apis"] += 1
        elif api_report["status"] == "degraded":
            report["summary"]["degraded_apis"] += 1
        elif api_report["status"] == "critical":
            report["summary"]["critical_apis"] += 1
        
        success_rates.append(api_report["success_rate"])
        if api_report["average_latency"] > 0:
            latencies.append(api_report["average_latency"])
    
    # Calculate averages
    if success_rates:
        report["summary"]["average_success_rate"] = sum(success_rates) / len(success_rates)
    if latencies:
        report["summary"]["average_latency"] = sum(latencies) / len(latencies)
    
    # Determine overall status
    if report["summary"]["critical_apis"] > 0:
        report["overall_status"] = "critical"
    elif report["summary"]["degraded_apis"] > 0:
        report["overall_status"] = "degraded"
    else:
        report["overall_status"] = "healthy"
    
    logger.info(f"API health report completed: {report['overall_status']}")
    
    # Save the report to a file
    try:
        with open("api_health_status.json", "w") as f:
            json.dump(report, f, indent=2)
        logger.info("Health report saved to api_health_status.json")
    except Exception as e:
        logger.error(f"Error saving health report: {str(e)}")
    
    return report

async def main():
    """Run API health checks and generate report"""
    logger.info("Starting API health checks...")
    report = await generate_api_health_report()
    
    # Print a summarized report
    print("\n===== API HEALTH REPORT =====")
    print(f"Timestamp: {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(report['timestamp']))}")
    print(f"Overall Status: {report['overall_status'].upper()}")
    print("\nAPI Status:")
    
    for api_name, api_report in report["apis"].items():
        status_text = {
            "healthy": "✅ HEALTHY",
            "degraded": "⚠️ DEGRADED",
            "critical": "❌ CRITICAL"
        }.get(api_report["status"], "? UNKNOWN")
        
        print(f"  {api_name.ljust(20)}: {status_text} ({api_report['success_rate']:.1f}% success, {api_report['average_latency']:.2f}s avg)")
    
    print("\nSummary:")
    print(f"  Healthy APIs: {report['summary']['healthy_apis']}")
    print(f"  Degraded APIs: {report['summary']['degraded_apis']}")
    print(f"  Critical APIs: {report['summary']['critical_apis']}")
    print(f"  Average Success Rate: {report['summary']['average_success_rate']:.1f}%")
    print(f"  Average Latency: {report['summary']['average_latency']:.2f}s")
    
    if report["overall_status"] != "healthy":
        print("\nErrors:")
        for api_name, api_report in report["apis"].items():
            if api_report["errors"]:
                print(f"  {api_name}:")
                for error in api_report["errors"][:3]:  # Show first 3 errors
                    print(f"    - {error}")
    
    print("\nDetailed report saved to api_health_status.json")

if __name__ == "__main__":
    asyncio.run(main())