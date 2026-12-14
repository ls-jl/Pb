#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Exercise the runtime's actual stop helper, including an unreaped leader."""
import subprocess
from pathlib import Path

source = (Path(__file__).resolve().parents[1] / 'runtime/run.sh').read_text()
function = source[source.index('stop_group() {'):source.index('\ncleanup() {')]
for command in ("setsid sleep 30 &", "setsid sh -c 'sleep 30 & wait' &", "setsid true &"):
    script = f'''set -eu
{function}
{command}
owned=$!
sleep 0.1
stop_group "$owned"
if kill -0 -"$owned" 2>/dev/null; then exit 4; fi
'''
    result = subprocess.run(['sh', '-c', script], capture_output=True, text=True, timeout=9)
    assert result.returncode == 0, (command, result.returncode, result.stderr)
print('production process-group cleanup: live leader, children and zombie leader pass')
