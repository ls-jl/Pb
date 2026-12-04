"""Run the production read-only startup preference under sanitizers."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory(prefix='pen-startup-test-') as folder:
    binary = Path(folder) / 'test'
    subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
        '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
        '-I'+str(ROOT/'chromium/embedder'), '-I'+str(ROOT/'chromium/shared'),
        str(ROOT/'chromium/tests/startup_preference_test.cc'), '-lsqlite3', '-o', str(binary)], check=True, timeout=60)
    subprocess.run([str(binary)], check=True, timeout=20, env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
print('Startup preference: missing/default, Profile isolation, WAL, damaged database, invalid value/schema, symlinks and orphaned state passed')
