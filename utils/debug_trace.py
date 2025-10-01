"""
Global Telegram Send Tracer

Provides traceback logging for every Telegram message send in the codebase.
"""
import traceback
import inspect
import os

def debug_trace():
    """
    Trace Telegram send with full stack including caller info.
    Automatically extracts file and function name from call site.
    """
    frame = inspect.currentframe().f_back
    func_name = frame.f_code.co_name
    file_name = os.path.basename(frame.f_code.co_filename)
    stack = "".join(traceback.format_stack(limit=5))
    print(f"\n🚨 TELEGRAM SEND TRACED [{file_name}/{func_name}] 🚨\n{stack}\n")
