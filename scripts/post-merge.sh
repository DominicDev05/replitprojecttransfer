#!/bin/bash
set -e

pip install -q --no-input -r requirements.txt 2>/dev/null || true

python -c "
import py_compile, sys
files = ['entry_gates.py', 'pumpfun_security_gate.py', 'berlin_hourly_scheduler.py',
         'bullish_pattern_detector.py', 'main.py', 'start_bot.py', 'models.py']
for f in files:
    try:
        py_compile.compile(f, doraise=True)
    except py_compile.PyCompileError as e:
        print(f'COMPILE ERROR: {f}: {e}', file=sys.stderr)
        sys.exit(1)
print('All files compile OK')
"
