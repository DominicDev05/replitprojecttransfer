#!/usr/bin/env python3
"""
HTTP-based DNS Resolver

This module provides DNS resolution services via HTTP APIs when the system DNS is not working.
It's a workaround for environments with restricted network connectivity like Replit.
"""

import asyncio
import logging
import socket
import time
import json
import aiohttp
from typing import List, Dict, Any, Optional, Tuple

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("dns_resolver")

# Constants
DNS_CACHE_TIMEOUT = 1800  # 30 minutes
FALLBACK_DNS_SERVERS = ["8.8.8.8", "8.8.4.4", "1.1.1.1", "1.0.0.1"]

# Known hosts we need to resolve
KNOWN_HOSTS = [
    "price.jup.ag",
    "public-api.solscan.io",
    "api.coingecko.com",
    "pair.dexscreener.com",
    "api.helius.xyz",
    "jup.ag",
    "quote-api.jup.ag"
]

# Hardcoded IP mappings for critical services that might be unreachable via DNS
# These are from prior DNS lookups and can be updated as needed
HARDCODED_IPS = {
    "price.jup.ag": ["199.195.251.79", "149.28.201.90", "139.144.99.33"],
    "quote-api.jup.ag": ["199.195.251.79", "149.28.201.90", "139.144.99.33"], 
    "jup.ag": ["199.195.251.79", "149.28.201.90", "139.144.99.33"],
    "public-api.solscan.io": ["104.22.52.159", "104.22.53.159", "172.67.43.41"],
    "api.coingecko.com": ["172.67.12.83", "104.22.79.164", "104.22.78.164"]
}

