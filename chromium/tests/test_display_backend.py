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
"""Execute actual upper-display and KMS completion callbacks under sanitizers."""
from pathlib import Path
import os
import subprocess
import tempfile
from test_mpp_video_encoder_rates import method

root=Path(__file__).resolve().parents[2]
source=(root/'chromium/platform/pen-backend.c').read_text()
signatures=('static int finish_frame(void *data)', 'static int complete_present(', 'static void cancel_kms_sources(',
    'static int kms_ready(', 'static int kms_timeout(', 'static bool display_current(',
    'static int withdraw_scanout(', 'static int present(', 'static int display_refresh(void *data)\n{')
actual='\n'.join(method(source,s) for s in signatures)
if subprocess.run(['pkg-config','--exists','libdrm']).returncode==0:
    flags=subprocess.check_output(['pkg-config','--cflags','libdrm'],text=True).split()
else:
    sdk=Path(os.environ.get('CHROMIUM_SDK_ROOT','/srv/Pb-build/sdk'))/'debian12-arm64/usr/include'
    flags=['-idirafter',str(sdk),'-I'+str(sdk/'libdrm')]
with tempfile.TemporaryDirectory(prefix='pb-display-backend-') as directory:
    temporary=Path(directory)
    (temporary/'display-callbacks.inc').write_text(actual)
    binary=temporary/'test'
    subprocess.run(['cc','-std=c11','-O1','-g','-Wall','-Wextra','-Werror',
        '-fsanitize=address,undefined','-fno-pie','-no-pie',*flags,
        '-I'+str(temporary),'-I'+str(root/'chromium/platform'),
        str(root/'chromium/tests/display_backend_fixture.c'),'-l:libdrm.so.2','-o',str(binary)],check=True)
    subprocess.run([str(binary)],check=True,timeout=15,env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
    input_source=(root/'chromium/platform/pen-input.c').read_text()
    (temporary/'display-input.inc').write_text('\n'.join(method(input_source,s) for s in
        ('void pen_input_set_display_visible(', 'static bool event_after_grant(')))
    subprocess.run(['cc','-std=c11','-O1','-g','-Wall','-Wextra','-Werror',
        '-fsanitize=address,undefined','-fno-pie','-no-pie',
        '-I'+str(temporary),'-I'+str(root/'chromium/platform'),
        str(root/'chromium/tests/display_input_fixture.c'),'-o',str(binary)],check=True)
    subprocess.run([str(binary)],check=True,timeout=15,env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
