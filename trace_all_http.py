import sys
import builtins

# Intercept ALL HTTP libraries
original_import = builtins.__import__

def traced_import(name, *args, **kwargs):
    if name in ['requests', 'aiohttp', 'urllib', 'urllib.request', 'httpx']:
        print(f"🔍 HTTP LIBRARY IMPORTED: {name}")
        import traceback
        traceback.print_stack()
    return original_import(name, *args, **kwargs)

builtins.__import__ = traced_import

# Now try importing start_bot
import start_bot
