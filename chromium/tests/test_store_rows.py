"""Extension store rows: the production Window::BuildStoreRows under ASan/UBSan.

Catalogue, Views and Content are mocked (store_rows_fixture.cc); the page's
CSS rendering is covered by test_internal_page.py, not here.
"""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
EMBEDDER = ROOT / 'chromium/embedder'
TESTS = ROOT / 'chromium/tests'

source = (EMBEDDER / 'pen_window_store.cc').read_text()
start = source.index('std::vector<InternalPageRow> Window::BuildStoreRows() {')
end = source.index('void Window::DownloadStorePackage() {')
with tempfile.TemporaryDirectory(prefix='pb-store-rows-') as folder:
    (Path(folder) / 'store_rows_method.inc').write_text(source[start:end])
    binary = Path(folder) / 'test'
    subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                    # Production keeps its one-line guard style (built with clang).
                    '-Wno-misleading-indentation',
                    '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-I' + folder, '-I' + str(ROOT / 'chromium/embedder'),
                    str(TESTS / 'store_rows_fixture.cc'), '-o', str(binary)], check=True, timeout=300)
    subprocess.run([str(binary)], check=True, timeout=15, env=dict(
        os.environ, ASAN_OPTIONS='halt_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
