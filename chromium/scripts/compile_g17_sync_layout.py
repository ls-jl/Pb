#!/usr/bin/env python3
"""Compile constants with receipt-bound Mali flags; never link/load a module."""
import argparse
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import tempfile

PROJECT=Path(__file__).resolve().parents[2]
SOURCE=PROJECT/'chromium/tests/g17_sync_layout.c'
COMMAND=Path('module/drivers/gpu/arm/bifrost/backend/gpu/.mali_kbase_jm_hw.o.cmd')


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def flags_from_command(text):
    first=text.splitlines()[0]
    if not first.startswith('cmd_')or ' := 'not in first:raise ValueError('Invalid saved kernel command')
    command=shlex.split(first.split(' := ',1)[1])
    if (len(command)<6 or command[-4:-2]!=['-c','-o']or
        not command[-1].endswith('/mali_kbase_jm_hw.c')or
        not command[-2].endswith('/mali_kbase_jm_hw.o')):
        raise ValueError('Unexpected Mali compile command shape')
    flags=[arg for arg in command[:-4]if not arg.startswith('-Wp,-MMD,')]
    if any(arg in ('-o','-MF','-MD','-MMD','-M','-E',';','&&')for arg in flags):
        raise ValueError('Unexpected output/dependency command option')
    return flags


def compile_layout(receipt_path, build_root):
    raw=receipt_path.read_bytes();receipt=json.loads(raw)
    root=Path(receipt['output']);cwd=root/'kernel-out';command_path=root/COMMAND
    if (receipt['outcome']!='compiled-relocatable-only' or not receipt['source_unchanged']or
        sha(command_path)!=receipt['commands'][str(COMMAND)]or
        sha(cwd/'.config')!=receipt['generated_config_sha256']or
        sha(root/'module/drivers/gpu/arm/bifrost/bifrost_kbase.o')!=receipt['object_sha256']):
        raise ValueError('Incomplete or changed compile receipt inputs')
    source_root=Path(receipt['source_root'])
    if (subprocess.check_output(['git','-C',str(source_root),'rev-parse','HEAD'],text=True).strip()!=receipt['inputs']['revision']or
        subprocess.check_output(['git','-C',str(source_root),'status','--porcelain','--untracked-files=no'],text=True)):
        raise ValueError('Vendor kernel tree differs from the actual Mali build')
    flags=flags_from_command(command_path.read_text())
    tool=receipt['inputs']['tools']['CC']
    if str(Path(flags[0]).resolve())!=str(Path(tool['path']).resolve())or sha(Path(flags[0]))!=tool['sha256']:
        raise ValueError('Compiler differs from the actual Mali build')
    out=Path(tempfile.mkdtemp(prefix='sync-layout-',dir=build_root));dependency=out/'layout.d'
    subprocess.run([*flags,'-M','-MF',str(dependency),'-MT','layout.o',str(SOURCE)],
        cwd=cwd,check=True,timeout=60,capture_output=True)
    dependencies=shlex.split(dependency.read_text().replace('\\\n',' ').split(':',1)[1])
    paths={Path(p)if Path(p).is_absolute()else cwd/p for p in dependencies}
    paths.update((SOURCE,receipt_path,command_path,cwd/'.config',Path(flags[0]),Path(__file__)))
    before={str(p.resolve()):sha(p)for p in paths}
    argv=[*flags,'-c','-o',str(out/'layout.o'),str(SOURCE)]
    subprocess.run(argv,cwd=cwd,check=True,timeout=60,capture_output=True)
    if any(sha(Path(p))!=digest for p,digest in before.items())or receipt_path.read_bytes()!=raw:
        raise RuntimeError('Layout inputs changed during compilation')
    result=dict(kind='g17-compile-only-sync-layout-v1',compile_receipt_sha256=hashlib.sha256(raw).hexdigest(),
        inputs_sha256=before,argv=argv,cwd=str(cwd),object_sha256=sha(out/'layout.o'),
        no_module_linked=True,stock_sizes_proven=False,driver_loading_allowed=False)
    with (out/'receipt.json').open('x')as stream:json.dump(result,stream,indent=2)
    return out


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt',type=Path,required=True)
    parser.add_argument('--build-root',type=Path,required=True)
    args=parser.parse_args();print(compile_layout(args.receipt.resolve(),args.build_root.resolve()))
