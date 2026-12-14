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
"""Compile actual pressure delivery and consumer selection with boundary fixtures."""
import os
from pathlib import Path
import subprocess
import tempfile

project = Path(__file__).resolve().parents[2]
source = Path(os.environ.get('CHROMIUM_SOURCE','/srv/Pb-build/research/chromium/chromium-150'))
policy = 'content/common/memory_coordinator/memory_pressure_listener_policy.cc'
sample = 'components/memory_pressure/pen_memory_pressure_evaluator.cc'
header = 'base/memory/pen_memory_policy.h'

def block(text, start):
    begin = text.index(start)
    end = text.index('{',begin)+1
    depth = 1
    while depth:
        depth += (text[end]=='{')-(text[end]=='}')
        end += 1
    return text[begin:end]

with tempfile.TemporaryDirectory(prefix='pen-pressure-recovery-') as temporary:
    root = Path(temporary)
    revision = __import__('json').loads((project/'chromium/sources.json').read_text())['chromium']['revision']
    target = root/policy
    target.parent.mkdir(parents=True)
    target.write_bytes(subprocess.check_output(['git','-C',str(source),'show',revision+':'+policy],
        env=dict(os.environ,GIT_NO_LAZY_FETCH='1')))
    patches = project/'chromium/patches'
    for name in (patches/'series').read_text().splitlines():
        subprocess.run(['git','apply','--allow-empty','--include='+policy,'--include='+sample,
            '--include='+header,str(patches/name)],cwd=root,check=True)
    fixture = (project/'chromium/tests/pressure_recovery_test.cc').read_text()
    fixture = fixture.replace('PRODUCTION_PRESSURE_SAMPLE',block((root/sample).read_text(),
        'void PenMemoryPressureEvaluator::OnSample('))
    fixture = fixture.replace('PRODUCTION_CACHE_FILTER',block((root/policy).read_text(),
        '[](bool reclaim_web_caches'))
    compiled = root/'test.cc'
    compiled.write_text(fixture)
    binary = root/'test'
    subprocess.run(['c++','-std=c++20','-Wall','-Wextra','-Werror','-O1','-g',
        '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(root),str(compiled),'-o',str(binary)],check=True)
    subprocess.run([str(binary)],check=True,env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
