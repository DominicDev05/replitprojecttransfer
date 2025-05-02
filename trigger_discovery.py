#!/usr/bin/env python3
"""
Trigger Discovery Run

This script creates a flag file to trigger a manual discovery run.
It's useful for unblocking the pipeline when it gets stuck.
"""

import os
import time
import logging
import datetime
import argparse

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def main():
    """Create a trigger file and force the pipeline to run"""
    parser = argparse.ArgumentParser(description='Trigger a manual discovery run')
    parser.add_argument('--reset-state', action='store_true', 
                       help='Reset the pipeline state file (use with caution)')
    args = parser.parse_args()
    
    # Create trigger file
    trigger_file = "trigger_discovery.flag"
    
    # Create trigger file (or update timestamp if exists)
    with open(trigger_file, "w") as f:
        f.write(f"Triggered at {datetime.datetime.now().isoformat()}")
    
    logger.info(f"Created trigger file: {trigger_file}")
    
    # Optionally reset the pipeline state
    if args.reset_state:
        pipeline_status_file = "pipeline_status.json"
        
        if os.path.exists(pipeline_status_file):
            # Backup the file first
            backup_file = f"{pipeline_status_file}.bak"
            try:
                import shutil
                shutil.copy2(pipeline_status_file, backup_file)
                logger.info(f"Backed up pipeline state to {backup_file}")
                
                # Reset the file
                with open(pipeline_status_file, "w") as f:
                    import json
                    current_time = int(time.time())
                    state_data = {
                        "last_discovery_time": 0,  # Set to 0 to force immediate discovery
                        "last_api_check_time": current_time,
                        "discovery_count": 0,
                        "successful_discoveries": 0,
                        "last_updated": current_time
                    }
                    json.dump(state_data, f, indent=2)
                
                logger.info(f"Reset pipeline state: {pipeline_status_file}")
            except Exception as e:
                logger.error(f"Error resetting pipeline state: {e}")
        else:
            logger.warning(f"Pipeline state file not found: {pipeline_status_file}")
    
    logger.info("Manual discovery trigger completed. The pipeline should run shortly.")

if __name__ == "__main__":
    main()