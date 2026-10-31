#!/usr/bin/env python3
"""Exercise the runtime's actual stop helper, including an unreaped leader."""
import subprocess
from pathlib import Path

source = (Path(__file__).resolve().parents[1] / 'runtime/run.sh').read_text()
function = source[source.index('stop_group() {'):source.index('\ncleanup() {')]
for command in ("setsid sleep 30 &", "setsid sh -c 'sleep 30 & wait' &", "setsid true &"):
    script = f'''set -eu
{function}
{command}
owned=$!
sleep 0.1
stop_group "$owned"
if kill -0 -"$owned" 2>/dev/null; then exit 4; fi
'''
    result = subprocess.run(['sh', '-c', script], capture_output=True, text=True, timeout=9)
    assert result.returncode == 0, (command, result.returncode, result.stderr)
print('production process-group cleanup: live leader, children and zombie leader pass')
