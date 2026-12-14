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
"""Execute the assembled runtime with Bullseye's actual AArch64 loader."""

import argparse
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile
import time
import uuid


def wait_for(child, condition, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return
        if child.poll() is not None:
            raise RuntimeError(f'Emulated program exited early: {child.returncode}')
        time.sleep(.1)
    raise TimeoutError('Emulated program did not become ready')


def terminate(child):
    if child.poll() is None:
        child.terminate()
        try:
            child.wait(5)
        except subprocess.TimeoutExpired:
            child.kill()
            child.wait()


def smoke(root, sdk, qemu, headless, logs):
    # Chromium may create its locale directory beside the executable. Never
    # execute this fixture directly in the sealed runtime used for packaging.
    logs.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='pen-abi-runtime-', dir=logs.parent) as temporary:
        copy = Path(temporary)/'runtime'
        shutil.copytree(root, copy, symlinks=True)
        smoke_copy(copy, sdk, qemu, headless, logs)


def smoke_copy(root, sdk, qemu, headless, logs):
    profile = json.loads((root/'runtime-manifest.json').read_text())['firmware_abi']
    assert profile['minimum_glibc'] == '2.31'
    libs = str(root/'lib')
    command = [str(qemu), '-L', str(sdk), '-E', 'LD_BIND_NOW=1', '-E', 'LD_LIBRARY_PATH='+libs]
    libc = subprocess.check_output([*command, sdk/'lib/aarch64-linux-gnu/libc.so.6'], text=True, timeout=15)
    assert 'stable release version 2.31.' in libc
    logs.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix='pen-abi-', dir=logs) as work:
        private = Path(work)
        env = dict(os.environ, XDG_RUNTIME_DIR=work, WAYLAND_DISPLAY='pen-abi', HOME=work,
                   XDG_CACHE_HOME=str(private/'cache'), FONTCONFIG_FILE=str(root/'fonts.conf'),
                   XKB_CONFIG_ROOT=str(root/'share/X11/xkb'), LIBGL_DRIVERS_PATH='/dev/null',
                   GBM_BACKENDS_PATH='/dev/null', GBM_DRIVERS_PATH='/dev/null',
                   CHROMIUM_PANEL_WIDTH='640', CHROMIUM_PANEL_HEIGHT='360',
                   CHROMIUM_CONTENT_X='0', CHROMIUM_CONTENT_Y='0',
                   WESTON_MODULE_MAP=f'headless-backend.so={headless}')
        for key in ('CHROMIUM_SESSION_ID', 'CHROMIUM_VAR_DIR', 'WAYLAND_SOCKET'):
            env.pop(key, None)
        for name, code, output in (('libexec/browser-spawn', 125, ''),
                                   ('browser-supervisor', 2, 'invalid session identity'),
                                   ('pen_browser', 2, 'Invalid pen-memory-policy')):
            args = ['--pen-runtime', '--pen-memory-policy=invalid-abi-smoke'] if name == 'pen_browser' else []
            result = subprocess.run([*command, root/name, *args], capture_output=True, text=True, env=env, timeout=15)
            assert result.returncode == code and output in result.stderr and 'error while loading' not in result.stderr, result
        subprocess.run([*command, root/'pen_state', work, 'gpu-mode', 'off'],
                       check=True, env=env, timeout=15)
        assert (private/'gpu-mode').read_text() == 'off'
        if (root/'libexec/pen-gpu-probe').is_file():
            missing = private/'no-drm-device'
            result = subprocess.run([*command, '-E', 'LD_LIBRARY_PATH='+str(root/'gpu/mali/lib')+':'+libs,
                root/'libexec/pen-gpu-probe', missing], capture_output=True, text=True, env=env, timeout=15)
            assert result.returncode == 10 and f'open {missing} failed errno=2' in result.stderr, result
        with (logs/'weston.log').open('w') as compositor_log, (logs/'browser.log').open('w') as browser_log:
            weston = subprocess.Popen([*command, root/'weston', '--no-config', '--backend=headless-backend.so',
                '--shell='+str(root/'modules/pen-shell.so'), '--socket=pen-abi', '--use-pixman',
                '--width=640', '--height=360', '--idle-time=0'], env=env,
                stdout=compositor_log, stderr=subprocess.STDOUT)
            try:
                socket = private/'pen-abi'
                wait_for(weston, lambda: socket.exists() and stat.S_ISSOCK(socket.stat().st_mode), 15)
                session = uuid.uuid4().hex
                page = private/'abi.html'
                page.write_text('<title>ABI probe</title><body>Chromium 2.31</body>')
                # QEMU user mode here does not register binfmt or execute
                # guest children. Single-process is confined to this test.
                browser = subprocess.Popen([*command, root/'pen_browser', '--pen-runtime',
                    '--ozone-platform=wayland', '--disable-gpu', '--disable-background-networking',
                    '--no-zygote', '--single-process', '--no-sandbox', '--user-data-dir='+str(private/'profile'),
                    '--pen-panel-width=640', '--pen-panel-height=360', '--pen-control-generation=1',
                    '--pen-renderer-status=cpu-off', '--pen-session='+session, '--pen-workdir='+work,
                    page.as_uri()], env=env, stdout=browser_log, stderr=subprocess.STDOUT,
                    start_new_session=True)
                ready = private/'browser-ready'
                try:
                    # This fixture launches Chromium directly, with no supervisor
                    # to promote the private presentation receipt to a session ID.
                    receipt = f'{session}\n1\n{browser.pid}'
                    wait_for(browser, lambda: ready.exists() and ready.read_text() == receipt, 30)
                finally:
                    terminate(browser)
            finally:
                terminate(weston)
    print('AArch64 glibc 2.31: helpers executed, headless Weston started and Chromium presented its native UI')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, required=True)
    parser.add_argument('--sysroot', type=Path, required=True)
    parser.add_argument('--qemu', type=Path, required=True)
    parser.add_argument('--headless-backend', type=Path, required=True)
    parser.add_argument('--logs', type=Path, required=True)
    args = parser.parse_args()
    smoke(args.runtime.resolve(), args.sysroot.resolve(), args.qemu.resolve(),
          args.headless_backend.resolve(), args.logs.resolve())
