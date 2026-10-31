#!/usr/bin/env python3
"""Compile the production policy header reconstructed from the patch series."""
import os
from pathlib import Path
import subprocess
import tempfile

project = Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    for entry in (project / 'chromium/patches/series').read_text().splitlines():
        subprocess.run(['git','apply','--allow-empty','--include=base/memory/pen_memory_policy.h',
                        str(project / 'chromium/patches' / entry)], cwd=root, check=True)
    binary = root / 'policy-test'
    subprocess.run(['c++','-std=c++20','-Wall','-Wextra','-Werror','-O1',
        '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(root),
        str(project/'chromium/tests/pen_memory_policy_test.cc'),'-o',str(binary)], check=True, timeout=30)
    subprocess.run([str(binary)], check=True, timeout=10,
        env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=0',
                 UBSAN_OPTIONS='halt_on_error=1'))
print('Production pen policy/admission ASan/UBSan tests passed')
