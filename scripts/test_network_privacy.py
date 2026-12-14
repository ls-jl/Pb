# Copyright (c) 2026 ls-jl.
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#
# 本文件是 Pb 项目的一部分。
# 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
#
# This file is part of Pb.
# Choose GNU AGPL version 3 only, or separate written authorization
# from the applicable rightsholder(s), limited to the rights expressly granted.
#
# 第三方材料仍适用其原有许可。
# Third-party materials remain under their respective licenses.
"""Source-boundary regression checks, not a packet-capture or legal certification."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'chromium/tests'))
from test_mpp_video_encoder_rates import method


class NetworkPrivacy(unittest.TestCase):
    def read(self, name):
        return (ROOT/'chromium/embedder'/name).read_text()

    def test_cookie_and_redirect_boundaries(self):
        for name in ('pen_service_network.cc','pen_catalog_network.cc','pen_proxy_test.cc'):
            with self.subTest(name=name):
                text = self.read(name)
                self.assertIn('CredentialsMode::kOmit', text)
                self.assertIn('RedirectMode::kError', text)
                self.assertIn('enable_referrers', text)
                self.assertIn('GetCertVerifierParams', text)
                self.assertNotIn('IGNORE_CERT', text)
                self.assertNotIn('CredentialsMode::kInclude', text)

    def test_token_destination(self):
        text = self.read('pen_service_network.cc')
        allowed = method(text, 'bool ServiceNetwork::Allowed(')
        for value in ('SchemeIs("https")','443','has_username()', 'has_password()', 'has_query()', 'has_ref()', '"/api/logs"'):
            self.assertIn(value, allowed)
        create = method(text, 'std::unique_ptr<network::SimpleURLLoader> ServiceNetwork::CreateLoader(')
        self.assertIn('method != "POST"', create)
        self.assertIn('Allowed(url, method)', create)
        self.assertNotIn('Authorization', self.read('pen_catalog_network.cc'))
        self.assertNotIn('Authorization', self.read('pen_proxy_test.cc'))

    def test_launcher_upload_is_separate_tls_client(self):
        text = (ROOT/'chromium/runtime/pen-launch-diag.cc').read_text()
        for value in ('https://cdn.ls-jl.cn/api/logs', 'OPT(PROTOCOLS,long(CURLPROTO_HTTPS))',
                      'OPT(FOLLOWLOCATION,0L)', 'OPT(SSL_VERIFYPEER,1L)',
                      'OPT(SSL_VERIFYHOST,2L)', 'OPT(XFERINFOFUNCTION,&progress)',
                      'readSmall(c.path,37,true)!=c.epoch'):
            self.assertIn(value, text)
        self.assertNotIn('OPT(COOKIE', text)
        self.assertNotIn('OPT(REFERER', text)

    def test_direct_probe_is_visible_and_cancellable(self):
        text = self.read('pen_portal.cc')
        self.assertIn('CreateDirect()', text)
        self.assertIn('if(!enabled_ || stopped_', text)
        self.assertIn('ResetProbe()', method(text, 'void Portal::SetEnabled('))
        self.assertIn('RemoveNetworkConnectionObserver(this)', text)
        disclosure = (ROOT/'SERVICES.md').read_text()
        self.assertIn('HTTP 直连', disclosure)
        self.assertIn('原生诊断上传不读取浏览器手动代理', disclosure)

    def test_automatic_and_manual_lifetimes(self):
        ann = self.read('pen_announcements.cc')
        self.assertIn('kMaxAttempts', ann)
        self.assertIn('network_.CancelAll()', method(ann, 'void Announcements::Shutdown('))
        update = self.read('pen_update_controller.cc')
        cancel = method(update, 'void UpdateController::CancelDeviceDiagnostics(')
        self.assertIn('++*diagnostics_generation_', cancel)
        self.assertIn('network_->Cancel(upload_request_)', cancel)
        self.assertIn('proxy_test_.reset()', self.read('pen_window_session.cc'))
        self.assertIn('net::ERR_PROXY_CONNECTION_FAILED', self.read('pen_proxy_test.cc'))


if __name__ == '__main__':
    unittest.main()
