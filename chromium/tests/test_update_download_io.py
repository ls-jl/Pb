"""ASan/UBSan actual production disk and finish/cancel code, no device/network.

POSIX files are real owned host temp files. Only statvfs/IO failures and the
Chromium callback/task boundary are injectable; no copied download state machine.
"""
import os
from pathlib import Path
import subprocess
import tempfile
from test_local_keyboard_press import block_end

ROOT = Path(__file__).resolve().parents[2]
production = (ROOT / 'chromium/embedder/pen_update_download.cc').read_text()
fixture = (ROOT / 'chromium/tests/update_download_io_test.cc').read_text()
for marker, signature in {
    'PRODUCTION_DISK': 'struct UpdateDownload::Disk {',
    'PRODUCTION_FINISH': 'void UpdateDownload::Finish(',
    'PRODUCTION_CANCEL': 'void UpdateDownload::Cancel(',
    'PRODUCTION_DESTRUCTOR': 'UpdateDownload::~UpdateDownload()',
}.items():
    start = production.index(signature)
    end = block_end(production, production.index('{', start))
    fixture = fixture.replace(marker, production[start:end] + (';' if marker == 'PRODUCTION_DISK' else ''))

with tempfile.TemporaryDirectory(prefix='pen-download-io-test-') as temporary:
    source = Path(temporary) / 'io.cc'
    source.write_text(fixture)
    binary = Path(temporary) / 'io'
    subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
        '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
        '-I' + str(ROOT / 'chromium/embedder'), str(source),
        str(ROOT / 'chromium/embedder/pen_update_model.cc'),
        str(ROOT / 'chromium/embedder/pen_update_sources.cc'),
        str(ROOT / 'chromium/embedder/pen_update_resume.cc'), '-lcrypto', '-o', str(binary)], check=True, timeout=90)
    subprocess.run([str(binary)], check=True, timeout=20, env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
