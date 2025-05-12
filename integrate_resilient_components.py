#!/usr/bin/env python3
"""
Integrate Resilient Components

This script integrates all the resilient components into the main pipeline.
It updates the necessary files to use our new resilient components instead
of the original, less reliable versions.
"""

import os
import sys
import time
import shutil
import logging
import subprocess
from typing import List, Dict, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/integration.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)

def backup_file(filepath: str) -> bool:
    """
    Create a backup of a file
    
    Args:
        filepath: Path to the file to backup
        
    Returns:
        Whether the backup was successful
    """
    if not os.path.exists(filepath):
        logger.warning(f"File {filepath} not found, skipping backup")
        return False
    
    backup_dir = "backup_" + time.strftime("%Y%m%d_%H%M%S")
    os.makedirs(backup_dir, exist_ok=True)
    
    filename = os.path.basename(filepath)
    backup_path = os.path.join(backup_dir, filename)
    
    try:
        shutil.copyfile(filepath, backup_path)
        logger.info(f"Created backup of {filepath} at {backup_path}")
        return True
    except Exception as e:
        logger.error(f"Error creating backup of {filepath}: {str(e)}")
        return False

def update_imports(lines: List[str]) -> List[str]:
    """
    Update import statements in a file
    
    Args:
        lines: List of lines in the file
        
    Returns:
        Updated lines
    """
    updated_lines = []
    added_imports = []
    
    for line in lines:
        if line.startswith("from birdeye_api import"):
            # Replace with enhanced version
            updated_lines.append("from cloudflare_resistant_api import BirdEyeResistantAPI")
            added_imports.append("BirdEyeResistantAPI")
        elif line.startswith("from solscan_api import"):
            # Replace with enhanced version
            updated_lines.append("from cloudflare_resistant_api import SolScanResistantAPI")
            added_imports.append("SolScanResistantAPI")
        elif line.startswith("import api_health_monitor"):
            # Ensure we have the resilient pipeline executor
            updated_lines.append(line)
            updated_lines.append("from resilient_pipeline_executor import PipelineExecutor")
            added_imports.append("PipelineExecutor")
        else:
            updated_lines.append(line)
    
    return updated_lines

