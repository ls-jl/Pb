# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Production power/clock controller + supply owner, not an independent model."""
import os
from pathlib import Path
import resource
import subprocess
import tempfile
import unittest

HERE = Path(__file__).parent


class DomainTests(unittest.TestCase):
    def test_real_controller_ordering_ownership_and_failed_io(self):
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        with tempfile.TemporaryDirectory(prefix='pen-gpu-domain-') as temporary:
            root = Path(temporary)
            for name in ('clk.h', 'of_clk.h', 'device.h', 'err.h', 'errno.h', 'kernel.h',
                         'list.h', 'module.h', 'mutex.h', 'of.h', 'slab.h', 'string.h',
                         'regulator/consumer.h'):
                path = root / 'linux' / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('#include "gpu_domain_boundary.h"\n')
            binary = root / 'domain'
            subprocess.run(['cc', '-std=gnu11', '-Wall', '-Wextra', '-Werror', '-O0', '-g',
                            '-fsanitize=address,undefined', '-fno-omit-frame-pointer',
                            '-fno-pie', '-no-pie', '-pthread', '-I'+str(root), '-I'+str(HERE/'fixtures'),
                            str(HERE/'gpu_domain_test.c'), '-o', str(binary)], check=True, timeout=30)
            for case in ('normal', 'repeated', 'bad-opps', 'bad-floor', 'bad-target',
                         'module-going', 'allocation-fail', 'source-get-failed', 'invalid-initial',
                         'duplicate', 'recreated', 'wrong-device', 'foreign-bound', 'two-rails', 'bad-clock-names',
                         'clock-get-0', 'clock-get-1', 'clock-get-2', 'clock-get-3',
                         'rate-zero', 'rate-too-high', 'prepare-voltage', 'prepare-enable',
                         'prepare-rate-drift', 'prepare-read-fails', 'prepare-low-voltage',
                         'prepare-clock-0', 'prepare-clock-1', 'prepare-clock-2', 'prepare-clock-3',
                         'prepared-floor', 'prepared-target', 'prepared-rate-changed',
                         'activate-clock', 'activate-readback', 'activate-lower-voltage',
                         'up-voltage', 'up-clock', 'down-clock', 'down-voltage',
                         'floor-up', 'floor-down', 'floor-fail', 'off-disable', 'off-vote-fails',
                         'off-pmu-on','off-pmu-read-error','off-pmu-unstable',
                         'foreign-voltage',
                         'caller-pm-failed', 'standby-caches', 'standby-clock',
                         'standby-readback', 'serialized', 'limit-active', 'limit-prepared',
                         'limit-off', 'limit-invalid', 'limit-voltage-fail', 'limit-rate-fail',
                         'limit-readback-fail', 'limit-serialized'):
                with self.subTest(case=case):
                    done = subprocess.run([str(binary), case], text=True, capture_output=True, timeout=10,
                        env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                                 UBSAN_OPTIONS='halt_on_error=1'))
                    self.assertEqual(done.returncode, 0, done.stderr)
                    self.assertEqual(done.stderr, '')


if __name__ == '__main__':
    unittest.main()
