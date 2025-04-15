"""
Add Sample Tokens

This script adds sample tokens to the database for testing the market trend visualization
"""

import os
import logging
from datetime import datetime, timedelta
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

from app import app, db, Token

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def add_sample_tokens():
    """Add sample tokens to the database"""
    with app.app_context():
        # Check if we already have tokens
        existing_tokens = Token.query.count()
        if existing_tokens > 0:
            logger.info(f"Database already has {existing_tokens} tokens, skipping sample data creation")
            return
            
        logger.info("Adding sample tokens to database")
        
        # Add three sample tokens
        sample_tokens = [
            {
                "name": "PumpCoin",
                "symbol": "PUMP",
                "address": "PumPjEMSRW1FH8eZcMSBUJyF86NvdwWWUfPKqeStE5n",
                "market_cap": 1200000,
                "created_at": datetime.now() - timedelta(days=5),
                "is_pump_fun": True,
                "is_dex_screener_paid": True,
                "vol_5min": 50000,
                "min_target_mc": 6000000,
                "max_target_mc": 14400000,
                "confidence_score": 85.5,
                "social_score": 78.2,
                "risk_level": 2,
                "signal_date": datetime.now() - timedelta(hours=12),
                "status": "buy"
            },
            {
                "name": "MoonLambo",
                "symbol": "LAMBO",
                "address": "Lamb0JvZ6EWePFqXYYoGNvY6cUJQPrCveCu6EyCP7Uz",
                "market_cap": 750000,
                "created_at": datetime.now() - timedelta(days=3),
                "is_pump_fun": True,
                "is_dex_screener_paid": False,
                "vol_5min": 35000,
                "min_target_mc": 3750000,
                "max_target_mc": 9000000,
                "confidence_score": 72.8,
                "social_score": 65.5,
                "risk_level": 3,
                "signal_date": datetime.now() - timedelta(hours=8),
                "status": "buy"
            },
            {
                "name": "SafeRugs",
                "symbol": "SRUG",
                "address": "SRUGVVEckJXcKFz4Y5u4P7c9PAzP8cAWm5U1JzwA77e",
                "market_cap": 2500000,
                "created_at": datetime.now() - timedelta(days=8),
                "is_pump_fun": False,
                "is_dex_screener_paid": True,
                "vol_5min": 120000,
                "min_target_mc": 12500000,
                "max_target_mc": 30000000,
                "confidence_score": 91.2,
                "social_score": 82.7,
                "risk_level": 1,
                "signal_date": datetime.now() - timedelta(hours=24),
                "status": "take_profit"
            }
        ]
        
        for token_data in sample_tokens:
            token = Token(**token_data)
            db.session.add(token)
            
        db.session.commit()
        logger.info(f"Added {len(sample_tokens)} sample tokens to database")

if __name__ == "__main__":
    add_sample_tokens()