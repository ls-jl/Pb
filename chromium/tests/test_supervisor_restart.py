#!/usr/bin/env python3
# Copyright (c) 2026 ls-jl.
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#
# 本文件是 Pb 项目的一部分。
# 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
#
# This file is part of Pb.
# Choose GNU AGPL version 3 only, or separate written authorization
# from the applicable rightsholder(s), limited to the rights expressly granted.
#
# 第三方材料仍适用其原有许可。
# Third-party materials remain under their respective licenses.
"""Actual supervisor/atomic writer with fake browser/compositor, never hardware."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]

with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    (root / 'runtime').mkdir()
    (root / 'lib').mkdir()
    var = root / 'var'
    var.mkdir(mode=0o700)
    (root / 'bin').mkdir()
    shutil.copy2(ROOT / 'runtime/run.sh', root / 'run.sh')
    shutil.copy2(ROOT / 'runtime/watch-session.sh', root / 'runtime/watch-session.sh')
    def program(path, text):
        path.write_text(text)
        path.chmod(0o755)
    program(root / 'bin/uname', '#!/bin/sh\necho aarch64\n')
    program(root / 'bin/pidof', '#!/bin/sh\nexit 1\n')
    program(root / 'bin/hal-screen', '#!/bin/sh\nexit 0\n')
    program(root / 'runtime/keep-screen.sh', '#!/bin/sh\nexit 0\n')
    (root / 'runtime/cooperative-output.sh').write_text('''validate_cooperative_output() {
CHROMIUM_SCANOUT_WIDTH=266
CHROMIUM_SCANOUT_HEIGHT=960
OUTPUT_TRANSFORM=rotate-90
}
''')
    (root / 'runtime/gpu-runtime.sh').write_text('''gpu_runtime_init() { :; }
load_gpu_modules() { return 1; }
cleanup_gpu_modules() { :; }
''')
    program(root / 'weston', '''#!/usr/bin/python3
import os, signal, socket, time
from pathlib import Path
path=Path(os.environ['XDG_RUNTIME_DIR'])/'pen-chromium'
path.unlink(missing_ok=True)
socket=socket.socket(socket.AF_UNIX,socket.SOCK_STREAM)
socket.bind(str(path))
def stop(*_):
    path.unlink(missing_ok=True)
    raise SystemExit(0)
signal.signal(signal.SIGTERM,stop)
while True: time.sleep(.05)
''')
    program(root / 'pen_browser', '''#!/bin/sh
set -eu
root=$(dirname "$0")
n=0
if [ -f "$CHROMIUM_VAR_DIR/trials" ]; then n=$(cat "$CHROMIUM_VAR_DIR/trials"); fi
n=$((n+1))
printf %s "$n" >"$CHROMIUM_VAR_DIR/trials"
printf '%s %s\\n' "$PPID" "$(awk '{print $22}' /proc/$PPID/stat)" >>"$CHROMIUM_VAR_DIR/parents"
case "$n" in
1) "$root/pen_state" "$CHROMIUM_VAR_DIR" gpu-mode off; exit 73 ;;
2) "$root/pen_state" "$CHROMIUM_VAR_DIR" profile-mode persistent; exit 75 ;;
3) exit 74 ;;
*) exit 90 ;;
esac
''')
    subprocess.run(['c++', '-std=c++20', '-O1', '-Wall', '-Wextra', '-Werror',
                    str(ROOT / 'embedder/pen_exit.cc'), str(ROOT / 'embedder/pen_state_main.cc'),
                    '-I' + str(ROOT / 'embedder'), '-o', str(root / 'pen_state')], check=True)
    env = dict(os.environ, PATH=str(root / 'bin') + ':' + os.environ['PATH'],
               CHROMIUM_VAR_DIR=str(var), CHROMIUM_GPU_MODE='off', CHROMIUM_MPP_MODE='off',
               CHROMIUM_DRM_DEVICE='/dev/dri/card2', CHROMIUM_OUTPUT_MODE='cooperative', CHROMIUM_PEN_GPU_LIBRARY_SCOPE='scoped',
               CHROMIUM_DIAGNOSTIC_NO_SANDBOX='1', CHROMIUM_TEST_TIMEOUT='15')
    result = subprocess.run(['sh', str(root / 'run.sh'), 'about:blank'], env=env,
                            capture_output=True, text=True, timeout=30)
    assert result.returncode == 74, (result.returncode, result.stdout, result.stderr)
    parents = (var / 'parents').read_text().splitlines()
    assert len(parents) == 3 and len(set(parents)) == 1, parents
    assert json.loads((var / 'browser-exit.json').read_text())['reason'] == 'user_shutdown'
    assert (var / 'browser-exit.json').stat().st_mode & 0o777 == 0o600
    assert not (var / 'xdg/pen-chromium').exists(), 'Owned compositor remained'
    assert (var / 'gpu-mode').read_text() == 'off'
print('Production supervisor: 73/75 preserve PID identity; 74 releases children and publishes atomic exit')
