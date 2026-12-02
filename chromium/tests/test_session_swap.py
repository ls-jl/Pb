"""Test the production swap owner without enabling host kernel swap."""
import os
from pathlib import Path
import subprocess
import tempfile

root=Path(__file__).resolve().parents[2]
cache=Path.home()/'.cache'
with tempfile.TemporaryDirectory(prefix='pb-session-swap-',dir=cache) as temp:
    binary=Path(temp)/'test'
    subprocess.run(['c++','-std=c++17','-O1','-g','-Wall','-Wextra','-Werror',
        '-fsanitize=address,undefined','-fno-pie','-no-pie','-pthread',
        str(root/'chromium/tests/session_swap_test.cc'),'-o',str(binary)],check=True,timeout=90)
    subprocess.run([str(binary),temp],check=True,timeout=30,env=dict(os.environ,
        ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
