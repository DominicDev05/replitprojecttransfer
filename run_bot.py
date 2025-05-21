#!/usr/bin/env python3
"""
Token Discovery Bot Runner

Simple script to start the unified token discovery bot.
"""

import os
import asyncio
from launch_unified_discovery import main

if __name__ == "__main__":
    # Run the discovery bot
    asyncio.run(main())