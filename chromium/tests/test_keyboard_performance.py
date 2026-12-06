"""Check the bounded production timing accumulator, not device latency."""
from pathlib import Path
import os
import subprocess
import tempfile
P=Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory(prefix='pb-keyboard-performance-') as temporary:
 binary=Path(temporary)/'test'
 subprocess.run(['c++','-std=c++17','-O1','-g','-Wall','-Wextra','-Werror',
  '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(P/'chromium/embedder'),
  str(P/'chromium/tests/keyboard_performance_test.cc'),'-o',str(binary)],check=True)
 subprocess.run([str(binary)],check=True,env=dict(os.environ,
  ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1'))
print('Production keyboard timing histogram/reset/disabled scope passed ASan/UBSan')
