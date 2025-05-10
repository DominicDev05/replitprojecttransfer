"""
API Diagnostics Module

This module provides enhanced logging and diagnostics for API calls to help troubleshoot
issues with external APIs like Jupiter and DexScreener.
"""

import os
import time
import json
import logging
import traceback
from datetime import datetime
from typing import Dict, Any, Optional, Union

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# Create separate loggers for each API
jupiter_logger = logging.getLogger("jupiter_api")
dexscreener_logger = logging.getLogger("dexscreener_api")
api_logger = logging.getLogger("api_diagnostics")

# Ensure logs directory exists
os.makedirs("logs", exist_ok=True)

# Add file handlers for detailed API logs
jupiter_file_handler = logging.FileHandler("logs/jupiter_api_detailed.log")
jupiter_file_handler.setLevel(logging.DEBUG)
jupiter_logger.addHandler(jupiter_file_handler)

dexscreener_file_handler = logging.FileHandler("logs/dexscreener_api_detailed.log")
dexscreener_file_handler.setLevel(logging.DEBUG)
dexscreener_logger.addHandler(dexscreener_file_handler)

# General API log for all APIs
api_file_handler = logging.FileHandler("logs/api_diagnostics.log")
api_file_handler.setLevel(logging.INFO)
api_logger.addHandler(api_file_handler)

class ApiDiagnostics:
    """
    API diagnostics helper class to log detailed information about API calls
    """
    
    @staticmethod
    async def log_request(
        api_name: str, 
        url: str, 
        method: str = "GET", 
        headers: Optional[Any] = None,  # Accept any header type (aiohttp uses CIMultiDict)
        params: Optional[Dict[str, Any]] = None,
        data: Optional[Any] = None
    ):
        """
        Log details about an API request before it's made
        
        Args:
            api_name: Name of the API (jupiter, dexscreener, etc.)
            url: The URL being requested
            method: HTTP method (GET, POST, etc.)
            headers: Request headers (sensitive data is redacted)
            params: URL parameters
            data: Request body data
        """
        # Get the appropriate logger
        logger = jupiter_logger if api_name.lower() == "jupiter" else dexscreener_logger
        
        # Redact sensitive data in headers
        safe_headers = {}
        if headers:
            for key, value in headers.items():
                if key.lower() in ["authorization", "api-key", "apikey", "key", "secret"]:
                    safe_headers[key] = "****REDACTED****"
                else:
                    safe_headers[key] = value
        
        # Create diagnostic info
        diagnostic_info = {
            "timestamp": datetime.now().isoformat(),
            "api": api_name,
            "request": {
                "method": method,
                "url": url,
                "headers": safe_headers,
                "params": params,
                "data_summary": str(type(data))[:100] if data else None
            }
        }
        
        # Log the request
        logger.debug(f"API Request: {json.dumps(diagnostic_info)}")
    
    @staticmethod
    async def log_response(
        api_name: str,
        url: str,
        status_code: int,
        response_headers: Any,  # Accept any header type (aiohttp uses CIMultiDictProxy)
        response_body: Any,
        elapsed_time: float
    ):
        """
        Log details about an API response
        
        Args:
            api_name: Name of the API (jupiter, dexscreener, etc.)
            url: The URL that was requested
            status_code: HTTP status code
            response_headers: Response headers
            response_body: Response body (will be truncated for large responses)
            elapsed_time: Time taken for the request in seconds
        """
        # Get the appropriate logger
        logger = jupiter_logger if api_name.lower() == "jupiter" else dexscreener_logger
        
        # Create diagnostic info
        diagnostic_info = {
            "timestamp": datetime.now().isoformat(),
            "api": api_name,
            "response": {
                "url": url,
                "status_code": status_code,
                "elapsed_time_ms": elapsed_time * 1000,
                "headers": dict(response_headers),
            }
        }
        
        # For errors, include more details
        if status_code >= 400:
            # Log to the general API log as well
            api_logger.error(f"{api_name.upper()} API Error: {status_code} on {url}")
            
            try:
                # Try to include response body for error diagnosis
                if isinstance(response_body, (str, bytes)):
                    response_summary = response_body[:2000] if isinstance(response_body, str) else str(response_body)[:2000]
                    diagnostic_info["response"]["body_excerpt"] = response_summary
                elif response_body is not None:
                    # For JSON or dict responses
                    response_summary = str(response_body)[:2000]
                    diagnostic_info["response"]["body_excerpt"] = response_summary
            except Exception as e:
                diagnostic_info["response"]["body_error"] = f"Could not process response body: {str(e)}"
        
        # Log at appropriate level based on status code
        if status_code >= 500:
            logger.error(f"API Response (5xx): {json.dumps(diagnostic_info)}")
        elif status_code >= 400:
            logger.warning(f"API Response (4xx): {json.dumps(diagnostic_info)}")
        else:
            logger.debug(f"API Response: {json.dumps(diagnostic_info)}")
        
        # Special handling for rate limits (429)
        if status_code == 429:
            retry_after = response_headers.get("Retry-After") or "Unknown"
            api_logger.warning(f"{api_name.upper()} rate limited. Retry after: {retry_after}")
    
    @staticmethod
    async def log_error(
        api_name: str,
        url: str,
        error: Exception,
        context: Optional[Dict[str, Any]] = None
    ):
        """
        Log details about an API error
        
        Args:
            api_name: Name of the API (jupiter, dexscreener, etc.)
            url: The URL that was requested
            error: The exception that occurred
            context: Additional context about the request
        """
        # Get the appropriate logger
        logger = jupiter_logger if api_name.lower() == "jupiter" else dexscreener_logger
        
        # Get exception details
        error_type = type(error).__name__
        error_message = str(error)
        error_traceback = traceback.format_exc()
        
        # Create diagnostic info
        diagnostic_info = {
            "timestamp": datetime.now().isoformat(),
            "api": api_name,
            "error": {
                "type": error_type,
                "message": error_message,
                "url": url,
                "context": context
            }
        }
        
        # Log the error
        logger.error(f"API Error: {json.dumps(diagnostic_info)}")
        logger.debug(f"Error Traceback:\n{error_traceback}")
        
        # Log to general API log
        api_logger.error(f"{api_name.upper()} API Exception: {error_type}: {error_message} for {url}")

