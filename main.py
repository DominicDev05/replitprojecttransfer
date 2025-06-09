#!/usr/bin/env python3
"""
Solana Token Discovery Bot - Entry Point
"""

import os
import sys
import subprocess

# Simple WSGI app for gunicorn
def application(environ, start_response):
    status = '200 OK'
    headers = [('Content-type', 'text/plain')]
    start_response(status, headers)
    return [b'Solana Token Discovery Bot is running']

app = application

# Start the bot when this module is imported
try:
    subprocess.Popen([sys.executable, "start_bot.py"])
except Exception:
    pass