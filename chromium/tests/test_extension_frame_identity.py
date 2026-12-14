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
"""ASan/UBSan production TabHelper and an unconditional-SetTabId negative control."""
import os
from pathlib import Path
import resource
import subprocess
import tempfile
from test_local_keyboard_press import block_end

resource.setrlimit(resource.RLIMIT_CORE,(0,0))
root=Path(__file__).resolve().parents[2]
source=(root/'chromium/embedder/pen_extensions_browser_client.cc').read_text()
start=source.index('class PenExtensionTabHelper final')
helper=source[start:block_end(source,source.index('{',start))]+';'
helper=helper.replace(' private:',' public:')  # Test access only, same method bodies.
fixture=(root/'chromium/tests/extension_frame_identity_test.cc').read_text()
with tempfile.TemporaryDirectory(prefix='pen-frame-identity-') as directory:
    path=Path(directory)
    for mutant in (False,True):
        body=helper.replace('if (found==published_.end() || found->second!=pid)',
                            'if (found==published_.end() || found->second==pid || found->second!=pid)') if mutant else helper
        if mutant:assert body!=helper
        code=path/('mutant.cc' if mutant else 'identity.cc');code.write_text(fixture.replace('PRODUCTION_HELPER',body))
        binary=code.with_suffix('')
        subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
                        '-fsanitize=address,undefined','-fno-pie','-no-pie',str(code),'-o',str(binary)],check=True,timeout=60)
        result=subprocess.run([str(binary)],capture_output=True,text=True,timeout=15,
            env=dict(os.environ,ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
        if mutant:assert result.returncode!=0,'Repeated SetTabId crash was not detected'
        else:
            assert result.returncode==0,result.stderr
            print(result.stdout,end='')
    print('Duplicate-identity negative control reproduces the renderer single-assignment assertion.')