def update_pipeline_api_integration() -> bool:
    """
    Update pipeline_api_integration.py to use resilient components
    
    Returns:
        Whether the update was successful
    """
    filepath = "pipeline_api_integration.py"
    
    # Backup the file first
    if not backup_file(filepath):
        return False
    
    try:
        # Read the file
        with open(filepath, "r") as f:
            lines = f.readlines()
        
        # Update imports
        updated_lines = update_imports(lines)
        
        # Find and update API client initialization
        for i, line in enumerate(updated_lines):
            if "self.token_api = IntegratedTokenAPI()" in line:
                # Add enhanced API clients
                indent = line.split("self")[0]
                updated_lines[i] = line + indent + "# Initialize enhanced API clients\n"
                updated_lines[i] += indent + "self.birdeye_api = BirdEyeResistantAPI()\n"
                updated_lines[i] += indent + "self.solscan_api = SolScanResistantAPI()\n"
                break
        
        # Find and update close method
        close_found = False
        for i, line in enumerate(updated_lines):
            if "async def close" in line:
                close_found = True
                # Find the method body
                for j in range(i+1, len(updated_lines)):
                    if "await self.token_api.close()" in updated_lines[j]:
                        indent = updated_lines[j].split("await")[0]
                        # Add closing of enhanced API clients
                        updated_lines[j] += indent + "# Close enhanced API clients\n"
                        updated_lines[j] += indent + "if hasattr(self, 'birdeye_api'):\n"
                        updated_lines[j] += indent + "    await self.birdeye_api.close()\n"
                        updated_lines[j] += indent + "if hasattr(self, 'solscan_api'):\n"
                        updated_lines[j] += indent + "    await self.solscan_api.close()\n"
                        break
                break
        
        # If close method not found, add it
        if not close_found:
            updated_lines.append("\n")
            updated_lines.append("    async def close(self):\n")
            updated_lines.append("        \"\"\"Close API clients\"\"\"\n")
            updated_lines.append("        await self.token_api.close()\n")
            updated_lines.append("        # Close enhanced API clients\n")
            updated_lines.append("        if hasattr(self, 'birdeye_api'):\n")
            updated_lines.append("            await self.birdeye_api.close()\n")
            updated_lines.append("        if hasattr(self, 'solscan_api'):\n")
            updated_lines.append("            await self.solscan_api.close()\n")
        
        # Update get_trending_tokens method to use resilient API
        found_get_trending_tokens = False
        for i, line in enumerate(updated_lines):
            if "async def get_trending_tokens" in line:
                found_get_trending_tokens = True
                # Find the method body
                for j in range(i+1, len(updated_lines)):
                    if "trending_tokens = await self.token_api.get_trending_tokens" in updated_lines[j]:
                        indent = updated_lines[j].split("trending_tokens")[0]
                        # Add fallback to enhanced API
                        updated_lines[j] = indent + "# First try integrated API\n"
                        updated_lines[j] += indent + "trending_tokens = await self.token_api.get_trending_tokens(limit)\n"
                        updated_lines[j] += indent + "\n"
                        updated_lines[j] += indent + "# If that fails, try enhanced API\n"
                        updated_lines[j] += indent + "if not trending_tokens:\n"
                        updated_lines[j] += indent + "    logger.warning(\"Integrated API failed to get trending tokens, trying enhanced API\")\n"
                        updated_lines[j] += indent + "    try:\n"
                        updated_lines[j] += indent + "        birdeye_tokens = await self.birdeye_api.get_trending_tokens(limit)\n"
                        updated_lines[j] += indent + "        if birdeye_tokens:\n"
                        updated_lines[j] += indent + "            logger.info(f\"Got {len(birdeye_tokens)} trending tokens from enhanced API\")\n"
                        updated_lines[j] += indent + "            # Convert to standardized format\n"
                        updated_lines[j] += indent + "            trending_tokens = []\n"
                        updated_lines[j] += indent + "            for token in birdeye_tokens:\n"
                        updated_lines[j] += indent + "                trending_tokens.append({\n"
                        updated_lines[j] += indent + "                    \"token_address\": token.get(\"address\", \"\"),\n"
                        updated_lines[j] += indent + "                    \"name\": token.get(\"name\", \"Unknown\"),\n"
                        updated_lines[j] += indent + "                    \"symbol\": token.get(\"symbol\", \"Unknown\"),\n"
                        updated_lines[j] += indent + "                    \"price_usd\": token.get(\"price\", 0),\n"
                        updated_lines[j] += indent + "                    \"volume_24h_usd\": token.get(\"volume_24h\", 0),\n"
                        updated_lines[j] += indent + "                    \"liquidity_usd\": token.get(\"liquidity\", 0),\n"
                        updated_lines[j] += indent + "                    \"source\": \"birdeye_enhanced\",\n"
                        updated_lines[j] += indent + "                    \"timestamp\": time.time()\n"
                        updated_lines[j] += indent + "                })\n"
                        updated_lines[j] += indent + "    except Exception as e:\n"
                        updated_lines[j] += indent + "        logger.error(f\"Error getting trending tokens from enhanced API: {str(e)}\")\n"
                        break
                break
                
        # If get_trending_tokens method not found, it's a different file structure
        if not found_get_trending_tokens:
            logger.warning(f"get_trending_tokens method not found in {filepath}")
        
        # Write the updated file
        with open(filepath, "w") as f:
            f.writelines(updated_lines)
        
        logger.info(f"Updated {filepath} to use resilient components")
        return True
    except Exception as e:
        logger.error(f"Error updating {filepath}: {str(e)}")
        return False

def update_auto_restart_py() -> bool:
    """
    Update auto_restart.py to use resilient components
    
    Returns:
        Whether the update was successful
    """
    filepath = "auto_restart.py"
    
    # Backup the file first
    if not backup_file(filepath):
        return False
    
    try:
        # Read the file
        with open(filepath, "r") as f:
            lines = f.readlines()
        
        # Add import for resilient pipeline
        updated_lines = []
        imports_updated = False
        
        for line in lines:
            if "import" in line and not imports_updated:
                updated_lines.append(line)
                if "time" in line:
                    updated_lines.append("# Import resilient components\n")
                    updated_lines.append("from resilient_pipeline_executor import PipelineExecutor\n")
                    imports_updated = True
            else:
                updated_lines.append(line)
        
        # Find the pipeline restart function
        for i, line in enumerate(updated_lines):
            if "def restart_pipeline" in line:
                # Update function to use PipelineExecutor
                for j in range(i+1, len(updated_lines)):
                    if "subprocess.Popen" in updated_lines[j]:
                        indent = updated_lines[j].split("process")[0]
                        # Update to use PipelineExecutor for more reliability
                        updated_lines[j] = indent + "# Use more resilient method via PipelineExecutor\n"
                        updated_lines[j] += indent + "try:\n"
                        updated_lines[j] += indent + "    from run_resilient_pipeline import TokenDiscoveryPipeline\n"
                        updated_lines[j] += indent + "    pipeline = TokenDiscoveryPipeline()\n"
                        updated_lines[j] += indent + "    # Start the pipeline in a separate process for isolation\n"
                        updated_lines[j] += indent + "    process = subprocess.Popen(\n"
                        updated_lines[j] += indent + "        [sys.executable, \"run_resilient_pipeline.py\"],\n"
                        updated_lines[j] += indent + "        stdout=subprocess.PIPE,\n"
                        updated_lines[j] += indent + "        stderr=subprocess.PIPE\n"
                        updated_lines[j] += indent + "    )\n"
                        updated_lines[j] += indent + "    logger.info(f\"Pipeline restarted with resilient components (PID: {process.pid})\")\n"
                        updated_lines[j] += indent + "    return process\n"
                        updated_lines[j] += indent + "except Exception as e:\n"
                        updated_lines[j] += indent + "    logger.error(f\"Error starting resilient pipeline: {str(e)}\")\n"
                        updated_lines[j] += indent + "    # Fall back to original method\n"
                        updated_lines[j] += indent + "    original_" + updated_lines[j].strip() + "\n"
                        break
                break
        
        # Write the updated file
        with open(filepath, "w") as f:
            f.writelines(updated_lines)
        
        logger.info(f"Updated {filepath} to use resilient components")
        return True
    except Exception as e:
        logger.error(f"Error updating {filepath}: {str(e)}")
        return False

