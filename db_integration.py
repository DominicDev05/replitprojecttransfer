"""
Database Integration Module

This module handles interactions between the token discovery system and the database.
It provides functions to save discovered tokens, update token data, and query tokens.
"""

import logging
from datetime import datetime
from typing import Dict, List, Any, Optional
from sqlalchemy.exc import SQLAlchemyError

from app import db
from models import Token, TradingSignal, DiscoveryRun

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger('db_integration')

def start_discovery_run(source: str) -> Optional[DiscoveryRun]:
    """
    Start a new discovery run record
    
    Args:
        source: The data source being used (birdeye, dexscreener, jupiter)
    
    Returns:
        The created DiscoveryRun object, or None if creation failed
    """
    try:
        discovery_run = DiscoveryRun(source=source)
        db.session.add(discovery_run)
        db.session.commit()
        logger.info(f"Started discovery run: {discovery_run.id} with source {source}")
        return discovery_run
    except SQLAlchemyError as e:
        db.session.rollback()
        logger.error(f"Error starting discovery run: {e}")
        return None

def complete_discovery_run(run_id: int, tokens_found: int, tokens_saved: int, error_message: Optional[str] = None) -> bool:
    """
    Complete a discovery run record
    
    Args:
        run_id: The ID of the DiscoveryRun to update
        tokens_found: Number of tokens found
        tokens_saved: Number of tokens saved to the database
        error_message: Optional error message if the run failed
    
    Returns:
        True if the update was successful, False otherwise
    """
    try:
        discovery_run = DiscoveryRun.query.get(run_id)
        if not discovery_run:
            logger.error(f"Discovery run with ID {run_id} not found")
            return False
        
        discovery_run.tokens_found = tokens_found
        discovery_run.tokens_saved = tokens_saved
        discovery_run.end_time = datetime.utcnow()
        
        if error_message:
            discovery_run.status = "failed"
            discovery_run.error_message = error_message
        else:
            discovery_run.status = "completed"
        
        db.session.commit()
        logger.info(f"Completed discovery run: {run_id} with {tokens_saved} tokens saved")
        return True
    except SQLAlchemyError as e:
        db.session.rollback()
        logger.error(f"Error completing discovery run: {e}")
        return False

def save_tokens(tokens: List[Dict[str, Any]], source: str) -> int:
    """
    Save discovered tokens to the database
    
    Args:
        tokens: List of token data dictionaries
        source: Source of the tokens (birdeye, dexscreener, jupiter)
    
    Returns:
        Number of tokens successfully saved
    """
    saved_count = 0
    
    for token_data in tokens:
        try:
            # Extract token address (required field)
            address = token_data.get('address')
            if not address:
                logger.warning(f"Skipping token without address: {token_data}")
                continue
            
            # Check if token already exists
            existing_token = Token.query.filter_by(address=address).first()
            if existing_token:
                # Update existing token
                logger.info(f"Updating existing token: {address}")
                update_token_data(existing_token, token_data, source)
            else:
                # Create new token
                logger.info(f"Creating new token: {address}")
                new_token = create_token_from_data(token_data, source)
                if new_token:
                    saved_count += 1
        except Exception as e:
            logger.error(f"Error saving token {token_data.get('address', 'unknown')}: {e}")
    
    logger.info(f"Saved {saved_count} new tokens from {source}")
    return saved_count

