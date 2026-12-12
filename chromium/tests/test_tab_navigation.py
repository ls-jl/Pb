"""Execute actual popup admission, adoption and tab departure under sanitizers."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from test_mpp_video_encoder_rates import method

ROOT=Path(__file__).resolve().parents[2]


class TabNavigation(unittest.TestCase):
    def test_actual_routing_queue_departure_cancel_and_navigation_metadata(self):
        source=(ROOT/'chromium/embedder/pen_tab_lifecycle.cc').read_text()
        code=Path(__file__).with_name('tab_navigation_fixture.cc').read_text()
        methods={
            'PRODUCTION_REQUEST':'struct TabOpenRequest ',
            'PRODUCTION_OPEN':'content::WebContents* Window::OpenURLFromTab(',
            'PRODUCTION_INHERITED_OPEN':'content::WebContents* Window::OpenURLWithSiteMode(',
            'PRODUCTION_POST':'void Window::PostTabChange(',
            'PRODUCTION_CHANGE':'void Window::RequestTabChange(',
            'PRODUCTION_BEFORE':'void Window::BeforeUnloadFired(',
            'PRODUCTION_CLOSED':'void Window::CloseContents(',
            'PRODUCTION_APPLY':'void Window::ApplyTabChange(',
            'PRODUCTION_CAN_STAGE':'bool Window::CanStageDeferredPopup(',
            'PRODUCTION_ARM':'bool Window::ArmDeferredPopup(',
            'PRODUCTION_ADD':'content::WebContents* Window::AddNewContents(',
            'PRODUCTION_CANCEL':'void Window::CancelDeferredPopup(',
            'PRODUCTION_PRESENT':'void Window::PresentDeferredPopup(',
            'PRODUCTION_BEGIN_NAV':'void Window::DidStartNavigation(',
            'PRODUCTION_OBSERVER':'void Window::DeferredPopupObserver::DidFinishNavigation(',
        }
        for name,signature in methods.items():
            code=code.replace(name,method(source,signature)+(';' if name=='PRODUCTION_REQUEST' else ''))
        menus=(ROOT/'chromium/embedder/pen_window_tabs.cc').read_text()
        code=code.replace('PRODUCTION_OVERRIDE',method(menus,'bool Window::IsWebContentsCreationOverridden('))
        code=code.replace('PRODUCTION_SITE_MODE',method(menus,'SiteMode Window::EffectiveSiteMode('))
        glib=subprocess.check_output(['pkg-config','--cflags','--libs','glib-2.0'],text=True).split()
        with tempfile.TemporaryDirectory(prefix='pen-tab-navigation-') as directory:
            path=Path(directory)/'test.cc';binary=path.with_suffix('');path.write_text(code)
            subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(ROOT/'chromium/embedder'),
                str(path),str(ROOT/'chromium/embedder/pen_tab_departure.cc'),
                str(ROOT/'chromium/embedder/pen_internal_history.cc'),
                str(ROOT/'chromium/embedder/pen_preferences.cc'),*glib,
                '-o',str(binary)],check=True,timeout=60)
            subprocess.run([str(binary)],check=True,timeout=10,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))


if __name__=='__main__':unittest.main()
