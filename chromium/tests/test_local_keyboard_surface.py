"""Run actual keyboard layout/toggle methods with mocked Views API under sanitizers."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
source = (ROOT/'chromium/embedder/pen_native_keyboard_local.cc').read_text()

def method(name):
    first = source.index('void NativeKeyboard::'+name+'(')
    brace = source.index('{', first)
    depth = 1
    end = brace + 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[first:end]+'\n'

with tempfile.TemporaryDirectory(prefix='keyboard-surface-') as temporary:
    root = Path(temporary)
    (root/'keyboard-surface-methods.inc').write_text(''.join(method(name) for name in
        ('SetLocalLandscape','LayoutLocal','OnWidgetBoundsChanged')))
    binary=root/'surface'
    subprocess.run(['c++','-std=c++17','-O1','-g','-Wall','-Wextra','-Werror',
        '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(root),
        '-I'+str(ROOT/'chromium/embedder'),str(ROOT/'chromium/tests/local_keyboard_surface_test.cc'),
        '-o',str(binary)],check=True,timeout=60)
    subprocess.run([str(binary)],check=True,timeout=20,env=dict(os.environ,
        ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1'))
print('Keyboard-only transform: toggle/resize/narrow bounds and inverse key centers passed; Views boundary mocked')
