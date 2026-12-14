#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Rebuild a verified local source archive in new directories, never use ADB."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tarfile

SPARSE = ('/*', '!/*/', '**/Kconfig*', '**/Makefile*', '**/Kbuild*',
          '/include/', '/scripts/', '/tools/include/', '/lib/', '/kernel/',
          '/arch/arm64/', '/arch/arm/tools/', '/arch/x86/entry/syscalls/',
          '/drivers/gpu/arm/bifrost/', '/drivers/soc/rockchip/', '/drivers/opp/',
          '/kernel/bounds.c', '/kernel/time/timeconst.bc')


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def unpack(archive, root):
    with tarfile.open(archive) as stream:
        members=stream.getmembers();seen=set()
        for member in members:
            path=PurePosixPath(member.name)
            if (path.is_absolute() or '..' in path.parts or str(path)!=member.name or
                    member.name in seen or not(member.isdir() or member.isfile()) or member.mode not in (0o644,0o755)):
                raise ValueError('Noncanonical source archive member')
            seen.add(member.name)
        stream.extractall(root,filter='data')
        for member in members:(root/member.name).chmod(member.mode)


def verify_cache(archive, root):
    seen=set()
    with tarfile.open(archive,'r|gz') as stream:
        for member in stream:
            relative=PurePosixPath(member.name);path=root/member.name
            if (relative.is_absolute() or '..' in relative.parts or str(relative)!=member.name or
                    member.name in seen or not(member.isfile() or member.isdir()) or
                    path.is_symlink() or not path.resolve(strict=True).is_relative_to(root.resolve()) or
                    path.stat().st_mode&0o777!=member.mode):
                raise ValueError('Source cache type/path/mode mismatch')
            seen.add(member.name)
            if member.isfile():
                with stream.extractfile(member) as contents:
                    if not path.is_file() or sha(path)!=hashlib.file_digest(contents,'sha256').hexdigest():
                        raise ValueError('Source cache bytes mismatch')
            elif not path.is_dir():raise ValueError('Source cache directory mismatch')
    if {p.relative_to(root).as_posix() for p in root.rglob('*')}!=seen:
        raise ValueError('Source cache inventory mismatch')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('archive','export-receipt','gcc-root','gcc-archive','kernel-image','kernel-kallsyms',
                 'kernel-exports','stock-module','output'):
        parser.add_argument('--'+name,type=Path,required=True)
    parser.add_argument('--jobs',type=int,default=6)
    parser.add_argument('--source-kit',type=Path,help='Reuse only a cache byte/mode-identical to this archive')
    parser.add_argument('--kernel-checkout',type=Path,help='Reuse only a clean archive-derived checkout; build outputs stay new')
    args=parser.parse_args()
    if not 1<=args.jobs<=6:parser.error('Use1..6 compile jobs; linking stays1')
    output=args.output.resolve()
    if output.exists() or not output.parent.is_dir():raise ValueError('Output must be a new sibling directory')
    headroom=128*1024**2 if args.source_kit and args.kernel_checkout else (512*1024**2 if args.source_kit else 1024**3)
    if shutil.disk_usage(output.parent).free<20*1024**3+headroom:raise ValueError('Insufficient headroom above20GiB reserve')
    exported=json.loads(args.export_receipt.read_bytes())
    if exported.get('outcome')!='exported-matching-stock-source' or sha(args.archive)!=exported['archive_sha256']:
        raise ValueError('Archive does not match its successful export receipt')
    output.mkdir(mode=0o700);kit=args.source_kit.resolve(strict=True) if args.source_kit else output/'kit'
    kernel=args.kernel_checkout.resolve(strict=True) if args.kernel_checkout else output/'kernel'
    build=output/'build';build.mkdir()
    external={str(p.resolve()):sha(p) for p in (args.archive,args.export_receipt,args.gcc_archive,
        args.kernel_image,args.kernel_kallsyms,args.kernel_exports,args.stock_module,Path(__file__))}
    environment={k:v for k,v in os.environ.items() if not k.startswith(('GIT_','PYTHON','KBUILD_','KCONFIG_','LLVM','CROSS_COMPILE'))
                 and k not in ('LD_LIBRARY_PATH','LD_PRELOAD','MAKEFLAGS','MFLAGS','KCFLAGS','KCPPFLAGS')}
    environment.update(LC_ALL='C',GIT_CONFIG_GLOBAL='/dev/null',GIT_CONFIG_NOSYSTEM='1',GIT_NO_LAZY_FETCH='1')
    report=dict(outcome='preparing',external_sha256=external,commands=[],sparse_patterns=SPARSE,
        source_cache=str(kit) if args.source_kit else None,
        kernel_cache=str(kernel) if args.kernel_checkout else None,
        hardware_accepted=False,driver_loading_allowed=False,public_delivery_accepted=False)
    def save():
        path=output/'receipt.json';path.write_text(json.dumps(report,indent=2)+'\n');path.chmod(0o600)
    def run(name,command,input_text=None):
        if shutil.disk_usage(output).free<20*1024**3:raise ValueError('Preserve20GiB build reserve')
        row=dict(name=name,command=list(map(str,command)));report['commands'].append(row);save()
        with (output/(name+'.log')).open('x') as log:
            done=subprocess.run(row['command'],input=input_text,text=True,env=environment,cwd=output,
                                stdout=log,stderr=subprocess.STDOUT)
        row['returncode']=done.returncode;row['log_sha256']=sha(output/(name+'.log'));save()
        if done.returncode:raise RuntimeError('Rebuild step failed: '+name)
    def script(name,*arguments):
        return [sys.executable,'-E','-s','-B',kit/'chromium/scripts'/name,*arguments]
    def result(target):
        found=[]
        for receipt in build.glob('*/receipt.json'):
            data=json.loads(receipt.read_bytes())
            if data.get('inputs',{}).get('target')==target and data.get('outcome') in ('compiled-relocatable-only','linked-helper-candidate'):
                found.append(receipt.parent)
        if len(found)!=1:raise ValueError('Missing/ambiguous rebuilt '+target)
        return found[0]
    try:
        if args.source_kit:verify_cache(args.archive,kit)
        else:kit.mkdir();unpack(args.archive,kit)
        if sha(kit/'SOURCE-MANIFEST.json')!=exported['manifest_sha256']:raise ValueError('Source manifest mismatch')
        manifest=json.loads((kit/'SOURCE-MANIFEST.json').read_bytes());target=manifest['target']
        if target not in ('g17-reset-refs','g17-reset-fault'):raise ValueError('Requires complete retirement cohort')
        run('verify-before',script('export_g17_stock_source.py','verify',kit))
        if args.kernel_checkout:
            if (kernel/'.git/objects/info/alternates').exists():raise ValueError('Kernel cache has external Git objects')
            def git(*arguments):
                return subprocess.check_output(['git','-C',str(kernel),*arguments],env=environment,text=True).strip()
            if (git('rev-parse','HEAD')!=manifest['upstream']['revision'] or
                    git('rev-parse','HEAD^{tree}')!=manifest['upstream']['tree'] or
                    git('status','--porcelain','--untracked-files=all')):
                raise ValueError('Kernel cache is not the clean fixed source tree')
        else:
            run('clone',['git','clone','--no-local','--no-checkout',kit/'reference.git',kernel])
            run('sparse-init',['git','-C',kernel,'sparse-checkout','init','--no-cone'])
        run('sparse-set',['git','-C',kernel,'sparse-checkout','set','--no-cone','--stdin'],'\n'.join(SPARSE)+'\n')
        run('checkout',['git','-C',kernel,'checkout','--detach',manifest['upstream']['revision']])
        run('git-closure',['git','-C',kernel,'fsck','--full','--strict'])
        common=['--source-root',kernel,'--config',kit/'config/original.config',
                '--gcc-root',args.gcc_root,'--gcc-archive',args.gcc_archive,'--build-root',build,'--jobs',str(args.jobs)]
        run('compile',script('compile_g17_candidate.py',*common,'--target',target))
        native=result(target)
        run('helper',script('compile_g17_candidate.py',*common,'--target','supply-bridge','--historical-config',
            '--link-helper','--reference-symvers',kit/'build-inputs/reference.symvers',
            '--platform-helper','--thermal-helper','--devfreq-helper'))
        helper=result('supply-bridge')
        run('link',script('link_g17_stock_module.py','--mali-receipt',native/'receipt.json',
            '--helper-receipt',helper/'receipt.json','--kernel-image',args.kernel_image,
            '--kernel-kallsyms',args.kernel_kallsyms,'--kernel-exports',args.kernel_exports,'--stock-module',args.stock_module,
            '--reference-symvers',kit/'build-inputs/reference.symvers','--gcc-archive',args.gcc_archive,
            '--build-root',build,'--jobs','1',*(['--diagnostic-fault'] if target=='g17-reset-fault' else [])))
        linked=list(build.glob('stock-mali-module-*/module/bifrost_kbase.ko'))
        if len(linked)!=1:raise ValueError('Ambiguous rebuilt Mali KO')
        actual={'bifrost_kbase.ko':sha(linked[0]),**{name:sha(helper/'module/pen-gpu-supply'/name)
                for name in ('pen_gpu_power.ko','pen_gpu_platform.ko')}}
        if actual!=manifest['module_hashes']:raise ValueError('Rebuilt KOs are not byte-identical')
        run('verify-after',script('export_g17_stock_source.py','verify',kit))
        if any(sha(Path(p))!=digest for p,digest in external.items()):raise ValueError('External rebuild inputs changed')
        report.update(outcome='byte-identical-source-rebuild',module_hashes=actual,archive_only_preferred_sources=True,
                      source_git_objects_complete=True,kernel_worktree_sparse=True)
    except BaseException as error:
        report.update(outcome='failed',error=str(error));raise
    finally:save()


if __name__=='__main__':main()
