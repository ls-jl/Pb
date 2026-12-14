# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Source-bound, one-shot diagnostic actor; never normal-reset admission."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

PROJECT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(PROJECT/'chromium'))
from gpu_owner_inputs import pins,source_pins

KIT=Path('/srv/Pb-build/research/mali-g17/retired-off-source-kit-20261030-a/source-kit')
ACTOR=PROJECT/'tools/diagnostics/pen_gpu_fault_control.c'
BOUND=(Path(__file__),PROJECT/'chromium/runtime/pen-gpu-diagnostic-profile.h',PROJECT/'scripts/verify_elf_abi.mjs')
SDK=Path('/srv/Pb-build/sdk/debian12-arm64')
HEADERS=(SDK/'usr/include/glib-2.0/glib.h',SDK/'usr/lib/aarch64-linux-gnu/glib-2.0/include/glibconfig.h')


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def toolchain_inputs():
    paths=[Path(shutil.which(name)).resolve(strict=True) for name in ('clang-18','ld.lld-18')]
    return {str(p):digest(p) for p in paths}


def inspect_elf(binary):
    from elftools.elf.elffile import ELFFile
    with Path(binary).open('rb') as stream:
        elf=ELFFile(stream)
        assert elf['e_machine']=='EM_AARCH64' and elf['e_type'] in ('ET_EXEC','ET_DYN')
        dynamic=elf.get_section_by_name('.dynamic');assert dynamic is not None
        needed=[tag.needed for tag in dynamic.iter_tags() if tag.entry.d_tag=='DT_NEEDED']
        assert set(needed)=={'libc.so.6','libglib-2.0.so.0'},'Fault actor must not link Mali/EGL/GLES/GBM'
    return needed


def validate_result(value,owner,serial):
    assert type(value) is dict and value['kind']=='diagnostic-gpu-fault-control-v1'
    assert value['success'] is True and value['phase']=='complete' and value['errno']==0
    assert value['attempted'] is True and value['write_return']==-1 and value['write_errno']==5
    for key,expected in (('errno',0),('write_return',-1),('write_errno',5),('initial_fault',0),('initial_status',0),
                         ('fault',2),('status',3),('contexts_created',0),('control_close_errno',0)):
        assert type(value[key]) is int and value[key]==expected,'Invalid diagnostic fault observation: '+key
    assert type(value['samples']) is int and 1<=value['samples']<=501
    count=value['control_fds_opened']
    assert type(count) is int and 2<=count<=2048
    assert type(value['control_fds_close_attempts']) is int and value['control_fds_close_attempts']==count
    assert value['control_fds_closed'] is True and value['retirement_observed'] is True
    assert value['storage_release_authorized'] is False and value['kernel_syscall_may_block'] is True
    assert type(value['owner_pid']) is int and value['owner_pid']==int(owner['pid'])
    for key,source in (('owner_birth','birth'),('boot','boot'),('trial','trial'),('session','session'),('generation','generation')):
        assert value[key]==owner[source],'Stale diagnostic fault owner'
    assert value['serial_selector']==serial and serial in ('MEB0400008900794','MEA2300009007113')
    assert value['module_inode']==owner['module2'].split(':')[2]
    return value


def validate_tool(binary):
    binary=Path(binary).absolute()
    assert binary.is_file() and not binary.is_symlink()
    path=binary.parent/'fault-control-build.json'
    assert path.is_file() and not path.is_symlink()
    row=json.loads(path.read_text())
    assert row['kind']=='diagnostic-gpu-fault-control-build-v1'
    assert row['source_sha256']==digest(ACTOR) and row['binary_sha256']==digest(binary)
    assert row['bound_inputs']=={str(p.relative_to(PROJECT)):digest(p) for p in BOUND}
    assert row['module_pins']==pins(diagnostic=True) and row['source_kit_manifest_sha256']==source_pins(diagnostic=True)['manifest_sha256']
    assert row['sdk_headers']=={str(p):digest(p) for p in HEADERS}
    assert row['toolchain']==toolchain_inputs()
    assert row['hardware_accepted'] is False and row['consumer_release_accepted'] is False
    assert inspect_elf(binary)==row['needed']
    subprocess.run(['node',str(PROJECT/'scripts/verify_elf_abi.mjs'),str(binary)],check=True,timeout=30)
    return row


