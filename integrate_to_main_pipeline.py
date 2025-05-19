"""
Integrate Early Signals To Main Pipeline

This script connects the early token signals system to your main pipeline
without disrupting its normal operation.
"""

import os
import sys
import asyncio
import logging
import importlib
from typing import Dict, List, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("early_signals_main_integration.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("main_integration")

# Create necessary directories
os.makedirs("signals/early_stage", exist_ok=True)
os.makedirs("data/token_tracking", exist_ok=True)

class MainPipelineIntegration:
    """Integration with main pipeline."""
    
    def __init__(self):
        """Initialize the main pipeline integration."""
        # Try to import main pipeline components
        try:
            # Dynamically import the required modules
            # These would be your actual pipeline modules
            self.early_signals_module = importlib.import_module("integrate_early_signals_pipeline")
            self.token_tracking_module = importlib.import_module("token_tracking")
            
            # Create early signals integration
            self.early_signals = self.early_signals_module.EarlySignalsIntegration()
            
            logger.info("Successfully initialized integration with main pipeline")
            
        except ImportError as e:
            logger.error(f"Failed to import required modules: {e}")
            raise
            
        except Exception as e:
            logger.error(f"Error initializing integration: {e}")
            raise
            
    async def process_discovered_tokens(self, tokens: List[Dict]) -> Dict[str, Any]:
        """
        Process tokens discovered by the main pipeline.
        
        Args:
            tokens: List of tokens discovered by the main pipeline
            
        Returns:
            Processing results
        """
        try:
            if not tokens:
                logger.info("No tokens to process")
                return {"processed": 0, "early_signals": 0, "normal_tokens": 0}
                
            logger.info(f"Processing {len(tokens)} tokens through early signals integration")
            
            # Process with early signals integration
            result = await self.early_signals.process_discovered_tokens(tokens)
            
            logger.info(f"Early signals integration processed {result['processed']} tokens: "
                        f"{result['early_signals']} early signals, "
                        f"{result['normal_tokens']} normal tokens")
                        
            return result
            
        except Exception as e:
            logger.error(f"Error processing discovered tokens: {e}")
            return {"error": str(e), "processed": 0, "early_signals": 0, "normal_tokens": 0}

def inject_into_pipeline():
    """Inject the early signals integration into the main pipeline."""
    try:
        # Path to your main pipeline module (modify this to match your actual file)
        pipeline_module_path = "ultimate_pipeline.py"
        
        # Check if the file exists
        if not os.path.exists(pipeline_module_path):
            logger.error(f"Pipeline module not found at {pipeline_module_path}")
            print(f"Error: Pipeline module not found at {pipeline_module_path}")
            print("Please provide the correct path to your main pipeline file")
            return False
            
        # Read the file
        with open(pipeline_module_path, 'r') as f:
            content = f.read()
            
        # Check if already integrated
        if "early_signals_integration" in content:
            logger.info("Early signals integration already injected into main pipeline")
            print("Early signals integration is already connected to the main pipeline")
            return True
            
        # Find a good injection point
        # This is a basic approach - you might need to adjust this based on your actual file structure
        
        # Look for token discovery or processing functions
        injection_points = [
            "async def discover_tokens",
            "async def process_tokens",
            "async def run_discovery",
            "def run_pipeline_cycle",
            "def process_discovered_tokens",
            "class TokenDiscovery"
        ]
        
        injection_found = False
        injected_content = content
        
        for point in injection_points:
            if point in content:
                # Simple approach - add an import at the top and integration near this function
                import_code = "\n# Early signals integration\nfrom integrate_early_signals_pipeline import EarlySignalsIntegration\n"
                
                # Only add import if not already there
                if "from integrate_early_signals_pipeline import" not in content:
                    # Find a good place for imports
                    import_section_end = content.find("\n\n", content.find("import "))
                    if import_section_end > 0:
                        injected_content = content[:import_section_end] + import_code + content[import_section_end:]
                        
                injection_found = True
                logger.info(f"Found potential injection point at {point}")
                break
                
        if not injection_found:
            logger.warning("Could not find suitable injection point automatically")
            print("Could not find a suitable integration point automatically")
            print("Please manually integrate by following the steps in the integration guide")
            print("See integrate_early_signals_pipeline.py for the integration API")
            return False
            
        # Write integration guide with code examples
        guide_path = "EARLY_SIGNALS_INTEGRATION_GUIDE.md"
        with open(guide_path, 'w') as f:
            f.write("""# Early Signals Integration Guide

## Overview
This guide explains how to integrate the early-stage token signals system with your main pipeline.

## Integration Steps

### 1. Import the early signals integration

```python
# At the top of your pipeline file
from integrate_early_signals_pipeline import EarlySignalsIntegration
```

### 2. Initialize the integration

```python
# Inside your pipeline initialization
self.early_signals = EarlySignalsIntegration()
```

### 3. Call the early signals processing after discovering tokens

```python
# After discovering tokens but before applying standard filters
# This assumes tokens is your list of discovered tokens
early_signal_results = await self.early_signals.process_discovered_tokens(tokens)

# Log the results if desired
logger.info(f"Early signals: {early_signal_results['early_signals']} signals generated")
```

### 4. Continue with your normal pipeline

The early signals integration automatically:
- Tracks all tokens to prevent duplicate processing
- Routes early-stage tokens (market cap $40K-$1M) to the early signals path
- Routes normal tokens (market cap $1M+) to your standard pipeline

## Testing
Run `python integrate_early_signals_pipeline.py` to test the integration.

## Configuration
Early-stage token thresholds can be adjusted in `early_token_signals.py`.
""")
            
        logger.info(f"Created integration guide at {guide_path}")
        print(f"Created integration guide at {guide_path}")
        print("Please follow the guide to integrate the early signals system")
            
        return True
        
    except Exception as e:
        logger.error(f"Error injecting into pipeline: {e}")
        print(f"Error: {e}")
        return False

async def test_integration():
    """Test the integration with the main pipeline."""
    try:
        # Create integration
        integration = MainPipelineIntegration()
        
        # Sample tokens for testing
        tokens = [
            {
                "symbol": "TIME", 
                "name": "What if you could buy Time?", 
                "address": "XVKWh9d3CtfkmGWe22sNdj9pE7sexZ6xiR9uqt1pump",
                "market_cap": 103116.0,
                "_parsed_volume_5m": 2138.57,
                "age_hours": 23.0
            },
            {
                "symbol": "IMT", 
                "name": "INTERNET MONEY THINGYS", 
                "address": "3EMheh5MPVWpAGDdXnGBgs6uaukKL29zv65uuXxspump",
                "market_cap": 185164.0,
                "_parsed_volume_5m": 304.5,
                "age_hours": 24.5
            }
        ]
        
        # Process tokens
        result = await integration.process_discovered_tokens(tokens)
        
        print("Integration test results:")
        print(f"  Processed: {result.get('processed', 0)} tokens")
        print(f"  Early stage signals: {result.get('early_signals', 0)}")
        print(f"  Normal tokens: {result.get('normal_tokens', 0)}")
        print(f"  Total processed tokens: {result.get('total_processed', 0)}")
        
        return result
        
    except Exception as e:
        logger.error(f"Error testing integration: {e}")
        print(f"Error testing integration: {e}")
        return {"error": str(e)}

def main():
    """Main entry point."""
    try:
        # Check if we need to run a test
        if len(sys.argv) > 1 and sys.argv[1] == "test":
            # Run the integration test
            print("Running integration test...")
            asyncio.run(test_integration())
            return
            
        # Inject into main pipeline
        inject_into_pipeline()
        
    except Exception as e:
        logger.error(f"Error in main: {e}")
        print(f"Error: {e}")
        
if __name__ == "__main__":
    main()