class HttpDnsResolver:
    """DNS resolver that uses HTTP APIs when system DNS fails"""
    
    def __init__(self):
        """Initialize the HTTP DNS resolver"""
        self.dns_cache = {}  # hostname -> (ip_list, timestamp)
        self.session = None
        self.initialized = False
        
        # Initialize cache with empty values
        for host in KNOWN_HOSTS:
            self.dns_cache[host] = ([], time.time())
    
    async def ensure_session(self) -> aiohttp.ClientSession:
        """
        Ensure we have an active session
        
        Returns:
            Active aiohttp ClientSession
        """
        if self.session is None or self.session.closed:
            # Create a session with a standard connector
            # This needs to work without DNS resolution
            self.session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=10, connect=5)
            )
        
        return self.session
    
    async def close(self):
        """Close the session"""
        if self.session and not self.session.closed:
            await self.session.close()
            self.session = None
    
    async def initialize(self):
        """Initialize the resolver and pre-resolve known hosts"""
        if self.initialized:
            return
        
        try:
            # Pre-resolve all known hosts
            for hostname in KNOWN_HOSTS:
                ips = await self.resolve_hostname(hostname)
                if ips:
                    logger.info(f"Pre-resolved {hostname} to {ips}")
            
            self.initialized = True
        except Exception as e:
            logger.error(f"Error initializing HTTP DNS resolver: {e}")
    
    async def resolve_hostname(self, hostname: str) -> List[str]:
        """
        Resolve hostname to IP addresses using HTTP DNS services
        
        Args:
            hostname: Hostname to resolve
            
        Returns:
            List of resolved IP addresses
        """
        # Check cache first
        if hostname in self.dns_cache:
            ips, timestamp = self.dns_cache[hostname]
            if ips and time.time() - timestamp < DNS_CACHE_TIMEOUT:
                logger.debug(f"Using cached DNS for {hostname}: {ips}")
                return ips
        
        # Check if we have hardcoded IPs for this hostname
        if hostname in HARDCODED_IPS and HARDCODED_IPS[hostname]:
            hardcoded_ips = HARDCODED_IPS[hostname]
            logger.info(f"Using hardcoded IPs for {hostname}: {hardcoded_ips}")
            self.dns_cache[hostname] = (hardcoded_ips, time.time())
            return hardcoded_ips
        
        # Try system DNS first (may work in some environments)
        resolved_ips = []
        try:
            logger.debug(f"Trying system DNS for {hostname}")
            info = await asyncio.get_event_loop().getaddrinfo(
                hostname, None, family=socket.AF_INET
            )
            for _, _, _, _, sockaddr in info:
                ip = sockaddr[0]
                if ip not in resolved_ips:
                    resolved_ips.append(ip)
            
            if resolved_ips:
                logger.info(f"Successfully resolved {hostname} using system DNS: {resolved_ips}")
                self.dns_cache[hostname] = (resolved_ips, time.time())
                return resolved_ips
        except Exception as e:
            logger.debug(f"System DNS failed for {hostname}: {e}")
        
        # If system DNS failed, try HTTP-based DNS resolution
        try:
            # First try Google DNS-over-HTTPS
            ips = await self._resolve_via_google_dns(hostname)
            if ips:
                logger.info(f"Resolved {hostname} using Google DNS-over-HTTPS: {ips}")
                self.dns_cache[hostname] = (ips, time.time())
                return ips
            
            # If Google fails, try Cloudflare DNS-over-HTTPS
            ips = await self._resolve_via_cloudflare_dns(hostname)
            if ips:
                logger.info(f"Resolved {hostname} using Cloudflare DNS-over-HTTPS: {ips}")
                self.dns_cache[hostname] = (ips, time.time())
                return ips
        except Exception as e:
            logger.error(f"HTTP DNS resolution failed for {hostname}: {e}")
        
        # If all methods fail, return an empty list
        logger.warning(f"All DNS resolution methods failed for {hostname}")
        return []
    
    async def _resolve_via_google_dns(self, hostname: str) -> List[str]:
        """
        Resolve hostname using Google's DNS-over-HTTPS API
        
        Args:
            hostname: Hostname to resolve
            
        Returns:
            List of resolved IP addresses
        """
        session = await self.ensure_session()
        ips = []
        
        try:
            url = f"https://dns.google/resolve"
            params = {
                "name": hostname,
                "type": "A"
            }
            
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    if data.get("Status") == 0 and "Answer" in data:
                        for answer in data["Answer"]:
                            if answer.get("type") == 1:  # A record
                                ips.append(answer.get("data"))
        except Exception as e:
            logger.warning(f"Google DNS-over-HTTPS resolution failed for {hostname}: {e}")
        
        return ips
    
    async def _resolve_via_cloudflare_dns(self, hostname: str) -> List[str]:
        """
        Resolve hostname using Cloudflare's DNS-over-HTTPS API
        
        Args:
            hostname: Hostname to resolve
            
        Returns:
            List of resolved IP addresses
        """
        session = await self.ensure_session()
        ips = []
        
        try:
            # Use 1.1.1.1 resolver endpoint with correct headers
            url = "https://1.1.1.1/dns-query"
            headers = {
                "accept": "application/dns-json"
            }
            params = {
                "name": hostname,
                "type": "A"
            }
            
            async with session.get(url, headers=headers, params=params) as response:
                if response.status == 200:
                    try:
                        data = await response.json()
                        if "Answer" in data:
                            for answer in data["Answer"]:
                                if answer.get("type") == 1:  # A record
                                    ips.append(answer.get("data"))
                    except Exception as parse_error:
                        logger.warning(f"Error parsing Cloudflare DNS response: {parse_error}")
                        text = await response.text()
                        logger.debug(f"Raw response: {text[:200]}")
        except Exception as e:
            logger.warning(f"Cloudflare DNS-over-HTTPS resolution failed for {hostname}: {e}")
        
        # Fallback to hardcoded IPs if available
        if not ips and hostname in HARDCODED_IPS and HARDCODED_IPS[hostname]:
            ips = HARDCODED_IPS[hostname]
            logger.info(f"Falling back to hardcoded IPs for {hostname}: {ips}")
        
        return ips

# Create a singleton instance for use throughout the application
http_dns_resolver = HttpDnsResolver()

async def resolve_hostname(hostname: str) -> List[str]:
    """
    Resolve hostname to IP addresses, handling all error cases
    
    Args:
        hostname: Hostname to resolve
        
    Returns:
        List of resolved IP addresses
    """
    try:
        # Ensure the resolver is initialized
        if not http_dns_resolver.initialized:
            await http_dns_resolver.initialize()
        
        return await http_dns_resolver.resolve_hostname(hostname)
    except Exception as e:
        logger.error(f"Failed to resolve {hostname}: {e}")
        return []

