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
"""Build an isolated, source-bound GPU reduction probe, never edit a runtime."""
import argparse
import fcntl
import hashlib
import json
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT/'chromium'))
from sdk_config import SDKConfig
ROOT = SDKConfig().root
SDK = SDKConfig().sysroot


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime', type=Path, required=True)
    args = parser.parse_args()
    runtime = args.runtime.resolve(strict=True)
    subprocess.run([sys.executable, str(PROJECT/'chromium/verify_runtime.py'), str(runtime), '--read-only'], check=True)
    manifest = json.loads((runtime/'runtime-manifest.json').read_text())
    assert manifest['gpu_library_scope']['default'] == 'scoped' and manifest['mali_redistribution']
    assert shutil.disk_usage(ROOT).free >= 20*1024**3, 'Keep the20GiB root reserve'
    compiler = Path(shutil.which('clang-18')).resolve(strict=True)
    linker = Path(shutil.which('ld.lld-18')).resolve(strict=True)
    checker = PROJECT/'scripts/verify_elf_abi.mjs'
    sources = [PROJECT/'chromium/platform/pen-alpha-gpu.c', PROJECT/'chromium/tests/pen-alpha-gpu-device.c']
    flags = ['--target=aarch64-linux-gnu', '--sysroot='+str(SDK), '-std=c11', '-O2', '-Wall', '-Wextra', '-Werror',
             '-I'+str(SDK/'usr/include/libdrm')]
    inputs = {str(p): digest(p) for p in (Path(__file__).resolve(), compiler, linker, checker, runtime/'runtime-manifest.json')}
    for source in sources:
        text = subprocess.check_output([str(compiler), *flags, '-M', '-MT', 'alpha', str(source)], text=True)
        assert text.startswith('alpha:')
        for name in shlex.split(text[6:].replace('\\\n', ' ')):
            path = Path(name).resolve(strict=True)
            inputs[str(path)] = digest(path)
    runtime_files = {r['path']:r['sha256'] for r in manifest['files']}
    libraries = ['libEGL.so.1', 'libGLESv2.so.2', 'libgbm.so.1', 'libmali.so.1', 'libpen-mali-gbm-compat.so']
    copies = {runtime/'gpu/mali/lib'/name: 'lib/'+name for name in libraries}
    copies[runtime/'lib/libdrm.so.2'] = 'lib/libdrm.so.2'
    for path in (runtime/'share/licenses/mali').rglob('*'):
        if path.is_file(): copies[path] = 'licenses/mali/'+str(path.relative_to(runtime/'share/licenses/mali'))
    for path in copies:
        assert digest(path) == runtime_files[str(path.relative_to(runtime))], 'Changed runtime input'
        inputs[str(path)] = digest(path)
    copies[PROJECT/'LICENSE'] = 'licenses/project-LICENSE'
    copies[SDK/'usr/share/doc/libdrm2/copyright'] = 'licenses/libdrm-COPYRIGHT'
    for path in copies: inputs[str(path)] = digest(path)
    # Bind the SDK link inputs even though shipped implementations are the
    # separately verified Mali/DRM runtime libraries.
    for name in ['libEGL.so','libGLESv2.so','libgbm.so','libdrm.so','libc.so']:
        path = (SDK/'usr/lib/aarch64-linux-gnu'/name).resolve(strict=True)
        inputs[str(path)] = digest(path)
    libc = (SDK/'lib/aarch64-linux-gnu/libc.so.6').resolve(strict=True)
    inputs[str(libc)] = digest(libc)
    fingerprint = hashlib.sha256(json.dumps(dict(inputs=inputs,flags=flags),sort_keys=True).encode()).hexdigest()
    output = ROOT/'build'/('gpu-alpha-'+fingerprint[:16])
    with (ROOT/'build.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert not output.exists(), 'Prior experiment output is immutable'
        stage = Path(tempfile.mkdtemp(prefix='gpu-alpha-stage-',dir=output.parent))
        command = [str(compiler),*flags,'-fuse-ld=lld-18',*map(str,sources),'-lEGL','-lGLESv2','-lgbm','-ldrm','-o',str(stage/'probe')]
        with (stage/'build.log').open('x') as log:
            subprocess.run(command,check=True,stdout=log,stderr=subprocess.STDOUT)
            for src,name in copies.items():
                dst=stage/name;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dst)
            for path in [stage/'probe',*(stage/'lib').iterdir()]:
                subprocess.run(['node',str(checker),str(path)],check=True,stdout=log,stderr=subprocess.STDOUT)
        assert all(digest(Path(name))==value for name,value in inputs.items()), 'Source changed during build'
        files = {str(p.relative_to(stage)):digest(p) for p in stage.rglob('*') if p.is_file()}
        report = dict(kind='owned_gpu_alpha_probe_v1',input_fingerprint=fingerprint,inputs=inputs,outputs=files,flags=flags,
            compile_command=command,runtime_manifest_sha256=digest(runtime/'runtime-manifest.json'),
            browser_integration_accepted=False,hardware_accepted=False,production_runtime_modified=False,
            limits=['Offscreen own dumb buffers only; no host pixels, plane, modeset or input authority.',
                    'Dedicated GLES3.1 context, not integrated into Weston; no browser performance claim.',
                    'Same licensed Mali runtime; no driver, module, refresh or memory-policy changes.'])
        (stage/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
        stage.rename(output)
    print(output)


if __name__ == '__main__':
    main()
