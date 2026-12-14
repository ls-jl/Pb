#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Exercise production policy and pressure wiring from the authoritative sources."""
import os
from pathlib import Path
import subprocess
import tempfile

project = Path(__file__).resolve().parents[2]


def block(source, start):
    """Extract an actual braced production block, not a copied policy model."""
    position = source.index(start)
    opening = source.index('{', position)
    depth = 1
    end = opening + 1
    while depth:
        depth += (source[end] == '{') - (source[end] == '}')
        end += 1
    return source[position:end]


with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    for entry in (project / 'chromium/patches/series').read_text().splitlines():
        subprocess.run(['git','apply','--allow-empty','--include=base/memory/pen_memory_policy.h',
                        '--include=components/pen_memory/runtime_policy.cc',
                        str(project / 'chromium/patches' / entry)], cwd=root, check=True)
    binary = root / 'policy-test'
    subprocess.run(['c++','-std=c++20','-Wall','-Wextra','-Werror','-O1',
        '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(root),
        str(project/'chromium/tests/pen_memory_policy_test.cc'),'-o',str(binary)], check=True, timeout=30)
    subprocess.run([str(binary)], check=True, timeout=10, cwd=root,
        env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=0',
                 UBSAN_OPTIONS='halt_on_error=1'))

    runtime = (root / 'components/pen_memory/runtime_policy.cc').read_text()
    main_parts = (project / 'chromium/embedder/pen_browser_main_parts.cc').read_text()
    startup = block(main_parts, 'int BrowserMainParts::PreMainMessageLoopRun()')
    setup = startup[startup.index('  const auto* command ='):startup.index('  wm_state_ =')]
    shutdown = block(main_parts, 'void BrowserMainParts::PostMainMessageLoopRun()')
    fixture = (project / 'chromium/tests/pen_memory_runtime_fixture.cc').read_text()
    fixture = fixture.replace('PRODUCTION_RUNTIME_POLICY',
        block(runtime, 'std::optional<int> ConfigurePenRuntimePolicy('))
    fixture = fixture.replace('PRODUCTION_PRESSURE_SETUP', setup)
    fixture = fixture.replace('PRODUCTION_PRESSURE_TEARDOWN',
        block(shutdown, 'if (pressure_active_)'))
    source = root / 'runtime-test.cc'
    source.write_text(fixture)
    binary = root / 'runtime-test'
    subprocess.run(['c++','-std=c++20','-Wall','-Wextra','-Werror','-O1',
        '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(root),
        str(source),'-o',str(binary)], check=True, timeout=30)
    subprocess.run([str(binary)], check=True, timeout=10, cwd=root,
        env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=0',
                 UBSAN_OPTIONS='halt_on_error=1'))
print('Production pen policy/admission and pressure wiring ASan/UBSan tests passed')
