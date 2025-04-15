import logging
import aiohttp
from config import BIRDEYE_API_KEY, BIRDEYE_TRACKING_API_KEY, MIN_MARKET_CAP, MINT_AUTHORITY_REVOKED, FREEZE_AUTHORITY_REVOKED, BONDING_CURVE_PERCENT

logger = logging.getLogger(__name__)

async def check_token_safety(token_address):
    """
    Check token safety using BirdEye API
    
    Parameters:
    - token_address: The Solana token address to check
    
    Returns:
    - dict: A dictionary containing safety check results
    """
    try:
        url = f"https://public-api.birdeye.so/public/token_metadata?address={token_address}"
        headers = {
            "X-API-KEY": BIRDEYE_API_KEY,
            "Content-Type": "application/json"
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers) as response:
                if response.status != 200:
                    logger.error(f"BirdEye API error: {response.status} - {await response.text()}")
                    return {"is_safe": False, "reason": "API Error"}
                
                data = await response.json()
                
                # Extract relevant metadata
                metadata = data.get('data', {})
                market_cap = metadata.get('marketCap', 0)
                mint_authority = metadata.get('mintAuthority')
                freeze_authority = metadata.get('freezeAuthority')
                bonding_curve = metadata.get('bondingCurve', 0)
                is_mint_authority_revoked = (mint_authority == "Revoked" or mint_authority is None)
                is_freeze_authority_revoked = (freeze_authority == "Revoked" or freeze_authority is None)
                
                # Perform safety checks
                if market_cap < MIN_MARKET_CAP:
                    return {"is_safe": False, "reason": f"Market cap too low: ${market_cap}"}
                
                if MINT_AUTHORITY_REVOKED and not is_mint_authority_revoked:
                    return {"is_safe": False, "reason": "Mint authority not revoked"}
                
                if FREEZE_AUTHORITY_REVOKED and not is_freeze_authority_revoked:
                    return {"is_safe": False, "reason": "Freeze authority not revoked"}
                
                if bonding_curve < BONDING_CURVE_PERCENT:
                    return {"is_safe": False, "reason": f"Bonding curve not 100%: {bonding_curve}%"}
                
                # Check for burned liquidity (if data available)
                liquidity_burned = metadata.get('liquidityBurned', False)
                
                # Check if DexScreener is paid
                dex_screener_paid = metadata.get('dexScreenerPaid', False)
                
                return {
                    "is_safe": True,
                    "market_cap": market_cap,
                    "mint_authority_revoked": is_mint_authority_revoked,
                    "freeze_authority_revoked": is_freeze_authority_revoked,
                    "bonding_curve": bonding_curve,
                    "liquidity_burned": liquidity_burned,
                    "dex_screener_paid": dex_screener_paid
                }
                
    except Exception as e:
        logger.error(f"Error checking token safety: {e}", exc_info=True)
        return {"is_safe": False, "reason": f"Error: {str(e)}"}

async def get_token_price_data(token_address):
    """
    Get token price data using BirdEye Tracking API
    
    Parameters:
    - token_address: The Solana token address to check
    
    Returns:
    - dict: A dictionary containing price data
    """
    try:
        url = f"https://public-api.birdeye.so/public/price?address={token_address}"
        headers = {
            "X-API-KEY": BIRDEYE_TRACKING_API_KEY,
            "Content-Type": "application/json"
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers) as response:
                if response.status != 200:
                    logger.error(f"BirdEye Tracking API error: {response.status} - {await response.text()}")
                    return None
                
                data = await response.json()
                return data.get('data', {})
                
    except Exception as e:
        logger.error(f"Error getting token price data: {e}", exc_info=True)
        return None

async def get_token_volume_data(token_address):
    """
    Get token volume data using BirdEye Tracking API
    
    Parameters:
    - token_address: The Solana token address to check
    
    Returns:
    - dict: A dictionary containing volume data
    """
    try:
        url = f"https://public-api.birdeye.so/public/token_volume?address={token_address}"
        headers = {
            "X-API-KEY": BIRDEYE_TRACKING_API_KEY,
            "Content-Type": "application/json"
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers=headers) as response:
                if response.status != 200:
                    logger.error(f"BirdEye Tracking API error: {response.status} - {await response.text()}")
                    return None
                
                data = await response.json()
                return data.get('data', {})
                
    except Exception as e:
        logger.error(f"Error getting token volume data: {e}", exc_info=True)
        return None
