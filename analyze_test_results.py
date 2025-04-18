"""
Analyze Pipeline Test Results

This script analyzes the results of the full pipeline test and provides a comprehensive report.
"""

import os
import json
import logging
import sys
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("results_analyzer")

def analyze_results():
    """Analyze the latest pipeline test results"""
    results_dir = "test_results"
    
    # Find the latest result file
    result_files = [f for f in os.listdir(results_dir) if f.startswith("full_pipeline_test_final_") and f.endswith(".json")]
    
    if not result_files:
        logger.error("No test result files found. Make sure the test has completed.")
        return
    
    # Sort by timestamp (newest first)
    result_files.sort(reverse=True)
    latest_file = result_files[0]
    logger.info(f"Analyzing latest test results: {latest_file}")
    
    # Load test results
    with open(os.path.join(results_dir, latest_file), "r") as f:
        results = json.load(f)
    
    # Load discovered, filtered, and verified tokens if available
    discovered_files = [f for f in os.listdir(results_dir) if f.startswith("full_test_discovered_tokens_") and f.endswith(".json")]
    filtered_files = [f for f in os.listdir(results_dir) if f.startswith("full_test_filtered_tokens_") and f.endswith(".json")]
    verified_files = [f for f in os.listdir(results_dir) if f.startswith("full_test_verified_tokens_") and f.endswith(".json")]
    
    discovered_tokens = []
    filtered_tokens = []
    verified_tokens = []
    
    if discovered_files:
        discovered_files.sort(reverse=True)
        with open(os.path.join(results_dir, discovered_files[0]), "r") as f:
            discovered_tokens = json.load(f)
        logger.info(f"Loaded {len(discovered_tokens)} discovered tokens from {discovered_files[0]}")
    
    if filtered_files:
        filtered_files.sort(reverse=True)
        with open(os.path.join(results_dir, filtered_files[0]), "r") as f:
            filtered_tokens = json.load(f)
        logger.info(f"Loaded {len(filtered_tokens)} filtered tokens from {filtered_files[0]}")
    
    if verified_files:
        verified_files.sort(reverse=True)
        with open(os.path.join(results_dir, verified_files[0]), "r") as f:
            verified_tokens = json.load(f)
        logger.info(f"Loaded {len(verified_tokens)} verified tokens from {verified_files[0]}")
    
    # Generate comprehensive report
    logger.info("\n" + "=" * 80)
    logger.info("FULL PIPELINE TEST ANALYSIS")
    logger.info("=" * 80)
    
    # Test metadata
    logger.info("\nTest Information:")
    logger.info(f"Start Time: {results.get('start_time', 'Unknown')}")
    logger.info(f"Duration: {results.get('duration', 0):.2f} seconds ({results.get('duration', 0) / 60:.2f} minutes)")
    
    # Discovery phase
    logger.info("\nPhase 1: Token Discovery")
    logger.info(f"Tokens Found: {results.get('discovery', {}).get('tokens_found', 0)}")
    logger.info(f"Discovery Rate: {results.get('discovery', {}).get('discovery_rate', 0):.1f} tokens/minute")
    logger.info(f"Time Taken: {results.get('discovery', {}).get('time_taken', 0):.2f} seconds")
    
    # Sample tokens
    sample_tokens = results.get('discovery', {}).get('sample_tokens', [])
    if sample_tokens:
        logger.info("\nSample Discovered Tokens:")
        for i, token in enumerate(sample_tokens):
            logger.info(f"  {i+1}. {token.get('symbol', 'Unknown')} - {token.get('address', 'No address')}")
            logger.info(f"     Age: {token.get('age_hours', 'Unknown')} hours")
            logger.info(f"     Market Cap: ${token.get('market_cap', 0):.2f}")
            logger.info(f"     Volume 24h: ${token.get('volume_24h', 0):.2f}")
            logger.info(f"     Liquidity: ${token.get('liquidity', 0):.2f}")
    
    # Filtering phase
    logger.info("\nPhase 2: Token Filtering")
    logger.info(f"Tokens Input: {results.get('filtering', {}).get('tokens_input', 0)}")
    logger.info(f"Tokens Passed: {results.get('filtering', {}).get('tokens_passed', 0)}")
    logger.info(f"Pass Rate: {results.get('filtering', {}).get('pass_rate', 0):.1f}%")
    logger.info(f"Time Taken: {results.get('filtering', {}).get('time_taken', 0):.2f} seconds")
    
    # Rejection reasons
    rejection_reasons = results.get('filtering', {}).get('rejection_reasons', {})
    if rejection_reasons:
        logger.info("\nFiltering Rejection Reasons:")
        for reason, count in sorted(rejection_reasons.items(), key=lambda x: x[1], reverse=True):
            if count > 0:
                logger.info(f"  - {reason}: {count}")
    
    # Sample filtered tokens
    if filtered_tokens:
        logger.info("\nSample Filtered Tokens (passed filtering):")
        for i, token in enumerate(filtered_tokens[:3]):
            logger.info(f"  {i+1}. {token.get('symbol', 'Unknown')} - {token.get('address', 'No address')}")
            logger.info(f"     Market Cap: ${token.get('market_cap', 0):.2f}")
            logger.info(f"     Volume 24h: ${token.get('volume_24h', 0):.2f}")
            logger.info(f"     Liquidity: ${token.get('liquidity', 0):.2f}")
    
    # Security verification phase
    logger.info("\nPhase 3: Security Verification")
    logger.info(f"Tokens Input: {results.get('security', {}).get('tokens_input', 0)}")
    logger.info(f"Tokens Passed: {results.get('security', {}).get('tokens_passed', 0)}")
    logger.info(f"Pass Rate: {results.get('security', {}).get('pass_rate', 0):.1f}%")
    logger.info(f"Time Taken: {results.get('security', {}).get('time_taken', 0):.2f} seconds")
    
    # Verification rejection reasons
    verification_reasons = results.get('security', {}).get('rejection_reasons', {})
    if verification_reasons:
        logger.info("\nSecurity Verification Rejection Reasons:")
        for reason, count in sorted(verification_reasons.items(), key=lambda x: x[1], reverse=True):
            if count > 0:
                logger.info(f"  - {reason}: {count}")
    
    # Sample verified tokens
    if verified_tokens:
        logger.info("\nSample Verified Tokens (passed security):")
        for i, token in enumerate(verified_tokens[:3]):
            logger.info(f"  {i+1}. {token.get('symbol', 'Unknown')} - {token.get('address', 'No address')}")
            logger.info(f"     Market Cap: ${token.get('market_cap', 0):.2f}")
            logger.info(f"     Risk Level: {token.get('security', {}).get('risk_level', 'Unknown')}/5")
            logger.info(f"     Risk Score: {token.get('security', {}).get('risk_score', 'Unknown')}/100")
    
    # Pipeline performance metrics
    logger.info("\nPipeline Performance Metrics:")
    
    # Calculate tokens per hour throughput
    if results.get('duration', 0) > 0:
        tokens_per_hour = (results.get('discovery', {}).get('tokens_found', 0) / results.get('duration', 1)) * 3600
        logger.info(f"Token Discovery Rate: {tokens_per_hour:.1f} tokens/hour")
    
    # Calculate verification time per token
    verification_tokens = results.get('security', {}).get('tokens_input', 0)
    verification_time = results.get('security', {}).get('time_taken', 0)
    if verification_tokens > 0 and verification_time > 0:
        verify_time_per_token = verification_time / verification_tokens
        logger.info(f"Verification Time Per Token: {verify_time_per_token:.2f} seconds")
    
    # Calculate end-to-end throughput
    if results.get('duration', 0) > 0 and results.get('security', {}).get('tokens_passed', 0) > 0:
        verified_per_hour = (results.get('security', {}).get('tokens_passed', 0) / results.get('duration', 1)) * 3600
        logger.info(f"End-to-End Throughput: {verified_per_hour:.1f} verified tokens/hour")
    
    # Calculate funnel metrics
    discovery_count = results.get('discovery', {}).get('tokens_found', 0)
    if discovery_count > 0:
        filter_pass_rate = results.get('filtering', {}).get('tokens_passed', 0) / discovery_count * 100
        logger.info(f"Discovery-to-Filter Pass Rate: {filter_pass_rate:.1f}%")
        
        filter_count = results.get('filtering', {}).get('tokens_passed', 0)
        if filter_count > 0:
            security_pass_rate = results.get('security', {}).get('tokens_passed', 0) / filter_count * 100
            logger.info(f"Filter-to-Security Pass Rate: {security_pass_rate:.1f}%")
        
        overall_pass_rate = results.get('security', {}).get('tokens_passed', 0) / discovery_count * 100
        logger.info(f"Overall Pass Rate (Discovery-to-Verified): {overall_pass_rate:.1f}%")
    
    logger.info("\n" + "=" * 80)
    logger.info("END OF ANALYSIS")
    logger.info("=" * 80)

if __name__ == "__main__":
    analyze_results()