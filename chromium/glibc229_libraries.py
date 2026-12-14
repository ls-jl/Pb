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
"""Source-built packaged gettid compatibility; never replace firmware libc."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tarfile

from elftools.elf.elffile import ELFFile
from build_paths import isolated_path
from check_firmware_abi import interface

HERE=Path(__file__).resolve().parent
INPUTS=('chromium/glibc229_libraries.py','chromium/glibc229_sources.json',
        'chromium/library-patches/systemd-247-glibc229-gettid.patch')
LIBRARIES=('libnspr4.so','libplc4.so','libplds4.so','libsystemd.so.0','libudev.so.1')
PAYLOAD=set('lib/'+name for name in LIBRARIES) | set('share/licenses/glibc229-libraries/'+name for name in
    ('nspr-copyright','systemd-copyright','sources.json','systemd-gettid.patch'))
RECEIPT='glibc229-libraries.json'
SYSTEMD_OPTIONS=('mode=release','tests=false','install-tests=false','man=false','html=false',
    'gcrypt=true','xz=true','lz4=true','zstd=true','acl=false','apparmor=false','audit=false',
    'blkid=false','elfutils=false','fdisk=false','gnutls=false','homed=false','idn=false','kmod=false',
    'libidn2=false','microhttpd=false','p11kit=false','pam=false','polkit=false','pwquality=false',
    'qrencode=false','seccomp=false','selinux=false','libfido2=false','openssl=false','bzip2=false',
    'networkd=false','timesyncd=false','efi=false','gnu-efi=false','sysusers=false','tmpfiles=false')

def digest(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def inputs():return {name:digest(HERE.parent/name) for name in INPUTS}

def loader_paths(path):
    with Path(path).open('rb') as stream:
        dynamic=ELFFile(stream).get_section_by_name('.dynamic')
        return [value for tag in dynamic.iter_tags() if tag.entry.d_tag in ('DT_RPATH','DT_RUNPATH')
                for value in (tag.rpath if tag.entry.d_tag=='DT_RPATH' else tag.runpath).split(':') if value] if dynamic else []

def install_library(binary,target,root,meson):
    paths=loader_paths(binary)
    if any(not Path(value).is_absolute() or not Path(value).is_relative_to(root) for value in paths):
        raise ValueError('Unexpected build-library search path')
    shutil.copy2(binary,target)
    # Apply the same build-RPATH removal as Meson's installer to this subset
    # of its targets; never ship the uninstalled development-library paths.
    if paths:
        subprocess.run([sys.executable,'-c',
            'import sys; from mesonbuild.scripts.depfixer import fix_elf; '
            'fix_elf(sys.argv[1], [p.encode() for p in sys.argv[2:]], b"", False)',
            str(target),*paths],env=dict(os.environ,PYTHONPATH=str(meson)),check=True)
    if loader_paths(target) or interface(binary)!=interface(target):
        raise ValueError('Library installation changed its interface or retained build RPATH')
    subprocess.run(['llvm-strip-18','--strip-unneeded',target],check=True)

def exports(path):
    with Path(path).open('rb') as stream:
        elf=ELFFile(stream);symbols=elf.get_section_by_name('.dynsym')
        definitions=elf.get_section_by_name('.gnu.version_d')
        nodes={next(aux).name for _,aux in definitions.iter_versions()} if definitions else set()
        return {s.name for s in symbols.iter_symbols() if s['st_shndx']!='SHN_UNDEF' and
            s['st_info']['bind'] in ('STB_GLOBAL','STB_WEAK') and s['st_other']['visibility'] in ('STV_DEFAULT','STV_PROTECTED') and
            not (s['st_shndx']=='SHN_ABS' and s.name in nodes)}

def verify(stage):
    stage=isolated_path(stage)
    receipt=json.loads((stage/RECEIPT).read_text())
    if receipt.get('kind')!='packaged-glibc229-gettid-v1' or receipt.get('inputs')!=inputs():
        raise ValueError('Stale compatibility-library recipe')
    actual={str(p.relative_to(stage)):digest(p) for p in sorted(stage.rglob('*')) if p.is_file() and p.name!=RECEIPT}
    if set(actual)!=PAYLOAD or actual!=receipt['files'] or any(p.is_symlink() for p in stage.rglob('*')):
        raise ValueError('Incomplete or modified compatibility-library stage')
    for name in LIBRARIES:
        obj=interface(stage/'lib'/name)
        if loader_paths(stage/'lib'/name):raise ValueError('Build RPATH retained in '+name)
        for _,version in obj.required_versions:
            if version.startswith('GLIBC_') and version!='GLIBC_PRIVATE' and tuple(map(int,version[6:].split('.')))>(2,29):
                raise ValueError('New libc dependency in '+name+': '+version)
    return receipt

def verify_runtime(root,manifest):
    value=manifest.get('glibc229_libraries')
    if value is None:return None
    if value.get('kind')!='packaged-glibc229-gettid-v1' or value.get('inputs')!=inputs():
        raise ValueError('Stale packaged compatibility-library inputs')
    if set(value.get('files',{}))!=PAYLOAD:raise ValueError('Unknown compatibility-library payload')
    root=Path(root)
    for relative,expected in value['files'].items():
        target=root/relative
        if target.is_symlink() or not target.is_file() or digest(target)!=expected:
            raise ValueError('Compatibility payload mismatch: '+relative)
    return value

def build(root,sources,development,sdk,meson,jobs):
    root=isolated_path(root)
    if root.exists():raise ValueError('Use a fresh build directory; do not reuse feature-check caches')
    root.mkdir(parents=True)
    pins=json.loads((HERE/'glibc229_sources.json').read_text())
    for directory,kind in ((sources,'sources'),(development,'development_archives')):
        for name,expected in pins[kind].items():
            if digest(directory/name)!=expected:raise ValueError('Unpinned build input: '+name)
    source_paths={}
    for name,version,debian in (('nspr','4.29','4.29-1'),('systemd','247.3','247.3-7+deb11u5')):
        folder=root/(name+'-source');folder.mkdir()
        with tarfile.open(sources/(name+'_'+version+'.orig.tar.gz')) as archive:archive.extractall(folder,filter='data')
        source=next(p for p in folder.iterdir() if p.is_dir())
        with tarfile.open(sources/(name+'_'+debian+'.debian.tar.xz')) as archive:archive.extractall(source,filter='data')
        series=source/'debian/patches/series'
        if series.exists():
            for line in series.read_text().splitlines():
                if not line.strip() or line.lstrip().startswith('#'):continue
                parts=shlex.split(line,comments=True)
                if len(parts)!=1 or '..' in Path(parts[0]).parts:raise ValueError('Unsupported Debian patch series')
                subprocess.run(['patch','--batch','--fuzz=0','-p1','-i',source/'debian/patches'/parts[0]],cwd=source,check=True,stdout=subprocess.DEVNULL)
        source_paths[name]=source
    subprocess.run(['patch','--batch','--fuzz=0','-p1','-i',HERE/'library-patches/systemd-247-glibc229-gettid.patch'],
                   cwd=source_paths['systemd'],check=True,stdout=subprocess.DEVNULL)
    devel=root/'devel';devel.mkdir()
    for name in pins['development_archives']:subprocess.run(['dpkg-deb','-x',development/name,devel],check=True)
    for path in (devel/'usr/lib/aarch64-linux-gnu').glob('*.so'):
        if path.is_symlink() and not path.is_file():
            name=Path(os.readlink(path)).name
            target=next((r/d/name for r in (devel,sdk) for d in ('lib/aarch64-linux-gnu','usr/lib/aarch64-linux-gnu') if (r/d/name).is_file()),None)
            if target is None:raise ValueError('Missing target development provider: '+name)
            path.unlink();path.symlink_to(os.path.relpath(target,path.parent))
    env={k:v for k,v in os.environ.items() if k not in ('LD_LIBRARY_PATH','LD_PRELOAD','PKG_CONFIG_PATH','PKG_CONFIG_LIBDIR','PKG_CONFIG_SYSROOT_DIR','CC','CXX','CFLAGS','CXXFLAGS','LDFLAGS')}
    compiler='clang-18 --target=aarch64-linux-gnu --sysroot='+str(sdk)+' -fuse-ld=lld-18'
    nspr=root/'nspr-build';nspr.mkdir()
    nspr_env=dict(env,CC=compiler,CXX=compiler.replace('clang-18','clang++-18'),AR='llvm-ar-18',RANLIB='llvm-ranlib-18',
        HOST_CC='cc',HOST_CFLAGS='-O2',CFLAGS='-O2 -fPIC',CXXFLAGS='-O2 -fPIC',ac_cv_func_gettid='no')
    with (root/'nspr.log').open('w') as log:
        subprocess.run([source_paths['nspr']/'nspr/configure','--build=x86_64-pc-linux-gnu','--host=x86_64-pc-linux-gnu',
            '--target=aarch64-linux-gnu','--enable-64bit','--disable-debug','--enable-optimize','--prefix=/usr'],cwd=nspr,env=nspr_env,stdout=log,stderr=subprocess.STDOUT,check=True)
        subprocess.run(['make','-j'+str(jobs)],cwd=nspr,env=nspr_env,stdout=log,stderr=subprocess.STDOUT,check=True)
    pc=root/'pkgconfig';pc.mkdir()
    for directory in (sdk/'usr/lib/aarch64-linux-gnu/pkgconfig',devel/'usr/lib/aarch64-linux-gnu/pkgconfig'):
        for path in directory.glob('*.pc'):
            prefix=str(devel if devel in path.parents else sdk)
            (pc/path.name).write_text(path.read_text().replace('=/usr','='+prefix+'/usr').replace('=/lib','='+prefix+'/lib'))
    cross=root/'cross.ini'
    cc=['clang-18','--target=aarch64-linux-gnu','--sysroot='+str(sdk)]
    # Retain the sd-bus error-map registration section with modern lld, as
    # GNU ld did for the pinned source. Keep ordinary section GC enabled.
    link=['-fuse-ld=lld-18','-Wl,-z,nostart-stop-gc']+['-L'+str(r/d) for r in (devel,sdk) for d in ('usr/lib/aarch64-linux-gnu','lib/aarch64-linux-gnu')]
    cross.write_text('[binaries]\nc = '+repr(cc)+"\nc_ld = 'lld-18'\nar = 'llvm-ar-18'\nstrip = 'llvm-strip-18'\npkgconfig = '/usr/bin/pkg-config'\n"
        "[host_machine]\nsystem = 'linux'\ncpu_family = 'aarch64'\ncpu = 'aarch64'\nendian = 'little'\n"
        '[properties]\nneeds_exe_wrapper = true\npkg_config_libdir = '+repr([str(pc)])+'\n'
        '[built-in options]\nc_args = '+repr(['-I'+str(devel/'usr/include'),'-I'+str(devel/'usr/include/aarch64-linux-gnu')])+'\nc_link_args = '+repr(link)+'\n')
    systemd=root/'systemd-build'
    available=(source_paths['systemd']/'meson_options.txt').read_text()
    options=['-D'+v for v in SYSTEMD_OPTIONS if "option('"+v.split('=',1)[0]+"'" in available]
    systemd_env=dict(env,PYTHONPATH=str(meson))
    version=subprocess.check_output([sys.executable,'-m','mesonbuild.mesonmain','--version'],env=systemd_env,text=True).strip()
    if version!='0.56.2':raise ValueError('Need Meson 0.56.2 for pinned systemd')
    with (root/'systemd.log').open('w') as log:
        subprocess.run([sys.executable,'-m','mesonbuild.mesonmain','setup',systemd,source_paths['systemd'],'--cross-file',cross,
            '--buildtype=minsize','--prefix=/usr',*options],env=systemd_env,stdout=log,stderr=subprocess.STDOUT,check=True)
        subprocess.run(['ninja','-C',systemd,'-j'+str(jobs),'libsystemd.so.0.30.0','src/udev/libudev.so.1.7.0'],env=systemd_env,stdout=log,stderr=subprocess.STDOUT,check=True)
    stage=root/'candidate';(stage/'lib').mkdir(parents=True)
    for name in LIBRARIES:
        binary=nspr/'dist/lib'/name if name.startswith(('libnspr','libpl')) else systemd/('libsystemd.so.0.30.0' if name=='libsystemd.so.0' else 'src/udev/libudev.so.1.7.0')
        baseline=next((sdk/d/name for d in ('usr/lib/aarch64-linux-gnu','lib/aarch64-linux-gnu') if (sdk/d/name).is_file()),None)
        before=interface(baseline) if baseline else None
        after=interface(binary)
        # GNU ld also exposes each version-node name as a zero-valued ABS
        # symbol; lld retains the real version definitions without those dummies.
        versioned=(before.exports-{(v,v) for v in before.versions}) if before else set()
        if (before is None or exports(baseline)-exports(binary) or
                before.versions-after.versions or versioned-after.exports):
            raise ValueError('Public symbol/version regression: '+name)
        install_library(binary,stage/'lib'/name,root,meson)
    notice=stage/'share/licenses/glibc229-libraries';notice.mkdir(parents=True)
    for name,source in source_paths.items():
        shutil.copy2(source/'debian/copyright',notice/(name+'-copyright'))
    shutil.copy2(HERE/'glibc229_sources.json',notice/'sources.json')
    shutil.copy2(HERE/'library-patches/systemd-247-glibc229-gettid.patch',notice/'systemd-gettid.patch')
    compiler_path=Path(shutil.which('clang-18')).resolve()
    receipt=dict(kind='packaged-glibc229-gettid-v1',inputs=inputs(),source_pins=pins,systemd_options=options,
        sysroot=str(sdk),sdk_archive_list_sha256=digest(sdk.parent/'debian-packages.sha256'),
        compiler_sha256=digest(compiler_path),meson_version=version,
        meson_inputs={str(p.relative_to(meson)):digest(p) for p in sorted((meson/'mesonbuild').rglob('*.py'))},
        files={str(p.relative_to(stage)):digest(p) for p in sorted(stage.rglob('*')) if p.is_file()})
    (stage/RECEIPT).write_text(json.dumps(receipt,indent=2)+'\n');verify(stage)
    return stage

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True);parser.add_argument('--sources',type=Path,required=True)
    parser.add_argument('--development',type=Path,required=True);parser.add_argument('--sysroot',type=Path,required=True)
    parser.add_argument('--meson',type=Path,required=True);parser.add_argument('--jobs',type=int,default=6)
    args=parser.parse_args()
    if not 1<=args.jobs<=6:parser.error('Use 1 to 6 compile jobs')
    print(build(args.root,args.sources,args.development,args.sysroot,args.meson,args.jobs))
