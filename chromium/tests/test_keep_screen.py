# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import os
from pathlib import Path
import subprocess
import tempfile

script=Path(__file__).resolve().parents[1]/'runtime/keep-screen.sh'
with tempfile.TemporaryDirectory() as directory:
    root=Path(directory)
    hal=root/'hal-screen'
    hal.write_text('#!/bin/sh\necho keep >> "$PEN_KEEP_LOG"\n')
    hal.chmod(0o755)
    sleeper=root/'sleep'
    sleeper.write_text('#!/bin/sh\nkill -TERM "$PEN_KEEP_PARENT"\n/bin/sleep 0.05\n')
    sleeper.chmod(0o755)
    parent=subprocess.Popen(['/bin/sleep','30'])
    try:
        stat=Path(f'/proc/{parent.pid}/stat').read_text()
        birth=stat[stat.rfind(')')+2:].split()[19]
        env=dict(os.environ,PATH=str(root)+':'+os.environ['PATH'],PEN_KEEP_LOG=str(root/'calls'),
                 PEN_KEEP_PARENT=str(parent.pid))
        subprocess.run(['sh',str(script),str(parent.pid),str(int(birth)+1)],check=True,env=env,timeout=2)
        assert not (root/'calls').exists(), 'PID reuse must not keep another session awake'
        subprocess.run(['sh',str(script),str(parent.pid),birth],check=True,env=env,timeout=2)
        assert (root/'calls').read_text().splitlines()==['keep'], 'Stop even while the owned parent is a zombie'
    finally:
        parent.terminate()
        parent.wait(timeout=2)
print('Power keeper tests passed: PID identity, own-session exit and no orphan loop')
