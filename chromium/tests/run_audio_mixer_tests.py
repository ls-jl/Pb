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
"""Run actual ARM64 mixer/graph tests in an isolated, bounded device directory."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys

parser=argparse.ArgumentParser()
parser.add_argument('--serial',required=True)
parser.add_argument('--runtime',required=True,type=Path)
parser.add_argument('--binary',required=True,type=Path)
parser.add_argument('--output',required=True,type=Path)
args=parser.parse_args()
project=Path(__file__).resolve().parents[2]
subprocess.run([sys.executable,str(project/'chromium/verify_runtime.py'),str(args.runtime)],check=True)
subprocess.run(['node',str(project/'scripts/verify_elf_abi.mjs'),str(args.binary)],check=True)
manifest=json.loads((args.runtime/'runtime-manifest.json').read_text())
assert 'services/audio:pen_audio_mixer_tests' in manifest['build']['command']
args.output.mkdir(parents=True,exist_ok=False,mode=0o700)
q=shlex.quote
def adb(*command):
    return subprocess.check_output(['adb','-s',args.serial,*map(str,command)],stdin=subprocess.DEVNULL,
        text=True,encoding='utf-8',errors='surrogateescape',timeout=90).replace('\r','')
def shell(command):return adb('shell',command)
assert shell('uname -m').strip()=='aarch64' and 'YoudaoDictionaryPen' in shell('hostname')
assert not shell('pidof pen_browser weston browser-supervisor || true').strip()
miniapp=shell('pidof miniapp').strip();assert miniapp.isdecimal()
birth=shell("awk '{print $22}' /proc/"+miniapp+'/stat').strip()
taint=shell('cat /proc/sys/kernel/tainted').strip()
remote=shell('mktemp -d /userdisk/pen-audio-mixer-unit.XXXXXX').strip()
assert re.fullmatch(r'/userdisk/pen-audio-mixer-unit\.[A-Za-z0-9]+',remote)
result={'kind':'actual-arm64-audio-mixer-tests','binary_sha256':hashlib.sha256(args.binary.read_bytes()).hexdigest(),
    'runtime_manifest_sha256':hashlib.sha256((args.runtime/'runtime-manifest.json').read_bytes()).hexdigest(),
    'restored':False,'verified':False}
try:
    adb('push',args.binary,remote+'/tests')
    adb('push',args.runtime/'lib',remote+'/lib')
    shell('chmod 700 '+q(remote) +' '+q(remote+'/tests'))
    actual=shell('sha256sum '+q(remote+'/tests')).split()[0]
    assert actual==result['binary_sha256']
    text=shell('ulimit -c 0; LD_LIBRARY_PATH='+q(remote+'/lib')+' '+q(remote+'/tests')+
        ' --gtest_output=json:'+q(remote+'/tests.json')+'; echo UNIT_STATUS:$?')
    (args.output/'stdout.log').write_text(text)
    assert 'UNIT_STATUS:0' in text,text[-3000:]
    data=json.loads(shell('cat '+q(remote+'/tests.json')))
    assert data['failures']==data.get('errors',0)==0 and data['tests']>=3
    names={row['name'] for row in data['testsuites']}
    assert {'PenSingleOutputTest','PenMixingGraph'}<=names,names
    (args.output/'tests.json').write_text(json.dumps(data,indent=2)+'\n')
    result['test_count']=data['tests'];result['verified']=True
finally:
    running=shell('for p in /proc/[0-9]*; do [ "$(readlink "$p/exe" 2>/dev/null)" = '+q(remote+'/tests')+
        ' ] && echo "${p##*/}"; done; true').split()
    assert not running,'Tests still running; preserve owned directory for inspection: '+remote
    shell('rm -r '+q(remote))
    result['restored']=(shell('pidof miniapp').strip()==miniapp and
        shell("awk '{print $22}' /proc/"+miniapp+'/stat').strip()==birth and
        shell('cat /proc/sys/kernel/tainted').strip()==taint and
        shell('test -e '+q(remote)+' && echo present || echo absent').strip()=='absent')
    (args.output/'receipt.json').write_text(json.dumps(result,indent=2)+'\n')
assert result['restored']
print(json.dumps(result,indent=2))
