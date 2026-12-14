# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Production provider/alias logic with explicit kernel boundary fault injection."""
from pathlib import Path
import os
import resource
import subprocess
import tempfile
import unittest

from test_gpu_supply_owner import HELPER, HEADERS


class ProxyTests(unittest.TestCase):
    def test_proxy_registration_io_teardown_and_faults(self):
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        with tempfile.TemporaryDirectory(prefix='pen-gpu-proxy-') as temporary:
            root = Path(temporary)
            for name in (*HEADERS, 'kref.h', 'ktime.h', 'delay.h', 'regulator/driver.h', 'regulator/machine.h'):
                path = root / 'linux' / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('#include "gpu_supply_proxy_boundary.h"\n')
            binary = root / 'proxy'
            subprocess.run(['cc', '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-O0', '-g',
                            '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie',
                            '-no-pie', '-pthread', '-I' + str(root), '-I' + str(HELPER),
                            '-I' + str(Path(__file__).parent / 'fixtures'),
                            str(Path(__file__).with_name('gpu_supply_proxy_test.c')),
                            '-o', str(binary)], check=True, timeout=30)
            for case in ('normal', 'root-failed', 'register-failed', 'alias-failed',
                         'enable-failed', 'disable-before', 'disable-after', 'voltage-failed',
                         'readback-failed', 'held-consumer', 'idle-consumer', 'repeated',
                         'enumeration-failed', 'native-registration-refs'):
                with self.subTest(case=case):
                    done = subprocess.run([str(binary), case], text=True, capture_output=True,
                                          timeout=10, env=dict(os.environ,
                                          ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                                          UBSAN_OPTIONS='halt_on_error=1'))
                    self.assertEqual(done.returncode, 0, done.stderr)
                    self.assertEqual(done.stderr, '')


if __name__ == '__main__':
    unittest.main()
