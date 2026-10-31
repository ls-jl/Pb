#!/usr/bin/env python3
"""Real posix_spawn/helper/stop path, no MiniApp or device required."""
import os
from pathlib import Path
import subprocess
import tempfile

PROJECT = Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    (root / 'libexec').mkdir()
    (root / 'var').mkdir(mode=0o700)
    (root / 'browser-supervisor').write_text('''#!/bin/sh
set -eu
trap 'sleep 0.4; exit 0' TERM
fd=closed
if [ -e /proc/$$/fd/500 ]; then fd=leaked; fi
printf '%s\\n%s\\n%s\\n%s\\n' "$1" "${GBM_BACKEND:-unset}" "$CHROMIUM_DIAGNOSTIC_NO_SANDBOX" "$fd" > "$CHROMIUM_VAR_DIR/observed"
while :; do sleep 0.05; done
''')
    (root / 'browser-supervisor').chmod(0o755)
    subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-O2',
        str(PROJECT / 'jsapi/tools/browser-spawn.c'), '-o', str(root / 'libexec/browser-spawn')], check=True)
    sources = PROJECT / 'jsapi/src/jsapi_browser'
    test = root / 'test'
    subprocess.run(['c++', '-std=c++11', '-Wall', '-Wextra', '-Werror', '-O1',
        '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-I' + str(sources),
        str(PROJECT / 'chromium/tests/browser_spawn_test.cc'), str(sources / 'BrowserSpawn.cpp'),
        str(sources / 'BrowserProcessIdentity.cpp'), '-o', str(test)], check=True)
    subprocess.run([str(test), str(root)], check=True, timeout=15,
        env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
print('Browser spawn: isolated environment, closed inherited FDs, private state, asynchronous owned stop passed')
