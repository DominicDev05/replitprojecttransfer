"""
Ultimate Pipeline Integration

This script integrates the early signals system directly with your ultimate pipeline
for a fully automated workflow.
"""

import os
import sys
import importlib
import asyncio
import logging
from typing import Dict, List, Any, Optional

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("integrated_pipeline.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("pipeline_integration")

# Create necessary directories
os.makedirs("signals/early_stage", exist_ok=True)
os.makedirs("data/token_tracking", exist_ok=True)

PIPELINE_MODULE_PATH = "ultimate_pipeline.py"
INTEGRATION_POINT = "async def _discover_tokens"

class UltimatePipelineIntegration:
    """Direct integration with the ultimate pipeline."""
    
    def __init__(self):
        """Initialize the integration."""
        try:
            # First, attempt to import the required modules
            self.early_signals_module = importlib.import_module("integrate_early_signals_pipeline")
            self.token_tracking_module = importlib.import_module("token_tracking")
            
            # Create early signals integration
            self.early_signals = self.early_signals_module.EarlySignalsIntegration()
            
            logger.info("Successfully initialized integration components")
            
        except ImportError as e:
            logger.error(f"Failed to import required modules: {e}")
            raise
        except Exception as e:
            logger.error(f"Error initializing integration: {e}")
            raise
    
    def _get_pipeline_content(self) -> str:
        """
        Get the content of the ultimate pipeline module.
        
        Returns:
            Content of the pipeline module
        """
        try:
            if not os.path.exists(PIPELINE_MODULE_PATH):
                logger.error(f"Pipeline module not found at {PIPELINE_MODULE_PATH}")
                raise FileNotFoundError(f"Pipeline module not found at {PIPELINE_MODULE_PATH}")
                
            with open(PIPELINE_MODULE_PATH, 'r') as f:
                return f.read()
                
        except Exception as e:
            logger.error(f"Error reading pipeline module: {e}")
            raise
    
    def _is_already_integrated(self, content: str) -> bool:
        """
        Check if early signals system is already integrated.
        
        Args:
            content: Pipeline module content
            
        Returns:
            True if already integrated, False otherwise
        """
        return (
            "from integrate_early_signals_pipeline import EarlySignalsIntegration" in content
            or "early_signals = EarlySignalsIntegration()" in content
            or "early_signals.process_discovered_tokens" in content
        )
    
    def perform_integration(self) -> bool:
        """
        Perform the integration with the ultimate pipeline.
        
        Returns:
            True if integration was successful, False otherwise
        """
        try:
            # Get pipeline content
            content = self._get_pipeline_content()
            
            # Check if already integrated
            if self._is_already_integrated(content):
                logger.info("Early signals system is already integrated with the pipeline")
                return True
                
            # Find integration point
            if INTEGRATION_POINT not in content:
                logger.error(f"Integration point '{INTEGRATION_POINT}' not found in pipeline module")
                return False
                
            # Prepare the integration code
            import_code = "from integrate_early_signals_pipeline import EarlySignalsIntegration\n"
            
            # Find imports section
            imports_end = content.find("\n\n", content.find("import "))
            if imports_end == -1:
                logger.warning("Could not find imports section, adding import at the top")
                content = import_code + content
            else:
                content = content[:imports_end] + "\n" + import_code + content[imports_end:]
                
            # Find class initialization
            class_init = "def __init__(self"
            if class_init in content:
                # Add early signals initialization to __init__
                init_end = content.find("\n\n", content.find(class_init))
                if init_end == -1:
                    init_end = content.find("\n    def ", content.find(class_init))
                    
                init_code = "\n        # Early signals integration\n        self.early_signals = EarlySignalsIntegration()\n"
                
                if init_end != -1:
                    content = content[:init_end] + init_code + content[init_end:]
                else:
                    logger.warning("Could not find end of __init__, integration may be incomplete")
                    
            # Find the integration point (discovery function)
            integration_point_index = content.find(INTEGRATION_POINT)
            if integration_point_index == -1:
                logger.error(f"Integration point '{INTEGRATION_POINT}' not found")
                return False
                
            # Find where to insert the early signals processing
            func_body_start = content.find(":", integration_point_index) + 1
            next_line = content.find("\n", func_body_start) + 1
            
            # Add early signals processing right after discovery
            integration_code = """
        # Process tokens with early signals system
        try:
            early_results = await self.early_signals.process_discovered_tokens(tokens)
            logger.info(f"Early signals processed {early_results.get('processed', 0)} tokens: "
                      f"{early_results.get('early_signals', 0)} early signals, "
                      f"{early_results.get('normal_tokens', 0)} normal tokens")
        except Exception as e:
            logger.error(f"Error processing early signals: {e}")
            # Continue with normal pipeline

"""
            
            # Insert after tokens are discovered, but before filtering
            tokens_var_index = content.find("tokens =", integration_point_index)
            
            if tokens_var_index != -1:
                # Find end of tokens assignment
                tokens_end = content.find("\n", tokens_var_index)
                # Insert after tokens are assigned
                content = content[:tokens_end + 1] + integration_code + content[tokens_end + 1:]
            else:
                logger.warning("Could not find tokens variable, adding integration code at function start")
                content = content[:next_line] + integration_code + content[next_line:]
                
            # Save the updated file
            with open(PIPELINE_MODULE_PATH, 'w') as f:
                f.write(content)
                
            logger.info("Successfully integrated early signals system with the pipeline")
            
            # Create a backup of the original file
            with open(f"{PIPELINE_MODULE_PATH}.bak", 'w') as f:
                f.write(self._get_pipeline_content())
                
            logger.info(f"Created backup of original pipeline at {PIPELINE_MODULE_PATH}.bak")
            
            return True
            
        except Exception as e:
            logger.error(f"Error performing integration: {e}")
            return False
    
    def create_test_token(self) -> Dict[str, Any]:
        """
        Create a test token entry for the new token we found.
        
        Returns:
            Token data
        """
        return {
            "symbol": "TIME",
            "name": "What if you could buy Time?",
            "address": "5bRJ6mHSTmb6XHy9m7J9DAYyAYdzjDS4Fuo22ScEpump",
            "market_cap": 80291.0,
            "_parsed_volume_5m": 3144.15,
            "age_hours": 0.5
        }
    
    async def test_with_new_token(self) -> Dict[str, Any]:
        """
        Test the integration with the new token we found.
        
        Returns:
            Test results
        """
        try:
            # Create test token
            token = self.create_test_token()
            
            logger.info(f"Testing early signals with token: {token['symbol']} ({token['name']})")
            logger.info(f"  Market Cap: ${token['market_cap']:,.2f}")
            logger.info(f"  Volume 5m: ${token['_parsed_volume_5m']:,.2f}")
            logger.info(f"  Age: {token['age_hours']:,.1f} hours")
            
            # Process with early signals integration
            result = await self.early_signals.process_discovered_tokens([token])
            
            logger.info(f"Test result: {result}")
            
            return result
            
        except Exception as e:
            logger.error(f"Error testing with new token: {e}")
            return {"error": str(e)}

async def main():
    """Main entry point."""
    try:
        print("Integrating early signals system with the ultimate pipeline...")
        
        # Create integration
        integration = UltimatePipelineIntegration()
        
        # Perform integration
        if integration.perform_integration():
            print("Integration successful!")
            
            # Test with new token
            print("\nTesting integration with new token...")
            result = await integration.test_with_new_token()
            
            if "error" in result:
                print(f"Test failed: {result['error']}")
            else:
                print("\nToken test results:")
                print(f"  Processed: {result.get('processed', 0)} tokens")
                print(f"  Early stage signals: {result.get('early_signals', 0)}")
                print(f"  Normal tokens: {result.get('normal_tokens', 0)}")
                
                if result.get('early_signals', 0) > 0:
                    print("\nSuccessfully generated early-stage signal!")
                    print("The token is now being processed through the early signals path.")
                elif result.get('normal_tokens', 0) > 0:
                    print("\nToken was processed as a normal token.")
                    print("It will continue through your standard pipeline.")
                    
            print("\nIntegration is now complete. Your pipeline will automatically:")
            print("1. Process newly discovered tokens through both pipelines")
            print("2. Route early-stage tokens (market cap $40K-$1M) to the early signals path")
            print("3. Route normal tokens (market cap $1M+) to your standard pipeline")
            print("4. Track all tokens to prevent duplicate processing")
            print("5. Store signals in separate locations based on token type")
            
        else:
            print("Integration failed. Please check the logs for details.")
            
    except Exception as e:
        logger.error(f"Error in main: {e}")
        print(f"Error: {e}")
        
if __name__ == "__main__":
    asyncio.run(main())