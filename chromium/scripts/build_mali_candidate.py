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
"""Build an isolated vendor-pinned native probe stage; never an ordinary runtime."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

PROJECT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(PROJECT/'chromium'))
import mali_inputs
from sdk_config import SDKConfig

PIN=Path('licenses/mali/candidates/g29p1-gles/source.json')
KIND='experimental-mali-native-stage-v1'
NAMES=('pen-gpu-probe','libpen-mali-gbm-compat.so')

def sources():
    names={str(PIN),'chromium/scripts/build_mali_candidate.py','chromium/mali_inputs.py',
           'chromium/sdk_config.py','scripts/verify_elf_abi.mjs'}
    names.update(mali_inputs.HELPERS[n] for n in NAMES)
    return {name:digest(PROJECT/name) for name in sorted(names)}

def digest(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def vendor(driver,project=None):
    project=Path(project or PROJECT);driver=Path(driver)
    pin=json.loads((project/PIN).read_bytes())
    assert pin['profile']=='g29p1-gles-experimental' and pin['hardware_accepted'] is False
    assert pin['normal_package_allowed'] is False
    assert driver.is_file() and not driver.is_symlink() and driver.stat().st_size==pin['bytes']
    assert digest(driver)==pin['sha256'],'Candidate vendor bytes differ from pinned source'
    raw=driver.read_bytes()
    blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
    assert blob==pin['git_blob_sha1'],'Candidate differs from the pinned Git object'
    for name,expected in pin['notices'].items():
        path=project/'licenses/mali'/name
        assert path.resolve(strict=True)==path.absolute() and digest(path)==expected,'Candidate notice changed'
    return dict(pin=pin,source_sha256=digest(project/PIN))

def build(driver,output,compiler,linker):
    config=SDKConfig();output=Path(output).absolute();driver=Path(driver).absolute()
    original=vendor(driver)
    assert not output.exists() and not output.is_symlink(),'Use a new isolated candidate directory'
    configuration=dict(build_root=str(output),sysroot=str(config.sysroot),
                       gcc_toolchain=str(config.gcc),driver=str(driver))
    cc=mali_inputs._tool(compiler);ld=mali_inputs._tool(linker)
    record=dict(kind=KIND,profile=original['pin']['profile'],vendor=original,configuration=configuration,
                compiler=cc,linker=ld,commands={},outputs={},normal_package_allowed=False)
    record['sources']=sources()
    output.mkdir(mode=0o700,parents=True);(output/'inputs').mkdir(mode=0o700)
    for name in NAMES:
        compile_cmd,link_cmd=mali_inputs._commands(configuration,cc,ld,name)
        subprocess.run(compile_cmd,check=True,env=mali_inputs._environment(),timeout=60)
        subprocess.run(link_cmd,check=True,env=mali_inputs._environment(),timeout=60)
        record['commands'][name]=dict(compile=compile_cmd,link=link_cmd,
            compile_inputs=mali_inputs._dependencies((output/'inputs'/(name+'.compile.d')).read_text()))
        dependencies=mali_inputs._dependency_names((output/'inputs'/(name+'.link.d')).read_text())
        record['commands'][name]['link_inputs']={p:digest(p) for p in sorted(dependencies) if p!=compile_cmd[-1]}
        record['outputs'][name]=digest(output/name)
    for target in (driver,output):
        subprocess.run(['node',str(PROJECT/'scripts/verify_elf_abi.mjs'),str(target)],check=True,timeout=60)
    shutil.copyfile(driver,output/'libmali.so.1')
    (output/'libmali.so.1').chmod(0o600)
    record['outputs']['libmali.so.1']=digest(output/'libmali.so.1')
    for name in original['pin']['notices']:
        target=output/'licenses'/name;target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(PROJECT/'licenses/mali'/name,target)
    assert vendor(driver)==original
    assert record['sources']==sources()
    assert record['compiler']==mali_inputs._tool(compiler) and record['linker']==mali_inputs._tool(linker)
    with (output/'candidate-manifest.json').open('x') as stream:
        json.dump(record,stream,indent=2);stream.write('\n')
    verify(output)
    print(json.dumps(dict(stage=str(output),profile=record['profile'],normal_package_allowed=False),indent=2))
    return record

def verify(output):
    output=Path(output).absolute()
    manifest=output/'candidate-manifest.json'
    assert manifest.is_file() and not manifest.is_symlink()
    record=json.loads(manifest.read_bytes())
    assert set(record)=={'kind','profile','vendor','configuration','compiler','linker',
                         'commands','outputs','normal_package_allowed','sources'}
    assert record['kind']==KIND and record['normal_package_allowed'] is False
    assert record['profile']=='g29p1-gles-experimental'
    assert vendor(output/'libmali.so.1')==record['vendor']
    assert record['sources']==sources()
    assert record['compiler']==mali_inputs._tool(record['compiler']['path'])
    assert record['linker']==mali_inputs._tool(record['linker']['path'])
    assert set(record['outputs'])=={'pen-gpu-probe','libpen-mali-gbm-compat.so','libmali.so.1'}
    assert set(record['commands'])==set(NAMES)
    assert record['configuration']['build_root']==str(output)
    assert vendor(Path(record['configuration']['driver']))==record['vendor']
    for name,expected in record['outputs'].items():
        path=output/name
        assert path.resolve(strict=True)==path and path.is_file() and digest(path)==expected
    for name,expected in record['vendor']['pin']['notices'].items():
        assert digest(output/'licenses'/name)==expected
    for name,row in record['commands'].items():
        commands=mali_inputs._commands(record['configuration'],record['compiler'],record['linker'],name)
        assert row['compile']==commands[0] and row['link']==commands[1]
        compile_file=output/'inputs'/(name+'.compile.d')
        link_file=output/'inputs'/(name+'.link.d')
        assert mali_inputs._dependencies(compile_file.read_text())==row['compile_inputs']
        linked=mali_inputs._dependency_names(link_file.read_text())-{commands[0][-1]}
        assert row['link_inputs']=={p:digest(p) for p in sorted(linked)}
        for key in ('compile_inputs','link_inputs'):
            assert row[key] and row[key]=={path:digest(path) for path in row[key]}
    return record

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--driver',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--compiler',default='clang-18')
    parser.add_argument('--linker',default='ld.lld-18')
    args=parser.parse_args()
    build(args.driver,args.output,args.compiler,args.linker)
