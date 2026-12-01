"""Production internal-page presentation and renderer methods; fake DOM/IPC.

Exercises navigation coalescing and document-bound text updates under ASan/UBSan.
Not a renderer, accessibility or device integration test.
"""
import os
from pathlib import Path
import subprocess
import tempfile

from test_mpp_video_encoder_rates import method

root = Path(__file__).resolve().parents[2]
embedder = root / 'chromium/embedder'
source = (embedder / 'pen_internal_page.cc').read_text()
fixture = Path(__file__).with_name('internal_page_fixture.cc').read_text()
for placeholder, signature in (
    ('PRODUCTION_PRESENT', 'void InternalPage::Present('),
    ('PRODUCTION_UPDATE', 'void InternalPage::UpdateRows('),
    ('PRODUCTION_LOADED', 'void InternalPage::DidStopLoading('),
):
    fixture = fixture.replace(placeholder, method(source, signature))
receiver = method((embedder / 'pen_main_delegate.cc').read_text(), 'void UpdateInternalRows(')
fixture = fixture.replace('PRODUCTION_RECEIVER', receiver)
with tempfile.TemporaryDirectory(prefix='pen-internal-page-') as temporary:
    path = Path(temporary) / 'fixture.cc'
    binary = Path(temporary) / 'fixture'
    path.write_text(fixture)
    subprocess.run(['c++', '-std=c++20', '-Wall', '-Wextra', '-Werror', '-O1', '-g',
                    '-fsanitize=address,undefined', '-fno-pie', '-no-pie', str(path),
                    '-o', str(binary)], check=True, timeout=60)
    subprocess.run([str(binary)], check=True, timeout=15, env=dict(os.environ,
                   ASAN_OPTIONS='halt_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
print('Actual internal presentation: loading/progress updates do not navigate; '
      'structural changes reload, action callbacks refresh, stale/non-internal documents rejected')
