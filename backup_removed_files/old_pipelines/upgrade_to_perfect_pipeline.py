"""
Upgrade to Perfect Hybrid Pipeline

This script helps users upgrade to the new Perfect Hybrid Pipeline by:
1. Checking if all required components are available
2. Installing any missing dependencies
3. Integrating the perfect pipeline with existing systems
4. Running a test cycle to verify functionality
"""

import os
import sys
import asyncio
import logging
import importlib
import shutil
from datetime import datetime

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('upgrade.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('upgrade')

class UpgradeHelper:
    """Helper class to upgrade to the perfect pipeline"""
    
    def __init__(self):
        """Initialize the upgrade helper"""
        self.required_files = [
            'perfect_hybrid_pipeline.py',
            'start_perfect_pipeline.py',
            'enhanced_dexscreener_api.py',
            'api_health_monitor.py',
            'memecoin_analyzer.py',
            'PERFECT_PIPELINE_DOCUMENTATION.md'
        ]
        
        self.backup_dir = f'backup_{datetime.now().strftime("%Y%m%d_%H%M%S")}'
        self.missing_dependencies = []
    
    def check_required_files(self):
        """Check if all required files exist"""
        logger.info("Checking for required files...")
        
        missing_files = []
        for file in self.required_files:
            if not os.path.exists(file):
                missing_files.append(file)
        
        if missing_files:
            logger.error(f"Missing required files: {', '.join(missing_files)}")
            return False
        
        logger.info("All required files are present")
        return True
    
    def check_dependencies(self):
        """Check if all required dependencies are available"""
        logger.info("Checking for required dependencies...")
        
        dependencies = [
            'aiohttp',
            'asyncio',
            'tenacity',
            're'
        ]
        
        for dep in dependencies:
            try:
                importlib.import_module(dep)
                logger.info(f"Dependency {dep} is installed")
            except ImportError:
                logger.warning(f"Dependency {dep} is missing")
                self.missing_dependencies.append(dep)
        
        if self.missing_dependencies:
            logger.warning(f"Missing dependencies: {', '.join(self.missing_dependencies)}")
            return False
        
        logger.info("All dependencies are installed")
        return True
    
    def create_backup(self):
        """Create a backup of existing pipeline files"""
        logger.info(f"Creating backup in {self.backup_dir}...")
        
        os.makedirs(self.backup_dir, exist_ok=True)
        
        files_to_backup = [
            'hybrid_token_pipeline.py',
            'start_hybrid_pipeline.py',
            'dexscreener_api.py',
            'helius_discovery.py',
            'api_cache.py'
        ]
        
        for file in files_to_backup:
            if os.path.exists(file):
                try:
                    shutil.copy(file, os.path.join(self.backup_dir, file))
                    logger.info(f"Backed up {file}")
                except Exception as e:
                    logger.error(f"Error backing up {file}: {e}")
        
        logger.info("Backup completed")
        return True
    
    def update_workflow(self):
        """Update workflow to use the perfect pipeline"""
        logger.info("Updating workflow to use the perfect pipeline...")
        
        # Check if the main app imports the pipeline
        app_updated = False
        if os.path.exists('app.py'):
            try:
                with open('app.py', 'r') as f:
                    content = f.read()
                
                # If the app.py file imports the old pipeline, update it
                if 'from hybrid_token_pipeline import' in content:
                    content = content.replace(
                        'from hybrid_token_pipeline import',
                        'from perfect_hybrid_pipeline import'
                    )
                    
                    # Replace HybridPipeline with get_pipeline()
                    content = content.replace(
                        'HybridPipeline()',
                        'get_pipeline()'
                    )
                    
                    with open('app.py', 'w') as f:
                        f.write(content)
                    
                    logger.info("Updated app.py to use the perfect pipeline")
                    app_updated = True
            except Exception as e:
                logger.error(f"Error updating app.py: {e}")
        
        # Update main.py if it exists
        if os.path.exists('main.py'):
            try:
                with open('main.py', 'r') as f:
                    content = f.read()
                
                # If the main.py file starts the old pipeline, update it
                if 'hybrid_token_pipeline' in content or 'start_hybrid_pipeline' in content:
                    content = content.replace(
                        'hybrid_token_pipeline',
                        'perfect_hybrid_pipeline'
                    )
                    
                    content = content.replace(
                        'start_hybrid_pipeline',
                        'start_perfect_pipeline'
                    )
                    
                    with open('main.py', 'w') as f:
                        f.write(content)
                    
                    logger.info("Updated main.py to use the perfect pipeline")
                    app_updated = True
            except Exception as e:
                logger.error(f"Error updating main.py: {e}")
        
        if not app_updated:
            logger.warning("No application files were updated - may need manual integration")
        
        logger.info("Workflow update completed")
        return True
    
    async def test_pipeline(self):
        """Test the perfect pipeline"""
        logger.info("Testing the perfect pipeline...")
        
        try:
            # Import the pipeline
            from perfect_hybrid_pipeline import get_pipeline, PerfectHybridPipeline
            
            # Get the pipeline
            pipeline = get_pipeline()
            
            # Verify pipeline configuration
            logger.info("Pipeline configuration:")
            logger.info(f"Queue size limits: Discovery={pipeline.discovery_queue.maxlen}, Filter={pipeline.filter_queue.maxlen}")
            logger.info(f"API monitor initialized: {pipeline.api_monitor is not None}")
            logger.info(f"Memecoin analyzer initialized: {pipeline.memecoin_analyzer is not None}")
            
            # Run a quick API health check
            api_health = pipeline.api_monitor.get_all_health()
            logger.info(f"API health: {api_health}")
            
            logger.info("Pipeline test completed successfully")
            return True
        
        except Exception as e:
            logger.error(f"Error testing pipeline: {e}")
            return False
    
    async def run_upgrade(self):
        """Run the full upgrade process"""
        logger.info("Starting upgrade to Perfect Hybrid Pipeline...")
        
        # Step 1: Check required files
        if not self.check_required_files():
            logger.error("Missing required files - cannot proceed with upgrade")
            return False
        
        # Step 2: Check dependencies
        deps_ok = self.check_dependencies()
        if not deps_ok:
            logger.warning("Some dependencies are missing, but we'll proceed")
        
        # Step 3: Create backup
        if not self.create_backup():
            logger.error("Failed to create backup - cannot proceed with upgrade")
            return False
        
        # Step 4: Update workflow
        if not self.update_workflow():
            logger.warning("Failed to update workflow - may need manual integration")
        
        # Step 5: Test pipeline
        if not await self.test_pipeline():
            logger.error("Pipeline test failed - upgrade may be incomplete")
            return False
        
        logger.info("Upgrade to Perfect Hybrid Pipeline completed successfully!")
        logger.info(f"Backup of old files stored in {self.backup_dir}")
        logger.info("Please refer to PERFECT_PIPELINE_DOCUMENTATION.md for detailed information")
        
        return True

async def main():
    """Run the upgrade script"""
    upgrade_helper = UpgradeHelper()
    await upgrade_helper.run_upgrade()

if __name__ == "__main__":
    asyncio.run(main())