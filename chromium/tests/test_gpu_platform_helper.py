# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute the production guarded platform helper; kernel registration is a boundary."""
import os
from pathlib import Path
import resource
import subprocess
import tempfile
import unittest


class PlatformHelperTests(unittest.TestCase):
    def test_existing_stock_device_guard_and_nonce_admission(self):
        self.run_cases('gpu_platform_existing_test.c', (
            'normal','empty-override','repeated','both-modes','missing-device','disabled-node',
            'bound','wrong-bus','wrong-name','wrong-memory','wrong-irq','wrong-dma',
            'foreign-override','allocation-fails','racing-allow','late-bound','late-override','exit-bound',
            'wrong-task-end','lease-blocks-bind','dma-return','dma-direct-return',
            'dma-backing-changed','dma-alias-return'))

    def test_registration_guards_borrowing_failure_and_owned_teardown(self):
        self.run_cases('gpu_platform_test.c', (
            'normal','repeated','not-admitted','bad-token','wrong-board','missing-node',
            'enabled-node','incompatible-node','foreign-device','allocation-failed','override-failed',
            'bad-memory','bad-irq','bad-dma','add-failed','foreign-on-add','foreign-on-exit',
            'override-changed','handoff-normal','handoff-bound','handoff-override'))

    def run_cases(self, source, cases):
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        here = Path(__file__).parent
        with tempfile.TemporaryDirectory(prefix='pen-gpu-platform-') as temporary:
            root = Path(temporary)
            for name in ('device.h', 'dma-mapping.h', 'err.h', 'errno.h', 'ioport.h', 'kernel.h', 'kobject.h',
                         'module.h', 'of.h', 'of_platform.h', 'platform_device.h', 'sched.h', 'slab.h', 'string.h'):
                path = root / 'linux' / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('#include "gpu_platform_boundary.h"\n')
            binary = root / 'platform'
            subprocess.run(['cc', '-std=gnu11', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
                            '-fsanitize=address,undefined', '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
                            '-pthread', '-I'+str(root), '-I'+str(here/'fixtures'),
                            str(here/source), '-o', str(binary)], check=True, timeout=30)
            for case in cases:
                with self.subTest(case=case):
                    done = subprocess.run([str(binary), case], text=True, capture_output=True, timeout=5,
                                          env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                                                   UBSAN_OPTIONS='halt_on_error=1'))
                    self.assertEqual(done.returncode, 0, done.stderr)
                    self.assertEqual(done.stderr, '')


if __name__ == '__main__':
    unittest.main()
