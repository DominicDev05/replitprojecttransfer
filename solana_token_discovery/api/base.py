"""
Base API Client Module

Provides a base class for API clients with rate limiting, retries, and error handling.
"""

import time
import json
import asyncio
from typing import Any, Dict, Optional, Union, Callable, Type, TypeVar, cast
from urllib.parse import urljoin
import random

import requests
import aiohttp
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
    RetryError,
)

from solana_token_discovery.config.settings import settings
from solana_token_discovery.utils.logger import Logger
from solana_token_discovery.utils.ratelimit import rate_limited

# Type variable for return type annotations
T = TypeVar('T')

class APIError(Exception):
    """Base exception for API errors"""
    
    def __init__(self, message: str, status_code: Optional[int] = None, 
                response: Optional[Any] = None):
        self.message = message
        self.status_code = status_code
        self.response = response
        super().__init__(self.message)

class RateLimitError(APIError):
    """Exception for rate limit errors"""
    pass

class AuthenticationError(APIError):
    """Exception for authentication errors"""
    pass

class ServerError(APIError):
    """Exception for server errors"""
    pass

class ClientError(APIError):
    """Exception for client errors"""
    pass

class BaseAPIClient:
    """Base class for API clients"""
    
    # API name for rate limiting
    API_NAME: str = "base"
    
    # Default retry settings
    DEFAULT_MAX_RETRIES = 3
    DEFAULT_MIN_RETRY_WAIT = 1.0
    DEFAULT_MAX_RETRY_WAIT = 10.0
    DEFAULT_RETRY_JITTER = 0.1
    
    def __init__(self, api_key: Optional[str] = None, base_url: str = ""):
        """
        Initialize the API client.
        
        Args:
            api_key: API key for authentication
            base_url: Base URL for API requests
        """
        self.api_key = api_key
        self.base_url = base_url
        self.logger = Logger(f"api.{self.API_NAME}")
        
        # Session for synchronous requests
        self.session = requests.Session()
        
        # Async session (initialized lazily)
        self._async_session: Optional[aiohttp.ClientSession] = None
        
        self.logger.info(f"Initialized {self.API_NAME} API client", base_url=base_url)
    
    async def get_async_session(self) -> aiohttp.ClientSession:
        """Get or create the async session"""
        if self._async_session is None or self._async_session.closed:
            self._async_session = aiohttp.ClientSession()
        return self._async_session
    
    async def close_async_session(self) -> None:
        """Close the async session if it exists"""
        if self._async_session and not self._async_session.closed:
            await self._async_session.close()
            self._async_session = None
    
    def get_headers(self) -> Dict[str, str]:
        """
        Get headers for API requests.
        Override in subclasses to customize headers.
        """
        headers = {
            'Content-Type': 'application/json',
            'Accept': 'application/json',
        }
        
        if self.api_key:
            headers['Authorization'] = f'Bearer {self.api_key}'
        
        return headers
    
    def handle_response(self, response: requests.Response) -> Dict[str, Any]:
        """
        Handle API response and raise appropriate exceptions.
        
        Args:
            response: API response object
            
        Returns:
            Parsed JSON response
            
        Raises:
            RateLimitError: If rate limited
            AuthenticationError: If authentication failed
            ClientError: For client errors (4xx)
            ServerError: For server errors (5xx)
            APIError: For other errors
        """
        try:
            # Try to parse JSON response
            data = response.json()
        except (ValueError, json.JSONDecodeError):
            # If not JSON, use text
            data = {'text': response.text}
        
        # Check for errors
        if 400 <= response.status_code < 500:
            if response.status_code == 429:
                raise RateLimitError(
                    "Rate limit exceeded",
                    status_code=response.status_code,
                    response=data
                )
            elif response.status_code == 401:
                raise AuthenticationError(
                    "Authentication failed",
                    status_code=response.status_code,
                    response=data
                )
            else:
                raise ClientError(
                    f"Client error: {response.status_code}",
                    status_code=response.status_code,
                    response=data
                )
        elif response.status_code >= 500:
            raise ServerError(
                f"Server error: {response.status_code}",
                status_code=response.status_code,
                response=data
            )
        elif response.status_code < 200 or response.status_code >= 300:
            raise APIError(
                f"Unexpected status code: {response.status_code}",
                status_code=response.status_code,
                response=data
            )
        
        return data
    
    async def handle_async_response(self, response: aiohttp.ClientResponse) -> Dict[str, Any]:
        """
        Handle async API response and raise appropriate exceptions.
        
        Args:
            response: Async API response object
            
        Returns:
            Parsed JSON response
            
        Raises:
            RateLimitError: If rate limited
            AuthenticationError: If authentication failed
            ClientError: For client errors (4xx)
            ServerError: For server errors (5xx)
            APIError: For other errors
        """
        try:
            # Try to parse JSON response
            data = await response.json()
        except (ValueError, json.JSONDecodeError):
            # If not JSON, use text
            text = await response.text()
            data = {'text': text}
        
        # Check for errors
        if 400 <= response.status <= 499:
            if response.status == 429:
                raise RateLimitError(
                    "Rate limit exceeded",
                    status_code=response.status,
                    response=data
                )
            elif response.status == 401:
                raise AuthenticationError(
                    "Authentication failed",
                    status_code=response.status,
                    response=data
                )
            else:
                raise ClientError(
                    f"Client error: {response.status}",
                    status_code=response.status,
                    response=data
                )
        elif response.status >= 500:
            raise ServerError(
                f"Server error: {response.status}",
                status_code=response.status,
                response=data
            )
        elif response.status < 200 or response.status >= 300:
            raise APIError(
                f"Unexpected status code: {response.status}",
                status_code=response.status,
                response=data
            )
        
        return data
    
    @rate_limited("base", "discovery")
    def _request(self, method: str, path: str, 
                params: Optional[Dict[str, Any]] = None,
                data: Optional[Dict[str, Any]] = None,
                headers: Optional[Dict[str, str]] = None,
                pipeline: str = "discovery",
                **kwargs: Any) -> Dict[str, Any]:
        """
        Make a synchronous API request with rate limiting.
        
        Args:
            method: HTTP method (GET, POST, etc.)
            path: API endpoint path
            params: Query parameters
            data: Request body data
            headers: Additional headers
            pipeline: Pipeline name for rate limiting
            **kwargs: Additional arguments for requests
            
        Returns:
            Parsed JSON response
        """
        # Build URL
        url = urljoin(self.base_url, path)
        
        # Merge headers
        request_headers = self.get_headers()
        if headers:
            request_headers.update(headers)
        
        # Log request (debug level)
        self.logger.debug(
            f"Making API request",
            method=method,
            url=url,
            params=params,
            pipeline=pipeline
        )
        
        # Make request
        start_time = time.time()
        response = self.session.request(
            method,
            url,
            params=params,
            json=data,
            headers=request_headers,
            **kwargs
        )
        elapsed = time.time() - start_time
        
        # Log response (debug level)
        self.logger.debug(
            f"Received API response",
            method=method,
            url=url,
            status_code=response.status_code,
            elapsed_ms=int(elapsed * 1000),
            pipeline=pipeline
        )
        
        # Handle response
        return self.handle_response(response)
    
    @rate_limited("base", "discovery")
    async def _request_async(self, method: str, path: str,
                           params: Optional[Dict[str, Any]] = None,
                           data: Optional[Dict[str, Any]] = None,
                           headers: Optional[Dict[str, str]] = None,
                           pipeline: str = "discovery",
                           **kwargs: Any) -> Dict[str, Any]:
        """
        Make an asynchronous API request with rate limiting.
        
        Args:
            method: HTTP method (GET, POST, etc.)
            path: API endpoint path
            params: Query parameters
            data: Request body data
            headers: Additional headers
            pipeline: Pipeline name for rate limiting
            **kwargs: Additional arguments for aiohttp
            
        Returns:
            Parsed JSON response
        """
        # Build URL
        url = urljoin(self.base_url, path)
        
        # Merge headers
        request_headers = self.get_headers()
        if headers:
            request_headers.update(headers)
        
        # Log request (debug level)
        self.logger.debug(
            f"Making async API request",
            method=method,
            url=url,
            params=params,
            pipeline=pipeline
        )
        
        # Get session
        session = await self.get_async_session()
        
        # Make request
        start_time = time.time()
        async with session.request(
            method,
            url,
            params=params,
            json=data,
            headers=request_headers,
            **kwargs
        ) as response:
            elapsed = time.time() - start_time
            
            # Log response (debug level)
            self.logger.debug(
                f"Received async API response",
                method=method,
                url=url,
                status_code=response.status,
                elapsed_ms=int(elapsed * 1000),
                pipeline=pipeline
            )
            
            # Handle response
            return await self.handle_async_response(response)
    
    def get(self, path: str, params: Optional[Dict[str, Any]] = None,
          pipeline: str = "discovery", **kwargs: Any) -> Dict[str, Any]:
        """Make a GET request"""
        return self._request("GET", path, params=params, pipeline=pipeline, **kwargs)
    
    def post(self, path: str, data: Optional[Dict[str, Any]] = None,
           params: Optional[Dict[str, Any]] = None,
           pipeline: str = "discovery", **kwargs: Any) -> Dict[str, Any]:
        """Make a POST request"""
        return self._request("POST", path, params=params, data=data, pipeline=pipeline, **kwargs)
    
    async def get_async(self, path: str, params: Optional[Dict[str, Any]] = None,
                      pipeline: str = "discovery", **kwargs: Any) -> Dict[str, Any]:
        """Make an async GET request"""
        return await self._request_async("GET", path, params=params, pipeline=pipeline, **kwargs)
    
    async def post_async(self, path: str, data: Optional[Dict[str, Any]] = None,
                       params: Optional[Dict[str, Any]] = None,
                       pipeline: str = "discovery", **kwargs: Any) -> Dict[str, Any]:
        """Make an async POST request"""
        return await self._request_async("POST", path, params=params, data=data, pipeline=pipeline, **kwargs)
    
    @staticmethod
    def retry_request(max_retries: int = DEFAULT_MAX_RETRIES,
                    min_wait: float = DEFAULT_MIN_RETRY_WAIT,
                    max_wait: float = DEFAULT_MAX_RETRY_WAIT,
                    retry_jitter: float = DEFAULT_RETRY_JITTER) -> Callable[[Callable[..., T]], Callable[..., T]]:
        """
        Decorator for retrying requests with exponential backoff.
        
        Args:
            max_retries: Maximum number of retries
            min_wait: Minimum wait time between retries in seconds
            max_wait: Maximum wait time between retries in seconds
            retry_jitter: Amount of random jitter to add to wait times (0.0-1.0)
            
        Returns:
            Decorated function
        """
        return retry(
            stop=stop_after_attempt(max_retries),
            wait=wait_exponential(multiplier=min_wait, min=min_wait, max=max_wait),
            retry=retry_if_exception_type((ServerError, RateLimitError)),
            reraise=True,
            before_sleep=lambda retry_state: random.uniform(
                1.0 - retry_jitter, 
                1.0 + retry_jitter
            ) * retry_state.next_action.sleep
        )
    
    def request_with_retry(self, method: str, path: str, 
                         params: Optional[Dict[str, Any]] = None,
                         data: Optional[Dict[str, Any]] = None,
                         pipeline: str = "discovery",
                         max_retries: int = DEFAULT_MAX_RETRIES,
                         **kwargs: Any) -> Dict[str, Any]:
        """
        Make a request with automatic retry on server errors or rate limits.
        
        Args:
            method: HTTP method (GET, POST, etc.)
            path: API endpoint path
            params: Query parameters
            data: Request body data
            pipeline: Pipeline name for rate limiting
            max_retries: Maximum number of retries
            **kwargs: Additional arguments for requests
            
        Returns:
            Parsed JSON response
        """
        # Define the request function
        @self.retry_request(max_retries=max_retries)
        def _make_request() -> Dict[str, Any]:
            if method.upper() == "GET":
                return self.get(path, params=params, pipeline=pipeline, **kwargs)
            elif method.upper() == "POST":
                return self.post(path, data=data, params=params, pipeline=pipeline, **kwargs)
            else:
                return self._request(method, path, params=params, data=data, pipeline=pipeline, **kwargs)
        
        try:
            return _make_request()
        except RetryError as e:
            if isinstance(e.last_attempt.exception(), ServerError):
                raise ServerError(
                    f"Server error after {max_retries} retries: {e.last_attempt.exception()}",
                    status_code=getattr(e.last_attempt.exception(), "status_code", None),
                    response=getattr(e.last_attempt.exception(), "response", None)
                )
            elif isinstance(e.last_attempt.exception(), RateLimitError):
                raise RateLimitError(
                    f"Rate limit exceeded after {max_retries} retries: {e.last_attempt.exception()}",
                    status_code=getattr(e.last_attempt.exception(), "status_code", None),
                    response=getattr(e.last_attempt.exception(), "response", None)
                )
            else:
                raise APIError(
                    f"API error after {max_retries} retries: {e.last_attempt.exception()}",
                    status_code=getattr(e.last_attempt.exception(), "status_code", None),
                    response=getattr(e.last_attempt.exception(), "response", None)
                )
    
    async def request_with_retry_async(self, method: str, path: str,
                                     params: Optional[Dict[str, Any]] = None,
                                     data: Optional[Dict[str, Any]] = None,
                                     pipeline: str = "discovery",
                                     max_retries: int = DEFAULT_MAX_RETRIES,
                                     **kwargs: Any) -> Dict[str, Any]:
        """
        Make an async request with automatic retry on server errors or rate limits.
        
        Args:
            method: HTTP method (GET, POST, etc.)
            path: API endpoint path
            params: Query parameters
            data: Request body data
            pipeline: Pipeline name for rate limiting
            max_retries: Maximum number of retries
            **kwargs: Additional arguments for aiohttp
            
        Returns:
            Parsed JSON response
        """
        # Use manual retry for async functions (tenacity doesn't play well with async)
        retry_count = 0
        min_wait = self.DEFAULT_MIN_RETRY_WAIT
        
        while True:
            try:
                if method.upper() == "GET":
                    return await self.get_async(path, params=params, pipeline=pipeline, **kwargs)
                elif method.upper() == "POST":
                    return await self.post_async(path, data=data, params=params, pipeline=pipeline, **kwargs)
                else:
                    return await self._request_async(method, path, params=params, data=data, pipeline=pipeline, **kwargs)
            except (ServerError, RateLimitError) as e:
                retry_count += 1
                
                if retry_count > max_retries:
                    # Reraise the last exception
                    raise
                
                # Calculate wait time with exponential backoff
                wait_time = min(min_wait * (2 ** (retry_count - 1)), self.DEFAULT_MAX_RETRY_WAIT)
                
                # Add jitter
                jitter = random.uniform(
                    1.0 - self.DEFAULT_RETRY_JITTER,
                    1.0 + self.DEFAULT_RETRY_JITTER
                )
                wait_time *= jitter
                
                self.logger.warning(
                    f"Retrying API request after error",
                    error=str(e),
                    retry_count=retry_count,
                    max_retries=max_retries,
                    wait_time=wait_time
                )
                
                # Wait before retrying
                await asyncio.sleep(wait_time)
            except Exception:
                # Don't retry other exceptions
                raise