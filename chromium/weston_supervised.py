# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 构建编排和产物核对，不含 SDK、上游源片段、驱动、ABI 常量及许可文本。
# Only Pb build orchestration and output checks, excluding SDK, upstream fragments, drivers, ABI constants and license texts.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Build the Pb-only Weston frontend without changing the sealed SDK/core."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from build_paths import isolated_path
from check_firmware_abi import interface
from glibc231_weston import verify as verify_baseline
from sdk_config import SDKConfig

PROJECT=Path(__file__).resolve().parents[1]
RECEIPT='weston-supervised.json'
KIND='weston-supervisor-clients-v1'
INPUTS=('chromium/weston_supervised.py','chromium/check_firmware_abi.py',
        'chromium/glibc231_weston.py','chromium/sdk_config.py',
        'chromium/library-patches/weston-10-supervised-clients.patch',
        'chromium/shared/pen-calibration-helper.h','LICENSE')
BINARIES=('weston','lib/libexec_weston.so.0')
NOTICE='share/licenses/weston-supervised'
PAYLOAD=set(BINARIES)|{NOTICE+'/'+n for n in ('source.patch','calibration-helper-source.txt',
    'project-LICENSE.txt','WESTON-COPYING')}
FORBIDDEN={'system','popen','fork','execl','execv','execvp','setuid','seteuid','setgid','setegid'}

