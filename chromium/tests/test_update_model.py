"""ASan/UBSan exercise of the actual production model implementation."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory(prefix='pen-update-model-') as temporary:
    binary = Path(temporary) / 'model'
    subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
        '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
        '-I'+str(ROOT/'chromium/embedder'), str(ROOT/'chromium/embedder/pen_update_model.cc'),
        str(ROOT/'chromium/tests/update_model_test.cc'), '-o', str(binary)], check=True, timeout=90)
    subprocess.run([str(binary)], check=True, timeout=20, env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
