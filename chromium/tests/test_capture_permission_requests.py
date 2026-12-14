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
"""Host-only request queue, native consent and document isolation regressions.

Real delegate helpers/methods and grant/header APIs run under ASan/UBSan. Content
frames, policy answers, task runner and prompt UI are fakes, not device evidence.
"""
from pathlib import Path
import unittest

from test_capture_permission_subscriptions import EMBEDDER, run_fixture
from test_mpp_video_encoder_rates import method

FIXTURE = Path(__file__).with_name('capture_permission_requests_fixture.cc')
SIGNATURE = 'void CapturePermissions::RequestPermissionsFromCurrentDocument('
EVENTS_FIXTURE = Path(__file__).with_name('capture_permission_events_fixture.cc')


def events_fixture():
    sessions = (EMBEDDER / 'pen_capture_sessions.cc').read_text()
    return EVENTS_FIXTURE.read_text().replace('PRODUCTION_HAS_LEASE', method(
        sessions, 'bool CaptureSessions::HasLease('))


class CaptureRequests(unittest.TestCase):
    def test_actual_events_observer_peek_and_leases_under_sanitizers(self):
        result = run_fixture((EMBEDDER / 'pen_capture_permissions.cc').read_text(),
                             requests=events_fixture())
        self.assertEqual(len(result.stdout.splitlines()), 9, result.stdout)

    def test_unconditional_revocation_is_rejected_by_actual_mask_regression(self):
        source = (EMBEDDER / 'pen_capture_permissions.cc').read_text()
        source = source.replace('if (revoking && revoked_)', 'if ((revoking || true) && revoked_)', 1)
        run_fixture(source, requests=events_fixture(), case='revoke_tree_masks', expect_failure=True)

    def test_side_effectful_peek_is_rejected_by_executable_regression(self):
        source = (EMBEDDER / 'pen_capture_permissions.cc').read_text()
        body = method(source, 'const char* CapturePermissions::PeekReason(')
        mutated = body.replace('{', '{\n  if (admission_) admission_.Run(false);', 1)
        run_fixture(source.replace(body, mutated, 1), requests=events_fixture(),
                    case='peek_read_only', expect_failure=True)

    def test_actual_requests_and_grants_under_sanitizers(self):
        result = run_fixture((EMBEDDER / 'pen_capture_permissions.cc').read_text(),
                             requests=FIXTURE.read_text())
        self.assertEqual(len(result.stdout.splitlines()), 11, result.stdout)

    def test_old_activation_gate_is_rejected_by_executable_regression(self):
        source = (EMBEDDER / 'pen_capture_permissions.cc').read_text()
        body = method(source, SIGNATURE)
        # Reintroduce the historical gate in memory only. The same real request
        # method/fixture must fail before it can present native consent.
        old_gate = '''
  if (!request.user_gesture || (admission_ && !admission_.Run(true))) {
    std::move(callback).Run(Results(request.permissions.size(), Status::DENIED));
    return;
  }
'''
        mutated = body.replace('{', '{' + old_gate, 1)
        result = run_fixture(source.replace(body, mutated, 1), requests=FIXTURE.read_text(),
                             case='no_gesture', expect_failure=True)
        self.assertIn('Assertion', result.stderr)


if __name__ == '__main__':
    unittest.main()
