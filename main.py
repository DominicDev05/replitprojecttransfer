from app import app  # noqa: F401
import logging
import os
from telegram_client import start_telegram_client

# Configure logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

if __name__ == "__main__":
    # Start the Telegram client in a separate thread
    start_telegram_client()
    
    # Start the Flask web server
    app.run(host='0.0.0.0', port=5000, debug=True)
