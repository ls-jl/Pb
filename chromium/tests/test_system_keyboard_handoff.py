"""Run verbatim production handoff methods at mocked Chromium boundaries.

No engine build, SDK mutation or device access. JSON transport, native IME,
Views, time and task dispatch are fakes; queue/edit/mode logic is production.
"""
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
METHODS = {
    'pen_native_keyboard.cc': ('OpenSystem', 'OnOpened', 'Poll', 'OnReply',
                               'ApplyNext', 'Verify', 'EndSystem', 'Finish'),
    'pen_native_keyboard_local.cc': ('SuspendLocal', 'LocalSnapshotCurrent',
                                    'ResumeLocal', 'CloseLocal', 'LocalQueryReady'),
}


def extract(source, names):
    starts = list(re.finditer(r'^(?:void|bool) NativeKeyboard::(\w+)\(', source, re.M))
    blocks = {}
    for index, match in enumerate(starts):
        end = starts[index + 1].start() if index + 1 < len(starts) else source.rindex('}  // namespace pen')
        blocks[match[1]] = source[match.start():end]
    return '\n'.join(blocks[name] for name in names)


with tempfile.TemporaryDirectory(prefix='pen-system-handoff-') as directory:
    temporary = Path(directory)
    (temporary/'system-keyboard-methods.inc').write_text('\n'.join(
        extract((ROOT/'chromium/embedder'/name).read_text(), methods)
        for name, methods in METHODS.items()))
    binary = temporary/'handoff-test'
    subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
        '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-fno-pie', '-no-pie',
        '-I'+str(temporary), '-I'+str(ROOT/'chromium/embedder'),
        '-I'+str(ROOT/'chromium/input-method'),
        str(ROOT/'chromium/tests/system_keyboard_handoff_test.cc'),
        str(ROOT/'chromium/embedder/pen_keyboard_queue.cc'),
        str(ROOT/'chromium/embedder/pen_local_keyboard_modes.cc'), '-o', str(binary)],
        check=True, timeout=90)
    subprocess.run([str(binary)], check=True, timeout=20,
        env=dict(os.environ, ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',
                 UBSAN_OPTIONS='halt_on_error=1:print_stacktrace=1'))
print('Production system handoff methods passed under ASan/UBSan; Chromium ABI/device behavior remains unqualified')
