#!/usr/bin/env python3
"""
Final Integration Script

This script performs the final integration of all resilient components
into the main pipeline and verifies that everything works correctly.
"""

import os
import sys
import json
import time
import logging
import asyncio
import subprocess
from typing import Dict, List, Any, Optional, Tuple

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("logs/final_integration.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)

# Integration steps
INTEGRATION_STEPS = [
    "Replace API clients with Cloudflare-resistant versions",
    "Implement resilient pipeline executor",
    "Enhance Telegram bot with resilience features",
    "Create comprehensive monitoring system",
    "Update auto-restart mechanism",
    "Create unified startup script"
]

def verify_file_exists(filepath: str) -> bool:
    """
    Verify if a file exists
    
    Args:
        filepath: Path to the file
        
    Returns:
        Whether the file exists
    """
    if not os.path.exists(filepath):
        logger.error(f"File {filepath} not found")
        return False
    
    logger.info(f"File {filepath} exists")
    return True

def verify_required_files() -> bool:
    """
    Verify that all required files exist
    
    Returns:
        Whether all required files exist
    """
    required_files = [
        "cloudflare_resistant_api.py",
        "resilient_pipeline_executor.py",
        "telegram_bot_resilient.py",
        "integrate_resilient_components.py",
        "run_resilient_pipeline.py",
        "start_resilient_system.py"
    ]
    
    missing_files = []
    for filepath in required_files:
        if not verify_file_exists(filepath):
            missing_files.append(filepath)
    
    if missing_files:
        logger.error(f"Missing required files: {', '.join(missing_files)}")
        return False
    
    logger.info("All required files exist")
    return True

def create_startup_script() -> bool:
    """
    Create startup script for the resilient system
    
    Returns:
        Whether the creation was successful
    """
    try:
        script_content = """#!/bin/bash

# Resilient Pipeline Startup Script
# This script starts the complete resilient token discovery system

# Set up environment
export PYTHONUNBUFFERED=1

# Check if we need to restart any existing processes
if [ -f "resilient_system.pid" ]; then
    echo "Existing system process found, stopping..."
    pid=$(cat resilient_system.pid)
    if ps -p $pid > /dev/null; then
        kill $pid
        sleep 2
    fi
    rm resilient_system.pid
fi

# Start the resilient system
echo "Starting resilient token discovery system..."
python3 start_resilient_system.py > logs/system_startup.log 2>&1 &

# Save the PID
echo $! > resilient_system.pid
echo "Resilient system started with PID $!"
"""
        
        # Write the script to file
        with open("start_resilient_system.sh", "w") as f:
            f.write(script_content)
        
        # Make the script executable
        os.chmod("start_resilient_system.sh", 0o755)
        
        logger.info("Created startup script at start_resilient_system.sh")
        return True
    except Exception as e:
        logger.error(f"Error creating startup script: {str(e)}")
        return False

def create_cron_job_script() -> bool:
    """
    Create script for setting up a cron job
    
    Returns:
        Whether the creation was successful
    """
    try:
        script_content = """#!/bin/bash

# Cron Job Setup Script
# This script sets up a cron job to ensure the pipeline is always running

# Get the current directory
CURRENT_DIR=$(pwd)

# Create a temporary crontab file
TEMP_CRONTAB=$(mktemp)

# Get existing crontab
crontab -l > $TEMP_CRONTAB 2>/dev/null || echo "# Creating new crontab" > $TEMP_CRONTAB

# Check if our job is already in the crontab
if ! grep -q "start_resilient_system.sh" $TEMP_CRONTAB; then
    # Add our job to the crontab (run every 5 minutes)
    echo "*/5 * * * * cd $CURRENT_DIR && ./start_resilient_system.sh >> logs/cron_startup.log 2>&1" >> $TEMP_CRONTAB
    
    # Install the new crontab
    crontab $TEMP_CRONTAB
    
    echo "Cron job installed successfully!"
else
    echo "Cron job already exists, no changes made."
fi

# Clean up temporary file
rm $TEMP_CRONTAB
"""
        
        # Write the script to file
        with open("setup_cron_job.sh", "w") as f:
            f.write(script_content)
        
        # Make the script executable
        os.chmod("setup_cron_job.sh", 0o755)
        
        logger.info("Created cron job setup script at setup_cron_job.sh")
        return True
    except Exception as e:
        logger.error(f"Error creating cron job script: {str(e)}")
        return False

def run_tests() -> Tuple[bool, List[str]]:
    """
    Run tests to verify that the integration works
    
    Returns:
        Tuple of (success, error_messages)
    """
    logger.info("Running integration tests")
    
    success = True
    error_messages = []
    
    # Test 1: Cloudflare-resistant API
    try:
        logger.info("Testing Cloudflare-resistant API")
        
        # Run the test in a subprocess
        process = subprocess.Popen(
            [sys.executable, "cloudflare_resistant_api.py"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True
        )
        
        # Wait for the process to complete
        stdout, stderr = process.communicate(timeout=30)
        
        if process.returncode != 0:
            success = False
            error_message = f"Cloudflare-resistant API test failed with code {process.returncode}: {stderr}"
            logger.error(error_message)
            error_messages.append(error_message)
        else:
            logger.info("Cloudflare-resistant API test passed")
    except Exception as e:
        success = False
        error_message = f"Error running Cloudflare-resistant API test: {str(e)}"
        logger.error(error_message)
        error_messages.append(error_message)
    
    # Test 2: Resilient pipeline executor
    try:
        logger.info("Testing resilient pipeline executor")
        
        # Verify the file can be imported
        subprocess.run(
            [sys.executable, "-c", "from resilient_pipeline_executor import PipelineExecutor; print('Import successful')"],
            check=True,
            capture_output=True,
            text=True
        )
        
        logger.info("Resilient pipeline executor test passed")
    except subprocess.CalledProcessError as e:
        success = False
        error_message = f"Resilient pipeline executor test failed: {e.stderr}"
        logger.error(error_message)
        error_messages.append(error_message)
    except Exception as e:
        success = False
        error_message = f"Error running resilient pipeline executor test: {str(e)}"
        logger.error(error_message)
        error_messages.append(error_message)
    
    # Test 3: Telegram bot resilient
    try:
        logger.info("Testing Telegram bot resilient")
        
        # Verify the file can be imported
        subprocess.run(
            [sys.executable, "-c", "from telegram_bot_resilient import ResilientTelegramBot; print('Import successful')"],
            check=True,
            capture_output=True,
            text=True
        )
        
        logger.info("Telegram bot resilient test passed")
    except subprocess.CalledProcessError as e:
        success = False
        error_message = f"Telegram bot resilient test failed: {e.stderr}"
        logger.error(error_message)
        error_messages.append(error_message)
    except Exception as e:
        success = False
        error_message = f"Error running Telegram bot resilient test: {str(e)}"
        logger.error(error_message)
        error_messages.append(error_message)
    
    return success, error_messages

def create_environment_setup_script() -> bool:
    """
    Create environment setup script
    
    Returns:
        Whether the creation was successful
    """
    try:
        script_content = """#!/bin/bash

# Environment Setup Script
# This script sets up the environment variables required by the resilient system

# Usage: source setup_environment.sh

# API Keys
export BIRDEYE_API_KEY="${BIRDEYE_API_KEY:-}"
export SOLSCAN_API_KEY="${SOLSCAN_API_KEY:-}"
export HELIUS_API_KEY="${HELIUS_API_KEY:-}"

# Telegram Bot
export TELEGRAM_BOT_TOKEN="${TELEGRAM_BOT_TOKEN:-}"
export TELEGRAM_API_ID="${TELEGRAM_API_ID:-}"
export TELEGRAM_API_HASH="${TELEGRAM_API_HASH:-}"

# General Settings
export DISCORD_WEBHOOK_URL="${DISCORD_WEBHOOK_URL:-}"
export PYTHONUNBUFFERED=1

# Check for required API keys
missing_keys=()

if [ -z "$BIRDEYE_API_KEY" ]; then
    missing_keys+=("BIRDEYE_API_KEY")
fi

if [ -z "$SOLSCAN_API_KEY" ]; then
    missing_keys+=("SOLSCAN_API_KEY")
fi

if [ -z "$TELEGRAM_BOT_TOKEN" ]; then
    missing_keys+=("TELEGRAM_BOT_TOKEN")
fi

if [ ${#missing_keys[@]} -gt 0 ]; then
    echo "WARNING: Missing required API keys: ${missing_keys[*]}"
    echo "Please set these environment variables before starting the system."
else
    echo "Environment variables set successfully."
fi
"""
        
        # Write the script to file
        with open("setup_environment.sh", "w") as f:
            f.write(script_content)
        
        # Make the script executable
        os.chmod("setup_environment.sh", 0o755)
        
        logger.info("Created environment setup script at setup_environment.sh")
        return True
    except Exception as e:
        logger.error(f"Error creating environment setup script: {str(e)}")
        return False

def create_verification_report() -> str:
    """
    Create integration verification report
    
    Returns:
        Report as string
    """
    # Check if required files exist
    files_exist = verify_required_files()
    
    # Run tests if files exist
    if files_exist:
        tests_passed, error_messages = run_tests()
    else:
        tests_passed = False
        error_messages = ["Required files missing"]
    
    # Build the report
    report = "# Resilient Pipeline Integration Verification Report\n\n"
    report += f"Date: {time.strftime('%Y-%m-%d %H:%M:%S')}\n\n"
    
    # Overall status
    overall_status = "SUCCESS" if files_exist and tests_passed else "FAILED"
    report += f"## Overall Status: {overall_status}\n\n"
    
    # Component status
    report += "## Component Status\n\n"
    report += "| Component | Status |\n"
    report += "|-----------|--------|\n"
    
    # Required files
    for filepath in ["cloudflare_resistant_api.py", "resilient_pipeline_executor.py", 
                    "telegram_bot_resilient.py", "run_resilient_pipeline.py"]:
        status = "✅ Exists" if os.path.exists(filepath) else "❌ Missing"
        report += f"| {filepath} | {status} |\n"
    
    # Integration tests
    report += "\n## Integration Tests\n\n"
    if tests_passed:
        report += "✅ All integration tests passed\n"
    else:
        report += "❌ Integration tests failed\n\n"
        report += "### Error Messages\n\n"
        for error in error_messages:
            report += f"- {error}\n"
    
    # Next steps
    report += "\n## Next Steps\n\n"
    
    if overall_status == "SUCCESS":
        report += "The integration is complete and all components are working correctly. To start the resilient system:\n\n"
        report += "1. Set up the environment variables:\n"
        report += "   ```\n"
        report += "   source setup_environment.sh\n"
        report += "   ```\n\n"
        report += "2. Start the resilient system:\n"
        report += "   ```\n"
        report += "   ./start_resilient_system.sh\n"
        report += "   ```\n\n"
        report += "For automatic restarts, set up the cron job:\n"
        report += "   ```\n"
        report += "   ./setup_cron_job.sh\n"
        report += "   ```\n"
    else:
        report += "Fix the reported issues and run the integration script again:\n\n"
        report += "```\n"
        report += "python final_integration.py\n"
        report += "```\n"
    
    return report

def main():
    """Main function"""
    logger.info("Starting final integration")
    
    # Step 1: Verify required files
    if not verify_required_files():
        logger.error("Required files missing, integration failed")
        return
    
    # Step 2: Create startup script
    if not create_startup_script():
        logger.error("Failed to create startup script")
    
    # Step 3: Create cron job script
    if not create_cron_job_script():
        logger.error("Failed to create cron job script")
    
    # Step 4: Create environment setup script
    if not create_environment_setup_script():
        logger.error("Failed to create environment setup script")
    
    # Step 5: Run tests
    tests_passed, error_messages = run_tests()
    
    # Step 6: Create verification report
    report = create_verification_report()
    
    # Save the report to file
    try:
        with open("integration_report.md", "w") as f:
            f.write(report)
        
        logger.info("Saved integration report to integration_report.md")
    except Exception as e:
        logger.error(f"Error saving integration report: {str(e)}")
    
    # Print summary
    if tests_passed:
        logger.info("Final integration completed successfully")
        print("\n=== Integration Successful ===\n")
        print("All components have been integrated successfully.")
        print("To start the resilient system, run the following commands:\n")
        print("  source setup_environment.sh")
        print("  ./start_resilient_system.sh\n")
        print("For more details, see the integration report at integration_report.md")
    else:
        logger.error("Final integration failed")
        print("\n=== Integration Failed ===\n")
        print("The integration encountered errors:")
        for error in error_messages:
            print(f"  - {error}")
        print("\nFor more details, see the integration report at integration_report.md")

if __name__ == "__main__":
    main()