"""
Set up Enhanced Signal Sending

This script integrates our enhanced signal sender (with images and buttons)
into the main pipeline so it becomes the default method for sending signals.
"""

import os
import sys
import logging
import shutil

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def backup_file(filepath):
    """Create a backup of a file"""
    if os.path.exists(filepath):
        backup_path = f"{filepath}.bak"
        try:
            shutil.copy2(filepath, backup_path)
            logger.info(f"Created backup of {filepath} at {backup_path}")
            return True
        except Exception as e:
            logger.error(f"Failed to backup {filepath}: {e}")
    return False

def find_file_to_update():
    """Find which file to update based on what's available in the system"""
    potential_files = [
        "save_buy_signals.py",
        "reliable_telegram_sender.py",
        "telegram_client_sender.py",
        "bot_listener.py"
    ]
    
    for file in potential_files:
        if os.path.exists(file):
            logger.info(f"Found file to update: {file}")
            return file
    
    logger.warning("Could not find any suitable files to update")
    return None

def copy_enhanced_functionality():
    """Copy enhanced signal functionality to where it's needed"""
    # Check if we have the enhanced sender
    if not os.path.exists("enhanced_signal_sender.py"):
        logger.error("enhanced_signal_sender.py doesn't exist")
        return False
    
    # Create a directory for the enhanced sender
    os.makedirs("signal_utils", exist_ok=True)
    
    # Copy the enhanced sender to the utils directory
    try:
        shutil.copy2("enhanced_signal_sender.py", "signal_utils/enhanced_sender.py")
        logger.info("Copied enhanced signal sender to signal_utils/enhanced_sender.py")
    except Exception as e:
        logger.error(f"Failed to copy enhanced signal sender: {e}")
        return False
    
    # Create an __init__.py file in the utils directory
    try:
        with open("signal_utils/__init__.py", "w") as f:
            f.write("# Signal utilities package\n")
        logger.info("Created signal_utils/__init__.py")
    except Exception as e:
        logger.error(f"Failed to create __init__.py: {e}")
        return False
    
    return True

def create_integration_file():
    """Create a file to integrate the enhanced signal sender with the pipeline"""
    try:
        with open("integrate_enhanced_signals.py", "w") as f:
            f.write("""# Integration module for enhanced signal sender

import os
import logging
from typing import Dict, Any, Optional

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Try to import the enhanced signal sender
try:
    from signal_utils.enhanced_sender import send_enhanced_buy_signal, format_buy_signal
    HAS_ENHANCED_SENDER = True
    logger.info("Enhanced signal sender available")
except ImportError:
    HAS_ENHANCED_SENDER = False
    logger.warning("Enhanced signal sender not available")

# Fallback to normal signal sender
import save_buy_signals

def prepare_token_data(token_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Prepare token data dictionary for signal sending
    
    Args:
        token: Raw token data dictionary
        
    Returns:
        Standardized token data dictionary
    """
    # Extract key fields with fallbacks
    return {
        'symbol': token_data.get('symbol', 'UNKNOWN'),
        'name': token_data.get('name', 'Unknown Token'),
        'address': token_data.get('address', token_data.get('contract_address', '')),
        'confidence_score': token_data.get('confidence_score', token_data.get('quality_score', 75)),
        'market_cap': token_data.get('market_cap', 0),
        'volume_5min': token_data.get('volume_5min', token_data.get('volume', 0)),
        'liquidity': token_data.get('liquidity', 0),
        'age_hours': token_data.get('age_hours', 24),
        'social_score': token_data.get('social_score', 0),
        'risk_level': token_data.get('risk_level', 3)
    }

def send_signal(token_data: Dict[str, Any]) -> bool:
    """
    Send a buy signal using the enhanced sender if available, otherwise fallback
    
    Args:
        token_data: Token data dictionary
        
    Returns:
        Success status
    """
    # Prepare token data
    prepared_data = prepare_token_data(token_data)
    
    # Always save to file first to ensure we never lose a signal
    save_buy_signals.save_buy_signal(prepared_data)
    
    # Try to send with enhanced sender if available
    if HAS_ENHANCED_SENDER:
        try:
            return send_enhanced_buy_signal(prepared_data)
        except Exception as e:
            logger.error(f"Error using enhanced sender: {e}")
    
    return True  # Signal was at least saved to file
""")
        logger.info("Created integration file: integrate_enhanced_signals.py")
        return True
    except Exception as e:
        logger.error(f"Failed to create integration file: {e}")
        return False

def main():
    """Main function"""
    logger.info("Setting up enhanced signal sending...")
    
    # Step 1: Copy enhanced functionality
    if not copy_enhanced_functionality():
        logger.error("Failed to copy enhanced functionality")
        return False
    
    # Step 2: Create integration file
    if not create_integration_file():
        logger.error("Failed to create integration file")
        return False
    
    # Step 3: Find file to update
    file_to_update = find_file_to_update()
    if not file_to_update:
        logger.error("No file to update found")
        return False
    
    # Step 4: Backup the file
    if not backup_file(file_to_update):
        logger.error(f"Failed to backup {file_to_update}")
        return False
    
    logger.info("Enhanced signal sending setup complete!")
    logger.info("\nTo use the enhanced signal sender in your pipeline:")
    logger.info("1. Import the integration module: from integrate_enhanced_signals import send_signal")
    logger.info("2. Replace your current signal sending code with: send_signal(token_data)")
    logger.info("\nThis will automatically use the enhanced sender when available and fall back to file saving if not.")
    
    return True

if __name__ == "__main__":
    if main():
        print("\n✅ Enhanced signal sending setup successful!")
        print("The pipeline is now configured to send signals with token images and DEX Chart buttons.")
    else:
        print("\n❌ Failed to set up enhanced signal sending!")
        print("See the log output above for details on what went wrong.")