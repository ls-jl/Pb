"""Exercise actual upload-picker file operations under ASan/UBSan."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory(prefix='upload-files-test-') as folder:
    output = Path(folder) / 'test'
    subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
        '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-I'+str(ROOT/'chromium/embedder'),
        str(ROOT/'chromium/embedder/pen_upload_files.cc'),
        str(ROOT/'chromium/tests/upload_files_test.cc'), '-o', str(output)], check=True, timeout=60)
    subprocess.run([str(output)], check=True, timeout=20, env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
print('Upload picker filesystem: single/multiple files, recursive folder identity, hidden/Unicode files, links, cancellation, depth/count bounds and replacements passed')
