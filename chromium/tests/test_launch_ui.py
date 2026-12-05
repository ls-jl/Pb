"""Exercise the production diagnostics command wire under sanitizers."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory(prefix='pen-launch-ui-') as folder:
    binary = Path(folder) / 'test'
    subprocess.run(['c++', '-std=c++11', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
        '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-I'+str(ROOT/'chromium/shared'),
        str(ROOT/'chromium/tests/launch_ui_test.cc'), '-o', str(binary)], check=True, timeout=60)
    subprocess.run([str(binary)], check=True, timeout=20, env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
print('Diagnostics UI wire: bounded commands, session/request identities, malformed and arbitrary actions passed')
