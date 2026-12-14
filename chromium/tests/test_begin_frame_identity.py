# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Compile the actual pinned trace serializer and its repaired method body."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[2]
CC='components/viz/common/frame_sinks/begin_frame_args.cc'
API='base/trace_event/traced_value.h'
HASHES={CC:'0e5352ca45dbe8529aebad1364040b5f64f7e40a8b5321383420fc8d25d7b238',
        API:'80d6e5d87a0f7f038df4dce47aba439bfc4847ca98344ad7c8f5bbb28fb5a4c1'}
PATCH=ROOT/'chromium/patches/0400-preserve-full-begin-frame-trace-identities.patch'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root',type=Path,default=Path(os.environ.get('CHROMIUM_SOURCE','/srv/Pb-build/research/chromium/chromium-150')))
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    if not args.source_root.is_dir():
        if args.output:raise ValueError('Pinned Chromium source required')
        print('SKIP actual frame identity serializer: provide CHROMIUM_SOURCE; no download');return
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    revision=json.loads((ROOT/'chromium/sources.json').read_text())['chromium']['revision']
    originals={name:subprocess.check_output(['git','-C',str(args.source_root),'show',revision+':'+name],
        env=dict(os.environ,GIT_NO_LAZY_FETCH='1')) for name in HASHES}
    assert all(hashlib.sha256(originals[name]).hexdigest()==sha for name,sha in HASHES.items())
    assert b'void SetInteger(const char* name, int value);' in originals[API]
    harness=Path(__file__).with_name('begin_frame_identity_test.cc')
    report=dict(kind='actual_begin_frame_trace_identity',revision=revision,original_sha256=HASHES,
        patch_sha256=hashlib.sha256(PATCH.read_bytes()).hexdigest(),
        harness_sha256=hashlib.sha256(harness.read_bytes()).hexdigest(),
        runner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),hardware_accepted=False,results={})
    if args.output:args.output.mkdir(parents=True,exist_ok=False,mode=0o700)
    with tempfile.TemporaryDirectory(prefix='frame-identity-') as directory:
        temp=Path(directory);target=temp/CC;target.parent.mkdir(parents=True);target.write_bytes(originals[CC])
        subprocess.run(['git','apply','--check','--whitespace=error-all',str(PATCH)],cwd=temp,check=True)
        subprocess.run(['git','apply','--whitespace=error-all',str(PATCH)],cwd=temp,check=True)
        patched=target.read_bytes();assert patched==(args.source_root/CC).read_bytes()
        for mode,data in (('original',originals[CC]),('patched',patched)):
            text=data.decode();start=text.index('void BeginFrameArgs::AsValueInto(')
            (temp/'identity_method.inc').write_text(text[start:text.index('\n}',start)+2]+'\n')
            binary=temp/mode
            subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                '-fno-pie','-no-pie','-I'+str(temp),str(harness),'-o',str(binary)],check=True)
            env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1')
            run=subprocess.run([str(binary),'original' if mode=='original' else 'patched'],check=True,env=env,text=True,capture_output=True,timeout=10)
            assert not run.stderr;report['results'][mode]=json.loads(run.stdout)
            if mode=='original':
                red=subprocess.run([str(binary),'patched'],env=env,text=True,capture_output=True,timeout=10)
                assert red.returncode==-signal.SIGABRT and 'strings.count' in red.stderr
                report['original_fails_new_expectation']=True
                if args.output:(args.output/'original-regression.txt').write_text(red.stderr)
        assert (args.source_root/CC).read_bytes()==patched
    if args.output:(args.output/'receipt.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':main()
