"""Execute the actual native canvas view with bounded Views/animation seams."""
from pathlib import Path
import os
import subprocess
import tempfile
from test_local_keyboard_press import block_end

ROOT=Path(__file__).resolve().parents[2]
source=(ROOT/'chromium/embedder/pen_window.cc').read_text()
start=source.index('class PageCanvasView final')
body=source[start:block_end(source,source.index('{',start))]+';\n'
with tempfile.TemporaryDirectory(prefix='pb-page-canvas-view-') as temporary:
    directory=Path(temporary)
    (directory/'actual-canvas.inc').write_text(body)
    binary=directory/'test'
    subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
        '-fsanitize=address,undefined','-fno-pie','-no-pie',
        '-I'+str(directory),'-I'+str(ROOT/'chromium/embedder'),'-I'+str(ROOT/'chromium/shared'),
        str(ROOT/'chromium/tests/page_canvas_view_fixture.cc'),'-o',str(binary)],check=True,timeout=60)
    subprocess.run([str(binary)],check=True,timeout=15,env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