def create_token_from_data(token_data: Dict[str, Any], source: str) -> Optional[Token]:
    """
    Create a new token from discovery data
    
    Args:
        token_data: Token data dictionary
        source: Source of the token data
    
    Returns:
        Created Token object, or None if creation failed
    """
    try:
        # Extract base token data
        address = token_data.get('address')
        name = token_data.get('name')
        symbol = token_data.get('symbol')
        
        # Extract pricing data with proper field mapping
        price_usd = token_data.get('price_usd')
        if price_usd is None:
            price_usd = token_data.get('priceUsd')
        
        market_cap = token_data.get('market_cap')
        if market_cap is None:
            market_cap = token_data.get('marketCap')
            
        volume_24h = None
        if 'volume' in token_data:
            volume_data = token_data.get('volume', {})
            if isinstance(volume_data, dict):
                volume_24h = volume_data.get('24h') or volume_data.get('h24')
            else:
                volume_24h = volume_data
                
        # Extract liquidity data
        liquidity_usd = None
        if 'liquidity' in token_data:
            liquidity_data = token_data.get('liquidity', {})
            if isinstance(liquidity_data, dict):
                liquidity_usd = liquidity_data.get('usd')
            else:
                liquidity_usd = liquidity_data
                
        # Extract price change data
        price_change_24h = None
        if 'price_change' in token_data:
            price_change_data = token_data.get('price_change', {})
            if isinstance(price_change_data, dict):
                price_change_24h = price_change_data.get('24h') or price_change_data.get('h24')
            else:
                price_change_24h = price_change_data
        
        # Create metrics data JSON object
        metrics_data = {
            'price_usd': price_usd,
            'market_cap': market_cap,
            'volume_24h': volume_24h,
            'liquidity_usd': liquidity_usd,
            'price_change_24h': price_change_24h,
            'discovery_data': token_data  # Store full discovery data
        }
        
        # Parse creation timestamp
        created_at = None
        if 'created_at' in token_data:
            created_timestamp = token_data.get('created_at')
            if created_timestamp:
                if isinstance(created_timestamp, (int, float)):
                    # Convert Unix timestamp to datetime
                    created_at = datetime.fromtimestamp(created_timestamp / 1000 if created_timestamp > 1e10 else created_timestamp)
                else:
                    # Try to parse string timestamp
                    try:
                        created_at = datetime.fromisoformat(created_timestamp.replace('Z', '+00:00'))
                    except (ValueError, AttributeError):
                        pass
        
        # Create token object
        token = Token(
            address=address,
            name=name,
            symbol=symbol,
            price_usd=price_usd,
            market_cap=market_cap,
            liquidity_usd=liquidity_usd,
            volume_24h=volume_24h,
            price_change_24h=price_change_24h,
            created_at=created_at,
            discovery_time=datetime.utcnow(),
            discovery_source=f"{source}",
            metrics_data=metrics_data,
            signal_status="discovered"
        )
        
        db.session.add(token)
        db.session.commit()
        logger.info(f"Created token: {token}")
        return token
    except SQLAlchemyError as e:
        db.session.rollback()
        logger.error(f"Database error creating token: {e}")
        return None
    except Exception as e:
        logger.error(f"Error creating token: {e}")
        return None

def update_token_data(token: Token, token_data: Dict[str, Any], source: str) -> bool:
    """
    Update an existing token with new data
    
    Args:
        token: Token object to update
        token_data: New token data
        source: Source of the new data
    
    Returns:
        True if update was successful, False otherwise
    """
    try:
        # Update name and symbol if they were None
        if token.name is None and 'name' in token_data:
            token.name = token_data.get('name')
        
        if token.symbol is None and 'symbol' in token_data:
            token.symbol = token_data.get('symbol')
        
        # Update price data
        if 'price_usd' in token_data or 'priceUsd' in token_data:
            token.price_usd = token_data.get('price_usd') or token_data.get('priceUsd')
        
        # Update market cap
        if 'market_cap' in token_data or 'marketCap' in token_data:
            token.market_cap = token_data.get('market_cap') or token_data.get('marketCap')
        
        # Update volume data
        if 'volume' in token_data:
            volume_data = token_data.get('volume', {})
            if isinstance(volume_data, dict):
                token.volume_24h = volume_data.get('24h') or volume_data.get('h24')
            else:
                token.volume_24h = volume_data
        
        # Update liquidity data
        if 'liquidity' in token_data:
            liquidity_data = token_data.get('liquidity', {})
            if isinstance(liquidity_data, dict):
                token.liquidity_usd = liquidity_data.get('usd')
            else:
                token.liquidity_usd = liquidity_data
        
        # Update price change data
        if 'price_change' in token_data:
            price_change_data = token_data.get('price_change', {})
            if isinstance(price_change_data, dict):
                token.price_change_24h = price_change_data.get('24h') or price_change_data.get('h24')
            else:
                token.price_change_24h = price_change_data
        
        # Update metrics data - merge with existing data
        if token.metrics_data is None:
            token.metrics_data = {}
            
        # Add current metrics to historical data
        if 'historical_data' not in token.metrics_data:
            token.metrics_data['historical_data'] = []
            
        # Add current snapshot to historical data
        historical_entry = {
            'timestamp': datetime.utcnow().isoformat(),
            'price_usd': token.price_usd,
            'market_cap': token.market_cap,
            'volume_24h': token.volume_24h,
            'liquidity_usd': token.liquidity_usd,
            'price_change_24h': token.price_change_24h,
            'source': source
        }
        token.metrics_data['historical_data'].append(historical_entry)
        
        # Keep historical data trimmed to last 20 entries
        if len(token.metrics_data['historical_data']) > 20:
            token.metrics_data['historical_data'] = token.metrics_data['historical_data'][-20:]
        
        # Update last updated timestamp
        token.last_updated = datetime.utcnow()
        
        db.session.commit()
        logger.info(f"Updated token: {token.address}")
        return True
    except SQLAlchemyError as e:
        db.session.rollback()
        logger.error(f"Database error updating token: {e}")
        return False
    except Exception as e:
        logger.error(f"Error updating token: {e}")
        return False

