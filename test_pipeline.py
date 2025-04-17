"""
Test Pipeline Script

This script runs a single iteration of the token discovery pipeline and
displays the results without sending any signals.
"""

import os
import json
import asyncio
import argparse
from datetime import datetime
from typing import List, Dict, Any, Optional

# Import discovery and filtering components
from enhanced_dexscreener_discovery import EnhancedDexScreenerDiscovery
from token_filter import filter_tokens, get_filter_stats
from token_verification import verify_tokens
from signal_generator import generate_signals, get_signal_stats

async def run_discovery(batch_size: int = 10) -> List[Dict[str, Any]]:
    """
    Run token discovery
    
    Parameters:
    - batch_size: Batch size for enhanced DexScreener discovery
    
    Returns:
    - List of discovered tokens
    """
    print(f"Starting token discovery with batch size {batch_size}...")
    
    # Use EnhancedDexScreenerDiscovery as our main discovery method
    dexscreener = EnhancedDexScreenerDiscovery(batch_size=batch_size)
    discovered_tokens = await dexscreener.discover_tokens()
    await dexscreener.close()
    
    print(f"Discovery found {len(discovered_tokens)} tokens")
    return discovered_tokens

async def run_test_pipeline(batch_size: int = 10, save_results: bool = True) -> None:
    """
    Run a test of the full pipeline
    
    Parameters:
    - batch_size: Batch size for discovery
    - save_results: Whether to save results to files
    """
    # Start timer
    start_time = datetime.now()
    print(f"Starting test pipeline run at {start_time}")
    
    # Step 1: Discovery
    discovery_start = datetime.now()
    discovered_tokens = await run_discovery(batch_size)
    discovery_end = datetime.now()
    discovery_duration = (discovery_end - discovery_start).total_seconds()
    
    print(f"Discovery completed in {discovery_duration:.2f} seconds, found {len(discovered_tokens)} tokens")
    
    if save_results:
        os.makedirs("test_results", exist_ok=True)
        with open("test_results/discovered_tokens.json", "w") as f:
            json.dump(discovered_tokens, f, indent=2)
    
    # Step 2: Filtering
    filtering_start = datetime.now()
    filtered_tokens = filter_tokens(discovered_tokens)
    filter_stats = get_filter_stats()
    filtering_end = datetime.now()
    filtering_duration = (filtering_end - filtering_start).total_seconds()
    
    print(f"Filtering completed in {filtering_duration:.2f} seconds")
    print(f"Filtered {len(discovered_tokens)} tokens down to {len(filtered_tokens)}")
    print(f"Rejection reasons: {filter_stats['rejection_reasons']}")
    
    if save_results:
        with open("test_results/filtered_tokens.json", "w") as f:
            json.dump({
                "tokens": filtered_tokens,
                "stats": filter_stats
            }, f, indent=2)
    
    # Step 3: Verification
    verification_start = datetime.now()
    verified_tokens = await verify_tokens(filtered_tokens)
    verification_end = datetime.now()
    verification_duration = (verification_end - verification_start).total_seconds()
    
    print(f"Verification completed in {verification_duration:.2f} seconds")
    print(f"Verified {len(filtered_tokens)} tokens down to {len(verified_tokens)}")
    
    if save_results:
        with open("test_results/verified_tokens.json", "w") as f:
            json.dump(verified_tokens, f, indent=2)
    
    # Step 4: Signal Generation
    if verified_tokens:
        signal_start = datetime.now()
        signals = await generate_signals(verified_tokens)
        signal_stats = get_signal_stats()
        signal_end = datetime.now()
        signal_duration = (signal_end - signal_start).total_seconds()
        
        print(f"Signal generation completed in {signal_duration:.2f} seconds")
        print(f"Generated {len(signals)} signals from {len(verified_tokens)} verified tokens")
        print(f"Signal types: {signal_stats['buy_signals']} buy, {signal_stats['sell_signals']} sell, {signal_stats['take_profit_signals']} take profit")
        
        if save_results:
            with open("test_results/generated_signals.json", "w") as f:
                json.dump({
                    "signals": signals,
                    "stats": signal_stats
                }, f, indent=2)
        
        # Display signal details
        if signals:
            print("\nTop Signals Generated:")
            sorted_signals = sorted(signals, key=lambda s: s.get('confidence', 0), reverse=True)
            for i, signal in enumerate(sorted_signals[:3]):  # Show top 3 signals
                symbol = signal.get('symbol', 'Unknown')
                confidence = signal.get('confidence', 0)
                price = signal.get('price_usd', 0)
                market_cap = signal.get('market_cap', 0)
                volume_24h = signal.get('volume_24h', 0)
                
                print(f"\n{i+1}. {symbol} - {confidence:.1f}% confidence")
                print(f"   Price: ${price:.10f}")
                print(f"   Market Cap: ${market_cap:,.0f}")
                print(f"   24h Volume: ${volume_24h:,.0f}")
                
                # Show profit targets
                profit_targets = signal.get('profit_targets', [])
                if profit_targets:
                    print("   Profit Targets:")
                    for j, target in enumerate(profit_targets):
                        print(f"     Target {j+1}: +{target.get('percent', 0):.1f}% (${target.get('price', 0):.10f})")
                
                # Show stop loss
                stop_loss = signal.get('stop_loss', {})
                if stop_loss:
                    print(f"   Stop Loss: {stop_loss.get('percent', 0):.1f}% (${stop_loss.get('price', 0):.10f})")
    else:
        print("No verified tokens found, skipping signal generation")
    
    # Total pipeline stats
    end_time = datetime.now()
    total_duration = (end_time - start_time).total_seconds()
    
    print(f"\nTotal pipeline duration: {total_duration:.2f} seconds")
    print(f"Discovery: {discovery_duration:.2f}s, Filtering: {filtering_duration:.2f}s, Verification: {verification_duration:.2f}s")
    if verified_tokens:
        print(f"Signal Generation: {signal_duration:.2f}s")
    
    print("\nPipeline summary:")
    print(f"Discovered: {len(discovered_tokens)} tokens")
    print(f"Filtered: {len(filtered_tokens)}/{len(discovered_tokens)} tokens passed ({len(filtered_tokens)/len(discovered_tokens)*100:.1f}%)")
    print(f"Verified: {len(verified_tokens)}/{len(filtered_tokens)} tokens passed ({len(verified_tokens)/len(filtered_tokens)*100:.1f}% of filtered, {len(verified_tokens)/len(discovered_tokens)*100:.1f}% of discovered)")
    if verified_tokens:
        print(f"Signals: {len(signals)}/{len(verified_tokens)} signals generated ({len(signals)/len(verified_tokens)*100:.1f}% of verified, {len(signals)/len(discovered_tokens)*100:.1f}% of discovered)")
    
    if save_results:
        print(f"\nResults saved to test_results/ directory")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run a test of the token discovery pipeline")
    parser.add_argument(
        "--batch_size",
        type=int,
        default=20,
        help="Batch size for enhanced DexScreener discovery (default: 20)"
    )
    parser.add_argument(
        "--no-save",
        action="store_true",
        help="Don't save results to files"
    )
    
    args = parser.parse_args()
    
    # Run the test pipeline
    asyncio.run(run_test_pipeline(
        batch_size=args.batch_size,
        save_results=not args.no_save
    ))