def build(output,kit=KIT):
    output=Path(output).resolve()
    assert not output.exists() and output.is_relative_to(Path('/srv/Pb-build')) and output.parent.is_dir()
    assert shutil.disk_usage(output.parent).free>=20*1024**3+16*1024**2,'Preserve20GiB reserve'
    frozen={str(p.relative_to(PROJECT)):digest(p) for p in BOUND}
    source_hash=digest(ACTOR)
    module_pins,source_binding=pins(diagnostic=True),source_pins(diagnostic=True)
    headers={str(p):digest(p) for p in HEADERS}
    toolchain=toolchain_inputs()
    kit=Path(kit).resolve(strict=True)
    data=(kit/'SOURCE-MANIFEST.json').read_bytes()
    assert hashlib.sha256(data).hexdigest()==source_binding['manifest_sha256']
    manifest=json.loads(data)
    assert manifest['target']=='g17-reset-fault' and manifest['diagnostic_only'] is True
    assert manifest['module_hashes']=={name:r['sha256'] for name,r in module_pins.items()}
    sys.path.insert(0,str(PROJECT/'chromium/scripts'))
    from export_g17_stock_source import verify
    result=verify(kit)
    assert result['verified'] and result['diagnostic_only']
    output.mkdir(mode=0o700)
    staged=output/'fault-control.c';shutil.copy2(ACTOR,staged)
    binary=output/'gpu-fault-control'
    command=['clang-18','--target=aarch64-linux-gnu','--sysroot=/srv/Pb-build/sdk/debian12-arm64',
             '-fuse-ld=lld-18','-O2','-std=c11','-Wall','-Wextra','-Werror',
             '-I'+str(SDK/'usr/include/glib-2.0'),'-I'+str(SDK/'usr/lib/aarch64-linux-gnu/glib-2.0/include'),
             str(staged),'-lglib-2.0','-o',str(binary)]
    environment=dict(os.environ)
    for key in ('LD_PRELOAD','LD_LIBRARY_PATH','CPATH','C_INCLUDE_PATH','LIBRARY_PATH'):environment.pop(key,None)
    subprocess.run(command,check=True,env=environment,timeout=60)
    assert digest(ACTOR)==digest(staged)==source_hash and frozen=={str(p.relative_to(PROJECT)):digest(p) for p in BOUND}
    assert module_pins==pins(diagnostic=True) and source_binding==source_pins(diagnostic=True)
    assert headers=={str(p):digest(p) for p in HEADERS} and toolchain==toolchain_inputs()
    row=dict(kind='diagnostic-gpu-fault-control-build-v1',command=command,source_sha256=source_hash,
        binary_sha256=digest(binary),bound_inputs=frozen,module_pins=module_pins,
        source_kit_manifest_sha256=source_binding['manifest_sha256'],needed=inspect_elf(binary),
        sdk_headers=headers,toolchain=toolchain,
        hardware_accepted=False,consumer_release_accepted=False)
    path=output/'fault-control-build.json';path.write_text(json.dumps(row,indent=2)+'\n');path.chmod(0o600)
    validate_tool(binary)
    return binary,row


def run_actor(shell,executable,runtime,work,owner,serial,evidence):
    assert 'fault_actor_call' not in evidence,'Never retry an ambiguous diagnostic request'
    q=shlex.quote;stderr=executable.rsplit('/',1)[0]+'/fault-control.stderr'
    row=dict(returned=False,exit_code=None,result=None);evidence['fault_actor_call']=row
    shell('test ! -e '+q(stderr)+' && test ! -L '+q(stderr))
    arguments=(runtime,work,owner['pid'],owner['birth'],owner['boot'],owner['module2'].split(':')[2],owner['trial'],serial,'10000')
    try:
        row['launched']=True
        raw=shell('umask 077\nenv -i PATH=/usr/sbin:/usr/bin:/sbin:/bin LD_LIBRARY_PATH='+q(runtime+'/lib')+' '+q(executable)+' '+
                  ' '.join(q(str(v)) for v in arguments)+' 2>'+q(stderr),timeout=30)
        row.update(returned=True,exit_code=0,result=json.loads(raw))
        return validate_result(row['result'],owner,serial)
    except subprocess.CalledProcessError as error:
        row.update(returned=True,exit_code=error.returncode)
        try:row['result']=json.loads(error.output)
        except (ValueError,TypeError):pass
        raise
    except BaseException as error:
        row['observation_error']=type(error).__name__;raise
    finally:
        try:row['stderr']=shell('if test -f '+q(stderr)+' && test ! -L '+q(stderr)+'; then cat '+q(stderr)+'; fi')
        except Exception as error:row['stderr_observation_error']=type(error).__name__


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    binary,record=build(args.output)
    print(json.dumps(dict(binary=str(binary),**record),indent=2))
