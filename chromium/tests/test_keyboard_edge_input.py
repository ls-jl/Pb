"""Run production keyboard edge policies with sanitizers; not device acceptance."""
import os
from pathlib import Path
import subprocess
import tempfile

PROJECT=Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory(prefix='keyboard-edge-test-') as name:
    output=Path(name)/'test'
    subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
        '-fsanitize=address,undefined','-fno-pie','-no-pie','-fno-omit-frame-pointer',
        '-I'+str(PROJECT/'chromium/embedder'),'-I'+str(PROJECT/'chromium/shared'),
        str(PROJECT/'chromium/tests/keyboard_edge_input_test.cc'),
        str(PROJECT/'chromium/embedder/pen_keyboard_edge_contacts.cc'),'-o',str(output)],check=True,timeout=60)
    subprocess.run([str(output)],check=True,timeout=30,env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
