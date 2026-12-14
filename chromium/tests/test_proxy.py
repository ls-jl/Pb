# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Production endpoint/preferences tests, plus explicit routing integration checks.

The sanitizer fixture uses real GLib parsing; Chromium network transport is not
emulated or certified by these host checks. ARM64 checks use pinned net headers.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from test_mpp_video_encoder_rates import method

ROOT=Path(__file__).resolve().parents[2]
EMBEDDER=ROOT/'chromium/embedder'

class ProxyTests(unittest.TestCase):
    def test_production_probe_results_and_teardown_with_mocked_transport(self):
        source=(EMBEDDER/'pen_proxy_test.cc').read_text()
        fixture=(ROOT/'chromium/tests/proxy_test_result_test.cc').read_text()
        fixture=fixture.replace('PRODUCTION_DOWNLOADED',method(source,'void ProxyTest::Downloaded('))
        fixture=fixture.replace('PRODUCTION_FINISH',method(source,'void ProxyTest::Finish('))
        with tempfile.TemporaryDirectory(prefix='pb-proxy-probe-') as folder:
            unit=Path(folder)/'test.cc';unit.write_text(fixture);binary=Path(folder)/'test'
            subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie',str(unit),'-o',str(binary)],check=True,timeout=60)
            subprocess.run([str(binary)],check=True,timeout=10,env=dict(os.environ,
                ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))

    def test_probe_is_explicit_bounded_and_cancelled_on_navigation(self):
        source=(EMBEDDER/'pen_proxy_test.cc').read_text()
        for required in ('https://ipinfo.io/json','base::Seconds(7)','base::Seconds(12)',
                         'base::Seconds(10)','16*1024','kOmit','kError','do_not_prompt_for_login=true',
                         'params->initial_proxy_config=net::ProxyConfigWithAnnotation(config,kTraffic)',
                         'CreateTCPConnectedSocket','CreateTransient()'):
            self.assertIn(required,source)
        self.assertNotIn('CreateDirect',source)
        self.assertNotIn('LOG(',source)
        self.assertNotIn('WriteFile',source)
        menus=(EMBEDDER/'pen_window_menus.cc').read_text() + (EMBEDDER/'pen_window_internal.cc').read_text() + (EMBEDDER/'pen_window_session.cc').read_text()
        for signature in ('void Window::ClosePanel(','void Window::ShowPanel(',
                          'void Window::ChangePreference(','bool Window::BeginRestart(','void Window::Exit('):
            self.assertIn('proxy_test_.reset()',method(menus,signature))
        self.assertIn('AcceptPanelReply(epoch)',method(menus,'void Window::TestProxy('))

    def test_production_settings_confirmation_and_save_races(self):
        source=(EMBEDDER/'pen_window_menus.cc').read_text() + (EMBEDDER/'pen_window_internal.cc').read_text() + (EMBEDDER/'pen_window_session.cc').read_text()
        wrapper='void Window::ChangePreference('+source.split('void Window::ChangePreference(',1)[1].split('void Window::TestProxy(',1)[0]
        with tempfile.TemporaryDirectory(prefix='pb-proxy-settings-') as folder:
            (Path(folder)/'proxy_settings_method.inc').write_text(wrapper)
            binary=Path(folder)/'test'
            flags=subprocess.check_output(['pkg-config','--cflags','--libs','glib-2.0'],text=True).split()
            subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+folder,'-I'+str(EMBEDDER),
                str(ROOT/'chromium/tests/proxy_settings_test.cc'),str(EMBEDDER/'pen_preferences.cc'),
                *flags,'-o',str(binary)],check=True,timeout=60)
            subprocess.run([str(binary)],check=True,timeout=10,env=dict(os.environ,
                ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))

    def test_production_policy_lifecycle_with_mocked_transport(self):
        def without_includes(text):
            return '\n'.join(line for line in text.splitlines() if not line.startswith('#include'))
        fixture='#include "proxy_config_boundary.h"\n'+without_includes((EMBEDDER/'pen_proxy_config.h').read_text())
        fixture+='\n'+without_includes((EMBEDDER/'pen_proxy_config.cc').read_text())
        fixture+='\n'+(ROOT/'chromium/tests/proxy_config_test.cc').read_text()
        with tempfile.TemporaryDirectory(prefix='pb-proxy-policy-') as folder:
            unit=Path(folder)/'test.cc';unit.write_text(fixture);binary=Path(folder)/'test'
            flags=subprocess.check_output(['pkg-config','--cflags','--libs','glib-2.0'],text=True).split()
            subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(EMBEDDER),
                '-I'+str(ROOT/'chromium/tests'),str(unit),str(EMBEDDER/'pen_preferences.cc'),
                *flags,'-o',str(binary)],check=True,timeout=60)
            subprocess.run([str(binary)],check=True,timeout=10,env=dict(os.environ,
                ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))

    def test_endpoint_preferences_and_warnings(self):
        with tempfile.TemporaryDirectory(prefix='pb-proxy-') as folder:
            binary=Path(folder)/'test'
            flags=subprocess.check_output(['pkg-config','--cflags','--libs','glib-2.0'],text=True).split()
            subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(EMBEDDER),
                str(ROOT/'chromium/tests/proxy_endpoint_test.cc'),str(EMBEDDER/'pen_preferences.cc'),
                str(EMBEDDER/'pen_strings.cc'),*flags,'-o',str(binary)],check=True,timeout=60)
            subprocess.run([str(binary)],check=True,timeout=10,env=dict(os.environ,
                ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))

    def test_profile_and_isolated_network_wiring(self):
        client=(EMBEDDER/'pen_browser_client.cc').read_text()
        self.assertIn('static_cast<BrowserContext*>(context)->ConfigureProxy(params);',client)
        context=(EMBEDDER/'pen_browser_context.cc').read_text()
        self.assertLess(context.index('proxy_config_ = std::make_shared<ProfileProxyConfig>'),
                        context.index('downloads_=std::make_unique<Downloads>'))
        self.assertIn('proxy_config_->SetPreferences(preferences_);',context)
        for name in ('pen_downloads.cc','pen_window.cc','pen_window_store.cc'):
            self.assertIn('->proxy_config()', (EMBEDDER/name).read_text(),name)
        for name in ('pen_service_network.cc','pen_catalog_network.cc'):
            source=(EMBEDDER/name).read_text()
            self.assertIn('proxy_service_(std::move(proxy))',source)
            self.assertIn('proxy_service_->RemoveObserver(this)',source)
            self.assertIn('proxy_service_->GetLatestProxyConfig',source)
            self.assertIn('proxy_service_->AddObserver(this)',source)
        network=(EMBEDDER/'pen_service_network.cc').read_text()
        self.assertIn('routes_.end() || !DirectProxy()',network)

    def test_settings_are_native_document_bound_and_do_not_reload(self):
        source=(EMBEDDER/'pen_window_menus.cc').read_text() + (EMBEDDER/'pen_window_internal.cc').read_text() + (EMBEDDER/'pen_window_session.cc').read_text()
        self.assertIn('{Panel::kProxy,"settings/proxy"}',source)
        self.assertIn('{"proxy_mode","settings/proxy/mode",false}',source)
        wrapper=source.split('void Window::ChangePreference(',1)[1].split('void Window::SavePreference(',1)[0]
        self.assertIn('proxy_saving_ || global',wrapper)
        self.assertIn('manual && !endpoint->loopback',wrapper)
        self.assertIn('endpoint->encrypted?"proxy_tls_warning":"proxy_plain_warning"',wrapper)
        self.assertIn('AcceptPanelReply(epoch)',wrapper)
        self.assertNotIn('Reload(',wrapper)
        self.assertNotIn('LOG(',wrapper)
        self.assertNotIn('SetSetting(',wrapper)

if __name__=='__main__':unittest.main()
