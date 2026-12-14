#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import subprocess
import tempfile
from pathlib import Path

watch = Path(__file__).resolve().parents[1] / 'runtime/watch-session.sh'
with tempfile.TemporaryDirectory(dir='/srv/Pb-build/Pb/build') as temp:
    for case in ('timeout', 'stale_parent', 'host_changed'):
        parent = subprocess.Popen(['sleep', '10'], start_new_session=True)
        try:
            started = Path(f'/proc/{parent.pid}/stat').read_text().split()[21]
            reason = Path(temp) / case
            identity = str(int(started) + 1) if case == 'stale_parent' else started
            command = ['sh', str(watch), '1', str(parent.pid), identity, str(reason)]
            if case == 'host_changed': command.append(f'{parent.pid}:{started}')
            subprocess.run(command, check=True, timeout=4)
            if case == 'stale_parent':
                assert parent.poll() is None and not reason.exists()
            else:
                assert reason.read_text().strip() == case
                assert parent.wait(timeout=2) == -15
        finally:
            if parent.poll() is None: parent.terminate()
            parent.wait(timeout=2)
print('session watcher: timeout, host replacement and stale parent identity pass')
