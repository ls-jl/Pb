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
