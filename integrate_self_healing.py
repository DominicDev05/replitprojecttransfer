"""
Integrate Self-Healing System

This script integrates the self-healing system into the UltimatePipeline class.
Run this script to add self-healing features to the existing pipeline.
"""

import asyncio
import logging
import os
import sys
import time

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler("integration.log"),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger("integrate_self_healing")

# Paths to update
ULTIMATE_PIPELINE_PATH = "ultimate_pipeline.py"
API_FALLBACK_ADAPTER_PATH = "api_fallback_adapter.py"
API_FALLBACK_MANAGER_PATH = "api_fallback_manager.py"

def read_file(file_path):
    """Read a file and return its content"""
    try:
        with open(file_path, "r") as f:
            return f.read()
    except FileNotFoundError:
        logger.error(f"File not found: {file_path}")
        return None

def write_file(file_path, content):
    """Write content to a file"""
    try:
        with open(file_path, "w") as f:
            f.write(content)
        return True
    except Exception as e:
        logger.error(f"Error writing to {file_path}: {e}")
        return False

def update_ultimate_pipeline():
    """Update the UltimatePipeline class to integrate self-healing"""
    content = read_file(ULTIMATE_PIPELINE_PATH)
    if not content:
        return False
        
    # Check if self-healing is already integrated
    if "self_healing_enabled" in content and "run_self_healing_task" in content:
        logger.info("Self-healing already integrated into UltimatePipeline")
        return True
        
    # Add imports
    import_lines = "import asyncio\nimport json\nimport logging\nimport os\nimport time\nfrom typing import Any, Dict, List, Optional, Set, Tuple"
    if "from api_self_healing_pipeline import SelfHealingPipeline" not in content:
        import_lines += "\nfrom api_self_healing_pipeline import SelfHealingPipeline"
        
    content = content.replace("import asyncio\nimport json\nimport logging\nimport os\nimport time\nfrom typing import Any, Dict, List, Optional, Set, Tuple", import_lines)
    
    # Add self-healing parameters to __init__
    init_pattern = "def __init__(self"
    if "self_healing_enabled" not in content:
        init_with_healing = "def __init__(self, self_healing_enabled: bool = True, healing_interval: int = 3600"
        content = content.replace(init_pattern, init_with_healing)
        
    # Add self-healing attributes initialization
    init_body_pattern = "self.token_registry = TokenRegistry()"
    init_healing_attrs = """self.token_registry = TokenRegistry()
        
        # Self-healing configuration
        self.self_healing_enabled = self_healing_enabled
        self.healing_interval = healing_interval
        self.self_healing_pipeline = None
        self.last_healing_time = 0
        self.healing_task = None"""
    
    if "self.self_healing_enabled = self_healing_enabled" not in content:
        content = content.replace(init_body_pattern, init_healing_attrs)
        
    # Add start_self_healing method
    start_pipeline_pattern = "async def start_pipeline(self):"
    start_healing_method = """async def start_self_healing(self) -> None:
        \"\"\"Start the self-healing system\"\"\"
        if not self.self_healing_enabled:
            self.logger.info("Self-healing is disabled")
            return
            
        self.logger.info("Starting self-healing system")
        self.self_healing_pipeline = SelfHealingPipeline()
        self.last_healing_time = 0
        
        # Create background task
        self.healing_task = asyncio.create_task(self.run_self_healing_task())
        self.logger.info("Self-healing task started")
        
    async def run_self_healing_task(self) -> None:
        \"\"\"Run self-healing task periodically\"\"\"
        while True:
            try:
                current_time = time.time()
                
                # Run self-healing if enough time has passed
                if current_time - self.last_healing_time >= self.healing_interval:
                    self.logger.info("Running scheduled self-healing")
                    await self.self_healing_pipeline.monitor_and_heal()
                    self.last_healing_time = current_time
                    self.logger.info("Scheduled self-healing complete")
                
                # Wait a bit before checking again
                await asyncio.sleep(60)  # Check every minute
            except Exception as e:
                self.logger.error(f"Error in self-healing task: {e}")
                await asyncio.sleep(300)  # Wait 5 minutes on error
        
    async def start_pipeline(self):"""
    
    if "async def start_self_healing" not in content:
        content = content.replace(start_pipeline_pattern, start_healing_method)
        
    # Modify start_pipeline to start self-healing
    start_pipeline_end_pattern = "self.logger.info(\"Ultimate pipeline started\")"
    start_pipeline_with_healing = """self.logger.info("Ultimate pipeline started")
        
        # Start self-healing if enabled
        if self.self_healing_enabled:
            await self.start_self_healing()"""
            
    if "await self.start_self_healing()" not in content:
        content = content.replace(start_pipeline_end_pattern, start_pipeline_with_healing)
        
    # Add method to manually trigger self-healing
    run_discovery_pattern = "async def run_discovery(self) -> List[Dict[str, Any]]:"
    manual_healing_method = """async def run_self_healing(self) -> None:
        """Run self-healing manually"""
        if not self.self_healing_enabled:
            self.logger.info("Self-healing is disabled")
            return
            
        if self.self_healing_pipeline is None:
            self.self_healing_pipeline = SelfHealingPipeline()
            
        self.logger.info("Running manual self-healing")
        await self.self_healing_pipeline.monitor_and_heal()
        self.last_healing_time = time.time()
        self.logger.info("Manual self-healing complete")
        
    async def run_discovery(self) -> List[Dict[str, Any]]:"""
    
    if "async def run_self_healing" not in content:
        content = content.replace(run_discovery_pattern, manual_healing_method)
        
    # Write the updated content
    return write_file(ULTIMATE_PIPELINE_PATH, content)