def digest(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def sources():return {name:digest(PROJECT/name) for name in INPUTS}

def encoded(value):return (json.dumps(value,sort_keys=True,indent=2)+'\n').encode()

def imports(path):
    from elftools.elf.elffile import ELFFile
    with Path(path).open('rb') as stream:
        elf=ELFFile(stream)
        if elf['e_machine']!='EM_AARCH64':raise ValueError('Expected AArch64 Weston frontend')
        symbols=elf.get_section_by_name('.dynsym')
        dynamic=elf.get_section_by_name('.dynamic')
        return ({s.name for s in symbols.iter_symbols() if s['st_shndx']=='SHN_UNDEF'},
            {t.needed for t in dynamic.iter_tags('DT_NEEDED')} if dynamic else set())

def public_symbols(path):
    from elftools.elf.elffile import ELFFile
    with Path(path).open('rb') as stream:
        table=ELFFile(stream).get_section_by_name('.dynsym')
        return {(s.name,s['st_info']['type'],s['st_size'] if s['st_info']['type']=='STT_OBJECT' else 0)
            for s in table.iter_symbols() if s['st_shndx']!='SHN_UNDEF' and
            s['st_info']['bind'] in ('STB_GLOBAL','STB_WEAK') and
            s['st_other']['visibility'] in ('STV_DEFAULT','STV_PROTECTED')}

def validate_binaries(root):
    for name in BINARIES:
        required,_=imports(Path(root)/name)
        if required & FORBIDDEN:
            raise ValueError('Unused compositor launch capability retained: '+str(required & FORBIDDEN))
    if 'posix_spawnp' not in imports(Path(root)/BINARIES[1])[0]:
        raise ValueError('Missing shell-free calibration helper')

def inventory(root):
    result={}
    for path in Path(root).rglob('*'):
        if path.is_symlink():raise ValueError('Linked Weston candidate member')
        if path.is_file() and path.name!=RECEIPT:
            result[path.relative_to(root).as_posix()]=digest(path)
    return result

def verify(stage):
    stage=isolated_path(stage)
    if (stage/RECEIPT).is_symlink():raise ValueError('Linked Weston receipt')
    record=json.loads((stage/RECEIPT).read_text())
    if record.get('kind')!=KIND or record.get('sources')!=sources():
        raise ValueError('Stale supervised Weston recipe')
    actual=inventory(stage)
    if set(actual)!=PAYLOAD or actual!=record.get('files'):
        raise ValueError('Incomplete or modified supervised Weston stage')
    validate_binaries(stage)
    return record

def verify_runtime(root,manifest):
    record=manifest.get('weston_supervised')
    if record is None:
        if 'chromium/weston_supervised.py' in manifest.get('helper_inputs',{}):
            raise ValueError('Missing declared supervised Weston profile')
        return None
    if record.get('kind')!=KIND or record.get('sources')!=sources() or set(record.get('files',{}))!=PAYLOAD:
        raise ValueError('Invalid supervised Weston profile')
    for name,expected in record['files'].items():
        path=Path(root)/name
        if path.resolve()!=path or path.is_symlink() or not path.is_file() or digest(path)!=expected:
            raise ValueError('Supervised Weston payload mismatch: '+name)
    validate_binaries(root)
    return record

def build(config,jobs=6):
    if not 1<=jobs<=6:raise ValueError('Use one to six compile jobs')
    baseline=isolated_path(config.weston_runtime).parent
    proof=verify_baseline(baseline)
    sdk=baseline.parent/'sysroot'
    if config.sysroot!=sdk or config.weston_runtime!=baseline/'runtime':
        raise ValueError('Supervised Weston needs the sealed target SDK')
    compiler=config.record()
    fingerprint=dict(sources=sources(),baseline_sha256=digest(baseline/'weston-glibc231.json'),
        toolchain=compiler,sdk_archive_sha256=digest(sdk.parent/'debian-packages.sha256'))
    identity=hashlib.sha256(encoded(fingerprint)).hexdigest()[:20]
    work=config.root/'build'/('weston-supervised-'+identity)
    stage=work/'candidate'
    work.parent.mkdir(parents=True,exist_ok=True)
    if work.exists():
        if not stage.is_dir():raise ValueError('Inspect incomplete supervised Weston build: '+str(work))
        record=verify(stage)
        if record.get('build_inputs')!=fingerprint:raise ValueError('Changed supervised Weston toolchain')
        return stage
    work.mkdir()
    source=work/'source'
    shutil.copytree(baseline/'source',source)
    for name,expected in proof['files'].items():
        if name.startswith('source/') and digest(work/name)!=expected:
            raise ValueError('Changed sealed Weston source: '+name)
    patch=PROJECT/INPUTS[4]
    subprocess.run(['git','apply','--check',str(patch)],cwd=source,check=True)
    subprocess.run(['git','apply',str(patch)],cwd=source,check=True)
    shutil.copy2(PROJECT/INPUTS[5],source/'compositor/pen-calibration-helper.h')
    after={p.relative_to(source).as_posix():digest(p) for p in source.rglob('*') if p.is_file()}
    scanner=config.sdk/'host/packages/usr/bin/wayland-scanner'
    if not scanner.is_file():raise ValueError('Missing pinned host Wayland scanner')
    native_pc=work/'native-pc';native_pc.mkdir()
    target_pc=work/'target-pc';target_pc.mkdir()
    (native_pc/'wayland-scanner.pc').write_text('wayland_scanner='+str(scanner)+'\nName: Wayland scanner\nDescription: Host scanner\nVersion: 1.26.0\n')
    (target_pc/'wayland-protocols.pc').write_text('pkgdatadir=pen-build-protocols'+
        '\nName: Wayland protocols\nDescription: Pinned protocol XML\nVersion: 1.31\n')
    cross=work/'cross.ini';native=work/'native.ini'
    cc=[config.compiler(),'--target=aarch64-linux-gnu','--gcc-toolchain='+str(sdk/'usr'),
        '--sysroot='+str(sdk),'-fuse-ld=lld-18']
    cross.write_text('[binaries]\nc = '+repr(cc)+
        "\nstrip = 'llvm-strip-18'\nar = 'llvm-ar-18'\npkg-config = 'pkg-config'\n"
        "[host_machine]\nsystem = 'linux'\ncpu_family = 'aarch64'\ncpu = 'aarch64'\nendian = 'little'\n"
        '[properties]\nneeds_exe_wrapper = true\nsys_root = '+repr(str(sdk))+'\npkg_config_libdir = '+
        repr([str(target_pc),str(sdk/'usr/lib/aarch64-linux-gnu/pkgconfig'),str(sdk/'usr/share/pkgconfig')])+
        "\n[built-in options]\nc_args = ['-DMAJOR_IN_SYSMACROS=1']\nc_link_args = ['-Wl,--threads=1']\n")
    native.write_text("[binaries]\npkg-config = 'pkg-config'\n[built-in options]\npkg_config_path = "+repr(str(native_pc))+'\n')
    env={k:v for k,v in os.environ.items() if k not in ('PKG_CONFIG_PATH','PKG_CONFIG_LIBDIR',
        'PKG_CONFIG_SYSROOT_DIR','CC','CXX','CFLAGS','CXXFLAGS','LDFLAGS','LD_PRELOAD','LD_LIBRARY_PATH')}
    objects=work/'objects'
    with (work/'build.log').open('w') as log:
        for command in (['meson','setup',str(objects),str(source),'--cross-file',str(cross),
                '--native-file',str(native),*proof['options'],'-Dbackend_max_links=1'],
                ['ninja','-C',str(objects),'-j'+str(jobs),'compositor/weston','compositor/libexec_weston.so.0.0.0']):
            result=subprocess.run(command,env=env,stdout=log,stderr=subprocess.STDOUT)
            if result.returncode:raise ValueError('Supervised Weston build failed; see '+str(work/'build.log'))
    changed={p.relative_to(source).as_posix():digest(p) for p in source.rglob('*') if p.is_file()}
    if after!=changed:raise ValueError('Weston source changed while building')
    (stage/'lib').mkdir(parents=True)
    outputs={'weston':objects/'compositor/weston','lib/libexec_weston.so.0':objects/'compositor/libexec_weston.so.0.0.0'}
    patchelf=config.gcc/'bin/patchelf'
    for name,binary in outputs.items():
        old=interface(baseline/'runtime'/name);new=interface(binary)
        if (public_symbols(baseline/'runtime'/name)!=public_symbols(binary) or
                old.exports!=new.exports or old.versions!=new.versions or
                not imports(binary)[1]<=imports(baseline/'runtime'/name)[1]):
            raise ValueError('Weston frontend ABI/dependency regression: '+name)
        for _,version in new.required_versions:
            if version.startswith('GLIBC_') and tuple(map(int,version[6:].split('.')))>(2,29):
                raise ValueError('New firmware requirement: '+version)
        shutil.copy2(binary,stage/name)
        subprocess.run([str(patchelf),'--remove-rpath',str(stage/name)],check=True,env=env)
        if interface(stage/name)!=new:raise ValueError('Weston installation changed its ELF interface')
    notice=stage/NOTICE;notice.mkdir(parents=True)
    for path,name in ((patch,'source.patch'),(PROJECT/INPUTS[5],'calibration-helper-source.txt'),
            (PROJECT/'LICENSE','project-LICENSE.txt'),(source/'COPYING','WESTON-COPYING')):
        shutil.copy2(path,notice/name)
    record=dict(kind=KIND,sources=sources(),build_inputs=fingerprint,
        modified_source_sha256=hashlib.sha256(encoded(after)).hexdigest(),
        compile_commands_sha256=digest(objects/'compile_commands.json'),
        meson_options=proof['options'],files=inventory(stage))
    validate_binaries(stage)
    (stage/RECEIPT).write_bytes(encoded(record))
    verify(stage)
    return stage

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify',type=Path)
    parser.add_argument('--jobs',type=int,default=6)
    args=parser.parse_args()
    print(json.dumps(verify(args.verify),indent=2) if args.verify else build(SDKConfig(),args.jobs))
