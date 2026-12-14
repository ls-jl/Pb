# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


class PerfCapabilityTest(unittest.TestCase):
    def test_real_probe_never_enables_samples_or_attaches_and_closes_its_only_fd(self):
        project=Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as directory:
            binary=Path(directory)/'probe'
            subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror','-O1',
                '-fsanitize=address,undefined','-fno-pie','-no-pie',
                '-I'+str(project/'tools/diagnostics'),str(Path(__file__).with_name('perf_capability_test.c')),
                '-o',str(binary)],check=True)
            done=subprocess.run([str(binary)],capture_output=True,text=True,check=True,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
            rows=[json.loads(line) for line in done.stdout.splitlines()]
            self.assertEqual(len(rows),4)
            self.assertEqual([r['available'] for r in rows],[False,False,True,True])
            self.assertEqual([r['errno'] for r in rows],[38,1,0,0])
            self.assertEqual([r['closed'] for r in rows],[True,True,True,False])
            self.assertEqual(rows[-1]['close_errno'],9)
            self.assertTrue(all(r['enabled'] is False and r['sampled'] is False for r in rows))


if __name__=='__main__':unittest.main()