def update_api_fallback_adapter():
    """Update the API fallback adapter to integrate self-healing"""
    content = read_file(API_FALLBACK_ADAPTER_PATH)
    if not content:
        return False
        
    # Check if self-healing is already integrated
    if "apply_healing_fixes" in content:
        logger.info("Self-healing already integrated into API fallback adapter")
        return True
        
    # Add method to apply healing fixes
    on_token_discovery_error_pattern = "async def on_token_discovery_error(self, service_name: str, error: Exception) -> None:"
    healing_method = """async def apply_healing_fixes(self, service_fixes: Dict[str, Any]) -> None:
        """Apply fixes from the self-healing system"""
        self.logger.info(f"Applying healing fixes: {service_fixes}")
        
        for service, fixes in service_fixes.items():
            if not fixes or not isinstance(fixes, dict):
                continue
                
            endpoints = fixes.get("endpoints", [])
            if not endpoints:
                continue
                
            # Update working endpoints
            if service in self.service_configs:
                working_endpoints = [e for e in endpoints if e.get("status") == "healthy"]
                working_urls = [e.get("url") for e in working_endpoints if "url" in e]
                
                if working_urls:
                    self.logger.info(f"Updating {service} endpoints to use: {working_urls}")
                    self.service_configs[service]["endpoints"] = working_urls
                    
                    # Mark service as fixed if it was previously failing
                    if service in self.failing_services:
                        self.failing_services.remove(service)
                        self.logger.info(f"Marked {service} as fixed after healing")
        
    async def on_token_discovery_error(self, service_name: str, error: Exception) -> None:"""
    
    if "async def apply_healing_fixes" not in content:
        content = content.replace(on_token_discovery_error_pattern, healing_method)
        
    # Write the updated content
    return write_file(API_FALLBACK_ADAPTER_PATH, content)

def update_api_fallback_manager():
    """Update the API fallback manager to integrate self-healing"""
    content = read_file(API_FALLBACK_MANAGER_PATH)
    if not content:
        return False
        
    # Check if self-healing is already integrated
    if "trigger_self_healing" in content:
        logger.info("Self-healing already integrated into API fallback manager")
        return True
        
    # Add method to trigger self-healing
    try_alternative_service_pattern = "async def try_alternative_service(self, service_name: str) -> bool:"
    healing_method = """async def trigger_self_healing(self) -> bool:
        """Trigger self-healing for failing services"""
        self.logger.info("Triggering self-healing for failing services")
        
        try:
            from api_self_healing_pipeline import SelfHealingPipeline
            healing_pipeline = SelfHealingPipeline()
            
            # Run healing and capture results
            results = await healing_pipeline.monitor_and_heal()
            
            if results and isinstance(results, dict):
                # Apply fixes to the adapter
                if hasattr(self.adapter, "apply_healing_fixes"):
                    await self.adapter.apply_healing_fixes(results.get("services", {}))
                    self.logger.info("Applied self-healing fixes to adapter")
                    return True
            
            self.logger.info("Self-healing completed but no fixes were applied")
            return False
        except Exception as e:
            self.logger.error(f"Error triggering self-healing: {e}")
            return False
        
    async def try_alternative_service(self, service_name: str) -> bool:"""
    
    if "async def trigger_self_healing" not in content:
        content = content.replace(try_alternative_service_pattern, healing_method)
        
    # Modify handle_service_failure to trigger self-healing
    handle_service_failure_pattern = "async def handle_service_failure(self, service_name: str, error: Exception) -> bool:"
    handle_failure_with_healing = "async def handle_service_failure(self, service_name: str, error: Exception) -> bool:"
    
    handle_service_failure_end_pattern = "return False  # Could not recover"
    handle_failure_with_healing_end = """        # Try self-healing as a last resort
        self.logger.info(f"Trying self-healing for {service_name}")
        healing_success = await self.trigger_self_healing()
        
        if healing_success:
            self.logger.info(f"Self-healing succeeded for {service_name}")
            return True
            
        return False  # Could not recover"""
    
    if "await self.trigger_self_healing()" not in content:
        content = content.replace(handle_service_failure_end_pattern, handle_failure_with_healing_end)
        
    # Write the updated content
    return write_file(API_FALLBACK_MANAGER_PATH, content)

def create_directories():
    """Create necessary directories"""
    os.makedirs("data", exist_ok=True)
    os.makedirs("data/diagnostics", exist_ok=True)

def main():
    """Main function"""
    logger.info("Integrating self-healing system")
    
    # Create directories
    create_directories()
    
    # Update files
    ultimate_pipeline_updated = update_ultimate_pipeline()
    fallback_adapter_updated = update_api_fallback_adapter()
    fallback_manager_updated = update_api_fallback_manager()
    
    # Log results
    if ultimate_pipeline_updated:
        logger.info("Successfully updated UltimatePipeline")
    else:
        logger.error("Failed to update UltimatePipeline")
        
    if fallback_adapter_updated:
        logger.info("Successfully updated API fallback adapter")
    else:
        logger.error("Failed to update API fallback adapter")
        
    if fallback_manager_updated:
        logger.info("Successfully updated API fallback manager")
    else:
        logger.error("Failed to update API fallback manager")
        
    if ultimate_pipeline_updated and fallback_adapter_updated and fallback_manager_updated:
        logger.info("Self-healing system successfully integrated")
    else:
        logger.warning("Self-healing system integration incomplete")
        
if __name__ == "__main__":
    main()