# Decorator for diagnostic logging of API calls
async def with_api_diagnostics(api_name: str, url: str):
    """
    Decorator factory for adding diagnostic logging to API calls
    
    Usage:
    @with_api_diagnostics("jupiter", "https://api.jup.ag/v3/tokens")
    async def get_jupiter_tokens():
        ...
    """
    diagnostics = ApiDiagnostics()
    
    def decorator(func):
        async def wrapper(*args, **kwargs):
            start_time = time.time()
            
            # Log the request
            try:
                await diagnostics.log_request(api_name, url)
            except Exception as e:
                api_logger.error(f"Error logging request: {str(e)}")
            
            try:
                # Call the original function
                response = await func(*args, **kwargs)
                
                # Log the response
                elapsed_time = time.time() - start_time
                if hasattr(response, "status") and hasattr(response, "headers"):
                    # This is an aiohttp.ClientResponse object
                    status_code = response.status
                    headers = response.headers
                    
                    # Try to get response body (may have already been consumed)
                    try:
                        body = await response.text()
                    except Exception:
                        body = "<response body already consumed>"
                    
                    await diagnostics.log_response(
                        api_name, url, status_code, headers, body, elapsed_time
                    )
                
                return response
            except Exception as e:
                # Log the error
                await diagnostics.log_error(api_name, url, e, {
                    "args": str(args),
                    "kwargs": str(kwargs)
                })
                
                # Re-raise the exception
                raise
        
        return wrapper
    
    return decorator

# Helper function to log API metrics
async def log_api_metrics(api_name: str, success: bool, elapsed_time: float):
    """
    Log metrics about an API call
    
    Args:
        api_name: Name of the API (jupiter, dexscreener, etc.)
        success: Whether the API call was successful
        elapsed_time: Time taken for the request in seconds
    """
    api_logger.info(
        f"API Metric: {api_name} | Success: {success} | Time: {elapsed_time*1000:.2f}ms"
    )