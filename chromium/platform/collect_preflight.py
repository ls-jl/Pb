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
"""Run only bounded kernel/DRM preflights; never pause or launch MiniApp."""
import argparse
import hashlib
import json
import os
import shlex
import subprocess
from pathlib import Path

from elftools.elf.elffile import ELFFile
from gates import assess

parser = argparse.ArgumentParser()
parser.add_argument('--serial', required=True)
parser.add_argument('--runtime', required=True)
parser.add_argument('--binaries', type=Path,
                    default=Path('/srv/Pb-build/Pb/platform-preflight'))
parser.add_argument('--output', type=Path, required=True)
parser.add_argument('--development-no-sandbox', action='store_true',
                    help='Defer kernel sandbox gate for development only; never certify release')
args = parser.parse_args()
os.umask(0o077)
if not args.runtime.startswith('/userdisk/') or '..' in Path(args.runtime).parts:
    raise SystemExit('Require an explicit bundle-owned device runtime')


def adb(command, timeout=25):
    return subprocess.check_output(['adb', '-s', args.serial, 'shell', command],
        text=True, timeout=timeout).replace('\r', '').strip()


def identities():
    result = {}
    for pid in adb('pidof miniapp').split():
        if not pid.isdecimal():
            raise RuntimeError('Invalid MiniApp PID')
        stat = adb(f'cat /proc/{pid}/stat')
        fields = stat[stat.rfind(')') + 2:].split()
        if not fields or fields[0] in ('T', 'Z'):
            raise RuntimeError('MiniApp is paused or exiting; preflight refused')
        result[pid] = fields[19]
    if not result:
        raise RuntimeError('Need a live MiniApp host for the cooperation preflight')
    return result


result = {'schema': 1, 'cutover_ready': False}
try:
    result['architecture'] = adb('uname -m')
    result['hostname'] = adb('uname -n')
    if result['architecture'] != 'aarch64' or not result['hostname'].startswith('YoudaoDictionaryPen-'):
        raise RuntimeError('Not an ARM64 dictionary pen; deployment refused')
    if adb('pidof content_shell pen_browser weston wpe-drm-minimal WPEWebProcess WPENetworkProcess'):
        raise RuntimeError('An existing browser/compositor is active; not stopping it')
    before = identities()
    before_drm = adb('cat /sys/kernel/debug/dri/0/state')
    hashes = {}
    for name in ('sandbox-probe', 'drm-overlay-probe'):
        path = args.binaries / name
        with path.open('rb') as stream:
            if ELFFile(stream)['e_machine'] != 'EM_AARCH64':
                raise RuntimeError('Wrong binary architecture: ' + name)
            stream.seek(0)
            hashes[name] = hashlib.file_digest(stream, 'sha256').hexdigest()
    identity = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()[:12]
    directory = '/userdisk/chromium-platform-preflight/' + identity
    adb('mkdir -p ' + shlex.quote(directory))
    adb('chmod 700 ' + shlex.quote(directory))
    for name, expected in hashes.items():
        target = directory + '/' + name
        subprocess.run(['adb', '-s', args.serial, 'push', str(args.binaries / name), target],
                       check=True, stdout=subprocess.DEVNULL, timeout=15)
        if adb('sha256sum ' + shlex.quote(target)).split()[0] != expected:
            raise RuntimeError('Device binary hash mismatch: ' + name)
    result['binary_sha256'] = hashes
    result['kernel'] = json.loads(adb('timeout 20 ' + shlex.quote(directory + '/sandbox-probe')))
    result['overlay'] = json.loads(adb('env LD_LIBRARY_PATH=' + shlex.quote(args.runtime + '/lib') +
        ' timeout 10 ' + shlex.quote(directory + '/drm-overlay-probe') + ' /dev/dri/card0'))
    after = identities()
    after_drm = adb('cat /sys/kernel/debug/dri/0/state')
    args.output.parent.mkdir(parents=True, exist_ok=True)
    for label, state in (('before', before_drm), ('after', after_drm)):
        snapshot = args.output.with_suffix('.drm-' + label + '.txt')
        snapshot.write_text(state + '\n')
        result['drm_' + label + '_sha256'] = hashlib.sha256(state.encode()).hexdigest()
    result['miniapp_identity_unchanged'] = before == after
    result['drm_state_unchanged'] = before_drm == after_drm
    result['assessment'] = assess(result['kernel'], result['overlay'], before == after,
                                  before_drm == after_drm,
                                  'development-disabled' if args.development_no_sandbox else 'required')
except Exception as error:
    result['error'] = str(error)
    result['assessment'] = {'status': 'probe_error', 'cutover_ready': False}
finally:
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2))
print(json.dumps(result, indent=2))
raise SystemExit(0 if result['assessment']['status'] in
                ('preflight_passed', 'development_preflight_passed') else 3)
