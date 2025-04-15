from app import app  # noqa: F401
import logging
import os
from telegram_client import start_telegram_client
import ml_model
import signal_generator
import message_parser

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
    
    try:
        # Start the Telegram client in a separate thread if credentials are available
        if os.environ.get('TELEGRAM_API_ID') and os.environ.get('TELEGRAM_API_HASH'):
            logger.info("Starting Telegram client...")
            start_telegram_client()
        else:
            logger.warning("Telegram API credentials not available. Will use manual signal input and token tracking only.")
            logger.info("You can still use the web interface to add signals manually.")
    except Exception as e:
        logger.error(f"Error starting Telegram client: {e}", exc_info=True)
        logger.info("Continuing with automated token tracking and manual signal input only")
    
    # Start the Flask web server
    app.run(host='0.0.0.0', port=5000, debug=True)
