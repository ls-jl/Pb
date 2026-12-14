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
"""Run the production idle-rotation authority query, not a copied policy."""
from pathlib import Path
import os
import subprocess
import tempfile
from test_mpp_video_encoder_rates import method

root=Path(__file__).resolve().parents[2]
actual=method((root/'chromium/platform/pen-input.c').read_text(),
              'bool pen_input_rotation_allowed(')
fixture=r'''
#include "pen-touch-lease.h"
#include <assert.h>
struct pen_input { bool display_visible; const char *lease_path; struct pen_touch_lease lease; };
enum pen_gate_source { PEN_GATE_TIMER };
static uint64_t now=1000000000;
static unsigned reads;
static bool permission=true;
static struct pen_touch_lease current;
static bool read_gate(struct pen_input *input,enum pen_gate_source source)
{ assert(source==PEN_GATE_TIMER);++reads;input->lease=current;return false; }
static uint64_t gate_clock_ns(void) {return now;}
static bool page_permitted(struct pen_input *input) {(void)input;return permission;}
#include "query.inc"
int main(void) {
    struct pen_input input={.display_visible=true,.lease_path="lease"};
    current.observed_ns=now;current.grant_ns=now;current.reason=PEN_FOCUS_CLEAR;
    assert(pen_input_rotation_allowed(&input) && reads==1);
    /* A false touch-dispatch result while rotating must not imply lost focus. */
    now+=10000000;current.reason=PEN_FOCUS_PANEL;
    assert(!pen_input_rotation_allowed(&input) && reads==2);
    current.reason=PEN_FOCUS_CLEAR;current.observed_ns=now;
    permission=false;assert(!pen_input_rotation_allowed(&input));permission=true;
    now+=PEN_TOUCH_LEASE_NS;assert(!pen_input_rotation_allowed(&input));
    current.observed_ns=now;assert(pen_input_rotation_allowed(&input));
    input.display_visible=false;assert(!pen_input_rotation_allowed(&input));
    assert(!pen_input_rotation_allowed(NULL));
    return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='pen-orientation-authority-') as temporary:
    path=Path(temporary)
    (path/'query.inc').write_text(actual)
    (path/'test.c').write_text(fixture)
    subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror','-g','-O1',
        '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(path),
        '-I'+str(root/'chromium/shared'),str(path/'test.c'),'-o',str(path/'test')],check=True)
    subprocess.run([str(path/'test')],check=True,env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1'))
print('idle rotation: fresh authority, panel, timeout and revoked page passed')
