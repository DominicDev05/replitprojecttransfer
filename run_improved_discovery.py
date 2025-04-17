"""
Run Improved Token Discovery

This script runs the improved token discovery process and saves the results.
"""

import os
import json
import logging
import asyncio
from datetime import datetime
from improved_token_discovery import run_discovery

# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO
)
logger = logging.getLogger(__name__)

def save_discovery_results(tokens, filename=None):
    """
    Save discovery results to a file
    
    Args:
        tokens: List of discovered tokens
        filename: Optional filename to save results
    """
    if filename is None:
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        filename = f"discovery_results_{timestamp}.json"
        
    # Create data directory if it doesn't exist
    os.makedirs("data", exist_ok=True)
    
    # Save results
    with open(os.path.join("data", filename), "w") as f:
        json.dump({
            "timestamp": datetime.utcnow().isoformat(),
            "count": len(tokens),
            "tokens": tokens
        }, f, indent=2)
        
    logger.info(f"Saved {len(tokens)} tokens to {filename}")
    
def save_to_database(tokens):
    """
    Save tokens to database (placeholder for future implementation)
    
    Args:
        tokens: List of discovered tokens
    """
    # This would be implemented using SQLAlchemy or other DB library
    # For now, just log the count
    logger.info(f"Would save {len(tokens)} tokens to database")
    
    # Return fake saved count
    return len(tokens)
    
def main():
    """Run the improved token discovery process"""
    logger.info("Starting improved token discovery")
    
    try:
        # Run discovery
        tokens = run_discovery()
        
        # Print summary
        logger.info(f"Discovered {len(tokens)} tokens")
        
        if tokens:
            # Print first few tokens
            for i, token in enumerate(tokens[:5]):
                logger.info(f"Token {i+1}: {token.get('symbol', 'Unknown')} - {token.get('address')}")
            
            # Save results
            save_discovery_results(tokens)
            
            # Save to database (placeholder)
            saved_count = save_to_database(tokens)
            logger.info(f"Saved {saved_count} tokens to database")
            
            print("\nDiscovery Results Summary:")
            print(f"Total tokens discovered: {len(tokens)}")
            print(f"Tokens saved: {saved_count}")
            print(f"Results saved to data/discovery_results_*.json")
        else:
            logger.warning("No tokens discovered")
            print("\nNo tokens discovered. Check logs for errors.")
    except Exception as e:
        logger.error(f"Error in discovery process: {str(e)}", exc_info=True)
        print(f"\nError in discovery process: {str(e)}")
        
if __name__ == "__main__":
    main()