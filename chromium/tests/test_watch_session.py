#!/usr/bin/env python3
import subprocess
import tempfile
from pathlib import Path

watch = Path(__file__).resolve().parents[1] / 'runtime/watch-session.sh'
with tempfile.TemporaryDirectory(dir='/srv/chromium-build/chromium-pen/build') as temp:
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
