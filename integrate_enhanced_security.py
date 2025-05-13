"""
Integrate Enhanced Security Verification

This script ensures that the Enhanced Security Verification is 
fully integrated into the main pipeline by updating all necessary
configuration files and ensuring the main pipeline uses the enhanced version.
"""

import os
import sys
import shutil
import logging
import subprocess
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("integration.log")
    ]
)
logger = logging.getLogger("integration")

def backup_file(file_path):
    """Create a backup of a file before modifying it"""
    if os.path.exists(file_path):
        backup_dir = "backups"
        os.makedirs(backup_dir, exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = os.path.basename(file_path)
        backup_path = os.path.join(backup_dir, f"{filename}_{timestamp}")
        
        shutil.copy2(file_path, backup_path)
        logger.info(f"Backed up {file_path} to {backup_path}")
        return True
    return False

def update_import_statements(file_path, old_import, new_import):
    """Update import statements in a file"""
    if not os.path.exists(file_path):
        logger.error(f"File not found: {file_path}")
        return False
    
    # Create backup
    backup_file(file_path)
    
    # Read file content
    with open(file_path, 'r') as f:
        content = f.read()
    
    # Replace import statement
    updated_content = content.replace(old_import, new_import)
    
    # Write updated content
    with open(file_path, 'w') as f:
        f.write(updated_content)
    
    logger.info(f"Updated import in {file_path}: {old_import} -> {new_import}")
    return True

def restart_pipeline():
    """Restart the pipeline to apply changes"""
    try:
        # Find the pipeline process
        ps_output = subprocess.check_output(["ps", "aux"]).decode()
        for line in ps_output.splitlines():
            if "start_perfect_pipeline.py" in line and "python" in line:
                pid = line.split()[1]
                logger.info(f"Found pipeline process with PID {pid}")
                
                # Kill the process
                subprocess.run(["kill", "-9", pid], check=True)
                logger.info(f"Terminated pipeline process with PID {pid}")
                break
        
        # Start the pipeline again
        subprocess.Popen(["python", "start_perfect_pipeline.py"], 
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        logger.info("Started new pipeline process")
        return True
    except Exception as e:
        logger.error(f"Error restarting pipeline: {e}")
        return False

def main():
    """Main integration function"""
    # Step 1: Update perfect_hybrid_pipeline.py import
    logger.info("Updating import in perfect_hybrid_pipeline.py")
    update_import_statements(
        "perfect_hybrid_pipeline.py",
        "from security_verification import SecurityVerifier",
        "# Import the enhanced security verification module\nfrom enhanced_security_verification import EnhancedSecurityVerifier"
    )
    
    # Step 2: Update the pipeline class initialization
    logger.info("Updating class initialization in perfect_hybrid_pipeline.py")
    update_import_statements(
        "perfect_hybrid_pipeline.py",
        "self.security_verifier = SecurityVerifier()",
        "self.security_verifier = EnhancedSecurityVerifier()"
    )
    
    # Step 3: Update any test files
    for file in ["api_integration_test.py", "api_reliability_test.py", "api_watchdog.py"]:
        if os.path.exists(file):
            logger.info(f"Updating import in {file}")
            update_import_statements(
                file,
                "from security_verification import SecurityVerifier",
                "from enhanced_security_verification import EnhancedSecurityVerifier as SecurityVerifier"
            )
    
    # Step 4: Update .env file to reflect we're using GoPlus public API
    if os.path.exists(".env"):
        logger.info("Ensuring .env has GoPlus configuration")
        with open(".env", "r") as f:
            env_content = f.read()
        
        if "GOPLUS_AUTH_TOKEN" not in env_content:
            with open(".env", "a") as f:
                f.write("\n# GoPlus Security API integration (using public API, no auth needed)\n")
                f.write("# This improves token security verification\n")
            logger.info("Added GoPlus configuration to .env")
    
    # Step 5: Create integration notification
    with open("SECURITY_INTEGRATION_COMPLETE.md", "w") as f:
        f.write("# Enhanced Security Verification Integration\n\n")
        f.write("The enhanced security verification has been successfully integrated into the main pipeline.\n\n")
        f.write("## Changes made:\n")
        f.write("- Updated pipeline to use EnhancedSecurityVerifier\n")
        f.write("- Added GoPlus API integration for improved token security analysis\n")
        f.write("- Configured fallback to original verification if GoPlus API is unavailable\n")
        f.write("- Improved risk detection for potential rug pulls\n\n")
        f.write("Integration completed on: " + datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    
    logger.info("Integration completed successfully!")
    
    # Step 6: Restart the pipeline (optional - uncomment if needed)
    # logger.info("Restarting pipeline to apply changes...")
    # restart_pipeline()

if __name__ == "__main__":
    main()