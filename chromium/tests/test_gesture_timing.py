"""Production native gesture bridge timing, no Weston/device or fabricated engine."""
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory(prefix='pen-gesture-timing-') as scratch:
    output = Path(scratch)/'test'
    flags = shlex.split(subprocess.check_output(['pkg-config', '--cflags', '--libs', 'glib-2.0'], text=True))
    subprocess.run(['cc', '-std=c11', '-D_POSIX_C_SOURCE=200809L', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
        '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
        str(root/'chromium/platform/pen-gesture.c'), str(root/'chromium/platform/browser-touch-gesture.c'),
        str(root/'chromium/tests/pen-gesture-test.c'), *flags, '-lm', '-o', str(output)], check=True, timeout=60)
    subprocess.run([output], check=True, timeout=15, env=dict(os.environ,
        ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
