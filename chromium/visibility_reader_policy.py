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
"""Explicit CPU-reader experiment; no default or GPU-performance promotion."""
import hashlib
import json
from pathlib import Path
import stat

VERSION='alpha-v2'
HELPER='libexec/pen-alpha-reader'
PEERS=('chromium/platform/pen-copy-client.c','chromium/platform/pen-copy-client.h',
       'chromium/platform/pen-visibility.c','chromium/platform/pen-input.c',
       'chromium/platform/pen-alpha-wire.h','chromium/platform/pen-time.h')


def digest(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def verify_inputs(m):
    assert m['kind']=='cpu_alpha_reader_experiment_v2' and m['protocol']==VERSION and m['production_runtime_modified'] is False
    assert m['browser_integration_accepted'] is False,'A component build cannot grant browser acceptance'
    assert set(m['outputs'])=={'reader','probe','lib/libdrm.so.2','libdrm-COPYRIGHT'}
    assert '--target=aarch64-linux-gnu' in m['flags'] and not any('ALPHA_TEST' in v or '/fixtures/' in v for v in m['flags'])
    required=('platform/pen-alpha-worker.c','platform/pen-alpha-wire.h','platform/pen-alpha-scan.h',
              'platform/pen-copy-wire.h','platform/pen-visibility-scan.h','platform/pen-time.h','tests/pen-alpha-device.c')
    assert all(any(name.endswith('/chromium/'+suffix) for name in m['inputs']) for suffix in required)
    for suffix in ('scripts/build_chromium_alpha_reader.py','scripts/verify_elf_abi.mjs','usr/share/doc/libdrm2/copyright'):
        assert any(name.endswith('/'+suffix) for name in m['inputs']),'Missing alpha producer/license input'
    assert set(m['peer_inputs'])==set(PEERS)
    for name,value in m['peer_inputs'].items():
        matches=[p for p in m['inputs'] if p.endswith('/'+name)]
        assert len(matches)==1 and m['inputs'][matches[0]]==value,'Unbound backend compatibility input'
    commands=m['compile_commands'];assert isinstance(commands,list) and len(commands)==2
    compiler=commands[0][0]
    assert Path(compiler).is_absolute() and compiler in m['inputs'] and str(Path(compiler).with_name('lld')) in m['inputs']
    stages=[]
    for command,unit,output,libs in zip(commands,('platform/pen-alpha-worker.c','tests/pen-alpha-device.c'),
            ('reader','probe'),((),('-ldrm',))):
        sources=[p for p in m['inputs'] if p.endswith('/chromium/'+unit)]
        assert len(sources)==1
        assert command[:-1]==[compiler,*m['flags'],'-fuse-ld=lld-18',sources[0],*libs,'-o']
        target=Path(command[-1]);assert target.is_absolute() and target.name==output
        stages.append(target.parent)
    assert stages[0]==stages[1]
    fingerprint=hashlib.sha256(json.dumps(dict(inputs=m['inputs'],flags=m['flags']),sort_keys=True).encode()).hexdigest()
    assert fingerprint==m['input_fingerprint']
    return fingerprint


def verify_candidate(directory):
    directory=Path(directory).resolve(strict=True);m=json.loads((directory/'manifest.json').read_text())
    assert directory.name=='alpha-reader-'+verify_inputs(m)[:16]
    for name,value in m['inputs'].items():assert digest(name)==value,'Stale alpha source/SDK inputs'
    for name,value in m['outputs'].items():assert digest(directory/name)==value,'Changed alpha candidate payload'
    return m


def verify_runtime(root,manifest):
    root=Path(root);version=manifest.get('visibility_reader');receipt=manifest.get('visibility_reader_inputs')
    assert version in (None,VERSION),'Unknown visibility reader capability'
    marker=root/'visibility-reader';helper=root/HELPER
    assert not marker.is_symlink() and marker.exists()==(version is not None),'Reader marker mismatch'
    assert not helper.is_symlink() and helper.exists()==(version is not None),'Reader executable mismatch'
    if version is None:
        assert receipt is None,'Unexpected reader inputs';return
    assert manifest.get('visibility_transfer') is None,'Copy and reader cannot both own visibility'
    assert manifest.get('engine')=='pen_browser' and manifest.get('platform',{}).get('available')=='cooperative'
    assert manifest.get('distribution_variant')=='gpu-private','Reader is an explicit GPU experiment'
    assert marker.is_file() and not marker.stat().st_mode&0o022 and marker.read_text()==VERSION+'\n'
    assert isinstance(receipt,dict);verify_inputs(receipt)
    mode=helper.stat().st_mode
    assert stat.S_ISREG(mode) and not mode&0o022 and mode&0o111 and digest(helper)==receipt['outputs']['reader']
    build=manifest['platform']['build']
    for name,value in receipt['peer_inputs'].items():
        assert build['inputs'].get(name)==value,'Reader/backend protocol implementation mismatch'
    for name in ('pen-copy-client.c','pen-visibility.c','pen-input.c'):
        assert sum(arg.endswith('/'+name) for arg in build['compile_command'])==1,'Backend omits reader peer implementation'
