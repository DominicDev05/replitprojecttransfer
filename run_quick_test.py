#!/usr/bin/env python3
"""
Quick Pipeline Test

This script runs a single iteration of the token discovery and analysis pipeline
to verify that all components work properly.
"""

import logging
import asyncio
import sys
import time
import json
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('quick_test.log')
    ]
)
logger = logging.getLogger("quick_test")

# Import pipeline components
try:
    from complete_pipeline import run_pipeline, generate_pipeline_summary, save_pipeline_summary
    logger.info("Successfully imported all pipeline components")
except ImportError as e:
    logger.error(f"Error importing pipeline components: {str(e)}")
    sys.exit(1)

async def run_test():
    """Run a quick test of the pipeline"""
    logger.info("=" * 80)
    logger.info("STARTING QUICK PIPELINE TEST")
    logger.info("=" * 80)
    
    start_time = time.time()
    
    try:
        # Run the pipeline with a small batch
        logger.info("Running pipeline with 10 tokens, max age 48 hours")
        result = await run_pipeline(
            max_tokens=10,  # Small batch for quick test
            max_token_age_hours=48,
            min_market_cap=50000,
            max_market_cap=500000,
            min_volume=5000,
            min_liquidity=25000,
            min_social_score=50,
            min_confidence=70,
            save_files=True
        )
        
        # Calculate elapsed time
        elapsed = time.time() - start_time
        logger.info(f"Pipeline completed in {elapsed:.2f}s")
        
        # Log results
        if result["success"]:
            logger.info(f"Discovered {result['tokens']['discovered']} tokens")
            logger.info(f"Filtered to {result['tokens']['filtered']} tokens")
            logger.info(f"Security verified {result['tokens']['security_verified']} tokens")
            logger.info(f"Social verified {result['tokens']['social_verified']} tokens")
            logger.info(f"Generated {len(result['signals'])} signals")
            
            if result["signals"]:
                logger.info("Signals generated:")
                for signal in result["signals"]:
                    logger.info(f"  {signal['signal_type']}: {signal['token_symbol']} ({signal.get('confidence', 0)}% confidence)")
        else:
            logger.error(f"Pipeline failed in stage: {result.get('stage', 'unknown')}")
            logger.error(f"Error: {result.get('error', 'Unknown error')}")
        
        # Generate detailed results
        summary = f"""=====================================
PIPELINE QUICK TEST SUMMARY
=====================================
Generated at: {datetime.now().strftime('%c')}

Test completed:
Started at: {datetime.fromtimestamp(start_time).strftime('%Y-%m-%d %H:%M:%S')}
Duration: {elapsed:.2f} seconds

Token discovery results:
Discovered tokens: {result['tokens']['discovered']}
After filtering: {result['tokens']['filtered']}
After security: {result['tokens']['security_verified']}
After social: {result['tokens']['social_verified']}

Funnel metrics:
Discovery → Filtering: {result['tokens']['filtered'] / max(1, result['tokens']['discovered']) * 100:.1f}%
Filtering → Security: {result['tokens']['security_verified'] / max(1, result['tokens']['filtered']) * 100:.1f}%
Security → Social: {result['tokens']['social_verified'] / max(1, result['tokens']['security_verified']) * 100:.1f}%
Social → Signals: {len(result['signals']) / max(1, result['tokens']['social_verified']) * 100:.1f}%
Overall conversion rate: {len(result['signals']) / max(1, result['tokens']['discovered']) * 100:.1f}%

Signals generated: {len(result['signals'])}
{chr(10).join([f"Signal {i+1}: {s['signal_type']} - {s['token_symbol']} (Confidence: {s.get('confidence', 0)}%) - Price: ${s.get('current_price', 0):.8f} - Market Cap: ${s.get('market_cap', 0)/1000:.0f}K" for i, s in enumerate(result['signals'])])}

Performance:
Discovery time: {result['stats']['stages']['discovery']['time']:.2f}s
Filtering time: {result['stats']['stages']['filtering']['time']:.2f}s
Security time: {result['stats']['stages']['security']['time']:.2f}s
Social time: {result['stats']['stages']['social']['time']:.2f}s
Signal gen time: {result['stats']['stages']['signal']['time']:.2f}s
Total time: {elapsed:.2f}s

Status: {"Success" if result["success"] else "Failed"}
"""
        logger.info("Saving test summary")
        with open("pipeline_summary.txt", "w") as f:
            f.write(summary)
        
        # Save detailed results
        with open("quick_test_results.json", "w") as f:
            # Convert result to a serializable format
            serializable_result = {
                "success": result["success"],
                "tokens": result["tokens"],
                "signals": result["signals"],
                "stats": {
                    k: v for k, v in result["stats"].items() 
                    if k not in ["start_time", "end_time"]
                },
                "elapsed_seconds": elapsed
            }
            json.dump(serializable_result, f, indent=2)
        
        logger.info("=" * 80)
        logger.info("QUICK TEST COMPLETED")
        logger.info("=" * 80)
        
    except Exception as e:
        logger.error(f"Error in quick test: {str(e)}", exc_info=True)

if __name__ == "__main__":
    try:
        asyncio.run(run_test())
    except KeyboardInterrupt:
        logger.info("Test interrupted by user")
    except Exception as e:
        logger.error(f"Test error: {str(e)}", exc_info=True)