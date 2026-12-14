# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Compile the pinned Wayland source class, time snapping and Viz continuity."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[2]
CC='ui/ozone/platform/wayland/host/begin_frame_source_wayland.cc'
HEADER='ui/ozone/platform/wayland/host/begin_frame_source_wayland.h'
TIME='base/time/time.h'
CONTINUITY='components/viz/common/frame_sinks/begin_frame_source.cc'
HASHES={CC:'b3da702eaba4fba669a47fa2a49e14c4d8d100c8c225e08c3910b8f69b7aa33e',
    HEADER:'e5261ec5362dcbddf3d825326b87579353fbcd5c437e7f918021d78d7a577981',
    TIME:'a40795565bece6ca2163dcaa0d615c9410891375bb1deb1a84406dd7f5147b1b',
    CONTINUITY:'9787e0f4d5b8b235ba13627062a648f4f9b7aab73bb8f46d3212168e403b163e'}
PATCH=ROOT/'chromium/patches/0390-coalesce-duplicate-wayland-clock-slots.patch'

def without_includes(value):
    return '\n'.join(line for line in value.splitlines() if not line.startswith('#include'))+'\n'

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path,default=Path(os.environ.get('CHROMIUM_SOURCE','/srv/Pb-build/research/chromium/chromium-150')))
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    if not args.source_root.is_dir():
        if args.output:raise ValueError('Pinned Chromium source required')
        print('SKIP actual Wayland clock source test: provide CHROMIUM_SOURCE; no download');return
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    revision=json.loads((ROOT/'chromium/sources.json').read_text())['chromium']['revision']
    originals={p:subprocess.check_output(['git','-C',str(args.source_root),'show',revision+':'+p],
        env=dict(os.environ,GIT_NO_LAZY_FETCH='1')) for p in HASHES}
    assert all(hashlib.sha256(originals[p]).hexdigest()==sha for p,sha in HASHES.items())
    harness=Path(__file__).with_name('wayland_begin_clock_test.cc')
    compiler=Path(shutil.which('c++')).resolve(strict=True)
    report=dict(kind='actual_wayland_begin_clock_regression',revision=revision,source_sha256=HASHES,
        patch_sha256=hashlib.sha256(PATCH.read_bytes()).hexdigest(),
        harness_sha256=hashlib.sha256(harness.read_bytes()).hexdigest(),
        runner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        compiler_sha256=hashlib.sha256(compiler.read_bytes()).hexdigest(),
        hardware_accepted=False,results={})
    if args.output:args.output.mkdir(parents=True,exist_ok=False,mode=0o700)
    with tempfile.TemporaryDirectory(prefix='wayland-clock-') as temporary:
        temp=Path(temporary)
        for name,data in originals.items():
            target=temp/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(data)
        subprocess.run(['git','apply','--check','--whitespace=error-all',str(PATCH)],cwd=temp,check=True)
        subprocess.run(['git','apply','--whitespace=error-all',str(PATCH)],cwd=temp,check=True)
        fixed={name:(temp/name).read_bytes() for name in (CC,HEADER)}
        assert all((args.source_root/name).read_bytes()==data for name,data in fixed.items()),'Production source differs from replayed patch'
        report['patched_sha256']={name:hashlib.sha256(data).hexdigest() for name,data in fixed.items()}
        timing=originals[TIME].decode()
        first=timing.index('  constexpr TimeClass SnappedToNextTick(')
        snap=timing[first:timing.index('\n  }',first)+4].replace('TimeClass','TimeTicks')
        (temp/'snap_method.inc').write_text(snap+'\n')
        continuity=originals[CONTINUITY].decode()
        first=continuity.index('bool CheckBeginFrameContinuity(')
        (temp/'continuity_method.inc').write_text(continuity[first:continuity.index('\n}',first)+2]+'\n')
        for mode,sources in (('original',originals),('patched',fixed)):
            (temp/'clock_class.inc').write_text(without_includes(sources[HEADER].decode()))
            (temp/'clock_methods.inc').write_text(without_includes(sources[CC].decode()))
            binary=temp/('test-'+mode)
            subprocess.run([str(compiler),'-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(temp),str(harness),'-o',str(binary)],check=True)
            env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1')
            run=subprocess.run([str(binary),'control' if mode=='original' else 'fixed'],
                capture_output=True,text=True,env=env,timeout=10,check=True)
            assert not run.stderr,run.stderr
            report['results'][mode]=json.loads(run.stdout)
            if mode=='original':
                failed=subprocess.run([str(binary),'fixed'],capture_output=True,text=True,env=env,timeout=10)
                assert failed.returncode==-signal.SIGABRT and 'f.delegate.dropped==0' in failed.stderr,failed.stderr
                report['original_fails_new_expectation']=True
                if args.output:(args.output/'original-regression.txt').write_text(failed.stderr)
        assert all((args.source_root/name).read_bytes()==data for name,data in fixed.items())
    if args.output:(args.output/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))

if __name__=='__main__':main()
