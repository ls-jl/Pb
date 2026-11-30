"""Run actual native controller reply/privacy branches under ASan/UBSan."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
source = (ROOT/'chromium/embedder/pen_native_keyboard_local.cc').read_text()

def block(start, end):
    first = source.index(start)
    return source[first:source.index(end, first)]

with tempfile.TemporaryDirectory(prefix='pen-local-controller-') as temporary:
    root = Path(temporary)
    (root/'local-keyboard-controller.inc').write_text(
        block('bool Sensitive(', '}  // namespace') +
        block('void NativeKeyboard::LocalQueryReady(', 'void NativeKeyboard::InsertLocal('))
    binary = root/'controller'
    subprocess.run(['c++', '-std=c++17', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
        '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-I'+str(root),
        '-I'+str(ROOT/'chromium/input-method'),
        '-I'+str(ROOT/'chromium/embedder'),
        str(ROOT/'chromium/tests/local_keyboard_controller_test.cc'), '-o', str(binary)],
        check=True, timeout=60)
    subprocess.run([str(binary)], check=True, timeout=15,
        env=dict(os.environ, ASAN_OPTIONS='detect_leaks=1:halt_on_error=1', UBSAN_OPTIONS='halt_on_error=1'))
print('Production local keyboard replies: stale-job, previous-session, coalescing, close and password-history guards passed')
