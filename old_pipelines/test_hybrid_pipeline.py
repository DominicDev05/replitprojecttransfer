"""
test_hybrid_pipeline.py

Script to test and monitor the hybrid token pipeline.
"""
import asyncio
import json
import logging
import os
import time
from typing import Dict, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('hybrid_pipeline_test.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('hybrid_pipeline_test')

# Constants
DATA_DIR = 'data'
STATS_FILE = os.path.join(DATA_DIR, 'pipeline_stats.json')
TEST_DURATION = 3600  # Test for 1 hour

async def monitor_pipeline(duration_seconds: int = TEST_DURATION):
    """
    Monitor the hybrid pipeline for a specified duration
    
    Args:
        duration_seconds: Duration to monitor in seconds
    """
    logger.info(f"Starting hybrid pipeline monitoring for {duration_seconds} seconds")
    
    start_time = time.time()
    end_time = start_time + duration_seconds
    
    # Track stats over time
    stats_history = []
    
    while time.time() < end_time:
        # Load current stats
        current_stats = load_stats()
        
        if current_stats:
            # Record stats with timestamp
            stats_entry = {
                'timestamp': time.time(),
                'stats': current_stats
            }
            stats_history.append(stats_entry)
            
            # Log current pipeline state
            log_pipeline_state(current_stats)
        
        # Check queue sizes
        check_queue_sizes()
        
        # Wait before checking again
        await asyncio.sleep(30)
    
    # Generate final report
    generate_report(stats_history, start_time, end_time)
    
    logger.info("Pipeline monitoring completed")

def load_stats() -> Dict[str, Any]:
    """Load current pipeline statistics"""
    try:
        if os.path.exists(STATS_FILE):
            with open(STATS_FILE, 'r') as f:
                return json.load(f)
        else:
            logger.warning(f"Stats file not found: {STATS_FILE}")
            return {}
    except Exception as e:
        logger.error(f"Error loading stats: {e}")
        return {}

def check_queue_sizes():
    """Check sizes of all queues in the pipeline"""
    try:
        # These files would need to be created by the hybrid pipeline
        queue_files = {
            'discovery': 'discovery_queue_size.txt',
            'filter': 'filter_queue_size.txt',
            'security': 'security_queue_size.txt',
            'social': 'social_queue_size.txt'
        }
        
        queue_sizes = {}
        
        for queue_name, filename in queue_files.items():
            if os.path.exists(filename):
                with open(filename, 'r') as f:
                    size = int(f.read().strip())
                    queue_sizes[queue_name] = size
        
        if queue_sizes:
            logger.info(f"Queue sizes: {queue_sizes}")
    except Exception as e:
        logger.error(f"Error checking queue sizes: {e}")

def log_pipeline_state(stats: Dict[str, Any]):
    """Log current pipeline state"""
    try:
        discovered = stats.get('discoveries', {}).get('total', 0)
        latest_discovered = stats.get('discoveries', {}).get('latest', 0)
        filtered = stats.get('filtered', {}).get('total_passed', 0)
        verified = stats.get('verified', {}).get('total_passed', 0)
        social_verified = stats.get('social_verified', {}).get('total_passed', 0)
        
        filter_rate = stats.get('filtered', {}).get('pass_rate', 0)
        verify_rate = stats.get('verified', {}).get('pass_rate', 0)
        social_rate = stats.get('social_verified', {}).get('pass_rate', 0)
        
        logger.info(f"Pipeline state: Discovered={discovered} (Latest={latest_discovered}), " +
                   f"Filtered={filtered} ({filter_rate:.1f}%), " +
                   f"Security Verified={verified} ({verify_rate:.1f}%), " +
                   f"Social Verified={social_verified} ({social_rate:.1f}%)")
    except Exception as e:
        logger.error(f"Error logging pipeline state: {e}")

def generate_report(stats_history, start_time, end_time):
    """Generate final test report"""
    try:
        if not stats_history:
            logger.warning("No stats collected during test, cannot generate report")
            return
        
        # Calculate test duration
        actual_duration = end_time - start_time
        
        # Get first and last stats
        first_stats = stats_history[0]['stats']
        last_stats = stats_history[-1]['stats']
        
        # Calculate tokens processed during test
        initial_discovered = first_stats.get('discoveries', {}).get('total', 0)
        final_discovered = last_stats.get('discoveries', {}).get('total', 0)
        tokens_discovered = final_discovered - initial_discovered
        
        initial_filtered = first_stats.get('filtered', {}).get('total_passed', 0)
        final_filtered = last_stats.get('filtered', {}).get('total_passed', 0)
        tokens_filtered = final_filtered - initial_filtered
        
        initial_verified = first_stats.get('verified', {}).get('total_passed', 0)
        final_verified = last_stats.get('verified', {}).get('total_passed', 0)
        tokens_verified = final_verified - initial_verified
        
        initial_social = first_stats.get('social_verified', {}).get('total_passed', 0)
        final_social = last_stats.get('social_verified', {}).get('total_passed', 0)
        tokens_social = final_social - initial_social
        
        # Calculate rates
        discovery_rate = tokens_discovered / (actual_duration / 3600)  # per hour
        filter_rate = tokens_filtered / tokens_discovered * 100 if tokens_discovered > 0 else 0
        verification_rate = tokens_verified / tokens_filtered * 100 if tokens_filtered > 0 else 0
        social_rate = tokens_social / tokens_verified * 100 if tokens_verified > 0 else 0
        
        # Log report
        logger.info("="*50)
        logger.info("HYBRID PIPELINE TEST REPORT")
        logger.info("="*50)
        logger.info(f"Test duration: {actual_duration/60:.1f} minutes")
        logger.info(f"Tokens discovered: {tokens_discovered} ({discovery_rate:.1f} per hour)")
        logger.info(f"Tokens passing filter: {tokens_filtered} ({filter_rate:.1f}%)")
        logger.info(f"Tokens passing security: {tokens_verified} ({verification_rate:.1f}%)")
        logger.info(f"Tokens passing social: {tokens_social} ({social_rate:.1f}%)")
        logger.info("="*50)
        
        # Calculate time spent in each stage (if we had more detailed timing info)
        # This would require tracking when tokens enter and exit each stage
        
        # Save report to file
        report = {
            'test_duration_seconds': actual_duration,
            'start_time': start_time,
            'end_time': end_time,
            'tokens': {
                'discovered': tokens_discovered,
                'filtered': tokens_filtered,
                'security_verified': tokens_verified,
                'social_verified': tokens_social
            },
            'rates': {
                'discovery_per_hour': discovery_rate,
                'filter_pass_percentage': filter_rate,
                'security_pass_percentage': verification_rate,
                'social_pass_percentage': social_rate
            },
            'stats_history': stats_history
        }
        
        with open('hybrid_pipeline_report.json', 'w') as f:
            json.dump(report, f, indent=2)
        
        logger.info("Test report saved to hybrid_pipeline_report.json")
        
    except Exception as e:
        logger.error(f"Error generating report: {e}", exc_info=True)

async def main():
    """Run the test"""
    try:
        # Run monitoring for test duration
        await monitor_pipeline()
    except Exception as e:
        logger.error(f"Test error: {e}", exc_info=True)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Test interrupted by user")
    except Exception as e:
        logger.error(f"Unhandled exception: {e}", exc_info=True)