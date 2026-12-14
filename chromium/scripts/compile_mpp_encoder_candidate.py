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
"""Compile an isolated MPP encoder aggregate; never produce, install or load a KO."""
import argparse
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile

from compile_g17_candidate import (CONFIG_SHA, REVISION, work_root, check_arm64_relocatable,
                                   sha, verify_gcc_tree)

PROJECT=Path(__file__).resolve().parents[2]
MODULE=Path('drivers/video/rockchip/mpp')
PATCH_DIRECTORY=PROJECT/'chromium/mpp-driver-patches'
PATCHES=tuple(PATCH_DIRECTORY/name for name in (
    '0001-isolate-encoder-service-and-device-matching.patch',
    '0002-check-mandatory-encoder-resource-acquisition.patch',
    '0003-distinguish-unconfigured-and-invalid-encoder-policy.patch',
    '0004-check-encoder-hw-id-probe-and-resource-unwind.patch',
    '0005-own-task-power-and-propagate-start-failures.patch',
    '0006-check-reset-completion-and-rate-errors.patch',
    '0007-use-independent-bounded-idle-owner.patch',
    '0008-initialize-encoder-metadata-before-irq.patch'))
KBUILD=PATCH_DIRECTORY/'Kbuild'
IDLE_HELPER=PATCH_DIRECTORY/'idle-helper'
IDLE_APIS={'pen_mpp_idle_get','pen_mpp_idle_begin','pen_mpp_idle_end','pen_mpp_idle_owned','pen_mpp_idle_put'}
IDLE_DEFINITIONS=IDLE_APIS|{'init_module','cleanup_module'}
REQUIRED_DEFINITIONS={'mpp_dev_probe','mpp_dev_remove','mpp_dev_register_srv',
    'mpp_service_probe','mpp_service_remove','rockchip_rkvenc2_driver','init_module','cleanup_module'}


def validate_symbols(text,*,idle_helper=False,idle_client=False):
    imports=set();defined=set()
    for line in text.splitlines():
        fields=line.split()
        if len(fields)<8 or not fields[0].endswith(':'):continue
        if fields[6]=='UND' and fields[4]=='GLOBAL':imports.add(fields[7])
        elif fields[6]!='UND' and fields[3] in ('FUNC','OBJECT'):defined.add(fields[7])
    required=IDLE_DEFINITIONS if idle_helper else REQUIRED_DEFINITIONS
    if required-defined:
        raise ValueError('Missing owned MPP definitions: '+str(sorted(required-defined)))
    forbidden={name for name in imports if name.startswith('mpp_') or
        name.startswith('rockchip_') and name.endswith('_driver') or
        name in ('__symbol_get','kallsyms_lookup_name')}
    if forbidden:raise ValueError('Private/foreign MPP imports: '+str(sorted(forbidden)))
    if idle_helper and ('rockchip_pmu_idle_request' in imports or any('pm_runtime' in n and n!='pm_runtime_get_if_active' for n in imports)):
        raise ValueError('Idle helper must not call fatal/resuming PM providers')
    if idle_client and (IDLE_APIS-imports or 'rockchip_pmu_idle_request' in imports or IDLE_APIS&defined):
        raise ValueError('Encoder must import the independent idle helper, not the vendor/flat-linked provider')
    return dict(imports=sorted(imports),required_definitions=sorted(required))


def validate_identities(data):
    required=(b'pen,rk3562-mpp-encoder\0',b'pen,rk3562-rkvenc\0')
    forbidden=(b'rockchip,mpp-service\0',b'rockchip,rkv-encoder-v2\0',
        b'rockchip,rkv-encoder-rk3562\0',b'rockchip,rkv-encoder-rk3528\0',
        b'rockchip,rkv-encoder-v2-core\0',b'rockchip,rkv-encoder-v2-ccu\0')
    if not all(name in data for name in required) or any(name in data for name in forbidden):
        raise ValueError('Aggregate does not retain isolated OF matching')


def snapshot_idle_sources(directory,*,idle_helper=False):
    names=('Kbuild','pen_mpp_idle.c','pen_mpp_idle.h') if idle_helper else ('pen_mpp_idle.h',)
    return {name:sha(directory/name) for name in names}