def create_service_script() -> bool:
    """
    Create a service script to run the resilient pipeline
    
    Returns:
        Whether the creation was successful
    """
    filepath = "start_resilient_pipeline.sh"
    
    try:
        # Create the script
        with open(filepath, "w") as f:
            f.write("#!/bin/bash\n\n")
            f.write("# Start Resilient Pipeline Service\n")
            f.write("# This script starts the resilient token discovery pipeline\n\n")
            f.write("# Set up environment\n")
            f.write("export PYTHONUNBUFFERED=1\n\n")
            f.write("# Start the resilient pipeline\n")
            f.write("echo \"Starting resilient token discovery pipeline...\"\n")
            f.write("python3 run_resilient_pipeline.py &\n")
            f.write("\n")
            f.write("# Save the PID\n")
            f.write("echo $! > resilient_pipeline.pid\n")
            f.write("echo \"Resilient pipeline started with PID $!\"\n")
        
        # Make the script executable
        os.chmod(filepath, 0o755)
        
        logger.info(f"Created service script at {filepath}")
        return True
    except Exception as e:
        logger.error(f"Error creating service script: {str(e)}")
        return False

def stop_all_pipelines():
    """Stop all running pipelines"""
    logger.info("Stopping all running pipelines")
    
    try:
        # Find all python processes with pipeline in the name
        result = subprocess.run(
            ["pgrep", "-f", "pipeline"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        
        if result.returncode == 0:
            # Kill the processes
            pids = result.stdout.strip().split("\n")
            for pid in pids:
                if pid:
                    logger.info(f"Killing pipeline process {pid}")
                    subprocess.run(["kill", pid])
        
        logger.info("All pipelines stopped")
    except Exception as e:
        logger.error(f"Error stopping pipelines: {str(e)}")

def start_resilient_pipeline():
    """Start the resilient pipeline"""
    logger.info("Starting resilient pipeline")
    
    try:
        # Start the pipeline
        process = subprocess.Popen(
            [sys.executable, "run_resilient_pipeline.py"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        
        # Check if process started successfully
        if process.poll() is None:
            logger.info(f"Resilient pipeline started with PID {process.pid}")
            
            # Save PID to file
            with open("resilient_pipeline.pid", "w") as f:
                f.write(str(process.pid))
            
            return process
        else:
            stdout, stderr = process.communicate()
            logger.error(f"Resilient pipeline failed to start: {stderr.decode('utf-8')}")
            return None
    except Exception as e:
        logger.error(f"Error starting resilient pipeline: {str(e)}")
        return None

def main():
    """Main function"""
    logger.info("Integrating resilient components into pipeline")
    
    # 1. Update pipeline_api_integration.py
    if not update_pipeline_api_integration():
        logger.warning("Failed to update pipeline_api_integration.py")
    
    # 2. Update auto_restart.py
    if not update_auto_restart_py():
        logger.warning("Failed to update auto_restart.py")
    
    # 3. Create service script
    if not create_service_script():
        logger.warning("Failed to create service script")
    
    # 4. Stop all running pipelines
    stop_all_pipelines()
    
    # 5. Start resilient pipeline
    pipeline_process = start_resilient_pipeline()
    
    if pipeline_process:
        logger.info("Successfully integrated resilient components and started pipeline")
    else:
        logger.error("Failed to start resilient pipeline")
    
    logger.info("Integration complete")

if __name__ == "__main__":
    main()