def get_tokens_for_verification(limit: int = 10) -> List[Token]:
    """
    Get tokens that need security verification
    
    Args:
        limit: Maximum number of tokens to return
    
    Returns:
        List of tokens needing verification
    """
    try:
        tokens = Token.query.filter_by(
            verified=False, 
            signal_status="discovered"
        ).order_by(Token.discovery_time.desc()).limit(limit).all()
        
        return tokens
    except SQLAlchemyError as e:
        logger.error(f"Error querying tokens for verification: {e}")
        return []

def get_tokens_for_signals(limit: int = 10) -> List[Token]:
    """
    Get tokens that are ready for signal generation
    
    Args:
        limit: Maximum number of tokens to return
    
    Returns:
        List of tokens ready for signals
    """
    try:
        # Get verified tokens that don't have a buy, take_profit, or sell signal yet
        tokens = Token.query.filter_by(
            verified=True, 
            signal_status="verified"
        ).order_by(Token.discovery_time.desc()).limit(limit).all()
        
        return tokens
    except SQLAlchemyError as e:
        logger.error(f"Error querying tokens for signals: {e}")
        return []

def create_signal(token_id: int, signal_type: str, price_usd: float, 
                 market_cap: float, confidence_score: int, reason: str) -> Optional[TradingSignal]:
    """
    Create a new trading signal
    
    Args:
        token_id: Token ID
        signal_type: Signal type (buy, take_profit, sell)
        price_usd: Current price in USD
        market_cap: Current market cap
        confidence_score: Confidence score (0-100)
        reason: Reason for the signal
    
    Returns:
        Created TradingSignal object, or None if creation failed
    """
    try:
        # Get the token
        token = Token.query.get(token_id)
        if not token:
            logger.error(f"Token with ID {token_id} not found")
            return None
        
        # Create metrics data
        metrics_data = {
            'price_usd': price_usd,
            'market_cap': market_cap,
            'volume_24h': token.volume_24h,
            'liquidity_usd': token.liquidity_usd,
            'price_change_24h': token.price_change_24h,
            'timestamp': datetime.utcnow().isoformat()
        }
        
        # Create signal
        signal = TradingSignal(
            token_id=token_id,
            signal_type=signal_type,
            price_usd=price_usd,
            market_cap=market_cap,
            confidence_score=confidence_score,
            reason=reason,
            metrics_data=metrics_data,
            created_at=datetime.utcnow()
        )
        
        # Update token signal status
        token.signal_status = signal_type
        token.signal_time = datetime.utcnow()
        token.confidence_score = confidence_score
        
        db.session.add(signal)
        db.session.commit()
        
        logger.info(f"Created {signal_type} signal for token {token_id}")
        return signal
    except SQLAlchemyError as e:
        db.session.rollback()
        logger.error(f"Database error creating signal: {e}")
        return None
    except Exception as e:
        logger.error(f"Error creating signal: {e}")
        return None