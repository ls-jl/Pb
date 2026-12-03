"""Real download directory syscalls and ownership checks under sanitizers."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory(prefix='download-files-test-') as folder:
    output=Path(folder)/'test'
    subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
        '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(ROOT/'chromium/embedder'),
        str(ROOT/'chromium/embedder/pen_download_files.cc'),str(ROOT/'chromium/tests/download_files_test.cc'),
        '-o',str(output)],check=True,timeout=60)
    subprocess.run([str(output)],check=True,timeout=15,env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
print('Real download files: confinement, links, inode swaps, locks, collision and deletion passed')
