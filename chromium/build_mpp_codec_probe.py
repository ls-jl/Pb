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
"""Build an isolated official-API encoder/decoder diagnostic, not a runtime."""
import argparse
import fcntl
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from media_source import verify_checkout
from direct_mpp_inputs import verify_candidate
from sdk_config import SDKConfig


def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--mpp-candidate',type=Path,required=True)
    args=parser.parse_args();project=Path(__file__).resolve().parent
    config=SDKConfig(media=True);root=config.root
    candidate=args.mpp_candidate.resolve(strict=True)
    sealed=verify_candidate(candidate,project)
    source=root/'sources/mpp';revision=verify_checkout('mpp',source)
    headers=candidate.parent/'sdk/include/rockchip'
    header_hashes={}
    for path in sorted(headers.glob('*.h')):
        original=source/'inc'/path.name
        assert original.is_file() and digest(path)==digest(original),'Unverified installed MPP header: '+path.name
        header_hashes[path.name]=digest(path)
    assert header_hashes and revision==sealed['inputs']['mpp_revision']
    sdk=config.sysroot;gcc=config.gcc;compiler=config.compiler(cxx=True)
    toolchain=config.record(cxx=True)
    inputs={'kind':'native-mpp-encoder-probe','source':{name:digest(project/name) for name in
        ('tests/mpp_encode_probe.cc','tests/mpp_codec_probe_logic.h','build_mpp_codec_probe.py','sdk_config.py')},
        'mpp_revision':revision,'candidate_manifest':digest(candidate/'adapter-manifest.json'),
        'library_sha256':digest(candidate/'lib/librockchip_mpp.so.1'),'headers':header_hashes,
        'clang':toolchain['compiler']['version'],'toolchain':toolchain,'sdk':str(sdk),'gcc':str(gcc)}
    key=hashlib.sha256(json.dumps(inputs,sort_keys=True).encode()).hexdigest()[:16]
    output=root/'build'/('mpp-codec-probe-'+key)
    with (root/'build.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (output/'probe-manifest.json').exists():
            previous=json.loads((output/'probe-manifest.json').read_text());assert previous['inputs']==inputs
            assert all(digest(output/name)==value for name,value in previous['files'].items())
            print('MPP_CODEC_PROBE='+str(output));return
        output.mkdir(parents=True,exist_ok=True)
        assert not any(output.iterdir()),'Inspect incomplete diagnostic build before reuse'
        (output/'lib').mkdir()
        library=output/'lib/librockchip_mpp.so.1';shutil.copy2(candidate/'lib/librockchip_mpp.so.1',library)
        command=[compiler,'--target=aarch64-buildroot-linux-gnu','--sysroot='+str(sdk),
            '--gcc-toolchain='+str(gcc),'-mcpu=cortex-a53','-fuse-ld=lld-18','-O2','-std=c++17',
            '-Wall','-Wextra','-Werror','-I'+str(headers),str(project/'tests/mpp_encode_probe.cc'),
            str(library),'-Wl,-rpath,$ORIGIN/lib','-o',str(output/'mpp-encode-probe')]
        subprocess.run(command,check=True)
        subprocess.run(['node',str(project.parent/'scripts/verify_elf_abi.mjs'),str(output),'--closure'],check=True)
        assert config.record(cxx=True)==toolchain,'Codec probe toolchain changed during compilation'
        assert all(digest(project/name)==value for name,value in inputs['source'].items()),'Codec probe source changed during compilation'
        shutil.copytree(candidate/'licenses',output/'licenses')
        record={'inputs':inputs,'command':command,'files':{str(path.relative_to(output)):digest(path)
            for path in sorted(output.rglob('*')) if path.is_file()},'limits':['Synthetic native test only; not browser codec acceptance.','No runtime or device installation is performed by this builder.']}
        (output/'probe-manifest.json').write_text(json.dumps(record,indent=2)+'\n')
    print('MPP_CODEC_PROBE='+str(output))


if __name__=='__main__':main()
