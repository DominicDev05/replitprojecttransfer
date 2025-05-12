#!/usr/bin/env python3
"""
API Error Handling and Recovery Module

This module provides robust error handling and recovery mechanisms for
API interactions in the Solana token discovery system.
"""

import os
import json
import time
import logging
import aiohttp
import asyncio
from typing import Dict, Any, List, Optional, Callable, TypeVar, Union

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Type variable for generic function returns
T = TypeVar('T')

class APIErrorHandler:
    """
    Handles API errors and provides recovery mechanisms
    """
    
    @staticmethod
    async def with_retry(
        func: Callable[..., T],
        *args,
        max_retries: int = 3,
        retry_delay: float = 2.0,
        backoff_factor: float = 2.0,
        **kwargs
    ) -> Optional[T]:
        """
        Execute a function with retry logic
        
        Args:
            func: Async function to execute
            *args: Positional arguments to pass to func
            max_retries: Maximum number of retries
            retry_delay: Initial delay between retries in seconds
            backoff_factor: Factor by which to increase delay on each retry
            **kwargs: Keyword arguments to pass to func
            
        Returns:
            The function result or None if all retries failed
        """
        retries = 0
        delay = retry_delay
        
        while True:
            try:
                return await func(*args, **kwargs)
            except aiohttp.ClientError as e:
                retries += 1
                if retries > max_retries:
                    logger.error(f"Max retries exceeded for {func.__name__}: {str(e)}")
                    return None
                
                # Exponential backoff
                delay = min(delay * backoff_factor, 60.0)  # Cap at 60 seconds
                
                # Log retry attempt
                logger.warning(f"API error: {str(e)}. Retry {retries}/{max_retries} after {delay:.2f}s delay")
                await asyncio.sleep(delay)
            except asyncio.TimeoutError:
                retries += 1
                if retries > max_retries:
                    logger.error(f"Max retries exceeded for {func.__name__} due to timeout")
                    return None
                
                # Longer delay for timeouts
                delay = min(delay * backoff_factor * 1.5, 90.0)  # Cap at 90 seconds
                
                # Log retry attempt
                logger.warning(f"Request timeout. Retry {retries}/{max_retries} after {delay:.2f}s delay")
                await asyncio.sleep(delay)
            except Exception as e:
                retries += 1
                if retries > max_retries:
                    logger.error(f"Max retries exceeded for {func.__name__} due to exception: {str(e)}")
                    return None
                
                # Exponential backoff for general exceptions
                delay = min(delay * backoff_factor, 60.0)
                
                # Log retry attempt
                logger.warning(f"Unexpected error: {str(e)}. Retry {retries}/{max_retries} after {delay:.2f}s delay")
                await asyncio.sleep(delay)
    
    @staticmethod
    async def with_fallbacks(
        primary_func: Callable[..., T],
        fallback_funcs: List[Callable[..., T]],
        *args,
        **kwargs
    ) -> Optional[T]:
        """
        Execute a function with fallbacks if the primary function fails
        
        Args:
            primary_func: Primary async function to execute
            fallback_funcs: List of fallback async functions to try in order
            *args: Positional arguments to pass to functions
            **kwargs: Keyword arguments to pass to functions
            
        Returns:
            The function result or None if all functions failed
        """
        # Try primary function
        try:
            result = await primary_func(*args, **kwargs)
            if result is not None:
                return result
        except Exception as e:
            logger.warning(f"Primary function {primary_func.__name__} failed: {str(e)}")
        
        # Try fallback functions in order
        for i, fallback_func in enumerate(fallback_funcs):
            try:
                logger.info(f"Trying fallback {i+1}/{len(fallback_funcs)}: {fallback_func.__name__}")
                result = await fallback_func(*args, **kwargs)
                if result is not None:
                    return result
            except Exception as e:
                logger.warning(f"Fallback {i+1}/{len(fallback_funcs)} {fallback_func.__name__} failed: {str(e)}")
        
        # All functions failed
        logger.error(f"All fallbacks failed for {primary_func.__name__}")
        return None
    
    @staticmethod
    async def with_circuit_breaker(
        func: Callable[..., T],
        failure_threshold: int = 5,
        reset_timeout: int = 300,
        *args,
        **kwargs
    ) -> Optional[T]:
        """
        Execute a function with circuit breaker pattern
        
        Args:
            func: Async function to execute
            failure_threshold: Number of consecutive failures before opening circuit
            reset_timeout: Time in seconds before trying to close circuit again
            *args: Positional arguments to pass to func
            **kwargs: Keyword arguments to pass to func
            
        Returns:
            The function result or None if circuit is open or function failed
        """
        # Use function name as circuit identifier
        circuit_id = func.__name__
        
        # Initialize circuit state if not exists
        if not hasattr(APIErrorHandler.with_circuit_breaker, "circuits"):
            APIErrorHandler.with_circuit_breaker.circuits = {}
        
        if circuit_id not in APIErrorHandler.with_circuit_breaker.circuits:
            APIErrorHandler.with_circuit_breaker.circuits[circuit_id] = {
                "state": "closed",
                "failures": 0,
                "last_failure_time": 0,
                "total_successes": 0,
                "total_failures": 0
            }
        
        circuit = APIErrorHandler.with_circuit_breaker.circuits[circuit_id]
        
        # Check if circuit is open
        if circuit["state"] == "open":
            # Check if reset timeout has elapsed
            if time.time() - circuit["last_failure_time"] > reset_timeout:
                logger.info(f"Circuit {circuit_id} reset timeout elapsed, moving to half-open state")
                circuit["state"] = "half-open"
            else:
                # Circuit is still open, fail fast
                logger.warning(f"Circuit {circuit_id} is open, failing fast")
                return None
        
        # Execute function
        try:
            result = await func(*args, **kwargs)
            
            # Success, reset failure count
            circuit["failures"] = 0
            circuit["total_successes"] += 1
            
            # If circuit was half-open, close it
            if circuit["state"] == "half-open":
                logger.info(f"Circuit {circuit_id} successful in half-open state, closing circuit")
                circuit["state"] = "closed"
            
            return result
        except Exception as e:
            # Increment failure counters
            circuit["failures"] += 1
            circuit["total_failures"] += 1
            circuit["last_failure_time"] = time.time()
            
            # Check if failure threshold reached
            if circuit["failures"] >= failure_threshold:
                if circuit["state"] != "open":
                    logger.warning(f"Circuit {circuit_id} opening after {circuit['failures']} consecutive failures")
                circuit["state"] = "open"
            
            # Log the error
            logger.error(f"Circuit {circuit_id} function failed: {str(e)}")
            return None
    
    @staticmethod
    def get_circuit_status() -> Dict[str, Dict[str, Any]]:
        """
        Get the status of all circuit breakers
        
        Returns:
            Dictionary of circuit breaker states
        """
        if not hasattr(APIErrorHandler.with_circuit_breaker, "circuits"):
            return {}
        
        return APIErrorHandler.with_circuit_breaker.circuits

