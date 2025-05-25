
"""API health monitoring system"""

import time
import json
import asyncio
import logging
from typing import Dict, Any, Optional
from datetime import datetime, timedelta

logger = logging.getLogger("api_health")

class APIHealthMonitor:
    def __init__(self):
        self.health_data = {}
        self.last_check = {}
        self.check_interval = 300  # 5 minutes
        
    async def check_api_health(self, api_name: str, test_func) -> bool:
        """Check API health with timeout"""
        try:
            # Skip if checked recently
            if api_name in self.last_check:
                if time.time() - self.last_check[api_name] < self.check_interval:
                    return self.health_data.get(api_name, {}).get('healthy', False)
            
            # Test API with timeout
            async with asyncio.timeout(10):
                result = await test_func()
                
            self.health_data[api_name] = {
                'healthy': True,
                'last_success': datetime.utcnow().isoformat(),
                'error_count': 0
            }
            self.last_check[api_name] = time.time()
            return True
            
        except Exception as e:
            logger.error(f"API health check failed for {api_name}: {str(e)}")
            self.health_data[api_name] = {
                'healthy': False,
                'last_error': str(e),
                'last_error_time': datetime.utcnow().isoformat(),
                'error_count': self.health_data.get(api_name, {}).get('error_count', 0) + 1
            }
            return False
            
    def should_use_fallback(self, api_name: str) -> bool:
        """Determine if fallback should be used"""
        if api_name not in self.health_data:
            return False
            
        api_health = self.health_data[api_name]
        error_count = api_health.get('error_count', 0)
        
        # Use fallback if:
        # 1. Multiple errors recently
        # 2. API marked unhealthy
        return error_count >= 3 or not api_health.get('healthy', True)

    def save_health_data(self):
        """Save health data to file"""
        try:
            with open('data/api_health.json', 'w') as f:
                json.dump(self.health_data, f)
        except Exception as e:
            logger.error(f"Error saving API health data: {str(e)}")

# Create global instance
api_health_monitor = APIHealthMonitor()
