"""Actual navigation/persistence methods with deterministic fake IO/timers.

Database integration is covered separately by browser_store_test.cc. This fixture
does not claim real Content, Views, shutdown or hardware acceptance.
"""
import os
from pathlib import Path
import subprocess
import tempfile
from test_mpp_video_encoder_rates import method

ROOT = Path(__file__).resolve().parents[2]
window = (ROOT / 'chromium/embedder/pen_window.cc').read_text() + (ROOT/'chromium/embedder/pen_window_tabs.cc').read_text() + (ROOT/'chromium/embedder/pen_window_session.cc').read_text()
store = (ROOT / 'chromium/embedder/pen_browser_store.cc').read_text()
header = (ROOT / 'chromium/embedder/pen_browser_store.h').read_text()
code = Path(__file__).with_name('navigation_persistence_fixture.cc').read_text()
for token, signature in {
    'ACTUAL_NAVIGATION': 'void Window::DidFinishNavigation(',
    'ACTUAL_CAPTURE': 'void Window::CaptureTab(',
    'ACTUAL_PERSIST': 'void Window::Persist(',
    'ACTUAL_SCHEDULE': 'void Window::SchedulePersist(',
    'ACTUAL_QUEUE_VISIT': 'void Window::QueueVisit(',
    'ACTUAL_TITLE': 'void Window::TitleWasSet(',
}.items():
    code = code.replace(token, method(window, signature))
code = code.replace('ACTUAL_VISIT_CLASS', method(header, 'class NavigationVisit {') + ';')
destructor = store.index('NavigationVisit::~NavigationVisit()')
code = code.replace('ACTUAL_VISIT_QUEUE',
    method(store, 'NavigationVisit::NavigationVisit(') + '\n' +
    store[destructor:store.index(';', destructor) + 1] + '\n' +
    method(store, 'bool NavigationVisit::Queue('))
code = code.replace('ACTUAL_VISIT_WRITE', method(store, 'bool NavigationVisit::Write('))

with tempfile.TemporaryDirectory(prefix='navigation-persistence-') as temporary:
    source = Path(temporary) / 'fixture.cc'
    binary = Path(temporary) / 'fixture'
    source.write_text(code)
    subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                    '-pthread', '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                    '-I'+str(ROOT / 'chromium/embedder'), str(ROOT / 'chromium/embedder/pen_internal_history.cc'),
                    str(source), '-o', str(binary)], check=True, timeout=60)
    subprocess.run([str(binary)], check=True, timeout=15, env=dict(os.environ,
                   ASAN_OPTIONS='halt_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
print('Actual navigation/session coalescing and visit ownership; Content/Views/IO/database boundaries mocked')
