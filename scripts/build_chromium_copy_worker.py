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
"""Build the isolated copy worker and private-buffer trial; no runtime promotion."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile

from build_chromium_visibility_copy_probe import PROJECT,ROOT,SDK,digest


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rga-source',type=Path,required=True,help='Explicit verified Linux source candidate')
    args=parser.parse_args()
    os.umask(0o022)
    sys.path.insert(0,str(PROJECT/'chromium'))
    from visibility_copy_policy import SOURCE_KIND,verify_inputs
    from rga_source import SPEC,LOCK,verify_candidate
    args.rga_source=args.rga_source.resolve(strict=True)
    rga_source=verify_candidate(args.rga_source)
    headers=args.rga_source/'include/rga'
    library=args.rga_source/'lib/librga.so.2'
    copying=args.rga_source/'licenses/rga/COPYING'
    revision='source:'+json.loads(SPEC.read_text())['component_tree']
    compiler=Path(shutil.which('clang-18')).resolve(strict=True)
    linker=Path(shutil.which('ld.lld-18')).resolve(strict=True)
    checker=PROJECT/'scripts/verify_elf_abi.mjs'
    inputs={str(p.resolve()):digest(p) for p in (Path(__file__),PROJECT/'scripts/build_chromium_visibility_copy_probe.py',
        compiler,linker,checker,library,copying)}
    inputs.update(rga_source['inputs'])
    for p in (SPEC,LOCK,PROJECT/'chromium/rga_source.py',PROJECT/'chromium/visibility_copy_policy.py',args.rga_source/'rga-manifest.json'):
        inputs[str(p.resolve())]=digest(p)
    # Compatibility inputs are not claimed as units compiled into the worker.
    peers={name:digest(PROJECT/name) for name in ('chromium/platform/pen-copy-client.c','chromium/platform/pen-copy-client.h',
        'chromium/platform/pen-copy-wire.h','chromium/platform/pen-time.h','chromium/platform/pen-visibility-copy.c',
        'chromium/platform/pen-visibility-copy.h','chromium/platform/pen-cached-gem.c','chromium/platform/pen-cached-gem.h',
        'chromium/platform/pen-visibility.c','chromium/platform/pen-input.c')}
    inputs.update({str(PROJECT/name):sha for name,sha in peers.items()})
    flags=['--target=aarch64-linux-gnu','--sysroot='+str(SDK),'-std=c11','-O2','-Wall','-Wextra','-Werror',
        '-I'+str(headers)]
    sources={'root/libexec/pen-vis-copy':PROJECT/'chromium/platform/pen-copy-worker.c',
        'probe':PROJECT/'chromium/tests/pen-copy-device.c'}
    for source in sources.values():
        dependencies=subprocess.check_output([str(compiler),*flags,'-M','-MT','copy',str(source)],text=True)
        assert dependencies.startswith('copy:')
        for name in shlex.split(dependencies[5:].replace('\\\n',' ')):
            p=Path(name).resolve(strict=True);inputs[str(p)]=digest(p)
    assert str((headers/'im2d.h').resolve()) in inputs
    assert not any('/fixtures/' in path for path in inputs),'Host-only ABI mock refused'
    fingerprint=hashlib.sha256(json.dumps(dict(inputs=inputs,flags=flags),sort_keys=True).encode()).hexdigest()
    parent=ROOT/'build';parent.mkdir(parents=True,exist_ok=True)
    output=parent/('copy-worker-'+fingerprint[:16])
    with (ROOT/'build.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        assert not output.exists(),'Prior candidate is immutable; verify its manifest instead of overwriting'
        stage=Path(tempfile.mkdtemp(prefix='copy-worker-stage-',dir=parent))
        (stage/'root/libexec/visibility').mkdir(parents=True)
        (stage/'root/lib').mkdir()
        commands=[]
        with (stage/'build.log').open('x') as log:
            for name,source in sources.items():
                command=[str(compiler),*flags,'-fuse-ld=lld-18',str(source),'-ldl','-o',str(stage/name)]
                subprocess.run(command,check=True,stdout=log,stderr=subprocess.STDOUT);commands.append(command)
                subprocess.run(['node',str(checker),str(stage/name)],check=True,stdout=log,stderr=subprocess.STDOUT)
            shutil.copy2(library,stage/'root/libexec/visibility/librga.so.2')
            from rga_output_policy import payload as rga_payload
            names=['rga-manifest.json',*(name for name in rga_payload(json.loads(SPEC.read_text())) if name!='lib/librga.so.2')]
            for name in names:
                target=stage/'rga'/name;target.parent.mkdir(parents=True,exist_ok=True)
                shutil.copy2(args.rga_source/name,target)
            subprocess.run(['node',str(checker),str(stage/'root/libexec/visibility/librga.so.2')],check=True,stdout=log,stderr=subprocess.STDOUT)
        assert all(digest(Path(path))==sha for path,sha in inputs.items()),'Inputs changed during build'
        outputs={str(p.relative_to(stage)):digest(p) for p in sorted(stage.rglob('*')) if p.is_file() and p.name!='build.log'}
        report=dict(kind=SOURCE_KIND,integration_revision=2,wire_protocol='copy-v1',
            input_fingerprint=fingerprint,inputs=inputs,flags=flags,peer_inputs=peers,
            outputs=outputs,compile_commands=commands,header_revision=revision,library_sha256=digest(library),
            compiler=subprocess.check_output([str(compiler),'--version'],text=True),
            production_runtime_modified=False,hardware_accepted=False,public_delivery_accepted=False,
            limits=['No DRM/input authority or browser integration acceptance.',
                'Source-bound dependency is not browser input/performance or public-delivery acceptance.',
                'Worker requires pidfd and spawn close-from; unknown completion keeps buffers pinned until confirmed exit.',
                'Worker link closure and firmware compatibility remain separate from the delivered RGA source build.'])
        report.update(rga_source=rga_source,rga_manifest_sha256=digest(args.rga_source/'rga-manifest.json'))
        verify_inputs(report)
        (stage/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');stage.rename(output)
    print(output)


if __name__=='__main__':main()
