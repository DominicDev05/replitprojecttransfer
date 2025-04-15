from app import app  # noqa: F401
import logging
import os
import ml_model
import signal_generator
import message_parser
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Set SKIP_TELEGRAM to true to run in offline mode (no Telegram connections)
# This prevents verification prompts on startup
if os.environ.get('SKIP_TELEGRAM') != 'true':
    os.environ['SKIP_TELEGRAM'] = 'true'
    print("OFFLINE MODE: Set SKIP_TELEGRAM=true to prevent Telegram verification prompts")
    print("To enable Telegram, edit the .env file and set SKIP_TELEGRAM=false")

# Configure logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

def initialize_system():
    """Initialize the bot system components"""
    try:
        # Load ML models if available
        logger.info("Loading machine learning models...")
        ml_model.load_models()
        
        # Test message parser with sample data
        logger.info("Testing message parser...")
        with open('static/sample_signal.txt', 'r') as f:
            sample_signal = f.read()
            parsed = message_parser.parse_signal_message(sample_signal)
            if parsed:
                logger.info(f"Sample signal parsed successfully: {parsed['name']} ({parsed['symbol']})")
            else:
                logger.warning("Failed to parse sample signal, check message parser")
        
        # Initialize other components as needed
        logger.info("System initialization complete")
        
    except Exception as e:
        logger.error(f"Error during system initialization: {e}", exc_info=True)

if __name__ == "__main__":
    # Initialize the system
    initialize_system()
    
    # Start automated token tracking regardless of Telegram availability
    from token_tracker import start_token_tracker
    try:
        logger.info("Starting automated token tracker...")
        start_token_tracker()
        logger.info("Token tracker started successfully")
    except Exception as e:
        logger.error(f"Error starting token tracker: {e}", exc_info=True)
    
    # Note: Telegram client is no longer automatically started on boot
    # Instead, we'll use it explicitly only when needed via specific commands:
    # 1. Use auth_telegram_once.py for first-time authentication
    # 2. Use collect_solbix_signals.py to collect signals in non-interactive mode
    # 3. Use analyze_without_telethon.py for offline analysis
    logger.info("Telegram client not started automatically. Use dedicated scripts for Telegram operations.")
    logger.info("Starting in web interface mode for manual signal analysis.")
    
    # Start the Flask web server
    app.run(host='0.0.0.0', port=5000, debug=True)