def format_error_response(error: Exception, context: str) -> Dict[str, Any]:
    """
    Format an error response
    
    Args:
        error: The exception that occurred
        context: Context in which the error occurred
        
    Returns:
        Formatted error response
    """
    error_type = type(error).__name__
    
    if isinstance(error, aiohttp.ClientResponseError):
        return {
            "error": True,
            "error_type": error_type,
            "status_code": error.status,
            "message": str(error),
            "context": context
        }
    elif isinstance(error, aiohttp.ClientError):
        return {
            "error": True,
            "error_type": error_type,
            "message": str(error),
            "context": context
        }
    elif isinstance(error, asyncio.TimeoutError):
        return {
            "error": True,
            "error_type": "TimeoutError",
            "message": "Request timed out",
            "context": context
        }
    else:
        return {
            "error": True,
            "error_type": error_type,
            "message": str(error),
            "context": context
        }

async def test_error_handling():
    """Test the error handling module"""
    logger.info("Testing API error handling")
    
    # Define test functions
    async def success_func():
        logger.info("Success function called")
        return {"status": "success"}
    
    async def fail_func():
        logger.info("Fail function called")
        raise aiohttp.ClientError("Test client error")
    
    async def timeout_func():
        logger.info("Timeout function called")
        raise asyncio.TimeoutError("Test timeout")
    
    # Test with_retry
    logger.info("Testing with_retry on success function")
    result = await APIErrorHandler.with_retry(success_func)
    logger.info(f"Result: {result}")
    
    logger.info("Testing with_retry on fail function")
    result = await APIErrorHandler.with_retry(fail_func, max_retries=2, retry_delay=0.5)
    logger.info(f"Result: {result}")
    
    # Test with_fallbacks
    logger.info("Testing with_fallbacks")
    result = await APIErrorHandler.with_fallbacks(fail_func, [timeout_func, success_func])
    logger.info(f"Result: {result}")
    
    # Test with_circuit_breaker
    logger.info("Testing with_circuit_breaker")
    for i in range(7):
        logger.info(f"Circuit breaker test iteration {i+1}")
        result = await APIErrorHandler.with_circuit_breaker(fail_func, failure_threshold=3, reset_timeout=1)
        logger.info(f"Result: {result}")
        logger.info(f"Circuit status: {APIErrorHandler.get_circuit_status()}")
        await asyncio.sleep(0.5)
    
    # Wait for circuit to reset
    logger.info("Waiting for circuit reset timeout...")
    await asyncio.sleep(2)
    
    # Test circuit after reset
    logger.info("Testing circuit after reset")
    result = await APIErrorHandler.with_circuit_breaker(success_func, failure_threshold=3, reset_timeout=1)
    logger.info(f"Result: {result}")
    logger.info(f"Circuit status: {APIErrorHandler.get_circuit_status()}")

if __name__ == "__main__":
    asyncio.run(test_error_handling())