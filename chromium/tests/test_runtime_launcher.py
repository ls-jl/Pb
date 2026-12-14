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
"""Exercise launcher rejection using a verified runtime without copying its ELFs."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

parser = argparse.ArgumentParser()
parser.add_argument('runtime', type=Path)
args = parser.parse_args()
runtime = args.runtime.resolve()
verifier = Path(__file__).resolve().parents[1] / 'verify_runtime.py'
original = json.loads((runtime / 'runtime-manifest.json').read_text())
assert original['engine'] == 'pen_browser'
subprocess.run([sys.executable, str(verifier), str(runtime)], check=True,
               stdout=subprocess.DEVNULL)

cases = [
        ('missing-supervisor', 'Native supervisor and spawn helper ELFs are required'),
        ('extra-shell', 'Native MiniApp runtime must not use run.sh'),
        ('shell-manifest', 'Pen Browser requires the native supervisor')]
if original.get('session_policy'):
    cases.append(('bad-session-policy','Invalid native session policy'))
if original.get('distribution_variant')=='cpu-clean':
    cases.append(('unlisted-private','Unlisted direct MPP runtime payload' if original.get('mpp_backend')=='direct' else
        'CPU runtime contains private GPU or undeclared MPP payload'))
for case, expected in cases:
    with tempfile.TemporaryDirectory(prefix='.pen-launcher-',dir=runtime.parent) as temporary:
        fixture = Path(temporary)
        manifest = json.loads(json.dumps(original))
        def ignore(directory,names):
            if Path(directory)!=runtime:return []
            return ['runtime-manifest.json','elf-verification.json']+(['browser-supervisor'] if case=='missing-supervisor' else [])
        shutil.copytree(runtime,fixture,dirs_exist_ok=True,copy_function=os.link,symlinks=True,ignore=ignore)
        if case=='unlisted-private':(fixture/'libmali-unlisted.so').write_bytes(b'negative fixture only')
        if case in ('missing-supervisor', 'extra-shell'):
            body = b'#!/bin/sh\nexit 0\n'
            (fixture / 'run.sh').write_bytes(body)
            manifest['files'].append({'path': 'run.sh', 'bytes': len(body),
                                      'sha256': hashlib.sha256(body).hexdigest()})
        if case == 'missing-supervisor':
            manifest['files'] = [entry for entry in manifest['files']
                                 if entry['path'] != 'browser-supervisor']
        if case == 'shell-manifest':
            manifest['launcher'] = 'diagnostic_shell'
        if case == 'bad-session-policy':
            # copytree uses hard links: unlink before replacing the negative fixture.
            (fixture/'session-policy').unlink()
            body=b'obsolete\n'
            (fixture/'session-policy').write_bytes(body)
            for entry in manifest['files']:
                if entry['path']=='session-policy':
                    entry.update(bytes=len(body),sha256=hashlib.sha256(body).hexdigest())
        (fixture / 'runtime-manifest.json').write_text(json.dumps(manifest))
        result = subprocess.run([sys.executable, str(verifier), str(fixture)],
                                text=True, capture_output=True, timeout=30)
        assert result.returncode != 0 and expected in result.stderr, (case, result.stderr)
print('Runtime launcher gates passed: missing native ELF, extra run.sh and shell metadata rejected')
