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
"""Opt-in private-copy capability, independent of GPU/rendering preference."""
import hashlib
import json
from pathlib import Path
import stat

VERSION='worker-v1'
INTEGRATION_REVISION=2
PEERS=('chromium/platform/pen-copy-client.c','chromium/platform/pen-copy-client.h',
       'chromium/platform/pen-copy-wire.h','chromium/platform/pen-time.h',
       'chromium/platform/pen-visibility-copy.c','chromium/platform/pen-visibility-copy.h',
       'chromium/platform/pen-cached-gem.c','chromium/platform/pen-cached-gem.h',
       'chromium/platform/pen-visibility.c','chromium/platform/pen-input.c')
LIBRARY_SHA='8935a536e27ec6a88b258a7886ab656076317d5aedfa9edd9aa0019a752ebc3c'
PAYLOAD={'root/libexec/pen-vis-copy':'libexec/pen-vis-copy',
    'root/libexec/visibility/librga.so.2':'libexec/visibility/librga.so.2',
    'RGA-headers-COPYING':'share/licenses/visibility-copy/RGA-headers-COPYING'}
SOURCE_KIND='visibility_copy_worker_source_v1'


def payload(m):
    if m.get('kind')!=SOURCE_KIND:return PAYLOAD
    from rga_output_policy import payload as rga_payload
    from rga_source import SPEC
    result={key:value for key,value in PAYLOAD.items() if key!='RGA-headers-COPYING'}
    result['rga/rga-manifest.json']='share/licenses/visibility-copy/rga-build.json'
    for name,target in rga_payload(json.loads(SPEC.read_text())).items():
        if name=='lib/librga.so.2':continue
        result['rga/'+name]=target.replace('share/licenses/rga/','share/licenses/visibility-copy/rga/').replace(
            'share/sources/rga/','share/sources/visibility-copy/rga/')
    return result


def verify_source_receipt(m):
    from rga_source import SPEC,LOCK,candidate_fingerprint
    source=m['rga_source'];spec=json.loads(SPEC.read_text());files=json.loads(LOCK.read_text())['files']
    assert source['kind']=='rga_source_candidate_v1'
    assert source['source_spec_sha256']==digest(SPEC) and source['source_lock_sha256']==digest(LOCK)
    assert candidate_fingerprint(source['inputs'],source['workspace'],source['configuration'],files)==source['input_fingerprint']
    assert m['header_revision']=='source:'+spec['component_tree']
    assert m['library_sha256']==source['files']['lib/librga.so.2']
    assert m['outputs']['rga/rga-manifest.json']==m['rga_manifest_sha256']
    for name in ('share/sources/librga-source.tar.gz',*('licenses/rga/'+n for n in spec['notices'])):
        assert m['outputs']['rga/'+name]==source['files'][name]
    for name,expected in spec['notices'].items():
        assert source['files']['licenses/rga/'+name]==expected,'Changed original RGA notice'
    for name,expected in ((str(SPEC),digest(SPEC)),(str(LOCK),digest(LOCK))):
        assert m['inputs'].get(name)==expected,'Unbound RGA source specification'
    receipts=[p for p in m['inputs'] if p.endswith('/rga-manifest.json')]
    assert len(receipts)==1 and m['inputs'][receipts[0]]==m['rga_manifest_sha256']
    headers=[p for p in m['inputs'] if p.endswith('/include/rga/im2d.h')]
    assert len(headers)==1 and m['inputs'][headers[0]]==source['files']['include/rga/im2d.h']==files['im2d_api/im2d.h']


