# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute the real Window clear-data methods with narrow Content/Views fakes."""
import os
import re
from pathlib import Path
import subprocess
import tempfile
import unittest
from async_panel_baseline import load_baseline

PROJECT=Path(__file__).resolve().parents[2]


def methods(source=None):
    source=source or (PROJECT/'chromium/embedder/pen_window_menus.cc').read_text()
    begin=source.index('void Window::RemoveBrowsingData(uint64_t mask) {')
    end=source.index('void Window::SwitchProfile(',begin)
    guard=re.findall(r'bool Window::AcceptPanelReply\(uint64_t epoch\) const \{.*?\n\}',source,re.S)
    assert len(guard)<=1
    return (guard[0] if guard else 'bool Window::AcceptPanelReply(uint64_t) const { return false; }')+'\n'+source[begin:end]


class BrowsingDataTests(unittest.TestCase):
    def test_actual_clear_data_completion_lifecycle_under_sanitizers(self):
        with tempfile.TemporaryDirectory(prefix='pen-clear-completion-') as temporary:
            root=Path(temporary)
            source=PROJECT/'chromium/tests/browsing_data_completion_test.cc'
            binary=root/'test'
            baseline='bool Window::AcceptPanelReply(uint64_t) const { return false; }\n'+load_baseline()['browsing_data_methods']
            for name,body,expected in (('baseline',baseline,5),('candidate',methods(),0)):
                (root/'methods.inc').write_text(body)
                subprocess.run(['c++','-std=c++17','-O1','-g','-fno-pie','-no-pie',
                    '-fsanitize=address,undefined','-Wall','-Wextra','-Werror','-I'+str(root),
                    *(['-DCURRENT_REMOVAL'] if name=='candidate' else []),
                    str(source),'-o',str(binary)],check=True,timeout=30)
                run=subprocess.run([str(binary)],text=True,capture_output=True,timeout=10,env=dict(os.environ,
                    ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                self.assertEqual(run.returncode,expected,run.stdout+run.stderr)
                self.assertFalse(run.stderr,run.stderr)
                print(name+': '+run.stdout.strip())


if __name__=='__main__':unittest.main()
