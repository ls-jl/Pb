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
"""Build the independent production encoder against a sealed official MPP SDK."""
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from direct_mpp_inputs import verify_candidate
from media_source import verify_checkout
from encoder_inputs import ENCODER_ABI_VERSION,verify_encoder
from sdk_config import SDKConfig

PROJECT=Path(__file__).resolve().parent


def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--decoder-candidate',type=Path,required=True)
    args=parser.parse_args();decoder=args.decoder_candidate.resolve(strict=True)
    sealed=verify_candidate(decoder,PROJECT)
    config=SDKConfig(media=True)
    root=config.root
    revision=verify_checkout('mpp',root/'sources/mpp')
    assert revision==sealed['inputs']['mpp_revision']
    prefix=decoder.parent/'sdk'
    for name in ('librockchip_mpp.so','librockchip_mpp.so.1'):
        assert digest(prefix/'lib'/name)==sealed['files']['lib/librockchip_mpp.so.1'],'SDK link library differs from sealed runtime MPP'
    for header in (prefix/'include/rockchip').glob('*.h'):
        assert digest(header)==digest(root/'sources/mpp/inc'/header.name),'Unverified installed MPP header'
    sdk=config.sysroot;gcc=config.gcc;compiler=config.compiler(cxx=True)
    paths=[PROJECT/'encoder'/name for name in
        ('CMakeLists.txt','exports.map','pen_mpp_encoder.cc','pen_mpp_encoder.h','pen_mpp_encoder_limits.h','pen_mpp_encoder_annexb.h')]
    paths.extend(PROJECT/name for name in ('media-toolchain.cmake','toolchain.cmake','sdk_config.py','build_mpp_encoder.py','encoder_inputs.py','tests/mpp_encoder_probe.cc','media/pen_mpp.h'))
    toolchain=config.record(cxx=True)
    inputs={'kind':'native-production-mpp-encoder','mpp_revision':revision,
        'encoder_abi_version':ENCODER_ABI_VERSION,
        'project_license_sha256':digest(PROJECT.parent/'LICENSE'),
        'decoder_manifest_sha256':digest(decoder/'adapter-manifest.json'),
        'source':{str(p.relative_to(PROJECT)):digest(p) for p in paths},
        'clang':toolchain['compiler']['version'],
        'clang_sha256':toolchain['compiler']['sha256'],'toolchain':toolchain,
        'sdk':str(sdk),'gcc':str(gcc),'configuration':'MinSizeRel;H264-baseline;normal-task;bounded-single-job'}
    key=hashlib.sha256(json.dumps(inputs,sort_keys=True).encode()).hexdigest()[:16]
    build=root/'build'/('mpp-encoder-'+key);candidate=build/'candidate'
    with (root/'build.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (candidate/'encoder-manifest.json').exists():
            old=verify_encoder(candidate,PROJECT);assert old['inputs']==inputs
            print('MPP_ENCODER_CANDIDATE='+str(candidate));return
        build.mkdir(parents=True,exist_ok=True)
        assert not any(build.iterdir()),'Inspect incomplete encoder build before reuse'
        env=dict(os.environ,CHROMIUM_MEDIA_SYSROOT=str(sdk),CHROMIUM_MEDIA_GCC=str(gcc),
            CHROMIUM_CLANG=config.compiler(),CHROMIUM_CLANGXX=compiler)
        for name in ('LD_PRELOAD','LD_LIBRARY_PATH','PKG_CONFIG_PATH'):env.pop(name,None)
        common=['-G','Ninja','-DCMAKE_TOOLCHAIN_FILE='+str(PROJECT/'media-toolchain.cmake'),
            '-DCMAKE_BUILD_TYPE=MinSizeRel','-DCMAKE_EXPORT_COMPILE_COMMANDS=ON',
            '-DMPP_PREFIX='+str(prefix),'-DCMAKE_INSTALL_PREFIX='+str(candidate)]
        subprocess.run(['cmake','-S',str(PROJECT/'encoder'),'-B',str(build/'objects'),*common],check=True,env=env)
        subprocess.run(['cmake','--build',str(build/'objects'),'-j','6'],check=True,env=env)
        subprocess.run(['cmake','--install',str(build/'objects')],check=True,env=env)
        for name in ('libpen_mpp.so.1','librockchip_mpp.so.1'):
            shutil.copy2(decoder/'lib'/name,candidate/'lib'/name)
        command=[compiler,'--target=aarch64-buildroot-linux-gnu','--sysroot='+str(sdk),
            '--gcc-toolchain='+str(gcc),'-mcpu=cortex-a53','-fuse-ld=lld-18','-O2','-std=c++17',
            '-Wall','-Wextra','-Werror',str(PROJECT/'tests/mpp_encoder_probe.cc'),
            '-L'+str(candidate/'lib'),'-lpen_mpp_encoder','-l:libpen_mpp.so.1',
            '-Wl,-rpath,$ORIGIN/lib','-Wl,-rpath-link,'+str(candidate/'lib'),
            '-o',str(candidate/'mpp-encoder-probe')]
        subprocess.run(command,check=True,env=env)
        subprocess.run(['node',str(PROJECT.parent/'scripts/verify_elf_abi.mjs'),str(candidate),'--closure'],check=True)
        for name,expected in inputs['source'].items():
            assert digest(PROJECT/name)==expected,'Encoder inputs changed during compilation: '+name
        assert verify_candidate(decoder,PROJECT)==sealed
        assert verify_checkout('mpp',root/'sources/mpp')==revision
        for name in ('librockchip_mpp.so','librockchip_mpp.so.1'):
            assert digest(prefix/'lib'/name)==sealed['files']['lib/librockchip_mpp.so.1'],'SDK link library changed during build'
        assert digest(PROJECT.parent/'LICENSE')==inputs['project_license_sha256'],'Project license changed during compilation'
        assert config.record(cxx=True)==toolchain,'Encoder toolchain changed during compilation'
        shutil.copytree(decoder/'licenses',candidate/'licenses')
        record={'inputs':inputs,'probe_command':command,'compile_commands_sha256':digest(build/'objects/compile_commands.json'),
            'files':{str(p.relative_to(candidate)):digest(p) for p in sorted(candidate.rglob('*')) if p.is_file()},
            'browser_accepted':False,'public_release_accepted':False}
        (candidate/'encoder-manifest.json').write_text(json.dumps(record,indent=2)+'\n')
        verify_encoder(candidate,PROJECT)
    print('MPP_ENCODER_CANDIDATE='+str(candidate))


if __name__=='__main__':main()
