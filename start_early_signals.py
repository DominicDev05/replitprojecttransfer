"""
Start Early Signals Pipeline

This script starts the early token signals pipeline as a separate process
that runs alongside the main token discovery pipeline.
"""

import os
import json
import asyncio
import logging
import random
import time
from datetime import datetime
from typing import Dict, List, Any, Set, Optional

from early_token_signals import EarlyTokenSignalGenerator
import token_tracking

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("early_signals.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("early_signals_pipeline")

# Constants
DATA_DIR = "data/search_history"
SEARCH_HISTORY_FILE = os.path.join(DATA_DIR, "used_search_terms.json")
MAX_SEARCH_TERM_REUSE = 7  # Days before a search term can be reused

# Make sure directories exist
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs("signals/early_stage", exist_ok=True)

class SearchTermManager:
    """Manages search terms to avoid repeating the same searches too frequently."""
    
    def __init__(self):
        """Initialize the search term manager."""
        self.used_terms = self._load_used_terms()
        self.available_keywords = self._load_available_keywords()
        
    def _load_used_terms(self) -> Dict[str, float]:
        """
        Load used search terms with timestamps.
        
        Returns:
            Dictionary of used terms with timestamps
        """
        try:
            if os.path.exists(SEARCH_HISTORY_FILE):
                with open(SEARCH_HISTORY_FILE, 'r') as f:
                    return json.load(f)
            return {}
        except Exception as e:
            logger.error(f"Error loading used search terms: {e}")
            return {}
            
    def _save_used_terms(self) -> None:
        """Save used search terms to file."""
        try:
            with open(SEARCH_HISTORY_FILE, 'w') as f:
                json.dump(self.used_terms, f, indent=2)
        except Exception as e:
            logger.error(f"Error saving used search terms: {e}")
            
    def _load_available_keywords(self) -> List[str]:
        """
        Load available keywords for searches.
        
        Returns:
            List of keywords
        """
        try:
            # Load from keywords files
            keywords = []
            
            # Standard keywords first
            keywords.extend(["new", "memecoin", "launch", "token", "trending", 
                           "viral", "moon", "pump", "defi", "gem", "early",
                           "airdrop", "presale", "stealth", "fair", "community",
                           "degen", "low cap", "mega", "moon shot", "jupiter"])
            
            # Try to load from active keywords file
            if os.path.exists("data/keywords/active_keywords.json"):
                with open("data/keywords/active_keywords.json", 'r') as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        keywords.extend(data)
                    elif isinstance(data, dict) and "keywords" in data:
                        keywords.extend(data["keywords"])
                        
            return list(set(keywords))  # Remove duplicates
            
        except Exception as e:
            logger.error(f"Error loading available keywords: {e}")
            # Return basic keywords if error
            return ["new", "memecoin", "launch", "token", "trending", "viral"]
            
    def mark_term_used(self, term: str) -> None:
        """
        Mark search term as used.
        
        Args:
            term: Search term to mark
        """
        self.used_terms[term] = time.time()
        self._save_used_terms()
        
    def is_term_usable(self, term: str) -> bool:
        """
        Check if search term is usable (not used recently).
        
        Args:
            term: Search term to check
            
        Returns:
            True if term is usable, False otherwise
        """
        if term not in self.used_terms:
            return True
            
        # Check if term was used more than MAX_SEARCH_TERM_REUSE days ago
        term_timestamp = self.used_terms[term]
        current_time = time.time()
        time_diff_days = (current_time - term_timestamp) / (60 * 60 * 24)
        
        return time_diff_days > MAX_SEARCH_TERM_REUSE
        
    def get_search_terms(self, count: int = 10) -> List[str]:
        """
        Get a list of usable search terms.
        
        Args:
            count: Number of search terms to generate
            
        Returns:
            List of search terms
        """
        # Base terms that we always want to include
        base_terms = ["solana new token", "solana trending", "solana launch"]
        
        # Filter base terms for ones that are usable
        usable_base_terms = [term for term in base_terms if self.is_term_usable(term)]
        
        # Mark base terms as used
        for term in usable_base_terms:
            self.mark_term_used(term)
            
        # Generate additional combined terms
        additional_terms = []
        keywords = self.available_keywords.copy()
        random.shuffle(keywords)
        
        # First try keyword combinations
        if len(keywords) >= 2:
            for i in range(min(25, len(keywords))):
                for j in range(i+1, min(25, len(keywords))):
                    term = f"solana {keywords[i]} {keywords[j]}"
                    if self.is_term_usable(term):
                        additional_terms.append(term)
                        self.mark_term_used(term)
                        if len(additional_terms) >= count - len(usable_base_terms):
                            break
                if len(additional_terms) >= count - len(usable_base_terms):
                    break
                    
        # If we need more terms, use single keywords
        if len(additional_terms) < count - len(usable_base_terms):
            for keyword in keywords:
                term = f"solana {keyword}"
                if self.is_term_usable(term):
                    additional_terms.append(term)
                    self.mark_term_used(term)
                    if len(additional_terms) >= count - len(usable_base_terms):
                        break
                        
        # Combine base and additional terms
        search_terms = usable_base_terms + additional_terms
        
        # If we don't have enough search terms, add some default ones
        if len(search_terms) < count / 2:
            current_time = int(time.time())
            search_terms.extend([
                f"solana token {current_time}",
                f"new memecoin {current_time}",
                f"trending solana {current_time}"
            ])
            
        logger.info(f"Generated {len(search_terms)} search terms")
        return search_terms[:count]  # Limit to requested count

async def fetch_token_data(search_terms: List[str]) -> List[Dict]:
    """
    Fetch token data using provided search terms.
    
    Args:
        search_terms: List of search terms
        
    Returns:
        List of token data
    """
    try:
        logger.info(f"Fetching token data using {len(search_terms)} search terms")
        
        # In a real integration, this would use your existing discovery tools
        # to fetch tokens using these search terms. For now, we'll use sample data.
        
        # Sample token data for testing
        tokens = [
            {
                "symbol": "TIME", 
                "name": "What if you could buy Time?", 
                "address": "XVKWh9d3CtfkmGWe22sNdj9pE7sexZ6xiR9uqt1pump",
                "market_cap": 103116.0,
                "_parsed_volume_5m": 2138.57,
                "age_hours": 23.0
            },
            {
                "symbol": "IMT", 
                "name": "INTERNET MONEY THINGYS", 
                "address": "3EMheh5MPVWpAGDdXnGBgs6uaukKL29zv65uuXxspump",
                "market_cap": 185164.0,
                "_parsed_volume_5m": 304.5,
                "age_hours": 24.5
            },
            {
                "symbol": "WOOLLY", 
                "name": "New X Crypto Account", 
                "address": "47CsNM9ySEK4RMZDQij5vDJ7hnHR9D8M25q7yfPppump",
                "market_cap": 1581242.0,
                "_parsed_volume_5m": 20083.27,
                "age_hours": 60.5
            }
        ]
        
        # For a real integration, you would do something like:
        # tokens = await your_discovery_module.search_tokens(search_terms)
        
        if not tokens:
            logger.warning("No tokens found")
            
        return tokens
        
    except Exception as e:
        logger.error(f"Error fetching token data: {e}")
        return []
        
async def fetch_social_data(tokens: List[Dict]) -> Dict[str, Dict]:
    """
    Fetch social data for tokens.
    
    Args:
        tokens: List of tokens
        
    Returns:
        Dictionary of social data by token address
    """
    try:
        addresses = [token.get("address") for token in tokens if token.get("address")]
        
        logger.info(f"Fetching social data for {len(addresses)} tokens")
        
        # In a real integration, this would call your social verification
        # module to fetch social data for each token. For now, use sample data.
        
        # Sample social data for testing
        social_data = {
            "XVKWh9d3CtfkmGWe22sNdj9pE7sexZ6xiR9uqt1pump": {
                "mention_count": 3,
                "unique_accounts": 2,
                "engagement_rate": 0.5
            },
            "3EMheh5MPVWpAGDdXnGBgs6uaukKL29zv65uuXxspump": {
                "mention_count": 1,
                "unique_accounts": 1,
                "engagement_rate": 0.2
            }
        }
        
        # For a real integration, you would do something like:
        # social_data = await your_social_module.fetch_social_data(addresses)
        
        return social_data
        
    except Exception as e:
        logger.error(f"Error fetching social data: {e}")
        return {}
        
async def run_early_signals_cycle():
    """Run one cycle of the early signals pipeline."""
    try:
        logger.info("Starting early signals pipeline cycle")
        
        # Generate search terms
        search_manager = SearchTermManager()
        search_terms = search_manager.get_search_terms(10)
        
        # Fetch token data
        tokens = await fetch_token_data(search_terms)
        
        if not tokens:
            logger.warning("No tokens found to process")
            return
            
        # Filter for unprocessed tokens
        unprocessed_tokens = token_tracking.filter_new_tokens(tokens)
        
        if not unprocessed_tokens:
            logger.info("No new unprocessed tokens found")
            return
            
        logger.info(f"Found {len(unprocessed_tokens)} new tokens to process")
        
        # Fetch social data for tokens
        social_data = await fetch_social_data(unprocessed_tokens)
        
        # Process tokens with early signal generator
        generator = EarlyTokenSignalGenerator()
        signals = await generator.process_token_batch(unprocessed_tokens, social_data)
        
        logger.info(f"Generated {len(signals)} early-stage signals")
        
        # Log current token tracking counts
        counts = token_tracking.get_token_counts()
        logger.info(f"Current token counts: {counts}")
        
    except Exception as e:
        logger.error(f"Error in early signals cycle: {e}")
        
async def run_pipeline():
    """Run the early signals pipeline continuously."""
    try:
        logger.info("Starting early token signals pipeline")
        
        # Initial delay to allow main pipeline to initialize
        await asyncio.sleep(10)
        
        while True:
            start_time = time.time()
            
            # Run one cycle
            await run_early_signals_cycle()
            
            # Calculate runtime and sleep time
            runtime = time.time() - start_time
            sleep_time = max(60 - runtime, 10)  # Run roughly every minute, but minimum 10 seconds
            
            logger.info(f"Cycle completed in {runtime:.2f}s, sleeping for {sleep_time:.2f}s")
            await asyncio.sleep(sleep_time)
            
    except Exception as e:
        logger.error(f"Error in pipeline: {e}")
        
async def main():
    """Main entry point."""
    try:
        await run_pipeline()
    except KeyboardInterrupt:
        logger.info("Early signals pipeline stopped by user")
    except Exception as e:
        logger.error(f"Early signals pipeline error: {e}")
        
if __name__ == "__main__":
    logger.info("Initializing early token signals pipeline")
    asyncio.run(main())