async def get_connection_for_host(hostname: str) -> Optional[Tuple[str, int]]:
    """
    Get a working connection for a host by resolving it and checking connectivity
    
    Args:
        hostname: Hostname to connect to
        
    Returns:
        Tuple of (ip, port) or None if connection failed
    """
    # Extract port from hostname if present
    port = 443  # Default HTTPS port
    if ":" in hostname:
        hostname, port_str = hostname.split(":", 1)
        port = int(port_str)
    
    # Try to resolve hostname
    ips = await resolve_hostname(hostname)
    
    if not ips:
        logger.warning(f"Could not resolve {hostname}")
        return None
    
    # Try each IP until we find one that works
    for ip in ips:
        try:
            # Just test if we can create a socket connection
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5)
            sock.connect((ip, port))
            sock.close()
            logger.debug(f"Successfully connected to {hostname} ({ip}:{port})")
            return (ip, port)
        except Exception as e:
            logger.warning(f"Failed to connect to {hostname} ({ip}:{port}): {e}")
    
    return None

async def make_request_with_resolved_ip(url: str, method: str = "GET", 
                               headers: Optional[Dict[str, Any]] = None, 
                               params: Optional[Dict[str, Any]] = None, 
                               data: Optional[Dict[str, Any]] = None,
                               timeout: int = 30) -> Optional[Tuple[int, Any]]:
    """
    Make a HTTP request using resolved IPs when DNS fails
    
    Args:
        url: URL to request
        method: HTTP method
        headers: Request headers
        params: Query parameters
        data: Request body
        timeout: Request timeout in seconds
        
    Returns:
        Tuple of (status_code, response_data) or None if failed
    """
    # Extract hostname for DNS resolution
    try:
        hostname = url.split("//")[-1].split("/")[0]
        base_url = url.split("//")[0] + "//"
        path = "/" + "/".join(url.split("//")[-1].split("/")[1:])
        
        # Try to resolve the hostname
        ips = await resolve_hostname(hostname)
        
        if not ips:
            logger.error(f"Failed to resolve {hostname} for {url}")
            return None
        
        # Create a ClientSession if not already created
        session = await http_dns_resolver.ensure_session()
        
        # Try each IP until we get a successful response
        for ip in ips:
            try:
                # Create modified URL with IP instead of hostname
                # but add Host header with original hostname for SSL verification
                modified_headers = headers.copy() if headers else {}
                modified_headers["Host"] = hostname
                
                # Use IP address directly in URL
                if ":" in hostname:
                    hostname_part, port = hostname.split(":")
                    ip_url = f"{base_url}{ip}:{port}{path}"
                else:
                    ip_url = f"{base_url}{ip}{path}"
                
                client_timeout = aiohttp.ClientTimeout(total=timeout)
                
                async with session.request(
                    method, 
                    ip_url, 
                    headers=modified_headers,
                    params=params,
                    json=data,
                    timeout=client_timeout,
                    ssl=False  # Skip SSL verification since we're using IP directly
                ) as response:
                    status = response.status
                    
                    # Try to parse as JSON first
                    try:
                        result = await response.json()
                    except:
                        # If not JSON, get text
                        result = await response.text()
                    
                    logger.debug(f"Request to {hostname} ({ip}) succeeded with status {status}")
                    return (status, result)
            except Exception as e:
                logger.warning(f"Request to {hostname} ({ip}) failed: {e}")
                continue
        
        # If we get here, all IPs failed
        logger.error(f"All IPs failed for {hostname}")
        return None
    except Exception as e:
        logger.error(f"Error making request with resolved IP for {url}: {e}")
        return None

async def main():
    """Test the HTTP DNS resolver"""
    resolver = HttpDnsResolver()
    
    try:
        await resolver.initialize()
        
        # Test resolving a few domains
        test_domains = [
            "price.jup.ag",
            "google.com",
            "github.com",
            "public-api.solscan.io"
        ]
        
        for domain in test_domains:
            ips = await resolver.resolve_hostname(domain)
            print(f"{domain} resolves to: {ips}")
            
            # Test making a request with resolved IP
            if domain == "price.jup.ag":
                result = await make_request_with_resolved_ip(
                    f"https://{domain}/v4/price?ids=So11111111111111111111111111111111111111112"
                )
                if result:
                    status, data = result
                    print(f"Request succeeded with status {status}")
                    print(f"Response: {data}")
    finally:
        await resolver.close()

if __name__ == "__main__":
    asyncio.run(main())