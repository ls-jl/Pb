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
"""Build a fingerprinted ARM64-only RGA visibility experiment, not a runtime."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile

PROJECT=Path(__file__).resolve().parents[1]
ROOT=Path(os.environ.get('CHROMIUM_PEN_ROOT','/srv/Pb-build/Pb'))
SDK=Path(os.environ.get('CHROMIUM_SDK_ROOT','/srv/Pb-build/sdk'))/'debian12-arm64'
HEADERS=Path(os.environ.get('RGA_HEADERS_ROOT',str(ROOT/'sources/librga-headers')))
REVISION='97bff5e9c49d6ec2edfb245993cc77425db85bea'
LIBRARY_SHA='8935a536e27ec6a88b258a7886ab656076317d5aedfa9edd9aa0019a752ebc3c'

def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def main():
    library=Path(os.environ['CHROMIUM_RGA_PROBE_LIBRARY']).resolve(strict=True)
    assert subprocess.check_output(['git','-C',str(HEADERS),'rev-parse','HEAD'],text=True).strip()==REVISION,'Pinned RGA headers required'
    assert not subprocess.check_output(['git','-C',str(HEADERS),'status','--porcelain','--untracked-files=no'],text=True).strip(),'Modified RGA headers refused'
    names=('chromium/tests/pen-visibility-copy-probe.c','chromium/platform/pen-visibility.c',
        'chromium/platform/pen-visibility.h','chromium/platform/pen-kms.h','chromium/platform/pen-time.h',
        'chromium/shared/pen-host-scene.h','chromium/shared/pen-host-scene-wire.h',
        'scripts/build_chromium_visibility_copy_probe.py')
    transfer_sources=[PROJECT/'chromium/platform'/name for name in ('pen-visibility-copy.c','pen-copy-client.c','pen-cached-gem.c')]
    compiler=Path(shutil.which('clang-18')).resolve(strict=True)
    linker=Path(shutil.which('ld.lld-18')).resolve(strict=True)
    abi_checker=PROJECT/'scripts/verify_elf_abi.mjs'
    inputs={str(PROJECT/n):digest(PROJECT/n) for n in names}
    inputs[str(library)]=digest(library)
    inputs[str(abi_checker)]=digest(abi_checker)
    for path in sorted((HEADERS/'include').rglob('*')):
        if path.is_file():inputs[str(path.resolve())]=digest(path)
    for path in (HEADERS/'COPYING',compiler,linker,SDK/'usr/lib/aarch64-linux-gnu/libdrm.so'):
        inputs[str(path.resolve(strict=True))]=digest(path)
    flags=['--target=aarch64-linux-gnu','--sysroot='+str(SDK),'-std=c11','-O2','-Wall','-Wextra','-Werror',
        '-I'+str(SDK/'usr/include/libdrm'),'-I'+str(HEADERS/'include')]
    for unit in [PROJECT/names[0],*transfer_sources]:
        dependencies=subprocess.check_output([str(compiler),*flags,'-M','-MT','probe',str(unit)],text=True)
        assert dependencies.startswith('probe:')
        for name in shlex.split(dependencies[len('probe:'):].replace('\\\n',' ')):
            path=Path(name).resolve(strict=True);inputs[str(path)]=digest(path)
    assert str((HEADERS/'include/im2d.h').resolve()) in inputs
    assert not any(name.endswith('/fixtures/rga-copy-abi.h') for name in inputs),'Host ABI mock refused in ARM64 probe'
    assert inputs[str(library)]==LIBRARY_SHA,'Unpinned experiment library refused'
    fingerprint=hashlib.sha256(json.dumps(inputs,sort_keys=True).encode()).hexdigest()
    parent=ROOT/'build';parent.mkdir(parents=True,exist_ok=True)
    output=parent/('visibility-copy-probe-'+fingerprint[:16])
    with (ROOT/'build.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        assert not output.exists(),'Keep prior experiment outputs immutable; inspect its manifest rather than overwrite'
        stage=Path(tempfile.mkdtemp(prefix='visibility-copy-probe-stage-',dir=parent))
        command=[str(compiler),*flags,'-fuse-ld=lld-18',str(PROJECT/names[0]),*map(str,transfer_sources),'-ldrm','-ldl','-o',str(stage/'probe')]
        with (stage/'build.log').open('x') as log:
            subprocess.run(command,check=True,stdout=log,stderr=subprocess.STDOUT)
            subprocess.run(['node',str(abi_checker),str(stage/'probe')],check=True,stdout=log,stderr=subprocess.STDOUT)
        assert all(digest(Path(name))==value for name,value in inputs.items()),'Input changed during compilation'
        shutil.copy2(library,stage/'librga.so.2')
        shutil.copy2((SDK/'usr/lib/aarch64-linux-gnu/libdrm.so').resolve(strict=True),stage/'libdrm.so.2')
        shutil.copy2(HEADERS/'COPYING',stage/'RGA-headers-COPYING')
        subprocess.run(['node',str(abi_checker),str(stage/'librga.so.2')],check=True)
        subprocess.run(['node',str(abi_checker),str(stage/'libdrm.so.2')],check=True)
        report=dict(kind='visibility_copy_probe',header_revision=REVISION,header_repository='https://github.com/airockchip/librga',
            inputs=inputs,input_fingerprint=fingerprint,compile_command=command,
            compiler_sha256=digest(compiler),linker_sha256=digest(linker),
            compiler=subprocess.check_output([str(compiler),'--version'],text=True),
            library_sha256=LIBRARY_SHA,probe_sha256=digest(stage/'probe'),
            outputs={name:digest(stage/name) for name in ('probe','librga.so.2','libdrm.so.2','RGA-headers-COPYING')},
            production_runtime_modified=False,hardware_accepted=False,public_delivery_accepted=False,
            limits=['Header revision is not a claimed source revision for the existing 1.9.2 binary.',
                'Binds actual preprocessor inputs; no complete target firmware/SDK-link closure acceptance is claimed.',
                'Private destination buffers only; no DRM commit/modeset or input authority.',
                'Full-coverage scan/copy and CPU sync are separate components; no total authority-check cost is claimed.',
                'RGA success does not establish dynamic-source fence/ownership or physical scanout correctness.'])
        (stage/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
        stage.rename(output)
    print(output)

if __name__=='__main__':main()
