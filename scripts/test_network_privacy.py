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

    def assert_steps(self, body, *steps):
        """Match ordered guards and effects, ignoring C++ formatting."""
        rest = ''.join(body.split())
        for step in steps:
            _, found, rest = rest.partition(''.join(step.split()))
            self.assertTrue(found, f'{body.splitlines()[0]}: missing or out of order: {step}')

    def test_privacy_sheet_and_toggle_feedback(self):
        body = method(self.read('pen_window_menus.cc'), 'void Window::RebuildPanel(')
        self.assert_steps(body, 'native_geometry.toolbar_height=CurrentCapsuleGeometry().panel_top',
                          'native_geometry.Content().width-tabs_scroll_->GetInsets().width()',
                          'sheet_width-2*kPageToolsPadding', 'label->SizeToFit(row_width)',
                          'inline_feedback=panel_==Panel::kPrivacy',
                          'status_==Text("busy") || status_==Text("saved")',
                          '!inline_feedback && panel_!=Panel::kProxy', 'contents_size.emplace(sheet_width,list_height)')
        self.assertNotIn('label->SizeToFit(std::max(1,root_->width()', body)

    def test_controls_and_defaults(self):
        prefs = self.read('pen_preferences.cc')
        menus = self.read('pen_window_menus.cc')
        for key in ('pause_automatic_network', 'automatic_announcements', 'automatic_updates',
                    'report_update_issues', 'captive_portal_detection'):
            default = '0' if key == 'pause_automatic_network' else '1'
            self.assertIn(f'{{"{key}","{default}","0|1"}}', prefs)
            self.assertIn(f'toggle("{key}"', menus)
        self.assertIn('{"captive_portal_proxy","off","off|proxy|bypass"}', prefs)
        self.assert_steps(method(menus, 'void Window::ApplyNetworkPolicy('),
                          'paused=PreferenceEnabled(state_.global,"pause_automatic_network")',
                          'SetAutomaticEnabled(!paused && PreferenceEnabled(state_.global,"automatic_announcements"))',
                          'SetPrivacyPolicy(paused, PreferenceEnabled(state_.global,"automatic_updates"),'
                          'PreferenceEnabled(state_.global,"report_update_issues"))',
                          'portal_->Configure(PreferenceEnabled(state_.profile.settings,"captive_portal_detection"),paused,',
                          'SyncLauncherNetwork()')
        self.assert_steps(method(menus, 'void Window::ChangeRunLog('),
                          'LogAction::kClear)ok=journal.Clear()', 'journal.SetEnabled(op==LogAction::kEnable)')

    def test_launcher_terms_consent_and_route_are_separate(self):
        menus = self.read('pen_window_menus.cc')
        self.assert_steps(method(menus, 'void Window::SyncLauncherNetwork('),
                          'portal_->AllowsNativeAuto() && state_.profile.id!=0 &&',
                          '!PreferenceEnabled(state_.global,"pause_automatic_network")',
                          'grant ? private_state::Atomic(dir,"auto-network.v1","allow")',
                          'unlinkat(dir,"auto-network.v1",0)')
        host = (ROOT/'jsapi/src/jsapi_browser/JSBrowser.cpp').read_text()
        terms = method(host, 'if (op == "browserTermsV1")')
        self.assert_steps(terms, 'browser-terms.v1.1', '"1.1:"', 'noSandbox ?', 'maliOnly ?',
                          'confirmed ? writeFileAtomic(path, scope) : readPrivateControlFile(path)==scope',
                          'termsAccepted_=confirmed || saved')
        self.assertNotIn('device_consent::Set', terms)
        self.assert_steps(host, 'if(op=="end")', 'launchArmed_=false', 'termsAccepted_=false',
                          'launchDiag_.stop()', 'manualDiag_.stop()', 'if(op=="disable" || op=="enable")',
                          'device_consent::Set(consentDir,op=="enable",consent)',
                          'launchArmed_=termsAccepted_ && !clock_gettime(CLOCK_MONOTONIC,&now)',
                          'unlink((work+"/auto-network.v1")',
                          'uploadConfigured && consentOk && consent.enabled() && !cleanupPending',
                          'if(polling && launchArmed_)', 'Read(root,"launch-bind.v1",64)==launchCode_+activeSession_',
                          'Read(root,"browser-session",32)==activeSession_', 'Read(root,"auto-network.v1",5)=="allow"',
                          'if(!allowed || !consentOk || !consent.enabled() || cleanupPending)',
                          'launchDiag_.stop()', 'else if(canStart && !launchAttempted_ && uploadConfigured',
                          'launchDiag_.open(work,workspace+"/assets",launchCode_,consent.epoch)',
                          'if(op=="manualUpload" && !logs.Bytes())manualRequestError=true',
                          'owner==launchCode_ && !owner.empty() && uploadConfigured &&',
                          '(uiConfirmed || getBoolProperty(ctx,info[0],"confirmed",false))',
                          'manualDiag_.open(')
        self.assertEqual(host.count('launchDiag_.open('), 1)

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
        for entry in ('Configure', 'Suspend', 'OnProxyConfigChanged', 'OnConnectionChanged'):
            self.assertIn('Invalidate(', method(text, f'void Portal::{entry}('))
        self.assert_steps(method(text, 'void Portal::Invalidate('), '++epoch_', 'ResetProbe()',
                          'route_.valid=false', 'route_.invalidated.Notify()', 'if(CheckRoute(false,false))')
        self.assert_steps(method(text, 'void Portal::ResetProbe('), 'weak_.InvalidateWeakPtrs()',
                          'retry_.Stop()', 'detector_->Cancel()', 'context_.reset()')
        self.assert_steps(method(text, 'void Portal::Stop('), 'stopped_=true', 'ResetProbe()',
                          'proxy_->RemoveObserver(this)', 'system_->RemoveObserver(this)',
                          'RemoveNetworkConnectionObserver(this)')
        disclosure = (ROOT/'SERVICES.md').read_text()
        self.assertIn('HTTP 直连', disclosure)
        self.assertIn('启动页自动诊断在代理生效、代理状态不明或暂停自动联网时停止', disclosure)
        self.assertIn('不跟随浏览器代理，可能直连', disclosure)
        self.assertIn('跟随代理或绕过代理直连', disclosure)

    def test_portal_routes_and_one_shot_confirmation(self):
        text = self.read('pen_portal.cc')
        self.assert_steps(method(text, 'bool Portal::AllowsNativeAuto('),
                          'mode_=="manual")return false', 'return endpoint && endpoint->empty()')
        self.assert_steps(method(text, 'bool Portal::NeedsDirectConfirmation('),
                          'policy_=="proxy"', 'return !enabled_ || paused_ || (policy_!="bypass" && !AllowsNativeAuto())')
        self.assert_steps(method(text, 'Portal::CheckRoute('),
                          'if(stopped_ || suspended_ || ((!enabled_ || paused_) && !manual))return std::nullopt',
                          'if(policy_=="proxy")', 'ResolveEndpoint()', 'if(!endpoint ||',
                          'endpoint->empty() && !confirmed_direct))return std::nullopt', 'return endpoint',
                          'NeedsDirectConfirmation()', '!manual || !confirmed_direct', 'return std::nullopt')
        self.assert_steps(method(text, 'void Portal::Check('), 'CheckRoute(manual,confirmed_direct)',
                          'if(!endpoint)return', 'if(endpoint->empty())config=net::ProxyConfigWithAnnotation::CreateDirect()',
                          'else if(!FixedPortalProxy(*endpoint,&config))return',
                          'route_.one_shot=!enabled_ || paused_ || NeedsDirectConfirmation()',
                          'route_.endpoint=*endpoint', 'route_.config=config', 'params->initial_proxy_config=config')
        self.assert_steps(method(text, 'void Portal::Complete('), 'epoch!=epoch_', 'if(route_.one_shot)',
                          '&Portal::Invalidate', 'else retry_.Start', '&Portal::Check')

    def test_automatic_and_manual_lifetimes(self):
        ann = self.read('pen_announcements.cc')
        self.assertIn('kMaxAttempts', ann)
        self.assertIn('if (automatic_enabled_) Begin(true)', method(ann, 'void Announcements::BrowserReady('))
        self.assertIn('Begin(false)', method(ann, 'void Announcements::Refresh('))
        self.assert_steps(method(ann, 'void Announcements::SetAutomaticEnabled('),
                          'if (!automatic_fetch_) return', 'timer_.Stop()', 'weak_.InvalidateWeakPtrs()',
                          'network_.Cancel(request_)')
        self.assertIn('network_.CancelAll()', method(ann, 'void Announcements::Shutdown('))
        self.assertIn('proxy_test_.reset()', self.read('pen_window_session.cc'))
        self.assertIn('net::ERR_PROXY_CONNECTION_FAILED', self.read('pen_proxy_test.cc'))

    def test_update_policy_and_cancellation(self):
        header = self.read('pen_update_controller.h')
        self.assertIn('return policy_set_ && !paused_ && auto_update_;', method(header, 'bool AutomaticUpdates('))
        self.assertIn('return policy_set_ && !paused_ && !diagnostics_guest_;', method(header, 'bool AutomaticDiagnostics('))
        self.assertIn('return AutomaticDiagnostics() && server_reports_;', method(header, 'bool ServerReports('))
        update = self.read('pen_update_controller.cc')
        self.assert_steps(method(update, 'void UpdateController::SetPrivacyPolicy('),
                          'server_reports_ && !server_reports &&', 'if (!AutomaticUpdates())',
                          'auto_timer_.Stop()', 'UpdateStage::kChecking && automatic_check_', '++generation_',
                          'check_timer_.Stop()', 'CancelCatalogRequests()', 'if (!ServerReports())',
                          'report_check_ = false', '++*report_generation_', 'if (clear) ClearServerIssues()',
                          '!AutomaticDiagnostics() && diagnostics_collecting_ && collecting_automatic_',
                          '++*diagnostics_generation_', 'retry_timer_.Stop()',
                          'allowed = upload_is_device_ ? AutomaticDiagnostics() : ServerReports()',
                          'if (upload_active_ && !upload_manual_ && (!upload_request_ || !allowed)) CancelUpload()')
        self.assertIn('if (id != upload_request_) network_->Cancel(id)',
                      method(update, 'void UpdateController::CancelCatalogRequests('))
        cancel = method(update, 'void UpdateController::CancelDeviceDiagnostics(')
        self.assert_steps(cancel, '++*diagnostics_generation_', 'manual_report_.reset()',
                          'if (upload_active_ && (upload_is_device_ || !upload_request_)) CancelUpload()',
                          'retry_timer_.Stop()')
        self.assertNotIn('CancelAll', cancel)
        self.assert_steps(method(update, 'void UpdateController::CancelUpload('), '++upload_generation_',
                          'network_->Cancel(upload_request_)', 'requests_.erase(upload_request_)',
                          'upload_request_ = 0', 'upload_active_ = false')
        self.assert_steps(method(update, 'void UpdateController::UploadPending('),
                          'AutomaticDiagnostics() || manual_report_', 'if (!device && !ServerReports()) return',
                          'generation != self->upload_generation_', 'self->network_->Upload(',
                          'generation != self->upload_generation_', 'self->UploadComplete(')

    def test_device_consent_before_collection(self):
        update = self.read('pen_update_controller.cc')
        self.assert_steps(method(update, 'DiagnosticsEnqueueResult Collect('),
                          'queue->GetConsent(&consent)', 'options.trigger == DeviceReportTrigger::kAutomatic',
                          'if (options.guest) return DiagnosticsEnqueueResult::kGuestAutomaticDenied',
                          'if (!consent.enabled) return DiagnosticsEnqueueResult::kConsentRequired',
                          'generation->load() != expected', 'CollectDeviceDiagnostics(inputs)',
                          'generation->load() != expected', 'EnqueueDevice(snapshot, options, consent.epoch')


if __name__ == '__main__':
    unittest.main()
