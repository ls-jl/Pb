# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Real scalar oracle and actual offscreen resource/error statements under sanitizers."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

PROJECT=Path(__file__).resolve().parents[2]
SDK=Path(os.environ.get('CHROMIUM_SDK_ROOT','/srv/Pb-build/sdk'))/'debian12-arm64'
HEADERS=Path(os.environ.get('RGA_HEADERS_ROOT','/srv/Pb-build/Pb/sources/librga-headers'))


class LayoutProbe(unittest.TestCase):
    def test_actual_oracle_and_resource_failure_paths(self):
        source=(PROJECT/'chromium/tests/pen-gbm-layout-probe.c').read_text()
        functions=(source[source.index('struct target {'):source.index('static EGLDisplay context_open')]+
            source[source.index('static bool test_case('):source.index('int main(')])
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);(root/'layout-functions.inc').write_text(functions)
            command=['cc','-std=c11','-O1','-g','-Wall','-Wextra','-Werror','-Wno-misleading-indentation',
                '-fsanitize=address,undefined','-fno-pie','-no-pie','-ffunction-sections',
                '-idirafter',str(SDK/'usr/include'),'-I'+str(SDK/'usr/include/libdrm'),
                '-I'+str(HEADERS/'include'),'-I'+str(root),'-I'+str(PROJECT/'chromium/tests'),
                str(PROJECT/'chromium/tests/gbm-layout-test.c'),'-Wl,--gc-sections',
                '-l:libEGL.so.1','-l:libGLESv2.so.2','-o',str(root/'test')]
            subprocess.run(command,check=True,timeout=30)
            result=subprocess.run([str(root/'test')],capture_output=True,text=True,timeout=30,
                env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1:abort_on_error=1',UBSAN_OPTIONS='halt_on_error=1'))
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertIn('source rejection cleanup passed',result.stdout)


if __name__=='__main__':unittest.main()
