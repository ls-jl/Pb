# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute production permission code with mocked Content/IPC boundaries."""
import os
from pathlib import Path
import re
import resource
import subprocess
import tempfile
import unittest
from test_mpp_video_encoder_rates import method

ROOT = Path(__file__).resolve().parents[2]
EMBEDDER = ROOT / 'chromium/embedder'


def fixture_code(source):
    code = Path(__file__).with_name('capture_permission_subscription_fixture.cc').read_text()
    header = (EMBEDDER / 'pen_capture_permissions.h').read_text()
    # Use the actual class layout/API. Only Content includes, override checks and
    # private access are adapted to the host boundary stubs, not method bodies.
    header = re.sub(r'^#include[^\n]*', '', header, flags=re.MULTILINE)
    header = re.sub(r'\boverride\b', '', header).replace('private:', 'public:')
    helpers = source[source.index('bool SensorPermission('):source.index('class DocumentGrant final')]
    methods = source[source.index('CapturePermissions::CapturePermissions()'):]
    methods = methods[:methods.rindex('}  // namespace pen')]
    for name, body in {
        'HEADER': header,
        'HELPERS': helpers,
        'RESULTS': method(source, 'std::vector<content::PermissionResult> Results('),
        'METHODS': methods,
    }.items():
        code = code.replace('PRODUCTION_' + name, body)
    return code


def run_fixture(source, requests=None, case=None, expect_failure=False):
    code = fixture_code(source)
    if requests is not None:
        code = '#define CAPTURE_REQUEST_FIXTURE\n' + code + '\n' + requests
    with tempfile.TemporaryDirectory(prefix='pen-permission-subscriptions-') as directory:
        path = Path(directory) / 'test.cc'
        binary = path.with_suffix('')
        path.write_text(code)
        subprocess.run([
            'c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
            '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
            '-I' + str(EMBEDDER), str(path), '-o', str(binary),
        ], check=True, timeout=60)
        result = subprocess.run(
            [str(binary)] + ([case] if case else []),
            check=False, capture_output=True, text=True, timeout=15,
            preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_CORE, (0, 0)),
            env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                     UBSAN_OPTIONS='halt_on_error=1'),
        )
        if expect_failure:
            if result.returncode == 0 or 'Assertion' not in result.stderr:
                raise AssertionError('Negative control did not fail an assertion: ' + result.stderr)
        elif result.returncode:
            raise AssertionError(result.stdout + result.stderr)
        return result


class CaptureSubscriptions(unittest.TestCase):
    def test_actual_grant_revocation_controller_policy_and_observer_reentry(self):
        run_fixture((EMBEDDER / 'pen_capture_permissions.cc').read_text())


if __name__=='__main__':unittest.main()
