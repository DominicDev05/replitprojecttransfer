"""
Update Hybrid Pipeline Script

This script updates the hybrid token pipeline to use the fixed Helius discovery implementation.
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
        logging.FileHandler("update_pipeline.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("update_pipeline")

def create_backup():
    """Create a backup of the original helius_discovery.py file"""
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
    """Replace the original file with the fixed implementation"""
    source_file = "fixed_helius_discovery_v2.py"
    target_file = "helius_discovery.py"
    
    try:
        # Copy the fixed implementation to the original filename
        shutil.copy2(source_file, target_file)
        logger.info(f"Successfully updated {target_file} with fixed implementation")
        return True
    except Exception as e:
        logger.error(f"Error updating implementation: {e}")
        return False

def main():
    """Main update function"""
    logger.info("Starting pipeline update process")
    
    # Create backup first
    backup_success = create_backup()
    if not backup_success:
        logger.warning("Backup failed, proceeding with caution")
    
    # Update the implementation
    update_success = update_helius_discovery()
    
    if update_success:
        logger.info("✅ Hybrid pipeline successfully updated with fixed Helius implementation")
        
        # Print next steps
        logger.info("\nNext steps:")
        logger.info("1. Restart the hybrid token pipeline")
        logger.info("2. Monitor the logs for any errors")
        logger.info("3. Verify tokens are being discovered properly")
    else:
        logger.error("❌ Failed to update the hybrid pipeline")

if __name__ == "__main__":
    main()