def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def verify_inputs(m):
    assert m['kind'] in ('visibility_copy_worker_experiment_v2',SOURCE_KIND) and m['production_runtime_modified'] is False
    assert m['integration_revision']==INTEGRATION_REVISION and m['wire_protocol']=='copy-v1'
    source=m['kind']==SOURCE_KIND
    assert set(m['outputs'])==set(payload(m))|{'probe'}
    if source:verify_source_receipt(m)
    else:
        assert m['header_revision']=='97bff5e9c49d6ec2edfb245993cc77425db85bea'
        assert m['library_sha256']==LIBRARY_SHA
    assert m['library_sha256']==m['outputs']['root/libexec/visibility/librga.so.2']
    assert '--target=aarch64-linux-gnu' in m['flags'] and not any('PEN_VIS_COPY_ABI' in x for x in m['flags'])
    required=('platform/pen-copy-client.c','platform/pen-copy-client.h','platform/pen-copy-wire.h',
        'platform/pen-copy-worker.c','platform/pen-time.h','platform/pen-visibility-scan.h','tests/pen-copy-device.c')
    assert all(any(name.endswith('/chromium/'+suffix) for name in m['inputs']) for suffix in required)
    suffixes=('scripts/build_chromium_copy_worker.py','scripts/build_chromium_visibility_copy_probe.py','scripts/verify_elf_abi.mjs')
    if source:suffixes+=('chromium/rga_source.py','chromium/visibility_copy_policy.py')
    else:suffixes+=('librga-headers/COPYING',)
    for suffix in suffixes:
        assert any(name.endswith('/'+suffix) for name in m['inputs']),'Missing copy builder/license input: '+suffix
    assert any(name.endswith('/include/rga/im2d.h' if source else '/librga-headers/include/im2d.h') for name in m['inputs'])
    assert not any('/fixtures/' in name for name in m['inputs'])
    assert set(m['peer_inputs'])==set(PEERS),'Incomplete copy integration binding'
    for name,sha in m['peer_inputs'].items():
        paths=[p for p in m['inputs'] if p.endswith('/'+name)]
        assert len(paths)==1 and m['inputs'][paths[0]]==sha,'Unbound copy peer: '+name
    commands=m.get('compile_commands')
    assert isinstance(commands,list) and len(commands)==2 and all(isinstance(c,list) and c and
        all(isinstance(v,str) for v in c) for c in commands),'Missing copy compile commands'
    compiler=commands[0][0] if commands[0] else ''
    assert compiler in m['inputs'] and Path(compiler).is_absolute(),'Unbound copy compiler'
    assert str(Path(compiler).with_name('lld')) in m['inputs'],'Unbound copy linker'
    units=('platform/pen-copy-worker.c','tests/pen-copy-device.c');outputs=('root/libexec/pen-vis-copy','probe')
    stages=[]
    for command,unit,output in zip(commands,units,outputs):
        sources=[name for name in m['inputs'] if name.endswith('/chromium/'+unit)]
        assert len(sources)==1 and len(command)==len(m['flags'])+6,'Unexpected copy compile command'
        expected=[compiler,*m['flags'],'-fuse-ld=lld-18',sources[0],'-ldl','-o']
        assert command[:-1]==expected,'Copy flags/units differ from fingerprint'
        destination=Path(command[-1]);parts=Path(output).parts
        assert destination.is_absolute() and destination.parts[-len(parts):]==parts,'Unexpected copy output'
        stages.append(destination.parents[len(parts)-1])
    assert stages[0]==stages[1],'Copy commands belong to different stages'
    fingerprint=hashlib.sha256(json.dumps(dict(inputs=m['inputs'],flags=m['flags']),sort_keys=True).encode()).hexdigest()
    assert m['input_fingerprint']==fingerprint
    return fingerprint


def verify_candidate(directory):
    assert not Path(directory).is_symlink(),'Linked copy candidate refused'
    directory=Path(directory).resolve(strict=True);m=json.loads((directory/'manifest.json').read_text())
    assert directory.name=='copy-worker-'+verify_inputs(m)[:16]
    for name,sha in m['inputs'].items():assert digest(Path(name))==sha,'Stale copy source/SDK candidate'
    for name,sha in m['outputs'].items():assert digest(directory/name)==sha,'Changed copy candidate output'
    if m['kind']==SOURCE_KIND:
        from rga_source import LOCK,verify_source_archive
        assert json.loads((directory/'rga/rga-manifest.json').read_text())==m['rga_source']
        verify_source_archive(directory/'rga/share/sources/librga-source.tar.gz',json.loads(LOCK.read_text())['files'])
    return m


def verify_runtime(root,manifest):
    root=Path(root);version=manifest.get('visibility_transfer');receipt=manifest.get('visibility_transfer_inputs')
    assert version in (None,VERSION),'Invalid visibility transfer capability'
    marker=root/'visibility-transfer'
    assert receipt is None or isinstance(receipt,dict),'Malformed copy receipt'
    assert not marker.is_symlink() and marker.exists()==(version is not None),'Visibility transfer marker mismatch'
    targets=set(PAYLOAD.values())|set(payload({'kind':SOURCE_KIND}).values())
    selected=payload(receipt or {})
    for name in targets:
        p=root/name
        assert not p.is_symlink() and p.exists()==(version is not None and name in selected.values()),'Visibility transfer payload mismatch'
    if version is None:
        assert receipt is None,'Unexpected visibility transfer inputs'
        return
    assert manifest.get('engine')=='pen_browser' and manifest.get('platform',{}).get('available')=='cooperative'
    assert manifest.get('distribution_variant')=='gpu-private','Visibility copy is an explicit GPU experiment only'
    assert manifest.get('visibility_reader') is None,'Two visibility owners cannot share one view'
    assert marker.is_file() and not marker.stat().st_mode&0o022 and marker.read_text()==VERSION+'\n'
    assert isinstance(receipt,dict);verify_inputs(receipt)
    for name,target in selected.items():
        p=root/target;mode=p.stat().st_mode
        assert stat.S_ISREG(mode) and not mode&0o022 and digest(p)==receipt['outputs'][name]
    if receipt['kind']==SOURCE_KIND:
        from rga_source import LOCK,verify_source_archive
        assert json.loads((root/'share/licenses/visibility-copy/rga-build.json').read_text())==receipt['rga_source']
        verify_source_archive(root/'share/sources/visibility-copy/rga/librga-source.tar.gz',json.loads(LOCK.read_text())['files'])
    assert root.joinpath('libexec/pen-vis-copy').stat().st_mode&0o111,'Nonexecutable visibility worker'
    assert not list((root/'lib').glob('librga*')),'RGA must stay in the worker-only search location'
    build=manifest['platform']['build']
    for name,sha in receipt['peer_inputs'].items():
        assert build['inputs'].get(name)==sha,'Copy/backend source mismatch: '+name
    for name in ('pen-copy-client.c','pen-visibility-copy.c','pen-cached-gem.c','pen-visibility.c','pen-input.c'):
        assert sum(arg.endswith('/'+name) for arg in build['compile_command'])==1,'Missing compiled copy peer: '+name
