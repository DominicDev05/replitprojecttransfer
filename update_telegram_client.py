"""
Update Telegram Client

This script modifies telegram_client.py to use a persistent session
that won't require verification codes for every run.
"""

import os
import re
import logging

# Configure logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def update_telegram_client():
    """Update the telegram_client.py file to use a persistent session"""
    try:
        file_path = 'telegram_client.py'
        
        # Read the file content
        with open(file_path, 'r') as file:
            content = file.read()
        
        # Check if already updated
        if 'session_name = "memecoin_signal_bot"' in content:
            logger.info("telegram_client.py already updated to use persistent session")
            return
        
        # Replace the session name section with a persistent name
        updated_content = re.sub(
            r'session_name = f\'memecoin_signal_bot_{int\(time\.time\(\)\)}\'',
            'session_name = "memecoin_signal_bot"  # Use persistent session name',
            content
        )
        
        # Write the updated content back to the file
        with open(file_path, 'w') as file:
            file.write(updated_content)
        
        logger.info("Successfully updated telegram_client.py to use persistent session")
        
    except Exception as e:
        logger.error(f"Error updating telegram_client.py: {e}", exc_info=True)

if __name__ == "__main__":
    update_telegram_client()