def validate_source_snapshot(directory,snapshot):
    for name,expected in snapshot.items():
        if sha(directory/name)!=expected:
            raise ValueError('Source snapshot mismatch: '+str(directory/name))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path,required=True)
    parser.add_argument('--config',type=Path,required=True)
    parser.add_argument('--gcc-root',type=Path,required=True)
    parser.add_argument('--gcc-archive',type=Path,required=True)
    parser.add_argument('--build-root',type=Path,default=work_root()/'research/mpp-stock-encoder')
    parser.add_argument('--jobs',type=int,choices=range(1,65),default=6)
    parser.add_argument('--unpatched',action='store_true',help='Negative control; still subject to the same inspector')
    parser.add_argument('--idle-helper-only',action='store_true',help='Compile independent idle helper; never link/load it')
    args=parser.parse_args();source=args.source_root.resolve(strict=True)
    config=args.config.resolve(strict=True);root=args.build_root.resolve()
    if args.idle_helper_only and args.unpatched:
        parser.error('Idle helper is project source, not an unpatched vendor target')
    if (set(p.name for p in IDLE_HELPER.iterdir())!={'Kbuild','pen_mpp_idle.c','pen_mpp_idle.h'} or
            any(p.is_symlink() or not p.is_file() for p in IDLE_HELPER.iterdir())):
        raise ValueError('Idle helper input must contain exactly the three regular source files')
    if root.is_relative_to(source) or root.is_relative_to(PROJECT):
        raise ValueError('Build output must be outside the reference and project')
    def git(*arguments):
        return subprocess.check_output(['git','-C',str(source),*arguments],text=True).strip()
    if git('rev-parse','HEAD')!=REVISION or git('status','--porcelain','--untracked-files=no'):
        raise ValueError('Requires the clean pinned non-Android kernel reference')
    if sha(config)!=CONFIG_SHA or 'CONFIG_CPU_RK3562=y' not in config.read_text().splitlines():
        raise ValueError('Requires the inventoried RK3562 preparation config, not claimed stock config')
    if args.idle_helper_only and not {'CONFIG_PM=y','CONFIG_PM_GENERIC_DOMAINS=y','CONFIG_OF=y','CONFIG_MFD_SYSCON=y'}<=set(config.read_text().splitlines()):
        raise ValueError('Idle helper requires the pinned runtime-PM/OF/syscon preparation config')
    if (source/'.config').exists() or (source/'include/config/auto.conf').exists():
        raise ValueError('Refuse in-source generated configuration')
    gcc=verify_gcc_tree(args.gcc_archive,args.gcc_root)
    root.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(root).free<20*1024**3+256*1024**2:
        raise ValueError('Need20GiB reserve plus256MiB under the explicit build root')
    original={str(p.relative_to(source)):sha(p) for p in sorted((source/MODULE).rglob('*')) if p.is_file()}
    if any(p.is_symlink() for p in (source/MODULE).rglob('*')):
        raise ValueError('Unexpected symlink in the source-only MPP directory')
    output=Path(tempfile.mkdtemp(prefix='compile-only-',dir=root))
    module_root=output/'module';module=module_root/MODULE
    origin=IDLE_HELPER if args.idle_helper_only else source/MODULE
    kbuild=IDLE_HELPER/'Kbuild' if args.idle_helper_only else KBUILD
    # Bind the receipt to inputs observed before any helper file is copied.
    helper_snapshot=snapshot_idle_sources(IDLE_HELPER,idle_helper=args.idle_helper_only) if not args.unpatched else {}
    shutil.copytree(origin,module)
    shutil.copy2(kbuild,module/'Kbuild')
    if not args.idle_helper_only and not args.unpatched:
        shutil.copy2(IDLE_HELPER/'pen_mpp_idle.h',module/'pen_mpp_idle.h')
    kernel_out=output/'kernel-out';kernel_out.mkdir()
    shutil.copy2(config,kernel_out/'.config')
    inputs=dict(revision=REVISION,config_sha256=sha(config),gcc=gcc,jobs=args.jobs,
        sources=original,controller_sha256=sha(Path(__file__)),kbuild_sha256=helper_snapshot['Kbuild'] if args.idle_helper_only else sha(kbuild),
        helper_sources=helper_snapshot if args.idle_helper_only else {},
        helper_header_sha256=helper_snapshot.get('pen_mpp_idle.h') if not args.idle_helper_only else None,
        patches={} if args.unpatched or args.idle_helper_only else {patch.name:sha(patch) for patch in PATCHES},unpatched=args.unpatched,
        gcc_wrapper_sha256=sha(source/'scripts/gcc-wrapper.py'))
    target='pen_mpp_idle.o' if args.idle_helper_only else 'pen_mpp_encoder.o'
    receipt=dict(kind='independent-mpp-idle-compile-only' if args.idle_helper_only else 'isolated-mpp-encoder-compile-only',inputs=inputs,output=str(output),
        outcome='preparing',stock_abi_accepted=False,module_load_accepted=False,hardware_accepted=False)
    record=output/'receipt.json';record.touch(mode=0o600)
    print(output,flush=True)
    prefix=str(args.gcc_root.resolve()/'bin/aarch64-none-linux-gnu-')
    compiler=shlex.join([str(source/'scripts/gcc-wrapper.py'),prefix+'gcc'])
    make=['make','-C',str(source),'O='+str(kernel_out),'ARCH=arm64','CROSS_COMPILE='+prefix,
        'CC='+compiler,'HOSTCC=cc','KCFLAGS=-fmacro-prefix-map='+str(module_root)+'/=']
    commands=[]
    if not args.unpatched and not args.idle_helper_only:
        for patch in PATCHES:
            commands.extend([['git','apply','--check','--whitespace=error-all',str(patch)],
                ['git','apply','--whitespace=error-all',str(patch)]])
    commands.extend([[*make,'olddefconfig'],[*make,'modules_prepare'],
        [*make,'M='+str(module),'-j'+str(args.jobs),target]])
    receipt['commands']=commands
    environment=dict(os.environ)
    for key in ('KBUILD_OUTPUT','KCONFIG_CONFIG','KCFLAGS','KCPPFLAGS','MAKEFLAGS','MFLAGS',
                'LD_PRELOAD','LD_LIBRARY_PATH','LLVM','LLVM_IAS'):
        environment.pop(key,None)
    try:
        with (output/'compile.log').open('w') as log:
            for command in commands:
                if command[0]=='make' and 'staged_sources' not in receipt:
                    validate_source_snapshot(module,helper_snapshot)
                    receipt['staged_sources']={str(p.relative_to(module)):sha(p)
                        for p in sorted(module.rglob('*')) if p.is_file()}
                log.write(json.dumps(command)+'\n');log.flush()
                subprocess.run(command,cwd=module_root,env=environment,stdout=log,
                    stderr=subprocess.STDOUT,check=True)
        obj=module/target;check_arm64_relocatable(obj)
        validate_source_snapshot(module,helper_snapshot)
        if any(sha(module/name)!=expected for name,expected in receipt['staged_sources'].items()):
            raise ValueError('Staged source changed during compilation')
        if list(output.rglob('*.ko')):raise ValueError('Unexpected loadable module')
        table=subprocess.check_output(['readelf','-Ws',str(obj)],text=True)
        (output/'symbols.txt').write_text(table)
        receipt['symbols']=validate_symbols(table,idle_helper=args.idle_helper_only,
            idle_client=not args.idle_helper_only and not args.unpatched)
        if not args.idle_helper_only:validate_identities(obj.read_bytes())
        receipt.update(outcome='compiled-relocatable-only',object_sha256=sha(obj),
            generated_config_sha256=sha(kernel_out/'.config'),
            kbuild_commands={str(p.relative_to(output)):sha(p) for p in sorted(output.rglob('*.cmd'))})
    except Exception as error:
        receipt.update(outcome='failed',error=type(error).__name__+': '+str(error));raise
    finally:
        receipt['reference_unchanged']=(sha(config)==CONFIG_SHA and
            not git('status','--porcelain','--untracked-files=no') and
            not (source/'.config').exists() and not (source/'include/config/auto.conf').exists() and
            all(sha(source/name)==digest for name,digest in original.items()))
        if args.idle_helper_only:
            receipt['helper_source_unchanged']=all(sha(IDLE_HELPER/n)==v for n,v in inputs['helper_sources'].items())
            if not receipt['helper_source_unchanged']:
                receipt.update(outcome='failed',error='Idle helper source changed during compile')
        elif not args.unpatched:
            receipt['helper_header_unchanged']=sha(IDLE_HELPER/'pen_mpp_idle.h')==inputs['helper_header_sha256']
            if not receipt['helper_header_unchanged']:
                receipt.update(outcome='failed',error='Idle helper interface changed during client compile')
        record.write_text(json.dumps(receipt,indent=2)+'\n')
        if not receipt['reference_unchanged']:raise RuntimeError('Reference/config changed during compile')
        if args.idle_helper_only and not receipt['helper_source_unchanged']:raise RuntimeError('Idle helper source changed during compile')
        if not args.idle_helper_only and not args.unpatched and not receipt['helper_header_unchanged']:raise RuntimeError('Idle helper interface changed during client compile')
    print(json.dumps({'receipt':str(record),'object_sha256':receipt['object_sha256'],
        'module_load_accepted':False,'hardware_accepted':False}))


if __name__=='__main__':main()
