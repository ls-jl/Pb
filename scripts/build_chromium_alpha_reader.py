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
"""Build an isolated CPU alpha-reader experiment; never edit a runtime."""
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


def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def main():
    assert shutil.disk_usage(ROOT).free>=20*1024**3,'Keep the20GiB build reserve'
    compiler=Path(shutil.which('clang-18')).resolve(strict=True)
    linker=Path(shutil.which('ld.lld-18')).resolve(strict=True)
    checker=PROJECT/'scripts/verify_elf_abi.mjs'
    library=(SDK/'usr/lib/aarch64-linux-gnu/libdrm.so').resolve(strict=True)
    notice=SDK/'usr/share/doc/libdrm2/copyright'
    sources={'reader':PROJECT/'chromium/platform/pen-alpha-worker.c',
             'probe':PROJECT/'chromium/tests/pen-alpha-device.c'}
    inputs={str(p.resolve()):digest(p) for p in (Path(__file__),compiler,linker,checker,library,notice)}
    # Pair the helper with the actual backend peer; these are compatibility
    # inputs, not falsely claimed as units compiled into the helper.
    peers={name:digest(PROJECT/name) for name in ('chromium/platform/pen-copy-client.c',
        'chromium/platform/pen-copy-client.h','chromium/platform/pen-visibility.c','chromium/platform/pen-input.c',
        'chromium/platform/pen-alpha-wire.h','chromium/platform/pen-time.h')}
    inputs.update({str(PROJECT/name):value for name,value in peers.items()})
    flags=['--target=aarch64-linux-gnu','--sysroot='+str(SDK),'-std=c11','-O2','-Wall','-Wextra','-Werror',
           '-I'+str(SDK/'usr/include/libdrm')]
    for source in sources.values():
        dependencies=subprocess.check_output([str(compiler),*flags,'-M','-MT','alpha',str(source)],text=True)
        assert dependencies.startswith('alpha:')
        for name in shlex.split(dependencies[6:].replace('\\\n',' ')):
            path=Path(name).resolve(strict=True);inputs[str(path)]=digest(path)
    assert not any('/fixtures/' in path for path in inputs),'Host DMA mock cannot enter ARM64 build'
    fingerprint=hashlib.sha256(json.dumps(dict(inputs=inputs,flags=flags),sort_keys=True).encode()).hexdigest()
    parent=ROOT/'build';parent.mkdir(parents=True,exist_ok=True)
    output=parent/('alpha-reader-'+fingerprint[:16])
    with (ROOT/'build.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        assert not output.exists(),'Prior probe output is immutable'
        stage=Path(tempfile.mkdtemp(prefix='alpha-reader-stage-',dir=parent));(stage/'lib').mkdir()
        commands=[]
        with (stage/'build.log').open('x') as log:
            for name,source in sources.items():
                command=[str(compiler),*flags,'-fuse-ld=lld-18',str(source),
                         *(['-ldrm'] if name=='probe' else []),'-o',str(stage/name)]
                subprocess.run(command,check=True,stdout=log,stderr=subprocess.STDOUT);commands.append(command)
                subprocess.run(['node',str(checker),str(stage/name)],check=True,stdout=log,stderr=subprocess.STDOUT)
            shutil.copy2(library,stage/'lib/libdrm.so.2');shutil.copy2(notice,stage/'libdrm-COPYRIGHT')
            subprocess.run(['node',str(checker),str(stage/'lib/libdrm.so.2')],check=True,stdout=log,stderr=subprocess.STDOUT)
        assert all(digest(Path(name))==value for name,value in inputs.items()),'Input changed during build'
        report=dict(kind='cpu_alpha_reader_experiment_v2',protocol='alpha-v2',input_fingerprint=fingerprint,inputs=inputs,flags=flags,
            peer_inputs=peers,
            compile_commands=commands,compiler=subprocess.check_output([str(compiler),'--version'],text=True),
            outputs={name:digest(stage/name) for name in ('reader','probe','lib/libdrm.so.2','libdrm-COPYRIGHT')},
            production_runtime_modified=False,browser_integration_accepted=False,hardware_accepted=False,
            limits=['Only owned dumb buffers; no framebuffer/plane/modeset, framework pixels or input authority.',
                    'CPU scan worker only; no Mali, RGA, site data or driver changes.',
                    'Native probe is not browser throughput, event-loop, active-source or physical-scanout acceptance.',
                    'Preprocessor/compiler/linker/library hashes are bound, not a complete SDK-link provenance audit.'])
        (stage/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');stage.rename(output)
    print(output)


if __name__=='__main__':main()
