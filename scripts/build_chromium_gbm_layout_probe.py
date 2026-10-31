#!/usr/bin/env python3
"""Build a source/header/link-bound offscreen layout experiment, not a runtime."""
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

from build_chromium_visibility_copy_probe import PROJECT, ROOT, SDK, HEADERS, REVISION, LIBRARY_SHA, digest


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rga-source',type=Path,help='Explicit source-built Linux RGA candidate; never relabel the older binary/header profile')
    args=parser.parse_args()
    assert shutil.disk_usage(ROOT).free>=20*1024**3,'Preserve build-disk reserve'
    source_binding=None
    if args.rga_source:
        sys.path.insert(0,str(PROJECT/'chromium'))
        from rga_source import verify_candidate
        candidate=args.rga_source.resolve(strict=True)
        report=verify_candidate(candidate)
        headers=candidate/'include/rga';rga=candidate/'lib/librga.so.2'
        copying=candidate/'licenses/rga/COPYING'
        source_binding=dict(candidate=str(candidate),manifest_sha256=digest(candidate/'rga-manifest.json'),
            input_fingerprint=report['input_fingerprint'],library_sha256=digest(rga))
    else:
        assert subprocess.check_output(['git','-C',str(HEADERS),'rev-parse','HEAD'],text=True).strip()==REVISION
        assert not subprocess.check_output(['git','-C',str(HEADERS),'status','--porcelain','--untracked-files=no'],text=True).strip()
        headers=HEADERS/'include';rga=PROJECT/'assets/wpe-runtime/lib/librga.so.2';copying=HEADERS/'COPYING'
        assert digest(rga)==LIBRARY_SHA
    compiler=Path(shutil.which('clang-18')).resolve(strict=True)
    linker=Path(shutil.which('ld.lld-18')).resolve(strict=True)
    source=PROJECT/'chromium/tests/pen-gbm-layout-probe.c'
    checker=PROJECT/'scripts/verify_elf_abi.mjs'
    flags=['--target=aarch64-linux-gnu','--sysroot='+str(SDK),'-std=c11','-O2',
        '-Wall','-Wextra','-Werror','-ffunction-sections','-fdata-sections',
        '-I'+str(SDK/'usr/include/libdrm'),'-I'+str(headers)]
    dependencies=subprocess.check_output([str(compiler),*flags,'-M','-MT','probe',str(source)],text=True)
    assert dependencies.startswith('probe:')
    names={Path(s).resolve(strict=True) for s in shlex.split(dependencies[6:].replace('\\\n',' '))}
    names.update((compiler,linker,checker,Path(__file__).resolve(),
        PROJECT/'scripts/build_chromium_visibility_copy_probe.py',rga,copying))
    if source_binding:
        names.update((candidate/'rga-manifest.json',PROJECT/'chromium/rga_source.py',
                      PROJECT/'licenses/rga/source.json',PROJECT/'licenses/rga/source-files.json'))
    for library in ('libEGL.so','libGLESv2.so','libgbm.so','libdrm.so'):
        names.add((SDK/'usr/lib/aarch64-linux-gnu'/library).resolve(strict=True))
    inputs={str(p):digest(p) for p in sorted(names)}
    fingerprint=hashlib.sha256(json.dumps(dict(inputs=inputs,flags=flags),sort_keys=True).encode()).hexdigest()
    parent=ROOT/'build';output=parent/('gbm-layout-probe-'+fingerprint[:16])
    with (ROOT/'build.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        assert not output.exists(),'Prior candidates are immutable; inspect the matching manifest'
        stage=Path(tempfile.mkdtemp(prefix='gbm-layout-stage-',dir=parent))
        command=[str(compiler),*flags,'-fuse-ld=lld-18',str(source),'-Wl,--gc-sections',
            '-lEGL','-lGLESv2','-lgbm','-ldrm','-ldl','-o',str(stage/'probe')]
        with (stage/'build.log').open('x') as log:
            subprocess.run(command,check=True,stdout=log,stderr=subprocess.STDOUT)
            subprocess.run(['node',str(checker),str(stage/'probe')],check=True,stdout=log,stderr=subprocess.STDOUT)
        from elftools.elf.elffile import ELFFile
        with (stage/'probe').open('rb') as stream:
            elf=ELFFile(stream);symbols={s.name for s in elf.get_section_by_name('.dynsym').iter_symbols()}
        forbidden={'drmModeAddFB','drmModeAddFB2','drmModeSetCrtc','drmModeAtomicCommit','drmSetMaster','drmDropMaster'}
        assert not symbols&forbidden,'Dead startup-probe DRM operations survived section GC'
        shutil.copy2(rga,stage/'librga.so.2');shutil.copy2(copying,stage/'RGA-headers-COPYING')
        assert all(digest(Path(k))==v for k,v in inputs.items()),'Inputs changed during compilation'
        manifest=dict(kind='gbm_layout_probe_v1',inputs=inputs,input_fingerprint=fingerprint,
            flags=flags,compile_command=command,header_revision=None if source_binding else REVISION,
            rga_source=source_binding,
            rga_destinations=2 if source_binding else 1,
            rga_segments=2 if source_binding else 1,
            outputs={n:digest(stage/n) for n in ('probe','librga.so.2','RGA-headers-COPYING')},
            no_drm_commit_imports=True,production_runtime_modified=False,hardware_browser_accepted=False,
            public_delivery_accepted=False,limits=['Owned offscreen EGL/RGA buffers only; no KMS or input.',
                'glFinish is diagnostic synchronization, not a browser fence/lifetime implementation.',
                'Pattern equality does not relabel MOD_INVALID or promote every future driver allocation.',
                'SDK link libraries are not the actual licensed runtime driver; device hashes are separately bound.'])
        (stage/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n');stage.rename(output)
    print(output)


if __name__=='__main__':main()
