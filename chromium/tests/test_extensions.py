"""ASan/UBSan exercise of the actual native facade, with a test-only runtime."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory(prefix='pen-extensions-') as temporary:
    binary = Path(temporary) / 'extensions'
    subprocess.run(['c++', '-std=c++17', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
        '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
        '-I'+str(ROOT/'chromium/embedder'), str(ROOT/'chromium/embedder/pen_extensions.cc'),
        str(ROOT/'chromium/tests/pen_extensions_test.cc'), '-o', str(binary)],
        check=True, timeout=90)
    subprocess.run([str(binary)], check=True, timeout=20, env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))

# Source-only, no ADB or upstream SDK. Keep the permission-registration and
# diagnostic-oracle regressions in the ordinary suite, not just manual trials.
for name in ('test_extension_permission_registration.py',
             'test_extension_fixture_http.py', 'test_extension_headless_device_trial.py'):
    subprocess.run([sys.executable, str(ROOT / 'chromium/tests' / name)],
                   check=True, timeout=90)
