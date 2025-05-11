"""
Test script to check if the hybrid pipeline can be imported correctly
"""
import traceback
import logging

logging.basicConfig(level=logging.INFO)

try:
    from hybrid_token_pipeline import HybridPipeline
    print('HybridPipeline class imported successfully')
except Exception as e:
    print(f'Error: {str(e)}')
    traceback.print_exc()