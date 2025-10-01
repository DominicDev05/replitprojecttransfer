"""
Global Telegram Send Tracer

Provides traceback logging for every Telegram message send in the codebase.
Writes to /tmp/telegram_trace.log since stdout/stderr may be redirected to /dev/null.
"""
import traceback
import inspect
import os
from datetime import datetime

TRACE_LOG_FILE = "/tmp/telegram_trace.log"

def debug_trace():
    """
    Trace Telegram send with full stack including caller info.
    Automatically extracts file and function name from call site.
    Writes to /tmp/telegram_trace.log to survive stdout/stderr redirection.
    """
    frame = inspect.currentframe().f_back
    func_name = frame.f_code.co_name
    file_name = os.path.basename(frame.f_code.co_filename)
    stack = "".join(traceback.format_stack(limit=5))
    
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    trace_msg = f"\n[{timestamp}] 🚨 TELEGRAM SEND TRACED [{file_name}/{func_name}] 🚨\n{stack}\n"
    
    # Write to log file (append mode, create if not exists)
    with open(TRACE_LOG_FILE, "a") as f:
        f.write(trace_msg)
    
    # Also print (for when stdout is available)
    print(trace_msg)
