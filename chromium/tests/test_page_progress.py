"""Execute actual native loading callbacks, initialization and toolbar layout.

Views, compositor layers and WebContents are mocks; not pixel/device acceptance.
"""
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import unittest
from test_mpp_video_encoder_rates import method

ROOT=Path(__file__).resolve().parents[2]


def fixture():
    window=(ROOT/'chromium/embedder/pen_window.cc').read_text()
    controls=(ROOT/'chromium/embedder/pen_chrome_controls.cc').read_text()
    init_start=window.index('  progress_ = root->AddChildView(')
    init=window[init_start:window.index('  dismiss_ = root->AddChildView(',init_start)]
    reset=method(window,'void Window::CreateContents(')
    reset=reset[reset.index('{')+1:reset.index('  tab_departure_.Cancel();')]
    code=Path(__file__).with_name('page_progress_fixture.cc').read_text()
    cancel=method((ROOT/'chromium/embedder/pen_window_toolbar.cc').read_text(),
                  'void Window::CancelToolbarVisibility(')
    for name,value in {
        'PRODUCTION_LAYOUT':method(window,'void Layout(views::View* host) override'),
        'PRODUCTION_STYLE':method(controls,'void StylePageProgress('),
        'PRODUCTION_INIT':init,'PRODUCTION_RESET':reset,
        'PRODUCTION_CALLBACKS':cancel+'\n'+'\n'.join(method(window,signature) for signature in (
            'void Window::LoadProgressChanged(', 'void Window::DidStartLoading()',
            'void Window::DidStopLoading()')),
    }.items():
        assert code.count(name)==1
        code=code.replace(name,value)
    return code


class PageProgress(unittest.TestCase):
    def run_fixture(self,mutation=None):
        code=fixture()
        if mutation:
            old,new=mutation
            self.assertIn(old,code)
            code=code.replace(old,new,1)
        with tempfile.TemporaryDirectory(prefix='pen-page-progress-') as temporary:
            source=Path(temporary)/'test.cc';binary=source.with_suffix('')
            source.write_text(code)
            subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie',
                '-I'+str(ROOT/'chromium/embedder'),'-I'+str(ROOT/'chromium/shared'),
                str(source),'-o',str(binary)],check=True,timeout=60)
            result=subprocess.run([str(binary)],capture_output=True,text=True,timeout=10,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
            self.assertEqual(result.returncode,-signal.SIGABRT if mutation else 0,result.stdout+result.stderr)

    def test_actual_layer_geometry_and_loading_lifecycle(self):
        self.run_fixture()

    def test_unlayered_progress_is_rejected(self):
        self.run_fixture(('progress->SetPaintToLayer();',''))

    def test_late_progress_cannot_resurrect_stopped_load(self):
        self.run_fixture(('contents_->IsLoading() && progress < 1','progress < 1'))

    def test_progress_cannot_escape_the_capsule(self):
        self.run_fixture(('Rect(capsule.progress)','UiRect{0,0,geometry.width,kPageProgressHeight}'))


if __name__=='__main__':unittest.main()
