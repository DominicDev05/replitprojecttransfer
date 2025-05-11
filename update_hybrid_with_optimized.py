"""
Update Hybrid Pipeline with Optimized Helius Implementation

This script updates the hybrid token pipeline to use the optimized Helius discovery implementation.
"""

import os
import shutil
import datetime
import logging

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("update_optimized_pipeline.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("update_optimized_pipeline")

def create_backup():
    """Create a backup of the current helius_discovery.py file"""
    original_file = "helius_discovery.py"
    
    # Skip if file doesn't exist
    if not os.path.exists(original_file):
        logger.warning(f"Original file {original_file} not found, nothing to backup")
        return False
    
    # Create backup with timestamp
    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_file = f"helius_discovery.py.bak_{timestamp}"
    
    try:
        shutil.copy2(original_file, backup_file)
        logger.info(f"Created backup at {backup_file}")
        return True
    except Exception as e:
        logger.error(f"Error creating backup: {e}")
        return False

def update_helius_discovery():
    """Replace the current implementation with the optimized one"""
    source_file = "optimized_helius_discovery.py"
    target_file = "helius_discovery.py"
    
    try:
        # Copy the optimized implementation to the original filename
        shutil.copy2(source_file, target_file)
        logger.info(f"Successfully updated {target_file} with optimized implementation")
        return True
    except Exception as e:
        logger.error(f"Error updating implementation: {e}")
        return False

def update_hybrid_pipeline():
    """Add the OptimizedHeliusDiscovery reference to hybrid_token_pipeline.py if needed"""
    target_file = "hybrid_token_pipeline.py"
    
    if not os.path.exists(target_file):
        logger.error(f"Hybrid pipeline file {target_file} not found")
        return False
    
    try:
        # Read the current file
        with open(target_file, 'r') as f:
            content = f.read()
        
        # Check if we need to update the import
        if "from helius_discovery import HeliusDiscovery" in content:
            # Update the import to use OptimizedHeliusDiscovery
            updated_content = content.replace(
                "from helius_discovery import HeliusDiscovery",
                "from helius_discovery import OptimizedHeliusDiscovery as HeliusDiscovery"
            )
            
            # Write the updated content
            with open(target_file, 'w') as f:
                f.write(updated_content)
            
            logger.info(f"Updated import in {target_file}")
        else:
            logger.info(f"No import update needed in {target_file}")
        
        return True
    except Exception as e:
        logger.error(f"Error updating hybrid pipeline: {e}")
        return False

def check_integration_file():
    """Create an integration verification script"""
    check_file = "verify_optimized_integration.py"
    
    try:
        with open(check_file, 'w') as f:
            f.write('''"""
Verify Optimized Helius Integration

This script verifies that the hybrid token pipeline is correctly using the optimized Helius discovery.
"""

import inspect
import logging
from hybrid_token_pipeline import HybridPipeline

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

def verify_integration():
    """Verify that the hybrid pipeline is using the optimized Helius discovery"""
    pipeline = HybridPipeline()
    
    # Get the helius_discovery instance
    helius_discovery = pipeline.helius_discovery
    
    # Check its class name
    class_name = helius_discovery.__class__.__name__
    
    logger.info(f"Helius discovery class: {class_name}")
    
    # Check if it has the optimized methods
    has_adaptive_sleep = hasattr(helius_discovery, '_adaptive_sleep')
    has_discovery_stats = hasattr(helius_discovery, 'discovery_stats')
    
    logger.info(f"Has adaptive sleep: {has_adaptive_sleep}")
    logger.info(f"Has discovery stats: {has_discovery_stats}")
    
    # Verify source code
    source = inspect.getsource(helius_discovery.__class__)
    is_optimized = "Optimized" in source and "memecoin_probability" in source
    
    logger.info(f"Contains optimization markers: {is_optimized}")
    
    # Overall assessment
    if class_name == "OptimizedHeliusDiscovery" and has_adaptive_sleep and has_discovery_stats and is_optimized:
        logger.info("✅ SUCCESS: Hybrid pipeline is using the optimized Helius discovery")
        return True
    else:
        logger.warning("⚠️ WARNING: Hybrid pipeline may not be using the fully optimized Helius discovery")
        return False

if __name__ == "__main__":
    verify_integration()
''')
        logger.info(f"Created verification script {check_file}")
        return True
    except Exception as e:
        logger.error(f"Error creating verification script: {e}")
        return False

def main():
    """Main update function"""
    logger.info("Starting optimized pipeline update process")
    
    # Create backup first
    backup_success = create_backup()
    if not backup_success:
        logger.warning("Backup failed, proceeding with caution")
    
    # Update the Helius discovery implementation
    helius_update_success = update_helius_discovery()
    
    # Update the hybrid pipeline if needed
    pipeline_update_success = update_hybrid_pipeline()
    
    # Create verification script
    check_success = check_integration_file()
    
    if helius_update_success and pipeline_update_success and check_success:
        logger.info("✅ Hybrid pipeline successfully updated with optimized Helius implementation")
        
        # Print next steps
        logger.info("\nNext steps:")
        logger.info("1. Run 'python verify_optimized_integration.py' to confirm the integration")
        logger.info("2. Restart the hybrid token pipeline")
        logger.info("3. Monitor the logs for improved performance")
        logger.info("4. Verify tokens are being discovered properly and at a higher rate")
    else:
        logger.error("❌ Failed to update the hybrid pipeline completely")

if __name__ == "__main__":
    main()